#!/usr/bin/env python3
"""
Direct round-trip validation of the 61 released PGGB pangenome graphs.

For each qualifying cluster SC_NNN, confirm that every contig in the
bundled input FASTA (results/pangenome/inputs/SC_NNN/SC_NNN.fa.gz) is
present in the released graph (results/pangenome/graphs/SC_NNN/*.smooth.final.gfa,
via its .og) as a path with the same name, and that the path sequence is
identical to the input contig sequence (case-insensitive).

Usage:
    # driver: process all 61 clusters, checkpointed/resumable, escalates
    # oversized clusters to sbatch automatically
    python gfa_roundtrip.py

    # worker mode: process a single cluster (used inline by the driver and
    # by the sbatch jobs it submits for oversized graphs)
    python gfa_roundtrip.py --cluster SC_054 [--threads 4] [--no-monitor] [--force]

Writes only under results/validation/pangenome/gfa_roundtrip/:
    per_cluster/<CID>.tsv   one-row checkpoint per cluster
    gfa_roundtrip.tsv       61-row combined table (driver only)
    summary.md              short human summary (driver only)
    logs/                   odgi stderr, sbatch scripts, sbatch stdout/stderr
    og_built/               .og files built here if one was missing next to a gfa
"""
import argparse
import csv
import glob
import gzip
import hashlib
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

R = str(Path(__file__).resolve().parents[2])
PANGENOME = os.path.join(R, "results", "pangenome")                      # pipeline output (graphs, qualifying clusters)
OUTDIR = os.path.join(R, "results", "validation", "pangenome", "gfa_roundtrip")
PER_CLUSTER = os.path.join(OUTDIR, "per_cluster")
LOGDIR = os.path.join(OUTDIR, "logs")
OGBUILT = os.path.join(OUTDIR, "og_built")
CLUSTERS_TSV = os.path.join(PANGENOME, "qualifying_clusters.tsv")
RELEASE_GFA_DIR = os.path.join(PANGENOME, "release", "graphs")

# Inline watchdog thresholds (task spec): escalate to sbatch above these.
MEM_LIMIT_BYTES = 8 * 1024**3
TIME_LIMIT_S = 600
POLL_S = 2
# Pre-filter: graphs whose .og is already this large go straight to sbatch
# instead of wasting an inline attempt that will almost certainly time out.
HEAVY_OG_BYTES = 200 * 1024**2

FIELDS = [
    "cluster_id", "n_contigs_input", "n_paths_graph", "n_matching_name",
    "n_identical_sequence", "n_mismatch", "n_only_in_input", "n_only_in_graph",
    "total_bp_input", "total_bp_paths",
    "n_input_lowercase_records", "n_graph_lowercase_records",
    "n_input_nonACGT_records", "n_dup_names_input", "n_dup_names_graph",
    "first_mismatch_name", "release_copy_identical", "status", "note",
]


class ResourceExceeded(Exception):
    pass


# ---------------------------------------------------------------- helpers --

def list_clusters():
    with open(CLUSTERS_TSV) as fh:
        r = csv.DictReader(fh, delimiter="\t")
        return [row["cluster_id"] for row in r]


def find_gfa(cid):
    d = os.path.join(PANGENOME, "graphs", cid)
    hits = glob.glob(os.path.join(d, "*.smooth.final.gfa"))
    if len(hits) != 1:
        raise FileNotFoundError(f"{cid}: expected 1 *.smooth.final.gfa in {d}, found {len(hits)}")
    return hits[0]


def find_og(cid, gfa_path):
    d = os.path.dirname(gfa_path)
    base = os.path.basename(gfa_path)
    assert base.endswith(".gfa")
    cand = os.path.join(d, base[:-4] + ".og")
    if os.path.exists(cand):
        return cand, False
    hits = glob.glob(os.path.join(d, "*.og"))
    if len(hits) == 1:
        return hits[0], False
    os.makedirs(OGBUILT, exist_ok=True)
    built = os.path.join(OGBUILT, cid + ".og")
    subprocess.run(["odgi", "build", "-g", gfa_path, "-o", built], check=True)
    return built, True


def og_size_hint(cid):
    d = os.path.join(PANGENOME, "graphs", cid)
    hits = glob.glob(os.path.join(d, "*.og"))
    return max((os.path.getsize(h) for h in hits), default=0)


def read_vmhwm(pid):
    """Peak resident set size (bytes) of a single process, via /proc."""
    try:
        with open(f"/proc/{pid}/status") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
    except (FileNotFoundError, ProcessLookupError):
        pass
    return 0


def iter_fasta_records(lines):
    """Stream FASTA lines; yield (name, md5hex_upper, length, has_lowercase,
    n_nonACGT) per record without ever holding a full sequence in memory
    beyond the current line."""
    name = None
    h = None
    length = 0
    has_lower = False
    nonacgt = 0
    for raw in lines:
        line = raw.rstrip("\n").rstrip("\r")
        if not line:
            continue
        if line[0] == ">":
            if name is not None:
                yield name, h.hexdigest(), length, has_lower, nonacgt
            name = line[1:].split(None, 1)[0] if len(line) > 1 else ""
            h = hashlib.md5()
            length = 0
            has_lower = False
            nonacgt = 0
        else:
            if h is None:
                raise ValueError("sequence data before first FASTA header")
            if line != line.upper():
                has_lower = True
            upper = line.upper()
            h.update(upper.encode("ascii", "replace"))
            length += len(upper)
            nonacgt += len(upper) - sum(upper.count(b) for b in "ACGT")
    if name is not None:
        yield name, h.hexdigest(), length, has_lower, nonacgt


def _watch_process(proc, stop_flag):
    start = time.time()
    while not stop_flag.get("done"):
        if proc.poll() is not None:
            return
        rss = read_vmhwm(proc.pid)
        if rss > MEM_LIMIT_BYTES or (time.time() - start) > TIME_LIMIT_S:
            stop_flag["exceeded"] = True
            try:
                proc.terminate()
            except Exception:
                pass
            return
        time.sleep(POLL_S)


def run_odgi_paths(og, log_path, threads, monitor):
    """Generator over (name, md5, len, has_lower, nonacgt) for every path in
    the graph. Raises ResourceExceeded if a monitor thread kills odgi for
    exceeding MEM_LIMIT_BYTES / TIME_LIMIT_S."""
    env = dict(os.environ, OMP_NUM_THREADS=str(threads))
    with open(log_path, "wb") as errlog:
        proc = subprocess.Popen(
            ["odgi", "paths", "-i", og, "-f"],
            stdout=subprocess.PIPE, stderr=errlog, text=True, env=env,
        )
        stop_flag = {"exceeded": False, "done": False}
        watcher = None
        if monitor:
            watcher = threading.Thread(target=_watch_process, args=(proc, stop_flag), daemon=True)
            watcher.start()
        try:
            for rec in iter_fasta_records(proc.stdout):
                if stop_flag["exceeded"]:
                    raise ResourceExceeded(f"odgi paths on {og} exceeded {MEM_LIMIT_BYTES/1e9:.0f}GB/{TIME_LIMIT_S}s")
                yield rec
            if stop_flag["exceeded"]:
                raise ResourceExceeded(f"odgi paths on {og} exceeded {MEM_LIMIT_BYTES/1e9:.0f}GB/{TIME_LIMIT_S}s")
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass
            stop_flag["done"] = True
            if watcher:
                watcher.join(timeout=5)
        ret = proc.wait()
        if not stop_flag["exceeded"] and ret != 0:
            raise RuntimeError(f"odgi paths -i {og} -f exited {ret}; see {log_path}")


# ---------------------------------------------------------- per-cluster work

def process_cluster(cid, threads=4, monitor=True, force=False):
    os.makedirs(PER_CLUSTER, exist_ok=True)
    os.makedirs(LOGDIR, exist_ok=True)
    out_path = os.path.join(PER_CLUSTER, cid + ".tsv")
    if os.path.exists(out_path) and not force:
        return out_path

    row = {k: "" for k in FIELDS}
    row["cluster_id"] = cid
    note_parts = []

    try:
        gfa = find_gfa(cid)
        og, built = find_og(cid, gfa)
        if built:
            note_parts.append("og built (missing next to gfa)")

        input_fa = os.path.join(PANGENOME, "inputs", cid, f"{cid}.fa.gz")
        if not os.path.exists(input_fa):
            raise FileNotFoundError(input_fa)

        # --- input contigs ---
        inp = {}
        in_dup = in_lower = in_nonacgt = 0
        total_bp_input = 0
        with gzip.open(input_fa, "rt") as fh:
            for name, md5hex, length, has_lower, nonacgt in iter_fasta_records(fh):
                if name in inp:
                    in_dup += 1
                else:
                    inp[name] = (md5hex, length)
                if has_lower:
                    in_lower += 1
                if nonacgt:
                    in_nonacgt += 1
                total_bp_input += length

        # --- graph paths ---
        log_path = os.path.join(LOGDIR, f"{cid}.odgi_paths.log")
        grp = {}
        gr_dup = gr_lower = 0
        total_bp_paths = 0
        for name, md5hex, length, has_lower, nonacgt in run_odgi_paths(og, log_path, threads, monitor):
            if name in grp:
                gr_dup += 1
            else:
                grp[name] = (md5hex, length)
            if has_lower:
                gr_lower += 1
            total_bp_paths += length

        in_names, gr_names = set(inp), set(grp)
        matching = in_names & gr_names
        only_input = in_names - gr_names
        only_graph = gr_names - in_names

        identical = 0
        first_mismatch = ""
        for n in sorted(matching):
            if inp[n][0] == grp[n][0]:
                identical += 1
            elif not first_mismatch:
                first_mismatch = n
        mismatch = len(matching) - identical

        # released .gfa.gz copy vs the working copy we just validated
        rel_gz = os.path.join(RELEASE_GFA_DIR, cid + ".gfa.gz")
        release_identical = "NA"
        if os.path.exists(rel_gz):
            hr, hw = hashlib.md5(), hashlib.md5()
            with gzip.open(rel_gz, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    hr.update(chunk)
            with open(gfa, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    hw.update(chunk)
            release_identical = "yes" if hr.hexdigest() == hw.hexdigest() else "no"

        row.update({
            "n_contigs_input": len(inp),
            "n_paths_graph": len(grp),
            "n_matching_name": len(matching),
            "n_identical_sequence": identical,
            "n_mismatch": mismatch,
            "n_only_in_input": len(only_input),
            "n_only_in_graph": len(only_graph),
            "total_bp_input": total_bp_input,
            "total_bp_paths": total_bp_paths,
            "n_input_lowercase_records": in_lower,
            "n_graph_lowercase_records": gr_lower,
            "n_input_nonACGT_records": in_nonacgt,
            "n_dup_names_input": in_dup,
            "n_dup_names_graph": gr_dup,
            "first_mismatch_name": first_mismatch,
            "release_copy_identical": release_identical,
        })
        status = "OK" if (mismatch == 0 and not only_input and not only_graph) else "FAIL"
        row["status"] = status
        row["note"] = "; ".join(note_parts)

    except ResourceExceeded:
        raise
    except Exception as e:
        row["status"] = "ERROR"
        row["note"] = f"{type(e).__name__}: {e}"

    with open(out_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerow(row)
    return out_path


def write_error_row(cid, msg):
    row = {k: "" for k in FIELDS}
    row["cluster_id"] = cid
    row["status"] = "ERROR"
    row["note"] = msg
    out_path = os.path.join(PER_CLUSTER, cid + ".tsv")
    with open(out_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerow(row)


# ---------------------------------------------------------------- sbatch --

def submit_sbatch(cid, threads=4):
    os.makedirs(LOGDIR, exist_ok=True)
    script = os.path.abspath(__file__)
    sbatch_path = os.path.join(LOGDIR, f"submit_{cid}.sh")
    body = f"""#!/bin/bash
#SBATCH --job-name=gfart_{cid}
#SBATCH --output={LOGDIR}/{cid}.sbatch.out
#SBATCH --error={LOGDIR}/{cid}.sbatch.err
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --cpus-per-task={threads}
set -euo pipefail
source "${{BASE_DIR:-.}}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate pggb
python {script} --cluster {cid} --threads {threads} --no-monitor --force
"""
    with open(sbatch_path, "w") as fh:
        fh.write(body)
    out = subprocess.run(["sbatch", sbatch_path], capture_output=True, text=True, check=True)
    return out.stdout.strip().split()[-1]


def wait_for_job(jobid, poll=15):
    while True:
        r = subprocess.run(["squeue", "-j", jobid, "-h"], capture_output=True, text=True)
        if r.returncode != 0 or r.stdout.strip() == "":
            break
        time.sleep(poll)
    r = subprocess.run(["sacct", "-j", jobid, "-o", "State", "-n", "-X"], capture_output=True, text=True)
    return r.stdout.strip()


# ---------------------------------------------------------------- driver --

def process_one(cid, threads, force):
    try:
        process_cluster(cid, threads=threads, monitor=True, force=force)
        return "done"
    except ResourceExceeded:
        return "needs_sbatch"


def aggregate_and_summarize(clusters):
    rows = []
    for cid in sorted(clusters):
        p = os.path.join(PER_CLUSTER, cid + ".tsv")
        with open(p) as fh:
            r = list(csv.DictReader(fh, delimiter="\t"))
        if not r:
            raise RuntimeError(f"empty checkpoint {p}")
        rows.append(r[0])

    combined = os.path.join(OUTDIR, "gfa_roundtrip.tsv")
    with open(combined, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    n = len(rows)
    n_ok = sum(1 for r in rows if r["status"] == "OK")
    n_full_roundtrip = sum(
        1 for r in rows
        if r["status"] == "OK" and r["n_mismatch"] == "0"
        and r["n_only_in_input"] == "0" and r["n_only_in_graph"] == "0"
    )
    n_error = sum(1 for r in rows if r["status"] == "ERROR")
    n_fail = sum(1 for r in rows if r["status"] == "FAIL")
    total_bp_input = sum(int(r["total_bp_input"] or 0) for r in rows if r["total_bp_input"])
    total_bp_paths = sum(int(r["total_bp_paths"] or 0) for r in rows if r["total_bp_paths"])
    total_contigs = sum(int(r["n_contigs_input"] or 0) for r in rows if r["n_contigs_input"])
    total_paths = sum(int(r["n_paths_graph"] or 0) for r in rows if r["n_paths_graph"])
    total_identical = sum(int(r["n_identical_sequence"] or 0) for r in rows if r["n_identical_sequence"])
    n_lower = sum(1 for r in rows if r["n_input_lowercase_records"] not in ("", "0"))
    n_nonacgt = sum(1 for r in rows if r["n_input_nonACGT_records"] not in ("", "0"))
    n_rel_no = sum(1 for r in rows if r["release_copy_identical"] == "no")
    n_rel_na = sum(1 for r in rows if r["release_copy_identical"] == "NA")
    bad = [r["cluster_id"] for r in rows if r["status"] != "OK"]

    summary = os.path.join(OUTDIR, "summary.md")
    lines = [
        "# GFA round-trip validation summary",
        "",
        f"Clusters checked: {n} (expect 61). Full round-trip (name+sequence match, no extras): "
        f"{n_full_roundtrip}/{n}. status=OK: {n_ok}, FAIL: {n_fail}, ERROR: {n_error}.",
        f"Contigs: {total_contigs} input vs {total_paths} graph paths; "
        f"{total_identical} sequence-identical matches.",
        f"Total bp: {total_bp_input} input vs {total_bp_paths} graph paths "
        f"(diff {total_bp_paths - total_bp_input:+d} bp).",
        f"Input records with lowercase bases: {n_lower} clusters affected; "
        f"with non-ACGT (N/ambiguity) characters: {n_nonacgt} clusters affected.",
        f"Released .gfa.gz vs working graphs/ copy: identical in {n - n_rel_no - n_rel_na} clusters, "
        f"differ in {n_rel_no}, not found in {n_rel_na}.",
        f"Failing/erroring clusters: {', '.join(bad) if bad else 'none'}.",
    ]
    with open(summary, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return combined, summary


def main_driver(threads=4, force=False):
    clusters = list_clusters()
    if len(clusters) != 61:
        print(f"WARNING: expected 61 qualifying clusters, found {len(clusters)}", file=sys.stderr)

    heavy = [c for c in clusters if og_size_hint(c) > HEAVY_OG_BYTES]
    light = sorted((c for c in clusters if c not in heavy), key=og_size_hint)

    pending = []
    for cid in heavy:
        out_path = os.path.join(PER_CLUSTER, cid + ".tsv")
        if os.path.exists(out_path) and not force:
            print(f"[skip ] {cid} (heavy, checkpoint exists)")
            continue
        jobid = submit_sbatch(cid, threads=threads)
        print(f"[sbatch] {cid} (og {og_size_hint(cid)/1e6:.0f} MB) -> job {jobid}")
        pending.append((cid, jobid))

    for cid in light:
        out_path = os.path.join(PER_CLUSTER, cid + ".tsv")
        if os.path.exists(out_path) and not force:
            print(f"[skip ] {cid}")
            continue
        t0 = time.time()
        print(f"[run  ] {cid} (og {og_size_hint(cid)/1e6:.0f} MB) inline...")
        result = process_one(cid, threads, force)
        dt = time.time() - t0
        if result == "needs_sbatch":
            print(f"[esc  ] {cid} exceeded inline limits after {dt:.0f}s -> sbatch")
            jobid = submit_sbatch(cid, threads=threads)
            pending.append((cid, jobid))
        else:
            print(f"[{result:5s}] {cid} in {dt:.0f}s")

    for cid, jobid in pending:
        print(f"[wait ] {cid} job {jobid} ...")
        state = wait_for_job(jobid)
        ok = os.path.exists(os.path.join(PER_CLUSTER, cid + ".tsv"))
        print(f"[done ] {cid} job {jobid} state={state} checkpoint={'yes' if ok else 'NO'}")
        if not ok:
            write_error_row(cid, f"sbatch job {jobid} state={state}, no checkpoint produced")

    combined, summary = aggregate_and_summarize(clusters)
    print(f"wrote {combined}")
    print(f"wrote {summary}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cluster", help="worker mode: process a single cluster id")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--force", action="store_true", help="reprocess even if a checkpoint exists")
    ap.add_argument("--no-monitor", action="store_true", help="disable inline mem/time watchdog (used inside sbatch)")
    args = ap.parse_args()

    os.makedirs(OUTDIR, exist_ok=True)
    os.makedirs(PER_CLUSTER, exist_ok=True)
    os.makedirs(LOGDIR, exist_ok=True)

    if args.cluster:
        out = process_cluster(args.cluster, threads=args.threads, monitor=not args.no_monitor, force=args.force)
        print(f"wrote {out}")
        return

    main_driver(threads=args.threads, force=args.force)


if __name__ == "__main__":
    main()

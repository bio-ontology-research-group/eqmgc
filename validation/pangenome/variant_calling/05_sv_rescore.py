#!/usr/bin/env python3
"""Structural-variant re-scoring of the variant-calling test from the per-cluster outputs.

Scores variants >= 50 bp (|len(REF) - len(ALT)| >= 50) that 02_eval_vcf.py leaves out.
Truth, calls and panel alleles come from results/validation/pangenome/variant_calling/<CLUSTER>/ as
kept by 01_call_one_cluster.sh (truth.norm.vcf.gz, L/G0/G.norm.vcf.gz, panel_alleles.tsv.gz,
evaluable.bed).

Matching rule (large alleles rarely agree base-for-base between callers): same CHROM, same
type (insertion vs deletion), start within +-WINDOW bp, and allele-length change within LEN_TOL
(relative) of the truth. Each truth SV can be matched once; each call once.
Calls filtered QUAL >= 20 and INFO/DP >= 5 like the small-variant scoring.

Run from the repo root:  python3 validation/pangenome/variant_calling/05_sv_rescore.py
Writes results/validation/pangenome/variant_calling/sv_results.tsv and sv_summary.md
"""
import glob
import gzip
import json
import os
import statistics as st
from bisect import bisect_right

ROOT = "results/validation/pangenome/variant_calling"
MIN_SV = 50
WINDOW = 20
LEN_TOL = 0.10
QUAL_MIN, DP_MIN = 20.0, 5
ARMS = ("L", "G0", "G")


def load_bed(path):
    per = {}
    for line in open(path):
        f = line.rstrip("\n").split("\t")
        if len(f) >= 3:
            per.setdefault(f[0], []).append((int(f[1]), int(f[2])))
    out = {}
    for c, iv in per.items():
        iv.sort()
        m = []
        for s, e in iv:
            if m and s <= m[-1][1]:
                m[-1][1] = max(m[-1][1], e)
            else:
                m.append([s, e])
        out[c] = ([s for s, _ in m], [e for _, e in m])
    return out


def in_region(bed, chrom, pos1):
    hit = bed.get(chrom)
    if not hit:
        return False
    s, e = hit
    i = bisect_right(s, pos1 - 1) - 1
    return i >= 0 and pos1 - 1 < e[i]


def read_svs(path, bed, filt):
    """-> list of (chrom, pos, kind, delta) for alleles with |delta| >= MIN_SV inside the region."""
    out = []
    op = gzip.open(path, "rt") if path.endswith(".gz") else open(path)
    with op as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            chrom, pos, ref, alts = f[0], int(f[1]), f[3], f[4].split(",")
            if filt:
                try:
                    q = float(f[5])
                except ValueError:
                    q = 0.0
                dp = None
                for kv in f[7].split(";"):
                    if kv.startswith("DP="):
                        try:
                            dp = int(kv[3:])
                        except ValueError:
                            pass
                if q < QUAL_MIN or (dp is not None and dp < DP_MIN):
                    continue
            if not in_region(bed, chrom, pos):
                continue
            for alt in alts:
                if alt.startswith("<") or alt in ("*", "."):
                    continue
                d = len(alt) - len(ref)
                if abs(d) >= MIN_SV:
                    out.append((chrom, pos, "ins" if d > 0 else "del", abs(d)))
    return out


def read_panel(path):
    out = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) == 4:
                d = len(f[3]) - len(f[2])
                if abs(d) >= MIN_SV:
                    out.append((f[0], int(f[1]), "ins" if d > 0 else "del", abs(d)))
    return out


def match(truth, calls):
    """Greedy one-to-one matching; returns (tp, fp, fn, matched_truth_flags)."""
    used = [False] * len(calls)
    hit = [False] * len(truth)
    by_chrom = {}
    for j, c in enumerate(calls):
        by_chrom.setdefault((c[0], c[2]), []).append((c[1], c[3], j))
    for i, (chrom, pos, kind, size) in enumerate(truth):
        best = None
        for p, sz, j in by_chrom.get((chrom, kind), []):
            if used[j] or abs(p - pos) > WINDOW or abs(sz - size) > LEN_TOL * size:
                continue
            score = abs(p - pos) + abs(sz - size)
            if best is None or score < best[0]:
                best = (score, j)
        if best:
            used[best[1]] = True
            hit[i] = True
    tp = sum(hit)
    return tp, len(calls) - sum(used), len(truth) - tp, hit


rows = []
for d in sorted(glob.glob(f"{ROOT}/SC_*")):
    if not os.path.exists(f"{d}/eval.json"):
        continue
    meta = json.load(open(f"{d}/eval.json"))
    bed = load_bed(f"{d}/evaluable.bed")
    truth = read_svs(f"{d}/truth.norm.vcf.gz", bed, filt=False)
    panel = read_panel(f"{d}/panel_alleles.tsv.gz")
    _, _, _, shared_flags = match(truth, panel)      # a truth SV is "shared" if a panel member carries a matching SV
    r = {"cluster": meta["cluster"], "heldout": meta["heldout"], "n_remaining": meta["n_remaining"],
         "n_truth_sv": len(truth), "n_truth_sv_shared": sum(shared_flags)}
    for arm in ARMS:
        calls = read_svs(f"{d}/{arm}.norm.vcf.gz", bed, filt=True)
        tp, fp, fn, hit = match(truth, calls)
        r[f"{arm}_sv_n"] = len(calls)
        r[f"{arm}_sv_recall"] = round(tp / len(truth), 4) if truth else None
        r[f"{arm}_sv_precision"] = round(tp / len(calls), 4) if calls else None
        sh = [h for h, s in zip(hit, shared_flags) if s]
        pr = [h for h, s in zip(hit, shared_flags) if not s]
        r[f"{arm}_sv_recall_shared"] = round(sum(sh) / len(sh), 4) if sh else None
        r[f"{arm}_sv_recall_private"] = round(sum(pr) / len(pr), 4) if pr else None
    rows.append(r)

cols = list(rows[0].keys())
with open(f"{ROOT}/sv_results.tsv", "w") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in rows:
        fh.write("\t".join("" if r[c] is None else str(r[c]) for c in cols) + "\n")


def med(v):
    v = [x for x in v if x is not None]
    return f"{st.median(v):.3f} (n={len(v)})" if v else "n/a"


tot_truth = sum(r["n_truth_sv"] for r in rows)
tot_shared = sum(r["n_truth_sv_shared"] for r in rows)
lines = [f"# Structural variants (>= {MIN_SV} bp) in the variant-calling test — {len(rows)} clusters",
         f"truth SVs: {tot_truth} total, {tot_shared} shared with another member",
         f"matching: same contig and type, start within +-{WINDOW} bp, size within {int(LEN_TOL*100)} %", ""]
for arm, name in (("L", "linear representative"), ("G0", "graph as built"), ("G", "graph updated with reads")):
    lines.append(f"- {name}: recall median {med([r[f'{arm}_sv_recall'] for r in rows])}; "
                 f"recall on shared SVs {med([r[f'{arm}_sv_recall_shared'] for r in rows])}; "
                 f"recall on private SVs {med([r[f'{arm}_sv_recall_private'] for r in rows])}; "
                 f"precision {med([r[f'{arm}_sv_precision'] for r in rows])}; "
                 f"pooled TP/total shared = "
                 f"{sum(round((r[f'{arm}_sv_recall_shared'] or 0) * r['n_truth_sv_shared']) for r in rows)}/{tot_shared}")
with open(f"{ROOT}/sv_summary.md", "w") as fh:
    fh.write("\n".join(lines) + "\n")
print("\n".join(lines))

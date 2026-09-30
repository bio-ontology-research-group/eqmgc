#!/usr/bin/env python3
"""Consensus-error check, step 3: per-genome fraction of full-length proteins.

For each predicted protein with a hit, ratio = query length / hit length; a protein is full-length
when the ratio is at least 0.9 (IDEEL: Watson & Warr 2019). Frameshift errors in an unpolished
consensus truncate proteins and lower this fraction; a well-corrected long-read assembly sits above
about 0.9 (short-read reference isolates typically 0.93-0.97). Reported per genome and summarised by
quality tier, cultivation track and assembler; the deposit is not changed.

Reads:  $WORK_DIR/genome_quality_work/hits/<genome_id>.tsv (step 2), catalogue.tsv,
        data/metadata/ena_submission/{assemblies,mags}.tsv (PROGRAM per genome)
Writes: results/validation/genome_quality/fulllength_per_genome.tsv, summary.md
        validation/genome_quality/fulllength_per_genome.tsv (tracked copy)
"""
from pathlib import Path
import csv, os, statistics
from collections import defaultdict

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("WORK_DIR", REPO / "results/work")) / "genome_quality_work"
OUT = REPO / "results/validation/genome_quality"
TRACKED = REPO / "validation/genome_quality/fulllength_per_genome.tsv"
THRESH = 0.9


def programs():
    prog = {}
    for path, key in ((REPO / "data/metadata/ena_submission/assemblies.tsv", "ASSEMBLYNAME"),
                      (REPO / "data/metadata/ena_submission/mags.tsv", "genome_id")):
        for r in csv.DictReader(open(path), delimiter="\t"):
            prog[r[key].replace("_assembly", "")] = r["PROGRAM"]
    return prog


def main():
    prog = programs()
    rows = []
    for r in csv.DictReader(open(REPO / "catalogue.tsv"), delimiter="\t"):
        gid = r["genome_id"]
        hits = WORK / "hits" / f"{gid}.tsv"
        faa = WORK / "proteins" / f"{gid}.faa"
        if not hits.exists() or not faa.exists():
            continue
        n_prot = sum(1 for line in open(faa) if line.startswith(">"))
        best = {}
        for h in csv.reader(open(hits), delimiter="\t"):
            if h[0] not in best:                       # first line per query = best hit (max-target-seqs 1)
                best[h[0]] = int(h[4]) / int(h[5])
        n_hit = len(best)
        n_full = sum(v >= THRESH for v in best.values())
        rows.append({"genome_id": gid, "quality_tier": r["quality_tier"], "track": r["batch"],
                     "program": prog.get(gid, ""), "n_proteins": n_prot, "n_with_hit": n_hit,
                     "n_full_length": n_full,
                     "frac_with_hit": round(n_hit / n_prot, 4) if n_prot else "",
                     "frac_full_length": round(n_full / n_hit, 4) if n_hit else ""})
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    for path in (OUT / "fulllength_per_genome.tsv", TRACKED):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)

    def summarise(key):
        groups = defaultdict(list)
        for r in rows:
            if r["frac_full_length"] != "":
                groups[r[key]].append(float(r["frac_full_length"]))
        return [(k, len(v), statistics.median(v), min(v), max(v)) for k, v in sorted(groups.items())]

    lines = [f"# Full-length protein fraction (ratio >= {THRESH}, best DIAMOND hit vs Bakta PSC / UniRef90)", "",
             f"{len(rows)} genomes scored.", ""]
    for key, label in (("quality_tier", "quality tier"), ("track", "cultivation track"), ("program", "assembler")):
        lines += [f"## By {label}", "", "| group | n | median | min | max |", "|---|---|---|---|---|"]
        lines += [f"| {k} | {n} | {med:.3f} | {lo:.3f} | {hi:.3f} |" for k, n, med, lo, hi in summarise(key)]
        lines.append("")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

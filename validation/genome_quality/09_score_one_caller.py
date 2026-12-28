#!/usr/bin/env python3
"""Full-length protein fraction with Prodigal on both arms, with the upper bound.

Per genome: proteins with a best hit; the fraction at or above 0.90 of the hit length (the measure of
03_score.py) and the fraction within 0.90-1.10 of it, which also excludes proteins longer than their
best hit (merged genes, read-through of a stop codon).

Reads:  $WORK_DIR/genome_quality_work/prodigal/hits/<genome_id>.tsv (08_prodigal_catalogue.sh)
        $WORK_DIR/genome_quality_work/controls/hits/<accession>.tsv (04_gtdb_control.sh)
        catalogue.tsv, validation/genome_quality/gtdb_controls.tsv
Writes: results/validation/genome_quality/{one_caller_per_genome.tsv,one_caller_summary.md}; tracked copies beside this script
"""
from pathlib import Path
import csv, os, shutil, statistics

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("WORK_DIR", REPO / "results/work")) / "genome_quality_work"
OUT = REPO / "results/validation/genome_quality"
HERE = Path(__file__).resolve().parent


def score(hits):
    best = {}
    for h in csv.reader(open(hits), delimiter="\t"):
        best.setdefault(h[0], int(h[4]) / int(h[5]))
    n = len(best)
    return n, sum(v >= 0.9 for v in best.values()), sum(0.9 <= v <= 1.1 for v in best.values())


def main():
    rows = []
    for r in csv.DictReader(open(REPO / "catalogue.tsv"), delimiter="\t"):
        n, a, b = score(WORK / "prodigal/hits" / f"{r['genome_id']}.tsv")
        rows.append({"genome": r["genome_id"], "group": r["quality_tier"], "n_with_hit": n, "frac_ge_0.90": round(a / n, 4),
                     "frac_0.90_1.10": round(b / n, 4)})
    for r in csv.DictReader(open(HERE / "gtdb_controls.tsv"), delimiter="\t"):
        n, a, b = score(WORK / "controls/hits" / f"{r['gtdb_accession']}.tsv")
        rows.append({"genome": r["gtdb_accession"], "group": "GTDB", "n_with_hit": n, "frac_ge_0.90": round(a / n, 4),
                     "frac_0.90_1.10": round(b / n, 4)})
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "one_caller_per_genome.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    shutil.copy(OUT / "one_caller_per_genome.tsv", HERE / "one_caller_per_genome.tsv")
    lines = ["# Full-length protein fraction, Prodigal 2.6.3 on catalogue genomes and GTDB references", "",
             "| group | genomes | median, at or above 0.90 | genomes at or above 0.90 | median, within 0.90-1.10 | genomes at or above 0.90 (within 0.90-1.10) |",
             "|---|---|---|---|---|---|"]
    for g in ("HQ", "MQ", "GTDB"):
        s = [r for r in rows if r["group"] == g]
        a = [r["frac_ge_0.90"] for r in s]; b = [r["frac_0.90_1.10"] for r in s]
        lines.append(f"| {g} | {len(s)} | {statistics.median(a):.3f} | {100 * sum(x >= 0.9 for x in a) / len(s):.1f} % | "
                     f"{statistics.median(b):.3f} | {100 * sum(x >= 0.9 for x in b) / len(s):.1f} % |")
    (OUT / "one_caller_summary.md").write_text("\n".join(lines) + "\n"); shutil.copy(OUT / "one_caller_summary.md", HERE / "one_caller_summary.md")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

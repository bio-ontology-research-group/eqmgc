#!/usr/bin/env python3
"""Chimerism check, step 7: one GUNC row per catalogue genome and the pass rates by tier and deposit type.

Reads the GUNC maxCSS-level result of every genome (step 6), joins the quality tier and whether the
genome is a single-organism assembly or a bin, and writes the tracked per-genome table. When the GUNC
outputs have already been deleted, the tracked table is read instead and only the summary is recomputed.

Usage:  python3 validation/genome_quality/07_gunc_summary.py
Reads:  $WORK_DIR/genome_quality_work/gunc/<genome_id>/GUNC.progenomes_2.1.maxCSS_level.tsv; catalogue.tsv;
        data/metadata/ena_submission/mags.tsv
Writes: validation/genome_quality/gunc_per_genome.tsv (tracked) and its copy under results/validation/
"""
import csv, os, sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("WORK_DIR", REPO / "results/work")) / "genome_quality_work" / "gunc"
OUT = REPO / "validation/genome_quality/gunc_per_genome.tsv"
MIRROR = REPO / "results/validation/genome_quality/gunc_per_genome.tsv"
KEEP = ["taxonomic_level", "n_genes_called", "n_genes_mapped", "proportion_genes_retained_in_major_clades",
        "clade_separation_score", "contamination_portion", "reference_representation_score", "pass.GUNC"]


def read_tsv(p):
    with open(p, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def main():
    catalogue = read_tsv(REPO / "catalogue.tsv")
    bins = {r["genome_id"] for r in read_tsv(REPO / "data/metadata/ena_submission/mags.tsv")}
    rows = []
    if WORK.exists() and any(WORK.iterdir()):
        missing = []
        for r in catalogue:
            gid = r["genome_id"]
            f = WORK / gid / "GUNC.progenomes_2.1.maxCSS_level.tsv"
            if not f.exists():
                missing.append(gid); continue
            g = read_tsv(f)[0]
            rows.append({"genome_id": gid, "quality_tier": r["quality_tier"],
                         "deposit_type": "bin" if gid in bins else "single-organism assembly",
                         **{k: g[k] for k in KEEP}, "gtdb_taxonomy": r["gtdb_taxonomy"]})
        if missing:
            sys.exit(f"{len(missing)} genomes without a GUNC result, e.g. {missing[:5]}")
        rows.sort(key=lambda x: x["genome_id"])
        for p in (OUT, MIRROR):
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n")
                w.writeheader(); w.writerows(rows)
        print(f"{len(rows)} genomes -> {OUT}")
    else:
        rows = read_tsv(OUT)
        print(f"GUNC outputs deleted; summary from the tracked table ({len(rows)} genomes)")

    groups = defaultdict(Counter)
    for r in rows:
        ok = r["pass.GUNC"] == "True"
        for key in ("all", r["quality_tier"], r["deposit_type"], f'{r["deposit_type"]} {r["quality_tier"]}'):
            groups[key]["n"] += 1; groups[key]["pass"] += ok
    for key, c in groups.items():
        print(f"{key}\t{c['pass']}/{c['n']} pass ({100 * c['pass'] / c['n']:.1f} %)")
    fails = [r for r in rows if r["pass.GUNC"] != "True"]
    print(f"failing: {len(fails)}")
    for r in fails:
        print(f"  {r['genome_id']}\t{r['quality_tier']}\t{r['deposit_type']}\tlevel={r['taxonomic_level']}\tCSS={r['clade_separation_score']}\t"
              f"contamination_portion={r['contamination_portion']}\t{r['gtdb_taxonomy'].split(';')[-2]}")


if __name__ == "__main__":
    main()

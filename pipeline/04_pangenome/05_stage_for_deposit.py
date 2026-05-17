#!/usr/bin/env python3
"""
Stage PGGB outputs for the Zenodo pangenome deposit.

For each qualifying cluster in results/pangenome/qualifying_clusters.tsv,
locate the load-bearing PGGB outputs in results/pangenome/graphs/<SC_NNN>/
and copy them under results/pangenome/deposit/ with canonical SC_NNN.<ext>
names. The original PGGB filenames embed hashes for parameter provenance;
those hashes are preserved inside the params.yml file copied alongside.

Layout produced:
  results/pangenome/deposit/
    graphs/    SC_NNN.gfa.gz             (final pangenome graph, gzipped)
    vcf/       SC_NNN.vcf                (bubble-level VCF vs.\ rep genome)
               SC_NNN.decomposed.vcf     (atomic-variant decomposition)
    viz/       SC_NNN.draw.png           (linear layout image)
    params/    SC_NNN.params.yml         (exact PGGB invocation)
    graph_stats.tsv
    cluster_index.tsv

Run after 04_collect_stats.py. Idempotent: rerun replaces destination files.
"""

import csv
import gzip
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GRAPHS = REPO / "results/pangenome/graphs"
QUAL = REPO / "results/pangenome/qualifying_clusters.tsv"
STATS_IN = REPO / "results/pangenome/graph_stats.tsv"
DEPOSIT = REPO / "results/pangenome/deposit"


def find_one(d: Path, pattern: str):
    cands = sorted(d.glob(pattern))
    if not cands:
        return None
    if len(cands) > 1:
        print(f"  WARN: {len(cands)} files match {pattern} in {d.name}; using {cands[0].name}",
              file=sys.stderr)
    return cands[0]


def gzip_copy(src: Path, dst: Path):
    """Stream-gzip src into dst."""
    with open(src, "rb") as r, gzip.open(dst, "wb", compresslevel=6) as w:
        shutil.copyfileobj(r, w, length=1024 * 1024)


def main():
    if not STATS_IN.exists():
        print(f"ERROR: {STATS_IN} missing -- run 04_collect_stats.py first",
              file=sys.stderr)
        return 1

    for sub in ("graphs", "vcf", "viz", "params"):
        (DEPOSIT / sub).mkdir(parents=True, exist_ok=True)

    with open(QUAL, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))

    n_ok = n_skip = 0
    for row in rows:
        cid = row["cluster_id"]
        rep = row["representative_genome_id"]
        d = GRAPHS / cid

        if not d.exists():
            print(f"  SKIP {cid}: graph dir missing")
            n_skip += 1
            continue

        gfa     = find_one(d, "*.smooth.final.gfa")
        vcf     = find_one(d, f"*.smooth.final.{rep}.vcf")
        vcf_dec = find_one(d, f"*.smooth.final.{rep}.decomposed.vcf")
        png     = find_one(d, "*.smooth.final.og.lay.draw.png")
        params  = find_one(d, "*.params.yml")

        if not gfa:
            print(f"  SKIP {cid}: no final GFA")
            n_skip += 1
            continue

        gzip_copy(gfa, DEPOSIT / "graphs" / f"{cid}.gfa.gz")
        if vcf:
            shutil.copy2(vcf,     DEPOSIT / "vcf"    / f"{cid}.vcf")
        if vcf_dec:
            shutil.copy2(vcf_dec, DEPOSIT / "vcf"    / f"{cid}.decomposed.vcf")
        if png:
            shutil.copy2(png,     DEPOSIT / "viz"    / f"{cid}.draw.png")
        if params:
            shutil.copy2(params,  DEPOSIT / "params" / f"{cid}.params.yml")

        n_ok += 1

    # Rewrite graph_stats with deposit-relative GFA paths
    with open(STATS_IN, newline="") as fh_in, \
         open(DEPOSIT / "graph_stats.tsv", "w", newline="") as fh_out:
        r = csv.reader(fh_in, delimiter="\t")
        w = csv.writer(fh_out, delimiter="\t")
        header = next(r)
        w.writerow(header)
        for row in r:
            if len(row) >= 4 and row[3] == "OK":
                row[2] = f"graphs/{row[0]}.gfa.gz"
            w.writerow(row)

    # Carry the cluster membership manifest forward unchanged
    shutil.copy2(QUAL, DEPOSIT / "cluster_index.tsv")

    print(f"  staged:  {n_ok}")
    print(f"  skipped: {n_skip}")
    print(f"  deposit: {DEPOSIT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

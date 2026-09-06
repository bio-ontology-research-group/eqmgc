#!/usr/bin/env python3
"""Backfill ``n_trna_aa`` into data/all_qc_results.tsv.

The MIMAG tier rule in 07_combine_metrics.sh counts the standard amino acids
that have at least one tRNA (>= 18 of 20 for HQ), and writes ``n_trna_aa`` into
each genome's combined_quality_report.tsv. The project-wide sheet
data/all_qc_results.tsv predates that column, so the 681/722 tier count could
not be reproduced from a tracked table. This script recomputes the value for
every row from the tRNAscan-SE tables with the same rule (fMet -> Met,
Ile2 -> Ile; Undet/Sup/Sec ignored) and writes the column after ``n_trnas``.

tRNAscan-SE tables are looked up under (first match wins):
    results/qc/<genome_id>/trna/
    <EQ_ATLAS>/enrichment/results/trna/
    <EQ_ATLAS>/isolates/results/trna/
as <genome_id>_trna.txt or <genome_id>_assembly_trna.txt (single-organism
assemblies were scanned under their ENA alias), where EQ_ATLAS defaults to the
sibling ``eq_atlas`` directory of the repo (override with the EQ_ATLAS
environment variable). Rows without a table keep an empty value.

Usage (from the repo root):
    python3 pipeline/01_genome_qc/08_backfill_n_trna_aa.py [--check notes/trna_isotype_check.tsv]

``--check`` compares the recomputed value with the amino_acids_covered column
of an independent check table on the shared genome ids and fails on any
disagreement. Python 3 standard library only.
"""

from __future__ import annotations
import argparse
import csv
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
QC_TABLE = REPO / "data" / "all_qc_results.tsv"
EQ_ATLAS = Path(os.environ.get("EQ_ATLAS", REPO.parent / "eq_atlas"))

STANDARD_AA = {'Ala', 'Arg', 'Asn', 'Asp', 'Cys', 'Gln', 'Glu', 'Gly', 'His', 'Ile',
               'Leu', 'Lys', 'Met', 'Phe', 'Pro', 'Ser', 'Thr', 'Trp', 'Tyr', 'Val'}
AA_FOLD = {'fMet': 'Met', 'Ile2': 'Ile'}


def count_trnas(trna_path: Path) -> tuple[int, int]:
    """(tRNA gene count, distinct standard amino acids) -- same rule as 07_combine_metrics.sh."""
    with trna_path.open() as f:
        lines = f.readlines()
    genes, aa = 0, set()
    for line in lines[3:]:
        cols = line.split()
        if len(cols) < 5:
            continue
        genes += 1
        iso = AA_FOLD.get(cols[4], cols[4])
        if iso in STANDARD_AA:
            aa.add(iso)
    return genes, len(aa)


def find_trna_table(genome_id: str) -> Path | None:
    """Single-organism assemblies were scanned under their ENA alias <id>_assembly."""
    dirs = (REPO / "results" / "qc" / genome_id / "trna",
            EQ_ATLAS / "enrichment" / "results" / "trna",
            EQ_ATLAS / "isolates" / "results" / "trna")
    for d in dirs:
        for name in (f"{genome_id}_trna.txt", f"{genome_id}_assembly_trna.txt"):
            if (d / name).exists():
                return d / name
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", type=Path, default=None,
                    help="independent table with genome_id and amino_acids_covered columns")
    args = ap.parse_args()

    raw = QC_TABLE.read_text()
    newline = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.DictReader(raw.splitlines(), delimiter="\t"))
    header = list(rows[0].keys())
    if "n_trna_aa" not in header:
        header.insert(header.index("n_trnas") + 1, "n_trna_aa")

    n_found = n_missing = n_gene_mismatch = 0
    for r in rows:
        gid = r["genome_id"].strip()
        table = find_trna_table(gid)
        if table is None:
            r["n_trna_aa"] = ""
            n_missing += 1
            continue
        genes, aa = count_trnas(table)
        r["n_trna_aa"] = str(aa)
        n_found += 1
        if r.get("n_trnas", "").strip() not in ("", str(genes)):
            n_gene_mismatch += 1
            print(f"  WARN {gid}: n_trnas {r['n_trnas'].strip()} in table, {genes} in {table}")

    if args.check:
        lines = [l for l in args.check.read_text().splitlines() if not l.startswith("#")]
        check = {c["genome_id"]: c["amino_acids_covered"]
                 for c in csv.DictReader(lines, delimiter="\t")}
        by_id = {r["genome_id"].strip(): r["n_trna_aa"] for r in rows}
        shared = [g for g in check if g in by_id]
        bad = [g for g in shared if by_id[g] != check[g]]
        print(f"  check: {len(shared)} shared ids, {len(bad)} disagreements")
        if bad:
            for g in bad[:20]:
                print(f"    {g}: recomputed {by_id[g]} vs check {check[g]}")
            return 1

    with QC_TABLE.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, delimiter="\t", lineterminator=newline)
        w.writeheader()
        for r in rows:
            w.writerow(r)

    catalogue = [r for r in rows if r["quality_tier"].strip() != "LQ"]
    n_pass = sum(1 for r in catalogue if r["n_trna_aa"] and int(r["n_trna_aa"]) >= 18)
    print(f"  rows: {len(rows)}; tables found: {n_found}; missing: {n_missing}; "
          f"n_trnas mismatches: {n_gene_mismatch}")
    print(f"  catalogue (non-LQ): {len(catalogue)}; n_trna_aa >= 18: {n_pass}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

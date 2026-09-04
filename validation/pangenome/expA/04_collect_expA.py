#!/usr/bin/env python3
"""Experiment A collector — aggregate per-cluster eval.json into one table and a summary.

Run from the repo root:  python3 validation/pangenome/expA/04_collect_expA.py
Reads   results/graph_utility/expA/<CLUSTER>/eval.json
Writes  results/graph_utility/expA/expA_results.tsv and summary.md
"""
import glob
import json
import os
import statistics as st

ROOT = "results/graph_utility/expA"
COLS = ["cluster", "heldout", "rep", "n_remaining", "evaluable_frac",
        "n_truth_snv", "n_truth_snv_shared", "n_truth_indel", "n_truth_indel_shared",
        "L_snv_recall", "L_snv_precision", "L_snv_f1", "G_snv_recall", "G_snv_precision", "G_snv_f1",
        "L_snv_recall_shared", "G_snv_recall_shared", "L_snv_recall_private", "G_snv_recall_private",
        "L_indel_recall", "L_indel_precision", "L_indel_f1", "G_indel_recall", "G_indel_precision", "G_indel_f1",
        "L_indel_recall_shared", "G_indel_recall_shared",
        "GmL_snv_recall", "GmL_snv_precision", "GmL_snv_f1", "GmL_snv_recall_shared", "GmL_snv_recall_private",
        "GmL_indel_recall", "GmL_indel_precision", "GmL_indel_f1", "GmL_indel_recall_shared",
        "graph_route", "n_rep_paths"]

rows = []
for path in sorted(glob.glob(f"{ROOT}/SC_*/eval.json")):
    with open(path) as fh:
        rows.append(json.load(fh))
if not rows:
    raise SystemExit("no eval.json found")

with open(f"{ROOT}/expA_results.tsv", "w") as fh:
    fh.write("\t".join(COLS) + "\n")
    for r in rows:
        fh.write("\t".join("" if r.get(c) is None else str(r.get(c)) for c in COLS) + "\n")


def med(vals):
    v = [x for x in vals if x is not None]
    return (st.median(v), min(v), max(v), len(v)) if v else (None, None, None, 0)


def fmt(t):
    m, lo, hi, n = t
    return "n/a" if m is None else f"{m:+.4f} (range {lo:+.4f} to {hi:+.4f}, n={n})"


lines = [f"# Experiment A — graph (G) vs linear representative (L) variant calling, {len(rows)} clusters", ""]
for cls in ("snv", "indel"):
    lines.append(f"## {cls.upper()}")
    for metric in ("recall", "precision", "f1"):
        l = med([r.get(f"L_{cls}_{metric}") for r in rows])
        g = med([r.get(f"G_{cls}_{metric}") for r in rows])
        d = [r.get(f"GmL_{cls}_{metric}") for r in rows if r.get(f"GmL_{cls}_{metric}") is not None]
        wins = sum(1 for x in d if x > 0); losses = sum(1 for x in d if x < 0)
        lines.append(f"- {metric}: L median {l[0]:.4f} | G median {g[0]:.4f} | G−L {fmt(med(d))} | G better in {wins}, worse in {losses}")
    for stratum in ("shared", "private"):
        d = [r.get(f"GmL_{cls}_recall_{stratum}") for r in rows]
        lines.append(f"- recall on {stratum} truth alleles, G−L: {fmt(med(d))}")
    lines.append("")
lines.append("Truth = held-out assembly vs representative (minimap2 asm10, paftools call); calls filtered QUAL>=20; "
             "exact CHROM/POS/REF/ALT match after bcftools norm; evaluable region = representative bases covered by one held-out contig. "
             "'shared' = the identical allele is carried by at least one other cluster member (present in the N-1 graph).")
with open(f"{ROOT}/summary.md", "w") as fh:
    fh.write("\n".join(lines) + "\n")
print("\n".join(lines))

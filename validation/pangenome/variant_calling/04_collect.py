#!/usr/bin/env python3
"""Variant-calling collector — aggregate per-cluster eval.json into one table and a summary.

Run from the repo root:  python3 validation/pangenome/variant_calling/04_collect.py
Reads   results/validation/pangenome/variant_calling/<CLUSTER>/eval.json
        results/validation/pangenome/read_recovery_holdouts.tsv (member count and hold-out ANI)
Writes  results/validation/pangenome/variant_calling/variant_calling_results.tsv and summary.md

Clusters listed in the hold-out table without an eval.json are reported as missing, so
the collector is safe to run on a partial set.
"""
import csv
import glob
import json
import os
import statistics as st

ROOT = "results/validation/pangenome/variant_calling"
HOLD = os.environ.get("HOLD", "results/validation/pangenome/read_recovery_holdouts.tsv")
ARMS = ("L", "G0", "G")
COLS = ["cluster", "heldout", "rep", "n_members", "ani_to_rep", "n_remaining", "evaluable_frac",
        "n_truth_snv", "n_truth_snv_shared", "n_truth_indel", "n_truth_indel_shared"]
for cls in ("snv", "indel"):
    for arm in ARMS:
        COLS += [f"{arm}_{cls}_recall", f"{arm}_{cls}_precision", f"{arm}_{cls}_f1",
                 f"{arm}_{cls}_recall_shared", f"{arm}_{cls}_recall_private"]
    for garm in ("G0", "G"):
        COLS += [f"{garm}mL_{cls}_recall", f"{garm}mL_{cls}_precision", f"{garm}mL_{cls}_f1",
                 f"{garm}mL_{cls}_recall_shared", f"{garm}mL_{cls}_recall_private"]
COLS += ["graph_route", "n_rep_paths"]

holdouts = {}
if os.path.exists(HOLD):
    with open(HOLD) as fh:
        holdouts = {r["cluster_id"]: r for r in csv.DictReader(fh, delimiter="\t")}

rows = []
for path in sorted(glob.glob(f"{ROOT}/SC_*/eval.json")):
    with open(path) as fh:
        r = json.load(fh)
    h = holdouts.get(r["cluster"], {})
    r["n_members"] = h.get("n_members")
    r["ani_to_rep"] = h.get("ani_to_rep")
    rows.append(r)
if not rows:
    raise SystemExit("no eval.json found")
missing = [c for c in holdouts if c not in {r["cluster"] for r in rows}]

with open(f"{ROOT}/variant_calling_results.tsv", "w") as fh:
    fh.write("\t".join(COLS) + "\n")
    for r in rows:
        fh.write("\t".join("" if r.get(c) is None else str(r.get(c)) for c in COLS) + "\n")


def med(vals):
    v = [x for x in vals if x is not None]
    return (st.median(v), min(v), max(v), len(v)) if v else (None, None, None, 0)


def fmt(t):
    m, lo, hi, n = t
    return "n/a" if m is None else f"{m:+.4f} (range {lo:+.4f} to {hi:+.4f}, n={n})"


lines = [f"# Variant calling — linear representative (L), graph as built (G0), "
         f"graph updated with reads (G); {len(rows)} clusters", ""]
for cls in ("snv", "indel"):
    lines.append(f"## {cls.upper()}")
    for metric in ("recall", "precision", "f1"):
        meds = " | ".join(f"{arm} median {med([r.get(f'{arm}_{cls}_{metric}') for r in rows])[0]:.4f}" for arm in ARMS)
        lines.append(f"- {metric}: {meds}")
        for garm in ("G0", "G"):
            d = [r.get(f"{garm}mL_{cls}_{metric}") for r in rows if r.get(f"{garm}mL_{cls}_{metric}") is not None]
            wins = sum(1 for x in d if x > 0); losses = sum(1 for x in d if x < 0)
            lines.append(f"    {garm}−L {fmt(med(d))}; {garm} better in {wins}, worse in {losses}")
    for stratum in ("shared", "private"):
        for garm in ("G0", "G"):
            d = [r.get(f"{garm}mL_{cls}_recall_{stratum}") for r in rows]
            lines.append(f"- recall on {stratum} truth alleles, {garm}−L: {fmt(med(d))}")
    lines.append("")
div = [r for r in rows if r.get("ani_to_rep") and float(r["ani_to_rep"]) < 0.990]
if div:
    lines.append(f"## Divergent subset (hold-out ANI < 0.990, n = {len(div)})")
    for cls in ("snv", "indel"):
        for garm in ("G0", "G"):
            lines.append(f"- {cls} recall, {garm}−L: "
                         f"{fmt(med([r.get(f'{garm}mL_{cls}_recall') for r in div]))}")
    lines.append("")
if missing:
    lines.append(f"Missing ({len(missing)}): " + ", ".join(sorted(missing)))
    lines.append("")
lines.append("Truth = held-out assembly vs representative (minimap2 asm10, paftools call); calls filtered QUAL>=20 and DP>=5; "
             "exact CHROM/POS/REF/ALT match after bcftools norm; evaluable region = representative bases covered by one held-out contig. "
             "'shared' = the identical allele is carried by at least one other cluster member (present in the N-1 graph); "
             "G0 can only call shared alleles by construction.")
with open(f"{ROOT}/summary.md", "w") as fh:
    fh.write("\n".join(lines) + "\n")
print("\n".join(lines))

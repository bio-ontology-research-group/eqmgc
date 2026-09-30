#!/usr/bin/env python3
"""Read-recovery test, step 5 — print the reported numbers from a ${RUN}_results.tsv.

Read-only; writes nothing. Run from the repo root.
  python3 validation/pangenome/read_recovery/05_paper_numbers.py

All percentages are the MATCHED-GATE columns (>=0.90 identity over the aligned
block, same rule for minimap2 and giraffe) — lin_gated_pct / multi_gated_pct /
graph_gated_pct. Two-arm rows have those blank and are skipped with a warning.
"""
import csv
import os
from pathlib import Path

RUN = os.environ.get("RUN", "read_recovery")
SRC = Path(f"results/validation/pangenome/{RUN}_results.tsv")

rows = [r for r in csv.DictReader(open(SRC), delimiter="\t")]
two_arm = [r["cluster_id"] for r in rows if r["gated_graph_vs_multi_pp"] == ""]
rows = [r for r in rows if r["gated_graph_vs_multi_pp"] != ""]


def med(v):
    v = sorted(v)
    n = len(v)
    return None if not n else (v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2)


single = [float(r["lin_gated_pct"]) for r in rows]
gvm = [float(r["gated_graph_vs_multi_pp"]) for r in rows]
div = [r for r in rows if float(r["ani_to_rep"]) < 0.990]

print(f"source: {SRC}")
if two_arm:
    print(f"WARNING: {len(two_arm)} rows without three-arm columns, skipped: {two_arm}")
print(f"[5] clusters with three-arm results: n = {len(rows)}")
print(f"[1] single representative, gated recovery: median {med(single):.2f}%  "
      f"range {min(single):.2f}-{max(single):.2f}%")
if div:
    ds = [float(r["lin_gated_pct"]) for r in div]
    dgm = [float(r["gated_graph_vs_multi_pp"]) for r in div]
    print(f"[2] divergent subset (hold-out ANI < 0.990): n = {len(div)}, "
          f"single median {med(ds):.2f}%  [graph vs multi median {med(dgm):+.2f} pp]")
    print("    " + ", ".join(f"{r['cluster_id']}({r['ani_to_rep']})" for r in div))
print(f"[4] graph MINUS linear multi-FASTA (gated): median {med(gvm):+.2f} pp, "
      f"range {min(gvm):+.2f}..{max(gvm):+.2f} pp; "
      f"clusters better by >=1 pp: {sum(1 for x in gvm if x >= 1)}/{len(gvm)}")

by_id = {r["cluster_id"]: r for r in rows}
worst = min(rows, key=lambda r: float(r["ani_to_rep"]))
print("[3] exemplars (single / multi-FASTA / graph, all gated):")
for cid in dict.fromkeys(["SC_059", worst["cluster_id"]]):
    r = by_id.get(cid)
    if r is None:
        print(f"    {cid}: no result row")
        continue
    tag = " <- most divergent hold-out" if cid == worst["cluster_id"] else ""
    print(f"    {cid} (n={r['n_members']}, hold-out {r['heldout_id']}, ANI {r['ani_to_rep']}): "
          f"{float(r['lin_gated_pct']):.2f}% / {float(r['multi_gated_pct']):.2f}% / "
          f"{float(r['graph_gated_pct']):.2f}%{tag}")

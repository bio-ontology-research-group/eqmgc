#!/usr/bin/env python3
"""Demo A — merge per-cluster metrics into one table and print the summary.

Run from the repo root after the array finishes. RUN names the output set
(default demoA); pass RUN=demoA_minani for the most-divergent selection.
Writes results/graph_utility/${RUN}_results.tsv
"""
import csv
import math
import os
from pathlib import Path

RUN = os.environ.get("RUN", "demoA")
HOLD = Path(f"results/graph_utility/{RUN}_holdouts.tsv")
DEMO = Path(f"results/graph_utility/{RUN}")
OUT = Path(f"results/graph_utility/{RUN}_results.tsv")

MET_COLS = ["cluster_id", "heldout_id", "rep_id", "n_remaining",
            "lin_total", "lin_mapped", "lin_error_rate",
            "graph_total", "graph_aligned", "graph_identity"]
# appended by the three-arm worker: linear multi-FASTA control + matched-gate counts
THREE_ARM_COLS = ["multi_total", "multi_mapped",
                  "lin_gated", "multi_gated", "graph_gated"]

hold = {r["cluster_id"]: r for r in csv.DictReader(open(HOLD), delimiter="\t")}
rows, missing = [], []
for cid, h in sorted(hold.items()):
    m = DEMO / cid / "metrics.tsv"
    if not m.exists():
        missing.append(cid)
        continue
    fields = open(m).read().rstrip("\n").split("\t")
    vals = dict(zip(MET_COLS, fields))
    lin_pct = 100 * int(vals["lin_mapped"]) / int(vals["lin_total"])
    g_pct = 100 * int(vals["graph_aligned"]) / int(vals["graph_total"])
    lin_id = 100 * (1 - float(vals["lin_error_rate"]))
    g_id = 100 * float(vals["graph_identity"])
    row = {
        "cluster_id": cid, "n_members": h["n_members"], "heldout_id": h["heldout_id"],
        "ani_to_rep": h["ani_to_rep"], "pilot": h["pilot"],
        "lin_mapped_pct": f"{lin_pct:.2f}", "graph_mapped_pct": f"{g_pct:.2f}",
        "delta_mapped_pp": f"{g_pct - lin_pct:.2f}",
        "lin_identity_pct": f"{lin_id:.3f}", "graph_identity_pct": f"{g_id:.3f}",
        "delta_identity_pp": f"{g_id - lin_id:.3f}",
    }
    # three-arm rows (15 fields) also carry the multi-FASTA control and the
    # matched-gate counts; two-arm rows from the earlier runs leave these blank.
    if len(fields) >= 15:
        ex = dict(zip(THREE_ARM_COLS, fields[10:15]))
        tot = int(vals["lin_total"])
        mul_pct = 100 * int(ex["multi_mapped"]) / int(ex["multi_total"])
        lin_g = 100 * int(ex["lin_gated"]) / tot
        mul_g = 100 * int(ex["multi_gated"]) / tot
        gph_g = 100 * int(ex["graph_gated"]) / tot
        row.update({
            "multi_mapped_pct": f"{mul_pct:.2f}",
            "graph_vs_multi_pp": f"{g_pct - mul_pct:.2f}",
            "lin_gated_pct": f"{lin_g:.2f}", "multi_gated_pct": f"{mul_g:.2f}",
            "graph_gated_pct": f"{gph_g:.2f}",
            "gated_graph_vs_multi_pp": f"{gph_g - mul_g:.2f}",
            "gated_graph_vs_lin_pp": f"{gph_g - lin_g:.2f}",
        })
    else:
        row.update({k: "" for k in ("multi_mapped_pct", "graph_vs_multi_pp",
                                    "lin_gated_pct", "multi_gated_pct", "graph_gated_pct",
                                    "gated_graph_vs_multi_pp", "gated_graph_vs_lin_pp")})
    rows.append(row)

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

print(f"clusters with results: {len(rows)}  missing: {len(missing)} {missing[:6]}")
if rows:
    dm = [float(r["delta_mapped_pp"]) for r in rows]
    di = [float(r["delta_identity_pp"]) for r in rows]
    an = [100 * (1 - float(r["ani_to_rep"])) for r in rows]  # % divergence
    print(f"delta mapped (graph - linear): median {sorted(dm)[len(dm)//2]:+.2f} pp, "
          f"range {min(dm):+.2f}..{max(dm):+.2f}")
    print(f"delta identity: median {sorted(di)[len(di)//2]:+.3f} pp, "
          f"range {min(di):+.3f}..{max(di):+.3f}")
    three = [r for r in rows if r["gated_graph_vs_multi_pp"] != ""]
    if three:
        gm = sorted(float(r["gated_graph_vs_multi_pp"]) for r in three)
        gl = sorted(float(r["gated_graph_vs_lin_pp"]) for r in three)
        rm = sorted(float(r["graph_vs_multi_pp"]) for r in three)
        print(f"--- three-arm control (n={len(three)}, matched identity gate) ---")
        print(f"graph vs SINGLE representative: median {gl[len(gl)//2]:+.2f} pp, "
              f"range {gl[0]:+.2f}..{gl[-1]:+.2f}")
        print(f"graph vs MULTI-FASTA of the same N-1 members (the real test): "
              f"median {gm[len(gm)//2]:+.2f} pp, range {gm[0]:+.2f}..{gm[-1]:+.2f}")
        print(f"  [ungated graph vs multi: median {rm[len(rm)//2]:+.2f} pp]")
        print(f"  clusters where graph still beats multi by >=1 pp: "
              f"{sum(1 for x in gm if x >= 1)}/{len(gm)}")
    if len(rows) > 2 and max(an) > min(an):
        mx, my = sum(an) / len(an), sum(dm) / len(dm)
        num = sum((x - mx) * (y - my) for x, y in zip(an, dm))
        den = math.sqrt(sum((x - mx) ** 2 for x in an) * sum((y - my) ** 2 for y in dm))
        print(f"corr(divergence, delta mapped) r = {num/den:.3f}")
print(f"wrote {OUT}")

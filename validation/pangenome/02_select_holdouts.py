#!/usr/bin/env python3
"""Demo A — choose one held-out member per cluster (>=4 members).

SELECT=median (default) holds out the median-ANI non-representative member.
SELECT=min holds out the MOST DIVERGENT member instead: the median choice lands on
a near-clone wherever the cluster is tight (28/33 hold-outs came out at >=0.999 ANI
in the 2026-08-30 run, leaving the graph no headroom to show), so the divergence
axis the demo is meant to sweep only exists under SELECT=min.
Pilot flagging is skipped under SELECT=min — the pipeline is already validated.

RUN names the output set, so a re-selection does not overwrite an earlier run.
EXCLUDE skips cluster ids (comma-separated) — use it to leave clusters whose
worker is still running untouched, since the work dir is keyed by cluster id.

Run from the repo root.
Writes results/graph_utility/${RUN}_holdouts.tsv
"""
import csv
import os
from pathlib import Path

RUN = os.environ.get("RUN", "demoA")
SELECT = os.environ.get("SELECT", "median")
EXCLUDE = {c for c in os.environ.get("EXCLUDE", "").split(",") if c}

IDX = Path("deposit/pangenome_graphs/cluster_index.tsv")
NDB = Path("results/drep/data_tables/Ndb.csv")
OUT = Path(f"results/graph_utility/{RUN}_holdouts.tsv")

ani = {}
for r in csv.DictReader(open(NDB)):
    ani[(r["reference"], r["querry"])] = float(r["ani"])


def pair_ani(a: str, b: str):
    v = [ani.get((f"{a}.fa", f"{b}.fa")), ani.get((f"{b}.fa", f"{a}.fa"))]
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


rows = []
for r in csv.DictReader(open(IDX), delimiter="\t"):
    n = int(r["n_members"])
    if n < 4 or r["cluster_id"] in EXCLUDE:
        continue
    rep = r["representative_genome_id"]
    cands = []
    for m in r["member_genome_ids"].split(","):
        if m == rep:
            continue
        a = pair_ani(m, rep)
        if a is not None:
            cands.append((a, m))
    if not cands:
        continue
    cands.sort()
    a, m = cands[0] if SELECT == "min" else cands[len(cands) // 2]
    rows.append({"cluster_id": r["cluster_id"], "n_members": n, "rep_id": rep,
                 "heldout_id": m, "ani_to_rep": f"{a:.4f}", "pilot": ""})

if SELECT != "min":
    mid = [x for x in rows if 4 <= x["n_members"] <= 15]
    mid.sort(key=lambda x: float(x["ani_to_rep"]))
    if mid:
        mid[0]["pilot"] = "divergent"
        mid[-1]["pilot"] = "tight"

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

anis = sorted(float(x["ani_to_rep"]) for x in rows)
print(f"{len(rows)} hold-outs (clusters >=4 members); ANI-to-rep {anis[0]:.3f}-{anis[-1]:.3f}")
print("pilots:", [(x['cluster_id'], x['pilot'], x['ani_to_rep']) for x in rows if x['pilot']])

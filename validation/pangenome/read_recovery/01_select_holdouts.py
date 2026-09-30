#!/usr/bin/env python3
"""Read-recovery test, step 1 — choose one held-out member per cluster (>=4 members).

SELECT=min holds out the MOST DIVERGENT non-representative member and is the rule used
for the reported run: it is the only selection that sweeps a range of divergences, since
the median-ANI member is a near-clone wherever the cluster is tight.
SELECT=median (default) holds out the median-ANI member and flags two pilot rows.

RUN names the output set, so a re-selection does not overwrite an earlier one.
EXCLUDE skips cluster ids (comma-separated) — use it to leave clusters whose
worker is still running untouched, since the work dir is keyed by cluster id.
IDX overrides the cluster table (default results/pangenome/qualifying_clusters.tsv,
the upstream source; byte-identical to deposit/pangenome_graphs/cluster_index.tsv).

Run from the repo root.
Writes results/validation/pangenome/${RUN}_holdouts.tsv
"""
import csv
import os
from pathlib import Path

RUN = os.environ.get("RUN", "read_recovery")
SELECT = os.environ.get("SELECT", "median")
EXCLUDE = {c for c in os.environ.get("EXCLUDE", "").split(",") if c}

IDX = Path(os.environ.get("IDX", "results/pangenome/qualifying_clusters.tsv"))
NDB = Path("results/drep/data_tables/Ndb.csv")
OUT = Path(f"results/validation/pangenome/{RUN}_holdouts.tsv")

ani = {}
for r in csv.DictReader(open(NDB)):
    ani[(r["reference"], r["querry"])] = float(r["ani"])


def ndb_names(g: str):
    """dRep file names for a catalogue genome id.

    Binned genomes were fed to dRep as "<id>.fa"; genomes assembled as isolates
    (MR59-/MR60-/R1_/R2_/S1_/sample*/D1_ ... and others) as "<id>_assembly.fa"; the five
    Pass-2 reclassified genomes (CO-7, Ht-24, Ht-35, NaB-5, NaB-P-2) keep their pre-rename
    bin-style name "<id>.1.fa" (dRep was not re-run after the rename).
    All three forms must be tried: 124 of the 585 members of clusters with >=4 members,
    and every isolate representative, are stored under a non-default name. No genome id
    in the catalogue carries more than one of the three forms, so the lookup is unambiguous.
    Same normalisation as kg/05_generate_drep_clusters.py.
    """
    return (f"{g}.fa", f"{g}_assembly.fa", f"{g}.1.fa")


def pair_ani(a: str, b: str):
    v = []
    for na in ndb_names(a):
        for nb in ndb_names(b):
            for key in ((na, nb), (nb, na)):
                x = ani.get(key)
                if x is not None:
                    v.append(x)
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

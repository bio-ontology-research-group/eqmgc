#!/usr/bin/env python3
"""Mapping-uniqueness test, step 0 — pick the query member per cluster and write a task list.

One row per released cluster (61). The query member is the one whose reads are simulated:
  source=holdout  the member already held out by the read-recovery test
                  (results/validation/pangenome/read_recovery_holdouts.tsv, 49 clusters, >=4 members)
  source=ani_min  otherwise (the 12 three-member clusters): the non-representative member
                  most divergent from the representative by dRep ANI.
Both rules pick a non-representative member, so reference (a) — the representative alone —
never contains the query genome. References (b) and (c) do contain it by design: this test
measures placement, not completeness.

ANI lookup and the three dRep file-name forms are copied from
validation/pangenome/read_recovery/01_select_holdouts.py (same normalisation as
kg/05_generate_drep_clusters.py); it cannot be imported, so the two helpers are duplicated.

Run from the repo root.
Writes results/validation/pangenome/mapping_uniqueness/members.tsv  (all 61 clusters, the record)
and   results/validation/pangenome/mapping_uniqueness/tasks_<NAME>.tsv  (the subset one array reads).

A task list is never overwritten: pick a fresh NAME per submission.

Usage:
  python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py NAME [--only A,B] [--exclude A,B]
"""
import argparse
import csv
import sys
from pathlib import Path

IDX = Path("results/pangenome/qualifying_clusters.tsv")
NDB = Path("results/drep/data_tables/Ndb.csv")
HOLD = Path("results/validation/pangenome/read_recovery_holdouts.tsv")
OUTDIR = Path("results/validation/pangenome/mapping_uniqueness")

ap = argparse.ArgumentParser()
ap.add_argument("name", help="task-list name; writes tasks_<name>.tsv, refuses to overwrite")
ap.add_argument("--only", default="", help="comma-separated cluster ids to keep")
ap.add_argument("--exclude", default="", help="comma-separated cluster ids to drop")
args = ap.parse_args()

only = {c for c in args.only.split(",") if c}
excl = {c for c in args.exclude.split(",") if c}

ani = {}
for r in csv.DictReader(open(NDB)):
    ani[(r["reference"], r["querry"])] = float(r["ani"])


def ndb_names(g: str):
    """dRep file names for a catalogue genome id: binned "<id>.fa", isolate
    "<id>_assembly.fa", or the five Pass-2 reclassified genomes' "<id>.1.fa".
    No genome id carries more than one form, so the lookup is unambiguous."""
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


hold = {r["cluster_id"]: r for r in csv.DictReader(open(HOLD), delimiter="\t")}

rows, no_ani = [], []
for r in csv.DictReader(open(IDX), delimiter="\t"):
    cid, rep = r["cluster_id"], r["representative_genome_id"]
    if cid in hold:
        h = hold[cid]
        assert h["rep_id"] == rep, f"{cid}: rep mismatch {h['rep_id']} vs {rep}"
        rows.append({"cluster_id": cid, "n_members": r["n_members"], "rep_id": rep,
                     "member_id": h["heldout_id"], "ani_to_rep": h["ani_to_rep"],
                     "source": "holdout"})
        continue
    cands = []
    for m in r["member_genome_ids"].split(","):
        if m == rep:
            continue
        a = pair_ani(m, rep)
        if a is not None:
            cands.append((a, m))
    if not cands:
        no_ani.append(cid)
        continue
    cands.sort()
    a, m = cands[0]
    rows.append({"cluster_id": cid, "n_members": r["n_members"], "rep_id": rep,
                 "member_id": m, "ani_to_rep": f"{a:.4f}", "source": "ani_min"})

if no_ani:
    sys.exit(f"FATAL: no ANI for any non-representative member of {no_ani}")

OUTDIR.mkdir(parents=True, exist_ok=True)
FIELDS = ["cluster_id", "n_members", "rep_id", "member_id", "ani_to_rep", "source"]
with open(OUTDIR / "members.tsv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

sel = [x for x in rows if (not only or x["cluster_id"] in only) and x["cluster_id"] not in excl]
missing = only - {x["cluster_id"] for x in sel}
if missing:
    sys.exit(f"FATAL: --only names unknown clusters {sorted(missing)}")

task = OUTDIR / f"tasks_{args.name}.tsv"
if task.exists():
    sys.exit(f"FATAL: {task} exists; an array may be reading it — pick another name")
with open(task, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(sel)

nh = sum(1 for x in rows if x["source"] == "holdout")
print(f"members.tsv: {len(rows)} clusters ({nh} holdout, {len(rows)-nh} ani_min)")
print(f"{task}: {len(sel)} tasks  ->  sbatch --array=1-{len(sel)} "
      f"validation/pangenome/mapping_uniqueness/02_sbatch_array.sh {task}")

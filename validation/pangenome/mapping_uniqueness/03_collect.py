#!/usr/bin/env python3
"""Mapping-uniqueness test, step 3 — merge the per-cluster rows and write the summary.

Run from the repo root after the arrays finish.
Reads  results/validation/pangenome/mapping_uniqueness/members.tsv (the 61-cluster record)
       results/validation/pangenome/mapping_uniqueness/<CLUSTER>/metrics.tsv (counts, self-contained)
Writes results/validation/pangenome/mapping_uniqueness/mapping_uniqueness_results.tsv
       results/validation/pangenome/mapping_uniqueness/summary.md

Every count in metrics.tsv is a per-read count over all simulated reads; this converts
each to a percentage of n_reads. Nothing here re-derives the metric definitions — see
01_map_one_cluster.sh and README.md.
"""
import csv
from pathlib import Path

BASE = Path("results/validation/pangenome/mapping_uniqueness")
MEMBERS = BASE / "members.tsv"
OUT = BASE / "mapping_uniqueness_results.tsv"
SUMMARY = BASE / "summary.md"

REFS = ["rep", "multi", "graph"]
METRICS = ["mapped", "recovered", "mapq20", "rec_mapq20", "mapq0"]
REF_LABEL = {"rep": "representative only", "multi": "all members concatenated",
             "graph": "released graph"}


def pct(num, den):
    return 100.0 * int(num) / int(den)


def med(v):
    s = sorted(v)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


members = list(csv.DictReader(open(MEMBERS), delimiter="\t"))
rows, missing = [], []
for m in members:
    cid = m["cluster_id"]
    f = BASE / cid / "metrics.tsv"
    if not f.exists():
        missing.append(cid)
        continue
    rec = list(csv.DictReader(open(f), delimiter="\t"))[0]
    assert rec["cluster_id"] == cid, f"{f}: cluster id mismatch"
    n = int(rec["n_reads"])
    row = {"cluster_id": cid, "n_members": rec["n_members"], "rep_id": rec["rep_id"],
           "member_id": rec["member_id"], "ani_to_rep": rec["ani_to_rep"],
           "member_source": rec["source"], "n_reads": n}
    for r in REFS:
        for k in METRICS:
            row[f"{r}_{k}_pct"] = f"{pct(rec[f'{r}_{k}'], n):.2f}"
    # the discriminating comparison: complete AND uniquely placed
    g = pct(rec["graph_rec_mapq20"], n)
    row["graph_minus_rep_pp"] = f"{g - pct(rec['rep_rec_mapq20'], n):+.2f}"
    row["graph_minus_multi_pp"] = f"{g - pct(rec['multi_rec_mapq20'], n):+.2f}"
    rows.append(row)

if not rows:
    raise SystemExit("no per-cluster metrics found")

OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


def col(name):
    return [float(r[name]) for r in rows]


n_graph_best = sum(1 for r in rows
                   if float(r["graph_minus_rep_pp"]) >= 0 and float(r["graph_minus_multi_pp"]) >= 0)
n_gt_multi = sum(1 for r in rows if float(r["graph_minus_multi_pp"]) > 0)
n_gt_rep = sum(1 for r in rows if float(r["graph_minus_rep_pp"]) > 0)

lines = [
    "# Mapping uniqueness — released pangenome graphs",
    "",
    f"{len(rows)} of {len(members)} clusters"
    + (f" (missing: {', '.join(missing)})" if missing else "") + ".",
    "Reads simulated from one non-representative member per cluster (wgsim, 2x150 bp, 20x, "
    "0.5 % error, seed 42) and mapped to three references. Counts are per read, over all "
    "simulated reads; every figure below is a percentage of reads, median (range) across "
    "clusters. `recovered` = >=0.90 identity over the aligned block; `mapq0` counts mapped "
    "reads with mapping quality 0.",
    "",
    "| metric | representative only | all members concatenated | released graph |",
    "|---|---|---|---|",
]
for k in METRICS:
    cells = []
    for r in REFS:
        v = col(f"{r}_{k}_pct")
        cells.append(f"{med(v):.2f} ({min(v):.2f}–{max(v):.2f})")
    lines.append(f"| {k} | " + " | ".join(cells) + " |")

d_rep = col("graph_minus_rep_pp")
d_multi = col("graph_minus_multi_pp")
lines += [
    "",
    "## Recovered AND MAPQ >= 20 (the discriminating metric)",
    "",
    f"- graph − representative: median {med(d_rep):+.2f} pp "
    f"(range {min(d_rep):+.2f}–{max(d_rep):+.2f}); graph strictly higher in {n_gt_rep}/{len(rows)}",
    f"- graph − concatenated members: median {med(d_multi):+.2f} pp "
    f"(range {min(d_multi):+.2f}–{max(d_multi):+.2f}); graph strictly higher in "
    f"{n_gt_multi}/{len(rows)}",
    f"- clusters where the graph is >= both other references: {n_graph_best}/{len(rows)}",
    "",
    "## Multi-mapping",
    "",
]
for r in REFS:
    v = col(f"{r}_mapq0_pct")
    lines.append(f"- {REF_LABEL[r]}: MAPQ 0 in {med(v):.2f} % of reads "
                 f"(range {min(v):.2f}–{max(v):.2f})")
lines += ["", "Written by validation/pangenome/mapping_uniqueness/03_collect.py.", ""]

SUMMARY.write_text("\n".join(lines))
print(f"clusters: {len(rows)}  missing: {len(missing)} {missing}")
print(f"graph >= both references on recovered+MAPQ20: {n_graph_best}/{len(rows)}")
print(f"wrote {OUT}\nwrote {SUMMARY}")

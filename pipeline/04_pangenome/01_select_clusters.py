#!/usr/bin/env python3
"""
Select dRep species clusters eligible for PGGB pangenome construction.

Reads:
  results/drep/data_tables/Cdb.csv      — cluster membership
  results/drep/data_tables/Wdb.csv      — cluster representatives

Writes:
  results/pangenome/cluster_index.tsv       — all 171 clusters, with a `qualifies` flag
  results/pangenome/qualifying_clusters.tsv — only clusters with >=3 members (61 expected)
                                              one row per cluster, drives the SLURM array job

Cluster id convention: SC_001 .. SC_171 are stable labels (kg/05_generate_drep_clusters.py
and the KG's RAK_7500001+ IRI range follow this index). A first run numbers the clusters by
representative genome filename. To keep the ids of an earlier index when the representatives
change, set PRIOR_CLUSTER_INDEX=<earlier cluster_index.tsv> (or the deposit's species_clusters.tsv,
which carries the released ids): ids are reused by dRep secondary_cluster label,
which is valid only when the clustering itself is unchanged; member counts are checked and any
mismatch aborts. The released ids were assigned this way.

Run from the repo root:
  python pipeline/04_pangenome/01_select_clusters.py
"""

import csv
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CDB  = REPO / "results/drep/data_tables/Cdb.csv"
WDB  = REPO / "results/drep/data_tables/Wdb.csv"

OUT_ALL  = REPO / "results/pangenome/cluster_index.tsv"
OUT_QUAL = REPO / "results/pangenome/qualifying_clusters.tsv"

MIN_MEMBERS = 3


def canonical_genome_id(filename: str) -> str:
    """Strip .fa and optional _assembly suffix (same logic as kg/05_generate_drep_clusters.py)."""
    return re.sub(r"(_assembly)?\.fa$", "", filename.strip())


def main() -> int:
    # ── parse Cdb: cluster -> [filenames] ──
    cluster_members: dict[str, list[str]] = defaultdict(list)
    with open(CDB, newline="") as fh:
        for row in csv.DictReader(fh):
            cluster_members[row["secondary_cluster"].strip()].append(row["genome"].strip())

    # ── parse Wdb: cluster -> representative filename ──
    rep_by_cluster: dict[str, str] = {}
    with open(WDB, newline="") as fh:
        for row in csv.DictReader(fh):
            rep_by_cluster[row["cluster"].strip()] = row["genome"].strip()

    if set(cluster_members) != set(rep_by_cluster):
        missing = set(cluster_members) - set(rep_by_cluster)
        print(f"ERROR: clusters in Cdb without a Wdb rep: {missing}", file=sys.stderr)
        return 1

    # ── cluster ids: from a prior index when PRIOR_CLUSTER_INDEX is set, else by representative filename ──
    cluster_id_of: dict[str, str] = {}
    prior = os.environ.get("PRIOR_CLUSTER_INDEX")
    if prior:
        with open(prior, newline="") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                secondary = row.get("secondary_cluster") or row["drep_secondary_cluster"]
                if int(row["n_members"]) != len(cluster_members.get(secondary, [])):
                    print(f"ERROR: cluster {secondary} differs in membership from {prior}",
                          file=sys.stderr)
                    return 1
                cluster_id_of[secondary] = row["cluster_id"]
        if set(cluster_id_of) != set(cluster_members):
            print(f"ERROR: cluster set differs from {prior}", file=sys.stderr)
            return 1
        sorted_clusters = sorted(cluster_members, key=lambda c: cluster_id_of[c])
    else:
        sorted_clusters = sorted(cluster_members, key=lambda c: rep_by_cluster[c])

    OUT_ALL.parent.mkdir(parents=True, exist_ok=True)
    qualifying = []
    with open(OUT_ALL, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["cluster_id", "secondary_cluster", "n_members",
                    "representative_filename", "representative_genome_id", "qualifies"])
        for i, sc in enumerate(sorted_clusters, start=1):
            cid = cluster_id_of.get(sc, f"SC_{i:03d}")
            members = cluster_members[sc]
            rep_filename = rep_by_cluster[sc]
            rep_id = canonical_genome_id(rep_filename)
            qualifies = "yes" if len(members) >= MIN_MEMBERS else "no"
            w.writerow([cid, sc, len(members), rep_filename, rep_id, qualifies])
            if len(members) >= MIN_MEMBERS:
                qualifying.append((cid, sc, members, rep_filename, rep_id))

    # ── qualifying clusters file (drives SLURM array) ──
    with open(OUT_QUAL, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["array_idx", "cluster_id", "secondary_cluster", "n_members",
                    "representative_genome_id", "member_genome_ids"])
        for idx, (cid, sc, members, _rep_filename, rep_id) in enumerate(qualifying, start=1):
            member_ids = [canonical_genome_id(m) for m in members]
            # representative first, then the rest sorted (stable)
            others = sorted(m for m in member_ids if m != rep_id)
            ordered = [rep_id] + others
            w.writerow([idx, cid, sc, len(members), rep_id, ",".join(ordered)])

    print(f"Total clusters: {len(sorted_clusters)}")
    print(f"Qualifying (>= {MIN_MEMBERS} members): {len(qualifying)} "
          f"(covering {sum(len(m) for _, _, m, _, _ in qualifying)} genomes)")
    print(f"Wrote {OUT_ALL}")
    print(f"Wrote {OUT_QUAL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

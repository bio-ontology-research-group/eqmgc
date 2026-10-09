#!/usr/bin/env python3
"""
Merge per-read Kraken2 classifications: GTDB (DB-A) vs custom EQ (DB-B).

Usage:
    python3 04_merge_perread.py <sample_name>

Called per-sample by the SLURM array job 04_merge_perread.sh.
After all tasks complete, run 05_collect_summary.py to merge stats.

For each read, keeps whichever database gives a DEEPER (more specific) rank:
  - rescued      : GTDB=unclassified, EQ=classified                → use EQ
  - refined      : EQ rank is deeper AND EQ taxid is a descendant
                   of the GTDB taxid (lineage-consistent)          → use EQ
  - filter_blocked: EQ rank is deeper but EQ taxid is NOT a
                   descendant of the GTDB taxid                    → keep GTDB
                   (this is what the lineage-consistency check
                    rejects; tracked separately to quantify the
                    filter's impact)
  - unchanged    : GTDB rank same or deeper than EQ                → keep GTDB

Outputs (per sample, in results/validation/kraken2/03_merged/):
  {sample}.kraken2.report   – merged Kraken2-style report
  {sample}.stats.tsv        – single-row stats (collected by 05_collect_summary.py)
"""

import gzip
import os
import sys
import glob
from collections import defaultdict
from pathlib import Path

if len(sys.argv) != 2:
    print(f"Usage: {sys.argv[0]} <sample_name>")
    sys.exit(1)

SAMPLE = sys.argv[1]

REPO = Path(__file__).resolve().parents[2]
GTDB_OUT_DIR  = f"{REPO}/results/validation/kraken2/01_gtdb"
EQ_OUT_DIR    = f"{REPO}/results/validation/kraken2/02_eq"
CUSTOM_DB_DIR = f"{REPO}/results/validation/kraken2/custom_db"
OUT_DIR       = f"{REPO}/results/validation/kraken2/03_merged"

os.makedirs(OUT_DIR, exist_ok=True)

gtdb_file = f"{GTDB_OUT_DIR}/{SAMPLE}.kraken2.output.gz"
eq_file   = f"{EQ_OUT_DIR}/{SAMPLE}.kraken2.output.gz"

for path in [gtdb_file, eq_file]:
    if not os.path.exists(path):
        print(f"ERROR: Missing file: {path}")
        sys.exit(1)

# ── Load taxonomy tree ────────────────────────────────────────────────────────
parent   = {}
rank     = {}
name     = {}
children = defaultdict(list)

with open(f"{CUSTOM_DB_DIR}/taxonomy/nodes.dmp") as f:
    for line in f:
        parts = line.split("\t|\t")
        tid = int(parts[0].strip())
        pid = int(parts[1].strip())
        r   = parts[2].strip()
        parent[tid]   = pid
        rank[tid]     = r
        if tid != pid:
            children[pid].append(tid)

with open(f"{CUSTOM_DB_DIR}/taxonomy/names.dmp") as f:
    for line in f:
        parts = line.split("\t|\t")
        if len(parts) < 4:
            continue
        tid       = int(parts[0].strip())
        n         = parts[1].strip()
        name_type = parts[3].strip().rstrip("\t|")
        if name_type == "scientific name":
            name[tid] = n

RANK_DEPTH = {
    "no rank": 0, "root": 0,
    "domain": 1, "superkingdom": 1,
    "phylum": 2, "class": 3, "order": 4,
    "family": 5, "genus": 6, "species": 7,
}

def get_depth(taxid):
    if taxid == 0:
        return -1
    return RANK_DEPTH.get(rank.get(taxid, "no rank"), 0)

def is_descendant(child_tid, ancestor_tid):
    """Return True if child_tid is equal to or a descendant of ancestor_tid."""
    if ancestor_tid == 0 or ancestor_tid == 1:
        return True
    current = child_tid
    seen = set()
    while current in parent and current not in seen:
        if current == ancestor_tid:
            return True
        seen.add(current)
        if current == parent[current]:
            break
        current = parent[current]
    return False


# ── Merge reads line-by-line ──────────────────────────────────────────────────
merged_taxids    = defaultdict(int)
gtdb_only_taxids = defaultdict(int)

n_rescued        = 0
n_refined        = 0
n_filter_blocked = 0
n_unchanged      = 0
n_both_unclass   = 0
total_reads      = 0

with gzip.open(gtdb_file, "rt") as gf, gzip.open(eq_file, "rt") as ef:
    for g_line, e_line in zip(gf, ef):
        g = g_line.split("\t")
        e = e_line.split("\t")
        if len(g) < 3 or len(e) < 3:
            continue

        g_tid = int(g[2])
        e_tid = int(e[2])
        total_reads += 1

        gtdb_only_taxids[g_tid] += 1

        g_depth = get_depth(g_tid)
        e_depth = get_depth(e_tid)

        if g_tid == 0 and e_tid == 0:
            merged_taxids[0] += 1
            n_both_unclass += 1
        elif g_tid == 0 and e_tid != 0:
            merged_taxids[e_tid] += 1
            n_rescued += 1
        elif e_tid != 0 and e_depth > g_depth and is_descendant(e_tid, g_tid):
            merged_taxids[e_tid] += 1
            n_refined += 1
        elif e_tid != 0 and e_depth > g_depth:
            # EQ would be deeper, but failed the lineage-consistency check
            merged_taxids[g_tid] += 1
            n_filter_blocked += 1
        else:
            merged_taxids[g_tid] += 1
            n_unchanged += 1

if total_reads == 0:
    print(f"ERROR: No reads found for {SAMPLE}")
    sys.exit(1)


# ── Generate Kraken2-style report ─────────────────────────────────────────────
def generate_report(taxid_counts, total_reads):
    clade_counts  = defaultdict(int)
    direct_counts = dict(taxid_counts)

    for tid, count in taxid_counts.items():
        current = tid
        seen = set()
        while current in parent and current not in seen:
            seen.add(current)
            clade_counts[current] += count
            if current == parent[current]:
                break
            current = parent[current]

    RANK_CODE = {"domain": "D", "superkingdom": "D", "phylum": "P", "class": "C",
                 "order": "O", "family": "F", "genus": "G", "species": "S"}
    lines = []
    unclass = taxid_counts.get(0, 0)
    pct_u   = 100.0 * unclass / total_reads if total_reads > 0 else 0
    lines.append(f"{pct_u:.2f}\t{unclass}\t{direct_counts.get(0,0)}\tU\t0\tunclassified")

    def dfs(tid, depth):
        if tid == 0:
            return
        clade  = clade_counts.get(tid, 0)
        if clade == 0:
            return
        direct = direct_counts.get(tid, 0)
        r      = rank.get(tid, "no rank")
        code   = RANK_CODE.get(r, "-")
        n      = name.get(tid, str(tid))
        pct    = 100.0 * clade / total_reads
        indent = "  " * depth
        lines.append(f"{pct:.2f}\t{clade}\t{direct}\t{code}\t{tid}\t{indent}{n}")
        for child in sorted(children[tid], key=lambda c: -clade_counts.get(c, 0)):
            dfs(child, depth + 1)

    sys.setrecursionlimit(50000)
    dfs(1, 0)
    return "\n".join(lines) + "\n"


report = generate_report(merged_taxids, total_reads)
with open(f"{OUT_DIR}/{SAMPLE}.kraken2.report", "w") as f:
    f.write(report)


# ── Write per-sample stats row ─────────────────────────────────────────────────
gtdb_classified = total_reads - gtdb_only_taxids.get(0, 0)
merged_classified = total_reads - n_both_unclass
gtdb_species    = sum(c for t, c in gtdb_only_taxids.items() if rank.get(t) == "species")
merged_species  = sum(c for t, c in merged_taxids.items()    if rank.get(t) == "species")

HEADER = "\t".join(["sample", "total_reads",
                    "gtdb_classified", "gtdb_classified_pct",
                    "merged_classified", "merged_classified_pct",
                    "rescued", "rescued_pct",
                    "refined", "refined_pct",
                    "filter_blocked", "filter_blocked_pct",
                    "unchanged",
                    "gtdb_species", "gtdb_species_pct",
                    "merged_species", "merged_species_pct"])

ROW = "\t".join([
    SAMPLE,
    str(total_reads),
    str(gtdb_classified),      f"{100*gtdb_classified/total_reads:.2f}",
    str(merged_classified),    f"{100*merged_classified/total_reads:.2f}",
    str(n_rescued),            f"{100*n_rescued/total_reads:.4f}",
    str(n_refined),            f"{100*n_refined/total_reads:.4f}",
    str(n_filter_blocked),     f"{100*n_filter_blocked/total_reads:.4f}",
    str(n_unchanged),
    str(gtdb_species),         f"{100*gtdb_species/total_reads:.2f}",
    str(merged_species),       f"{100*merged_species/total_reads:.2f}",
])

stats_path = f"{OUT_DIR}/{SAMPLE}.stats.tsv"
with open(stats_path, "w") as f:
    f.write(HEADER + "\n")
    f.write(ROW + "\n")

print(f"{SAMPLE}: total={total_reads:,}  rescued={n_rescued:,}  refined={n_refined:,}  "
      f"filter_blocked={n_filter_blocked:,}  "
      f"gtdb_class={100*gtdb_classified/total_reads:.2f}%  "
      f"merged_class={100*merged_classified/total_reads:.2f}%")

#!/usr/bin/env python3
"""
Per-sample split of Kraken2 refinement gain: minted (novel EQ) taxid vs
pre-existing GTDB taxid.

Replays the exact per-read merge decision logic of
validation/kraken2/04_merge_perread.py (rescued / refined / filter_blocked /
unchanged) against the same raw per-read outputs (01_gtdb/, 02_eq/), but
additionally splits the RESCUED and REFINED categories by whether the final
(EQ) taxid is one of the 68 taxids minted when building the custom EQ
database (60 novel species + 8 novel genera, results/validation/kraken2/custom_db/
genome_taxid_map.tsv) or a pre-existing GTDB r226 taxid.

READ-ONLY against results/validation/kraken2/**. Writes only to
results/validation/kraken2/per_sample/{sample}.split.tsv.

Run order: 08 (this script, per sample) via the 09_sbatch_split.sh array;
then 10_collect_split.py; then 11_finalize_breakdown.py.

Usage:
  sbatch --array=1-N validation/kraken2/09_sbatch_split.sh
  python3 validation/kraken2/08_split_refinement.py <sample_name>
"""
import gzip
import os
import sys
from collections import defaultdict
from pathlib import Path

if len(sys.argv) != 2:
    print(f"Usage: {sys.argv[0]} <sample_name>")
    sys.exit(1)

SAMPLE = sys.argv[1]
REPO = Path(__file__).resolve().parents[2]
GTDB_OUT_DIR = f"{REPO}/results/validation/kraken2/01_gtdb"
EQ_OUT_DIR = f"{REPO}/results/validation/kraken2/02_eq"
CUSTOM_DB_DIR = f"{REPO}/results/validation/kraken2/custom_db"
OUT_DIR = f"{REPO}/results/validation/kraken2/per_sample"
os.makedirs(OUT_DIR, exist_ok=True)

gtdb_file = f"{GTDB_OUT_DIR}/{SAMPLE}.kraken2.output.gz"
eq_file = f"{EQ_OUT_DIR}/{SAMPLE}.kraken2.output.gz"
for path in [gtdb_file, eq_file]:
    if not os.path.exists(path):
        print(f"ERROR: Missing file: {path}")
        sys.exit(1)

# ── Load taxonomy tree (same as 04_merge_perread.py) ───────────────────────
parent = {}
rank = {}
with open(f"{CUSTOM_DB_DIR}/taxonomy/nodes.dmp") as f:
    for line in f:
        parts = line.split("\t|\t")
        tid = int(parts[0].strip())
        pid = int(parts[1].strip())
        r = parts[2].strip()
        parent[tid] = pid
        rank[tid] = r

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
    if ancestor_tid in (0, 1):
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

# ── Determine the minted-taxid threshold from genome_taxid_map.tsv ─────────
# Build script (02_build_eq_db.sh) assigns new taxids from a counter that
# starts at MAX_TAXID+1 and increments by 1 per new node (1 per
# novel_species_under_genus row, 2 per novel_genus_under_family row: genus
# then species). nodes.dmp is strictly ascending in taxid throughout
# (original block, then the appended block), so the minted set is exactly
# the top n_new_nodes taxids in nodes.dmp.
n_novel_species = 0
n_novel_genus = 0
with open(f"{CUSTOM_DB_DIR}/genome_taxid_map.tsv") as f:
    next(f)
    for line in f:
        mt = line.rstrip("\n").split("\t")[3]
        if mt == "novel_species_under_genus":
            n_novel_species += 1
        elif mt == "novel_genus_under_family":
            n_novel_genus += 1
n_new_nodes = n_novel_species + 2 * n_novel_genus
max_taxid = max(parent.keys())
MINTED_THRESHOLD = max_taxid - n_new_nodes  # minted iff taxid > MINTED_THRESHOLD

def is_minted(tid):
    return tid > MINTED_THRESHOLD

# ── Replay the per-read merge, splitting rescued/refined by minted status ──
total_reads = 0
n_rescued = n_rescued_minted = 0
n_refined = n_refined_minted = 0
n_refined_existing_species = 0
n_refined_minted_not_species = 0  # sanity check: should stay 0
n_filter_blocked = 0
n_unchanged = 0
n_both_unclass = 0

with gzip.open(gtdb_file, "rt") as gf, gzip.open(eq_file, "rt") as ef:
    for g_line, e_line in zip(gf, ef):
        g = g_line.split("\t")
        e = e_line.split("\t")
        if len(g) < 3 or len(e) < 3:
            continue
        g_tid = int(g[2])
        e_tid = int(e[2])
        total_reads += 1

        g_depth = get_depth(g_tid)
        e_depth = get_depth(e_tid)

        if g_tid == 0 and e_tid == 0:
            n_both_unclass += 1
        elif g_tid == 0 and e_tid != 0:
            n_rescued += 1
            if is_minted(e_tid):
                n_rescued_minted += 1
        elif e_tid != 0 and e_depth > g_depth and is_descendant(e_tid, g_tid):
            n_refined += 1
            if is_minted(e_tid):
                n_refined_minted += 1
                if rank.get(e_tid) != "species":
                    n_refined_minted_not_species += 1
            elif rank.get(e_tid) == "species":
                n_refined_existing_species += 1
        elif e_tid != 0 and e_depth > g_depth:
            n_filter_blocked += 1
        else:
            n_unchanged += 1

if total_reads == 0:
    print(f"ERROR: No reads found for {SAMPLE}")
    sys.exit(1)

n_rescued_existing = n_rescued - n_rescued_minted
n_refined_existing = n_refined - n_refined_minted
n_refined_existing_nonspecies = n_refined_existing - n_refined_existing_species

HEADER = "\t".join([
    "sample", "total_reads", "minted_threshold_taxid",
    "rescued", "rescued_minted", "rescued_existing",
    "refined", "refined_minted", "refined_existing",
    "refined_existing_species", "refined_existing_nonspecies",
    "refined_minted_not_species_sanity",
])
ROW = "\t".join(str(x) for x in [
    SAMPLE, total_reads, MINTED_THRESHOLD,
    n_rescued, n_rescued_minted, n_rescued_existing,
    n_refined, n_refined_minted, n_refined_existing,
    n_refined_existing_species, n_refined_existing_nonspecies,
    n_refined_minted_not_species,
])

with open(f"{OUT_DIR}/{SAMPLE}.split.tsv", "w") as f:
    f.write(HEADER + "\n")
    f.write(ROW + "\n")

print(f"{SAMPLE}: total={total_reads:,} refined={n_refined:,} "
      f"(minted={n_refined_minted:,} existing={n_refined_existing:,} "
      f"[existing_species={n_refined_existing_species:,} existing_nonspecies={n_refined_existing_nonspecies:,}]) "
      f"rescued={n_rescued:,} (minted={n_rescued_minted:,} existing={n_rescued_existing:,}) "
      f"sanity_minted_not_species={n_refined_minted_not_species}")

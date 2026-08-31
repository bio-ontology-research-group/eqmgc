#!/usr/bin/env python3
"""
HISTORICAL — superseded, do not run. Prepared inputs for the abandoned PPanGGOLiN
pangenome approach (replaced by PGGB, pipeline/04_pangenome/) against the old
651-genome catalogue in a checkout that no longer exists. Kept as a record only.

Generate metadata files needed for RAK-PR analyses:
  1. all_651_gff3.tsv       — genome_name TAB gff3_path (all 651, for PPanGGOLiN global)
  2. ppanggolin/species/    — one TSV per species cluster with >=5 genomes
  3. ppanggolin/genus/      — one TSV per primary cluster with >=5 genomes (genus-level)
"""

import os
import csv
from collections import defaultdict

# ── paths ─────────────────────────────────────────────────────────────────────
BAKTA_DIR   = "/ibex/scratch/projects/c2014/alelopezv/eqmgc/results/bakta"
GENOMES_TXT = "/ibex/scratch/projects/c2014/alelopezv/eqmgc_clean/data/genomes.txt"
CDB         = "/ibex/scratch/projects/c2014/alelopezv/eqmgc_clean/results/drep/data_tables/Cdb.csv"
META_DIR    = "/ibex/scratch/projects/c2014/alelopezv/eqmgc_clean/data/metadata"
MIN_GENOMES = 3
# ──────────────────────────────────────────────────────────────────────────────

os.makedirs(f"{META_DIR}/ppanggolin/species", exist_ok=True)
os.makedirs(f"{META_DIR}/ppanggolin/genus",   exist_ok=True)

# Load 651 genome names
genomes = open(GENOMES_TXT).read().splitlines()

# Build genome → gff3 path map
def gff3_path(mag):
    return os.path.join(BAKTA_DIR, mag, f"{mag}.gff3")

missing = [m for m in genomes if not os.path.exists(gff3_path(m))]
if missing:
    print(f"WARNING: {len(missing)} genomes missing GFF3:")
    for m in missing:
        print(f"  {m}")

# 1. all_651_gff3.tsv
out = f"{META_DIR}/all_651_gff3.tsv"
with open(out, "w") as f:
    for mag in genomes:
        f.write(f"{mag}\t{gff3_path(mag)}\n")
print(f"Written: {out} ({len(genomes)} genomes)")

# Load dRep cluster assignments (strip .fa extension)
genome_to_secondary = {}  # genome → secondary cluster (species-level)
genome_to_primary   = {}  # genome → primary cluster   (genus-level)
with open(CDB) as f:
    for row in csv.DictReader(f):
        mag = row["genome"].replace(".fa", "")
        genome_to_secondary[mag] = row["secondary_cluster"]
        genome_to_primary[mag]   = row["primary_cluster"]

# Only consider the 651 catalogue genomes
secondary_clusters = defaultdict(list)
primary_clusters   = defaultdict(list)
for mag in genomes:
    if mag in genome_to_secondary:
        secondary_clusters[genome_to_secondary[mag]].append(mag)
        primary_clusters[genome_to_primary[mag]].append(mag)
    else:
        print(f"WARNING: {mag} not found in Cdb.csv")

# 2. Species-level TSVs (secondary clusters >= MIN_GENOMES)
species_written = 0
for cluster, mags in secondary_clusters.items():
    if len(mags) >= MIN_GENOMES:
        out = f"{META_DIR}/ppanggolin/species/cluster_{cluster}.tsv"
        with open(out, "w") as f:
            for mag in mags:
                f.write(f"{mag}\t{gff3_path(mag)}\n")
        species_written += 1
print(f"Written: {species_written} species cluster TSVs (>={MIN_GENOMES} genomes)")

# 3. Genus-level TSVs (primary clusters >= MIN_GENOMES)
genus_written = 0
for cluster, mags in primary_clusters.items():
    if len(mags) >= MIN_GENOMES:
        out = f"{META_DIR}/ppanggolin/genus/cluster_{cluster}.tsv"
        with open(out, "w") as f:
            for mag in mags:
                f.write(f"{mag}\t{gff3_path(mag)}\n")
        genus_written += 1
print(f"Written: {genus_written} genus cluster TSVs (>={MIN_GENOMES} genomes)")

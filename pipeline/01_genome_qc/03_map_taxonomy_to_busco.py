#!/usr/bin/env python3
"""
Map GTDB-Tk taxonomy to BUSCO lineages — batch mode.

Reads batch GTDB-Tk output and writes a single lineage mapping for all genomes.

Usage:  python3 03_map_taxonomy_to_busco.py <batch_dir>
Output: <batch_dir>/lineage_mapping.tsv
        columns: genome_id, gtdb_taxonomy, busco_lineage, lineage_level
"""

import pandas as pd
import sys
import os
import re
from pathlib import Path

if len(sys.argv) < 2:
    print("ERROR: batch_dir not provided")
    print("Usage: python3 03_map_taxonomy_to_busco.py <batch_dir>")
    sys.exit(1)

BATCH_DIR    = sys.argv[1]
GTDBTK_DIR   = os.path.join(BATCH_DIR, "gtdbtk")
OUTPUT_FILE  = os.path.join(BATCH_DIR, "lineage_mapping.tsv")
REPO = Path(__file__).resolve().parents[2]
BASE_DIR = str(REPO)
BUSCO_DOWNLOADS = os.path.join(BASE_DIR, "resources")

if not os.path.isdir(GTDBTK_DIR):
    print(f"ERROR: GTDB-Tk results not found: {GTDBTK_DIR}")
    sys.exit(1)

# ── Load available BUSCO lineages ─────────────────────────────────────────────
def load_available_busco_lineages():
    busco_list_file = os.path.join(BUSCO_DOWNLOADS, "available_busco_lineages.txt")
    if os.path.exists(busco_list_file):
        with open(busco_list_file) as f:
            lineages = set(line.strip().replace('_odb12', '').lower() for line in f if line.strip())
        print(f"Loaded {len(lineages)} available BUSCO lineages")
        return lineages
    else:
        print(f"WARNING: {busco_list_file} not found — all lineages assumed available")
        return set()

# ── Load GTDB→NCBI mappings ───────────────────────────────────────────────────
def load_gtdb_to_ncbi_mappings():
    gtdb_dir = os.path.join(BUSCO_DOWNLOADS, "gtdb_mappings")
    mappings = {level: {} for level in ['genus', 'family', 'order', 'class', 'phylum']}
    for level in mappings:
        mapping_file = os.path.join(gtdb_dir, f"combined_{level}_mapping.tsv")
        if os.path.exists(mapping_file):
            df = pd.read_csv(mapping_file, sep='\t')
            gtdb_col, ncbi_col = f'gtdb_{level}', f'ncbi_{level}'
            for gtdb_taxon in df[gtdb_col].unique():
                best = df[df[gtdb_col] == gtdb_taxon].sort_values('count', ascending=False).iloc[0][ncbi_col]
                mappings[level][gtdb_taxon.lower()] = best.lower()
            print(f"Loaded {len(mappings[level])} GTDB→NCBI {level} mappings")
        else:
            print(f"WARNING: {mapping_file} not found")
    return mappings

AVAILABLE_BUSCO    = load_available_busco_lineages()
GTDB_TO_NCBI_MAPS  = load_gtdb_to_ncbi_mappings()

# ── Taxonomy parsing and BUSCO mapping ───────────────────────────────────────
def parse_gtdb_taxonomy(taxonomy_string):
    levels = {}
    for item in taxonomy_string.split(';'):
        item = item.strip()
        if item.startswith('d__'):   levels['domain'] = item[3:]
        elif item.startswith('p__'): levels['phylum'] = item[3:]
        elif item.startswith('c__'): levels['class']  = item[3:]
        elif item.startswith('o__'): levels['order']  = item[3:]
        elif item.startswith('f__'): levels['family'] = item[3:]
        elif item.startswith('g__'): levels['genus']  = item[3:]
    return levels

def map_to_busco_lineage(taxonomy_levels):
    def clean(name):
        return re.sub(r'_[a-z]$', '', name.lower().replace(' ', '_'))

    def available(name):
        return (not AVAILABLE_BUSCO) or (name.lower() in AVAILABLE_BUSCO)

    def try_level(level, taxon):
        if not taxon:
            return None
        c = clean(taxon)
        if c and available(c):
            return f"{c}_odb12", level
        if c in GTDB_TO_NCBI_MAPS.get(level, {}):
            ncbi = GTDB_TO_NCBI_MAPS[level][c]
            if available(ncbi):
                return f"{ncbi}_odb12", f"{level}_gtdb_to_ncbi"
        return None

    for level in ['genus', 'family', 'order', 'class', 'phylum']:
        if taxonomy_levels.get(level):
            result = try_level(level, taxonomy_levels[level])
            if result:
                return result

    domain = taxonomy_levels.get('domain', '').lower()
    if domain == 'archaea':
        return "archaea_odb12", "domain_fallback"
    return "bacteria_odb12", "domain_fallback"

# ── Load batch GTDB-Tk results ────────────────────────────────────────────────
print(f"\n{'='*40}")
print(f"Mapping GTDB taxonomy to BUSCO lineages (batch)")
print(f"GTDB-Tk dir: {GTDBTK_DIR}")
print(f"{'='*40}\n")

results = []
for fname, domain in [("gtdbtk.bac120.summary.tsv", "bac"), ("gtdbtk.ar53.summary.tsv", "arc")]:
    fpath = os.path.join(GTDBTK_DIR, fname)
    if os.path.exists(fpath):
        df = pd.read_csv(fpath, sep='\t')
        print(f"Reading {domain} classifications: {len(df)} genomes")
        for _, row in df.iterrows():
            genome   = str(row['user_genome']).replace('_assembly', '')
            taxonomy = str(row['classification'])
            levels   = parse_gtdb_taxonomy(taxonomy)
            busco_lineage, lineage_level = map_to_busco_lineage(levels)
            results.append({
                'genome_id':     genome,
                'gtdb_taxonomy': taxonomy,
                'busco_lineage': busco_lineage,
                'lineage_level': lineage_level,
            })

if not results:
    print("ERROR: No GTDB-Tk results found!")
    sys.exit(1)

out_df = pd.DataFrame(results)
out_df.to_csv(OUTPUT_FILE, sep='\t', index=False)

print(f"\nLineage mapping written: {OUTPUT_FILE}")
print(f"Total genomes: {len(out_df)}")
print(f"\nLineage level distribution:")
print(out_df['lineage_level'].value_counts().to_string())
print(f"\nUnique BUSCO lineages ({out_df['busco_lineage'].nunique()}):")
for l in sorted(out_df['busco_lineage'].unique()):
    print(f"  {l}")

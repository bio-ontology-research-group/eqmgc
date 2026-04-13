#!/usr/bin/env python3
"""Generate iTOL annotation files for the EQMGC representative phylogeny.

Outputs (in results/phylogeny/iqtree/):
  itol_phylum_colors.txt   — colored strip by phylum
  itol_novelty.txt         — novel vs known species strip
  itol_novelty_symbols.txt — novel vs known species symbols

Usage: python3 generate_itol_annotations.py
"""

import csv
import os

BASE_DIR    = os.environ['BASE_DIR']
ALL_QC      = os.path.join(BASE_DIR, "data", "all_qc_results.tsv")
WDBCSV      = os.path.join(BASE_DIR, "results/drep/data_tables/Wdb.csv")
OUT_DIR     = os.path.join(BASE_DIR, "results/phylogeny/iqtree")

# Phylum → color
PHYLUM_COLORS = {
    "Pseudomonadota":   "#7B68C8",  # Venus Violet    (289 genomes)
    "Bacillota":        "#1F6B2A",  # Thuja Green     (287 genomes)
    "Actinomycetota":   "#5C1A42",  # Plum Purple     (49 genomes)
    "Bacteroidota":     "#1E1650",  # Russian Violet  (15 genomes)
    "Verrucomicrobiota":"#B07090",  # Purple Starburst (5 genomes)
    "Spirochaetota":    "#0A3A0A",  # Tides of Darkness (2 genomes)
}

QUALITY_COLORS = {
    "HQ": "#2CA02C",
    "NC": "#FF7F0E",
    "MQ": "#1F77B4",
    "LQ": "#AAAAAA",
}

# ── Load 167 representative genome IDs ───────────────────────────────────────
reps = set()
with open(WDBCSV) as f:
    for row in csv.DictReader(f):
        name = row["genome"].replace(".fa", "").replace("_assembly", "")
        reps.add(name)

print(f"Representatives: {len(reps)}")

# ── Load all_qc_results.tsv ──────────────────────────────────────────────────
genomes = {}
with open(ALL_QC) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        gid = row["genome_id"].strip()
        if gid not in reps:
            continue
        tax = row["gtdb_taxonomy"].strip()
        phylum = "Unknown"
        for part in tax.split(";"):
            if part.strip().startswith("p__"):
                phylum = part.strip()[3:]
                break
        genomes[gid] = {
            "phylum":   phylum,
            "quality":  row["quality_tier"].strip(),
            "batch":    row["batch"].strip(),
            "gtdb_taxonomy": tax,
        }

print(f"Matched to all_qc_results.tsv: {len(genomes)}")

# ── 1. Phylum color strip ─────────────────────────────────────────────────────
with open(os.path.join(OUT_DIR, "itol_phylum_colors.txt"), "w") as f:
    f.write("DATASET_COLORSTRIP\n")
    f.write("SEPARATOR TAB\n")
    f.write("DATASET_LABEL\tPhylum\n")
    f.write("COLOR\t#aaaaaa\n")
    f.write("LEGEND_TITLE\tPhylum\n")
    f.write("LEGEND_SHAPES\t" + "\t".join(["1"] * len(PHYLUM_COLORS)) + "\n")
    f.write("LEGEND_COLORS\t" + "\t".join(PHYLUM_COLORS.values()) + "\n")
    f.write("LEGEND_LABELS\t" + "\t".join(PHYLUM_COLORS.keys()) + "\n")
    f.write("DATA\n")
    for gid, info in genomes.items():
        color = PHYLUM_COLORS.get(info["phylum"], "#CCCCCC")
        f.write(f"{gid}\t{color}\t{info['phylum']}\n")

# ── 2. Novel / Known color strip ─────────────────────────────────────────────
NOVELTY_COLORS = {
    "Novel": "#B2182B",   # deep red
    "Known": "#4D9221",   # deep green
}

with open(os.path.join(OUT_DIR, "itol_novelty.txt"), "w") as f:
    f.write("DATASET_COLORSTRIP\n")
    f.write("SEPARATOR TAB\n")
    f.write("DATASET_LABEL\tNovelty\n")
    f.write("COLOR\t#aaaaaa\n")
    f.write("LEGEND_TITLE\tSpecies novelty\n")
    f.write("LEGEND_SHAPES\t1\t1\n")
    f.write("LEGEND_COLORS\t#B2182B\t#4D9221\n")
    f.write("LEGEND_LABELS\tNovel\tKnown\n")
    f.write("DATA\n")
    for gid, info in genomes.items():
        # Novel = species field is empty (ends with 's__' or 's__ ')
        tax = info["gtdb_taxonomy"]
        species = ""
        for part in tax.split(";"):
            if part.strip().startswith("s__"):
                species = part.strip()[3:].strip()
                break
        novelty = "Novel" if species == "" else "Known"
        color = NOVELTY_COLORS[novelty]
        f.write(f"{gid}\t{color}\t{novelty}\n")

# ── 3. Novelty symbols (Novel=circle #4393C3, Known=circle #D6604D) ──────────
with open(os.path.join(OUT_DIR, "itol_novelty_symbols.txt"), "w") as f:
    f.write("DATASET_SYMBOL\n")
    f.write("SEPARATOR TAB\n")
    f.write("DATASET_LABEL\tNovelty\n")
    f.write("COLOR\t#aaaaaa\n")
    f.write("LEGEND_TITLE\tSpecies novelty\n")
    f.write("LEGEND_SHAPES\t1\t1\n")
    f.write("LEGEND_COLORS\t#4393C3\t#D6604D\n")
    f.write("LEGEND_LABELS\tNovel\tKnown\n")
    f.write("DATA\n")
    for gid, info in genomes.items():
        tax = info["gtdb_taxonomy"]
        species = ""
        for part in tax.split(";"):
            if part.strip().startswith("s__"):
                species = part.strip()[3:].strip()
                break
        if species == "":
            color = "#4393C3"  # blue = novel
        else:
            color = "#D6604D"  # red-orange = known
        f.write(f"{gid}\t1\t10\t{color}\t1\t1\n")

print(f"\nFiles written to {OUT_DIR}:")
print("  itol_phylum_colors.txt")
print("  itol_novelty.txt")
print("  itol_novelty_symbols.txt")
print("\nUpload each file to iTOL via: tree page → '+' button → 'Upload annotation file'")

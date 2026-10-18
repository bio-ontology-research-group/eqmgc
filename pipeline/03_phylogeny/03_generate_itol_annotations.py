#!/usr/bin/env python3
"""Generate iTOL annotation files for the RAK-PR representative phylogeny.

Outputs (in results/phylogeny/iqtree/), numbered in iTOL upload order (inner → outer):
  01_itol_phylum.txt                        — color strip, phylum (Tableau-10 palette)
  02_itol_class_refined.txt                 — thin sub-strip, class within Pseudomonadota + Bacillota
  03_itol_cultivation_novelty_symbols.txt   — tip symbols, shape=cultivation, fill=novelty
  04_itol_pangenome_status.txt              — outer color strip, pangenome readiness (singleton/pair/graph)

Design: one visual encoding per field so they don't compete:
  phylum   → vivid color strip (primary biological dimension)
  class    → thin color strip in same hue family (sub-resolution within Pseudomonadota)
  habitat  → color strip with earth tones (secondary, contextual)
  track    → tip symbol SHAPE (1 dim doubled with the next)
  novelty  → tip symbol FILL COLOR (combined with shape into one symbol per tip)
  size     → grayscale bar chart (quantitative, no color clash)

Usage (run from the repo root):
  python3 pipeline/03_phylogeny/03_generate_itol_annotations.py
"""

import csv
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BASE_DIR  = str(REPO)
CATALOGUE = os.path.join(BASE_DIR, "catalogue.tsv")
WDB       = os.path.join(BASE_DIR, "results/drep/data_tables/Wdb.csv")
CDB       = os.path.join(BASE_DIR, "results/drep/data_tables/Cdb.csv")
META_FILES = [
    os.path.join(BASE_DIR, "data/metadata/metadata_enrichments.tsv"),
    os.path.join(BASE_DIR, "data/metadata/metadata_isolates.tsv"),
    os.path.join(BASE_DIR, "data/metadata/metadata_thermophilic.tsv"),
]
TREE_PATH = os.path.join(BASE_DIR, "results/phylogeny/iqtree/eqmgc_reps.treefile")
OUT_DIR   = os.path.join(BASE_DIR, "results/phylogeny/iqtree")

# D-series → host culture (D-series were the FIRST sequencing batch, later mapped to cultures)
DSERIES_HOST = {
    "D1":  "Ht-30", "D3":  "Ht-29", "D8":  "MO-1",  "D9":  "MO-2",  "D10": "C-7",
    "D11": "C-14",  "D13": "C-9",   "D14": "C-23",  "D15": "C-10",  "D16": "C-28",
    "D21": "Ht-31", "D23": "CO-5",  "D25": "C-2",   "D26": "Hp-16", "D30": "NaB-1",
}

PHYLUM_COLORS = {
    "Pseudomonadota":    "#3155A4",  # deep blue (user's anchor colour)
    "Bacillota":         "#B85450",  # brick red (user's anchor colour)
    "Actinomycetota":    "#8B9942",  # olive green
    "Bacteroidota":      "#7B5EA8",  # royal purple
    "Verrucomicrobiota": "#A6738A",  # muted mauve (singleton)
    "Spirochaetota":     "#D4A02C",  # mustard gold (singleton)
}

# Class refinement: pale/deep extremes of parent-phylum hue → clear lightness gradient.
CLASS_COLORS = {
    # Pseudomonadota: pale blue ↔ deep navy
    "Alphaproteobacteria": "#A6BCE0",
    "Gammaproteobacteria": "#162A55",
    # Bacillota: pale coral ↔ deep maroon
    "Bacilli":             "#E0998F",
    "Clostridia":          "#5E1F1A",
}
CLASS_NEUTRAL_GRAY = "#F5F5F5"  # near-white; recedes

HABITAT_COLORS = {  # retained for future use; not written to outputs in the paper figure
    "saline pan":    "#D4C5A8",
    "desert oasis":  "#B49B7A",
    "aeolian lake":  "#8FB3C9",
    "soil biocrust": "#7A5A4A",
    "dune":          "#D9B77A",
}

# Pangenome readiness — sequential gray → muted teal that matches the phylum tonal envelope,
# so it integrates with the palette while still reading as the focal "ready" signal.
PANGENOME_TIERS = (  # (label, color, min_cluster_size_inclusive, max_cluster_size_inclusive)
    ("Singleton (1 genome)",         "#EEEEEE", 1, 1),
    ("Pair (2 genomes)",             "#BBBBBB", 2, 2),
    ("Pangenome graph (≥3 genomes)", "#2E8B86", 3, 10_000),
)

TRACK_SHAPE = {  # iTOL DATASET_SYMBOL shape codes
    "enrichment":   "2",   # circle
    "isolate":      "1",   # rectangle
    "thermophilic": "3",   # star
}
# catalogue.tsv labels the thermophilic track as `soil` (soil-derived isolates cultured at high temp).
# Normalize to `thermophilic` for figure/legend consistency with the paper narrative.
BATCH_NORMALIZE = {"soil": "thermophilic"}

# Spotlight palette: novel species pop, known species recede. No red-vs-green semantic.
NOVELTY_FILL = {
    "novel": "#D81B60",  # vivid magenta — the catalogue's contribution
    "known": "#9E9E9E",  # neutral grey — context
}


def extract_leaves(tree_path):
    with open(tree_path) as f:
        return re.findall(r"[(,]([A-Za-z][A-Za-z0-9._-]*):", f.read())


def load_catalogue(path):
    out = {}
    with open(path) as f:
        for row in csv.DictReader(f, delimiter="\t"):
            out[row["genome_id"]] = row
    return out


def load_metadata():
    out = {}
    for p in META_FILES:
        with open(p) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                out[row["sample_name"]] = row
    return out


def load_cluster_sizes():
    cluster_counts = Counter()
    with open(CDB) as f:
        for row in csv.DictReader(f):
            cluster_counts[row["secondary_cluster"]] += 1
    sizes_by_filename = {}
    with open(WDB) as f:
        for row in csv.DictReader(f):
            sizes_by_filename[row["genome"]] = cluster_counts[row["cluster"]]
    return sizes_by_filename


def parse_tax(tax_str):
    parts = {}
    for chunk in tax_str.split(";"):
        chunk = chunk.strip()
        if len(chunk) >= 3 and chunk[1:3] == "__":
            parts[chunk[0]] = chunk[3:].strip()
    return parts.get("p", ""), parts.get("c", ""), parts.get("s", "")


def parse_env_label(env_str):
    m = re.match(r"^([^\[]+?)\s*(?:\[[^\]]*\])?$", (env_str or "").strip())
    return m.group(1).strip() if m else (env_str or "").strip()


def candidate_catalogue_keys(leaf):
    base = leaf.replace("_assembly", "")
    return [base, base + ".1"]


def resolve_meta(source_sample, meta):
    if source_sample in meta:
        return meta[source_sample]
    m = re.match(r"^(D\d+)(?:_(?:ont|pb))?$", source_sample)
    if m:
        host = DSERIES_HOST.get(m.group(1))
        if host and host in meta:
            return meta[host]
    return None


def build_data(leaves, cat, meta, sizes):
    data = {}
    miss_cat, miss_meta = [], []
    for leaf in leaves:
        crow = None
        for cand in candidate_catalogue_keys(leaf):
            if cand in cat:
                crow = cat[cand]
                break
        if not crow:
            miss_cat.append(leaf)
            continue
        phylum, cls, species = parse_tax(crow["gtdb_taxonomy"])
        mrow = resolve_meta(crow["source_sample"], meta)
        if not mrow:
            miss_meta.append((leaf, crow["source_sample"]))
        habitat = parse_env_label(mrow["env_local_scale"]) if mrow else ""
        size = sizes.get(leaf + ".fa", 1)
        track = BATCH_NORMALIZE.get(crow["batch"], crow["batch"])
        data[leaf] = {
            "phylum":       phylum,
            "class":        cls,
            "habitat":      habitat,
            "track":        track,
            "novelty":      "novel" if not species else "known",
            "cluster_size": size,
        }
    return data, miss_cat, miss_meta


def write_phylum(data):
    p = os.path.join(OUT_DIR, "01_itol_phylum.txt")
    with open(p, "w") as f:
        f.write("DATASET_COLORSTRIP\nSEPARATOR TAB\nDATASET_LABEL\tPhylum\nCOLOR\t#aaaaaa\n")
        f.write("STRIP_WIDTH\t25\n")
        f.write("LEGEND_TITLE\tPhylum\n")
        f.write("LEGEND_SHAPES\t" + "\t".join(["1"] * len(PHYLUM_COLORS)) + "\n")
        f.write("LEGEND_COLORS\t" + "\t".join(PHYLUM_COLORS.values()) + "\n")
        f.write("LEGEND_LABELS\t" + "\t".join(PHYLUM_COLORS.keys()) + "\n")
        f.write("DATA\n")
        for leaf, d in data.items():
            color = PHYLUM_COLORS.get(d["phylum"], "#CCCCCC")
            f.write(f"{leaf}\t{color}\t{d['phylum']}\n")
    print(f"  wrote {p}")


def write_class(data):
    p = os.path.join(OUT_DIR, "02_itol_class_refined.txt")
    classes_present = sorted({d["class"] for d in data.values() if d["class"] in CLASS_COLORS})
    labels = classes_present + ["other phyla"]
    colors = [CLASS_COLORS[c] for c in classes_present] + [CLASS_NEUTRAL_GRAY]
    with open(p, "w") as f:
        f.write("DATASET_COLORSTRIP\nSEPARATOR TAB\nDATASET_LABEL\tClass (refined)\nCOLOR\t#aaaaaa\n")
        f.write("STRIP_WIDTH\t18\n")
        f.write("LEGEND_TITLE\tClass (Pseudomonadota + Bacillota)\n")
        f.write("LEGEND_SHAPES\t" + "\t".join(["1"] * len(labels)) + "\n")
        f.write("LEGEND_COLORS\t" + "\t".join(colors) + "\n")
        f.write("LEGEND_LABELS\t" + "\t".join(labels) + "\n")
        f.write("DATA\n")
        for leaf, d in data.items():
            if d["class"] in CLASS_COLORS:
                color = CLASS_COLORS[d["class"]]
                label = d["class"]
            else:
                color, label = CLASS_NEUTRAL_GRAY, ""
            f.write(f"{leaf}\t{color}\t{label}\n")
    print(f"  wrote {p}")


def write_symbols(data):
    p = os.path.join(OUT_DIR, "03_itol_cultivation_novelty_symbols.txt")
    with open(p, "w") as f:
        f.write("DATASET_SYMBOL\nSEPARATOR TAB\nDATASET_LABEL\tCultivation + novelty\nCOLOR\t#aaaaaa\n")
        f.write("MAXIMUM_SIZE\t11\n")
        f.write("LEGEND_TITLE\tCultivation (shape) + GTDB species (color)\n")
        f.write(f"LEGEND_SHAPES\t{TRACK_SHAPE['enrichment']}\t{TRACK_SHAPE['isolate']}\t{TRACK_SHAPE['thermophilic']}\t2\t2\n")
        f.write(f"LEGEND_COLORS\t#555555\t#555555\t#555555\t{NOVELTY_FILL['novel']}\t{NOVELTY_FILL['known']}\n")
        f.write("LEGEND_LABELS\tenrichment (circle)\tisolate (rectangle)\tthermophilic (star)\tno GTDB species (magenta)\tGTDB species (grey)\n")
        f.write("DATA\n")
        # iTOL DATASET_SYMBOL row: ID  SYMBOL  SIZE  COLOR  FILL  POSITION
        for leaf, d in data.items():
            shape = TRACK_SHAPE.get(d["track"], "1")
            color = NOVELTY_FILL.get(d["novelty"], "#888888")
            f.write(f"{leaf}\t{shape}\t11\t{color}\t1\t1\n")
    print(f"  wrote {p}")


def _pangenome_tier(size):
    for label, color, lo, hi in PANGENOME_TIERS:
        if lo <= size <= hi:
            return label, color
    return "unknown", "#000000"


def write_pangenome_status(data):
    p = os.path.join(OUT_DIR, "04_itol_pangenome_status.txt")
    labels = [t[0] for t in PANGENOME_TIERS]
    colors = [t[1] for t in PANGENOME_TIERS]
    with open(p, "w") as f:
        f.write("DATASET_COLORSTRIP\nSEPARATOR TAB\nDATASET_LABEL\tPangenome status\nCOLOR\t#2E8B86\n")
        f.write("STRIP_WIDTH\t18\n")
        f.write("LEGEND_TITLE\tPangenome status\n")
        f.write("LEGEND_SHAPES\t" + "\t".join(["1"] * len(labels)) + "\n")
        f.write("LEGEND_COLORS\t" + "\t".join(colors) + "\n")
        f.write("LEGEND_LABELS\t" + "\t".join(labels) + "\n")
        f.write("DATA\n")
        for leaf, d in data.items():
            label, color = _pangenome_tier(d["cluster_size"])
            f.write(f"{leaf}\t{color}\t{label}\n")
    print(f"  wrote {p}")


def cleanup_obsolete():
    obsolete = (
        "itol_novelty.txt", "itol_novelty_symbols.txt",
        "itol_class_within_pseudomonadota.txt",
        # un-numbered legacy variants
        "itol_phylum_colors.txt", "itol_class_refined.txt", "itol_habitat.txt",
        "itol_cultivation_novelty_symbols.txt", "itol_cluster_size.txt",
        # paper figure removed habitat + raw cluster-size bars in favour of pangenome strip
        "03_itol_habitat.txt", "05_itol_cluster_size.txt",
        "04_itol_cultivation_novelty_symbols.txt",
    )
    for old in obsolete:
        path = os.path.join(OUT_DIR, old)
        if os.path.exists(path):
            os.remove(path)
            print(f"  removed obsolete {path}")


def main():
    leaves = extract_leaves(TREE_PATH)
    if len(leaves) != 171:
        print(f"warning: expected 171 leaves, got {len(leaves)}", file=sys.stderr)

    cat   = load_catalogue(CATALOGUE)
    meta  = load_metadata()
    sizes = load_cluster_sizes()

    data, miss_cat, miss_meta = build_data(leaves, cat, meta, sizes)
    print(f"enriched: {len(data)}/{len(leaves)}")
    if miss_cat:
        print(f"  unmatched catalogue ({len(miss_cat)}): {miss_cat[:10]}")
    if miss_meta:
        print(f"  unmatched metadata ({len(miss_meta)}): {miss_meta[:10]}")

    print("phyla:    ", dict(Counter(d['phylum'] for d in data.values())))
    print("classes (Pseudomonadota):", dict(Counter(d['class'] for d in data.values() if d['phylum']=='Pseudomonadota')))
    print("tracks:   ", dict(Counter(d['track'] for d in data.values())))
    print("habitats: ", dict(Counter(d['habitat'] for d in data.values())))
    print("novelty:  ", dict(Counter(d['novelty'] for d in data.values())))
    sc = Counter(d['cluster_size'] for d in data.values())
    print("cluster sizes:", {k: sc[k] for k in sorted(sc)})

    os.makedirs(OUT_DIR, exist_ok=True)
    write_phylum(data)
    write_class(data)
    write_symbols(data)
    write_pangenome_status(data)
    cleanup_obsolete()

    print(f"\nFiles in {OUT_DIR} (upload in this order — iTOL stacks rings by upload order, inner → outer):")
    print("  01_itol_phylum.txt                          (innermost ring)")
    print("  02_itol_class_refined.txt                   (thin sub-resolution strip)")
    print("  03_itol_cultivation_novelty_symbols.txt     (tip symbols)")
    print("  04_itol_pangenome_status.txt                (outermost — the paper's headline)")
    print("\nUpload each via iTOL tree page → '+' → Upload annotation file, in numeric order.")
    print("(Delete or 'Replace' any older datasets from the iTOL Datasets panel first.)")


if __name__ == "__main__":
    main()

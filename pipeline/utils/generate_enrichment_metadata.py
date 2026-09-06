#!/usr/bin/env python3
"""
Generate data/metadata/metadata_enrichments.tsv
One row per unique enrichment BioSample (123 rows).

Run from the repo root:
    python3 pipeline/utils/generate_enrichment_metadata.py
"""

import csv
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BASE_DIR     = str(REPO)
CULTURE_COND = os.path.join(BASE_DIR, "data/metadata/culture_conditions.tsv")
ENV_SAMPLES  = os.path.join(BASE_DIR, "data/metadata/env_samples.tsv")
OUTPUT       = os.path.join(BASE_DIR, "data/metadata/metadata_enrichments.tsv")

FIELDNAMES = [
    "sample_name", "organism", "strain", "collection_date",
    "geo_loc_name", "lat_lon", "isolation_source",
    "env_sample_name", "enrichment_name",
    "env_broad_scale", "env_local_scale", "env_medium",
    "culture_medium", "culture_medium_term",
    "derived_from", "note",
]

# ── Source code → env_sample_id ──────────────────────────────────────────────
SITE60_SOURCES  = {"A", "M", "R", "R/G", "Gs", "Gm"}
SITE41_SOURCES  = {"SSe", "SSo"}
CONC_RE         = re.compile(r'^\d+(/\d+)?$')

def parse_env_sample(enrichment_name: str) -> object:
    parts = enrichment_name.strip().split("-")
    for token in reversed(parts):
        token = token.strip()
        if CONC_RE.match(token) and "/" in token and token != "R/G":
            continue
        if token in SITE60_SOURCES:
            return f"60-{token}"
        if token in SITE41_SOURCES:
            return f"41-{token}"
    return None

# ── Organism from env_sample material ────────────────────────────────────────
MATERIAL_ORGANISM = {
    "60-A":   "freshwater metagenome",
    "60-M":   "mud metagenome",
    "60-R":   "biofilm metagenome",
    "60-R/G": "biofilm metagenome",
    "60-Gs":  "biofilm metagenome",
    "60-Gm":  "biofilm metagenome",
    "41-SSe": "sediment metagenome",
    "41-SSo": "soil metagenome",
}

MATERIAL_ISOSOURCE = {
    "60-A":   ("surface water",    "desert oasis"),
    "60-M":   ("mud",              "desert oasis"),
    "60-R":   ("biofilm",          "desert oasis"),
    "60-R/G": ("biofilm",          "desert oasis"),
    "60-Gs":  ("biofilm",          "desert oasis"),
    "60-Gm":  ("biofilm",          "desert oasis"),
    "41-SSe": ("saline sediment",  "saline pan"),
    "41-SSo": ("saline soil",      "saline pan"),
}

# ── Load env_samples ──────────────────────────────────────────────────────────
env_samples: dict = {}
with open(ENV_SAMPLES) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        env_samples[row["sample_id"]] = row

# ── Load culture_conditions (enrichments only) ────────────────────────────────
# Group by enrichment_name; track all culture IDs and their media
groups: dict = defaultdict(list)  # ename → [(sample_id, medium)]
with open(CULTURE_COND) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        if row["type"] == "enrichment" and row["enrichment_name"]:
            groups[row["enrichment_name"]].append((row["sample_id"], row["medium"]))

# ── Build one row per unique enrichment_name ──────────────────────────────────
rows = []
for ename, samples in sorted(groups.items()):
    # Primary culture: prefer non-D sample
    non_d = [(sid, med) for sid, med in samples if not sid.startswith("D")]
    primary_sid, medium = non_d[0] if non_d else samples[0]

    # Special case: D3 → register as Ht-29
    if primary_sid == "D3":
        sample_name = "Ht-29"
    else:
        sample_name = primary_sid

    env_sample_id = parse_env_sample(ename)
    env_row       = env_samples.get(env_sample_id, {}) if env_sample_id else {}

    organism         = MATERIAL_ORGANISM.get(env_sample_id, "metagenome")
    mat, hab         = MATERIAL_ISOSOURCE.get(env_sample_id, ("", "Rub' al Khali"))
    isolation_source = (f"enrichment culture from {mat}, {hab}, Rub' al Khali"
                        if mat else "enrichment culture, Rub' al Khali")

    def fmt(free, term):
        return f"{free} [{term}]" if free and term else ""

    rows.append({
        "sample_name":        sample_name,
        "organism":           organism,
        "strain":             "",
        "collection_date":    env_row.get("collection_date", ""),
        "geo_loc_name":       env_row.get("geo_loc_name", ""),
        "lat_lon":            env_row.get("lat_lon", ""),
        "isolation_source":   isolation_source,
        "env_sample_name":    env_sample_id or "",
        "enrichment_name":    ename,
        "env_broad_scale":    fmt(env_row.get("env_broad_scale",""), env_row.get("env_broad_scale_term","")),
        "env_local_scale":    fmt(env_row.get("env_local_scale",""), env_row.get("env_local_scale_term","")),
        "env_medium":         fmt(env_row.get("env_medium",""), env_row.get("env_medium_term","")),
        "culture_medium":     medium,
        "culture_medium_term": "MICRO:0000067",
        "derived_from":       "",
        "note":               "",
    })

with open(OUTPUT, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=FIELDNAMES, delimiter="\t")
    writer.writeheader()
    writer.writerows(rows)

print(f"Written {len(rows)} rows → {OUTPUT}")

# Report rows missing env_sample
missing = [r for r in rows if not r["env_sample_name"]]
if missing:
    print(f"\nWARNING: {len(missing)} rows with no env_sample resolved:")
    for r in missing:
        print(f"  {r['sample_name']}: {r['enrichment_name']}")

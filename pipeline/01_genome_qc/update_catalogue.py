#!/usr/bin/env python3
"""
Final pipeline step — called after 07_combine_metrics.sh completes.

For a given genome_id:
  1. Read results/qc/{genome_id}/combined_quality_report.tsv
  2. Update inputs.tsv: running → qc_complete  (HQ/NC/MQ)
                        running → lq            (LQ)
  3. Append to results/all_qc_results.tsv (all genomes, pass or fail)
  4. If HQ/NC/MQ: append a new row to catalogue.tsv

Usage: python3 update_catalogue.py <genome_id>
"""

import csv
import os
import sys
import re

if len(sys.argv) < 2:
    print("ERROR: genome_id not provided")
    print("Usage: python3 update_catalogue.py <genome_id>")
    sys.exit(1)

GENOME_ID = sys.argv[1]

BASE_DIR = os.environ['BASE_DIR']
INPUTS     = os.path.join(BASE_DIR, "inputs.tsv")
CATALOGUE  = os.path.join(BASE_DIR, "catalogue.tsv")
ALL_QC     = os.path.join(BASE_DIR, "data", "all_qc_results.tsv")
QC_REPORT  = os.path.join(BASE_DIR, "results", "qc", GENOME_ID, "combined_quality_report.tsv")

# ── 1. Load combined_quality_report.tsv ──────────────────────────────────────
if not os.path.exists(QC_REPORT):
    print(f"ERROR: QC report not found: {QC_REPORT}")
    sys.exit(1)

with open(QC_REPORT) as f:
    rows = list(csv.DictReader(f, delimiter="\t"))

if not rows:
    print(f"ERROR: QC report is empty: {QC_REPORT}")
    sys.exit(1)

# There should be exactly one row per genome_id (single-genome pipeline)
row = rows[0]
quality_tier     = row["quality_tier"].strip()
completeness     = row["checkm2_completeness"].strip()
contamination    = row["checkm2_contamination"].strip()
busco_complete   = row.get("busco_complete", "")
busco_duplicated = row.get("busco_duplicated", "")
taxonomy         = row.get("gtdb_taxonomy", "").strip()

passing = quality_tier in ("HQ", "NC", "MQ")
new_status = "qc_complete" if passing else "lq"

print(f"Genome:  {GENOME_ID}")
print(f"Quality: {quality_tier}  (completeness={completeness}, contamination={contamination})")
print(f"Status:  running → {new_status}")

# ── 2. Load inputs.tsv to get genome_path and batch ──────────────────────────
genome_path = ""
batch = ""
with open(INPUTS) as f:
    for line in f:
        parts = line.rstrip("\n").split("\t")
        if parts[0] == GENOME_ID:
            genome_path = parts[1]
            batch = parts[2]
            break

if not genome_path:
    print(f"ERROR: {GENOME_ID} not found in inputs.tsv")
    sys.exit(1)

# ── 3. Update inputs.tsv: running → new_status ───────────────────────────────
with open(INPUTS) as f:
    content = f.read()

# Replace only the exact row for this genome_id (tab-delimited, status is last field)
pattern = re.compile(
    r'^(' + re.escape(GENOME_ID) + r'\t[^\t]+\t[^\t]+\t)running$',
    re.MULTILINE
)
new_content, n = pattern.subn(r'\g<1>' + new_status, content)

if n == 0:
    print(f"WARNING: No running entry found for {GENOME_ID} in inputs.tsv (already updated?)")
else:
    with open(INPUTS, "w") as f:
        f.write(new_content)
    print(f"inputs.tsv updated: {GENOME_ID} → {new_status}")

# ── 4. Append to all_qc_results.tsv (every genome, regardless of quality) ────
ALL_QC_FIELDS = ["genome_id","batch","genome_path","completeness","contamination",
                 "busco_complete","busco_duplicated","has_16S","has_23S","has_5S",
                 "n_trnas","taxonomy","quality_tier"]

write_header = not os.path.exists(ALL_QC) or os.path.getsize(ALL_QC) == 0

# Check if already recorded (idempotent)
already_recorded = False
if os.path.exists(ALL_QC):
    with open(ALL_QC) as f:
        already_recorded = any(line.split("\t")[0] == GENOME_ID for line in f)

if already_recorded:
    print(f"all_qc_results.tsv: {GENOME_ID} already recorded — skipping")
else:
    all_qc_row = {
        "genome_id":       GENOME_ID,
        "batch":           batch,
        "genome_path":     genome_path,
        "completeness":    completeness,
        "contamination":   contamination,
        "busco_complete":  row.get("busco_complete", ""),
        "busco_duplicated":row.get("busco_duplicated", ""),
        "has_16S":         row.get("has_16S", ""),
        "has_23S":         row.get("has_23S", ""),
        "has_5S":          row.get("has_5S", ""),
        "n_trnas":         row.get("n_trnas", ""),
        "taxonomy":        taxonomy,
        "quality_tier":    quality_tier,
    }
    os.makedirs(os.path.dirname(ALL_QC), exist_ok=True)
    with open(ALL_QC, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ALL_QC_FIELDS, delimiter="\t")
        if write_header:
            writer.writeheader()
        writer.writerow(all_qc_row)
    print(f"all_qc_results.tsv updated: {GENOME_ID} ({quality_tier})")

# ── 5. If passing, append to catalogue.tsv ───────────────────────────────────
if not passing:
    print(f"Not adding to catalogue (quality tier: {quality_tier})")
    sys.exit(0)

# Check if already in catalogue (idempotent re-runs)
with open(CATALOGUE) as f:
    existing = [line.split("\t")[0] for line in f]

if GENOME_ID in existing:
    print(f"Already in catalogue.tsv — skipping append")
    sys.exit(0)

# Derive source_sample and bin_id from genome_id
# Conventions:
#   enrichment/isolate bins:    {sample}.{bin_num}  → source_sample={sample}, bin_id={bin_num}
#   soil bins:                  {sample}.{bin_num}  → same
#   whole assemblies:           no dot (or _assembly stripped)
if "." in GENOME_ID:
    parts = GENOME_ID.rsplit(".", 1)
    source_sample = parts[0]
    bin_id = parts[1]
else:
    source_sample = GENOME_ID
    bin_id = ""

catalogue_row = {
    "genome_id":       GENOME_ID,
    "source_sample":   source_sample,
    "bin_id":          bin_id,
    "genome_path":     genome_path,
    "batch":           batch,
    "completeness":    completeness,
    "contamination":   contamination,
    "busco_complete":  busco_complete,
    "busco_duplicated":busco_duplicated,
    "taxonomy":        taxonomy,
    "quality_tier":    quality_tier,
    "status":          "qc_complete",
}

with open(CATALOGUE, "a", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["genome_id","source_sample","bin_id","genome_path","batch",
                    "completeness","contamination","busco_complete","busco_duplicated",
                    "taxonomy","quality_tier","status"],
        delimiter="\t"
    )
    writer.writerow(catalogue_row)

print(f"catalogue.tsv updated: {GENOME_ID} added ({quality_tier})")

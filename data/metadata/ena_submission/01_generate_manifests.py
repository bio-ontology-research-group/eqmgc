#!/usr/bin/env python3
"""
Generate one Webin-CLI manifest file per run from reads_runs.tsv.
Output: manifests/<run_alias>.manifest

Run after 00_upload_aspera.sh completes.
Run before 02_submit_webin.sh.
"""

import os
import csv

TSV = os.path.join(os.path.dirname(__file__), "reads_runs.tsv")
OUT_DIR = os.path.join(os.path.dirname(__file__), "manifests")
STUDY = "PRJEB111735"

os.makedirs(OUT_DIR, exist_ok=True)

PLATFORM_MAP = {
    "OXFORD_NANOPORE": "OXFORD_NANOPORE",
    "PACBIO_SMRT":     "PACBIO_SMRT",
}

n = 0
with open(TSV) as fh:
    reader = csv.DictReader(fh, delimiter="\t")
    for row in reader:
        run_alias    = row["run_alias"]
        ena_accession = row["ena_accession"]
        platform     = row["platform"]
        instrument   = row["instrument"]
        library_source = row["library_source"]
        library_kit  = row["library_kit"]
        fastq_path   = row["fastq_path"]

        filename = os.path.basename(fastq_path)

        manifest_lines = [
            f"STUDY\t{STUDY}",
            f"SAMPLE\t{ena_accession}",
            f"NAME\t{run_alias}",
            f"PLATFORM\t{platform}",
            f"INSTRUMENT\t{instrument}",
            f"LIBRARY_STRATEGY\tWGS",
            f"LIBRARY_SOURCE\t{library_source}",
            f"LIBRARY_SELECTION\tRANDOM",
            f"LIBRARY_CONSTRUCTION_PROTOCOL\t{library_kit}",
            f"FASTQ\t{filename}",
        ]

        manifest_path = os.path.join(OUT_DIR, f"{run_alias}.manifest")
        with open(manifest_path, "w") as mf:
            mf.write("\n".join(manifest_lines) + "\n")

        n += 1

print(f"Generated {n} manifest files in {OUT_DIR}/")

#!/usr/bin/env python3
"""
Generate one Webin-CLI manifest file per binned-metagenome assembly from mags.tsv.
Output: manifests/mags/<ASSEMBLYNAME>.manifest

Sibling of 05_generate_assembly_manifests.py — same format, mags.tsv as source.
Bin FASTAs must already be gzipped and present in bin_fastas/ (see prep_bin_fastas.py).

Run before 02_submit_webin.sh (genome context, manifests/mags or curated subset).
"""

import os
import csv

HERE      = os.path.dirname(os.path.abspath(__file__))
TSV       = os.path.join(HERE, "mags.tsv")
OUT_DIR   = os.path.join(HERE, "manifests", "mags")
FASTA_DIR = os.path.join(HERE, "bin_fastas")
STUDY     = "PRJEB111735"

os.makedirs(OUT_DIR, exist_ok=True)

n = 0
with open(TSV) as fh:
    reader = csv.DictReader(fh, delimiter="\t")
    for row in reader:
        # Strip trailing \r from CRLF-terminated values
        row = {k: (v.rstrip("\r") if isinstance(v, str) else v) for k, v in row.items()}
        assemblyname = row["ASSEMBLYNAME"]
        lines = [
            f"STUDY\t{STUDY}",
            f"SAMPLE\t{row['SAMPLE']}",
            f"ASSEMBLYNAME\t{assemblyname}",
            f"ASSEMBLY_TYPE\t{row['ASSEMBLY_TYPE']}",
            f"COVERAGE\t{row['COVERAGE']}",
            f"PROGRAM\t{row['PROGRAM']}",
            f"PLATFORM\t{row['PLATFORM']}",
            f"MOLECULETYPE\t{row['MOLECULETYPE']}",
            f"RUN_REF\t{row['RUN_REF']}",
            f"FASTA\t{os.path.join(FASTA_DIR, assemblyname + '.fa.gz')}",
        ]
        manifest_path = os.path.join(OUT_DIR, f"{assemblyname}.manifest")
        with open(manifest_path, "w") as mf:
            mf.write("\n".join(lines) + "\n")
        n += 1

print(f"Generated {n} bin manifest files in {OUT_DIR}/")

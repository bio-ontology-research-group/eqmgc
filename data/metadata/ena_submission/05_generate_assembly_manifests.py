#!/usr/bin/env python3
"""
Generate one Webin-CLI manifest file per primary assembly from assemblies.tsv.
Output: manifests/assemblies/<ASSEMBLYNAME>.manifest

Run before 02_submit_webin.sh (genome context).
"""

import os
import csv

TSV = os.path.join(os.path.dirname(__file__), "assemblies.tsv")
OUT_DIR = os.path.join(os.path.dirname(__file__), "manifests", "assemblies")
FASTA_DIR = os.path.join(os.path.dirname(__file__), "assembly_fastas")
STUDY = "PRJEB111735"

os.makedirs(OUT_DIR, exist_ok=True)

n = 0
with open(TSV) as fh:
    reader = csv.DictReader(fh, delimiter="\t")
    for row in reader:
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

print(f"Generated {n} manifest files in {OUT_DIR}/")

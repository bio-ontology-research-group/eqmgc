#!/usr/bin/env python3
"""
Convert GTDB taxonomy strings to NCBI-compatible organism names.

Strategy (applied in order):
  1. Majority vote (≥50%): most common NCBI organism name for genomes in the
     same GTDB species cluster, from bac120_metadata.tsv.
  2. Suffix stripping: GTDB appends _A/_B/_C etc. to genus/species to resolve
     polyphyletic groups. Strip the suffix and check if the clean name appears
     in the NCBI names for that GTDB cluster.
  3. Genus sp. fallback: if species is a GTDB placeholder (e.g. sp026790065)
     or cannot be resolved, return "{clean_genus} sp."
  4. "bacterium": if genus is also unresolved.

Requires:
  resources/gtdb_mappings/bac120_metadata.tsv
    — GTDB r226 metadata file with columns: gtdb_taxonomy, ncbi_organism_name
    — Available at: https://data.gtdb.ecogenomic.org/releases/release226/

Usage as a module:
    from pipeline.utils.gtdb_to_ncbi_organism import GtdbToNcbi
    converter = GtdbToNcbi(metadata_path)
    ncbi_name = converter.convert("d__Bacteria;...;g__Halomonas;s__Halomonas caseinilytica")

Usage as a script:
    python3 gtdb_to_ncbi_organism.py <input.tsv> <gtdb_col> [output.tsv]

    input.tsv must have a column with full GTDB taxonomy strings.
    Output adds a column 'ncbi_organism_name' next to the GTDB column.
"""

import csv
import os
import re
import sys
from collections import Counter


class GtdbToNcbi:
    def __init__(self, metadata_path: str):
        """Load bac120_metadata.tsv and build lookup tables."""
        if not os.path.exists(metadata_path):
            raise FileNotFoundError(f"bac120_metadata.tsv not found: {metadata_path}")

        self._counts: dict[str, Counter] = {}      # gtdb_species → Counter(ncbi_name)
        self._ncbi_set: dict[str, set] = {}         # gtdb_species → set of ncbi names (lowercase)

        with open(metadata_path) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                tax = row.get("gtdb_taxonomy", "")
                sp = self._parse_level(tax, "s__")
                if not sp:
                    continue
                ncbi = row.get("ncbi_organism_name", "").strip()
                if not ncbi:
                    continue
                self._counts.setdefault(sp, Counter())[ncbi] += 1
                self._ncbi_set.setdefault(sp, set()).add(ncbi.lower())

        print(f"Loaded {len(self._counts)} GTDB species clusters from metadata")

    # ── Public interface ──────────────────────────────────────────────────────

    def convert(self, gtdb_taxonomy: str) -> str:
        """Return NCBI-compatible organism name for a GTDB taxonomy string."""
        sp    = self._parse_level(gtdb_taxonomy, "s__")
        genus = self._parse_level(gtdb_taxonomy, "g__").split(";")[0]
        clean_genus = self._strip_suffix(genus)

        # No species assignment → genus sp. or bacterium
        if not sp:
            return f"{clean_genus} sp." if clean_genus else "bacterium"

        # 1. Majority vote ≥50%
        if sp in self._counts:
            top_name, top_count = self._counts[sp].most_common(1)[0]
            total = sum(self._counts[sp].values())
            if top_count / total >= 0.5:
                return top_name

        # 2. Strip GTDB suffix and check if clean name exists in NCBI set
        epithet = sp.split()[-1] if sp.split() else ""
        if self._is_placeholder(epithet):
            # Placeholder species (sp026790065) → genus sp.
            return f"{clean_genus} sp." if clean_genus else "bacterium"

        clean_sp = " ".join(self._strip_suffix(p) for p in sp.split())
        if sp in self._ncbi_set and clean_sp.lower() in self._ncbi_set[sp]:
            return clean_sp

        # 3. Genus sp. fallback
        if clean_genus:
            return f"{clean_genus} sp."

        # 4. Family bacterium fallback
        family = self._parse_level(gtdb_taxonomy, "f__").split(";")[0]
        clean_family = self._strip_suffix(family)
        if clean_family:
            return f"{clean_family} bacterium"

        return "bacterium"

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_level(taxonomy: str, prefix: str) -> str:
        for part in taxonomy.split(";"):
            part = part.strip()
            if part.startswith(prefix):
                return part[len(prefix):].strip()
        return ""

    @staticmethod
    def _strip_suffix(name: str) -> str:
        """Remove GTDB polyphyletic suffix: Bacillus_A → Bacillus."""
        return re.sub(r'_[A-Z]+$', '', name)

    @staticmethod
    def _is_placeholder(epithet: str) -> bool:
        """True for GTDB placeholder species like sp026790065."""
        return bool(re.match(r'sp\d+', epithet))


# ── CLI usage ─────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 gtdb_to_ncbi_organism.py <input.tsv> <gtdb_col> [output.tsv]")
        sys.exit(1)

    input_path  = sys.argv[1]
    gtdb_col    = sys.argv[2]
    output_path = sys.argv[3] if len(sys.argv) > 3 else input_path.replace(".tsv", "_ncbi.tsv")

    base_dir     = os.environ.get("BASE_DIR", "")
    metadata_path = os.path.join(base_dir, "resources", "gtdb_mappings", "bac120_metadata.tsv")

    converter = GtdbToNcbi(metadata_path)

    rows = []
    with open(input_path) as f:
        reader = csv.DictReader(f, delimiter="\t")
        fieldnames = reader.fieldnames
        if gtdb_col not in fieldnames:
            print(f"ERROR: column '{gtdb_col}' not found. Available: {fieldnames}")
            sys.exit(1)
        idx = fieldnames.index(gtdb_col)
        new_fields = fieldnames[:idx+1] + ["ncbi_organism_name"] + fieldnames[idx+1:]
        for row in reader:
            row["ncbi_organism_name"] = converter.convert(row[gtdb_col])
            rows.append(row)

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=new_fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Written {len(rows)} rows → {output_path}")


if __name__ == "__main__":
    main()

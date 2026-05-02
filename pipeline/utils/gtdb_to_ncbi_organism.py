#!/usr/bin/env python3
"""
Convert GTDB taxonomy strings to NCBI-compatible organism names and taxids.

Resolution hierarchy (applied in order):
  1. Named species (not a GTDB placeholder): majority-vote NCBI taxid/name for
     all genomes in the same GTDB species cluster (bac120_metadata).
  2. Genus sp.: look up NCBI taxid for the genus via "Genus sp." entries in
     bac120_metadata. The GTDB genus name is first passed through an optional
     genus_map (for explicit GTDB→NCBI renames such as Pararheinheimera →
     Rheinheimera), then the GTDB polyphyletic suffix is stripped
     (Bacillus_A → Bacillus).
  3. Family bacterium: when no genus taxid is found, look for a
     "Familyname bacterium" NCBI entry for the GTDB family.
  4. Fallback: taxid 1869227 ("Bacterium").

Requires:
  resources/gtdb_mappings/bac120_metadata.tsv
  — GTDB r226 metadata with columns:
      gtdb_taxonomy, ncbi_organism_name, ncbi_species_taxid

Usage as a module:
    from pipeline.utils.gtdb_to_ncbi_organism import GtdbToNcbi
    converter = GtdbToNcbi(metadata_path)
    taxid, name = converter.resolve("d__Bacteria;...;g__Halomonas;s__Halomonas sp012345678")
    name = converter.convert("d__Bacteria;...;g__Halomonas;s__Halomonas caseinilytica")

Usage as a script:
    python3 gtdb_to_ncbi_organism.py <input.tsv> <gtdb_col> [output.tsv]

    input.tsv must have a column with full GTDB taxonomy strings.
    Output adds columns 'ncbi_taxid' and 'ncbi_organism_name' next to the
    GTDB column.
"""

import csv
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Optional

FALLBACK_TAXID = "1869227"
FALLBACK_NAME  = "Bacterium"


class GtdbToNcbi:
    def __init__(
        self,
        metadata_path: str,
        genus_map: Optional[dict] = None,
    ):
        """
        Load bac120_metadata.tsv and build lookup tables.

        Parameters
        ----------
        metadata_path : str
            Path to bac120_metadata.tsv (GTDB r226 or compatible).
        genus_map : dict, optional
            Explicit GTDB genus → NCBI genus overrides for cases where GTDB
            renamed a genus entirely (e.g. {"Pararheinheimera": "Rheinheimera"}).
            Suffix-stripping is applied automatically and does not need to be
            listed here.
        """
        if not os.path.exists(metadata_path):
            raise FileNotFoundError(f"bac120_metadata.tsv not found: {metadata_path}")

        self._genus_map: dict = genus_map or {}

        # species-level lookups  (gtdb_species_name → majority value)
        sp_taxid_acc:   defaultdict = defaultdict(list)
        sp_name_acc:    defaultdict = defaultdict(list)
        # genus-level lookup  (ncbi_genus_name → majority taxid)
        genus_taxid_acc: defaultdict = defaultdict(list)
        # family-level lookup  (gtdb_family_name → majority taxid)
        family_taxid_acc: defaultdict = defaultdict(list)

        with open(metadata_path) as f:
            for row in csv.DictReader(f, delimiter="\t"):
                gtdb = row.get("gtdb_taxonomy", "")
                org  = row.get("ncbi_organism_name", "").strip()
                tid  = row.get("ncbi_species_taxid", "").strip()

                if not tid or tid in ("0", "", "none"):
                    continue

                sp  = self._parse_level(gtdb, "s__")
                fam = self._parse_level(gtdb, "f__")

                # species-level
                if sp:
                    sp_taxid_acc[sp].append(tid)
                    if org:
                        sp_name_acc[sp].append(org)

                # genus-level: "Genus sp." or "Genus sp. strain" entries
                if org:
                    m = re.match(r'^([A-Z][a-z]+)\s+sp\.', org)
                    if m:
                        genus_taxid_acc[m.group(1)].append(tid)

                # family-level: exact "Familyname bacterium" (no strain suffix)
                if fam and org:
                    if re.match(rf'^{re.escape(fam)}\s+bacterium$', org):
                        family_taxid_acc[fam].append(tid)

        self._sp_to_taxid  = {sp: Counter(v).most_common(1)[0][0] for sp, v in sp_taxid_acc.items()}
        self._sp_to_name   = {sp: Counter(v).most_common(1)[0][0] for sp, v in sp_name_acc.items()}
        self._genus_to_taxid  = {g: Counter(v).most_common(1)[0][0] for g, v in genus_taxid_acc.items()}
        self._family_to_taxid = {f: Counter(v).most_common(1)[0][0] for f, v in family_taxid_acc.items()}

    # ── Public interface ──────────────────────────────────────────────────────

    def resolve(self, gtdb_taxonomy: str) -> tuple[str, str]:
        """
        Return (ncbi_taxid, ncbi_organism_name) for a GTDB taxonomy string.
        """
        sp  = self._parse_level(gtdb_taxonomy, "s__")
        gen = self._parse_level(gtdb_taxonomy, "g__")
        fam = self._parse_level(gtdb_taxonomy, "f__")

        # 1. Named species (not a GTDB sp###### placeholder)
        if sp and not self._is_placeholder(sp.split()[-1] if sp.split() else ""):
            if sp in self._sp_to_taxid:
                return self._sp_to_taxid[sp], self._sp_to_name.get(sp, sp)

        # 2. Genus sp. — try in order: explicit map, raw name, suffix-stripped
        if gen:
            for ncbi_gen in self._genus_candidates(gen):
                if ncbi_gen in self._genus_to_taxid:
                    return self._genus_to_taxid[ncbi_gen], f"{ncbi_gen} sp."

        # 3. Family bacterium
        if fam and fam in self._family_to_taxid:
            return self._family_to_taxid[fam], f"{fam} bacterium"

        return FALLBACK_TAXID, FALLBACK_NAME

    def convert(self, gtdb_taxonomy: str) -> str:
        """Return NCBI-compatible organism name only (backward-compatible)."""
        return self.resolve(gtdb_taxonomy)[1]

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _genus_candidates(self, gtdb_genus: str) -> list[str]:
        """
        Ordered list of NCBI genus names to try for a GTDB genus string:
          1. Explicit genus_map override (if provided)
          2. The GTDB name as-is
          3. Suffix-stripped name (Bacillus_BS → Bacillus)
        Duplicates are removed while preserving order.
        """
        candidates = []
        if gtdb_genus in self._genus_map:
            candidates.append(self._genus_map[gtdb_genus])
        candidates.append(gtdb_genus)
        stripped = self._strip_suffix(gtdb_genus)
        if stripped != gtdb_genus:
            candidates.append(stripped)
        # deduplicate preserving order
        seen = set()
        return [c for c in candidates if not (c in seen or seen.add(c))]

    @staticmethod
    def _parse_level(taxonomy: str, prefix: str) -> str:
        for part in taxonomy.split(";"):
            part = part.strip()
            if part.startswith(prefix):
                return part[len(prefix):].strip()
        return ""

    @staticmethod
    def _strip_suffix(name: str) -> str:
        """Remove GTDB polyphyletic suffix: Bacillus_A → Bacillus, Bacillus_BS → Bacillus."""
        return re.sub(r'_[A-Z0-9]+$', '', name)

    @staticmethod
    def _is_placeholder(epithet: str) -> bool:
        """True for GTDB placeholder species epithets like sp026790065."""
        return bool(re.match(r'sp\d+', epithet))


# ── CLI usage ─────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 gtdb_to_ncbi_organism.py <input.tsv> <gtdb_col> [output.tsv]")
        sys.exit(1)

    input_path   = sys.argv[1]
    gtdb_col     = sys.argv[2]
    output_path  = sys.argv[3] if len(sys.argv) > 3 else input_path.replace(".tsv", "_ncbi.tsv")

    base_dir      = os.environ.get("BASE_DIR", "")
    metadata_path = os.path.join(base_dir, "resources", "gtdb_mappings", "bac120_metadata.tsv")

    converter = GtdbToNcbi(metadata_path)

    rows = []
    with open(input_path) as f:
        reader    = csv.DictReader(f, delimiter="\t")
        fieldnames = list(reader.fieldnames or [])
        if gtdb_col not in fieldnames:
            print(f"ERROR: column '{gtdb_col}' not found. Available: {fieldnames}")
            sys.exit(1)
        idx        = fieldnames.index(gtdb_col)
        new_fields = fieldnames[:idx+1] + ["ncbi_taxid", "ncbi_organism_name"] + fieldnames[idx+1:]
        for row in reader:
            taxid, name = converter.resolve(row[gtdb_col])
            row["ncbi_taxid"]        = taxid
            row["ncbi_organism_name"] = name
            rows.append(row)

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=new_fields, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Written {len(rows)} rows → {output_path}")


if __name__ == "__main__":
    main()

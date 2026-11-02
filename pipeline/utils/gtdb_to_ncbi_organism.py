#!/usr/bin/env python3
"""
Convert GTDB taxonomy strings to NCBI-compatible organism names and taxids.

Resolution hierarchy (applied in order):
  1. Named species (not a GTDB placeholder): majority-vote NCBI taxid/name for
     all genomes in the same GTDB species cluster (bac120_metadata), unless
     that name is a "Genus sp. <strain>" node, which goes to step 2. The
     taxid is then checked at ENA: the submittable species-rank node under
     its current name (merged taxids followed, strain nodes walked up).
  2. Genus sp.: the generic "Genus sp." node (or its "Genus sp. (in: <group>)"
     form for homonym genera), looked up in the ENA taxonomy REST and taken
     only if bacterial and submittable; never a "Genus sp. <strain>" node of
     another lab. The GTDB genus name is first passed through an optional
     genus_map (for explicit GTDB→NCBI renames such as Pararheinheimera →
     Rheinheimera), then the GTDB polyphyletic suffix is stripped
     (Bacillus_A → Bacillus).
  3. Family bacterium: when no genus taxid is found, look for a
     "Familyname bacterium" NCBI entry for the GTDB family.
  4. Fallback: taxid 1869227 ("bacterium", NCBI's name).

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
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from typing import Optional

FALLBACK_TAXID = "1869227"
FALLBACK_NAME  = "bacterium"
ENA_TAXONOMY   = "https://www.ebi.ac.uk/ena/taxonomy/rest"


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
        # genus-level lookup: ENA taxonomy, cached per genus (see _generic_node)
        self._generic_cache: dict = {}
        self._species_cache: dict = {}   # NCBI taxid → current species node at ENA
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

                # family-level: exact "Familyname bacterium" (no strain suffix)
                if fam and org:
                    if re.match(rf'^{re.escape(fam)}\s+bacterium$', org):
                        family_taxid_acc[fam].append(tid)

        self._sp_to_taxid  = {sp: Counter(v).most_common(1)[0][0] for sp, v in sp_taxid_acc.items()}
        self._sp_to_name   = {sp: Counter(v).most_common(1)[0][0] for sp, v in sp_name_acc.items()}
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
                name = self._sp_to_name.get(sp, sp)
                if not re.match(r'^\S+ sp\.(\s|$)', name):   # a strain node goes to step 2
                    node = self._species_node(self._sp_to_taxid[sp])
                    if node:
                        return node

        # 2. Genus sp. — try in order: explicit map, raw name, suffix-stripped
        if gen:
            for ncbi_gen in self._genus_candidates(gen):
                node = self._generic_node(ncbi_gen)
                if node:
                    return node

        # 3. Family bacterium
        if fam and fam in self._family_to_taxid:
            return self._family_to_taxid[fam], f"{fam} bacterium"

        return FALLBACK_TAXID, FALLBACK_NAME

    def convert(self, gtdb_taxonomy: str) -> str:
        """Return NCBI-compatible organism name only (backward-compatible)."""
        return self.resolve(gtdb_taxonomy)[1]

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _generic_node(self, genus: str) -> Optional[tuple[str, str]]:
        """(taxid, name) of the submittable bacterial "Genus sp." node at ENA, or None.
        Exact "Genus sp." first, else the "Genus sp. (in: <group>)" form (Bacillus →
        "Bacillus sp. (in: firmicutes)"). Network errors raise; nothing is guessed."""
        if genus not in self._generic_cache:
            hits = self._ena(f"scientific-name/{genus} sp.")
            if not hits:
                pattern = rf'^{re.escape(genus)} sp\. \(in: [^)]+\)$'
                hits = [h for x in self._ena(f"suggest-for-submission/{genus} sp. (in")
                        if re.match(pattern, x["scientificName"])
                        for h in self._ena(f"tax-id/{x['taxId']}")]
            ok = [h for h in hits if h.get("submittable") == "true"
                  and h.get("lineage", "").startswith("Bacteria;")]
            self._generic_cache[genus] = (ok[0]["taxId"], ok[0]["scientificName"]) if len(ok) == 1 else None
        return self._generic_cache[genus]

    def _species_node(self, taxid: str) -> Optional[tuple[str, str]]:
        """(taxid, current name) of the submittable species-rank node for an NCBI taxid, or None.
        ENA resolves merged taxids (280240 → 141692) and returns the current name (992288 →
        "Rossellomorea pakistanensis"); a strain node (1236902 "Nocardiopsis baichengensis
        YIM 90130") is walked up through its binomial, which ENA resolves synonym-aware."""
        if taxid not in self._species_cache:
            node = None
            for h in self._ena(f"tax-id/{taxid}"):
                if h.get("rank") != "species":
                    binomial = " ".join(h.get("scientificName", "").split()[:2])
                    hits = [x for x in self._ena(f"any-name/{binomial}") if x.get("rank") == "species"]
                    h = hits[0] if len(hits) == 1 else {}
                if h.get("submittable") == "true" and h.get("lineage", "").startswith("Bacteria;") \
                        and not re.match(r'^\S+ sp\.(\s|$)', h["scientificName"]):
                    node = (h["taxId"], h["scientificName"])
            self._species_cache[taxid] = node
        return self._species_cache[taxid]

    @staticmethod
    def _ena(path: str) -> list:
        url = f"{ENA_TAXONOMY}/{urllib.parse.quote(path)}"
        with urllib.request.urlopen(url, timeout=60) as r:
            body = r.read().decode().strip()
        data = json.loads(body) if body else []
        return data if isinstance(data, list) else [data]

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

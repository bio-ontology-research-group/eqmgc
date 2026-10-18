#!/usr/bin/env python3
"""
Generate ABox triples for RAK-PR DNA extraction layer.

Reads:
  data/metadata/DNA_extraction.tsv        — one row per unique extraction event
  kg/output/maps/culture_sample_map.tsv   — sample_name → culture sample IRI (from gen 03)

Output:
  kg/output/rakpr_dna_extraction.ttl
  kg/output/maps/dna_extract_map.tsv      — run_alias → extract_IRI (read by gen 04)

IRI scheme (sequential, sorted by extraction_id; see IRI_REGISTRY.md):
  DNA extracts:                  RAK_6300001+  all rows
  DNA extraction processes:      RAK_P507001+  all rows
  Concentration meas. processes: RAK_P508001+  concentration-bearing rows only
  Concentration values:          RAK_4105001+  concentration-bearing rows only
  Concentration qualities:       RAK_5103001+  concentration-bearing rows only (1:1 with values)

DNA concentration measurements follow the canonical 4-individual measurement pattern
(see RAKPR_KG_schema.md Module 5 and companion docs/MEASUREMENT_PATTERN.md).
Bearer = DNA extract; Quality = RAK_0000043 (companion class ⊑ PATO_0000033);
Value = RAK_0000044 (companion class ⊑ SIO_000070); Process = RAK_0000041.
Numeric value (RAK_2000015) and unit (UO_0010050 ng/µL) on the value individual only.
"""

import csv
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")
OBO = Namespace("http://purl.obolibrary.org/obo/")

REPO            = Path(__file__).parent.parent
DNA_TSV         = REPO / "data/metadata/DNA_extraction.tsv"
CULTURE_MAP_IN  = Path(__file__).parent / "output" / "maps" / "culture_sample_map.tsv"
OUT             = Path(__file__).parent / "output" / "rakpr_dna_extraction.ttl"
EXTRACT_MAP_OUT = Path(__file__).parent / "output" / "maps" / "dna_extract_map.tsv"

# Kit string in TSV → (kit individual, kit class, label). Companion convention: one named
# individual per kit, typed with the kit class. PowerSoil Pro reuses the companion's own
# individual RAK_D000005 (referenced only, never described); RAK-PR mints its kits and the
# Qubit in the RAK_D family at RAK_D000101–RAK_D000104 (see IRI_REGISTRY.md).
KIT_MAP = {
    "DNeasy PowerSoil Pro Kit":                  (RAK["RAK_D000005"], None, None),
    "Nanobind HT CBB Kit":                       (RAK["RAK_D000101"], RAK["RAK_0001019"], "Nanobind HT CBB Kit Instance"),
    "Monarch HMW DNA Extraction Kit for Tissue": (RAK["RAK_D000102"], RAK["RAK_0001020"], "Monarch HMW DNA Extraction Kit Instance"),
    "Promega Wizard HMW DNA Extraction Kit":     (RAK["RAK_D000103"], RAK["RAK_0001024"], "Promega Wizard HMW DNA Extraction Kit Instance"),
}

QUBIT = RAK["RAK_D000104"]   # Qubit fluorometer instance (class RAK_0001023)


def load_culture_map():
    m = {}
    with open(CULTURE_MAP_IN, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            m[row["sample_name"].strip()] = URIRef(row["iri"].strip())
    return m


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("obo", OBO)
    g.bind("dc",  DC)

    culture_map = load_culture_map()

    with open(DNA_TSV, newline="", encoding="utf-8") as fh:
        rows = sorted(csv.DictReader(fh, delimiter="\t"),
                      key=lambda r: r["extraction_id"].strip())

    ex_counter = 300001   # RAK_6300001+  DNA extract
    ep_counter = 507001   # RAK_P507001+  extraction process
    cp_counter = 508001   # RAK_P508001+  concentration measurement process
    cv_counter = 105001   # RAK_4105001+  concentration measurement value
    cq_counter = 103001   # RAK_5103001+  concentration quality (canonical pattern; aligned 1:1 with values)

    extract_map  = {}   # run_alias → extract IRI string (for dna_extract_map.tsv)
    kit_iris_seen = set()

    g.add((QUBIT, RDF.type, OWL.NamedIndividual))
    g.add((QUBIT, RDF.type, RAK["RAK_0001023"]))
    g.add((QUBIT, RDFS.label, Literal("Qubit Fluorometer Instance")))

    for row in rows:
        eid         = row["extraction_id"].strip()
        sample_name = row["sample_name"].strip()
        kit_str     = row["kit"].strip()
        run_aliases = [a.strip() for a in row["run_aliases"].split(",") if a.strip()]
        conc_str    = row["dna_concentration_ng_ul"].strip()

        # ── DNA extract individual ─────────────────────────────────────────────
        extract_iri = RAK[f"RAK_6{ex_counter:06d}"]
        ex_counter += 1

        g.add((extract_iri, RDF.type, OWL.NamedIndividual))
        g.add((extract_iri, RDF.type, RAK["RAK_0000040"]))
        g.add((extract_iri, RDFS.label, Literal(f"DNA extract {eid}")))
        g.add((extract_iri, DC["identifier"], Literal(eid)))

        # ── Extraction process ─────────────────────────────────────────────────
        ep_iri = RAK[f"RAK_P{ep_counter:06d}"]
        ep_counter += 1

        g.add((ep_iri, RDF.type, OWL.NamedIndividual))
        g.add((ep_iri, RDF.type, RAK["RAK_0000309"]))      # DNA extraction process (companion class)
        g.add((ep_iri, RDFS.label,
               Literal(f"DNA extraction process for {eid}")))
        g.add((ep_iri, SIO["SIO_000229"], extract_iri))     # hasOutput
        g.add((extract_iri, SIO["SIO_000232"], ep_iri))     # isOutputOf

        cs_iri = culture_map.get(sample_name)
        if cs_iri:
            g.add((ep_iri, SIO["SIO_000230"], cs_iri))          # hasInput
            g.add((extract_iri, SIO["SIO_000244"], cs_iri))     # isDerivedFrom (shortcut)

        kit = KIT_MAP.get(kit_str)
        if kit:
            kit_iri, kit_cls, kit_label = kit
            if kit_cls is not None and kit_iri not in kit_iris_seen:
                g.add((kit_iri, RDF.type, OWL.NamedIndividual))
                g.add((kit_iri, RDF.type, kit_cls))
                g.add((kit_iri, RDFS.label, Literal(kit_label)))
                kit_iris_seen.add(kit_iri)
            g.add((ep_iri, RAK["RAK_2000014"], kit_iri))        # usesDNAExtractionKit

        # ── dna_extract_map entries (one per run alias) ────────────────────────
        for alias in run_aliases:
            extract_map[alias] = str(extract_iri)

        # ── Concentration measurement (only when value is present) ─────────────
        if not conc_str:
            continue
        try:
            conc_val = float(conc_str)
        except ValueError:
            continue

        # ── Canonical 4-individual measurement split (per docs/MEASUREMENT_PATTERN.md) ──
        # bearer = DNA extract; quality = RAK_0000043; value = RAK_0000044; process = RAK_0000041
        cp_iri = RAK[f"RAK_P{cp_counter:06d}"]
        cp_counter += 1
        cv_iri = RAK[f"RAK_4{cv_counter:06d}"]
        cv_counter += 1
        cq_iri = RAK[f"RAK_5{cq_counter:06d}"]
        cq_counter += 1

        # Process
        g.add((cp_iri, RDF.type, OWL.NamedIndividual))
        g.add((cp_iri, RDF.type, RAK["RAK_0000041"]))
        g.add((cp_iri, RDFS.label,
               Literal(f"DNA concentration measurement for {eid}")))
        g.add((cp_iri, SIO["SIO_000291"], extract_iri))     # hasTarget → bearer
        g.add((cp_iri, SIO["SIO_000132"], QUBIT))           # hasParticipant → Qubit

        # Quality (BFO-realist: the disposition that inheres in the bearer)
        g.add((cq_iri, RDF.type, OWL.NamedIndividual))
        g.add((cq_iri, RDF.type, RAK["RAK_0000043"]))       # DNA concentration quality (companion class ⊑ PATO_0000033)
        g.add((cq_iri, RDFS.label,
               Literal(f"DNA concentration of {eid}")))

        # Value (numeric record produced by the measurement)
        g.add((cv_iri, RDF.type, OWL.NamedIndividual))
        g.add((cv_iri, RDF.type, RAK["RAK_0000044"]))       # DNA concentration measurement value (companion class ⊑ SIO_000070)
        g.add((cv_iri, RDFS.label,
               Literal(f"DNA concentration measurement value for {eid}")))
        g.add((cv_iri, RAK["RAK_2000015"],
               Literal(conc_val, datatype=XSD.double)))     # hasDNAConcentration (numeric)
        g.add((cv_iri, SIO["SIO_000221"], OBO["UO_0010050"]))   # hasUnit → ng/µL

        # Bearer ↔ Quality (BFO inherence; bidirectional)
        g.add((extract_iri, SIO["SIO_000008"], cq_iri))     # bearer hasAttribute quality
        g.add((cq_iri, SIO["SIO_000011"], extract_iri))     # quality isAttributeOf bearer

        # Quality ↔ Value (measurement-value pair; bidirectional, both required under ELK)
        g.add((cv_iri, SIO["SIO_000215"], cq_iri))          # value isMeasurementValueOf quality (canonical direction)
        g.add((cq_iri, SIO["SIO_000216"], cv_iri))          # quality hasMeasurementValue value (inverse)

        # Process ↔ Value (production; bidirectional)
        g.add((cp_iri, SIO["SIO_000229"], cv_iri))          # process hasOutput value
        g.add((cv_iri, SIO["SIO_000232"], cp_iri))          # value isOutputOf process

    EXTRACT_MAP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(EXTRACT_MAP_OUT, "w", newline="", encoding="utf-8") as fh:
        fh.write("run_alias\textract_iri\n")
        for alias in sorted(extract_map):
            fh.write(f"{alias}\t{extract_map[alias]}\n")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")

    n_extracts = ex_counter - 300001
    n_conc     = cv_counter - 105001
    print(
        f"Written: {OUT}  ({len(g)} triples)\n"
        f"  {n_extracts} DNA extracts, {n_conc} concentration measurements (quality + value pairs)\n"
        f"Written: {EXTRACT_MAP_OUT}  ({len(extract_map)} run_alias entries)"
    )


if __name__ == "__main__":
    main()

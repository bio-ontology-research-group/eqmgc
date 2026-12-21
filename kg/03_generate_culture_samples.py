#!/usr/bin/env python3
"""
Generate ABox triples for RAK-PR culture samples (isolates, enrichments, thermophilic).

Reads:
  data/metadata/metadata_isolates.tsv       — 131 isolates
  data/metadata/metadata_enrichments.tsv    — 123 enrichments
  data/metadata/metadata_thermophilic.tsv   — 72 thermophilic isolates
  data/metadata/env_samples.tsv             — to derive env sample IRIs

Output:
  kg/output/rakpr_cultures.ttl
  kg/output/maps/culture_sample_map.tsv     — sample_name → IRI (read by gen 04)

IRI scheme (sequential, sorted by stable key; see IRI_REGISTRY.md):
  Env samples:           RAK_6100001+  sorted by sample_id  (must match gen 02)
  Culture samples:       RAK_6200001+  sorted by sample_name across all three tracks
  Culture media:         RAK_6500001+  sorted by culture_medium string (one individual per distinct medium,
                                       typed by its MicrO class; rdfs:label = the medium string)
  Cultivation processes: RAK_P500001+  same sort order as culture samples
"""

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK  = Namespace("https://rubalkhali.science/kb/")
SIO  = Namespace("http://semanticscience.org/resource/")
ENVO = Namespace("http://purl.obolibrary.org/obo/ENVO_")
OBO  = Namespace("http://purl.obolibrary.org/obo/")

REPO = Path(__file__).parent.parent
INPUTS = {
    "isolate":      REPO / "data/metadata/metadata_isolates.tsv",
    "enrichment":   REPO / "data/metadata/metadata_enrichments.tsv",
    "thermophilic": REPO / "data/metadata/metadata_thermophilic.tsv",
}
ENV_SAMPLE_TSV = REPO / "data/metadata/env_samples.tsv"
OUT     = Path(__file__).parent / "output" / "rakpr_cultures.ttl"
MAP_OUT = Path(__file__).parent / "output" / "maps" / "culture_sample_map.tsv"


ENVO_PROP = {
    "env_broad_scale": RAK["RAK_2000207"],   # hasEnvBroadScale
    "env_local_scale": RAK["RAK_2000208"],   # hasEnvLocalScale
    "env_medium":      RAK["RAK_2000209"],   # hasEnvMedium
}


def envo_uri(term_str):
    m = re.search(r"ENVO:(\d+)", term_str)
    return ENVO[m.group(1)] if m else None


# Preparation details the MicrO class does not carry (PI review O8a, 2026-10-06): the thermophile
# nutrient agar was prepared with 25 g/L agar, while MicrO's only nutrient agar class (MICRO:0000553)
# is "nutrient agar 1.5%"; the class is kept and the concentration stated on the individual.
MEDIUM_NOTES = {
    "Nutrient Agar (NA)": "Prepared with 25 g/L agar (2.5 %); the MicrO class specifies 1.5 % agar.",
}


# MicrO mints its DSMZ-medium classes under obo/MicrO.owl/ and its other classes under obo/.
# Checked against OLS4 on 2026-12-21 for every MicrO term of the culture tables.
MICRO_OWL_PATH_IDS = {"0002437"}          # DSMZ Medium 450 (supplemented M9 medium)


def micro_uri(term_str):
    m = re.search(r"MICRO:(\d+)", term_str)
    if m:
        if m.group(1) in MICRO_OWL_PATH_IDS:
            return URIRef(f"http://purl.obolibrary.org/obo/MicrO.owl/MICRO_{m.group(1)}"), m.group(1)
        return OBO[f"MICRO_{m.group(1)}"], m.group(1)
    return None, None


def build_env_iri_map():
    """Sort env_samples.tsv by sample_id, assign RAK_6100001+ sequentially.
    Must match the ordering used by 02_generate_sites_env_samples.py.
    Returns dict: {ena_accession: URIRef}
    """
    with open(ENV_SAMPLE_TSV, newline="", encoding="utf-8") as fh:
        rows = sorted(csv.DictReader(fh, delimiter="\t"), key=lambda r: r["sample_id"].strip())
    result = {}
    for i, row in enumerate(rows, start=100001):
        ena = row.get("ena_accession", "").strip()
        if ena:
            result[ena] = RAK[f"RAK_6{i:06d}"]
    return result


def load_all_cultures():
    """Load all three tracks, tag each row with track, return sorted by sample_name."""
    rows = []
    for track, path in INPUTS.items():
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                row["_track"] = track
                rows.append(row)
    return sorted(rows, key=lambda r: r["sample_name"].strip())


def main():
    g = Graph()
    g.bind("rak",  RAK)
    g.bind("sio",  SIO)
    g.bind("envo", ENVO)
    g.bind("obo",  OBO)
    g.bind("dc",   DC)

    env_iri_map  = build_env_iri_map()
    all_cultures = load_all_cultures()

    cs_counter = 200001   # RAK_6200001+ culture samples
    cp_counter = 500001   # RAK_P500001+ cultivation processes

    sample_map = {}   # sample_name → IRI string (written to culture_sample_map.tsv)

    # Culture media: one individual per distinct culture_medium string, typed by its MicrO class.
    # The medium string is the stable key; each string must map to exactly one MicrO term.
    medium_term_of = {}
    for row in all_cultures:
        name = row.get("culture_medium", "").strip()
        term = row.get("culture_medium_term", "").strip()
        if not name:
            continue
        if name in medium_term_of and medium_term_of[name] != term:
            raise SystemExit(f"culture_medium {name!r} maps to two MicrO terms: {medium_term_of[name]} / {term}")
        medium_term_of[name] = term
    medium_iri = {}
    for i, name in enumerate(sorted(medium_term_of), start=500001):   # RAK_6500001+
        mu, _ = micro_uri(medium_term_of[name])
        if mu is None:
            raise SystemExit(f"culture_medium {name!r} has no MicrO class")
        m = RAK[f"RAK_6{i:06d}"]
        medium_iri[name] = m
        g.add((m, RDF.type, OWL.NamedIndividual))
        g.add((m, RDF.type, mu))
        g.add((m, RDFS.label, Literal(name)))
        if name in MEDIUM_NOTES:
            g.add((m, RDFS.comment, Literal(MEDIUM_NOTES[name])))

    for row in all_cultures:
        sample_name = row["sample_name"].strip()
        track       = row["_track"]

        cs = RAK[f"RAK_6{cs_counter:06d}"]
        sample_map[sample_name] = str(cs)
        cs_counter += 1

        if track in ("isolate", "thermophilic"):
            culture_class = RAK["RAK_0001001"]
            label_prefix  = "Isolation culture"
        else:
            culture_class = RAK["RAK_0001002"]
            label_prefix  = "Enrichment culture"

        g.add((cs, RDF.type, OWL.NamedIndividual))
        g.add((cs, RDF.type, culture_class))

        organism = row.get("organism", "").strip()
        strain   = row.get("strain", "").strip()
        label    = f"{label_prefix} {sample_name}"
        if organism:
            label += f" ({organism})"
        if strain and strain != sample_name:
            label += f" strain {strain}"
        g.add((cs, RDFS.label, Literal(label)))
        g.add((cs, DC["identifier"], Literal(sample_name)))

        ena = row.get("ena_accession", "").strip()
        if ena:
            g.add((cs, RDFS.seeAlso, URIRef(f"https://identifiers.org/biosample/{ena}")))

        # Cultivation process chain: EnvSample → CultivationProcess → CultureSample
        derived_from_ena = row.get("derived_from", "").strip()
        if derived_from_ena:
            env_iri = env_iri_map.get(derived_from_ena)
            if env_iri:
                cp = RAK[f"RAK_P{cp_counter:06d}"]
                cp_counter += 1
                g.add((cp, RDF.type, OWL.NamedIndividual))
                g.add((cp, RDF.type, RAK["RAK_0001014"]))
                g.add((cp, RDFS.label, Literal(f"Cultivation process for {sample_name}")))
                g.add((cp, SIO["SIO_000230"], env_iri))   # hasInput → env sample
                g.add((cp, SIO["SIO_000229"], cs))         # hasOutput → culture sample
                g.add((cs, SIO["SIO_000232"], cp))         # isOutputOf
                g.add((cs, SIO["SIO_000244"], env_iri))    # isDerivedFrom (shortcut)

        date = row.get("collection_date", "").strip()
        if date:
            g.add((cs, DC["date"], Literal(date, datatype=XSD.date)))

        # ENVO annotations — direct property assertions (no intermediate node)
        for col, prop in ENVO_PROP.items():
            val = row.get(col, "").strip()
            eu  = envo_uri(val)
            if eu:
                g.add((cs, prop, eu))

        # Culture medium: link to the medium individual (RAK_6500001+)
        medium_name = row.get("culture_medium", "").strip()
        if medium_name:
            g.add((cs, RAK["RAK_2000204"], medium_iri[medium_name]))  # hasCultureMedium

        iso_src = row.get("isolation_source", "").strip()
        if iso_src:
            g.add((cs, DC["description"], Literal(iso_src)))

    MAP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(MAP_OUT, "w", newline="", encoding="utf-8") as fh:
        fh.write("sample_name\tiri\n")
        for name, iri in sample_map.items():
            fh.write(f"{name}\t{iri}\n")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(
        f"Written: {OUT}  ({len(g)} triples, {len(all_cultures)} culture samples, {len(medium_iri)} culture media)\n"
        f"Written: {MAP_OUT}  ({len(sample_map)} entries)"
    )


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Generate ABox triples for EQMGC culture samples (isolates, enrichments, thermophilic).

Reads:
  data/metadata/metadata_isolates.tsv
  data/metadata/metadata_enrichments.tsv
  data/metadata/metadata_thermophilic.tsv

Output: kg/output/eqmgc_cultures.ttl

Each culture sample is a RAK_0000201 (isolation culture) or RAK_0000202 (enrichment culture).
It is linked to its environmental sample via sio:isDerivedFrom (SIO_000244).
Culture medium is linked via RAK_2000104 (hasCultureMedium) to MICRO ontology terms.
"""

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK  = Namespace("https://rubalkhali.science/kb/")
SIO  = Namespace("http://semanticscience.org/resource/")
ENVO = Namespace("http://purl.obolibrary.org/obo/ENVO_")
MICRO = Namespace("http://purl.obolibrary.org/obo/MICRO_")
OBO  = Namespace("http://purl.obolibrary.org/obo/")

REPO = Path(__file__).parent.parent
INPUTS = {
    "isolate":    REPO / "data/metadata/metadata_isolates.tsv",
    "enrichment": REPO / "data/metadata/metadata_enrichments.tsv",
    "thermophilic": REPO / "data/metadata/metadata_thermophilic.tsv",
}
OUT = Path(__file__).parent / "output" / "eqmgc_cultures.ttl"

# Map from ENA env sample accession → eqmgc env sample IRI.
# env_samples.tsv has ena_accession for each env sample.
# We load that mapping here.
ENV_SAMPLE_TSV = REPO / "data/metadata/env_samples.tsv"


def parse_latlon(s):
    m = re.findall(r"([\d.]+)\s*([NS])\s+([\d.]+)\s*([EW])", s)
    if not m:
        return None, None
    lat_val, lat_dir, lon_val, lon_dir = m[0]
    lat = float(lat_val) * (-1 if lat_dir == "S" else 1)
    lon = float(lon_val) * (-1 if lon_dir == "W" else 1)
    return lat, lon


def envo_uri(term_str):
    m = re.search(r"ENVO:(\d+)", term_str)
    return ENVO[m.group(1)] if m else None


def micro_uri(term_str):
    """Parse 'MICRO:0000113' → MICRO OBO IRI."""
    m = re.search(r"MICRO:(\d+)", term_str)
    return OBO[f"MICRO_{m.group(1)}"] if m else None


def culture_sample_uri(sample_name):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", sample_name)
    return RAK[f"cs_{safe}"]


def cultivation_process_uri(sample_name):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", sample_name)
    return RAK[f"cultproc_{safe}"]


def env_sample_iri_by_accession(ena_acc, accession_map):
    """Look up env sample IRI by ENA accession."""
    return accession_map.get(ena_acc.strip())


def load_env_accession_map():
    """Load env_samples.tsv → {ena_accession: IRI}."""
    mapping = {}
    with open(ENV_SAMPLE_TSV, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            ena = row.get("ena_accession", "").strip()
            sid = row.get("sample_id", "").strip()
            if ena and sid:
                mapping[ena] = RAK[f"es_{sid}"]
    return mapping


def add_culture_sample(g, row, track, accession_map):
    sample_name = row["sample_name"].strip()
    cs = culture_sample_uri(sample_name)

    # Class: isolates (including thermophilic) vs enrichments
    if track in ("isolate", "thermophilic"):
        culture_class = RAK["RAK_0000201"]
        label_prefix = "Isolation culture"
    else:
        culture_class = RAK["RAK_0000202"]
        label_prefix = "Enrichment culture"

    g.add((cs, RDF.type, OWL.NamedIndividual))
    g.add((cs, RDF.type, culture_class))
    organism = row.get("organism", "").strip()
    strain   = row.get("strain", "").strip()
    label = f"{label_prefix} {sample_name}"
    if organism:
        label += f" ({organism})"
    if strain and strain != sample_name:
        label += f" strain {strain}"
    g.add((cs, RDFS.label, Literal(label, lang="en")))
    g.add((cs, DC["identifier"], Literal(sample_name)))

    # ENA accession
    ena = row.get("ena_accession", "").strip()
    if ena:
        g.add((cs, DC["identifier"], Literal(ena)))

    # Cultivation process chain: EnvSample → CultivationProcess → CultureSample
    derived_from_ena = row.get("derived_from", "").strip()
    if derived_from_ena:
        env_iri = env_sample_iri_by_accession(derived_from_ena, accession_map)
        if env_iri:
            cp = cultivation_process_uri(sample_name)
            g.add((cp, RDF.type, OWL.NamedIndividual))
            g.add((cp, RDF.type, RAK["RAK_0000214"]))  # cultivation process
            g.add((cp, RDFS.label, Literal(f"Cultivation process for {sample_name}", lang="en")))
            g.add((cp, SIO["SIO_000230"], env_iri))   # hasInput → env sample
            g.add((cp, SIO["SIO_000229"], cs))         # hasOutput → culture sample
            g.add((cs, SIO["SIO_000232"], cp))         # isOutputOf
            g.add((cs, SIO["SIO_000244"], env_iri))    # isDerivedFrom (shortcut)

    # Collection date
    date = row.get("collection_date", "").strip()
    if date:
        g.add((cs, DC["date"], Literal(date, datatype=XSD.date)))

    # ENVO terms
    for col in ("env_broad_scale", "env_local_scale", "env_medium"):
        val = row.get(col, "").strip()
        eu = envo_uri(val)
        if eu:
            term_node = RAK[f"envo_{re.sub(r'[^A-Za-z0-9_]', '_', sample_name)}_{col}"]
            g.add((term_node, RDF.type, OWL.NamedIndividual))
            g.add((term_node, RDF.type, eu))
            g.add((term_node, RDFS.label, Literal(val.split("[")[0].strip(), lang="en")))
            g.add((cs, SIO["SIO_000008"], term_node))  # hasAttribute

    # Culture medium (MICRO ontology)
    medium_term = row.get("culture_medium_term", "").strip()
    medium_label = row.get("culture_medium", "").strip()
    if medium_term:
        mu = micro_uri(medium_term)
        if mu:
            medium_node = RAK[f"medium_{re.sub(r'[^A-Za-z0-9_]', '_', sample_name)}"]
            g.add((medium_node, RDF.type, OWL.NamedIndividual))
            g.add((medium_node, RDF.type, mu))
            if medium_label:
                g.add((medium_node, RDFS.label, Literal(medium_label, lang="en")))
            g.add((cs, RAK["RAK_2000104"], medium_node))  # hasCultureMedium

    # Isolation source as comment
    iso_src = row.get("isolation_source", "").strip()
    if iso_src:
        g.add((cs, DC["description"], Literal(iso_src, lang="en")))


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("envo", ENVO)
    g.bind("micro", MICRO)
    g.bind("obo", OBO)
    g.bind("dc", DC)

    accession_map = load_env_accession_map()

    total = 0
    for track, path in INPUTS.items():
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            for row in reader:
                add_culture_sample(g, row, track, accession_map)
                total += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(f"Written: {OUT}  ({len(g)} triples, {total} culture samples)")


if __name__ == "__main__":
    main()

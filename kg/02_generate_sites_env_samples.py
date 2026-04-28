#!/usr/bin/env python3
"""
Generate ABox triples for EQMGC sampling sites and environmental samples.

Reads: data/metadata/env_samples.tsv
Output: kg/output/eqmgc_sites_env_samples.ttl

Sites are modeled as rak:RAK_0000002 (sampling site) with GeoSPARQL coordinates.
Environmental samples are modeled as sio:SIO_001050 (specimen) with ENVO terms
for env_broad_scale, env_local_scale, and env_medium, linked to their site.
"""

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal, BNode
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK  = Namespace("https://rubalkhali.science/kb/")
SIO  = Namespace("http://semanticscience.org/resource/")
ENVO = Namespace("http://purl.obolibrary.org/obo/ENVO_")
GEO  = Namespace("http://www.opengis.net/ont/geosparql#")
SF   = Namespace("http://www.opengis.net/ont/sf#")

REPO = Path(__file__).parent.parent  # eqmgc/
INPUT = REPO / "data/metadata/env_samples.tsv"
OUT   = Path(__file__).parent / "output" / "eqmgc_sites_env_samples.ttl"


def parse_latlon(s):
    """Parse '20.656260 N 54.635868 E' → (lat, lon) floats."""
    m = re.findall(r"([\d.]+)\s*([NS])\s+([\d.]+)\s*([EW])", s)
    if not m:
        return None, None
    lat_val, lat_dir, lon_val, lon_dir = m[0]
    lat = float(lat_val) * (-1 if lat_dir == "S" else 1)
    lon = float(lon_val) * (-1 if lon_dir == "W" else 1)
    return lat, lon


def envo_uri(term_str):
    """Extract ENVO URI from 'desert biome [ENVO:01000179]' → URIRef."""
    m = re.search(r"ENVO:(\d+)", term_str)
    if m:
        return ENVO[m.group(1)]
    return None


def site_uri(site_id):
    return RAK[f"site_{site_id}"]


def env_sample_uri(sample_id):
    return RAK[f"es_{sample_id}"]


def add_site(g, site_id, lat, lon, geo_loc_name, seen_sites):
    if site_id in seen_sites:
        return
    seen_sites.add(site_id)
    s = site_uri(site_id)
    g.add((s, RDF.type, OWL.NamedIndividual))
    g.add((s, RDF.type, RAK["RAK_0000002"]))  # sampling site
    g.add((s, RDFS.label, Literal(f"EQMGC sampling site {site_id}", lang="en")))

    if lat is not None and lon is not None:
        loc = RAK[f"loc_site_{site_id}"]
        g.add((loc, RDF.type, OWL.NamedIndividual))
        g.add((loc, RDF.type, SF["Point"]))
        g.add((loc, RDFS.label, Literal(f"Location of site {site_id}", lang="en")))
        g.add((loc, GEO["asWKT"], Literal(f"POINT({lon} {lat})", datatype=GEO["wktLiteral"])))
        g.add((s, SIO["SIO_000008"], loc))  # hasAttribute → location


def add_env_sample(g, row):
    sample_id = row["sample_id"].strip()
    site_id   = row["site"].strip()
    es = env_sample_uri(sample_id)

    g.add((es, RDF.type, OWL.NamedIndividual))
    g.add((es, RDF.type, SIO["SIO_001050"]))  # specimen
    g.add((es, RDFS.label, Literal(f"Environmental sample {sample_id}", lang="en")))
    g.add((es, DC["identifier"], Literal(sample_id)))

    # ENA accession
    ena = row.get("ena_accession", "").strip()
    if ena:
        g.add((es, DC["identifier"], Literal(ena)))

    # Link to site
    g.add((es, SIO["SIO_000244"], site_uri(site_id)))  # isDerivedFrom → site

    # ENVO terms as named individuals on the sample
    for col in ("env_broad_scale", "env_local_scale", "env_medium"):
        val = row.get(col, "").strip()
        envo = envo_uri(val)
        if envo:
            term_node = RAK[f"envo_{sample_id}_{col}"]
            g.add((term_node, RDF.type, OWL.NamedIndividual))
            g.add((term_node, RDF.type, envo))
            g.add((term_node, RDFS.label, Literal(val.split("[")[0].strip(), lang="en")))
            g.add((es, SIO["SIO_000008"], term_node))  # hasAttribute

    # Collection date
    date = row.get("collection_date", "").strip()
    if date:
        g.add((es, DC["date"], Literal(date, datatype=XSD.date)))


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("envo", ENVO)
    g.bind("geo", GEO)
    g.bind("sf", SF)
    g.bind("dc", DC)

    seen_sites = set()
    with open(INPUT, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            site_id = row["site"].strip()
            lat, lon = parse_latlon(row.get("lat_lon", ""))
            add_site(g, site_id, lat, lon, row.get("geo_loc_name", ""), seen_sites)
            add_env_sample(g, row)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(f"Written: {OUT}  ({len(g)} triples, {len(seen_sites)} sites)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Generate ABox triples for EQMGC sampling sites and environmental samples.

Reads:  data/metadata/env_samples.tsv
Output:
  kg/output/eqmgc_sites_env_samples.ttl
  kg/output/maps/env_sample_map.tsv    — sample_id, ena_accession, iri (read by gen 03)

Sites: EQMGC and companion share the same namespace (https://rubalkhali.science/kb/),
so companion site IRIs (RAK_1000041 etc.) are used directly — no owl:sameAs needed.

Env samples: RAK_6100001+ sequential, sorted by sample_id.
Material column drives class typing (RAK_0000020/21/22 or sio:SIO_001050 as fallback).
ENVO annotation nodes keyed by ENVO ID + column so the same term is shared across samples.
"""

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK  = Namespace("https://rubalkhali.science/kb/")
SIO  = Namespace("http://semanticscience.org/resource/")
ENVO = Namespace("http://purl.obolibrary.org/obo/ENVO_")
GEO  = Namespace("http://www.opengis.net/ont/geosparql#")
SF   = Namespace("http://www.opengis.net/ont/sf#")

REPO    = Path(__file__).parent.parent
INPUT   = REPO / "data/metadata/env_samples.tsv"
OUT     = Path(__file__).parent / "output" / "eqmgc_sites_env_samples.ttl"
MAP_OUT = Path(__file__).parent / "output" / "maps" / "env_sample_map.tsv"

# Companion site IRIs — same namespace, reused directly
SITE_IRI = {
    "41": RAK["RAK_1000041"],
    "50": RAK["RAK_1000050"],
    "52": RAK["RAK_1000052"],
    "59": RAK["RAK_1000059"],
    "60": RAK["RAK_1000060"],
}

# Material value → env sample class (companion subclasses of sio:SIO_001050)
MATERIAL_CLASS = {
    "Surface soil":     RAK["RAK_0000020"],
    "Deep soil":        RAK["RAK_0000021"],
    "Rhizosphere soil": RAK["RAK_0000022"],
}


def parse_latlon(s):
    m = re.findall(r"([\d.]+)\s*([NS])\s+([\d.]+)\s*([EW])", s)
    if not m:
        return None, None
    lat_val, lat_dir, lon_val, lon_dir = m[0]
    lat = float(lat_val) * (-1 if lat_dir == "S" else 1)
    lon = float(lon_val) * (-1 if lon_dir == "W" else 1)
    return lat, lon


ENVO_PROP = {
    "env_broad_scale": RAK["RAK_2000107"],   # hasEnvBroadScale
    "env_local_scale": RAK["RAK_2000108"],   # hasEnvLocalScale
    "env_medium":      RAK["RAK_2000109"],   # hasEnvMedium
}


def envo_uri(term_str):
    m = re.search(r"ENVO:(\d+)", term_str)
    return ENVO[m.group(1)] if m else None


def main():
    g = Graph()
    g.bind("rak",  RAK)
    g.bind("sio",  SIO)
    g.bind("envo", ENVO)
    g.bind("geo",  GEO)
    g.bind("sf",   SF)
    g.bind("dc",   DC)

    with open(INPUT, newline="", encoding="utf-8") as fh:
        rows = sorted(csv.DictReader(fh, delimiter="\t"), key=lambda r: r["sample_id"].strip())

    seen_sites  = set()
    es_counter  = 100001   # RAK_6100001+
    sp_counter  = 509001   # RAK_P509001+  sampling processes
    map_entries = []       # (sample_id, ena_accession, iri_str)

    for row in rows:
        sample_id = row["sample_id"].strip()
        site_id   = row["site"].strip()
        material  = row.get("material", "").strip()
        ena       = row.get("ena_accession", "").strip()

        site_iri = SITE_IRI.get(site_id)

        # Minimal site triples (companion KG holds the authoritative detail;
        # these keep the EQMGC TTL self-contained when used standalone)
        if site_id not in seen_sites and site_iri:
            seen_sites.add(site_id)
            g.add((site_iri, RDF.type, OWL.NamedIndividual))
            g.add((site_iri, RDF.type, RAK["RAK_0000002"]))
            g.add((site_iri, RDFS.label, Literal(f"EQMGC sampling site {site_id}", lang="en")))
            lat, lon = parse_latlon(row.get("lat_lon", ""))
            if lat is not None:
                loc = RAK[f"loc_site_{site_id}"]
                g.add((loc, RDF.type, OWL.NamedIndividual))
                g.add((loc, RDF.type, SF["Point"]))
                g.add((loc, RDFS.label, Literal(f"Location of site {site_id}", lang="en")))
                g.add((loc, GEO["asWKT"],
                       Literal(f"POINT({lon} {lat})", datatype=GEO["wktLiteral"])))
                g.add((site_iri, SIO["SIO_000008"], loc))   # hasAttribute → location

        # Sequential env sample IRI
        es = RAK[f"RAK_6{es_counter:06d}"]
        map_entries.append((sample_id, ena, str(es)))
        es_counter += 1

        # Material class (more specific companion subclass when available)
        es_class = MATERIAL_CLASS.get(material, SIO["SIO_001050"])
        g.add((es, RDF.type, OWL.NamedIndividual))
        g.add((es, RDF.type, es_class))
        g.add((es, RDFS.label, Literal(f"Environmental sample {sample_id}", lang="en")))
        g.add((es, DC["identifier"], Literal(sample_id)))
        if ena:
            g.add((es, RDFS.seeAlso, URIRef(f"https://identifiers.org/biosample/{ena}")))
        if site_iri:
            sp = RAK[f"RAK_P{sp_counter:06d}"]
            sp_counter += 1
            g.add((sp, RDF.type, OWL.NamedIndividual))
            g.add((sp, RDF.type, RAK["RAK_0000024"]))
            g.add((sp, RDFS.label, Literal(f"Sampling process for {sample_id}", lang="en")))
            g.add((sp, SIO["SIO_000291"], site_iri))   # hasTarget → site (companion pattern)
            g.add((sp, SIO["SIO_000229"], es))          # hasOutput → env sample
            g.add((es, SIO["SIO_000232"], sp))          # isOutputOf → sampling process
            g.add((es, SIO["SIO_000244"], site_iri))    # isDerivedFrom → site (shortcut)

        date = row.get("collection_date", "").strip()
        if date:
            g.add((es, DC["date"], Literal(date, datatype=XSD.date)))

        # ENVO annotations — direct property assertions (no intermediate node)
        for col, prop in ENVO_PROP.items():
            val = row.get(col, "").strip()
            eu  = envo_uri(val)
            if eu:
                g.add((es, prop, eu))

    MAP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(MAP_OUT, "w", newline="", encoding="utf-8") as fh:
        fh.write("sample_id\tena_accession\tiri\n")
        for sample_id, ena, iri in map_entries:
            fh.write(f"{sample_id}\t{ena}\t{iri}\n")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(
        f"Written: {OUT}  ({len(g)} triples, {len(rows)} env samples, {len(seen_sites)} sites)\n"
        f"Written: {MAP_OUT}  ({len(map_entries)} entries)"
    )


if __name__ == "__main__":
    main()

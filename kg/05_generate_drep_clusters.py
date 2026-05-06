#!/usr/bin/env python3
"""
Generate ABox triples for dRep species clusters.

Reads:
  results/drep/data_tables/Cdb.csv    — all genomes + cluster assignment
  results/drep/data_tables/Wdb.csv    — representative genome per cluster
  kg/output/maps/genome_map.tsv       — genome_id → IRI (from 04_generate_assemblies.py)

Output: kg/output/eqmgc_drep_clusters.ttl

IRI scheme: clusters assigned RAK_7500001+ sorted by cluster_id.
Genome IRIs loaded from genome_map.tsv; .fa suffix stripped from dRep filenames.
"""

import csv
import re
from collections import defaultdict
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, DC

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")

REPO       = Path(__file__).parent.parent
CDB        = REPO / "results/drep/data_tables/Cdb.csv"
WDB        = REPO / "results/drep/data_tables/Wdb.csv"
GENOME_MAP = Path(__file__).parent / "output" / "maps" / "genome_map.tsv"
OUT        = Path(__file__).parent / "output" / "eqmgc_drep_clusters.ttl"


def load_genome_map():
    """Load genome_map.tsv → {genome_id: URIRef}."""
    m = {}
    with open(GENOME_MAP, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            m[row["genome_id"].strip()] = URIRef(row["iri"].strip())
    return m


def genome_iri(genome_file, genome_map):
    """Strip .fa suffix and look up genome IRI from map."""
    return genome_map.get(re.sub(r"\.fa$", "", genome_file.strip()))


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("dc",  DC)

    genome_map = load_genome_map()

    representatives = {}
    with open(WDB, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            representatives[row["cluster"].strip()] = row["genome"].strip()

    cluster_members = defaultdict(list)
    with open(CDB, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cluster_members[row["secondary_cluster"].strip()].append(row["genome"].strip())

    cluster_counter = 500001   # RAK_7500001+
    missing = 0

    for cluster_id in sorted(cluster_members.keys()):
        members = cluster_members[cluster_id]
        cl = RAK[f"RAK_7{cluster_counter:06d}"]
        cluster_counter += 1

        g.add((cl, RDF.type, OWL.NamedIndividual))
        g.add((cl, RDF.type, RAK["RAK_0000210"]))
        g.add((cl, RDFS.label, Literal(f"dRep cluster {cluster_id}", lang="en")))
        g.add((cl, DC["identifier"], Literal(cluster_id)))

        rep_filename = representatives.get(cluster_id)

        for genome_file in members:
            gn = genome_iri(genome_file, genome_map)
            if gn is None:
                missing += 1
                continue
            g.add((cl, SIO["SIO_000059"], gn))   # hasMember
            if genome_file == rep_filename:
                g.add((gn, RAK["RAK_2000105"], cl))  # isRepresentativeOf

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(
        f"Written: {OUT}  ({len(g)} triples)\n"
        f"  {len(cluster_members)} clusters\n"
        f"  {sum(len(v) for v in cluster_members.values())} member links\n"
        f"  {missing} genomes not found in genome_map.tsv"
    )


if __name__ == "__main__":
    main()

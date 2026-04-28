#!/usr/bin/env python3
"""
Generate ABox triples for dRep species clusters.

Reads:
  results/drep/data_tables/Cdb.csv  — all genomes + cluster assignment
  results/drep/data_tables/Wdb.csv  — representative genome per cluster

Output: kg/output/eqmgc_drep_clusters.ttl

Each cluster is a RAK_0000210 (dRep species cluster).
Members are linked via sio:hasMember (SIO_000059).
The representative genome is flagged via RAK_2000105 (isRepresentativeOf).
"""

import csv
from pathlib import Path
from collections import defaultdict
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC
import re

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")

REPO   = Path(__file__).parent.parent
CDB    = REPO / "results/drep/data_tables/Cdb.csv"
WDB    = REPO / "results/drep/data_tables/Wdb.csv"
OUT    = Path(__file__).parent / "output" / "eqmgc_drep_clusters.ttl"


def genome_uri(genome_id):
    # Strip .fa suffix if present (dRep uses filename with extension)
    genome_id = re.sub(r"\.fa$", "", genome_id)
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", genome_id)
    return RAK[f"genome_{safe}"]


def cluster_uri(cluster_id):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", cluster_id)
    return RAK[f"cluster_{safe}"]


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("dc", DC)

    # Load representative genome per cluster from Wdb.csv
    # Wdb columns: genome, cluster, score
    representatives = {}  # cluster_id → genome filename
    with open(WDB, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            representatives[row["cluster"].strip()] = row["genome"].strip()

    # Load all cluster members from Cdb.csv
    # Cdb columns: genome, secondary_cluster, ...
    cluster_members = defaultdict(list)
    with open(CDB, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            cluster_id = row["secondary_cluster"].strip()
            genome     = row["genome"].strip()
            cluster_members[cluster_id].append(genome)

    # Build RDF
    for cluster_id, members in cluster_members.items():
        cl = cluster_uri(cluster_id)
        g.add((cl, RDF.type, OWL.NamedIndividual))
        g.add((cl, RDF.type, RAK["RAK_0000210"]))  # dRep species cluster
        g.add((cl, RDFS.label, Literal(f"dRep cluster {cluster_id}", lang="en")))
        g.add((cl, DC["identifier"], Literal(cluster_id)))

        rep_filename = representatives.get(cluster_id)

        for genome_file in members:
            gn = genome_uri(genome_file)
            g.add((cl, SIO["SIO_000059"], gn))  # hasMember

            if genome_file == rep_filename:
                g.add((gn, RAK["RAK_2000105"], cl))  # isRepresentativeOf

    cluster_count = len(cluster_members)
    member_count  = sum(len(v) for v in cluster_members.values())

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(f"Written: {OUT}  ({len(g)} triples, {cluster_count} clusters, {member_count} member links)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Generate ABox triples for dRep species clusters.

Reads:
  results/drep/data_tables/Cdb.csv    — all genomes + cluster assignment
  results/drep/data_tables/Wdb.csv    — representative genome per cluster
  kg/output/maps/genome_map.tsv       — genome_id → IRI (from 04_generate_assemblies.py)

Output: kg/output/rakpr_drep_clusters.ttl

Identifier scheme:
  - Public ID (dc:identifier): SC_001 ... SC_NNN, taken from results/pangenome/cluster_index.tsv
    (pipeline/04_pangenome/01_select_clusters.py); without that file, clusters are numbered by
    sorting on representative genome filename, as that script does by default.
  - dRep secondary_cluster (e.g. "1_1") preserved as dc:source for provenance.
  - IRI: RAK_7500001+, aligned with the SC numbering.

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
CLUSTER_INDEX = REPO / "results/pangenome/cluster_index.tsv"
GENOME_MAP = Path(__file__).parent / "output" / "maps" / "genome_map.tsv"
OUT        = Path(__file__).parent / "output" / "rakpr_drep_clusters.ttl"


def load_genome_map():
    """Load genome_map.tsv → {genome_id: URIRef}."""
    m = {}
    with open(GENOME_MAP, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            m[row["genome_id"].strip()] = URIRef(row["iri"].strip())
    return m


def genome_iri(genome_file, genome_map):
    """Strip .fa (and optional _assembly suffix) and look up genome IRI from map."""
    return genome_map.get(re.sub(r"(_assembly)?\.fa$", "", genome_file.strip()))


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

    missing = 0

    # SC ids from the pipeline's cluster index; otherwise sort by representative genome filename
    sc_of = {}
    if CLUSTER_INDEX.exists():
        with open(CLUSTER_INDEX, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh, delimiter="\t"):
                sc_of[row["secondary_cluster"].strip()] = row["cluster_id"].strip()
        sorted_cluster_ids = sorted(cluster_members.keys(), key=lambda cid: sc_of[cid])
    else:
        print(f"NOTE: {CLUSTER_INDEX} not found; numbering clusters by representative filename")
        sorted_cluster_ids = sorted(cluster_members.keys(), key=lambda cid: representatives.get(cid, ""))

    for n, cluster_id in enumerate(sorted_cluster_ids, start=1):
        members = cluster_members[cluster_id]
        sc_id  = sc_of.get(cluster_id, f"SC_{n:03d}")
        cl     = RAK[f"RAK_7{500000 + int(sc_id[3:]):06d}"]   # RAK_7500001+ aligned with SC numbering

        g.add((cl, RDF.type, OWL.NamedIndividual))
        g.add((cl, RDF.type, RAK["RAK_0001010"]))
        g.add((cl, RDFS.label, Literal(f"species cluster {sc_id}")))
        g.add((cl, DC["identifier"], Literal(sc_id)))
        g.add((cl, DC["source"], Literal(f"dRep secondary_cluster {cluster_id}")))

        rep_filename = representatives.get(cluster_id)

        for genome_file in members:
            gn = genome_iri(genome_file, genome_map)
            if gn is None:
                missing += 1
                continue
            g.add((cl, SIO["SIO_000059"], gn))   # hasMember
            if genome_file == rep_filename:
                g.add((gn, RAK["RAK_2000205"], cl))  # isRepresentativeOf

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

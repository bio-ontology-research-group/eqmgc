#!/usr/bin/env python3
"""
Generate ABox triples for EQMGC genome assemblies and sequencing runs.

Reads:
  catalogue.tsv                              — 722 passing genomes
  data/metadata/ena_submission/reads_runs.tsv — 349 sequencing runs

Output: kg/output/eqmgc_assemblies.ttl

Genome assemblies are RAK_0000203 (genome assembly) or RAK_0000204 (MAG).
Quality is modeled via the SIO measurement pattern:
  - RAK_0000206 (genome quality assessment process) hasOutput →
      RAK_0000207 (completeness value) + RAK_0000208 (contamination value) +
      RAK_0000209 (BUSCO value)
  - RAK_2000103 (hasQualityTier) on the genome node

Sequencing runs are RAK_0000212 (ONT) or RAK_0000213 (PacBio),
linked to the culture sample via sio:hasOutput (the genome came from a run on a sample).
"""

import csv
import re
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")
UO  = Namespace("http://purl.obolibrary.org/obo/UO_")

REPO    = Path(__file__).parent.parent
CATALOGUE   = REPO / "catalogue.tsv"
READS_RUNS  = REPO / "data/metadata/ena_submission/reads_runs.tsv"
OUT         = Path(__file__).parent / "output" / "eqmgc_assemblies.ttl"

# Culture sample TSVs to build sample_name → ENA accession map
CULTURE_TSVS = [
    REPO / "data/metadata/metadata_isolates.tsv",
    REPO / "data/metadata/metadata_enrichments.tsv",
    REPO / "data/metadata/metadata_thermophilic.tsv",
]


def genome_uri(genome_id):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", genome_id)
    return RAK[f"genome_{safe}"]


def culture_sample_uri(sample_name):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", sample_name)
    return RAK[f"cs_{safe}"]


def run_uri(run_alias):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", run_alias)
    return RAK[f"run_{safe}"]


def qc_process_uri(genome_id):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", genome_id)
    return RAK[f"qcproc_{safe}"]


def qc_value_uri(genome_id, metric):
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", genome_id)
    return RAK[f"qcval_{safe}_{metric}"]


def add_genome(g, row):
    genome_id   = row["genome_id"].strip()
    source      = row.get("source_sample", "").strip()
    batch       = row.get("batch", "").strip()
    completeness = row.get("checkm2_completeness", "").strip()
    contamination = row.get("checkm2_contamination", "").strip()
    busco_c     = row.get("busco_complete", "").strip()
    gtdb_tax    = row.get("gtdb_taxonomy", "").strip()
    quality_tier = row.get("quality_tier", "").strip()

    # MAGs come from enrichment batch; isolates are pure cultures
    is_mag = batch in ("enrichment",) or "metagenome" in gtdb_tax.lower()
    genome_class = RAK["RAK_0000204"] if is_mag else RAK["RAK_0000203"]

    gn = genome_uri(genome_id)
    g.add((gn, RDF.type, OWL.NamedIndividual))
    g.add((gn, RDF.type, genome_class))
    g.add((gn, RDFS.label, Literal(f"Genome assembly {genome_id}", lang="en")))
    g.add((gn, DC["identifier"], Literal(genome_id)))

    if quality_tier:
        g.add((gn, RAK["RAK_2000103"], Literal(quality_tier)))  # hasQualityTier

    if gtdb_tax:
        g.add((gn, DC["description"], Literal(gtdb_tax, lang="en")))

    # Link genome → culture sample
    if source:
        g.add((gn, SIO["SIO_000244"], culture_sample_uri(source)))  # isDerivedFrom

    # QC assessment process
    qp = qc_process_uri(genome_id)
    g.add((qp, RDF.type, OWL.NamedIndividual))
    g.add((qp, RDF.type, RAK["RAK_0000206"]))  # genome quality assessment process
    g.add((qp, RDFS.label, Literal(f"Quality assessment of {genome_id}", lang="en")))
    g.add((qp, SIO["SIO_000291"], gn))  # hasTarget → genome

    # Completeness measurement value
    if completeness:
        cv = qc_value_uri(genome_id, "completeness")
        g.add((cv, RDF.type, OWL.NamedIndividual))
        g.add((cv, RDF.type, RAK["RAK_0000207"]))  # genome completeness value
        g.add((cv, RDFS.label, Literal(f"CheckM2 completeness of {genome_id}", lang="en")))
        g.add((cv, RAK["RAK_2000100"], Literal(float(completeness), datatype=XSD.double)))
        g.add((cv, SIO["SIO_000221"], UO["0000187"]))  # hasUnit → percent
        g.add((cv, SIO["SIO_000232"], qp))  # isOutputOf → qc process
        g.add((qp, SIO["SIO_000229"], cv))  # hasOutput

    # Contamination measurement value
    if contamination:
        contv = qc_value_uri(genome_id, "contamination")
        g.add((contv, RDF.type, OWL.NamedIndividual))
        g.add((contv, RDF.type, RAK["RAK_0000208"]))  # genome contamination value
        g.add((contv, RDFS.label, Literal(f"CheckM2 contamination of {genome_id}", lang="en")))
        g.add((contv, RAK["RAK_2000101"], Literal(float(contamination), datatype=XSD.double)))
        g.add((contv, SIO["SIO_000221"], UO["0000187"]))  # hasUnit → percent
        g.add((contv, SIO["SIO_000232"], qp))
        g.add((qp, SIO["SIO_000229"], contv))

    # BUSCO completeness value
    if busco_c:
        bv = qc_value_uri(genome_id, "busco")
        g.add((bv, RDF.type, OWL.NamedIndividual))
        g.add((bv, RDF.type, RAK["RAK_0000209"]))  # BUSCO completeness value
        g.add((bv, RDFS.label, Literal(f"BUSCO completeness of {genome_id}", lang="en")))
        g.add((bv, RAK["RAK_2000102"], Literal(float(busco_c), datatype=XSD.double)))
        g.add((bv, SIO["SIO_000221"], UO["0000187"]))
        g.add((bv, SIO["SIO_000232"], qp))
        g.add((qp, SIO["SIO_000229"], bv))


def add_sequencing_run(g, row):
    run_alias   = row["run_alias"].strip()
    sample_name = row["sample_alias"].strip()
    platform    = row.get("platform", "").strip()
    instrument  = row.get("instrument", "").strip()
    model       = row.get("basecall_model", "").strip()
    ena_run     = row.get("ena_run_accession", "").strip()

    run_class = RAK["RAK_0000213"] if "PACBIO" in platform.upper() else RAK["RAK_0000212"]

    rn = run_uri(run_alias)
    g.add((rn, RDF.type, OWL.NamedIndividual))
    g.add((rn, RDF.type, run_class))
    g.add((rn, RDFS.label, Literal(f"Sequencing run {run_alias}", lang="en")))
    g.add((rn, DC["identifier"], Literal(run_alias)))

    if ena_run:
        g.add((rn, DC["identifier"], Literal(ena_run)))

    # Platform + instrument as literal annotations
    if instrument:
        g.add((rn, DC["description"], Literal(f"{platform} / {instrument}", lang="en")))
    if model:
        g.add((rn, DC["description"], Literal(f"basecall model: {model}", lang="en")))

    # Link run → culture sample (run is performed on the sample)
    g.add((rn, SIO["SIO_000291"], culture_sample_uri(sample_name)))  # hasTarget


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("uo", UO)
    g.bind("dc", DC)

    genome_count = 0
    with open(CATALOGUE, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            add_genome(g, row)
            genome_count += 1

    run_count = 0
    if READS_RUNS.exists():
        with open(READS_RUNS, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            for row in reader:
                add_sequencing_run(g, row)
                run_count += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(f"Written: {OUT}  ({len(g)} triples, {genome_count} genomes, {run_count} runs)")


if __name__ == "__main__":
    main()

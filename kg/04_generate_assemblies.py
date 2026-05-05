#!/usr/bin/env python3
"""
Generate ABox triples for EQMGC genome assemblies, sequencing runs, and QC.

Reads:
  data/metadata/ena_submission/assemblies.tsv  — primary assemblies (all 349)
  data/metadata/ena_submission/mags.tsv        — MAGs with parent assembly link (543)
  catalogue.tsv                                — 722 passing genomes with QC metrics
  data/metadata/ena_submission/reads_runs.tsv  — 349 sequencing runs

Output: kg/output/eqmgc_assemblies.ttl

Process chains:

  Isolate / thermophilic (ASSEMBLY_TYPE = "clone or isolate"):
    ReadsDataset → AssemblyProcess → GenomeAssembly (RAK_0000203) → QCProcess → measurements

  Enrichment / bad-quality isolate (ASSEMBLY_TYPE = "primary metagenome"):
    ReadsDataset → AssemblyProcess → MetagenomeAssembly (RAK_0000217)
                                          → BinningProcess (RAK_0000218)
                                              → MAG (RAK_0000204) → QCProcess → measurements

RAK_0000217 (metagenome assembly) is a subclass of RAK_0000203 (genome assembly);
MAG (RAK_0000204) is also a subclass of RAK_0000203. Both share assembly provenance
properties. Only RAK_0000203 direct instances and RAK_0000204 instances are QC targets.
"""

import csv
import re
from collections import defaultdict
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")
UO  = Namespace("http://purl.obolibrary.org/obo/UO_")

REPO       = Path(__file__).parent.parent
ASSEMBLIES = REPO / "data/metadata/ena_submission/assemblies.tsv"
MAGS       = REPO / "data/metadata/ena_submission/mags.tsv"
CATALOGUE  = REPO / "catalogue.tsv"
READS_RUNS = REPO / "data/metadata/ena_submission/reads_runs.tsv"
OUT        = Path(__file__).parent / "output" / "eqmgc_assemblies.ttl"

PROGRAM_TO_SOFTWARE = {
    "Flye 2.9.5":     RAK["software_flye_2_9_5"],
    "hifiasm 0.25.0": RAK["software_hifiasm_0_25_0"],
    "metabat2 2.15.0": RAK["software_metabat2_2_15_0"],
}


def safe(s):
    return re.sub(r"[^A-Za-z0-9_\-]", "_", s)


def genome_uri(genome_id):
    return RAK[f"genome_{safe(genome_id)}"]


def metasm_uri(assemblyname):
    return RAK[f"metasm_{safe(assemblyname)}"]


def culture_sample_uri(sample_name):
    return RAK[f"cs_{safe(sample_name)}"]


def run_uri(run_alias):
    return RAK[f"run_{safe(run_alias)}"]


def reads_dataset_uri(run_alias):
    return RAK[f"reads_{safe(run_alias)}"]


def assembly_process_uri(assemblyname):
    return RAK[f"asmproc_{safe(assemblyname)}"]


def binning_process_uri(parent_assemblyname):
    return RAK[f"binproc_{safe(parent_assemblyname)}"]


def qc_process_uri(genome_id):
    return RAK[f"qcproc_{safe(genome_id)}"]


def qc_value_uri(genome_id, metric):
    return RAK[f"qcval_{safe(genome_id)}_{metric}"]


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
    if instrument:
        g.add((rn, DC["description"], Literal(f"{platform} / {instrument}", lang="en")))
    if model:
        g.add((rn, DC["description"], Literal(f"basecall model: {model}", lang="en")))

    # Process chain: CultureSample → SequencingRun → ReadsDataset
    g.add((rn, SIO["SIO_000230"], culture_sample_uri(sample_name)))  # hasInput
    rd = reads_dataset_uri(run_alias)
    g.add((rd, RDF.type, OWL.NamedIndividual))
    g.add((rd, RDF.type, RAK["RAK_0000215"]))
    g.add((rd, RDFS.label, Literal(f"Reads dataset from run {run_alias}", lang="en")))
    g.add((rd, DC["identifier"], Literal(run_alias)))
    g.add((rn, SIO["SIO_000229"], rd))   # hasOutput → reads dataset
    g.add((rd, SIO["SIO_000232"], rn))   # isOutputOf → sequencing run


def add_assembly_process(g, assemblyname, sample_alias, program, run_aliases, output_iri):
    """Create AssemblyProcess with hasInput(reads) and hasOutput(assembly)."""
    ap = assembly_process_uri(assemblyname)
    g.add((ap, RDF.type, OWL.NamedIndividual))
    g.add((ap, RDF.type, RAK["RAK_0000205"]))
    g.add((ap, RDFS.label, Literal(f"Assembly process for {assemblyname}", lang="en")))
    g.add((ap, SIO["SIO_000229"], output_iri))   # hasOutput → assembly
    g.add((output_iri, SIO["SIO_000232"], ap))   # isOutputOf
    for run_alias in run_aliases:
        g.add((ap, SIO["SIO_000230"], reads_dataset_uri(run_alias)))  # hasInput
    sw = PROGRAM_TO_SOFTWARE.get(program)
    if sw:
        g.add((ap, SIO["SIO_000339"], sw))       # isSpecifiedBy → software


def add_qc(g, genome_id, qc_row):
    """Create QCProcess and measurement value nodes from catalogue row."""
    gn = genome_uri(genome_id)
    completeness  = qc_row.get("checkm2_completeness", "").strip()
    contamination = qc_row.get("checkm2_contamination", "").strip()
    busco_c       = qc_row.get("busco_complete", "").strip()
    quality_tier  = qc_row.get("quality_tier", "").strip()
    gtdb_tax      = qc_row.get("gtdb_taxonomy", "").strip()

    if quality_tier:
        g.add((gn, RAK["RAK_2000103"], Literal(quality_tier)))
    if gtdb_tax:
        g.add((gn, DC["description"], Literal(gtdb_tax, lang="en")))

    qp = qc_process_uri(genome_id)
    g.add((qp, RDF.type, OWL.NamedIndividual))
    g.add((qp, RDF.type, RAK["RAK_0000206"]))
    g.add((qp, RDFS.label, Literal(f"Quality assessment of {genome_id}", lang="en")))
    g.add((qp, SIO["SIO_000291"], gn))           # hasTarget → genome

    if completeness:
        cv = qc_value_uri(genome_id, "completeness")
        g.add((cv, RDF.type, OWL.NamedIndividual))
        g.add((cv, RDF.type, RAK["RAK_0000207"]))
        g.add((cv, RDFS.label, Literal(f"CheckM2 completeness of {genome_id}", lang="en")))
        g.add((cv, RAK["RAK_2000100"], Literal(float(completeness), datatype=XSD.double)))
        g.add((cv, SIO["SIO_000221"], UO["0000187"]))
        g.add((cv, SIO["SIO_000232"], qp))
        g.add((qp, SIO["SIO_000229"], cv))

    if contamination:
        contv = qc_value_uri(genome_id, "contamination")
        g.add((contv, RDF.type, OWL.NamedIndividual))
        g.add((contv, RDF.type, RAK["RAK_0000208"]))
        g.add((contv, RDFS.label, Literal(f"CheckM2 contamination of {genome_id}", lang="en")))
        g.add((contv, RAK["RAK_2000101"], Literal(float(contamination), datatype=XSD.double)))
        g.add((contv, SIO["SIO_000221"], UO["0000187"]))
        g.add((contv, SIO["SIO_000232"], qp))
        g.add((qp, SIO["SIO_000229"], contv))

    if busco_c:
        bv = qc_value_uri(genome_id, "busco")
        g.add((bv, RDF.type, OWL.NamedIndividual))
        g.add((bv, RDF.type, RAK["RAK_0000209"]))
        g.add((bv, RDFS.label, Literal(f"BUSCO completeness of {genome_id}", lang="en")))
        g.add((bv, RAK["RAK_2000102"], Literal(float(busco_c), datatype=XSD.double)))
        g.add((bv, SIO["SIO_000221"], UO["0000187"]))
        g.add((bv, SIO["SIO_000232"], qp))
        g.add((qp, SIO["SIO_000229"], bv))


def add_isolate_assembly(g, row, sample_to_runs, qc_index):
    """
    Primary assembly for a clone-or-isolate sample.
    Genome is typed RAK_0000203 and goes directly to QC.
    genome_id in catalogue = sample_alias in assemblies.tsv.
    """
    sample_alias  = row["sample_alias"].strip()
    assemblyname  = row["ASSEMBLYNAME"].strip()
    program       = row.get("PROGRAM", "").strip()
    coverage      = row.get("COVERAGE", "").strip()
    ena_asm       = row.get("ena_assembly_accession", "").strip()

    gn = genome_uri(sample_alias)
    g.add((gn, RDF.type, OWL.NamedIndividual))
    g.add((gn, RDF.type, RAK["RAK_0000203"]))
    g.add((gn, RDFS.label, Literal(f"Genome assembly {sample_alias}", lang="en")))
    g.add((gn, DC["identifier"], Literal(sample_alias)))
    if ena_asm:
        g.add((gn, DC["identifier"], Literal(ena_asm)))
    g.add((gn, SIO["SIO_000244"], culture_sample_uri(sample_alias)))  # isDerivedFrom

    add_assembly_process(g, assemblyname, sample_alias, program,
                         sample_to_runs.get(sample_alias, []), gn)

    if sample_alias in qc_index:
        add_qc(g, sample_alias, qc_index[sample_alias])


def add_metagenome_assembly(g, row, sample_to_runs, parent_to_mags, mag_index, qc_index):
    """
    Primary metagenome assembly for enrichment/bad-quality-isolate samples.
    Assembly is typed RAK_0000217 (metagenome assembly, subclass of RAK_0000203).
    A single BinningProcess takes the assembly and outputs each MAG (RAK_0000204).
    Each MAG then gets its own QCProcess.
    """
    sample_alias  = row["sample_alias"].strip()
    assemblyname  = row["ASSEMBLYNAME"].strip()
    program       = row.get("PROGRAM", "").strip()
    ena_asm       = row.get("ena_assembly_accession", "").strip()

    # Primary metagenome assembly node
    ma = metasm_uri(assemblyname)
    g.add((ma, RDF.type, OWL.NamedIndividual))
    g.add((ma, RDF.type, RAK["RAK_0000217"]))
    g.add((ma, RDFS.label, Literal(f"Metagenome assembly {assemblyname}", lang="en")))
    g.add((ma, DC["identifier"], Literal(assemblyname)))
    if ena_asm:
        g.add((ma, DC["identifier"], Literal(ena_asm)))
    g.add((ma, SIO["SIO_000244"], culture_sample_uri(sample_alias)))  # isDerivedFrom

    add_assembly_process(g, assemblyname, sample_alias, program,
                         sample_to_runs.get(sample_alias, []), ma)

    # Binning process: MetagenomeAssembly → BinningProcess → MAG(s)
    mags_for_asm = parent_to_mags.get(assemblyname, [])
    if not mags_for_asm:
        return

    bp = binning_process_uri(assemblyname)
    g.add((bp, RDF.type, OWL.NamedIndividual))
    g.add((bp, RDF.type, RAK["RAK_0000218"]))
    g.add((bp, RDFS.label, Literal(f"Binning process for {assemblyname}", lang="en")))
    g.add((bp, SIO["SIO_000230"], ma))           # hasInput → metagenome assembly
    g.add((ma, SIO["SIO_000244"], culture_sample_uri(sample_alias)))
    g.add((bp, SIO["SIO_000339"], PROGRAM_TO_SOFTWARE["metabat2 2.15.0"]))  # isSpecifiedBy

    for genome_id in mags_for_asm:
        mag_row = mag_index.get(genome_id, {})
        coverage = mag_row.get("COVERAGE", "").strip()
        ena_asm  = mag_row.get("ena_assembly_accession", "").strip()

        mn = genome_uri(genome_id)
        g.add((mn, RDF.type, OWL.NamedIndividual))
        g.add((mn, RDF.type, RAK["RAK_0000204"]))
        g.add((mn, RDFS.label, Literal(f"MAG {genome_id}", lang="en")))
        g.add((mn, DC["identifier"], Literal(genome_id)))
        if ena_asm:
            g.add((mn, DC["identifier"], Literal(ena_asm)))
        g.add((bp, SIO["SIO_000229"], mn))        # hasOutput → MAG
        g.add((mn, SIO["SIO_000232"], bp))        # isOutputOf → binning process
        g.add((mn, SIO["SIO_000244"], culture_sample_uri(sample_alias)))  # isDerivedFrom (shortcut)

        if genome_id in qc_index:
            add_qc(g, genome_id, qc_index[genome_id])


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("uo",  UO)
    g.bind("dc",  DC)

    # Load catalogue → QC metrics index
    qc_index = {}
    with open(CATALOGUE, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            qc_index[row["genome_id"].strip()] = row

    # Load mags.tsv → MAG index and parent→MAGs mapping
    mag_index = {}
    parent_to_mags = defaultdict(list)
    with open(MAGS, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            gid = row["genome_id"].strip()
            parent = row["parent_assembly_name"].strip()
            mag_index[gid] = row
            parent_to_mags[parent].append(gid)

    # Load reads_runs → sample→runs index + add sequencing run triples
    sample_to_runs = defaultdict(list)
    run_count = 0
    with open(READS_RUNS, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            sample_to_runs[row["sample_alias"].strip()].append(row["run_alias"].strip())
            add_sequencing_run(g, row)
            run_count += 1

    # Process primary assemblies
    isolate_count = metagenome_count = 0
    with open(ASSEMBLIES, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["ASSEMBLY_TYPE"].strip() == "clone or isolate":
                add_isolate_assembly(g, row, sample_to_runs, qc_index)
                isolate_count += 1
            else:
                add_metagenome_assembly(g, row, sample_to_runs, parent_to_mags, mag_index, qc_index)
                metagenome_count += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(
        f"Written: {OUT}  ({len(g)} triples)\n"
        f"  {run_count} sequencing runs\n"
        f"  {isolate_count} isolate assemblies (direct QC)\n"
        f"  {metagenome_count} metagenome assemblies → binning → MAGs"
    )


if __name__ == "__main__":
    main()

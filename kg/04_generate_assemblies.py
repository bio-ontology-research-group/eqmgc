#!/usr/bin/env python3
"""
Generate ABox triples for RAK-PR genome assemblies, sequencing runs, QC, and taxonomy.

Reads:
  kg/output/maps/culture_sample_map.tsv          — from 03_generate_culture_samples.py
  data/metadata/ena_submission/assemblies.tsv    — primary assemblies (349)
  data/metadata/ena_submission/mags.tsv          — MAGs (543)
  catalogue.tsv                                  — 722 passing genomes with QC metrics
  data/metadata/ena_submission/reads_runs.tsv    — 349 sequencing runs

Output:
  kg/output/rakpr_assemblies.ttl
  kg/output/maps/genome_map.tsv                  — genome_id → IRI (read by gen 05)

IRI scheme (sequential, sorted by stable key; see IRI_REGISTRY.md):
  Reads datasets:            RAK_7100001+  sorted by run_alias
  ONT sequencing runs:       RAK_P501001+  sorted by run_alias, ONT only
  PacBio sequencing runs:    RAK_P502001+  sorted by run_alias, PacBio only
  Isolate genome assemblies: RAK_7200001+  sorted by ASSEMBLYNAME (clone-or-isolate)
  Metagenome assemblies:     RAK_7300001+  sorted by ASSEMBLYNAME (primary metagenome)
  MAGs:                      RAK_7400001+  sorted by genome_id
  Genome assembly processes: RAK_P503001+  sorted by ASSEMBLYNAME (all assemblies)
  Binning processes:         RAK_P504001+  sorted by parent_assembly_name
  QC processes:              RAK_P505001+  sorted by genome_id from catalogue
  QC completeness values:    RAK_4100001+  sorted by genome_id
  QC contamination values:   RAK_4101001+  sorted by genome_id
  QC BUSCO values:           RAK_4102001+  sorted by genome_id
  Taxonomy processes:        RAK_P506001+  sorted by genome_id (only if gtdb_taxonomy present)
  Taxonomy annotations:      RAK_4104001+  sorted by genome_id (only if gtdb_taxonomy present)
  Organisms:                 RAK_6400001+  sorted by genome_id (one per catalogue genome; typed
                                           obo:NCBITaxon_<id>; genome isDerivedFrom organism,
                                           organism isDerivedFrom culture sample)

Process chains:
  Isolate / thermophilic (ASSEMBLY_TYPE = clone or isolate):
    ReadsDataset → AssemblyProcess → GenomeAssembly (RAK_0001003)
                                         → QCProcess → measurements
                                         → TaxonomyProcess → TaxAnnotation (if GTDB present)

  Enrichment / bad-quality isolate (ASSEMBLY_TYPE = primary metagenome):
    ReadsDataset → AssemblyProcess → MetagenomeAssembly (RAK_0001017)
                                         → BinningProcess (RAK_0001018)
                                             → MAG (RAK_0001004)
                                                 → QCProcess → measurements
                                                 → TaxonomyProcess → TaxAnnotation (if GTDB present)
"""

import csv
from collections import defaultdict
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")
UO  = Namespace("http://purl.obolibrary.org/obo/UO_")
OBO = Namespace("http://purl.obolibrary.org/obo/")

REPO            = Path(__file__).parent.parent
ASSEMBLIES      = REPO / "data/metadata/ena_submission/assemblies.tsv"
MAGS            = REPO / "data/metadata/ena_submission/mags.tsv"
CATALOGUE       = REPO / "catalogue.tsv"
READS_RUNS      = REPO / "data/metadata/ena_submission/reads_runs.tsv"
CULTURES_ENA    = REPO / "data/metadata/ena_submission/cultures_ena.tsv"
BINNED_SAMPLES  = REPO / "data/metadata/ena_submission/binned_biosamples.tsv"
TAXIDS_RECEIVED = REPO / "data/metadata/ena_submission/taxids_received.tsv"
CULTURE_MAP_IN    = Path(__file__).parent / "output" / "maps" / "culture_sample_map.tsv"
DNA_EXTRACT_MAP_IN = Path(__file__).parent / "output" / "maps" / "dna_extract_map.tsv"
OUT               = Path(__file__).parent / "output" / "rakpr_assemblies.ttl"
GENOME_MAP_OUT    = Path(__file__).parent / "output" / "maps" / "genome_map.tsv"

# Software individual IRIs (RAK_S000001–7; defined in TBox by gen 01)
SW_FLYE     = RAK["RAK_S000001"]   # Flye 2.9.5
SW_HIFIASM  = RAK["RAK_S000002"]   # hifiasm 0.25.0
SW_METABAT2 = RAK["RAK_S000003"]   # MetaBat2 2.15.0
SW_CHECKM2  = RAK["RAK_S000004"]   # CheckM2 1.0.2
SW_BUSCO    = RAK["RAK_S000005"]   # BUSCO 5.8.3
SW_GTDBTK   = RAK["RAK_S000006"]   # GTDB-Tk 2.6.1
SW_FLYE291  = RAK["RAK_S000007"]   # Flye 2.9.1 (pilot-stage enrichment assemblies)

PROGRAM_TO_SOFTWARE = {
    "Flye 2.9.5":      SW_FLYE,
    "Flye 2.9.1":      SW_FLYE291,
    "hifiasm 0.25.0":  SW_HIFIASM,
    "metabat2 2.15.0": SW_METABAT2,
}


def load_culture_map():
    """Load culture_sample_map.tsv → {sample_name: URIRef}."""
    m = {}
    with open(CULTURE_MAP_IN, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            m[row["sample_name"].strip()] = URIRef(row["iri"].strip())
    return m


def load_dna_extract_map():
    """Load dna_extract_map.tsv (written by gen 06) → {run_alias: URIRef}.

    Per the canonical process chain, SequencingRun hasInput → DNAExtract
    (not the culture sample directly). Gen 06 emits one row per run_alias,
    with D-series ONT and PacBio runs sharing the same extract IRI.
    """
    m = {}
    with open(DNA_EXTRACT_MAP_IN, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            m[row["run_alias"].strip()] = URIRef(row["extract_iri"].strip())
    return m


def build_iri_maps():
    """Pre-assign all IRIs by sorting inputs. Returns nested dict of maps."""
    maps = {
        "run":      {},   # run_alias → run_iri (process)
        "reads":    {},   # run_alias → reads_iri (dataset)
        "asm_proc": {},   # ASSEMBLYNAME → assembly_process_iri
        "genome":   {},   # genome_id → genome_iri (isolates + MAGs)
        "metasm":   {},   # ASSEMBLYNAME → metagenome_assembly_iri
        "bin_proc": {},   # parent_assembly_name → binning_process_iri
        "qc_proc":      {},   # genome_id → qc_process_iri
        "qc_comp":      {},   # genome_id → completeness_value_iri
        "qc_comp_qual": {},   # genome_id → CheckM2 completeness quality_iri
        "qc_cont_qual": {},   # genome_id → contamination quality_iri
        "qc_busco_qual":{},   # genome_id → BUSCO completeness quality_iri
        "qc_cont":  {},   # genome_id → contamination_value_iri
        "qc_busco": {},   # genome_id → busco_value_iri
        "cov":      {},   # genome_id → coverage_value_iri
        "tax_proc": {},   # genome_id → taxonomy_process_iri
        "tax_ann":  {},   # genome_id → taxonomy_annotation_iri
    }

    # Sequencing runs: sort by run_alias; separate counters for ONT and PacBio
    with open(READS_RUNS, newline="", encoding="utf-8") as fh:
        runs = sorted(csv.DictReader(fh, delimiter="\t"), key=lambda r: r["run_alias"].strip())

    ont_c = 501001
    pac_c = 502001
    rd_c  = 100001
    for row in runs:
        ra   = row["run_alias"].strip()
        plat = row.get("platform", "").strip().upper()
        maps["reads"][ra] = RAK[f"RAK_7{rd_c:06d}"]
        rd_c += 1
        if "PACBIO" in plat:
            maps["run"][ra] = RAK[f"RAK_P{pac_c:06d}"]
            pac_c += 1
        else:
            maps["run"][ra] = RAK[f"RAK_P{ont_c:06d}"]
            ont_c += 1

    # Primary assemblies: separate by type, sort each by ASSEMBLYNAME
    isolate_rows = []
    meta_rows    = []
    with open(ASSEMBLIES, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["ASSEMBLY_TYPE"].strip() == "clone or isolate":
                isolate_rows.append(row)
            else:
                meta_rows.append(row)
    isolate_rows.sort(key=lambda r: r["ASSEMBLYNAME"].strip())
    meta_rows.sort(key=lambda r:    r["ASSEMBLYNAME"].strip())

    # Assembly process IRIs: all assemblies merged and re-sorted by ASSEMBLYNAME
    asm_proc_c = 503001
    for row in sorted(isolate_rows + meta_rows, key=lambda r: r["ASSEMBLYNAME"].strip()):
        maps["asm_proc"][row["ASSEMBLYNAME"].strip()] = RAK[f"RAK_P{asm_proc_c:06d}"]
        asm_proc_c += 1

    iso_c = 200001
    for row in isolate_rows:
        maps["genome"][row["sample_alias"].strip()] = RAK[f"RAK_7{iso_c:06d}"]
        iso_c += 1

    meta_c = 300001
    for row in meta_rows:
        maps["metasm"][row["ASSEMBLYNAME"].strip()] = RAK[f"RAK_7{meta_c:06d}"]
        meta_c += 1

    # MAGs and binning processes
    with open(MAGS, newline="", encoding="utf-8") as fh:
        mag_rows = sorted(csv.DictReader(fh, delimiter="\t"), key=lambda r: r["genome_id"].strip())

    mag_c = 400001
    for row in mag_rows:
        maps["genome"][row["genome_id"].strip()] = RAK[f"RAK_7{mag_c:06d}"]
        mag_c += 1

    bin_c = 504001
    for name in sorted(set(r["parent_assembly_name"].strip() for r in mag_rows)):
        maps["bin_proc"][name] = RAK[f"RAK_P{bin_c:06d}"]
        bin_c += 1

    # QC and taxonomy IRIs: sort by genome_id from catalogue
    with open(CATALOGUE, newline="", encoding="utf-8") as fh:
        cat_rows = sorted(csv.DictReader(fh, delimiter="\t"), key=lambda r: r["genome_id"].strip())

    maps["organism"] = {}   # genome_id → organism_iri (RAK_6400001+)
    org_c           = 400001
    qc_proc_c       = 505001
    qc_comp_c       = 100001
    qc_cont_c       = 101001
    qc_busco_c      = 102001
    qc_comp_qual_c  = 100001   # RAK_5; aligned 1:1 with qc_comp values
    qc_cont_qual_c  = 101001
    qc_busco_qual_c = 102001
    cov_c           = 103001
    tax_proc_c      = 506001
    tax_ann_c       = 104001
    for row in cat_rows:
        gid = row["genome_id"].strip()
        maps["qc_proc"][gid]       = RAK[f"RAK_P{qc_proc_c:06d}"]
        maps["qc_comp"][gid]       = RAK[f"RAK_4{qc_comp_c:06d}"]
        maps["qc_cont"][gid]       = RAK[f"RAK_4{qc_cont_c:06d}"]
        maps["qc_busco"][gid]      = RAK[f"RAK_4{qc_busco_c:06d}"]
        maps["qc_comp_qual"][gid]  = RAK[f"RAK_5{qc_comp_qual_c:06d}"]
        maps["qc_cont_qual"][gid]  = RAK[f"RAK_5{qc_cont_qual_c:06d}"]
        maps["qc_busco_qual"][gid] = RAK[f"RAK_5{qc_busco_qual_c:06d}"]
        maps["cov"][gid]           = RAK[f"RAK_4{cov_c:06d}"]
        maps["organism"][gid]      = RAK[f"RAK_6{org_c:06d}"]
        org_c           += 1
        qc_proc_c       += 1
        qc_comp_c       += 1
        qc_cont_c       += 1
        qc_busco_c      += 1
        qc_comp_qual_c  += 1
        qc_cont_qual_c  += 1
        qc_busco_qual_c += 1
        cov_c           += 1
        if row.get("gtdb_taxonomy", "").strip():
            maps["tax_proc"][gid] = RAK[f"RAK_P{tax_proc_c:06d}"]
            maps["tax_ann"][gid]  = RAK[f"RAK_4{tax_ann_c:06d}"]
            tax_proc_c += 1
            tax_ann_c  += 1

    return maps, runs


def add_sequencing_run(g, row, maps, dna_extract_map):
    run_alias   = row["run_alias"].strip()
    platform    = row.get("platform", "").strip()
    instrument  = row.get("instrument", "").strip()
    model       = row.get("basecall_model", "").strip()
    ena_run     = row.get("ena_run_accession", "").strip()

    rn = maps["run"][run_alias]
    run_class = RAK["RAK_0001013"] if "PACBIO" in platform.upper() else RAK["RAK_0001012"]

    g.add((rn, RDF.type, OWL.NamedIndividual))
    g.add((rn, RDF.type, run_class))
    g.add((rn, RDFS.label, Literal(f"Sequencing run {run_alias}")))
    g.add((rn, DC["identifier"], Literal(run_alias)))
    if instrument:
        g.add((rn, DC["description"], Literal(f"{platform} / {instrument}")))
    if model:
        g.add((rn, DC["description"], Literal(f"basecall model: {model}")))

    extract = dna_extract_map.get(run_alias)
    if extract:
        g.add((rn, SIO["SIO_000230"], extract))   # hasInput → DNA extract (RAK_0000040)

    rd = maps["reads"][run_alias]
    g.add((rd, RDF.type, OWL.NamedIndividual))
    g.add((rd, RDF.type, RAK["RAK_0000063"]))   # FASTQ Dataset — companion class
    g.add((rd, RDFS.label, Literal(f"Reads dataset from run {run_alias}")))
    g.add((rd, DC["identifier"], Literal(run_alias)))
    if ena_run:
        g.add((rd, RDFS.seeAlso, URIRef(f"https://identifiers.org/insdc.run/{ena_run}")))
    g.add((rn, SIO["SIO_000229"], rd))          # hasOutput → reads dataset
    g.add((rd, SIO["SIO_000232"], rn))          # isOutputOf → sequencing run


def add_assembly_process(g, assemblyname, program, run_aliases, output_iri, maps):
    ap = maps["asm_proc"][assemblyname]
    g.add((ap, RDF.type, OWL.NamedIndividual))
    g.add((ap, RDF.type, RAK["RAK_0001005"]))
    g.add((ap, RDFS.label, Literal(f"Assembly process for {assemblyname}")))
    g.add((ap, SIO["SIO_000229"], output_iri))   # hasOutput → assembly
    g.add((output_iri, SIO["SIO_000232"], ap))   # isOutputOf
    for run_alias in run_aliases:
        if run_alias in maps["reads"]:
            g.add((ap, SIO["SIO_000230"], maps["reads"][run_alias]))  # hasInput → reads
    sw = PROGRAM_TO_SOFTWARE.get(program)
    if sw:
        g.add((ap, SIO["SIO_000339"], sw))       # isSpecifiedBy → software


def add_qc(g, genome_id, qc_row, genome_iri, maps):
    completeness  = qc_row.get("checkm2_completeness", "").strip()
    contamination = qc_row.get("checkm2_contamination", "").strip()
    busco_c       = qc_row.get("busco_complete", "").strip()
    quality_tier  = qc_row.get("quality_tier", "").strip()

    if quality_tier:
        g.add((genome_iri, RAK["RAK_2000203"], Literal(quality_tier)))

    # ── QC measurement process (canonical measurement pattern; see schema doc Module 5)
    qp = maps["qc_proc"][genome_id]
    g.add((qp, RDF.type, OWL.NamedIndividual))
    g.add((qp, RDF.type, RAK["RAK_0001006"]))
    g.add((qp, RDFS.label, Literal(f"Quality assessment of {genome_id}")))
    g.add((qp, SIO["SIO_000291"], genome_iri))     # hasTarget → bearer (genome / MAG)
    g.add((qp, SIO["SIO_000339"], SW_CHECKM2))     # isSpecifiedBy → CheckM2
    g.add((qp, SIO["SIO_000339"], SW_BUSCO))       # isSpecifiedBy → BUSCO

    if completeness:
        emit_qc_measurement(
            g, genome_iri, qp,
            value_iri   = maps["qc_comp"][genome_id],
            quality_iri = maps["qc_comp_qual"][genome_id],
            value_class = RAK["RAK_0001007"],
            qual_class  = RAK["RAK_0001028"],     # CheckM2 completeness quality
            value_label = f"CheckM2 completeness value of {genome_id}",
            qual_label  = f"CheckM2 completeness of {genome_id}",
            value_prop  = RAK["RAK_2000200"],
            value_num   = float(completeness),
        )

    if contamination:
        emit_qc_measurement(
            g, genome_iri, qp,
            value_iri   = maps["qc_cont"][genome_id],
            quality_iri = maps["qc_cont_qual"][genome_id],
            value_class = RAK["RAK_0001008"],
            qual_class  = RAK["RAK_0001030"],     # genome contamination quality
            value_label = f"CheckM2 contamination value of {genome_id}",
            qual_label  = f"contamination of {genome_id}",
            value_prop  = RAK["RAK_2000201"],
            value_num   = float(contamination),
        )

    if busco_c:
        emit_qc_measurement(
            g, genome_iri, qp,
            value_iri   = maps["qc_busco"][genome_id],
            quality_iri = maps["qc_busco_qual"][genome_id],
            value_class = RAK["RAK_0001009"],
            qual_class  = RAK["RAK_0001029"],     # BUSCO completeness quality
            value_label = f"BUSCO completeness value of {genome_id}",
            qual_label  = f"BUSCO completeness of {genome_id}",
            value_prop  = RAK["RAK_2000202"],
            value_num   = float(busco_c),
        )


def emit_qc_measurement(g, bearer, process,
                        value_iri, quality_iri,
                        value_class, qual_class,
                        value_label, qual_label,
                        value_prop, value_num):
    """Emit the canonical 4-individual measurement pattern for one QC metric.

    Per docs/MEASUREMENT_PATTERN.md (companion 2026-05-07 audit): every measurement
    reifies into bearer / quality / value / process with bidirectional edges.
    Every direction asserted directly (ELK is OWL 2 EL — no inverse reasoning).
    """
    # Quality individual
    g.add((quality_iri, RDF.type, OWL.NamedIndividual))
    g.add((quality_iri, RDF.type, qual_class))
    g.add((quality_iri, RDFS.label, Literal(qual_label)))

    # Value individual
    g.add((value_iri, RDF.type, OWL.NamedIndividual))
    g.add((value_iri, RDF.type, value_class))
    g.add((value_iri, RDFS.label, Literal(value_label)))
    g.add((value_iri, value_prop, Literal(value_num, datatype=XSD.double)))
    g.add((value_iri, SIO["SIO_000221"], UO["0000187"]))     # hasUnit → percent

    # Bearer ↔ Quality (BFO inherence; bidirectional)
    g.add((bearer, SIO["SIO_000008"], quality_iri))          # hasAttribute
    g.add((quality_iri, SIO["SIO_000011"], bearer))          # isAttributeOf

    # Quality ↔ Value (measurement-value pair; bidirectional, both must be asserted under ELK)
    g.add((value_iri, SIO["SIO_000215"], quality_iri))       # isMeasurementValueOf (canonical direction)
    g.add((quality_iri, SIO["SIO_000216"], value_iri))       # hasMeasurementValue (inverse)

    # Process ↔ Value (production; bidirectional)
    g.add((process, SIO["SIO_000229"], value_iri))           # hasOutput
    g.add((value_iri, SIO["SIO_000232"], process))           # isOutputOf


def add_coverage(g, genome_id, coverage_str, maps):
    if genome_id not in maps["cov"] or genome_id not in maps["genome"] or not coverage_str:
        return
    try:
        cov = float(coverage_str)
    except ValueError:
        return
    cv = maps["cov"][genome_id]
    gn = maps["genome"][genome_id]
    g.add((cv, RDF.type, OWL.NamedIndividual))
    g.add((cv, RDF.type, RAK["RAK_0001016"]))
    g.add((cv, RDFS.label, Literal(f"Mean depth of coverage of {genome_id}")))
    g.add((cv, RAK["RAK_2000206"], Literal(cov, datatype=XSD.double)))
    g.add((cv, SIO["SIO_000011"], gn))    # isAttributeOf → genome assembly or MAG
    g.add((gn, SIO["SIO_000008"], cv))    # hasAttribute → coverage value


def add_taxonomy(g, genome_id, gtdb_taxonomy, genome_iri, maps):
    if genome_id not in maps["tax_proc"]:
        return
    tp = maps["tax_proc"][genome_id]
    ta = maps["tax_ann"][genome_id]

    g.add((tp, RDF.type, OWL.NamedIndividual))
    g.add((tp, RDF.type, RAK["RAK_0001021"]))
    g.add((tp, RDFS.label, Literal(f"Taxonomy assignment for {genome_id}")))
    g.add((tp, SIO["SIO_000291"], genome_iri))   # hasTarget → genome
    g.add((tp, SIO["SIO_000339"], SW_GTDBTK))    # isSpecifiedBy → GTDB-Tk
    g.add((tp, SIO["SIO_000229"], ta))           # hasOutput → taxonomy annotation
    g.add((ta, SIO["SIO_000232"], tp))           # isOutputOf → taxonomy process

    g.add((ta, RDF.type, OWL.NamedIndividual))
    g.add((ta, RDF.type, RAK["RAK_0001022"]))
    g.add((ta, RDFS.label, Literal(f"GTDB classification of {genome_id}")))
    g.add((ta, RAK["RAK_2000210"], Literal(gtdb_taxonomy)))   # hasGTDBClassification → full GTDB string


NCBI_SOURCE_GTDB = ("predicted via majority-vote mapping from GTDB classification "
                    "using bac120_metadata.tsv r226")
NCBI_SOURCE_NOVEL = ("novel taxon registered with ENA/NCBI Taxonomy (created 2026-07-07, "
                     "ENA RT #868419); name derived from the genome's GTDB classification")


def _read_ena_sheet(path, key_col, val_col):
    """Read an ENA checklist sheet: line 1 = checklist banner, line 2 = header,
    line 3 = #units. Returns {key_col value: val_col value}."""
    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[1].split("\t")
    i_key, i_val = header.index(key_col), header.index(val_col)
    out = {}
    for line in lines[2:]:
        cells = line.split("\t")
        if len(cells) <= max(i_key, i_val) or cells[0].startswith("#"):
            continue
        if cells[i_key].strip():
            out[cells[i_key].strip()] = cells[i_val].strip()
    return out


def load_ncbi_taxids():
    """Return (iso_tax, mag_tax): genome_id -> (tax_id, provenance string).

    Routing per schema.yml / kg/CLAUDE.md: clone-or-isolate genomes take tax_id
    from cultures_ena.tsv (join on sample_alias); MAGs from binned_biosamples.tsv
    (join on sample_alias == genome_id). For the 64 novel strains
    taxids_received.tsv overrides it -- that file holds the ENA-registered taxid
    per alias, verified against the live taxonomy (cultures_ena.tsv now mirrors
    the live records too, via 07_modify_biosamples.py --refresh-from-ena).
    """
    iso_tax = {a: (t, NCBI_SOURCE_GTDB)
               for a, t in _read_ena_sheet(CULTURES_ENA, "sample_alias", "tax_id").items()}
    with open(TAXIDS_RECEIVED, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("submittable", "").strip() == "true":
                iso_tax[row["sample_alias"].strip()] = (row["tax_id"].strip(),
                                                       NCBI_SOURCE_NOVEL)
    mag_tax = {a: (t, NCBI_SOURCE_GTDB)
               for a, t in _read_ena_sheet(BINNED_SAMPLES, "sample_alias", "tax_id").items()}
    return iso_tax, mag_tax


def add_ncbi_taxon(g, genome, organism, culture, genome_id, entry):
    """Organism individual typed obo:NCBITaxon_<id>, with the hasNCBITaxonSource provenance;
    genome isDerivedFrom organism; organism isDerivedFrom culture sample.
    The taxon types the organism, not the genome (sequence record)."""
    if not entry or organism is None:
        return 0
    tax_id, source = entry
    if not tax_id.isdigit():
        return 0
    g.add((organism, RDF.type, OWL.NamedIndividual))
    g.add((organism, RDF.type, OBO[f"NCBITaxon_{tax_id}"]))
    g.add((organism, RDFS.label, Literal(f"Organism of {genome_id}")))
    g.add((organism, RAK["RAK_2000211"], Literal(source, datatype=XSD.string)))
    if culture is not None:
        g.add((organism, SIO["SIO_000244"], culture))   # isDerivedFrom → culture sample
    g.add((genome, SIO["SIO_000244"], organism))        # isDerivedFrom → organism
    return 1


def add_isolate_assembly(g, row, run_of_accession, qc_index, maps, culture_map,
                         iso_tax, tax_counter):
    sample_alias = row["sample_alias"].strip()
    assemblyname = row["ASSEMBLYNAME"].strip()
    program      = row.get("PROGRAM", "").strip()
    ena_asm      = row.get("ena_assembly_accession", "").strip()
    coverage     = row.get("COVERAGE", "").strip()

    gn = maps["genome"][sample_alias]
    g.add((gn, RDF.type, OWL.NamedIndividual))
    g.add((gn, RDF.type, RAK["RAK_0001003"]))
    g.add((gn, RDFS.label, Literal(f"Genome assembly {sample_alias}")))
    g.add((gn, DC["identifier"], Literal(sample_alias)))
    if ena_asm:
        g.add((gn, RDFS.seeAlso, URIRef(f"https://www.ebi.ac.uk/ena/browser/view/{ena_asm}")))
    cs = culture_map.get(sample_alias)
    if cs:
        g.add((gn, SIO["SIO_000244"], cs))       # isDerivedFrom
    tax_counter[0] += add_ncbi_taxon(g, gn, maps["organism"].get(sample_alias), cs,
                                     sample_alias, iso_tax.get(sample_alias))

    add_assembly_process(g, assemblyname, program,
                         [run_of_accession[row["RUN_REF"].strip()]], gn, maps)

    if sample_alias in qc_index:
        add_qc(g, sample_alias, qc_index[sample_alias], gn, maps)
        add_coverage(g, sample_alias, coverage, maps)
        gtdb = qc_index[sample_alias].get("gtdb_taxonomy", "").strip()
        if gtdb:
            add_taxonomy(g, sample_alias, gtdb, gn, maps)


def add_metagenome_assembly(g, row, run_of_accession, parent_to_mags, mag_index,
                             qc_index, maps, culture_map, mag_tax, tax_counter):
    sample_alias = row["sample_alias"].strip()
    assemblyname = row["ASSEMBLYNAME"].strip()
    program      = row.get("PROGRAM", "").strip()
    ena_asm      = row.get("ena_assembly_accession", "").strip()

    ma = maps["metasm"][assemblyname]
    g.add((ma, RDF.type, OWL.NamedIndividual))
    g.add((ma, RDF.type, RAK["RAK_0001017"]))
    g.add((ma, RDFS.label, Literal(f"Metagenome assembly {assemblyname}")))
    g.add((ma, DC["identifier"], Literal(assemblyname)))
    if ena_asm:
        g.add((ma, RDFS.seeAlso, URIRef(f"https://www.ebi.ac.uk/ena/browser/view/{ena_asm}")))
    cs = culture_map.get(sample_alias)
    if cs:
        g.add((ma, SIO["SIO_000244"], cs))       # isDerivedFrom

    add_assembly_process(g, assemblyname, program,
                         [run_of_accession[row["RUN_REF"].strip()]], ma, maps)

    mags_for_asm = parent_to_mags.get(assemblyname, [])
    if not mags_for_asm:
        return

    bp = maps["bin_proc"][assemblyname]
    g.add((bp, RDF.type, OWL.NamedIndividual))
    g.add((bp, RDF.type, RAK["RAK_0001018"]))
    g.add((bp, RDFS.label, Literal(f"Binning process for {assemblyname}")))
    g.add((bp, SIO["SIO_000230"], ma))           # hasInput → metagenome assembly
    g.add((bp, SIO["SIO_000339"], SW_METABAT2))  # isSpecifiedBy → MetaBat2

    for genome_id in mags_for_asm:
        mag_row = mag_index.get(genome_id, {})
        ena_mag = mag_row.get("ena_assembly_accession", "").strip()

        mn = maps["genome"][genome_id]
        g.add((mn, RDF.type, OWL.NamedIndividual))
        g.add((mn, RDF.type, RAK["RAK_0001004"]))
        g.add((mn, RDFS.label, Literal(f"MAG {genome_id}")))
        g.add((mn, DC["identifier"], Literal(genome_id)))
        if ena_mag:
            g.add((mn, RDFS.seeAlso, URIRef(f"https://www.ebi.ac.uk/ena/browser/view/{ena_mag}")))
        g.add((bp, SIO["SIO_000229"], mn))       # hasOutput → MAG
        g.add((mn, SIO["SIO_000232"], bp))       # isOutputOf → binning process
        if cs:
            g.add((mn, SIO["SIO_000244"], cs))   # isDerivedFrom (shortcut)
        tax_counter[0] += add_ncbi_taxon(g, mn, maps["organism"].get(genome_id), cs,
                                         genome_id, mag_tax.get(genome_id))

        if genome_id in qc_index:
            add_qc(g, genome_id, qc_index[genome_id], mn, maps)
            add_coverage(g, genome_id, mag_row.get("COVERAGE", "").strip(), maps)
            gtdb = qc_index[genome_id].get("gtdb_taxonomy", "").strip()
            if gtdb:
                add_taxonomy(g, genome_id, gtdb, mn, maps)


def main():
    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("uo",  UO)
    g.bind("dc",  DC)

    # RAK-PR study (PRJEB111735), part of the Rub' al-Khali umbrella project (PRJEB104209 = RAK_E000010,
    # asserted by the companion KG). IRI range RAK_E reused; E000010/E000011 are companion's umbrella
    # and amplicon study respectively; E000012 is the RAK-PR study.
    rakpr_study = RAK["RAK_E000012"]
    umbrella    = RAK["RAK_E000010"]
    g.add((rakpr_study, RDF.type, OWL.NamedIndividual))
    g.add((rakpr_study, RDF.type, SIO["SIO_001066"]))   # study
    g.add((rakpr_study, RDFS.label, Literal("RAK-PR whole-genome sequencing study")))
    g.add((rakpr_study, DC["identifier"], Literal("PRJEB111735")))
    g.add((rakpr_study, RDFS.seeAlso, URIRef("https://identifiers.org/bioproject/PRJEB111735")))
    g.add((rakpr_study, SIO["SIO_000068"], umbrella))   # isPartOf → umbrella

    culture_map      = load_culture_map()
    dna_extract_map  = load_dna_extract_map()
    maps, runs       = build_iri_maps()
    iso_tax, mag_tax = load_ncbi_taxids()
    tax_counter      = [0]   # organism individuals emitted (one NCBITaxon type assertion each)

    qc_index = {}
    with open(CATALOGUE, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            qc_index[row["genome_id"].strip()] = row

    mag_index      = {}
    parent_to_mags = defaultdict(list)
    with open(MAGS, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            gid    = row["genome_id"].strip()
            parent = row["parent_assembly_name"].strip()
            mag_index[gid] = row
            parent_to_mags[parent].append(gid)

    # Each assembly was built from exactly one run, named by its RUN_REF (ENA run accession).
    # A culture can have several runs (ONT and PacBio, or repeated ONT), so the link goes
    # through the run accession and never through the culture.
    run_of_accession = {}
    for row in runs:
        run_of_accession[row["ena_run_accession"].strip()] = row["run_alias"].strip()
        add_sequencing_run(g, row, maps, dna_extract_map)

    isolate_count = metagenome_count = 0
    undeposited = []
    with open(ASSEMBLIES, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            # KG scope = the deposited resource: assemblies with no ENA accession
            # (withheld from submission, e.g. MR59-59) are not described in the
            # graph. Their sequencing runs/reads remain — those ARE deposited.
            if not row.get("ena_assembly_accession", "").strip():
                undeposited.append(row["ASSEMBLYNAME"].strip())
                continue
            if row["ASSEMBLY_TYPE"].strip() == "clone or isolate":
                add_isolate_assembly(g, row, run_of_accession, qc_index, maps, culture_map,
                                     iso_tax, tax_counter)
                isolate_count += 1
            else:
                add_metagenome_assembly(g, row, run_of_accession, parent_to_mags,
                                        mag_index, qc_index, maps, culture_map,
                                        mag_tax, tax_counter)
                metagenome_count += 1

    GENOME_MAP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(GENOME_MAP_OUT, "w", newline="", encoding="utf-8") as fh:
        fh.write("genome_id\tiri\n")
        for gid, iri in sorted(maps["genome"].items()):
            fh.write(f"{gid}\t{iri}\n")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(
        f"Written: {OUT}  ({len(g)} triples)\n"
        f"  {len(runs)} sequencing runs\n"
        f"  {isolate_count} isolate assemblies (direct QC)\n"
        f"  {metagenome_count} metagenome assemblies → binning → MAGs\n"
        f"  {len(maps['tax_proc'])} taxonomy assignments\n"
        f"  {tax_counter[0]} organism individuals typed by NCBITaxon\n"
        f"  {len(undeposited)} undeposited assemblies skipped: {undeposited}\n"
        f"Written: {GENOME_MAP_OUT}  ({len(maps['genome'])} entries)"
    )


if __name__ == "__main__":
    main()

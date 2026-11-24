#!/usr/bin/env python3
"""Build the Zenodo data deposit for the RAK-PR Scientific Data paper.

Assembles the complete, upload-ready Zenodo deposit in one flat directory
(``deposit/`` at the repository root by default, ``--out`` otherwise). A Zenodo
record has no folders and holds at most 100 files, so every file sits at the top
level and grouped artefacts ship as archives:

  genomes.tsv, species_clusters.tsv, cultures.tsv, sites_environments.tsv,
  sequencing_runs.tsv, contig_topology.tsv, metagenome_libraries.tsv
                                                  joined tabular records
  genomes_failed_qc.tsv                           QC metrics of the genomes below the thresholds
  representatives_tree.nwk, representatives_bac120_msa.fasta.gz
                                                  phylogeny of the 171 representatives
  pangenome_graphs.tsv, pggb_params.yml,
  graphs.tar, vcf.tar, viz.tar.gz                 per-species pangenome graphs
  kraken2_genome_taxids.tsv, kraken2_new_taxa.tsv representatives in the GTDB Kraken2 taxonomy
  validation_external_reference_manifest.tsv.gz   external reference of the placement test
  knowledge_graph.tar.gz      knowledge_graph/ (TBox + 5 ABox Turtle modules,
                              IRI registry, schema PDF, shex/, validation/)
  DATA_DICTIONARY.tsv, LICENSE, README.md, MANIFEST.tsv

Steps performed:
  1. Build the eight tabular records by joining the raw repository tables.
  2. Copy the representatives' tree and alignment with tip names set to genome_id.
  3. Archive the knowledge-graph artefacts into knowledge_graph.tar.gz and
       count their triples, individuals and classes with rdflib.
  4. Package the staged per-cluster pangenome artefacts from
       ``results/pangenome/release/`` into three archives by type, next to
       pangenome_graphs.tsv and one shared pggb_params.yml.
  5. Write the Kraken2 taxonomy extension as two tables (no GTDB file is shipped)
       and the compressed external-reference manifest.
  6. Write DATA_DICTIONARY.tsv (every column of every table), LICENSE
       (CC BY 4.0), the deposit README with counts computed from the files
       just written, and MANIFEST.tsv (SHA-256 of every file and of every
       archive member, written last).

Inputs (read-only):
    data/all_qc_results.tsv, catalogue.tsv, data/metadata/*.tsv,
    data/metadata/ena_submission/{assemblies,mags,cultures_ena,reads_runs}.tsv,
    results/drep/data_tables/{Cdb,Wdb}.csv,
    results/pangenome/cluster_index.tsv,
    results/pangenome/release/   (produced by pipeline/04_pangenome/05_stage_for_deposit.py)
    results/phylogeny/iqtree/{eqmgc_reps.treefile,user_msa.fasta}   (pipeline/03_phylogeny/02_iqtree.sh)
    results/validation/pangenome/variant_content_cluster_stats.tsv, validation/pangenome/mapping_uniqueness_results.tsv
    results/validation/kraken2/custom_db/{genome_taxid_map.tsv,taxonomy/names.dmp,taxonomy/nodes.dmp}
                                 (produced by validation/kraken2/02_build_eq_db.sh), validation/kraken2/gtdb_index_manifest.tsv
    results/validation/reference_utility/external_reference_manifest.tsv, validation/reference_utility/external_reference_manifest.md5
    kg/output/rakpr_*.ttl, kg/shex/*.shex, kg/IRI_REGISTRY.md, kg/RAKPR_KG_schema.pdf, kg/validation/reports/
    pipeline/06_deposit/LICENSE_CC-BY-4.0.txt

Usage (from the repo root, in the ``kg`` conda environment for rdflib):
    python3 pipeline/06_deposit/build_zenodo_deposit.py [--out <dir>]

The script is idempotent and re-runnable: the files it owns in the output
directory are replaced on each run, and it stops if that directory holds
anything else, so MANIFEST.tsv always describes exactly the record.
"""

from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import rdflib
from rdflib import OWL, RDF

REPO_ROOT = Path(__file__).resolve().parents[2]
DEPOSIT_DIR = REPO_ROOT / "deposit"
CUSTOM_DB = REPO_ROOT / "results" / "validation" / "kraken2" / "custom_db"
LICENSE_SRC = Path(__file__).resolve().parent / "LICENSE_CC-BY-4.0.txt"

PAPER_TITLE = ("Cultured bacterial genomes, pangenome graphs and a knowledge graph "
               "from the Rub' al-Khali")
# DOI reserved for the Zenodo record (results/zenodo_state.zenodo.org.json); the
# record version is read from deposit_metadata.json so the two cannot drift.
RECORD_DOI = "10.5281/zenodo.23880198"
RECORD_VERSION = json.loads(
    (Path(__file__).resolve().parent / "deposit_metadata.json").read_text())["metadata"]["version"]

# Expected sizes (sanity-check thresholds, not hard requirements)
EXPECTED_GENOMES = 722
EXPECTED_ENV_SAMPLES = 36
EXPECTED_CULTURES = 326
EXPECTED_CLUSTERS = 171
EXPECTED_GRAPHS = 61
# Hard counts: the build stops when one of these differs
EXPECTED_RUNS = 349
EXPECTED_FAILED_QC = 579
EXPECTED_REFERENCE_GENOMES = 136_646
EXPECTED_NEW_SPECIES_NODES = 59
EXPECTED_NEW_GENUS_NODES = 8

# Every file of the record; the output directory holds these and nothing else
KG_ARCHIVE = "knowledge_graph.tar.gz"
TREE_FILE = "representatives_tree.nwk"
MSA_FILE = "representatives_bac120_msa.fasta.gz"
REFERENCE_MANIFEST = "validation_external_reference_manifest.tsv.gz"
PANGENOME_FILES = ("pangenome_graphs.tsv", "pggb_params.yml", "graphs.tar", "vcf.tar", "viz.tar.gz")
KRAKEN_FILES = ("kraken2_genome_taxids.tsv", "kraken2_new_taxa.tsv")
OWNED_FILES = ("README.md", "DATA_DICTIONARY.tsv", "MANIFEST.tsv", "LICENSE",
               "genomes.tsv", "genomes_failed_qc.tsv", "species_clusters.tsv", "cultures.tsv",
               "sites_environments.tsv", "sequencing_runs.tsv", "contig_topology.tsv",
               "metagenome_libraries.tsv",
               TREE_FILE, MSA_FILE, *PANGENOME_FILES, *KRAKEN_FILES, REFERENCE_MANIFEST, KG_ARCHIVE)
EXPECTED_FILES = 23

KG_MODULES = [
    "rakpr_tbox.ttl",
    "rakpr_sites_env_samples.ttl",
    "rakpr_cultures.ttl",
    "rakpr_dna_extraction.ttl",
    "rakpr_assemblies.ttl",
    "rakpr_drep_clusters.ttl",
]


def read_tsv(path: Path, strip_cr: bool = True) -> list[dict]:
    """Read a TSV; strip stray \\r from values if requested.

    The repo's data/all_qc_results.tsv carries Windows line endings and the
    naive csv.DictReader picks them up in the last column on each row.
    """
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    if strip_cr:
        for row in rows:
            for k, v in list(row.items()):
                if isinstance(v, str):
                    row[k] = v.strip().lstrip("﻿")
    return rows


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_tsv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def fmt(n: int) -> str:
    return f"{n:,}"


# ----------------------------------------------------------------------------
# Building blocks
# ----------------------------------------------------------------------------

def load_qc_catalogue() -> list[dict]:
    """All non-LQ genomes from all_qc_results.tsv (the 722-genome catalogue)."""
    rows = read_tsv(REPO_ROOT / "data" / "all_qc_results.tsv")
    return [r for r in rows if r.get("quality_tier") != "LQ"]


def load_catalogue_ids() -> set[str]:
    """Canonical genome ids. catalogue.tsv is the authoritative registry."""
    return {r["genome_id"] for r in read_tsv(REPO_ROOT / "catalogue.tsv")
            if r.get("genome_id")}


def canonical_genome_id(gid: str, catalogue_ids: set[str]) -> str:
    """Map a QC-era genome id onto its canonical catalogue id.

    all_qc_results.tsv records each genome under the id it had at QC time. The
    five enrichment cultures that assembled to a single complete contig were
    QC'd as bins (CO-7.1, Ht-24.1, Ht-35.1, NaB-5.1, NaB-P-2.1) and later
    renamed to the bare culture alias, because ENA has no deposit type for a
    single bin -- a one-genome assembly must go in as `clone or isolate`, which
    carries the <alias>_assembly naming. catalogue.tsv, dRep, the pangenome
    member lists and assemblies.tsv all use the bare form; only the QC sheet
    still carries the dotted one. Resolving here keeps every join on the
    authoritative id instead of silently missing those five.
    """
    if gid in catalogue_ids:
        return gid
    if "." in gid:
        base = gid.rsplit(".", 1)[0]
        if base in catalogue_ids:
            return base
    return gid


def load_drep_membership() -> tuple[dict, dict, dict]:
    """Return (genome -> dRep_secondary_cluster, cluster -> representative_genome,
    cluster -> SC_NNN human ID)."""
    cdb = read_csv(REPO_ROOT / "results" / "drep" / "data_tables" / "Cdb.csv")
    wdb = read_csv(REPO_ROOT / "results" / "drep" / "data_tables" / "Wdb.csv")
    cluster_index = read_tsv(REPO_ROOT / "results" / "pangenome" / "cluster_index.tsv",
                             strip_cr=False)

    def _strip(name: str) -> str:
        return re.sub(r"(_assembly)?\.fa$", "", name)

    genome_to_cluster = {_strip(r["genome"]): r["secondary_cluster"] for r in cdb}
    cluster_to_rep = {r["cluster"]: _strip(r["genome"]) for r in wdb}
    sc_id_for_cluster = {r["secondary_cluster"]: r["cluster_id"] for r in cluster_index}
    return genome_to_cluster, cluster_to_rep, sc_id_for_cluster


def load_ena_and_culture_map() -> tuple[dict[str, dict], dict[str, str]]:
    """Return (genome_id -> ENA accessions, genome_id -> source culture name).

    The culture name is the parent BioSample's alias from assemblies.tsv /
    mags.tsv (e.g. "C-14" for the MAG D11_ont.1), not a string-split of the
    genome_id, so D-series genomes resolve to the correct enrichment culture.
    """
    ena: dict[str, dict] = {}
    culture: dict[str, str] = {}

    asm = read_tsv(REPO_ROOT / "data" / "metadata" / "ena_submission" / "assemblies.tsv")
    for r in asm:
        if r.get("ASSEMBLY_TYPE", "").strip() != "clone or isolate":
            continue
        gid = r["sample_alias"]
        ena[gid] = {
            "ena_run_accession": r.get("RUN_REF", ""),
            "ena_assembly_accession": r.get("ena_assembly_accession", ""),
            "ena_biosample_accession": r.get("SAMPLE", ""),
            "mean_depth": r.get("COVERAGE", "").strip(),   # the manifest's length-weighted mean read depth
        }
        culture[gid] = gid  # single-organism assembly: genome_id == culture alias

    mags = read_tsv(REPO_ROOT / "data" / "metadata" / "ena_submission" / "mags.tsv")
    for r in mags:
        gid = r["genome_id"]
        ena[gid] = {
            "ena_run_accession": r.get("RUN_REF", ""),
            "ena_assembly_accession": r.get("ena_assembly_accession", ""),
            "ena_biosample_accession": r.get("SAMPLE", ""),
            "mean_depth": r.get("COVERAGE", "").strip(),
        }
        culture[gid] = r.get("sample_alias", "")  # MAG's parent culture
    return ena, culture


def load_culture_to_env_and_site() -> tuple[dict[str, str], dict[str, str]]:
    """Return (culture_name -> env_sample_name, env_sample_name -> site)."""
    culture_env: dict[str, str] = {}
    for fname in ("metadata_isolates.tsv", "metadata_enrichments.tsv",
                  "metadata_thermophilic.tsv"):
        for r in read_tsv(REPO_ROOT / "data" / "metadata" / fname):
            if r.get("sample_name") and r.get("env_sample_name"):
                culture_env[r["sample_name"]] = r["env_sample_name"]

    env_site: dict[str, str] = {}
    for r in read_tsv(REPO_ROOT / "data" / "metadata" / "env_samples.tsv"):
        if r.get("sample_id") and r.get("site"):
            env_site[r["sample_id"]] = r["site"]
    return culture_env, env_site


def derive_cultivation_track(batch: str) -> str:
    """Map the QC pipeline batch label to the paper's cultivation track names."""
    return {
        "isolate": "pure-culture isolation",
        "enrichment": "selective enrichment",
        "soil": "thermophilic isolation",
        "thermophilic": "thermophilic isolation",
    }.get(batch, batch)


# ----------------------------------------------------------------------------
# Output builders
# ----------------------------------------------------------------------------

GENOME_COLS = [
    "genome_id", "cultivation_track", "source_culture",
    "parent_environmental_sample",
    "quality_tier",
    "checkm2_completeness", "checkm2_contamination",
    "busco_complete", "busco_duplicated",
    "has_16S", "has_23S", "has_5S", "n_trnas", "n_trna_aa",
    "n_contigs", "n_circular_contigs", "topology", "circular_fraction",
    "mean_depth",
    "fulllength_protein_fraction",
    "gunc_clade_separation_score", "gunc_pass",
    "gtdb_taxonomy", "drep_species_cluster", "is_representative", "same_culture_redundant_with",
    "ena_biosample_accession", "ena_run_accession", "ena_assembly_accession",
]


PILOT_GENOME_RE = re.compile(r"^D\d+_(ont|pb)\.")


def flag_same_culture_redundancy(rows: list[dict]) -> int:
    """Genomes of the same culture that fall in the same dRep species cluster are independent assemblies of
    one organism (the pilot enrichment cultures were assembled from two or three sequencing runs). All are
    kept; every additional genome names the retained genome of its group in `same_culture_redundant_with`.
    Retained genome: the cluster representative, else a main-stage assembly over a pilot one, else higher
    CheckM2 completeness, then lower contamination, then genome_id. Returns the number of flagged genomes."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        r["same_culture_redundant_with"] = ""
        groups.setdefault((r["drep_species_cluster"], r["source_culture"]), []).append(r)
    n = 0
    for members in groups.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda r: (r["is_representative"] != "true",
                                    bool(PILOT_GENOME_RE.match(r["genome_id"])),
                                    -float(r["checkm2_completeness"]),
                                    float(r["checkm2_contamination"]),
                                    r["genome_id"]))
        for r in members[1:]:
            r["same_culture_redundant_with"] = members[0]["genome_id"]
            n += 1
    return n


def build_genomes_tsv() -> list[dict]:
    """One row per catalogue genome (722). Joins QC metrics, dRep membership,
    ENA accessions, and the parent environmental sample (which carries site,
    coordinates and ENVO terms in sites_environments.tsv)."""
    catalogue = load_qc_catalogue()
    g2c, c2r, sc_for_c = load_drep_membership()
    ena, genome_to_culture = load_ena_and_culture_map()
    culture_env, _ = load_culture_to_env_and_site()
    rep_set = set(c2r.values())
    catalogue_ids = load_catalogue_ids()
    # consensus-error check (validation/genome_quality/): fraction of proteins at >= 90 % of their best hit's length
    fl_path = REPO_ROOT / "validation" / "genome_quality" / "fulllength_per_genome.tsv"
    if not fl_path.exists():
        raise FileNotFoundError(f"missing {fl_path}; run validation/genome_quality/03_score.py")
    full_length = {r["genome_id"]: r["frac_full_length"] for r in read_tsv(fl_path)}
    # circularization criteria (validation/genome_quality/05_topology.py): contig count and assembler circular flags
    topo_path = REPO_ROOT / "validation" / "genome_quality" / "topology_per_genome.tsv"
    if not topo_path.exists():
        raise FileNotFoundError(f"missing {topo_path}; run validation/genome_quality/05_topology.py")
    topology = {r["genome_id"]: r for r in read_tsv(topo_path)}
    # chimerism check (validation/genome_quality/07_gunc_summary.py)
    gunc_path = REPO_ROOT / "validation" / "genome_quality" / "gunc_per_genome.tsv"
    if not gunc_path.exists():
        raise FileNotFoundError(f"missing {gunc_path}; run validation/genome_quality/07_gunc_summary.py")
    gunc = {r["genome_id"]: r for r in read_tsv(gunc_path)}

    out = []
    n_env_resolved = 0
    for r in catalogue:
        gid = canonical_genome_id(r["genome_id"], catalogue_ids)
        secondary_cluster = g2c.get(gid, "")
        sc_id = sc_for_c.get(secondary_cluster, "")
        accessions = ena.get(gid, {})
        culture = genome_to_culture.get(gid, "")
        if not culture and "." in gid:
            # MAG ids stay dotted; their culture alias is the stem.
            culture = gid.rsplit(".", 1)[0]
        env_sample = culture_env.get(culture, "")
        if env_sample:
            n_env_resolved += 1
        row = {c: r.get(c, "") for c in GENOME_COLS}
        row.update({
            "genome_id": gid,
            "cultivation_track": derive_cultivation_track(r.get("batch", "")),
            "source_culture": culture,
            "parent_environmental_sample": env_sample,
            "drep_species_cluster": sc_id,
            "is_representative": "true" if gid in rep_set else "false",
            "fulllength_protein_fraction": full_length.get(gid, ""),
            "n_contigs": topology[gid]["n_contigs"],
            "n_circular_contigs": topology[gid]["n_circular_contigs"],
            "topology": topology[gid]["topology"],
            "circular_fraction": topology[gid]["circular_fraction"],
            "mean_depth": accessions.get("mean_depth", ""),
            "gunc_clade_separation_score": gunc[gid]["clade_separation_score"],
            "gunc_pass": "true" if gunc[gid]["pass.GUNC"] == "True" else "false",
            "ena_biosample_accession": accessions.get("ena_biosample_accession", ""),
            "ena_run_accession": accessions.get("ena_run_accession", ""),
            "ena_assembly_accession": accessions.get("ena_assembly_accession", ""),
        })
        out.append(row)

    n_redundant = flag_same_culture_redundancy(out)
    print(f"        same-culture redundancy: {n_redundant} genomes flagged")
    write_tsv(DEPOSIT_DIR / "genomes.tsv", out, GENOME_COLS)
    print(f"        parent_environmental_sample resolved for {n_env_resolved}/{len(out)} genomes")
    return out


FAILED_QC_COLS = [
    "genome_id", "cultivation_track", "source_culture",
    "checkm2_completeness", "checkm2_contamination",
    "busco_complete", "busco_duplicated",
    "has_16S", "has_23S", "has_5S", "n_trnas", "n_trna_aa",
    "failed_criteria",
]

# The MQ floor of pipeline/01_genome_qc/07_combine_metrics.sh; a genome below it on any criterion is LQ
FAILED_QC_CRITERIA = ("checkm2_completeness<50", "checkm2_contamination>10", "busco_complete<50")


def failed_qc_criteria(r: dict) -> list[str]:
    busco = float(r["busco_complete"]) if r.get("busco_complete") else 0.0  # missing BUSCO counts as 0, as in the tier rule
    hits = (float(r["checkm2_completeness"]) < 50, float(r["checkm2_contamination"]) > 10, busco < 50)
    return [c for c, hit in zip(FAILED_QC_CRITERIA, hits) if hit]


def build_genomes_failed_qc_tsv(genome_ids: set[str], culture_names: set[str]) -> tuple[list[dict], Counter]:
    """One row per assembled genome below the catalogue thresholds (LQ in all_qc_results.tsv): QC metrics
    and the criteria it fails. Genome ids are the QC ids; the source culture is the id's stem, or for a
    D-series bin the culture of its sequencing library (DNA_extraction.tsv run_aliases)."""
    qc = read_tsv(REPO_ROOT / "data" / "all_qc_results.tsv")
    library_culture = {}
    for r in read_tsv(REPO_ROOT / "data" / "metadata" / "DNA_extraction.tsv"):
        for alias in r["run_aliases"].split(","):
            library_culture[alias.strip()] = r["sample_name"]
    out, per_criterion = [], Counter()
    for r in qc:
        if r.get("quality_tier") != "LQ":
            if failed_qc_criteria(r):
                raise ValueError(f"{r['genome_id']} is {r['quality_tier']} but fails {failed_qc_criteria(r)}")
            continue
        criteria = failed_qc_criteria(r)
        if not criteria:
            raise ValueError(f"{r['genome_id']} is LQ but fails no threshold")
        per_criterion.update(criteria)
        gid = r["genome_id"]
        stem = gid.rsplit(".", 1)[0] if "." in gid else gid
        row = {c: r.get(c, "") for c in FAILED_QC_COLS}
        row.update({
            "cultivation_track": derive_cultivation_track(r.get("batch", "")),
            "source_culture": library_culture.get(stem, stem),
            "failed_criteria": ";".join(criteria),
        })
        out.append(row)
    if len(out) != EXPECTED_FAILED_QC:
        raise ValueError(f"genomes_failed_qc.tsv: {len(out)} rows, expected {EXPECTED_FAILED_QC}")
    ids = {r["genome_id"] for r in out}
    if len(ids) != len(out) or ids & genome_ids or len(out) + len(genome_ids) != len(qc):
        raise ValueError("failed-QC genomes and genomes.tsv do not partition all_qc_results.tsv")
    unknown = sorted({r["source_culture"] for r in out} - culture_names)
    if unknown:
        raise ValueError(f"failed-QC source cultures not in cultures.tsv: {unknown[:5]}")
    write_tsv(DEPOSIT_DIR / "genomes_failed_qc.tsv", out, FAILED_QC_COLS)
    return out, per_criterion


ENV_COLS = [
    "sample_id", "site", "material", "collection_date", "geo_loc_name",
    "lat_lon", "env_broad_scale", "env_local_scale", "env_medium",
    "ena_accession",
]


def build_sites_environments_tsv() -> list[dict]:
    """Pass-through of env_samples.tsv (36 environmental samples, 6 sites)."""
    rows = read_tsv(REPO_ROOT / "data" / "metadata" / "env_samples.tsv")
    write_tsv(DEPOSIT_DIR / "sites_environments.tsv", rows, ENV_COLS)
    return rows


def load_ena_scientific_names() -> dict[str, str]:
    """sample_alias -> scientific_name, from the sheet actually submitted to ENA.

    cultures_ena.tsv reflects the live BioSamples, including the batch-1 MODIFY
    that replaced metagenome taxids with species-level ones for the five
    enrichments that turned out to be single organisms. The metadata_*.tsv
    sheets now carry the same names (07_modify_biosamples.py --refresh-from-ena),
    so this is a guard: it changes nothing unless a sheet drifts from ENA again.
    Layout: line 1 is the ENA checklist banner, line 2 the header, line 3 #units.
    """
    lines = (REPO_ROOT / "data" / "metadata" / "ena_submission"
             / "cultures_ena.tsv").read_text().splitlines()
    header = lines[1].split("\t")
    i_alias, i_name = header.index("sample_alias"), header.index("scientific_name")
    names = {}
    for line in lines[2:]:
        cells = line.split("\t")
        if len(cells) <= max(i_alias, i_name) or cells[0].startswith("#"):
            continue
        if cells[i_alias]:
            names[cells[i_alias]] = cells[i_name]
    return names


CULTURE_COLS = [
    "sample_name", "cultivation_track", "organism", "strain",
    "collection_date", "geo_loc_name", "lat_lon", "isolation_source",
    "env_sample_name", "enrichment_name",
    "env_broad_scale", "env_local_scale", "env_medium",
    "culture_medium", "culture_medium_term",
    "n_dna_extractions", "dna_extraction_kit", "dna_concentration_ng_ul",
    "derived_from", "ena_accession", "note",
]


def build_cultures_tsv() -> tuple[list[dict], dict]:
    """One row per culture (326): the three metadata sheets plus the DNA-extraction join.

    A culture with several DNA extractions keeps one row; kit and concentration
    list the extractions in the order of DNA_extraction.tsv, separated by "; ".
    Returns (rows, dna_stats)."""
    out = []
    sources = [
        ("metadata_isolates.tsv", "pure-culture isolation"),
        ("metadata_enrichments.tsv", "selective enrichment"),
        ("metadata_thermophilic.tsv", "thermophilic isolation"),
    ]
    for fname, track in sources:
        for r in read_tsv(REPO_ROOT / "data" / "metadata" / fname):
            r["cultivation_track"] = track
            out.append(r)

    # ENA wins on organism: it is the public record for these BioSamples.
    ena_names = load_ena_scientific_names()
    n_organism_synced = 0
    for r in out:
        name = ena_names.get(r.get("sample_name", ""))
        if name and name != (r.get("organism") or "").strip():
            r["organism"] = name
            n_organism_synced += 1
    if n_organism_synced:
        print(f"        organism synced from ENA for {n_organism_synced} culture(s)")

    # DNA extraction: all extractions of a culture, in file order
    dna_rows = read_tsv(REPO_ROOT / "data" / "metadata" / "DNA_extraction.tsv")
    dna: dict[str, list[dict]] = defaultdict(list)
    for rec in dna_rows:
        dna[rec["sample_name"]].append(rec)
    for r in out:
        recs = dna.get(r.get("sample_name", ""), [])
        r["n_dna_extractions"] = len(recs)
        r["dna_extraction_kit"] = "; ".join(x.get("kit", "") for x in recs)
        r["dna_concentration_ng_ul"] = "; ".join(x.get("dna_concentration_ng_ul", "") for x in recs)

    def _is_number(s: str) -> bool:
        try:
            float(s)
            return True
        except ValueError:
            return False

    empty = [x for x in dna_rows if not _is_number(x.get("dna_concentration_ng_ul", ""))]
    dna_stats = {
        "n_extractions": len(dna_rows),
        "n_with_concentration": len(dna_rows) - len(empty),
        "n_empty_concentration": len(empty),
        "n_cultures_empty": len({x["sample_name"] for x in empty}),
        "n_cultures_multi": sum(1 for v in dna.values() if len(v) > 1),
    }
    write_tsv(DEPOSIT_DIR / "cultures.tsv", out, CULTURE_COLS)
    return out, dna_stats


CLUSTER_COLS = ["cluster_id", "drep_secondary_cluster", "representative", "n_members", "has_graph"]


def build_species_clusters_tsv(genomes: list[dict]) -> list[dict]:
    """One row per dRep species cluster (171): representative, member count and whether a
    pangenome graph was built. The member list is not repeated: it is genomes.tsv
    drep_species_cluster, asserted here to agree with dRep. The cluster index adds only the
    graph flag (`qualifies`); the released graph members are asserted to equal the dRep members."""
    g2c, c2r, sc_for_c = load_drep_membership()
    members: dict[str, set[str]] = defaultdict(set)
    for gid, sec in g2c.items():
        members[sec].add(gid)
    by_cluster: dict[str, set[str]] = defaultdict(set)
    for g in genomes:
        by_cluster[g["drep_species_cluster"]].add(g["genome_id"])
    index = {r["cluster_id"]: r for r in read_tsv(REPO_ROOT / "results" / "pangenome" / "cluster_index.tsv")}
    graphs = {r["cluster_id"]: r for r in read_tsv(REPO_ROOT / "results" / "pangenome" / "release" / "cluster_index.tsv")}

    out = []
    for secondary_cluster, sc_id in sc_for_c.items():
        rep = c2r[secondary_cluster]
        mems = members[secondary_cluster]
        if by_cluster[sc_id] != mems:
            raise ValueError(f"{sc_id}: genomes.tsv members differ from dRep Cdb.csv")
        if index[sc_id]["representative_genome_id"] != rep or int(index[sc_id]["n_members"]) != len(mems):
            raise ValueError(f"{sc_id}: cluster_index.tsv disagrees with dRep on representative or size")
        has_graph = index[sc_id]["qualifies"] == "yes"
        if has_graph != (sc_id in graphs):
            raise ValueError(f"{sc_id}: qualifies flag and released graphs disagree")
        if has_graph and (set(graphs[sc_id]["member_genome_ids"].split(",")) != mems
                          or graphs[sc_id]["representative_genome_id"] != rep):
            raise ValueError(f"{sc_id}: graph members differ from the dRep cluster")
        out.append({
            "cluster_id": sc_id,
            "drep_secondary_cluster": secondary_cluster,
            "representative": rep,
            "n_members": len(mems),
            "has_graph": "true" if has_graph else "false",
        })
    out.sort(key=lambda r: r["cluster_id"])
    if len(out) != EXPECTED_CLUSTERS or set(by_cluster) != {r["cluster_id"] for r in out}:
        raise ValueError(f"{len(out)} species clusters, expected {EXPECTED_CLUSTERS} matching genomes.tsv")
    if sum(r["n_members"] for r in out) != len(genomes):
        raise ValueError("species cluster sizes do not sum to the genome count")
    reps = {g["genome_id"] for g in genomes if g["is_representative"] == "true"}
    if reps != {r["representative"] for r in out}:
        raise ValueError("genomes.tsv is_representative differs from the cluster representatives")
    if sum(r["has_graph"] == "true" for r in out) != EXPECTED_GRAPHS:
        raise ValueError(f"has_graph = true for {sum(r['has_graph'] == 'true' for r in out)} clusters, expected {EXPECTED_GRAPHS}")
    write_tsv(DEPOSIT_DIR / "species_clusters.tsv", out, CLUSTER_COLS)
    return out


RUN_COLS = ["ena_run_accession", "ena_experiment_accession", "run_alias", "source_culture",
            "cultivation_track", "ena_biosample_accession", "platform", "instrument", "flow_cell",
            "library_kit", "library_source", "basecall_model", "ena_assembly_accession"]
RUN_RENAME = {"sample_alias": "source_culture", "ena_accession": "ena_biosample_accession"}
RUN_DROPPED = {"fastq_path", "md5", "track"}
UNDEPOSITED_ASSEMBLIES = {"MR59-59"}   # the one primary assembly not deposited at ENA


def build_sequencing_runs_tsv(cultures: list[dict]) -> list[dict]:
    """One row per ENA sequencing run (349) from reads_runs.tsv, without the local read path and
    checksum, plus the ENA accession of the primary assembly built from the run (assemblies.tsv,
    joined on the run accession): GCA for a single-organism assembly, ERZ for a metagenome assembly."""
    sub = REPO_ROOT / "data" / "metadata" / "ena_submission"
    runs = read_tsv(sub / "reads_runs.tsv")
    expected_src = set(RUN_COLS) - {"cultivation_track", "ena_assembly_accession"} - set(RUN_RENAME.values())
    expected_src |= set(RUN_RENAME) | RUN_DROPPED
    if set(runs[0].keys()) != expected_src:
        raise ValueError(f"reads_runs.tsv columns changed: {sorted(set(runs[0].keys()) ^ expected_src)}")
    asm = read_tsv(sub / "assemblies.tsv")
    by_run = {a["RUN_REF"]: a for a in asm}
    if len(by_run) != len(asm):
        raise ValueError("assemblies.tsv RUN_REF is not unique")
    culture_names = {c["sample_name"] for c in cultures}

    out = []
    for r in runs:
        a = by_run.pop(r["ena_run_accession"])
        if a["sample_alias"] != r["sample_alias"]:
            raise ValueError(f"{r['ena_run_accession']}: run and assembly name different cultures")
        if r["sample_alias"] not in culture_names:
            raise ValueError(f"{r['ena_run_accession']}: culture {r['sample_alias']} not in cultures.tsv")
        acc = a["ena_assembly_accession"]
        prefix = {"clone or isolate": "GCA_", "primary metagenome": "ERZ"}[a["ASSEMBLY_TYPE"]]
        if not (acc.startswith(prefix) or (not acc and a["sample_alias"] in UNDEPOSITED_ASSEMBLIES)):
            raise ValueError(f"{a['ASSEMBLYNAME']}: {a['ASSEMBLY_TYPE']} with accession '{acc}'")
        row = {RUN_RENAME.get(k, k): v for k, v in r.items() if k not in RUN_DROPPED}
        row["cultivation_track"] = derive_cultivation_track(r["track"])
        row["ena_assembly_accession"] = acc
        out.append(row)
    if by_run:
        raise ValueError(f"assemblies without a run in reads_runs.tsv: {sorted(by_run)[:5]}")
    if len(out) != EXPECTED_RUNS or len({r["ena_run_accession"] for r in out}) != EXPECTED_RUNS:
        raise ValueError(f"{len(out)} sequencing runs, expected {EXPECTED_RUNS} unique")
    if sum(not r["ena_assembly_accession"] for r in out) != len(UNDEPOSITED_ASSEMBLIES):
        raise ValueError("unexpected runs without an assembly accession")
    out.sort(key=lambda r: r["ena_run_accession"])
    write_tsv(DEPOSIT_DIR / "sequencing_runs.tsv", out, RUN_COLS)
    return out


TIP_RE = re.compile(r"(?<=[(,])([^():,;\[\]]+)(?=:)")


def write_gzip(dst: Path, data: bytes) -> None:
    """gzip with no file name and a zero timestamp, so the bytes depend on the content only."""
    with dst.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        gz.write(data)


def stage_phylogeny(genomes: list[dict]) -> dict:
    """The IQ-TREE maximum-likelihood tree of the representatives and its input alignment
    (GTDB-Tk bac120 MSA), with tip and sequence names set to genomes.tsv genome_id: dRep names
    single-organism assemblies <alias>_assembly, the catalogue uses the bare alias. Only labels
    change; topology, branch lengths and support values are asserted to be byte-identical."""
    src = REPO_ROOT / "results" / "phylogeny" / "iqtree"
    reps = {g["genome_id"] for g in genomes if g["is_representative"] == "true"}

    def rename(name: str) -> str:
        return name[:-len("_assembly")] if name.endswith("_assembly") else name

    tree = (src / "eqmgc_reps.treefile").read_text()
    tips = TIP_RE.findall(tree)
    new_tree = TIP_RE.sub(lambda m: rename(m.group(1)), tree)
    new_tips = TIP_RE.findall(new_tree)
    if len(new_tips) != EXPECTED_CLUSTERS or set(new_tips) != reps or len(set(new_tips)) != len(new_tips):
        raise ValueError(f"tree tips ({len(new_tips)}) do not equal the {len(reps)} representatives")
    if TIP_RE.sub("", tree) != TIP_RE.sub("", new_tree) or "_assembly" in new_tree:
        raise ValueError("tree changed beyond tip labels")
    n_renamed = sum(t != rename(t) for t in tips)
    (DEPOSIT_DIR / TREE_FILE).write_text(new_tree)

    msa_lines = (src / "user_msa.fasta").read_text().splitlines()
    out_lines, names, lengths, seq_len = [], [], [], 0
    for line in msa_lines:
        if line.startswith(">"):
            if names:
                lengths.append(seq_len)
            names.append(rename(line[1:].strip()))
            out_lines.append(">" + names[-1])
            seq_len = 0
        else:
            seq_len += len(line.strip())
            out_lines.append(line)
    lengths.append(seq_len)
    if set(names) != reps or len(names) != len(reps) or len(set(lengths)) != 1:
        raise ValueError(f"alignment: {len(names)} sequences, lengths {sorted(set(lengths))}")
    write_gzip(DEPOSIT_DIR / MSA_FILE, ("\n".join(out_lines) + "\n").encode())
    return {"n_tips": len(new_tips), "n_renamed": n_renamed, "msa_columns": lengths[0]}


def stage_reference_manifest() -> int:
    """The GTDB release 226 genome list of the external-reference placement test, checked against
    the MD5 recorded when the reference was frozen, then gzipped."""
    src = REPO_ROOT / "results" / "validation" / "reference_utility" / "external_reference_manifest.tsv"
    recorded = (REPO_ROOT / "validation" / "reference_utility" / "external_reference_manifest.md5"
                ).read_text().splitlines()[0].split()[0]
    data = src.read_bytes()
    if hashlib.md5(data).hexdigest() != recorded:
        raise ValueError(f"{src.name} MD5 differs from external_reference_manifest.md5")
    rows = read_tsv(src)
    if len(rows) != EXPECTED_REFERENCE_GENOMES or len({r["accession"] for r in rows}) != len(rows):
        raise ValueError(f"{len(rows)} external reference genomes, expected {EXPECTED_REFERENCE_GENOMES} unique")
    if list(rows[0].keys()) != REFERENCE_SOURCE_COLS:
        raise ValueError(f"{src.name} columns {list(rows[0].keys())} != {REFERENCE_SOURCE_COLS}")
    # The GTDB lineage column stays out of the deposit (GTDB data are CC BY-SA); the
    # accession identifies each genome in GTDB release 226.
    lines = ["\t".join(REFERENCE_COLS)] + ["\t".join(r[c] for c in REFERENCE_COLS) for r in rows]
    write_gzip(DEPOSIT_DIR / REFERENCE_MANIFEST, ("\n".join(lines) + "\n").encode())
    return len(rows)


REFERENCE_SOURCE_COLS = ["accession", "gtdb_taxonomy", "source_file", "bytes", "md5"]
REFERENCE_COLS = ["accession", "source_file", "bytes", "md5"]


LIBRARY_COLS = ["library_id", "ena_study", "ena_biosample", "ena_experiment", "ena_run", "n_runs",
                "instrument_model", "library_kit", "sampling_trip", "classification_test_set", "note"]
EXPECTED_LIBRARIES = 551
EXPECTED_TEST_LIBRARIES = 550


def build_metagenome_libraries_tsv() -> list[dict]:
    """The 551 soil metagenome libraries of the read-classification benchmark with their ENA
    accessions (study PRJEB125153) and the test-set flag; source data/metadata/wgs_libraries.tsv."""
    rows = read_tsv(REPO_ROOT / "data" / "metadata" / "wgs_libraries.tsv")
    if len(rows) != EXPECTED_LIBRARIES:
        raise ValueError(f"wgs_libraries.tsv has {len(rows)} rows, expected {EXPECTED_LIBRARIES}")
    n_test = sum(r["classification_test_set"] == "1" for r in rows)
    if n_test != EXPECTED_TEST_LIBRARIES:
        raise ValueError(f"{n_test} test-set libraries, expected {EXPECTED_TEST_LIBRARIES}")
    if list(rows[0].keys()) != LIBRARY_COLS:
        raise ValueError(f"wgs_libraries.tsv columns {list(rows[0].keys())} != {LIBRARY_COLS}")
    rows.sort(key=lambda r: r["library_id"])
    write_tsv(DEPOSIT_DIR / "metagenome_libraries.tsv", rows, LIBRARY_COLS)
    return rows


CONTIG_COLS = ["genome_id", "contig", "length_bp", "circular"]


def build_contig_topology_tsv(genome_ids: set[str]) -> list[dict]:
    """Length and assembler circularity flag of every contig of the 722 genomes;
    source validation/genome_quality/topology_per_contig.tsv (05_topology.py)."""
    src = REPO_ROOT / "validation" / "genome_quality" / "topology_per_contig.tsv"
    if not src.exists():
        raise FileNotFoundError(f"missing {src}; run validation/genome_quality/05_topology.py")
    rows = read_tsv(src)
    if list(rows[0].keys()) != CONTIG_COLS:
        raise ValueError(f"{src.name} columns {list(rows[0].keys())} != {CONTIG_COLS}")
    missing = {r["genome_id"] for r in rows} ^ genome_ids
    if missing:
        raise ValueError(f"contig table and genomes.tsv disagree on {len(missing)} genome ids: {sorted(missing)[:5]}")
    write_tsv(DEPOSIT_DIR / "contig_topology.tsv", rows, CONTIG_COLS)
    return rows


def stage_knowledge_graph() -> dict:
    """Archive the KG Turtle modules, IRI registry, schema PDF, ShEx shapes and
    validation reports into knowledge_graph.tar.gz (members under knowledge_graph/,
    with shex/ and validation/ subfolders) and count what the modules contain with
    rdflib. Returns counts and the archive member list for the manifest."""
    entries: list[tuple[Path, str]] = []
    union = rdflib.Graph()
    per_module: dict[str, int] = {}
    for fname in KG_MODULES:
        src = REPO_ROOT / "kg" / "output" / fname
        if not src.exists():
            raise FileNotFoundError(f"missing KG output: {src}")
        entries.append((src, f"knowledge_graph/{fname}"))
        g = rdflib.Graph().parse(src, format="turtle")
        per_module[fname] = len(g)
        union += g

    entries.append((REPO_ROOT / "kg" / "IRI_REGISTRY.md", "knowledge_graph/IRI_REGISTRY.md"))
    pdf = REPO_ROOT / "kg" / "RAKPR_KG_schema.pdf"
    if not pdf.exists():
        raise FileNotFoundError(f"missing schema document: {pdf}")
    entries.append((pdf, "knowledge_graph/RAKPR_KG_schema.pdf"))

    shex_files = sorted((REPO_ROOT / "kg" / "shex").glob("*.shex"))
    entries += [(src, f"knowledge_graph/shex/{src.name}") for src in shex_files]

    # Archived validation evidence: shape maps, conformance / reasoner / profile / query logs
    # and the competency results, written by kg/validation/run_all.sh.
    reports_src = REPO_ROOT / "kg" / "validation" / "reports"
    report_files = sorted(p for p in reports_src.iterdir() if p.is_file()) if reports_src.is_dir() else []
    if not report_files:
        raise FileNotFoundError(f"no validation reports in {reports_src}; run kg/validation/run_all.sh")
    entries += [(src, f"knowledge_graph/validation/{src.name}") for src in report_files]

    members = write_archive(DEPOSIT_DIR / KG_ARCHIVE, entries, "w:gz")

    tbox = rdflib.Graph().parse(REPO_ROOT / "kg" / "output" / "rakpr_tbox.ttl", format="turtle")
    return {
        "members": members,
        "per_module": per_module,
        "triples": len(union),
        "individuals": len(set(union.subjects(RDF.type, OWL.NamedIndividual))),
        "classes": len(set(tbox.subjects(RDF.type, OWL.Class))),
        "object_properties": len(set(tbox.subjects(RDF.type, OWL.ObjectProperty))),
        "datatype_properties": len(set(tbox.subjects(RDF.type, OWL.DatatypeProperty))),
        "n_shex": len(shex_files),
        "n_reports": len(report_files),
        "n_files": len(KG_MODULES) + 2 + len(shex_files) + len(report_files),
    }


def bgzip_path() -> str:
    """htslib bgzip: on PATH, else in the pggb conda environment."""
    conda_base = os.environ.get("CONDA_BASE", os.path.expanduser("~/miniconda3"))
    for cand in (shutil.which("bgzip"), os.path.join(conda_base, "envs", "pggb", "bin", "bgzip")):
        if cand and os.access(cand, os.X_OK):
            return cand
    raise FileNotFoundError("bgzip not found on PATH or in $CONDA_BASE/envs/pggb/bin")


def _tar_member(tarinfo: tarfile.TarInfo) -> tarfile.TarInfo:
    """Strip owner information so archive bytes depend on content and mtime only."""
    tarinfo.uid = tarinfo.gid = 0
    tarinfo.uname = tarinfo.gname = ""
    return tarinfo


def write_archive(dst: Path, entries: list[tuple[Path, str]], mode: str) -> list[tuple[str, int, str]]:
    """Tar (source file, member name) pairs, file members only, and return
    (member, bytes, sha256) per member."""
    members = []
    with tarfile.open(dst, mode) as tf:
        for p, arcname in entries:
            tf.add(p, arcname=arcname, recursive=False, filter=_tar_member)
            members.append((arcname, p.stat().st_size, sha256(p)))
    return members


def flat(paths: list[Path]) -> list[tuple[Path, str]]:
    """Archive entries named by basename."""
    return [(p, p.name) for p in paths]


PARAMS_PATH_KEYS = ("input-fasta", "output-dir", "temp-dir")
PARAMS_PER_CLUSTER = {
    "n-haplotypes": "# per cluster: n_members in pangenome_graphs.tsv",
    "deconstruct": "# per cluster: <representative>:50 (pangenome_graphs.tsv)",
}


def _params_invariant_lines(path: Path) -> list[str]:
    return [l for l in path.read_text().splitlines()
            if not any(l.strip().startswith(k + ":") for k in PARAMS_PATH_KEYS + tuple(PARAMS_PER_CLUSTER))]


def write_pggb_params(params_dir: Path, dst: Path, n_graphs: int, version: str) -> None:
    """One params.yml for the whole release.

    The 61 per-cluster files written by PGGB differ only in the three site paths
    and in the two per-cluster values (haplotype count, VCF reference path),
    both of which pangenome_graphs.tsv carries. Assert that, then ship one file."""
    files = sorted(params_dir.glob("SC_*.params.yml"))
    reference = _params_invariant_lines(files[0])
    for p in files[1:]:
        if _params_invariant_lines(p) != reference:
            raise ValueError(f"{p.name} differs from {files[0].name} beyond paths and per-cluster values")
    out = [f"# PGGB v{version} invocation shared by all {n_graphs} pangenome graphs in this deposit,",
           f"# as recorded by PGGB in each run's params.yml. Site-specific input, output and",
           f"# temporary paths removed; the two per-cluster values are in pangenome_graphs.tsv."]
    for line in files[0].read_text().splitlines():
        key = line.strip().split(":")[0]
        if key in PARAMS_PATH_KEYS:
            continue
        if key in PARAMS_PER_CLUSTER:
            indent = line[:len(line) - len(line.lstrip())]
            line = f"{indent}{key}:{' ' * (20 - len(key) - 1)}{PARAMS_PER_CLUSTER[key]}"
        out.append(line)
    dst.write_text("\n".join(out) + "\n")


def stage_pangenome_graphs() -> dict:
    """Package results/pangenome/release/ at the top level of the deposit.

    Zenodo accepts at most 100 files per record, so the per-cluster artefacts
    ship as one archive per type: graphs.tar (gzipped GFA members), vcf.tar
    (bgzip-compressed VCF members, cached in release/vcf_bgzip/) and viz.tar.gz
    (PNG members); pangenome_graphs.tsv holds one row per graph and one
    pggb_params.yml replaces the 61 identical per-cluster files. Returns counts
    and the archive member lists for the manifest."""
    src_root = REPO_ROOT / "results" / "pangenome" / "release"
    if not src_root.exists():
        raise FileNotFoundError(
            f"pangenome release not staged at {src_root}; "
            "run pipeline/04_pangenome/05_stage_for_deposit.py first"
        )
    dst_root = DEPOSIT_DIR

    index = read_tsv(src_root / "cluster_index.tsv", strip_cr=False)
    clusters = [r["cluster_id"] for r in index]
    graph_rows = build_pangenome_graphs_tsv(src_root, index)

    def _require(paths: list[Path]) -> list[Path]:
        missing = [p for p in paths if not p.exists()]
        if missing:
            raise FileNotFoundError(f"missing release files: {missing[:3]} ...")
        return paths

    archives: dict[str, list[tuple[str, int, str]]] = {}
    gfas = _require([src_root / "graphs" / f"{c}.gfa.gz" for c in clusters])
    archives["graphs.tar"] = write_archive(dst_root / "graphs.tar", flat(gfas), "w")
    if {m[0] for m in archives["graphs.tar"]} != {f"{r['cluster_id']}.gfa.gz" for r in graph_rows}:
        raise ValueError("graphs.tar members differ from the pangenome_graphs.tsv clusters")

    cache = src_root / "vcf_bgzip"
    cache.mkdir(exist_ok=True)
    bgzip = bgzip_path()
    vcfs = []
    for c in clusters:
        for suffix in (".vcf", ".decomposed.vcf"):
            src = _require([src_root / "vcf" / f"{c}{suffix}"])[0]
            out = cache / f"{c}{suffix}.gz"
            if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
                with out.open("wb") as fh:
                    subprocess.run([bgzip, "-c", "-@", "4", str(src)], stdout=fh, check=True)
            vcfs.append(out)
    archives["vcf.tar"] = write_archive(dst_root / "vcf.tar", flat(vcfs), "w")

    pngs = _require([src_root / "viz" / f"{c}.draw.png" for c in clusters])
    archives["viz.tar.gz"] = write_archive(dst_root / "viz.tar.gz", flat(pngs), "w:gz")

    version = pggb_version_from_params(src_root / "params")
    write_pggb_params(src_root / "params", dst_root / "pggb_params.yml", len(clusters), version)

    sizes = sorted(int(r["n_members"]) for r in index)
    return {
        "n_files": len(PANGENOME_FILES),
        "n_graphs": len(gfas),
        "n_rows": len(graph_rows),
        "genomes_covered": sum(sizes),
        "min_members": sizes[0],
        "max_members": sizes[-1],
        "pggb_version": version,
        "archives": archives,
        "vcf_bytes": sum(m[1] for m in archives["vcf.tar"]),
    }


GRAPH_STATS_COLS = ["n_segments", "n_links", "n_paths", "total_sequence_bp", "max_segment_bp"]
VARIANT_COLS = ["rep_length_bp", "accessory_frac", "snps", "indels", "svs", "sv_bp_total", "sv_max_bp",
                "svs_top", "svs_top_le1mb", "svs_top_gt1mb"]
UNIQUENESS_RENAME = {"member_id": "query_genome_id", "ani_to_rep": "query_ani_to_representative",
                     "member_source": "query_selection", "n_reads": "query_n_reads"}
UNIQUENESS_METRICS = [f"{ref}_{m}" for ref in ("rep", "multi", "graph")
                      for m in ("mapped_pct", "recovered_pct", "mapq20_pct", "rec_mapq20_pct", "mapq0_pct")]
UNIQUENESS_COLS = [*UNIQUENESS_RENAME.values(), *UNIQUENESS_METRICS,
                   "graph_minus_rep_pp", "graph_minus_multi_pp"]
GRAPH_COLS = ["cluster_id", "n_members", "representative", *GRAPH_STATS_COLS, *VARIANT_COLS, *UNIQUENESS_COLS]


def build_pangenome_graphs_tsv(src_root: Path, index: list[dict]) -> list[dict]:
    """One row per released graph (61): graph statistics (04_collect_stats.py), variant content
    (validation/pangenome/01_variant_stats.py) and the mapping-uniqueness test
    (validation/pangenome/mapping_uniqueness/). The three sources must agree on the clusters,
    their sizes and representatives; status (all OK) and gfa_path (graphs.tar members are
    SC_NNN.gfa.gz) are dropped, and the graph sequence length is kept once."""
    stats = {r["cluster_id"]: r for r in read_tsv(src_root / "graph_stats.tsv", strip_cr=False)}
    vpath = REPO_ROOT / "results" / "validation" / "pangenome" / "variant_content_cluster_stats.tsv"
    if not vpath.exists():
        raise FileNotFoundError(f"missing {vpath}; run validation/pangenome/01_variant_stats.py")
    variants = {r["cluster_id"]: r for r in read_tsv(vpath)}
    upath = REPO_ROOT / "validation" / "pangenome" / "mapping_uniqueness_results.tsv"
    uniqueness = {r["cluster_id"]: r for r in read_tsv(upath)}
    ids = [r["cluster_id"] for r in index]
    if not (len(ids) == EXPECTED_GRAPHS and set(ids) == set(stats) == set(variants) == set(uniqueness)):
        raise ValueError("graph statistics, variant and mapping-uniqueness tables cover different clusters")
    expected_u = {"cluster_id", "n_members", "rep_id", *UNIQUENESS_RENAME, *UNIQUENESS_METRICS,
                  "graph_minus_rep_pp", "graph_minus_multi_pp"}
    for table, name, expected in (
            (uniqueness, upath.name, expected_u),
            (variants, vpath.name, {"cluster_id", "n_members", "graph_seq_bp", *VARIANT_COLS}),
            (stats, "graph_stats.tsv", {"cluster_id", "n_members", "gfa_path", "status", *GRAPH_STATS_COLS})):
        if set(next(iter(table.values()))) != expected:
            raise ValueError(f"{name} columns changed")

    out = []
    for r in index:
        c = r["cluster_id"]
        s, v, u = stats[c], variants[c], uniqueness[c]
        if s["status"] != "OK":
            raise ValueError(f"{c}: graph status {s['status']}")
        if not (r["n_members"] == s["n_members"] == v["n_members"] == u["n_members"]):
            raise ValueError(f"{c}: n_members differs between the cluster index and the result tables")
        if u["rep_id"] != r["representative_genome_id"] or u["member_id"] == u["rep_id"]:
            raise ValueError(f"{c}: mapping-uniqueness representative or query member wrong")
        if u["member_id"] not in r["member_genome_ids"].split(","):
            raise ValueError(f"{c}: query member {u['member_id']} not in the graph")
        if v["graph_seq_bp"] != s["total_sequence_bp"]:
            raise ValueError(f"{c}: graph sequence length differs between graph and variant statistics")
        row = {"cluster_id": c, "n_members": r["n_members"], "representative": r["representative_genome_id"]}
        row.update({k: s[k] for k in GRAPH_STATS_COLS})
        row.update({k: v[k] for k in VARIANT_COLS})
        row.update({UNIQUENESS_RENAME.get(k, k): u[k] for k in u if k not in ("cluster_id", "n_members", "rep_id")})
        out.append(row)
    write_tsv(DEPOSIT_DIR / "pangenome_graphs.tsv", out, GRAPH_COLS)
    return out


def pggb_version_from_params(params_dir: Path) -> str:
    """The PGGB version recorded in the release params.yml files (one value expected)."""
    versions = set()
    for p in sorted(params_dir.glob("SC_*.params.yml")):
        section = None
        for line in p.read_text().splitlines():
            if re.match(r"\S", line):
                section = line.rstrip(":").strip()
                continue
            m = re.match(r"\s+version:\s*v?(\S+)", line)
            if m and section == "pggb":
                versions.add(m.group(1))
    if len(versions) != 1:
        raise ValueError(f"expected one PGGB version in {params_dir}, found {sorted(versions)}")
    return versions.pop()


KRAKEN_TAXID_COLS = ["genome_id", "taxid", "scientific_name", "assignment_class"]
KRAKEN_NEW_TAXA_COLS = ["taxid", "parent_taxid", "rank", "name"]
GTDB_INDEX_MANIFEST = REPO_ROOT / "validation" / "kraken2" / "gtdb_index_manifest.tsv"


def gtdb_taxonomy_md5() -> dict[str, str]:
    """MD5 of names.dmp, nodes.dmp and hash.k2d of the GTDB release 226 Kraken2 index, as recorded
    by validation/kraken2/12_index_manifest.sh."""
    lines = [l for l in GTDB_INDEX_MANIFEST.read_text().splitlines() if l and not l.startswith("#")]
    rows = list(csv.DictReader(lines, delimiter="\t"))
    md5 = {r["file"]: r["md5"] for r in rows if r["file"] in ("names.dmp", "nodes.dmp", "hash.k2d")}
    if len(md5) != 3:
        raise ValueError(f"{GTDB_INDEX_MANIFEST.name} lacks names.dmp, nodes.dmp or hash.k2d")
    return md5


def stage_kraken2_extension(genomes: list[dict]) -> dict:
    """The representatives' place in the GTDB release 226 Kraken2 taxonomy, as two tables and no
    GTDB file: kraken2_genome_taxids.tsv (one taxid per representative) and kraken2_new_taxa.tsv
    (the nodes 02_build_eq_db.sh appended to names.dmp / nodes.dmp). The appended block is the
    tail of the augmented files; the lines before it must reproduce the GTDB files by MD5."""
    rows = read_tsv(CUSTOM_DB / "genome_taxid_map.tsv", strip_cr=False)
    reps = {g["genome_id"] for g in genomes if g["is_representative"] == "true"}
    if len(rows) != EXPECTED_CLUSTERS or {r["genome"] for r in rows} != reps:
        raise ValueError("genome_taxid_map.tsv does not list exactly the species representatives")
    types = Counter(r["match_type"] for r in rows)
    new_species = {r["taxid"] for r in rows if r["match_type"] != "species_exact"}
    n_new = len(new_species) + types["novel_genus_under_family"]

    base_md5 = gtdb_taxonomy_md5()
    tails = {}
    for name in ("names.dmp", "nodes.dmp"):
        lines = (CUSTOM_DB / "taxonomy" / name).read_bytes().splitlines(keepends=True)
        if hashlib.md5(b"".join(lines[:-n_new])).hexdigest() != base_md5[name]:
            raise ValueError(f"augmented {name} minus its last {n_new} lines is not the GTDB {name} of "
                             f"{GTDB_INDEX_MANIFEST.name}")
        tails[name] = [[c.strip() for c in l.decode().rstrip("\n").split("|")] for l in lines[-n_new:]]
    names = {t[0]: (t[1], t[3]) for t in tails["names.dmp"]}
    new = []
    for t in tails["nodes.dmp"]:
        taxid, parent, rank = t[0], t[1], t[2]
        name, name_class = names[taxid]
        if name_class != "scientific name":
            raise ValueError(f"appended names.dmp line for {taxid} is not a scientific name")
        new.append({"taxid": taxid, "parent_taxid": parent, "rank": rank, "name": name})
    if set(names) != {r["taxid"] for r in new} or len(new) != n_new:
        raise ValueError("appended names.dmp and nodes.dmp lines cover different taxids")
    ranks = Counter(r["rank"] for r in new)
    if ranks != {"species": EXPECTED_NEW_SPECIES_NODES, "genus": EXPECTED_NEW_GENUS_NODES}:
        raise ValueError(f"appended nodes by rank {dict(ranks)}, expected {EXPECTED_NEW_SPECIES_NODES} "
                         f"species and {EXPECTED_NEW_GENUS_NODES} genus")
    if {r["taxid"] for r in new if r["rank"] == "species"} != new_species:
        raise ValueError("new species nodes differ from the novel representatives' taxids")
    genus_new = {r["taxid"] for r in new if r["rank"] == "genus"}
    novel_genus_parents = {next(n["parent_taxid"] for n in new if n["taxid"] == r["taxid"])
                           for r in rows if r["match_type"] == "novel_genus_under_family"}
    if novel_genus_parents != genus_new:
        raise ValueError("new genus nodes are not the parents of the novel-genus representatives")
    by_taxid = {r["taxid"]: r for r in new}
    for r in rows:
        if r["taxid"] in by_taxid and by_taxid[r["taxid"]]["name"] != r["species_name"]:
            raise ValueError(f"{r['genome']}: map name differs from the appended names.dmp line")

    out = [{"genome_id": r["genome"], "taxid": r["taxid"], "scientific_name": r["species_name"],
            "assignment_class": r["match_type"]} for r in rows]
    out.sort(key=lambda r: r["genome_id"])
    write_tsv(DEPOSIT_DIR / "kraken2_genome_taxids.tsv", out, KRAKEN_TAXID_COLS)
    new.sort(key=lambda r: int(r["taxid"]))
    write_tsv(DEPOSIT_DIR / "kraken2_new_taxa.tsv", new, KRAKEN_NEW_TAXA_COLS)
    shared = {t: sorted(r["genome_id"] for r in out if r["taxid"] == t)
              for t, n in Counter(r["taxid"] for r in out).items() if n > 1}
    return {
        "n_representatives": len(out),
        "n_species_exact": types["species_exact"],
        "n_novel_species": types["novel_species_under_genus"],
        "n_novel_genus": types["novel_genus_under_family"],
        "n_new_nodes": len(new),
        "n_unique_taxids": len({r["taxid"] for r in out}),
        "shared": shared,
        "base_md5": base_md5,
    }


# ----------------------------------------------------------------------------
# Data dictionary, license, README, manifest
# ----------------------------------------------------------------------------

# Competency-query results archived in knowledge_graph.tar.gz (SPARQL TSV as written by ROBOT:
# the header carries the query variables, cells are RDF terms in N-Triples syntax)
KG_RESULTS = "knowledge_graph/validation/"
KG_RESULT_DICTIONARY = [
    (KG_RESULTS + "01_genome_quality_summary.tsv", "?genomeId", "RDF literal", "Catalogue genome identifier (genomes.tsv genome_id)"),
    (KG_RESULTS + "01_genome_quality_summary.tsv", "?completeness", "RDF literal (xsd:double)", "CheckM2 completeness (%)"),
    (KG_RESULTS + "01_genome_quality_summary.tsv", "?contamination", "RDF literal (xsd:double)", "CheckM2 contamination (%)"),
    (KG_RESULTS + "01_genome_quality_summary.tsv", "?buscoCompleteness", "RDF literal (xsd:double)", "BUSCO complete single-copy markers (%)"),
    (KG_RESULTS + "01_genome_quality_summary.tsv", "?tier", "RDF literal", "MIMAG tier (HQ, MQ)"),
    (KG_RESULTS + "02_drep_clusters.tsv", "?clusterId", "RDF literal", "Species cluster identifier SC_NNN"),
    (KG_RESULTS + "02_drep_clusters.tsv", "?representativeId", "RDF literal", "Representative genome of the cluster"),
    (KG_RESULTS + "02_drep_clusters.tsv", "?nMembers", "integer", "Number of member genomes"),
    (KG_RESULTS + "03_mags_per_metagenome.tsv", "?metasmId", "RDF literal", "Metagenome assembly identifier (<culture>_assembly)"),
    (KG_RESULTS + "03_mags_per_metagenome.tsv", "?nMags", "integer", "Number of catalogue bins binned from that assembly"),
    (KG_RESULTS + "04_full_provenance_chain.tsv", "?envSample", "IRI", "Environmental sample individual"),
    (KG_RESULTS + "04_full_provenance_chain.tsv", "?cultureId", "RDF literal", "Culture alias"),
    (KG_RESULTS + "04_full_provenance_chain.tsv", "?extractId", "RDF literal", "DNA extract identifier"),
    (KG_RESULTS + "04_full_provenance_chain.tsv", "?runId", "RDF literal", "Sequencing run alias"),
    (KG_RESULTS + "04_full_provenance_chain.tsv", "?genomeId", "RDF literal", "Single-organism genome identifier"),
    (KG_RESULTS + "05_dna_concentration_by_kit.tsv", "?kit", "IRI", "DNA extraction kit individual"),
    (KG_RESULTS + "05_dna_concentration_by_kit.tsv", "?nMeasurements", "integer", "Number of Qubit concentration values for extracts made with the kit"),
    (KG_RESULTS + "05_dna_concentration_by_kit.tsv", "?minNgUl", "RDF literal (xsd:double)", "Minimum concentration (ng/uL)"),
    (KG_RESULTS + "05_dna_concentration_by_kit.tsv", "?meanNgUl", "RDF literal (xsd:double)", "Mean concentration (ng/uL)"),
    (KG_RESULTS + "05_dna_concentration_by_kit.tsv", "?maxNgUl", "RDF literal (xsd:double)", "Maximum concentration (ng/uL)"),
    (KG_RESULTS + "06_genome_taxonomy_by_phylum.tsv", "?phylum", "RDF literal", "GTDB phylum parsed from the genome's GTDB-Tk classification"),
    (KG_RESULTS + "06_genome_taxonomy_by_phylum.tsv", "?nGenomes", "integer", "Number of catalogue genomes in the phylum"),
]

DICTIONARY = [
    # (file, column, type, description)
    ("genomes.tsv", "genome_id", "string", "Catalogue genome identifier; single-organism assemblies carry the culture alias (e.g. MR59-1), bins carry <assembly>.<bin> where the assembly is the culture alias or, for the D-series enrichments, the sequencing library (e.g. C-14.1, D11_ont.3; source_culture gives the culture)"),
    ("genomes.tsv", "cultivation_track", "string", "pure-culture isolation | selective enrichment | thermophilic isolation"),
    ("genomes.tsv", "source_culture", "string", "Alias of the culture the genome was recovered from (join key into cultures.tsv sample_name)"),
    ("genomes.tsv", "parent_environmental_sample", "string", "Environmental sample the culture derives from (join key into sites_environments.tsv sample_id)"),
    ("genomes.tsv", "quality_tier", "string", "MIMAG tier: HQ (high-quality), MQ (medium-quality); rule in the deposit README"),
    ("genomes.tsv", "checkm2_completeness", "float", "CheckM2 v1.0.2 completeness (%)"),
    ("genomes.tsv", "checkm2_contamination", "float", "CheckM2 v1.0.2 contamination (%)"),
    ("genomes.tsv", "busco_complete", "float", "BUSCO v5.8.3 complete single-copy markers (%), lineage chosen from the GTDB placement"),
    ("genomes.tsv", "busco_duplicated", "float", "BUSCO v5.8.3 duplicated single-copy markers (%)"),
    ("genomes.tsv", "has_16S", "0/1", "16S rRNA gene detected by barrnap v0.9"),
    ("genomes.tsv", "has_23S", "0/1", "23S rRNA gene detected by barrnap v0.9"),
    ("genomes.tsv", "has_5S", "0/1", "5S rRNA gene detected by barrnap v0.9"),
    ("genomes.tsv", "n_trnas", "integer", "tRNA genes predicted by tRNAscan-SE v2.0.12 (all isotypes)"),
    ("genomes.tsv", "n_trna_aa", "integer", "Standard amino acids (of 20) with at least one predicted tRNA; fMet counts as Met and Ile2 as Ile; the MIMAG tRNA criterion is n_trna_aa >= 18"),
    ("genomes.tsv", "n_contigs", "integer", "Number of contigs in the deposited genome"),
    ("genomes.tsv", "n_circular_contigs", "integer", "Contigs the assembler reported as circular (hifiasm contig-name suffix c; Flye assembly_info circ. = Y); a closed circular genome has n_contigs = 1 and n_circular_contigs = 1"),
    ("genomes.tsv", "topology", "string", "circular_single_contig (closed genome), linear_single_contig, circular_largest_contig (the largest contig is circular, further contigs present), circular_minor_contigs (circular contigs only among the smaller ones), no_circular_contig"),
    ("genomes.tsv", "circular_fraction", "float", "Share of the genome length in contigs the assembler reported as circular"),
    ("genomes.tsv", "mean_depth", "float", "Length-weighted mean read depth (fold) of the genome from the sample's own reads mapped to its assembly, as submitted to ENA (COVERAGE of the assembly manifest; samtools mean depth for single-organism assemblies, MetaBAT2 depth file for bins)"),
    ("genomes.tsv", "fulllength_protein_fraction", "float", "Consensus-error check: fraction of Bakta-predicted proteins whose length is at least 90 % of their best DIAMOND hit in the UniRef90-based protein clusters of the Bakta database v6.0 (Bakta v1.12.0 predictions, DIAMOND v2.1.16; Watson and Warr 2019 criterion); low values indicate frameshift errors in the consensus"),
    ("genomes.tsv", "gunc_clade_separation_score", "float", "Chimerism check: GUNC v1.0.6 maximum clade separation score against proGenomes 2.1 (0 = all contigs assigned to one lineage)"),
    ("genomes.tsv", "gunc_pass", "true/false", "GUNC verdict: false when the clade separation score exceeds 0.45 at any taxonomic level"),
    ("genomes.tsv", "gtdb_taxonomy", "string", "GTDB-Tk v2.6.1 lineage against GTDB release 226 (d__;p__;c__;o__;f__;g__;s__)"),
    ("genomes.tsv", "drep_species_cluster", "string", "dRep v3.6.2 95% ANI species cluster (SC_001 to SC_171; join key into species_clusters.tsv cluster_id); the members of a cluster are the genomes carrying its identifier here"),
    ("genomes.tsv", "is_representative", "true/false", "Genome is the dRep representative of its species cluster"),
    ("genomes.tsv", "same_culture_redundant_with", "string", "Empty for most genomes; for a genome whose culture contributed another genome to the same species cluster (pilot enrichment cultures assembled from two or three sequencing runs), the genome_id of the retained genome of that group (cluster representative, else main-stage assembly, else higher CheckM2 completeness, then lower contamination); all such genomes are kept in the catalogue"),
    ("genomes.tsv", "ena_biosample_accession", "string", "ENA BioSample (ERS): of the bin itself for bins, of the culture for single-organism assemblies"),
    ("genomes.tsv", "ena_run_accession", "string", "ENA sequencing run (ERR) the genome was assembled from (join key into sequencing_runs.tsv)"),
    ("genomes.tsv", "ena_assembly_accession", "string", "ENA accession of the deposited sequence: GCA genome accession for single-organism assemblies, ERZ analysis accession for bins"),
    ("genomes_failed_qc.tsv", "genome_id", "string", "Identifier of a genome below the catalogue thresholds, same convention as genomes.tsv genome_id (culture alias for single-organism assemblies, <assembly>.<bin> for bins)"),
    ("genomes_failed_qc.tsv", "cultivation_track", "string", "pure-culture isolation | selective enrichment | thermophilic isolation"),
    ("genomes_failed_qc.tsv", "source_culture", "string", "Alias of the culture the genome was recovered from (join key into cultures.tsv sample_name)"),
    ("genomes_failed_qc.tsv", "checkm2_completeness", "float", "CheckM2 v1.0.2 completeness (%)"),
    ("genomes_failed_qc.tsv", "checkm2_contamination", "float", "CheckM2 v1.0.2 contamination (%)"),
    ("genomes_failed_qc.tsv", "busco_complete", "float", "BUSCO v5.8.3 complete single-copy markers (%), lineage chosen from the GTDB placement"),
    ("genomes_failed_qc.tsv", "busco_duplicated", "float", "BUSCO v5.8.3 duplicated single-copy markers (%)"),
    ("genomes_failed_qc.tsv", "has_16S", "0/1", "16S rRNA gene detected by barrnap v0.9"),
    ("genomes_failed_qc.tsv", "has_23S", "0/1", "23S rRNA gene detected by barrnap v0.9"),
    ("genomes_failed_qc.tsv", "has_5S", "0/1", "5S rRNA gene detected by barrnap v0.9"),
    ("genomes_failed_qc.tsv", "n_trnas", "integer", "tRNA genes predicted by tRNAscan-SE v2.0.12 (all isotypes)"),
    ("genomes_failed_qc.tsv", "n_trna_aa", "integer", "Standard amino acids (of 20) with at least one predicted tRNA; fMet counts as Met and Ile2 as Ile"),
    ("genomes_failed_qc.tsv", "failed_criteria", "string", "Catalogue thresholds the genome fails, semicolon-separated: checkm2_completeness<50, checkm2_contamination>10, busco_complete<50 (a genome failing any one is excluded)"),
    ("sites_environments.tsv", "sample_id", "string", "Environmental sample identifier <site>-<code>"),
    ("sites_environments.tsv", "site", "string", "Sampling site number (41, 54, 55, 56, 59, 60)"),
    ("sites_environments.tsv", "material", "string", "Sampled material: Sediment | Biofilm | Soil | Surface soil | Deep soil | Rhizosphere soil | Saline soil | Saline sediment | Pond water | Algae | Composite (water, mud, biofilm)"),
    ("sites_environments.tsv", "collection_date", "date", "Collection date (ISO 8601)"),
    ("sites_environments.tsv", "geo_loc_name", "string", "MIxS geographic location name"),
    ("sites_environments.tsv", "lat_lon", "string", "MIxS latitude and longitude, decimal degrees"),
    ("sites_environments.tsv", "env_broad_scale", "string", "MIxS broad-scale environmental context, ENVO term"),
    ("sites_environments.tsv", "env_local_scale", "string", "MIxS local environmental context, ENVO term"),
    ("sites_environments.tsv", "env_medium", "string", "MIxS environmental medium, ENVO term"),
    ("sites_environments.tsv", "ena_accession", "string", "ENA BioSample of the environmental sample (ERS)"),
    ("cultures.tsv", "sample_name", "string", "Culture alias (join key for genomes.tsv source_culture)"),
    ("cultures.tsv", "cultivation_track", "string", "pure-culture isolation | selective enrichment | thermophilic isolation"),
    ("cultures.tsv", "organism", "string", "Scientific name registered at ENA for the culture BioSample"),
    ("cultures.tsv", "strain", "string", "Strain designation registered at ENA (empty where the sample was registered without one)"),
    ("cultures.tsv", "collection_date", "date", "Collection date of the source environmental sample (ISO 8601)"),
    ("cultures.tsv", "geo_loc_name", "string", "MIxS geographic location name of the source sample"),
    ("cultures.tsv", "lat_lon", "string", "MIxS latitude and longitude of the source sample; trailing zeros can differ from sites_environments.tsv, so compare numerically"),
    ("cultures.tsv", "isolation_source", "string", "Free-text isolation source as registered at ENA"),
    ("cultures.tsv", "env_sample_name", "string", "Source environmental sample (join key into sites_environments.tsv sample_id)"),
    ("cultures.tsv", "enrichment_name", "string", "Enrichment culture identifier <site>-<code> (selective-enrichment rows only; empty otherwise)"),
    ("cultures.tsv", "env_broad_scale", "string", "MIxS broad-scale environmental context of the source sample, ENVO term"),
    ("cultures.tsv", "env_local_scale", "string", "MIxS local environmental context of the source sample, ENVO term"),
    ("cultures.tsv", "env_medium", "string", "MIxS environmental medium of the source sample, ENVO term"),
    ("cultures.tsv", "culture_medium", "string", "Growth medium as used (name and supplements). Standard media by DSMZ number: R2A 830, NBP 1509, TSB 545, LB 381, marine broth 514; nutrient agar (thermophilic track) with 25 g/L agar; SIM (simulated desert medium) per litre: tryptone 8 g, yeast extract 1.5 g, glucose 0.5 g, soluble starch 0.5 g, sodium pyruvate 0.3 g, casamino acids 0.1 g, NaCl 70 g, Na2SO4 7 g, MgSO4 3 g, K2SO4 1.3 g, CaCl2 1 g, SrSO4 0.01 g, Na2SiO3 0.01 g, H3BO3 0.01 g, NaBr 0.01 g, NH4Cl 5.5 mg, NaNO2 1.5 mg, RbCl 1.5 mg, Li2SO4 1.1 mg, agar 15 g for plates"),
    ("cultures.tsv", "culture_medium_term", "string", "MicrO (Ontology of Prokaryotic Phenotypic and Metabolic Characters) class of the base medium, as a MICRO: CURIE"),
    ("cultures.tsv", "n_dna_extractions", "integer", "Number of DNA extractions of this culture recorded in the knowledge graph"),
    ("cultures.tsv", "dna_extraction_kit", "string", "DNA extraction kit(s), one per extraction, separated by '; '"),
    ("cultures.tsv", "dna_concentration_ng_ul", "string", "Qubit DNA concentration(s) in ng/uL, one per extraction in the same order, separated by '; '; empty where not measured or recorded as TOO HIGH"),
    ("cultures.tsv", "derived_from", "string", "ENA BioSample of the source environmental sample (ERS)"),
    ("cultures.tsv", "ena_accession", "string", "ENA BioSample of the culture (ERS)"),
    ("cultures.tsv", "note", "string", "Assembly outcome note for polymicrobial cultures (number of bins and bins passing QC)"),
    ("species_clusters.tsv", "cluster_id", "string", "Species cluster identifier SC_NNN (genomes.tsv drep_species_cluster)"),
    ("species_clusters.tsv", "drep_secondary_cluster", "string", "dRep secondary cluster identifier as written by dRep (primary_secondary)"),
    ("species_clusters.tsv", "representative", "string", "dRep representative genome (genomes.tsv genome_id); the tip name in representatives_tree.nwk"),
    ("species_clusters.tsv", "n_members", "integer", "Number of catalogue genomes in the cluster"),
    ("species_clusters.tsv", "has_graph", "true/false", "A pangenome graph was built for the cluster (three or more members; one row in pangenome_graphs.tsv)"),
    ("sequencing_runs.tsv", "ena_run_accession", "string", "ENA sequencing run (ERR); join key from genomes.tsv ena_run_accession"),
    ("sequencing_runs.tsv", "ena_experiment_accession", "string", "ENA experiment (ERX)"),
    ("sequencing_runs.tsv", "run_alias", "string", "Run alias as submitted to ENA (e.g. MR59-1_ont, D8_pb)"),
    ("sequencing_runs.tsv", "source_culture", "string", "Alias of the sequenced culture (join key into cultures.tsv sample_name and genomes.tsv source_culture)"),
    ("sequencing_runs.tsv", "cultivation_track", "string", "pure-culture isolation | selective enrichment | thermophilic isolation"),
    ("sequencing_runs.tsv", "ena_biosample_accession", "string", "ENA BioSample of the sequenced culture (ERS)"),
    ("sequencing_runs.tsv", "platform", "string", "Sequencing platform as registered at ENA (OXFORD_NANOPORE, PACBIO_SMRT)"),
    ("sequencing_runs.tsv", "instrument", "string", "Instrument model"),
    ("sequencing_runs.tsv", "flow_cell", "string", "ONT flow cell type (empty for PacBio runs)"),
    ("sequencing_runs.tsv", "library_kit", "string", "Library preparation kit"),
    ("sequencing_runs.tsv", "library_source", "string", "ENA library source: GENOMIC for the two isolation tracks, METAGENOMIC for selective enrichments"),
    ("sequencing_runs.tsv", "basecall_model", "string", "ONT basecalling model, several separated by ';' where a run combines basecalls; N/A (HiFi) for PacBio runs"),
    ("sequencing_runs.tsv", "ena_assembly_accession", "string", "ENA accession of the primary assembly built from this run: GCA genome accession for a single-organism assembly, ERZ analysis accession for a metagenome assembly (the bins of an enrichment are in genomes.tsv); empty for MR59-59, whose assembly was not deposited"),
    ("metagenome_libraries.tsv", "library_id", "string", "Soil metagenome library identifier (the sample column of the Kraken2 benchmark tables archived with the code)"),
    ("metagenome_libraries.tsv", "ena_study", "string", "ENA study of the reads (PRJEB125153)"),
    ("metagenome_libraries.tsv", "ena_biosample", "string", "ENA BioSample of the soil sample (ERS)"),
    ("metagenome_libraries.tsv", "ena_experiment", "string", "ENA experiment accession(s) (ERX); two values separated by ';' where a library was sequenced twice"),
    ("metagenome_libraries.tsv", "ena_run", "string", "ENA run accession(s) (ERR), in the same order as ena_experiment"),
    ("metagenome_libraries.tsv", "n_runs", "integer", "Number of sequencing runs deposited for the library"),
    ("metagenome_libraries.tsv", "instrument_model", "string", "Illumina instrument model(s) as registered at ENA"),
    ("metagenome_libraries.tsv", "library_kit", "string", "Library preparation kit(s) as registered at ENA"),
    ("metagenome_libraries.tsv", "sampling_trip", "string", "Sampling campaign of the soil sample (trip1 to trip5)"),
    ("metagenome_libraries.tsv", "classification_test_set", "integer", "1 if the library is in the 550-library test set of the read-classification benchmark, 0 otherwise"),
    ("metagenome_libraries.tsv", "note", "string", "Reason for exclusion from the test set (empty for the 550 test libraries)"),
    ("contig_topology.tsv", "genome_id", "string", "Catalogue genome identifier (genomes.tsv)"),
    ("contig_topology.tsv", "contig", "string", "Contig name as in the deposited assembly FASTA"),
    ("contig_topology.tsv", "length_bp", "integer", "Contig length in base pairs"),
    ("contig_topology.tsv", "circular", "true/false", "Circular according to the assembler (hifiasm contig-name suffix c; Flye assembly_info circ. = Y)"),
    ("pangenome_graphs.tsv", "cluster_id", "string", "Species cluster with a pangenome graph (species_clusters.tsv cluster_id); member names in graphs.tar, vcf.tar and viz.tar.gz start with it"),
    ("pangenome_graphs.tsv", "n_members", "integer", "Number of genomes in the graph (the PGGB haplotype count)"),
    ("pangenome_graphs.tsv", "representative", "string", "dRep representative genome (genomes.tsv genome_id); the reference path of both VCF files"),
    ("pangenome_graphs.tsv", "n_segments", "integer", "GFA segments (nodes) in the final smoothed graph"),
    ("pangenome_graphs.tsv", "n_links", "integer", "GFA links (edges)"),
    ("pangenome_graphs.tsv", "n_paths", "integer", "GFA paths (one per input contig)"),
    ("pangenome_graphs.tsv", "total_sequence_bp", "integer", "Total segment sequence length of the graph (bp)"),
    ("pangenome_graphs.tsv", "max_segment_bp", "integer", "Longest segment (bp)"),
    ("pangenome_graphs.tsv", "rep_length_bp", "integer", "Length of the representative genome (bp), the VCF reference"),
    ("pangenome_graphs.tsv", "accessory_frac", "float", "Graph sequence content beyond the representative length, as a fraction of graph content"),
    ("pangenome_graphs.tsv", "snps", "integer", "SNPs in the decomposed VCF"),
    ("pangenome_graphs.tsv", "indels", "integer", "Non-SNP variants shorter than 50 bp in the decomposed VCF"),
    ("pangenome_graphs.tsv", "svs", "integer", "Alleles of at least 50 bp in the bubble VCF, nested bubbles included"),
    ("pangenome_graphs.tsv", "sv_bp_total", "integer", "Summed length of those alleles (bp)"),
    ("pangenome_graphs.tsv", "sv_max_bp", "integer", "Longest such allele (bp)"),
    ("pangenome_graphs.tsv", "svs_top", "integer", "Top-level (INFO/LV = 0) alleles of at least 50 bp in the bubble VCF"),
    ("pangenome_graphs.tsv", "svs_top_le1mb", "integer", "Top-level alleles between 50 bp and 1 Mb"),
    ("pangenome_graphs.tsv", "svs_top_gt1mb", "integer", "Top-level alleles longer than 1 Mb"),
    ("pangenome_graphs.tsv", "query_genome_id", "string", "Mapping-uniqueness test: the non-representative member whose simulated reads are mapped (genomes.tsv genome_id)"),
    ("pangenome_graphs.tsv", "query_ani_to_representative", "float", "dRep ANI of the query member to the representative (fraction)"),
    ("pangenome_graphs.tsv", "query_selection", "string", "How the query member was chosen: holdout (the member held out in the read-recovery test) | ani_min (in three-member clusters, the member most divergent from the representative)"),
    ("pangenome_graphs.tsv", "query_n_reads", "integer", "Simulated reads from the query member (wgsim 2 x 150 bp, 20x, 0.5 % error, seed 42); every percentage below is over these reads, counted once per read"),
    *[("pangenome_graphs.tsv", f"{ref}_{metric}", "float", f"{what}, mapping to {target}")
      for ref, target in (("rep", "the representative's contigs (minimap2 -ax sr)"),
                          ("multi", "all members' contigs concatenated (minimap2 -ax sr)"),
                          ("graph", "the released graph (vg giraffe)"))
      for metric, what in (("mapped_pct", "% of reads mapped"),
                           ("recovered_pct", "% of reads recovered (identity >= 0.90 over the aligned block)"),
                           ("mapq20_pct", "% of reads with mapping quality >= 20"),
                           ("rec_mapq20_pct", "% of reads both recovered and with mapping quality >= 20"),
                           ("mapq0_pct", "% of reads mapped with mapping quality 0"))],
    ("pangenome_graphs.tsv", "graph_minus_rep_pp", "float", "graph_rec_mapq20_pct minus rep_rec_mapq20_pct (percentage points)"),
    ("pangenome_graphs.tsv", "graph_minus_multi_pp", "float", "graph_rec_mapq20_pct minus multi_rec_mapq20_pct (percentage points)"),
    ("kraken2_genome_taxids.tsv", "genome_id", "string", "dRep representative genome (genomes.tsv genome_id)"),
    ("kraken2_genome_taxids.tsv", "taxid", "integer", "Taxid of the genome in the GTDB release 226 Kraken2 taxonomy: an existing GTDB species taxid, or a new node of kraken2_new_taxa.tsv"),
    ("kraken2_genome_taxids.tsv", "scientific_name", "string", "GTDB species name, or the name of the new species node"),
    ("kraken2_genome_taxids.tsv", "assignment_class", "string", "species_exact (existing GTDB species taxid) | novel_species_under_genus (new species node under an existing genus) | novel_genus_under_family (new genus node under an existing family and a new species node under it)"),
    ("kraken2_new_taxa.tsv", "taxid", "integer", "New taxid, numbered after the largest taxid of the GTDB release 226 Kraken2 taxonomy"),
    ("kraken2_new_taxa.tsv", "parent_taxid", "integer", "Parent node: an existing GTDB genus or family taxid, or a new genus taxid of this table"),
    ("kraken2_new_taxa.tsv", "rank", "string", "species | genus"),
    ("kraken2_new_taxa.tsv", "name", "string", "Scientific name of the node (placeholder names built from the representative's genome_id)"),
    (REFERENCE_MANIFEST, "accession", "string", "GTDB release 226 bacterial representative genome (NCBI assembly accession)"),
    (REFERENCE_MANIFEST, "source_file", "string", "Path of the genome FASTA within the GTDB-Tk release 226 data package (skani/ directory)"),
    (REFERENCE_MANIFEST, "bytes", "integer", "Size of that gzipped FASTA file (bytes)"),
    (REFERENCE_MANIFEST, "md5", "string", "MD5 of that gzipped FASTA file"),
    *KG_RESULT_DICTIONARY,
]


def write_data_dictionary(tables: dict[str, list[str]]) -> int:
    """Write DATA_DICTIONARY.tsv and check it covers exactly the columns written."""
    described = defaultdict(list)
    for f, c, _, _ in DICTIONARY:
        described[f].append(c)
    if set(described) != set(tables):
        raise ValueError(f"DATA_DICTIONARY files {sorted(set(described) ^ set(tables))} have no table or no rows")
    for fname, cols in tables.items():
        if described[fname] != cols:
            raise ValueError(f"DATA_DICTIONARY out of sync for {fname}:\n"
                             f"  table:      {cols}\n  dictionary: {described[fname]}")
    with (DEPOSIT_DIR / "DATA_DICTIONARY.tsv").open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["file", "column", "type", "description"])
        w.writerows(DICTIONARY)
    return len(DICTIONARY)


def write_license() -> None:
    if not LICENSE_SRC.exists():
        raise FileNotFoundError(f"missing license text: {LICENSE_SRC}")
    shutil.copy2(LICENSE_SRC, DEPOSIT_DIR / "LICENSE")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(archives: dict[str, list[tuple[str, int, str]]]) -> tuple[int, int]:
    """MANIFEST.tsv: path, archive, bytes, sha256.

    One row per shipped file (archive column empty; MANIFEST.tsv itself excluded)
    followed by one row per archive member (path = member name, archive = the
    archive it sits in). Returns (shipped files, archive members)."""
    rows = []
    for p in sorted(DEPOSIT_DIR.iterdir()):
        if p.name != "MANIFEST.tsv":
            rows.append((p.name, "", p.stat().st_size, sha256(p)))
    n_files = len(rows)
    for archive, members in archives.items():
        for name, size, digest in members:
            rows.append((name, archive, size, digest))
    with (DEPOSIT_DIR / "MANIFEST.tsv").open("w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["path", "archive", "bytes", "sha256"])
        w.writerows(rows)
    return n_files, len(rows) - n_files


def inventory_table(c: dict) -> str:
    """The file inventory at the top of the README: one line per file of the record."""
    kg, pg, kr, ph = c["kg"], c["pg"], c["kr"], c["phylo"]
    rows = [
        ("README.md", "this description"),
        ("DATA_DICTIONARY.tsv", f"type and meaning of every column of every table ({c['n_dict']} rows)"),
        ("MANIFEST.tsv", "size and SHA-256 of every other file and of every archive member"),
        ("LICENSE", "CC BY 4.0"),
        ("genomes.tsv", f"{c['genomes']} catalogue genomes: quality, taxonomy, species cluster, ENA accessions"),
        ("genomes_failed_qc.tsv", f"{c['failed_qc']} genomes that failed the catalogue thresholds: QC metrics and failed criteria"),
        ("species_clusters.tsv", f"{c['clusters']} dRep species clusters: representative, size, graph flag"),
        ("cultures.tsv", f"{c['cultures']} cultures: organism, source sample, medium, DNA extraction"),
        ("sites_environments.tsv", f"{c['env_samples']} environmental source samples from six sites"),
        ("sequencing_runs.tsv", f"{c['runs']} long-read sequencing runs with the ENA accession of the assembly built from each"),
        ("contig_topology.tsv", f"{fmt(c['contigs'])} contigs: length and circularity"),
        ("metagenome_libraries.tsv", f"{c['libraries']} soil metagenome libraries of the read-classification benchmark"),
        (TREE_FILE, f"maximum-likelihood tree of the {ph['n_tips']} representatives (Newick)"),
        (MSA_FILE, f"its input alignment: GTDB-Tk bac120 concatenated markers, {ph['n_tips']} sequences x {fmt(ph['msa_columns'])} columns"),
        ("pangenome_graphs.tsv", f"{pg['n_graphs']} pangenome graphs: graph, variant and mapping-uniqueness statistics"),
        ("pggb_params.yml", f"PGGB v{pg['pggb_version']} invocation shared by all graphs"),
        ("graphs.tar", f"{pg['n_graphs']} gzipped GFA graphs, SC_NNN.gfa.gz"),
        ("vcf.tar", f"{2 * pg['n_graphs']} bgzipped VCFs, SC_NNN.vcf.gz and SC_NNN.decomposed.vcf.gz"),
        ("viz.tar.gz", f"{pg['n_graphs']} graph layout images, SC_NNN.draw.png"),
        ("kraken2_genome_taxids.tsv", f"taxid of each of the {kr['n_representatives']} representatives in the GTDB release 226 Kraken2 taxonomy"),
        ("kraken2_new_taxa.tsv", f"the {kr['n_new_nodes']} taxonomy nodes added to that taxonomy"),
        (REFERENCE_MANIFEST, f"the {fmt(c['reference_genomes'])} GTDB genomes of the external reference in the placement test"),
        (KG_ARCHIVE, f"knowledge graph: {len(kg['members'])} files (Turtle modules, ShEx shapes, schema, validation outputs)"),
    ]
    if [r[0] for r in rows] != list(OWNED_FILES):
        raise ValueError("README inventory and OWNED_FILES disagree")
    return "\n".join(["| File | Content |", "|---|---|"] + [f"| `{f}` | {d} |" for f, d in rows])


def build_readme(c: dict) -> None:
    kg, pg, kr, dna, ph = c["kg"], c["pg"], c["kr"], c["dna"], c["phylo"]
    tracks = c["tracks"]
    tiers = c["tiers"]
    fc = c["failed_criteria"]
    (shared_taxid, shared_genomes), = kr["shared"].items()
    shared_name = next(r["scientific_name"] for r in c["kraken_rows"] if r["taxid"] == shared_taxid)
    md = f"""# Rub' al-Khali Pangenome Reference (RAK-PR) — data deposit

This deposit accompanies the Scientific Data paper *{PAPER_TITLE}*.
Version {RECORD_VERSION}, DOI [{RECORD_DOI}](https://doi.org/{RECORD_DOI}).

{inventory_table(c)}

**Reading order**: `genomes.tsv` is the hub; every other table joins to it
(`species_clusters.tsv` on `drep_species_cluster`, `cultures.tsv` on
`source_culture`, `sites_environments.tsv` on `parent_environmental_sample`,
`sequencing_runs.tsv` on `ena_run_accession`, `contig_topology.tsv` on
`genome_id`). `genomes_failed_qc.tsv` lists the genomes left out of the
catalogue and joins to `cultures.tsv` on `source_culture`.
`DATA_DICTIONARY.tsv` defines every column. Genome, culture and sample
identifiers are laboratory aliases; site, material and cultivation track are
given by the columns, not by the identifier. Then the
phylogeny, the pangenome graphs (`pangenome_graphs.tsv` first), the Kraken2
taxonomy extension, and the knowledge graph, which holds the same records as
linked data.

It packages the project-wide tables, the pangenome graphs, the knowledge-graph
modules and the Kraken2 taxonomy extension that ENA does not host. Raw
sequencing reads, primary assemblies and metagenome-assembled bins for the
{c['genomes']} catalogue genomes are at ENA under study
[`PRJEB111735`](https://www.ebi.ac.uk/ena/browser/view/PRJEB111735); the
Illumina soil metagenomes used for the read-classification benchmark are under
study `PRJEB125153`. The knowledge-graph modules are built to load into the
Rub' al-Khali SPARQL endpoint at [rubalkhali.science](https://rubalkhali.science/);
until that deployment is announced, this deposit is the reference copy.

**Code that produced this deposit**: GitHub repository
[`bio-ontology-research-group/eqmgc`](https://github.com/bio-ontology-research-group/eqmgc)
(MIT), archived on Zenodo with a code DOI at each release.

**License**: [CC BY 4.0](LICENSE). Cite the paper above when re-using any part.

**Layout**: the record is flat. The knowledge graph ships as one archive
(`knowledge_graph.tar.gz`; `tar -xzf` unpacks it into `knowledge_graph/`), the
per-cluster pangenome files as three archives by type (`graphs.tar`,
`vcf.tar`, `viz.tar.gz`), and every other file is at the top level.

**Integrity**: `MANIFEST.tsv` (columns `path`, `archive`, `bytes`, `sha256`)
lists every other file with its size in bytes and SHA-256 digest, then every member of the four archives with the archive it sits
in and the size and digest of the member itself; for example,
`tar -xzOf knowledge_graph.tar.gz knowledge_graph/rakpr_tbox.ttl | sha256sum`
reproduces the digest of that member. **Columns**: `DATA_DICTIONARY.tsv` defines
every column of every table in this deposit (type and meaning); a table inside
an archive is named by its member path.

---

## Tabular records

### `genomes.tsv` — {c['genomes']} rows

One row per catalogue genome; the hub that joins the other records
({tracks['selective enrichment']} from selective enrichment,
{tracks['pure-culture isolation']} from pure-culture isolation,
{tracks['thermophilic isolation']} from thermophilic isolation;
{tiers['HQ']} HQ, {tiers['MQ']} MQ). Columns: identifier,
cultivation track, source culture, parent environmental sample, MIMAG tier,
CheckM2 v1.0.2 completeness and contamination, BUSCO v5.8.3 completeness and
duplication, rRNA genes (barrnap v0.9), tRNA gene count and the number of
standard amino acids with a tRNA (tRNAscan-SE v2.0.12), GTDB-Tk v2.6.1 lineage
(GTDB release 226), dRep v3.6.2 species cluster and representative flag, the
same-culture redundancy flag (genomes of one culture in one cluster are
independent assemblies of the same organism; the additional ones name the
retained genome), contig and circularity summary, the consensus-error check
(full-length protein fraction) and the GUNC chimerism check, and the ENA
BioSample, run and assembly accessions.

MIMAG tier rule (completeness under both CheckM2 and BUSCO, contamination under
CheckM2): HQ = completeness ≥ 90 %, contamination ≤ 5 %, all three rRNA genes
and tRNAs for ≥ 18 of the 20 standard amino acids (`n_trna_aa`);
MQ = completeness ≥ 50 % and contamination ≤ 10 %. {c['n_trna_pass']} of the
{c['genomes']} genomes satisfy the tRNA criterion.

### `genomes_failed_qc.tsv` — {c['failed_qc']} rows

One row per assembled genome below the catalogue thresholds (MQ floor:
completeness ≥ 50 % under CheckM2 and BUSCO, contamination ≤ 10 % under CheckM2);
these genomes are not in `genomes.tsv`. Columns:
identifier, cultivation track, source culture, the CheckM2, BUSCO, rRNA and tRNA
metrics of `genomes.tsv`, and `failed_criteria`, the thresholds each genome fails
(`checkm2_completeness<50` {fc['checkm2_completeness<50']},
`checkm2_contamination>10` {fc['checkm2_contamination>10']},
`busco_complete<50` {fc['busco_complete<50']}; a genome can fail more than one).

### `sites_environments.tsv` — {c['env_samples']} rows

Environmental source samples from the six Rub' al-Khali sampling sites
(41, 54, 55, 56, 59, 60): material, collection date, coordinates, MIxS/ENVO
descriptors and the ENA BioSample accession. `sample_id` is the join key from
`genomes.tsv` (`parent_environmental_sample`) and `cultures.tsv`
(`env_sample_name`).

### `cultures.tsv` — {c['cultures']} rows

One row per culture across the three cultivation tracks
({c['culture_tracks']['pure-culture isolation']} isolates,
{c['culture_tracks']['selective enrichment']} enrichments,
{c['culture_tracks']['thermophilic isolation']} thermophilic): organism and strain
as registered at ENA, source sample and its environmental descriptors, culture
medium with its MicrO class (`MICRO:` CURIE), DNA extraction kit and Qubit concentration,
and the ENA BioSample accessions of the culture and of its source sample.
{dna['n_cultures_multi']} cultures were extracted more than once; their kits and
concentrations are listed in extraction order, separated by `; `
(`n_dna_extractions` gives the count). Of the {dna['n_extractions']} extractions,
{dna['n_with_concentration']} carry a concentration; the remaining
{dna['n_empty_concentration']} ({dna['n_cultures_empty']} cultures) were not
measured or read above the Qubit range and are left empty here and in the
knowledge graph.

### `species_clusters.tsv` — {c['clusters']} rows

One row per dRep 95 % ANI species cluster: `cluster_id` (`SC_NNN`), the raw dRep
secondary-cluster identifier, the representative genome, the member count and
`has_graph` ({pg['n_graphs']} clusters with three or more members have a
pangenome graph). The members of a cluster are the rows of `genomes.tsv` with
that `drep_species_cluster`; the list is not repeated here.

### `sequencing_runs.tsv` — {c['runs']} rows

One row per long-read sequencing run at ENA: run, experiment and BioSample
accessions, the sequenced culture, platform, instrument, flow cell, library kit
and basecalling model, and the ENA accession of the primary assembly built from
the run ({c['run_gca']} GCA genome accessions for single-organism assemblies,
{c['run_erz']} ERZ analysis accessions for metagenome assemblies; empty for
MR59-59, whose assembly was not deposited). The bins of an enrichment carry
their own accessions in `genomes.tsv`; both tables share `ena_run_accession`.

### `metagenome_libraries.tsv` — {c['libraries']} rows

The soil metagenome libraries of the read-classification benchmark, ENA study
PRJEB125153: BioSample, experiment and run accessions, instrument and library
kit, sampling campaign, and the test-set flag ({c['test_libraries']} libraries in
the benchmark; the excluded library carries the reason in `note`).

### `contig_topology.tsv` — {c['contigs']} rows

One row per contig of the {c['genomes']} genomes: length and the assembler's
circularity flag (hifiasm contig-name suffix `c`; Flye `assembly_info.txt`
`circ.` = Y). `genomes.tsv` summarises it per genome in `n_contigs`,
`n_circular_contigs`, `circular_fraction` and `topology`.

---

## Phylogeny of the species representatives

`{TREE_FILE}` is the IQ-TREE v3.0.1 maximum-likelihood tree of the {ph['n_tips']}
dRep representatives (LG+G+F, 1,000 ultrafast bootstrap replicates; support
values on the internal nodes), unrooted, in Newick. `{MSA_FILE}` is its input
alignment: the GTDB-Tk v2.6.1 concatenated alignment of the 120 bacterial marker
proteins (bac120), {ph['n_tips']} sequences of {fmt(ph['msa_columns'])} aligned
columns. Tip and sequence names are `genomes.tsv` `genome_id` (the
`representative` of `species_clusters.tsv`).

---

## `knowledge_graph.tar.gz` — RAK-PR knowledge graph

A TBox extension and five ABox modules in Turtle, {fmt(kg['triples'])} asserted
triples over {fmt(kg['individuals'])} named individuals, with the ShEx shapes
used to validate them and the schema documentation. Same namespace
(`https://rubalkhali.science/kb/`, prefix `rak:`) as the Rub' al-Khali knowledge
graph; the TBox imports the companion TBox and the modules merge into that
graph without IRI collisions. `tar -xzf knowledge_graph.tar.gz` unpacks the
{len(kg['members'])} files below into `knowledge_graph/`; one module can be read
without unpacking, e.g.
`tar -xzOf knowledge_graph.tar.gz knowledge_graph/rakpr_tbox.ttl > rakpr_tbox.ttl`.

| Member | Contents | Triples |
|---|---|---|
| `knowledge_graph/rakpr_tbox.ttl` | TBox extension: {kg['classes']} classes, {kg['object_properties']} object and {kg['datatype_properties']} datatype properties, software individuals | {fmt(kg['per_module']['rakpr_tbox.ttl'])} |
| `knowledge_graph/rakpr_sites_env_samples.ttl` | 6 sampling sites (reused) and {c['env_samples']} environmental samples | {fmt(kg['per_module']['rakpr_sites_env_samples.ttl'])} |
| `knowledge_graph/rakpr_cultures.ttl` | {c['cultures']} cultures and their cultivation processes, and the 33 culture media (individuals typed by their MicrO class) | {fmt(kg['per_module']['rakpr_cultures.ttl'])} |
| `knowledge_graph/rakpr_dna_extraction.ttl` | {dna['n_extractions']} DNA extracts, {dna['n_with_concentration']} Qubit concentration measurements | {fmt(kg['per_module']['rakpr_dna_extraction.ttl'])} |
| `knowledge_graph/rakpr_assemblies.ttl` | sequencing runs, assemblies and bins for the {c['genomes']} genomes with QC and GTDB-Tk annotations, and one organism individual per genome typed by its NCBI taxon | {fmt(kg['per_module']['rakpr_assemblies.ttl'])} |
| `knowledge_graph/rakpr_drep_clusters.ttl` | {c['clusters']} species clusters with {c['genomes']} member links | {fmt(kg['per_module']['rakpr_drep_clusters.ttl'])} |
| `knowledge_graph/shex/*.shex` | {kg['n_shex']} ShEx shape files: sites and environmental samples, cultures, DNA extraction, sequencing, assemblies, species clusters and the study individual | |
| `knowledge_graph/validation/` | {kg['n_reports']} archived validation outputs: shape maps, ShEx conformance, ELK consistency, OWL profile reports, merge gate, competency-query logs and the six competency-query result tables (`01_*.tsv` to `06_*.tsv`, columns in `DATA_DICTIONARY.tsv`); paths under `kg/` inside the logs refer to the code repository | |
| `knowledge_graph/IRI_REGISTRY.md` | Per-entity IRI allocation table | |
| `knowledge_graph/RAKPR_KG_schema.pdf` | Schema reference: classes, properties, process chains, SPARQL examples | |

---

## Pangenome graphs — per-species PGGB graphs

{pg['n_graphs']} species-level pangenome graphs built with PGGB v{pg['pggb_version']},
one per dRep cluster with three or more members ({pg['min_members']} to
{pg['max_members']} genomes; {pg['genomes_covered']} of the {c['genomes']} catalogue
genomes are in a graph). Each cluster has a GFA 1.0 graph, a bubble-level VCF
against the cluster's dRep representative, an atomic-variant decomposition of
that VCF and an odgi linear-layout image; the per-cluster files are bundled by
type (Zenodo accepts at most 100 files per record) and one `pggb_params.yml`
records the invocation shared by every graph.

| Path | Description |
|---|---|
| `pangenome_graphs.tsv` | One row per graph: member count and representative; segments, links, paths, total sequence and longest segment; variant content (SNPs and short variants of the decomposed VCF, structural alleles of the bubble VCF, accessory fraction); and the mapping-uniqueness test (reads simulated from one non-representative member, mapped to the representative, to all members concatenated and to the graph) |
| `graphs.tar` | `SC_NNN.gfa.gz`: final smoothed pangenome graph, gzipped GFA 1.0 |
| `vcf.tar` | `SC_NNN.vcf.gz` (bubble-level VCF against the dRep representative) and `SC_NNN.decomposed.vcf.gz` (atomic-variant decomposition), bgzip-compressed. Bubble alleles longer than about 1 Mb mark regions the graph left unresolved between near-identical members or between circular contigs with different start positions; they are not single structural variants |
| `viz.tar.gz` | `SC_NNN.draw.png`: linear layout image rendered by odgi |
| `pggb_params.yml` | PGGB invocation and tool versions shared by all graphs; the per-cluster haplotype count and VCF reference path are the `n_members` and `representative` columns of `pangenome_graphs.tsv` |

To extract one graph without unpacking the archive:
`tar -xOf graphs.tar SC_011.gfa.gz | gunzip -c > SC_011.gfa`.

Graph paths and VCF contig names follow the PanSN convention
`<genome_id>#1#<contig>`, with `genome_id` as in `genomes.tsv` and `contig` as
in `contig_topology.tsv`; VCF sample columns are `genome_id` values.

---

## Kraken2 taxonomy extension — `kraken2_genome_taxids.tsv`, `kraken2_new_taxa.tsv`

The two tables place the {kr['n_representatives']} dRep representatives in the
GTDB release 226 Kraken2 taxonomy, as used for the read-classification benchmark
in the paper; no GTDB file is redistributed. `kraken2_genome_taxids.tsv` gives
one taxid per representative: {kr['n_species_exact']} match an existing GTDB
species and keep its taxid, {kr['n_novel_species']} novel species received a new
species node under their genus, and {kr['n_novel_genus']} novel genera received a
new genus node and a species node under their family. Two representatives,
{' and '.join(f'`{g}`' for g in shared_genomes)}, fall in the same GTDB species
(*{shared_name}*, taxid {shared_taxid}), so the table holds
{kr['n_unique_taxids']} distinct taxids. `kraken2_new_taxa.tsv` lists the
{kr['n_new_nodes']} added nodes ({kr['n_novel_species'] + kr['n_novel_genus']}
species, {kr['n_novel_genus']} genus).

The base taxonomy is `names.dmp` (MD5 `{kr['base_md5']['names.dmp']}`) and
`nodes.dmp` (MD5 `{kr['base_md5']['nodes.dmp']}`) of the GTDB release 226
Kraken2 index the paper classified against (its `hash.k2d` has MD5
`{kr['base_md5']['hash.k2d']}`). To rebuild the database of the paper, append one line per row of
`kraken2_new_taxa.tsv` to each file, in the order of the table, then add the
representative genomes (the ENA assemblies of the `genomes.tsv` rows with
`is_representative = true`) with their taxid in the FASTA headers:

```bash
mkdir -p db/taxonomy && cp <GTDB r226 Kraken2 index>/{{names,nodes}}.dmp db/taxonomy/
tail -n +2 kraken2_new_taxa.tsv | awk -F'\\t' -v OFS='\\t' '{{print $1,"|",$4,"|","-","|","scientific name","|"}}' >> db/taxonomy/names.dmp
tail -n +2 kraken2_new_taxa.tsv | awk -F'\\t' -v OFS='\\t' '{{print $1,"|",$2,"|",$3,"|","-","|"}}' >> db/taxonomy/nodes.dmp
# for each representative: sed "s/^>/>kraken:taxid|<taxid>|/" <genome>.fa > <genome>.k2.fa
kraken2-build --add-to-library <genome>.k2.fa --db db      # once per representative
kraken2-build --build --db db
```

In the paper, reads are classified against this database and against the GTDB
index, and the two per-read results are merged; the build and merge scripts
(`validation/kraken2/02_build_eq_db.sh`, `04_merge_perread.py`) are in the code
repository.

---

## `{REFERENCE_MANIFEST}` — external reference of the placement test

The {fmt(c['reference_genomes'])} GTDB release 226 bacterial representative
genomes that form the external reference in the paper's placement test, with
the path of each FASTA file within the GTDB-Tk release 226 data package and the
file's size and MD5, so the reference can be rebuilt exactly from that package.

---

## How to cite

Cite the paper above and this Zenodo deposit
(version {RECORD_VERSION}, https://doi.org/{RECORD_DOI}). If you
re-use the analysis code, also cite the code repository's Zenodo DOI.

## Provenance

Assembled by `pipeline/06_deposit/build_zenodo_deposit.py` in the code
repository. The eight tabular records are joins over the metadata sheets, QC
outputs, ENA submission manifests and dRep tables tracked there; every count in
this README was computed from the files in this deposit at build time.
"""
    (DEPOSIT_DIR / "README.md").write_text(md)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> int:
    global DEPOSIT_DIR
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=DEPOSIT_DIR,
                    help="output directory (default: deposit/ at the repository root)")
    DEPOSIT_DIR = ap.parse_args().out.resolve()

    if DEPOSIT_DIR.exists():
        # Replace only the files we own; anything else would be uploaded without a manifest row,
        # so stop before deleting anything.
        foreign = sorted(p.name for p in DEPOSIT_DIR.iterdir()
                         if not (p.name in OWNED_FILES and p.is_file()))
        if foreign:
            raise SystemExit(f"{DEPOSIT_DIR} holds entries this build does not own: {foreign}; "
                             "remove them or pass another --out")
        for fname in OWNED_FILES:
            f = DEPOSIT_DIR / fname
            if f.is_file():
                f.unlink()
    DEPOSIT_DIR.mkdir(parents=True, exist_ok=True)

    genomes = build_genomes_tsv()
    env = build_sites_environments_tsv()
    cultures, dna = build_cultures_tsv()
    failed_qc, failed_criteria = build_genomes_failed_qc_tsv({g["genome_id"] for g in genomes},
                                                             {r["sample_name"] for r in cultures})
    clusters = build_species_clusters_tsv(genomes)
    runs = build_sequencing_runs_tsv(cultures)
    libraries = build_metagenome_libraries_tsv()
    contigs = build_contig_topology_tsv({g["genome_id"] for g in genomes})
    phylo = stage_phylogeny(genomes)

    kg = stage_knowledge_graph()
    pg = stage_pangenome_graphs()
    kr = stage_kraken2_extension(genomes)
    n_reference = stage_reference_manifest()

    kg_result_tables = {}
    for member, _, _, _ in KG_RESULT_DICTIONARY:
        src = REPO_ROOT / "kg" / "validation" / "reports" / Path(member).name
        kg_result_tables[member] = src.read_text().splitlines()[0].split("\t")
    archived = {m[0] for m in kg["members"]}
    if not set(kg_result_tables) <= archived:
        raise ValueError("a competency-query result table is not in the knowledge-graph archive")
    unlisted = {m for m in archived if m.endswith(".tsv")} - set(kg_result_tables)
    if unlisted:
        raise ValueError(f"knowledge-graph tables without dictionary rows: {sorted(unlisted)}")
    n_dict = write_data_dictionary({
        "genomes.tsv": GENOME_COLS,
        "genomes_failed_qc.tsv": FAILED_QC_COLS,
        "sites_environments.tsv": ENV_COLS,
        "cultures.tsv": CULTURE_COLS,
        "species_clusters.tsv": CLUSTER_COLS,
        "sequencing_runs.tsv": RUN_COLS,
        "metagenome_libraries.tsv": LIBRARY_COLS,
        "contig_topology.tsv": CONTIG_COLS,
        "pangenome_graphs.tsv":
            list(read_tsv(DEPOSIT_DIR / "pangenome_graphs.tsv", strip_cr=False)[0].keys()),
        "kraken2_genome_taxids.tsv":
            list(read_tsv(DEPOSIT_DIR / "kraken2_genome_taxids.tsv", strip_cr=False)[0].keys()),
        "kraken2_new_taxa.tsv":
            list(read_tsv(DEPOSIT_DIR / "kraken2_new_taxa.tsv", strip_cr=False)[0].keys()),
        REFERENCE_MANIFEST: REFERENCE_COLS,
        **kg_result_tables,
    })
    write_license()

    counts = {
        "genomes": len(genomes),
        "failed_qc": len(failed_qc),
        "failed_criteria": failed_criteria,
        "env_samples": len(env),
        "cultures": len(cultures),
        "clusters": len(clusters),
        "runs": len(runs),
        "run_gca": sum(r["ena_assembly_accession"].startswith("GCA_") for r in runs),
        "run_erz": sum(r["ena_assembly_accession"].startswith("ERZ") for r in runs),
        "libraries": len(libraries),
        "contigs": len(contigs),
        "phylo": phylo,
        "reference_genomes": n_reference,
        "n_dict": n_dict,
        "kraken_rows": read_tsv(DEPOSIT_DIR / "kraken2_genome_taxids.tsv"),
        "test_libraries": sum(r["classification_test_set"] == "1" for r in libraries),
        "tracks": Counter(g["cultivation_track"] for g in genomes),
        "tiers": Counter(g["quality_tier"] for g in genomes),
        "culture_tracks": Counter(r["cultivation_track"] for r in cultures),
        "n_trna_pass": sum(1 for g in genomes if g["n_trna_aa"] and int(g["n_trna_aa"]) >= 18),
        "kg": kg, "pg": pg, "kr": kr, "dna": dna,
    }
    build_readme(counts)
    n_manifest, n_members = write_manifest({KG_ARCHIVE: kg["members"], **pg["archives"]})
    record = sorted(p.name for p in DEPOSIT_DIR.iterdir())
    if record != sorted(OWNED_FILES) or len(record) != EXPECTED_FILES:
        raise ValueError(f"record files {record} != expected {sorted(OWNED_FILES)} ({EXPECTED_FILES})")
    if n_manifest != EXPECTED_FILES - 1:
        raise ValueError(f"MANIFEST.tsv lists {n_manifest} files, expected {EXPECTED_FILES - 1}")

    # Sanity checks (warn rather than fail; the raw data may grow over time)
    for name, got, expected in (("genomes", counts["genomes"], EXPECTED_GENOMES),
                                ("env_samples", counts["env_samples"], EXPECTED_ENV_SAMPLES),
                                ("cultures", counts["cultures"], EXPECTED_CULTURES),
                                ("clusters", counts["clusters"], EXPECTED_CLUSTERS),
                                ("pangenome graphs", pg["n_graphs"], EXPECTED_GRAPHS)):
        marker = "OK" if got == expected else "WARN"
        print(f"[{marker}] {name}: {got} (expected {expected})")
    print(f"[OK] {KG_ARCHIVE}: {len(kg['members'])} members; {fmt(kg['triples'])} triples, "
          f"{fmt(kg['individuals'])} individuals, {kg['classes']} classes")
    print(f"[OK] pangenome graphs: {pg['n_files']} files (3 archives); {pg['genomes_covered']} genomes "
          f"in {pg['n_graphs']} graphs; PGGB v{pg['pggb_version']}; bgzipped VCFs {pg['vcf_bytes'] / 1e6:.0f} MB")
    print(f"[OK] Kraken2 extension: {kr['n_representatives']} representatives "
          f"({kr['n_unique_taxids']} taxids), {kr['n_new_nodes']} new nodes")
    print(f"[OK] sequencing runs: {counts['runs']}; tree: {phylo['n_tips']} tips "
          f"({phylo['n_renamed']} renamed); external reference: {fmt(n_reference)} genomes")
    print(f"[OK] DATA_DICTIONARY.tsv: {n_dict} columns; MANIFEST.tsv: {n_manifest} files + {n_members} archive members")
    if len(record) > 100:
        print(f"[WARN] {len(record)} files exceeds Zenodo's 100-file limit per record")
    print(f"\nDeposit written to: {DEPOSIT_DIR} ({len(record)} files)")
    print("Layout: " + ", ".join(record))
    return 0


if __name__ == "__main__":
    sys.exit(main())

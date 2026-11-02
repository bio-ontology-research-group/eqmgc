#!/usr/bin/env python3
"""Build the Zenodo data deposit for the RAK-PR Scientific Data paper.

Assembles the complete, upload-ready Zenodo deposit in one flat directory
(``deposit/`` at the repository root by default, ``--out`` otherwise). A Zenodo
record has no folders and holds at most 100 files, so every file sits at the top
level and grouped artefacts ship as archives:

  genomes.tsv, sites_environments.tsv, cultures.tsv, drep_clusters.tsv,
  metagenome_libraries.tsv, contig_topology.tsv   joined tabular records
  knowledge_graph.tar.gz      knowledge_graph/ (TBox + 5 ABox Turtle modules,
                              IRI registry, schema PDF, shex/, validation/)
  cluster_index.tsv, graph_stats.tsv, variant_stats.tsv, pggb_params.yml,
  graphs.tar, vcf.tar, viz.tar.gz                 per-species pangenome graphs
  kraken2_reference.tar.gz    kraken2_reference/ (representative-to-taxid map,
                              augmented names.dmp and nodes.dmp)
  DATA_DICTIONARY.tsv, LICENSE, README.md, MANIFEST.tsv

Steps performed:
  1. Build the six tabular records by joining the raw repository tables.
  2. Archive the knowledge-graph artefacts into knowledge_graph.tar.gz and
       count their triples, individuals and classes with rdflib.
  3. Package the staged per-cluster pangenome artefacts from
       ``results/pangenome/release/`` into three archives by type, next to
       the summary tables and one shared pggb_params.yml.
  4. Archive the Kraken2 reference extension into kraken2_reference.tar.gz.
  5. Write DATA_DICTIONARY.tsv (every column of every table), LICENSE
       (CC BY 4.0), the deposit README with counts computed from the files
       just written, and MANIFEST.tsv (SHA-256 of every file and of every
       archive member, written last).

Inputs (read-only):
    data/all_qc_results.tsv, catalogue.tsv, data/metadata/*.tsv,
    data/metadata/ena_submission/{assemblies,mags,cultures_ena}.tsv,
    results/drep/data_tables/{Cdb,Wdb}.csv,
    results/pangenome/cluster_index.tsv,
    results/pangenome/release/   (produced by pipeline/04_pangenome/05_stage_for_deposit.py)
    results/validation/kraken2/custom_db/{genome_taxid_map.tsv,taxonomy/names.dmp,taxonomy/nodes.dmp}
                                 (produced by validation/kraken2/02_build_eq_db.sh)
    kg/output/rakpr_*.ttl, kg/shex/*.shex, kg/IRI_REGISTRY.md, kg/RAKPR_KG_schema.pdf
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
import hashlib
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

# Expected sizes (sanity-check thresholds, not hard requirements)
EXPECTED_GENOMES = 722
EXPECTED_ENV_SAMPLES = 36
EXPECTED_CULTURES = 326
EXPECTED_CLUSTERS = 171
EXPECTED_GRAPHS = 61

# Every file of the record; the output directory holds these and nothing else
KG_ARCHIVE = "knowledge_graph.tar.gz"
KRAKEN_ARCHIVE = "kraken2_reference.tar.gz"
PANGENOME_FILES = ("cluster_index.tsv", "graph_stats.tsv", "variant_stats.tsv", "pggb_params.yml",
                   "graphs.tar", "vcf.tar", "viz.tar.gz")
OWNED_FILES = ("genomes.tsv", "sites_environments.tsv", "cultures.tsv",
               "drep_clusters.tsv", "metagenome_libraries.tsv", "contig_topology.tsv",
               KG_ARCHIVE, *PANGENOME_FILES, KRAKEN_ARCHIVE,
               "DATA_DICTIONARY.tsv", "LICENSE", "MANIFEST.tsv", "README.md")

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
    sheets were never updated, so they still say "soil metagenome" for those
    five and would ship a deposit that contradicts ENA.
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


CLUSTER_COLS = ["cluster_id", "drep_secondary_cluster",
                "representative_genome_id", "n_members", "member_genome_ids"]


def build_drep_clusters_tsv() -> list[dict]:
    """One row per dRep species cluster (171), with representative + member count."""
    g2c, c2r, sc_for_c = load_drep_membership()

    members: dict[str, list[str]] = defaultdict(list)
    for gid, sec in g2c.items():
        members[sec].append(gid)

    out = []
    for secondary_cluster, sc_id in sc_for_c.items():
        rep = c2r.get(secondary_cluster, "")
        mems = sorted(members.get(secondary_cluster, []))
        out.append({
            "cluster_id": sc_id,
            "drep_secondary_cluster": secondary_cluster,
            "representative_genome_id": rep,
            "n_members": len(mems),
            "member_genome_ids": ",".join(mems),
        })
    out.sort(key=lambda r: r["cluster_id"])
    write_tsv(DEPOSIT_DIR / "drep_clusters.tsv", out, CLUSTER_COLS)
    return out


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
    "n-haplotypes": "# per cluster: n_members in cluster_index.tsv",
    "deconstruct": "# per cluster: <representative_genome_id>:50 (cluster_index.tsv)",
}


def _params_invariant_lines(path: Path) -> list[str]:
    return [l for l in path.read_text().splitlines()
            if not any(l.strip().startswith(k + ":") for k in PARAMS_PATH_KEYS + tuple(PARAMS_PER_CLUSTER))]


def write_pggb_params(params_dir: Path, dst: Path, n_graphs: int, version: str) -> None:
    """One params.yml for the whole release.

    The 61 per-cluster files written by PGGB differ only in the three site paths
    and in the two per-cluster values (haplotype count, VCF reference path),
    both of which cluster_index.tsv carries. Assert that, then ship one file."""
    files = sorted(params_dir.glob("SC_*.params.yml"))
    reference = _params_invariant_lines(files[0])
    for p in files[1:]:
        if _params_invariant_lines(p) != reference:
            raise ValueError(f"{p.name} differs from {files[0].name} beyond paths and per-cluster values")
    out = [f"# PGGB v{version} invocation shared by all {n_graphs} pangenome graphs in this deposit,",
           f"# as recorded by PGGB in each run's params.yml. Site-specific input, output and",
           f"# temporary paths removed; the two per-cluster values are in cluster_index.tsv."]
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
    (PNG members); the three summary tables stay loose and one pggb_params.yml
    replaces the 61 identical per-cluster files. graph_stats.tsv gfa_path must
    name the graphs.tar member exactly. Returns counts and the archive member
    lists for the manifest."""
    src_root = REPO_ROOT / "results" / "pangenome" / "release"
    if not src_root.exists():
        raise FileNotFoundError(
            f"pangenome release not staged at {src_root}; "
            "run pipeline/04_pangenome/05_stage_for_deposit.py first"
        )
    dst_root = DEPOSIT_DIR

    for name in ("cluster_index.tsv", "graph_stats.tsv"):
        shutil.copy2(src_root / name, dst_root / name)
    variant_stats = REPO_ROOT / "results" / "validation" / "pangenome" / "variant_content_cluster_stats.tsv"
    if not variant_stats.exists():
        raise FileNotFoundError(f"missing {variant_stats}; run validation/pangenome/01_variant_stats.py")
    shutil.copy2(variant_stats, dst_root / "variant_stats.tsv")
    index = read_tsv(dst_root / "cluster_index.tsv", strip_cr=False)
    stats = read_tsv(dst_root / "graph_stats.tsv", strip_cr=False)
    clusters = [r["cluster_id"] for r in index]

    def _require(paths: list[Path]) -> list[Path]:
        missing = [p for p in paths if not p.exists()]
        if missing:
            raise FileNotFoundError(f"missing release files: {missing[:3]} ...")
        return paths

    archives: dict[str, list[tuple[str, int, str]]] = {}
    gfas = _require([src_root / "graphs" / f"{c}.gfa.gz" for c in clusters])
    archives["graphs.tar"] = write_archive(dst_root / "graphs.tar", flat(gfas), "w")
    gfa_members = {m[0] for m in archives["graphs.tar"]}
    bad = [r["cluster_id"] for r in stats if r["status"] == "OK" and r["gfa_path"] not in gfa_members]
    if bad:
        raise ValueError(f"graph_stats.tsv gfa_path is not a graphs.tar member for {bad[:5]}; "
                         "rerun pipeline/04_pangenome/05_stage_for_deposit.py")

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
        "n_index": len(index),
        "n_stats_ok": sum(1 for r in stats if r["status"] == "OK"),
        "genomes_covered": sum(sizes),
        "min_members": sizes[0],
        "max_members": sizes[-1],
        "pggb_version": version,
        "archives": archives,
        "vcf_bytes": sum(m[1] for m in archives["vcf.tar"]),
    }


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


def stage_kraken2_reference() -> dict:
    """Archive the representative-to-taxid map and the augmented taxonomy dump
    into kraken2_reference.tar.gz (members under kraken2_reference/). Returns
    counts and the archive member list for the manifest."""
    entries = []
    for rel in ("genome_taxid_map.tsv", "taxonomy/names.dmp", "taxonomy/nodes.dmp"):
        src = CUSTOM_DB / rel
        if not src.exists():
            raise FileNotFoundError(f"missing Kraken2 reference file: {src}")
        entries.append((src, f"kraken2_reference/{Path(rel).name}"))
    members = write_archive(DEPOSIT_DIR / KRAKEN_ARCHIVE, entries, "w:gz")
    rows = read_tsv(CUSTOM_DB / "genome_taxid_map.tsv", strip_cr=False)
    types = Counter(r["match_type"] for r in rows)
    n_new_nodes = (types.get("novel_species_under_genus", 0)
                   + 2 * types.get("novel_genus_under_family", 0))
    return {
        "members": members,
        "n_representatives": len(rows),
        "n_species_exact": types.get("species_exact", 0),
        "n_novel_species": types.get("novel_species_under_genus", 0),
        "n_novel_genus": types.get("novel_genus_under_family", 0),
        "n_new_nodes": n_new_nodes,
    }


# ----------------------------------------------------------------------------
# Data dictionary, license, README, manifest
# ----------------------------------------------------------------------------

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
    ("genomes.tsv", "drep_species_cluster", "string", "dRep v3.6.2 95% ANI species cluster (SC_001 to SC_171; join key into drep_clusters.tsv cluster_id)"),
    ("genomes.tsv", "is_representative", "true/false", "Genome is the dRep representative of its species cluster"),
    ("genomes.tsv", "same_culture_redundant_with", "string", "Empty for most genomes; for a genome whose culture contributed another genome to the same species cluster (pilot enrichment cultures assembled from two or three sequencing runs), the genome_id of the retained genome of that group (cluster representative, else main-stage assembly, else higher CheckM2 completeness, then lower contamination); all such genomes are kept in the catalogue"),
    ("genomes.tsv", "ena_biosample_accession", "string", "ENA BioSample of the sequenced culture (ERS)"),
    ("genomes.tsv", "ena_run_accession", "string", "ENA sequencing run (ERR)"),
    ("genomes.tsv", "ena_assembly_accession", "string", "ENA accession of the deposited sequence: GCA genome accession for single-organism assemblies, ERZ analysis accession for bins"),
    ("sites_environments.tsv", "sample_id", "string", "Environmental sample identifier <site>-<code>"),
    ("sites_environments.tsv", "site", "string", "Sampling site number (41, 54, 55, 56, 59, 60)"),
    ("sites_environments.tsv", "material", "string", "Sampled material (soil, pond water, biofilm, algae, mud, composite)"),
    ("sites_environments.tsv", "collection_date", "date", "Collection date (ISO 8601)"),
    ("sites_environments.tsv", "geo_loc_name", "string", "MIxS geographic location name"),
    ("sites_environments.tsv", "lat_lon", "string", "MIxS latitude and longitude, decimal degrees"),
    ("sites_environments.tsv", "env_broad_scale", "string", "MIxS broad-scale environmental context, ENVO term"),
    ("sites_environments.tsv", "env_local_scale", "string", "MIxS local environmental context, ENVO term"),
    ("sites_environments.tsv", "env_medium", "string", "MIxS environmental medium, ENVO term (empty where not assigned)"),
    ("sites_environments.tsv", "ena_accession", "string", "ENA BioSample of the environmental sample (ERS)"),
    ("cultures.tsv", "sample_name", "string", "Culture alias (join key for genomes.tsv source_culture)"),
    ("cultures.tsv", "cultivation_track", "string", "pure-culture isolation | selective enrichment | thermophilic isolation"),
    ("cultures.tsv", "organism", "string", "Scientific name registered at ENA for the culture BioSample"),
    ("cultures.tsv", "strain", "string", "Strain designation registered at ENA (empty where the sample was registered without one)"),
    ("cultures.tsv", "collection_date", "date", "Collection date of the source environmental sample (ISO 8601)"),
    ("cultures.tsv", "geo_loc_name", "string", "MIxS geographic location name of the source sample"),
    ("cultures.tsv", "lat_lon", "string", "MIxS latitude and longitude of the source sample"),
    ("cultures.tsv", "isolation_source", "string", "Free-text isolation source as registered at ENA"),
    ("cultures.tsv", "env_sample_name", "string", "Source environmental sample (join key into sites_environments.tsv sample_id)"),
    ("cultures.tsv", "enrichment_name", "string", "Enrichment culture identifier <site>-<code> (selective-enrichment rows only; empty otherwise)"),
    ("cultures.tsv", "env_broad_scale", "string", "MIxS broad-scale environmental context of the source sample, ENVO term"),
    ("cultures.tsv", "env_local_scale", "string", "MIxS local environmental context of the source sample, ENVO term"),
    ("cultures.tsv", "env_medium", "string", "MIxS environmental medium of the source sample, ENVO term"),
    ("cultures.tsv", "culture_medium", "string", "Growth medium as used (name and supplements). Standard media by DSMZ number: R2A 830, NBP 1509, TSB 545, LB 381, marine broth 514; nutrient agar (thermophilic track) with 25 g/L agar; SIM (simulated desert medium) per litre: tryptone 8 g, yeast extract 1.5 g, glucose 0.5 g, soluble starch 0.5 g, sodium pyruvate 0.3 g, casamino acids 0.1 g, NaCl 70 g, Na2SO4 7 g, MgSO4 3 g, K2SO4 1.3 g, CaCl2 1 g, SrSO4 0.01 g, Na2SiO3 0.01 g, H3BO3 0.01 g, NaBr 0.01 g, NH4Cl 5.5 mg, NaNO2 1.5 mg, RbCl 1.5 mg, Li2SO4 1.1 mg, agar 15 g for plates"),
    ("cultures.tsv", "culture_medium_term", "string", "MICRO ontology term for the base medium"),
    ("cultures.tsv", "n_dna_extractions", "integer", "Number of DNA extractions of this culture recorded in the knowledge graph"),
    ("cultures.tsv", "dna_extraction_kit", "string", "DNA extraction kit(s), one per extraction, separated by '; '"),
    ("cultures.tsv", "dna_concentration_ng_ul", "string", "Qubit DNA concentration(s) in ng/uL, one per extraction in the same order, separated by '; '; empty where not measured or recorded as TOO HIGH"),
    ("cultures.tsv", "derived_from", "string", "ENA BioSample of the source environmental sample (ERS)"),
    ("cultures.tsv", "ena_accession", "string", "ENA BioSample of the culture (ERS)"),
    ("cultures.tsv", "note", "string", "Assembly outcome note for polymicrobial cultures (number of bins and bins passing QC)"),
    ("drep_clusters.tsv", "cluster_id", "string", "Species cluster identifier SC_NNN"),
    ("drep_clusters.tsv", "drep_secondary_cluster", "string", "dRep secondary cluster identifier as written by dRep (primary_secondary)"),
    ("drep_clusters.tsv", "representative_genome_id", "string", "dRep representative genome (genomes.tsv genome_id)"),
    ("drep_clusters.tsv", "n_members", "integer", "Number of catalogue genomes in the cluster"),
    ("drep_clusters.tsv", "member_genome_ids", "string", "Member genome identifiers, comma-separated, sorted"),
    ("metagenome_libraries.tsv", "library_id", "string", "Soil metagenome library identifier (the sample column of the Kraken2 benchmark tables)"),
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
    ("cluster_index.tsv", "cluster_id", "string", "Species cluster with a pangenome graph (three or more members)"),
    ("cluster_index.tsv", "secondary_cluster", "string", "dRep secondary cluster identifier"),
    ("cluster_index.tsv", "n_members", "integer", "Number of genomes in the graph"),
    ("cluster_index.tsv", "representative_genome_id", "string", "dRep representative; the reference path for the VCF files"),
    ("cluster_index.tsv", "member_genome_ids", "string", "Genomes in the graph, comma-separated"),
    ("graph_stats.tsv", "cluster_id", "string", "Species cluster identifier"),
    ("graph_stats.tsv", "n_members", "integer", "Number of genomes in the graph"),
    ("graph_stats.tsv", "gfa_path", "string", "Member name of the gzipped GFA file in graphs.tar"),
    ("graph_stats.tsv", "status", "string", "OK when the PGGB run completed and the graph was released"),
    ("graph_stats.tsv", "n_segments", "integer", "GFA segments (nodes) in the final smoothed graph"),
    ("graph_stats.tsv", "n_links", "integer", "GFA links (edges)"),
    ("graph_stats.tsv", "n_paths", "integer", "GFA paths (one per input contig)"),
    ("graph_stats.tsv", "total_sequence_bp", "integer", "Total segment sequence length (bp)"),
    ("graph_stats.tsv", "max_segment_bp", "integer", "Longest segment (bp)"),
    ("variant_stats.tsv", "cluster_id", "string", "Species cluster identifier"),
    ("variant_stats.tsv", "n_members", "integer", "Number of genomes in the graph"),
    ("variant_stats.tsv", "rep_length_bp", "integer", "Length of the cluster representative genome (bp), the VCF reference"),
    ("variant_stats.tsv", "graph_seq_bp", "integer", "Total segment sequence length of the graph (bp)"),
    ("variant_stats.tsv", "accessory_frac", "float", "Graph sequence content beyond the representative length, as a fraction of graph content"),
    ("variant_stats.tsv", "snps", "integer", "SNPs in the decomposed VCF"),
    ("variant_stats.tsv", "indels", "integer", "Non-SNP variants shorter than 50 bp in the decomposed VCF"),
    ("variant_stats.tsv", "svs", "integer", "Alleles of at least 50 bp in the bubble VCF, nested bubbles included"),
    ("variant_stats.tsv", "sv_bp_total", "integer", "Summed length of those alleles (bp)"),
    ("variant_stats.tsv", "sv_max_bp", "integer", "Longest such allele (bp)"),
    ("variant_stats.tsv", "svs_top", "integer", "Top-level (INFO/LV = 0) alleles of at least 50 bp in the bubble VCF"),
    ("variant_stats.tsv", "svs_top_le1mb", "integer", "Top-level alleles between 50 bp and 1 Mb"),
    ("variant_stats.tsv", "svs_top_gt1mb", "integer", "Top-level alleles longer than 1 Mb"),
    ("kraken2_reference/genome_taxid_map.tsv", "genome", "string", "dRep representative genome (genomes.tsv genome_id)"),
    ("kraken2_reference/genome_taxid_map.tsv", "taxid", "integer", "Taxonomy identifier assigned in the augmented GTDB taxonomy dump"),
    ("kraken2_reference/genome_taxid_map.tsv", "species_name", "string", "GTDB species name, or the placeholder species name minted for a novel species"),
    ("kraken2_reference/genome_taxid_map.tsv", "match_type", "string", "species_exact (existing GTDB species taxid) | novel_species_under_genus (new species node) | novel_genus_under_family (new genus and species nodes)"),
]


def write_data_dictionary(tables: dict[str, list[str]]) -> int:
    """Write DATA_DICTIONARY.tsv and check it covers exactly the columns written."""
    described = defaultdict(list)
    for f, c, _, _ in DICTIONARY:
        described[f].append(c)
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


def build_readme(c: dict) -> None:
    kg, pg, kr, dna = c["kg"], c["pg"], c["kr"], c["dna"]
    tracks = c["tracks"]
    tiers = c["tiers"]
    md = f"""# Rub' al-Khali Pangenome Reference (RAK-PR) — data deposit

This deposit accompanies the Scientific Data paper *{PAPER_TITLE}*.

It packages the project-wide tables, the pangenome graphs, the knowledge-graph
modules and the Kraken2 reference extension that ENA does not host. Raw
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

**Layout**: the record is flat. The knowledge graph and the Kraken2 reference
extension ship as one archive each (`knowledge_graph.tar.gz`,
`kraken2_reference.tar.gz`; `tar -xzf` unpacks each into the folder of the same
name), the per-cluster pangenome files as three archives by type (`graphs.tar`,
`vcf.tar`, `viz.tar.gz`), and every other file is at the top level.

**Integrity**: `MANIFEST.tsv` lists every file with its size in bytes and
SHA-256 digest, then every member of the five archives with the archive it sits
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
medium with its MICRO ontology term, DNA extraction kit and Qubit concentration,
and the ENA BioSample accessions of the culture and of its source sample.
{dna['n_cultures_multi']} cultures were extracted more than once; their kits and
concentrations are listed in extraction order, separated by `; `
(`n_dna_extractions` gives the count). Of the {dna['n_extractions']} extractions,
{dna['n_with_concentration']} carry a concentration; the remaining
{dna['n_empty_concentration']} ({dna['n_cultures_empty']} cultures) were not
measured or read above the Qubit range and are left empty here and in the
knowledge graph.

### `drep_clusters.tsv` — {c['clusters']} rows

One row per dRep 95 % ANI species cluster: `cluster_id` (`SC_NNN`), the raw dRep
secondary-cluster identifier, the representative genome, the member count and
the comma-separated member list.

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
| `knowledge_graph/validation/` | {kg['n_reports']} archived validation outputs: shape maps, ShEx conformance, ELK consistency, OWL profile reports, merge gate, competency-query logs and results | |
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
| `cluster_index.tsv` | One row per graph: cluster, dRep identifier, member count, representative, member list |
| `graph_stats.tsv` | Per-graph segments, links, paths, total sequence and longest segment; `gfa_path` is the graph's member name in `graphs.tar` |
| `variant_stats.tsv` | Per-graph variant content: SNPs and short variants of the decomposed VCF, structural alleles of the bubble VCF, accessory fraction |
| `graphs.tar` | `SC_NNN.gfa.gz`: final smoothed pangenome graph, gzipped GFA 1.0 |
| `vcf.tar` | `SC_NNN.vcf.gz` (bubble-level VCF against the dRep representative) and `SC_NNN.decomposed.vcf.gz` (atomic-variant decomposition), bgzip-compressed |
| `viz.tar.gz` | `SC_NNN.draw.png`: linear layout image rendered by odgi |
| `pggb_params.yml` | PGGB invocation and tool versions shared by all graphs; the per-cluster haplotype count and VCF reference path are the `n_members` and `representative_genome_id` columns of `cluster_index.tsv` |

To extract one graph without unpacking the archive:
`tar -xOf graphs.tar SC_011.gfa.gz | gunzip -c > SC_011.gfa`.

---

## `kraken2_reference.tar.gz` — adding the representatives to a Kraken2 taxonomy

The files needed to place the {kr['n_representatives']} dRep representatives in
a GTDB release 226 Kraken2 taxonomy, as used for the read-classification
benchmark in the paper. `tar -xzf kraken2_reference.tar.gz` unpacks
`kraken2_reference/genome_taxid_map.tsv`, `kraken2_reference/names.dmp` and
`kraken2_reference/nodes.dmp`. The map assigns one taxid per
representative: {kr['n_species_exact']} match an existing GTDB species and keep
its taxid, {kr['n_novel_species']} novel species received a new species node
under their genus, and {kr['n_novel_genus']} novel genera received a new genus
node and a species node under their family ({kr['n_novel_species'] + kr['n_novel_genus']}
new species nodes and {kr['n_novel_genus']} new genus nodes, {kr['n_new_nodes']} in all).
The two `.dmp` files are the GTDB release 226 Kraken2 taxonomy files with
those nodes appended; the representative FASTA files are the ENA assemblies
listed in `genomes.tsv` (`is_representative = true`). The build script
(`validation/kraken2/02_build_eq_db.sh`) and the per-read merge with a GTDB
classification are in the code repository.

---

## How to cite

Cite the paper above and this Zenodo deposit (DOI on the record page). If you
re-use the analysis code, also cite the code repository's Zenodo DOI.

## Provenance

Assembled by `pipeline/06_deposit/build_zenodo_deposit.py` in the code
repository. The six tabular records are joins over the metadata sheets, QC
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
    clusters = build_drep_clusters_tsv()
    libraries = build_metagenome_libraries_tsv()
    contigs = build_contig_topology_tsv({g["genome_id"] for g in genomes})

    kg = stage_knowledge_graph()
    pg = stage_pangenome_graphs()
    kr = stage_kraken2_reference()

    n_dict = write_data_dictionary({
        "genomes.tsv": GENOME_COLS,
        "sites_environments.tsv": ENV_COLS,
        "cultures.tsv": CULTURE_COLS,
        "drep_clusters.tsv": CLUSTER_COLS,
        "metagenome_libraries.tsv": LIBRARY_COLS,
        "contig_topology.tsv": CONTIG_COLS,
        "cluster_index.tsv":
            list(read_tsv(DEPOSIT_DIR / "cluster_index.tsv", strip_cr=False)[0].keys()),
        "graph_stats.tsv":
            list(read_tsv(DEPOSIT_DIR / "graph_stats.tsv", strip_cr=False)[0].keys()),
        "variant_stats.tsv":
            list(read_tsv(DEPOSIT_DIR / "variant_stats.tsv", strip_cr=False)[0].keys()),
        "kraken2_reference/genome_taxid_map.tsv":
            list(read_tsv(CUSTOM_DB / "genome_taxid_map.tsv", strip_cr=False)[0].keys()),
    })
    write_license()

    counts = {
        "genomes": len(genomes),
        "env_samples": len(env),
        "cultures": len(cultures),
        "clusters": len(clusters),
        "libraries": len(libraries),
        "contigs": len(contigs),
        "test_libraries": sum(r["classification_test_set"] == "1" for r in libraries),
        "tracks": Counter(g["cultivation_track"] for g in genomes),
        "tiers": Counter(g["quality_tier"] for g in genomes),
        "culture_tracks": Counter(r["cultivation_track"] for r in cultures),
        "n_trna_pass": sum(1 for g in genomes if g["n_trna_aa"] and int(g["n_trna_aa"]) >= 18),
        "kg": kg, "pg": pg, "kr": kr, "dna": dna,
    }
    build_readme(counts)
    n_manifest, n_members = write_manifest({KG_ARCHIVE: kg["members"], **pg["archives"],
                                            KRAKEN_ARCHIVE: kr["members"]})
    record = sorted(p.name for p in DEPOSIT_DIR.iterdir())
    if record != sorted(OWNED_FILES):
        raise ValueError(f"record files {record} != expected {sorted(OWNED_FILES)}")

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
    print(f"[OK] {KRAKEN_ARCHIVE}: {kr['n_representatives']} representatives, {kr['n_new_nodes']} new nodes")
    print(f"[OK] DATA_DICTIONARY.tsv: {n_dict} columns; MANIFEST.tsv: {n_manifest} files + {n_members} archive members")
    if len(record) > 100:
        print(f"[WARN] {len(record)} files exceeds Zenodo's 100-file limit per record")
    print(f"\nDeposit written to: {DEPOSIT_DIR} ({len(record)} files)")
    print("Layout: " + ", ".join(record))
    return 0


if __name__ == "__main__":
    sys.exit(main())

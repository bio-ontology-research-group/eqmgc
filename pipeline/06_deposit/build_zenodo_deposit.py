#!/usr/bin/env python3
"""Build the Zenodo data deposit for the RAK-PR Scientific Data paper.

Assembles the complete, upload-ready Zenodo deposit under ``deposit/`` at the
repository root. The directory mirrors the layout described in the paper's
§4.3 (project metadata) and §4.4 (pangenome graphs), and is self-contained:
every file Zenodo needs is present at a real path inside ``deposit/``.

Steps performed:
  1. Build the four tabular records by joining the raw repository tables:
       genomes.tsv, sites_environments.tsv, cultures.tsv, drep_clusters.tsv
  2. Copy the knowledge-graph artefacts into ``deposit/knowledge_graph/``
       (TBox + 6 ABox Turtle modules + 7 ShEx shapes + IRI registry + schema PDF)
  3. Hardlink the staged per-cluster pangenome artefacts from
       ``results/pangenome/release/`` into ``deposit/pangenome_graphs/``.
       Hardlinks add zero disk usage on the same filesystem while letting
       Zenodo see real files for upload.
  4. Write the deposit README that describes everything.

Inputs (read-only):
    data/all_qc_results.tsv, data/metadata/*.tsv,
    data/metadata/ena_submission/{assemblies,mags}.tsv,
    results/drep/data_tables/{Cdb,Wdb}.csv,
    results/pangenome/cluster_index.tsv,
    kg/output/rakpr_*.ttl, kg/shex/*.shex, kg/IRI_REGISTRY.md, kg/RAKPR_KG_schema.pdf,
    results/pangenome/release/   (produced by pipeline/04_pangenome/05_stage_for_deposit.py)

Usage (from the repo root, BASE_DIR in config.sh):
    python3 pipeline/06_deposit/build_zenodo_deposit.py

The script is idempotent and re-runnable; the directories it owns inside
``deposit/`` are cleared and rebuilt on each run.
"""

from __future__ import annotations
import csv
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEPOSIT_DIR = REPO_ROOT / "deposit"

# Expected sizes (sanity-check thresholds, not hard requirements)
EXPECTED_GENOMES = 722
EXPECTED_ENV_SAMPLES = 36
EXPECTED_CULTURES = 326
EXPECTED_CLUSTERS = 171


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


# ----------------------------------------------------------------------------
# Building blocks
# ----------------------------------------------------------------------------

def load_qc_catalogue() -> list[dict]:
    """All non-LQ genomes from all_qc_results.tsv (the 722-genome catalogue)."""
    rows = read_tsv(REPO_ROOT / "data" / "all_qc_results.tsv")
    catalogue = [r for r in rows if r.get("quality_tier") != "LQ"]
    return catalogue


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
        }
        culture[gid] = gid  # single-organism assembly: genome_id == culture alias

    mags = read_tsv(REPO_ROOT / "data" / "metadata" / "ena_submission" / "mags.tsv")
    for r in mags:
        gid = r["genome_id"]
        ena[gid] = {
            "ena_run_accession": r.get("RUN_REF", ""),
            "ena_assembly_accession": r.get("ena_assembly_accession", ""),
            "ena_biosample_accession": r.get("SAMPLE", ""),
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

def build_genomes_tsv() -> int:
    """One row per catalogue genome (722). Joins QC metrics, dRep membership,
    ENA accessions, and the parent environmental sample (which carries site,
    coordinates and ENVO terms in sites_environments.tsv)."""
    catalogue = load_qc_catalogue()
    g2c, c2r, sc_for_c = load_drep_membership()
    ena, genome_to_culture = load_ena_and_culture_map()
    culture_env, _ = load_culture_to_env_and_site()
    rep_set = set(c2r.values())

    catalogue_ids = load_catalogue_ids()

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
        out.append({
            "genome_id": gid,
            "cultivation_track": derive_cultivation_track(r.get("batch", "")),
            "source_culture": culture,
            "parent_environmental_sample": env_sample,
            "quality_tier": r.get("quality_tier", ""),
            "checkm2_completeness": r.get("checkm2_completeness", ""),
            "checkm2_contamination": r.get("checkm2_contamination", ""),
            "busco_complete": r.get("busco_complete", ""),
            "busco_duplicated": r.get("busco_duplicated", ""),
            "has_16S": r.get("has_16S", ""),
            "has_23S": r.get("has_23S", ""),
            "has_5S": r.get("has_5S", ""),
            "n_trnas": r.get("n_trnas", ""),
            "gtdb_taxonomy": r.get("gtdb_taxonomy", ""),
            "drep_species_cluster": sc_id,
            "is_representative": "true" if gid in rep_set else "false",
            "ena_biosample_accession": accessions.get("ena_biosample_accession", ""),
            "ena_run_accession": accessions.get("ena_run_accession", ""),
            "ena_assembly_accession": accessions.get("ena_assembly_accession", ""),
        })

    cols = [
        "genome_id", "cultivation_track", "source_culture",
        "parent_environmental_sample",
        "quality_tier",
        "checkm2_completeness", "checkm2_contamination",
        "busco_complete", "busco_duplicated",
        "has_16S", "has_23S", "has_5S", "n_trnas",
        "gtdb_taxonomy", "drep_species_cluster", "is_representative",
        "ena_biosample_accession", "ena_run_accession", "ena_assembly_accession",
    ]
    write_tsv(DEPOSIT_DIR / "genomes.tsv", out, cols)
    print(f"        parent_environmental_sample resolved for {n_env_resolved}/{len(out)} genomes")
    return len(out)


def build_sites_environments_tsv() -> int:
    """Pass-through of env_samples.tsv (36 environmental samples, 5 sites)."""
    rows = read_tsv(REPO_ROOT / "data" / "metadata" / "env_samples.tsv")
    cols = [
        "sample_id", "site", "material", "collection_date", "geo_loc_name",
        "lat_lon", "env_broad_scale", "env_local_scale", "env_medium",
        "ena_accession",
    ]
    write_tsv(DEPOSIT_DIR / "sites_environments.tsv", rows, cols)
    return len(rows)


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


def build_cultures_tsv() -> int:
    """One row per culture (326). Concat of three metadata files plus DNA-extraction join."""
    out = []
    sources = [
        ("metadata_isolates.tsv", "pure-culture isolation"),
        ("metadata_enrichments.tsv", "selective enrichment"),
        ("metadata_thermophilic.tsv", "thermophilic isolation"),
    ]
    for fname, track in sources:
        rows = read_tsv(REPO_ROOT / "data" / "metadata" / fname)
        for r in rows:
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
        print(f"  organism synced from ENA for {n_organism_synced} culture(s)")

    # Join DNA extraction kit + concentration by sample_name
    dna = {r["sample_name"]: r for r in
           read_tsv(REPO_ROOT / "data" / "metadata" / "DNA_extraction.tsv")}
    for r in out:
        rec = dna.get(r.get("sample_name", ""), {})
        r["dna_extraction_kit"] = rec.get("kit", "")
        r["dna_concentration_ng_ul"] = rec.get("dna_concentration_ng_ul", "")

    cols = [
        "sample_name", "cultivation_track", "organism", "strain",
        "collection_date", "geo_loc_name", "lat_lon", "isolation_source",
        "env_sample_name", "enrichment_name",
        "env_broad_scale", "env_local_scale", "env_medium",
        "culture_medium", "culture_medium_term",
        "dna_extraction_kit", "dna_concentration_ng_ul",
        "derived_from", "ena_accession", "note",
    ]
    write_tsv(DEPOSIT_DIR / "cultures.tsv", out, cols)
    return len(out)


def build_drep_clusters_tsv() -> int:
    """One row per dRep species cluster (171), with representative + member count."""
    g2c, c2r, sc_for_c = load_drep_membership()

    # cluster -> [genome_ids]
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

    cols = ["cluster_id", "drep_secondary_cluster",
            "representative_genome_id", "n_members", "member_genome_ids"]
    write_tsv(DEPOSIT_DIR / "drep_clusters.tsv", out, cols)
    return len(out)


def stage_knowledge_graph() -> int:
    """Copy KG TTL files, ShEx shapes, IRI registry and schema PDF into
    deposit/knowledge_graph/. Returns the number of files copied."""
    dst = DEPOSIT_DIR / "knowledge_graph"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)

    ttl_modules = [
        "rakpr_tbox.ttl",
        "rakpr_sites_env_samples.ttl",
        "rakpr_cultures.ttl",
        "rakpr_dna_extraction.ttl",
        "rakpr_assemblies.ttl",
        "rakpr_drep_clusters.ttl",
    ]
    copied = 0
    for fname in ttl_modules:
        src = REPO_ROOT / "kg" / "output" / fname
        if not src.exists():
            raise FileNotFoundError(f"missing KG output: {src}")
        shutil.copy2(src, dst / fname)
        copied += 1

    shutil.copy2(REPO_ROOT / "kg" / "IRI_REGISTRY.md", dst / "IRI_REGISTRY.md")
    copied += 1
    pdf = REPO_ROOT / "kg" / "RAKPR_KG_schema.pdf"
    if pdf.exists():
        shutil.copy2(pdf, dst / "RAKPR_KG_schema.pdf")
        copied += 1

    shex_dst = dst / "shex"
    shex_dst.mkdir()
    for src in sorted((REPO_ROOT / "kg" / "shex").glob("*.shex")):
        shutil.copy2(src, shex_dst / src.name)
        copied += 1
    return copied


def stage_pangenome_graphs() -> int:
    """Hardlink results/pangenome/release/ contents into deposit/pangenome_graphs/.

    Hardlinks reuse the existing on-disk bytes (zero new disk used) but appear
    as real files for any uploader. Falls back to copy if hardlinking fails
    (e.g. cross-filesystem).
    """
    src_root = REPO_ROOT / "results" / "pangenome" / "release"
    if not src_root.exists():
        raise FileNotFoundError(
            f"pangenome release not staged at {src_root}; "
            "run pipeline/04_pangenome/05_stage_for_deposit.py first"
        )
    dst_root = DEPOSIT_DIR / "pangenome_graphs"
    if dst_root.exists():
        shutil.rmtree(dst_root)
    dst_root.mkdir(parents=True)

    n = 0
    for src in src_root.rglob("*"):
        rel = src.relative_to(src_root)
        dst = dst_root / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
        n += 1
    return n


def build_readme(counts: dict[str, int]) -> None:
    md = f"""# Rub' al-Khali Pangenome Reference (RAK-PR) — data deposit

This deposit accompanies the Scientific Data paper *The Rub' al-Khali Pangenome
Reference: a catalogue of cultured bacterial genomes and pangenome graphs from
Earth's largest continuous sand desert*.

The deposit packages the project-wide tables and knowledge-graph artefacts that
ENA does not natively host. Raw sequencing reads, primary assemblies, and
metagenome-assembled bins for the 722 catalogue genomes live at ENA under study
[`PRJEB111735`](https://www.ebi.ac.uk/ena/browser/view/PRJEB111735). The
knowledge graph also runs live at [https://rubalkhali.science/sparql](https://rubalkhali.science/sparql).

**Code that produced this deposit**: GitHub repository
[`bio-ontology-research-group/eqmgc`](https://github.com/bio-ontology-research-group/eqmgc),
versioned via a Zenodo code DOI minted on each release.

**License**: CC-BY 4.0 — re-use freely with citation of the paper above.

---

## Tabular records

### `genomes.tsv` — {counts['genomes']} rows

One row per catalogue genome. The principal cross-reference for downstream analysis.

| Column | Description |
|---|---|
| `genome_id` | Unique genome identifier (e.g. `C-14.1`, `MR59-1`, `D11_ont.3`) |
| `cultivation_track` | `pure-culture isolation`, `selective enrichment`, or `thermophilic isolation` |
| `source_culture` | Parent culture alias; for MAGs, the bin's parent enrichment culture |
| `parent_environmental_sample` | Identifier of the environmental sample (join key into `sites_environments.tsv` for site, coordinates, and ENVO descriptors) |
| `quality_tier` | MIMAG tier: `HQ`, `NC`, or `MQ` |
| `checkm2_completeness` | CheckM2 v1.0.2 completeness estimate (%) |
| `checkm2_contamination` | CheckM2 v1.0.2 contamination estimate (%) |
| `busco_complete` | BUSCO v5.8.3 single-copy completeness (%) |
| `busco_duplicated` | BUSCO v5.8.3 duplicated single-copy markers (%) |
| `has_16S`, `has_23S`, `has_5S` | Boolean: rRNA gene detected by barrnap v0.9 |
| `n_trnas` | Number of distinct tRNAs from tRNAscan-SE v2.0.12 |
| `gtdb_taxonomy` | Full GTDB-Tk v2.6.1 lineage string (GTDB release 226) |
| `drep_species_cluster` | dRep v3.6.2 95% ANI cluster identifier (`SC_001`–`SC_171`) |
| `is_representative` | `true` if this genome is the dRep representative of its cluster |
| `ena_biosample_accession` | Culture's ENA BioSample (`ERS…`) |
| `ena_run_accession` | Sequencing run accession (`ERR…`) |
| `ena_assembly_accession` | Assembled-genome ENA accession (`ERZ…`) |

### `sites_environments.tsv` — {counts['env_samples']} rows

Environmental source samples from the five Rub' al-Khali sampling sites
(41, 50, 52, 59, 60), with ENVO terms and ENA BioSample accessions.
Columns: `sample_id`, `site`, `material`, `collection_date`, `geo_loc_name`,
`lat_lon`, `env_broad_scale`, `env_local_scale`, `env_medium`, `ena_accession`.

### `cultures.tsv` — {counts['cultures']} rows

One row per culture across the three cultivation tracks (131 isolates, 123
enrichments, 72 thermophilic). Combines the three per-track metadata tables
with the DNA-extraction record. Includes culture medium (MICRO ontology term),
DNA extraction kit, DNA concentration, ENA BioSample accession, and the
`derived_from` link to the source environmental sample.

### `drep_clusters.tsv` — {counts['clusters']} rows

One row per dRep species cluster. Columns: `cluster_id` (`SC_NNN`),
`drep_secondary_cluster` (raw dRep ID), `representative_genome_id`,
`n_members`, `member_genome_ids` (comma-separated).

---

## `knowledge_graph/` — RAK-PR knowledge graph

Six Turtle (`.ttl`) modules plus shape definitions and schema documentation,
together encoding 11,870 individuals across 82,315 RDF triples. Same namespace
(`https://rubalkhali.science/kb/`, prefix `rak:`) as the Rub' al-Khali KG
already deposited at [rubalkhali.science](https://rubalkhali.science/) — the
RAK-PR modules merge into that graph.

| File | Contents |
|---|---|
| `rakpr_tbox.ttl` | TBox extension (29 RAK-PR classes, sub-properties) |
| `rakpr_sites_env_samples.ttl` | 5 sampling sites + 36 environmental samples |
| `rakpr_cultures.ttl` | 326 culture-sample individuals |
| `rakpr_dna_extraction.ttl` | 342 DNA extracts + Qubit concentration measurements |
| `rakpr_assemblies.ttl` | 349 sequencing runs + 722 genome assemblies + QC + taxonomy |
| `rakpr_drep_clusters.ttl` | 171 species clusters with 722 member links |
| `shex/*.shex` | Seven ShEx shape definitions for structural validation |
| `IRI_REGISTRY.md` | Per-entity IRI allocation table |
| `RAKPR_KG_schema.pdf` | Full schema reference document |

---

## `pangenome_graphs/` — per-species pangenome graphs

61 species-level pangenome graphs built with PGGB v0.7.4, one per dRep cluster
with at least three members. Each cluster includes a GFA 1.0 graph, a bubble
VCF, an atomic-variant-decomposed VCF, a YAML of the exact PGGB invocation,
and an odgi linear-layout PNG.

| Path | Description |
|---|---|
| `cluster_index.tsv` | Per-cluster member list and qualification flag |
| `graph_stats.tsv` | Per-cluster nodes, edges, paths, total sequence content |
| `graphs/SC_NNN.gfa.gz` | Final pangenome graph, gzipped GFA 1.0 |
| `vcf/SC_NNN.vcf` | Bubble-level VCF against the cluster's dRep representative |
| `vcf/SC_NNN.decomposed.vcf` | Atomic-variant decomposition |
| `params/SC_NNN.params.yml` | Exact PGGB invocation parameters |
| `viz/SC_NNN.draw.png` | Linear layout image rendered by odgi |

---

## How to cite

If you use any part of this deposit, please cite the paper (DOI pending) and
this Zenodo deposit (DOI minted on publication). If you re-use the analysis
code, please also cite the GitHub repository's Zenodo code DOI (minted per
release).

## Provenance

This deposit was assembled by the script
`pipeline/06_deposit/build_zenodo_deposit.py` in the code repository linked
above. The four tabular records are joins over the raw metadata, QC outputs,
ENA submission manifests, and dRep cluster tables tracked in that repository.
"""
    (DEPOSIT_DIR / "README.md").write_text(md)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> int:
    if DEPOSIT_DIR.exists():
        # Clean only the files / subdirs we own; never touch unrelated content.
        for fname in ("genomes.tsv", "sites_environments.tsv",
                      "cultures.tsv", "drep_clusters.tsv",
                      "README.md", "UPLOAD_MANIFEST.txt"):
            f = DEPOSIT_DIR / fname
            if f.exists():
                f.unlink()
    DEPOSIT_DIR.mkdir(parents=True, exist_ok=True)

    counts = {
        "genomes":     build_genomes_tsv(),
        "env_samples": build_sites_environments_tsv(),
        "cultures":    build_cultures_tsv(),
        "clusters":    build_drep_clusters_tsv(),
    }

    kg_files = stage_knowledge_graph()
    pg_files = stage_pangenome_graphs()
    build_readme(counts)

    # Sanity checks (warn rather than fail; the raw data may grow over time)
    ok = True
    for name, expected in (("genomes", EXPECTED_GENOMES),
                           ("env_samples", EXPECTED_ENV_SAMPLES),
                           ("cultures", EXPECTED_CULTURES),
                           ("clusters", EXPECTED_CLUSTERS)):
        got = counts[name]
        marker = "OK" if got == expected else "WARN"
        if got != expected:
            ok = False
        print(f"[{marker}] {name}: {got} (expected {expected})")
    print(f"[OK] knowledge_graph: {kg_files} files staged")
    print(f"[OK] pangenome_graphs: {pg_files} files hardlinked from results/pangenome/release/")

    print(f"\nDeposit written to: {DEPOSIT_DIR}")
    print(f"Layout: " + ", ".join(sorted(p.name for p in DEPOSIT_DIR.iterdir())))
    return 0


if __name__ == "__main__":
    sys.exit(main())

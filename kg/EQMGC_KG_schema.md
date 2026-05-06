---
title: "EQMGC Knowledge Graph"
subtitle: "Schema Reference"
author: "Desert Metagenomics Lab · KAUST"
date: "2026"
geometry:
  - top=2.5cm
  - bottom=2.5cm
  - left=3cm
  - right=3cm
fontsize: 11pt
documentclass: article
monofont: "DejaVu Sans Mono"
toc: true
toc-depth: 2
numbersections: true
colorlinks: true
linkcolor: "teal"
urlcolor: "teal"
toccolor: "black"
header-includes:
  - \usepackage{microtype}
  - \usepackage{parskip}
  - \setlength{\parskip}{5pt}
  - \usepackage{fancyhdr}
  - \pagestyle{fancy}
  - \fancyhf{}
  - \fancyhead[L]{\small\textit{EQMGC Knowledge Graph — Schema Reference}}
  - \fancyhead[R]{\small\thepage}
  - \fancyfoot[C]{\small Desert Metagenomics Lab · KAUST · 2026}
  - \renewcommand{\headrulewidth}{0.4pt}
  - \renewcommand{\footrulewidth}{0.4pt}
  - \usepackage{mdframed}
  - \newmdenv[linecolor=teal,linewidth=1.5pt,backgroundcolor=teal!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{keybox}
  - \newmdenv[linecolor=gray!60,linewidth=1pt,backgroundcolor=gray!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{notebox}
---

\newpage

# Project Overview

The **Empty Quarter Microbial Genome Catalogue (EQMGC)** is a curated collection of
high-quality bacterial and archaeal genomes assembled from environmental metagenomes
and cultured isolates from the Rub' al Khali desert, Saudi Arabia.

| Dataset | Count |
|---------|-------|
| Sampling sites | 5 (Sites 41, 50, 52, 59, 60) |
| Environmental metagenome samples | 36 |
| Isolate cultures (isolates + thermophilic) | 203 |
| Enrichment cultures | 123 |
| Sequencing runs (long-read) | 349 |
| Genome assemblies (passing QC) | 722 |
| — Isolate/thermophilic genomes | ~373 |
| — MAGs (from enrichments) | ~350 |
| dRep species clusters (95% ANI) | 171 |

The KG is generated with Python + rdflib, uses the `rak:` namespace shared with the
companion RAK data paper, and enables cross-querying at `https://rubalkhali.science/`.
All 5 sites are modeled in both KGs; `owl:sameAs` links companion paper IRIs
(see Module 1).

\newpage

# Design

## Process chains

Every experimental and computational step is a process individual with
`hasInput`/`hasOutput` (SIO). `isDerivedFrom` is retained as a provenance shortcut:

```
EnvSample ←─ CultivationProcess ─→ CultureSample
CultureSample ←─ SequencingRun ─→ ReadsDataset

Isolate / thermophilic (ASSEMBLY_TYPE = clone or isolate):
  ReadsDataset ←─ AssemblyProcess ─→ GenomeAssembly (RAK_0000203)
  GenomeAssembly ←─ QCProcess ─→ QCValues
  GenomeAssembly ←─ TaxonomyProcess ─→ TaxAnnotation (if GTDB taxonomy present)

Enrichment / bad-quality isolate (ASSEMBLY_TYPE = primary metagenome):
  ReadsDataset ←─ AssemblyProcess ─→ MetagenomeAssembly (RAK_0000217)
  MetagenomeAssembly ←─ BinningProcess ─→ MAG (RAK_0000204)
  MAG ←─ QCProcess ─→ QCValues
  MAG ←─ TaxonomyProcess ─→ TaxAnnotation (if GTDB taxonomy present)
```

Taxonomy is assigned only to quality-passing genomes (catalogue.tsv entries).
Culture samples are **not** annotated with taxonomy — it is inferred from the genomes.

`RAK_0000217` and `RAK_0000204` are both subclasses of `RAK_0000203`. The distinction
is captured by the process chain: only `RAK_0000203` direct instances and `RAK_0000204`
MAGs are QC targets; metagenome assemblies (`RAK_0000217`) are intermediate nodes.

## Namespaces

| Prefix | URI |
|--------|-----|
| `rak:` | `https://rubalkhali.science/kb/` |
| `sio:` | `http://semanticscience.org/resource/` |
| `obo:` | `http://purl.obolibrary.org/obo/` |
| `envo:` | `http://purl.obolibrary.org/obo/ENVO_` |
| `micro:` | `http://purl.obolibrary.org/obo/MICRO_` |
| `uo:` | `http://purl.obolibrary.org/obo/UO_` |
| `geo:` | `http://www.opengis.net/ont/geosparql#` |
| `sf:` | `http://www.opengis.net/ont/sf#` |
| `dc:` | `http://purl.org/dc/elements/1.1/` |

\newpage

# TBox

## Classes

*Auto-generated from `schema.yml`. Edit `schema.yml`, then run `python sync_schema_doc.py`.*

<!-- AUTO-GEN:classes -->
| IRI | Label | Parent | Notes |
|-----|-------|--------|-------|
| `RAK_0000200` | culture sample | `sio:SIO_001050` | Base class for all lab cultures |
| `RAK_0000201` | isolation culture | `RAK_0000200` | Includes thermophilic isolates (thermophilic track = isolation, not enrichment) |
| `RAK_0000202` | enrichment culture | `RAK_0000200` |  |
| `RAK_0000203` | genome assembly | `sio:SIO_000089` | Direct QC target for isolate/thermophilic assemblies; parent class for 204 and 217 |
| `RAK_0000204` | metagenome-assembled genome | `RAK_0000203` | Output of binning; QC target |
| `RAK_0000217` | metagenome assembly | `RAK_0000203` | Primary community draft assembly (ASSEMBLY_TYPE=primary metagenome); NOT a QC target; input to binning process |
| `RAK_0000219` | Nanobind HT CBB Kit | `RAK_0000050` | Circulomics/PacBio HMW kit; used for EQMGC long-read cultures |
| `RAK_0000220` | Monarch HMW DNA Extraction Kit for Tissue | `RAK_0000050` | NEB HMW kit; used for EQMGC long-read cultures |
| `RAK_0000224` | Promega Wizard HMW DNA Extraction Kit | `RAK_0000050` | Promega HMW kit; used for select EQMGC isolates |
| `RAK_0000223` | Qubit fluorometer | `sio:SIO_001236` | Thermo Fisher Qubit; used for EQMGC DNA concentration measurements (dsDNA-specific; more accurate than Nanodrop for sequencing) |
| `RAK_0000205` | genome assembly process | `RAK_0000070` |  |
| `RAK_0000206` | genome quality assessment process | `RAK_0000070` |  |
| `RAK_0000212` | ONT sequencing run | `RAK_0000066` |  |
| `RAK_0000213` | PacBio sequencing run | `RAK_0000066` |  |
| `RAK_0000214` | cultivation process | `sio:SIO_000006` |  |
| `RAK_0000218` | binning process | `RAK_0000070` | Takes metagenome assembly as input; outputs one or more MAGs; isSpecifiedBy MetaBat2 |
| `RAK_0000221` | taxonomy assignment process | `RAK_0000070` | Assigns GTDB-Tk taxonomy to a quality-passing genome or MAG; hasTarget genome; isSpecifiedBy GTDB-Tk; hasOutput taxonomy annotation (RAK_0000222) |
| `RAK_0000222` | taxonomy annotation | `sio:SIO_000475` | Output of RAK_0000221; rdfs:label carries the full GTDB taxonomy string |
| `RAK_0000215` | reads dataset | `sio:SIO_000089` |  |
| `RAK_0000225` | genome completeness measurement value | `sio:SIO_000070` |  |
| `RAK_0000207` | CheckM2 completeness measurement value | `RAK_0000225` |  |
| `RAK_0000208` | genome contamination measurement value | `sio:SIO_000070` |  |
| `RAK_0000209` | BUSCO completeness measurement value | `RAK_0000225` |  |
| `RAK_0000216` | coverage measurement value | `sio:SIO_000070` |  |
| `RAK_0000210` | dRep species cluster | `sio:SIO_001096` |  |
<!-- END-AUTO-GEN:classes -->

`RAK_0000066` (Sequencing Process), `RAK_0000070` (bioinformatic workflow), and
`RAK_0000002` (sampling site) are defined in the companion paper TBox and reused here. `RAK_0000217` (metagenome assembly) and
`RAK_0000204` (MAG) are both subclasses of `RAK_0000203`; only `RAK_0000203` direct
instances and `RAK_0000204` are QC targets — `RAK_0000217` is an intermediate node.

## Properties

*Auto-generated from `schema.yml`.*

### Datatype properties

<!-- AUTO-GEN:datatype-props -->
| IRI | Label | Domain | Range | Notes |
|-----|-------|--------|-------|-------|
| `RAK_2000100` | hasCompleteness | `RAK_0000207` | `xsd:double` |  |
| `RAK_2000101` | hasContamination | `RAK_0000208` | `xsd:double` |  |
| `RAK_2000102` | hasBUSCOCompleteness | `RAK_0000209` | `xsd:double` |  |
| `RAK_2000103` | hasQualityTier | `RAK_0000203` | `xsd:string` | values: HQ, MQ, NC |
| `RAK_2000106` | hasCoverage | `RAK_0000216` | `xsd:double` |  |
<!-- END-AUTO-GEN:datatype-props -->

### Object properties

<!-- AUTO-GEN:object-props -->
| IRI | Label | Domain | Range | Notes |
|-----|-------|--------|-------|-------|
| `RAK_2000104` | hasCultureMedium | `RAK_0000200` | `owl:Thing` | Links culture sample to MICRO ontology culture medium individual |
| `RAK_2000105` | isRepresentativeOf | `RAK_0000203` | `RAK_0000210` | Links a dRep representative genome to its species cluster |
| `RAK_2000107` | hasEnvBroadScale | `sio:SIO_001050` | `owl:Thing` | Sample-level broad-scale environment (e.g. desert biome ENVO:01000179); parsed from env_broad_scale column |
| `RAK_2000108` | hasEnvLocalScale | `sio:SIO_001050` | `owl:Thing` | Sample-level local environment feature (e.g. campground ENVO:01000935); parsed from env_local_scale column |
| `RAK_2000109` | hasEnvMedium | `sio:SIO_001050` | `owl:Thing` | Environmental medium of sample (e.g. soil ENVO:00001998, pond water ENVO:00002228); parsed from env_medium column |
<!-- END-AUTO-GEN:object-props -->

### SIO properties used

| SIO ID | Label | Used for |
|--------|-------|---------|
| `SIO_000230` | hasInput | Process → input material |
| `SIO_000229` | hasOutput | Process → output material or value |
| `SIO_000232` | isOutputOf | Material/value → process |
| `SIO_000291` | hasTarget | QC process → genome |
| `SIO_000339` | isSpecifiedBy | Process → software specification |
| `SIO_000244` | isDerivedFrom | Provenance shortcut |
| `SIO_000059` | hasMember | Cluster → genome |
| `SIO_000221` | hasUnit | Value → UO unit |
| `SIO_000008` | hasAttribute | Site → GeoSPARQL Point |

## Software specification individuals

One individual per tool version, linked from process nodes via `sio:SIO_000339` (isSpecifiedBy).
*Auto-generated from `schema.yml`.*

<!-- AUTO-GEN:software -->
| Individual IRI | Label | Used by (process class) |
|----------------|-------|------------------------|
| `RAK_S000001` | Flye 2.9.5 | `RAK_0000205` |
| `RAK_S000002` | hifiasm 0.25.0 | `RAK_0000205` |
| `RAK_S000003` | MetaBat2 2.15.0 | `RAK_0000218` |
| `RAK_S000004` | CheckM2 1.0.2 | `RAK_0000206` |
| `RAK_S000005` | BUSCO 5.8.3 | `RAK_0000206` |
| `RAK_S000006` | GTDB-Tk 2.6.1 (GTDB r226) | `RAK_0000221` |
| `RAK_S000007` | dRep 3.6.2 | — |
<!-- END-AUTO-GEN:software -->

\newpage

# Module Architecture

| Module | Generator | Output | Contents |
|--------|-----------|--------|----------|
| TBox | `01_generate_tbox.py` | `eqmgc_tbox.ttl` | Classes, properties, software individuals |
| Sites + Env Samples | `02_generate_sites_env_samples.py` | `eqmgc_sites_env_samples.ttl` | 5 sites, 36 env samples |
| Culture Samples | `03_generate_culture_samples.py` | `eqmgc_cultures.ttl` | 326 cultures |
| DNA Extraction | `06_generate_dna_extraction.py` | `eqmgc_dna_extraction.ttl` | 342 extracts + Qubit concentration values |
| Assemblies + Runs | `04_generate_assemblies.py` | `eqmgc_assemblies.ttl` | 722 genomes + 349 runs |
| dRep Clusters | `05_generate_drep_clusters.py` | `eqmgc_drep_clusters.ttl` | 171 clusters |

Data flow:

```
eqmgc_tbox.ttl
  └─ eqmgc_sites_env_samples.ttl  ← env_samples.tsv
       └─ eqmgc_cultures.ttl       ← metadata_isolates/enrichments/thermophilic.tsv
                                      cultures_ena.tsv (NCBI taxids)
            └─ eqmgc_assemblies.ttl ← catalogue.tsv
                                       assemblies.tsv + mags.tsv (PROGRAM, COVERAGE, RUN_REF)
                                       reads_runs.tsv + binned_biosamples.tsv
                 └─ eqmgc_drep_clusters.ttl ← Cdb.csv, Wdb.csv
```

\newpage

# Module 1 — Sites and Environmental Samples

**Generator:** `02_generate_sites_env_samples.py` |
**Input:** `data/metadata/env_samples.tsv`

## Sites

EQMGC and the companion RAK KG share the same namespace (`https://rubalkhali.science/kb/`),
so companion site IRIs are used directly — no `owl:sameAs` needed.

| Site | IRI | Description | Collection |
|------|-----|-------------|------------|
| 41 | `rak:RAK_1000041` | Saline pan | March 2023 |
| 59 | `rak:RAK_1000059` | Desert oasis | March 2023 |
| 60 | `rak:RAK_1000060` | Desert oasis with pond and biofilm | March 2023 |
| 50 | `rak:RAK_1000050` | Campground (thermophilic isolates) | October 2025 |
| 52 | `rak:RAK_1000052` | Campground (thermophilic isolates) | October 2025 |

**Location IRI:** `rak:loc_site_{n}` (EQMGC-specific GeoSPARQL node)

```turtle
rak:RAK_1000041  rdf:type  owl:NamedIndividual , rak:RAK_0000002 ;
                 rdfs:label  "EQMGC sampling site 41"@en ;
                 sio:SIO_000008  rak:loc_site_41 .

rak:loc_site_41  rdf:type  sf:Point ;
                 geo:asWKT  "POINT(54.635868 20.656260)"^^geo:wktLiteral .
```

## Environmental Samples

36 samples. **IRI pattern:** `rak:RAK_6100001+` (sorted by sample_id)

Class typing is based on the `material` column:

| Material value | Class |
|----------------|-------|
| Surface soil | `rak:RAK_0000020` (companion, reused) |
| Deep soil | `rak:RAK_0000021` (companion, reused) |
| Rhizosphere soil | `rak:RAK_0000022` (companion, reused) |
| Sediment, Pond water, Biofilm, Algae, Saline soil, Composite | `sio:SIO_001050` (sample) |

ENVO annotations from the TSV (columns `env_broad_scale`, `env_local_scale`, `env_medium`) are applied as direct property assertions — **not** companion's `hasBiome`/`hasEnvFeature`, which have domain `RAK_0000002` (site).

| Property | Value |
|----------|-------|
| `rdf:type` | RAK_0000020–0022 or `sio:SIO_001050` (by material) |
| `rak:RAK_2000107` | `envo:XXXXXXX` — hasEnvBroadScale (direct IRI) |
| `rak:RAK_2000108` | `envo:XXXXXXX` — hasEnvLocalScale (direct IRI) |
| `rak:RAK_2000109` | `envo:XXXXXXX` — hasEnvMedium (skipped if blank) |
| `dc:identifier` | sample_id; ENA accession (ERS...) |
| `sio:SIO_000244` | `rak:RAK_1000{site}` — isDerivedFrom companion site |
| `dc:date` | collection_date |

\newpage

# Module 2 — Culture Samples

**Generator:** `03_generate_culture_samples.py` |
**Inputs:** `metadata_isolates.tsv`, `metadata_enrichments.tsv`, `metadata_thermophilic.tsv`, `cultures_ena.tsv`

## Classes

| Class | IRI | Count | Includes |
|-------|-----|-------|---------|
| isolation culture | `RAK_0000201` | 203 | Isolates + thermophilic isolates |
| enrichment culture | `RAK_0000202` | 123 | Environmental enrichments (MAG source) |

## Process chain and properties

**Cultivation process IRI:** `rak:RAK_P500001+` (sorted by sample_name) |
**Culture sample IRI:** `rak:RAK_6200001+` (sorted by sample_name across all tracks)

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | CultivationProcess | hasInput → env sample |
| `sio:SIO_000229` | CultivationProcess | hasOutput → culture sample |
| `rdf:type` | CultureSample | `RAK_0000201` or `RAK_0000202` |
| `rdf:type` | CultureSample | `obo:NCBITaxon_{id}` (when taxid available) |
| `dc:identifier` | CultureSample | sample_name; ERS accession |
| `rdfs:seeAlso` | CultureSample | `https://identifiers.org/biosample/{ERS}` |
| `sio:SIO_000232` | CultureSample | isOutputOf → cultivation process |
| `sio:SIO_000244` | CultureSample | isDerivedFrom → env sample (shortcut) |
| `rak:RAK_2000104` | CultureSample | hasCultureMedium → MICRO node |
| `rak:RAK_2000107` | CultureSample | hasEnvBroadScale → ENVO IRI |
| `rak:RAK_2000108` | CultureSample | hasEnvLocalScale → ENVO IRI |
| `rak:RAK_2000109` | CultureSample | hasEnvMedium → ENVO IRI |

\begin{notebox}
\textbf{NCBI taxid:} Read from \texttt{cultures\_ena.tsv} (\texttt{tax\_id} column).
Novel strains (64 submitted to NCBI — \texttt{taxon\_registration.tsv}) are deferred
until taxids are assigned.
\end{notebox}

```turtle
rak:cultproc_ISO001
    rdf:type  rak:RAK_0000214 ;
    sio:SIO_000230  rak:es_EQMGC_ENV_001 ;       # hasInput → env sample
    sio:SIO_000229  rak:cs_ISO001 .               # hasOutput → culture sample

rak:cs_ISO001
    rdf:type  rak:RAK_0000201 , obo:NCBITaxon_1648923 ;
    dc:identifier  "ISO001" , "ERS99887766" ;
    sio:SIO_000232  rak:cultproc_ISO001 ;
    sio:SIO_000244  rak:es_EQMGC_ENV_001 ;        # isDerivedFrom (shortcut)
    rak:RAK_2000104 rak:medium_ISO001 .
```

\newpage

# Module 3 — Assemblies and Sequencing Runs

**Generator:** `04_generate_assemblies.py` |
**Inputs:** `catalogue.tsv`, `assemblies.tsv`, `mags.tsv`, `reads_runs.tsv`, `binned_biosamples.tsv`

\begin{notebox}
\texttt{catalogue.tsv} is not modified. \texttt{PROGRAM}, \texttt{COVERAGE}, and
\texttt{RUN\_REF} are read from \texttt{assemblies.tsv} (isolates) and
\texttt{mags.tsv} (enrichments) via a genome\_id join.
\end{notebox}

## Sequencing runs

**IRI:** `rak:RAK_P501001+` (ONT) / `rak:RAK_P502001+` (PacBio), sorted by run_alias |
**Reads dataset IRI:** `rak:RAK_7100001+`, sorted by run_alias

| Class | IRI | Platform |
|-------|-----|---------|
| ONT sequencing run | `RAK_0000212` | Oxford Nanopore (OXFORD\_NANOPORE) |
| PacBio sequencing run | `RAK_0000213` | PacBio HiFi (PACBIO\_SMRT) |

| Property | Value |
|----------|-------|
| `sio:SIO_000230` | hasInput → culture sample |
| `sio:SIO_000229` | hasOutput → reads dataset (`RAK_0000215`) |
| `dc:identifier` | run_alias; ERR accession |

## Genome assemblies

Source: `assemblies.tsv` (ASSEMBLY_TYPE column determines path).

**Isolate / thermophilic** (`ASSEMBLY_TYPE = "clone or isolate"`):
- IRI: `rak:RAK_7200001+` (sorted by ASSEMBLYNAME) typed as `RAK_0000203`
- Assembly process IRI: `rak:RAK_P503001+` (all assemblies sorted by ASSEMBLYNAME)

**Metagenome / bad-quality isolate** (`ASSEMBLY_TYPE = "primary metagenome"`):
- Primary draft IRI: `rak:RAK_7300001+` (sorted by ASSEMBLYNAME) typed as `RAK_0000217`
- Assembly process IRI: `rak:RAK_P503001+` (shared counter with isolate assembly processes)
- Binning process IRI: `rak:RAK_P504001+` (sorted by parent_assembly_name; `RAK_0000218`, MetaBat2)
- MAG IRI: `rak:RAK_7400001+` (sorted by genome_id) typed as `RAK_0000204`

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | AssemblyProcess | hasInput → reads dataset(s) |
| `sio:SIO_000229` | AssemblyProcess | hasOutput → assembly (`RAK_0000203` or `RAK_0000217`) |
| `sio:SIO_000339` | AssemblyProcess | isSpecifiedBy → `RAK_S000001` (Flye) or `RAK_S000002` (hifiasm) |
| `sio:SIO_000230` | BinningProcess | hasInput → metagenome assembly (`RAK_0000217`) |
| `sio:SIO_000229` | BinningProcess | hasOutput → MAG(s) (`RAK_0000204`) |
| `sio:SIO_000339` | BinningProcess | isSpecifiedBy → `RAK_S000003` (MetaBat2) |
| `sio:SIO_000232` | Genome / MAG | isOutputOf → assembly or binning process |
| `sio:SIO_000244` | Genome / MAG | isDerivedFrom → culture sample (shortcut) |
| `rak:RAK_2000103` | Genome / MAG | hasQualityTier ("HQ"/"MQ"/"NC") |
| `rdfs:seeAlso` | Genome / MAG | `https://identifiers.org/insdc/{ENA_accession}` |

## QC process

**IRI:** `rak:RAK_P505001+` (sorted by genome_id from catalogue) |
**Value IRIs:** completeness `rak:RAK_4100001+`, contamination `rak:RAK_4101001+`, BUSCO `rak:RAK_4102001+`

QCProcess targets `RAK_0000203` (isolate assembly) or `RAK_0000204` (MAG) only.
Metagenome assemblies (`RAK_0000217`) are not QC targets.

| Property | Value |
|----------|-------|
| `sio:SIO_000291` | hasTarget → genome (`RAK_0000203`) or MAG (`RAK_0000204`) |
| `sio:SIO_000229` | hasOutput → QC value nodes (`RAK_4100001+`, `RAK_4101001+`, `RAK_4102001+`) |
| `sio:SIO_000229` | hasOutput → coverage value node (`RAK_4103001+`, `RAK_0000216`) |
| `sio:SIO_000339` | isSpecifiedBy → `RAK_S000004` (CheckM2), `RAK_S000005` (BUSCO) |
| `rak:RAK_2000106` | CoverageValue | hasCoverage `xsd:double` (fold, from `COVERAGE` column in `assemblies.tsv` / `mags.tsv`) |

## Taxonomy assignment

**IRI:** `rak:RAK_P506001+` | **Annotation IRI:** `rak:RAK_4104001+`

Only created when `gtdb_taxonomy` column in `catalogue.tsv` is non-empty.

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000291` | TaxonomyProcess | hasTarget → genome (`RAK_0000203`) or MAG (`RAK_0000204`) |
| `sio:SIO_000339` | TaxonomyProcess | isSpecifiedBy → `RAK_S000006` (GTDB-Tk 2.6.1) |
| `sio:SIO_000229` | TaxonomyProcess | hasOutput → taxonomy annotation (`RAK_0000222`) |
| `rdfs:label` | TaxAnnotation (`RAK_0000222`) | full GTDB taxonomy string |
| `sio:SIO_000232` | TaxAnnotation | isOutputOf → taxonomy process |

```turtle
rak:run_ISO001_R1
    rdf:type  rak:RAK_0000212 ;
    sio:SIO_000230  rak:cs_ISO001 ;               # hasInput
    sio:SIO_000229  rak:reads_ISO001_R1 .

rak:asmproc_ISO001_bin1
    rdf:type  rak:RAK_0000205 ;
    sio:SIO_000230  rak:reads_ISO001_R1 ;
    sio:SIO_000229  rak:genome_ISO001_bin1 ;
    sio:SIO_000339  rak:software_flye_2_9_5 .

rak:genome_ISO001_bin1
    rdf:type  rak:RAK_0000203 , obo:NCBITaxon_1648923 ;
    rak:RAK_2000103  "HQ" ;
    dc:description  "d__Bacteria;...;s__Bacillus paralicheniformis"@en ;
    sio:SIO_000232  rak:asmproc_ISO001_bin1 ;
    sio:SIO_000244  rak:cs_ISO001 .

rak:qcproc_ISO001_bin1
    rdf:type  rak:RAK_0000206 ;
    sio:SIO_000291  rak:genome_ISO001_bin1 ;
    sio:SIO_000339  rak:software_checkm2_1_0_2 , rak:software_busco_5_8_3 ;
    sio:SIO_000229  rak:qcval_ISO001_bin1_completeness ,
                    rak:qcval_ISO001_bin1_contamination ,
                    rak:qcval_ISO001_bin1_busco ,
                    rak:qcval_ISO001_bin1_coverage .

rak:qcval_ISO001_bin1_completeness
    rdf:type  rak:RAK_0000207 ;
    rak:RAK_2000100  "97.8"^^xsd:double ;
    sio:SIO_000221  obo:UO_0000187 ;
    sio:SIO_000232  rak:qcproc_ISO001_bin1 .
```

\newpage

# Module 4 — dRep Species Clusters

**Generator:** `05_generate_drep_clusters.py` |
**Inputs:** `results/drep/data_tables/Cdb.csv`, `Wdb.csv`

171 clusters at 95% ANI (dRep 3.6.2). **IRI:** `rak:RAK_7500001+` (sorted by cluster_id)

| Property | Value |
|----------|-------|
| `rdf:type` | `RAK_0000210` |
| `sio:SIO_000059` | hasMember → genome nodes |
| ← `rak:RAK_2000105` | isRepresentativeOf (on representative genome) |

```turtle
rak:cluster_1_1
    rdf:type  rak:RAK_0000210 ;
    sio:SIO_000059  rak:genome_ISO001_bin1 , rak:genome_ENR012_bin2 .

rak:genome_ISO001_bin1  rak:RAK_2000105  rak:cluster_1_1 .
```

\newpage

# Validation

ShEx shapes in `kg/shex/`: `sites_env_samples.shex`, `cultures.shex`,
`assemblies.shex`, `sequencing.shex`, `drep_clusters.shex`.

Validation command:
```bash
python3 -m pyshex.evaluate -f turtle kg/output/eqmgc_cultures.ttl kg/shex/cultures.shex
```

TBox consistency via ELK:
```bash
java -jar robot.jar reason --reasoner ELK --input kg/output/eqmgc_tbox.ttl \
     --output kg/output/eqmgc_tbox_inferred.ttl
```

\newpage

# Comparison with Companion Paper KG

| Feature | Companion RAK KG | EQMGC KG |
|---------|------------------|----------|
| Namespace | `rak:` | `rak:` (same) |
| Upper ontology | SIO | SIO (same) |
| Generator | Groovy + OWL API 5 | Python + rdflib |
| Provenance | Process chains + isDerivedFrom shortcut | Process chains + isDerivedFrom shortcut |
| Sites | 70 | 5 (all shared via owl:sameAs) |
| Sequencing | 16S amplicon (Illumina) | Long-read WGS (ONT + PacBio) |
| Taxonomy | 16S NCBI abundance profiles | GTDB-Tk strings + NCBITaxon class membership |
| Quality metrics | DNA concentration, fragment length | CheckM2, BUSCO, coverage |
| Culture medium | Not applicable | MICRO ontology |
| Clustering | Not applicable | dRep 95% ANI |

\newpage

# SPARQL Examples

## HQ genomes with taxonomy and source site (isDerivedFrom shortcut)

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>
PREFIX dc:  <http://purl.org/dc/elements/1.1/>

SELECT ?genome ?tier ?taxonomy ?site
WHERE {
  ?genome a rak:RAK_0000203 ;
          rak:RAK_2000103 ?tier ;
          dc:description ?taxonomy ;
          sio:SIO_000244 ?culture .
  ?culture sio:SIO_000244 ?envSample .
  ?envSample sio:SIO_000244 ?site .
  FILTER(?tier = "HQ")
}
ORDER BY ?taxonomy
```

## Full process chain for a genome

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>
PREFIX dc:  <http://purl.org/dc/elements/1.1/>

SELECT ?genome ?run ?platform ?software
WHERE {
  ?asmproc a rak:RAK_0000205 ;
           sio:SIO_000230 ?reads ;
           sio:SIO_000229 ?genome ;
           sio:SIO_000339 ?sw .
  ?seqrun  sio:SIO_000229 ?reads ;
           sio:SIO_000230 ?culture ;
           dc:description ?platform .
  ?sw rdfs:label ?software .
}
```

## Representative genome per cluster with quality

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>

SELECT ?cluster ?rep ?completeness ?coverage
WHERE {
  ?rep rak:RAK_2000105 ?cluster .
  ?qp  sio:SIO_000291 ?rep .
  ?cv  a rak:RAK_0000207 ; rak:RAK_2000100 ?completeness ; sio:SIO_000232 ?qp .
  ?cov a rak:RAK_0000216 ; rak:RAK_2000106 ?coverage     ; sio:SIO_000232 ?qp .
}
ORDER BY DESC(?completeness)
```

\newpage

# Data Sources

<!-- AUTO-GEN:data-sources -->
| Entity | File | Key | Count | Notes |
|--------|------|-----|-------|-------|
| env_sample | `data/metadata/env_samples.tsv` | `sample_id` | 36 |  |
| isolation_culture (RAK_0000201) | `data/metadata/metadata_isolates.tsv` | `sample_name` | 131 |  |
| enrichment_culture (RAK_0000202) | `data/metadata/metadata_enrichments.tsv` | `sample_name` | 123 |  |
| isolation_culture (RAK_0000201) | `data/metadata/metadata_thermophilic.tsv` | `sample_name` | 72 |  |
| primary_assemblies | `data/metadata/ena_submission/assemblies.tsv` | `ASSEMBLYNAME` | 349 | ASSEMBLY_TYPE |
| mag (RAK_0000204) | `data/metadata/ena_submission/mags.tsv` | `genome_id` | 543 |  |
| catalogue | `catalogue.tsv` | `genome_id` | 722 | QC metrics join (checkm2_completeness, checkm2_contamination, busco_complete, quality_tier, gtdb_taxonomy) |
| mag (RAK_0000204) — provides NCBITaxon tax_id and future ENA biosample accessions | `data/metadata/ena_submission/binned_biosamples.tsv` | `sample_alias` |  |  |
| sequencing_run (RAK_0000212 or RAK_0000213) | `data/metadata/ena_submission/reads_runs.tsv` | `run_alias` | 349 |  |
| drep_cluster (RAK_0000210) | `results/drep/data_tables/Cdb.csv + Wdb.csv` | `genome` | 171 |  |
| dna_extraction | `data/metadata/DNA_extraction.tsv` | `extraction_id` | 342 |  |
<!-- END-AUTO-GEN:data-sources -->

\newpage

# Pending Schema Decisions

<!-- AUTO-GEN:pending -->
| Item | Detail | Action |
|------|--------|--------|
| NCBITaxon typing on genome nodes | 64 novel strains submitted to NCBI; taxids pending. Routing key = ASSEMBLY_TYPE in assemblies.tsv: clone-or-isolate → cultures_ena.tsv (tax_id, join via sample_alias); primary-metagenome → binned_biosamples.tsv (tax_id, join via sample_alias=genome_id). Note: metadata track and ASSEMBLY_TYPE do not always match — always use ASSEMBLY_TYPE. | Add rdf:type obo:NCBITaxon_{tax_id} to GenomeAssembly and MAG nodes in gen 04 once taxids received |
| binned_biosamples.tsv ENA submission | ERC000050 biosample file for 543 MAGs; already created in data/metadata/ena_submission/; awaiting 64 novel NCBI taxids to complete taxonomy annotation, then submit to ENA | After submission ENA returns ERS biosample accessions — add rdfs:seeAlso on MAG nodes and fill biosample column |
| ENA assembly accessions | 349 primary assembly + 543 MAG ENA assembly accessions not yet assigned | Fill ena_assembly_accession columns in assemblies.tsv and mags.tsv after ENA submission |
| Coverage unit (UO term) | Coverage values (RAK_0000216) reported as fold (x) but UO term for fold not yet verified | Verify UO term for fold coverage and add sio:SIO_000221 hasUnit triple in gen 04 add_coverage() |
| DNA extraction missing concentrations | DNA_extraction.tsv created (346 rows; 342 sequenced extracts + 4 placeholder rows for assembly-failed thermophilic samples D1_1/D1_4/D1_5/D2_3). extraction_id scheme: {sample_name}_dna (originals), D{id}_dna (shared D-series), D3_ont_dna/D3_pb_dna (Ht-29 exception). Instrument: Qubit fluorometer (RAK_0000223). 20 rows have empty concentration: 16 D-series HMW + sample11/12/14/31 (data requested); 18 MR59/MR60 (data not available); 3 intentionally empty (D3_6/R2_10/S1_9 TOO HIGH). Gen 06 written; skips empty concentrations.
 | Fill concentrations when data received; re-run gen 06 |
| Run all generators and validate | Generators 01–06 written; not yet run. Run order: 01, 02, 03, 06, 04, 05 | Run generators (conda activate kg); validate with ShEx; check ELK consistency |
| isSpecifiedBy for dRep on species cluster nodes | dRep 3.6.2 (RAK_S000007) runs the clustering; no explicit process node; clusters in 05_generate_drep_clusters.py | Decide if a clustering process node (RAK_P509001+) is needed or annotation-only suffices |
<!-- END-AUTO-GEN:pending -->

\newpage

# Generation and Deposit

```bash
conda activate kg

python3 kg/01_generate_tbox.py
python3 kg/02_generate_sites_env_samples.py
python3 kg/03_generate_culture_samples.py
python3 kg/04_generate_assemblies.py
python3 kg/05_generate_drep_clusters.py

# Merge for Zenodo
cat kg/output/eqmgc_tbox.ttl \
    kg/output/eqmgc_sites_env_samples.ttl \
    kg/output/eqmgc_cultures.ttl \
    kg/output/eqmgc_assemblies.ttl \
    kg/output/eqmgc_drep_clusters.ttl > kg/output/eqmgc_full.ttl
```

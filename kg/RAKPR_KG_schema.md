---
title: "RAK-PR Knowledge Graph"
subtitle: "Schema Reference"
author: "Bio-Ontology Research Group · KAUST"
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
  - \fancyhead[L]{\small\textit{RAK-PR Knowledge Graph — Schema Reference}}
  - \fancyhead[R]{\small\thepage}
  - \fancyfoot[C]{\small Bio-Ontology Research Group · KAUST · 2026}
  - \renewcommand{\headrulewidth}{0.4pt}
  - \renewcommand{\footrulewidth}{0.4pt}
  - \usepackage{mdframed}
  - \newmdenv[linecolor=teal,linewidth=1.5pt,backgroundcolor=teal!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{keybox}
  - \newmdenv[linecolor=gray!60,linewidth=1pt,backgroundcolor=gray!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{notebox}
---

\newpage

# Project Overview

The **Rub' al-Khali Pangenome Reference (RAK-PR)** is a curated collection of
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
All 5 sites are modeled in both KGs; the shared namespace means companion site IRIs
are reused directly — no `owl:sameAs` needed (see Module 1).

\newpage

# Design

## Process chains

Every experimental and computational step is a process individual with
`hasInput`/`hasOutput` (SIO). `isDerivedFrom` is retained as a provenance shortcut:

```
Study membership (declared once at the top of gen 04):
  RAK_E000012 (RAK-PR, PRJEB111735)  ─isPartOf→  RAK_E000010 (RAK umbrella, PRJEB104209)
  (the umbrella individual is referenced by IRI only; its type/label is asserted
   by the companion KG, which also owns RAK_E000011 for the amplicon study.)

Site ←─ SamplingProcess ─→ EnvSample
EnvSample ←─ CultivationProcess ─→ CultureSample
CultureSample ←─ ExtractionProcess ─→ DNAExtract
DNAExtract ←─ SequencingRun ─→ FASTQDataset

Isolate / thermophilic (ASSEMBLY_TYPE = clone or isolate):
  FASTQDataset ←─ AssemblyProcess ─→ GenomeAssembly (RAK_0001003)
  GenomeAssembly ←─ QCProcess ─→ QCValues
  GenomeAssembly ←─ TaxonomyProcess ─→ TaxAnnotation (if GTDB taxonomy present)

Enrichment / bad-quality isolate (ASSEMBLY_TYPE = primary metagenome):
  FASTQDataset ←─ AssemblyProcess ─→ MetagenomeAssembly (RAK_0001017)
  MetagenomeAssembly ←─ BinningProcess ─→ MAG (RAK_0001004)
  MAG ←─ QCProcess ─→ QCValues
  MAG ←─ TaxonomyProcess ─→ TaxAnnotation (if GTDB taxonomy present)
```

Taxonomy is assigned only to quality-passing genomes (catalogue.tsv entries).
Culture samples are **not** annotated with taxonomy — it is inferred from the genomes.

`RAK_0001003` (genome assembly) and `RAK_0001017` (metagenome assembly) are siblings under `sio:SIO_000989` (sequence assembly). `RAK_0001004` (MAG) is a subclass of `RAK_0001003`.
Only `RAK_0001003` direct instances and `RAK_0001004` MAGs are QC targets; metagenome assemblies (`RAK_0001017`) are intermediate nodes input to binning.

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
| `RAK_0001000` | culture sample | `sio:SIO_001050` | Base class for all lab cultures |
| `RAK_0001001` | isolation culture | `RAK_0001000` | Includes thermophilic isolates (thermophilic track = isolation, not enrichment) |
| `RAK_0001002` | enrichment culture | `RAK_0001000` |  |
| `RAK_0001003` | genome assembly | `sio:SIO_000989` | Direct QC target for isolate/thermophilic assemblies; parent class for RAK_0001004 (MAG) |
| `RAK_0001004` | metagenome-assembled genome | `RAK_0001003` | Output of binning; QC target |
| `RAK_0001017` | metagenome assembly | `sio:SIO_000989` | Primary community draft assembly (ASSEMBLY_TYPE=primary metagenome); NOT a QC target; input to binning process |
| `RAK_0001019` | Nanobind HT CBB Kit | `RAK_0000050` | Circulomics/PacBio HMW kit; used for RAK-PR long-read cultures |
| `RAK_0001020` | Monarch HMW DNA Extraction Kit for Tissue | `RAK_0000050` | NEB HMW kit; used for RAK-PR long-read cultures |
| `RAK_0001024` | Promega Wizard HMW DNA Extraction Kit | `RAK_0000050` | Promega HMW kit; used for select RAK-PR isolates |
| `RAK_0001023` | Qubit fluorometer | `sio:SIO_001236` | Thermo Fisher Qubit; used for RAK-PR DNA concentration measurements (dsDNA-specific; more accurate than Nanodrop for sequencing) |
| `RAK_0001005` | genome assembly process | `sio:SIO_000667` |  |
| `RAK_0001006` | genome quality assessment process | `sio:SIO_000667`, `sio:SIO_001054` | Multi-parent — software execution (computational nature) + measuring process (required by canonical measurement reification pattern; see RAKPR_KG_schema.md Module 5). |
| `RAK_0001012` | ONT sequencing run | `RAK_0000066` |  |
| `RAK_0001013` | PacBio sequencing run | `RAK_0000066` |  |
| `RAK_0001014` | cultivation process | `sio:SIO_000006` |  |
| `RAK_0001018` | binning process | `sio:SIO_000667` | Takes metagenome assembly as input; outputs one or more MAGs; isSpecifiedBy MetaBat2 |
| `RAK_0001021` | taxonomy assignment process | `sio:SIO_000667` | Assigns GTDB-Tk taxonomy to a quality-passing genome or MAG; hasTarget genome; isSpecifiedBy GTDB-Tk; hasOutput taxonomy annotation (RAK_0001022) |
| `RAK_0001022` | taxonomy annotation | `sio:SIO_001183` | Output of RAK_0001021. A statement about the genome's GTDB classification (NOT a quality of the genome). The full GTDB string is carried on rak:RAK_2000210 (hasGTDBClassification, xsd:string); rdfs:label is a human-readable name. Re-parented from sio:SIO_000475 (biological quality) on 2026-05-10 — annotation is fundamentally an informational entity, not a property of the organism. |
| `RAK_0001026` | DNA extraction process | `sio:SIO_000006`, `sio:SIO_000994` | RAK-PR-specific named class for DNA extraction |
| `RAK_0001025` | genome completeness measurement value | `sio:SIO_000070` |  |
| `RAK_0001007` | CheckM2 completeness measurement value | `RAK_0001025` |  |
| `RAK_0001008` | genome contamination measurement value | `sio:SIO_000070` |  |
| `RAK_0001009` | BUSCO completeness measurement value | `RAK_0001025` |  |
| `RAK_0001016` | mean depth of coverage | `sio:SIO_001109` | Length-weighted mean of per-contig read depth (fold, ×). Computed as sum(depth_i × length_i) / sum(length_i) from samtools coverage `meandepth` (hifiasm/MAGs) or Flye `cov.` column (enrichment Flye). Stored as a direct hasAttribute on the genome assembly / MAG, NOT as output of QC process. |
| `RAK_0001010` | dRep species cluster | `sio:SIO_001096` |  |
| `RAK_0001027` | genome completeness quality | `obo:PATO_0001470` | Quality of a genome representing the proportion of the expected gene set that is present (SIO measurement pattern). Attribute of the genome (RAK_0001003) or MAG (RAK_0001004); measured by tools like CheckM2 or BUSCO. Parent class for tool-specific subclasses. |
| `RAK_0001028` | CheckM2 completeness quality | `RAK_0001027` | Quality measured by CheckM2 using bacterial single-copy markers. Distinct quality from BUSCO completeness — same genome can have different values from each tool because they use different reference gene sets. |
| `RAK_0001029` | BUSCO completeness quality | `RAK_0001027` | Quality measured by BUSCO using universal single-copy orthologs from OrthoDB. Distinct from CheckM2 completeness. |
| `RAK_0001030` | genome contamination quality | `obo:PATO_0015031` | Quality of a genome representing the presence of foreign sequences. Currently measured only by CheckM2; flat class (no tool-specific subclass) until other contamination tools are added. Tool attribution captured via QC process isSpecifiedBy → CheckM2. |
<!-- END-AUTO-GEN:classes -->

`RAK_0000066` (sequencing process) and `RAK_0000002` (sampling site, the class of the referenced
site individuals) are defined in the companion TBox and reused here; computational processes
(assembly, QC, binning, taxonomy) are subclasses of `sio:SIO_000667` (software execution). `RAK_0001003` (genome assembly) and `RAK_0001017` (metagenome assembly) are siblings under `sio:SIO_000989`; `RAK_0001004` (MAG) is a subclass of `RAK_0001003`. Only `RAK_0001003` direct instances and `RAK_0001004` are QC targets — `RAK_0001017` is an intermediate node.

## Properties

*Auto-generated from `schema.yml`.*

### Datatype properties

<!-- AUTO-GEN:datatype-props -->
| IRI | Label | Domain | Range | Notes |
|-----|-------|--------|-------|-------|
| `RAK_2000200` | hasCompleteness | `RAK_0001007` | `xsd:double` |  |
| `RAK_2000201` | hasContamination | `RAK_0001008` | `xsd:double` |  |
| `RAK_2000202` | hasBUSCOCompleteness | `RAK_0001009` | `xsd:double` |  |
| `RAK_2000203` | hasQualityTier | `RAK_0001003` | `xsd:string` | values: HQ, MQ, NC |
| `RAK_2000206` | hasMeanDepthOfCoverage | `RAK_0001016` | `xsd:double` |  |
| `RAK_2000210` | hasGTDBClassification | `RAK_0001022` | `xsd:string` |  |
| `RAK_2000211` | hasNCBITaxonSource | `RAK_0001003` | `xsd:string` |  |
<!-- END-AUTO-GEN:datatype-props -->

### Object properties

<!-- AUTO-GEN:object-props -->
| IRI | Label | Domain | Range | Notes |
|-----|-------|--------|-------|-------|
| `RAK_2000204` | hasCultureMedium | `RAK_0001000` | `owl:Thing` | Links culture sample directly to the MicrO culture-medium class IRI (obo:MICRO_*); no intermediate node |
| `RAK_2000205` | isRepresentativeOf | `RAK_0001003` | `RAK_0001010` | Links a dRep representative genome to its species cluster |
| `RAK_2000207` | hasEnvBroadScale | `sio:SIO_001050` | `owl:Thing` | Sample-level broad-scale environment (e.g. desert biome ENVO:01000179); parsed from env_broad_scale column |
| `RAK_2000208` | hasEnvLocalScale | `sio:SIO_001050` | `owl:Thing` | Sample-level local environment feature (e.g. campground ENVO:01000935); parsed from env_local_scale column |
| `RAK_2000209` | hasEnvMedium | `sio:SIO_001050` | `owl:Thing` | Environmental medium of sample (e.g. soil ENVO:00001998, pond water ENVO:00002228); parsed from env_medium column |
<!-- END-AUTO-GEN:object-props -->

### SIO properties used

| SIO ID | Label | Used for |
|--------|-------|---------|
| `SIO_000230` | hasInput | Process → input material |
| `SIO_000229` | hasOutput | Process → output material or value |
| `SIO_000232` | isOutputOf | Material/value → process |
| `SIO_000291` | hasTarget | QC/concentration process → genome or DNA extract |
| `SIO_000339` | isSpecifiedBy | Process → software specification |
| `SIO_000244` | isDerivedFrom | Provenance shortcut |
| `SIO_000132` | hasParticipant | Concentration measurement process → Qubit device |
| `SIO_000011` | isAttributeOf | Concentration quantity → DNA extract |
| `SIO_000008` | hasAttribute | DNA extract → concentration quality; genome → quality / coverage value |
| `SIO_000059` | hasMember | Cluster → genome |
| `SIO_000221` | hasUnit | Value → UO unit |

## Companion-reused SIO classes

Direct instantiation, no subclassing. These come from SIO and are reused as-is
to keep individuals aligned with the companion KG vocabulary.

| SIO ID | Label | Used for |
|--------|-------|---------|
| `SIO_001080` | study | `RAK_E000012` (RAK-PR BioProject PRJEB111735). The companion KG owns the sibling study individuals `RAK_E000010` (Rub' al~Khali umbrella, PRJEB104209) and `RAK_E000011` (amplicon study). |

## Software specification individuals

One individual per tool version, linked from process nodes via `sio:SIO_000339` (isSpecifiedBy).
*Auto-generated from `schema.yml`.*

<!-- AUTO-GEN:software -->
| Individual IRI | Label | Used by (process class) |
|----------------|-------|------------------------|
| `RAK_S000001` | Flye 2.9.5 | `RAK_0001005` |
| `RAK_S000002` | hifiasm 0.25.0 | `RAK_0001005` |
| `RAK_S000003` | MetaBat2 2.15.0 | `RAK_0001018` |
| `RAK_S000004` | CheckM2 1.0.2 | `RAK_0001006` |
| `RAK_S000005` | BUSCO 5.8.3 | `RAK_0001006` |
| `RAK_S000006` | GTDB-Tk 2.6.1 (GTDB r226) | `RAK_0001021` |
<!-- END-AUTO-GEN:software -->

\newpage

# Module Architecture

| Module | Generator | Output | Contents |
|--------|-----------|--------|----------|
| TBox | `01_generate_tbox.py` | `rakpr_tbox.ttl` | Classes, properties, software individuals |
| Sites + Env Samples | `02_generate_sites_env_samples.py` | `rakpr_sites_env_samples.ttl` | 5 sites, 36 env samples |
| Culture Samples | `03_generate_culture_samples.py` | `rakpr_cultures.ttl` | 326 cultures |
| DNA Extraction | `06_generate_dna_extraction.py` | `rakpr_dna_extraction.ttl` | 342 extracts + Qubit concentration values |
| Assemblies + Runs | `04_generate_assemblies.py` | `rakpr_assemblies.ttl` | 722 genomes + 349 runs; also declares the study individual `RAK_E000012` and its `isPartOf` link to the umbrella |
| dRep Clusters | `05_generate_drep_clusters.py` | `rakpr_drep_clusters.ttl` | 171 clusters |

Data flow:

```
rakpr_tbox.ttl
  └─ rakpr_sites_env_samples.ttl  ← env_samples.tsv
       └─ rakpr_cultures.ttl       ← metadata_isolates/enrichments/thermophilic.tsv
            └─ rakpr_dna_extraction.ttl ← DNA_extraction.tsv
                                           culture_sample_map.tsv
                 └─ rakpr_assemblies.ttl ← catalogue.tsv
                                            assemblies.tsv + mags.tsv (PROGRAM, COVERAGE, RUN_REF)
                                            reads_runs.tsv + binned_biosamples.tsv
                                            dna_extract_map.tsv
                      └─ rakpr_drep_clusters.ttl ← Cdb.csv, Wdb.csv
```

\newpage

# Module 1 — Sites and Environmental Samples

**Generator:** `02_generate_sites_env_samples.py` |
**Input:** `data/metadata/env_samples.tsv`

## Sites

RAK-PR and the companion RAK KG share the same namespace (`https://rubalkhali.science/kb/`),
so companion site IRIs are used directly — no `owl:sameAs` needed.

| Site | IRI | Description | Collection |
|------|-----|-------------|------------|
| 41 | `rak:RAK_1000041` | Saline pan | March 2023 |
| 59 | `rak:RAK_1000059` | Desert oasis | March 2023 |
| 60 | `rak:RAK_1000060` | Desert oasis with pond and biofilm | March 2023 |
| 50 | `rak:RAK_1000050` | Campground (thermophilic isolates) | October 2025 |
| 52 | `rak:RAK_1000052` | Campground (thermophilic isolates) | October 2025 |

Site individuals are referenced only as objects; their type, label and coordinates are asserted by
the companion KG and are not repeated in RAK-PR modules.

```turtle
rak:RAK_P509001  rdf:type  owl:NamedIndividual , rak:RAK_0000024 ;   # sampling process
                 sio:SIO_000291  rak:RAK_1000041 ;                   # hasTarget -> companion site
                 sio:SIO_000229  rak:RAK_6100001 .                   # hasOutput -> env sample

rak:RAK_6100001  sio:SIO_000244  rak:RAK_1000041 .                   # isDerivedFrom -> companion site
```

## Sampling processes

**IRI:** `rak:RAK_P509001+` (sorted by sample_id) | **Class:** `RAK_0000024` (companion, reused)

One sampling process individual per environmental sample, linking the companion site to the sample.

| Property | Value |
|----------|-------|
| `sio:SIO_000291` | hasTarget → companion site individual (companion pattern) |
| `sio:SIO_000229` | hasOutput → env sample |
| `sio:SIO_000232` | (on env sample) isOutputOf → sampling process |
| `sio:SIO_000244` | (on env sample) isDerivedFrom → site (shortcut) |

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
| `rak:RAK_2000207` | `envo:XXXXXXX` — hasEnvBroadScale (direct IRI) |
| `rak:RAK_2000208` | `envo:XXXXXXX` — hasEnvLocalScale (direct IRI) |
| `rak:RAK_2000209` | `envo:XXXXXXX` — hasEnvMedium (skipped if blank) |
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
| isolation culture | `RAK_0001001` | 203 | Isolates + thermophilic isolates |
| enrichment culture | `RAK_0001002` | 123 | Environmental enrichments (MAG source) |

## Process chain and properties

**Cultivation process IRI:** `rak:RAK_P500001+` (sorted by sample_name) |
**Culture sample IRI:** `rak:RAK_6200001+` (sorted by sample_name across all tracks)

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | CultivationProcess | hasInput → env sample |
| `sio:SIO_000229` | CultivationProcess | hasOutput → culture sample |
| `rdf:type` | CultureSample | `RAK_0001001` or `RAK_0001002` |
| `rdf:type` | CultureSample | `obo:NCBITaxon_{id}` (when taxid available) |
| `dc:identifier` | CultureSample | sample_name; ERS accession |
| `rdfs:seeAlso` | CultureSample | `https://identifiers.org/biosample/{ERS}` |
| `sio:SIO_000232` | CultureSample | isOutputOf → cultivation process |
| `sio:SIO_000244` | CultureSample | isDerivedFrom → env sample (shortcut) |
| `rak:RAK_2000204` | CultureSample | hasCultureMedium → MICRO node |
| `rak:RAK_2000207` | CultureSample | hasEnvBroadScale → ENVO IRI |
| `rak:RAK_2000208` | CultureSample | hasEnvLocalScale → ENVO IRI |
| `rak:RAK_2000209` | CultureSample | hasEnvMedium → ENVO IRI |

\begin{notebox}
\textbf{NCBI taxid:} Read from \texttt{cultures\_ena.tsv} (\texttt{tax\_id} column).
Novel strains (64 submitted to NCBI — \texttt{taxon\_registration.tsv}) are deferred
until taxids are assigned.
\end{notebox}

```turtle
rak:cultproc_ISO001
    rdf:type  rak:RAK_0001014 ;
    sio:SIO_000230  rak:es_RAK-PR_ENV_001 ;       # hasInput → env sample
    sio:SIO_000229  rak:cs_ISO001 .               # hasOutput → culture sample

rak:cs_ISO001
    rdf:type  rak:RAK_0001001 , obo:NCBITaxon_1648923 ;
    dc:identifier  "ISO001" , "ERS99887766" ;
    sio:SIO_000232  rak:cultproc_ISO001 ;
    sio:SIO_000244  rak:es_RAK-PR_ENV_001 ;        # isDerivedFrom (shortcut)
    rak:RAK_2000204 rak:medium_ISO001 .
```

\newpage

# Module 2b — DNA Extraction

**Generator:** `06_generate_dna_extraction.py` |
**Inputs:** `data/metadata/DNA_extraction.tsv`, `output/maps/culture_sample_map.tsv`

342 DNA extracts, one extraction event per row, keyed by `extraction_id`
(`{sample_name}_dna` scheme).
Writes `output/maps/dna_extract_map.tsv` (run_alias → extract IRI), read by gen 04.

## Process chain

```
CultureSample ←─ ExtractionProcess (RAK_0001026) ─→ DNAExtract (RAK_0000040)
DNAExtract ←─ ConcentrationMeasProcess (RAK_0000041) ─→ ConcentrationQty (PATO_0000033)
ConcentrationQty  sio:isAttributeOf  DNAExtract  (bidirectional with hasAttribute)
```

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | ExtractionProcess | hasInput → culture sample |
| `sio:SIO_000229` | ExtractionProcess | hasOutput → DNA extract |
| `rak:RAK_2000014` | ExtractionProcess | usesDNAExtractionKit → kit individual |
| `sio:SIO_000232` | DNAExtract | isOutputOf → extraction process |
| `sio:SIO_000244` | DNAExtract | isDerivedFrom → culture sample (shortcut) |
| `sio:SIO_000291` | ConcentrationMeasProcess | hasTarget → DNA extract |
| `sio:SIO_000132` | ConcentrationMeasProcess | hasParticipant → Qubit (`RAK_0001023`) |
| `sio:SIO_000229` | ConcentrationMeasProcess | hasOutput → concentration quantity |
| `rak:RAK_2000015` | ConcentrationQty | hasDNAConcentration `xsd:double` (ng/µL) |
| `sio:SIO_000011` | ConcentrationQty | isAttributeOf → DNA extract |
| `sio:SIO_000008` | DNAExtract | hasAttribute → concentration quantity |

Kit and device individuals follow the companion's `RAK_D` family, each typed with its kit class:
`RAK_D000005` (DNeasy PowerSoil Pro, companion-owned, referenced only), `RAK_D000101` (Nanobind HT CBB,
`RAK_0001019`), `RAK_D000102` (Monarch HMW, `RAK_0001020`), `RAK_D000103` (Promega Wizard HMW,
`RAK_0001024`), `RAK_D000104` (Qubit fluorometer, `RAK_0001023`).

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
| ONT sequencing run | `RAK_0001012` | Oxford Nanopore (OXFORD\_NANOPORE) |
| PacBio sequencing run | `RAK_0001013` | PacBio HiFi (PACBIO\_SMRT) |

| Property | Value |
|----------|-------|
| `sio:SIO_000230` | hasInput → DNA extract (`RAK_0000040`) |
| `sio:SIO_000229` | hasOutput → FASTQ dataset (`RAK_0000063`, companion class) |
| `dc:identifier` | run_alias; ERR accession |

## Genome assemblies

Source: `assemblies.tsv` (ASSEMBLY_TYPE column determines path).

**Isolate / thermophilic** (`ASSEMBLY_TYPE = "clone or isolate"`):
- IRI: `rak:RAK_7200001+` (sorted by ASSEMBLYNAME) typed as `RAK_0001003`
- Assembly process IRI: `rak:RAK_P503001+` (all assemblies sorted by ASSEMBLYNAME)

**Metagenome / bad-quality isolate** (`ASSEMBLY_TYPE = "primary metagenome"`):
- Primary draft IRI: `rak:RAK_7300001+` (sorted by ASSEMBLYNAME) typed as `RAK_0001017`
- Assembly process IRI: `rak:RAK_P503001+` (shared counter with isolate assembly processes)
- Binning process IRI: `rak:RAK_P504001+` (sorted by parent_assembly_name; `RAK_0001018`, MetaBat2)
- MAG IRI: `rak:RAK_7400001+` (sorted by genome_id) typed as `RAK_0001004`

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | AssemblyProcess | hasInput → FASTQ dataset(s) (`RAK_0000063`) |
| `sio:SIO_000229` | AssemblyProcess | hasOutput → assembly (`RAK_0001003` or `RAK_0001017`) |
| `sio:SIO_000339` | AssemblyProcess | isSpecifiedBy → `RAK_S000001` (Flye) or `RAK_S000002` (hifiasm) |
| `sio:SIO_000230` | BinningProcess | hasInput → metagenome assembly (`RAK_0001017`) |
| `sio:SIO_000229` | BinningProcess | hasOutput → MAG(s) (`RAK_0001004`) |
| `sio:SIO_000339` | BinningProcess | isSpecifiedBy → `RAK_S000003` (MetaBat2) |
| `sio:SIO_000232` | Genome / MAG | isOutputOf → assembly or binning process |
| `sio:SIO_000244` | Genome / MAG | isDerivedFrom → culture sample (shortcut) |
| `rak:RAK_2000203` | Genome / MAG | hasQualityTier ("HQ"/"MQ"/"NC") |
| `rdfs:seeAlso` | Genome / MAG | `https://identifiers.org/insdc/{ENA_accession}` |

## QC process

**IRI:** `rak:RAK_P505001+` (sorted by genome_id from catalogue) |
**Value IRIs:** completeness `rak:RAK_4100001+`, contamination `rak:RAK_4101001+`, BUSCO `rak:RAK_4102001+`

QCProcess targets `RAK_0001003` (isolate assembly) or `RAK_0001004` (MAG) only.
Metagenome assemblies (`RAK_0001017`) are not QC targets.

| Property | Value |
|----------|-------|
| `sio:SIO_000291` | hasTarget → genome (`RAK_0001003`) or MAG (`RAK_0001004`) |
| `sio:SIO_000229` | hasOutput → QC value nodes (`RAK_4100001+`, `RAK_4101001+`, `RAK_4102001+`) |
| `sio:SIO_000339` | isSpecifiedBy → `RAK_S000004` (CheckM2), `RAK_S000005` (BUSCO) |

Mean depth of coverage (`RAK_0001016`, `RAK_4103001+`) is a **direct attribute on the genome/MAG individual** — not an output of the QC process. The class is parented under `sio:SIO_001109` (mean) because the value is a length-weighted mean of per-contig read depth — a computed statistic, not a measurement. Source: `COVERAGE` column in `assemblies.tsv` (isolates) / `mags.tsv` (MAGs); each value computed as `sum(depth_i × length_i) / sum(length_i)` from samtools `meandepth` or Flye `cov.`. Linked via `sio:SIO_000008` (hasAttribute) on the genome/MAG; `sio:SIO_000011` (isAttributeOf) on the value. Numeric stored via `rak:RAK_2000206` (`hasMeanDepthOfCoverage`, `xsd:double`, fold ×).

## Taxonomy assignment

Two parallel tracks: **GTDB** (primary classifier, process chain with provenance) and **NCBI** (derived mapping, direct `rdf:type`).

### GTDB classification — process chain

**Process IRI:** `rak:RAK_P506001+` | **Annotation IRI:** `rak:RAK_4104001+`

Only created when `gtdb_taxonomy` column in `catalogue.tsv` is non-empty.

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000291` | TaxonomyProcess | hasTarget → genome (`RAK_0001003`) or MAG (`RAK_0001004`) |
| `sio:SIO_000339` | TaxonomyProcess | isSpecifiedBy → `RAK_S000006` (GTDB-Tk 2.6.1) |
| `sio:SIO_000229` | TaxonomyProcess | hasOutput → taxonomy annotation (`RAK_0001022`) |
| `rdfs:label` | TaxAnnotation (`RAK_0001022`) | human-readable name, e.g. "GTDB classification of ISO_001" |
| `rak:RAK_2000210` | TaxAnnotation | hasGTDBClassification → full GTDB taxonomy string (xsd:string) |
| `sio:SIO_000232` | TaxAnnotation | isOutputOf → taxonomy process |

**Why `RAK_0001022 ← sio:SIO_001183` (statement)?** A taxonomy annotation is an informational entity (a record describing the genome's classification), not a quality of the organism. The previous parent `sio:SIO_000475` (biological quality) was looser. SIO statement is the most accurate semantic — the annotation IS a statement: "this genome is classified as X". Re-parented 2026-05-10.

### NCBI classification — direct rdf:type

NCBI taxids in this catalogue are **predicted by mapping GTDB classifications to closest-relative NCBI taxa** via majority vote on `bac120_metadata.tsv` r226 — not independently determined. Once novel taxids land (ENA RT #868419), genomes will be typed directly:

```turtle
rak:RAK_7200042  rdf:type             obo:NCBITaxon_1648923 .
rak:RAK_7200042  rak:RAK_2000211      "predicted via majority-vote mapping from GTDB classification using bac120_metadata.tsv r226" .
```

No process chain — NCBITaxon typing is a direct class assertion, with provenance captured via the `hasNCBITaxonSource` data property on the genome.

```turtle
rak:run_ISO001_R1
    rdf:type  rak:RAK_0001012 ;
    sio:SIO_000230  rak:dna_ISO001 ;              # hasInput → DNA extract
    sio:SIO_000229  rak:reads_ISO001_R1 .

rak:asmproc_ISO001_bin1
    rdf:type  rak:RAK_0001005 ;
    sio:SIO_000230  rak:reads_ISO001_R1 ;
    sio:SIO_000229  rak:genome_ISO001_bin1 ;
    sio:SIO_000339  rak:software_flye_2_9_5 .

rak:genome_ISO001_bin1
    rdf:type  rak:RAK_0001003 , obo:NCBITaxon_1648923 ;
    rak:RAK_2000203  "HQ" ;
    dc:description  "d__Bacteria;...;s__Bacillus paralicheniformis"@en ;
    sio:SIO_000232  rak:asmproc_ISO001_bin1 ;
    sio:SIO_000244  rak:cs_ISO001 .

rak:qcproc_ISO001_bin1
    rdf:type  rak:RAK_0001006 ;
    sio:SIO_000291  rak:genome_ISO001_bin1 ;
    sio:SIO_000339  rak:software_checkm2_1_0_2 , rak:software_busco_5_8_3 ;
    sio:SIO_000229  rak:qcval_ISO001_bin1_completeness ,
                    rak:qcval_ISO001_bin1_contamination ,
                    rak:qcval_ISO001_bin1_busco .

rak:genome_ISO001_bin1
    sio:SIO_000008  rak:cov_ISO001_bin1 .   # hasAttribute → coverage (direct)

rak:cov_ISO001_bin1
    rdf:type  rak:RAK_0001016 ;
    rak:RAK_2000206  "45.2"^^xsd:double ;
    sio:SIO_000011  rak:genome_ISO001_bin1 .

rak:qcval_ISO001_bin1_completeness
    rdf:type  rak:RAK_0001007 ;
    rak:RAK_2000200  "97.8"^^xsd:double ;
    sio:SIO_000221  obo:UO_0000187 ;
    sio:SIO_000232  rak:qcproc_ISO001_bin1 .
```

\newpage

# Module 4 — dRep Species Clusters

**Generator:** `05_generate_drep_clusters.py` |
**Inputs:** `results/drep/data_tables/Cdb.csv`, `Wdb.csv`

171 clusters at 95% ANI produced by dRep 3.6.2 from the **722 QC-passing catalogue genomes** (isolate assemblies `RAK_0001003` + MAGs `RAK_0001004`). Metagenome assemblies (`RAK_0001017`) are not clustered.

**IRI:** `rak:RAK_7500001+` aligned with the public ID. **Sort key:** representative genome filename (stable across runs given fixed input). **dc:identifier:** `SC_001` … `SC_171`. The dRep `secondary_cluster` value (e.g. `1_1`, `3_0`) is preserved as `dc:source` for traceability back to `Cdb.csv` / `Wdb.csv`.

Clusters are represented as **pure grouping entities** — no clustering process individual is created. dRep version and parameters are documented in the paper methods, not instantiated in the ABox; this avoids an artificial singleton process that would not fit the per-entity process pattern used elsewhere in the KG.

| Property | Value |
|----------|-------|
| `rdf:type` | `RAK_0001010` |
| `dc:identifier` | `SC_NNN` (e.g. `SC_001`) |
| `dc:source` | `"dRep secondary_cluster {primary}_{sub}"` (provenance) |
| `sio:SIO_000059` | hasMember → genome nodes |
| ← `rak:RAK_2000205` | isRepresentativeOf (on representative genome) |

```turtle
rak:RAK_7500001
    rdf:type        rak:RAK_0001010 ;
    rdfs:label      "species cluster SC_001"@en ;
    dc:identifier   "SC_001" ;
    dc:source       "dRep secondary_cluster 1_1" ;
    sio:SIO_000059  rak:RAK_7200042 , rak:RAK_7400107 .

rak:RAK_7200042  rak:RAK_2000205  rak:RAK_7500001 .   # representative genome
```

\newpage

# Module 5 — QC Measurement Pattern (SIO measurement pattern, four individuals)

**Generator:** `04_generate_assemblies.py` (`emit_qc_measurement` function) |
**Reference:** companion `docs/MEASUREMENT_PATTERN.md` (PI audit completed 2026-05-07)

CheckM2 completeness, BUSCO completeness, and CheckM2 contamination are reified using the **four-individual split** of SIO's measurement pattern, as in the companion graph (a measuring process generates a value for a quality of a target), distinct from the simpler `hasAttribute` shortcut used for coverage.

## The four roles per measurement

| Role | What it represents | Class hierarchy | IRI range |
|------|-------------------|-----------------|-----------|
| **Bearer** | The genome whose quality is measured | `RAK_0001003` (genome assembly) or `RAK_0001004` (MAG) | `RAK_7200001+` / `RAK_7400001+` |
| **Quality** | The dispositional property *of the genome* | sub of a PATO quality class | `RAK_5XXXXXX` (NEW) |
| **Value** | The *numeric record* produced by the measurement | sub of `sio:SIO_000070` | `RAK_4XXXXXX` |
| **Process** | The *act of measuring* (the QC run) | `RAK_0001006` subClassOf `sio:SIO_000667` AND `sio:SIO_001054` | `RAK_P505001+` |

The **quality is independent of the measurement**: the genome has *some* completeness even before CheckM2 runs (the quality is an attribute of the target, not of the measurement). The value is the *record* of one attempt to quantify it. CheckM2 and BUSCO produce *different quality individuals* on the same genome because they measure operationally different things (bacterial single-copy markers vs. universal single-copy orthologs).

## Quality TBox

| Quality class | Parent | Used for |
|---------------|--------|----------|
| `RAK_0001027` genome completeness quality | `obo:PATO_0001470` (ratio) | abstract parent class |
| `RAK_0001028` CheckM2 completeness quality | `RAK_0001027` | CheckM2 measurements (per genome) |
| `RAK_0001029` BUSCO completeness quality | `RAK_0001027` | BUSCO measurements (per genome) |
| `RAK_0001030` genome contamination quality | `obo:PATO_0015031` (contamination) | CheckM2 contamination measurements (per genome) |

Contamination is flat (no tool-specific subclass) because only CheckM2 currently measures it. Tool attribution is captured via the QC process's `isSpecifiedBy` edge to the software individual.

## Per-measurement triples (12 + 1 unit)

For one CheckM2 completeness measurement on genome `ISO_001`:

```turtle
# Class assertions (3)
rak:RAK_P505001  rdf:type  rak:RAK_0001006 .              # process is QC process
rak:RAK_5100001  rdf:type  rak:RAK_0001028 .              # quality is CheckM2 completeness quality
rak:RAK_4100001  rdf:type  rak:RAK_0001007 .              # value is CheckM2 completeness measurement value

# Bearer ↔ Quality (hasAttribute / isAttributeOf; bidirectional)
rak:RAK_7200042  sio:SIO_000008  rak:RAK_5100001 .        # bearer hasAttribute quality
rak:RAK_5100001  sio:SIO_000011  rak:RAK_7200042 .        # quality isAttributeOf bearer

# Quality ↔ Value (measurement-value pair; bidirectional)
rak:RAK_4100001  sio:SIO_000215  rak:RAK_5100001 .        # value isMeasurementValueOf quality (canonical direction)
rak:RAK_5100001  sio:SIO_000216  rak:RAK_4100001 .        # quality hasMeasurementValue value (inverse — must assert under ELK)

# Process ↔ Value (production; bidirectional)
rak:RAK_P505001  sio:SIO_000229  rak:RAK_4100001 .        # process hasOutput value
rak:RAK_4100001  sio:SIO_000232  rak:RAK_P505001 .        # value isOutputOf process

# Process → Bearer (1)
rak:RAK_P505001  sio:SIO_000291  rak:RAK_7200042 .        # process hasTarget bearer

# Numeric payload + unit on the VALUE only (2)
rak:RAK_4100001  rak:RAK_2000200  "97.8"^^xsd:double .    # hasCompleteness
rak:RAK_4100001  sio:SIO_000221   uo:UO_0000187 .         # hasUnit → percent

# Process specifiers (software, asserted once per process for all 3 measurements)
rak:RAK_P505001  sio:SIO_000339   rak:RAK_S000004 .       # isSpecifiedBy CheckM2
rak:RAK_P505001  sio:SIO_000339   rak:RAK_S000005 .       # isSpecifiedBy BUSCO
```

## Why bidirectional edges are asserted explicitly

ELK 0.4.3 (the project's deployment-gate reasoner) is OWL 2 EL — it has no inverse-property reasoning. Asserting `value isMeasurementValueOf quality` does **not** automatically give you `quality hasMeasurementValue value`. Both directions must appear in the data so SPARQL queries traversing either direction work without inference.

## Why `RAK_0001006` is multi-parent

`RAK_0001006 ← sio:SIO_000667, sio:SIO_001054`:
- `sio:SIO_000667` (software execution) carries the computational nature shared with the assembly, binning and taxonomy processes
- `sio:SIO_001054` (measuring) is required by the canonical measurement pattern; without it the property chain `hasMeasurementValue o isOutputOf o hasTarget subPropertyOf isAttributeOf` does not fire under ELK
- the companion's `RAK_0000070` (bioinformatic workflow) is not used as a parent: SIO defines a workflow as an information content entity, and SIO declares objects and processes disjoint

## Coverage uses a different (simpler) pattern

Mean depth of coverage (`RAK_0001016`) is *not* a measurement in the strict sense — it's a length-weighted statistic computed from per-position read counts. It uses the simpler direct `hasAttribute` pattern (no quality node, no measurement process), with parent `sio:SIO_001109` (mean). See Module 3.

## Counts

Adding the quality individuals contributes ~2,166 individuals to the ABox (722 genomes × 3 metrics) and ~6,498 new triples on top of the existing class assertions. This is the price of the rigorous pattern; the alternative is the looser `hasAttribute` shortcut, which loses the quality/value distinction.

\newpage

# Validation

The KG is validated by three complementary layers, each catching a distinct class of regression. All three are run as sbatch wrappers under `kg/validation/`.

## Layer 1 — Structural conformance (ShEx)

Shapes in `kg/shex/`: `sites_env_samples.shex`, `cultures.shex`, `dna_extraction.shex`, `sequencing.shex`, `assemblies.shex`, `drep_clusters.shex`, `study.shex` (7 modules).

Validated with Apache Jena~v4.10.0 (`ShexValidate.java` + companion-provided shex jars). Per-module shape maps are regenerated from the current TTL by `build_shape_maps.py`.

```bash
sbatch kg/validation/run_validation.sh
```

## Layer 2 — Logical consistency (ELK)

TBox + merged ABox checked with the ELK reasoner under OWL~2~EL, invoked via ROBOT~v1.9.10.

```bash
sbatch kg/validation/run_elk.sh
```

## Layer 3 — Cross-domain expressivity (SPARQL competency questions)

Six SPARQL queries in `kg/validation/competency_queries/*.rq` exercise the full provenance chain, the four-individual measurement pattern, the species-cluster membership graph, and the GTDB taxonomy strings. Each must return at least one row.

```bash
sbatch kg/validation/run_competency.sh
```

## Why three layers

ShEx catches *structural* regressions (missing predicates, cardinality violations). ELK catches *logical* regressions (disjoint class violations, unsatisfiable classes). Only the competency questions catch *semantic* regressions where the shape is permissive enough to accept a wrong edge target — for example, the 2026-05-13 detection of `SequencingRun hasInput CultureSample` (should have been `DNAExtract`), which both ShEx and ELK passed but CQ4 caught.

\newpage

# Comparison with Companion Paper KG

| Feature | Companion RAK KG | RAK-PR KG |
|---------|------------------|----------|
| Namespace | `rak:` | `rak:` (same) |
| Upper ontology | SIO | SIO (same) |
| Generator | Groovy + OWL API 5 | Python + rdflib |
| Provenance | Process chains + isDerivedFrom shortcut | Process chains + isDerivedFrom shortcut |
| Sites | 70 | 5 (companion IRIs reused directly; shared namespace, no owl:sameAs) |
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
  ?genome a rak:RAK_0001003 ;
          rak:RAK_2000203 ?tier ;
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
  ?asmproc a rak:RAK_0001005 ;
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
  ?rep rak:RAK_2000205 ?cluster .
  ?qp  sio:SIO_000291 ?rep .
  ?cv  a rak:RAK_0001007 ; rak:RAK_2000200 ?completeness ; sio:SIO_000232 ?qp .
  ?rep sio:SIO_000008 ?cov .
  ?cov a rak:RAK_0001016 ; rak:RAK_2000206 ?coverage .
}
ORDER BY DESC(?completeness)
```

\newpage

# Data Sources

<!-- AUTO-GEN:data-sources -->
| Entity | File | Key | Count | Notes |
|--------|------|-----|-------|-------|
| env_sample | `data/metadata/env_samples.tsv` | `sample_id` | 36 |  |
| isolation_culture (RAK_0001001) | `data/metadata/metadata_isolates.tsv` | `sample_name` | 131 |  |
| enrichment_culture (RAK_0001002) | `data/metadata/metadata_enrichments.tsv` | `sample_name` | 123 |  |
| isolation_culture (RAK_0001001) | `data/metadata/metadata_thermophilic.tsv` | `sample_name` | 72 |  |
| primary_assemblies | `data/metadata/ena_submission/assemblies.tsv` | `ASSEMBLYNAME` | 349 | ASSEMBLY_TYPE |
| mag (RAK_0001004) | `data/metadata/ena_submission/mags.tsv` | `genome_id` | 543 |  |
| catalogue | `catalogue.tsv` | `genome_id` | 722 | QC metrics join (checkm2_completeness, checkm2_contamination, busco_complete, quality_tier, gtdb_taxonomy) |
| mag (RAK_0001004) — provides NCBITaxon tax_id and future ENA biosample accessions | `data/metadata/ena_submission/binned_biosamples.tsv` | `sample_alias` |  |  |
| sequencing_run (RAK_0001012 or RAK_0001013) | `data/metadata/ena_submission/reads_runs.tsv` | `run_alias` | 349 |  |
| drep_cluster (RAK_0001010) | `results/drep/data_tables/Cdb.csv + Wdb.csv` | `genome` | 171 |  |
| dna_extraction | `data/metadata/DNA_extraction.tsv` | `extraction_id` | 342 |  |
<!-- END-AUTO-GEN:data-sources -->

\newpage

# Generation and Deposit

```bash
conda activate kg

python3 kg/01_generate_tbox.py
python3 kg/02_generate_sites_env_samples.py
python3 kg/03_generate_culture_samples.py
python3 kg/06_generate_dna_extraction.py   # writes dna_extract_map.tsv
python3 kg/04_generate_assemblies.py        # reads dna_extract_map.tsv
python3 kg/05_generate_drep_clusters.py

# Merge for Zenodo
cat kg/output/rakpr_tbox.ttl \
    kg/output/rakpr_sites_env_samples.ttl \
    kg/output/rakpr_cultures.ttl \
    kg/output/rakpr_dna_extraction.ttl \
    kg/output/rakpr_assemblies.ttl \
    kg/output/rakpr_drep_clusters.ttl > kg/output/rakpr_full.ttl
```

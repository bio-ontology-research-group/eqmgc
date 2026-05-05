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

Enrichment / bad-quality isolate (ASSEMBLY_TYPE = primary metagenome):
  ReadsDataset ←─ AssemblyProcess ─→ MetagenomeAssembly (RAK_0000217)
  MetagenomeAssembly ←─ BinningProcess ─→ MAG (RAK_0000204)
  MAG ←─ QCProcess ─→ QCValues
```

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

### Culture samples

| IRI | Label | Parent |
|-----|-------|--------|
| `RAK_0000200` | culture sample | `sio:SIO_001050` |
| `RAK_0000201` | isolation culture | `RAK_0000200` |
| `RAK_0000202` | enrichment culture | `RAK_0000200` |

### Genomes

| IRI | Label | Parent |
|-----|-------|--------|
| `RAK_0000203` | genome assembly | `sio:SIO_000089` |
| `RAK_0000204` | metagenome-assembled genome | `RAK_0000203` |
| `RAK_0000217` | metagenome assembly | `RAK_0000203` |

`RAK_0000217` is the primary/draft community assembly output before binning. It is a
subclass of `RAK_0000203` (shared assembly provenance properties) but is **not** a QC
target — only `RAK_0000203` direct instances (isolate assemblies) and `RAK_0000204`
(MAGs) receive QCProcess nodes.

### Processes

| IRI | Label | Parent |
|-----|-------|--------|
| `RAK_0000205` | genome assembly process | `RAK_0000070` |
| `RAK_0000206` | genome quality assessment process | `RAK_0000070` |
| `RAK_0000211` | sequencing run | `RAK_0000070` |
| `RAK_0000212` | ONT sequencing run | `RAK_0000211` |
| `RAK_0000213` | PacBio sequencing run | `RAK_0000211` |
| `RAK_0000214` | cultivation process | `sio:SIO_000006` |
| `RAK_0000218` | binning process | `RAK_0000070` |

### Datasets and measurements

| IRI | Label | Parent |
|-----|-------|--------|
| `RAK_0000215` | reads dataset | `sio:SIO_000089` |
| `RAK_0000207` | genome completeness measurement value | `sio:SIO_000070` |
| `RAK_0000208` | genome contamination measurement value | `sio:SIO_000070` |
| `RAK_0000209` | BUSCO completeness measurement value | `sio:SIO_000070` |
| `RAK_0000216` | genome coverage measurement value | `sio:SIO_000070` |
| `RAK_0000210` | dRep species cluster | `sio:SIO_001096` |

`RAK_0000070` (bioinformatic workflow) and `RAK_0000002` (sampling site) are defined
in the companion paper TBox and reused here.

## Properties

### New EQMGC datatype properties

| IRI | Label | Domain | Range |
|-----|-------|--------|-------|
| `RAK_2000100` | hasCompleteness | `RAK_0000207` | `xsd:double` |
| `RAK_2000101` | hasContamination | `RAK_0000208` | `xsd:double` |
| `RAK_2000102` | hasBUSCOCompleteness | `RAK_0000209` | `xsd:double` |
| `RAK_2000103` | hasQualityTier | `RAK_0000203` | `xsd:string` |
| `RAK_2000106` | hasCoverage | `RAK_0000216` | `xsd:double` |

### New EQMGC object properties

| IRI | Label | Domain | Range |
|-----|-------|--------|-------|
| `RAK_2000104` | hasCultureMedium | `RAK_0000200` | MICRO term |
| `RAK_2000105` | isRepresentativeOf | `RAK_0000203` | `RAK_0000210` |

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
| `SIO_000008` | hasAttribute | Sample/site → ENVO node or GeoSPARQL Point |

## Software specification individuals

One individual per tool version, linked from process nodes via `sio:SIO_000339`.

| IRI | Label | Process |
|-----|-------|---------|
| `rak:software_flye_2_9_5` | Flye 2.9.5 | AssemblyProcess (ONT) |
| `rak:software_hifiasm_0_25_0` | hifiasm 0.25.0 | AssemblyProcess (PacBio) |
| `rak:software_metabat2_2_15_0` | MetaBat2 2.15.0 | CultivationProcess (MAG bins) |
| `rak:software_checkm2_1_0_2` | CheckM2 1.0.2 | QCProcess |
| `rak:software_busco_5_8_3` | BUSCO 5.8.3 | QCProcess |
| `rak:software_gtdbtk_2_6_1` | GTDB-Tk 2.6.1 (GTDB r226) | QCProcess (taxonomy) |
| `rak:software_drep_3_6_2` | dRep 3.6.2 | dRep cluster module |

\newpage

# Module Architecture

| Module | Generator | Output | Contents |
|--------|-----------|--------|----------|
| TBox | `01_generate_tbox.py` | `eqmgc_tbox.ttl` | Classes, properties, software individuals |
| Sites + Env Samples | `02_generate_sites_env_samples.py` | `eqmgc_sites_env_samples.ttl` | 5 sites, 36 env samples |
| Culture Samples | `03_generate_culture_samples.py` | `eqmgc_cultures.ttl` | 326 cultures |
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

All 5 sites are modeled in both the EQMGC and companion RAK KG.
`owl:sameAs` declarations link EQMGC slug IRIs to companion paper `RAK_1xxxxxx` IRIs.

| Site | Description | Collection |
|------|-------------|-----------|
| 41 | Saline pan | March 2023 |
| 59 | Desert oasis | March 2023 |
| 60 | Desert oasis with pond and biofilm | March 2023 |
| 50 | Campground (thermophilic isolates) | October 2025 |
| 52 | Campground (thermophilic isolates) | October 2025 |

**IRI pattern:** `rak:site_{n}` | **Location IRI:** `rak:loc_site_{n}`

```turtle
rak:site_41  rdf:type  owl:NamedIndividual , rak:RAK_0000002 ;
             rdfs:label  "EQMGC sampling site 41"@en ;
             sio:SIO_000008  rak:loc_site_41 ;
             owl:sameAs  rak:RAK_1xxxxxx .        # companion paper IRI — to be confirmed

rak:loc_site_41  rdf:type  sf:Point ;
                 geo:asWKT  "POINT(51.946106 20.539777)"^^geo:wktLiteral .
```

## Environmental Samples

36 samples. **IRI pattern:** `rak:es_{sample_id}`

| Property | Value |
|----------|-------|
| `rdf:type` | `sio:SIO_001050` |
| `dc:identifier` | sample_id; ENA accession (ERS...) |
| `sio:SIO_000244` | `rak:site_{n}` — isDerivedFrom |
| `sio:SIO_000008` | ENVO term nodes (broad/local/medium) |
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

**Cultivation process IRI:** `rak:cultproc_{sample_name}` |
**Culture sample IRI:** `rak:cs_{sample_name}`

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | CultivationProcess | hasInput → env sample |
| `sio:SIO_000229` | CultivationProcess | hasOutput → culture sample |
| `sio:SIO_000339` | CultivationProcess (MAG bins only) | isSpecifiedBy → `software_metabat2_2_15_0` |
| `rdf:type` | CultureSample | `RAK_0000201` or `RAK_0000202` |
| `rdf:type` | CultureSample | `obo:NCBITaxon_{id}` (when taxid available) |
| `dc:identifier` | CultureSample | sample_name; ERS accession |
| `sio:SIO_000232` | CultureSample | isOutputOf → cultproc |
| `sio:SIO_000244` | CultureSample | isDerivedFrom → env sample (shortcut) |
| `rak:RAK_2000104` | CultureSample | hasCultureMedium → MICRO node |
| `sio:SIO_000008` | CultureSample | hasAttribute → ENVO nodes |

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

**IRI:** `rak:run_{alias}` | **Reads dataset IRI:** `rak:reads_{alias}`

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
- IRI: `rak:genome_{sample_alias}` typed as `RAK_0000203`
- Assembly process IRI: `rak:asmproc_{ASSEMBLYNAME}`

**Metagenome / bad-quality isolate** (`ASSEMBLY_TYPE = "primary metagenome"`):
- Primary draft IRI: `rak:metasm_{ASSEMBLYNAME}` typed as `RAK_0000217`
- Assembly process IRI: `rak:asmproc_{ASSEMBLYNAME}`
- Binning process IRI: `rak:binproc_{ASSEMBLYNAME}` (`RAK_0000218`, MetaBat2 2.15.0)
- MAG IRI: `rak:genome_{genome_id}` typed as `RAK_0000204` (from `mags.tsv`)

| Property | On | Value |
|----------|----|-------|
| `sio:SIO_000230` | AssemblyProcess | hasInput → reads dataset(s) |
| `sio:SIO_000229` | AssemblyProcess | hasOutput → assembly (`RAK_0000203` or `RAK_0000217`) |
| `sio:SIO_000339` | AssemblyProcess | isSpecifiedBy → Flye 2.9.5 or hifiasm 0.25.0 |
| `sio:SIO_000230` | BinningProcess | hasInput → metagenome assembly (`RAK_0000217`) |
| `sio:SIO_000229` | BinningProcess | hasOutput → MAG(s) (`RAK_0000204`) |
| `sio:SIO_000339` | BinningProcess | isSpecifiedBy → MetaBat2 2.15.0 |
| `sio:SIO_000232` | Genome / MAG | isOutputOf → assembly or binning process |
| `sio:SIO_000244` | Genome / MAG | isDerivedFrom → culture sample (shortcut) |
| `rak:RAK_2000103` | Genome / MAG | hasQualityTier ("HQ"/"MQ"/"NC") |
| `dc:description` | Genome / MAG | GTDB taxonomy string |

## QC process

**IRI:** `rak:qcproc_{genome_id}` | **Value IRI:** `rak:qcval_{genome_id}_{metric}`

QCProcess targets `RAK_0000203` (isolate assembly) or `RAK_0000204` (MAG) only.
Metagenome assemblies (`RAK_0000217`) are not QC targets.

| Property | Value |
|----------|-------|
| `sio:SIO_000291` | hasTarget → genome (`RAK_0000203`) or MAG (`RAK_0000204`) |
| `sio:SIO_000229` | hasOutput → QC value nodes |
| `sio:SIO_000339` | isSpecifiedBy → `software_checkm2_1_0_2`, `software_busco_5_8_3` |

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

171 clusters at 95% ANI (dRep 3.6.2). **IRI:** `rak:cluster_{id}`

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

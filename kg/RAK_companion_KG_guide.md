---
title: "Rub' al Khali Knowledge Base"
subtitle: "A Comprehensive Guide — Classes, Properties, Patterns, and Module Architecture"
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
toc-depth: 3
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
  - \fancyhead[L]{\small\textit{Rub' al Khali Knowledge Base — Comprehensive Guide}}
  - \fancyhead[R]{\small\thepage}
  - \fancyfoot[C]{\small Desert Metagenomics Lab · KAUST · 2026}
  - \renewcommand{\headrulewidth}{0.4pt}
  - \renewcommand{\footrulewidth}{0.4pt}
  - \usepackage{mdframed}
  - \newmdenv[linecolor=teal,linewidth=1.5pt,backgroundcolor=teal!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{keybox}
  - \newmdenv[linecolor=orange!70!black,linewidth=1.5pt,backgroundcolor=orange!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{warnbox}
  - \newmdenv[linecolor=gray!60,linewidth=1pt,backgroundcolor=gray!5,innerleftmargin=10pt,innerrightmargin=10pt,innertopmargin=8pt,innerbottommargin=8pt]{notebox}
---

\newpage

> **Verification status:** Class IRIs and SIO parent IDs were verified from:
> - `/ibex/scratch/projects/c2014/alelopezv/empty-quarter/scripts/rdf/update_rubalkhali_ontology.groovy` (TBox)
> - `data/processed/semantics/ontology/SCHEMA.md` and `shex/sra.shex` (RAK_0000065/0066, RAK_2000025)
> - `scripts/rdf/generate_taxonomy_abox.groovy` (RAK_2000025)
>
> Classes still marked *(unverified)* (`RAK_0000074–0078`) are used in ABox scripts but
> have no `subClassOf` axiom in any script and no label in the Groovy TBox source.

# Overview

The **Rub' al Khali Knowledge Base (RAK KB)** is a formal OWL 2 knowledge graph
describing the environmental microbiome of the Empty Quarter desert (Saudi Arabia).
It integrates heterogeneous data collected across five field expeditions (2021–2023):
sampling sites, soil and plant samples, DNA extractions, 16S amplicon sequencing,
X-ray fluorescence (XRF) measurements, climate records, and microbial taxonomy profiles.

## Key Statistics

| Metric | Value |
|--------|-------|
| Total triples | 65.4 million |
| Asserted triples | 36.7 million |
| Materialized (OWL-Horst inference) | 28.7 million |
| Domain-specific OWL classes | 302 |
| Object properties | 4 (RAK-defined) + many SIO |
| Datatype properties | 18 (RAK-defined) + SIO |
| Sampling sites modeled | 70 |
| Samples | 2,535 |
| Expeditions covered | 5 (Trips 1–5; Trips 1,2,3,5 have amplicon/WGS data) |

## Public Access

| Resource | URL |
|----------|-----|
| SPARQL endpoint | `https://rubalkhali.science/sparql` |
| Web interface | `https://rubalkhali.science/` |
| Source code | `https://github.com/bio-ontology-research-group/empty-quarter` |

## Technical Stack

| Component | Technology |
|-----------|------------|
| Ontology language | OWL 2 DL |
| TBox/ABox separation | Yes (rubalkhali.owl + per-module ABox files) |
| RDF generator | Groovy + OWL API 5 (most modules) |
| Python generators | rdflib (site metadata, climate) |
| Triple store | OpenLink Virtuoso |
| Inference | OWL-Horst materialization |
| Shape validation | ShEx (Apache Jena 4.10.0) |
| Reasoner (TBox check) | ELK (OWL 2 EL profile) |
| Upper ontology | SIO (Semanticscience Integrated Ontology) |

\newpage

# Namespaces and Prefixes

All RAK-defined terms use a single namespace. External vocabulary terms are
imported as full URIs.

| Prefix | URI | Purpose |
|--------|-----|---------|
| `rak:` | `https://rubalkhali.science/kb/` | All domain-specific classes and properties |
| `sio:` | `http://semanticscience.org/resource/` | SIO upper ontology (processes, samples, measurements) |
| `obo:` | `http://purl.obolibrary.org/obo/` | OBO ontologies base |
| `envo:` | `http://purl.obolibrary.org/obo/ENVO_` | Environment Ontology (biomes, features, materials) |
| `pato:` | `http://purl.obolibrary.org/obo/PATO_` | Phenotype and Trait Ontology (qualities) |
| `uo:` | `http://purl.obolibrary.org/obo/UO_` | Units of measurement |
| `geo:` | `http://www.opengis.net/ont/geosparql#` | GeoSPARQL (spatial features) |
| `sf:` | `http://www.opengis.net/ont/sf#` | Simple Features (Point, Polygon) |
| `ncbitaxon:` | `http://purl.obolibrary.org/obo/NCBITaxon_` | NCBI Taxonomy |
| `chebi:` | `http://purl.obolibrary.org/obo/CHEBI_` | Chemical Entities of Biological Interest (XRF analytes) |
| `dcterms:` | `http://purl.org/dc/terms/` | Dublin Core Terms |
| `dc:` | `http://purl.org/dc/elements/1.1/` | Dublin Core Elements |
| `rdfs:` | `http://www.w3.org/2000/01/rdf-schema#` | RDFS |
| `owl:` | `http://www.w3.org/2002/07/owl#` | OWL 2 |
| `xsd:` | `http://www.w3.org/2001/XMLSchema#` | XML Schema Datatypes |

\begin{keybox}
\textbf{IRI ranges:} RAK classes use \texttt{RAK\_0000001}--\texttt{RAK\_0000099} (with gaps).
Individuals use prefixed ranges: \texttt{RAK\_1xxxxxx} (sites), \texttt{RAK\_6xxxxxx} (samples/extracts/libraries),
\texttt{RAK\_7xxxxxx} (collections/FASTQs/datasets), \texttt{RAK\_Pxxxxxx} (processes),
\texttt{RAK\_4xxxxxx} (quantities), \texttt{RAK\_Axxxxxx} (agents), \texttt{RAK\_Dxxxxxx} (devices),
\texttt{RAK\_Exxxxxx} (studies), \texttt{RAK\_Lxxxxxx} (protocols), \texttt{RAK\_Fxxxxxx/Rxxxxxx} (primers).
\end{keybox}

\newpage

# TBox — Class Hierarchy

All RAK domain classes are defined in `rubalkhali.owl`. Classes reuse SIO and OBO
as parent classes, placing RAK-specific nodes within a global, interoperable hierarchy.

## Sampling Infrastructure

| IRI | Label | Parent | Description |
|-----|-------|--------|-------------|
| `RAK_0000002` | sampling site | `sio:SIO_000019` (site) | A geographic location where samples were collected |
| `RAK_0000024` | sampling process | `sio:SIO_000006` (process) | Activity of physically collecting samples at a site |

## Sample Types

All sample types inherit from `sio:SIO_001050` (sample).

| IRI | Label | Parent | Description |
|-----|-------|--------|-------------|
| `RAK_0000020` | surface soil sample | `sio:SIO_001050` (sample) | 0–5 cm soil layer |
| `RAK_0000021` | deep soil sample | `sio:SIO_001050` (sample) | > 5 cm soil layer |
| `RAK_0000022` | rhizosphere sample | `sio:SIO_001050` (sample) | Soil associated with plant roots |
| `RAK_0000023` | plant matter sample | `sio:SIO_001050` (sample) | Plant tissue (shoots, roots) |

## DNA Processing

| IRI | Label | Parent | Description |
|-----|-------|--------|-------------|
| `RAK_0000040` | DNA extract | `sio:SIO_001173` | Product of DNA extraction from a soil/plant sample |
| `RAK_0000041` | DNA concentration measurement process | `sio:SIO_001054` (measuring) | Nanodrop quantification process |
| `RAK_0000042` | Nanodrop device | `sio:SIO_001236` (instrument) | Spectrophotometer instrument |
| `RAK_0000050` | DNA extraction kit | `sio:SIO_010462` | Abstract parent for extraction kits |
| `RAK_0000051` | PowerSoil DNA Extraction Kit | `rak:RAK_0000050` | Qiagen PowerSoil extraction reagent kit |
| `RAK_0000052` | PowerSoil Pro DNA Extraction Kit | `rak:RAK_0000050` | Qiagen PowerSoil Pro extraction reagent kit |

## Sequencing Infrastructure

| IRI | Label | Parent | Description |
|-----|-------|--------|-------------|
| `RAK_0000060` | 16S Amplicon Library | `rak:RAK_0000040` (DNA extract) | 16S PCR amplicon library |
| `RAK_0000061` | Forward 16S Primer | `sio:SIO_010093` (primer) | PCR forward primer (515F) |
| `RAK_0000062` | Reverse 16S Primer | `sio:SIO_010093` (primer) | PCR reverse primer (806R) |
| `RAK_0000063` | FASTQ Dataset | `sio:SIO_000089` (dataset) | Raw sequencing read file |
| `RAK_0000064` | Sequence Read | `sio:SIO_000069` | Individual sequence read |
| `RAK_0000065` | library preparation process | `sio:SIO_000994` (experiment) | PCR amplification and library prep |
| `RAK_0000066` | sequencing process | `sio:SIO_000994` (experiment) | Illumina sequencing run |

## Bioinformatics and Taxonomy

| IRI | Label | Parent | Description |
|-----|-------|--------|-------------|
| `RAK_0000070` | bioinformatic workflow | `sio:SIO_000127` | Abstract parent for computational processes |
| `RAK_0000071` | 16S amplicon processing workflow | `rak:RAK_0000070` | QIIME2 / DADA2 workflow |
| `RAK_0000072` | taxon relative abundance quality | `sio:SIO_000651` | Abstract quality of relative abundance |
| `RAK_0000073` | relative abundance measurement value | `sio:SIO_000070` (measurement value) | Numeric relative abundance instance |
| `RAK_0000074` | absolute abundance dataset | *(unverified — not in Groovy TBox source)* | Per-sample absolute count table |
| `RAK_0000075` | relative abundance dataset | *(unverified — not in Groovy TBox source)* | Per-sample relative frequency table |
| `RAK_0000076` | absolute abundance value | *(unverified — not in Groovy TBox source)* | Numeric read-count instance |
| `RAK_0000078` | absolute abundance quality | *(unverified — not in Groovy TBox source)* | Abstract quality of absolute abundance |

\newpage

# TBox — Properties

## RAK-Defined Object Properties

Domain/range are not explicitly declared in the TBox; only sub-property chains are asserted.

| IRI | Label | Parent prop | Used In |
|-----|-------|-------------|---------|
| `RAK_2000001` | has biome | — | Sites module |
| `RAK_2000002` | has environmental feature | — | Sites module |
| `RAK_2000014` | uses DNA extraction kit | `sio:SIO_000132` (has participant) | DNA module |
| `RAK_2000016` | uses primer | `sio:SIO_000132` (has participant) | SRA module |
| `RAK_2000018` | uses forward primer | `rak:RAK_2000016` | SRA module |
| `RAK_2000019` | uses reverse primer | `rak:RAK_2000016` | SRA module |

## RAK-Defined Datatype Properties

Parent datatype property noted in parentheses where defined in TBox source.

| IRI | Label | Note |
|-----|-------|------|
| `RAK_2000003` | has temperature value | |
| `RAK_2000004` | has pressure value | |
| `RAK_2000005` | has humidity value | |
| `RAK_2000006` | has time value | |
| `RAK_2000007` | has annual mean temperature value | |
| `RAK_2000008` | has annual total precipitation value | |
| `RAK_2000009` | has annual total rain value | |
| `RAK_2000010` | has start time value | |
| `RAK_2000011` | has end time value | |
| `RAK_2000012` | has concentration value | |
| `RAK_2000013` | has concentration error | |
| `RAK_2000015` | has DNA concentration | sub-property of `sio:SIO_000300` |
| `RAK_2000017` | has sequence value | sub-property of `sio:SIO_000300` |
| `RAK_2000020` | has relative abundance value | sub-property of `sio:SIO_000070` |
| `RAK_2000021` | has monthly mean temperature value | *(guide previously mislabeled as "hasAbsoluteAbundanceValue")* |
| `RAK_2000022` | has monthly total precipitation value | |
| `RAK_2000023` | has monthly total rain value | |
| `RAK_2000024` | has monthly mean humidity value | |
| `RAK_2000025` | has lineage string | sub-property of `sio:SIO_000300`; confirmed from `generate_taxonomy_abox.groovy` |

## SIO Properties Used (Core)

These SIO properties are not redefined — they are used directly by their URIs.

| SIO ID | Label | Key uses in RAK |
|--------|-------|-----------------|
| `SIO_000229` | hasOutput | Process → output artifact |
| `SIO_000230` | hasInput | Process → input material |
| `SIO_000232` | isOutputOf | Quantity/artifact ← process |
| `SIO_000244` | isDerivedFrom | Sample → site (direct provenance) |
| `SIO_000059` | hasMember | Collection → individual replicate |
| `SIO_000068` | isPartOf | Process → study/visit |
| `SIO_000291` | hasTarget | Process → the entity being acted upon |
| `SIO_000339` | isSpecifiedBy | Process → protocol |
| `SIO_000008` | hasAttribute | Individual → quality/location |
| `SIO_000011` | isAttributeOf | Measurement value → target entity |
| `SIO_000139` | hasAgent | Process → person or device |
| `SIO_000221` | hasUnit | Quantity → unit |
| `SIO_000214` | hasMeasurementValue | Quality → measurement value |
| `SIO_000215` | isMeasurementValueOf | Value → quality |
| `SIO_000300` | has value | Literal numeric or string value |

\newpage

# External Vocabularies

## SIO — Semanticscience Integrated Ontology

SIO is the upper-level ontology providing abstract classes for processes, entities,
attributes, and relationships. All RAK classes are subclasses of SIO classes.

| SIO term | Label | Role in RAK |
|----------|-------|-------------|
| `SIO_000006` | process | Parent for `RAK_0000024` (sampling), `RAK_0000025` (XRF measuring), and other processes |
| `SIO_000019` | site | Parent for `RAK_0000002` (sampling site) |
| `SIO_000026` | quality | Parent for `RAK_0000001` (site quality) |
| `SIO_000069` | sequence | Parent for `RAK_0000064` (sequence read) |
| `SIO_000070` | measurement value | Parent for `RAK_0000073` (relative abundance value) and all numeric measurement values |
| `SIO_000089` | dataset | Parent for `RAK_0000063` (FASTQ dataset) |
| `SIO_000127` | software | Parent for `RAK_0000070` (bioinformatic workflow) |
| `SIO_000620` | group | Parent for `RAK_0000016` (Rub al-Khali Expedition Team) |
| `SIO_000651` | quality | Parent for `RAK_0000072` (taxon relative abundance quality) |
| `SIO_001050` | sample | Parent for `RAK_0000020–0023` (soil and plant sample types) |
| `SIO_001054` | measuring process | Parent for `RAK_0000041` (DNA concentration meas.), `RAK_0000008–009`, `RAK_0000025`, `RAK_0000034` |
| `SIO_001173` | nucleic acid extract | Parent for `RAK_0000040` (DNA extract) |
| `SIO_001236` | instrument | Parent for `RAK_0000042` (Nanodrop), `RAK_0000004` (barometer), `RAK_0000005` (thermometer) |
| `SIO_001418` | replicate | Used in ABox as individual type for sample replicates (not a TBox parent) |
| `SIO_001419` | collection of replicates | Used in ABox to group replicates from one site/trip/type |
| `SIO_010093` | primer | Parent for `RAK_0000061` (fwd primer) and `RAK_0000062` (rev primer) |
| `SIO_010462` | reagent | Parent for `RAK_0000050` (DNA extraction kit) |
| `SIO_001080` | study | BioProject-level node |
| `SIO_000012` | organization | Sequencing center (Corelabs) |
| `SIO_000498` | person | DNA extractor (Marwa Abdelhakim) |
| `SIO_000994` | experiment | DNA extraction process |
| `SIO_001043` | experimental protocol | Describes extraction/library prep methods |
| `SIO_000616` | collection | Base for organism collections in abundance model |

## ENVO — Environment Ontology

ENVO terms annotate sampling sites with their biome, environmental feature, and
environmental material. Used via `RAK_2000001` (hasBiome) and `RAK_2000002` (hasEnvFeature).

| ENVO term | Label | Context |
|-----------|-------|---------|
| `ENVO_01000179` | desert biome | Dominant biome at all RAK sites |
| `ENVO_00000192` | sandy desert | Used for the Rub' al Khali region |
| `ENVO_00002007` | sand dune | Common site feature |
| `ENVO_00005774` | sabkha | Salt flat environment |
| `ENVO_01000219` | hyperarid desert biome | Some sites |

ENVO terms are stored as class restrictions on site individuals:
`rak:site_X rdf:type (hasBiome some ENVO_01000179)`

## PATO — Phenotype and Trait Ontology

Used for quality classes in environmental and laboratory measurements.

| PATO term | Label | Used for |
|-----------|-------|---------|
| `PATO_0000146` | temperature | Site/visit temperature measurement |
| `PATO_0001025` | pressure | Atmospheric pressure measurement |
| `PATO_0015009` | humidity | Relative humidity |
| `PATO_0000033` | concentration | DNA concentration quality |
| `PATO_0000122` | length | Fragment length of amplicon |
| `PATO_0001470` | proportion | Parent of relative abundance quality |
| `PATO_0000070` | amount | Parent of absolute abundance quality |

## UO — Units of Measurement Ontology

| UO term | Label | Used for |
|---------|-------|---------|
| `UO_0000027` | degree Celsius | Temperature |
| `UO_0000110` | pascal | Pressure |
| `UO_0000187` | percent | Humidity, abundance |
| `UO_0000244` | base pair | Fragment length |
| `UO_0000275` | nanogram per microliter | DNA concentration |

## GeoSPARQL

| Term | Usage |
|------|-------|
| `geo:asWKT` | WKT literal for site coordinates (annotation property) |
| `geo:wktLiteral` | Datatype for WKT strings |
| `sf:Point` | Class for GeoSPARQL Point individuals |
| `wgs84:alt` | Altitude (decimal meters) |

WKT format used: `POINT(longitude latitude altitude)` — longitude first.

## NCBI Taxonomy

Taxon individuals in the abundance module are typed as restrictions over
`NCBITaxon_XXXXXXX` classes, enabling reasoning over taxonomic hierarchies.

```
rak:collection_NCBITaxon_1906742_11PRr1 rdf:type
    (sio:SIO_000616 and (sio:SIO_000028 only NCBITaxon_1906742))
```

\newpage

# Module Architecture

The RAK KB is divided into a TBox (schema) and multiple ABox (data) modules.
The TBox is defined in a single OWL file; each ABox module is generated independently
and saved as a separate OWL file. Modules chain together through shared individual IRIs.

## Module Dependency Graph

```
           [rubalkhali.owl] ← TBox (classes + properties)
                   |
        ┌──────────┼──────────────────────────┐
        │          │                          │
   [sites.owl]  [measurements.owl]         (XRF)
        │          │
   [samples.owl]───┘
        │
   [dna.owl]
        │
   [sra.owl]
        │
   [taxonomy_abox.ttl]
```

## Module Summary

| Module File | Generator | Individuals | Description |
|-------------|-----------|-------------|-------------|
| `rubalkhali.owl` | hand-crafted / Protégé | classes + properties | TBox only |
| `rubalkhali_sites.owl` | `generate_site_ontology.groovy` | 70 sites + 1 region | GeoSPARQL coordinates, ENVO biome/feature annotations |
| `rubalkhali_measurements.owl` | `generate_measurements_abox.groovy` | visits + measurements | Site visits per trip; temperature, pressure, humidity |
| `rubalkhali_samples.owl` | `generate_samples_abox.groovy` | ~500 samples | Soil and plant replicates grouped in collections |
| `rubalkhali_dna.owl` | `generate_dna_abox.groovy` | DNA extracts + measurements | DNA extraction processes and concentration data |
| `rubalkhali_sra.owl` | `generate_sra_abox.groovy` | libraries + runs | Library prep chains and ENA/SRA linked FASTQs |
| `rubalkhali_taxonomy_abox.ttl` | `generate_taxonomy_abox.groovy` | millions | 16S taxa absolute and relative abundance per sample |
| `rubalkhali_xrf.owl` | `generate_xrf_abox.groovy` | 6,674 XRF measurements | Element concentrations from X-ray fluorescence; analytes typed as ChEBI chemical entities |
| `rubalkhali_qc.owl` | `generate_qc_abox.groovy` | DNA quality metrics | GC content and fragment length measurements on DNA extracts |

\newpage

# Module 1 — Sampling Sites (`rubalkhali_sites.owl`)

## What is modeled

Each of 64 sampling sites is a named individual of class `RAK_0000002` (sampling site).
Sites are annotated with GeoSPARQL coordinates (longitude, latitude, altitude) and
linked to ENVO biome and environmental feature classes via class restrictions.

The entire Rub' al Khali region is modeled as a separate individual typed as
`ENVO_00000192` (sandy desert) with a polygon WKT boundary.

## IRI Pattern

```
rak:RAK_1000001  (Site 1)
rak:RAK_1000002  (Site 2)
...
rak:RAK_1999999  (Rub' al Khali region polygon)
```

## Core Triples Pattern

```turtle
rak:RAK_1000005  rdf:type  owl:NamedIndividual ,
                            rak:RAK_0000002 ;           # sampling site
                 rdfs:label "Site 5" ;
                 dcterms:description "Sampling site at 20.5, 51.9. Biome: sand dune." ;
                 geo:asWKT "POINT(51.946106 20.539777 103.2)"^^geo:wktLiteral ;
                 wgs84:alt  103.2^^xsd:double ;
                 rdf:type  (rak:RAK_2000001 some obo:ENVO_00002007) ;  # hasBiome some sand dune
                 rdf:type  (rak:RAK_2000002 some obo:ENVO_01000179) .  # hasEnvFeature some desert biome
```

\begin{keybox}
\textbf{ENVO annotations as class restrictions:} Sites are not linked to ENVO individuals —
they are assigned anonymous class restrictions (\texttt{someValuesFrom}). This allows
reasoning: any reasoner can infer that a site with \texttt{hasBiome some ENVO\_00002007}
is a member of ``things that have a sand dune biome''.
\end{keybox}

## Data Sources

- Input: `data/metadata/samplesheets/trip1.tsv`, `trip2.tsv`, `trip3.tsv`, `trip5.tsv`
- Input: `data/metadata/site_altitudes.tsv`
- Input: `config/codes/biome_codes.yml` (biome/feature string → ENVO ID mapping)
- Output: `data/processed/ontology/rubalkhali_sites.owl`

\newpage

# Module 2 — Environmental Samples (`rubalkhali_samples.owl`)

## What is modeled

Each field collection event produces a group of **replicate samples** from one
site, one compartment (surface/deep/rhizosphere/plant), and one trip.
The RAK KB models this three-level structure:

```
SamplingProcess → hasOutput → CollectionOfReplicates → hasMember → Sample
SamplingProcess → hasTarget → Site
SamplingProcess → isPartOf  → FieldVisit
Sample          → isDerivedFrom → Site   (shortcut provenance link)
```

## Class Usage

| Class | IRI | Role |
|-------|-----|------|
| Sampling process | `RAK_0000024` | The act of collecting at a site on a trip |
| Collection of replicates | `SIO_001419` | Groups 3–5 replicates from one event (ABox individual type) |
| Replicate | `SIO_001418` | A single physical sample (ABox individual type; not TBox parent of RAK samples) |
| Surface soil | `RAK_0000020` | Type assertion on surface replicates (subclass of SIO_001050) |
| Deep soil | `RAK_0000021` | Type assertion on deep replicates (subclass of SIO_001050) |
| Rhizosphere soil | `RAK_0000022` | Type assertion on rhizosphere replicates (subclass of SIO_001050) |
| Plant matter | `RAK_0000023` | Type assertion on plant replicates (subclass of SIO_001050) |

## IRI Patterns

```
rak:RAK_6000001  (first sample replicate)
rak:RAK_7000001  (first collection of replicates)
rak:RAK_P100001  (first sampling process)
```

## Core Triples Pattern

```turtle
# Sampling process
rak:RAK_P100005  rdf:type  rak:RAK_0000024 ;    # sampling process
                 rdfs:label "Sampling process for surface soil at Site 5 (Trip1)" ;
                 sio:SIO_000291  rak:RAK_1000005 ;  # hasTarget → Site 5
                 sio:SIO_000068  rak:RAK_M000001 .  # isPartOf → Visit to Site 5 (Trip1)

# Collection of replicates
rak:RAK_7000012  rdf:type  sio:SIO_001419 ;     # collection of replicates
                 rdfs:label "Collection of surface replicates from Site 5 (Trip1)" ;
                 sio:SIO_000232  rak:RAK_P100005 ;  # isOutputOf → sampling process
                 sio:SIO_000059  rak:RAK_6000031 ,  # hasMember → rep 1
                                 rak:RAK_6000032 ,  # hasMember → rep 2
                                 rak:RAK_6000033 .  # hasMember → rep 3

# Sample replicate
rak:RAK_6000031  rdf:type  sio:SIO_001418 ,     # replicate
                            rak:RAK_0000020 ;   # surface soil sample
                 rdfs:label "Sample 5PR1r1 (Rep 1) - surface soil from Site 5 (Trip1)" ;
                 dc:identifier  "5PR1r1" ;
                 sio:SIO_000244  rak:RAK_1000005 .  # isDerivedFrom → Site 5
```

## Data Sources

- Input: `data/metadata/samples/Sample_Mastersheet.xlsx` (sheets per trip)
- Input: `data/metadata/samples/plants.tsv`
- Input: `data/processed/ontology/rubalkhali_sites.owl` (to resolve site IRIs)
- Input: `data/processed/ontology/rubalkhali_measurements.owl` (to resolve visit IRIs)
- Output: `data/processed/ontology/rubalkhali_samples.owl`

\newpage

# Module 3 — Environmental Measurements (`rubalkhali_measurements.owl`)

## What is modeled

Site visit events (one per trip per site) and environmental measurements
recorded at each visit: temperature, atmospheric pressure, and relative humidity.

The **SIO Measurement Pattern** is applied:

```
MeasurementProcess → hasAgent  → Device
MeasurementProcess → hasTarget → Location (sf:Point)
MeasurementProcess → hasOutput → Quantity (sio:SIO_000052)
Quantity           → hasValue  → xsd:double literal
Quantity           → hasUnit   → UO term
Quantity           → isMeasurementValueOf → Quality (PATO term)
Quality            → isAttributeOf → Location
```

## SIO Measurement Pattern — Humidity Example

```turtle
rak:humidity_meas_site11  rdf:type  sio:SIO_000006 ;   # measurement process
    rdfs:label "Humidity measurement process at site 11" ;
    sio:SIO_000139  rak:RAK_D000001 ;   # hasAgent → hygrometer device
    sio:SIO_000291  rak:RAK_M000011 ;   # hasTarget → visit location
    sio:SIO_000229  rak:humidity_qty_site11 ;  # hasOutput → quantity

rak:humidity_quality_site11  rdf:type  obo:PATO_0015009 ;  # humidity
    rdfs:label "Humidity quality at site 11" .

rak:humidity_qty_site11  rdf:type  sio:SIO_000052 ;  # quantity
    sio:SIO_000300  "37.5"^^xsd:double ;    # has value
    sio:SIO_000221  obo:UO_0000187 ;        # hasUnit → percent
    sio:SIO_000232  rak:humidity_meas_site11 ; # isOutputOf
    sio:SIO_000215  rak:humidity_quality_site11 ; # isMeasurementValueOf
    sio:SIO_000011  rak:RAK_M000011 .       # isAttributeOf → location
```

## Measurement Types Summary

| Measurement | PATO Quality | UO Unit | Target |
|-------------|-------------|---------|--------|
| Temperature | `PATO_0000146` | `UO_0000027` (°C) | GeoSPARQL Point |
| Pressure | `PATO_0001025` | `UO_0000110` (Pa) | GeoSPARQL Point |
| Humidity | `PATO_0015009` | `UO_0000187` (%) | GeoSPARQL Point |

\newpage

# Module 4 — DNA Extraction (`rubalkhali_dna.owl`)

## What is modeled

For each sample that was sequenced, the following chain is modeled:

```
DNAExtractionProcess → hasInput  → SoilSample (RAK_6xxxxxx)
DNAExtractionProcess → hasOutput → DNAExtract (RAK_0000040)
DNAExtractionProcess → hasAgent  → Person (Marwa Abdelhakim)
DNAExtractionProcess → isSpecifiedBy → Protocol
DNAExtractionProcess → usesDNAExtractionKit → KitInstance

ConcentrationMeasurement → hasTarget → DNAExtract
ConcentrationMeasurement → hasAgent  → Nanodrop
ConcentrationMeasurement → hasOutput → Quantity (PATO_0000033, concentration)
Quantity → hasDNAConcentration (RAK_2000015) → xsd:double (ng/μL)
Quantity → hasUnit → UO_0000275
```

## Class Usage

| Class | IRI | Role |
|-------|-----|------|
| DNA extract | `RAK_0000040` | Product of extraction |
| Experiment | `SIO_000994` | DNA extraction process |
| DNA concentration meas. | `RAK_0000041` | Nanodrop quantification |
| Nanodrop device | `RAK_0000042` | Instrument |
| PowerSoil kit | `RAK_0000051` | Extraction reagent kit |
| PowerSoil Pro kit | `RAK_0000052` | Extraction reagent kit |
| Concentration quality | `PATO_0000033` | Quality class for concentration |
| Protocol | `SIO_001043` | Extraction protocol |

## Core Triples Pattern

```turtle
# DNA Extraction Process
rak:RAK_P200005  rdf:type  sio:SIO_000994 ;   # experiment
    rdfs:label "DNA extraction process for sample 5PR1r1" ;
    sio:SIO_000230  rak:RAK_6000031 ;    # hasInput → soil sample
    sio:SIO_000229  rak:RAK_6800001 ;    # hasOutput → DNA extract
    sio:SIO_000139  rak:RAK_A000006 ;    # hasAgent → Marwa Abdelhakim
    sio:SIO_000339  rak:DNA_ext_powersoil ;  # isSpecifiedBy → protocol
    rak:RAK_2000014 rak:RAK_D000004 .    # usesDNAExtractionKit → PowerSoil

# DNA Extract
rak:RAK_6800001  rdf:type  rak:RAK_0000040 ;  # DNA extract
    rdfs:label "DNA extract of sample 5PR1r1" .

# Concentration Measurement
rak:RAK_P200006  rdf:type  rak:RAK_0000041 ;  # measurement process
    sio:SIO_000291  rak:RAK_6800001 ;    # hasTarget → DNA extract
    sio:SIO_000132  rak:RAK_D000003 ;    # hasParticipant → Nanodrop
    sio:SIO_000229  rak:RAK_4900001 .    # hasOutput → quantity

rak:RAK_4900001  rdf:type  obo:PATO_0000033 ;  # concentration
    rak:RAK_2000015 "52.3"^^xsd:double ;  # hasDNAConcentration → 52.3 ng/μL
    sio:SIO_000221  obo:UO_0000275 ;     # hasUnit → ng/μL
    sio:SIO_000232  rak:RAK_P200006 ;    # isOutputOf
    sio:SIO_000011  rak:RAK_6800001 .    # isAttributeOf → DNA extract
```

\newpage

# Module 5 — Library Preparation and Sequencing (`rubalkhali_sra.owl`)

## What is modeled

The amplicon library preparation and sequencing chain:

```
LibraryPrep  → hasInput     → DNAExtract (from dna.owl)
LibraryPrep  → hasOutput    → AmpliconLibrary
LibraryPrep  → usesFwdPrimer → FwdPrimer instance (515F)
LibraryPrep  → usesRevPrimer → RevPrimer instance (806R)
LibraryPrep  → isSpecifiedBy → IlluminaProtocol

Sequencing   → hasInput     → AmpliconLibrary
Sequencing   → hasOutput    → FASTQDataset
Sequencing   → isPartOf     → BioProject (16S amplicon study)
Sequencing   → hasAgent     → KAUST Corelabs

FASTQDataset → rdfs:seeAlso → ENA run accession URI
```

## Study Hierarchy

```
PRJEB104209 (RAK_E000010) — Umbrella BioProject
    └── PRJEB106069 (RAK_E000011) — 16S amplicon sub-project
            └── Sequencing run 1, run 2, ...
```

## Class Usage

| Class | IRI | Role |
|-------|-----|------|
| Study | `SIO_001080` | BioProject node |
| Library prep | `RAK_0000065` | PCR + library construction |
| Amplicon library | `RAK_0000060` | Product of library prep |
| Forward primer | `RAK_0000061` | 515F primer instance |
| Reverse primer | `RAK_0000062` | 806R primer instance |
| Sequencing process | `RAK_0000066` | Illumina MiSeq/HiSeq run |
| FASTQ dataset | `RAK_0000063` | Raw read file |
| Organization | `SIO_000012` | KAUST Corelabs |

## Core Triples Pattern

```turtle
# Library Preparation
rak:RAK_P250001  rdf:type  rak:RAK_0000065 ;   # library prep
    rdfs:label "Library preparation for 5PR1r1_16S" ;
    sio:SIO_000230  rak:RAK_6800001 ;   # hasInput → DNA extract
    rak:RAK_2000018 rak:RAK_F000001 ;   # usesFwdPrimer → 515F
    rak:RAK_2000019 rak:RAK_R000001 ;   # usesRevPrimer → 806R
    sio:SIO_000339  rak:RAK_L000010 ;   # isSpecifiedBy → Illumina 16S protocol
    sio:SIO_000229  rak:RAK_6690001 .   # hasOutput → amplicon library

# Amplicon Library
rak:RAK_6690001  rdf:type  rak:RAK_0000060 ;
    rdfs:label "5PR1r1_16S" ;
    dc:description "16S amplicon library 5PR1r1_16S (BioSample: SAMEA...)" ;
    rdfs:seeAlso <https://identifiers.org/biosample/SAMEA...> .

# Sequencing
rak:RAK_P280001  rdf:type  rak:RAK_0000066 ;
    rdfs:label "Sequencing of 5PR1r1_16S (ERR1234567)" ;
    sio:SIO_000230  rak:RAK_6690001 ;   # hasInput → library
    sio:SIO_000068  rak:RAK_E000011 ;   # isPartOf → 16S BioProject
    sio:SIO_000139  rak:RAK_A000020 ;   # hasAgent → Corelabs
    sio:SIO_000229  rak:RAK_7790001 .   # hasOutput → FASTQ

# FASTQ Dataset
rak:RAK_7790001  rdf:type  rak:RAK_0000063 ;
    rdfs:label "FASTQ dataset for ERR1234567" ;
    rdfs:seeAlso <https://identifiers.org/insdc.run/ERR1234567> .
```

\newpage

# Module 6 — Taxonomy Profiles (`rubalkhali_taxonomy_abox.ttl`)

## What is modeled

For each sequencing run, a 16S amplicon processing workflow produces absolute and
relative abundance values for each detected taxon at seven ranks
(domain, phylum, class, order, family, genus, species).

```
16SWorkflow → hasInput       → FASTQDataset
16SWorkflow → isSpecifiedBy  → 16S processing protocol
16SWorkflow → hasOutput      → AbsoluteAbundanceDataset (per rank)
16SWorkflow → hasOutput      → RelativeAbundanceDataset (per rank)

AbsoluteDataset → hasMember  → AbsoluteValue
AbsoluteValue   → hasAbsoluteAbundanceValue → xsd:double (raw count)
AbsoluteValue   → isAttributeOf → NCBITaxon individual
AbsoluteValue   → isAttributeOf → FASTQDataset
AbsoluteValue   → isMeasurementValueOf → AbsoluteQuality
AbsoluteQuality → rdf:type → PATO_0000070 (amount) + RAK_0000078

RelativeDataset → hasMember  → RelativeValue
RelativeValue   → hasRelativeAbundanceValue → xsd:double (fraction 0–1)
RelativeValue   → isAttributeOf → NCBITaxon individual
```

## Taxon Representation

NCBI taxon individuals are typed as anonymous OWL class restrictions:

```turtle
rak:collection_NCBITaxon_1906742_11PRr1
    rdf:type  [
        a owl:Class ;
        owl:intersectionOf (
            sio:SIO_000616        # collection
            [ owl:onProperty   sio:SIO_000028 ;   # has member
              owl:allValuesFrom  obo:NCBITaxon_1906742 ]
        )
    ] .
```

This says: "a collection all of whose members are organisms of taxon NCBITaxon_1906742".

## Scale

The taxonomy module is the largest by far:
7 ranks × N samples × M taxa per rank = millions of triples.
Unknown taxa are represented by generated `RAK_UNK_xxxx` IRIs derived from their
parent IRI + rank, ensuring consistency across samples.

\newpage

# Core Design Patterns

## Pattern 1: Process / Input / Output Chain

The RAK KB uses an **input–process–output** model for all wet-lab and
computational steps. This is the SIO-native way to represent workflows.
`isDerivedFrom` is used only as a shortcut provenance link (sample → site), not
to represent the full experimental chain.

```
[Input Material] ←── hasInput ───[Process]──── hasOutput ───→ [Output Product]
```

Example chain:

```
SoilSample ─hasInput→ DNAExtraction ─hasOutput→ DNAExtract
              ─hasInput→ LibraryPrep ─hasOutput→ AmpliconLibrary
                          ─hasInput→ Sequencing ─hasOutput→ FASTQDataset
                                        ─hasInput→ 16SWorkflow ─hasOutput→ AbundanceDataset
```

## Pattern 2: SIO Measurement Pattern (full)

Used for all quantitative measurements (temperature, humidity, DNA concentration, fragment length).

```
MeasurementProcess
  ─── hasAgent    ──→ Device/Person
  ─── hasTarget   ──→ Entity being measured
  ─── isSpecifiedBy──→ Protocol
  ─── hasOutput   ──→ Quantity (sio:SIO_000052)

Quantity
  ─── has value   ──→ xsd:double
  ─── hasUnit     ──→ UO term
  ─── isOutputOf  ──→ MeasurementProcess
  ─── isMeasurementValueOf ──→ Quality (PATO term)
  ─── isAttributeOf ──→ Target entity

Quality (PATO term)
  ─── isAttributeOf ──→ Target entity
```

## Pattern 3: Replicate / Collection Pattern

Soil samples are collected in groups of 3–5 replicates. The SIO replicate pattern
groups them under a shared collection individual.

```
SamplingProcess ─hasOutput→ CollectionOfReplicates
                              ─hasMember→ Replicate_1
                              ─hasMember→ Replicate_2
                              ─hasMember→ Replicate_3
```

\newpage

# Cross-Module Linkage

Each module resolves IRIs from previous modules by parsing OWL files at generation time.

| Module | Reads from | Links via |
|--------|-----------|-----------|
| samples.owl | sites.owl | `rdfs:label` → IRI lookup for site nodes |
| samples.owl | measurements.owl | Visit label → IRI for `isPartOf` |
| dna.owl | samples.owl | `dc:identifier` → IRI for sample→extract link |
| sra.owl | dna.owl | Label parsing → DNA extract IRI for lib prep input |
| taxonomy_abox.ttl | sra.owl | Label parsing → FASTQ IRI for workflow input |

```
          sites.owl
              ↓ hasTarget (sampling process)
              ↓ isDerivedFrom (sample shortcut)
         samples.owl
              ↓ hasInput (DNA extraction)
           dna.owl
              ↓ hasInput (library prep)
           sra.owl
              ↓ hasInput (16S workflow)
     taxonomy_abox.ttl
```

\newpage

# SPARQL Examples

Load all modules into Apache Jena Fuseki (or Virtuoso), then:

## Which samples from Site 11 were sequenced?

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>
PREFIX dc:  <http://purl.org/dc/elements/1.1/>

SELECT ?sampleId ?run
WHERE {
  ?sample dc:identifier ?sampleId ;
          sio:SIO_000244 rak:RAK_1000011 .       # isDerivedFrom Site 11
  ?extract sio:SIO_000232 ?extProc .              # isOutputOf extraction
  ?extProc sio:SIO_000230 ?sample .               # hasInput → sample
  ?libprep sio:SIO_000230 ?extract .              # hasInput → extract
  ?lib     sio:SIO_000232 ?libprep .              # isOutputOf lib prep
  ?seqProc sio:SIO_000230 ?lib .                  # hasInput → library
  ?fastq   sio:SIO_000232 ?seqProc ;              # isOutputOf sequencing
           rdfs:seeAlso ?run .
}
```

## Top phyla in site 11 samples (relative abundance)

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>

SELECT ?taxon (AVG(?rel) AS ?avgAbundance)
WHERE {
  ?fastq sio:SIO_000232 ?seqProc .
  ?seqProc sio:SIO_000230 ?lib .
  ?lib sio:SIO_000232 ?libprep .
  ?libprep sio:SIO_000230 ?extract .
  ?extProc sio:SIO_000230 ?sample .
  ?extract sio:SIO_000232 ?extProc .
  ?sample sio:SIO_000244 rak:RAK_1000011 .

  ?workflow sio:SIO_000230 ?fastq ;
            sio:SIO_000229 ?relDataset .
  ?relDataset rdf:type rak:RAK_0000075 .        # relative abundance dataset
  ?relDataset sio:SIO_000059 ?val .
  ?val rak:RAK_2000020 ?rel ;                    # relative abundance value
       sio:SIO_000011 ?taxon .
  FILTER(?rel > 0.01)
}
GROUP BY ?taxon
ORDER BY DESC(?avgAbundance)
LIMIT 10
```

## All sites with their biome and coordinates

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX obo: <http://purl.obolibrary.org/obo/>

SELECT ?site ?label ?wkt
WHERE {
  ?site rdf:type rak:RAK_0000002 ;
        rdfs:label ?label ;
        geo:asWKT ?wkt .
}
ORDER BY ?label
```

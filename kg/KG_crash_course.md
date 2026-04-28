---
title: "EQMGC Knowledge Graph"
subtitle: "Crash Course — From First Principles to Deployment"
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
  - \fancyhead[L]{\small\textit{EQMGC Knowledge Graph — Crash Course}}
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

# Introduction

This document is a complete reference for the EQMGC Knowledge Graph implementation.
It covers every concept from first principles — no prior knowledge of semantic
technologies is assumed.

The crash course is structured in eleven sections:

- **Section 0** establishes the vocabulary: classes, instances, properties,
  schema, hierarchy, and the open-world assumption.
- **Sections 1–3** cover the technical foundations: RDF triples, Turtle syntax,
  and OWL ontology layers.
- **Section 4** explains every external vocabulary used in the KG (SIO, ENVO,
  MICRO, GeoSPARQL, Dublin Core).
- **Section 5** explains the SIO measurement pattern — the central design
  pattern for all quantitative data in the KG.
- **Section 6** walks through each of the five EQMGC KG modules.
- **Sections 7–9** cover SPARQL queries, ShEx validation, and OWL reasoning.
- **Section 10** covers deployment on the Virtuoso triple store at rubalkhali.science.

The runnable version of this course is `kg/KG_crash_course.ipynb` — a Jupyter
notebook where every concept is demonstrated with executable Python code using
rdflib.

\newpage

# Core Concepts {#sec:core}

*The vocabulary of knowledge graphs — classes, instances, relations,
schema, hierarchy, and more.*

---

## What is a Knowledge Graph?

A **knowledge graph** is a network of real-world entities and the relationships
between them, where both entities *and* relationships are first-class objects
with their own global identities.

Unlike a relational database, which stores data in fixed tables, a knowledge
graph stores **facts** as direct, named connections between things — called
triples.

| Feature | Relational DB | Property Graph | RDF Knowledge Graph |
|---|---|---|---|
| Structure | Tables, rows, columns | Nodes + edges | Triples: subject→predicate→object |
| Schema | Rigid, fixed upfront | Flexible | Declarative — schema is data |
| Identifiers | Local auto-increment IDs | Local IDs | Global URIs — unique worldwide |
| Merging data | Requires ETL | Possible with ETL | Native — same URI = same thing |
| Inference | None | Plugins | Built in via OWL + reasoners |
| Query language | SQL | Cypher / Gremlin | SPARQL |

\begin{keybox}
\textbf{Key concept:} Because every entity uses a global URI, you can merge two
knowledge graphs by simply loading them together — anything sharing the same URI
is automatically linked. This is why the EQMGC KG can reference the companion RAK
paper's sites using the same \texttt{rak:site\_59} IRI.
\end{keybox}

## Ontology vs Schema vs Knowledge Base

These terms are related but distinct.

| Term | What it describes | EQMGC example |
|---|---|---|
| **Schema** | Structure of data: what fields exist and their types | Columns in `catalogue.tsv` |
| **Vocabulary** | Shared named concepts with agreed meaning | SIO, ENVO, Dublin Core |
| **Ontology** | Formal vocabulary + logical axioms: concepts, relations, what can be inferred | `eqmgc_tbox.ttl` |
| **Knowledge Base** | Ontology + all data that conforms to it | All 5 Turtle files together |
| **Knowledge Graph** | Knowledge base as a queryable graph | SPARQL endpoint at rubalkhali.science |

When you say "the EQMGC knowledge graph" you mean all five things combined.

## Nodes and Edges — The Graph Structure

Every piece of knowledge in a KG is a **triple**: a directed, labelled edge
between two nodes.

```
Subject              Predicate                Object
──────────────────   ───────────────────────  ─────────────────────
rak:cs_MR59-1        sio:SIO_000244           rak:es_59-MR-WR1
(culture sample)     (isDerivedFrom)          (environmental sample)

Reading: 'culture sample MR59-1  isDerivedFrom  env sample 59-WR1'
```

The three positions in a triple:

- **Subject** — the thing being described (always a URI)
- **Predicate** — the relationship or property (always a URI)
- **Object** — the related thing or value (URI or literal)

## Classes vs Instances

A **class** is a concept — a type, a category. It says *what kind of thing*
something is. An **instance** (or **individual**) is a specific, concrete
member of a class.

```
CLASSES  (concepts, blueprints)
────────────────────────────────────────────────────────
sio:SIO_001050          'Specimen'  (from SIO ontology)
rak:RAK_0000200         'CultureSample'  (new class)
rak:RAK_0000201         'IsolationCulture'

INSTANCES  (specific real things)
────────────────────────────────────────────────────────
rak:cs_MR59-1           a specific culture sample
rak:cs_CO-8             another specific culture sample
rak:genome_C-1_1        a specific genome assembly
```

The link between an instance and its class is expressed with `rdf:type`:

```turtle
rak:cs_MR59-1  rdf:type  rak:RAK_0000201 .   # MR59-1 is an IsolationCulture
```

An instance can belong to multiple classes simultaneously:

```turtle
rak:cs_MR59-1  rdf:type  rak:RAK_0000201 ,   # IsolationCulture
                         rak:RAK_0000200 ,   # CultureSample (also explicit)
                         owl:NamedIndividual .
```

\begin{notebox}
\textbf{Tip:} \texttt{sio:SIO\_001050} (Specimen) doesn't need to be asserted
manually — a reasoner infers it because
\texttt{IsolationCulture subClassOf CultureSample subClassOf sio:SIO\_001050}.
The EQMGC KG asserts it explicitly anyway for clarity.
\end{notebox}

## Properties: Object vs Datatype

A **property** is a named relationship. In OWL there are exactly two kinds:

| Type | Connects | Object is | EQMGC example |
|---|---|---|---|
| **Object property** | instance → instance | A URI (another node) | `isDerivedFrom`: culture → env sample |
| **Datatype property** | instance → value | A literal (number, string, date) | `hasCompleteness`: measurement → 95.2 |

**Object properties** used in the EQMGC KG:

| URI | Label | Connects |
|---|---|---|
| `sio:SIO_000244` | isDerivedFrom | culture→env sample; genome→culture |
| `sio:SIO_000229` | hasOutput | QC process → measurement value |
| `sio:SIO_000291` | hasTarget | process → genome being assessed |
| `sio:SIO_000008` | hasAttribute | entity → ENVO/quality node |
| `sio:SIO_000059` | hasMember | dRep cluster → genome |
| `rak:RAK_2000104` | hasCultureMedium | culture sample → MICRO term |
| `rak:RAK_2000105` | isRepresentativeOf | genome → dRep cluster |

**Datatype properties** used in the EQMGC KG:

| URI | Label | Range |
|---|---|---|
| `rak:RAK_2000100` | hasCompleteness | `xsd:double` |
| `rak:RAK_2000101` | hasContamination | `xsd:double` |
| `rak:RAK_2000102` | hasBUSCOCompleteness | `xsd:double` |
| `rak:RAK_2000103` | hasQualityTier | `xsd:string` (HQ / NC / MQ) |
| `dc:identifier` | identifier | `xsd:string` |
| `dc:date` | collection date | `xsd:date` |

## Domain and Range

Every property declares:

- **Domain** — what *type* the subject must be
- **Range** — what *type* the object must be (or what datatype)

```
Property: rak:RAK_2000100  (hasCompleteness)

  Domain  ──►  rak:RAK_0000207   (completeness measurement value)
  Range   ──►  xsd:double         (a decimal number, e.g. 95.2)

Property: sio:SIO_000244  (isDerivedFrom)

  Domain  ──►  sio:SIO_001050    (Specimen)
  Range   ──►  owl:Thing          (anything)
```

Domain and range serve two purposes: **documentation** (make intended use
explicit) and **inference** (a reasoner infers types from property usage).

\begin{keybox}
\textbf{Key concept:} If a reasoner sees
\texttt{rak:cs\_MR59-1 sio:SIO\_000244 rak:es\_59-WR1} and knows the domain of
\texttt{isDerivedFrom} is \texttt{sio:SIO\_001050}, it infers that
\texttt{rak:cs\_MR59-1} is a Specimen — even if never explicitly asserted.
\end{keybox}

## Class Hierarchy and Inheritance

`rdfs:subClassOf` is the backbone of every ontology.
If B `subClassOf` A: every instance of B is automatically an instance of A,
all properties valid for A are valid for B, and all axioms on A apply to B.

```
sio:SIO_001050  (Specimen)               ← from the SIO ontology
      │
      └── rak:RAK_0000200  (CultureSample)
                │
                ├── rak:RAK_0000201  (IsolationCulture)
                └── rak:RAK_0000202  (EnrichmentCulture)

sio:SIO_000089  (Dataset)                ← from SIO
      │
      └── rak:RAK_0000203  (GenomeAssembly)
                │
                └── rak:RAK_0000204  (MAG)
```

In Turtle:

```turtle
rak:RAK_0000201  rdfs:subClassOf  rak:RAK_0000200 .
rak:RAK_0000200  rdfs:subClassOf  sio:SIO_001050 .
```

## The Open World Assumption (OWA)

This is the biggest conceptual shift from databases to knowledge graphs.

| | Databases (Closed World) | Knowledge Graphs (Open World) |
|---|---|---|
| Missing data means | The data does not exist (NULL) | Unknown — it might exist elsewhere |
| "Get all X without Y" | Returns rows where Y is NULL | Cannot be answered reliably |
| Completeness | Database is complete by assumption | KG is always partial |

\begin{warnbox}
\textbf{Important:} If \texttt{rak:cs\_MR59-1} has no \texttt{hasCultureMedium}
triple, the KG does \textbf{not} conclude that MR59-1 has no culture medium.
It simply does not know. This is why ShEx validation (Section 8) is critical —
it explicitly enforces "every culture sample MUST have a culture medium."
\end{warnbox}

## Summary Table

| Concept | Definition | EQMGC example |
|---|---|---|
| **Class** | A named type or category | `RAK_0000201`, `RAK_0000203` |
| **Instance** | A specific member of a class | `rak:cs_MR59-1`, `rak:genome_C-1_1` |
| **Object property** | Named relation between two instances | `isDerivedFrom`, `hasMember` |
| **Datatype property** | Named relation from instance to value | `hasCompleteness`, `hasQualityTier` |
| **Domain** | Type the subject must be to use a property | `hasCompleteness` domain: `RAK_0000207` |
| **Range** | Type of the object of a property | `hasCompleteness` range: `xsd:double` |
| **subClassOf** | Class A is a more specific kind of class B | `IsolationCulture → CultureSample → Specimen` |
| **TBox** | Definitions of all classes and properties | `eqmgc_tbox.ttl` |
| **ABox** | Actual instances and their property values | `eqmgc_cultures.ttl`, `eqmgc_assemblies.ttl` |
| **Open World** | Absence of a fact $\neq$ the fact is false | No `hasCultureMedium` → unknown, not absent |

\newpage

# The RDF Data Model {#sec:rdf}

*Triples, URIs, literals — the universal language of knowledge graphs.*

---

## The Triple

RDF (Resource Description Framework) has exactly one construct: the **triple**.

```
   Subject           Predicate             Object
  ──────────────    ──────────────────    ──────────────
  rak:cs_MR59-1     sio:SIO_000244         rak:es_59-WR1
  (the thing)       (the relationship)     (the related thing)
```

A collection of triples forms a **graph**. Every triple is one directed edge.

| Position | Can be | Example |
|---|---|---|
| Subject | IRI or blank node | `rak:cs_MR59-1` |
| Predicate | IRI only | `sio:SIO_000244` |
| Object | IRI, blank node, or literal | `rak:es_59-WR1` or `"95.2"` |

## URIs — Global Identifiers

In a database, rows are identified by local integers (`id = 42`).
In RDF, every resource is identified by a **URI** — globally unique.

```
Local ID (database)            Global URI (RDF)
──────────────────────────     ─────────────────────────────────────────────
id = 42  ← collision possible  https://rubalkhali.science/kb/cs_MR59-1
id = 42                        https://ebi.ac.uk/samples/ERS29724490
id = 42                        http://purl.obolibrary.org/obo/ENVO_01000179
```

\begin{notebox}
\textbf{Note:} A URI does not need to resolve to a web page — it only needs to be
globally unique. The \texttt{rak:} namespace is used because the domain is owned
and controlled, ensuring uniqueness forever.
\end{notebox}

## Literals — Plain Values

Numbers, strings, and dates are **literals** — plain values, not URIs.
Every literal has a datatype:

```turtle
rak:cs_MR59-1        dc:date            "2023-03-20"^^xsd:date .
rak:qcval_comp       rak:RAK_2000100    "95.2"^^xsd:double .
rak:cs_MR59-1        dc:identifier      "MR59-1"^^xsd:string .
rak:cs_MR59-1        rdfs:label         "Isolation culture MR59-1"@en .
```

Common XSD datatypes:

| Datatype | Used for | Example |
|---|---|---|
| `xsd:string` | Text | `"HQ"` |
| `xsd:double` | Decimal numbers | `95.2` |
| `xsd:integer` | Whole numbers | `171` |
| `xsd:date` | ISO 8601 dates | `"2023-03-20"` |
| `geo:wktLiteral` | WKT geometry | `"POINT(54.6 20.6)"` |

\newpage

# Namespaces, IRIs & Turtle Syntax {#sec:turtle}

*Writing and reading RDF in Turtle format — the syntax you will see everywhere.*

---

## Prefixes and Namespaces

Full URIs are verbose. **Prefixes** abbreviate namespace URIs:

```turtle
# Without prefixes — impossible to read
<https://rubalkhali.science/kb/cs_MR59-1>
    <http://www.w3.org/1999/02/22-rdf-syntax-ns#type>
    <https://rubalkhali.science/kb/RAK_0000201> .

# With prefixes — readable
@prefix rak: <https://rubalkhali.science/kb/> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .

rak:cs_MR59-1  rdf:type  rak:RAK_0000201 .
```

`rak:cs_MR59-1` expands to the full URI. Prefixes are syntactic sugar only.

\begin{warnbox}
\textbf{Important:} Never redefine standard prefixes
\texttt{rdf:}, \texttt{rdfs:}, \texttt{owl:}, \texttt{xsd:}.
They have universal agreed meanings.
\end{warnbox}

## Turtle Syntax Rules

Three punctuation marks do all the work:

| Symbol | Meaning | Note |
|---|---|---|
| `.` (period) | End of all triples for this subject | Required at end of every subject block |
| `;` (semicolon) | Same subject, new predicate+object | Avoids repeating the subject |
| `,` (comma) | Same subject+predicate, new object | Avoids repeating subject and predicate |

**Semicolons — multiple properties on the same subject:**

```turtle
rak:cs_MR59-1
    rdf:type        rak:RAK_0000201 ;
    rdfs:label      "Isolation culture MR59-1"@en ;
    sio:SIO_000244  rak:es_59-MR-WR1 ;
    dc:date         "2023-03-20"^^xsd:date .
```

**Commas — same subject and predicate, multiple objects:**

```turtle
rak:cs_MR59-1  rdf:type
    rak:RAK_0000201 ,
    rak:RAK_0000200 ,
    owl:NamedIndividual .
```

**Shorthand:** `a` means `rdf:type`:

```turtle
rak:cs_MR59-1  a  rak:RAK_0000201 .   # same as rdf:type
```

**Complete Turtle file structure:**

```turtle
@prefix rak:  <https://rubalkhali.science/kb/> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix sio:  <http://semanticscience.org/resource/> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix dc:   <http://purl.org/dc/elements/1.1/> .

rak:cs_MR59-1  a  rak:RAK_0000201, owl:NamedIndividual ;
    rdfs:label     "Isolation culture MR59-1"@en ;
    sio:SIO_000244 rak:es_59-MR-WR1 ;
    dc:date        "2023-03-20"^^xsd:date .
```

\newpage

# OWL: TBox and ABox {#sec:owl}

*The two layers of every knowledge graph — schema definitions and data assertions.*

---

## What is OWL?

OWL (Web Ontology Language) is the standard language for writing ontologies.
It extends RDF with richer constructs for class relationships, property
constraints, and logical axioms.

| Layer | Standard | Adds |
|---|---|---|
| RDF | W3C RDF 1.1 | The triple model |
| RDFS | W3C RDF Schema | subClassOf, domain, range |
| OWL | W3C OWL 2 | Restrictions, cardinality, disjointness, reasoning |

The EQMGC KG uses **OWL 2 DL** — a decidable subset where ELK reasoning
terminates. In practice, the TBox uses mostly RDFS features plus OWL
declarations (`NamedIndividual`, `ObjectProperty`, `DatatypeProperty`).

## TBox — The Terminology Box

The **TBox** contains definitions: what classes exist, what properties exist,
how they relate. Everything in `eqmgc_tbox.ttl` is TBox.

```
TBox  (eqmgc_tbox.ttl)
─────────────────────────────────────────────────────
RAK_0000201   is a Class
RAK_0000201   has label 'isolation culture'
RAK_0000201   subClassOf  RAK_0000200
RAK_0000200   subClassOf  sio:SIO_001050

RAK_2000104   is an ObjectProperty
RAK_2000104   has label 'hasCultureMedium'
RAK_2000104   domain: RAK_0000200
RAK_2000104   range:  owl:Thing
```

```turtle
rak:RAK_0000201  a  owl:Class ;
    rdfs:label       "isolation culture"@en ;
    rdfs:subClassOf  rak:RAK_0000200 .

rak:RAK_2000104  a  owl:ObjectProperty ;
    rdfs:label   "hasCultureMedium"@en ;
    rdfs:domain  rak:RAK_0000200 ;
    rdfs:range   owl:Thing .
```

## ABox — The Assertion Box

The **ABox** contains facts: specific individuals, their types, and their
property values. Everything in `eqmgc_cultures.ttl`, `eqmgc_assemblies.ttl`,
etc. is ABox.

```
ABox  (eqmgc_cultures.ttl)
─────────────────────────────────────────────────────
rak:cs_MR59-1   rdf:type        RAK_0000201
rak:cs_MR59-1   isDerivedFrom   rak:es_59-WR1
rak:cs_MR59-1   hasCultureMed.  obo:MICRO_0000113
rak:cs_MR59-1   dc:date         '2023-03-20'
```

TBox and ABox can be in the same file or separate files. The EQMGC KG
separates them for clarity: `eqmgc_tbox.ttl` is the schema, everything else
is data.

## owl:NamedIndividual

Every instance should be declared as `owl:NamedIndividual` to signal to
reasoners that this URI represents a specific real thing (not a class):

```turtle
rak:cs_MR59-1  a  owl:NamedIndividual ,
                  rak:RAK_0000201 .
```

All generator scripts add this automatically:

```python
g.add((uri, RDF.type, OWL.NamedIndividual))
```

\newpage

# The Vocabularies You Use {#sec:vocab}

*SIO, ENVO, MICRO, GeoSPARQL, Dublin Core — what each term actually means.*

---

## SIO — Semantic Science Integrated Ontology

SIO (`http://semanticscience.org/resource/`) is the **upper ontology** of the
KG. It provides general scientific concepts reused across both the EQMGC and
companion RAK KGs.

**SIO classes used as superclasses:**

| SIO ID | Label | Used as superclass for |
|---|---|---|
| SIO_001050 | specimen | CultureSample |
| SIO_000089 | dataset | GenomeAssembly |
| SIO_000070 | measurement value | completeness/contamination values |
| SIO_000127 | bioinformatic workflow | assembly/QC processes |
| SIO_001096 | collection | dRep cluster |

**SIO properties used:**

| SIO ID | Label | Connects |
|---|---|---|
| SIO_000244 | isDerivedFrom | culture→env sample; genome→culture |
| SIO_000229 | hasOutput | QC process → measurement value |
| SIO_000230 | hasInput | process → input entity |
| SIO_000291 | hasTarget | process → entity being assessed |
| SIO_000008 | hasAttribute | entity → ENVO/quality node |
| SIO_000059 | hasMember | dRep cluster → member genome |
| SIO_000221 | hasUnit | measurement value → unit |
| SIO_000232 | isOutputOf | measurement value → process |

\begin{warnbox}
\textbf{Important:} SIO identifiers like \texttt{SIO\_000244} have labels
(isDerivedFrom) but the ontology is identified by the URI, not the label.
Always use the URI in triples. Labels can change; URIs should not.
\end{warnbox}

## ENVO — Environment Ontology

ENVO (`http://purl.obolibrary.org/obo/ENVO_`) is the standard ontology for
describing environments, biomes, and environmental materials.

The metadata TSVs store ENVO terms as `desert biome [ENVO:01000179]`.
The generator scripts parse these and create typed ENVO nodes.

| Label | ENVO ID | Column | Sites |
|---|---|---|---|
| desert biome | ENVO:01000179 | env_broad_scale | All |
| desert oasis | ENVO:00000156 | env_local_scale | Site 59 |
| saline pan | ENVO:00000279 | env_local_scale | Site 41 |
| campground | ENVO:01000935 | env_local_scale | Site 50 |
| pond water | ENVO:00002228 | env_medium | Site 59 isolates |
| sediment | ENVO:00002007 | env_medium | Site 41 enrichments |
| soil | ENVO:00001998 | env_medium | Several |

## MICRO, GeoSPARQL, and Dublin Core

**MICRO** (`http://purl.obolibrary.org/obo/MICRO_`) — terms for microbiological
culture media, used for `culture_medium_term` in the metadata TSVs.

| Label | MICRO ID |
|---|---|
| Tryptic Soy Broth | MICRO:0000113 |
| Nutrient Agar | MICRO:0000553 |
| NB-Pyruvate | MICRO:0000082 |
| M9 minimal medium | MICRO:0002437 |

**GeoSPARQL** (`http://www.opengis.net/ont/geosparql#`) — OGC standard for
geographic features. Sites use `geo:asWKT` with WKT Point literals.

```turtle
rak:loc_site_59  a  sf:Point ;
    geo:asWKT  "POINT(54.635868 20.65626)"^^geo:wktLiteral .
```

\begin{warnbox}
\textbf{Important:} WKT order is \textbf{longitude first, latitude second}
(X Y) — opposite of the GPS convention (lat, lon).
\end{warnbox}

**Dublin Core** (`http://purl.org/dc/elements/1.1/`) — simple metadata vocabulary:
`dc:identifier` (sample name, ENA accession), `dc:date` (collection date),
`dc:description` (GTDB taxonomy string, isolation source).

\newpage

# The SIO Measurement Pattern {#sec:pattern}

*The design pattern for all quantitative data — why it exists and how it works.*

---

## Why Not Just `hasCompleteness 95.2`?

The naive approach is a direct datatype property:

```turtle
rak:genome_C-1_1  rak:hasCompleteness  95.2 .
```

This stores the number but loses critical scientific context:

- **Which tool** measured it? (CheckM2 v1.0.2, not BUSCO)
- **What does the number mean?** (% completeness, not contamination)
- **What are the units?** (percent)
- **What process produced it?** (a QC workflow on a specific genome)

The SIO measurement pattern answers all of these by making the measurement
value a **first-class entity** — a node with its own identity, type, and
connections.

\begin{keybox}
\textbf{Key concept:} This is called \textit{reification} — turning a
relationship into a node. In science data, measurements are not just numbers:
they are the output of a process, have units, and can be revised. Modeling them
as nodes preserves that scientific meaning.
\end{keybox}

## The Pattern

```
                   ┌─────────────────────────────┐
                   │   QC Assessment Process      │  RAK_0000206
                   └──────┬───────────┬───────────┘
          hasTarget       │           │  hasOutput
                          ▼           ▼
       ┌──────────────────┐     ┌──────────────────────────────┐
       │  Genome Assembly  │     │  Completeness Value          │
       │  rak:genome_C1_1 │     │  hasCompleteness   95.2      │
       └──────────────────┘     │  hasUnit           UO:percent│
                                │  isOutputOf        (qcproc)  │
                                └──────────────────────────────┘
                                    ↑ same pattern for:
                                      contamination (RAK_0000208)
                                      BUSCO value  (RAK_0000209)
```

**The five relationships:**

| Property | URI | Direction |
|---|---|---|
| hasTarget | `sio:SIO_000291` | process → genome |
| hasOutput | `sio:SIO_000229` | process → measurement value |
| isOutputOf | `sio:SIO_000232` | measurement value → process |
| hasUnit | `sio:SIO_000221` | measurement value → UO:percent |
| hasCompleteness | `rak:RAK_2000100` | measurement value → the number |

## Implementation in Python

```python
def add_measurement(graph, qcproc, node, value_class, value_prop, value):
    graph.add((node,   RDF.type,           OWL.NamedIndividual))
    graph.add((node,   RDF.type,           value_class))
    graph.add((node,   value_prop,         Literal(value, datatype=XSD.double)))
    graph.add((node,   SIO['SIO_000221'],  UO['0000187']))  # hasUnit → percent
    graph.add((node,   SIO['SIO_000232'],  qcproc))         # isOutputOf
    graph.add((qcproc, SIO['SIO_000229'],  node))           # hasOutput

# For genome C-1.1 (CheckM2 completeness 98.4%)
add_measurement(g, qcproc,
    RAK['qcval_C-1_1_completeness'],
    RAK['RAK_0000207'],    # completeness value class
    RAK['RAK_2000100'],    # hasCompleteness property
    98.4)
```

\newpage

# EQMGC Modules, One by One {#sec:modules}

*The full derivation chain — from sampling site to dRep cluster.*

---

## The Full Derivation Chain

Every entity traces back to a physical sampling site through a chain of
`isDerivedFrom` links:

```
rak:site_59
     │  (env sample collected from this site)
     ▼
rak:es_59-MR-WR1                         environmental sample
pond water [ENVO:00002228]               collected: 2023-03-20
     │  (culture isolated from env sample)
     ▼
rak:cs_MR59-1                            IsolationCulture
medium: TSB [MICRO:0000113]              Staphylococcus epidermidis
     │  (genome assembled from reads)
     ▼
rak:genome_MR59-1_1                      GenomeAssembly (HQ)
99.2% complete, 0.3% contamination       GTDB taxonomy
     │  (genome is member of cluster)
     ▼
rak:cluster_5_1                          dRep species cluster
95% ANI threshold                        representative genome flagged
```

\begin{keybox}
\textbf{Key concept:} This chain enables cross-module SPARQL questions —
"Which clusters contain genomes from site 59?" — by traversing 4 hops of
\texttt{isDerivedFrom} in one query. In SQL this would require 4 JOINs.
\end{keybox}

## Module 1 — Sites and Environmental Samples

**Script:** `kg/02_generate_sites_env_samples.py`  
**Input:** `data/metadata/env_samples.tsv` (36 rows)  
**Output:** `kg/output/eqmgc_sites_env_samples.ttl`

Sites covered: **41, 50, 59, 60**. Each is a `rak:RAK_0000002` (sampling site)
with a linked `sf:Point` carrying the GeoSPARQL WKT coordinate. Each env
sample is a `sio:SIO_001050` (specimen) linked to its site via `isDerivedFrom`,
with three ENVO annotation nodes attached via `hasAttribute`.

```turtle
rak:site_59  a  owl:NamedIndividual, rak:RAK_0000002 ;
    rdfs:label      "EQMGC sampling site 59"@en ;
    sio:SIO_000008  rak:loc_site_59 .

rak:loc_site_59  a  owl:NamedIndividual, sf:Point ;
    geo:asWKT  "POINT(54.635868 20.65626)"^^geo:wktLiteral .

rak:es_59-MR-WR1  a  owl:NamedIndividual, sio:SIO_001050 ;
    sio:SIO_000244  rak:site_59 ;
    sio:SIO_000008  rak:envo_59-MR-WR1_env_medium .
```

## Module 2 — Culture Samples

**Script:** `kg/03_generate_culture_samples.py`  
**Input:** isolates (131), enrichments (123), thermophilic (72) = **326 samples**  
**Output:** `kg/output/eqmgc_cultures.ttl`

Each culture is a `rak:RAK_0000201` (IsolationCulture) or `rak:RAK_0000202`
(EnrichmentCulture). The `derived_from` column contains the ENA accession of
the parent env sample; the script resolves this to the env sample IRI via a
lookup dictionary built from `env_samples.tsv`.

\begin{warnbox}
\textbf{Important:} If a \texttt{derived\_from} ENA accession does not appear
in \texttt{env\_samples.tsv}, the \texttt{isDerivedFrom} link is silently
skipped. Check the output triple count against the input row count after
running the script.
\end{warnbox}

## Module 3 — Genome Assemblies and Sequencing Runs

**Script:** `kg/04_generate_assemblies.py`  
**Input:** `catalogue.tsv` (723 rows), `reads_runs.tsv` (349 rows)  
**Output:** `kg/output/eqmgc_assemblies.ttl`

Each genome is a `rak:RAK_0000203` (GenomeAssembly) or `rak:RAK_0000204` (MAG),
linked to its culture sample via `isDerivedFrom`. CheckM2 and BUSCO quality
metrics are modeled via the SIO measurement pattern. The `hasQualityTier`
property (`HQ`/`NC`/`MQ`) is a direct datatype property on the genome node
for easy SPARQL filtering.

Each sequencing run is a `rak:RAK_0000212` (ONT) or `rak:RAK_0000213` (PacBio),
linked to its culture sample via `hasTarget`.

## Module 4 — dRep Species Clusters

**Script:** `kg/05_generate_drep_clusters.py`  
**Input:** `results/drep/data_tables/Cdb.csv`, `Wdb.csv`  
**Output:** `kg/output/eqmgc_drep_clusters.ttl`

Each cluster is a `rak:RAK_0000210` (dRepCluster). Member genomes are linked
via `sio:SIO_000059` (hasMember). The representative genome receives an
additional `rak:RAK_2000105` (isRepresentativeOf) triple.

\newpage

# SPARQL {#sec:sparql}

*The query language for RDF graphs — SELECT, FILTER, OPTIONAL, aggregates.*

---

## SPARQL Anatomy

SPARQL is to knowledge graphs what SQL is to relational databases.

```sparql
PREFIX rak:  <https://rubalkhali.science/kb/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?genome ?tier ?label
WHERE {
    ?genome  a              rak:RAK_0000203 ;  # is a GenomeAssembly
             rak:RAK_2000103  ?tier ;           # has quality tier
             rdfs:label       ?label .
    FILTER(?tier = "HQ")
}
ORDER BY ?label
LIMIT 10
```

**Variables** start with `?` — placeholders bound to values during matching.

| Clause | Purpose | SQL equivalent |
|---|---|---|
| PREFIX | Declare namespace shortcuts | — |
| SELECT | Variables to return | SELECT |
| WHERE { } | Graph pattern to match | FROM + WHERE + JOIN |
| FILTER | Conditions on bound values | WHERE (condition) |
| OPTIONAL { } | Match if present, skip if absent | LEFT JOIN |
| ORDER BY | Sort results | ORDER BY |
| GROUP BY + COUNT | Aggregate | GROUP BY + COUNT |

## OPTIONAL and FILTER

**OPTIONAL** — matches a pattern only if it exists; does not exclude
results where it is absent:

```sparql
SELECT ?culture ?medium
WHERE {
    ?culture  a  rak:RAK_0000200 .           # all culture samples
    OPTIONAL {
        ?culture  rak:RAK_2000104  ?medNode .
        ?medNode  rdfs:label       ?medium .
    }
    # Cultures without a medium appear with ?medium unbound
}
```

**FILTER** — apply conditions on bound values:

```sparql
FILTER(?completeness > 90.0)
FILTER(?tier IN ("HQ", "NC"))
FILTER(CONTAINS(?taxonomy, "Firmicutes"))
```

\begin{warnbox}
\textbf{Important:} A FILTER referencing an unbound variable (from a failed
OPTIONAL) evaluates to false and silently excludes results. Always place
FILTERs after the patterns that bind the variables they use.
\end{warnbox}

## Multi-hop Query — Genomes from Site 59

This query traverses the full derivation chain across four entity types:

```sparql
PREFIX rak:  <https://rubalkhali.science/kb/>
PREFIX sio:  <http://semanticscience.org/resource/>

SELECT ?genome ?completeness
WHERE {
    # hop 1: genome isDerivedFrom culture
    ?genome   a              rak:RAK_0000203 ;
              sio:SIO_000244 ?culture .

    # hop 2: culture isDerivedFrom env sample from site 59
    ?culture  sio:SIO_000244 ?envSample .
    ?envSample sio:SIO_000244 rak:site_59 .

    # QC measurement value
    ?qcproc   sio:SIO_000291  ?genome ;
              sio:SIO_000229  ?compVal .
    ?compVal  a              rak:RAK_0000207 ;
              rak:RAK_2000100 ?completeness .
}
ORDER BY DESC(?completeness)
```

## Aggregate Query — Genome Counts per Tier

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>

SELECT ?tier (COUNT(?genome) AS ?count)
WHERE {
    ?genome  a              rak:RAK_0000203 ;
             rak:RAK_2000103 ?tier .
}
GROUP BY ?tier
ORDER BY DESC(?count)
```

\newpage

# ShEx Validation {#sec:shex}

*Shape Expression schemas — validating the structure of your graph data.*

---

## What ShEx Does

ShEx (Shape Expressions) validates whether RDF data has the expected structure.
Think of it as **JSON Schema, but for graphs**.

| Feature | ShEx | OWL Reasoning (ELK) |
|---|---|---|
| Checks | Data structure: shape, cardinality, types | Logical consistency of ontology |
| When to run | After generating Turtle, before submission | After building TBox, once |
| Failure means | Data is malformed or incomplete | Ontology has a contradiction |
| Analogy | JSON Schema / XML Schema | SAT solver for OWL axioms |

ShEx is essential because of the OWA — without it, the KG will not complain
about missing required data.

## Reading a ShEx File

Here is `kg/shex/assemblies.shex` annotated:

```shex
PREFIX rak: <https://rubalkhali.science/kb/>

<#GenomeAssemblyShape> IRI EXTRA rdf:type {
# IRI        = node must be identified by a URI (not blank node)
# EXTRA rdf:type = other rdf:type values beyond listed ones are allowed

    rdf:type [ rak:RAK_0000203  rak:RAK_0000204 ] ;  # MUST be one of these
    rdf:type IRI * ;                                  # other types allowed
    rdfs:label xsd:string ;                           # MUST have 1 label
    dc:identifier xsd:string ;                        # MUST have 1 identifier
    rak:RAK_2000103 xsd:string ;                      # MUST have quality tier
    sio:SIO_000244 IRI ;                              # MUST have isDerivedFrom
    dc:description xsd:string ?                       # MAY have description
}
```

**Cardinality symbols:**

| Symbol | Meaning |
|---|---|
| (nothing) | Exactly 1 — required |
| `?` | 0 or 1 — optional |
| `*` | 0 or more |
| `+` | 1 or more |

## Running Validation

```bash
conda activate kg
pip install pyshex

python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_assemblies.ttl \
    kg/shex/assemblies.shex

python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_cultures.ttl \
    kg/shex/cultures.shex
```

A violation looks like:

```
FAIL  Node: rak:genome_C-1_1
      Violation: rak:RAK_2000103 (hasQualityTier) — required, found 0
```

Fix: find the node in the Turtle file, trace the issue to the generator
script or the source TSV, fix, regenerate, re-validate.

\begin{warnbox}
\textbf{Important:} Run ShEx before Zenodo deposit and before loading to
Virtuoso. Retracting public data is far more painful than a few minutes
of validation.
\end{warnbox}

\newpage

# OWL Reasoning with ELK {#sec:elk}

*What a reasoner does, OWL-EL, and consistency checking.*

---

## What a Reasoner Does

A reasoner takes an OWL ontology and **infers new facts** from the logical axioms:

1. **Classification** — computes the full subclass hierarchy
2. **Consistency checking** — verifies no logical contradiction exists

```
You assert:                        Reasoner infers:
────────────────────────────────   ─────────────────────────────────────
IsolationCulture                   IsolationCulture
  subClassOf CultureSample     →     subClassOf sio:SIO_001050  (transitivity)
CultureSample
  subClassOf sio:SIO_001050    →   rak:cs_MR59-1
rak:cs_MR59-1                         rdf:type CultureSample    (from type)
  rdf:type IsolationCulture    →   rak:cs_MR59-1
                                      rdf:type sio:SIO_001050   (transitivity)
```

For the EQMGC KG, the main value is **consistency checking** — verifying the
TBox has no contradictions before paper submission.

## OWL-EL and Running ELK via ROBOT

| OWL Profile | Reasoning complexity | Used for |
|---|---|---|
| OWL-EL | Polynomial — fast | SNOMED CT, Gene Ontology, EQMGC |
| OWL-DL | Exponential — slower | Complex biomedical ontologies |
| OWL-Full | Undecidable | Rarely used |

**ELK** is the standard OWL-EL reasoner. **ROBOT** wraps it for CLI use:

```bash
# Download ROBOT once
wget -O robot.jar \
  https://github.com/ontodev/robot/releases/latest/download/robot.jar

# Run ELK on the EQMGC TBox
java -jar robot.jar reason \
    --reasoner ELK \
    --input kg/output/eqmgc_tbox.ttl \
    --output kg/output/eqmgc_tbox_inferred.ttl

# Success = consistent. Failure = ROBOT prints the violating axiom.
```

The EQMGC TBox uses only subClassOf, domain, range, and class/property
declarations — no disjointness or cardinality axioms. ELK will find it
consistent on the first run.

\begin{notebox}
\textbf{Tip:} Run once, record the result, cite in the paper:
\textit{"Ontology consistency was verified using the ELK reasoner
(Kazakov et al. 2014)."}
\end{notebox}

\newpage

# Deployment on Virtuoso {#sec:deploy}

*Named graphs, loading Turtle files, the live SPARQL endpoint.*

---

## Named Graphs

A **named graph** is a set of triples with its own URI. It allows multiple
KGs to coexist in one triple store and be queried together or separately.

```
Virtuoso (rubalkhali.science)
┌─────────────────────────────────────────────────────┐
│  Graph: https://rubalkhali.science/kb/rak            │  companion KG
│  65.4M triples — sites, soil samples, amplicons      │
├─────────────────────────────────────────────────────┤
│  Graph: https://rubalkhali.science/kb/eqmgc          │  your KG
│  ~50K triples — cultures, genomes, clusters          │
└─────────────────────────────────────────────────────┘
                       │
                       ▼  same SPARQL endpoint
         https://rubalkhali.science/sparql
```

Query a specific graph with `FROM`, or span both with `GRAPH`:

```sparql
-- EQMGC only
SELECT ?genome FROM <https://rubalkhali.science/kb/eqmgc>
WHERE { ?genome a rak:RAK_0000203 . }

-- Cross-graph: cultures linked to sites in the companion KG
SELECT ?site ?culture
WHERE {
    GRAPH <https://rubalkhali.science/kb/rak>
        { ?envSample sio:SIO_000244 ?site . }
    GRAPH <https://rubalkhali.science/kb/eqmgc>
        { ?culture sio:SIO_000244 ?envSample . }
}
```

## Loading into Virtuoso

Your PI runs these `isql` commands on the rubalkhali.science server:

```bash
# 1. Copy files to server
scp kg/output/eqmgc_*.ttl user@rubalkhali.science:/path/to/rdf/

# 2. Connect to Virtuoso
isql-v 1111 dba dba_password

# 3. Load each file into the named graph
SQL> DB.DBA.TTLP_MT (
       file_to_string_output('/path/to/rdf/eqmgc_tbox.ttl'),
       '', 'https://rubalkhali.science/kb/eqmgc', 255);
SQL> DB.DBA.TTLP_MT (
       file_to_string_output('/path/to/rdf/eqmgc_cultures.ttl'),
       '', 'https://rubalkhali.science/kb/eqmgc', 255);
# ... repeat for each file ...

# 4. Verify triple count
SQL> SPARQL SELECT COUNT(*)
     FROM <https://rubalkhali.science/kb/eqmgc>
     WHERE { ?s ?p ?o };
```

Alternatively, merge all files first:

```bash
cat kg/output/eqmgc_*.ttl > kg/output/eqmgc_full.ttl
```

## What the Paper Section Needs

The "Semantic Data Resource" section (~400 words):

1. **One paragraph** — KG structure: standalone OWL 2 DL, `rak:` namespace,
   new classes RAK\_0000200–0000213, SIO upper ontology, ENVO/MICRO annotations
2. **One sentence** — *"Ontology consistency verified using the ELK reasoner."*
3. **One sentence** — *"Data integrity confirmed using ShEx validation schemas."*
4. **SPARQL endpoint URL** and named graph IRI
5. **2–3 SPARQL examples** from `kg/README.md`
6. **Zenodo DOI** for the Turtle files
7. **Triple counts** per module (from generator script output)

\begin{notebox}
\textbf{Tip:} For Zenodo — deposit \texttt{eqmgc\_full.ttl} + the 5 individual
\texttt{.ttl} files + the 5 \texttt{.shex} files + \texttt{kg/README.md}.
License: CC-BY 4.0. Record the DOI before paper submission.
\end{notebox}

---

\newpage

# Quick Reference

## New EQMGC Classes (RAK\_0000200+)

| ID | Label | Parent |
|---|---|---|
| RAK_0000200 | culture sample | sio:SIO_001050 |
| RAK_0000201 | isolation culture | RAK_0000200 |
| RAK_0000202 | enrichment culture | RAK_0000200 |
| RAK_0000203 | genome assembly | sio:SIO_000089 |
| RAK_0000204 | metagenome-assembled genome | RAK_0000203 |
| RAK_0000205 | genome assembly process | RAK_0000070 |
| RAK_0000206 | genome quality assessment process | RAK_0000070 |
| RAK_0000207 | genome completeness measurement value | sio:SIO_000070 |
| RAK_0000208 | genome contamination measurement value | sio:SIO_000070 |
| RAK_0000209 | BUSCO completeness measurement value | sio:SIO_000070 |
| RAK_0000210 | dRep species cluster | sio:SIO_001096 |
| RAK_0000211 | sequencing run | RAK_0000070 |
| RAK_0000212 | ONT sequencing run | RAK_0000211 |
| RAK_0000213 | PacBio sequencing run | RAK_0000211 |

## New EQMGC Properties (RAK\_2000100+)

| ID | Label | Type | Range |
|---|---|---|---|
| RAK_2000100 | hasCompleteness | datatype | xsd:double |
| RAK_2000101 | hasContamination | datatype | xsd:double |
| RAK_2000102 | hasBUSCOCompleteness | datatype | xsd:double |
| RAK_2000103 | hasQualityTier | datatype | xsd:string |
| RAK_2000104 | hasCultureMedium | object | MICRO term IRI |
| RAK_2000105 | isRepresentativeOf | object | RAK_0000210 |

## KG Module Summary

| Module | Script | Input | Output file | Records |
|---|---|---|---|---|
| TBox | `01_generate_tbox.py` | — | `eqmgc_tbox.ttl` | 14 classes, 6 props |
| Sites + env samples | `02_generate_sites_env_samples.py` | `env_samples.tsv` | `eqmgc_sites_env_samples.ttl` | 36 env samples, 4 sites |
| Culture samples | `03_generate_culture_samples.py` | 3 metadata TSVs | `eqmgc_cultures.ttl` | 326 cultures |
| Assemblies + runs | `04_generate_assemblies.py` | `catalogue.tsv`, `reads_runs.tsv` | `eqmgc_assemblies.ttl` | 723 genomes, 349 runs |
| dRep clusters | `05_generate_drep_clusters.py` | `Cdb.csv`, `Wdb.csv` | `eqmgc_drep_clusters.ttl` | 171 clusters |

## Workflow Checklist

- [ ] `conda activate kg`
- [ ] Run 5 generator scripts
- [ ] Run ShEx validation on all 4 data modules
- [ ] Run ELK consistency check on TBox
- [ ] Merge: `cat kg/output/eqmgc_*.ttl > kg/output/eqmgc_full.ttl`
- [ ] Deposit on Zenodo — record DOI
- [ ] Load into Virtuoso named graph `https://rubalkhali.science/kb/eqmgc`
- [ ] Verify triple count via SPARQL
- [ ] Write paper section with DOI, endpoint URL, triple counts, SPARQL examples

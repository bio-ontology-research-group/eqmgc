#!/usr/bin/env python3
"""
Generate the EQMGC Knowledge Graph Crash Course Jupyter Notebook.

Run from the eqmgc/ root:
    conda activate kg
    python3 kg/generate_course.py

Output: kg/KG_crash_course.ipynb
"""

import json
from pathlib import Path


# ─── Cell builders ────────────────────────────────────────────────────────────

def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": [text]}

def code(text: str) -> dict:
    return {
        "cell_type": "code", "execution_count": None,
        "metadata": {}, "outputs": [], "source": [text.strip()]
    }

def note(text: str, kind: str = "note") -> str:
    labels = {
        "note":    "NOTE",
        "key":     "KEY CONCEPT",
        "warning": "IMPORTANT",
        "tip":     "TIP",
        "example": "EXAMPLE",
    }
    label = labels.get(kind, "NOTE")
    # blockquote — renders cleanly in any VS Code theme
    lines = text.strip().split("\n")
    quoted = "\n".join(f"> {l}" for l in lines)
    return f"> **{label}:** {lines[0]}" if len(lines) == 1 else f"> **{label}:**\n>\n" + "\n".join(f"> {l}" for l in lines)

def section_header(number: str, title: str, subtitle: str) -> str:
    return f"---\n\n# Section {number} — {title}\n\n_{subtitle}_\n"

def subsection(number: str, title: str) -> str:
    return f"## {number} · {title}"

def diagram(lines: list) -> str:
    content = "\n".join(lines)
    return f"```\n{content}\n```"

def table(headers: list, rows: list) -> str:
    sep = "|".join("---" for _ in headers)
    head = "| " + " | ".join(headers) + " |"
    divider = "| " + sep + " |"
    body = "\n".join("| " + " | ".join(str(c) for c in row) + " |" for row in rows)
    return f"{head}\n{divider}\n{body}"


# ─── Notebook cells ────────────────────────────────────────────────────────────

CELLS = []

# ══════════════════════════════════════════════════════════════════════════════
# TITLE + TOC
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(
    "# EQMGC Knowledge Graph — Crash Course\n\n"
    "**From first principles to deployment.** Every concept explained — no background assumed.\n\n"
    "> Topics covered: RDF · OWL · SIO · ENVO · MICRO · GeoSPARQL · SPARQL · ShEx · ELK · Virtuoso\n\n"
    "---"
))

CELLS.append(md(
    "## Table of Contents\n\n"
    "| # | Section | What you will learn |\n"
    "|---|---------|---------------------|\n"
    "| 0 | [Core Concepts](#0--core-concepts) | KG, ontology, schema, classes, instances, properties, domain/range, hierarchy, open-world assumption |\n"
    "| 1 | [The RDF Data Model](#1--the-rdf-data-model) | Triples, URIs, literals, the RDF graph |\n"
    "| 2 | [Namespaces, IRIs & Turtle](#2--namespaces-iris--turtle-syntax) | Prefixes, `;` `,` `.` rules, datatypes, valid Turtle |\n"
    "| 3 | [OWL: TBox and ABox](#3--owl-tbox-and-abox) | Ontology layers, subClassOf, named individuals |\n"
    "| 4 | [The Vocabularies You Use](#4--the-vocabularies-you-use) | SIO, ENVO, MICRO, GeoSPARQL, Dublin Core |\n"
    "| 5 | [The SIO Measurement Pattern](#5--the-sio-measurement-pattern) | Why it exists, how it works, full implementation |\n"
    "| 6 | [EQMGC Modules, One by One](#6--eqmgc-modules-one-by-one) | The derivation chain, every module explained |\n"
    "| 7 | [SPARQL](#7--sparql) | SELECT, WHERE, FILTER, OPTIONAL, aggregates |\n"
    "| 8 | [ShEx Validation](#8--shex-validation) | Shape constraints, cardinality, validating your data |\n"
    "| 9 | [OWL Reasoning with ELK](#9--owl-reasoning-with-elk) | What a reasoner does, consistency checking |\n"
    "| 10 | [Deployment on Virtuoso](#10--deployment-on-virtuoso) | Named graphs, loading commands, SPARQL endpoint |\n\n"
    "> **Setup:** `conda activate kg` before running any code cell.\n\n"
    "---"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 0 — CORE CONCEPTS
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "0", "Core Concepts",
    "The vocabulary of knowledge graphs — classes, instances, relations, schema, hierarchy, and more"
)))

CELLS.append(md(
    subsection("0.1", "What is a Knowledge Graph?") + "\n\n"
    "A **knowledge graph** is a network of real-world entities and the relationships between them, "
    "where both entities *and* relationships are first-class objects with their own identities and meaning.\n\n"
    "Unlike a relational database (fixed tables), a knowledge graph stores **facts** as "
    "direct, named connections between things.\n\n"
    + table(
        ["Feature", "Relational DB", "Property Graph", "RDF Knowledge Graph"],
        [
            ["Structure", "Tables, rows, columns", "Nodes + edges with properties", "Triples: subject → predicate → object"],
            ["Schema", "Rigid, defined upfront", "Flexible, optional", "Declarative — schema is data"],
            ["Identifiers", "Local auto-increment IDs", "Local IDs", "Global URIs — unique across the web"],
            ["Merging data", "Requires ETL + schema matching", "Possible with ETL", "Native — same URI = same thing"],
            ["Inference", "None built in", "Plugins", "Built in via OWL + reasoners"],
            ["Query language", "SQL", "Cypher / Gremlin", "SPARQL"],
        ]
    ) + "\n\n"
    "> **KEY CONCEPT:** The power of a KG: because every entity uses a global URI, you can merge two "
    "knowledge graphs by loading them together — anything sharing the same URI is automatically linked. "
    "This is why the EQMGC KG can reference the companion RAK paper's sites using the same `rak:site_59` IRI."
))

CELLS.append(md(
    subsection("0.2", "Ontology vs Schema vs Knowledge Base") + "\n\n"
    "These terms are related but distinct. Confusion here causes confusion everywhere else.\n\n"
    + table(
        ["Term", "What it describes", "EQMGC example"],
        [
            ["**Schema**", "Structure of data: what fields exist and their types", "Columns in `catalogue.tsv`"],
            ["**Vocabulary**", "Shared set of named concepts and properties with agreed meaning", "SIO, ENVO, Dublin Core"],
            ["**Ontology**", "Formal vocabulary + logical axioms: concepts, relations, what can be inferred", "`rakpr_tbox.ttl`: CultureSample, hasQualityTier, etc."],
            ["**Knowledge Base**", "Ontology + all the data (facts) that conform to it", "All 5 Turtle files together"],
            ["**Knowledge Graph**", "Knowledge base as a queryable graph", "The SPARQL endpoint at rubalkhali.science"],
        ]
    ) + "\n\n"
    "> **NOTE:** When you say 'the EQMGC knowledge graph', you mean: `rakpr_tbox.ttl` (the ontology) + "
    "the 4 data Turtle files (the data) + the ability to query it — all of it together."
))

CELLS.append(md(
    subsection("0.3", "Nodes and Edges — The Graph Structure") + "\n\n"
    "Every piece of knowledge in a KG is a **triple**: a directed, labelled edge between two nodes.\n\n"
    + diagram([
        "  Subject              Predicate                 Object",
        "  ──────────────────   ───────────────────────   ─────────────────────────",
        "  rak:cs_MR59-1        sio:SIO_000244             rak:es_59-MR-WR1",
        "  (culture sample)     (isDerivedFrom)            (environmental sample)",
        "",
        "  In English: 'culture sample MR59-1  isDerivedFrom  env sample 59-WR1'",
    ]) + "\n\n"
    "The three positions:\n\n"
    "- **Subject** — the thing being described (always a URI)\n"
    "- **Predicate** — the relationship or property (always a URI)\n"
    "- **Object** — the related thing or value (URI or literal)\n\n"
    "> **TIP:** A blank node is an anonymous resource — it has no URI, only a local identifier. "
    "The EQMGC KG avoids them in favour of named URIs for better queryability."
))

CELLS.append(md(
    subsection("0.4", "Classes vs Instances") + "\n\n"
    "This is the most fundamental distinction in knowledge representation.\n\n"
    "A **class** is a concept — a type, a category. It says *what kind of thing* something is.\n"
    "An **instance** (or **individual**) is a specific, concrete member of a class.\n\n"
    + diagram([
        "  CLASSES  (concepts, blueprints)",
        "  ─────────────────────────────────────────────────────────────",
        "  sio:SIO_001050          ← 'Specimen' from SIO ontology",
        "  rak:RAK_0000200         ← 'CultureSample' (your new class)",
        "  rak:RAK_0000201         ← 'IsolationCulture'",
        "",
        "  INSTANCES  (specific real things)",
        "  ─────────────────────────────────────────────────────────────",
        "  rak:cs_MR59-1           ← a specific culture sample",
        "  rak:cs_CO-8             ← another specific culture sample",
        "  rak:genome_C-1_1        ← a specific genome assembly",
    ]) + "\n\n"
    "The link between an instance and its class is expressed with `rdf:type`:\n\n"
    "```turtle\n"
    "rak:cs_MR59-1  rdf:type  rak:RAK_0000201 .   # MR59-1 is an IsolationCulture\n"
    "```\n\n"
    "An instance can belong to **multiple classes simultaneously**:\n\n"
    "```turtle\n"
    "rak:cs_MR59-1  rdf:type  rak:RAK_0000201 ,   # IsolationCulture\n"
    "                         rak:RAK_0000200 ,   # CultureSample\n"
    "                         owl:NamedIndividual . \n"
    "```\n\n"
    "> **TIP:** `sio:SIO_001050` (Specimen) doesn't need to be asserted — a reasoner infers it "
    "because `IsolationCulture subClassOf CultureSample subClassOf sio:SIO_001050`. "
    "The EQMGC KG asserts it explicitly anyway for clarity."
))

CELLS.append(md(
    subsection("0.5", "Properties: Object vs Datatype") + "\n\n"
    "A **property** is a named relationship. In OWL there are exactly two kinds:\n\n"
    + table(
        ["Type", "Connects", "Object is", "EQMGC example"],
        [
            ["**Object property**", "instance → instance", "A URI (another node)", "`isDerivedFrom`: culture → env sample"],
            ["**Datatype property**", "instance → value", "A literal (number, string, date)", "`hasCompleteness`: measurement → 95.2"],
        ]
    ) + "\n\n"
    "**Object properties in your KG:**\n\n"
    "| Property URI | Label | Connects |\n"
    "|---|---|---|\n"
    "| `sio:SIO_000244` | isDerivedFrom | culture → env sample; genome → culture |\n"
    "| `sio:SIO_000229` | hasOutput | QC process → measurement value |\n"
    "| `sio:SIO_000291` | hasTarget | process → genome being assessed |\n"
    "| `sio:SIO_000008` | hasAttribute | entity → ENVO/quality node |\n"
    "| `sio:SIO_000059` | hasMember | dRep cluster → genome |\n"
    "| `rak:RAK_2000104` | hasCultureMedium | culture sample → MICRO term |\n"
    "| `rak:RAK_2000105` | isRepresentativeOf | genome → dRep cluster |\n\n"
    "**Datatype properties in your KG:**\n\n"
    "| Property URI | Label | Range |\n"
    "|---|---|---|\n"
    "| `rak:RAK_2000100` | hasCompleteness | `xsd:double` |\n"
    "| `rak:RAK_2000101` | hasContamination | `xsd:double` |\n"
    "| `rak:RAK_2000102` | hasBUSCOCompleteness | `xsd:double` |\n"
    "| `rak:RAK_2000103` | hasQualityTier | `xsd:string` (HQ / NC / MQ) |\n"
    "| `dc:identifier` | identifier | `xsd:string` |\n"
    "| `dc:date` | date | `xsd:date` |"
))

CELLS.append(md(
    subsection("0.6", "Domain and Range") + "\n\n"
    "Every property declares:\n"
    "- **Domain** — what *type* the subject must be\n"
    "- **Range** — what *type* the object must be (or what datatype)\n\n"
    + diagram([
        "  Property: rak:RAK_2000100  (hasCompleteness)",
        "",
        "  Domain  ──►  rak:RAK_0000207   (genome completeness measurement value)",
        "  Range   ──►  xsd:double         (a decimal number, e.g. 95.2)",
        "",
        "  Property: sio:SIO_000244  (isDerivedFrom)",
        "",
        "  Domain  ──►  sio:SIO_001050    (Specimen — any specimen)",
        "  Range   ──►  owl:Thing          (anything — range is open)",
    ]) + "\n\n"
    "Domain and range serve two purposes:\n"
    "1. **Documentation** — make the intended use of a property explicit\n"
    "2. **Inference** — a reasoner can infer types from property usage\n\n"
    "> **KEY CONCEPT:** If a reasoner sees `rak:cs_MR59-1 sio:SIO_000244 rak:es_59-WR1` and knows "
    "the domain of `isDerivedFrom` is `sio:SIO_001050`, it infers that `rak:cs_MR59-1` is a "
    "`sio:SIO_001050` (Specimen) — even if you never asserted it."
))

CELLS.append(md(
    subsection("0.7", "Class Hierarchy and Inheritance") + "\n\n"
    "`rdfs:subClassOf` is the backbone of every ontology. If B subClassOf A:\n"
    "- Every instance of B is automatically also an instance of A\n"
    "- All properties valid for A are valid for B\n"
    "- All axioms on A apply to B\n\n"
    + diagram([
        "  sio:SIO_001050  (Specimen)                 ← from the SIO ontology",
        "        │",
        "        └── rak:RAK_0000200  (CultureSample) ← your new class",
        "                  │",
        "                  ├── rak:RAK_0000201  (IsolationCulture)",
        "                  └── rak:RAK_0000202  (EnrichmentCulture)",
        "",
        "  sio:SIO_000089  (Dataset)                  ← from SIO",
        "        │",
        "        └── rak:RAK_0000203  (GenomeAssembly)",
        "                  │",
        "                  └── rak:RAK_0000204  (MAG)",
    ]) + "\n\n"
    "In Turtle:\n\n"
    "```turtle\n"
    "rak:RAK_0000201  rdfs:subClassOf  rak:RAK_0000200 .  # IsolationCulture subClassOf CultureSample\n"
    "rak:RAK_0000200  rdfs:subClassOf  sio:SIO_001050 .   # CultureSample subClassOf Specimen\n"
    "```\n\n"
    "> **KEY CONCEPT:** A query for all `sio:SIO_001050` (Specimen) returns culture samples too — "
    "if the reasoner has materialized the hierarchy. This is the hierarchy's main value: "
    "write general queries, get specific results."
))

CELLS.append(md(
    subsection("0.8", "The Open World Assumption (OWA)") + "\n\n"
    "This is the biggest conceptual shift from databases to knowledge graphs.\n\n"
    + table(
        ["Assumption", "Databases (Closed World)", "Knowledge Graphs (Open World)"],
        [
            ["Missing data means...", "The data does not exist (NULL)", "We don't know whether it exists or not"],
            ["'Get all X without Y'", "Returns rows where Y is NULL", "Cannot be answered reliably"],
            ["Completeness", "Database is assumed complete", "KG is always assumed partial"],
            ["Contradiction", "Error — not allowed", "Two graphs can assert different things"],
        ]
    ) + "\n\n"
    "**Practical consequence:** if `rak:cs_MR59-1` has no `hasCultureMedium` triple, "
    "the KG does **not** conclude MR59-1 has no culture medium — it just doesn't know.\n\n"
    "> **KEY CONCEPT:** This is why ShEx validation (Section 8) is critical. "
    "ShEx lets you explicitly enforce 'every culture sample MUST have a culture medium' as a validation rule, "
    "compensating for the OWA with explicit data quality checks.\n\n"
    "> **NOTE:** The OWA is a feature, not a bug. It allows merging incomplete knowledge from multiple sources. "
    "The EQMGC KG and the companion RAK KG coexist in the same triple store — "
    "each contributes what it knows, and together they are richer."
))

CELLS.append(md(
    subsection("0.9", "Summary — EQMGC in These Terms") + "\n\n"
    "Before moving to syntax, map every concept to your actual data:\n\n"
    + table(
        ["Concept", "Abstract definition", "EQMGC example"],
        [
            ["**Class**", "A named type or category", "`RAK_0000201` (IsolationCulture), `RAK_0000203` (GenomeAssembly)"],
            ["**Instance**", "A specific member of a class", "`rak:cs_MR59-1`, `rak:genome_C-1_1`"],
            ["**Object property**", "Named relation between two instances", "`isDerivedFrom`, `hasMember`, `hasCultureMedium`"],
            ["**Datatype property**", "Named relation from instance to value", "`hasCompleteness`, `hasQualityTier`"],
            ["**Domain**", "The type the subject must be to use a property", "`hasCompleteness` domain: `RAK_0000207`"],
            ["**Range**", "The type (or datatype) of the object", "`hasCompleteness` range: `xsd:double`"],
            ["**subClassOf**", "Class A is a more specific kind of class B", "`IsolationCulture → CultureSample → sio:SIO_001050`"],
            ["**Schema / Ontology (TBox)**", "Definitions of all classes and properties", "`rakpr_tbox.ttl`"],
            ["**Data (ABox)**", "Actual instances and their property values", "`rakpr_cultures.ttl`, `rakpr_assemblies.ttl`, ..."],
            ["**Open World**", "Absence of a fact ≠ the fact is false", "No `hasCultureMedium` → unknown, not absent"],
        ]
    )
))

CELLS.append(code(
    "# Section 0 — Illustrative: mapping core concepts to Python dicts (no rdflib yet)\n"
    "# This shows the structure before we introduce the syntax.\n\n"
    "# A CLASS definition\n"
    "isolation_culture_class = {\n"
    "    'id':     'rak:RAK_0000201',\n"
    "    'label':  'isolation culture',\n"
    "    'parent': 'rak:RAK_0000200',   # subClassOf CultureSample\n"
    "    'type':   'owl:Class'\n"
    "}\n\n"
    "# An INSTANCE with an object property and a datatype property\n"
    "mr59_1 = {\n"
    "    'id':                'rak:cs_MR59-1',\n"
    "    'rdf:type':          'rak:RAK_0000201',      # IsolationCulture (class)\n"
    "    'isDerivedFrom':     'rak:es_59-MR-WR1',     # object property → another instance\n"
    "    'collection_date':   '2023-03-20',           # datatype property → literal\n"
    "    'hasCultureMedium':  'obo:MICRO_0000113',    # object property → MICRO term (TSB)\n"
    "}\n\n"
    "# The TBox says what RAK_0000201 means.\n"
    "# The ABox says that MR59-1 is one.\n"
    "# In Section 3 we will write this properly in OWL/Turtle.\n\n"
    "print('Class:', isolation_culture_class['id'], '  subClassOf:', isolation_culture_class['parent'])\n"
    "print('Instance:', mr59_1['id'], '  rdf:type:', mr59_1['rdf:type'])\n"
    "print('Derived from:', mr59_1['isDerivedFrom'])\n"
    "print('Culture medium:', mr59_1['hasCultureMedium'])"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — RDF DATA MODEL
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "1", "The RDF Data Model",
    "Triples, URIs, literals — the universal language of knowledge graphs"
)))

CELLS.append(md(
    subsection("1.1", "The Triple — Subject · Predicate · Object") + "\n\n"
    "RDF (Resource Description Framework) has exactly one construct: the **triple**.\n\n"
    + diagram([
        "   Subject           Predicate             Object",
        "  ──────────────    ──────────────────    ──────────────────",
        "  rak:cs_MR59-1     sio:SIO_000244         rak:es_59-WR1",
        "  (the thing)       (the relationship)     (the related thing)",
        "",
        "  Reading: 'culture sample MR59-1  isDerivedFrom  env sample 59-WR1'",
    ]) + "\n\n"
    "A collection of triples forms a **graph**. Every triple is one edge.\n\n"
    + table(
        ["Position", "Can be", "Example"],
        [
            ["Subject", "IRI or blank node", "`rak:cs_MR59-1`"],
            ["Predicate", "IRI only", "`sio:SIO_000244`"],
            ["Object", "IRI, blank node, or literal", "`rak:es_59-WR1` or `95.2`"],
        ]
    )
))

CELLS.append(md(
    subsection("1.2", "URIs — Why Everything Has a Global Name") + "\n\n"
    "In a database, a row is identified by a local integer (`id = 42`). "
    "That ID means nothing outside that database. Two databases can both have `id = 42` and mean different things.\n\n"
    "In RDF, every resource is identified by a **URI** — a globally unique name.\n\n"
    + diagram([
        "  Local ID (database)            Global URI (RDF)",
        "  ──────────────────────────     ─────────────────────────────────────────────────",
        "  id = 42  ← collision possible  https://rubalkhali.science/kb/cs_MR59-1",
        "  id = 42                        https://ebi.ac.uk/samples/ERS29724490",
        "  id = 42                        http://purl.obolibrary.org/obo/ENVO_01000179",
        "                                 Each is globally unique — unambiguous forever.",
    ]) + "\n\n"
    "> **KEY CONCEPT:** If your KG and the companion RAK KG both reference `rak:site_59`, "
    "they are referring to the *same* thing, and merging the two KGs is automatic.\n\n"
    "> **NOTE:** A URI does not need to resolve to a web page — it just needs to be globally unique. "
    "The `rak:` namespace is used because the domain is owned and controlled, ensuring uniqueness."
))

CELLS.append(md(
    subsection("1.3", "Literals — Plain Values") + "\n\n"
    "Not everything is a resource. Numbers, strings, and dates are **literals**.\n\n"
    "```turtle\n"
    "rak:cs_MR59-1        dc:date           \"2023-03-20\"^^xsd:date .    # a date\n"
    "rak:qcval_completeness  rak:RAK_2000100  \"95.2\"^^xsd:double .       # a decimal\n"
    "rak:cs_MR59-1        dc:identifier     \"MR59-1\"^^xsd:string .      # a string\n"
    "rak:cs_MR59-1        rdfs:label        \"Isolation culture MR59-1\"@en . # with language\n"
    "```\n\n"
    "Common XSD datatypes:\n\n"
    "| Datatype | Used for | Example |\n"
    "|---|---|---|\n"
    "| `xsd:string` | Text | `\"HQ\"` |\n"
    "| `xsd:double` | Decimal numbers | `95.2` |\n"
    "| `xsd:integer` | Whole numbers | `171` |\n"
    "| `xsd:date` | ISO 8601 dates | `\"2023-03-20\"` |\n"
    "| `xsd:boolean` | True/false | `true` |\n"
    "| `geo:wktLiteral` | WKT geometry | `\"POINT(54.6 20.6)\"` |"
))

CELLS.append(code(
    "# Section 1 — Your first RDF graph in Python\n"
    "from rdflib import Graph, Namespace, Literal\n"
    "from rdflib.namespace import RDF, RDFS, OWL\n\n"
    "RAK = Namespace('https://rubalkhali.science/kb/')\n"
    "SIO = Namespace('http://semanticscience.org/resource/')\n\n"
    "g = Graph()\n"
    "g.bind('rak', RAK)\n"
    "g.bind('sio', SIO)\n\n"
    "# Three triples: type, isDerivedFrom, label\n"
    "MR59_1     = RAK['cs_MR59-1']\n"
    "ENV_59_WR1 = RAK['es_59-MR-WR1']\n\n"
    "g.add((MR59_1, RDF.type,           RAK['RAK_0000201']))\n"
    "g.add((MR59_1, SIO['SIO_000244'],  ENV_59_WR1))\n"
    "g.add((MR59_1, RDFS.label,         Literal('Isolation culture MR59-1', lang='en')))\n\n"
    "print(f'Graph has {len(g)} triples — serialized as Turtle:\\n')\n"
    "print(g.serialize(format='turtle'))"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — NAMESPACES, IRIs, TURTLE
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "2", "Namespaces, IRIs & Turtle Syntax",
    "Writing and reading RDF in Turtle format — the syntax you will see everywhere"
)))

CELLS.append(md(
    subsection("2.1", "Prefixes and Namespaces") + "\n\n"
    "Full URIs are verbose. Prefixes let you abbreviate namespace URIs.\n\n"
    "```turtle\n"
    "# Without prefixes — impossible to read\n"
    "<https://rubalkhali.science/kb/cs_MR59-1>\n"
    "    <http://www.w3.org/1999/02/22-rdf-syntax-ns#type>\n"
    "    <https://rubalkhali.science/kb/RAK_0000201> .\n\n"
    "# With prefixes — readable\n"
    "@prefix rak: <https://rubalkhali.science/kb/> .\n"
    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n\n"
    "rak:cs_MR59-1  rdf:type  rak:RAK_0000201 .\n"
    "```\n\n"
    "`rak:cs_MR59-1` expands to `https://rubalkhali.science/kb/cs_MR59-1`. "
    "Prefixes are purely syntactic sugar — they don't change meaning.\n\n"
    "> **IMPORTANT:** Prefixes are local to the file. What matters is the full URI. "
    "Never redefine standard prefixes `rdf:`, `rdfs:`, `owl:`, `xsd:`."
))

CELLS.append(md(
    subsection("2.2", "Turtle Syntax Rules") + "\n\n"
    "Three punctuation marks do all the work:\n\n"
    + table(
        ["Symbol", "Meaning", "Example"],
        [
            ["`.` (period)", "End of all triples for this subject", "`... rak:RAK_0000201 .`"],
            ["`;` (semicolon)", "Same subject, new predicate+object", "Multiple properties on one resource"],
            ["`,` (comma)", "Same subject+predicate, new object", "Multiple types on one resource"],
        ]
    ) + "\n\n"
    "**Semicolons** — multiple properties on the same subject:\n\n"
    "```turtle\n"
    "rak:cs_MR59-1\n"
    "    rdf:type        rak:RAK_0000201 ;         # type\n"
    "    rdfs:label      \"Isolation culture MR59-1\"@en ;\n"
    "    sio:SIO_000244  rak:es_59-MR-WR1 ;        # isDerivedFrom\n"
    "    dc:date         \"2023-03-20\"^^xsd:date .  # last triple ends with .\n"
    "```\n\n"
    "**Commas** — same subject and predicate, multiple objects:\n\n"
    "```turtle\n"
    "rak:cs_MR59-1  rdf:type\n"
    "    rak:RAK_0000201 ,     # IsolationCulture\n"
    "    rak:RAK_0000200 ,     # CultureSample\n"
    "    owl:NamedIndividual . \n"
    "```\n\n"
    "**Shorthand:** `a` means `rdf:type`:\n\n"
    "```turtle\n"
    "rak:cs_MR59-1  a  rak:RAK_0000201 .   # same as rdf:type\n"
    "```"
))

CELLS.append(code(
    "# Section 2 — Parse Turtle and inspect the result\n"
    "from rdflib import Graph\n\n"
    "turtle_data = '''\n"
    "@prefix rak:  <https://rubalkhali.science/kb/> .\n"
    "@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    "@prefix owl:  <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix sio:  <http://semanticscience.org/resource/> .\n"
    "@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .\n"
    "@prefix dc:   <http://purl.org/dc/elements/1.1/> .\n\n"
    "rak:cs_MR59-1  a  rak:RAK_0000201, owl:NamedIndividual ;\n"
    "    rdfs:label     \"Isolation culture MR59-1\"@en ;\n"
    "    sio:SIO_000244 rak:es_59-MR-WR1 ;\n"
    "    dc:date        \"2023-03-20\"^^xsd:date .\n"
    "'''\n\n"
    "g = Graph()\n"
    "g.parse(data=turtle_data, format='turtle')\n\n"
    "print(f'Parsed {len(g)} triples')\n\n"
    "# Inspect: what type is MR59-1?\n"
    "from rdflib import Namespace, RDF\n"
    "RAK = Namespace('https://rubalkhali.science/kb/')\n"
    "print('\\nTypes of MR59-1:')\n"
    "for t in g.objects(RAK['cs_MR59-1'], RDF.type):\n"
    "    print(f'  {t}')\n\n"
    "print('\\nRound-trip serialization:')\n"
    "print(g.serialize(format='turtle'))"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — OWL: TBOX AND ABOX
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "3", "OWL: TBox and ABox",
    "The two layers of every knowledge graph — schema definitions and data assertions"
)))

CELLS.append(md(
    subsection("3.1", "What is OWL?") + "\n\n"
    "OWL (Web Ontology Language) is the standard language for writing ontologies. "
    "It extends RDF with richer constructs for class relationships, property constraints, "
    "and logical axioms that a reasoner can use to infer new facts.\n\n"
    "OWL is itself expressed as RDF triples — an OWL ontology is a valid RDF graph.\n\n"
    + table(
        ["Layer", "Standard", "Adds"],
        [
            ["RDF", "W3C RDF 1.1", "The triple model — subject, predicate, object"],
            ["RDFS", "W3C RDF Schema", "Class/property hierarchy: subClassOf, domain, range"],
            ["OWL", "W3C OWL 2", "Richer axioms: restrictions, cardinality, disjointness, reasoning"],
        ]
    ) + "\n\n"
    "Each layer is a superset of the previous. The EQMGC KG uses **OWL 2 DL** — "
    "a decidable subset where ELK reasoning is guaranteed to terminate.\n\n"
    "> **NOTE:** In practice, the EQMGC TBox uses mostly RDFS (subClassOf, domain, range) plus "
    "OWL declarations (NamedIndividual, ObjectProperty, DatatypeProperty). "
    "The 'DL' designation matters mainly for the reasoner — it confirms the ontology is in a profile "
    "where consistency checking is meaningful."
))

CELLS.append(md(
    subsection("3.2", "TBox — The Terminology Box (Schema / Ontology)") + "\n\n"
    "The **TBox** contains the definitions: what classes exist, what properties exist, "
    "how they relate to each other. Everything in `rakpr_tbox.ttl` is TBox.\n\n"
    + diagram([
        "  TBox  (rakpr_tbox.ttl)  — definitions",
        "  ─────────────────────────────────────────────────────────",
        "  RAK_0000201   is a Class",
        "  RAK_0000201   has label 'isolation culture'",
        "  RAK_0000201   subClassOf  RAK_0000200",
        "  RAK_0000200   subClassOf  sio:SIO_001050",
        "",
        "  RAK_2000104   is an ObjectProperty",
        "  RAK_2000104   has label 'hasCultureMedium'",
        "  RAK_2000104   domain: RAK_0000200",
        "  RAK_2000104   range:  owl:Thing",
    ]) + "\n\n"
    "```turtle\n"
    "rak:RAK_0000201  a  owl:Class ;\n"
    "    rdfs:label       \"isolation culture\"@en ;\n"
    "    rdfs:subClassOf  rak:RAK_0000200 .\n\n"
    "rak:RAK_2000104  a  owl:ObjectProperty ;\n"
    "    rdfs:label   \"hasCultureMedium\"@en ;\n"
    "    rdfs:domain  rak:RAK_0000200 ;\n"
    "    rdfs:range   owl:Thing .\n"
    "```"
))

CELLS.append(md(
    subsection("3.3", "ABox — The Assertion Box (Data)") + "\n\n"
    "The **ABox** contains the facts: specific individuals, their types, and their property values. "
    "Everything in `rakpr_cultures.ttl`, `rakpr_assemblies.ttl`, etc. is ABox.\n\n"
    + diagram([
        "  ABox  (rakpr_cultures.ttl)  — facts about specific things",
        "  ─────────────────────────────────────────────────────────",
        "  rak:cs_MR59-1   rdf:type        RAK_0000201       ← instance's type",
        "  rak:cs_MR59-1   isDerivedFrom   rak:es_59-WR1     ← object property",
        "  rak:cs_MR59-1   hasCultureMed.  obo:MICRO_0000113 ← object property",
        "  rak:cs_MR59-1   dc:date         '2023-03-20'      ← datatype property",
    ]) + "\n\n"
    "**TBox and ABox work together:**\n"
    "- The TBox says *what* `RAK_0000201` means (isolation culture)\n"
    "- The ABox says *that* `MR59-1` is one\n"
    "- A reasoner combines them to answer: are all isolation cultures also specimens? "
    "(yes, by the subClassOf chain)\n\n"
    "> **TIP:** TBox and ABox can be in the same file or separate files — it doesn't matter to "
    "the triple store or reasoner. The EQMGC KG separates them for clarity: "
    "`rakpr_tbox.ttl` is the schema, everything else is data."
))

CELLS.append(md(
    subsection("3.4", "owl:NamedIndividual") + "\n\n"
    "In OWL, every instance should be declared as `owl:NamedIndividual`. "
    "This signals to reasoners that this URI represents a specific real thing (not a class).\n\n"
    "```turtle\n"
    "rak:cs_MR59-1  a  owl:NamedIndividual ,   # it's a specific thing\n"
    "                  rak:RAK_0000201 .        # of this type\n"
    "```\n\n"
    "All the generator scripts add this automatically:\n"
    "```python\n"
    "g.add((uri, RDF.type, OWL.NamedIndividual))\n"
    "```\n\n"
    "> **NOTE:** Without `owl:NamedIndividual`, some reasoners treat a URI ambiguously "
    "(is it a class? a property?). Declaring it explicitly removes that ambiguity."
))

CELLS.append(code(
    "# Section 3 — Building a TBox and ABox in Python\n"
    "from rdflib import Graph, Namespace, Literal\n"
    "from rdflib.namespace import RDF, RDFS, OWL, XSD, DC\n\n"
    "RAK = Namespace('https://rubalkhali.science/kb/')\n"
    "SIO = Namespace('http://semanticscience.org/resource/')\n"
    "OBO = Namespace('http://purl.obolibrary.org/obo/')\n\n"
    "# ── TBox: class and property definitions ─────────────────────────────────\n"
    "tbox = Graph()\n"
    "tbox.bind('rak', RAK); tbox.bind('sio', SIO)\n\n"
    "# Class: CultureSample\n"
    "tbox.add((RAK['RAK_0000200'], RDF.type,        OWL.Class))\n"
    "tbox.add((RAK['RAK_0000200'], RDFS.label,      Literal('culture sample', lang='en')))\n"
    "tbox.add((RAK['RAK_0000200'], RDFS.subClassOf, SIO['SIO_001050']))  # subClassOf Specimen\n\n"
    "# Subclass: IsolationCulture\n"
    "tbox.add((RAK['RAK_0000201'], RDF.type,        OWL.Class))\n"
    "tbox.add((RAK['RAK_0000201'], RDFS.label,      Literal('isolation culture', lang='en')))\n"
    "tbox.add((RAK['RAK_0000201'], RDFS.subClassOf, RAK['RAK_0000200']))\n\n"
    "# Object property: hasCultureMedium\n"
    "tbox.add((RAK['RAK_2000104'], RDF.type,    OWL.ObjectProperty))\n"
    "tbox.add((RAK['RAK_2000104'], RDFS.label,  Literal('hasCultureMedium', lang='en')))\n"
    "tbox.add((RAK['RAK_2000104'], RDFS.domain, RAK['RAK_0000200']))\n"
    "tbox.add((RAK['RAK_2000104'], RDFS.range,  OWL.Thing))\n\n"
    "# ── ABox: instance data ──────────────────────────────────────────────────\n"
    "abox = Graph()\n"
    "abox.bind('rak', RAK); abox.bind('sio', SIO); abox.bind('obo', OBO)\n\n"
    "cs = RAK['cs_MR59-1']\n"
    "abox.add((cs, RDF.type,             OWL.NamedIndividual))\n"
    "abox.add((cs, RDF.type,             RAK['RAK_0000201']))\n"
    "abox.add((cs, RDFS.label,           Literal('Isolation culture MR59-1', lang='en')))\n"
    "abox.add((cs, SIO['SIO_000244'],    RAK['es_59-MR-WR1']))\n"
    "abox.add((cs, RAK['RAK_2000104'],   OBO['MICRO_0000113']))\n"
    "abox.add((cs, DC.date,              Literal('2023-03-20', datatype=XSD.date)))\n\n"
    "print(f'TBox: {len(tbox)} triples')\n"
    "print(f'ABox: {len(abox)} triples')\n"
    "full_kg = tbox + abox\n"
    "print(f'Full KG: {len(full_kg)} triples')\n"
    "print()\n"
    "print(abox.serialize(format='turtle'))"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4 — THE VOCABULARIES
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "4", "The Vocabularies You Use",
    "SIO, ENVO, MICRO, GeoSPARQL, Dublin Core — what each term actually means"
)))

CELLS.append(md(
    subsection("4.1", "SIO — Semantic Science Integrated Ontology") + "\n\n"
    "SIO (`http://semanticscience.org/resource/`) is the **upper ontology** of your KG. "
    "It provides general scientific concepts reused across EQMGC and the companion RAK KG.\n\n"
    "Using SIO means your KG is interoperable with any other SIO-based resource, and reviewers "
    "familiar with SIO instantly understand the structure.\n\n"
    + table(
        ["SIO ID", "Label", "Type", "EQMGC use"],
        [
            ["SIO_001050", "specimen", "Class (superclass)", "Superclass of CultureSample"],
            ["SIO_000089", "dataset", "Class (superclass)", "Superclass of GenomeAssembly"],
            ["SIO_000070", "measurement value", "Class (superclass)", "Superclass of completeness/contamination values"],
            ["SIO_000127", "bioinformatic workflow", "Class (superclass)", "Superclass of assembly/QC processes"],
            ["SIO_001096", "collection", "Class (superclass)", "Superclass of dRep cluster"],
            ["SIO_000244", "isDerivedFrom", "Object property", "culture → env sample; genome → culture"],
            ["SIO_000229", "hasOutput", "Object property", "QC process → measurement value"],
            ["SIO_000230", "hasInput", "Object property", "QC process → genome"],
            ["SIO_000291", "hasTarget", "Object property", "process → entity being assessed"],
            ["SIO_000008", "hasAttribute", "Object property", "entity → ENVO/quality node"],
            ["SIO_000059", "hasMember", "Object property", "dRep cluster → member genome"],
            ["SIO_000221", "hasUnit", "Object property", "measurement value → unit (percent)"],
            ["SIO_000232", "isOutputOf", "Object property", "measurement value → process"],
        ]
    ) + "\n\n"
    "> **IMPORTANT:** SIO identifiers like `SIO_000244` have labels (isDerivedFrom) but the ontology "
    "is identified by the URI, not the label. Always use the URI in triples. Labels can change; URIs should not."
))

CELLS.append(md(
    subsection("4.2", "ENVO — Environment Ontology") + "\n\n"
    "ENVO (`http://purl.obolibrary.org/obo/ENVO_`) is the standard ontology for describing "
    "environments, biomes, habitats, and environmental materials.\n\n"
    "Your metadata TSVs contain ENVO terms in the format `desert biome [ENVO:01000179]`. "
    "The generator scripts parse these and create typed ENVO nodes linked to each sample.\n\n"
    + table(
        ["Label", "ENVO ID", "Column", "Sites"],
        [
            ["desert biome", "ENVO:01000179", "env_broad_scale", "All"],
            ["desert oasis", "ENVO:00000156", "env_local_scale", "Site 59"],
            ["saline pan", "ENVO:00000279", "env_local_scale", "Site 41"],
            ["campground", "ENVO:01000935", "env_local_scale", "Site 50 (thermophilic)"],
            ["pond water", "ENVO:00002228", "env_medium", "Site 59 isolates"],
            ["sediment", "ENVO:00002007", "env_medium", "Site 41 enrichments"],
            ["soil", "ENVO:00001998", "env_medium", "Several"],
        ]
    ) + "\n\n"
    "ENVO terms form a hierarchy: `desert oasis` is a subtype of `ecosystem`, which is a subtype of `biome`. "
    "A reasoner could infer that any sample from a desert oasis is from a desert biome."
))

CELLS.append(md(
    subsection("4.3", "MICRO, GeoSPARQL & Dublin Core") + "\n\n"
    "**MICRO — Microbiology Ontology** (`http://purl.obolibrary.org/obo/MICRO_`):\n"
    "Terms for microbiological culture media and growth conditions. "
    "Used for the `culture_medium_term` column in your metadata TSVs.\n\n"
    "| Label | MICRO ID | Medium description |\n"
    "|---|---|---|\n"
    "| Tryptic Soy Broth | MICRO:0000113 | General-purpose liquid medium |\n"
    "| Nutrient Agar | MICRO:0000553 | General-purpose solid medium |\n"
    "| NB-Pyruvate | MICRO:0000082 | Nutrient broth variant |\n"
    "| M9 minimal medium | MICRO:0002437 | Minimal salts + crude oil supplement |\n\n"
    "---\n\n"
    "**GeoSPARQL** (`http://www.opengis.net/ont/geosparql#`):\n"
    "OGC standard for geographic features in RDF. Your sites use `geo:asWKT` with WKT literals:\n\n"
    "```turtle\n"
    "rak:loc_site_59  a  sf:Point ;\n"
    "    geo:asWKT  \"POINT(54.635868 20.65626)\"^^geo:wktLiteral .\n"
    "```\n\n"
    "> **IMPORTANT:** WKT order is **longitude first, latitude second** (X Y), opposite of GPS convention.\n\n"
    "---\n\n"
    "**Dublin Core** (`dc:` = `http://purl.org/dc/elements/1.1/`):\n\n"
    "| Term | Used for |\n"
    "|---|---|\n"
    "| `dc:identifier` | sample name, ENA accession |\n"
    "| `dc:date` | collection date |\n"
    "| `dc:description` | GTDB taxonomy string, isolation source |\n"
))

CELLS.append(code(
    "# Section 4 — Parse ENVO terms from metadata strings\n"
    "import re\n"
    "from rdflib import Graph, Namespace, Literal\n"
    "from rdflib.namespace import RDF, RDFS, OWL\n\n"
    "ENVO = Namespace('http://purl.obolibrary.org/obo/ENVO_')\n"
    "RAK  = Namespace('https://rubalkhali.science/kb/')\n"
    "SIO  = Namespace('http://semanticscience.org/resource/')\n\n"
    "def parse_envo(term_string):\n"
    "    \"\"\"Extract ENVO URI from 'desert biome [ENVO:01000179]'.\"\"\"\n"
    "    match = re.search(r'ENVO:(\\d+)', term_string)\n"
    "    return ENVO[match.group(1)] if match else None\n\n"
    "# From metadata_isolates.tsv row for MR59-1\n"
    "envo_fields = {\n"
    "    'env_broad_scale': 'desert biome [ENVO:01000179]',\n"
    "    'env_local_scale': 'desert oasis [ENVO:00000156]',\n"
    "    'env_medium':      'pond water [ENVO:00002228]',\n"
    "}\n\n"
    "g = Graph()\n"
    "g.bind('envo', ENVO)\n"
    "g.bind('rak', RAK)\n\n"
    "cs = RAK['cs_MR59-1']\n"
    "for col, val in envo_fields.items():\n"
    "    uri = parse_envo(val)\n"
    "    if uri:\n"
    "        label = val.split('[')[0].strip()\n"
    "        node  = RAK[f'envo_MR59-1_{col}']\n"
    "        g.add((node, RDF.type,   OWL.NamedIndividual))\n"
    "        g.add((node, RDF.type,   uri))                  # typed as the ENVO class\n"
    "        g.add((node, RDFS.label, Literal(label, lang='en')))\n"
    "        g.add((cs,   SIO['SIO_000008'], node))          # sample hasAttribute ENVO node\n"
    "        print(f'{col}: {label}  →  {uri}')\n\n"
    "print(f'\\n{len(g)} triples generated')"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 5 — SIO MEASUREMENT PATTERN
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "5", "The SIO Measurement Pattern",
    "The design pattern for all quantitative data — why it exists and how it works"
)))

CELLS.append(md(
    subsection("5.1", "Why Not Just `hasCompleteness 95.2`?") + "\n\n"
    "The naive approach is a direct datatype property:\n\n"
    "```turtle\n"
    "rak:genome_C-1_1  rak:hasCompleteness  95.2 .\n"
    "```\n\n"
    "This stores the number — but loses critical scientific context:\n\n"
    "- Which **tool** measured it? (CheckM2 v1.0.2, not BUSCO)\n"
    "- What does the number **mean**? (% completeness, not contamination)\n"
    "- What are the **units**? (percent)\n"
    "- What **process** produced it? (a QC workflow on a specific genome)\n\n"
    "The SIO measurement pattern answers all of these by making the measurement value a "
    "**first-class entity** — a node with its own identity, type, and connections.\n\n"
    "> **KEY CONCEPT:** This is called *reification* — turning a relationship into a node. "
    "In science data, measurements are not just numbers: they are the output of a process, "
    "have units, and can be revised. Modeling them as nodes preserves that scientific meaning."
))

CELLS.append(md(
    subsection("5.2", "The Pattern — Five Nodes, Five Relationships") + "\n\n"
    + diagram([
        "                   ┌─────────────────────────────┐",
        "                   │   QC Assessment Process      │  ← rak:RAK_0000206",
        "                   └──────┬───────────┬───────────┘",
        "          hasTarget       │           │  hasOutput",
        "                          ▼           ▼",
        "       ┌──────────────────┐     ┌──────────────────────────────┐",
        "       │  Genome Assembly  │     │  Completeness Value          │  ← rak:RAK_0000207",
        "       │  rak:genome_C1_1 │     │  hasCompleteness   95.2      │",
        "       └──────────────────┘     │  hasUnit           UO:percent│",
        "                                │  isOutputOf        (qcproc)  │",
        "                                └──────────────────────────────┘",
        "                                       ↑ same pattern for:",
        "                                       │  contamination value (RAK_0000208)",
        "                                       └  BUSCO value (RAK_0000209)",
    ]) + "\n\n"
    "**The five relationships:**\n\n"
    "| Property | URI | Direction |\n"
    "|---|---|---|\n"
    "| hasTarget | `sio:SIO_000291` | process → genome being assessed |\n"
    "| hasOutput | `sio:SIO_000229` | process → measurement value |\n"
    "| isOutputOf | `sio:SIO_000232` | measurement value → process (inverse) |\n"
    "| hasUnit | `sio:SIO_000221` | measurement value → UO:percent |\n"
    "| hasCompleteness | `rak:RAK_2000100` | measurement value → the number |"
))

CELLS.append(code(
    "# Section 5 — Full SIO measurement pattern for one genome's QC results\n"
    "from rdflib import Graph, Namespace, Literal\n"
    "from rdflib.namespace import RDF, RDFS, OWL, XSD\n\n"
    "RAK = Namespace('https://rubalkhali.science/kb/')\n"
    "SIO = Namespace('http://semanticscience.org/resource/')\n"
    "UO  = Namespace('http://purl.obolibrary.org/obo/UO_')\n\n"
    "g = Graph()\n"
    "g.bind('rak', RAK); g.bind('sio', SIO); g.bind('uo', UO)\n\n"
    "# Input: from catalogue.tsv\n"
    "genome_id     = 'C-1.1'\n"
    "completeness  = 98.4\n"
    "contamination = 0.5\n"
    "busco         = 97.1\n\n"
    "genome  = RAK['genome_C-1_1']\n"
    "qcproc  = RAK['qcproc_C-1_1']\n"
    "PERCENT = UO['0000187']            # UO:0000187 = percent\n\n"
    "# The genome\n"
    "g.add((genome, RDF.type,   OWL.NamedIndividual))\n"
    "g.add((genome, RDF.type,   RAK['RAK_0000203']))\n"
    "g.add((genome, RDFS.label, Literal(f'Genome assembly {genome_id}', lang='en')))\n\n"
    "# The QC process\n"
    "g.add((qcproc, RDF.type,           OWL.NamedIndividual))\n"
    "g.add((qcproc, RDF.type,           RAK['RAK_0000206']))\n"
    "g.add((qcproc, SIO['SIO_000291'],  genome))    # hasTarget\n\n"
    "def add_measurement(node, value_class, value_prop, value):\n"
    "    g.add((node,   RDF.type,           OWL.NamedIndividual))\n"
    "    g.add((node,   RDF.type,           value_class))\n"
    "    g.add((node,   value_prop,         Literal(value, datatype=XSD.double)))\n"
    "    g.add((node,   SIO['SIO_000221'],  PERCENT))       # hasUnit\n"
    "    g.add((node,   SIO['SIO_000232'],  qcproc))        # isOutputOf\n"
    "    g.add((qcproc, SIO['SIO_000229'],  node))          # hasOutput\n\n"
    "add_measurement(RAK['qcval_C-1_1_completeness'],\n"
    "                RAK['RAK_0000207'], RAK['RAK_2000100'], completeness)\n"
    "add_measurement(RAK['qcval_C-1_1_contamination'],\n"
    "                RAK['RAK_0000208'], RAK['RAK_2000101'], contamination)\n"
    "add_measurement(RAK['qcval_C-1_1_busco'],\n"
    "                RAK['RAK_0000209'], RAK['RAK_2000102'], busco)\n\n"
    "print(f'{len(g)} triples for genome {genome_id} QC:\\n')\n"
    "print(g.serialize(format='turtle'))"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 6 — EQMGC MODULES
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "6", "EQMGC Modules, One by One",
    "The full derivation chain — from sampling site to dRep cluster"
)))

CELLS.append(md(
    subsection("6.1", "The Full Derivation Chain") + "\n\n"
    "Every entity in the EQMGC KG traces back to a physical sampling site. "
    "The chain of `isDerivedFrom` links connects everything:\n\n"
    + diagram([
        "  rak:site_59",
        "       │  (env sample was taken from this site)",
        "       │  isDerivedFrom",
        "       ▼",
        "  rak:es_59-MR-WR1                           env sample",
        "  pond water [ENVO:00002228]                  collection: 2023-03-20",
        "       │  (culture was isolated from this env sample)",
        "       │  isDerivedFrom",
        "       ▼",
        "  rak:cs_MR59-1                              culture sample (IsolationCulture)",
        "  medium: TSB [MICRO:0000113]                Staphylococcus epidermidis",
        "       │  (genome assembled from reads of this culture)",
        "       │  isDerivedFrom",
        "       ▼",
        "  rak:genome_MR59-1_1                        genome assembly (HQ)",
        "  99.2% complete, 0.3% contamination         GTDB: d__Bacteria;...",
        "       │  (genome is a member of this species cluster)",
        "       │  hasMember (from cluster to genome)",
        "       ▼",
        "  rak:cluster_5_1                            dRep species cluster",
        "  95% ANI threshold                          (representative genome flagged)",
    ]) + "\n\n"
    "> **KEY CONCEPT:** This chain lets you answer cross-module SPARQL questions: "
    "'Which dRep clusters contain genomes from site 59?' requires traversing 4 hops — "
    "in SPARQL, that's 4 triple patterns in one query. In SQL, it would require 4 JOINs."
))

CELLS.append(md(
    subsection("6.2", "Module 1 — Sites and Environmental Samples") + "\n\n"
    "**Script:** `kg/02_generate_sites_env_samples.py`  \n"
    "**Input:** `data/metadata/env_samples.tsv` (36 rows)  \n"
    "**Output:** `kg/output/rakpr_sites_env_samples.ttl`\n\n"
    "Sites covered: **41, 50, 59, 60**. Each is a `rak:RAK_0000002` (sampling site) "
    "with a linked `sf:Point` carrying the GeoSPARQL WKT coordinate.\n\n"
    "Each env sample is a `sio:SIO_001050` (specimen) linked to its site via `isDerivedFrom`, "
    "with three ENVO annotation nodes attached via `hasAttribute`.\n\n"
    "```turtle\n"
    "rak:site_59  a  owl:NamedIndividual, rak:RAK_0000002 ;\n"
    "    rdfs:label      \"EQMGC sampling site 59\"@en ;\n"
    "    sio:SIO_000008  rak:loc_site_59 .          # hasAttribute → GeoPoint\n\n"
    "rak:loc_site_59  a  owl:NamedIndividual, sf:Point ;\n"
    "    geo:asWKT  \"POINT(54.635868 20.65626)\"^^geo:wktLiteral .\n\n"
    "rak:es_59-MR-WR1  a  owl:NamedIndividual, sio:SIO_001050 ;\n"
    "    sio:SIO_000244  rak:site_59 ;              # isDerivedFrom → site\n"
    "    sio:SIO_000008  rak:envo_59-MR-WR1_env_medium .\n"
    "```"
))

CELLS.append(md(
    subsection("6.3", "Module 2 — Culture Samples") + "\n\n"
    "**Script:** `kg/03_generate_culture_samples.py`  \n"
    "**Input:** 3 TSVs — isolates (131), enrichments (123), thermophilic (72) = **326 samples**  \n"
    "**Output:** `kg/output/rakpr_cultures.ttl`\n\n"
    "The `derived_from` column in each TSV contains an ENA accession (ERS...) of the parent env sample. "
    "The script builds a lookup `{ENA accession → IRI}` from `env_samples.tsv` to create the `isDerivedFrom` link.\n\n"
    "> **IMPORTANT:** If a `derived_from` ENA accession doesn't appear in `env_samples.tsv`, "
    "the link is silently skipped. Check the output triple count against input row count."
))

CELLS.append(md(
    subsection("6.4 / 6.5", "Modules 3, 4, 5 — Genomes, Runs, Clusters") + "\n\n"
    "**Genomes** (`kg/04_generate_assemblies.py`): each `RAK_0000203/204` genome is linked to its "
    "culture sample via `isDerivedFrom`, with CheckM2/BUSCO quality modeled via the SIO measurement "
    "pattern. Quality tier (`HQ`/`NC`/`MQ`) is a direct datatype property for easy filtering.\n\n"
    "**Sequencing runs**: each `RAK_0000212` (ONT) or `RAK_0000213` (PacBio) run is linked to "
    "its culture sample via `hasTarget`. Platform and basecall model stored as `dc:description` literals.\n\n"
    "**dRep clusters** (`kg/05_generate_drep_clusters.py`): each `RAK_0000210` cluster reads from "
    "`Cdb.csv` (cluster membership) and `Wdb.csv` (representative). Genomes link via `hasMember`; "
    "the representative gets `isRepresentativeOf` pointing back to the cluster."
))

CELLS.append(code(
    "# Section 6 — Load all output files and count triples per module\n"
    "from rdflib import Graph\n"
    "from pathlib import Path\n\n"
    "KG_DIR = Path('kg/output')\n\n"
    "if KG_DIR.exists():\n"
    "    total = 0\n"
    "    for ttl in sorted(KG_DIR.glob('rakpr_*.ttl')):\n"
    "        g = Graph()\n"
    "        g.parse(str(ttl), format='turtle')\n"
    "        print(f'{ttl.name:<40} {len(g):>8,} triples')\n"
    "        total += len(g)\n"
    "    print(f'{\"-\"*52}')\n"
    "    print(f'{\"TOTAL\":<40} {total:>8,} triples')\n"
    "else:\n"
    "    print('Run the generator scripts first:')\n"
    "    print('  python3 kg/01_generate_tbox.py')\n"
    "    print('  python3 kg/02_generate_sites_env_samples.py')\n"
    "    print('  python3 kg/03_generate_culture_samples.py')\n"
    "    print('  python3 kg/04_generate_assemblies.py')\n"
    "    print('  python3 kg/05_generate_drep_clusters.py')"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 7 — SPARQL
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "7", "SPARQL",
    "The query language for RDF graphs — SELECT, FILTER, OPTIONAL, aggregates"
)))

CELLS.append(md(
    subsection("7.1", "SPARQL Anatomy") + "\n\n"
    "SPARQL is to knowledge graphs what SQL is to relational databases. Every query:\n\n"
    "```sparql\n"
    "PREFIX rak:  <https://rubalkhali.science/kb/>\n"
    "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n\n"
    "SELECT ?genome ?tier ?label\n"
    "WHERE {\n"
    "    ?genome  a              rak:RAK_0000203 ;  # is a GenomeAssembly\n"
    "             rak:RAK_2000103  ?tier ;           # has quality tier\n"
    "             rdfs:label       ?label .          # has a label\n"
    "    FILTER(?tier = \"HQ\")\n"
    "}\n"
    "ORDER BY ?label\n"
    "LIMIT 10\n"
    "```\n\n"
    "**Variables** start with `?` — placeholders bound to values during matching.\n\n"
    + table(
        ["Clause", "Purpose", "SQL equivalent"],
        [
            ["PREFIX", "Declare namespace shortcuts", "—"],
            ["SELECT", "Choose which variables to return", "SELECT"],
            ["WHERE { }", "Graph pattern to match", "FROM + WHERE + JOIN"],
            ["FILTER", "Apply conditions on matched values", "WHERE (condition)"],
            ["OPTIONAL { }", "Match if present, skip if absent", "LEFT JOIN"],
            ["ORDER BY", "Sort results", "ORDER BY"],
            ["GROUP BY + COUNT", "Aggregate over groups", "GROUP BY + COUNT"],
        ]
    )
))

CELLS.append(md(
    subsection("7.2", "OPTIONAL and FILTER") + "\n\n"
    "**OPTIONAL** — matches a pattern only if it exists, does not exclude results if absent:\n\n"
    "```sparql\n"
    "SELECT ?culture ?medium\n"
    "WHERE {\n"
    "    ?culture  a  rak:RAK_0000200 .           # all culture samples\n"
    "    OPTIONAL {\n"
    "        ?culture  rak:RAK_2000104  ?medNode . # if it has a culture medium\n"
    "        ?medNode  rdfs:label       ?medium .\n"
    "    }\n"
    "}\n"
    "```\n"
    "Cultures without a medium node appear with `?medium` unbound (NULL).\n\n"
    "**FILTER** — apply conditions on bound values:\n\n"
    "```sparql\n"
    "FILTER(?completeness > 90.0)\n"
    "FILTER(?tier IN (\"HQ\", \"NC\"))\n"
    "FILTER(CONTAINS(?taxonomy, \"Firmicutes\"))\n"
    "```\n\n"
    "> **IMPORTANT:** A FILTER referencing an unbound variable (from a failed OPTIONAL) "
    "evaluates to false and unexpectedly excludes results. Always place FILTERs after the "
    "patterns that bind the variables they use."
))

CELLS.append(code(
    "# Section 7 — SPARQL query 1: HQ genomes with taxonomy\n"
    "# (load KG first via Section 6 code cell)\n"
    "from rdflib import Graph\n"
    "from pathlib import Path\n\n"
    "KG_DIR = Path('kg/output')\n"
    "if not KG_DIR.exists():\n"
    "    print('Run generator scripts first (Section 6).'); exit()\n\n"
    "kg = Graph()\n"
    "for ttl in sorted(KG_DIR.glob('rakpr_*.ttl')):\n"
    "    kg.parse(str(ttl), format='turtle')\n"
    "print(f'KG loaded: {len(kg):,} triples\\n')\n\n"
    "q = '''\n"
    "PREFIX rak:  <https://rubalkhali.science/kb/>\n"
    "PREFIX dc:   <http://purl.org/dc/elements/1.1/>\n\n"
    "SELECT ?genome ?tier ?taxonomy\n"
    "WHERE {\n"
    "    ?genome  a              rak:RAK_0000203 ;\n"
    "             rak:RAK_2000103  ?tier ;\n"
    "             dc:description   ?taxonomy .\n"
    "    FILTER(?tier = \"HQ\")\n"
    "}\n"
    "ORDER BY ?taxonomy\n"
    "LIMIT 10\n"
    "'''\n\n"
    "rows = list(kg.query(q))\n"
    "print(f'HQ genomes (showing first 10 of {len(rows)}):\\n')\n"
    "print(f'{\"Genome\":<35} {\"Tier\":<5} Taxonomy')\n"
    "print('-' * 80)\n"
    "for r in rows:\n"
    "    gid = str(r.genome).split('genome_')[-1]\n"
    "    print(f'{gid:<35} {str(r.tier):<5} {str(r.taxonomy)[:42]}')"
))

CELLS.append(code(
    "# Section 7 — SPARQL query 2: multi-hop — genomes from site 59 with completeness\n"
    "q2 = '''\n"
    "PREFIX rak:  <https://rubalkhali.science/kb/>\n"
    "PREFIX sio:  <http://semanticscience.org/resource/>\n\n"
    "SELECT ?genome ?completeness\n"
    "WHERE {\n"
    "    # hop 1: genome isDerivedFrom culture\n"
    "    ?genome   a              rak:RAK_0000203 ;\n"
    "              sio:SIO_000244 ?culture .\n"
    "    # hop 2: culture isDerivedFrom env sample from site 59\n"
    "    ?culture  sio:SIO_000244 ?envSample .\n"
    "    ?envSample sio:SIO_000244 rak:site_59 .\n"
    "    # QC measurement\n"
    "    ?qcproc   sio:SIO_000291  ?genome ;\n"
    "              sio:SIO_000229  ?compVal .\n"
    "    ?compVal  a              rak:RAK_0000207 ;\n"
    "              rak:RAK_2000100 ?completeness .\n"
    "}\n"
    "ORDER BY DESC(?completeness)\n"
    "'''\n\n"
    "rows = list(kg.query(q2))\n"
    "print(f'Genomes from site 59: {len(rows)} found\\n')\n"
    "print(f'{\"Genome\":<35} Completeness %')\n"
    "print('-' * 50)\n"
    "for r in rows[:10]:\n"
    "    gid = str(r.genome).split('genome_')[-1]\n"
    "    print(f'{gid:<35} {float(r.completeness):.1f}')"
))

CELLS.append(code(
    "# Section 7 — SPARQL query 3: aggregate — genome counts per quality tier\n"
    "q3 = '''\n"
    "PREFIX rak: <https://rubalkhali.science/kb/>\n\n"
    "SELECT ?tier (COUNT(?genome) AS ?count)\n"
    "WHERE {\n"
    "    ?genome  a              rak:RAK_0000203 ;\n"
    "             rak:RAK_2000103 ?tier .\n"
    "}\n"
    "GROUP BY ?tier\n"
    "ORDER BY DESC(?count)\n"
    "'''\n\n"
    "print('Genome counts by quality tier:\\n')\n"
    "for r in kg.query(q3):\n"
    "    print(f'  {str(r.tier):<6}  {int(r[\"count\"]):>4} genomes')"
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 8 — ShEx VALIDATION
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "8", "ShEx Validation",
    "Shape Expression schemas — validating the structure of your graph data"
)))

CELLS.append(md(
    subsection("8.1", "What ShEx Does") + "\n\n"
    "ShEx (Shape Expressions) validates whether RDF data has the expected structure. "
    "Think of it as **JSON Schema, but for graphs**.\n\n"
    "ShEx answers: does every genome assembly have a quality tier? "
    "Does every QC process have at least one measurement value output?\n\n"
    + table(
        ["Feature", "ShEx (data validation)", "OWL Reasoning / ELK (logical consistency)"],
        [
            ["What it checks", "Data structure: shape, cardinality, types", "Logical consistency of ontology axioms"],
            ["When to run", "After generating Turtle, before submission", "After building TBox, once"],
            ["Failure means", "Data is malformed or incomplete", "Ontology has a logical contradiction"],
            ["Analogy", "JSON Schema / XML Schema", "SAT solver for OWL axioms"],
        ]
    ) + "\n\n"
    "> **KEY CONCEPT:** ShEx is critical because of the Open World Assumption (§0.8). "
    "The KG doesn't complain about missing data by default — ShEx is how you explicitly enforce "
    "'every culture sample MUST have a culture medium'."
))

CELLS.append(md(
    subsection("8.2", "Reading a ShEx File") + "\n\n"
    "Here is `kg/shex/assemblies.shex` explained line by line:\n\n"
    "```shex\n"
    "PREFIX rak: <https://rubalkhali.science/kb/>\n"
    "PREFIX sio: <http://semanticscience.org/resource/>\n\n"
    "<#GenomeAssemblyShape> IRI EXTRA rdf:type {\n"
    "#                       ^^^  ─────────────\n"
    "#   IRI      = the node must be identified by a URI (not a blank node)\n"
    "#   EXTRA rdf:type = other rdf:type values beyond the listed ones are allowed\n\n"
    "    rdf:type [ rak:RAK_0000203  rak:RAK_0000204 ] ;  # MUST be one of these types\n"
    "    rdf:type IRI * ;                                  # may have other types too\n"
    "    rdfs:label xsd:string ;                           # MUST have exactly 1 label\n"
    "    dc:identifier xsd:string ;                        # MUST have exactly 1 identifier\n"
    "    rak:RAK_2000103 xsd:string ;                      # MUST have a quality tier\n"
    "    sio:SIO_000244 IRI ;                              # MUST have isDerivedFrom → some IRI\n"
    "    dc:description xsd:string ?                       # MAY have a description (? = optional)\n"
    "}\n"
    "```\n\n"
    "**Cardinality symbols:**\n\n"
    "| Symbol | Meaning |\n"
    "|---|---|\n"
    "| (nothing) | Exactly 1 — required |\n"
    "| `?` | 0 or 1 — optional |\n"
    "| `*` | 0 or more |\n"
    "| `+` | 1 or more |\n"
    "| `{2,5}` | Between 2 and 5 |"
))

CELLS.append(md(
    subsection("8.3", "Running Validation") + "\n\n"
    "```bash\n"
    "conda activate kg\n"
    "pip install pyshex\n\n"
    "# Validate from eqmgc/ root — one command per module\n"
    "python3 -m pyshex.evaluate \\\n"
    "    -f turtle kg/output/rakpr_assemblies.ttl \\\n"
    "    kg/shex/assemblies.shex\n\n"
    "python3 -m pyshex.evaluate \\\n"
    "    -f turtle kg/output/rakpr_cultures.ttl \\\n"
    "    kg/shex/cultures.shex\n"
    "```\n\n"
    "**Reading output:**\n"
    "```\n"
    "PASS  → all nodes conform\n"
    "FAIL  → Node: rak:genome_C-1_1\n"
    "        Violation: rak:RAK_2000103 (hasQualityTier) — required, found 0\n"
    "```\n\n"
    "When a violation occurs: find the node in the Turtle file, check why the triple is missing "
    "(bug in generator? missing data in TSV?), fix the generator script, regenerate, re-validate.\n\n"
    "> **IMPORTANT:** Run ShEx before Zenodo deposit and before loading to Virtuoso. "
    "Retracting public data is far more painful than a few minutes of validation."
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 9 — OWL REASONING WITH ELK
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "9", "OWL Reasoning with ELK",
    "What a reasoner does, OWL-EL, and consistency checking"
)))

CELLS.append(md(
    subsection("9.1", "What a Reasoner Does") + "\n\n"
    "A reasoner takes an OWL ontology and **infers new facts** from the logical axioms:\n\n"
    "1. **Classification** — computes the full subclass hierarchy (fills in all implied relationships)\n"
    "2. **Consistency checking** — verifies the ontology contains no logical contradiction\n\n"
    + diagram([
        "  You assert:                           Reasoner infers:",
        "  ─────────────────────────────────     ──────────────────────────────────────",
        "  IsolationCulture subClassOf            IsolationCulture",
        "    CultureSample                    →     subClassOf sio:SIO_001050  (transitive)",
        "  CultureSample subClassOf           ",
        "    sio:SIO_001050                    →  rak:cs_MR59-1",
        "  rak:cs_MR59-1 rdf:type                   rdf:type CultureSample     (from IsolationCulture)",
        "    IsolationCulture                 →  rak:cs_MR59-1",
        "                                           rdf:type sio:SIO_001050    (transitive)",
    ]) + "\n\n"
    "For the EQMGC KG, the main value is **consistency checking** — "
    "verifying the TBox has no contradictions before paper submission."
))

CELLS.append(md(
    subsection("9.2", "OWL-EL and Running ELK via ROBOT") + "\n\n"
    + table(
        ["OWL Profile", "Expressivity", "Reasoning speed", "Used for"],
        [
            ["OWL-EL", "subClassOf, existential restrictions, intersectionOf", "Polynomial — fast", "SNOMED CT, Gene Ontology, EQMGC"],
            ["OWL-DL", "Full OWL 2 minus Full UNA/OWA", "Exponential — slower", "Complex biomedical ontologies"],
            ["OWL-Full", "Unrestricted RDF", "Undecidable", "Rarely used"],
        ]
    ) + "\n\n"
    "**ELK** is the standard OWL-EL reasoner. **ROBOT** is the CLI tool that wraps it:\n\n"
    "```bash\n"
    "# Download ROBOT once\n"
    "wget -O robot.jar https://github.com/ontodev/robot/releases/latest/download/robot.jar\n\n"
    "# Run ELK on the EQMGC TBox\n"
    "java -jar robot.jar reason \\\n"
    "    --reasoner ELK \\\n"
    "    --input kg/output/rakpr_tbox.ttl \\\n"
    "    --output kg/output/rakpr_tbox_inferred.ttl\n"
    "# Success = consistent. Failure = ROBOT prints the violating axiom.\n"
    "```\n\n"
    "The EQMGC TBox uses only subClassOf, domain, range, and class/property declarations — "
    "no disjointness or cardinality axioms. ELK will find it consistent on the first run.\n\n"
    "> **TIP:** Run once, record the result, cite in the paper: "
    "\"Ontology consistency was verified using the ELK reasoner (Kazakov et al. 2014).\""
))


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 10 — DEPLOYMENT
# ══════════════════════════════════════════════════════════════════════════════

CELLS.append(md(section_header(
    "10", "Deployment on Virtuoso",
    "Named graphs, loading Turtle files, the live SPARQL endpoint"
)))

CELLS.append(md(
    subsection("10.1", "Named Graphs") + "\n\n"
    "A **named graph** is a set of triples with its own URI. "
    "It lets you store multiple KGs in one triple store and query them together or separately.\n\n"
    + diagram([
        "  Virtuoso (rubalkhali.science)",
        "  ┌──────────────────────────────────────────────────────┐",
        "  │  Graph: https://rubalkhali.science/kb/rak             │  ← companion paper KG",
        "  │  65.4M triples — sites, soil samples, amplicons       │",
        "  ├──────────────────────────────────────────────────────┤",
        "  │  Graph: https://rubalkhali.science/kb/eqmgc           │  ← your KG",
        "  │  ~50K triples — cultures, genomes, clusters           │",
        "  └──────────────────────────────────────────────────────┘",
        "                         │",
        "                         ▼  same SPARQL endpoint for both",
        "             https://rubalkhali.science/sparql",
    ]) + "\n\n"
    "Query a specific graph with `FROM`, or span both with `GRAPH`:\n\n"
    "```sparql\n"
    "# EQMGC only\n"
    "SELECT ?genome FROM <https://rubalkhali.science/kb/eqmgc>\n"
    "WHERE { ?genome a rak:RAK_0000203 . }\n\n"
    "# Cross-graph: find cultures linked to sites in the RAK companion KG\n"
    "SELECT ?site ?envSample ?culture\n"
    "WHERE {\n"
    "    GRAPH <https://rubalkhali.science/kb/rak>   { ?envSample sio:SIO_000244 ?site . }\n"
    "    GRAPH <https://rubalkhali.science/kb/eqmgc> { ?culture   sio:SIO_000244 ?envSample . }\n"
    "}\n"
    "```"
))

CELLS.append(md(
    subsection("10.2", "Loading into Virtuoso") + "\n\n"
    "Virtuoso uses `isql` to load RDF files. Your PI runs these commands on the rubalkhali.science server:\n\n"
    "```bash\n"
    "# 1. Copy Turtle files to server\n"
    "scp kg/output/rakpr_*.ttl user@rubalkhali.science:/path/to/rdf/\n\n"
    "# 2. Connect to Virtuoso\n"
    "isql-v 1111 dba dba_password\n\n"
    "# 3. Load each file into the named graph\n"
    "SQL> DB.DBA.TTLP_MT (file_to_string_output ('/path/to/rdf/rakpr_tbox.ttl'),\n"
    "       '', 'https://rubalkhali.science/kb/eqmgc', 255);\n"
    "SQL> DB.DBA.TTLP_MT (file_to_string_output ('/path/to/rdf/rakpr_cultures.ttl'),\n"
    "       '', 'https://rubalkhali.science/kb/eqmgc', 255);\n"
    "# ... repeat for each file ...\n\n"
    "# 4. Verify\n"
    "SQL> SPARQL SELECT COUNT(*) FROM <https://rubalkhali.science/kb/eqmgc> WHERE { ?s ?p ?o };\n"
    "```\n\n"
    "Or merge all files first and load once:\n\n"
    "```bash\n"
    "cat kg/output/rakpr_*.ttl > kg/output/rakpr_full.ttl\n"
    "```"
))

CELLS.append(md(
    subsection("10.3", "What the Paper Section Needs") + "\n\n"
    "The 'Semantic Data Resource' section (~400 words) should contain:\n\n"
    "1. One paragraph — KG structure: standalone OWL 2 DL, `rak:` namespace, "
    "new classes RAK_0000200–213, SIO upper ontology, ENVO/MICRO annotations\n"
    "2. One sentence — consistency: *'Ontology consistency verified using the ELK reasoner.'*\n"
    "3. One sentence — validation: *'Data integrity confirmed using ShEx validation schemas.'*\n"
    "4. The SPARQL endpoint URL and named graph IRI\n"
    "5. 2–3 SPARQL examples (from `kg/README.md`)\n"
    "6. The **Zenodo DOI** for the Turtle files\n"
    "7. Triple counts per module (from generator script output)\n\n"
    "> **TIP:** For Zenodo — deposit `rakpr_full.ttl` + the 5 individual `.ttl` files + "
    "the 5 `.shex` files + `kg/README.md`. License: CC-BY 4.0. Record the DOI before submission."
))

CELLS.append(md(
    "---\n\n"
    "## You are ready.\n\n"
    "You now understand:\n\n"
    "- RDF triples and the graph model\n"
    "- URIs as global identifiers\n"
    "- Turtle syntax\n"
    "- OWL TBox (schema) and ABox (data)\n"
    "- subClassOf, domain, range, named individuals\n"
    "- SIO, ENVO, MICRO, GeoSPARQL, Dublin Core vocabularies\n"
    "- The SIO measurement pattern\n"
    "- SPARQL queries across the full derivation chain\n"
    "- ShEx validation\n"
    "- ELK consistency checking\n"
    "- Virtuoso deployment and named graphs\n\n"
    "**The scripts are in `kg/`. Run them. Validate. Deploy.**\n\n"
    "---"
))


# ─── Write notebook ────────────────────────────────────────────────────────────

notebook = {
    "cells": CELLS,
    "metadata": {
        "kernelspec": {
            "display_name": "Python 3 (kg)",
            "language": "python",
            "name": "python3"
        },
        "language_info": {
            "name": "python",
            "version": "3.11.0"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 5
}

out = Path(__file__).parent / "KG_crash_course.ipynb"
with open(out, "w", encoding="utf-8") as f:
    json.dump(notebook, f, indent=1, ensure_ascii=False)

counts = {"markdown": 0, "code": 0}
for c in CELLS:
    counts[c["cell_type"]] += 1

print(f"Created: {out}")
print(f"  Total cells : {len(CELLS)}")
print(f"  Markdown    : {counts['markdown']}")
print(f"  Code        : {counts['code']}")

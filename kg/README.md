# RAK-PR Knowledge Graph

Semantic data resource for the Rub' al-Khali Pangenome Reference (RAK-PR): an extension of the Rub' al-Khali knowledge graph (https://rubalkhali.science/kb/), distributed as separate Turtle modules.
Built to be consistent with the companion RAK data paper KG (https://rubalkhali.science/) —
same SIO upper ontology, same `rak:` namespace — but as independent Turtle files.

---

## Namespace

| Prefix | URI |
|---|---|
| `rak:` | `https://rubalkhali.science/kb/` |
| `sio:` | `http://semanticscience.org/resource/` |
| `envo:` | `http://purl.obolibrary.org/obo/ENVO_` |
| `obo:` | `http://purl.obolibrary.org/obo/` (MicrO, PATO, UO, NCBITaxon terms) |

RAK-PR classes occupy `RAK_0001000`–`RAK_0001099`, properties `RAK_2000200`–`RAK_2000299`.
The companion KG (TBox v3.3.0) uses classes up to `RAK_0000591` plus `RAK_0010001+` and
properties up to `RAK_2000098`; `kg/validation/merge_gate.sh` checks the two sides never overlap.

---

## TBox

RAK-PR adds 28 classes (`RAK_0001000`–`RAK_0001099`) and new properties
(`RAK_2000200`+) to the Rub' al-Khali TBox; DNA extraction processes use the companion class
`RAK_0000309`. The authoritative class/property
reference is auto-generated from `schema.yml` into
[`RAKPR_KG_schema.md`](RAKPR_KG_schema.md) by `sync_schema_doc.py` — consult
that document rather than a duplicated table here, which would drift.

---

## Output Files

| File | Contents |
|---|---|
| `output/rakpr_tbox.ttl` | OWL class and property definitions (28 RAK-PR classes) |
| `output/rakpr_sites_env_samples.ttl` | 6 sampling sites + 36 environmental samples |
| `output/rakpr_cultures.ttl` | 326 culture samples (isolate + enrichment + thermophilic) + 33 culture media |
| `output/rakpr_dna_extraction.ttl` | 342 DNA extracts + concentration measurements |
| `output/rakpr_assemblies.ttl` | 349 sequencing runs, 722 genome assemblies + QC + taxonomy + 722 organisms |
| `output/rakpr_drep_clusters.ttl` | 171 dRep species clusters |

## ShEx Validation Schemas

Seven shape modules in `shex/`:

| Schema | Validates |
|---|---|
| `shex/sites_env_samples.shex` | Sampling sites and environmental samples |
| `shex/cultures.shex` | Culture samples (isolate + enrichment + thermophilic) + 33 culture media (`CultureMediumShape`) |
| `shex/dna_extraction.shex` | DNA extracts + concentration measurements |
| `shex/sequencing.shex` | Sequencing runs + FASTQ datasets |
| `shex/assemblies.shex` | Genome assemblies, MAGs + QC measurement values + 722 organisms (`OrganismShape`) |
| `shex/drep_clusters.shex` | dRep species clusters |
| `shex/study.shex` | Umbrella study individual |

---

## Requirements

```bash
conda env create -f envs/kg.yml      # Python 3.11, rdflib 7.6.0, PyYAML 6.0.3
conda activate kg
```

Validation tooling lives in `kg/validation/` (see its README): Apache Jena 4.10 ShEx
(Java 17+, `JAVA_HOME` in `config.sh`) primed once with `groovy kg/validation/fetch_shex_jars.groovy`,
and ROBOT 1.9.10 (`kg/validation/robot.jar`, from
https://github.com/ontodev/robot/releases/download/v1.9.10/robot.jar).

---

## How to Run

Run the six generators from the repo root, **in this order** — gen 04
reads the DNA-extract map written by gen 06:

```bash
bash kg/run_generators.sh        # runs the six lines below in this order

conda activate kg
python kg/01_generate_tbox.py
python kg/02_generate_sites_env_samples.py
python kg/03_generate_culture_samples.py
python kg/06_generate_dna_extraction.py
python kg/04_generate_assemblies.py
python kg/05_generate_drep_clusters.py
```

Each script prints a summary line with triple count and record count.

### Validation

Three layers, each catching a distinct class of regression (see
`RAKPR_KG_schema.md` § Validation). Run from the repo root:

```bash
bash   kg/validation/merge_gate.sh         # 0. companion TBox + SIO snapshot, IRI-range check (network)
python kg/validation/build_shape_maps.py   # regenerate shape maps from current TTL
bash   kg/validation/run_validation.sh     # 1. ShEx structural conformance (Apache Jena 4.10)
bash   kg/validation/run_elk.sh            # 2. ELK logical consistency (ROBOT 1.9.10)
bash   kg/validation/run_competency.sh     # 3. SPARQL competency questions
```

Expected: 85,174 triples, 12,622 individuals, 12,575 shape-mapped and conformant, ELK consistent
(details in `kg/validation/README.md`).

### Merge for Zenodo deposit

To merge all modules into a single file for Zenodo deposit:

```bash
cat kg/output/rakpr_tbox.ttl \
    kg/output/rakpr_sites_env_samples.ttl \
    kg/output/rakpr_cultures.ttl \
    kg/output/rakpr_dna_extraction.ttl \
    kg/output/rakpr_assemblies.ttl \
    kg/output/rakpr_drep_clusters.ttl \
    > kg/output/rakpr_full.ttl
```

---

## Deployment

| Item | Value |
|---|---|
| Files | the six modules of § Output Files (not `rakpr_merged.ttl` / `rakpr_inferred.ttl`): 85,174 triples, 12,622 named individuals |
| Endpoint | `https://rubalkhali.science/sparql` (Virtuoso) |
| Named graph | `https://rubalkhali.science/graph/rakpr/1.0.1` — separate from the companion graph `…/graph/asserted/3.3.0` |
| Ontology | `rak:rakpr`, versionInfo `1.0.1`, versionIRI `https://rubalkhali.science/kb/rakpr/v1.0.1/` (companion pattern `kb/v3.3.0/`), `owl:imports rak:` |

Why a separate graph: the companion release graph stays as published, RAK-PR is replaced with one `CLEAR GRAPH`, and
`merge_gate.sh` keeps working (it snapshots every `RAK_00…` term in the graph holding the companion header, so RAK-PR terms
loaded there would enter the "companion" snapshot and void the range check). Usage Notes queries use no `GRAPH`/`FROM`
clause: they assume the endpoint's default graph is the union of its named graphs, which holds on the live endpoint
(a default-graph query returns the companion's site triples); Listing 2 reaches the companion through `SERVICE`.

Load (isql, files in a directory listed in `DirsAllowed`; `ld_add` per file because `ld_dir` with `rakpr_*.ttl` would also pick up the merged and inferred files):

```sql
ld_add('/path/rakpr_tbox.ttl',             'https://rubalkhali.science/graph/rakpr/1.0.1');
-- same for rakpr_sites_env_samples, rakpr_cultures, rakpr_dna_extraction, rakpr_assemblies, rakpr_drep_clusters
rdf_loader_run();
checkpoint;
SELECT * FROM DB.DBA.load_list WHERE ll_error IS NOT NULL;   -- expect no rows
```

Post-load checks (prefixes as in the paper's prefix table):

| Query | Expected |
|---|---|
| `SELECT (COUNT(*) AS ?n) FROM <https://rubalkhali.science/graph/rakpr/1.0.1> WHERE { ?s ?p ?o }` | 85,174 |
| `SELECT (COUNT(DISTINCT ?g) AS ?n) WHERE { VALUES ?c { rak:RAK_0001003 rak:RAK_0001004 } ?g a ?c }` | 722 (179 assemblies + 543 MAGs) |
| `ASK { rak:RAK_E000012 a sio:SIO_001066 }` | true |
| Usage Notes Listing 1 (MR59-38 provenance) | 1 row: `RAK_1000059`, 59-MR-MD2, TSB, Nanobind HT CBB, MR59-38_ont, 100.0 / 92.4 / 2.19, HQ |
| Usage Notes Listing 2 (cross-graph soil pH) | 6 rows; Site 60: 487 genomes, 9 soil samples, mean pH 8.44 |

---

## Design Decisions

- **Extension, shipped separately**: RAK-PR's TBox extension and ABox modules extend the
  rubalkhali.science KG (same `rak:` namespace, same SIO upper level, companion site/specimen
  IRIs reused by IRI only) and are distributed as separate Turtle files that load into that
  graph or stand alone in any triple store.
- **SIO upper ontology**: follows the companion paper. Culture samples → `sio:SIO_001050`;
  measurement values → `sio:SIO_000070`; `isDerivedFrom` → `sio:SIO_000244`.
- **ENVO**: env_broad_scale / env_local_scale / env_medium from ENA metadata.
  RAK-PR samples cover pond water, sediment, saline pan — different from companion
  paper's bulk desert soil.
- **MicrO ontology**: `hasCultureMedium` points at a culture-medium individual (one per distinct medium string, 33) typed by its MicrO class (e.g. `obo:MICRO_0000113`, TSB), with the medium string as label.
- **Organisms**: the NCBI taxon types an organism individual (one per catalogue genome) that the genome derives from and that derives from the culture; GTDB-Tk annotations stay on the genome.
- **Sites**: the 6 sampling sites are companion individuals referenced by IRI; RAK-PR emits no site or coordinate triples.
- **ENA links**: `rdfs:seeAlso` to identifiers.org for BioSamples, runs and the BioProject; ERZ and GCA assembly
  accessions use the ENA browser URL because identifiers.org has no ERZ prefix.
- **Quality pattern**: CheckM2 completeness/contamination and BUSCO completeness
  are represented as measurement value individuals linked to a quality assessment
  process, consistent with the `qc.shex` pattern in the companion paper.
- **dRep clusters**: 95% ANI clusters; representative genome flagged via
  `RAK_2000205` (isRepresentativeOf).

---

## SPARQL Examples

Load all Turtle files into a local triple store (e.g., Apache Jena Fuseki), then:

### All HQ genomes with their source culture sample and taxonomy

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>
PREFIX dc:  <http://purl.org/dc/elements/1.1/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?genome ?tier ?taxonomy ?cultureSample
WHERE {
  VALUES ?ct { rak:RAK_0001001 rak:RAK_0001002 }   # genomes also derive from their organism individual
  ?genome rak:RAK_2000203 ?tier ;
          sio:SIO_000244 ?cultureSample .
  ?cultureSample a ?ct .
  ?taxproc a rak:RAK_0001021 ;                     # GTDB-Tk taxonomy process
           sio:SIO_000230 ?genome ;                # hasInput
           sio:SIO_000229 ?annotation .            # hasOutput
  ?annotation rak:RAK_2000210 ?taxonomy .          # hasGTDBClassification
  FILTER(?tier = "HQ")
}
ORDER BY ?taxonomy
```

### Culture samples from site 59 with culture medium

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?culture ?medium ?envSample
WHERE {
  VALUES ?ct { rak:RAK_0001001 rak:RAK_0001002 }   # isolation or enrichment culture
  ?culture a ?ct ;
           rak:RAK_2000204 ?mediumNode ;
           sio:SIO_000244 ?envSample .
  ?sampling sio:SIO_000229 ?envSample ;
            sio:SIO_000061 rak:RAK_1000059 .    # companion site individual, Site 59
  ?mediumNode rdfs:label ?medium .              # medium individual, typed by its MicrO class
}
```

### Completeness and contamination for all genomes in a dRep cluster

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>

SELECT ?genome ?completeness ?contamination
WHERE {
  rak:RAK_7500001 sio:SIO_000059 ?genome .      # species cluster SC_001
  ?qp sio:SIO_000230 ?genome .
  ?cv a rak:RAK_0001007 ; rak:RAK_2000200 ?completeness ; sio:SIO_000232 ?qp .
  ?contv a rak:RAK_0001008 ; rak:RAK_2000201 ?contamination ; sio:SIO_000232 ?qp .
}
```

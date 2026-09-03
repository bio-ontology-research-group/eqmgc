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
| `micro:` | `http://purl.obolibrary.org/obo/MICRO_` |
| `geo:` | `http://www.opengis.net/ont/geosparql#` |

New RAK-PR classes start at `RAK_0000200`; new properties at `RAK_2000100`.
The companion paper uses up to `RAK_0000094` and `RAK_2000081`.

---

## TBox

RAK-PR adds 29 classes (`RAK_0000200`–`RAK_0000299`) and new properties
(`RAK_2000100`+) to the Rub' al-Khali TBox. The authoritative class/property
reference is auto-generated from `schema.yml` into
[`RAKPR_KG_schema.md`](RAKPR_KG_schema.md) by `sync_schema_doc.py` — consult
that document rather than a duplicated table here, which would drift.

---

## Output Files

| File | Contents |
|---|---|
| `output/rakpr_tbox.ttl` | OWL class and property definitions (29 RAK-PR classes) |
| `output/rakpr_sites_env_samples.ttl` | 5 sampling sites + 36 environmental samples |
| `output/rakpr_cultures.ttl` | 326 culture samples (isolate + enrichment + thermophilic) |
| `output/rakpr_dna_extraction.ttl` | 342 DNA extracts + concentration measurements |
| `output/rakpr_assemblies.ttl` | 349 sequencing runs, 722 genome assemblies + QC + taxonomy |
| `output/rakpr_drep_clusters.ttl` | 171 dRep species clusters |

## ShEx Validation Schemas

Seven shape modules in `shex/`:

| Schema | Validates |
|---|---|
| `shex/sites_env_samples.shex` | Sampling sites and environmental samples |
| `shex/cultures.shex` | Culture samples (isolate + enrichment + thermophilic) |
| `shex/dna_extraction.shex` | DNA extracts + concentration measurements |
| `shex/sequencing.shex` | Sequencing runs + FASTQ datasets |
| `shex/assemblies.shex` | Genome assemblies, MAGs + QC measurement values |
| `shex/drep_clusters.shex` | dRep species clusters |
| `shex/study.shex` | Umbrella study individual |

---

## Requirements

```bash
conda create -n kg python=3.11 rdflib -y
conda activate kg
```

Validation tooling lives in `kg/validation/`. ShEx uses Apache Jena 4.10
(Java), invoked through a small wrapper — primed once:
```bash
# ShEx: fetch the Jena 4.10 jars into the Groovy Grape cache
groovy kg/validation/fetch_shex_jars.groovy
# ELK: ROBOT 1.9.10 (bundles the ELK reasoner) — robot.jar already in kg/validation/
```

---

## How to Run

Run the six generators from the repo root, **in this order** — gen 04
reads the DNA-extract map written by gen 06:

```bash
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc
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
python kg/validation/build_shape_maps.py   # regenerate shape maps from current TTL
bash   kg/validation/run_validation.sh     # 1. ShEx structural conformance (Apache Jena 4.10)
bash   kg/validation/run_elk.sh            # 2. ELK logical consistency (ROBOT 1.9.10)
bash   kg/validation/run_competency.sh     # 3. SPARQL competency questions
```

### Merge for Zenodo deposit

To merge all modules into a single file for Zenodo deposit:

```bash
cat kg/output/rakpr_tbox.ttl \
    kg/output/rakpr_sites_env_samples.ttl \
    kg/output/rakpr_cultures.ttl \
    kg/output/rakpr_assemblies.ttl \
    kg/output/rakpr_drep_clusters.ttl \
    > kg/output/rakpr_full.ttl
```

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
- **MICRO ontology**: culture medium terms (e.g., `MICRO:0000113` for TSB).
- **GeoSPARQL**: site coordinates as WKT Point literals.
- **Quality pattern**: CheckM2 completeness/contamination and BUSCO completeness
  are represented as measurement value individuals linked to a quality assessment
  process, consistent with the `qc.shex` pattern in the companion paper.
- **dRep clusters**: 95% ANI clusters; representative genome flagged via
  `RAK_2000105` (isRepresentativeOf).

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
  ?genome a rak:RAK_0000203 ;
          rak:RAK_2000103 ?tier ;
          dc:description ?taxonomy ;
          sio:SIO_000244 ?cultureSample .
  FILTER(?tier = "HQ")
}
ORDER BY ?taxonomy
```

### Culture samples from site 59 with culture medium

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>

SELECT ?culture ?medium ?envSample
WHERE {
  ?culture a rak:RAK_0000200 ;
           rak:RAK_2000104 ?mediumNode ;
           sio:SIO_000244 ?envSample .
  ?envSample sio:SIO_000244 rak:site_59 .
  ?mediumNode rdfs:label ?medium .
}
```

### Completeness and contamination for all genomes in a dRep cluster

```sparql
PREFIX rak: <https://rubalkhali.science/kb/>
PREFIX sio: <http://semanticscience.org/resource/>

SELECT ?genome ?completeness ?contamination
WHERE {
  rak:cluster_1_1 sio:SIO_000059 ?genome .
  ?qp sio:SIO_000291 ?genome .
  ?cv a rak:RAK_0000207 ; rak:RAK_2000100 ?completeness ; sio:SIO_000232 ?qp .
  ?contv a rak:RAK_0000208 ; rak:RAK_2000101 ?contamination ; sio:SIO_000232 ?qp .
}
```

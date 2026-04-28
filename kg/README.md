# EQMGC Knowledge Graph

Standalone semantic data resource for the Empty Quarter Microbial Genome Catalogue (EQMGC).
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

New EQMGC classes start at `RAK_0000200`; new properties at `RAK_2000100`.
The companion paper uses up to `RAK_0000094` and `RAK_2000081`.

---

## New Classes (TBox)

| ID | Label | Parent |
|---|---|---|
| `RAK_0000200` | culture sample | `sio:SIO_001050` |
| `RAK_0000201` | isolation culture | `RAK_0000200` |
| `RAK_0000202` | enrichment culture | `RAK_0000200` |
| `RAK_0000203` | genome assembly | `sio:SIO_000089` |
| `RAK_0000204` | metagenome-assembled genome | `RAK_0000203` |
| `RAK_0000205` | genome assembly process | `RAK_0000070` |
| `RAK_0000206` | genome quality assessment process | `RAK_0000070` |
| `RAK_0000207` | genome completeness measurement value | `sio:SIO_000070` |
| `RAK_0000208` | genome contamination measurement value | `sio:SIO_000070` |
| `RAK_0000209` | BUSCO completeness measurement value | `sio:SIO_000070` |
| `RAK_0000210` | dRep species cluster | `sio:SIO_001096` |
| `RAK_0000211` | sequencing run | `RAK_0000070` |
| `RAK_0000212` | ONT sequencing run | `RAK_0000211` |
| `RAK_0000213` | PacBio sequencing run | `RAK_0000211` |

## New Properties

| ID | Label | Type | Range |
|---|---|---|---|
| `RAK_2000100` | hasCompleteness | datatype | `xsd:double` |
| `RAK_2000101` | hasContamination | datatype | `xsd:double` |
| `RAK_2000102` | hasBUSCOCompleteness | datatype | `xsd:double` |
| `RAK_2000103` | hasQualityTier | datatype | `xsd:string` |
| `RAK_2000104` | hasCultureMedium | object | MICRO term IRI |
| `RAK_2000105` | isRepresentativeOf | object | `RAK_0000210` |

---

## Output Files

| File | Contents |
|---|---|
| `output/eqmgc_tbox.ttl` | OWL class and property definitions |
| `output/eqmgc_sites_env_samples.ttl` | Sampling sites + environmental samples |
| `output/eqmgc_cultures.ttl` | 326 culture samples (isolates + enrichments + thermophilic) |
| `output/eqmgc_assemblies.ttl` | 723 genome assemblies + 349 sequencing runs |
| `output/eqmgc_drep_clusters.ttl` | 171 dRep species clusters |

## ShEx Validation Schemas

| Schema | Validates |
|---|---|
| `shex/sites_env_samples.shex` | Sampling sites and environmental samples |
| `shex/cultures.shex` | Culture samples (isolates + enrichments) |
| `shex/assemblies.shex` | Genome assemblies + QC measurement values |
| `shex/sequencing.shex` | Sequencing runs |
| `shex/drep_clusters.shex` | dRep species clusters |

---

## Requirements

```bash
conda create -n kg python=3.11 rdflib -y
conda activate kg
```

For ShEx validation and ELK consistency checking:
```bash
# Apache Jena (for ShEx via shex.js or pyshex)
pip install pyshex

# ELK via robot (OWL reasoner CLI)
# Download: https://github.com/ontodev/robot/releases
# java -jar robot.jar reason --reasoner ELK --input eqmgc_tbox.ttl --output eqmgc_tbox_inferred.ttl
```

---

## How to Run

Run from the `eqmgc/` root directory:

```bash
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc

python3 kg/01_generate_tbox.py
python3 kg/02_generate_sites_env_samples.py
python3 kg/03_generate_culture_samples.py
python3 kg/04_generate_assemblies.py
python3 kg/05_generate_drep_clusters.py
```

Each script prints a summary line with triple count and record count.

### ShEx Validation

After generating all Turtle files, validate each module:

```bash
conda activate kg
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc

# Validate sites + env samples
python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_sites_env_samples.ttl \
    kg/shex/sites_env_samples.shex

# Validate culture samples
python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_cultures.ttl \
    kg/shex/cultures.shex

# Validate genome assemblies
python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_assemblies.ttl \
    kg/shex/assemblies.shex

# Validate sequencing runs
python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_assemblies.ttl \
    kg/shex/sequencing.shex

# Validate dRep clusters
python3 -m pyshex.evaluate \
    -f turtle kg/output/eqmgc_drep_clusters.ttl \
    kg/shex/drep_clusters.shex
```

### ELK Consistency Check

```bash
# Download robot.jar once:
wget -O robot.jar https://github.com/ontodev/robot/releases/latest/download/robot.jar

java -jar robot.jar reason \
    --reasoner ELK \
    --input kg/output/eqmgc_tbox.ttl \
    --output kg/output/eqmgc_tbox_inferred.ttl
# If no error → ontology is consistent under OWL-EL profile
```

### Merge for Zenodo deposit

To merge all modules into a single file for Zenodo deposit:

```bash
cat kg/output/eqmgc_tbox.ttl \
    kg/output/eqmgc_sites_env_samples.ttl \
    kg/output/eqmgc_cultures.ttl \
    kg/output/eqmgc_assemblies.ttl \
    kg/output/eqmgc_drep_clusters.ttl \
    > kg/output/eqmgc_full.ttl
```

---

## Design Decisions

- **Standalone KG**: separate Turtle files, not an extension to rubalkhali.science.
  Uses the same `rak:` namespace for interoperability — classes can be cross-queried
  by loading both KGs into a triple store.
- **SIO upper ontology**: follows the companion paper. Culture samples → `sio:SIO_001050`;
  measurement values → `sio:SIO_000070`; `isDerivedFrom` → `sio:SIO_000244`.
- **ENVO**: env_broad_scale / env_local_scale / env_medium from ENA metadata.
  EQMGC samples cover pond water, sediment, saline pan — different from companion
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

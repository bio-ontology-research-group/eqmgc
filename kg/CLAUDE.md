# EQMGC Knowledge Graph — Claude Context

## Project in one sentence

Build a formal OWL 2 DL knowledge graph for the Empty Quarter Microbial Genome Catalogue
(EQMGC): 36 environmental samples, 326 culture samples, 349 sequencing runs, 892 genome
assemblies + MAGs, 171 dRep species clusters. Namespace shared with the companion RAK data
paper (`https://rubalkhali.science/kb/`).

---

## Directory layout

```
kg/
  schema.yml                 ← SINGLE SOURCE OF TRUTH for TBox + decisions
  sync_schema_doc.py         ← regenerates AUTO-GEN blocks in schema.md from schema.yml
  EQMGC_KG_schema.md/.pdf   ← schema reference document (partly auto-generated)
  IRI_REGISTRY.md            ← full sequential IRI sub-range table
  01_generate_tbox.py        ← generates eqmgc_tbox.ttl from schema.yml
  02_generate_sites_env_samples.py
  03_generate_culture_samples.py
  04_generate_assemblies.py
  05_generate_drep_clusters.py
  06_generate_dna_extraction.py
  shex/                      ← ShEx validation shapes
    sites_env_samples.shex
    cultures.shex
    assemblies.shex
    sequencing.shex
    drep_clusters.shex
    dna_extraction.shex
  output/                    ← generated TTL files (gitignored)
    maps/                    ← cross-generator IRI mapping TSVs
      env_sample_map.tsv     (gen 02 → gen 03)
      culture_sample_map.tsv (gen 03 → gen 04)
      genome_map.tsv         (gen 04 → gen 05)
      dna_extract_map.tsv    (gen 06 → gen 04)
```

---

## Preferred modification sequence

**Always follow this order. Never skip steps.**

1. **Edit `schema.yml`** — classes, properties, software, process chains, pending items
2. **Run `python sync_schema_doc.py`** — updates AUTO-GEN blocks in `EQMGC_KG_schema.md`
3. **Manually edit narrative sections of `EQMGC_KG_schema.md`** — examples, SPARQL queries,
   module descriptions (these are outside the AUTO-GEN markers and not touched by sync)
4. **Rebuild PDF**: `pandoc EQMGC_KG_schema.md -o EQMGC_KG_schema.pdf --pdf-engine=xelatex --toc -V geometry:margin=2cm`
5. **Update ShEx files** in `shex/` if the change affects ABox structure
6. **Update generator scripts** to match the new schema

Do NOT edit the schema.md AUTO-GEN blocks directly — they are overwritten by sync.
Do NOT run generators during planning; only run after the plan is fully agreed.

---

## Run order

```bash
conda activate kg
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc/kg
python 01_generate_tbox.py
python 02_generate_sites_env_samples.py   # writes output/maps/env_sample_map.tsv
python 03_generate_culture_samples.py     # reads env_sample_map.tsv; writes culture_sample_map.tsv
python 06_generate_dna_extraction.py      # reads culture_sample_map.tsv; writes dna_extract_map.tsv
python 04_generate_assemblies.py          # reads culture_sample_map.tsv + dna_extract_map.tsv; writes genome_map.tsv
python 05_generate_drep_clusters.py       # reads genome_map.tsv
```

---

## Key design decisions (non-obvious; refer before changing)

### Shared namespace — no owl:sameAs for sites
Companion KG and EQMGC share `https://rubalkhali.science/kb/`. The 5 sampling sites are
companion individuals (`RAK_1000041`, `RAK_1000050`, `RAK_1000052`, `RAK_1000059`,
`RAK_1000060`) reused directly. No `owl:sameAs` needed.

### ENVO annotation pattern — direct property assertions
ENVO annotations use three dedicated object properties:
```turtle
sample  rak:RAK_2000107  envo:01000179 .   # hasEnvBroadScale
        rak:RAK_2000108  envo:01000935 .   # hasEnvLocalScale
        rak:RAK_2000109  envo:00001998 .   # hasEnvMedium
```
No intermediate named individual node. No `sio:SIO_000008`. No label.
(Old pattern used `envo_{id}_{col}` nodes — this was wrong and has been removed.)

### Taxonomy at genome level only
Culture samples (`RAK_0000201`/`RAK_0000202`) are NOT annotated with NCBITaxon.
Taxonomy is assigned only at the genome/MAG level via:
- GTDB-Tk → `TaxonomyProcess (RAK_0000221)` → `TaxAnnotation (RAK_0000222)` (rdfs:label = full GTDB string)
- NCBITaxon: `rdf:type obo:NCBITaxon_{tax_id}` directly on genome/MAG individual (pending taxids)

### NCBITaxon source routing
Routing key is **ASSEMBLY_TYPE column in assemblies.tsv** (not the metadata track):
- `clone or isolate` → tax_id from `cultures_ena.tsv` (join via `sample_alias`)
- `primary metagenome` → tax_id from `binned_biosamples.tsv` (join via `sample_alias` = `genome_id`)
Some isolate culture samples have `primary metagenome` ASSEMBLY_TYPE and vice versa.

### Sequential IRI scheme
All ABox individuals use sequential numbered IRIs (companion KG convention). Full registry
in `IRI_REGISTRY.md`. Key ranges:

| Prefix | Range | Entity |
|--------|-------|--------|
| RAK_6  | 100001+ | Env samples (sorted by sample_id) |
| RAK_6  | 200001+ | Culture samples (sorted by sample_name, all tracks) |
| RAK_7  | 100001+ | Reads datasets |
| RAK_7  | 200001+ | Isolate genomes |
| RAK_7  | 300001+ | Metagenome assemblies |
| RAK_7  | 400001+ | MAGs |
| RAK_7  | 500001+ | dRep clusters |
| RAK_4  | 100001+ | QC completeness values |
| RAK_4  | 101001+ | QC contamination values |
| RAK_4  | 102001+ | BUSCO values |
| RAK_4  | 103001+ | Coverage values |
| RAK_4  | 104001+ | Taxonomy annotations |
| RAK_P  | 500001+ | Cultivation processes |
| RAK_P  | 501001+ | ONT sequencing runs |
| RAK_P  | 502001+ | PacBio sequencing runs |
| RAK_P  | 503001+ | Assembly processes |
| RAK_P  | 504001+ | Binning processes |
| RAK_P  | 505001+ | QC processes |
| RAK_P  | 506001+ | Taxonomy processes |
| RAK_S  | 000001–7 | Software individuals |

**IRI assignment must be deterministic**: always sort by the stable key before assigning
counters. Cross-generator maps in `output/maps/` must match between generators.

### GeoSPARQL coordinates
Site coordinates are named individuals (`owl:NamedIndividual + sf:Point`) with IRIs
`rak:loc_site_{site_id}`. Same pattern as companion KG. `rdfs:label` required (ShEx).
Connected via `sio:SIO_000008` (hasAttribute) from the site individual.

### Coverage values
Coverage (`RAK_0000216`, `RAK_2000106 xsd:double`) is output of the QC process.
Source column is `COVERAGE` in `assemblies.tsv` (isolates) and `mags.tsv` (MAGs).
It is NOT in `catalogue.tsv`. Unit (UO term for fold) pending verification.

### DNA extraction — multiple extracts per culture sample
326 culture samples yield **342 DNA extracts** (not 1:1). 15 culture samples have a D-series
duplicate sequenced with HMW kits (Monarch, Nanobind), requiring a second extraction. The D_ONT
and D_PacBio runs of the same D-series share **one** DNA extract individual — except Ht-29 D3,
where D3_ONT (Nanobind) and D3_PacBio (Monarch) used different kits → two separate extract rows.
4 additional placeholder rows exist for assembly-failed thermophilic samples (D1_1, D1_4, D1_5,
D2_3) with empty `run_aliases`; total rows in file = 346, unique sequenced extracts = 342.

`DNA_extraction.tsv` is keyed by `extraction_id` (one row per extraction event):
- Regular run → `extraction_id = {sample_name}_dna`
- D-series shared → `extraction_id = D{id}_dna` (strip `_ONT`/`_PacBio` suffix); `run_aliases` lists both
- Ht-29 exception → `extraction_id = D3_ont_dna` and `D3_pb_dna` (separate rows, different kits)

**SequencingRun hasInput DNAExtract** (not culture sample directly). Gen 06 writes
`output/maps/dna_extract_map.tsv` (`run_alias → extract_IRI`); gen 04 reads it.

Concentration quantity individuals: class `PATO_0000033`; data property `RAK_2000015` (xsd:double);
unit `UO_0000275` (ng/µL); linked bidirectionally to DNA extract via `sio:isAttributeOf` /
`sio:hasAttribute`. Device: **Qubit fluorometer (`RAK_0000223`)** — dsDNA-specific, more accurate
than Nanodrop for sequencing libraries. Samples with "TOO HIGH" Qubit readings have empty
concentration (not substituted with Nanodrop): D3_6, R2_10, S1_9.

### Companion classes reused
See `schema.yml` `companion_reuse` section. Key: do NOT redefine companion classes in
EQMGC TBox. Do NOT reuse `RAK_0000071–0073` (conflicting axioms in deployed KG;
PI informed 2026-05-05).

---

## Data sources

| File | Used by | Purpose |
|------|---------|---------|
| `data/metadata/env_samples.tsv` | gen 02 | Env samples, sites, ENVO annotations |
| `data/metadata/metadata_isolates.tsv` | gen 03 | 131 isolate cultures |
| `data/metadata/metadata_enrichments.tsv` | gen 03 | 123 enrichment cultures |
| `data/metadata/metadata_thermophilic.tsv` | gen 03 | 72 thermophilic cultures (typed RAK_0000201) |
| `data/metadata/ena_submission/assemblies.tsv` | gen 04 | 349 assemblies; ASSEMBLY_TYPE discriminator; COVERAGE |
| `data/metadata/ena_submission/mags.tsv` | gen 04 | 543 MAGs; parent_assembly_name; COVERAGE |
| `catalogue.tsv` | gen 04 | 722 QC-passing genomes; checkm2/BUSCO/GTDB metrics |
| `data/metadata/ena_submission/reads_runs.tsv` | gen 04 | 349 sequencing runs; platform |
| `data/metadata/ena_submission/cultures_ena.tsv` | gen 04 (pending) | tax_id for clone-or-isolate genomes |
| `data/metadata/ena_submission/binned_biosamples.tsv` | gen 04 (pending) | tax_id for primary-metagenome MAGs; ERS accessions |
| `results/drep/data_tables/Cdb.csv` + `Wdb.csv` | gen 05 | dRep species clusters |
| `data/metadata/DNA_extraction.tsv` | gen 06 | 342 DNA extracts (346 rows incl. 4 placeholders); keyed by extraction_id ({sample}_dna scheme) |

---

## Pending items (as of 2026-05-06)

1. **NCBITaxon typing on genome nodes** — blocked on 64 novel NCBI taxids (submitted; pending)
2. **`binned_biosamples.tsv` ENA submission** — file created; awaiting taxids then submit
3. **ENA assembly accessions** — fill `ena_assembly_accession` in assemblies.tsv/mags.tsv after submission
4. **Coverage UO unit** — verify UO term for fold (x); add `sio:SIO_000221` in `add_coverage()`
5. **Gen 06 (`06_generate_dna_extraction.py`)** — written; DNA_extraction.tsv populated (instrument: Qubit, RAK_0000223); missing concentrations for 20 rows (D-series HMW + sample11/12/14/31 + 18 MR thermophilic)
6. **Run generators + ShEx validation + ELK consistency check**
7. **dRep process node** — decide if `RAK_P509001+` clustering process node needed

---

## Companion KG reference

The companion RAK data paper KG is in **`/ibex/scratch/projects/c2014/alelopezv/empty-quarter/`**
(confirmed in `empty-quarter-workbench/README.md`: "Empty Quarter knowledge graph: `~/Public/software/empty-quarter/`").
The workbench (`empty-quarter-workbench/`) is the WGS data paper analysis repo — it has no KG
generators and is not the reference for modeling decisions.

- Namespace: `https://rubalkhali.science/kb/` (same as EQMGC)
- SPARQL endpoint: `https://rubalkhali.science/sparql`
- Companion KG source: `/ibex/scratch/projects/c2014/alelopezv/empty-quarter/`

Key files to check when verifying modeling patterns:

| File | What it shows |
|------|---------------|
| `src/ontology/tsv_to_rdf_site_metadata.py` | GeoSPARQL Point pattern for sites (confirmed: `owl:NamedIndividual + sf:Point + rdfs:label + asWKT`) |
| `scripts/rdf/generate_samples_abox.groovy` | Companion env sample + ENVO annotation pattern |
| `scripts/rdf/generate_dna_abox.groovy` | DNA extraction process chain (kit, concentration, agent) |
| `scripts/rdf/generate_qc_abox.groovy` | QC measurement value pattern |
| `scripts/rdf/generate_taxonomy_abox.groovy` | Companion taxonomy assignment pattern |
| `scripts/rdf/update_rubalkhali_ontology.groovy` | TBox class definitions; verified parent IRIs |
| `src/ontology/scripts/validate_elk.groovy` | ELK reasoner validation approach |

---

## What NOT to do

- Do not edit AUTO-GEN blocks in `EQMGC_KG_schema.md` directly — use schema.yml + sync
- Do not assert ontology IDs (SIO, ENVO, UO) without verifying from the paper PDF or repo in the current session
- Do not run scripts during planning — only after plan is agreed
- Do not reuse `RAK_0000071–0073`
- Do not add `owl:sameAs` for the 5 sampling sites (same namespace, not needed)
- Do not annotate culture samples with NCBITaxon (taxonomy is at genome level)
- Do not create ENVO intermediate named individuals (use direct property assertions)

# RAK-PR Knowledge Graph — Claude Context

## Project in one sentence

Build a formal OWL 2 DL knowledge graph for the Rub' al-Khali Pangenome Reference (RAK-PR)
(RAK-PR): 36 environmental samples, 326 culture samples, 349 sequencing runs, 892 genome
assemblies + MAGs, 171 dRep species clusters. Namespace shared with the companion RAK data
paper (`https://rubalkhali.science/kb/`).

---

## Directory layout

```
kg/
  schema.yml                 ← SINGLE SOURCE OF TRUTH for TBox + decisions
  sync_schema_doc.py         ← regenerates AUTO-GEN blocks in schema.md from schema.yml
  RAKPR_KG_schema.md/.pdf   ← schema reference document (partly auto-generated)
  IRI_REGISTRY.md            ← full sequential IRI sub-range table
  01_generate_tbox.py        ← generates rakpr_tbox.ttl from schema.yml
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
    study.shex
  validation/                ← Apache Jena ShEx 4.10 validator + shape maps + sbatch runner
    shexvalidate.sh          (companion's launcher; copied)
    ShexValidate.java        (Jena entry-point; copied)
    fetch_shex_jars.groovy   (one-time jar primer; copied)
    .shex_classpath          (cached jar list)
    build_shape_maps.py      (regenerates *.shexmap from current TTL outputs)
    *.shexmap                (one per module, auto-generated)
    run_validation.sh        (single command: bash or sbatch)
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
2. **Run `python sync_schema_doc.py`** — updates AUTO-GEN blocks in `RAKPR_KG_schema.md`
3. **Manually edit narrative sections of `RAKPR_KG_schema.md`** — examples, SPARQL queries,
   module descriptions (these are outside the AUTO-GEN markers and not touched by sync)
4. **Rebuild PDF**: `pandoc RAKPR_KG_schema.md -o RAKPR_KG_schema.pdf --pdf-engine=xelatex --toc -V geometry:margin=2cm`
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
Companion KG and RAK-PR share `https://rubalkhali.science/kb/`. The 5 sampling sites are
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
Taxonomy is assigned only at the genome/MAG level via two parallel tracks:

**GTDB (process chain with provenance)** — primary classifier
- `TaxonomyProcess (RAK_0000221 ← RAK_0000070)` `hasTarget → genome`, `isSpecifiedBy → RAK_S000006` (GTDB-Tk 2.6.1)
- `hasOutput → TaxAnnotation (RAK_0000222 ← sio:SIO_001183 statement)`
- The full GTDB taxonomy string lives on `rak:RAK_2000110 hasGTDBClassification` (xsd:string); `rdfs:label` is a human-readable name
- `RAK_0000222` re-parented from `sio:SIO_000475` (biological quality) → `sio:SIO_001183` (statement) on 2026-05-10: the annotation is an *informational entity* (a record), not a *quality* of the genome

**NCBITaxon (direct type assertion)** — derived
- `genome rdf:type obo:NCBITaxon_<id>` directly on the genome/MAG individual
- NCBITaxon classification is **predicted/mapped from GTDB** (majority-vote on `bac120_metadata.tsv` r226), not independently determined — captured via `rak:RAK_2000111 hasNCBITaxonSource` (xsd:string)
- Currently pending — emitted only once novel taxids land from ENA RT #868419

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
| RAK_7  | 100001+ | FASTQ datasets (companion `RAK_0000063` instances) |
| RAK_7  | 200001+ | Isolate genomes |
| RAK_7  | 300001+ | Metagenome assemblies |
| RAK_7  | 400001+ | MAGs |
| RAK_7  | 500001+ | Species clusters (sorted by representative genome filename) |
| RAK_4  | 100001+ | QC completeness values |
| RAK_4  | 101001+ | QC contamination values |
| RAK_4  | 102001+ | BUSCO values |
| RAK_4  | 103001+ | Coverage values |
| RAK_4  | 104001+ | Taxonomy annotations |
| RAK_4  | 105001+ | DNA concentration quantities |
| RAK_5  | 100001+ | CheckM2 completeness qualities |
| RAK_5  | 101001+ | Genome contamination qualities |
| RAK_5  | 102001+ | BUSCO completeness qualities |
| RAK_5  | 103001+ | DNA concentration qualities |
| RAK_P  | 500001+ | Cultivation processes |
| RAK_P  | 501001+ | ONT sequencing runs |
| RAK_P  | 502001+ | PacBio sequencing runs |
| RAK_P  | 503001+ | Assembly processes |
| RAK_P  | 504001+ | Binning processes |
| RAK_P  | 505001+ | QC processes |
| RAK_P  | 506001+ | Taxonomy processes |
| RAK_P  | 507001+ | DNA extraction processes |
| RAK_P  | 508001+ | DNA concentration measurement processes |
| RAK_P  | 509001+ | Sampling processes |
| RAK_S  | 000001–6 | Software individuals (Flye, hifiasm, MetaBat2, CheckM2, BUSCO, GTDB-Tk) |

**IRI assignment must be deterministic**: always sort by the stable key before assigning
counters. Cross-generator maps in `output/maps/` must match between generators.

### GeoSPARQL coordinates
Site coordinates are named individuals (`owl:NamedIndividual + sf:Point`) with IRIs
`rak:loc_site_{site_id}`. Same pattern as companion KG. `rdfs:label` required (ShEx).
Connected via `sio:SIO_000008` (hasAttribute) from the site individual.

### Coverage values
Coverage (`RAK_0000216` mean depth of coverage, `RAK_2000106 hasMeanDepthOfCoverage xsd:double`) is a **direct attribute on the genome/MAG individual** via `sio:SIO_000008` (hasAttribute) — NOT an output of the QC process. Class parent: `sio:SIO_001109` (mean), because the value is a length-weighted mean of per-contig read depth — a computed statistic, not a measurement. Source: `COVERAGE` column in `assemblies.tsv` (isolates) and `mags.tsv` (MAGs); each value is `sum(depth_i × length_i) / sum(length_i)` from samtools `meandepth` or Flye `cov.`. Not in `catalogue.tsv`. No `sio:SIO_000221 hasUnit` triple — fold (×) is dimensionless and not represented in UO; the class label and property name carry the semantic.

### DNA extraction — multiple extracts per culture sample
326 culture samples yield **342 DNA extracts** (not 1:1). 15 culture samples have a D-series
duplicate sequenced with HMW kits (Monarch, Nanobind), requiring a second extraction. The D_ONT
and D_PacBio runs of the same D-series share **one** DNA extract individual — except Ht-29 D3,
where D3_ONT (Nanobind) and D3_PacBio (Monarch) used different kits → two separate extract rows.
`DNA_extraction.tsv` holds 342 rows, one per sequenced extract. (4 placeholder rows for
assembly-failed thermophilic samples D1_1/D1_4/D1_5/D2_3 were removed 2026-05-13 — those
samples were also dropped from the ENA BioSample submission.)

`DNA_extraction.tsv` is keyed by `extraction_id` (one row per extraction event):
- Regular run → `extraction_id = {sample_name}_dna`
- D-series shared → `extraction_id = D{id}_dna` (strip `_ONT`/`_PacBio` suffix); `run_aliases` lists both
- Ht-29 exception → `extraction_id = D3_ont_dna` and `D3_pb_dna` (separate rows, different kits)

**SequencingRun hasInput DNAExtract** (not culture sample directly). Gen 06 writes
`output/maps/dna_extract_map.tsv` (`run_alias → extract_IRI`); gen 04 reads it.

DNA concentration measurements follow the **canonical 4-individual measurement split**
(see Module 5 of the schema doc and the QC measurement section below):
- **Bearer**: DNA extract (`RAK_0000040`)
- **Quality**: companion class `RAK_0000043` (DNA concentration quality ⊑ `obo:PATO_0000033`); IRI range `RAK_5103001+`
- **Value**: companion class `RAK_0000044` (DNA concentration measurement value ⊑ `sio:SIO_000070`); IRI range `RAK_4105001+`
- **Process**: companion class `RAK_0000041` (DNA concentration measurement process ⊑ `sio:SIO_001054`); IRI range `RAK_P508001+`

Numeric value (`RAK_2000015 hasDNAConcentration`, xsd:double) and unit (`UO_0000275` ng/µL) are
on the **value individual only**, never on the quality. Bidirectional edges between every pair
(bearer↔quality, quality↔value, process↔value) and `process hasTarget bearer`. Device:
**Qubit fluorometer (`RAK_0000223`)** linked via `hasParticipant` on the process — dsDNA-specific,
more accurate than Nanodrop for sequencing libraries. Samples with "TOO HIGH" Qubit readings
have empty concentration (not substituted with Nanodrop): D3_6, R2_10, S1_9.

The companion's DNA generator was refactored from the collapsed pattern (single PATO_0000033
individual carrying both quality and value) to this full split during the 2026-05-07 audit;
RAK-PR's gen 06 was updated to match in this same modeling pass.

### Companion classes reused
See `schema.yml` `companion_reuse` section. Key: do NOT redefine companion classes in
RAK-PR TBox. Do NOT reuse `RAK_0000071–0073` (conflicting axioms in deployed KG;
PI informed 2026-05-05).

### Assembly hierarchy
`RAK_0000203` (genome assembly) and `RAK_0000217` (metagenome assembly) are **siblings**
under `sio:SIO_000989` (sequence assembly). `RAK_0000204` (MAG) is a child of `RAK_0000203`.
Only direct instances of 0000203 and 0000204 are QC targets — 0000217 is intermediate (input
to binning only). Single-type assertion convention: assert only the most specific class on each
individual (the parent classes are inferred via `rdfs:subClassOf`).

### Sampling process chain
Sampling: `RAK_0000024` (companion class, reused). Process individuals at `RAK_P509001+`,
sorted by sample_id. Pattern: `samplingProc hasTarget→Site` (NOT `hasInput`; matches companion
convention — sampling does not consume the site). `samplingProc hasOutput→EnvSample`.
`isDerivedFrom` retained as shortcut on the env sample.

### QC measurement pattern (canonical 4-individual split)
Genome QC values (CheckM2 completeness, BUSCO completeness, contamination) follow the
**BFO-realist measurement reification pattern** from companion `docs/MEASUREMENT_PATTERN.md`
(PI audit 2026-05-07). Coverage uses a simpler direct `hasAttribute` pattern (it's a
computed statistic, not a measurement of a quality).

Four individuals per measurement: bearer (genome) / quality / value / process.
- **Bearer**: `RAK_0000203` (assembly) or `RAK_0000204` (MAG) — `RAK_7200001+` / `RAK_7400001+`
- **Quality** classes (NEW):
  - `RAK_0000227` genome completeness quality ← `obo:PATO_0001470` (ratio)
  - `RAK_0000228` CheckM2 completeness quality ← `RAK_0000227`
  - `RAK_0000229` BUSCO completeness quality ← `RAK_0000227`
  - `RAK_0000230` genome contamination quality ← `obo:PATO_0015031` (contamination)
- **Quality individuals**: `RAK_5XXXXXX` (NEW range, mirrors companion):
  - `RAK_5100001+` CheckM2 completeness qualities (≤722)
  - `RAK_5101001+` contamination qualities (≤722)
  - `RAK_5102001+` BUSCO completeness qualities (≤722)
  - Aligned 1:1 with the corresponding RAK_4 value IRIs
- **Value** classes: `RAK_0000207`/`208`/`209` ← `sio:SIO_000070` (unchanged)
- **Process**: `RAK_0000206` ← `RAK_0000070` AND `sio:SIO_001054` (multi-parent;
  added SIO_001054 to enable the canonical pattern's property chain under ELK)

Per measurement, gen 04 emits 12 triples (3 class assertions + 4 bidirectional edge
pairs + hasTarget) plus the numeric value + unit on the value individual. The QC process
is attached to its software via `isSpecifiedBy → CheckM2 / BUSCO` (software-as-specification
convention, matching the rest of the KG; the `hasParticipant` edge that was previously
also emitted has been dropped). Both directions of every bidirectional pair are asserted
explicitly because ELK is OWL 2 EL (no inverse reasoning).

CheckM2 completeness and BUSCO completeness on the same genome are **distinct quality
individuals** — different operational definitions (bacterial single-copy markers vs.
universal orthologs) measure different things, can disagree, hence different qualities.

### dRep species clusters — pure grouping, no process node
Cluster individuals (`RAK_0000210`, `RAK_7500001+`) are pure grouping entities:
- Sort key: representative genome filename (from `Wdb.csv`) — stable across re-runs
- `dc:identifier`: `SC_001` … `SC_171`
- `rdfs:label`: "species cluster SC_NNN"
- `dc:source`: "dRep secondary_cluster {primary}_{sub}" (provenance to Cdb.csv)
- `sio:SIO_000059` hasMember → each genome
- `RAK_2000105` isRepresentativeOf → cluster (asserted on the rep genome only)

NO clustering process node. NO dRep software individual in the ABox. dRep version (3.6.2)
and parameters (95% ANI, skani) are documented in the paper methods only. Rationale:
a singleton process consuming all 722 genomes doesn't fit the per-entity process pattern
used elsewhere; the cluster IS the entity of interest. Software provenance for clusters lives
in the paper, not the KG.

### Chromosome topology — DECIDED SKIP (2026-05-07)
Linear/circular topology data exists in `data/metadata/ena_submission/manifests/assemblies/chromlists/`
(72 chromlists for 1-contig isolate assemblies; 52 circular, 20 linear). Decision: NOT modeled
in the KG. Sparse coverage (72/349, 21%), low query value, and ENA chromlists are the canonical
source. Adding KG subclasses would create asymmetric metadata. Mention topology in paper text
where the catalogue is described, not in RDF.

### Jena ShEx 4.10 validation gotchas (2026-05-19)
Three pitfalls that *will* cause confusing failures if a future contributor edits
`kg/shex/*.shex` or the sbatch wrappers without knowing them:

1. **Mutual recursion between shapes** (e.g. `Value ↔ Quality`, `Value ↔ Process`)
   does not validate reliably at our data scale. Symptom: "Cardinality violation
   min=1: 0" on every focus, or OOM at large heap. Fix: pick the canonical direction
   (see companion `docs/MEASUREMENT_PATTERN.md` §"ShEx schema" gotcha #2) and use
   `IRI` (not `@<#Shape>`) for the reverse edge. RAK-PR keeps `Value → Quality`
   and `Process → Value` as full shape-checks; `Quality → Value` and
   `Value → Process` are plain `IRI`.
2. **`IRI ?` / `LITERAL ?` / `xsd:* ?`** (cardinality 0..1) are reported as
   "Cardinality violation min=1: 0" when the data has 0 occurrences. `IRI {0,1}`
   has the same bug. Fix: write `*` instead of `?`. Generator emits 0 or 1 by
   construction so widening is safe. All shex files have header comments.
3. **Path canonicalisation through the `/ibex/scratch/projects → /ibex/project`
   symlink**: Java's `Paths.get()` keeps absolute paths as typed but resolves
   relative paths through the symlink. The schema BASE IRI and the shape-map
   shape IRIs must match exactly or every lookup fails with "No such shape".
   The three sbatch wrappers (`kg/validation/run_*.sh`) and `build_shape_maps.py`
   pin `REPO=/ibex/scratch/projects/c2014/alelopezv/eqmgc` as a constant to
   guarantee scratch-form paths everywhere. Do **not** "tidy" this to dynamic
   path resolution — under sbatch, `$0` resolves to `/var/spool/slurmd/...`.

After these fixes the 7-module shex validation finishes in ~13 s at 12 GB heap
(`sbatch kg/validation/run_validation.sh`, 16 GB SBATCH alloc).

### Same-predicate OneOf alternations in ShEx (2026-05-19)
`(sio:SIO_000291 @<#A> | sio:SIO_000291 @<#B>)` triggers a combinatorial
search in Jena ShEx 4.10 that scales poorly. Pattern used in RAK-PR for QC
process targets (genome assembly or MAG): replace with a single shape ref
to a thin union shape (`<#QCTargetShape>`) that enumerates the accepted
`rdf:type` values. The per-shape detail of each target is independently
validated via its own shape-map focus, so the union shape only needs the
type discriminator. Companion's reference `tests/measurement_pattern/measurement.shex`
uses a single shape ref for the same reason.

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
| `data/metadata/DNA_extraction.tsv` | gen 06 | 342 DNA extracts (one row each); keyed by extraction_id ({sample}_dna scheme) |

---

## Pending items (as of 2026-05-07)

### Schema-side (actionable)
1. **Run all generators + ShEx validation + ELK consistency check** — saved for end of schema work.

### External blockers
3. **NCBITaxon typing on genome nodes** — blocked on 64 novel NCBI taxids (submitted; pending)
4. **`binned_biosamples.tsv` ENA submission** — file created; awaiting taxids then submit
5. **ENA assembly accessions** — fill `ena_assembly_accession` in assemblies.tsv/mags.tsv after submission
6. **Missing DNA concentrations** — D-series HMW (16 rows) + sample11/12/14/31 (4) — awaiting colleague data; 18 MR thermophilic confirmed unavailable; 3 TOO HIGH (D3_6, R2_10, S1_9) intentionally empty.

---

## Companion KG reference

The companion RAK data paper KG is in **`/ibex/scratch/projects/c2014/alelopezv/empty-quarter/`**
(confirmed in `empty-quarter-workbench/README.md`: "Empty Quarter knowledge graph: `~/Public/software/empty-quarter/`").
The workbench (`empty-quarter-workbench/`) is the WGS data paper analysis repo — it has no KG
generators and is not the reference for modeling decisions.

- Namespace: `https://rubalkhali.science/kb/` (same as RAK-PR)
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

- Do not edit AUTO-GEN blocks in `RAKPR_KG_schema.md` directly — use schema.yml + sync
- Do not assert ontology IDs (SIO, ENVO, UO) without verifying from the paper PDF or repo in the current session
- Do not run scripts during planning — only after plan is agreed
- Do not reuse `RAK_0000071–0073`
- Do not add `owl:sameAs` for the 5 sampling sites (same namespace, not needed)
- Do not annotate culture samples with NCBITaxon (taxonomy is at genome level)
- Do not create ENVO intermediate named individuals (use direct property assertions)

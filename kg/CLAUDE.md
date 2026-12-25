# RAK-PR Knowledge Graph — Claude Context

## Project in one sentence

Build a formal OWL 2 DL knowledge graph for the Rub' al-Khali Pangenome Reference
(RAK-PR): 36 environmental samples, 326 culture samples, 349 sequencing runs, 722 catalogue
genomes (179 assemblies + 543 MAGs), 171 dRep species clusters. Namespace shared with the companion RAK data
paper (`https://rubalkhali.science/kb/`).

---

## Directory layout

```
kg/
  schema.yml                 ← SINGLE SOURCE OF TRUTH for TBox + decisions
  sync_schema_doc.py         ← regenerates AUTO-GEN blocks in schema.md from schema.yml
  RAKPR_KG_schema.md/.pdf   ← schema reference document (partly auto-generated)
  IRI_REGISTRY.md            ← full sequential IRI sub-range table
  run_generators.sh          ← runs the six generators in dependency order (01,02,03,06,04,05)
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
  validation/                ← Apache Jena ShEx 4.10 validator + shape maps + runners (see its README.md)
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
# from the repo root; activates the kg env and runs the six in this order
bash kg/run_generators.sh

# the same six, if run one at a time
python3 kg/01_generate_tbox.py
python3 kg/02_generate_sites_env_samples.py   # writes output/maps/env_sample_map.tsv
python3 kg/03_generate_culture_samples.py     # reads env_sample_map.tsv; writes culture_sample_map.tsv
python3 kg/06_generate_dna_extraction.py      # reads culture_sample_map.tsv; writes dna_extract_map.tsv
python3 kg/04_generate_assemblies.py          # reads culture_sample_map.tsv + dna_extract_map.tsv; writes genome_map.tsv
python3 kg/05_generate_drep_clusters.py       # reads genome_map.tsv
```

Validation steps and their expected counts: `kg/validation/README.md`.

---

## Key design decisions (non-obvious; refer before changing)

### Shared namespace — no owl:sameAs for sites
Companion KG and RAK-PR share `https://rubalkhali.science/kb/`. The 6 sampling sites are
companion individuals (`RAK_1000041`, `RAK_1000054`, `RAK_1000055`, `RAK_1000056`, `RAK_1000059`,
`RAK_1000060`) reused directly. No `owl:sameAs` needed.

### ENVO annotation pattern — direct property assertions
ENVO annotations use three dedicated object properties:
```turtle
sample  rak:RAK_2000207  envo:01000179 .   # hasEnvBroadScale
        rak:RAK_2000208  envo:00000279 .   # hasEnvLocalScale
        rak:RAK_2000209  envo:00001998 .   # hasEnvMedium
```
No intermediate named individual node. No `sio:SIO_000008`. No label.
(Old pattern used `envo_{id}_{col}` nodes — this was wrong and has been removed.)
The ENVO terms classify the sample's context, so the class IRI is the right object. Material participants of a
process (culture media, extraction kits) are individuals typed by their class, see the next section.

### Culture media — individuals typed by their MicrO class
One culture-medium individual per distinct `culture_medium` string (`RAK_6500001+`, sorted by that string; 33),
`rdf:type obo:MICRO_<id>` from `culture_medium_term`, `rdfs:label` = the string (name plus supplements for the
enrichment media). `culture sample rak:RAK_2000204 medium`; range of `RAK_2000204` is `obo:MICRO_0000067`.
Changed 2026-10-06 (PI review O11a); before, the object was the MicrO class IRI itself. Media and kits follow the
same pattern; ENVO terms do not.

### Taxonomy: GTDB on the genome, NCBI taxon on the organism
Culture samples (`RAK_0001001`/`RAK_0001002`) are NOT annotated with NCBITaxon.
Two tracks: GTDB-Tk annotates the genome/MAG; the NCBI taxon types the organism individual derived from the culture.

**GTDB (process chain with provenance)** — primary classifier
- `TaxonomyProcess (RAK_0001021 ← sio:SIO_000667)` `hasInput → genome`, `isSpecifiedBy → RAK_S000006` (GTDB-Tk 2.6.1)
- `hasOutput → TaxAnnotation (RAK_0001022 ← sio:SIO_001183 statement)`
- The full GTDB taxonomy string lives on `rak:RAK_2000210 hasGTDBClassification` (xsd:string); `rdfs:label` is a human-readable name
- `RAK_0001022` re-parented from `sio:SIO_000475` (biological quality) → `sio:SIO_001183` (statement) on 2026-05-10: the annotation is an *informational entity* (a record), not a *quality* of the genome

**NCBITaxon (type of the organism individual)** — derived
- One organism individual per catalogue genome (`RAK_6400001+`, sorted by genome_id), typed `obo:NCBITaxon_<id>`;
  `genome sio:SIO_000244 organism` and `organism sio:SIO_000244 culture sample`; the genome keeps its direct
  `isDerivedFrom` to the culture (shortcut), so every genome has two `isDerivedFrom` objects
- The taxon types the organism because a bacterium has a taxon and a sequence record does not (PI review O11a,
  2026-10-06; until then the genome itself was typed `obo:NCBITaxon_<id>`)
- NCBITaxon classification is **predicted/mapped from GTDB** (majority-vote on `bac120_metadata.tsv` r226 for named species; the generic "Genus sp." node from the ENA taxonomy service for genus-level placements), not independently determined — captured via `rak:RAK_2000211 hasNCBITaxonSource` (xsd:string) on the organism; domain `obo:OBI_0100026` organism, the OBI class under which NCBITaxon organisms are placed
- No TBox existential axioms: the required links are checked by the ShEx shapes (OrganismShape, two `isDerivedFrom` on genomes)
- 722 organisms typed, one per genome (the type sat on the genome itself from 2026-08-31 to 2026-10-06); the 64 novel taxids come from `taxids_received.tsv`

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
| RAK_6  | 400001+ | Organisms, one per catalogue genome (sorted by genome_id; typed obo:NCBITaxon_<id>) |
| RAK_6  | 500001+ | Culture media, one per distinct medium string (typed obo:MICRO_<id>) |
| RAK_7  | 100001+ | FASTQ datasets (companion `RAK_0000063` instances) |
| RAK_7  | 200001+ | Isolate genomes |
| RAK_7  | 300001+ | Metagenome assemblies |
| RAK_7  | 400001+ | MAGs |
| RAK_7  | 500001+ | Species clusters (number = SC id of `results/pangenome/cluster_index.tsv`) |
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

### Companion site reuse
The 6 sampling sites are companion individuals (`RAK_1000041` …, typed and located by the
companion). RAK-PR references them only as objects (`isLocatedIn`) and emits no
site, label or coordinate triples of its own.

### Coverage values
Coverage (`RAK_0001016` mean depth of coverage, `RAK_2000206 hasMeanDepthOfCoverage xsd:double`) is a **direct attribute on the genome/MAG individual** via `sio:SIO_000008` (hasAttribute) — NOT an output of the QC process. Class parent: `sio:SIO_001109` (mean), because the value is a length-weighted mean of per-contig read depth — a computed statistic, not a measurement. Source: `COVERAGE` column in `assemblies.tsv` (isolates) and `mags.tsv` (MAGs); each value is `sum(depth_i × length_i) / sum(length_i)` from the sample's own reads mapped to its assembly (samtools `meandepth` or the MetaBAT2 depth file). Not in `catalogue.tsv`. No `sio:SIO_000221 hasUnit` triple — fold (×) is dimensionless and not represented in UO; the class label and property name carry the semantic.

### DNA extraction — multiple extracts per culture sample
326 culture samples yield **342 DNA extracts** (not 1:1). 15 culture samples have a D-series
duplicate sequenced with HMW kits (Monarch, Nanobind), requiring a second extraction. The D_ONT
and D_PacBio runs of the same D-series share **one** DNA extract individual — except Ht-29 D3,
where D3_ONT (Nanobind) and D3_PacBio (Monarch) used different kits → two separate extract rows.
`DNA_extraction.tsv` holds 342 rows, one per sequenced extract.

`DNA_extraction.tsv` is keyed by `extraction_id` (one row per extraction event):
- Regular run → `extraction_id = {sample_name}_dna`
- D-series shared → `extraction_id = D{id}_dna` (strip `_ONT`/`_PacBio` suffix); `run_aliases` lists both
- Ht-29 exception → `extraction_id = D3_ont_dna` and `D3_pb_dna` (separate rows, different kits)

**SequencingRun hasInput DNAExtract** (not culture sample directly). Gen 06 writes
`output/maps/dna_extract_map.tsv` (`run_alias → extract_IRI`); gen 04 reads it.

DNA concentration measurements follow the **canonical 4-individual measurement split**
(see Module 5 of the schema doc and the QC measurement section below):
- **Target**: DNA extract (`RAK_0000040`)
- **Quality**: companion class `RAK_0000043` (DNA concentration quality ⊑ `obo:PATO_0000033`); IRI range `RAK_5103001+`
- **Value**: companion class `RAK_0000044` (DNA concentration measurement value ⊑ `sio:SIO_000070`); IRI range `RAK_4105001+`
- **Process**: companion class `RAK_0000041` (DNA concentration measurement process ⊑ `sio:SIO_001054`); IRI range `RAK_P508001+`

Numeric value (`RAK_2000015 hasDNAConcentration`, xsd:double) and unit (`UO_0010050` ng/µL) are
on the **value individual only**, never on the quality. Bidirectional edges between every pair
(bearer↔quality, quality↔value, process↔value) and `process hasInput bearer`. Device:
**Qubit fluorometer (`RAK_0001023`)** linked via `hasParticipant` on the process — dsDNA-specific,
more accurate than Nanodrop for sequencing libraries. Samples with "TOO HIGH" Qubit readings
have empty concentration (not substituted with Nanodrop): D3_6, R2_10, S1_9.

### Companion classes reused
See `schema.yml` `companion_reuse` section. Key: do not redefine the reused classes in
the RAK-PR TBox, and never assert `rdf:type`, `rdfs:label` or attributes on a companion
individual. Computational processes are `sio:SIO_000667` (software execution), not the
companion's `RAK_0000070` bioinformatic workflow (an information content entity).
`kg/validation/merge_gate.sh` verifies every reused IRI still exists in the live companion TBox.

### Assembly hierarchy
`RAK_0001003` (genome assembly) and `RAK_0001017` (metagenome assembly) are **siblings**
under `sio:SIO_000989` (sequence assembly). `RAK_0001004` (MAG) is a child of `RAK_0001003`.
Only direct instances of 0001003 and 0001004 are QC targets — 0001017 is intermediate (input
to binning only). Single-type assertion convention: assert only the most specific class on each
individual (the parent classes are inferred via `rdfs:subClassOf`).

### Sampling process chain
Sampling: `RAK_0000024` (companion class, reused). Process individuals at `RAK_P509001+`,
sorted by sample_id. Pattern: `samplingProc isLocatedIn→Site` (NOT `hasInput`; matches companion
convention — the site is where sampling happens). `samplingProc hasOutput→EnvSample`. The sample has no `isDerivedFrom` link to
the site: it comes from material there, not from the site.

### QC measurement pattern (canonical 4-individual split)
Genome QC values (CheckM2 completeness, BUSCO completeness, contamination) follow the
**SIO measurement pattern** (a measuring process generates a value for a quality of a target): target / quality / value / process.
Coverage uses a simpler direct `hasAttribute` pattern (it is a computed statistic, not
a measurement of an underlying quality).

Four individuals per measurement: target (genome) / quality / value / process.
- **Target**: `RAK_0001003` (assembly) or `RAK_0001004` (MAG) — `RAK_7200001+` / `RAK_7400001+`
- **Quality** classes (NEW):
  - `RAK_0001027` genome completeness quality ← `obo:PATO_0001470` (ratio)
  - `RAK_0001028` CheckM2 completeness quality ← `RAK_0001027`
  - `RAK_0001029` BUSCO completeness quality ← `RAK_0001027`
  - `RAK_0001030` genome contamination quality ← `obo:PATO_0015031` (contamination)
- **Quality individuals**: `RAK_5XXXXXX` (NEW range, mirrors companion):
  - `RAK_5100001+` CheckM2 completeness qualities (≤722)
  - `RAK_5101001+` contamination qualities (≤722)
  - `RAK_5102001+` BUSCO completeness qualities (≤722)
  - Aligned 1:1 with the corresponding RAK_4 value IRIs
- **Value** classes: `RAK_0001007`/`208`/`209` ← `sio:SIO_000070` (unchanged)
- **Process**: `RAK_0001006` ← `sio:SIO_000667` AND `sio:SIO_001054` (multi-parent;
  added SIO_001054 to enable the canonical pattern's property chain under ELK)

Per measurement, gen 04 emits 12 triples (3 class assertions + 4 bidirectional edge
pairs + hasInput) plus the numeric value + unit on the value individual. The QC process
is attached to its software via `isSpecifiedBy → CheckM2 / BUSCO` (software-as-specification
convention, matching the rest of the KG; the `hasParticipant` edge that was previously
also emitted has been dropped). Both directions of every bidirectional pair are asserted
explicitly because ELK is OWL 2 EL (no inverse reasoning).

CheckM2 completeness and BUSCO completeness on the same genome are **distinct quality
individuals** — different operational definitions (bacterial single-copy markers vs.
universal orthologs) measure different things, can disagree, hence different qualities.

### dRep species clusters — pure grouping, no process node
Cluster individuals (`RAK_0001010`, `RAK_7500001+`) are pure grouping entities:
- Numbering: `cluster_id` of `results/pangenome/cluster_index.tsv` (written by
  `pipeline/04_pangenome/01_select_clusters.py`, which sorts by representative genome filename and can
  keep the ids of an earlier index when representatives change); the IRI number follows the SC number
- `dc:identifier`: `SC_001` … `SC_171`
- `rdfs:label`: "species cluster SC_NNN"
- `dc:source`: "dRep secondary_cluster {primary}_{sub}" (provenance to Cdb.csv)
- `sio:SIO_000059` hasMember → each genome
- `RAK_2000205` isRepresentativeOf → cluster (asserted on the rep genome only)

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

### Jena ShEx 4.10 validation gotchas
Three pitfalls that cause confusing failures if `kg/shex/*.shex` or the sbatch
wrappers are edited without knowing them:

1. **Mutual recursion between shapes** (e.g. `Value ↔ Quality`, `Value ↔ Process`)
   does not validate reliably at this data scale. Symptom: "Cardinality violation
   min=1: 0" on every focus, or out-of-memory at large heap. Fix: pick the canonical
   direction and use `IRI` (not `@<#Shape>`) for the reverse edge. RAK-PR keeps
   `Value → Quality` and `Process → Value` as full shape-checks; `Quality → Value`
   and `Value → Process` are plain `IRI`.
2. **`IRI ?` / `LITERAL ?` / `xsd:* ?`** (cardinality 0..1) are reported as
   "Cardinality violation min=1: 0" when the data has 0 occurrences. `IRI {0,1}`
   has the same bug. Fix: write `*` instead of `?`. Generators emit 0 or 1 by
   construction so widening is safe; all shex files carry header comments noting this.
3. **Path canonicalisation through filesystem symlinks**: Java's `Paths.get()`
   keeps absolute paths as typed but resolves relative paths through symlinks.
   The schema BASE IRI and the shape-map shape IRIs must match exactly or every
   lookup fails with "No such shape". `build_shape_maps.py` therefore writes shape IRIs
   relative to the map (`<../shex/<file>.shex#Shape>`), which Jena resolves against the
   map file's location, and `kg/validation/run_*.sh` pass both the `.shex` and the
   `.shexmap` file as absolute paths under one `REPO="$BASE_DIR"` (from `config.sh`, a
   physical `pwd -P` path), so both sides resolve to the same string. Do not pass one of
   the two as a relative path or through a different mount: under sbatch, `$0` resolves
   to a SLURM spool path. The relative form also keeps site paths out of the maps and
   resolves the same way in the deposit archive (`knowledge_graph/validation/` next to
   `knowledge_graph/shex/`).

After these fixes the 7-module ShEx validation finishes in ~13 s at 12 GB heap
(`sbatch kg/validation/run_validation.sh`, 16 GB SBATCH allocation).

### Same-predicate OneOf alternations in ShEx
`(sio:SIO_000230 @<#A> | sio:SIO_000230 @<#B>)` triggers a combinatorial search
in Jena ShEx 4.10 that scales poorly. Pattern used in RAK-PR for QC process
targets (genome assembly or MAG): replace with a single shape ref to a thin
union shape (`<#QCTargetShape>`) that enumerates the accepted `rdf:type` values.
The per-shape detail of each target is independently validated via its own
shape-map focus, so the union shape only needs the type discriminator.

---

## Data sources

| File | Used by | Purpose |
|------|---------|---------|
| `data/metadata/env_samples.tsv` | gen 02 | Env samples, sites, ENVO annotations |
| `data/metadata/metadata_isolates.tsv` | gen 03 | 131 isolate cultures |
| `data/metadata/metadata_enrichments.tsv` | gen 03 | 123 enrichment cultures |
| `data/metadata/metadata_thermophilic.tsv` | gen 03 | 72 thermophilic cultures (typed RAK_0001001) |
| `data/metadata/ena_submission/assemblies.tsv` | gen 04 | 349 assemblies; ASSEMBLY_TYPE discriminator; COVERAGE |
| `data/metadata/ena_submission/mags.tsv` | gen 04 | 543 MAGs; parent_assembly_name; COVERAGE |
| `catalogue.tsv` | gen 04 | 722 QC-passing genomes; checkm2/BUSCO/GTDB metrics |
| `data/metadata/ena_submission/reads_runs.tsv` | gen 04 | 349 sequencing runs; platform |
| `data/metadata/ena_submission/cultures_ena.tsv` | gen 04 | tax_id for clone-or-isolate genomes |
| `data/metadata/ena_submission/binned_biosamples.tsv` | gen 04 | tax_id for primary-metagenome MAGs; ERS accessions |
| `results/drep/data_tables/Cdb.csv` + `Wdb.csv` | gen 05 | dRep species clusters |
| `data/metadata/DNA_extraction.tsv` | gen 06 | 342 DNA extracts (one row each); keyed by extraction_id ({sample}_dna scheme) |

---

## Related resources

The base Rub' al-Khali knowledge graph that RAK-PR extends (TBox v3.3.0) is described in the
companion data paper and served live at:

- Namespace: `https://rubalkhali.science/kb/` (shared with RAK-PR)
- SPARQL endpoint: [`https://rubalkhali.science/sparql`](https://rubalkhali.science/sparql)
- Web portal: [`https://rubalkhali.science/`](https://rubalkhali.science/)

RAK-PR's TBox extension and ABox modules are built to load into that graph (the named graph is the
portal maintainer's choice) and ship in the Zenodo deposit accompanying the RAK-PR paper. They are
not loaded on the public endpoint yet; `rakpr_tbox.ttl` imports the companion TBox and
`kg/validation/merge_gate.sh` + `run_elk.sh` check the merge against the live companion TBox.

---

## Editing rules

- Edit `schema.yml` first; run `python sync_schema_doc.py` to refresh AUTO-GEN blocks in `RAKPR_KG_schema.md`. Do not edit AUTO-GEN blocks by hand.
- Do not redefine reused classes in the RAK-PR TBox. The reuse list is in `schema.yml` under `companion_reuse`.
- Do not reuse `RAK_0000071`–`RAK_0000073` (conflicting axioms in the deployed graph).
- Do not add `owl:sameAs` for the 6 sampling sites — the shared namespace makes the IRIs identical already.
- Do not annotate culture samples or genomes with NCBITaxon. The taxon types the organism individual derived from the culture; GTDB-Tk annotations stay on the genome / MAG.
- Do not create intermediate ENVO named individuals; use direct property assertions (see "ENVO annotation pattern" above).

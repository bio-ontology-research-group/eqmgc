# Metadata — Rub' al-Khali Pangenome Reference (RAK-PR)

Metadata files for cultured isolates, enrichment samples, and thermophilic isolates collected from the Rub' al Khali, Saudi Arabia.

- **Sites 41, 59, 60** — desert oasis and saline pan sites (March 2023)
- **Sites 54, 55, 56** — aeolian lake (54), saline pan (55) and soil biocrust and dune (56, two collection points); sites of the fifth expedition, source of the thermophilic soil isolates (October 2025)

Four reference TSV files, the soil metagenome library table `wgs_libraries.tsv`, and an `ena_submission/` subfolder for the ENA submission spreadsheets and scripts.

---

## ENA submission status

All samples registered under ENA study **PRJEB111735** (registered as `Empty Quarter Microbial Genome Catalogue`, the project's pre-RAK-PR name; sample `project name` attributes renamed to RAK-PR 2026-09-01, study retitle in the Webin portal 2026-09).

| Sample group | Count | ENA accessions |
|---|---|---|
| Environmental source samples | 36 | ERS29723896 — ERS29723931 |
| Pure culture isolates | 131 | ERS29724490 — ERS29724620 |
| Enrichment cultures | 123 | ERS29724651 — ERS29724784 |
| Thermophilic soil isolates | 72 | ERS29724805 — ERS29724876 |

Each culture sample's `ena_accession` column in the reference TSVs holds its registered ERS accession. The `derived_from` column links each culture to its source environmental BioSample.

---

## Files

### `env_samples.tsv` — Environmental source samples (36 rows)

One row per unique environmental sample. All culture-derived samples link back via `env_sample_name`.

| Column | Description | Example |
|---|---|---|
| `sample_id` | Unique sample identifier | `59-MR-WR1`, `EQ-C1-D`, `60-G` |
| `site` | Collection site number | `59`, `54` |
| `material` | Sample material type | `Pond water`, `Soil`, `Composite (water, mud, biofilm)` |
| `collection_date` | ISO 8601 date | `2023-03-20`, `2025-10-14` |
| `geo_loc_name` | NCBI-formatted location | `Saudi Arabia: Rub' al Khali, Site 59` |
| `lat_lon` | Decimal degrees, NCBI format | `20.656260 N 54.635868 E` |
| `env_broad_scale` | MIxS biome with ENVO term | `desert biome [ENVO:01000179]` |
| `env_local_scale` | MIxS habitat feature with ENVO term | `desert oasis [ENVO:00000156]` |
| `env_medium` | MIxS material with ENVO term | `pond water [ENVO:00002228]` |
| `ena_accession` | ENA BioSample accession (assigned post-registration) | `ERS29723896` |

**ENVO terms used:**

| Category | Material | Term | ENVO ID |
|---|---|---|---|
| Biome | All samples | desert biome | ENVO:01000179 |
| Feature | Oasis sites (59, 60) | desert oasis | ENVO:00000156 |
| Feature | Saline pan (41) | saline pan | ENVO:00000279 |
| Feature | Thermophile collection point C1 (Site 54) | aeolian lake | ENVO:01001105 |
| Feature | Thermophile collection point C2 (Site 55) | saline pan | ENVO:00000279 |
| Feature | Thermophile collection point C3 (Site 56, crust) | soil biocrust | ENVO:01000910 |
| Feature | Thermophile collection point C4 (Site 56, dune) | dune | ENVO:00000170 |
| Medium | Pond water (60-A, 60-MR-WR, 59-MR-WR1/WR2, algae samples) | pond water | ENVO:00002228 |
| Medium | Soil / Saline soil | soil | ENVO:00001998 |
| Medium | Sediment | sediment | ENVO:00002007 |
| Medium | Biofilm (60-MR-BF1, 60-R, 60-RG, 60-Gs, 60-Gm) | biofilm material | ENVO:01000156 |
| Medium | Composite (60-G, water + mud + biofilm) | environmental material | ENVO:00010483 |

**Site 60 samples:** 60-A is a pond water sample, 60-M is a sediment sample collected at depth inside the pond, and 60-G is a composite sample pooling water, mud and biofilm material. The four biofilm phase samples (60-R, 60-RG, 60-Gs, 60-Gm) are visually distinct phases of a single biofilm collection (red, red/green interface, green static, green mixed). Note: 60-RG was originally "60-R/G" but slash removed for ENA alias compatibility.

---

### `metadata_isolates.tsv` — NCBI BioSample metadata for isolates (131 rows)

One row per isolate culture. Submitted to ENA under checklist ERC000011 (default sample).

| Column | NCBI/ENA field | Description |
|---|---|---|
| `sample_name` | sample_alias | Unique isolate ID (e.g. `MR59-1`) |
| `organism` | scientific_name | NCBI-compatible organism name |
| `strain` | strain | Strain designation (same as sample_name); empty for `Bacterium` |
| `collection_date` | collection date | ISO 8601: `2023-03-20` |
| `geo_loc_name` | — | NCBI-formatted location (split into region/country for ENA) |
| `lat_lon` | lat_lon | Decimal degrees, NCBI format |
| `isolation_source` | isolation_source | Free text: material + habitat + region |
| `env_sample_name` | — | Links to `env_samples.tsv` |
| `enrichment_name` | — | Blank for isolates |
| `env_broad_scale` | — | ENVO biome term (kept for reference, not in ENA default checklist) |
| `env_local_scale` | — | ENVO habitat feature term |
| `env_medium` | — | ENVO material term |
| `culture_medium` | — | Full culture medium name |
| `culture_medium_term` | — | MicrO class of the culture medium (`MICRO:` CURIE) |
| `derived_from` | sample_derived_from | ENA BioSample accession of source env sample |
| `ena_accession` | — | ENA BioSample accession (assigned post-registration) |
| `note` | — | Flags (e.g. possible mixed culture) |

---

### `metadata_enrichments.tsv` — NCBI BioSample metadata for enrichment cultures (123 rows)

One row per unique enrichment BioSample. Same column structure as isolates. Key differences:

| Column | Value |
|---|---|
| `sample_name` | Primary culture ID (non-D where a D duplicate exists; D3 registered as `Ht-29`) |
| `organism` | NCBI metagenome term based on source material (see below) |
| `strain` | Empty — enrichments are not pure cultures |
| `enrichment_name` | Enrichment condition code (e.g. `60-Suc-A`) |
| `derived_from` | ENA BioSample accession of source env sample |

**Organism terms by source:**

| Source sample | organism |
|---|---|
| 60-A (pond water) | `freshwater metagenome` |
| 60-M (sediment) | `sediment metagenome` |
| 60-R, 60-RG, 60-Gs, 60-Gm (phases of Site 60 biofilm) | `biofilm metagenome` |
| 41-SSe (saline sediment) | `sediment metagenome` |
| 41-SSo (saline soil) | `soil metagenome` |
| 60-G (composite) | `metagenome` |

**D sample handling:**
15 D samples are re-sequencing runs of existing cultures under the same enrichment condition. Each D sample shares a BioSample with its counterpart (non-D primary). D3 has no surviving counterpart (Ht-29 yielded no assembly) and is registered as `Ht-29`. The D genome IDs and their corresponding SRA runs link back to the primary BioSample.

---

### `metadata_thermophilic.tsv` — NCBI BioSample metadata for thermophilic soil isolates (72 rows)

One row per thermophilic isolate cultured at 50°C on Nutrient Agar from desert soil. Same column structure as isolates. Samples come from 4 collection points (C1-C4) at three Trip 5 sites, assigned from the field sheet (`c1 same samples as sampling site 54`, `c2 identical to site 55`, `camp 4 ... near dune` at Site 56, `c3 ... at the crust site`).

| Site | Collection points | Collection date | Local context | Soil types |
|---|---|---|---|---|
| 54 | C1 | 2025-10-15 | aeolian lake | Deep, Rhizosphere, Surface |
| 55 | C2 | 2025-10-15 | saline pan | Deep, Rhizosphere, Surface |
| 56 | C3 | 2025-10-15 | soil biocrust | Deep, Surface |
| 56 | C4 | 2025-10-15 | dune | Deep, Rhizosphere, Surface |

Sample-level fields that repeat environmental-sample information (date, location, coordinates, ENVO contexts, isolation source) are propagated from `env_samples.tsv` by `sync_env_sample_fields.py` into the three culture tables and the ENA sheets (`env_samples_ena.tsv`, `cultures_ena.tsv`, `binned_biosamples.tsv`); edit `env_samples.tsv` and run the script.

Note: C3 has no Rhizosphere samples (11 env samples total, not 12).

**Organism assignment rules:**
- Unbinned, passing quality (HQ/MQ): GTDB-Tk organism name (converted to NCBI)
- Unbinned, low quality (LQ): `Bacterium`
- Binned, 1 passing genome: GTDB-Tk organism of the passing bin
- Binned, mixed culture (multiple passing genomes): `Bacterium`

**Binned samples:** D1_2 (mixed, 3 passing), D1_3 (1 passing), D3_5 (1 passing), R1_7 (mixed, 2 passing).

---

### `wgs_libraries.tsv` — Soil metagenome libraries of the Kraken2 benchmark (551 rows)

One row per library of the 551-library cohort (`validation/kraken2/cohort_551.txt`): ENA study
PRJEB125153, BioSample, experiment and run accessions (three libraries were sequenced twice and carry
two `;`-separated ERX/ERR values), instrument, library kit, sampling trip, `classification_test_set`
(1 for the 550 benchmark libraries; F5Dr1 = 0, fewer than 10,000 read pairs) and `note`. Copied from
the reads deposit record of the companion MAGs repository (`code/ena_deposit/wgs_runs.tsv`); shipped
in the Zenodo deposit as `metagenome_libraries.tsv`.

---

## ENA submission spreadsheets — `ena_submission/`

ENA-formatted tables and the scripts of the completed submission; see
`ena_submission/README.md` for the order in which the scripts were used.

| File | Purpose |
|---|---|
| `env_samples_ena.tsv` | 36 environmental samples, GSC MIxS miscellaneous checklist (ERC000025) |
| `cultures_ena.tsv` | 326 culture samples (isolates, enrichments, thermophilic isolates), ENA default sample checklist (ERC000011) |
| `binned_biosamples.tsv` | binned metagenome BioSamples, GSC MIxS MAG checklist (ERC000050) |
| `reads_runs.tsv` | 349 sequencing runs with their file names and ENA run accessions |
| `assemblies.tsv` | 349 primary assemblies: assembly type, coverage, ENA assembly accessions |
| `mags.tsv` | 543 binned genomes: parent assembly, coverage, ENA accessions |
| `taxon_registration.tsv`, `biosample_taxon_updates.tsv`, `taxids_received.tsv` | the 64 novel taxa requested from ENA, the BioSamples to update, and the taxids received |


**Submission notes:**
- Env samples use **GSC MIxS miscellaneous (ERC000025)** to capture structured ENVO context
- Cultures use **ENA default sample checklist (ERC000011)** — proper category for cultured organisms
- All cultures link to their source env sample via `sample_derived_from` (ENA accession)
- For "X sp." organisms, the submittable taxid is the "X sp." node, or `X sp. (in: <group>)` for homonym genera (Bacillus: `Bacillus sp. (in: firmicutes)`) — NOT the genus taxid (which may resolve to non-bacterial homonyms like insect Bacillus)

---

## Organism name assignment

NCBI requires organism names from NCBI Taxonomy, not GTDB. Names are assigned using `pipeline/utils/gtdb_to_ncbi_organism.py`, which applies the following hierarchy:

1. **Known species** — NCBI majority-vote name from GTDB species cluster (>=50% of genomes in `bac120_metadata.tsv`), unless that name is a `"Genus sp. <strain>"` node, which goes to step 2
2. **Novel species, known genus** — the generic `"{genus} sp."` node, or its `"{genus} sp. (in: <group>)"` form for homonym genera, looked up in the ENA taxonomy service and taken only if bacterial and submittable; never another lab's `"{genus} sp. <strain>"` node (GTDB suffix stripped first: `Pseudomonas_E` -> `Pseudomonas`)
3. **Novel genus, known family** — `"{family} bacterium"`
4. **Mixed culture or unresolvable** — `"Bacterium"`

Mixed cultures are flagged in the `note` column with CheckM2 contamination values. Multi-bin cultures (where assembly resolved >1 genome) are also assigned `"Bacterium"` since the BioSample represents the whole culture.

LQ genomes with no reliable taxonomy are assigned `"Bacterium"` and have no strain designation.

**Important: use submittable "X sp." taxids, not genus taxids.** ENA rejects genus-level taxa for sample registration. Use ENA taxonomy API to find the `submittable=true` entry for each "X sp." name.

---

## MicrO classes for culture media

| Medium | MicrO label | MicrO CURIE |
|---|---|---|
| Tryptic Soy Broth (TSB) | tryptic soy broth | MICRO:0000113 |
| Luria-Bertani (LB) | LB medium | MICRO:0000562 |
| Marine Broth 2216 (MB2216) | ZoBell marine medium | MICRO:0000066 |
| Reasoner's 2A (R2A) | R2A medium | MICRO:0000541 |
| NB-Pyruvate (NBP) | nutrient broth | MICRO:0000082 |
| Nutrient Agar (NA) | nutrient agar 1.5% | MICRO:0000553 |
| M9-based enrichment media | supplemented M9 medium | MICRO:0002437 |
| Simulated Medium (SIM) | generic culture medium | MICRO:0000067 |
| LB-based enrichment media (G samples) | LB medium | MICRO:0000562 |

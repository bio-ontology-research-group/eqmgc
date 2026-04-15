# Metadata — Empty Quarter Microbial Genome Catalogue

Metadata files for cultured isolates and enrichment samples collected from desert oasis sites in the Rub' al Khali, Saudi Arabia (Sites 59 and 60, Trip 3, 21 February 2024).

Three files are maintained here. Each new dataset (enrichments, soil) should follow the same structure.

---

## Files

### `env_samples.tsv` — Environmental source samples (16 rows)

One row per unique environmental sample. All culture-derived samples (isolates and enrichments) link back to this table via `env_sample_name`.

| Column | Description | Example |
|---|---|---|
| `sample_id` | Unique sample identifier | `59-MR-WR1` |
| `site` | Collection site number | `59` |
| `material` | Sample material type | `Surfacewater`, `Soil`, `Sediment`, `Biofilm`, `Algae` |
| `collection_date` | ISO 8601 date | `2024-02-21` |
| `geo_loc_name` | NCBI-formatted location | `Saudi Arabia: Rub' al Khali, Site 59` |
| `lat_lon` | Decimal degrees, NCBI format | `20.65626 N 54.635868 E` |
| `env_broad_scale` | MIxS biome (free text) | `desert biome` |
| `env_broad_scale_term` | MIxS biome (ENVO term) | `ENVO:01000179` |
| `env_local_scale` | MIxS habitat feature (free text) | `oasis` |
| `env_local_scale_term` | MIxS habitat feature (ENVO term) | `ENVO:00000176` |
| `env_medium` | MIxS material (free text) | `surface layer of a water body` |
| `env_medium_term` | MIxS material (ENVO term) | `ENVO:01001554` |

**ENVO terms used:**

| Material | Term | ENVO ID |
|---|---|---|
| Surfacewater / Algae | surface layer of a water body | ENVO:01001554 |
| Soil | soil | ENVO:00001998 |
| Sediment | sediment | ENVO:00002007 |
| Biofilm | biofilm | ENVO:00002034 |
| All samples (biome) | desert biome | ENVO:01000179 |
| All samples (feature) | oasis | ENVO:00000176 |

---

### `culture_conditions.tsv` — Culture conditions (272 rows)

One row per culture (isolate or enrichment). Captures how each sample was cultured.

| Column | Description | Example |
|---|---|---|
| `sample_id` | Culture/isolate ID | `MR59-1`, `C-1` |
| `type` | `isolate` or `enrichment` | `isolate` |
| `env_sample` | Source environmental sample (links to `env_samples.tsv`) | `59-MR-WR1` |
| `sample_type` | Material collected (isolates only) | `Surfacewater` |
| `enrichment_name` | Enrichment condition name (enrichments only) | `60-Suc-A` |
| `medium` | Full culture medium name | `M9 minimal medium supplemented with 20 mM sucrose` |

---

### `metadata_isolates.tsv` — NCBI BioSample metadata for isolates (131 rows)

One row per isolate culture. Ready for NCBI BioSample submission under the MIxS/MIMARKS package. The `derived_from` column is filled after BioSample accessions are assigned.

| Column | NCBI field | Description |
|---|---|---|
| `sample_name` | sample_name | Unique isolate ID (e.g. `MR59-1`) |
| `organism` | organism | NCBI-compatible organism name (see below) |
| `strain` | strain | Strain designation (same as sample_name) |
| `collection_date` | collection_date | ISO 8601: `2024-02-21` |
| `geo_loc_name` | geo_loc_name | NCBI-formatted location |
| `lat_lon` | lat_lon | Decimal degrees, NCBI format |
| `isolation_source` | isolation_source | Free text: material + habitat + region |
| `env_broad_scale` | env_broad_scale | ENVO biome term |
| `env_local_scale` | env_local_scale | ENVO habitat feature term |
| `env_medium` | env_medium | ENVO material term |
| `env_sample_name` | — | Links to `env_samples.tsv` |
| `culture_medium` | — | Full culture medium name |
| `culture_medium_term` | — | MICRO ontology term for culture medium |
| `derived_from` | derived_from | BioSample accession of source env sample (fill post-registration) |
| `note` | — | Flags (e.g. possible mixed culture) |

#### Organism name assignment

NCBI requires organism names from NCBI Taxonomy, not GTDB. Names are assigned using `pipeline/utils/gtdb_to_ncbi_organism.py`, which applies the following hierarchy:

1. **Known species** — NCBI majority-vote name from GTDB species cluster (≥50% of genomes in `bac120_metadata.tsv`)
2. **Novel species, known genus** — `"{genus} sp."` (GTDB suffix stripped: `Pseudomonas_E` → `Pseudomonas`)
3. **Novel genus, known family** — `"{family} bacterium"`
4. **Mixed culture or unresolvable** — `"bacterium"`

Mixed cultures are flagged in the `note` column with CheckM2 contamination values. Multi-bin cultures (where assembly resolved >1 genome) are also assigned `"bacterium"` since the BioSample represents the whole culture.

#### MICRO ontology terms for culture media

| Medium | MICRO term |
|---|---|
| Reasoner's 2A (R2A) | MICRO:0000543 |
| Lysogeny Broth (LB) | MICRO:0000562 |
| NB-Pyruvate (NBP) | MICRO:0000082 |
| All others (TSB, SIM, MB2216, etc.) | MICRO:0000067 (generic) |

---

## Creating metadata for new datasets

To add a new dataset (enrichments, soil metagenomes):

1. **`env_samples.tsv`** — add one row per new source sample. Use the same ENVO terms if collected from the same oasis sites. For new sites, determine `env_broad_scale`, `env_local_scale`, and `env_medium` from field notes.

2. **`culture_conditions.tsv`** — add one row per culture, linking to `env_samples.tsv` via `env_sample`.

3. **`metadata_enrichments.tsv`** (new file) — follow the same column structure as `metadata_isolates.tsv`. Key differences for enrichments:
   - `sample_name` = enrichment ID (e.g. `C-1.1` for bin 1 from enrichment C-1)
   - `organism` = assigned via `gtdb_to_ncbi_organism.py` from bin taxonomy
   - `strain` = leave empty (enrichments are not pure cultures)
   - `derived_from` = BioSample accession of the source environmental sample

4. **Organism names** — always use `pipeline/utils/gtdb_to_ncbi_organism.py`. Do not use GTDB names directly.

---
title: "EQMGC Knowledge Graph — Implementation Plan"
subtitle: "Outstanding Items, Design Decisions, and Generator Modifications"
author: "Desert Metagenomics Lab · KAUST"
date: "2026-05-04"
---

# Purpose

This document tracks every open task and design decision for the EQMGC KG, including
items identified during the PI meeting review and the metadata audit of May 2026.
It is the single reference for what is done, what is pending, and what decisions
have been made.

---

# Open Items — Summary

| # | Item | Category | Status | Priority |
|---|------|----------|--------|----------|
| 1 | 5 sites (not 3) — fix schema doc and generators | Documentation | **Pending** | High |
| 2 | Assembly software + version on AssemblyProcess | Generator | **Pending** | High |
| 3 | Tool versions via `sio:SIO_000339` pattern | Design + TBox | **Pending** | High |
| 4 | Coverage measurement value | Design decision | Decided: **Yes** | Medium |
| 5 | NCBI taxid on culture samples and genome nodes | Generator | **Pending** | High |
| 6 | ERR accession is the correct reads reference | Decision | **Confirmed** | — |
| 7 | RUN_REF precise MAG→ERR link from mags.tsv | Generator | **Pending** | Medium |
| 8 | MetaBat2 version = 2.15.0 | Data record | **Confirmed** | — |
| 9 | `owl:sameAs` for sites shared with companion KG | Generator | **Pending** | High |
| 10 | ENA assembly accessions (pending submission) | Data | Waiting | — |
| 11 | EQMGC_KG_schema.md corrections | Documentation | **Pending** | High |
| 12 | RAK_companion_KG_guide.md corrections | Documentation | **Pending** | Medium |

---

# Item 1 — Five Sites

## Decision

The EQMGC covers **5 sampling sites**, not 3. All 5 are present in `env_samples.tsv`
and have ENA-registered environmental samples.

| Site | Location description | Sites in companion KG? | Collection |
|------|---------------------|------------------------|------------|
| 41 | Saline pan, Site 41 | **Yes** | March 2023 |
| 59 | Desert oasis, Site 59 | **Yes** | March 2023 |
| 60 | Desert oasis with pond/biofilm, Site 60 | **Yes** | March 2023 |
| 50 | Campground, Site 50 | **Yes** | October 2025 |
| 52 | Campground, Site 52 | **Yes** | October 2025 |

## Files to fix

- `EQMGC_KG_schema.md`: data summary table, module 1 description, data flow diagram
- `kg/02_generate_sites_env_samples.py`: no code change needed (already reads all sites from tsv); update docstring only
- Generator print statement will correctly say "5 sites" once code is run

---

# Item 2 — Assembly Software Version on AssemblyProcess

## Design decision

`catalogue.tsv` does **not** contain the `PROGRAM` column and must not be merged
with `mags.tsv`. Instead, `04_generate_assemblies.py` must read `assemblies.tsv`
(for isolate assemblies) and `mags.tsv` (for enrichment/MAG assemblies) as a
secondary lookup to get `PROGRAM`, `PLATFORM`, and `COVERAGE` per genome, then
attach them to the AssemblyProcess node.

## Source

| File | Column | Covers | Values seen |
|------|--------|--------|-------------|
| `data/metadata/ena_submission/assemblies.tsv` | `PROGRAM` | Isolate primary assemblies | Flye 2.9.5, hifiasm 0.25.0 |
| `data/metadata/ena_submission/mags.tsv` | `PROGRAM` | Enrichment assemblies + MAGs | Flye 2.9.5 |

## Implementation

In `main()` of `04_generate_assemblies.py`, before processing `catalogue.tsv`,
build a `genome_id → program` and `genome_id → coverage` lookup by reading `assemblies.tsv`
and `mags.tsv` (keyed on `genome_id` for MAGs and `ASSEMBLYNAME` for primary assemblies).

Pass the lookup dict into `add_genome()`. Write `program` via `sio:SIO_000339`
(see Item 3 for pattern).

---

# Item 3 — Tool Versions: `sio:SIO_000339` isSpecifiedBy Pattern

## Background (companion KG practice)

The companion RAK KG uses `sio:SIO_000339` (isSpecifiedBy) to link every process
individual to a **method specification** (protocol) individual. For wet-lab processes
this is a protocol document node; for bioinformatic workflows it is a named software
specification individual. This is the authoritative pattern to follow.

From the guide (Listing — DNA extraction):
```turtle
RAK_P200001 a sio:SIO_000994 ;
    sio:SIO_000339 rak:DNA_ext_powersoil ;  # isSpecifiedBy → protocol
    sio:SIO_000230 soil_sample ;
    sio:SIO_000229 dna_extract .
```

## EQMGC pattern

Create one **software specification individual** per tool per version in `eqmgc_tbox.ttl`
(they are shared across all process instances of the same tool). Link each process
via `sio:SIO_000339`.

**IRI pattern:** `rak:software_{name}_{version}` (underscores replacing dots)

```turtle
# In eqmgc_tbox.ttl (or a new eqmgc_software.ttl)
rak:software_flye_2_9_5
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "Flye 2.9.5"@en ;
    dc:identifier  "flye 2.9.5" .

rak:software_hifiasm_0_25_0
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "hifiasm 0.25.0"@en ;
    dc:identifier  "hifiasm 0.25.0" .

rak:software_checkm2_1_0_2
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "CheckM2 1.0.2"@en ;
    dc:identifier  "checkm2 1.0.2" .

rak:software_busco_5_8_3
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "BUSCO 5.8.3"@en ;
    dc:identifier  "busco 5.8.3" .

rak:software_metabat2_2_15_0
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "MetaBat2 2.15.0"@en ;
    dc:identifier  "metabat2 2.15.0" .

rak:software_gtdbtk_2_6_1
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "GTDB-Tk 2.6.1 (GTDB r226)"@en ;
    dc:identifier  "gtdbtk 2.6.1" .

rak:software_drep_3_6_2
    rdf:type  owl:NamedIndividual ;
    rdfs:label  "dRep 3.6.2"@en ;
    dc:identifier  "drep 3.6.2" .
```

**Usage on process nodes:**

```turtle
rak:asmproc_ISO001_bin1
    sio:SIO_000339  rak:software_flye_2_9_5 .    # isSpecifiedBy → assembly tool

rak:qcproc_ISO001_bin1
    sio:SIO_000339  rak:software_checkm2_1_0_2 ,
                    rak:software_busco_5_8_3 .   # isSpecifiedBy → QC tools

rak:cultproc_ISO001
    sio:SIO_000339  rak:software_metabat2_2_15_0 .  # only on enrichment MAG bins
```

## Tool version reference table

| Tool | Version | Use in EQMGC | Source |
|------|---------|-------------|--------|
| Flye | 2.9.5 | Assembly (ONT enrichments + ONT isolates) | `PROGRAM` col, `assemblies.tsv` / `mags.tsv` |
| hifiasm | 0.25.0 | Assembly (PacBio isolates) | `PROGRAM` col, `assemblies.tsv` |
| MetaBat2 | **2.15.0** | Binning (enrichment MAGs only) | Confirmed manually |
| CheckM2 | 1.0.2 | Genome quality | `generate_binned_biosamples.py` constant |
| BUSCO | 5.8.3 | Genome completeness | `envs/busco.yml` |
| GTDB-Tk | 2.6.1 | Taxonomy classification | `envs/gtdbtk.yml` |
| GTDB database | r226 | Reference for GTDB-Tk | `config.sh` |
| dRep | **3.6.2** | Species clustering 95% ANI | Confirmed: `drep --version` |
| barrnap | 0.9 | rRNA gene detection | `envs/qc.yml` |
| tRNAscan-SE | 2.0.12 | tRNA detection | `envs/qc.yml` |

> dRep version confirmed as **3.6.2**.

---

# Item 4 — Coverage

## Decision: Yes, add coverage

**Rationale:** Coverage is a meaningful provenance metric:
- For MAGs: coverage drives binning quality and correlates with relative abundance
- For isolates: very low coverage may flag poor sequencing runs
- The value is already in `mags.tsv` (`COVERAGE` column) and `assemblies.tsv`
- Consistent with the ENA ERC000050 submission which already records coverage

## New TBox additions

```
RAK_0000216  "genome coverage measurement value"  parent: sio:SIO_000070
RAK_2000106  "hasCoverage"  domain: RAK_0000216  range: xsd:double
```

## Pattern

Coverage is modeled as a measurement value output of the QCProcess (same pattern
as completeness and contamination):

```turtle
rak:qcproc_ISO001_bin1
    sio:SIO_000229  rak:qcval_ISO001_bin1_coverage .

rak:qcval_ISO001_bin1_coverage
    rdf:type  owl:NamedIndividual , rak:RAK_0000216 ;
    rdfs:label  "Coverage of ISO001_bin1"@en ;
    rak:RAK_2000106  "49.89"^^xsd:double ;
    sio:SIO_000221  obo:UO_0000179 ;          # hasUnit → fold (UO_0000179)
    sio:SIO_000232  rak:qcproc_ISO001_bin1 .
```

> **Note:** UO_0000179 = "fold" (the unit for sequencing coverage). Confirm this
> is the correct UO term before implementing.

---

# Item 5 — NCBI Taxonomy

## Design decision

NCBI taxids are typed as OWL class membership on culture sample and genome nodes
using the OBO NCBI Taxonomy namespace:
`http://purl.obolibrary.org/obo/NCBITaxon_{id}`

This is identical to how the companion paper types samples with NCBI taxon classes.

## Sources

| Entity | Source file | Column | Coverage |
|--------|-------------|--------|----------|
| Isolate culture samples | `cultures_ena.tsv` | `tax_id` + `scientific_name` | 131 isolates |
| Enrichment culture samples | `cultures_ena.tsv` | `tax_id` + `scientific_name` | 123 enrichments |
| Thermophilic isolates | `cultures_ena.tsv` | `tax_id` + `scientific_name` | 72 thermophilics |
| MAG/bin genome nodes | `binned_biosamples.tsv` | `tax_id` + `scientific_name` | 548 MAGs |
| Novel species (awaiting taxids) | `taxon_registration.tsv` | `proposed_name` | 64 strains |

## Pattern

```turtle
# Culture sample typed with NCBI taxon class
rak:cs_ISO001
    rdf:type  owl:NamedIndividual ,
              rak:RAK_0000201 ,
              obo:NCBITaxon_1648923 .    # Bacillus paralicheniformis

# MAG genome typed with NCBI taxon class
rak:genome_C-1_1
    rdf:type  owl:NamedIndividual ,
              rak:RAK_0000204 ,
              obo:NCBITaxon_1648923 .
```

## Waiting on ENA/NCBI

64 novel strains have been submitted to NCBI for new taxid registration
(`taxon_registration.tsv`). These culture samples and their genomes **cannot be
typed with NCBITaxon URIs until the taxids are assigned**. The generator must skip
the NCBI type assertion for any sample where `tax_id` is absent or still "Bacterium"
level without a specific taxid.

## Implementation in `03_generate_culture_samples.py`

Read `cultures_ena.tsv` (not `metadata_*.tsv`) to get `tax_id` per culture alias.
Build a `sample_alias → tax_id` dict. In `add_culture_sample()`, if tax_id is
present and not a fallback metagenome taxid, add:
```python
g.add((cs, RDF.type, OBO[f"NCBITaxon_{tax_id}"]))
```

## Implementation in `04_generate_assemblies.py`

Read `binned_biosamples.tsv` to get `tax_id` per `sample_alias` (= genome_id).
In `add_genome()`, add `rdf:type NCBITaxon_{id}` to the genome node.

---

# Item 6 — Reads Reference Accession

## Decision: ERR is correct

`ena_run_accession` (ERR...) is the correct reference for sequencing reads in ENA.
ERX (experiment accession) is a grouping unit above the run.

| Accession type | ENA level | Used in KG |
|---------------|-----------|-----------|
| ERS | BioSample | ✅ on culture sample nodes |
| ERX | Experiment | Not captured (low priority) |
| ERR | Run | ✅ on sequencing run nodes |

All 349 runs have ERR accessions in `reads_runs.tsv`. No action needed.

---

# Item 7 — Precise RUN_REF Link (MAG → ERR)

## Background

`mags.tsv` column `RUN_REF` gives the exact ERR accession used to assemble each MAG.
Multiple MAGs from the same enrichment share the same ERR (e.g. C-1.1 and C-1.3
both map to ERR17153438). The current `sample_to_runs` approach in the generator
infers this correctly but via sample name, not via the direct genome→run table.

## Decision

Build an additional `genome_id → ERR` lookup from `mags.tsv` and `assemblies.tsv`
(`RUN_REF` column). Use it to set `hasInput → reads_dataset` more precisely in
`add_genome()`. Keep `sample_to_runs` as fallback for any genome_id not in the
`mags.tsv` table.

This lookup is already needed for Item 2 (PROGRAM), so no additional file read is required.

---

# Item 8 — MetaBat2 Version

## Confirmed

**MetaBat2 2.15.0** was used for binning. This is not recorded in any `envs/*.yml`
file. Add it to the tool reference table (Item 3) and record it in the KG as
`rak:software_metabat2_2_15_0`.

> **Action:** Add `metabat2=2.15.0` to `envs/qc.yml` or a dedicated `envs/assembly.yml`
> so the version is reproducibly documented in the repository.

---

# Item 9 — `owl:sameAs` for Shared Sites

## Decision

All five sites (41, 50, 52, 59, 60) are modeled in **both** the EQMGC KG and the companion RAK KG.

`owl:sameAs` declarations are required for all five sites so that federated SPARQL
queries can join both KGs without manual URI alignment.

## Companion paper site IRIs

The companion paper uses the `RAK_1xxxxxx` individual range for sites. The exact IRIs
for sites 41, 59, 60 must be looked up from `rubalkhali_sites.owl` (the companion
paper's site module).

> **Action:** Open `rubalkhali_sites.owl` or query `https://rubalkhali.science/sparql`
> to find the IRIs for "Site 41", "Site 59", "Site 60":
> ```sparql
> SELECT ?site ?label WHERE {
>   ?site a rak:RAK_0000002 ;
>         rdfs:label ?label .
>   FILTER(CONTAINS(?label, "41") || CONTAINS(?label, "59") || CONTAINS(?label, "60"))
> }
> ```

Once found, add to `02_generate_sites_env_samples.py`:

```python
COMPANION_SITE_IRIS = {
    "41": "https://rubalkhali.science/kb/RAK_1xxxxxx",  # fill in
    "59": "https://rubalkhali.science/kb/RAK_1xxxxxx",
    "60": "https://rubalkhali.science/kb/RAK_1xxxxxx",
}

if site_id in COMPANION_SITE_IRIS:
    g.add((site_uri(site_id), OWL.sameAs, URIRef(COMPANION_SITE_IRIS[site_id])))
```

---

# Item 10 — Pending ENA Accessions

These cannot be added until ENA responds to the submission.

| Submission | Count | Accession type | When to add |
|-----------|-------|---------------|-------------|
| MAG BioSamples | 548 | ERS (new range) | After Webin response |
| Isolate primary assemblies | 349 | GCA / ERZ | After Webin assembly submission |
| MAG assemblies | 543 | GCA / ERZ | After Webin assembly submission |

**Action when accessions arrive:** Add them as `dc:identifier` literals to the
relevant genome nodes in `04_generate_assemblies.py`. Build a lookup dict from
the new `ena_assembly_accession` column in `mags.tsv` and `assemblies.tsv`.

---

# Generator Modification Plan

## `01_generate_tbox.py`

Add:
- `RAK_0000216` — genome coverage measurement value (`sio:SIO_000070`)
- `RAK_2000106` — hasCoverage (`RAK_0000216 → xsd:double`)
- Software specification individuals (see Item 3)

## `02_generate_sites_env_samples.py`

- Fix docstring "3 sites" → "5 sites"
- Add `owl:sameAs` for all 5 sites (41, 50, 52, 59, 60) once companion IRIs are confirmed

## `03_generate_culture_samples.py`

- Add read of `cultures_ena.tsv` → `sample_alias → tax_id` mapping
- In `add_culture_sample()`: add `rdf:type obo:NCBITaxon_{id}` when tax_id available
- Skip NCBITaxon typing for novel strains with pending taxids (e.g. where scientific_name = "Bacterium" or is a novel species placeholder)

## `04_generate_assemblies.py`

- Add read of `assemblies.tsv` and `mags.tsv` → `genome_id → {program, coverage, run_ref}` dict
  - Key: `genome_id` for mags (col `genome_id`); `ASSEMBLYNAME` for assemblies (col `ASSEMBLYNAME`)
  - **Do NOT modify catalogue.tsv**
- In `add_genome()`:
  - Attach `sio:SIO_000339 → rak:software_{tool}_{version}` on AssemblyProcess
  - Add coverage measurement value node (RAK_0000216 + RAK_2000106 + UO fold unit)
  - Use `run_ref` from lookup for precise `hasInput → reads_dataset` link (overrides sample_to_runs for genomes in the lookup)
- Add read of `binned_biosamples.tsv` → `genome_id → tax_id` for NCBITaxon typing on genome nodes
- Add MetaBat2 `sio:SIO_000339` on CultivationProcess of enrichment cultures (MAG bins only)

## `shex/assemblies.shex`

- Add `RAK_0000216` to `QCValueShape`
- Add `rak:RAK_2000106 xsd:double` option
- Update `AssemblyProcessShape` to include `sio:SIO_000339 IRI` (isSpecifiedBy → software)

## `shex/sequencing.shex`

- Update `SequencingRunShape` — no change needed for accessions; already correct

---

# TBox New Classes Summary

| IRI | Label | Parent | Added in |
|-----|-------|--------|---------|
| `RAK_0000214` | cultivation process | `sio:SIO_000006` | ✅ Done |
| `RAK_0000215` | reads dataset | `sio:SIO_000089` | ✅ Done |
| `RAK_0000216` | genome coverage measurement value | `sio:SIO_000070` | **Pending** |

## TBox New Properties Summary

| IRI | Label | Domain | Range | Added in |
|-----|-------|--------|-------|---------|
| `RAK_2000100` | hasCompleteness | `RAK_0000207` | `xsd:double` | ✅ Done |
| `RAK_2000101` | hasContamination | `RAK_0000208` | `xsd:double` | ✅ Done |
| `RAK_2000102` | hasBUSCOCompleteness | `RAK_0000209` | `xsd:double` | ✅ Done |
| `RAK_2000103` | hasQualityTier | `RAK_0000203` | `xsd:string` | ✅ Done |
| `RAK_2000104` | hasCultureMedium | `RAK_0000200` | MICRO term | ✅ Done |
| `RAK_2000105` | isRepresentativeOf | `RAK_0000203` | `RAK_0000210` | ✅ Done |
| `RAK_2000106` | hasCoverage | `RAK_0000216` | `xsd:double` | **Pending** |

---

# Metadata File → Generator Mapping (Complete Reference)

| Metadata file | Generator | Fields used |
|---------------|-----------|-------------|
| `env_samples.tsv` | `02_generate_sites_env_samples.py` | sample_id, site, lat_lon, collection_date, env_*_scale, env_medium, ena_accession |
| `metadata_isolates.tsv` | `03_generate_culture_samples.py` | sample_name, organism, strain, collection_date, env_*, culture_medium_term, culture_medium, derived_from, ena_accession |
| `metadata_enrichments.tsv` | `03_generate_culture_samples.py` | same as above |
| `metadata_thermophilic.tsv` | `03_generate_culture_samples.py` | same as above |
| `cultures_ena.tsv` | `03_generate_culture_samples.py` | **tax_id** (new join for NCBI typing) |
| `catalogue.tsv` | `04_generate_assemblies.py` | genome_id, source_sample, batch, checkm2_*, busco_complete, gtdb_taxonomy, quality_tier |
| `assemblies.tsv` | `04_generate_assemblies.py` | **PROGRAM, COVERAGE, RUN_REF** (new join) |
| `mags.tsv` | `04_generate_assemblies.py` | **PROGRAM, COVERAGE, RUN_REF, tax_id (via binned_biosamples.tsv)** (new joins) |
| `binned_biosamples.tsv` | `04_generate_assemblies.py` | **tax_id** per genome_id (new join) |
| `reads_runs.tsv` | `04_generate_assemblies.py` | run_alias, sample_alias, platform, instrument, basecall_model, ena_run_accession |
| `Cdb.csv` | `05_generate_drep_clusters.py` | genome, secondary_cluster |
| `Wdb.csv` | `05_generate_drep_clusters.py` | genome, cluster |

---

# To-Do Checklist

## Immediate (before next run of generators)

- [ ] Find MetaBat2 exact conda env or log confirmation; add `metabat2=2.15.0` to `envs/qc.yml`
- [x] dRep version confirmed: **3.6.2**
- [ ] Query companion paper SPARQL endpoint to find IRIs for all 5 sites (41, 50, 52, 59, 60)
- [ ] Verify UO term for coverage unit (UO_0000179 = fold — confirm)

## Generator changes

- [ ] `01_generate_tbox.py`: add RAK_0000216, RAK_2000106, software specification individuals
- [ ] `02_generate_sites_env_samples.py`: fix docstring; add owl:sameAs for all 5 sites (41, 50, 52, 59, 60)
- [ ] `03_generate_culture_samples.py`: add cultures_ena.tsv join; add NCBITaxon typing
- [ ] `04_generate_assemblies.py`: add assemblies.tsv + mags.tsv join; add PROGRAM/COVERAGE/RUN_REF; add NCBITaxon on genome nodes
- [ ] `shex/assemblies.shex`: add coverage shape; add isSpecifiedBy on process shapes
- [ ] `shex/cultures.shex`: add NCBITaxon typing to CultureSampleShape

## Documentation

- [x] `EQMGC_KG_schema.md`: fully rewritten (condensed); all 5 sites shown as shared; dRep 3.6.2; thermophilic correctly classified; PDF recompiled
- [x] `RAK_companion_KG_guide.md`: expedition count, site count (70), sample count (2,535), ChEBI note added; PDF recompiled

## Deferred (waiting on ENA)

- [ ] Add MAG BioSample ERS accessions to `03_generate_culture_samples.py` (enrichment cultures, 548 bins)
- [ ] Add assembly GCA/ERZ accessions to `04_generate_assemblies.py`
- [ ] Add NCBITaxon URIs for novel strain taxids once assigned by NCBI

---

# Design Decisions Log

| Decision | Outcome | Date |
|----------|---------|------|
| Process chain vs isDerivedFrom backbone | Full process chains + isDerivedFrom shortcut | 2026-05 |
| Coverage in KG | **Yes** — add as measurement value via QCProcess | 2026-05 |
| ERR vs ERX for reads reference | **ERR** is the canonical run accession | 2026-05 |
| MetaBat2 version | **2.15.0** | 2026-05 |
| NCBI taxonomy representation | `rdf:type obo:NCBITaxon_{id}` on individual nodes | 2026-05 |
| Tool version representation | `sio:SIO_000339 rak:software_{name}_{version}` (isSpecifiedBy pattern) | 2026-05 |
| catalogue.tsv modification | **Do not modify**; join with assemblies.tsv / mags.tsv in generator | 2026-05 |
| All 5 sites owl:sameAs | **Yes** — companion paper IRIs to be confirmed | 2026-05 |

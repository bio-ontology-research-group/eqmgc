# RAK-PR — Paper Notes
## Rub' al-Khali Pangenome Reference (RAK-PR)

> Working document for the data paper. Last updated: 2026-04-23.
> Ibex access unavailable as of 2026-04-22 week — Guppy versions, hifiasm version, CheckM2 version, FASTQ paths, and Kraken2 benchmark results still pending from Ibex.

---

## 1. Overview

The Rub' al-Khali Pangenome Reference (RAK-PR) is a genome catalogue derived from cultured bacteria collected at desert oasis, saline pan, and campground sites in the Rub' al Khali (Empty Quarter), Saudi Arabia. The catalogue combines:

- **Isolates** — pure cultures from surface water, sediment, soil, biofilm, and algae
- **Enrichment MAGs** — metagenome-assembled genomes from selective enrichment cultures
- **Thermophilic isolates** — pure cultures from desert soils incubated at 50°C

**Catalogue total: 722 genomes** (521 HQ, 4 NC, 197 MQ) from 1,301 processed assemblies.

---

## 2. Field Collection

### Sites

| Site | Coordinates | Environment | Collection date |
|---|---|---|---|
| Site 41 | 20.539777 N, 51.946106 E | Saline pan | 2023-03-19 |
| Site 59 | 20.656260 N, 54.635868 E | Desert oasis | 2023-03-20 |
| Site 60 | 20.706374 N, 54.732106 E | Desert oasis | 2023-03-20 |
| Site 50 | 20.713850 N, 53.412300 E | Campground | 2025-10-14 |
| Site 52 | 20.839677 N, 53.668117 E | Campground | 2025-10-15 |

Two of the five sampling expeditions of the broader Rub' al Khali project (see companion amplicon data paper): **Trip 1** (March 2023, oasis/saline pan; sites 41, 59, 60) and **Trip 5** (October 2025, campground soils; sites 50, 52).

### Environmental samples (36 total)

| Material | Samples | Site |
|---|---|---|
| Pond water | 59-MR-WR1, 59-MR-WR2, 60-MR-WR, 60-A | 59, 60 |
| Sediment | 59-MR-MD1, 59-MR-MD2, 60-MR-MD2–5, 60-M | 59, 60 |
| Soil | 59-MR-SR1, 59-MR-SR2, S1-59-SR-22, S4-59-SR-28 | 59 |
| Biofilm | 60-MR-BF1, 60-R, 60-RG, 60-Gs, 60-Gm | 60 |
| Algae | Algae-59-WR1-2, Algae-59-WR2-1 | 59 |
| Composite (water+mud+biofilm) | 60-G | 60 |
| Saline sediment | 41-SSe | 41 |
| Saline soil | 41-SSo | 41 |
| Deep soil | EQ-C1-D, EQ-C2-D, EQ-C3-D, EQ-C4-D | 50, 52 |
| Rhizosphere soil | EQ-C1-R, EQ-C2-R, EQ-C4-R | 50, 52 |
| Surface soil | EQ-C1-S, EQ-C2-S, EQ-C3-S, EQ-C4-S | 50, 52 |

**Site 60 biofilm phases**: 60-R (red), 60-RG (red/green interface), 60-Gs (green static), 60-Gm (green mixed) — all phases of a single physical biofilm sample. 60-A (pond water), 60-M (sediment) and 60-G (composite pool of water+mud+biofilm) are independent physical samples, NOT phases.

**Duplicate BioSamples** discovered after ENA registration (same physical sample registered twice by two people): 60-MR-WR ≡ 60-A (pond water); 60-MR-MD2 ≡ 60-M (sediment). Equivalence cross-refs added to all four ENA descriptions (round-2 MODIFY, see §10).

---

## 3. Isolates

**131 isolates** (pure cultures) sequenced primarily with Oxford Nanopore (ONT) long reads.

### Source breakdown

| Material | Count |
|---|---|
| Sediment | 50 |
| Soil | 33 |
| Pond water | 26 |
| Biofilm | 20 |
| Algae | 2 |

### Quality (131 genomes in catalogue)

| Tier | Count |
|---|---|
| HQ (≥90% completeness, ≤5% contamination, full rRNA, ≥18 tRNAs) | 118 |
| MQ (≥50% completeness, ≤10% contamination) | 13 |

### Culture conditions

Media used for isolate cultivation: Tryptic Soy Broth (TSB; MICRO:0000113), Reasoner's 2A (R2A; MICRO:0000541), Marine Broth 2216 (MB2216 / ZoBell marine medium; MICRO:0000066), NB-Pyruvate (NBP / nutrient broth; MICRO:0000082), Luria-Bertani (LB; MICRO:0000562), and custom Simulated Medium (SIM and SIM-A; generic MICRO:0000067). A small number of isolates were cultured on mixed media (R2A + SIM, TSB + SIM). See `data/metadata/metadata_isolates.tsv` for per-sample assignments.

Organism names assigned via GTDB→NCBI majority vote (`pipeline/utils/gtdb_to_ncbi_organism.py`). For ENA submission, "X sp." entries use submittable taxids (e.g., `Bacillus sp. (in: firmicutes)` taxid 1409, NOT genus 1386).

### ENA BioSamples

- **131 BioSamples registered** (one per isolate): ERS29724490 – ERS29724620
- Metadata: `data/metadata/metadata_isolates.tsv` (with `ena_accession` column filled)
- `derived_from`: filled with parent env sample ERS accessions
- Mixed cultures (high contamination or multi-bin): organism = `bacterium` (NCBI taxid 1869227)

---

## 4. Enrichment Cultures

**123 unique enrichment BioSamples** → **520 passing MAGs** in catalogue. All enrichments sequenced with ONT (subset of D samples also have PacBio).

### Source samples

| Env sample | Material | Habitat | BioSamples |
|---|---|---|---|
| 60-A | Aqueous phase | Desert oasis | 10 |
| 60-M | Mud | Desert oasis | 17 |
| 60-R | Red biofilm | Desert oasis | 18 |
| 60-RG | Red/green biofilm interface | Desert oasis | 11 |
| 60-Gs | Green static biofilm | Desert oasis | 18 |
| 60-Gm | Green mixed biofilm | Desert oasis | 18 |
| 60-G | Composite (water+mud+biofilm phases) | Desert oasis | 4 |
| 41-SSe | Saline sediment | Saline pan | 14 |
| 41-SSo | Saline soil | Saline pan | 13 |

The G enrichments (Hp-G, MO-G, NaB-G, P-G) derive from a composite sample combining water, mud, and biofilm phases collected concurrently from Site 60.

### Enrichment substrates/conditions

| Code | Condition | Base medium | n BioSamples |
|---|---|---|---|
| Ht | Halotolerant (NaCl gradient 40–200 g/L) | M9 + LB supplement | 38 |
| Hp | Halophilic (fixed NaCl 100/150/200 g/L) | M9 + LB supplement (or LB alone for G samples) | 17 |
| Glu | Glucose | M9 | 9 |
| MO | Mineral oil | M9 (or LB for MO-G) | 9 |
| CO | Crude oil | M9 | 8 |
| NaB | Sodium benzoate | M9 (or LB for NaB-G) | 8 |
| MO/P | Mineral oil + phenol | M9 | 8 |
| NaB/P | Sodium benzoate + phenol | M9 | 8 |
| Suc | Sucrose | M9 | 7 |
| Pyr | Pyruvate | M9 | 7 |
| Ac | Acetate | M9 | 7 |
| Star | Starch | M9 | 7 |
| P | Phenol | LB (G sample only) | 1 |

All enrichments use M9 minimal medium with various selective substrates (119 BioSamples; MICRO:0002437, supplemented M9 medium), except the four G-series enrichments (Hp-G, MO-G, NaB-G, P-G) which use Luria-Bertani broth with selective substrates (MICRO:0000562). M9-based media frequently include 5–10% (v/v) Luria-Bertani broth as a nitrogen/nutrient supplement; halotolerant (Ht) and halophilic (Hp) enrichments additionally contain sodium chloride at fixed or gradient concentrations (40–200 g/L).

### D samples (re-sequencing duplicates)

D-series cultures are re-sequencing runs of existing enrichment cultures. Each D sample shares a BioSample with its primary counterpart (same physical culture, sequenced twice with ONT — technical replicates):

| D sample | Primary BioSample | Enrichment | Also has PacBio? |
|---|---|---|---|
| D1 | Ht-30 | 41-Ht-SSe-200/40 | No |
| D3 | Ht-29 | 41-Ht-SSo-200/40 | Yes |
| D8 | MO-1 | 60-MO-A | Yes |
| D9 | MO-2 | 60-MO-M | Yes |
| D10 | C-7 | 60-Glu-A | No |
| D11 | C-14 | 60-Pyr-M | Yes |
| D13 | C-9 | 60-Glu-R | Yes |
| D14 | C-23 | 60-Ac-Gs | No |
| D15 | C-10 | 60-Glu-RG | No |
| D16 | C-28 | 60-Star-RG | Yes |
| D21 | Ht-31 | 60-Ht-M-200/60 | Yes |
| D23 | CO-5 | 60-CO-Gs | Yes |
| D25 | C-2 | 60-Suc-M | No |
| D26 | Hp-16 | 60-Hp-200-Gm | No |
| D30 | NaB-1 | 60-NaB-A | No |

> Note: D3's counterpart (Ht-29) had no assembly (2 contigs, ~49 kb total). D3 is registered as BioSample `Ht-29`.

For read submission: D samples = additional ONT runs under the same BioSample (multiple runs per sample). Subset with PacBio (D3, D8, D9, D11, D13, D16, D21, D23) require additional PacBio-platform manifests.

### MAG quality (520 enrichment bins)

| Tier | Count |
|---|---|
| HQ | 336 |
| NC | 4 |
| MQ | 180 |

### ENA BioSamples

- **123 BioSamples registered**: ERS29724651 – ERS29724784
- Metadata: `data/metadata/metadata_enrichments.tsv` (with `ena_accession` column filled)
- Organism: metagenome term by source material (freshwater/mud/biofilm/sediment/soil metagenome; `metagenome` for G composite)
- Generated by: `pipeline/utils/generate_enrichment_metadata.py`

---

## 5. Thermophilic Isolates

**72 isolates** from desert soil samples incubated at 50°C on Nutrient Agar (MICRO:0000553). Sequenced with ONT.

Collected from two campground sites in the Rub' al Khali:
- **Site 50** (2025-10-14): C1, C2, C3 collection points
- **Site 52** (2025-10-15): C4 collection point

### Source samples

| Env sample | Sample type | Site | Isolates |
|---|---|---|---|
| EQ-C1-D | Deep soil | 50 | 5 |
| EQ-C1-R | Rhizosphere soil | 50 | 8 |
| EQ-C1-S | Surface soil | 50 | 10 |
| EQ-C2-D | Deep soil | 50 | 3 |
| EQ-C2-R | Rhizosphere soil | 50 | 13 |
| EQ-C2-S | Surface soil | 50 | 6 |
| EQ-C3-D | Deep soil | 50 | 6 |
| EQ-C3-S | Surface soil | 50 | 8 |
| EQ-C4-D | Deep soil | 52 | 2 |
| EQ-C4-R | Rhizosphere soil | 52 | 9 |
| EQ-C4-S | Surface soil | 52 | 2 |

Note: C3 has no rhizosphere sample (11 env samples total, not 12).

- Metadata: `data/metadata/metadata_thermophilic.tsv`
- In catalogue as `soil` batch: 71 passing genomes (HQ: 67, MQ: 4)
- ENA BioSamples: ERS29724805 – ERS29724876

---

## 6. Catalogue — Quality Summary

| Batch | Total processed | HQ | NC | MQ | LQ (excluded) |
|---|---|---|---|---|---|
| Enrichment | 1,036 | 336 | 4 | 180 | 516 |
| Isolate | 183 | 118 | 0 | 13 | 52 |
| Soil/Thermophilic | 82 | 67 | 0 | 5 | 10 |
| **Total** | **1,301** | **521** | **4** | **198** | **578** |

### Quality thresholds (MIMAG + BUSCO)

| Tier | CheckM2 completeness | CheckM2 contamination | BUSCO completeness | rRNA | tRNAs |
|---|---|---|---|---|---|
| HQ | ≥90% | ≤5% | ≥90% | 16S+23S+5S | ≥18 |
| NC | ≥90% | ≤5% | ≥90% | incomplete | — |
| MQ | ≥50% | ≤10% | ≥50% | — | — |

---

## 7. Taxonomy

All taxonomy assigned by GTDB-Tk r226 (reference: `/ibex/reference/KSL/gtdb-tk/release226/`).
NCBI organism names converted via majority-vote mapping (`pipeline/utils/gtdb_to_ncbi_organism.py`).

For ENA submission, generic "X sp." names use submittable species-level placeholder taxids (verified via ENA taxonomy API with `submittable=true` filter), NOT genus-level taxids — genus taxids may resolve to non-bacterial homonyms (e.g., NCBI taxid 55087 = the insect Bacillus, not the bacterial genus).

### Phylum distribution (722 catalogue genomes)

| Phylum (GTDB) | Genomes |
|---|---|
| Bacillota | 359 |
| Pseudomonadota | 292 |
| Actinomycetota | 49 |
| Bacteroidota | 15 |
| Verrucomicrobiota | 5 |
| Spirochaetota | 2 |

---

## 8. Dereplication (dRep at 95% ANI)

- **171 representative genomes** (species-level clusters at 95% ANI)
  - Enrichment: 108
  - Isolate: 8
  - Soil/Thermophilic: 55
- Tool: dRep with skani
- Output: `results/drep/dereplicated_genomes/`

---

## 9. Pipeline Steps

| Step | Tool | Status |
|---|---|---|
| Genome QC | CheckM2, GTDB-Tk, BUSCO, barrnap, tRNAscan-SE | Complete |
| Dereplication | dRep 95% ANI | Complete |
| Phylogenetic tree | GTDB-Tk MSA → IQ-TREE (LG+G+F, 1000 UFBoot) | Complete |
| Pangenome graphs | PGGB 0.7.4 (one per dRep species cluster, ≥3 members) | Complete |
| Read classification benchmark | Kraken2 (554 soil metagenomes) | Complete |
| Functional annotation | Bakta + eggNOG + DRAM (external) | Separate folder |

### Key output files

| File | Description |
|---|---|
| `catalogue.tsv` | 722 passing genomes with full metrics |
| `data/all_qc_results.tsv` | All 1,301 processed genomes |
| `results/drep/dereplicated_genomes/` | 171 representative genome symlinks |
| `results/phylogeny/iqtree/eqmgc_reps.treefile` | Phylogenetic tree |
| `results/pangenome/graphs/<SC_NNN>/` | PGGB pangenome graphs (GFA), one per dRep species cluster |
| `results/pangenome/deposit/` | Zenodo-ready GFA/VCF + `graph_stats.tsv` |

---

## 10. ENA/NCBI Submission Status

All samples submitted to **ENA** (mirrors to NCBI). Study: **PRJEB111735** (child of umbrella PRJEB104209 "Rub' al Khali umbrella"). Webin account: Webin-65194 (shared KAUST account).

| Dataset | BioSamples | Metadata file | ENA accession range | Status |
|---|---|---|---|---|
| Environmental source samples | 36 | `data/metadata/env_samples.tsv` | ERS29723896–29723931 | ✓ Submitted |
| Isolates | 131 | `data/metadata/metadata_isolates.tsv` | ERS29724490–29724620 | ✓ Submitted |
| Enrichment cultures | 123 | `data/metadata/metadata_enrichments.tsv` | ERS29724651–29724784 | ✓ Submitted |
| Thermophilic isolates | 72 | `data/metadata/metadata_thermophilic.tsv` | ERS29724805–29724876 | ✓ Submitted |

**Total: 362 BioSamples registered.** All `ena_accession` columns in metadata TSVs are filled.

**MODIFY XML submissions completed via ENA web portal:**
1. **Round 1 (2026-04-22)** — pond-water terminology harmonization: 50 BioSample records updated. Fixed "aqueous phase"/"surface water" wording → pond water; cleaned up 60-A/M/R/RG/Gs/Gm/G descriptions; harmonized env_medium for 3 water + 2 algae env samples to `pond water [ENVO:00002228]`; updated isolation_source on 28 water/algae-derived isolates. Also fixed local `metadata_enrichments.tsv` bug (env_medium was `lake water [ENVO:04000007]` for 10 enrichments).
2. **Round 2 (2026-04-23)** — mud→sediment harmonization + duplicate-pair equivalence cross-refs: 21 BioSample records updated. Reclassified 60-M from `mud metagenome` (taxid 2047713) to `sediment metagenome` (taxid 749907); cascaded to 17 derived enrichments; added "Independent registration of the same physical sample as ERSXXXXXXXX (alias YYYY)" cross-refs to all 4 duplicate-pair descriptions (60-A↔60-MR-WR; 60-M↔60-MR-MD2).

All local TSVs and ENA-submitted TSVs are internally consistent (audit passes: 0 stale wording).

**Remaining ENA steps:**
1. Submit raw reads (FASTQ) via Webin-CLI — SLURM job submitted 2026-04-29; C-10_ont already confirmed (ERX16536627 / ERR17153103); 348 remaining processing. Plan: `READS_SUBMISSION_PLAN.md`.
2. Submit genome assemblies (WGS) via Webin-CLI — plan documented in `ASSEMBLIES_SUBMISSION_PLAN.md`. Two passes:
   - **349 primary assemblies** (`assemblies.tsv`): 146 enrichment (primary metagenome) + 131 isolate + 72 thermophilic (clone or isolate). D-series mapped to culture ERS accessions.
   - **548 bins** (`mags.tsv`): 520 enrichment + 22 isolate + 6 thermophilic (binned metagenome). Only multi-bin cultures; single-bin isolate/thermophilic genomes are represented by their primary assembly.
   - Blocker: COVERAGE not yet calculated; RUN_REF needs ERR accessions from step 1.
3. Make submissions public after paper acceptance (currently PRIVATE, hold-until 2028)

**Assembly counts by batch:**

| Batch | Primary assemblies | Bins (catalogue HQ+NC+MQ) | Notes |
|---|---|---|---|
| Enrichment ONT | 138 | 520 | Includes 15 D-series cultures (2 ONT assemblies each) |
| Enrichment PacBio | 8 | (included above in 520) | D3/D8/D9/D11/D13/D16/D21/D23 |
| Isolate | 131 | 22 | 22 = multi-bin cultures only; 109 genomes = primary assembly |
| Thermophilic | 72 | 6 | 6 = multi-bin cultures only; 65 genomes = primary assembly |
| **Total** | **349** | **548** | |

**Ht-29 note:** assembly file exists (`Ht-29_assembly.fa`, assembled from ~49 kb low-yield run) and IS in assemblies.tsv. However no bins passed quality in all_qc_results.tsv — the assembly is too fragmented for binning. Bins exist only under `D3_ont.N` and `D3_pb.N`.

*Note: earlier draft said "Ht-29 excluded from read submission" — user decision reversed; Ht-29_ont uploaded as low-yield data worth making available.*

---

## 11. Pending Tasks

### Paper draft (`paper/` folder) — in progress
- Methods sections 2.1–2.7 drafted (Sample collection, Cultivation, DNA extraction and sequencing, Genome assembly and quality assessment, Phylogenomic analysis, Pangenome analysis, Read classification benchmark stub).
- §2.5 "Organism name assignment" removed (submission-pipeline detail, not science).
- §2.6 and §2.7 merged into one "Phylogenomic analysis" subsection.
- **Decision**: all `\citep{...}` calls stripped from methods — user handles citations at the end. `references.bib` stays empty for now.
- §2.3–§2.4 complete: Dorado (SUP mode), hifiasm v0.25.0, Flye v2.9.5, CheckM2 v1.0.2, GTDB-Tk v2.6.1, BUSCO v5.8.3 all filled in.
- **Empty sections**: Abstract, Introduction (blocked on companion-paper framing decision), Data Records (§03), Technical Validation (§04), Data Availability (§05), Acknowledgements (§06).
- Three supplementary tables outlined in `paper/supplementary/supp_tables.tex` (S1–S4); need populating from TSVs at build time.

### Per-run sequencing details — awaiting lab-manager input
- 348 sequencing runs total (131 isolates + 145 enrichments including 15 D-series ONT re-sequencing and 8 D-series PacBio + 72 thermophilic). Run inventory can be derived from `data/all_qc_results.tsv` by stripping the `.N` bin suffix from `genome_id`.
- For each run, need from lab manager: actual DNA extraction kit used (when different from the primary track default), any anomalous extraction notes (lysozyme / fallback / retries), Guppy basecaller version, sequencing date, and FASTQ path on Ibex.
- Primary extraction kits per track: isolates and thermophilic → Nanobind HT CBB (Pacific Biosciences); enrichments → Monarch HMW DNA Extraction Kit for Tissue (NEB). Thermophilic additionally include 30 min lysozyme pre-treatment at 37 °C. Fallbacks (for both tracks): Wizard HMW DNA Extraction Kit (Promega) or DNeasy PowerSoil Pro Kit (QIAGEN).
- Note on Ht-29: primary ONT run had very low yield (~49 kb total). Assembly file exists but is too fragmented for binning (no bins in all_qc_results.tsv). Ht-29_ont IS included in reads submission (user decision: low-yield data still worth making available). BioSample ERS29724679 has 3 runs: Ht-29_ont (low-yield), D3_ont, D3_pb. Bins only from D3_ont.N and D3_pb.N.

### ENA submissions
- [ ] Raw reads — SLURM job 2026-04-29 running; confirm all 349 ERR accessions in submission_status_submit.log; record in reads_runs.tsv
- [ ] Primary assemblies — fill COVERAGE column in assemblies.tsv; replace RUN_REF placeholders with ERR accessions; run Webin-CLI for all 349 rows
- [ ] Bins — fill COVERAGE; fill parent_ena_assembly_accession after primary assemblies get ERZ; run Webin-CLI for all 548 rows in mags.tsv
- Note: using `binned metagenome` type (NOT MIMAGS) to avoid registering 548 new BioSamples

### Analyses to finish
- [x] Kraken2 benchmark (554 metagenomes): all steps complete — GTDB + EQ classification, merge (04), summary (05), HTML report (06). Results: +0.93 pp species-level gain, Wilcoxon p=9.6e-93. Report at `results/validation/report.html`.
- [ ] Verify IQ-TREE and PGGB pangenome-graph outputs for figures
- [ ] Generate iTOL annotation files for phylogenetic tree (`pipeline/03_phylogeny/generate_itol_annotations.py`)
- [ ] Draft paper figures (scripts in `analysis/`)

### Paper writing — once info in
- [x] Fill Guppy / hifiasm / CheckM2 version TODOs in §2.3–§2.4
- [x] Fill read QC / polishing TODO in §2.4
- [ ] Draft Data Records (§03), Technical Validation (§04), Data Availability (§05)
- [ ] Draft Introduction (§01) — decide companion-paper framing stance (memory: do NOT lean on "companion to amplicon paper" narrative)
- [ ] Draft Abstract (§00) last
- [ ] Populate `references.bib` and add `\citep{}` calls

---

## 12. Key File Paths (Ibex)

```
Project root:   /ibex/scratch/projects/c2014/alelopezv/eqmgc/
Raw data:       /ibex/scratch/projects/c2014/EmptyQuarter_Data/
Archive:        /ibex/scratch/projects/c2014/alelopezv/eq_atlas/
GTDB reference: /ibex/reference/KSL/gtdb-tk/release226/
```

---

## 13. Citations

| Tool | Reference |
|---|---|
| CheckM2 | Chklovski et al. 2023, *Nature Methods* 20:1203 |
| GTDB-Tk v2 R226 | Chaumeil et al. 2022, *Bioinformatics* 38:5315 |
| BUSCO | Manni et al. 2021, *Molecular Biology and Evolution* |
| barrnap | Seemann, github.com/tseemann/barrnap |
| tRNAscan-SE 2.0 | Chan et al. 2021, *Nucleic Acids Res* 49:9077 |
| dRep | Olm et al. 2017, *ISME J* 11:2864 |
| PGGB | Garrison et al. 2024, *Nature Methods* 21:2008 |
| IQ-TREE 3 | Wong et al. 2026, *Mol Biol Evol* msag117 |
| Kraken2 | Wood et al. 2019, *Genome Biology* 20:257 |
| Bracken | Lu et al. 2017, *PeerJ Computer Science* 3:e104 |
| MICRO ontology | https://github.com/microbial-ontology/MicrO |
| ENVO ontology | Buttigieg et al. 2016, *Journal of Biomedical Semantics* 7:57 |

---

## 14. Companion amplicon data paper (reference)

Title: *"A formal knowledge base for metagenomics and geochemistry of the Rub' al Khali desert"*.

- Umbrella ENA project: **PRJEB104209**
- Amplicon child study: **PRJEB106069**
- RAK-PR child study: **PRJEB111735**
- Five sampling expeditions 2023–2025 along a 1,043 km transect, 70 sites total (60 primary + 10 special). RAK-PR uses Trips 1 and 5 only.
- Trips: 1 (late winter / March 2023), 2 (summer 2023), 3 (winter 2024), 4 (summer 2024), 5 (autumn / October 2025).
- Built a knowledge graph published at <https://rubalkhali.science> with SPARQL endpoint; uses SIO upper framework with ENVO + ChEBI + NCBI Taxonomy + PATO + UO annotations.
- Relevant for Introduction framing decisions and for KG-interoperable metadata choices (see Decisions log).

---

## 15. Decisions log

Things agreed on during working sessions that are not captured in the paper draft or other files.

- **Companion paper framing** — user undecided. Do NOT lean on "companion to amplicon paper" narrative in RAK-PR draft; cite `\citep{EQDataPaper}` for specific facts (shared transect, trips) only. User finalises framing later.
- **Citations** — all `\citep{}` stripped from methods; `references.bib` empty. User will populate and re-cite at the end.
- **BUSCO-duplicated as an additional tier threshold** — rejected. Adding >5% (HQ) / >10% (MQ) would shift ~10 genomes HQ→MQ, no effect on catalogue total; not worth the extra methods paragraph.
- **§2.5 "Organism name assignment" removed** — submission-pipeline detail, not a scientific method. Organism names remain in BioSample records.
- **§2.6 and §2.7 merged** — dereplication is now framed as the first step of phylogenomic analysis, not a standalone subsection.
- **60-A / 60-M classified as independent samples** (not "phases"). Only 60-R / 60-RG / 60-Gs / 60-Gm are phases of a single physical biofilm.
- **Ht-29 failed primary ONT run** dropped from the read-submission plan — only D3 (ONT + PacBio) re-sequencing data is usable; primary produced ~49 kb, not worth submitting.
- **ChEBI IDs for enrichment substrates** — proposed for KG-interop consistency with companion paper; not applied. Optional follow-up.
- **Knowledge graph** — standalone RAK-PR KG built (2026-04-28). Five rdflib generator scripts + ShEx validation schemas committed to `kg/`. Uses same `rak:` namespace as companion paper (new classes RAK_0000200+, properties RAK_2000100+). Likely to be hosted at rubalkhali.science. Adds ~1 section to paper ("Semantic Data Resource").


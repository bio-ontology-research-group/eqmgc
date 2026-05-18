# ENA Assembly Submission — RAK-PR

Status as of 2026-05-12.

---

## Submission progress (2026-05-12)

| Group | Count | Status |
|---|---|---|
| Primary assemblies — curated submission set | 284 | ✅ Submitted 2026-05-11 (job 46975233). ERZ29431745–ERZ29433705 in `assemblies.tsv ena_assembly_accession`. |
| Primary assemblies — pending novel taxids | 64 | ⏳ Blocked on ENA RT #868419 (~10 days in; 2–3 wk SLA typical) |
| Primary assemblies — excluded by design | 1 | MR59-59 (LQ, manifest removed) |
| **Total `assemblies.tsv`** | **349** | |
| Binned BioSamples (ERC000050) | 543 | ✅ Submitted 2026-05-12 via Webin Portal. ERS30139820–ERS30140362 in `mags.tsv SAMPLE`. |
| Bin assemblies (binned metagenome) | 543 | 🔄 **Submitting now** (job started 2026-05-12; ~5–9 h ETA). All 543 manifests validated OK first (job 46990818). |

### Today's actions (2026-05-12)

1. **Uploaded `binned_biosamples.tsv` to Webin Portal** (ERC000050 binned metagenome checklist). Pre-upload fix: 223 `completeness score = 100.0` → `100` (ENA pattern rejects `100.0`). All 543 BioSamples registered; receipt saved as `Webin-accessions-2026-05-12T08_57_51.030+01_00.txt` + `Webin-receipt-*.xml`.
2. **Updated `mags.tsv SAMPLE` column** — replaced culture-ERS values with new binned-ERS (ENA explicitly disallows reusing the parent culture/env BioSample for binned metagenome assemblies).
3. **Updated `mags.tsv parent_ena_assembly_accession`** — 543/543 filled from the 284 primary ERZ accessions.
4. **Prepared bin FASTAs** — `prep_bin_fastas.py` gzipped 543 FASTAs into `bin_fastas/` (677 MB total). Resumable, uses `.partial` suffix during staging.
5. **Generated 543 bin manifests** — `06_generate_bin_manifests.py` writes to `manifests/mags/`.
6. **Validated all 543 bin manifests** — job 46990818, 543 OK / 0 failed.
7. **Bin submission launched** — `MODE=submit CONTEXT=genome MANIFEST_SUBDIR=manifests/mags` via `03_sbatch_submit.sh`.

### Script convention changes (2026-05-11 / 2026-05-12)

- `03_sbatch_submit.sh` requires `WEBIN_PASS`, `MODE` (validate|submit), and `MANIFEST_SUBDIR` — all no-default, fail-fast — to prevent wrong-mode or wrong-set mistakes.
- Log archive naming: `submission_<mode>_<batch>.log` (e.g., `submission_submit_assemblies.log`, `submission_validate_bins.log`). The live script-written log stays at its hardcoded name `submission_status_${CONTEXT}_${MODE}.log` and is renamed to the archive form after each run.

---

## Submission scope

Two separate submission passes: **primary assemblies** then **bins/MAGs**.

### Primary assemblies (assemblies.tsv — 349 rows)

| Group | Assemblies | Assembly type | Assembler | Platform |
|---|---|---|---|---|
| Enrichment ONT | 133 | primary metagenome | Flye 2.9.5 | OXFORD_NANOPORE |
| Enrichment ONT (single-contig complete) | 5 | clone or isolate | Flye 2.9.5 | OXFORD_NANOPORE |
| Enrichment PacBio | 8 | primary metagenome | Flye 2.9.5 | PACBIO_SMRT |
| Isolate ONT | 109 | clone or isolate | hifiasm 0.25.0 | OXFORD_NANOPORE |
| Isolate ONT (reclassified mixed) | 22 | primary metagenome | hifiasm 0.25.0 | OXFORD_NANOPORE |
| Thermophilic ONT | 65 | clone or isolate | hifiasm 0.25.0 | OXFORD_NANOPORE |
| Thermophilic ONT (reclassified mixed) | 7 | primary metagenome | hifiasm 0.25.0 | OXFORD_NANOPORE |
| **Total** | **349** | — | — | — |

Final counts: **170 primary metagenome**, **179 clone or isolate**

### Bins / MAGs (mags.tsv — 548 rows, catalogue quality only HQ+NC+MQ)

| Group | Bins | Assembly type | Notes |
|---|---|---|---|
| Enrichment ONT | 483 | binned metagenome | `.N`-suffix genome_ids |
| Enrichment D-series ONT | 29 | binned metagenome | `D*_ont.N` naming |
| Enrichment D-series PacBio | 8 | binned metagenome | `D*_pb.N` naming |
| Enrichment total | **515** | binned metagenome | all catalogue genomes from enrichment (5 single-contig clone-or-isolate excluded) |
| Isolate multi-bin | **22** | binned metagenome | cultures with multiple organisms (`.N` suffix only) |
| Thermophilic multi-bin | **6** | binned metagenome | cultures with multiple organisms (`.N` suffix only) |
| **Total** | **543** | — | |

**Why not "MAG" type?** Using `binned metagenome` avoids registering new BioSamples (548 new MIMAGS BioSamples would be needed). Enrichment bins reference the existing culture ERS accessions. This is defensible for a data paper.

> **CRITICAL — BioSample requirement for binned metagenome:** ENA documentation states that each `binned metagenome` assembly must be associated with a **binned sample** registered via the ENA binned metagenome checklist. The required `sample derived from` attribute links to the source environmental sample (ERS). The rationale: a bin is not an assembly of all data from the collected sample, so linking directly to the culture ERS is considered misleading and causes incorrect taxonomy assignment at ENA. Current `mags.tsv` uses culture ERS accessions in the SAMPLE column — this may be rejected at submission. **Resolution needed before manifest generation:** either (a) register 548 binned BioSamples via the ENA checklist, or (b) confirm with ENA helpdesk whether culture ERS is acceptable for culture-derived bins (not environmental bins).

**Single-bin isolates and thermophilic (131+65 = 196 samples):** submitted only in assemblies.tsv as `clone or isolate`; no separate bin entry in mags.tsv because the assembly IS the genome.

---

## Assembly type decision rationale

| Sample type | Single-bin | Multi-bin |
|---|---|---|
| Enrichment (mixed community) | primary metagenome + 1 bin → mags.tsv | primary metagenome + N bins → mags.tsv |
| Isolate (pure culture) | clone or isolate (assemblies.tsv only) | clone or isolate primary + bins → mags.tsv |
| Thermophilic (enriched community) | clone or isolate (assemblies.tsv only) | clone or isolate primary + bins → mags.tsv |

### ASSEMBLY_TYPE corrections applied

**Pass 1 (2026-05-01):** 29 isolate/thermophilic assemblies changed from `clone or isolate` → `primary metagenome`. Criteria (quality_tier from all_qc_results.tsv):

| Category | Count | Reason |
|---|---|---|
| Unbinned LQ (no binning, bad quality) | 8 | Contaminated — not pure cultures |
| Binned → 1 good genome recovered | 14 | Binning applied = mixed content |
| Binned → 2+ good genomes recovered | 7 | Definitively mixed |
| **Total** | **29** | |

Isolate: MR59-10, MR59-26, MR59-30, MR59-40, MR59-52, MR59-59, MR59-61, MR59-64, MR59-65, MR59-67, MR59-68, MR59-70, MR59-75, MR59-91, MR59-94, MR59-102, MR59-103, MR59-104, MR59-109, MR60-1, MR60-11, sample14
Thermophilic: D1_2, D1_3, D3_5, R1_7, R4_6, S1_3, S3_1

**Pass 2 (2026-05-02):** 5 enrichment assemblies changed from `primary metagenome` → `clone or isolate`. Criteria: single complete contig, CheckM2 <0.3% contamination, BUSCO >97% — assembly IS the genome. BioSamples MODIFYed with correct species taxids (see BIOSAMPLE_MODIFY_NEEDED.md). CHROMOSOME_LIST added to manifests.

Enrichment: CO-7, Ht-24, Ht-35, NaB-5, NaB-P-2

**Final ASSEMBLY_TYPE counts:**
- `primary metagenome`: 170 (141 enrichment + 29 reclassified isolate/thermophilic)
- `clone or isolate`: 179 (109 isolate + 65 thermophilic + 5 enrichment single-contig)

---

## D-series mapping (enrichment only)

15 enrichment cultures were sequenced in two ONT rounds. The D-series names are filesystem-level aliases; ENA uses the mapped culture name and its ERS accession for all submissions.

| D-series | Culture | ERS |
|---|---|---|
| D1 | Ht-30 | ERS29724673 |
| D3 | Ht-29 | ERS29724679 |
| D8 | MO-1 | ERS29724741 |
| D9 | MO-2 | ERS29724743 |
| D10 | C-7 | ERS29724700 |
| D11 | C-14 | ERS29724766 |
| D13 | C-9 | ERS29724704 |
| D14 | C-23 | ERS29724691 |
| D15 | C-10 | ERS29724705 |
| D16 | C-28 | ERS29724774 |
| D21 | Ht-31 | ERS29724734 |
| D23 | CO-5 | ERS29724696 |
| D25 | C-2 | ERS29724778 |
| D26 | Hp-16 | ERS29724716 |
| D30 | NaB-1 | ERS29724752 |

Each D-series culture contributes up to 3 assembly rows:
- `D{n}_assembly` — D-series ONT primary metagenome (assemblyname = `D{n}_assembly`)
- `{culture}_assembly` — main batch ONT primary metagenome (assemblyname = `{culture}_assembly`)
- `D{n}_pb_assembly` — PacBio primary metagenome (8 cultures only; assemblyname = `D{n}_pb_assembly`)

**Ht-29 special case:** Ht-29_ont run had very low yield (~49 kb). An assembly file exists (`Ht-29_assembly.fa`) and IS included in assemblies.tsv, but no bins appeared in all_qc_results.tsv — the assembly was too fragmented for binning. Ht-29 therefore has 3 rows in assemblies.tsv (Ht-29_assembly, D3_assembly, D3_pb_assembly) and bins only under D3_ont.N and D3_pb.N in mags.tsv.

---

## File format

### assemblies.tsv columns

| Column | Description |
|---|---|
| `batch` | enrichment / isolate / thermophilic |
| `sample_alias` | Culture name (D-series → mapped culture name) |
| `SAMPLE` | ENA BioSample accession (ERS...) |
| `ASSEMBLYNAME` | Unique assembly name (= FASTA stem, e.g. `C-10_assembly`) |
| `ASSEMBLY_TYPE` | `primary metagenome` (enrichment) or `clone or isolate` (isolate/thermophilic) |
| `PROGRAM` | `Flye 2.9.5` (enrichment ONT + PacBio) or `hifiasm 0.25.0` (isolate + thermophilic ONT) |
| `PLATFORM` | `OXFORD_NANOPORE` or `PACBIO_SMRT` |
| `COVERAGE` | **EMPTY — must be calculated** — see Coverage section below |
| `MOLECULETYPE` | `genomic DNA` |
| `RUN_REF` | Placeholder run_alias; **replace with ERR accession** (now available in reads_runs.tsv) |
| `fasta_path` | Absolute path to FASTA on Ibex |
| `ena_assembly_accession` | Empty until submitted |

### mags.tsv columns

| Column | Description |
|---|---|
| `batch` | enrichment / isolate / thermophilic |
| `genome_id` | Bin identifier from all_qc_results.tsv (e.g. `C-10.1`, `D3_ont.1`, `D3_pb.1`) |
| `sample_alias` | Culture name |
| `SAMPLE` | ENA BioSample accession (same as parent assembly's ERS) |
| `ASSEMBLYNAME` | = genome_id (unique bin name) |
| `ASSEMBLY_TYPE` | `binned metagenome` |
| `parent_assembly_name` | ASSEMBLYNAME of the parent primary assembly |
| `PROGRAM` | Assembler (Flye/hifiasm) |
| `PLATFORM` | `OXFORD_NANOPORE` or `PACBIO_SMRT` |
| `COVERAGE` | Weighted mean depth across bin contigs — **filled (2026-05-02)** |
| `MOLECULETYPE` | `genomic DNA` |
| `RUN_REF` | ERR accession — inherited from parent assembly (filled 2026-05-02) |
| `fasta_path` | Absolute path to bin FASTA |
| `quality_tier` | HQ / NC / MQ |
| `checkm2_completeness` | CheckM2 completeness % |
| `checkm2_contamination` | CheckM2 contamination % |
| `has_16S` / `has_23S` / `has_5S` | rRNA gene presence (0/1) |
| `n_trnas` | Number of tRNA genes |
| `gtdb_taxonomy` | Full GTDB taxonomy string |
| `parent_ena_assembly_accession` | Empty until parent assembly submitted |
| `ena_assembly_accession` | Empty until submitted |

---

## Assembly FASTA paths

| Batch | Tech | Path pattern |
|---|---|---|
| Enrichment (non-D) | ONT | `.../enrichment/{sample}/ont/assembly/{sample}_assembly.fa` |
| Enrichment (D-series) | ONT | `.../enrichment/{D}/ont/assembly/{D}_assembly.fa` |
| Enrichment (D-series) | PacBio | `.../enrichment/{D}/pb/assembly/{D}_pb_assembly.fa` |
| Isolate | ONT | `.../isolates/{site}/{sample}/assembly/{sample}_assembly.fa` |
| Thermophilic | ONT | `.../thermophilic/{sample}/assembly/{sample}_assembly.fa` |

## Bin FASTA paths

| Batch | genome_id pattern | Path pattern |
|---|---|---|
| Enrichment non-D | `C-10.1` | `.../enrichment/{sample}/ont/assembly/mags/{genome_id}/{genome_id}.fa` |
| Enrichment D ONT | `D3_ont.1` | `.../enrichment/{D}/ont/assembly/mags/{genome_id}/{genome_id}.fa` |
| Enrichment D PacBio | `D3_pb.1` | `.../enrichment/{D}/pb/assembly/mags/{genome_id}/{genome_id}.fa` |
| Isolate multi-bin | `MR59-10.1` | `.../isolates/{site}/{sample}/assembly/mags/{genome_id}/{genome_id}.fa` |
| Thermophilic multi-bin | `D1_2.1` | `.../thermophilic/{sample}/assembly/mags/{genome_id}/{genome_id}.fa` |

Isolate site mapping: `MR59-*` and `sample11/12/14/31` → `site59`; `MR60-*` → `site60`.

---

## Webin-CLI manifest fields (from ENA documentation)

All assembly types share these fields. Fields marked **M** are mandatory; **O** = optional.

| Field | M/O | Notes |
|---|---|---|
| `STUDY` | M | ENA study accession (PRJEB111735) |
| `SAMPLE` | M | BioSample ERS accession |
| `ASSEMBLYNAME` | M | Unique within study; max 50 chars; pattern `[A-Za-z0-9][A-Za-z0-9 _#-.]*` |
| `ASSEMBLY_TYPE` | M | `primary metagenome`, `binned metagenome`, `clone or isolate` |
| `COVERAGE` | M | Estimated depth (see Coverage section below) |
| `PROGRAM` | M | Assembler name and version |
| `PLATFORM` | M | `OXFORD_NANOPORE` or `PACBIO_SMRT` |
| `MINGAPLENGTH` | O | Minimum gap length; default 1 |
| `MOLECULETYPE` | O | Default `genomic DNA` |
| `DESCRIPTION` | O | Free-text description |
| `RUN_REF` | O | ERR accession(s) — links assembly to read run(s) |
| `FASTA` | M | Path to FASTA file (or FLATFILE for annotated) |

Additional field for `binned metagenome` only:

| Field | M/O | Notes |
|---|---|---|
| `ASSEMBLY_TYPE` (parent) | M (implicit) | Parent primary metagenome ERZ — submitted separately before bins |

---

## Coverage calculation

ENA definition (identical across all assembly types): **"The estimated depth of sequencing coverage."**
No format constraint; integer or decimal accepted. No specific calculation method prescribed — "estimated" is the explicit wording in the docs.

### Flye assemblies (146 enrichment)

Source: `{assembly_dir}/assembly_info.txt` — column `cov.` gives per-contig coverage.
Compute weighted mean by contig length:
```
COVERAGE = sum(cov_i * len_i) / sum(len_i)
```
No remapping required; values are embedded in the Flye output.

### hifiasm assemblies (131 isolate + 72 thermophilic = 203 assemblies)

Source: hifiasm does not write a coverage file like Flye. Options:
- Check `.noseq.gfa` files — some hifiasm versions write read depth in `rd:i:` tag per segment.
- If GFA lacks coverage, use the FASTA itself: `total bases in reads / assembly length` is acceptable as "estimated".
- Reads are available (ERR accessions now in reads_runs.tsv); remapping with minimap2 + samtools is a fallback but slow for 203 assemblies.

**Action needed:** inspect one hifiasm GFA to see if `rd:i:` tags are present before deciding.

### Bins (548 binned metagenomes) — ✅ COMPLETE (2026-05-02)

Script: `fill_mags_coverage.py`. Three depth sources resolved in order per bin:

| Source | Bins | File | Format |
|---|---|---|---|
| 1 — `depth.txt` via symlink | 294 | `{orig_assembly_dir}/depth.txt` (2 levels above realpath of bin FASTA) | `contigName contigLen totalAvgDepth` |
| 2 — `coverage/` assembly file | 177 | `coverage/{parent_assembly_name}.coverage.txt` (samtools coverage recomputed) | `#rname startpos endpos … meandepth` |
| 3 — duplicates `depth.txt` | 77 | `assemblies_krish_2025/duplicates/mapping/{sample}_depth.txt` | `contigName contigLen totalAvgDepth` |

Coverage formula (all sources): read contig names from bin FASTA, filter depth file to those contigs, compute:
```
COVERAGE = sum(depth_i * length_i) / sum(length_i)
```
For source 2 use `meandepth` and `endpos − startpos + 1` as length; for sources 1 and 3 use `totalAvgDepth` and `contigLen`.

---

## Sequence validation rules (from ENA documentation)

- Minimum sequence length: **≥20 bp** (shorter sequences rejected)
- No terminal Ns allowed
- Sequence names must be unique within the assembly
- **Contig-level assembly**: minimum 2 sequences, maximum 1,000,000 sequences
- Assembly name pattern: `^[A-Za-z0-9][A-Za-z0-9 _#-.]*$` — max 50 characters, must not contain organism name

---

## Accession types and publication citations

| Type | Accession | Cite in paper? |
|---|---|---|
| ERZ | Internal ENA processing accession | **No** — do not cite in publications |
| PRJEB111735 | Study accession | Yes — for reads and assemblies |
| SAMEAxxxxxx | BioSample (= ERS equivalent public accession) | Yes |
| GCA\_xxxxxxx | Genome assembly accession | Yes — **only for clone or isolate and MAG** assemblies; primary/binned metagenomes do NOT get GCA\_ |

For primary metagenome and binned metagenome assemblies, the citable accession is the study accession (PRJEB111735) + the sample accession. GCA\_ identifiers are generated only after further processing by ENA and apply to isolate genomes.

---

## Scripts

| Script | Purpose |
|---|---|
| `02_generate_assembly_tsvs.py` | Generate assemblies.tsv (349 rows) and mags.tsv (548 rows) |
| `fill_mags_coverage.py` | Fill COVERAGE for all 548 bins (3 depth sources) |
| `generate_taxon_registration.py` | Generate taxon_registration.tsv (64 new taxa) and biosample_taxon_updates.tsv |

Generated files:
- `assemblies.tsv` — primary assembly metadata (COVERAGE + RUN_REF filled)
- `mags.tsv` — bin/MAG metadata (COVERAGE + RUN_REF filled)
- `taxon_registration.tsv` — 64 new informal taxon names for Webin Portal upload
- `biosample_taxon_updates.tsv` — ERS accessions + proposed names for BioSample MODIFY after taxids received

---

## Pending before submission

1. **Register 64 new taxons** — Upload `taxon_registration.tsv` to Webin Portal → Register taxonomy → Register using spreadsheet. ENA will email taxids (3–5 business days). See `biosample_taxon_updates.tsv` for affected ERS accessions.

2. **BioSample MODIFY (64 samples)** — Once taxids received, MODIFY BioSamples using `biosample_taxon_updates.tsv`. Same XML MODIFY approach as the 5-sample enrichment fix. Two entries also correct wrong genus registrations (MR59-45: Bacillus→Mesobacillus; MR60-18: Halomonadaceae→Planococcaceae).

3. **Resolve binned metagenome BioSample requirement** — ENA requires per-bin BioSamples registered via the binned metagenome checklist with `sample derived from` attribute. Current mags.tsv SAMPLE column uses culture ERS accessions. Confirm with ENA helpdesk or register 548 binned BioSamples. **Do not submit bins until resolved.**

4. ~~**Calculate COVERAGE for mags.tsv**~~ ✅ Done (2026-05-02) — `fill_mags_coverage.py`, all 548 bins filled.

5. ~~**Fill RUN_REF for mags.tsv**~~ ✅ Done (2026-05-02) — each bin inherits the ERR of its parent assembly (joined via `parent_assembly_name`). D-series ONT/PacBio bins correctly split to separate runs.

6. **Build Webin-CLI manifests** — Generate one manifest per row for both TSVs. Validate with Webin-CLI before submitting.

7. **Parent assembly first** — Submit all 349 primary assemblies (assemblies.tsv), collect ERZ accessions, then submit 548 bins (mags.tsv) with `parent_ena_assembly_accession` populated.

---

## After submission

- Record ERZ accessions in both TSVs
- Update paper §3 Data Records and §5 Data Availability
- Note: cite PRJEB111735 + SAMEAxxxxxx for metagenome assemblies; GCA\_ only for isolate assemblies once processed

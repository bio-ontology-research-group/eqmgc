# ENA Reads Submission Plan — EQMGC

Status as of 2026-04-22. Plan for submitting sequencing reads (FASTQ) to ENA after sample registration phase is complete.

---

## Current state

### Completed
- ENA study registered: **PRJEB111735** (child of umbrella PRJEB104209)
- All samples registered (362 total):
  - 36 env samples (ERS29723896–ERS29723931)
  - 131 isolates (ERS29724490–ERS29724620)
  - 123 enrichments (ERS29724651–ERS29724784)
  - 72 thermophilic (ERS29724805–ERS29724876)
- All reference TSVs contain `ena_accession` column with ERS IDs
- Webin account: **Webin-65194** (shared KAUST account)

### Pending
- Submit sequencing reads (FASTQ) for 326 culture samples
- Link each run to its sample + study
- After reads: submit genome assemblies (FASTA)

---

## Scope

Only culture samples need read submission (env samples were not sequenced):

| Group | Count | Platforms |
|---|---|---|
| Isolates | 131 | Mostly ONT |
| Enrichments | 123 | Mostly ONT (some D samples also have PacBio) |
| Thermophilic | 72 | Mostly ONT |

**Primary platform: Oxford Nanopore (ONT)** for most samples.

Exceptions — D samples (15) have both ONT AND PacBio runs. Each D sample BioSample will need separate manifests per platform (one for ONT run, one for PacBio run).

Cross-reference `paper_notes.md` to identify which exact samples have multi-platform data.

---

## Submission approach: Webin-CLI

Webin-CLI is the command-line tool for bulk read submissions. Handles:
- File validation
- Compression check
- MD5 calculation
- Upload to ENA (via FTP or Aspera)
- Experiment + run metadata creation

### Installation
```bash
wget https://github.com/enasequence/webin-cli/releases/latest/download/webin-cli.jar
java -jar webin-cli.jar -help
```

### Authentication
Use `-userName=Webin-65194 -password=XXX` (shared account).

---

## Workflow per sample

### 1. Manifest file

One manifest `.txt` per sample per platform.

**ONT manifest (majority of samples):**
```
STUDY            PRJEB111735
SAMPLE           ERS29724490
NAME             MR59-1_ont
PLATFORM         OXFORD_NANOPORE
INSTRUMENT       PromethION   # or MinION / GridION - TBC with user
LIBRARY_NAME     MR59-1_ont_lib
LIBRARY_STRATEGY WGS
LIBRARY_SOURCE   GENOMIC
LIBRARY_SELECTION RANDOM
LIBRARY_LAYOUT   SINGLE
FASTQ            /path/to/MR59-1_ont.fastq.gz
# Additional FASTQ lines OK if run produced many files
```

**PacBio manifest (D samples with PacBio):**
```
STUDY            PRJEB111735
SAMPLE           ERS29724XXX   # D sample accession
NAME             D1_pb
PLATFORM         PACBIO_SMRT
INSTRUMENT       Sequel II    # TBC
LIBRARY_NAME     D1_pb_lib
LIBRARY_STRATEGY WGS
LIBRARY_SOURCE   GENOMIC
LIBRARY_SELECTION RANDOM
LIBRARY_LAYOUT   SINGLE
FASTQ            /path/to/D1_pb.fastq.gz
```

Notes:
- ONT and PacBio = single-end layout, no INSERT_SIZE
- Multiple FASTQs per run: list all under same manifest (no merging)
- For D samples with both platforms: one manifest per platform = 2 submissions per sample

### 2. Submit
```bash
java -jar webin-cli.jar \
    -context=reads \
    -manifest=MR59-1.manifest \
    -userName=Webin-65194 \
    -password=PASSWORD \
    -submit
```

### 3. Batch script
For 326 samples, generate manifests programmatically and loop.

---

## Decisions already made

| Decision | Value |
|---|---|
| Study | PRJEB111735 |
| Submission tool | Webin-CLI (NOT web form) |
| File handling | Keep as raw — don't merge multiple FASTQs into one |
| Multiple runs per sample (D samples) | Separate manifests per run (e.g., one for ONT, one for PacBio) |
| Experiment granularity | One experiment per run (simplest) |

---

## What's needed from user before submission

1. **FASTQ file paths on Ibex** per sample (when Ibex returns)
2. **ONT instrument model** — MinION? GridION? PromethION?
3. **PacBio instrument model for D samples** — Sequel? Sequel II? Revio?
4. **Library kits used** (for ONT: SQK-XXX; for PacBio: SMRTbell prep version)
5. **List of D samples with multi-platform sequencing** (which have ONT only vs ONT+PacBio)
6. **Webin password** (for scripted Webin-CLI runs)

Note: library_strategy = WGS for all. No insert size needed since all single-end.

---

## Recommended order of work (when Ibex is back)

1. Generate `reads_mapping_template.tsv` from reference TSVs — pre-populated with sample_name + ena_accession
2. Fill in FASTQ paths per sample by listing Ibex directories
3. Decide platform/instrument groupings (most will be same Illumina model)
4. Write manifest generation script (Python, reads the mapping TSV, writes one manifest per sample)
5. Test with 1 sample via Webin-CLI — verify validation passes
6. Run batch for all 326 samples via shell loop
7. Verify accessions via Webin Runs Report
8. Map run accessions back to reference TSVs (add `ena_run_accession` column)

---

## Things that can be done without Ibex access

- Install Webin-CLI locally and test authentication
- Generate mapping template from reference TSVs
- Draft manifest generation script (can test with placeholder paths)
- Decide library/platform details (from sequencing facility records)
- Update memory/documentation

---

## File paths in this folder

| File | Purpose |
|---|---|
| `env_samples_ena.tsv` | Final env sample spreadsheet (submitted) |
| `isolates_ena.tsv` | Final isolate spreadsheet (submitted) |
| `enrichments_ena.tsv` | Final enrichment spreadsheet (submitted) |
| `thermophilic_ena.tsv` | Final thermophilic spreadsheet (submitted) |
| `READS_SUBMISSION_PLAN.md` | This file |
| `reads_mapping_template.tsv` | (TBD) Template for sample → FASTQ mapping |

---

## References

- ENA Webin-CLI docs: https://ena-docs.readthedocs.io/en/latest/submit/general-guide/webin-cli.html
- ENA read submission: https://ena-docs.readthedocs.io/en/latest/submit/reads.html
- Webin portal: https://www.ebi.ac.uk/ena/submit/webin/
- This study: https://www.ebi.ac.uk/ena/browser/view/PRJEB111735

---

## For future Claude conversation

When picking this up:
1. Read this file first for current state
2. Read `data/metadata/README.md` for metadata context
3. Read memory file at `~/.claude/projects/-home-velazqal-Documents-BORG/memory/` for decisions history
4. Ask user for: (a) FASTQ paths, (b) platform/instrument info, (c) confirmation to proceed
5. Start from "Recommended order of work" step 1

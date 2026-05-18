# ENA Reads Submission — RAK-PR

Status as of 2026-04-28.

---

## Submission scope

349 FASTQ files (86.3 GB) covering 326 culture samples:

| Group | Samples | Runs | Notes |
|---|---|---|---|
| Isolates | 131 | 131 | All ONT; 4 on GridION (sample11/12/14/31), rest PromethION |
| Enrichments | 123 | 160 | ONT primary; 15 D-series ONT re-runs + 8 D-series PacBio (Revio) |
| Thermophilic | 72 | 72 | All ONT PromethION |
| **Total** | **326** | **349** | — |

Study: **PRJEB111735** | Webin: **Webin-65194**

---

## Scripts

| Script | Purpose |
|---|---|
| `00_upload_ftp.sh` | Upload all 349 FASTQs to ENA via FTP (curl). Submit as SLURM job. |
| `01_generate_manifests.py` | Generate one Webin-CLI manifest per run from `reads_runs.tsv`. |
| `02_submit_webin.sh` | Validate or submit all manifests via Webin-CLI. |

Webin-CLI jar: `../../../webin-cli.jar` (relative to this folder) — placed at eqmgc root

---

## Current state (2026-04-29)

- [x] `reads_runs.tsv` complete — 349 rows with all metadata + FASTQ paths + MD5s (CRLF stripped)
- [x] FASTQ upload — 341/349 done (all ONT files confirmed on ENA FTP; log rebuilt to reflect this)
- [ ] FASTQ upload — 8 PacBio files still to upload (`D3_pb`, `D8_pb`, `D9_pb`, `D11_pb`, `D13_pb`, `D16_pb`, `D21_pb`, `D23_pb`)
- [ ] Generate manifests — run after upload completes
- [ ] Webin-CLI validate — run after manifests generated
- [ ] Webin-CLI submit — run after validation passes

### Bug fixed (2026-04-29)

Two bugs in `00_upload_ftp.sh` caused the 8 PacBio runs to fail silently:

1. **IFS collapsing empty fields** — `IFS=$'\t' read` treats tab as whitespace, collapsing the empty `flow_cell` field on PacBio rows. This shifted all subsequent fields left, so `fastq_path` received the MD5 value. Fixed by switching to `IFS= read -r line` + `cut -f4`/`cut -f11`.

2. **Log overwrite on rerun** — the script used `>` to initialise the log, wiping all previous OK entries on every restart and defeating the skip logic. Fixed: log is only created if it does not already exist.

To complete the upload (8 PacBio files only):
```bash
WEBIN_PASS='yourpassword' sbatch data/metadata/ena_submission/00_upload_ftp.sh
```

---

## Workflow

### 1. Upload FASTQs

```bash
# Submit from eqmgc root
WEBIN_PASS='yourpassword' sbatch data/metadata/ena_submission/00_upload_ftp.sh
```

Monitor: `tail -f logs/ena_upload_<jobid>.out`

Check upload_status.log for failures:
```bash
grep FAILED data/metadata/ena_submission/upload_status.log
```

### 2. Generate manifests

```bash
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc
python3 data/metadata/ena_submission/01_generate_manifests.py
# Output: data/metadata/ena_submission/manifests/<run_alias>.manifest (349 files)
```

### 3. Validate

```bash
cd /ibex/scratch/projects/c2014/alelopezv/eqmgc
bash data/metadata/ena_submission/02_submit_webin.sh 'yourpassword' validate
# Log: data/metadata/ena_submission/submission_status_validate.log
```

Fix any failures before proceeding.

### 4. Submit

```bash
bash data/metadata/ena_submission/02_submit_webin.sh 'yourpassword' submit
# Log: data/metadata/ena_submission/submission_status_submit.log
```

---

## reads_runs.tsv columns

| Column | Description |
|---|---|
| `track` | Sample group (isolates / enrichments / thermophilic) |
| `sample_alias` | Culture sample name |
| `ena_accession` | ENA BioSample accession (ERS...) |
| `run_alias` | Unique run ID used as manifest NAME |
| `platform` | OXFORD_NANOPORE or PACBIO_SMRT |
| `instrument` | PromethION / GridION / Revio |
| `flow_cell` | Flow cell type |
| `library_kit` | Library preparation kit |
| `library_source` | GENOMIC or METATRANSCRIPTOMIC |
| `basecall_model` | Guppy/Dorado model used |
| `fastq_path` | Absolute path on Ibex |
| `md5` | MD5 checksum of FASTQ |

---

## After submission

- Record SRA run accessions (ERR...) in `reads_runs.tsv` (`ena_run_accession` column)
- Update paper_notes.md §10 ENA status
- Next: submit genome assemblies (WGS) and MAGs separately

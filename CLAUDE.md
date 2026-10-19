# CLAUDE.md — repository architecture and contributor guide

Architecture overview and operating conventions for the RAK-PR processing
pipeline. Useful for both human contributors and AI coding assistants.

## What this repo is

The active processing pipeline for the Rub' al-Khali Pangenome Reference (RAK-PR), a Scientific Data resource paper assembling 722 HQ/MQ bacterial genomes from the Rub' al-Khali desert.

The repo contains four logically separate workstreams that share metadata but are run independently:

1. **`pipeline/`** — assembly and binning → genome QC → dereplication → phylogeny → pangenome → figures → deposit
2. **`validation/`** — one folder per test of the catalogue: `kraken2/` (read-classification benchmark on 551 soil metagenomes, 550 tested, plus the held-out accuracy test), `pangenome/` (graph round-trip, read recovery, mapping uniqueness; the variant-calling work there is exploratory and not reported), `reference_utility/` (external-reference placement test), `genome_quality/` (consensus-error check). Each writes to `results/validation/<test>/`, heavy intermediates to `$WORK_DIR/<test>_work/`
3. **`kg/`** — OWL 2 DL knowledge graph generation (see its own `CLAUDE.md` before touching `kg/`)
4. **`data/metadata/ena_submission/`** — ENA Webin submission scripts and manifests

## Where things run

All commands run from the repository root. `config.sh` finds the root itself (`BASE_DIR`) and exports the site paths (databases, reads, scratch, conda); every script sources it, so nothing has to be exported by hand. `results/` and `logs/<stage>/` are written at the root and are gitignored; `mkdir -p logs/<stage>` before `sbatch`. Every SLURM script also runs as `bash <script> <unit>` without a scheduler.

## Common commands

```bash
# Assembly and binning, one sample at a time (see pipeline/00_assembly_binning/README.md)
bash pipeline/00_assembly_binning/01_assemble_isolate.sh <sample> <reads.fastq.gz> <out_dir>

# Genome QC pipeline — 8-job SLURM DAG, processes all rows with status=pending
cd "$BASE_DIR"
bash pipeline/01_genome_qc/run_pipeline.sh           # submit all pending
bash pipeline/01_genome_qc/run_pipeline.sh --dry-run # preview without launching

# Downstream stages (run after each batch finishes)
sbatch pipeline/02_dereplication/01_drep.sh          # re-derplicates whole catalogue at 95% ANI
sbatch pipeline/03_phylogeny/01_gtdbtk_reps.sh       # MSA on dRep reps
sbatch pipeline/03_phylogeny/02_iqtree.sh            # tree from MSA
# pangenome graphs — PGGB, one per dRep species cluster (see pipeline/04_pangenome/README.md)
python pipeline/04_pangenome/01_select_clusters.py && python pipeline/04_pangenome/02_prepare_fastas.py
sbatch pipeline/04_pangenome/03_sbatch_pggb.sh

# KG generators in dependency order (01, 02, 03, 06, 04, 05 — gen 04 reads the map written by gen 06)
bash kg/run_generators.sh
```

There is no test suite, no linter, and no build step. Validation of changes is empirical: run on a small batch and inspect outputs.

## Pipeline architecture (`pipeline/01_genome_qc/`)

The QC pipeline is a SLURM DAG, **not** a per-genome loop. Reading the entry points in isolation is misleading — understanding the structure requires seeing how `run_pipeline.sh` chains them:

```
JOB1 checkm2_batch   ──┐
JOB2 gtdbtk_batch    ──┴─ JOB3 map_taxonomy ── JOB4 download_busco
                                                       │
                                       JOB5 busco[array]   ──┐
                                       JOB6 rrna_trna[array]──┴── JOB7 combine ── JOB8 update_catalogue
```

Key invariants:
- **CheckM2 and GTDB-Tk run once per batch**, not once per genome — they share a staging directory of symlinks built by `run_pipeline.sh`. Don't refactor either to per-genome without understanding the cost.
- **BUSCO and barrnap/tRNAscan are SLURM arrays** keyed off the staging directory's index.
- **`update_catalogue.py` is the only writer** of `inputs.tsv` status transitions and `catalogue.tsv` / `data/all_qc_results.tsv` appends. Keep it that way.
- Per-batch scratch lives at `results/batches/batch_{timestamp}/`.

## Two registries (canonical state)

Both are TSVs at the repo root:

- **`inputs.tsv`** — every input assembly with `status ∈ {pending, running, qc_complete, lq}`. The pipeline reads `pending` and writes back `qc_complete` or `lq`. **Gitignored** because it contains site-specific paths; `inputs.tsv.example` is the template.
- **`catalogue.tsv`** — passing genomes only (HQ + MQ). Tracked. Used as the input to dereplication, phylogeny, pangenome, and KG generators.
- **`data/all_qc_results.tsv`** — superset of catalogue.tsv (includes LQ), with the full per-genome metrics. Use this for QC stats, not catalogue.tsv.

Quality tiers (MIMAG + BUSCO): HQ/MQ thresholds are encoded in `pipeline/01_genome_qc/07_combine_metrics.sh`. A genome at the HQ completeness and contamination thresholds that misses an rRNA gene or the tRNA criterion is MQ.

## Conda environments

Every environment name a script activates has a file in `envs/` (`assembly`, `qc`, `gtdbtk`, `busco`, `drep`, `phylogeny`, `pggb`, `kraken2`, `mapping`, `delly`, `kg`); scripts activate them with `source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate <env>`. Do not assume a tool is on PATH. vg 1.76.1 is the static binary `validation/pangenome/tools/vg` (gitignored).

Database and reads locations are set in `config.sh`.

## Knowledge graph subproject

`kg/` is a separate workstream with its own conventions (`schema.yml` is the single source of truth; `RAKPR_KG_schema.md` has auto-generated blocks regenerated by `sync_schema_doc.py`; sequential `RAK_*` IRI scheme; cross-generator IRI maps in `kg/output/maps/`). Before editing anything in `kg/`, **read `kg/CLAUDE.md`** — it documents non-obvious decisions (companion KG namespace sharing, ENVO direct-property pattern, NCBITaxon routing via `ASSEMBLY_TYPE`, DNA extraction 1:N keying) that are not derivable from the code.

## ENA submission

`data/metadata/ena_submission/` holds the Webin manifests, submission logs and one-off scripts of the COMPLETED ENA submission: 349 sequencing runs and all 722 catalogue genomes (179 clone-or-isolate assemblies + 543 binned metagenomes) are publicly accessioned under study PRJEB111735. These scripts are a record of a finished submission, not a reusable pipeline (see its README). `webin-cli.jar` at the repo root is the ENA CLI tool. Several large directories under here (`assembly_fastas/`, `manifests/`, `webin_reports/`, `coverage/`) are gitignored.

## Validation benchmark (`validation/kraken2/`)

Read-classification comparison: GTDB Kraken2 db vs. GTDB+EQ db. Classification runs on the 551 canonical soil metagenomes (`cohort_551.txt`, read paths built from `READS_DIR`; per-read output kept gzipped as flag, read id and taxid); step 07 writes the cohort tables and the 550-sample test set (`test_550.txt`) reported in the paper; steps 08–11 split the refinement gain by newly minted vs pre-existing taxids. Steps 01/02 run in parallel, 03 depends on both, 04 is a dynamic-size array based on the intersection of completed samples from 01 and 03. Sample submission pattern is documented in the README — preserve the dependency chain when editing.

## What's *not* in this repo

- Functional annotation (Bakta, eggNOG, DRAM) runs in a separate folder and is not consumed by this pipeline — PGGB builds pangenome graphs directly from the assembled genomes.
- Historical batch QC outputs from prior processing rounds. Their per-genome metrics have already been extracted into `inputs.tsv`/`catalogue.tsv`/`data/all_qc_results.tsv`.
- The base Rub' al-Khali knowledge graph (introduced by the companion data paper). RAK-PR's KG modules extend that graph and share its namespace (`https://rubalkhali.science/kb/`); they are not yet loaded on its SPARQL endpoint (`https://rubalkhali.science/sparql`).

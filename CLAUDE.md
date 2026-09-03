# CLAUDE.md — repository architecture and contributor guide

Architecture overview and operating conventions for the RAK-PR processing
pipeline. Useful for both human contributors and AI coding assistants.

## What this repo is

The active processing pipeline for the Rub' al-Khali Pangenome Reference (RAK-PR), a Scientific Data resource paper assembling 722 HQ/NC/MQ bacterial genomes from the Rub' al-Khali desert.

The repo contains four logically separate workstreams that share metadata but are run independently:

1. **`pipeline/`** — SLURM-based genome QC → dereplication → phylogeny → pangenome
2. **`validation/kraken2/`** — read-classification benchmark on 551 soil metagenomes (550 tested)
3. **`kg/`** — OWL 2 DL knowledge graph generation (see its own `CLAUDE.md` before touching `kg/`)
4. **`data/metadata/ena_submission/`** — ENA Webin submission scripts and manifests

## Where things run

All pipelines run from a single working directory, configured via `config.sh` (`BASE_DIR` variable). Adjust `BASE_DIR` to point at your local checkout. The SLURM scripts source `config.sh`; always `cd "$BASE_DIR"` before launching pipeline scripts (`results/` and `logs/` are written there and are gitignored).

## Common commands

```bash
# Genome QC pipeline — 8-job SLURM DAG, processes all rows with status=pending
cd "$BASE_DIR"
bash pipeline/01_genome_qc/run_pipeline.sh           # submit all pending
bash pipeline/01_genome_qc/run_pipeline.sh --dry-run # preview without launching

# Downstream stages (run after each batch finishes)
sbatch pipeline/02_dereplication/drep.sh             # re-derplicates whole catalogue at 95% ANI
sbatch pipeline/03_phylogeny/gtdbtk_reps.sh          # MSA on dRep reps
sbatch pipeline/03_phylogeny/iqtree.sh               # tree from MSA
# pangenome graphs — PGGB, one per dRep species cluster (see pipeline/04_pangenome/README.md)
python pipeline/04_pangenome/01_select_clusters.py && python pipeline/04_pangenome/02_prepare_fastas.py
sbatch pipeline/04_pangenome/03_sbatch_pggb.sh

# KG generators (run sequentially, from kg/ — order matters, gen N reads maps from gen N-1)
conda activate kg && cd "$BASE_DIR/kg"
python 01_generate_tbox.py
python 02_generate_sites_env_samples.py
python 03_generate_culture_samples.py
python 06_generate_dna_extraction.py
python 04_generate_assemblies.py
python 05_generate_drep_clusters.py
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
- **`catalogue.tsv`** — passing genomes only (HQ + NC + MQ). Tracked. Used as the input to dereplication, phylogeny, pangenome, and KG generators.
- **`data/all_qc_results.tsv`** — superset of catalogue.tsv (includes LQ), with the full per-genome metrics. Use this for QC stats, not catalogue.tsv.

Quality tiers (MIMAG + BUSCO): HQ/NC/MQ thresholds are encoded in `pipeline/01_genome_qc/07_combine_metrics.sh`. NC = passes CheckM2/BUSCO but missing rRNAs/tRNAs; still included in the catalogue.

## Conda environments

Each tool has a conda env defined in `envs/*.yml` (`qc`, `gtdbtk`, `busco`, `drep`, `phylogeny`, `kraken2`, plus `kg` for the KG subproject — created manually, see `kg/README.md`). SLURM scripts `conda activate` the appropriate env; do not assume a tool is on PATH.

GTDB-Tk reference DB: `/ibex/reference/KSL/gtdb-tk/release226/` (path baked into `config.sh`).

## Knowledge graph subproject

`kg/` is a separate workstream with its own conventions (`schema.yml` is the single source of truth; `RAKPR_KG_schema.md` has auto-generated blocks regenerated by `sync_schema_doc.py`; sequential `RAK_*` IRI scheme; cross-generator IRI maps in `kg/output/maps/`). Before editing anything in `kg/`, **read `kg/CLAUDE.md`** — it documents non-obvious decisions (companion KG namespace sharing, ENVO direct-property pattern, NCBITaxon routing via `ASSEMBLY_TYPE`, DNA extraction 1:N keying) that are not derivable from the code.

## ENA submission

`data/metadata/ena_submission/` holds the Webin manifests, submission logs and one-off scripts of the COMPLETED ENA submission: 349 sequencing runs and all 722 catalogue genomes (179 clone-or-isolate assemblies + 543 binned metagenomes) are publicly accessioned under study PRJEB111735 (child of umbrella PRJEB104209). These scripts are a record of a finished submission, not a reusable pipeline. `webin-cli.jar` at the repo root is the ENA CLI tool. Several large directories under here (`assembly_fastas/`, `manifests/`, `webin_reports/`, `coverage/`) are gitignored.

## Validation benchmark (`validation/kraken2/`)

Read-classification comparison: GTDB Kraken2 db vs. GTDB+EQ db. Classification ran on 554 libraries (`r1_list.txt`); step 07 restricts the summary to the 551 canonical soil metagenomes (`cohort_551.txt`) and the 550-sample test set reported in the paper. Steps 01/02 run in parallel, 03 depends on both, 04 is a dynamic-size array based on the intersection of completed samples from 01 and 03. Sample submission pattern is documented in the README — preserve the dependency chain when editing.

## What's *not* in this repo

- Functional annotation (Bakta, eggNOG, DRAM) runs in a separate folder and is not consumed by this pipeline — PGGB builds pangenome graphs directly from the assembled genomes.
- Historical batch QC outputs from prior processing rounds. Their per-genome metrics have already been extracted into `inputs.tsv`/`catalogue.tsv`/`data/all_qc_results.tsv`.
- The base Rub' al-Khali knowledge graph (introduced by the companion data paper). RAK-PR's KG modules extend that graph and share its namespace (`https://rubalkhali.science/kb/`); see [`https://rubalkhali.science/sparql`](https://rubalkhali.science/sparql).

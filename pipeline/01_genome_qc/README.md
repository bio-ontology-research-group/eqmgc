# Genome quality assessment

Scores every input assembly with CheckM2, GTDB-Tk, BUSCO (lineage chosen from the GTDB
classification), barrnap and tRNAscan-SE, assigns a MIMAG-style tier, and appends the
passing genomes to the catalogue. Genomes are processed in batches: CheckM2 and GTDB-Tk run
once per batch on a staging directory of symlinks, BUSCO and the rRNA/tRNA scans run once
per genome. Run from the repo root.

## Inputs

- `inputs.tsv` (site-specific; create it from `inputs.tsv.example`): `genome_id`, `genome_path`, `batch`, `status`; rows with `status=pending` are processed
- GTDB-Tk release 226 database (`GTDBTK_DB` in `config.sh`); BUSCO lineages are downloaded into `resources/lineages/` by step 04

## Commands

```bash
mkdir -p logs/genome_qc
bash pipeline/01_genome_qc/run_pipeline.sh --dry-run   # list the pending genomes and the jobs
bash pipeline/01_genome_qc/run_pipeline.sh             # stage the batch and submit the 8 SLURM jobs
```

`run_pipeline.sh` creates `results/batches/batch_<timestamp>/` (staging symlinks and a
manifest) and submits the chain below; the same eight steps run by hand, in order, on that
batch directory:

```bash
B=results/batches/batch_<timestamp>
bash    pipeline/01_genome_qc/01_checkm2_batch.sh "$B"                      # once per batch
bash    pipeline/01_genome_qc/02_gtdbtk_batch.sh "$B"                       # once per batch
python3 pipeline/01_genome_qc/03_map_taxonomy_to_busco.py "$B"              # GTDB lineage -> BUSCO lineage
bash    pipeline/01_genome_qc/04_download_busco_lineages.sh "$B"
bash    pipeline/01_genome_qc/05_busco.sh <genome_id> "$B"                  # per genome
bash    pipeline/01_genome_qc/06_rrna_trna.sh <genome_id> "$B"              # per genome
bash    pipeline/01_genome_qc/07_combine_metrics.sh <genome_id> "$B"        # per genome: tier
python3 pipeline/01_genome_qc/update_catalogue.py <genome_id>               # per genome: registries
```

## Versions

`envs/qc.yml`: CheckM2 1.0.2, barrnap 0.9, tRNAscan-SE 2.0.12. `envs/gtdbtk.yml`: GTDB-Tk 2.6.1
(release 226). `envs/busco.yml`: BUSCO 5.8.3.

Tiers (`07_combine_metrics.sh`): HQ = completeness ≥ 90 %, contamination ≤ 5 %, BUSCO ≥ 90 %,
5S + 16S + 23S present, tRNAs for ≥ 18 of the 20 amino acids; NC = HQ thresholds without the
rRNA/tRNA condition; MQ = completeness ≥ 50 %, contamination ≤ 10 %; LQ otherwise.

## Outputs

| path | content |
|---|---|
| `results/batches/batch_<timestamp>/{checkm2,gtdbtk,staging}/` | batch-level CheckM2 and GTDB-Tk results |
| `results/qc/<genome_id>/{busco,rrna,trna}/`, `combined_quality_report.tsv` | per-genome results and tier |
| `data/all_qc_results.tsv` | one row per processed genome, all tiers |
| `catalogue.tsv` | passing genomes (HQ, NC, MQ); `inputs.tsv` status updated |

`update_catalogue.py` is the only writer of `inputs.tsv`, `catalogue.tsv` and `data/all_qc_results.tsv`.

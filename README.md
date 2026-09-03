# Rub' al-Khali Pangenome Reference (RAK-PR)

> **722 HQ/NC/MQ bacterial genomes from the Rub' al-Khali desert**  
> Data paper — genome catalogue, pangenome graphs, and read-classification benchmark

This repository is the **active pipeline** for processing new assemblies and maintaining the RAK-PR catalogue. It is not a record of historical processing — existing results from prior batches are archived in `eq_atlas/`.

---

## Project scope

This is a **data paper**. The pipeline covers:

1. Genome quality assessment (CheckM2, GTDB-Tk, BUSCO, rRNA/tRNA)
2. Catalogue dereplication (dRep at 95% ANI)
3. Pangenome graphs (PGGB, one per dRep species cluster)
4. Read-classification benchmark (Kraken2 — validates catalogue relevance)

Functional annotation (Bakta, eggNOG, DRAM) runs externally in a separate folder and is not part of this pipeline.

---

## Resources and citation

| Resource | Location |
|---|---|
| Paper | Scientific Data (DOI pending) |
| Genome assemblies, reads, MAGs | ENA study [`PRJEB111735`](https://www.ebi.ac.uk/ena/browser/view/PRJEB111735) |
| Curated data deposit (joined tables, knowledge graph, pangenome graphs) | Zenodo (DOI pending) |
| Live SPARQL endpoint for the knowledge graph | [https://rubalkhali.science/sparql](https://rubalkhali.science/sparql) |
| Code snapshot (this repository) | Zenodo DOI minted automatically on each GitHub release |

This repository contains the **analysis code**. End-user research data (joined per-genome table, knowledge-graph Turtle files, pangenome GFAs) live in the Zenodo data deposit. Raw sequencing data, primary assemblies, and metagenome-assembled bins are at ENA.

## License

Released under the MIT License — see [`LICENSE`](LICENSE). You may use, copy, modify and distribute this code (including for commercial purposes) provided you retain the copyright notice and the license text.

---

## Directory structure

```
eqmgc/
│
├── README.md
├── inputs.tsv                   ← all input assemblies + pipeline status
├── catalogue.tsv                ← passing genomes (HQ + NC + MQ)
│
├── data/
│   ├── all_qc_results.tsv       ← all 1301 processed genomes (pass + fail) with full metrics
│   └── metadata/                ← sample metadata (culture conditions, etc.)
│
├── pipeline/
│   ├── 01_genome_qc/            ← QC assessment + catalogue maintenance
│   │   ├── run_pipeline.sh      ← main entry point: submit all pending genomes
│   │   ├── 01_checkm2_batch.sh
│   │   ├── 02_gtdbtk_batch.sh
│   │   ├── 03_map_taxonomy_to_busco.py
│   │   ├── 04_download_busco_lineages.sh
│   │   ├── 05_busco.sh
│   │   ├── 06_rrna_trna.sh
│   │   ├── 07_combine_metrics.sh
│   │   └── update_catalogue.py
│   ├── 02_dereplication/
│   │   └── drep.sh              ← dRep at 95% ANI (run after each batch)
│   ├── 03_phylogeny/
│   │   ├── gtdbtk_reps.sh       ← GTDB-Tk on dRep representatives → MSA
│   │   ├── iqtree.sh            ← IQ-TREE from GTDB-Tk MSA
│   │   └── generate_itol_annotations.py
│   └── 04_pangenome/
│       ├── 01_select_clusters.py   ← qualifying dRep clusters (≥3 members)
│       ├── 02_prepare_fastas.py    ← PanSN-named per-cluster FASTA bundles
│       ├── 03_sbatch_pggb.sh       ← PGGB array job (one graph per cluster)
│       ├── 04_collect_stats.py     ← per-cluster graph_stats.tsv
│       └── 05_stage_for_deposit.py ← Zenodo-ready GFA/VCF layout
│
│   ├── 05_figures/
│   │   └── make_paper_figures.py   ← paper Figs 2-3 from repo tables
│   └── 06_deposit/
│       └── build_zenodo_deposit.py ← assembles the Zenodo data deposit
│
├── validation/
│   ├── kraken2/                 ← read-classification benchmark (551 soil metagenomes)
│   └── pangenome/               ← graph-utility demos (paper §5); see its README
│
├── kg/                          ← knowledge graph: schema.yml, generators 01-06,
│   ├── shex/                    ←   ShEx shapes, IRI registry, schema docs
│   └── validation/              ←   ShEx/ELK/SPARQL validation harness
│
├── envs/                        ← conda environment files (pin all tool versions)
│
├── analysis/                    ← historical only (superseded PPanGGOLiN prep)
│
├── resources/
│   ├── lineages/                ← BUSCO lineage datasets (shared across batches)
│   ├── gtdb_mappings/           ← GTDB→NCBI taxonomy mapping tables
│   └── available_busco_lineages.txt
│
├── results/                     ← pipeline outputs (not tracked in git)
│   ├── qc/                      ← per-genome QC outputs
│   ├── batches/                 ← per-batch checkm2/gtdbtk/staging
│   ├── drep/                    ← dRep dereplication outputs
│   ├── pangenome/               ← PGGB per-cluster graphs (GFA) + deposit/
│   ├── phylogeny/               ← GTDB-Tk MSA + IQ-TREE outputs
│   └── annotation/              ← Bakta outputs (run externally)
│
└── logs/                        ← SLURM job logs (not tracked in git)
```

---

## Registries

### `inputs.tsv` — all input assemblies

| Column | Description |
|---|---|
| `genome_id` | Unique genome ID |
| `genome_path` | Absolute path to the `.fa` file |
| `batch` | Source batch label (`enrichment`, `isolates`, `soil`) |
| `status` | `pending` → `running` → `qc_complete` / `lq` |

### `catalogue.tsv` — passing genomes (HQ + NC + MQ)

| Column | Description |
|---|---|
| `genome_id` | Genome name (e.g. `C-1.1`, `D16_pb.5`) |
| `source_sample` | Parent sample ID |
| `batch` | Source batch |
| `checkm2_completeness` | CheckM2 completeness (%) |
| `checkm2_contamination` | CheckM2 contamination (%) |
| `busco_complete` | BUSCO completeness (%) |
| `busco_duplicated` | BUSCO duplicated (%) |
| `gtdb_taxonomy` | GTDB-Tk classification string |
| `quality_tier` | `HQ`, `NC`, or `MQ` |

### `data/all_qc_results.tsv` — all processed genomes

Same columns as catalogue.tsv plus `has_16S`, `has_23S`, `has_5S`, `n_trnas`, and LQ genomes. Use this for full QC statistics.

---

## Quality tiers (MIMAG + BUSCO)

| Tier | CheckM2 Completeness | CheckM2 Contamination | BUSCO Completeness | rRNA genes | tRNAs |
|---|---|---|---|---|---|
| **HQ** | ≥ 90% | ≤ 5% | ≥ 90% | 16S + 23S + 5S | ≥ 18 |
| **NC** | ≥ 90% | ≤ 5% | ≥ 90% | incomplete | — |
| **MQ** | ≥ 50% | ≤ 10% | ≥ 50% | — | — |
| **LQ** | otherwise | — | — | — | — |

NC (near-complete) genomes pass CheckM2 and BUSCO thresholds but are missing one or more rRNA genes or have fewer than 18 tRNAs. They are included in the catalogue alongside HQ and MQ genomes.

**Current catalogue: 722 genomes — HQ: 521, NC: 4, MQ: 197**

---

## Pipeline

### Reproducing

The pipelines are orchestrated with Slurm as run on KAUST's Ibex cluster. Each stage script
documents the tool invocation and parameters; the conda environments in `envs/` pin every tool
version. To rerun elsewhere: edit `config.sh`, create the environments from `envs/*.yml`, and
run each stage's core command, adapting the Slurm wrappers to your scheduler.
`data/metadata/ena_submission/` is the record of the completed ENA submission, not part of the
reusable pipeline.

### Adding new genomes

1. Add rows to `inputs.tsv` with `status=pending`:
   ```
   genome_id<TAB>genome_path<TAB>batch<TAB>pending
   ```

2. Run the pipeline:
   ```bash
   cd "$BASE_DIR"   # repo root from config.sh
   bash pipeline/01_genome_qc/run_pipeline.sh
   ```

   Use `--dry-run` to preview what would be submitted without launching jobs:
   ```bash
   bash pipeline/01_genome_qc/run_pipeline.sh --dry-run
   ```

### How the pipeline works (8 SLURM jobs)

```
JOB1: checkm2_batch   ──┐
JOB2: gtdbtk_batch    ──┴─ JOB3: map_taxonomy ── JOB4: download_busco
                                                         |
                                           JOB5: busco [array] ──┐
                                           JOB6: rrna_trna[array]──┴── JOB7: combine ── JOB8: update
```

- **JOB1 + JOB2**: CheckM2 and GTDB-Tk run in parallel on all genomes via a staging directory of symlinks. Each tool runs once per batch — not once per genome.
- **JOB3**: Maps GTDB-Tk taxonomy to BUSCO lineages for each genome.
- **JOB4**: Downloads any missing BUSCO lineage datasets.
- **JOB5 + JOB6**: BUSCO and rRNA/tRNA run in parallel as SLURM arrays (one task per genome).
- **JOB7**: Combines all metrics and assigns quality tiers for every genome.
- **JOB8**: Updates `inputs.tsv` (running → qc_complete/lq), appends to `data/all_qc_results.tsv`, and adds passing genomes to `catalogue.tsv`.

Batch results are stored in `results/batches/batch_{timestamp}/`.

---

### Dereplication (dRep)

Run manually after accumulating new passing genomes in `catalogue.tsv`:

```bash
sbatch pipeline/02_dereplication/drep.sh
```

- Input: genome paths from `inputs.tsv` joined with quality metrics from `catalogue.tsv`
- Output: `results/drep/dereplicated_genomes/` — symlinks to representative genomes
- Settings: 95% ANI, skani, ignores genomes below MQ thresholds (comp 50, con 10)

dRep re-derplicates the **entire catalogue** each time. This redefines species clusters and representative genomes across all batches.

---

### Phylogenetic tree (GTDB-Tk + IQ-TREE)

Run after dRep. First run GTDB-Tk on the representative genomes to generate the MSA, then IQ-TREE to build the tree:

```bash
# Step 1 — GTDB-Tk on dRep representatives → MSA
sbatch pipeline/03_phylogeny/gtdbtk_reps.sh
# Output: results/phylogeny/gtdbtk/align/gtdbtk.bac120.user_msa.fasta.gz

# Step 2 — IQ-TREE on MSA → phylogenetic tree
sbatch pipeline/03_phylogeny/iqtree.sh
# Input:  results/phylogeny/gtdbtk/align/gtdbtk.bac120.user_msa.fasta.gz
# Output: results/phylogeny/iqtree/eqmgc_reps.treefile
```

Model: LG+G+F, 1000 ultrafast bootstrap replicates.

---

### Pangenome graphs (PGGB)

One pangenome graph per dRep species cluster with three or more members, built
with PGGB directly from the assembled genomes (no annotation input needed). See
`pipeline/04_pangenome/README.md` for the full design.

```bash
# 1. Select qualifying dRep clusters (≥3 members)
python pipeline/04_pangenome/01_select_clusters.py

# 2. Build PanSN-named per-cluster FASTA bundles
python pipeline/04_pangenome/02_prepare_fastas.py

# 3. PGGB array job — one graph per cluster
sbatch pipeline/04_pangenome/03_sbatch_pggb.sh

# 4. Collect per-cluster graph statistics
python pipeline/04_pangenome/04_collect_stats.py

# 5. Stage GFA/VCF into a Zenodo-ready layout
python pipeline/04_pangenome/05_stage_for_deposit.py
# Output: results/pangenome/graphs/<SC_NNN>/   per-cluster PGGB outputs
#         results/pangenome/deposit/           canonical SC_NNN.{gfa.gz,vcf,...}
```

---

### Kraken2 benchmark (validation)

Validates catalogue utility by measuring improvement in read classification of 551 Rub' al-Khali soil metagenomes when the custom EQ database is added (554 libraries classified; the paper reports the 551 canonical samples in `cohort_551.txt` and tests the 550 with at least 10,000 read pairs). No Bracken — classification rate comparison only.

```bash
cd validation/kraken2

# Steps 1 and 2 run in parallel
JOB1=$(sbatch --parsable --array=1-554 01_kraken2_gtdb.sh)
JOB2=$(sbatch --parsable 02_build_eq_db.sh)

# After 01 and 02
JOB3=$(sbatch --parsable --dependency=afterok:${JOB1}:${JOB2} --array=1-554 03_kraken2_eq.sh)

# After 01 and 03 — dynamic array based on matched samples
NSAMPLES=$(comm -12 \
  <(ls results/validation/01_gtdb/*.kraken2.output | xargs -n1 basename | sed 's/.kraken2.output//' | sort) \
  <(ls results/validation/02_eq/*.kraken2.output   | xargs -n1 basename | sed 's/.kraken2.output//' | sort) | wc -l)
JOB4=$(sbatch --parsable --dependency=afterok:${JOB1}:${JOB3} --array=1-${NSAMPLES} 04_merge_perread.sh)

# After 04
python3 validation/kraken2/05_collect_summary.py
python3 validation/kraken2/06_html_report.py
python3 validation/kraken2/07_cohort_stats.py   # 551-cohort tables: kraken_summary_551.tsv, kraken_stats.tsv
```

---

## Tools and environments

All tools run via conda environments defined in `envs/`.

| Tool | Version | Conda env |
|---|---|---|
| CheckM2 | — | `conda activate qc` |
| GTDB-Tk | 2.6.1 | `conda activate gtdbtk` |
| BUSCO | 5.8.3 | `conda activate busco` |
| barrnap | 0.9 | `conda activate qc` |
| tRNAscan-SE | 2.0.12 | `conda activate qc` |
| dRep | — | `conda activate drep` |
| IQ-TREE | 3.0.1 | `conda activate phylogeny` |
| PGGB | 0.7.4 | `conda activate pggb` |
| Kraken2 | 2.1.3 | `conda activate kraken2` |
| Bracken | 2.8 | `conda activate kraken2` |

GTDB reference database: `/ibex/reference/KSL/gtdb-tk/release226/`

---

## Utilities

| Script | Description |
|---|---|
| `pipeline/utils/gtdb_to_ncbi_organism.py` | Convert GTDB taxonomy strings to NCBI-compatible organism names (majority vote + suffix stripping + genus fallback). Requires `resources/gtdb_mappings/bac120_metadata.tsv`. |

---

## Archive

Prior processing of all existing batches (krish_2024, krish_2025, tiannyu_2024, tiannyu_rounds, isolates, enrichment) is in:

```
/ibex/scratch/projects/c2014/alelopezv/eq_atlas/
```

Quality metrics from those runs have been extracted into `inputs.tsv`, `catalogue.tsv`, and `data/all_qc_results.tsv`. The raw QC outputs remain in `eq_atlas/` as reference.

---

## Citations

| Tool | Reference |
|---|---|
| CheckM2 | Chklovski et al. 2023, *Nature Methods* 20:1203 |
| GTDB-Tk v2 R226 | Chaumeil et al. 2022, *Bioinformatics* 38:5315 |
| BUSCO | Manni et al. 2021, *Molecular Biology and Evolution* |
| barrnap | Seemann, github.com/tseemann/barrnap |
| tRNAscan-SE 2.0 | Chan et al. 2021, *Nucleic Acids Res* 49:9077 |
| dRep | Olm et al. 2017, *ISME J* 11:2864 |
| PGGB 0.7.4 | Garrison et al. 2024, *Nature Methods* 21:2008 |
| IQ-TREE 3 | Wong et al. 2026, *Molecular Biology and Evolution* msag117 |
| Kraken2 | Wood et al. 2019, *Genome Biology* 20:257 |
| Bracken | Lu et al. 2017, *PeerJ Computer Science* 3:e104 |

---

*RAK-PR — Desert Metagenomics Lab — KAUST — 2026*

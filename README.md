# Empty Quarter Microbial Genome Catalogue (EQMGC)

> **722 HQ/NC/MQ bacterial genomes from the Rub' al-Khali desert**  
> Data paper — genome catalogue, pangenome graph, and read-classification benchmark

This repository is the **active pipeline** for processing new assemblies and maintaining the EQMGC catalogue. It is not a record of historical processing — existing results from prior batches are archived in `eq_atlas/`.

---

## Project scope

This is a **data paper**. The pipeline covers:

1. Genome quality assessment (CheckM2, GTDB-Tk, BUSCO, rRNA/tRNA)
2. Catalogue dereplication (dRep at 95% ANI)
3. Global pangenome graph (PPanGGOLiN)
4. Read-classification benchmark (Kraken2 — validates catalogue relevance)

Functional annotation (Bakta, eggNOG, DRAM) runs externally in a separate folder and is not part of this pipeline.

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
│   ├── metadata/                ← ANI clusters, genome summaries
│   └── quality_summary.tsv      ← legacy QC summary (pre-pipeline batches)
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
│       └── ppanggolin.sh        ← PPanGGOLiN global pangenome graph
│
├── validation/
│   └── kraken2/                 ← read-classification benchmark (223 soil metagenomes)
│
├── analysis/                    ← figure-generating scripts (paper results)
│   └── generate_metadata.py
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
│   ├── pangenome/               ← PPanGGOLiN outputs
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
| `bin_id` | Bin number (empty for whole assemblies) |
| `genome_path` | Absolute path to the `.fa` file |
| `batch` | Source batch |
| `completeness` | CheckM2 completeness (%) |
| `contamination` | CheckM2 contamination (%) |
| `busco_complete` | BUSCO completeness (%) |
| `busco_duplicated` | BUSCO duplicated (%) |
| `taxonomy` | GTDB-Tk classification string |
| `quality_tier` | `HQ`, `NC`, or `MQ` |
| `status` | `qc_complete` |

### `results/all_qc_results.tsv` — all processed genomes

Same columns as catalogue.tsv plus LQ genomes. Use this for full QC statistics.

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

### Adding new genomes

1. Add rows to `inputs.tsv` with `status=pending`:
   ```
   genome_id<TAB>genome_path<TAB>batch<TAB>pending
   ```

2. Run the pipeline:
   ```bash
   cd /ibex/scratch/projects/c2014/alelopezv/eqmgc_clean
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
- **JOB8**: Updates `inputs.tsv` (running → qc_complete/lq), appends to `results/all_qc_results.tsv`, and adds passing genomes to `catalogue.tsv`.

Batch results are stored in `results/batches/batch_{timestamp}/`.

---

### Dereplication (dRep)

Run manually after accumulating new passing genomes in `catalogue.tsv`:

```bash
sbatch pipeline/02_dereplication/drep.sh
```

- Input: genome paths and quality metrics read directly from `catalogue.tsv`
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
# Output: results/phylogeny/iqtree/eqmgc_167reps.treefile
```

Model: LG+G+F, 1000 ultrafast bootstrap replicates.

---

### Pangenome graph (PPanGGOLiN)

Requires Bakta GFF3 annotations (run externally in `results/annotation/`). Build the GFF3 input list first:

```bash
ls results/annotation/bakta/*/*.gff3 | \
    awk -F'/' '{print $(NF-1)"\t"$0}' > data/all_genomes_gff3.tsv

sbatch pipeline/04_pangenome/ppanggolin.sh data/all_genomes_gff3.tsv
# Output: results/pangenome/global/
#   pangenome.h5          ← main graph file
#   figures/ucurve.html   ← U-shape pangenome curve
#   flat_files/           ← gene families, partition assignments
```

---

### Kraken2 benchmark (validation)

Validates catalogue utility by measuring improvement in read classification of 223 EQ soil metagenomes when the custom EQ database is used.

```bash
cd validation/kraken2

# Step 1: classify all reads against GTDB r226
JOB1=$(sbatch --parsable --array=1-223 01_kraken2_gtdb.sh)

# Step 2: Bracken re-estimation (species + genus)
JOB2=$(sbatch --parsable --dependency=afterok:${JOB1} 02_bracken_gtdb.sh)

# Step 3: build custom EQ Kraken2 database (parallel with steps 1-2)
JOB3=$(sbatch --parsable 03_build_eq_kraken2_db.sh)

# Step 4: classify unclassified reads against EQ database
JOB4=$(sbatch --parsable --dependency=afterok:${JOB1}:${JOB3} \
    --array=1-223 04_kraken2_eq.sh)

# Step 5: summarise delta % classified
sbatch --dependency=afterok:${JOB2}:${JOB4} 05_summarize.sh
```

Key paths:
```
GTDB r226 DB:  /ibex/reference/KSL/kraken2/kraken2_dbs/gtdb
Soil reads:    /ibex/scratch/projects/c2014/EmptyQuarter_Data/soil/wgs_assemblies_new/processed_reads/
```
> Always use `--memory-mapping` with the GTDB DB (651 GB — never load into RAM).

---

## Tools and modules

| Tool | Version | Load |
|---|---|---|
| CheckM2 | — | `module load checkm2` |
| GTDB-Tk | 2.6.1 | `module load gtdb-tk/2.6.1` |
| BUSCO | 5.8.3 | `module load busco/5.8.3` |
| barrnap | 0.9 | `module load barrnap/0.9` |
| tRNAscan-SE | 2.0.12 | `module load trnascan-se/2.0.12` |
| dRep | — | `conda activate drep_env` |
| IQ-TREE | 3.0.1 | `module load iq-tree/3.0.1` |
| PPanGGOLiN | 2.2.6 | `conda activate ppanggolin` |
| Kraken2 | 2.1.3 | `module load kraken2/2.1.3/gnu-12.2.0` |
| Bracken | 2.8 | `module load bracken/2.8` |

GTDB reference database: `/ibex/reference/KSL/gtdbtk_db/release220/`

---

## Archive

Prior processing of all existing batches (krish_2024, krish_2025, tiannyu_2024, tiannyu_rounds, isolates, enrichment) is in:

```
/ibex/scratch/projects/c2014/alelopezv/eq_atlas/
```

Quality metrics from those runs have been extracted into `inputs.tsv`, `catalogue.tsv`, and `results/all_qc_results.tsv`. The raw QC outputs remain in `eq_atlas/` as reference.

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
| PPanGGOLiN 2.2.6 | Gautreau et al. 2020, *PLOS Comput Biol* 16:e1007732 |
| IQ-TREE 3 | Minh et al. 2020, *Molecular Biology and Evolution* 37:1530 |
| Kraken2 | Wood et al. 2019, *Genome Biology* 20:257 |
| Bracken | Lu et al. 2017, *PeerJ Computer Science* 3:e104 |

---

*EQMGC — Desert Metagenomics Lab — KAUST — 2026*

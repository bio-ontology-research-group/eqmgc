# Rub' al-Khali Pangenome Reference (RAK-PR)

> **722 HQ/MQ bacterial genomes from the Rub' al-Khali desert**  
> Data paper — genome catalogue, pangenome graphs, and read-classification benchmark

This repository is the **active pipeline** for processing new assemblies and maintaining the RAK-PR catalogue. The QC metrics of earlier processing rounds are already folded into `inputs.tsv`, `catalogue.tsv` and `data/all_qc_results.tsv`.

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
| Curated data deposit (joined tables, representatives' phylogeny, knowledge graph, pangenome graphs, Kraken2 taxonomy extension, data dictionary, SHA-256 manifest) | Zenodo [10.5281/zenodo.23880198](https://doi.org/10.5281/zenodo.23880198) |
| Knowledge graph | version 1.0.1, served at <https://rubalkhali.science/sparql> in the named graph `https://rubalkhali.science/graph/rakpr/1.0.1`; Turtle modules in the Zenodo deposit |
| Code snapshot (this repository) | archived on Zenodo at release (DOI pending) |

This repository contains the **analysis code**. End-user research data (joined per-genome table, knowledge-graph Turtle files, pangenome GFAs) live in the Zenodo data deposit. Raw sequencing data, primary assemblies, and metagenome-assembled bins are at ENA.

## License

Released under the MIT License — see [`LICENSE`](LICENSE). You may use, copy, modify and distribute this code (including for commercial purposes) provided you retain the copyright notice and the license text.

---

## Directory structure

```
eqmgc/
│
├── README.md
├── config.sh                    ← site paths (databases, reads, scratch, conda); sourced by every script
├── inputs.tsv                   ← all input assemblies + pipeline status
├── catalogue.tsv                ← passing genomes (HQ + MQ)
│
├── data/
│   ├── all_qc_results.tsv       ← all 1301 processed genomes (pass + fail) with full metrics
│   └── metadata/                ← sample metadata (culture conditions, etc.)
│
├── pipeline/                    ← processing stages, numbered scripts, a README each
│   ├── 00_assembly_binning/     ← hifiasm / Flye --meta assembly, MetaBAT2 binning
│   ├── 01_genome_qc/            ← QC assessment + catalogue maintenance (entry point run_pipeline.sh)
│   ├── 02_dereplication/        ← dRep at 95% ANI
│   ├── 03_phylogeny/            ← GTDB-Tk MSA, IQ-TREE, iTOL tracks
│   ├── 04_pangenome/            ← PGGB graph per species cluster, staged for the deposit
│   ├── 05_figures/              ← paper Figs 1-3 from repo tables
│   ├── 06_deposit/              ← assembles the Zenodo data deposit
│   └── utils/                   ← taxonomy and metadata helpers (see README "Utilities")
│
├── validation/                  ← one folder per test of the catalogue; outputs mirror it under results/validation/
│   ├── kraken2/                 ← read-classification benchmark, scripts 01-12; heldout_accuracy/
│   ├── pangenome/               ← graph correctness and reuse tests, one folder per test (variant_calling/ is exploratory)
│   ├── reference_utility/       ← external-reference placement test (Technical Validation §5.3)
│   └── genome_quality/          ← consensus-error check of the assemblies
│
├── kg/                          ← knowledge graph: schema.yml, generators 01-06, run_generators.sh
│   ├── shex/                    ←   ShEx shapes
│   └── validation/              ←   ShEx/ELK/SPARQL harness (see its README)
│
├── envs/                        ← one conda environment file per env name the scripts activate
│
├── resources/
│   ├── lineages/                ← BUSCO lineage datasets (shared across batches)
│   ├── gtdb_mappings/           ← GTDB→NCBI taxonomy mapping tables
│   └── available_busco_lineages.txt
│
├── results/                     ← pipeline and validation outputs
│   ├── qc/                      ← per-genome QC outputs
│   ├── batches/                 ← per-batch checkm2/gtdbtk/staging
│   ├── drep/                    ← dRep dereplication outputs
│   ├── phylogeny/               ← GTDB-Tk MSA + IQ-TREE outputs
│   ├── pangenome/               ← PGGB per-cluster graphs + release/ (staged for the deposit)
│   ├── validation/              ← one subfolder per validation test (kraken2/, pangenome/, reference_utility/, genome_quality/)
│   └── annotation/              ← Bakta, DRAM, eggNOG (run externally, not consumed here)
│
├── deposit/                     ← Zenodo deposit built by pipeline/06_deposit
└── logs/<stage>/                ← SLURM job logs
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

### `catalogue.tsv` — passing genomes (HQ + MQ)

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
| `quality_tier` | `HQ` or `MQ` |

### `data/all_qc_results.tsv` — all processed genomes

Same columns as catalogue.tsv plus `has_16S`, `has_23S`, `has_5S`, `n_trnas`, and LQ genomes. Use this for full QC statistics.

---

## Quality tiers (MIMAG + BUSCO)

| Tier | CheckM2 Completeness | CheckM2 Contamination | BUSCO Completeness | rRNA genes | tRNAs |
|---|---|---|---|---|---|
| **HQ** | ≥ 90% | ≤ 5% | ≥ 90% | 16S + 23S + 5S | ≥ 18 |
| **MQ** | ≥ 50% | ≤ 10% | ≥ 50% | — | — |
| **LQ** | otherwise | — | — | — | — |

Genomes that pass the HQ completeness and contamination thresholds but miss an rRNA gene or the tRNA criterion are MQ.

**Current catalogue: 722 genomes — HQ: 521, MQ: 201**

---

## Running it

Every step is documented in the README of the folder that holds it: inputs, commands, tool
versions and outputs. This section is the index and the order.

| Step | Folder | What it produces |
|---|---|---|
| 0. Assembly and binning | `pipeline/00_assembly_binning/` | one assembly per isolate, MAG bins per enrichment |
| 1. Genome quality assessment and tiering | `pipeline/01_genome_qc/` | `catalogue.tsv`, `data/all_qc_results.tsv` |
| 2. Dereplication at 95 % ANI | `pipeline/02_dereplication/` | species clusters and representatives |
| 3. Phylogeny of the representatives | `pipeline/03_phylogeny/` | marker alignment, tree, iTOL tracks |
| 4. Pangenome graphs | `pipeline/04_pangenome/` | one PGGB graph per cluster, staged for the deposit |
| 5. Knowledge graph | `kg/`, `kg/validation/` | Turtle modules; ShEx, ELK and SPARQL checks |
| 6. Read-classification benchmark | `validation/kraken2/` | classification gain, 550 metagenomes |
| 7. Graph correctness and reuse tests | `validation/pangenome/` | round-trip, read recovery, mapping uniqueness (the variant-calling folder is exploratory, not reported) |
| 7b. Reference utility and genome quality | `validation/reference_utility/`, `validation/genome_quality/`, `validation/kraken2/heldout_accuracy/` | external-reference placement gain, consensus-error check, held-out classification accuracy |
| 8. Figures and deposit | `pipeline/05_figures/`, `pipeline/06_deposit/` | paper figures, the Zenodo deposit |

`data/metadata/ena_submission/` is the record of the completed ENA submission, not part of the
reusable pipeline.

### Reproducing from a clean clone

1. Site settings: edit the database, reads and scratch paths in `config.sh`. The repository root is found automatically, and every script sources this file.
2. Environments: `conda env create -f envs/<name>.yml` for each file in `envs/`; the scripts activate them by name.
3. Databases: GTDB-Tk release 226 and the GTDB r226 Kraken2 database at the paths set in `config.sh`. BUSCO lineages are downloaded by the QC pipeline into `resources/lineages/`.
4. Run from the repository root, in the order of the table above. Every SLURM script also runs as `bash <script> <unit>` for one genome, cluster or library without a scheduler; `mkdir -p logs/<stage>` before `sbatch`.

### Adding new genomes

1. Add rows to `inputs.tsv` with `status=pending`:
   ```
   genome_id<TAB>genome_path<TAB>batch<TAB>pending
   ```

2. Run the pipeline from the repository root:
   ```bash
   mkdir -p logs/genome_qc
   bash pipeline/01_genome_qc/run_pipeline.sh --dry-run   # preview the batch
   bash pipeline/01_genome_qc/run_pipeline.sh             # submit it
   ```

Dereplication redefines species clusters across the whole catalogue, so stages 2 to 4 are
rerun on everything after a new batch, not just on the new genomes.

---

## Tools and environments

All tools run via conda environments defined in `envs/`.

| Tool | Version | Conda env |
|---|---|---|
| hifiasm | 0.25.0 | `conda activate assembly` |
| Flye | 2.9.5 (2.9.1 for the 23 pilot-stage assemblies) | `conda activate assembly` |
| MetaBAT2, minimap2, samtools | see `envs/assembly.yml` | `conda activate assembly` |
| CheckM2 | 1.0.2 | `conda activate qc` |
| GTDB-Tk | 2.6.1 | `conda activate gtdbtk` |
| BUSCO | 5.8.3 | `conda activate busco` |
| barrnap | 0.9 | `conda activate qc` |
| tRNAscan-SE | 2.0.12 | `conda activate qc` |
| dRep | 3.6.2 | `conda activate drep` |
| IQ-TREE | 3.0.1 | `conda activate phylogeny` |
| PGGB (wfmash 0.14.0, seqwish 0.7.11, smoothxg 0.8.2, odgi 0.9.2, vg 1.63.1) | 0.7.2 | `conda activate pggb` |
| Kraken2 | 2.1.3 | `conda activate kraken2` |
| minimap2, samtools (with wgsim) | 2.28, 1.22.1 | `conda activate mapping` |
| Delly, bcftools | 2.6.0, 1.24 | `conda activate delly` |
| vg (read mapping and variant calling on the graphs) | 1.76.1 | static binary `validation/pangenome/tools/vg` |
| rdflib | 7.6.0 | `conda activate kg` |
| Apache Jena ShEx, ROBOT (ELK) | 4.10, 1.9.10 | Java 17+, see `kg/validation/README.md` |

Database and reads locations are set in `config.sh`.

---

## Utilities

Helpers in `pipeline/utils/`, run from the repository root with the Python 3 standard library.

| Script | Description |
|---|---|
| `gtdb_to_ncbi_organism.py` | Converts GTDB taxonomy strings to NCBI organism names and taxids by majority vote, suffix stripping and a genus then family fallback. Needs `resources/gtdb_mappings/bac120_metadata.tsv` (GTDB r226). Run as `python3 pipeline/utils/gtdb_to_ncbi_organism.py <input.tsv> <gtdb_column> [output.tsv]`, or import `GtdbToNcbi`. |
| `generate_enrichment_metadata.py` | Record of how `data/metadata/metadata_enrichments.tsv` (123 enrichment BioSamples) was built from `culture_conditions.tsv` and `env_samples.tsv`. The first input is no longer in the repository, so the script cannot be rerun as it stands; its output is tracked. |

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
| PGGB 0.7.2 | Garrison et al. 2024, *Nature Methods* 21:2008 |
| IQ-TREE 3 | Wong et al. 2026, *Molecular Biology and Evolution* msag117 |
| Kraken2 | Wood et al. 2019, *Genome Biology* 20:257 |
| Bracken | Lu et al. 2017, *PeerJ Computer Science* 3:e104 |

---

*RAK-PR — Bio-Ontology Research Group — KAUST — 2026*

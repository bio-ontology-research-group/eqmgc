# Pangenome graph construction — PGGB per dRep species cluster

Builds one pangenome graph per qualifying dRep species cluster (≥3 members) using
[PGGB](https://github.com/pangenome/pggb) (PanGenome Graph Builder). Each cluster
holds genomes at ≥95% ANI, which is within PGGB's intended regime
(within-species or close-to-within-species).

## Why this scope

- **Per species cluster only.** PGGB's alignment step (wfmash) is designed for
  within-species ANI (≥90%). Beyond that, wfmash drops most pairs and the
  resulting graph fragments. Genus-level pangenomes need a different tool
  (minigraph-cactus or gene-presence approaches).
- **≥3 members.** Singletons have no pangenome; 2-member graphs are trivial
  alignments. 61 of 171 dRep clusters qualify, covering 585 of 722 catalogue
  genomes.

## Pipeline

| Step | Script | Output |
|---|---|---|
| 1 | `01_select_clusters.py` | `results/pangenome/cluster_index.tsv` (all 171) + `qualifying_clusters.tsv` (61) |
| 2 | `02_prepare_fastas.py` | `results/pangenome/inputs/<SC_NNN>/<SC_NNN>.fa.gz` (PanSN-renamed bundle) + `members.tsv` |
| 3 | `03_sbatch_pggb.sh` | `results/pangenome/graphs/<SC_NNN>/*.smooth.final.gfa` |
| 4 | `04_collect_stats.py` | `results/pangenome/graph_stats.tsv` |
| 5 | `05_stage_for_deposit.py` | `results/pangenome/release/` (Zenodo-ready layout, canonical `SC_NNN.*` filenames) |
| 6 | `06_recall_vcf.sh` | VCFs against the current representative on an existing graph (`vg deconstruct`, vcfbub, vcfwave, as PGGB's `-V` block); only when a dRep rerun changed representatives and the graphs are kept |

## How to run

```bash
cd "$BASE_DIR"   # repo root (config.sh)

# 1. Build the cluster index
python pipeline/04_pangenome/01_select_clusters.py

# 2. Build per-cluster bundled FASTAs (PanSN-named)
python pipeline/04_pangenome/02_prepare_fastas.py

# 3. Submit the PGGB array job (61 tasks)
sbatch pipeline/04_pangenome/03_sbatch_pggb.sh

# 4. After all tasks finish, collect stats
python pipeline/04_pangenome/04_collect_stats.py

# 5. Stage canonical-named copies for the Zenodo deposit
python pipeline/04_pangenome/05_stage_for_deposit.py

# 6. Only after a dRep rerun that changed representatives, graphs kept: VCFs against the new
#    representative (the cluster index keeps its ids with PRIOR_CLUSTER_INDEX=<earlier cluster_index.tsv>
#    in step 1); then steps 4 and 5 again
sbatch pipeline/04_pangenome/06_recall_vcf.sh
```

## PanSN naming convention

Every contig in the per-cluster bundle is renamed to:

```
{genome_id}#1#{original_contig_name}
```

- `genome_id` — canonical id from `catalogue.tsv` (e.g., `CO-7`, `C-1.1`)
- `1` — haplotype id (bacteria are haploid)
- `original_contig_name` — unchanged from the source FASTA

PGGB expects this format for path-aware operations and consumes it directly
when given `-i bundle.fa.gz` (no extra `--pansn` flag needed).

The representative genome (from dRep `Wdb.csv`) is placed first in each bundle. PGGB is
reference-free (all-versus-all alignment of the members), so input order only sets node numbering
and the layout; the VCFs are called against the representative path by name (`-V <rep>:50`, or
`06_recall_vcf.sh` when the representative changes after the graphs were built).

## PGGB parameters (in step 03)

| Flag | Value | Rationale |
|---|---|---|
| `-n` | cluster size | required by smoothxg; per-task computed |
| `-p` | 90 | wfmash percent identity. Fits ~95% ANI bacterial clusters |
| `-s` | 5000 | wfmash minimum segment length (default) |
| `-k` | 23 | seqwish minimum k-mer filter (default) |
| `-t` | 16 | threads per task (matches SBATCH cpus-per-task) |
| `-V` | `<rep>:50` | emit the bubble VCF and the decomposed VCF (alleles ≤ 50 bp) against the representative path |

## SLURM allocation

Single array job, one task per qualifying cluster:

- `--cpus-per-task=16`
- `--mem=96G`
- `--time=24:00:00`
- `--array=1-61`

Sized for the typical qualifying cluster (median 6 members, mean ~9.6).
**The largest cluster (84 members) may need more.** If its task times out or
OOMs, resubmit it solo with bigger allocation. Find its `SC_NNN`:

```bash
awk -F'\t' 'NR>1 && $4 >= 30 {print}' results/pangenome/qualifying_clusters.tsv
sbatch --array=N --mem=192G --time=48:00:00 pipeline/04_pangenome/03_sbatch_pggb.sh
```

## Outputs (per cluster)

PGGB writes several files into `results/pangenome/graphs/<SC_NNN>/`. The
load-bearing ones are:

| File | What |
|---|---|
| `*.smooth.final.gfa` | the final smoothed pangenome graph (GFA v1) — the data record |
| `*.smooth.final.og` | same graph in odgi binary format (fast queries) |
| `*.smooth.final.vcf` | variants called against the reference genome |
| `*.smooth.final.draw.png` | linear visualization |
| `*.stats.tsv` | odgi stats output |

## What goes into the paper

- Methods §2.6 describes the construction (this pipeline; PGGB version,
  parameters, inclusion threshold).
- Data Records, Pangenome graph subsection, describes the deposit (`graphs.tar`,
  `vcf.tar`, `viz.tar.gz`, one `pggb_params.yml`, `graph_stats.tsv`, `cluster_index.tsv`; Zenodo).
- Technical Validation §4 can include the graph-stats distribution (nodes /
  edges / total length per cluster, summarised across the 61).

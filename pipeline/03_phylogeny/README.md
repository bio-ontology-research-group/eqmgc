# Phylogeny of the representative genomes

GTDB-Tk aligns the dRep representatives to the bac120 marker set, IQ-TREE builds the tree
from that alignment, and a script writes the iTOL annotation tracks used for Figure 1.
Run from the repo root, after `pipeline/02_dereplication/`.

## Inputs

- `results/drep/dereplicated_genomes/*.fa`
- GTDB-Tk release 226 database (`GTDBTK_DB` in `config.sh`)
- `catalogue.tsv`, `results/drep/data_tables/{Cdb,Wdb}.csv`, `data/metadata/metadata_*.tsv` (annotations)

## Commands

```bash
mkdir -p logs/phylogeny
sbatch pipeline/03_phylogeny/01_gtdbtk_reps.sh                  # 32 CPU, 200 GB
sbatch pipeline/03_phylogeny/02_iqtree.sh                       # after 01; 32 CPU, 64 GB
python3 pipeline/03_phylogeny/03_generate_itol_annotations.py   # after 02
```

Each `.sh` also runs as `bash <script>` without SLURM.

## Versions

`envs/gtdbtk.yml`: GTDB-Tk 2.6.1 (release 226). `envs/phylogeny.yml`: IQ-TREE 3.0.1,
model LG+G+F, 1000 ultrafast bootstrap replicates.

## Outputs

| path | content |
|---|---|
| `results/phylogeny/gtdbtk/align/gtdbtk.bac120.user_msa.fasta.gz` | concatenated marker alignment |
| `results/phylogeny/iqtree/eqmgc_reps.treefile` (`.nwk` copy) | maximum-likelihood tree |
| `results/phylogeny/iqtree/0[1-4]_itol_*.txt` | iTOL tracks: phylum, class, cultivation/novelty symbols, pangenome status |

#!/bin/bash
#SBATCH --job-name=iqtree_eqmgc
#SBATCH --output=logs/iqtree_%j.out
#SBATCH --error=logs/iqtree_%j.err
#SBATCH --time=24:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --partition=batch

# BASE_DIR is set via config.sh — source it before submitting jobs
MSA="${BASE_DIR}/results/phylogeny/gtdbtk/align/gtdbtk.bac120.user_msa.fasta.gz"
OUT_DIR="${BASE_DIR}/results/phylogeny/iqtree"

mkdir -p "${OUT_DIR}"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate phylogeny

# Decompress MSA for IQ-TREE
gunzip -c "${MSA}" > "${OUT_DIR}/user_msa.fasta"

# Run IQ-TREE2:
#   -m LG+G+F  — standard AA model for concatenated marker gene MSAs
#   -B 1000    — ultrafast bootstrap (1000 replicates)
#   -T AUTO    — auto-detect threads
#   --prefix   — output prefix
iqtree3 \
    -s "${OUT_DIR}/user_msa.fasta" \
    -m LG+G+F \
    -B 1000 \
    -T AUTO \
    --prefix "${OUT_DIR}/eqmgc_167reps" \
    --redo

echo ""
echo "Tree: ${OUT_DIR}/eqmgc_167reps.treefile"
echo "Upload to iTOL or open in FigTree"

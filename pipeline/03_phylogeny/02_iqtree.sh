#!/bin/bash
#SBATCH --job-name=iqtree_rakpr
#SBATCH --output=logs/phylogeny/iqtree_%j.out
#SBATCH --error=logs/phylogeny/iqtree_%j.err
#SBATCH --time=24:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --partition=batch

# Usage:
#   mkdir -p logs/phylogeny
#   sbatch pipeline/03_phylogeny/02_iqtree.sh
#   bash   pipeline/03_phylogeny/02_iqtree.sh

source "${BASE_DIR:-.}/config.sh"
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
    --prefix "${OUT_DIR}/eqmgc_reps" \
    --redo

cp "${OUT_DIR}/eqmgc_reps.treefile" "${OUT_DIR}/eqmgc_reps.nwk"

echo ""
echo "Tree: ${OUT_DIR}/eqmgc_reps.treefile"
echo "iTOL: ${OUT_DIR}/eqmgc_reps.nwk"
echo "Next: python3 ${BASE_DIR}/pipeline/03_phylogeny/03_generate_itol_annotations.py"

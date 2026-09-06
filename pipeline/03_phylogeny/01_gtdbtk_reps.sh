#!/bin/bash
#SBATCH --job-name=gtdbtk_reps
#SBATCH --output=logs/phylogeny/gtdbtk_reps_%j.out
#SBATCH --error=logs/phylogeny/gtdbtk_reps_%j.err
#SBATCH --time=12:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=200G
#SBATCH --partition=batch

# Run GTDB-Tk on dRep representative genomes to produce the MSA for IQ-TREE.
# Run after 02_dereplication/01_drep.sh completes.
#
# Usage:
#   mkdir -p logs/phylogeny
#   sbatch pipeline/03_phylogeny/01_gtdbtk_reps.sh
#   bash   pipeline/03_phylogeny/01_gtdbtk_reps.sh

source "${BASE_DIR:-.}/config.sh"
REPS_DIR="${BASE_DIR}/results/drep/dereplicated_genomes"
OUT_DIR="${BASE_DIR}/results/phylogeny/gtdbtk"
THREADS="${SLURM_CPUS_PER_TASK:-32}"

mkdir -p "${OUT_DIR}" "${BASE_DIR}/logs"

N=$(ls "${REPS_DIR}"/*.fa 2>/dev/null | wc -l)

echo "========================================"
echo "GTDB-Tk on dRep representatives"
echo "Input:   ${REPS_DIR}"
echo "Genomes: ${N}"
echo "Output:  ${OUT_DIR}"
echo "Started: $(date)"
echo "========================================"

if [ "${N}" -eq 0 ]; then
    echo "ERROR: No .fa files found in ${REPS_DIR}"
    echo "Has dRep completed? Check results/drep/"
    exit 1
fi

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate gtdbtk

export GTDBTK_DATA_PATH="${GTDBTK_DB}"

gtdbtk classify_wf \
    --genome_dir "${REPS_DIR}" \
    --out_dir "${OUT_DIR}" \
    --extension fa \
    --cpus ${THREADS} \
    --pplacer_cpus 8 \
    --skip_ani_screen

echo ""
echo "GTDB-Tk complete: $(date)"
echo "MSA: ${OUT_DIR}/align/gtdbtk.bac120.user_msa.fasta.gz"
echo "Next: sbatch pipeline/03_phylogeny/02_iqtree.sh"

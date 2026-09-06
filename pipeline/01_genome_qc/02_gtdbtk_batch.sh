#!/bin/bash
#SBATCH --job-name=gtdbtk_batch
#SBATCH --time=48:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=400G
#SBATCH --partition=batch

# GTDB-Tk taxonomic classification — batch mode (all genomes at once)
# Usage:
#   sbatch 02_gtdbtk_batch.sh <batch_dir>
#   bash   02_gtdbtk_batch.sh <batch_dir>

if [ -z "$1" ]; then
    echo "ERROR: batch_dir not provided"
    echo "Usage: sbatch $0 <batch_dir>"
    exit 1
fi

BATCH_DIR="$1"
STAGING="${BATCH_DIR}/staging"
OUT_DIR="${BATCH_DIR}/gtdbtk"
source "${BASE_DIR:-.}/config.sh"
LOGS="${BASE_DIR}/logs/genome_qc"
JOB="${SLURM_JOB_ID:-local}"
THREADS="${SLURM_CPUS_PER_TASK:-32}"

mkdir -p "${OUT_DIR}" "${LOGS}"

exec > "${LOGS}/gtdbtk_batch_${JOB}.out" 2>&1

N=$(ls "${STAGING}"/*.fa | wc -l)

echo "========================================"
echo "GTDB-Tk Taxonomic Classification (batch)"
echo "Staging: ${STAGING}"
echo "Genomes: ${N}"
echo "Started: $(date)"
echo "========================================"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate gtdbtk

export GTDBTK_DATA_PATH="${GTDBTK_DB}"

gtdbtk classify_wf \
    --genome_dir "${STAGING}" \
    --out_dir "${OUT_DIR}" \
    --extension fa \
    --cpus ${THREADS} \
    --pplacer_cpus 8 \
    --skip_ani_screen

echo ""
echo "GTDB-Tk Complete: $(date)"
echo "Results: ${OUT_DIR}/"

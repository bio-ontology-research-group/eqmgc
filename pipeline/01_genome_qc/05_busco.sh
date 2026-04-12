#!/bin/bash
#SBATCH --job-name=busco
#SBATCH --time=6:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --partition=batch

# BUSCO analysis — one genome per call (run as SLURM array from run_pipeline.sh)
# Usage: bash 05_busco.sh <genome_id> <batch_dir>

if [ -z "$1" ] || [ -z "$2" ]; then
    echo "ERROR: Missing arguments"
    echo "Usage: bash $0 <genome_id> <batch_dir>"
    exit 1
fi

GENOME_ID="$1"
BATCH_DIR="$2"
ASSEMBLY="${BATCH_DIR}/staging/${GENOME_ID}.fa"
MAPPING_FILE="${BATCH_DIR}/lineage_mapping.tsv"
# BASE_DIR is set via config.sh — source it before submitting jobs
BUSCO_DIR="${BASE_DIR}/results/qc/${GENOME_ID}/busco"
BUSCO_DOWNLOADS="${BASE_DIR}/resources"
LOGS="${BASE_DIR}/logs"

mkdir -p "${BUSCO_DIR}" "${LOGS}"

exec > "${LOGS}/busco_${GENOME_ID}_${SLURM_JOB_ID}.out" 2>&1

if [ ! -f "${ASSEMBLY}" ]; then
    echo "ERROR: Assembly not found: ${ASSEMBLY}"
    exit 1
fi

# Look up BUSCO lineage from batch mapping
LINEAGE=$(awk -F'\t' -v g="${GENOME_ID}" 'NR>1 && $1==g {print $3; exit}' "${MAPPING_FILE}")

if [ -z "${LINEAGE}" ]; then
    echo "WARNING: No lineage found for ${GENOME_ID} — using bacteria_odb12 fallback"
    LINEAGE="bacteria_odb12"
fi

echo "========================================"
echo "BUSCO Analysis"
echo "Genome:  ${GENOME_ID}"
echo "Lineage: ${LINEAGE}"
echo "Started: $(date)"
echo "========================================"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate busco

busco \
    -i "${ASSEMBLY}" \
    -o "${GENOME_ID}_busco" \
    --out_path "${BUSCO_DIR}" \
    -m genome \
    -l "${LINEAGE}" \
    -c ${SLURM_CPUS_PER_TASK} \
    --download_path "${BUSCO_DOWNLOADS}" \
    --offline \
    -f

echo ""
echo "BUSCO Complete: $(date)"

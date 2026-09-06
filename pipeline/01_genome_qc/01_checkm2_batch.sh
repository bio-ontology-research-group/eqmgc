#!/bin/bash
#SBATCH --job-name=checkm2_batch
#SBATCH --time=24:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=24
#SBATCH --mem=100G
#SBATCH --partition=batch

# CheckM2 quality assessment — batch mode (all genomes at once)
# Usage:
#   sbatch 01_checkm2_batch.sh <batch_dir>
#   bash   01_checkm2_batch.sh <batch_dir>

if [ -z "$1" ]; then
    echo "ERROR: batch_dir not provided"
    echo "Usage: sbatch $0 <batch_dir>"
    exit 1
fi

BATCH_DIR="$1"
STAGING="${BATCH_DIR}/staging"
OUT_DIR="${BATCH_DIR}/checkm2"
source "${BASE_DIR:-.}/config.sh"
LOGS="${BASE_DIR}/logs/genome_qc"
JOB="${SLURM_JOB_ID:-local}"
THREADS="${SLURM_CPUS_PER_TASK:-24}"

mkdir -p "${OUT_DIR}" "${LOGS}"

exec > "${LOGS}/checkm2_batch_${JOB}.out" 2>&1

N=$(ls "${STAGING}"/*.fa | wc -l)

echo "========================================"
echo "CheckM2 Quality Assessment (batch)"
echo "Staging: ${STAGING}"
echo "Genomes: ${N}"
echo "Started: $(date)"
echo "========================================"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate qc

checkm2 predict \
    --threads ${THREADS} \
    --input "${STAGING}" \
    --output-directory "${OUT_DIR}" \
    -x fa \
    --force

echo ""
echo "Finished: $(date)"
echo "Results: ${OUT_DIR}/quality_report.tsv"

if [ -f "${OUT_DIR}/quality_report.tsv" ]; then
    awk -F'\t' 'NR>1 {
        if ($2 >= 90 && $3 <= 5) hq++
        else if ($2 >= 50 && $3 <= 10) mq++
        else lq++; total++
    }
    END {
        print "HQ: " hq+0 "/" total+0
        print "MQ: " mq+0 "/" total+0
        print "LQ: " lq+0 "/" total+0
    }' "${OUT_DIR}/quality_report.tsv"
fi

#!/bin/bash
#SBATCH --job-name=split_ref
#SBATCH --output=logs/kraken2/09_sbatch_split_%A_%a.out
#SBATCH --error=logs/kraken2/09_sbatch_split_%A_%a.err
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=01:30:00

# Run order: 08_split_refinement.py per sample, launched by this array; then
# 10_collect_split.py; then 11_finalize_breakdown.py.
#
# Usage:
#   mkdir -p logs/kraken2
#   sbatch --array=1-$(wc -l < validation/kraken2/test_550.txt) validation/kraken2/09_sbatch_split.sh
#   bash validation/kraken2/09_sbatch_split.sh <index>

source "${BASE_DIR:-.}/config.sh"

TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 09_sbatch_split.sh <index>}}"

SAMPLES_FILE="${BASE_DIR}/validation/kraken2/test_550.txt"
mapfile -t SAMPLES < "${SAMPLES_FILE}"
TOTAL=${#SAMPLES[@]}
echo "Total samples: ${TOTAL}"

if [ "${TASK}" -gt "${TOTAL}" ]; then
    echo "Task ID ${TASK} exceeds sample count ${TOTAL} — skipping"
    exit 0
fi

SAMPLE="${SAMPLES[$((TASK - 1))]}"
echo "Processing sample: ${SAMPLE}"

python3 "${BASE_DIR}/validation/kraken2/08_split_refinement.py" "${SAMPLE}"

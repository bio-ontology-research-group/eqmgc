#!/bin/bash
#SBATCH --job-name=merge_kr2
#SBATCH --output=logs/kraken2/04_merge_%A_%a.out
#SBATCH --error=logs/kraken2/04_merge_%A_%a.err
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=01:00:00

# Per-read merge of GTDB + EQ Kraken2 classifications.
# Each array task processes one sample.
#
# Submit:
#   NSAMPLES=$(comm -12 \
#     <(ls ${BASE_DIR}/results/validation/01_gtdb/*.kraken2.output | xargs -n1 basename | sed 's/.kraken2.output//' | sort) \
#     <(ls ${BASE_DIR}/results/validation/02_eq/*.kraken2.output   | xargs -n1 basename | sed 's/.kraken2.output//' | sort) | wc -l)
#   sbatch --array=1-${NSAMPLES} validation/kraken2/04_merge_perread.sh
#
# After all tasks complete, run:
#   python3 validation/kraken2/05_collect_summary.py

# BASE_DIR is set via config.sh — source it before submitting jobs
GTDB_OUT_DIR="${BASE_DIR}/results/validation/01_gtdb"
EQ_OUT_DIR="${BASE_DIR}/results/validation/02_eq"

# Build sorted list of samples present in both directories
mapfile -t SAMPLES < <(comm -12 \
    <(ls "${GTDB_OUT_DIR}"/*.kraken2.output | xargs -n1 basename | sed 's/\.kraken2\.output//' | sort) \
    <(ls "${EQ_OUT_DIR}"/*.kraken2.output   | xargs -n1 basename | sed 's/\.kraken2\.output//' | sort))

TOTAL=${#SAMPLES[@]}
echo "Total matched samples: ${TOTAL}"

if [ "${SLURM_ARRAY_TASK_ID}" -gt "${TOTAL}" ]; then
    echo "Task ID ${SLURM_ARRAY_TASK_ID} exceeds sample count ${TOTAL} — skipping"
    exit 0
fi

SAMPLE="${SAMPLES[$((SLURM_ARRAY_TASK_ID - 1))]}"
echo "Processing sample: ${SAMPLE}"

python3 "${BASE_DIR}/validation/kraken2/04_merge_perread.py" "${SAMPLE}"

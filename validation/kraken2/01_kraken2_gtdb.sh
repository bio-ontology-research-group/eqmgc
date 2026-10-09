#!/bin/bash
#SBATCH --job-name=kr2_gtdb
#SBATCH --array=1-551
#SBATCH --output=logs/kraken2/01_kraken2_gtdb_%A_%a.out
#SBATCH --error=logs/kraken2/01_kraken2_gtdb_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=700G
#SBATCH --time=02:00:00

# Kraken2 classification of all soil WGS samples against GTDB r226
# Baseline: "what the world knows"
# Saves per-read output (gzipped) for downstream per-read merge with EQ DB (04_merge_perread.py)
#
# hash.k2d is 645GB — loaded fully into RAM for fast classification.
#
# Usage:
#   sbatch validation/kraken2/01_kraken2_gtdb.sh
#   bash validation/kraken2/01_kraken2_gtdb.sh <index>

source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kraken2

TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 01_kraken2_gtdb.sh <index>}}"
THREADS="${SLURM_CPUS_PER_TASK:-16}"

KRAKEN_DB="${KRAKEN2_DB}"
OUT_DIR="${BASE_DIR}/results/validation/kraken2/01_gtdb"

mkdir -p ${OUT_DIR} ${BASE_DIR}/logs/kraken2

# Get sample paths from the library list (line number = array task ID)
ID=$(sed -n "${TASK}p" "$BASE_DIR/validation/kraken2/cohort_551.txt")
R1="$READS_DIR/${ID}_R1.fastq.gz"
R2="$READS_DIR/${ID}_R2.fastq.gz"
SAMPLE="$ID"

echo "=== Sample ${TASK}: ${SAMPLE} ==="
echo "R1: ${R1}"
echo "R2: ${R2}"

if [ ! -f "${R1}" ] || [ ! -f "${R2}" ]; then
    echo "ERROR: Input files not found"
    exit 1
fi

if [ -f "${OUT_DIR}/${SAMPLE}.kraken2.output.gz" ] && [ -f "${OUT_DIR}/${SAMPLE}.kraken2.report" ]; then
    echo "Already done — skipping"
    exit 0
fi

# Per-read output streamed from stdout and kept as classification flag, read id and taxid (columns 1-3),
# gzipped: the k-mer column is not read downstream (04_merge_perread.py, 08_split_refinement.py use the
# taxid) and is ten times the size; no plain per-read file is written (over 100 GB for the deepest library).
set -o pipefail
kraken2 \
    --db ${KRAKEN_DB} \
    --paired ${R1} ${R2} \
    --threads ${THREADS} \
    --gzip-compressed \
    --report ${OUT_DIR}/${SAMPLE}.kraken2.report \
    | cut -f1-3 | gzip > ${OUT_DIR}/${SAMPLE}.kraken2.output.gz.tmp \
    && mv ${OUT_DIR}/${SAMPLE}.kraken2.output.gz.tmp ${OUT_DIR}/${SAMPLE}.kraken2.output.gz \
    || { echo "ERROR: classification failed for ${SAMPLE}"; exit 1; }
echo "Classification complete for ${SAMPLE}"
echo "Report: ${OUT_DIR}/${SAMPLE}.kraken2.report"

head -3 ${OUT_DIR}/${SAMPLE}.kraken2.report

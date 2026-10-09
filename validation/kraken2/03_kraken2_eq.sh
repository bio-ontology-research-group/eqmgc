#!/bin/bash
#SBATCH --job-name=kr2_eq
#SBATCH --array=1-551
#SBATCH --output=logs/kraken2/03_kraken2_eq_%A_%a.out
#SBATCH --error=logs/kraken2/03_kraken2_eq_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=01:00:00

# Classify ALL reads against the custom EQ database (1.2GB — fits in 8G RAM).
# Produces per-read output (--output, gzipped) for downstream per-read merging with
# the GTDB results (from 01 log files).
#
# The merge script (04_merge_perread.py) will compare per-read classifications
# from GTDB vs custom DB and take the deeper (more specific) taxid for each read.
#
# Depends on: 02_build_eq_db.sh
#
# Usage:
#   sbatch validation/kraken2/03_kraken2_eq.sh
#   bash validation/kraken2/03_kraken2_eq.sh <index>

source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kraken2

TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 03_kraken2_eq.sh <index>}}"
THREADS="${SLURM_CPUS_PER_TASK:-16}"

EQ_DB="${BASE_DIR}/results/validation/kraken2/custom_db"
OUT_DIR="${BASE_DIR}/results/validation/kraken2/02_eq"

mkdir -p ${OUT_DIR}

# Get sample paths from the library list
ID=$(sed -n "${TASK}p" "$BASE_DIR/validation/kraken2/cohort_551.txt")
R1="$READS_DIR/${ID}_R1.fastq.gz"
R2="$READS_DIR/${ID}_R2.fastq.gz"
SAMPLE="$ID"

echo "=== Sample ${TASK}: ${SAMPLE} ==="

if [ ! -f "${R1}" ] || [ ! -f "${R2}" ]; then
    echo "ERROR: Input files not found"
    exit 1
fi

if [ -f "${OUT_DIR}/${SAMPLE}.kraken2.output.gz" ] && [ -f "${OUT_DIR}/${SAMPLE}.kraken2.report" ]; then
    echo "Already done — skipping"
    exit 0
fi

if [ ! -f "${EQ_DB}/hash.k2d" ]; then
    echo "ERROR: Custom EQ DB not found at ${EQ_DB}"
    exit 1
fi

# Classify all reads — save per-read output AND report
# Per-read output streamed from stdout and kept as classification flag, read id and taxid (columns 1-3),
# gzipped: the k-mer column is not read downstream (04_merge_perread.py, 08_split_refinement.py use the
# taxid) and is ten times the size; no plain per-read file is written (over 100 GB for the deepest library).
set -o pipefail
kraken2 \
    --db ${EQ_DB} \
    --paired ${R1} ${R2} \
    --threads ${THREADS} \
    --gzip-compressed \
    --report ${OUT_DIR}/${SAMPLE}.kraken2.report \
    | cut -f1-3 | gzip > ${OUT_DIR}/${SAMPLE}.kraken2.output.gz.tmp \
    && mv ${OUT_DIR}/${SAMPLE}.kraken2.output.gz.tmp ${OUT_DIR}/${SAMPLE}.kraken2.output.gz \
    || { echo "ERROR: classification failed for ${SAMPLE}"; exit 1; }
echo "Classification complete for ${SAMPLE}"
head -3 ${OUT_DIR}/${SAMPLE}.kraken2.report

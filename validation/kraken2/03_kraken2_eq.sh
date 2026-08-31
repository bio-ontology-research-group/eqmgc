#!/bin/bash
#SBATCH --job-name=kr2_eq
#SBATCH --array=1-554
#SBATCH --output=logs/kraken2/03_kraken2_eq_%A_%a.out
#SBATCH --error=logs/kraken2/03_kraken2_eq_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=8G
#SBATCH --time=01:00:00

# Classify ALL reads against the custom EQ database (1.2GB — fits in 8G RAM).
# Produces per-read output (--output) for downstream per-read merging with
# the GTDB results (from 01 log files).
#
# The merge script (04_merge_perread.py) will compare per-read classifications
# from GTDB vs custom DB and take the deeper (more specific) taxid for each read.
#
# Depends on: 02_build_eq_db.sh

module load kraken2/2.1.3/gnu-12.2.0

# BASE_DIR is set via config.sh — source it before submitting jobs
EQ_DB="${BASE_DIR}/results/validation/custom_db"
OUT_DIR="${BASE_DIR}/results/validation/02_eq"

mkdir -p ${OUT_DIR}

# Get sample paths
R1=$(sed -n "${SLURM_ARRAY_TASK_ID}p" ${BASE_DIR}/validation/kraken2/r1_list.txt)
R2=$(sed -n "${SLURM_ARRAY_TASK_ID}p" ${BASE_DIR}/validation/kraken2/r2_list.txt)
SAMPLE=$(basename ${R1} _R1.fastq.gz)

echo "=== Sample ${SLURM_ARRAY_TASK_ID}: ${SAMPLE} ==="

if [ ! -f "${R1}" ] || [ ! -f "${R2}" ]; then
    echo "ERROR: Input files not found"
    exit 1
fi

if [ ! -f "${EQ_DB}/hash.k2d" ]; then
    echo "ERROR: Custom EQ DB not found at ${EQ_DB}"
    exit 1
fi

# Classify all reads — save per-read output AND report
kraken2 \
    --db ${EQ_DB} \
    --paired ${R1} ${R2} \
    --threads ${SLURM_CPUS_PER_TASK} \
    --gzip-compressed \
    --output ${OUT_DIR}/${SAMPLE}.kraken2.output \
    --report ${OUT_DIR}/${SAMPLE}.kraken2.report

echo "Classification complete for ${SAMPLE}"
head -3 ${OUT_DIR}/${SAMPLE}.kraken2.report

#!/bin/bash
#SBATCH --job-name=rrna_trna
#SBATCH --time=4:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --partition=batch

# rRNA and tRNA detection — one genome per call (run as SLURM array from run_pipeline.sh)
# Usage:
#   sbatch 06_rrna_trna.sh <genome_id> <batch_dir>
#   bash   06_rrna_trna.sh <genome_id> <batch_dir>

if [ -z "$1" ] || [ -z "$2" ]; then
    echo "ERROR: Missing arguments"
    echo "Usage: bash $0 <genome_id> <batch_dir>"
    exit 1
fi

GENOME_ID="$1"
BATCH_DIR="$2"
ASSEMBLY="${BATCH_DIR}/staging/${GENOME_ID}.fa"
MAPPING_FILE="${BATCH_DIR}/lineage_mapping.tsv"
source "${BASE_DIR:-.}/config.sh"
QC_DIR="${BASE_DIR}/results/qc/${GENOME_ID}"
RRNA_DIR="${QC_DIR}/rrna"
TRNA_DIR="${QC_DIR}/trna"
LOGS="${BASE_DIR}/logs/genome_qc"
JOB="${SLURM_JOB_ID:-local}"
THREADS="${SLURM_CPUS_PER_TASK:-8}"

mkdir -p "${RRNA_DIR}" "${TRNA_DIR}" "${LOGS}"

exec > "${LOGS}/rrna_trna_${GENOME_ID}_${JOB}.out" 2>&1

if [ ! -f "${ASSEMBLY}" ]; then
    echo "ERROR: Assembly not found: ${ASSEMBLY}"
    exit 1
fi

# Determine kingdom from taxonomy in batch lineage mapping
TAXONOMY=$(awk -F'\t' -v g="${GENOME_ID}" 'NR>1 && $1==g {print $2; exit}' "${MAPPING_FILE}")
if echo "${TAXONOMY}" | grep -q "d__Archaea"; then
    KINGDOM="arc"
    TRNA_MODE="-A"
else
    KINGDOM="bac"
    TRNA_MODE="-B"
fi

echo "========================================"
echo "rRNA and tRNA Detection"
echo "Genome:  ${GENOME_ID}"
echo "Kingdom: ${KINGDOM}"
echo "Started: $(date)"
echo "========================================"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate qc

# ── Phase 1: barrnap — rRNA detection ────────────────────────────────────────
echo ""
echo "=== Phase 1: barrnap (rRNA) ==="

barrnap \
    --kingdom ${KINGDOM} \
    --threads ${THREADS} \
    --outseq "${RRNA_DIR}/${GENOME_ID}_rrna.fa" \
    "${ASSEMBLY}" > "${RRNA_DIR}/${GENOME_ID}_rrna.gff"

HAS_16S=$(grep -c "Name=16S_rRNA" "${RRNA_DIR}/${GENOME_ID}_rrna.gff" || true)
HAS_23S=$(grep -c "Name=23S_rRNA" "${RRNA_DIR}/${GENOME_ID}_rrna.gff" || true)
HAS_5S=$( grep -c "Name=5S_rRNA"  "${RRNA_DIR}/${GENOME_ID}_rrna.gff" || true)
echo "${GENOME_ID}: 16S:${HAS_16S} 23S:${HAS_23S} 5S:${HAS_5S}"

# ── Phase 2: tRNAscan-SE — tRNA detection ────────────────────────────────────
echo ""
echo "=== Phase 2: tRNAscan-SE (tRNA) ==="

tRNAscan-SE \
    ${TRNA_MODE} \
    --thread ${THREADS} \
    -o "${TRNA_DIR}/${GENOME_ID}_trna.txt" \
    -m "${TRNA_DIR}/${GENOME_ID}_trna_stats.txt" \
    "${ASSEMBLY}"

N_TRNA=$(awk 'NR > 3 && NF > 0' "${TRNA_DIR}/${GENOME_ID}_trna.txt" | wc -l)
echo "${GENOME_ID}: ${N_TRNA} tRNAs"

echo ""
echo "Finished: $(date)"

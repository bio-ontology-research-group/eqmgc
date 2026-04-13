#!/bin/bash
#SBATCH --job-name=drep
#SBATCH --output=logs/drep_%j.out
#SBATCH --error=logs/drep_%j.err
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=24:00:00
#SBATCH --partition=batch

# Dereplicate all passing genomes in catalogue.tsv at 95% ANI.
# Run manually after each new batch completes — always on the full catalogue
# so new genomes can cluster with existing representatives.
#
# Usage: sbatch 08_drep.sh

# BASE_DIR is set via config.sh — source it before submitting jobs
CATALOGUE="${BASE_DIR}/catalogue.tsv"
OUT_DIR="${BASE_DIR}/results/drep"
GENOME_INFO="/tmp/drep_genome_info_$$.csv"

mkdir -p "${OUT_DIR}" "${BASE_DIR}/logs"

echo "========================================"
echo "dRep Dereplication"
echo "Catalogue: ${CATALOGUE}"
echo "Started:   $(date)"
echo "========================================"

# Build genome_info.csv (dRep format: genome,completeness,contamination)
# Join catalogue.tsv (quality) with inputs.tsv (paths) on genome_id
INPUTS="${BASE_DIR}/inputs.tsv"

echo "genome,completeness,contamination" > "${GENOME_INFO}"
awk -F'\t' '
    NR==FNR { path[$1]=$2; next }
    FNR>1   { if ($1 in path) print path[$1]","$4","$5 }
' "${INPUTS}" "${CATALOGUE}" >> "${GENOME_INFO}"

N_INPUT=$(tail -n +2 "${GENOME_INFO}" | wc -l)
echo "Genomes in catalogue: ${N_INPUT}"

# Collect genome paths from genome_info.csv
mapfile -t GENOME_PATHS < <(tail -n +2 "${GENOME_INFO}" | cut -d',' -f1)

# Verify all files exist
MISSING=0
for fa in "${GENOME_PATHS[@]}"; do
    if [[ ! -f "${fa}" ]]; then
        echo "WARN: missing ${fa}"
        (( MISSING++ )) || true
    fi
done
[[ ${MISSING} -gt 0 ]] && echo "WARNING: ${MISSING} genome files not found"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate drep

dRep dereplicate \
    "${OUT_DIR}" \
    -g "${GENOME_PATHS[@]}" \
    -p ${SLURM_CPUS_PER_TASK} \
    --genomeInfo "${GENOME_INFO}" \
    --ignoreGenomeQuality \
    -sa 0.95 \
    -comp 50 \
    -con 10 \
    --S_algorithm skani

rm -f "${GENOME_INFO}"

echo ""
echo "dRep complete: $(date)"
echo "Representatives: $(ls "${OUT_DIR}/dereplicated_genomes/" 2>/dev/null | wc -l)"
echo "Results: ${OUT_DIR}"

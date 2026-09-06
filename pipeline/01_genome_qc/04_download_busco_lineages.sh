#!/bin/bash
#SBATCH --job-name=download_busco
#SBATCH --time=4:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=4G
#SBATCH --partition=batch

# Download all unique BUSCO lineages needed for the batch — runs once.
# Usage:
#   sbatch 04_download_busco_lineages.sh <batch_dir>
#   bash   04_download_busco_lineages.sh <batch_dir>

if [ -z "$1" ]; then
    echo "ERROR: batch_dir not provided"
    echo "Usage: sbatch $0 <batch_dir>"
    exit 1
fi

BATCH_DIR="$1"
MAPPING_FILE="${BATCH_DIR}/lineage_mapping.tsv"
source "${BASE_DIR:-.}/config.sh"
BUSCO_DOWNLOADS="${BASE_DIR}/resources"
LOGS="${BASE_DIR}/logs/genome_qc"
JOB="${SLURM_JOB_ID:-local}"

mkdir -p "${LOGS}"
exec > "${LOGS}/download_busco_${JOB}.out" 2>&1

if [ ! -f "${MAPPING_FILE}" ]; then
    echo "ERROR: Lineage mapping not found: ${MAPPING_FILE}"
    echo "Run 03_map_taxonomy_to_busco.py first"
    exit 1
fi

echo "========================================"
echo "Downloading BUSCO lineages (batch)"
echo "Mapping: ${MAPPING_FILE}"
echo "========================================"

source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate busco

# Get unique lineages from batch mapping (skip header, column 3)
LINEAGES=($(tail -n +2 "${MAPPING_FILE}" | cut -f3 | sort -u))

echo "Unique lineages to download: ${#LINEAGES[@]}"
echo ""

TMPDIR=$(mktemp -d)
echo ">test" > "${TMPDIR}/test.fa"
echo "ATCG"  >> "${TMPDIR}/test.fa"

for lineage in "${LINEAGES[@]}"; do
    if [ -d "${BUSCO_DOWNLOADS}/lineages/${lineage}" ]; then
        echo "SKIP ${lineage} (already downloaded)"
        continue
    fi
    echo "Downloading: ${lineage}"
    busco -i "${TMPDIR}/test.fa" -o "test_${lineage}" --out_path "${TMPDIR}" \
        -m genome -l "${lineage}" -c 1 --download_path "${BUSCO_DOWNLOADS}" 2>&1 \
        | grep -E "(Download|WARNING|ERROR)" || true
    if [ -d "${BUSCO_DOWNLOADS}/lineages/${lineage}" ]; then
        echo "  OK: ${lineage}"
    else
        echo "  WARN: ${lineage} may not be available, will use bacteria_odb12 fallback"
    fi
done

rm -rf "${TMPDIR}"
echo ""
echo "Download complete: $(date)"

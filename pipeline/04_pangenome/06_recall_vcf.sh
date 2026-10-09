#!/bin/bash
#SBATCH --job-name=recall_vcf
#SBATCH --output=logs/pangenome/recall_vcf_%A_%a.out
#SBATCH --error=logs/pangenome/recall_vcf_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=12:00:00
#SBATCH --array=1-61

# Re-call the per-cluster VCFs against the current representative on an existing PGGB graph.
# PGGB (03_sbatch_pggb.sh, -V "<rep>:50") calls variants once, against the representative at build
# time. When the representative of a cluster changes (a dRep rerun) and the graph is kept, this step
# repeats PGGB's VCF block only: vg deconstruct against the new representative path, then the
# vcfbub / vcfwave decomposition (pop length 50), as pggb v0.7.2 does. The graph is not touched.
# Idempotent: a cluster whose graph directory already holds both VCFs and their bcftools stats for the
# current representative is skipped; a failed task removes its partial outputs.
#
# Usage:  mkdir -p logs/pangenome
#         sbatch pipeline/04_pangenome/06_recall_vcf.sh         # then 04_collect_stats.py, 05_stage_for_deposit.py
#         bash   pipeline/04_pangenome/06_recall_vcf.sh <array_idx>
# Reads:  results/pangenome/qualifying_clusters.tsv  (array_idx, cluster_id, representative_genome_id)
#         results/pangenome/graphs/<SC>/*.smooth.final.gfa
# Writes: results/pangenome/graphs/<SC>/<prefix>.smooth.final.<rep>.vcf (+ .stats)
#         results/pangenome/graphs/<SC>/<prefix>.smooth.final.<rep>.decomposed.vcf (+ .stats)

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate pggb

TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 06_recall_vcf.sh <array_idx>}}"
THREADS="${SLURM_CPUS_PER_TASK:-16}"
POP_LENGTH=50

IDX="${BASE_DIR}/results/pangenome/qualifying_clusters.tsv"
read -r CID REP < <(awk -F'\t' -v i="${TASK}" '$1 == i {print $2, $5}' "${IDX}")
if [ -z "${CID}" ]; then
    echo "ERROR: no cluster at array index ${TASK} in ${IDX}"
    exit 1
fi

DIR="${BASE_DIR}/results/pangenome/graphs/${CID}"
GFA=$(ls "${DIR}"/*.smooth.final.gfa 2>/dev/null | head -1)
if [ -z "${GFA}" ]; then
    echo "ERROR: no smooth.final.gfa in ${DIR}"
    exit 1
fi
PREFIX="${GFA%.gfa}"
VCF="${PREFIX}.${REP}.vcf"
DEC="${PREFIX}.${REP}.decomposed.vcf"

echo "=== ${CID}: representative ${REP} ==="
if [ -s "${VCF}" ] && [ -s "${VCF}.stats" ] && [ -s "${DEC}" ] && [ -s "${DEC}.stats" ]; then
    echo "VCFs for ${REP} already present — skipping"
    exit 0
fi

cd "${DIR}"
TMP="${DIR}/recall_tmp_${REP}"
mkdir -p "${TMP}"
trap 'rm -f "${VCF}" "${VCF}.stats" "${DEC}" "${DEC}.stats"; rm -rf "${TMP}"; echo "FAILED: ${CID} ${REP}"' ERR

# PGGB's VCF block (pggb v0.7.2): deconstruct against the representative path, then decompose.
# vcfbub writes to a file instead of a pipe: vcfwave 1.0.10 reading a pipe exited at once in six clusters.
TEMPDIR="${TMP}" vg deconstruct -P "${REP}" -H "#" -e -a -t "${THREADS}" "${GFA}" > "${VCF}"
bcftools stats "${VCF}" > "${VCF}.stats"

bgzip -c -@ "${THREADS}" "${VCF}" > "${TMP}/raw.vcf.gz"
TEMPDIR="${TMP}" vcfbub -l 0 -a "${POP_LENGTH}" --input "${TMP}/raw.vcf.gz" > "${TMP}/bub.vcf"
TEMPDIR="${TMP}" vcfwave -I 1000 -t "${THREADS}" "${TMP}/bub.vcf" > "${TMP}/wave.vcf"
bcftools sort -T "${TMP}" "${TMP}/wave.vcf" | bcftools annotate -x INFO/TYPE | awk '$5 != "."' > "${DEC}"
bcftools stats "${DEC}" > "${DEC}.stats"
rm -rf "${TMP}"

echo "Wrote ${VCF}"
echo "Wrote ${DEC}"

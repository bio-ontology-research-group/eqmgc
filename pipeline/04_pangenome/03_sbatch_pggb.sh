#!/bin/bash
#SBATCH --job-name=pggb
#SBATCH --output=logs/pangenome/pggb_%A_%a.out
#SBATCH --error=logs/pangenome/pggb_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=96G
#SBATCH --time=24:00:00
#SBATCH --array=1-61
#
# SLURM array job: one task per qualifying species cluster (>=3 members).
# Each task runs PGGB on the pre-built bundled FASTA from step 02 and writes
# the GFA + companion outputs to results/pangenome/graphs/<SC_NNN>/.
#
# Resources: sized for the typical qualifying cluster (median 6 members).
# The largest cluster (SC with 84 members) may need a bigger allocation; if
# this array task times out or OOMs, resubmit that one cluster solo with
# more time/memory. Find its SC id with:
#   awk -F'\t' 'NR>1 && $4 == 84 {print}' results/pangenome/qualifying_clusters.tsv
#
# Usage (from repo root, after running 01 + 02):
#   mkdir -p logs/pangenome
#   sbatch pipeline/04_pangenome/03_sbatch_pggb.sh
#   bash   pipeline/04_pangenome/03_sbatch_pggb.sh <cluster_index>
#
# Re-run a single cluster (e.g., the failed one):
#   sbatch --array=N pipeline/04_pangenome/03_sbatch_pggb.sh

set -euo pipefail

source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate pggb

# On SLURM, the script body is staged under /var/spool/slurmd/, so we cannot
# resolve the repo from BASH_SOURCE. Anchor on the directory from which sbatch
# was submitted (must be the repo root — see "Usage" above).
REPO="${SLURM_SUBMIT_DIR:-$PWD}"
QUAL="$REPO/results/pangenome/qualifying_clusters.tsv"
INPUTS="$REPO/results/pangenome/inputs"
GRAPHS="$REPO/results/pangenome/graphs"
TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 03_sbatch_pggb.sh <cluster_index>}}"
AJOB="${SLURM_ARRAY_JOB_ID:-local}"

mkdir -p "$REPO/results/pangenome/logs"

# ── Resolve this task's cluster from the qualifying list (skip header) ──
LINE=$(awk -v t="$TASK" -F'\t' 'NR>1 && $1==t {print; exit}' "$QUAL")
if [ -z "$LINE" ]; then
    echo "ERROR: no row for array_idx=$TASK in $QUAL" >&2
    exit 1
fi
CID=$(echo "$LINE"     | cut -f2)
N_MEMBERS=$(echo "$LINE" | cut -f4)
REP=$(echo "$LINE"     | cut -f5)

INPUT="$INPUTS/$CID/$CID.fa.gz"
OUTDIR="$GRAPHS/$CID"

if [ ! -s "$INPUT" ]; then
    echo "ERROR: bundle not found: $INPUT (did step 02 run for this cluster?)" >&2
    exit 1
fi
mkdir -p "$OUTDIR"

# ── Ensure the bundle is bgzip-compressed and faidx-indexed ──
# Step 02 wrote standard gzip, which samtools/pggb can't index. We re-pack on
# first run; the .fai + .gzi are reused on retries.
if [ ! -s "${INPUT}.fai" ] || [ ! -s "${INPUT}.gzi" ]; then
    echo "[preflight] re-packing $INPUT with bgzip and indexing"
    bash -c "
        set -e
        zcat '$INPUT' | bgzip -@ ${SLURM_CPUS_PER_TASK:-16} > '${INPUT}.bgz'
        mv '${INPUT}.bgz' '$INPUT'
        samtools faidx '$INPUT'
    "
fi

echo "===================================================================="
echo "PGGB array task $TASK"
echo "Cluster:   $CID  ($N_MEMBERS members)"
echo "Input:     $INPUT"
echo "Output:    $OUTDIR"
echo "Started:   $(date)"
echo "===================================================================="

# ── PGGB invocation ──
# -i input FASTA (PanSN-named bundle)
# -o output directory
# -n number of haplotypes (= cluster size; required by smoothxg)
# -p percent identity threshold for wfmash (90 = good fit for ~95% ANI bacterial clusters)
# -s minimum segment length for wfmash mapping (5000 = default)
# -k filter exact matches shorter than k bp during seqwish (23 = default)
# -t threads
# -D temporary directory (per-task scratch to avoid contention)
TMPDIR_LOCAL="$REPO/results/pangenome/logs/pggb_${AJOB}_${TASK}.tmp"
mkdir -p "$TMPDIR_LOCAL"

pggb \
    -i "$INPUT" \
    -o "$OUTDIR" \
    -n "$N_MEMBERS" \
    -p 90 \
    -s 5000 \
    -k 23 \
    -t "${SLURM_CPUS_PER_TASK:-16}" \
    -D "$TMPDIR_LOCAL" \
    -V "$REP:50"

status=$?
rm -rf "$TMPDIR_LOCAL"

echo "===================================================================="
echo "Finished:  $(date)"
echo "Exit:      $status"
echo "GFA(s) in: $OUTDIR"
echo "===================================================================="
exit $status

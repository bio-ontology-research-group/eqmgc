#!/bin/bash
#SBATCH --job-name=demoA
#SBATCH --output=logs/demoA_%A_%a.out
#SBATCH --error=logs/demoA_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#
# Demo A sbatch array wrapper around 03_demoA_one.sh.
# Task N processes line N (1-based, excluding header) of demoA_holdouts.tsv.
#
# Usage (from the repo root):
#   sbatch --array=1-2   validation/pangenome/03b_sbatch_demoA.sh pilot   # pilot rows only
#   sbatch --array=1-40  validation/pangenome/03b_sbatch_demoA.sh rest    # non-pilot rows
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODE="${1:?pilot|rest}"
export RUN="${RUN:-demoA}"
TSV="results/graph_utility/${RUN}_holdouts.tsv"

if [ "$MODE" = pilot ]; then
    mapfile -t LINES < <(awk -F'\t' '{gsub(/\r$/,"")} NR>1 && $6!=""' "$TSV")
else
    mapfile -t LINES < <(awk -F'\t' '{gsub(/\r$/,"")} NR>1 && $6==""' "$TSV")
fi
LINE="${LINES[$((SLURM_ARRAY_TASK_ID-1))]:?no row for task $SLURM_ARRAY_TASK_ID}"
CLUSTER=$(cut -f1 <<<"$LINE"); REP=$(cut -f3 <<<"$LINE"); HELDOUT=$(cut -f4 <<<"$LINE")

bash validation/pangenome/03_demoA_one.sh "$CLUSTER" "$HELDOUT" "$REP"

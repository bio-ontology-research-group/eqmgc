#!/bin/bash
#SBATCH --job-name=read_recovery
#SBATCH --output=logs/read_recovery/read_recovery_%A_%a.out
#SBATCH --error=logs/read_recovery/read_recovery_%A_%a.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#
# Read-recovery sbatch array driver around 02_recover_one_cluster.sh.
# Task N processes line N (1-based, excluding header) of ${RUN}_holdouts.tsv.
#
# MODE selects which rows the array indexes: "pilot" = the two rows flagged by
# 01_select_holdouts.py under SELECT=median, "rest" = all other rows (under
# SELECT=min no row is flagged, so "rest" is the whole table).
# RUN selects the hold-out table and the output set (default read_recovery).
# ONLY is a comma-separated list of cluster ids; when set, the array indexes
# just those rows, in table order. Use it to re-run a subset without
# rewriting the hold-out table (the table stays the full record).
#
# Usage (from the repo root; mkdir the log dir first — sbatch will not create it):
#   mkdir -p logs/read_recovery
#   sbatch --array=1-49 validation/pangenome/read_recovery/03_sbatch_array.sh rest
#   bash validation/pangenome/read_recovery/03_sbatch_array.sh rest <index>
#   ONLY=SC_047,SC_048 sbatch --array=1-2 \
#          validation/pangenome/read_recovery/03_sbatch_array.sh rest      # subset re-run
# Pass RUN/ONLY as an env prefix, NOT via --export: sbatch splits --export on
# commas, so a comma-separated ONLY would be truncated to its first cluster.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

MODE="${1:?pilot|rest}"
TASK="${SLURM_ARRAY_TASK_ID:-${2:?usage: bash 03_sbatch_array.sh <mode> <index>}}"
export RUN="${RUN:-read_recovery}"
ONLY="${ONLY:-}"
TSV="results/validation/pangenome/${RUN}_holdouts.tsv"

if [ "$MODE" = pilot ]; then
    mapfile -t LINES < <(awk -F'\t' '{gsub(/\r$/,"")} NR>1 && $6!=""' "$TSV")
else
    mapfile -t LINES < <(awk -F'\t' '{gsub(/\r$/,"")} NR>1 && $6==""' "$TSV")
fi
if [ -n "$ONLY" ]; then
    mapfile -t LINES < <(printf '%s\n' "${LINES[@]}" \
      | awk -F'\t' -v only=",$ONLY," 'index(only, ","$1",")')
fi
LINE="${LINES[$((TASK-1))]:?no row for task $TASK}"
CLUSTER=$(cut -f1 <<<"$LINE"); REP=$(cut -f3 <<<"$LINE"); HELDOUT=$(cut -f4 <<<"$LINE")

bash validation/pangenome/read_recovery/02_recover_one_cluster.sh "$CLUSTER" "$HELDOUT" "$REP"

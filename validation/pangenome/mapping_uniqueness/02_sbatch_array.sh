#!/bin/bash
#SBATCH --job-name=map_uniq
#SBATCH --output=logs/mapping_uniqueness/map_uniq_%A_%a.out
#SBATCH --error=logs/mapping_uniqueness/map_uniq_%A_%a.err
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#
# Mapping-uniqueness sbatch array driver around 01_map_one_cluster.sh.
# Task N processes line N (1-based, header excluded) of the task list given as $1.
#
# The task list is a file, not an environment list, and 00_make_tasklist.py refuses to
# overwrite one: an array reads its list for as long as it runs, so every submission gets
# its own file.
#
# Usage (from the repo root; mkdir the log dir first — sbatch will not create it):
#   mkdir -p logs/mapping_uniqueness
#   python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py pilot --only SC_004
#   sbatch --array=1-1 validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
#          results/validation/pangenome/mapping_uniqueness/tasks_pilot.tsv
#   bash validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
#          results/validation/pangenome/mapping_uniqueness/tasks_pilot.tsv <index>
# The two largest clusters need more than the defaults; override on the command line:
#   sbatch --array=1-2 --mem=96G --time=12:00:00 \
#          validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
#          results/validation/pangenome/mapping_uniqueness/tasks_big.tsv
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"

TSV="${1:?task-list tsv}"
[ -s "$TSV" ] || { echo "FATAL: task list $TSV missing or empty" >&2; exit 1; }
TASK="${SLURM_ARRAY_TASK_ID:-${2:?usage: bash 02_sbatch_array.sh <tsv> <index>}}"

mapfile -t LINES < <(awk -F'\t' '{gsub(/\r$/,"")} NR>1 && NF>=6' "$TSV")
LINE="${LINES[$((TASK-1))]:?no row for task $TASK in $TSV}"
CLUSTER=$(cut -f1 <<<"$LINE"); NMEM=$(cut -f2 <<<"$LINE"); REP=$(cut -f3 <<<"$LINE")
MEMBER=$(cut -f4 <<<"$LINE"); ANI=$(cut -f5 <<<"$LINE"); SOURCE=$(cut -f6 <<<"$LINE")

echo "task ${TASK}: $CLUSTER rep=$REP member=$MEMBER ani=$ANI ($SOURCE)"
bash validation/pangenome/mapping_uniqueness/01_map_one_cluster.sh \
     "$CLUSTER" "$REP" "$MEMBER" "$ANI" "$NMEM" "$SOURCE"

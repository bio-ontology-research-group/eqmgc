#!/bin/bash
# Experiment A driver — submit one 01_expA_one.sh task per cluster as a SLURM array.
# Run from the repo root:
#   ONLY="SC_019 SC_155" bash validation/pangenome/expA/03b_sbatch_expA.sh     # subset
#   bash validation/pangenome/expA/03b_sbatch_expA.sh                          # every cluster in the hold-out table
# Hold-outs come from results/graph_utility/demoA4_holdouts.tsv (same design as the
# read-recovery test: three arms are not needed here, one hold-out per cluster).
# Heavy intermediates go to $EXPA_WORK (default /ibex/user/velazqal/expA_work).
set -euo pipefail

REPO="$PWD"
HOLD="${HOLD:-results/graph_utility/demoA4_holdouts.tsv}"
LIST="results/graph_utility/expA/task_list.tsv"
LOGS="validation/pangenome/expA/logs"
mkdir -p "$(dirname "$LIST")" "$LOGS" "${EXPA_WORK:-/ibex/user/velazqal/expA_work}"

# task_list: cluster  heldout  rep   (skip clusters that already have eval.json unless FORCE=1)
awk -F'\t' 'NR>1 {print $1"\t"$4"\t"$3}' "$HOLD" \
  | { if [ -n "${ONLY:-}" ]; then command grep -w -F -f <(tr ' ' '\n' <<< "$ONLY"); else cat; fi; } \
  | while IFS=$'\t' read -r c h r; do
        if [ -z "${FORCE:-}" ] && [ -f "results/graph_utility/expA/$c/eval.json" ]; then continue; fi
        printf "%s\t%s\t%s\n" "$c" "$h" "$r"
    done > "$LIST"
N=$(wc -l < "$LIST")
[ "$N" -gt 0 ] || { echo "nothing to run"; exit 0; }
echo "submitting $N cluster(s):"; cut -f1 "$LIST" | paste -s -d' '

sbatch --job-name=expA --array="1-${N}%12" \
       --cpus-per-task="${CPUS:-8}" --mem="${MEM:-64G}" --time="${TIME:-08:00:00}" \
       --output="$LOGS/expA_%A_%a.out" --error="$LOGS/expA_%A_%a.err" \
       --wrap "cd '$REPO' && read -r c h r <<< \"\$(sed -n \${SLURM_ARRAY_TASK_ID}p '$LIST' | tr '\t' ' ')\" && EXPA_WORK='${EXPA_WORK:-/ibex/user/velazqal/expA_work}' bash validation/pangenome/expA/01_expA_one.sh \"\$c\" \"\$h\" \"\$r\""

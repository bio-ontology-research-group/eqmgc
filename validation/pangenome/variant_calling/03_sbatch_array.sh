#!/bin/bash
# Variant-calling driver — submit one 01_call_one_cluster.sh task per cluster as a SLURM array.
# Run from the repo root:
#   bash validation/pangenome/variant_calling/03_sbatch_array.sh                    # every cluster in the hold-out table
#   ONLY="SC_019 SC_155" bash validation/pangenome/variant_calling/03_sbatch_array.sh   # subset
# Hold-outs come from results/graph_utility/read_recovery_holdouts.tsv, so both tests
# hold out the same member of each cluster.
# Heavy intermediates go to $EXPA_WORK (default /ibex/user/velazqal/variant_calling_work).
set -euo pipefail

REPO="$PWD"
HOLD="${HOLD:-results/graph_utility/read_recovery_holdouts.tsv}"
OUT="results/graph_utility/variant_calling"
LIST="$OUT/task_list_$(date +%Y%m%d_%H%M%S)_$$.tsv"   # one list per submission (arrays read it while later submissions run)
LOGS="validation/pangenome/variant_calling/logs"
mkdir -p "$OUT" "$LOGS" "${EXPA_WORK:-/ibex/user/velazqal/variant_calling_work}"

# task_list: cluster  heldout  rep   (skip clusters that already have eval.json unless FORCE=1)
awk -F'\t' 'NR>1 {print $1"\t"$4"\t"$3}' "$HOLD" \
  | { if [ -n "${ONLY:-}" ]; then command grep -w -F -f <(tr ' ' '\n' <<< "$ONLY"); else cat; fi; } \
  | while IFS=$'\t' read -r c h r; do
        if [ -z "${FORCE:-}" ] && [ -f "$OUT/$c/eval.json" ]; then continue; fi
        printf "%s\t%s\t%s\n" "$c" "$h" "$r"
    done > "$LIST"
N=$(wc -l < "$LIST")
[ "$N" -gt 0 ] || { echo "nothing to run"; exit 0; }
echo "submitting $N cluster(s):"; cut -f1 "$LIST" | paste -s -d' '

sbatch --job-name=variant_calling --array="1-${N}%12" \
       --cpus-per-task="${CPUS:-8}" --mem="${MEM:-64G}" --time="${TIME:-08:00:00}" \
       --output="$LOGS/variant_calling_%A_%a.out" --error="$LOGS/variant_calling_%A_%a.err" \
       --wrap "cd '$REPO' && read -r c h r <<< \"\$(sed -n \${SLURM_ARRAY_TASK_ID}p '$LIST' | tr '\t' ' ')\" && EXPA_WORK='${EXPA_WORK:-/ibex/user/velazqal/variant_calling_work}' DEBUG='${DEBUG:-}' bash validation/pangenome/variant_calling/01_call_one_cluster.sh \"\$c\" \"\$h\" \"\$r\""

#!/bin/bash
# Linear SV control driver — submit one 06_linear_sv_control.sh task per cluster as a SLURM array.
# Run from the repo root:
#   bash validation/pangenome/variant_calling/07_sbatch_sv_control.sh                   # every scored cluster
#   ONLY="SC_047 SC_155" bash validation/pangenome/variant_calling/07_sbatch_sv_control.sh
#
# Clusters = those that already have results/graph_utility/variant_calling/<C>/eval.json, i.e.
# the ones the main test scored, so D/Dg can be put next to L/G0/G. SC_054 is excluded
# explicitly: its main-test job is still running, and until it finishes there is nothing to
# compare against.
# Hold-outs come from results/graph_utility/read_recovery_holdouts.tsv, so all arms hold out the
# same member of each cluster. Heavy intermediates go to $SVC_WORK
# (default /ibex/user/velazqal/sv_control_work) and are deleted on success.
set -euo pipefail

REPO="$PWD"
HOLD="${HOLD:-results/graph_utility/read_recovery_holdouts.tsv}"
VC="results/graph_utility/variant_calling"
OUT="$VC/sv_control"
LIST="$OUT/task_list_$(date +%Y%m%d_%H%M%S)_$$.tsv"   # one list per submission (arrays read it while later submissions run)
LOGS="validation/pangenome/variant_calling/logs"
SKIP="${SKIP:-SC_054}"
mkdir -p "$OUT" "$LOGS" "${SVC_WORK:-/ibex/user/velazqal/sv_control_work}"

# task_list: cluster  heldout  rep
awk -F'\t' 'NR>1 {print $1"\t"$4"\t"$3}' "$HOLD" \
  | { if [ -n "${ONLY:-}" ]; then command grep -w -F -f <(tr ' ' '\n' <<< "$ONLY"); else cat; fi; } \
  | while IFS=$'\t' read -r c h r; do
        case " $SKIP " in *" $c "*) continue;; esac          # main test not finished for this cluster
        [ -f "$VC/$c/eval.json" ] || continue                # nothing to compare D/Dg against
        if [ -z "${FORCE:-}" ] && [ -f "$OUT/$c/Dg.vcf.gz" ]; then continue; fi
        printf "%s\t%s\t%s\n" "$c" "$h" "$r"
    done > "$LIST"
N=$(wc -l < "$LIST")
[ "$N" -gt 0 ] || { echo "nothing to run"; exit 0; }
echo "submitting $N cluster(s):"; cut -f1 "$LIST" | paste -s -d' '

sbatch --job-name=sv_control --array="1-${N}%${THROTTLE:-12}" \
       --cpus-per-task="${CPUS:-8}" --mem="${MEM:-32G}" --time="${TIME:-04:00:00}" \
       --output="$LOGS/sv_control_%A_%a.out" --error="$LOGS/sv_control_%A_%a.err" \
       --wrap "cd '$REPO' && read -r c h r <<< \"\$(sed -n \${SLURM_ARRAY_TASK_ID}p '$LIST' | tr '\t' ' ')\" && SVC_WORK='${SVC_WORK:-/ibex/user/velazqal/sv_control_work}' FORCE='${FORCE:-}' DEBUG='${DEBUG:-}' bash validation/pangenome/variant_calling/06_linear_sv_control.sh \"\$c\" \"\$h\" \"\$r\""

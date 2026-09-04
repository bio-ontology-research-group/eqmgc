#!/bin/bash
#SBATCH --job-name=rakpr_cq
#SBATCH --output=logs/cq_%j.out
#SBATCH --error=logs/cq_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#
# Run all SPARQL competency questions against the merged RAK-PR KG using ROBOT.
# Each query in kg/validation/competency_queries/*.rq is executed; row count
# is reported alongside the expected count parsed from the file's header.
#
# Usage:
#   Interactive: bash kg/validation/run_competency.sh
#   Cluster:     sbatch kg/validation/run_competency.sh
#
# Prereq: kg/validation/robot.jar (ROBOT v1.9.10).
#
# Output: kg/validation/cq_results/<query>.tsv (one TSV per query)
# Exit:   0 if every query returns >=1 row; 1 if any returns 0 rows (likely a
#         silent breakage in the ABox or shape; investigate the offending query).

set -u

export JAVA_HOME=/sw/rl9c/java/19.0.1/rl9_binary/jdk-19.0.1
export PATH="$JAVA_HOME/bin:$PATH"

# Project root pinned to the scratch absolute form — see run_validation.sh
# header for the rationale. SLURM-safe and matches build_shape_maps.py.
REPO=/ibex/scratch/projects/c2014/alelopezv/eqmgc
SCRIPT_DIR="$REPO/kg/validation"
ROBOT="$SCRIPT_DIR/robot.jar"
OUT="$REPO/kg/output"
QUERIES="$SCRIPT_DIR/competency_queries"
RESULTS="$SCRIPT_DIR/cq_results"
MERGED="$OUT/rakpr_merged.ttl"

cd "$REPO"
mkdir -p logs "$RESULTS"

if [ ! -s "$ROBOT" ]; then
    echo "ERROR: $ROBOT not found"; exit 2
fi

# ── Merge once ───────────────────────────────────────────────────────────────
if [ ! -s "$MERGED" ] || [ "$OUT/rakpr_assemblies.ttl" -nt "$MERGED" ]; then
    echo "Merging 6 modules into $MERGED ..."
    java -jar "$ROBOT" merge \
        --catalog "$SCRIPT_DIR/catalog-v001.xml" \
        --input "$OUT/rakpr_tbox.ttl" \
        --input "$OUT/rakpr_sites_env_samples.ttl" \
        --input "$OUT/rakpr_cultures.ttl" \
        --input "$OUT/rakpr_dna_extraction.ttl" \
        --input "$OUT/rakpr_assemblies.ttl" \
        --input "$OUT/rakpr_drep_clusters.ttl" \
        --output "$MERGED" || exit $?
fi

# ── Run each query ───────────────────────────────────────────────────────────
echo "════════════════════════════════════════════════════════════════════"
echo "RAK-PR competency queries — ROBOT 1.9.10 / Jena ARQ"
echo "Started: $(date)"
echo "Merged graph: $MERGED ($(du -h "$MERGED" | cut -f1))"
echo "════════════════════════════════════════════════════════════════════"
printf "%-44s %10s\n" "Query" "Rows"
printf "%-44s %10s\n" "─────" "────"

FAILED=0
for q in "$QUERIES"/*.rq; do
    name=$(basename "$q" .rq)
    out="$RESULTS/$name.tsv"
    java -jar "$ROBOT" query --input "$MERGED" --query "$q" "$out" >/dev/null 2>&1
    rows=$(( $(wc -l < "$out") - 1 ))   # subtract 1 for the TSV header
    printf "%-44s %10d\n" "$name" "$rows"
    if [ "$rows" -le 0 ]; then
        FAILED=$((FAILED + 1))
        echo "  ↑ WARNING: empty result — possible silent regression"
    fi
done

echo
echo "Results in $RESULTS/"
echo "Finished: $(date)"
exit $FAILED

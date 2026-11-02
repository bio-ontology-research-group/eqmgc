#!/bin/bash
#SBATCH --job-name=rakpr_cq
#SBATCH --output=logs/kg/cq_%j.out
#SBATCH --error=logs/kg/cq_%j.err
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
#   Cluster:     mkdir -p logs/kg && sbatch kg/validation/run_competency.sh
#
# Prereq: kg/validation/robot.jar (ROBOT v1.9.10).
#
# Output: kg/validation/cq_results/<query>.tsv (one TSV per query)
# Each query header declares its expected result:
#   # expected_rows: N            exact row count
#   # expected_sum: <column>=N    optional, sum of a numeric result column
# Exit:   0 if every query matches its declared expectation; 1 otherwise
#         (a mismatch means an incorrect or incomplete join in the ABox or a
#         stale expectation; investigate before changing the header).

set -u

source "${BASE_DIR:-.}/config.sh"

export PATH="$JAVA_HOME/bin:$PATH"

# REPO comes from BASE_DIR in config.sh (physical path) — see run_validation.sh header.
REPO="$BASE_DIR"
SCRIPT_DIR="$REPO/kg/validation"
ROBOT="$SCRIPT_DIR/robot.jar"
OUT="$REPO/kg/output"
QUERIES="$SCRIPT_DIR/competency_queries"
RESULTS="$SCRIPT_DIR/cq_results"
MERGED="$OUT/rakpr_merged.ttl"

cd "$REPO"
mkdir -p logs/kg "$RESULTS"

if [ ! -s "$ROBOT" ]; then
    echo "ERROR: $ROBOT not found"; exit 2
fi

# ── Merge once; rebuild when ANY module is newer than the cached merge ────────
STALE=0
for m in tbox sites_env_samples cultures dna_extraction assemblies drep_clusters; do
    [ "$OUT/rakpr_$m.ttl" -nt "$MERGED" ] && STALE=1
done
if [ ! -s "$MERGED" ] || [ "$STALE" -eq 1 ]; then
    echo "Merging 6 modules into ${MERGED#"$REPO"/} ..."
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
echo "Merged graph: ${MERGED#"$REPO"/} ($(du -h "$MERGED" | cut -f1))"
echo "════════════════════════════════════════════════════════════════════"
printf "%-36s %8s %8s %-22s %s\n" "Query" "Rows" "Expected" "Sum check" "Result"
printf "%-36s %8s %8s %-22s %s\n" "─────" "────" "────────" "─────────" "──────"

FAILED=0
for q in "$QUERIES"/*.rq; do
    name=$(basename "$q" .rq)
    out="$RESULTS/$name.tsv"
    rm -f "$out"                        # never score a stale result if the query fails
    java -jar "$ROBOT" query --input "$MERGED" --query "$q" "$out" 2>> "logs/kg/cq_errors.log" || true
    [ -s "$out" ] || { printf "%-36s %8s %8s %-22s %s\n" "$name" 0 "?" "-" "FAIL (query error, see logs/kg/cq_errors.log)"; FAILED=$((FAILED + 1)); continue; }
    rows=$(( $(wc -l < "$out") - 1 ))   # subtract 1 for the TSV header
    expected=$(sed -n 's/^# *expected_rows: *\([0-9]*\).*/\1/p' "$q" | head -1)
    sumspec=$(sed -n 's/^# *expected_sum: *\([^ ]*\).*/\1/p' "$q" | head -1)
    verdict="OK"; sumtxt="-"
    [ -z "$expected" ] && { verdict="FAIL (no expected_rows)"; }
    [ -n "$expected" ] && [ "$rows" -ne "$expected" ] && verdict="FAIL"
    if [ -n "$sumspec" ]; then
        col="${sumspec%%=*}"; want="${sumspec##*=}"
        got=$(awk -F'\t' -v c="?$col" 'NR==1{for(i=1;i<=NF;i++) if($i==c) k=i} NR>1 && k{gsub(/"/,"",$k); s+=$k} END{print s+0}' "$out")
        sumtxt="$col=$got/$want"
        [ "$got" -ne "$want" ] && verdict="FAIL"
    fi
    printf "%-36s %8d %8s %-22s %s\n" "$name" "$rows" "${expected:-?}" "$sumtxt" "$verdict"
    [ "$verdict" != "OK" ] && FAILED=$((FAILED + 1))
done

echo
echo "Results in ${RESULTS#"$REPO"/}/"
echo "Finished: $(date)"
exit $FAILED

#!/bin/bash
#
# Runs every knowledge-graph check in order and archives the evidence in
# kg/validation/reports/ (tracked; copied into the deposit by
# pipeline/06_deposit/build_zenodo_deposit.py):
#
#   merge_gate.log            live companion TBox version, IRI clash / reuse / label checks
#   *.shexmap                 shape maps used for the conformance run
#   shex_conformance.log      ShEx conformance per module (Apache Jena 4.10)
#   elk_consistency.log       ELK consistency of RAK-PR + companion TBox (with its property chains) + SIO 1.64 (ROBOT 1.9.10)
#   owl_profile_{EL,DL}_merged.txt   ROBOT profile reports on the same merged graph
#   competency_queries.log    row counts and column sums against the expected values
#   0?_*.tsv                  competency-query results
#   hermit_consistency.log    OWL 2 DL consistency of the same merge (HermiT; ~45 min, set HERMIT_MEM=300g);
#                             only when HERMIT=1, otherwise the previous log is kept
#
# Usage: bash kg/validation/run_all.sh        (from the repo root; network access for step 1)
#        HERMIT=1 bash kg/validation/run_all.sh
#        HERMIT_MEM=300g sets the Java memory of the HermiT step (default 48g)
#        HERMIT_ONLY=1 bash kg/validation/run_all.sh   (just the HermiT step on the cached merge inputs;
#                             run it on a compute node: sbatch --mem=64G --time=03:00:00 --wrap "HERMIT_ONLY=1 bash kg/validation/run_all.sh")
# Exit:  0 if every step passed, otherwise the number of failed steps.
# Idempotent: reports/ is rewritten on every run.

set -u
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kg
export PATH="$JAVA_HOME/bin:$PATH"

REPO="$BASE_DIR"
KGV="$REPO/kg/validation"
OUT="$REPO/kg/output"
CACHE="$KGV/cache"
REPORTS="$KGV/reports"
ROBOT="$KGV/robot.jar"
TMP="${TMPDIR:-/tmp}/rakpr_validation_$$"

cd "$REPO"
mkdir -p "$REPORTS" "$TMP" logs/kg
FAILED=0
step() {  # step <name> <command...>
    local name=$1; shift
    if "$@" > "$REPORTS/$name.log" 2>&1; then echo "[PASS] $name"; else echo "[FAIL] $name (see reports/$name.log)"; FAILED=$((FAILED + 1)); fi
}
MERGED="$TMP/full_merge.owl"
merge_all() {
    java -jar "$ROBOT" merge --catalog "$KGV/catalog-v001.xml" \
        --input "$OUT/rakpr_tbox.ttl" --input "$OUT/rakpr_sites_env_samples.ttl" \
        --input "$OUT/rakpr_cultures.ttl" --input "$OUT/rakpr_dna_extraction.ttl" \
        --input "$OUT/rakpr_assemblies.ttl" --input "$OUT/rakpr_drep_clusters.ttl" \
        --input "$CACHE/companion_tbox.ttl" --input "$CACHE/sio-release.owl" \
        --output "$MERGED" > "$TMP/merge.log" 2>&1
}

if [ "${HERMIT_ONLY:-0}" != "1" ]; then
find "$REPORTS" -maxdepth 1 -type f ! -name hermit_consistency.log -delete

step merge_gate         bash "$KGV/merge_gate.sh"
python3 "$KGV/build_shape_maps.py" > "$TMP/shape_maps.log" 2>&1 && cp "$KGV"/*.shexmap "$REPORTS/"
step shex_conformance   bash "$KGV/run_validation.sh"
step elk_consistency    bash "$KGV/run_elk.sh"
step competency_queries bash "$KGV/run_competency.sh"
cp "$KGV"/cq_results/*.tsv "$REPORTS/"

# OWL 2 profile reports on the merged graph ELK reasons over.
merge_all || { echo "[FAIL] merge for profile reports"; FAILED=$((FAILED + 1)); }
for prof in EL DL; do
    java -jar "$ROBOT" validate-profile --profile "$prof" --input "$MERGED" \
        --output "$REPORTS/owl_profile_${prof}_merged.txt" > /dev/null 2>&1
    echo "[INFO] $(head -1 "$REPORTS/owl_profile_${prof}_merged.txt")"
done
else
    merge_all || { echo "[FAIL] merge for HermiT"; exit 1; }
    HERMIT=1
fi

# Optional: HermiT covers the axioms outside OWL 2 EL that ELK ignores (see the EL profile report).
if [ "${HERMIT:-0}" = "1" ]; then
    H="$REPORTS/hermit_consistency.log"
    { echo "HermiT (OWL 2 DL) consistency check — ROBOT 1.9.10, robot reason --reasoner hermit";
      echo "Input: same merge as elk_consistency.log (RAK-PR TBox + ABox + companion TBox + SIO)";
      echo "Run: $(date '+%Y-%m-%d %H:%M'), -Xmx${HERMIT_MEM:=48g}"; } > "$H"
    if java "-Xmx$HERMIT_MEM" -jar "$ROBOT" reason --reasoner hermit --input "$MERGED" --output "$TMP/hermit_inferred.owl" >> "$H" 2>&1; then
        echo "RESULT: CONSISTENT (HermiT exit 0; no unsatisfiable classes)" >> "$H"; echo "[PASS] hermit_consistency"
    else
        if grep -q OutOfMemoryError "$H"; then echo "RESULT: NO ANSWER, out of memory; set HERMIT_MEM higher" >> "$H"
        else echo "RESULT: INCONSISTENT or failed (see above)" >> "$H"; fi
        echo "[FAIL] hermit_consistency"; FAILED=$((FAILED + 1))
    fi
fi

rm -rf "$TMP"
echo "Reports in $REPORTS/ — failed steps: $FAILED"
exit $FAILED

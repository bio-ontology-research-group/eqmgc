#!/bin/bash
#SBATCH --job-name=rakpr_shex
#SBATCH --output=logs/shex_%j.out
#SBATCH --error=logs/shex_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#
# End-to-end ShEx validation of all 7 RAK-PR ABox modules against their shapes
# using Apache Jena ShEx 4.10 (same toolchain as the companion KG).
#
# Usage:
#   Interactive: bash kg/validation/run_validation.sh
#   Cluster:     sbatch kg/validation/run_validation.sh
#
# Prereq (one-time): Jena classpath must be primed at kg/validation/.shex_classpath
# (run `groovy kg/validation/fetch_shex_jars.groovy` from project root if missing).
#
# Reads:
#   kg/shex/*.shex
#   kg/validation/*.shexmap        (built by kg/validation/build_shape_maps.py)
#   kg/output/rakpr_*.ttl          (emitted by gen 01–06)
#
# Outputs:
#   stdout: per-module CONFORM/FAIL + pass/fail counts + grand total
#   exit 0 if every module CONFORMs, 1 otherwise

set -u

# ── Environment ──────────────────────────────────────────────────────────────
# Java 17+ is required by Jena 4.10. Use the IBEX-provided JDK 19 directly so
# the script does not depend on module/conda state of the submitter's shell.
export JAVA_HOME=/sw/rl9c/java/19.0.1/rl9_binary/jdk-19.0.1
export PATH="$JAVA_HOME/bin:$PATH"

# 12 GB heap — sufficient after the assemblies.shex refactor that broke
# bearer-side cross-refs (sio:SIO_000008 IRI +) and the Value↔Quality and
# Value↔Process recursive shape refs (changed to IRI per companion's
# MEASUREMENT_PATTERN.md §"ShEx schema" gotcha #2). With the cycles broken,
# assemblies validates in seconds at modest memory.
export JAVA_FLAGS="-Xmx12g"

# Project root pinned to the scratch absolute form. Reason: /ibex/scratch/projects
# is a symlink to /ibex/project, and Java canonicalises *relative* paths through
# that symlink while keeping absolute paths as-typed. Since build_shape_maps.py
# emits shape-map IRIs under the scratch form, every path Jena ever sees must
# stay in the same form, or shape-IRI lookups miss. Hardcoding here also makes
# the script SLURM-safe (the dirname-of-$0 trick resolves to /var/spool/slurmd
# under sbatch).
REPO=/ibex/scratch/projects/c2014/alelopezv/eqmgc
KG="$REPO/kg"
SHEX="$KG/shex"
KGV="$KG/validation"
TTL="$KG/output"

cd "$REPO"

mkdir -p logs

if [ ! -s "$KGV/.shex_classpath" ]; then
    echo "ERROR: $KGV/.shex_classpath not found. Prime it first:"
    echo "  groovy $KGV/fetch_shex_jars.groovy"
    exit 2
fi

# ── Validation plan ──────────────────────────────────────────────────────────
# Each row: name | data | shex | shape_map | [list_inputs]
# Last column blank = single-file mode; non-blank = path to a file-list TTL (use --list)
# Cross-module modules (drep_clusters) merge their own TTL with assemblies.ttl.

DREP_INPUTS=/tmp/rakpr_drep_inputs_$$.txt
cat > "$DREP_INPUTS" <<EOF
$TTL/rakpr_drep_clusters.ttl
$TTL/rakpr_assemblies.ttl
EOF

declare -a PLAN=(
    "sites_env_samples|$TTL/rakpr_sites_env_samples.ttl|$SHEX/sites_env_samples.shex|$KGV/sites_env_samples.shexmap|"
    "cultures|$TTL/rakpr_cultures.ttl|$SHEX/cultures.shex|$KGV/cultures.shexmap|"
    "dna_extraction|$TTL/rakpr_dna_extraction.ttl|$SHEX/dna_extraction.shex|$KGV/dna_extraction.shexmap|"
    "sequencing|$TTL/rakpr_assemblies.ttl|$SHEX/sequencing.shex|$KGV/sequencing.shexmap|"
    "study|$TTL/rakpr_assemblies.ttl|$SHEX/study.shex|$KGV/study.shexmap|"
    "drep_clusters|$DREP_INPUTS|$SHEX/drep_clusters.shex|$KGV/drep_clusters.shexmap|--list"
    "assemblies|$TTL/rakpr_assemblies.ttl|$SHEX/assemblies.shex|$KGV/assemblies.shexmap|"
)

# ── Run ──────────────────────────────────────────────────────────────────────
echo "════════════════════════════════════════════════════════════════════"
echo "RAK-PR ShEx validation — Apache Jena 4.10"
echo "Started: $(date)"
echo "Repo:    $REPO"
echo "════════════════════════════════════════════════════════════════════"

OVERALL_FAIL=0
GRAND_PASS=0
GRAND_FAIL=0

printf "%-22s %-9s %12s %12s\n" "Module" "Result" "Passed" "Failed"
printf "%-22s %-9s %12s %12s\n" "──────" "──────" "──────" "──────"

for entry in "${PLAN[@]}"; do
    IFS='|' read -r name data shex smap listflag <<< "$entry"

    total=$(wc -l < "$smap")
    out=$(bash "$KGV/shexvalidate.sh" "$data" "$shex" "$smap" $listflag 2>&1)
    head=$(echo "$out" | head -1)
    fails=$(echo "$out" | grep -c 'nonconformant')
    pass=$((total - fails))

    printf "%-22s %-9s %12d %12d\n" "$name" "$head" "$pass" "$fails"

    GRAND_PASS=$((GRAND_PASS + pass))
    GRAND_FAIL=$((GRAND_FAIL + fails))

    if [ "$head" != "CONFORM" ]; then
        OVERALL_FAIL=1
        echo "  First 3 failures in $name:"
        echo "$out" | grep 'nonconformant' | head -3 | sed 's/^/    /'
    fi
done

printf "%-22s %-9s %12s %12s\n" "──────" "──────" "──────" "──────"
printf "%-22s %-9s %12d %12d\n" "TOTAL" "" "$GRAND_PASS" "$GRAND_FAIL"

echo
echo "Finished: $(date)"

rm -f "$DREP_INPUTS"

exit $OVERALL_FAIL

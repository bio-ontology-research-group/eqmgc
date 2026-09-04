#!/bin/bash
#SBATCH --job-name=rakpr_elk
#SBATCH --output=logs/elk_%j.out
#SBATCH --error=logs/elk_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#
# ELK reasoner consistency check on the merged graph: RAK-PR TBox + 5 ABox modules
# + the companion TBox snapshot + SIO (both written to kg/validation/cache/ by merge_gate.sh;
# the owl:imports in rakpr_tbox.ttl resolves to the snapshot through catalog-v001.xml).
# Uses ROBOT (https://github.com/ontodev/robot) which bundles ELK.
#
# Usage:
#   Interactive: bash kg/validation/run_elk.sh
#   Cluster:     sbatch kg/validation/run_elk.sh
#
# Prereq: kg/validation/robot.jar (ROBOT v1.9.10 used; pin a version for reproducibility).
#
# Output: kg/output/rakpr_inferred.ttl (the merged ontology + ELK inferences).
# Exit:   0 if consistent (no unsatisfiable classes, no contradictions).
#         non-zero if ELK detects an inconsistency (and ROBOT errors out).

set -u

export JAVA_HOME=/sw/rl9c/java/19.0.1/rl9_binary/jdk-19.0.1
export PATH="$JAVA_HOME/bin:$PATH"

# Project root pinned to the scratch absolute form — see run_validation.sh
# header for the rationale. SLURM-safe and matches build_shape_maps.py.
REPO=/ibex/scratch/projects/c2014/alelopezv/eqmgc
SCRIPT_DIR="$REPO/kg/validation"
ROBOT="$SCRIPT_DIR/robot.jar"
OUT="$REPO/kg/output"
INFERRED="$OUT/rakpr_inferred.ttl"

cd "$REPO"
mkdir -p logs

if [ ! -s "$ROBOT" ]; then
    echo "ERROR: $ROBOT not found. Download ROBOT v1.9.10:"
    echo "  wget -O $ROBOT https://github.com/ontodev/robot/releases/download/v1.9.10/robot.jar"
    exit 2
fi
CACHE="$SCRIPT_DIR/cache"
if [ ! -s "$CACHE/companion_tbox.ttl" ] || [ ! -s "$CACHE/sio-release.owl" ]; then
    echo "ERROR: companion/SIO snapshots missing — run: bash kg/validation/merge_gate.sh"
    exit 2
fi

echo "════════════════════════════════════════════════════════════════════"
echo "RAK-PR ELK consistency check — ROBOT 1.9.10 / ELK"
echo "Started: $(date)"
echo "════════════════════════════════════════════════════════════════════"

java -jar "$ROBOT" \
    merge \
        --catalog "$SCRIPT_DIR/catalog-v001.xml" \
        --input "$OUT/rakpr_tbox.ttl" \
        --input "$OUT/rakpr_sites_env_samples.ttl" \
        --input "$OUT/rakpr_cultures.ttl" \
        --input "$OUT/rakpr_dna_extraction.ttl" \
        --input "$OUT/rakpr_assemblies.ttl" \
        --input "$OUT/rakpr_drep_clusters.ttl" \
        --input "$CACHE/companion_tbox.ttl" \
        --input "$CACHE/sio-release.owl" \
    reason \
        --reasoner ELK \
        --output "$INFERRED"
status=$?

echo
if [ $status -eq 0 ]; then
    echo "RESULT: CONSISTENT  (no unsatisfiable classes; ELK exit 0)"
    echo "Inferred ontology: $INFERRED ($(du -h "$INFERRED" | cut -f1))"
else
    echo "RESULT: INCONSISTENT  (ROBOT/ELK exit $status — see stderr for the offending axiom)"
fi
echo "Finished: $(date)"

exit $status

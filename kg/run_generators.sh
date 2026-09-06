#!/usr/bin/env bash
# Builds the six RAK-PR knowledge-graph modules in dependency order
# (04 reads the DNA-extract map written by 06). Outputs: kg/output/*.ttl, kg/output/maps/*.tsv
# Usage: bash kg/run_generators.sh
set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kg
cd "$BASE_DIR"
for gen in 01_generate_tbox 02_generate_sites_env_samples 03_generate_culture_samples \
           06_generate_dna_extraction 04_generate_assemblies 05_generate_drep_clusters; do
    python3 "kg/${gen}.py"
done

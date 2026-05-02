#!/bin/bash
#SBATCH --job-name=ena_submit
#SBATCH --output=logs/ena_submit_%j.out
#SBATCH --error=logs/ena_submit_%j.err
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=4:00:00
#
# Submit manifests to ENA via Webin-CLI.
#
# Usage (from eqmgc root):
#   Reads:      WEBIN_PASS='yourpassword' sbatch data/metadata/ena_submission/03_sbatch_submit.sh
#   Assemblies: WEBIN_PASS='yourpassword' CONTEXT=genome sbatch data/metadata/ena_submission/03_sbatch_submit.sh
#
# Run after:
#   Reads:      00_upload_ftp.sh + 01_generate_manifests.py + 02_submit_webin.sh validate
#   Assemblies: 05_generate_assembly_manifests.py + 02_submit_webin.sh validate genome manifests/assemblies

if [ -z "${WEBIN_PASS}" ]; then
    echo "ERROR: Set WEBIN_PASS before submitting: WEBIN_PASS='yourpassword' sbatch $0"
    exit 1
fi

CONTEXT="${CONTEXT:-reads}"

SCRIPT_DIR=/ibex/scratch/projects/c2014/alelopezv/eqmgc/data/metadata/ena_submission

if [ "${CONTEXT}" = "genome" ]; then
    bash "${SCRIPT_DIR}/02_submit_webin.sh" "${WEBIN_PASS}" submit genome manifests/assemblies
else
    bash "${SCRIPT_DIR}/02_submit_webin.sh" "${WEBIN_PASS}" submit
fi

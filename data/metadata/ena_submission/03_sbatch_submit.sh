#!/bin/bash
#SBATCH --job-name=ena_webin
#SBATCH --output=logs/ena/webin_%j.out
#SBATCH --error=logs/ena/webin_%j.err
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#
# Validate or submit manifests to ENA via Webin-CLI (sbatch wrapper around 02_submit_webin.sh).
#
# REQUIRED env vars (no defaults — explicit choice prevents wrong-action or wrong-set mistakes):
#   WEBIN_PASS       ENA Webin password
#   MODE             'validate' (dry run, safe) or 'submit' (irreversible, sends to ENA)
#   MANIFEST_SUBDIR  Path (relative to ena_submission/) to the manifest directory to use
#                    e.g. manifests                       (reads)
#                         manifests/assemblies_ready      (curated primary-assembly subset)
#                         manifests/mags                  (all binned-metagenome manifests)
#                         manifests/mags_ready            (curated bin subset, if used)
#
# Optional env var:
#   CONTEXT          'reads' (default) or 'genome'
#
# Usage examples (from the repo root):
#   Validate all bin manifests via sbatch:
#     WEBIN_PASS='pw' MODE=validate CONTEXT=genome MANIFEST_SUBDIR='manifests/mags' \
#       sbatch data/metadata/ena_submission/03_sbatch_submit.sh
#
#   Submit curated primary-assembly subset (284 manifests):
#     WEBIN_PASS='pw' MODE=submit CONTEXT=genome MANIFEST_SUBDIR='manifests/assemblies_ready' \
#       sbatch data/metadata/ena_submission/03_sbatch_submit.sh
#
#   Reads validate / submit:
#     WEBIN_PASS='pw' MODE=validate MANIFEST_SUBDIR='manifests' sbatch ...
#     WEBIN_PASS='pw' MODE=submit   MANIFEST_SUBDIR='manifests' sbatch ...
#
# 02_submit_webin.sh is resumable for submit (skips entries already marked OK in the log).
# Validate mode rewrites its log each run.

if [ -z "${WEBIN_PASS}" ]; then
    echo "ERROR: Set WEBIN_PASS before running: WEBIN_PASS='yourpassword' sbatch $0"
    exit 1
fi

if [ -z "${MODE}" ]; then
    echo "ERROR: Set MODE before running — no default, to avoid accidental submit when validate was meant."
    echo "       MODE='validate' (dry run) or MODE='submit' (irreversible)"
    exit 1
fi

if [ "${MODE}" != "validate" ] && [ "${MODE}" != "submit" ]; then
    echo "ERROR: MODE must be 'validate' or 'submit' (got '${MODE}')"
    exit 1
fi

if [ -z "${MANIFEST_SUBDIR}" ]; then
    echo "ERROR: Set MANIFEST_SUBDIR before running — no default, to avoid using an unfiltered manifest set."
    echo "       Example: MANIFEST_SUBDIR='manifests/mags' CONTEXT=genome MODE=validate sbatch $0"
    exit 1
fi

CONTEXT="${CONTEXT:-reads}"

source "${BASE_DIR:-.}/config.sh"
SCRIPT_DIR="${BASE_DIR}/data/metadata/ena_submission"

echo "Running Webin-CLI: MODE=${MODE}  CONTEXT=${CONTEXT}  MANIFEST_SUBDIR='${MANIFEST_SUBDIR}'"

if [ "${CONTEXT}" = "genome" ]; then
    bash "${SCRIPT_DIR}/02_submit_webin.sh" "${WEBIN_PASS}" "${MODE}" genome "${MANIFEST_SUBDIR}"
else
    bash "${SCRIPT_DIR}/02_submit_webin.sh" "${WEBIN_PASS}" "${MODE}" reads "${MANIFEST_SUBDIR}"
fi

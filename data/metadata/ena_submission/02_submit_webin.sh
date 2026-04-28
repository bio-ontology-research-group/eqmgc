#!/bin/bash
# Submit all manifest files to ENA via Webin-CLI.
#
# Usage:
#   bash 02_submit_webin.sh <password> [validate|submit]
#
# Examples:
#   bash 02_submit_webin.sh MyPassword validate   # dry run — check all manifests
#   bash 02_submit_webin.sh MyPassword submit     # real submission
#
# Run after:
#   00_upload_aspera.sh  — files uploaded to ENA
#   01_generate_manifests.py — manifest files generated

PASSWORD="${1:?Usage: $0 <password> [validate|submit]}"
MODE="${2:-validate}"

if [ "${MODE}" != "validate" ] && [ "${MODE}" != "submit" ]; then
    echo "ERROR: mode must be 'validate' or 'submit'"
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST_DIR="${SCRIPT_DIR}/manifests"
WEBIN_CLI="${SCRIPT_DIR}/../../webin-cli.jar"
WEBIN_USER="Webin-65194"
LOG="${SCRIPT_DIR}/submission_status_${MODE}.log"

if [ ! -f "${WEBIN_CLI}" ]; then
    echo "ERROR: webin-cli.jar not found at ${WEBIN_CLI}"
    echo "Download: wget https://github.com/enasequence/webin-cli/releases/download/9.0.3/webin-cli-9.0.3.jar -O ${WEBIN_CLI}"
    exit 1
fi

manifests=( "${MANIFEST_DIR}"/*.manifest )
echo "Found ${#manifests[@]} manifests — mode: ${MODE}"
echo "run_alias	status" > "${LOG}"

success=0; failed=0

for manifest in "${manifests[@]}"; do
    run_alias=$(basename "${manifest}" .manifest)
    echo -n "[${run_alias}] ... "

    java -jar "${WEBIN_CLI}" \
        -context reads \
        -manifest "${manifest}" \
        -userName "${WEBIN_USER}" \
        -password "${PASSWORD}" \
        -${MODE} \
        -inputDir "${MANIFEST_DIR}" \
        -outputDir "${SCRIPT_DIR}/webin_reports" \
        2>&1 | tail -3

    if [ $? -eq 0 ]; then
        echo "${run_alias}	OK" >> "${LOG}"
        success=$((success + 1))
    else
        echo "${run_alias}	FAILED" >> "${LOG}"
        failed=$((failed + 1))
        echo "  FAILED — check ${SCRIPT_DIR}/webin_reports/${run_alias}/"
    fi
done

echo ""
echo "=== ${MODE} complete: ${success}/${#manifests[@]} OK, ${failed} failed ==="
echo "Log: ${LOG}"
[ "${failed}" -gt 0 ] && echo "Re-run failed ones: grep FAILED ${LOG} | cut -f1"

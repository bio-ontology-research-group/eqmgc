#!/bin/bash
# Submit manifest files to ENA via Webin-CLI.
#
# Usage:
#   bash 02_submit_webin.sh <password> [validate|submit] [reads|genome] [manifest_subdir]
#
# Examples:
#   bash 02_submit_webin.sh MyPass validate                               # reads, dry run
#   bash 02_submit_webin.sh MyPass submit                                 # reads, submit
#   bash 02_submit_webin.sh MyPass validate genome manifests/assemblies   # assemblies, dry run
#   bash 02_submit_webin.sh MyPass submit  genome manifests/assemblies    # assemblies, submit

PASSWORD="${1:?Usage: $0 <password> [validate|submit] [reads|genome] [manifest_subdir]}"
MODE="${2:-validate}"
CONTEXT="${3:-reads}"
MANIFEST_SUBDIR="${4}"

if [ "${MODE}" != "validate" ] && [ "${MODE}" != "submit" ]; then
    echo "ERROR: mode must be 'validate' or 'submit'"
    exit 1
fi
if [ "${CONTEXT}" != "reads" ] && [ "${CONTEXT}" != "genome" ]; then
    echo "ERROR: context must be 'reads' or 'genome'"
    exit 1
fi

module load java/19.0.1 2>/dev/null || true

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -z "${MANIFEST_SUBDIR}" ]; then
    [ "${CONTEXT}" = "genome" ] && MANIFEST_SUBDIR="manifests/assemblies" || MANIFEST_SUBDIR="manifests"
fi
MANIFEST_DIR="${SCRIPT_DIR}/${MANIFEST_SUBDIR}"

WEBIN_CLI="${SCRIPT_DIR}/../../../webin-cli.jar"
WEBIN_USER="Webin-65194"
LOG="${SCRIPT_DIR}/submission_status_${CONTEXT}_${MODE}.log"

if [ ! -f "${WEBIN_CLI}" ]; then
    echo "ERROR: webin-cli.jar not found at ${WEBIN_CLI}"
    echo "Download: wget https://github.com/enasequence/webin-cli/releases/download/9.0.3/webin-cli-9.0.3.jar -O webin-cli.jar  (run from the repo root)"
    exit 1
fi

mkdir -p "${SCRIPT_DIR}/webin_reports"

manifests=( "${MANIFEST_DIR}"/*.manifest )
echo "Found ${#manifests[@]} manifests — context: ${CONTEXT}, mode: ${MODE}"

declare -A already_ok
if [ -f "${LOG}" ]; then
    while IFS=$'\t' read -r alias status rest; do
        [ "${alias}" = "alias" ] && continue
        [ "${status}" = "OK" ] && already_ok["${alias}"]=1
    done < "${LOG}"
    n_ok=${#already_ok[@]}
    echo "Resuming — ${n_ok} already OK in ${LOG}, skipping those."
    grep -v "^alias" "${LOG}" | awk -F'\t' '$2=="OK"' > "${LOG}.tmp"
    if [ "${CONTEXT}" = "genome" ]; then
        echo "alias	status	erz" > "${LOG}"
    else
        echo "alias	status	erx	err" > "${LOG}"
    fi
    cat "${LOG}.tmp" >> "${LOG}"
    rm -f "${LOG}.tmp"
else
    if [ "${CONTEXT}" = "genome" ]; then
        echo "alias	status	erz" > "${LOG}"
    else
        echo "alias	status	erx	err" > "${LOG}"
    fi
fi

success=${#already_ok[@]}; failed=0

for manifest in "${manifests[@]}"; do
    alias=$(basename "${manifest}" .manifest)

    if [ "${already_ok[${alias}]+_}" ]; then
        continue
    fi

    echo -n "[${alias}] ... "

    output=$(java -jar "${WEBIN_CLI}" \
        -context "${CONTEXT}" \
        -manifest "${manifest}" \
        -userName "${WEBIN_USER}" \
        -password "${PASSWORD}" \
        -${MODE} \
        -outputDir "${SCRIPT_DIR}/webin_reports" \
        2>&1)
    rc=$?
    echo "${output}" | tail -3

    if [ "${rc}" -eq 0 ]; then
        if [ "${CONTEXT}" = "genome" ]; then
            erz=$(echo "${output}" | grep -o 'ERZ[0-9]*' | tail -1)
            echo "${alias}	OK	${erz}" >> "${LOG}"
        else
            err=$(echo "${output}" | grep -o 'ERR[0-9]*' | tail -1)
            erx=$(echo "${output}" | grep -o 'ERX[0-9]*' | tail -1)
            echo "${alias}	OK	${erx}	${err}" >> "${LOG}"
        fi
        success=$((success + 1))
    else
        echo "${alias}	FAILED	" >> "${LOG}"
        failed=$((failed + 1))
        echo "  FAILED — check ${SCRIPT_DIR}/webin_reports/${alias}/"
    fi
done

echo ""
echo "=== ${MODE} complete: ${success}/${#manifests[@]} OK, ${failed} failed ==="
echo "Log: ${LOG}"
[ "${failed}" -gt 0 ] && echo "Re-run failed ones: grep FAILED ${LOG} | cut -f1"

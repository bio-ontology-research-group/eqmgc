#!/bin/bash
#SBATCH --job-name=ena_upload
#SBATCH --output=logs/ena_upload_%j.out
#SBATCH --error=logs/ena_upload_%j.err
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=12:00:00
#
# Record of the completed ENA reads upload (2026-04-30); site-specific paths
# and Slurm headers are intentional. Not part of the reusable pipeline.
#
# Upload all FASTQ files to ENA Webin upload area via FTP (curl).
#
# Usage (from the repo root):
#   WEBIN_PASS='yourpassword' sbatch data/metadata/ena_submission/00_upload_ftp.sh
#
# Run before 02_submit_webin.sh.

TSV="/ibex/scratch/projects/c2014/alelopezv/eqmgc/data/metadata/ena_submission/reads_runs.tsv"
WEBIN_USER="Webin-65194"
WEBIN_HOST="webin2.ebi.ac.uk"
LOG="/ibex/scratch/projects/c2014/alelopezv/eqmgc/data/metadata/ena_submission/upload_status.log"

if [ -z "${WEBIN_PASS}" ]; then
    echo "ERROR: Set WEBIN_PASS before submitting: WEBIN_PASS='yourpassword' sbatch $0"
    exit 1
fi

# Write header only on first run; preserve existing OK entries on resume
[ -f "${LOG}" ] || echo "run_alias	status	file" > "${LOG}"

total=0; success=0; failed=0

while IFS= read -r line; do
    line="${line%$'\r'}"  # strip CRLF if present
    run_alias=$(printf '%s' "$line" | cut -f4)
    fastq_path=$(printf '%s' "$line" | cut -f11)

    [ "${run_alias}" = "run_alias" ] && continue  # skip header

    # Skip if already successfully uploaded
    if grep -q "^${run_alias}	OK	" "${LOG}" 2>/dev/null; then
        echo "[SKIP] ${run_alias} already uploaded"
        continue
    fi

    total=$((total + 1))
    filename=$(basename "${fastq_path}")

    echo "[${total}] Uploading ${filename} ..."

    curl --silent --show-error \
        -T "${fastq_path}" \
        "ftp://${WEBIN_HOST}/" \
        --user "${WEBIN_USER}:${WEBIN_PASS}" \
        --ftp-pasv

    if [ $? -eq 0 ]; then
        echo "${run_alias}	OK	${filename}" >> "${LOG}"
        success=$((success + 1))
        echo "  → OK"
    else
        echo "${run_alias}	FAILED	${filename}" >> "${LOG}"
        failed=$((failed + 1))
        echo "  → FAILED"
    fi

done < "${TSV}"

echo ""
echo "=== Upload complete: ${success}/${total} succeeded, ${failed} failed ==="
echo "Log: ${LOG}"

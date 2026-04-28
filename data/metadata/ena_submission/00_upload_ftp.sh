#!/bin/bash
#SBATCH --job-name=ena_upload
#SBATCH --output=logs/ena_upload_%j.out
#SBATCH --error=logs/ena_upload_%j.err
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=12:00:00
#
# Upload all FASTQ files to ENA Webin upload area via FTP (curl).
#
# Usage (from eqmgc root):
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

echo "run_alias	status	file" > "${LOG}"

total=0; success=0; failed=0

while IFS=$'\t' read -r track sample_alias ena_accession run_alias platform instrument \
        flow_cell library_kit library_source basecall_model fastq_path md5; do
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

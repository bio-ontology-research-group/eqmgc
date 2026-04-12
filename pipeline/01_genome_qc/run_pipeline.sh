#!/bin/bash
# Process all pending genomes in inputs.tsv through the full QC pipeline.
#
# Usage:
#   bash run_pipeline.sh            # process all pending
#   bash run_pipeline.sh --dry-run  # show what would be submitted
#
# Pipeline (batch approach):
#   JOB1: checkm2_batch   ──┐
#   JOB2: gtdbtk_batch    ──┴─ JOB3: map_taxonomy ── JOB4: download_busco
#                                                            |
#                                              JOB5: busco [array] ──┐
#                                              JOB6: rrna_trna[array]──┴── JOB7: combine[array] ── JOB8: update[array]
#
# For future batches: add new rows with status=pending to inputs.tsv and re-run.

set -euo pipefail

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# BASE_DIR, PARTITION come from config.sh — source it before submitting jobs
INPUTS="${BASE_DIR}/inputs.tsv"
LOGS="${BASE_DIR}/logs"

DRY_RUN=0
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN=1

mkdir -p "${LOGS}"

# ── Read pending genomes ──────────────────────────────────────────────────────
mapfile -t PENDING < <(awk -F'\t' 'NR>1 && $4=="pending" {print $1"\t"$2}' "${INPUTS}")

if [[ ${#PENDING[@]} -eq 0 ]]; then
    echo "No pending genomes in inputs.tsv."
    exit 0
fi

echo "Found ${#PENDING[@]} pending genomes"
[[ ${DRY_RUN} -eq 1 ]] && echo "(dry-run — no jobs will be submitted)"
echo ""

# ── Validate paths and build genome list ─────────────────────────────────────
declare -a GENOME_IDS=()
declare -a GENOME_PATHS=()

for entry in "${PENDING[@]}"; do
    GID=$(echo "${entry}" | cut -f1)
    FA=$(echo "${entry}"  | cut -f2)
    if [[ ! -f "${FA}" ]]; then
        echo "SKIP ${GID}: file not found: ${FA}"
        continue
    fi
    GENOME_IDS+=("${GID}")
    GENOME_PATHS+=("${FA}")
    [[ ${DRY_RUN} -eq 1 ]] && echo "  PENDING: ${GID}  ${FA}"
done

N=${#GENOME_IDS[@]}

if [[ ${N} -eq 0 ]]; then
    echo "No valid genome paths found."
    exit 0
fi

[[ ${DRY_RUN} -eq 1 ]] && echo "" && echo "Would submit ${N} genomes as one batch" && exit 0

# ── Create batch staging directory ───────────────────────────────────────────
BATCH_ID="batch_$(date +%Y%m%d_%H%M%S)"
BATCH_DIR="${BASE_DIR}/results/batches/${BATCH_ID}"
STAGING="${BATCH_DIR}/staging"
MANIFEST="${BATCH_DIR}/manifest.tsv"   # no header: genome_id<TAB>genome_path

mkdir -p "${STAGING}"

for i in "${!GENOME_IDS[@]}"; do
    printf "%s\t%s\n" "${GENOME_IDS[$i]}" "${GENOME_PATHS[$i]}" >> "${MANIFEST}"
    ln -sf "${GENOME_PATHS[$i]}" "${STAGING}/${GENOME_IDS[$i]}.fa"
done

echo "Batch:    ${BATCH_ID}  (${N} genomes)"
echo "Staging:  ${STAGING}"
echo ""

# ── Mark all pending as running in inputs.tsv ─────────────────────────────────
python3 - "${INPUTS}" "${MANIFEST}" << 'PYEOF'
import sys, re

inputs_path   = sys.argv[1]
manifest_path = sys.argv[2]

ids = set()
with open(manifest_path) as f:
    for line in f:
        ids.add(line.split("\t")[0].strip())

with open(inputs_path) as f:
    content = f.read()

for gid in ids:
    pattern = re.compile(
        r'^(' + re.escape(gid) + r'\t[^\t]+\t[^\t]+\t)pending$',
        re.MULTILINE
    )
    content = pattern.sub(r'\g<1>running', content)

with open(inputs_path, "w") as f:
    f.write(content)

print(f"Marked {len(ids)} genomes as running")
PYEOF

# ── Submit SLURM chain ────────────────────────────────────────────────────────

# JOB1 — CheckM2 (batch, all genomes)
JOB1=$(sbatch --parsable \
    --output="${LOGS}/checkm2_batch_${BATCH_ID}_%j.out" \
    --error="${LOGS}/checkm2_batch_${BATCH_ID}_%j.err" \
    "${SCRIPTS_DIR}/01_checkm2_batch.sh" "${BATCH_DIR}")

# JOB2 — GTDB-Tk (batch, all genomes, parallel with CheckM2)
JOB2=$(sbatch --parsable \
    --output="${LOGS}/gtdbtk_batch_${BATCH_ID}_%j.out" \
    --error="${LOGS}/gtdbtk_batch_${BATCH_ID}_%j.err" \
    "${SCRIPTS_DIR}/02_gtdbtk_batch.sh" "${BATCH_DIR}")

# JOB3 — Map taxonomy → lineage_mapping.tsv (all genomes, depends on GTDB-Tk)
JOB3=$(sbatch --parsable \
    --dependency=afterok:${JOB2} \
    --job-name=map_tax_${BATCH_ID} \
    --time=0:30:00 --ntasks=1 --cpus-per-task=1 --mem=4G --partition=batch \
    --output="${LOGS}/map_tax_${BATCH_ID}_%j.out" \
    --error="${LOGS}/map_tax_${BATCH_ID}_%j.err" \
    --wrap="cd ${SCRIPTS_DIR} && python3 03_map_taxonomy_to_busco.py ${BATCH_DIR}")

# JOB4 — Download BUSCO lineages (once for all, depends on mapping)
JOB4=$(sbatch --parsable \
    --dependency=afterok:${JOB3} \
    --output="${LOGS}/busco_dl_${BATCH_ID}_%j.out" \
    --error="${LOGS}/busco_dl_${BATCH_ID}_%j.err" \
    "${SCRIPTS_DIR}/04_download_busco_lineages.sh" "${BATCH_DIR}")

# JOB5 — BUSCO (array, one task per genome)
JOB5=$(sbatch --parsable \
    --dependency=afterok:${JOB4} \
    --array=1-${N} \
    --job-name=busco_${BATCH_ID} \
    --time=6:00:00 --ntasks=1 --cpus-per-task=8 --mem=16G --partition=batch \
    --output="${LOGS}/busco_${BATCH_ID}_%a_%j.out" \
    --error="${LOGS}/busco_${BATCH_ID}_%a_%j.err" \
    --wrap="GID=\$(awk -v n=\${SLURM_ARRAY_TASK_ID} 'NR==n{print \$1}' ${MANIFEST}); \
            bash ${SCRIPTS_DIR}/05_busco.sh \"\${GID}\" ${BATCH_DIR}")

# JOB6 — rRNA/tRNA (array, parallel with BUSCO, depends on mapping)
JOB6=$(sbatch --parsable \
    --dependency=afterok:${JOB3} \
    --array=1-${N} \
    --job-name=rrna_${BATCH_ID} \
    --time=4:00:00 --ntasks=1 --cpus-per-task=8 --mem=16G --partition=batch \
    --output="${LOGS}/rrna_${BATCH_ID}_%a_%j.out" \
    --error="${LOGS}/rrna_${BATCH_ID}_%a_%j.err" \
    --wrap="GID=\$(awk -v n=\${SLURM_ARRAY_TASK_ID} 'NR==n{print \$1}' ${MANIFEST}); \
            bash ${SCRIPTS_DIR}/06_rrna_trna.sh \"\${GID}\" ${BATCH_DIR}")

# JOB7 — Combine metrics (single job, loops all genomes after arrays finish)
JOB7=$(sbatch --parsable \
    --dependency=afterok:${JOB1},afterany:${JOB5},afterany:${JOB6} \
    --job-name=combine_${BATCH_ID} \
    --time=2:00:00 --ntasks=1 --cpus-per-task=1 --mem=8G --partition=batch \
    --output="${LOGS}/combine_${BATCH_ID}_%j.out" \
    --error="${LOGS}/combine_${BATCH_ID}_%j.err" \
    --wrap="while IFS=\$'\t' read -r GID _; do
        echo \"--- \${GID}\"; cd ${SCRIPTS_DIR} && bash 07_combine_metrics.sh \"\${GID}\" ${BATCH_DIR}
    done < ${MANIFEST}")

# JOB8 — Update catalogue (single job, loops all genomes)
sbatch --parsable \
    --dependency=afterok:${JOB7} \
    --job-name=update_${BATCH_ID} \
    --time=1:00:00 --ntasks=1 --cpus-per-task=1 --mem=4G --partition=batch \
    --output="${LOGS}/update_${BATCH_ID}_%j.out" \
    --error="${LOGS}/update_${BATCH_ID}_%j.err" \
    --wrap="while IFS=\$'\t' read -r GID _; do
        python3 ${SCRIPTS_DIR}/update_catalogue.py \"\${GID}\"
    done < ${MANIFEST}" > /dev/null

echo "Submitted batch ${BATCH_ID}:"
echo "  JOB1 CheckM2 (batch):     ${JOB1}"
echo "  JOB2 GTDB-Tk (batch):     ${JOB2}"
echo "  JOB3 Map taxonomy:         ${JOB3}  (→ JOB2)"
echo "  JOB4 Download BUSCO:       ${JOB4}  (→ JOB3)"
echo "  JOB5 BUSCO       [1-${N}]: ${JOB5}  (→ JOB4)"
echo "  JOB6 rRNA/tRNA   [1-${N}]: ${JOB6}  (→ JOB3)"
echo "  JOB7 Combine     (all):    ${JOB7}  (→ JOB1+JOB5+JOB6)"
echo "  JOB8 Update      (all):    (→ JOB7)"
echo ""
echo "Monitor:  squeue -u \$USER"
echo "Logs:     ${LOGS}/"
echo "Batch:    ${BATCH_DIR}/"

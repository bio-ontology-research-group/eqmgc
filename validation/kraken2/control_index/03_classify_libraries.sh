#!/bin/bash
#SBATCH --job-name=kr2_ctrl_libs
#SBATCH --output=logs/kraken2/control_libraries_%j.out
#SBATCH --error=logs/kraken2/control_libraries_%j.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=1000G
#SBATCH --partition=largemem
#SBATCH --time=12:00:00
#
# The control on real reads. The per-read calls of the 550 libraries are not kept, so the first
# 100,000 read pairs of every library of the test set (validation/kraken2/test_550.txt) are
# classified once more against the GTDB index, the RAK-PR representative index and the control
# index, in one run per index (read names prefixed "<library>|"). 04_score_libraries.py applies the
# merge rule with either small index and splits the species-level gain as 08_split_refinement.py does.
#
# Usage:  sbatch validation/kraken2/control_index/03_classify_libraries.sh [PAIRS_PER_LIBRARY]
# Writes: results/validation/kraken2/control_libraries/{gtdb,eq,control}.kraken2.output.gz and .report
set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load kraken2/2.1.3 2>/dev/null || { source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate kraken2; }
PAIRS="${1:-100000}"
OUT="results/validation/kraken2/control_libraries"
W="$WORK_DIR/control_libraries_work"
T="${SLURM_CPUS_PER_TASK:-16}"
mkdir -p "$OUT" "$W" logs/kraken2
for k in 1 2; do
    : > "$W/all_R$k.fq"
    while read -r S; do
        F="$READS_DIR/${S}_R$k.fastq.gz"
        [ -s "$F" ] || { echo "no reads for $S"; exit 1; }
        zcat "$F" 2>/dev/null | head -n $((PAIRS * 4)) | awk -v p="$S" 'NR%4==1 {sub(/^@/, "@" p "|"); sub(/ .*/, "")} {print}' >> "$W/all_R$k.fq" || true
    done < validation/kraken2/test_550.txt
done
[ "$(wc -l < "$W/all_R1.fq")" -eq "$(wc -l < "$W/all_R2.fq")" ] || { echo "unequal mates"; exit 1; }
echo "$(date) $(( $(wc -l < "$W/all_R1.fq") / 4 )) read pairs from $(wc -l < validation/kraken2/test_550.txt) libraries"
for ARM in control eq gtdb; do
    case $ARM in gtdb) DB="$KRAKEN2_DB";; eq) DB="results/validation/kraken2/custom_db";; control) DB="results/validation/kraken2/control_db";; esac
    echo "$(date) kraken2 against $DB"
    kraken2 --db "$DB" --paired "$W/all_R1.fq" "$W/all_R2.fq" --threads "$T" \
            --output "$OUT/$ARM.kraken2.output" --report "$OUT/$ARM.kraken2.report"
    gzip -f "$OUT/$ARM.kraken2.output"
done
rm -f "$W"/all_R[12].fq
echo "$(date) done"

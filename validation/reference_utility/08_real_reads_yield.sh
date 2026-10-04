#!/bin/bash
#SBATCH --job-name=ru_real
#SBATCH --output=logs/reference_utility/real_%A_%a.out
#SBATCH --error=logs/reference_utility/real_%A_%a.err
#SBATCH --partition=largemem
#SBATCH --cpus-per-task=64
#SBATCH --mem=2900G
#SBATCH --time=3-00:00:00
#
# Empirical placement yield on the real soil metagenomes (§5.3): a fixed subsample of 1,000,000 read
# pairs per library (seqtk, seed 42) from each of the 551 libraries, mapped to one arm with the same
# minimap2 settings as the simulations, and counted per library under the same acceptance rule
# (primary alignment, identity >= 0.90, aligned fraction >= 0.90). Read origins are unknown, so this
# is yield, not accuracy. No alignment file is kept.
#
# Two stages. The subsampling is one array task per library on ordinary nodes; the mapping needs the
# whole reference in memory (large-memory node) and concatenates the per-library subsamples once.
#
# Usage:  sbatch --array=1-551 --partition=batch --cpus-per-task=2 --mem=4G --time=03:00:00 \
#             validation/reference_utility/08_real_reads_yield.sh subsample
#         sbatch validation/reference_utility/08_real_reads_yield.sh external|supplemented
# Reads:  $READS_DIR/<ID>_R{1,2}.fastq.gz for the IDs in validation/kraken2/cohort_551.txt
#         $WORK_DIR/reference_utility_work/<arm>_ref.fa.gz
# Writes: $WORK_DIR/reference_utility_work/real/<ID>_R{1,2}.fq.gz        (per-library subsample)
#         $WORK_DIR/reference_utility_work/real_R{1,2}.fq.gz             (concatenation, shared by both arms)
#         results/validation/reference_utility/<arm>.real_yield.tsv       (library, reads mapped, accepted, accepted_bases)
# Idempotent: existing subsamples and the concatenation are reused.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping
cd "$BASE_DIR"
MODE="${1:?subsample|external|supplemented}"
W="$WORK_DIR/reference_utility_work"
OUT="results/validation/reference_utility"
LIBS="validation/kraken2/cohort_551.txt"
N=1000000
mkdir -p logs/reference_utility "$OUT" "$W/real"

if [ "$MODE" = "subsample" ]; then
    ID=$(sed -n "${SLURM_ARRAY_TASK_ID}p" "$LIBS")
    [ -s "$W/real/${ID}_R2.fq.gz" ] && { echo "$ID: exists"; exit 0; }
    for k in 1 2; do
        seqtk sample -s42 "$READS_DIR/${ID}_R$k.fastq.gz" "$N" | awk -v p="$ID" 'NR%4==1 {sub(/^@/, "@" p "|")} {print}' | gzip -c > "$W/real/${ID}_R$k.fq.gz.tmp"
        mv "$W/real/${ID}_R$k.fq.gz.tmp" "$W/real/${ID}_R$k.fq.gz"
    done
    echo "$ID: $(( $(zcat "$W/real/${ID}_R1.fq.gz" | wc -l) / 4 )) pairs"
    exit 0
fi

ARM="$MODE"; REF="$W/${ARM}_ref.fa.gz"; T="${SLURM_CPUS_PER_TASK:-64}"
MISSING=$(while read -r ID; do [ -s "$W/real/${ID}_R2.fq.gz" ] || echo "$ID"; done < "$LIBS" | wc -l)
[ "$MISSING" -eq 0 ] || { echo "$MISSING libraries without a subsample: run the subsample array first"; exit 1; }
if [ ! -s "$W/real_R2.fq.gz" ]; then
    echo "$(date) concatenating $(wc -l < "$LIBS") subsamples"
    for k in 1 2; do
        while read -r ID; do cat "$W/real/${ID}_R$k.fq.gz"; done < "$LIBS" > "$W/real_R$k.fq.gz.tmp"
        mv "$W/real_R$k.fq.gz.tmp" "$W/real_R$k.fq.gz"
    done
fi

echo "$(date) mapping to $ARM"
minimap2 -ax sr -t "$T" -I 1000G "$REF" "$W/real_R1.fq.gz" "$W/real_R2.fq.gz" 2>> "logs/reference_utility/real_${ARM}.minimap2.log" \
  | samtools view -@ 8 -F 0x904 - \
  | awk -F'\t' -v OFS='\t' '
      { split($1, a, "|"); lib = a[1]; total[lib]++
        cig = $6; A = 0; AL = 0
        while (match(cig, /^[0-9]+[MIDNSHP=X]/)) { n = substr(cig, 1, RLENGTH - 1) + 0; op = substr(cig, RLENGTH, 1); cig = substr(cig, RLENGTH + 1)
            if (op ~ /[MI=X]/) { A += n; AL += n } else if (op == "D") A += n }
        nm = 0; for (i = 12; i <= NF; i++) if ($i ~ /^NM:i:/) nm = substr($i, 6) + 0
        rl = length($10)
        if (A > 0 && (A - nm) / A >= 0.90 && AL / rl >= 0.90) { acc[lib]++; accb[lib] += AL } }
      END { print "library", "reads_mapped_primary", "accepted", "accepted_bases"
            for (l in total) print l, total[l], acc[l] + 0, accb[l] + 0 }' \
  | sort > "$OUT/$ARM.real_yield.tsv"
echo "$(date) done: $(wc -l < "$OUT/$ARM.real_yield.tsv") rows -> $OUT/$ARM.real_yield.tsv"

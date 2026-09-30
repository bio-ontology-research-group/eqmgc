#!/bin/bash
#SBATCH --job-name=ru_real
#SBATCH --output=logs/reference_utility/real_%j.out
#SBATCH --error=logs/reference_utility/real_%j.err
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
# Usage:  sbatch validation/reference_utility/08_real_reads_yield.sh external|supplemented
# Reads:  $READS_DIR/<ID>_R{1,2}.fastq.gz for the IDs in validation/kraken2/cohort_551.txt
#         $WORK_DIR/reference_utility_work/<arm>_ref.fa.gz
# Writes: $WORK_DIR/reference_utility_work/real_R{1,2}.fq.gz      (shared subsample, built once)
#         results/validation/reference_utility/<arm>.real_yield.tsv  (library, reads, accepted, accepted_bases)

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping
cd "$BASE_DIR"
ARM="${1:?external|supplemented}"
W="$WORK_DIR/reference_utility_work"
OUT="results/validation/reference_utility"
REF="$W/${ARM}_ref.fa.gz"
T="${SLURM_CPUS_PER_TASK:-64}"
N=1000000
mkdir -p logs/reference_utility "$OUT"

if [ ! -s "$W/real_R1.fq.gz" ]; then
    echo "$(date) subsampling $N pairs per library"
    : > "$W/real_R1.fq.gz"; : > "$W/real_R2.fq.gz"
    while read -r ID; do
        for k in 1 2; do
            seqtk sample -s42 "$READS_DIR/${ID}_R$k.fastq.gz" "$N" | awk -v p="$ID" 'NR%4==1 {sub(/^@/, "@" p "|")} {print}' | gzip -c >> "$W/real_R$k.fq.gz"
        done
    done < validation/kraken2/cohort_551.txt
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

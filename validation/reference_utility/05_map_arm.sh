#!/bin/bash
#SBATCH --job-name=ru_map
#SBATCH --output=logs/reference_utility/map_%j.out
#SBATCH --error=logs/reference_utility/map_%j.err
#SBATCH --partition=largemem
#SBATCH --cpus-per-task=64
#SBATCH --mem=2900G
#SBATCH --time=3-00:00:00
#
# Map the simulated hold-out reads to one arm with minimap2 (short-read preset, identical settings for
# both arms). The whole reference is indexed in memory on a large-memory node (-I above the reference
# size, so no index batching); tied best alignments are retained (--secondary=yes -N 10) for the tie
# audit in the scoring step. The reads of all sets are passed as one pair of FASTQ files with the read
# names prefixed "<cluster>.s<seed>|" (same convention as validation/kraken2/heldout_accuracy).
#
# After mapping, the reference contigs that received any alignment are extracted and aligned to the
# held-out assemblies (asm20 preset) to build the coordinate projection used for scoring.
#
# Usage:  sbatch validation/reference_utility/05_map_arm.sh external|supplemented
# Reads:  $WORK_DIR/reference_utility_work/{external,supplemented}_ref.fa.gz (+ .fai)
#         $WORK_DIR/reference_utility_work/reads/*.fq.gz, holdouts/*.fa
# Writes: $WORK_DIR/reference_utility_work/reads_all_R{1,2}.fq.gz     (shared by both arms)
#         $WORK_DIR/reference_utility_work/<arm>.bam                   (unsorted, pairs adjacent)
#         $WORK_DIR/reference_utility_work/<arm>.hit_contigs.fa.gz, <arm>.projection.paf
#         results/validation/reference_utility/<arm>.mapping.log        (versions, command, counts)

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
[ -s "$REF.fai" ] || { echo "missing $REF(.fai)"; exit 1; }
mkdir -p logs/reference_utility "$OUT"
LOG="$OUT/$ARM.mapping.log"

if [ ! -s "$W/reads_all_R1.fq.gz" ]; then
    echo "$(date) concatenating read sets"
    : > "$W/reads_all_R1.fq.gz"; : > "$W/reads_all_R2.fq.gz"
    tail -n +2 "$OUT/simulated_reads.tsv" | awk -F'\t' '{print $1".s"$3}' | while read -r SET; do
        for k in 1 2; do
            zcat "$W/reads/${SET}_R$k.fq.gz" | awk -v p="$SET" 'NR%4==1 {sub(/^@/, "@" p "|")} {print}' | gzip -c >> "$W/reads_all_R$k.fq.gz"
        done
    done
fi

{
  echo "arm: $ARM"; echo "reference: $REF ($(wc -l < "$REF.fai") sequences, $(awk '{s+=$2} END{print s}' "$REF.fai") bp)"
  echo "minimap2: $(minimap2 --version)  samtools: $(samtools --version | head -1)"
  echo "command: minimap2 -ax sr -t $T -I 1000G --secondary=yes -N 10 $REF reads_all_R1.fq.gz reads_all_R2.fq.gz | samtools view -b"
  echo "start: $(date)"
} > "$LOG"

minimap2 -ax sr -t "$T" -I 1000G --secondary=yes -N 10 "$REF" "$W/reads_all_R1.fq.gz" "$W/reads_all_R2.fq.gz" 2>> "logs/reference_utility/map_${ARM}.minimap2.log" \
  | samtools view -@ 8 -b -o "$W/$ARM.bam" -
echo "mapping done: $(date)" >> "$LOG"
samtools flagstat -@ 8 "$W/$ARM.bam" >> "$LOG"

# projection: reference contigs hit by any alignment -> aligned to every held-out assembly
samtools view -@ 8 "$W/$ARM.bam" | awk '$3 != "*" {print $3}' | sort -u > "$W/$ARM.hit_contigs.txt"
samtools faidx "$REF" -r "$W/$ARM.hit_contigs.txt" | bgzip -@ 8 -c > "$W/$ARM.hit_contigs.fa.gz"
cat "$W"/holdouts/*.fa > "$W/holdouts_all.fa"
minimap2 -x asm20 -c -t "$T" "$W/holdouts_all.fa" "$W/$ARM.hit_contigs.fa.gz" > "$W/$ARM.projection.paf" 2>> "logs/reference_utility/map_${ARM}.minimap2.log"
echo "hit contigs: $(wc -l < "$W/$ARM.hit_contigs.txt"); projection alignments: $(wc -l < "$W/$ARM.projection.paf")" >> "$LOG"
echo "end: $(date)" >> "$LOG"
cat "$LOG"

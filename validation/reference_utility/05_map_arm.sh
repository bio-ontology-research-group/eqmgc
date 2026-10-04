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
# After mapping, the reference contigs that received any alignment are extracted, cut into 25 kb windows
# (20 kb step, so every read interval lies fully inside at least one window) and aligned to the held-out
# assemblies (asm20 preset, secondary alignments kept) to build the coordinate projection used for scoring;
# window coordinates are mapped back to contig coordinates. Windows let a mobile element align onto the
# hold-out's copy of it even when its contig as a whole aligns elsewhere, where a whole-contig chain
# would hide the element as an insertion.
# Idempotent: existing reads, BAM and hit-contig files are reused; the projection is rebuilt.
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

if [ ! -s "$W/$ARM.bam" ]; then
  {
    echo "arm: $ARM"; echo "reference: $REF ($(wc -l < "$REF.fai") sequences, $(awk '{s+=$2} END{print s}' "$REF.fai") bp)"
    echo "minimap2: $(minimap2 --version)  samtools: $(samtools --version | head -1)"
    echo "command: minimap2 -ax sr -t $T -I 1000G --secondary=yes -N 10 $REF reads_all_R1.fq.gz reads_all_R2.fq.gz | samtools view -b"
    echo "start: $(date)"
  } > "$LOG"
  minimap2 -ax sr -t "$T" -I 1000G --secondary=yes -N 10 "$REF" "$W/reads_all_R1.fq.gz" "$W/reads_all_R2.fq.gz" 2>> "logs/reference_utility/map_${ARM}.minimap2.log" \
    | samtools view -@ 8 -b -o "$W/$ARM.bam.tmp" - && mv "$W/$ARM.bam.tmp" "$W/$ARM.bam"
  echo "mapping done: $(date)" >> "$LOG"
  samtools flagstat -@ 8 "$W/$ARM.bam" >> "$LOG"
fi

# projection: reference contigs hit by any alignment -> 25 kb windows -> aligned to every held-out assembly
[ -s "$W/$ARM.hit_contigs.txt" ] || samtools view -@ 8 "$W/$ARM.bam" | awk '$3 != "*" {print $3}' | sort -u > "$W/$ARM.hit_contigs.txt"
[ -s "$W/$ARM.hit_contigs.fa.gz" ] || samtools faidx "$REF" -r "$W/$ARM.hit_contigs.txt" | bgzip -@ 8 -c > "$W/$ARM.hit_contigs.fa.gz"
[ -s "$W/holdouts_all.fa" ] || cat "$W"/holdouts/*.fa > "$W/holdouts_all.fa"
echo "projection: 25 kb windows (20 kb step) of the hit contigs, minimap2 -x asm20 -c --secondary=yes -N 10 -p 0.5 vs holdouts_all.fa; start $(date)" >> "$LOG"
python3 - "$W/$ARM.hit_contigs.fa.gz" <<'PY' \
  | minimap2 -x asm20 -c --secondary=yes -N 10 -p 0.5 -t "$T" "$W/holdouts_all.fa" - 2>> "logs/reference_utility/map_${ARM}.minimap2.log" \
  | awk -F'\t' -v OFS='\t' '{ i = index($1, "|w|"); off = substr($1, i + 3) + 0; $1 = substr($1, 1, i - 1); $3 += off; $4 += off; print }' > "$W/$ARM.projection.paf.tmp"
import gzip, sys
WIN, STEP = 25000, 20000
def emit(name, seq):
    L = len(seq); start = 0
    while True:
        end = min(start + WIN, L)
        sys.stdout.write(f">{name}|w|{start}\n{seq[start:end]}\n")
        if end >= L: break
        start += STEP
name, parts = None, []
with gzip.open(sys.argv[1], "rt") as fh:
    for line in fh:
        if line.startswith(">"):
            if name: emit(name, "".join(parts))
            name, parts = line[1:].split()[0], []
        else:
            parts.append(line.strip())
if name: emit(name, "".join(parts))
PY
mv "$W/$ARM.projection.paf.tmp" "$W/$ARM.projection.paf"
echo "hit contigs: $(wc -l < "$W/$ARM.hit_contigs.txt"); projection alignments: $(wc -l < "$W/$ARM.projection.paf")" >> "$LOG"
echo "end: $(date)" >> "$LOG"
cat "$LOG"

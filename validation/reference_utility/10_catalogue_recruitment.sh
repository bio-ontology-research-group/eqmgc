#!/bin/bash
#SBATCH --job-name=ru_recruit
#SBATCH --output=logs/reference_utility/recruit_%j.out
#SBATCH --error=logs/reference_utility/recruit_%j.err
#SBATCH --partition=batch
#SBATCH --cpus-per-task=32
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#
# Which catalogue genomes recruit real soil reads, per library: the fixed 1 M-pair subsample of each of
# the 551 libraries (step 8) mapped to the 722 catalogue genomes alone with the mapper and acceptance
# rule of the benchmark; accepted reads counted per library and catalogue genome. Used to see which
# species carry the real-read gain of step 8 and in which libraries the catalogue's species occur.
#
# Usage:  sbatch validation/reference_utility/10_catalogue_recruitment.sh    (after the step-8 subsample array)
# Reads:  $WORK_DIR/reference_utility_work/real/<ID>_R{1,2}.fq.gz (step 8 subsamples); catalogue.tsv and the
#         genome FASTAs named in data/metadata/ena_submission/{mags,assemblies}.tsv
# Writes: $WORK_DIR/reference_utility_work/catalogue_ref.fa.gz (722 genomes, PanSN names; deleted at the end)
#         results/validation/reference_utility/catalogue_recruitment.tsv (library, genome, accepted_reads) and a tracked copy
# Idempotent: existing subsamples are reused; the reference is rebuilt and removed.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping
cd "$BASE_DIR"
W="$WORK_DIR/reference_utility_work"; OUT="results/validation/reference_utility"; T="${SLURM_CPUS_PER_TASK:-32}"
LIBS="validation/kraken2/cohort_551.txt"; ENA="data/metadata/ena_submission"
mkdir -p logs/reference_utility "$OUT"

MISSING=$(while read -r ID; do [ -s "$W/real/${ID}_R2.fq.gz" ] || echo "$ID"; done < "$LIBS" | wc -l)
[ "$MISSING" -eq 0 ] || { echo "$MISSING libraries without a subsample: run 08_real_reads_yield.sh subsample first"; exit 1; }

echo "$(date) building the catalogue reference"
: > "$W/catalogue_ref.fa"
tail -n +2 catalogue.tsv | cut -f1 | while read -r GID; do
    P=$(awk -F'\t' -v g="$GID" 'NR>1 && $2==g {print $13; exit}' "$ENA/mags.tsv")
    [ -n "$P" ] || P=$(awk -F'\t' -v g="$GID" 'NR>1 && ($4==g || $4==g"_assembly") {print $11; exit}' "$ENA/assemblies.tsv")
    [ -s "$P" ] || { echo "$GID: FASTA not found"; exit 1; }
    awk -v g="$GID" '/^>/ {sub(/^>/, ""); split($0, h, " "); print ">" g "#1#" h[1]; next} {print}' "$P" >> "$W/catalogue_ref.fa"
done
bgzip -f -@ 8 "$W/catalogue_ref.fa"
echo "$(date) $(zcat "$W/catalogue_ref.fa.gz" | grep -c '^>') sequences; mapping $(wc -l < "$LIBS") subsamples"

while read -r ID; do cat "$W/real/${ID}_R1.fq.gz"; done < "$LIBS" > "$W/recruit_R1.fq.gz"
while read -r ID; do cat "$W/real/${ID}_R2.fq.gz"; done < "$LIBS" > "$W/recruit_R2.fq.gz"
minimap2 -ax sr -t "$T" "$W/catalogue_ref.fa.gz" "$W/recruit_R1.fq.gz" "$W/recruit_R2.fq.gz" 2>> "logs/reference_utility/recruit.minimap2.log" \
  | samtools view -@ 8 -F 0x904 - \
  | awk -F'\t' -v OFS='\t' '
      { split($1, a, "|"); lib = a[1]; split($3, g, "#"); genome = g[1]
        cig = $6; A = 0; AL = 0
        while (match(cig, /^[0-9]+[MIDNSHP=X]/)) { n = substr(cig, 1, RLENGTH - 1) + 0; op = substr(cig, RLENGTH, 1); cig = substr(cig, RLENGTH + 1)
            if (op ~ /[MI=X]/) { A += n; AL += n } else if (op == "D") A += n }
        nm = 0; for (i = 12; i <= NF; i++) if ($i ~ /^NM:i:/) nm = substr($i, 6) + 0
        if (A > 0 && (A - nm) / A >= 0.90 && AL / length($10) >= 0.90) acc[lib "\t" genome]++ }
      END { print "library", "genome", "accepted_reads"; for (k in acc) print k, acc[k] }' \
  | sort > "$OUT/catalogue_recruitment.tsv"
cp "$OUT/catalogue_recruitment.tsv" validation/reference_utility/catalogue_recruitment.tsv
rm -f "$W/catalogue_ref.fa.gz" "$W/recruit_R1.fq.gz" "$W/recruit_R2.fq.gz"
echo "$(date) done: $(wc -l < "$OUT/catalogue_recruitment.tsv") rows"

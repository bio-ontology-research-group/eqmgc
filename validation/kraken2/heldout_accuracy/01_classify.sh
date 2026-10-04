#!/bin/bash
#SBATCH --job-name=kr2_heldout
#SBATCH --output=logs/kraken2/heldout_%j.out
#SBATCH --error=logs/kraken2/heldout_%j.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=700G
#SBATCH --time=12:00:00
#
# Held-out classification accuracy: the simulated reads of the held-out genomes (known origin) are
# classified against the GTDB r226 index alone and against the RAK-PR representative database, exactly
# as the 550 real libraries were (01_kraken2_gtdb.sh, 03_kraken2_eq.sh). The merge rule of
# 04_merge_perread.py is then applied per read by 02_score.py.
#
# All read sets are concatenated into one pair of FASTQ files with the read names prefixed
# "<cluster>.s<seed>|", so the 645 GB GTDB index is loaded once.
#
# Usage:  sbatch validation/kraken2/heldout_accuracy/01_classify.sh [READSET_LIST]
#         READSET_LIST: file with one "<cluster>.s<seed>" per line; default = every set in
#         results/validation/reference_utility/simulated_reads.tsv
# Reads:  $WORK_DIR/reference_utility_work/reads/<set>_R{1,2}.fq.gz  (01_simulate_holdout_reads.sh)
#         $KRAKEN2_DB, results/validation/kraken2/custom_db
# Writes: $WORK_DIR/heldout_accuracy_work/{all_R1.fq.gz,all_R2.fq.gz}  (deleted on success)
#         results/validation/kraken2/heldout_accuracy/{gtdb,eq}.kraken2.output(.gz) and .report

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kraken2
cd "$BASE_DIR"

LIST="${1:-}"
R="$WORK_DIR/reference_utility_work/reads"
W="$WORK_DIR/heldout_accuracy_work"
OUT="results/validation/kraken2/heldout_accuracy"
EQ_DB="results/validation/kraken2/custom_db"
THREADS="${SLURM_CPUS_PER_TASK:-16}"
mkdir -p "$W" "$OUT" logs/kraken2
[ -r "$KRAKEN2_DB/taxo.k2d" ] || { echo "GTDB index not readable: $KRAKEN2_DB"; exit 1; }
[ -r "$EQ_DB/taxo.k2d" ] || { echo "representative index not readable: $EQ_DB"; exit 1; }

if [ -z "$LIST" ]; then
    LIST="$W/readsets.txt"
    tail -n +2 results/validation/reference_utility/simulated_reads.tsv | awk -F'\t' '{print $1".s"$3}' > "$LIST"
fi
N=$(wc -l < "$LIST")
echo "$(date) concatenating $N read sets"
: > "$W/all_R1.fq.gz"; : > "$W/all_R2.fq.gz"
while read -r SET; do
    for k in 1 2; do
        zcat "$R/${SET}_R$k.fq.gz" | awk -v p="$SET" 'NR%4==1 {sub(/^@/, "@" p "|")} {print}' | gzip -c >> "$W/all_R$k.fq.gz"
    done
done < "$LIST"

echo "$(date) kraken2 against GTDB ($KRAKEN2_DB)"
kraken2 --db "$KRAKEN2_DB" --paired "$W/all_R1.fq.gz" "$W/all_R2.fq.gz" --threads "$THREADS" --gzip-compressed \
        --output "$OUT/gtdb.kraken2.output" --report "$OUT/gtdb.kraken2.report"
echo "$(date) kraken2 against the RAK-PR database"
kraken2 --db "$EQ_DB" --paired "$W/all_R1.fq.gz" "$W/all_R2.fq.gz" --threads "$THREADS" --gzip-compressed \
        --output "$OUT/eq.kraken2.output" --report "$OUT/eq.kraken2.report"
gzip -f "$OUT/gtdb.kraken2.output" "$OUT/eq.kraken2.output"
rm -f "$W/all_R1.fq.gz" "$W/all_R2.fq.gz"
echo "$(date) done: $OUT"

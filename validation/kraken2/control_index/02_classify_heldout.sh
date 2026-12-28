#!/bin/bash
#SBATCH --job-name=kr2_ctrl_held
#SBATCH --output=logs/kraken2/control_heldout_%j.out
#SBATCH --error=logs/kraken2/control_heldout_%j.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#
# The simulated reads of the 49 hold-outs (validation/reference_utility/01_simulate_holdout_reads.sh,
# which is rerun here when the read files are gone; wgsim is seeded) against the control index.
# Read names carry the same "<cluster>.s<seed>|" prefix as in heldout_accuracy/01_classify.sh, so
# heldout_accuracy/03_score_own_species.py joins the calls to the stored GTDB calls by read name.
#
# Usage:  sbatch validation/kraken2/control_index/02_classify_heldout.sh
# Writes: results/validation/kraken2/heldout_accuracy/control.kraken2.output.gz and .report
set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load kraken2/2.1.3 samtools 2>/dev/null || { source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate kraken2; }
R="$WORK_DIR/reference_utility_work/reads"
OUT="results/validation/kraken2/heldout_accuracy"
DB="results/validation/kraken2/control_db"
T="${SLURM_CPUS_PER_TASK:-16}"
mkdir -p "$OUT" logs/kraken2 "$WORK_DIR/heldout_accuracy_work"
tail -n +2 results/validation/reference_utility/simulated_reads.tsv | awk -F'\t' '{print $1".s"$3}' > "$WORK_DIR/heldout_accuracy_work/readsets.txt"
P1="$WORK_DIR/heldout_accuracy_work/p1"; P2="$WORK_DIR/heldout_accuracy_work/p2"
rm -f "$P1" "$P2"; mkfifo "$P1" "$P2"
for k in 1 2; do
    ( while read -r SET; do zcat "$R/${SET}_R$k.fq.gz" | awk -v p="$SET" 'NR%4==1 {sub(/^@/, "@" p "|")} {print}'; done \
        < "$WORK_DIR/heldout_accuracy_work/readsets.txt" > "$WORK_DIR/heldout_accuracy_work/p$k" ) &
done
kraken2 --db "$DB" --paired "$P1" "$P2" --threads "$T" --output "$OUT/control.kraken2.output" --report "$OUT/control.kraken2.report"
wait; rm -f "$P1" "$P2"
gzip -f "$OUT/control.kraken2.output"

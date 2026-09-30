#!/bin/bash
#SBATCH --job-name=ru_simulate
#SBATCH --output=logs/reference_utility/simulate_%j.out
#SBATCH --error=logs/reference_utility/simulate_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#
# Simulated reads from the 49 held-out genomes, shared by the reference-utility test (this folder)
# and the held-out classification accuracy test (validation/kraken2/heldout_accuracy/).
#
# Same recipe as validation/pangenome/read_recovery/02_recover_one_cluster.sh: the held-out member is
# split out of the cluster's PanSN bundle, wgsim 2x150 bp, 20x, 0.5 % error, no extra mutations; the
# seed varies (42, 43, 44 = three simulation replicates). wgsim writes the origin of every read into
# its name (<contig>_<start>_<end>_...), which is the truth used by both tests.
#
# Usage:  bash validation/reference_utility/01_simulate_holdout_reads.sh [SEEDS] [CLUSTERS]
#         SEEDS    comma-separated, default 42,43,44
#         CLUSTERS comma-separated cluster ids, default = all 49 in the hold-out table
# Reads:  results/validation/pangenome/read_recovery_holdouts.tsv (cluster_id, rep_id, heldout_id)
#         results/pangenome/inputs/<CLUSTER>/<CLUSTER>.fa.gz (PanSN bundles)
# Writes: $WORK_DIR/reference_utility_work/holdouts/<CLUSTER>.fa            (held-out assembly, kept for the projection)
#         $WORK_DIR/reference_utility_work/reads/<CLUSTER>.s<SEED>_R{1,2}.fq.gz
#         results/validation/reference_utility/simulated_reads.tsv          (cluster, heldout, seed, n_pairs, genome_bp)
# Idempotent: existing read files are kept.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping
cd "$BASE_DIR"

SEEDS="${1:-42,43,44}"
ONLY="${2:-}"
HOLD="results/validation/pangenome/read_recovery_holdouts.tsv"
W="$WORK_DIR/reference_utility_work"
OUT="results/validation/reference_utility"
mkdir -p "$W/holdouts" "$W/reads" "$OUT" logs/reference_utility
TABLE="$OUT/simulated_reads.tsv"
[ -s "$TABLE" ] || echo -e "cluster\theldout\tseed\tn_pairs\tgenome_bp" > "$TABLE"

tail -n +2 "$HOLD" | while IFS=$'\t' read -r CLUSTER NMEM REP HELDOUT ANI PILOT; do
    if [ -n "$ONLY" ] && ! echo ",$ONLY," | grep -q ",$CLUSTER,"; then continue; fi
    BUNDLE="results/pangenome/inputs/$CLUSTER/$CLUSTER.fa.gz"
    HFA="$W/holdouts/$CLUSTER.fa"
    if [ ! -s "$HFA" ]; then
        [ -s "$BUNDLE.fai" ] || samtools faidx "$BUNDLE"
        awk -v g="$HELDOUT" 'index($1, g"#")==1 {print $1}' "$BUNDLE.fai" > "$W/holdouts/$CLUSTER.paths"
        samtools faidx "$BUNDLE" -r "$W/holdouts/$CLUSTER.paths" > "$HFA"
        samtools faidx "$HFA"
    fi
    LEN=$(awk '{s+=$2} END{print s}' "$HFA.fai")
    NREADS=$(( LEN * 20 / 300 ))
    for SEED in ${SEEDS//,/ }; do
        R1="$W/reads/${CLUSTER}.s${SEED}_R1.fq.gz"; R2="$W/reads/${CLUSTER}.s${SEED}_R2.fq.gz"
        if [ -s "$R1" ] && [ -s "$R2" ]; then continue; fi
        wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S "$SEED" "$HFA" "$W/tmp_$CLUSTER.$SEED.1.fq" "$W/tmp_$CLUSTER.$SEED.2.fq" > /dev/null 2>&1
        gzip -c "$W/tmp_$CLUSTER.$SEED.1.fq" > "$R1"; gzip -c "$W/tmp_$CLUSTER.$SEED.2.fq" > "$R2"
        rm -f "$W/tmp_$CLUSTER.$SEED".[12].fq
        grep -qP "^$CLUSTER\t$HELDOUT\t$SEED\t" "$TABLE" || echo -e "$CLUSTER\t$HELDOUT\t$SEED\t$NREADS\t$LEN" >> "$TABLE"
        echo "$CLUSTER seed $SEED: $NREADS pairs from $LEN bp"
    done
done
echo "Done: $(tail -n +2 "$TABLE" | wc -l) read sets listed in $TABLE"

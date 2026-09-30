#!/bin/bash
#SBATCH --job-name=gq_diamond
#SBATCH --output=logs/genome_quality/diamond_%A_%a.out
#SBATCH --error=logs/genome_quality/diamond_%A_%a.err
#SBATCH --array=1-722
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#
# Consensus-error check, step 2: best hit of every Bakta-predicted protein against the UniRef90-
# based protein sequence clusters shipped with Bakta 6.0 (DIAMOND 2.1.16, sensitive mode). The ratio
# of query length to hit length is the full-length signal used by step 3 (the IDEEL test:
# Watson & Warr 2019, Nat Biotechnol 37, 124).
#
# Usage:  sbatch validation/genome_quality/02_diamond_fulllength.sh     (array over catalogue.tsv rows)
#         bash   validation/genome_quality/02_diamond_fulllength.sh <row>
# Reads:  $WORK_DIR/genome_quality_work/proteins/<genome_id>.faa, $DIAMOND_DB (below)
# Writes: $WORK_DIR/genome_quality_work/hits/<genome_id>.tsv  (qseqid sseqid pident length qlen slen evalue bitscore)
# Idempotent: an existing hits file is kept.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load diamond/2.1.16
DIAMOND_DB="${DIAMOND_DB:-/ibex/reference/KSL/bakta/6.0/db/psc.dmnd}"
ROW="${1:-$SLURM_ARRAY_TASK_ID}"
GID=$(awk -F'\t' -v r="$ROW" 'NR==r+1 {print $1}' catalogue.tsv)
W="$WORK_DIR/genome_quality_work"
mkdir -p "$W/hits" logs/genome_quality
IN="$W/proteins/$GID.faa"; OUT="$W/hits/$GID.tsv"
[ -s "$IN" ] || { echo "$GID: no proteins (run step 1)"; exit 1; }
[ -s "$OUT" ] && { echo "$GID: exists"; exit 0; }
diamond blastp --db "$DIAMOND_DB" --query "$IN" --out "$OUT.tmp" --threads "${SLURM_CPUS_PER_TASK:-8}" \
    --sensitive --max-target-seqs 1 --evalue 1e-5 \
    --outfmt 6 qseqid sseqid pident length qlen slen evalue bitscore --quiet
mv "$OUT.tmp" "$OUT"
echo "$GID: $(cut -f1 "$OUT" | sort -u | wc -l) of $(grep -c '^>' "$IN") proteins with a hit"

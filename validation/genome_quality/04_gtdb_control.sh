#!/bin/bash
#SBATCH --job-name=gq_control
#SBATCH --output=logs/genome_quality/control_%A_%a.out
#SBATCH --error=logs/genome_quality/control_%A_%a.err
#SBATCH --array=1-112
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=02:00:00
#
# Consensus-error check, control: the same full-length protein measure on the GTDB r226 representative
# genome of the species of each catalogue representative with an exact GTDB species match (112 rows,
# gtdb_controls.tsv; public reference assemblies, mostly
# short-read or polished). Proteins are predicted with Prodigal 2.6.3 (single-genome mode, the
# predictor Bakta uses internally) and searched exactly as in step 2.
#
# Usage:  sbatch validation/genome_quality/04_gtdb_control.sh     (array over gtdb_controls.tsv rows)
#         bash   validation/genome_quality/04_gtdb_control.sh <row>
# Reads:  results/validation/genome_quality/gtdb_controls.tsv (species, accession, path), $DIAMOND_DB
# Writes: $WORK_DIR/genome_quality_work/controls/{proteins,hits}/<accession>.{faa,tsv}
# Idempotent: existing outputs are kept.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load prodigal/2.6.3 diamond/2.1.16
DIAMOND_DB="${DIAMOND_DB:-/ibex/reference/KSL/bakta/6.0/db/psc.dmnd}"
ROW="${1:-$SLURM_ARRAY_TASK_ID}"
LIST="results/validation/genome_quality/gtdb_controls.tsv"
ACC=$(awk -F'\t' -v r="$ROW" 'NR==r+1 {print $2}' "$LIST"); FA=$(awk -F'\t' -v r="$ROW" 'NR==r+1 {print $3}' "$LIST")
[ -s "$FA" ] || { echo "row $ROW: no genome file $FA"; exit 1; }
W="$WORK_DIR/genome_quality_work/controls"
mkdir -p "$W/proteins" "$W/hits" logs/genome_quality
PROT="$W/proteins/$ACC.faa"; HITS="$W/hits/$ACC.tsv"
if [ ! -s "$PROT" ]; then
    FNA="$W/proteins/$ACC.fna"                      # Prodigal needs a seekable file, not a stream
    zcat "$FA" > "$FNA"
    prodigal -q -a "$PROT.tmp" -o /dev/null -i "$FNA"
    mv "$PROT.tmp" "$PROT"; rm -f "$FNA"
fi
[ -s "$PROT" ] || { echo "$ACC: protein prediction produced nothing"; exit 1; }
if [ ! -s "$HITS" ]; then
    diamond blastp --db "$DIAMOND_DB" --query "$PROT" --out "$HITS.tmp" --threads "${SLURM_CPUS_PER_TASK:-8}" \
        --sensitive --max-target-seqs 1 --evalue 1e-5 \
        --outfmt 6 qseqid sseqid pident length qlen slen evalue bitscore --quiet
    mv "$HITS.tmp" "$HITS"
fi
[ -s "$HITS" ] || { echo "$ACC: DIAMOND produced nothing"; exit 1; }
echo "$ACC: $(cut -f1 "$HITS" | sort -u | wc -l) of $(grep -c '^>' "$PROT") proteins with a hit"

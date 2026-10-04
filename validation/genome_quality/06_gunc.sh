#!/bin/bash
#SBATCH --job-name=gq_gunc
#SBATCH --output=logs/genome_quality/gunc_%A_%a.out
#SBATCH --error=logs/genome_quality/gunc_%A_%a.err
#SBATCH --array=1-25
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#
# Chimerism check: GUNC 1.0.6 (Orakov et al. 2021, Genome Biol 22, 178) on the 722 catalogue genomes
# against the proGenomes 2.1 reference. GUNC calls genes with Prodigal, maps them to reference clades and
# scores how far the contigs of a genome separate into distinct lineages (clade separation score, CSS); a
# genome fails at CSS > 0.45 with a contamination portion above 0.05 at any taxonomic level. GUNC needs
# the contig of every gene, which Prodigal headers carry and Bakta locus tags do not, so the genome FASTA
# is the input, not the proteomes of step 1.
#
# Usage:  bash   validation/genome_quality/06_gunc.sh download   (once: fetches the 13 GB database)
#         sbatch validation/genome_quality/06_gunc.sh            (array: 25 chunks of 30 catalogue.tsv rows,
#                                                                 so each task reloads the database from page cache)
#         bash   validation/genome_quality/06_gunc.sh <chunk>
# Reads:  genome FASTAs named in data/metadata/ena_submission/{mags,assemblies}.tsv, the database
# Writes: $WORK_DIR/genome_quality_work/gunc/<genome_id>/GUNC.progenomes_2.1.maxCSS_level.tsv (+ all levels)
# Idempotent: an existing result is kept.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate gunc
cd "$BASE_DIR"
W="$WORK_DIR/genome_quality_work"
DB_DIR="$W/gunc_db"
mkdir -p "$W/gunc" "$DB_DIR" logs/genome_quality

if [ "${1:-}" = "download" ]; then
    gunc download_db "$DB_DIR"
    ls -la "$DB_DIR"
    exit 0
fi
DB=$(ls "$DB_DIR"/gunc_db_progenomes2.1.dmnd 2>/dev/null | head -1)
[ -n "$DB" ] || { echo "database missing: run '$0 download' first"; exit 1; }

ENA="data/metadata/ena_submission"
CHUNK="${1:-$SLURM_ARRAY_TASK_ID}"; SIZE=30
for GID in $(awk -F'\t' -v c="$CHUNK" -v s="$SIZE" 'NR>1 && NR-1>(c-1)*s && NR-1<=c*s {print $1}' catalogue.tsv); do
    OUT="$W/gunc/$GID"
    IN=$(awk -F'\t' -v g="$GID" 'NR>1 && $2==g {print $13; exit}' "$ENA/mags.tsv")
    [ -n "$IN" ] || IN=$(awk -F'\t' -v g="$GID" 'NR>1 && ($4==g || $4==g"_assembly") {print $11; exit}' "$ENA/assemblies.tsv")
    [ -s "$IN" ] || { echo "$GID: genome FASTA not found"; exit 1; }
    [ -s "$OUT/GUNC.progenomes_2.1.maxCSS_level.tsv" ] && { echo "$GID: exists"; continue; }
    mkdir -p "$OUT"
    ln -sfn "$(realpath "$IN")" "$OUT/$GID.fa"      # GUNC names the genome after the input file
    gunc run --input_fasta "$OUT/$GID.fa" --db_file "$DB" --threads "${SLURM_CPUS_PER_TASK:-8}" \
        --out_dir "$OUT" --detailed_output --temp_dir "$OUT" > "$OUT/gunc.log" 2>&1
    echo "$(date +%H:%M) $GID: $(tail -1 "$OUT/GUNC.progenomes_2.1.maxCSS_level.tsv" | cut -f1,4,5,8,9,13)"
done

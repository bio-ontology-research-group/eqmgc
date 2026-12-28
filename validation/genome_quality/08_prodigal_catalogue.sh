#!/bin/bash
#SBATCH --job-name=gq_prodigal
#SBATCH --output=logs/genome_quality/prodigal_%A_%a.out
#SBATCH --error=logs/genome_quality/prodigal_%A_%a.err
#SBATCH --array=1-37
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=08:00:00
#
# Consensus-error check with one gene caller on both arms: Prodigal 2.6.3 (single-genome mode) on
# each of the 722 catalogue genomes, searched exactly as the GTDB control genomes are
# (04_gtdb_control.sh). The genome sequence is the one Bakta annotated
# ($ANNOTATION_DIR/<track>/bakta/<id>/<id>.fna).
#
# One array task handles 20 genomes: their proteins are searched in one DIAMOND run, so the database
# is read once per task, and the hits are split per genome by a name prefix.
#
# Usage:  sbatch validation/genome_quality/08_prodigal_catalogue.sh     (37 tasks of 20 catalogue.tsv rows)
# Writes: $WORK_DIR/genome_quality_work/prodigal/{proteins,hits}/<genome_id>.{faa,tsv}
set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load prodigal/2.6.3 diamond/2.1.16
DIAMOND_DB="${DIAMOND_DB:-/ibex/reference/KSL/bakta/6.0/db/psc.dmnd}"
ANNOTATION_DIR="${ANNOTATION_DIR:-/ibex/scratch/projects/c2014/EmptyQuarter_Data/cultures/annotation}"
CHUNK="${1:-$SLURM_ARRAY_TASK_ID}"
W="$WORK_DIR/genome_quality_work/prodigal"
mkdir -p "$W/proteins" "$W/hits" "$W/chunks" logs/genome_quality
Q="$W/chunks/chunk_$CHUNK.faa"; : > "$Q"
TODO=""
for GID in $(awk -F'\t' -v c="$CHUNK" 'NR>1 && int((NR-2)/20)+1==c {print $1}' catalogue.tsv); do
    PROT="$W/proteins/$GID.faa"
    if [ ! -s "$PROT" ]; then
        FNA=""
        for cand in "$GID" "${GID}_assembly" "$GID.1"; do
            for track in enrichment isolates thermophilic; do
                f="$ANNOTATION_DIR/$track/bakta/$cand/$cand.fna"
                [ -s "$f" ] && { FNA="$f"; break 2; }
            done
        done
        [ -n "$FNA" ] || { echo "$GID: no genome sequence"; exit 1; }
        prodigal -q -a "$PROT.tmp" -o /dev/null -i "$FNA"; mv "$PROT.tmp" "$PROT"
    fi
    [ -s "$W/hits/$GID.tsv" ] && continue
    awk -v g="$GID" '/^>/ {sub(/^>/, ">" g "|"); sub(/ .*/, "")} {print}' "$PROT" >> "$Q"
    TODO="$TODO $GID"
done
[ -n "$TODO" ] || { echo "chunk $CHUNK: all hits exist"; exit 0; }
diamond blastp --db "$DIAMOND_DB" --query "$Q" --out "$Q.hits" --threads "${SLURM_CPUS_PER_TASK:-16}" \
    --sensitive --max-target-seqs 1 --evalue 1e-5 \
    --outfmt 6 qseqid sseqid pident length qlen slen evalue bitscore --quiet
for GID in $TODO; do
    awk -F'\t' -v OFS='\t' -v g="$GID|" 'index($1, g)==1 {$1=substr($1, length(g)+1); print}' "$Q.hits" > "$W/hits/$GID.tsv.tmp"
    mv "$W/hits/$GID.tsv.tmp" "$W/hits/$GID.tsv"
    echo "$GID: $(cut -f1 "$W/hits/$GID.tsv" | sort -u | wc -l) of $(grep -c '^>' "$W/proteins/$GID.faa") proteins with a hit"
done
rm -f "$Q" "$Q.hits"

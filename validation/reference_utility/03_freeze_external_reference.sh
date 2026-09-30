#!/bin/bash
#SBATCH --job-name=ru_freeze
#SBATCH --output=logs/reference_utility/freeze_%j.out
#SBATCH --error=logs/reference_utility/freeze_%j.err
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=24:00:00
#
# External reference arm, frozen: the GTDB release 226 bacterial representative genomes (136,646
# assemblies) from the local GTDB-Tk data package, with a manifest of accession, taxonomy, source
# file, size and MD5. Archaea are left out (the catalogue is bacterial); none of the study's own
# accessions is in GTDB r226 (checked 2026-09-30), so no exclusion list is needed.
# Sequences are renamed "<accession>#1#<contig>" (PanSN, as the local catalogue bundles).
#
# Usage:  sbatch validation/reference_utility/03_freeze_external_reference.sh
# Reads:  $GTDBTK_DB/skani/genome_paths.tsv, $GTDBTK_DB/taxonomy/bac120_taxonomy_r226_reps.tsv,
#         $GTDBTK_DB/skani/database/**/*.fna.gz
# Writes: $WORK_DIR/reference_utility_work/external_ref.fa.gz                (about 150 GB; deleted after the test)
#         results/validation/reference_utility/external_reference_manifest.tsv (136,646 rows)
#         results/validation/reference_utility/external_reference_manifest.md5 (digest of the manifest and of the FASTA)
# Idempotent: rerunning verifies the manifest count and skips the concatenation if the FASTA exists.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping          # bgzip + samtools faidx, so sequences can be extracted by name later
cd "$BASE_DIR"
W="$WORK_DIR/reference_utility_work"
OUT="results/validation/reference_utility"
mkdir -p "$W" "$OUT" logs/reference_utility
SK="$GTDBTK_DB/skani"
TAX="$GTDBTK_DB/taxonomy/bac120_taxonomy_r226_reps.tsv"
MANIFEST="$OUT/external_reference_manifest.tsv"
FASTA="$W/external_ref.fa.gz"

# accession (without RS_/GB_ prefix) -> taxonomy, bacteria only
awk -F'\t' '{acc=$1; sub(/^(RS_|GB_)/, "", acc); print acc"\t"$2}' "$TAX" | sort -k1,1 > "$W/bac_taxonomy.tsv"
NBAC=$(wc -l < "$W/bac_taxonomy.tsv")
echo "$(date) $NBAC bacterial representatives in $TAX"

if [ ! -s "$MANIFEST" ] || [ "$(tail -n +2 "$MANIFEST" | wc -l)" -ne "$NBAC" ]; then
    echo -e "accession\tgtdb_taxonomy\tsource_file\tbytes\tmd5" > "$MANIFEST"
    # genome_paths.tsv: "<file> <reldir> " -> accession = file without _genomic.fna.gz
    awk '{f=$1; a=f; sub(/_genomic\.fna\.gz$/, "", a); print a"\t"$2 f}' "$SK/genome_paths.tsv" | sort -k1,1 \
      | join -t $'\t' "$W/bac_taxonomy.tsv" - \
      | while IFS=$'\t' read -r ACC TAXO REL; do
            F="$SK/$REL"
            printf "%s\t%s\t%s\t%s\t%s\n" "$ACC" "$TAXO" "$REL" "$(stat -c %s "$F")" "$(md5sum "$F" | cut -d' ' -f1)"
        done >> "$MANIFEST"
    echo "$(date) manifest: $(tail -n +2 "$MANIFEST" | wc -l) rows"
fi
[ "$(tail -n +2 "$MANIFEST" | wc -l)" -eq "$NBAC" ] || { echo "manifest row count != $NBAC"; exit 1; }

if [ ! -s "$FASTA" ]; then
    echo "$(date) concatenating into $FASTA"
    tail -n +2 "$MANIFEST" | cut -f1,3 | while IFS=$'\t' read -r ACC REL; do
        zcat "$SK/$REL" | awk -v a="$ACC" '/^>/ {sub(/^>/, ""); split($0, h, " "); print ">" a "#1#" h[1]; next} {print}'
    done | bgzip -@ "${SLURM_CPUS_PER_TASK:-4}" -c > "$FASTA"
    samtools faidx "$FASTA"
    echo "$(date) FASTA done: $(stat -c %s "$FASTA") bytes, $(wc -l < "$FASTA.fai") sequences"
fi
{ md5sum "$MANIFEST"; md5sum "$FASTA"; } | sed "s#$BASE_DIR/##" > "$OUT/external_reference_manifest.md5"
echo "$(date) frozen: $(cat "$OUT/external_reference_manifest.md5")"

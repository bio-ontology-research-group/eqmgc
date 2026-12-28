#!/bin/bash
#SBATCH --job-name=kr2_ctrl_db
#SBATCH --output=logs/kraken2/control_db_%j.out
#SBATCH --error=logs/kraken2/control_db_%j.err
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#
# Control index for the refinement to species that GTDB already names. The RAK-PR representative
# index (02_build_eq_db.sh) holds one genome per taxon, so a read can reach species rank there
# because no sibling genome forces a shallower common ancestor. This index has the same structure
# without any catalogue sequence: the GTDB r226 representative genome of each of the 112 named
# species that a RAK-PR representative matches (validation/genome_quality/gtdb_controls.tsv), each
# under its GTDB species node, in the taxonomy of the RAK-PR index. Whatever the merge rule gains
# with this index is the gain of a sparse index; the difference to the RAK-PR index is the gain of
# the catalogue genomes.
#
# Usage:  sbatch validation/kraken2/control_index/01_build_control_db.sh
# Reads:  validation/genome_quality/gtdb_controls.tsv (species, gtdb_accession, path)
#         results/validation/kraken2/custom_db/taxonomy/{names,nodes}.dmp
# Writes: results/validation/kraken2/control_db/ (index, taxonomy, genome_taxid_map.tsv)
set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
module load kraken2/2.1.3 2>/dev/null || { source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate kraken2; }
SRC="results/validation/kraken2/custom_db"
DB="results/validation/kraken2/control_db"
LIST="validation/genome_quality/gtdb_controls.tsv"
mkdir -p "$DB/taxonomy" "$DB/prepared" logs/kraken2
cp "$SRC/taxonomy/names.dmp" "$SRC/taxonomy/nodes.dmp" "$DB/taxonomy/"
echo -e "accession\ttaxid\tspecies_name" > "$DB/genome_taxid_map.tsv"
tail -n +2 "$LIST" | while IFS=$'\t' read -r SPECIES ACC FA REP; do
    TAXID=$(awk -F'\t' -v sp="$SPECIES" '{n=$3; gsub(/^ +| +$/, "", n)} n == sp && $7 ~ /scientific name/ {t=$1; gsub(/ /, "", t); print t; exit}' "$DB/taxonomy/names.dmp")
    [ -n "$TAXID" ] || { echo "no taxid for $SPECIES"; exit 1; }
    [ -s "$FA" ] || { echo "no genome file $FA"; exit 1; }
    zcat "$FA" | sed "s/^>/>kraken:taxid|${TAXID}|/" > "$DB/prepared/$ACC.fa"
    echo -e "$ACC\t$TAXID\t$SPECIES" >> "$DB/genome_taxid_map.tsv"
done
N=$(tail -n +2 "$DB/genome_taxid_map.tsv" | wc -l)
[ "$N" -eq 112 ] || { echo "expected 112 genomes, mapped $N"; exit 1; }
for FA in "$DB"/prepared/*.fa; do kraken2-build --add-to-library "$FA" --db "$DB"; done
kraken2-build --build --db "$DB" --threads "${SLURM_CPUS_PER_TASK:-16}"
rm -rf "$DB/prepared"
ls -lh "$DB"/*.k2d

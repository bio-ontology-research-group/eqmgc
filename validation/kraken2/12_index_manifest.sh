#!/bin/bash
#SBATCH --job-name=kr2_manifest
#SBATCH --output=logs/kraken2/index_manifest_%j.out
#SBATCH --error=logs/kraken2/index_manifest_%j.err
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=08:00:00
#
# Identity of the GTDB Kraken2 index used by the benchmark (§5.2): every file of the index directory with
# size, modification time and MD5 digest, plus the build options Kraken2 recorded (k, l, masks, taxonomy
# nodes, table size). The 645 GB hash takes about an hour to digest.
#
# Usage:  sbatch validation/kraken2/12_index_manifest.sh
# Reads:  $KRAKEN2_DB/* (read access to the shared index is required)
# Writes: validation/kraken2/gtdb_index_manifest.tsv (tracked) and results/validation/kraken2/gtdb_index_manifest.tsv

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
OUT="validation/kraken2/gtdb_index_manifest.tsv"
mkdir -p logs/kraken2 results/validation/kraken2
[ -r "$KRAKEN2_DB/taxo.k2d" ] || { echo "index not readable: $KRAKEN2_DB"; exit 1; }
{
  echo -e "# index\t$KRAKEN2_DB"
  grep '^#' "$KRAKEN2_DB/inspect.txt" | sed 's/^# /# build: /'
  echo -e "file\tbytes\tmodified\tmd5"
  for f in "$KRAKEN2_DB"/*; do
      printf "%s\t%s\t%s\t%s\n" "$(basename "$f")" "$(stat -c %s "$f")" "$(stat -c %y "$f" | cut -d. -f1)" "$(md5sum "$f" | cut -d' ' -f1)"
  done
} > "$OUT.tmp"
mv "$OUT.tmp" "$OUT"
cp "$OUT" results/validation/kraken2/gtdb_index_manifest.tsv
echo "$(date) $(grep -c -v '^#' "$OUT") lines -> $OUT"

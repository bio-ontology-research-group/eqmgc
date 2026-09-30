#!/bin/bash
#SBATCH --job-name=ru_supplement
#SBATCH --output=logs/reference_utility/supplement_%j.out
#SBATCH --error=logs/reference_utility/supplement_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#
# Supplemented arm: the frozen external reference plus the local catalogue with every designated
# hold-out removed. Following the protocol (§5.3), the exclusion also drops assemblies from the same
# source culture as a hold-out (duplicate deposits of one culture, e.g. pilot and main-stage runs or
# ONT and PacBio assemblies of one enrichment); the per-cluster reduction below N-1 is recorded.
# Local sequences are the catalogue assemblies renamed "<genome_id>#1#<contig>" (PanSN, the same
# sequence content as the released graph bundles).
#
# Usage:  sbatch validation/reference_utility/04_build_supplemented_reference.sh
# Reads:  catalogue.tsv (genome_id, source_sample), inputs.tsv (genome_path), holdout_truth.tsv,
#         $WORK_DIR/reference_utility_work/external_ref.fa.gz (03)
# Writes: $WORK_DIR/reference_utility_work/local_ref.fa.gz          (673 or fewer genomes, bgzip + .fai)
#         $WORK_DIR/reference_utility_work/supplemented_ref.fa.gz   (external + local, bgzip + .fai)
#         results/validation/reference_utility/supplemented_exclusions.tsv (genome, reason, cluster)
#         results/validation/reference_utility/supplemented_composition.tsv (cluster, n_members, n_local_kept)

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping
cd "$BASE_DIR"
W="$WORK_DIR/reference_utility_work"
OUT="results/validation/reference_utility"
TRUTH="$OUT/holdout_truth.tsv"
EXT="$W/external_ref.fa.gz"
[ -s "$EXT.fai" ] || { echo "run 03_freeze_external_reference.sh first"; exit 1; }
mkdir -p logs/reference_utility

# exclusion set: hold-outs, plus every catalogue genome sharing a source culture with a hold-out
awk -F'\t' 'NR>1 {print $2"\t"$1}' "$TRUTH" | sort > "$W/holdout_ids.tsv"          # heldout -> cluster
awk -F'\t' 'NR>1 {print $1"\t"$2}' catalogue.tsv | sort > "$W/genome_source.tsv"   # genome -> source_sample
echo -e "genome_id\treason\tcluster" > "$OUT/supplemented_exclusions.tsv"
join -t $'\t' "$W/holdout_ids.tsv" "$W/genome_source.tsv" \
  | awk -F'\t' '{print $1"\theld_out\t"$2; src[$3]=$2} END{for (s in src) print "SRC\t"s"\t"src[s]}' > "$W/excl_tmp.tsv"
grep -v "^SRC" "$W/excl_tmp.tsv" >> "$OUT/supplemented_exclusions.tsv"
grep "^SRC" "$W/excl_tmp.tsv" | cut -f2,3 | sort > "$W/holdout_sources.tsv"        # source_sample -> cluster
awk -F'\t' 'NR==FNR {c[$1]=$2; next} ($2 in c) {print $1"\t"$2}' "$W/holdout_sources.tsv" "$W/genome_source.tsv" \
  | while IFS=$'\t' read -r G S; do
        grep -qP "^$G\t" "$OUT/supplemented_exclusions.tsv" || echo -e "$G\tsame_source_culture_as_holdout\t$(awk -F'\t' -v s="$S" '$1==s{print $2}' "$W/holdout_sources.tsv" | head -1)"
    done >> "$OUT/supplemented_exclusions.tsv"
cut -f1 "$OUT/supplemented_exclusions.tsv" | tail -n +2 | sort -u > "$W/excluded_ids.txt"
echo "$(date) excluded $(wc -l < "$W/excluded_ids.txt") genomes ($(grep -c held_out "$OUT/supplemented_exclusions.tsv") hold-outs)"

# local reference: every catalogue genome not excluded, PanSN-renamed
: > "$W/local_ref.fa"
n=0
while IFS=$'\t' read -r GID _; do
    [ "$GID" = "genome_id" ] && continue
    grep -qx "$GID" "$W/excluded_ids.txt" && continue
    FA=$(awk -F'\t' -v g="$GID" '($1==g || $1==g"_assembly") {print $2; exit}' inputs.tsv)
    [ -s "$FA" ] || { echo "no assembly for $GID"; exit 1; }
    if [[ "$FA" == *.gz ]]; then zcat "$FA"; else cat "$FA"; fi \
      | awk -v g="$GID" '/^>/ {sub(/^>/, ""); split($0, h, " "); print ">" g "#1#" h[1]; next} {print}' >> "$W/local_ref.fa"
    n=$((n+1))
done < catalogue.tsv
bgzip -f -@ 4 "$W/local_ref.fa" && samtools faidx "$W/local_ref.fa.gz"
echo "$(date) local reference: $n genomes, $(wc -l < "$W/local_ref.fa.gz.fai") sequences"

# per-cluster composition (members kept in the supplemented arm)
python3 - "$W/excluded_ids.txt" "$OUT/supplemented_composition.tsv" <<'EOF'
import csv, sys
from pathlib import Path
excl = set(Path(sys.argv[1]).read_text().split())
clusters = {}
for r in csv.DictReader(open("deposit/drep_clusters.tsv"), delimiter="\t"):
    mem = r["member_genome_ids"].split(",")
    clusters[r["cluster_id"]] = (len(mem), sum(m not in excl for m in mem))
with open(sys.argv[2], "w") as fh:
    fh.write("cluster\tn_members\tn_local_kept\n")
    for c, (n, k) in sorted(clusters.items()):
        fh.write(f"{c}\t{n}\t{k}\n")
EOF

# supplemented arm = external + local (bgzip streams concatenate)
cat "$EXT" "$W/local_ref.fa.gz" > "$W/supplemented_ref.fa.gz"
samtools faidx "$W/supplemented_ref.fa.gz"
echo "$(date) supplemented reference: $(wc -l < "$W/supplemented_ref.fa.gz.fai") sequences"

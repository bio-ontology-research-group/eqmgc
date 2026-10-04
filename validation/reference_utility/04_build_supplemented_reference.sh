#!/bin/bash
#SBATCH --job-name=ru_supplement
#SBATCH --output=logs/reference_utility/supplement_%j.out
#SBATCH --error=logs/reference_utility/supplement_%j.err
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=06:00:00
#
# Supplemented arm: the frozen external reference plus the local catalogue with every designated
# hold-out removed. Following the protocol (§5.3), the exclusion also drops duplicate deposits of a
# held-out strain: catalogue genomes from the same source culture AND the same species cluster as a
# hold-out (pilot and main-stage runs, ONT and PacBio assemblies of one enrichment), and, as the
# sequence-provenance leakage audit, every other member of the hold-out's cluster at or above
# IDENT_ANI (99.9 %) skani ANI to the hold-out: the same strain recovered from another culture.
# Sibling bins of other species from the same enrichment are not duplicates of the hold-out and stay;
# they are listed in the exclusions table with reason "same_culture_other_cluster_kept" for the audit.
# The per-cluster reduction below N-1 is recorded in supplemented_composition.tsv.
# Local sequences are the catalogue assemblies renamed "<genome_id>#1#<contig>" (PanSN, the same
# sequence content as the released graph bundles).
#
# Usage:  sbatch validation/reference_utility/04_build_supplemented_reference.sh
# Reads:  catalogue.tsv (genome_id, source_sample), inputs.tsv (genome_path), holdout_truth.tsv,
#         $WORK_DIR/reference_utility_work/external_ref.fa.gz (03), holdouts/<cluster>.fa (01); skani from the drep env
# Writes: $WORK_DIR/reference_utility_work/local_ref.fa.gz          (673 or fewer genomes, bgzip + .fai)
#         $WORK_DIR/reference_utility_work/supplemented_ref.fa.gz   (external + local, bgzip + .fai)
#         results/validation/reference_utility/supplemented_exclusions.tsv (genome, reason, cluster)
#         results/validation/reference_utility/supplemented_composition.tsv (cluster, n_members, n_local_kept)

set -euo pipefail
export LC_ALL=C                 # sort and join must agree on collation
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

# exclusion set: hold-outs, plus duplicates of a held-out strain (same source culture and same cluster)
python3 - "$TRUTH" "$OUT/supplemented_exclusions.tsv" "$W/excluded_ids.txt" <<'EOF'
import csv, sys
truth = {r["heldout"]: r["cluster"] for r in csv.DictReader(open(sys.argv[1]), delimiter="\t")}
# culture of each genome = the ENA sample alias of its assembly (catalogue.tsv source_sample is an
# assembly label such as D16_ont, which hides that D16_ont and D16_pb are one culture)
src = {}
for r in csv.DictReader(open("data/metadata/ena_submission/assemblies.tsv"), delimiter="\t"):
    src[r["ASSEMBLYNAME"].replace("_assembly", "")] = r["sample_alias"]
for r in csv.DictReader(open("data/metadata/ena_submission/mags.tsv"), delimiter="\t"):
    src[r["genome_id"]] = r["sample_alias"]
missing = [g for g in (r["genome_id"] for r in csv.DictReader(open("catalogue.tsv"), delimiter="\t")) if g not in src]
assert not missing, f"no culture alias for {missing[:5]}"
g2c = {}
for r in csv.DictReader(open("deposit/drep_clusters.tsv"), delimiter="\t"):
    for m in r["member_genome_ids"].split(","):
        g2c[m] = r["cluster_id"]
hold = {(src[h], c): h for h, c in truth.items()}            # (culture, cluster) -> hold-out
rows, excluded = [], set()
for h, c in sorted(truth.items()):
    rows.append((h, "held_out", c)); excluded.add(h)
for g in sorted(src):
    if g in truth:
        continue
    for (s, c), h in hold.items():
        if src[g] == s:
            if g2c.get(g) == c:
                rows.append((g, f"duplicate_of_holdout_{h}", c)); excluded.add(g)
            else:
                rows.append((g, f"same_culture_other_cluster_kept_(holdout_{h})", g2c.get(g, "")))
with open(sys.argv[2], "w") as fh:
    fh.write("genome_id\treason\tcluster\n")
    for r in rows:
        fh.write("\t".join(r) + "\n")
open(sys.argv[3], "w").write("\n".join(sorted(excluded)) + "\n")
print(f"excluded {len(excluded)} genomes: {len(truth)} hold-outs + {len(excluded) - len(truth)} duplicates; "
      f"{sum(r[1].startswith('same_culture_other') for r in rows)} sibling bins of other clusters kept")
EOF

# identical strains of a hold-out in other cultures: skani ANI of every hold-out against the remaining members
# of its cluster; members at or above IDENT_ANI are excluded (sequence-provenance leakage audit of the protocol)
IDENT_ANI="${IDENT_ANI:-99.9}"
ls "$W"/holdouts/*.fa > "$W/ident_holdouts.txt"
tail -n +2 catalogue.tsv | cut -f1 | grep -vxF -f "$W/excluded_ids.txt" | while read -r GID; do
    awk -F'\t' -v g="$GID" '($1==g || $1==g"_assembly" || $1==g".1") {print g"\t"$2; exit}' inputs.tsv
done > "$W/ident_members.tsv"
cut -f2 "$W/ident_members.tsv" > "$W/ident_members.txt"
conda run -n drep skani dist -t "${SLURM_CPUS_PER_TASK:-4}" -s 95 --ql "$W/ident_holdouts.txt" --rl "$W/ident_members.txt" -o "$W/ident.skani.tsv" > /dev/null
python3 - "$TRUTH" "$W/ident_members.tsv" "$W/ident.skani.tsv" "$IDENT_ANI" "$OUT/supplemented_exclusions.tsv" "$W/excluded_ids.txt" <<'EOF'
import csv, os, sys
truth, members, skani, thr, excl_tsv, excl_ids = sys.argv[1:]
thr = float(thr)
cluster_of_holdout = {r["cluster"]: r["heldout"] for r in csv.DictReader(open(truth), delimiter="\t")}
path2id = dict(line.rstrip("\n").split("\t")[::-1] for line in open(members))
g2c = {}
for r in csv.DictReader(open("deposit/drep_clusters.tsv"), delimiter="\t"):
    for m in r["member_genome_ids"].split(","):
        g2c[m] = r["cluster_id"]
new = []
for r in csv.DictReader(open(skani), delimiter="\t"):
    c = os.path.basename(r["Query_file"]).replace(".fa", ""); g = path2id[r["Ref_file"]]
    if g2c.get(g) == c and float(r["ANI"]) >= thr:
        new.append((g, f"identical_strain_of_holdout_{cluster_of_holdout[c]}_ANI{float(r['ANI']):.2f}", c))
with open(excl_tsv, "a") as fh:
    for row in sorted(new):
        fh.write("\t".join(row) + "\n")
with open(excl_ids, "a") as fh:
    for row in sorted(new):
        fh.write(row[0] + "\n")
print(f"identical strains (ANI >= {thr}) excluded: {len(new)} genomes in {len({r[2] for r in new})} clusters")
EOF

# local reference: every catalogue genome not excluded, PanSN-renamed
: > "$W/local_ref.fa"
n=0
while IFS=$'\t' read -r GID _; do
    [ "$GID" = "genome_id" ] && continue
    grep -qx "$GID" "$W/excluded_ids.txt" && continue
    FA=$(awk -F'\t' -v g="$GID" '($1==g || $1==g"_assembly" || $1==g".1") {print $2; exit}' inputs.tsv)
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

#!/bin/bash
#SBATCH --job-name=vcf_concord
#SBATCH --output=logs/vcf_concordance/vcf_concord_%A_%a.out
#SBATCH --error=logs/vcf_concordance/vcf_concord_%A_%a.err
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=12:00:00
#SBATCH --array=1-61

# Concordance of the released decomposed VCFs with assembly-to-assembly calls.
# For every non-representative member of a cluster, the member's SNVs in the released decomposed VCF
# (results/pangenome/release/vcf/<SC>.decomposed.vcf, genotype column of that member) are compared with
# the SNVs called from the member's assembly aligned to the representative (minimap2 -cx asm10 --cs,
# paftools.js call -l 1000 -L 1000, the truth recipe of variant_calling/01_call_one_cluster.sh). Both
# sides pass through one bcftools norm (-f rep.fa -m -any -a -c w); a match is an exact
# CHROM/POS/REF/ALT inside the evaluable region (paftools' R lines: representative bases covered by
# exactly one member contig). Recall = matched / truth SNVs, precision = matched / VCF SNVs, both
# counted inside the evaluable region.
#
# Usage (from the repo root):
#   mkdir -p logs/vcf_concordance
#   sbatch validation/pangenome/02_vcf_concordance.sh                 # one task per qualifying cluster
#   ONLY=SC_001,SC_005 sbatch --array=1-2 validation/pangenome/02_vcf_concordance.sh   # subset
#   bash validation/pangenome/02_vcf_concordance.sh <array_idx>       # one cluster without SLURM
#   bash validation/pangenome/02_vcf_concordance.sh collect           # merge per-cluster tables
# Reads:  results/pangenome/qualifying_clusters.tsv, results/pangenome/inputs/<SC>/<SC>.fa.gz,
#         results/pangenome/release/vcf/<SC>.decomposed.vcf
# Writes: results/validation/pangenome/vcf_concordance/<SC>.tsv   (one row per member; idempotent: members
#         already in the table are skipped)
#         collect: results/validation/pangenome/vcf_concordance_results.tsv, summary.md, and the tracked
#         copy validation/pangenome/vcf_concordance_results.tsv
# Heavy intermediates in $WORK_DIR/vcf_concordance_work/<SC>, deleted when the cluster is done.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"

OUT_DIR="results/validation/pangenome/vcf_concordance"
mkdir -p "$OUT_DIR"

if [ "${1:-}" = "collect" ]; then
    python3 - "$OUT_DIR" <<'EOF'
import csv, glob, os, statistics, sys
out_dir = sys.argv[1]
rows = []
for f in sorted(glob.glob(f"{out_dir}/SC_*.tsv")):
    rows += list(csv.DictReader(open(f), delimiter="\t"))
cols = ["cluster", "member", "evaluable_bp", "truth_snvs", "vcf_snvs", "matched", "recall", "precision"]
with open(f"{out_dir}_results.tsv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t"); w.writeheader(); w.writerows(rows)
tr = sum(int(r["truth_snvs"]) for r in rows); vc = sum(int(r["vcf_snvs"]) for r in rows); m = sum(int(r["matched"]) for r in rows)
rec = [float(r["recall"]) for r in rows if int(r["truth_snvs"]) > 0]
pre = [float(r["precision"]) for r in rows if int(r["vcf_snvs"]) > 0]
clusters = sorted({r["cluster"] for r in rows})
with open(f"{out_dir}/summary.md", "w") as fh:
    fh.write("# SNV concordance of the released decomposed VCFs with assembly-to-assembly calls\n\n")
    fh.write(f"{len(rows)} members in {len(clusters)} clusters; exact CHROM/POS/REF/ALT inside the evaluable region.\n\n")
    fh.write(f"| metric | value |\n|---|---|\n| truth SNVs (pooled) | {tr:,} |\n| VCF SNVs (pooled) | {vc:,} |\n| matched | {m:,} |\n")
    fh.write(f"| pooled recall | {100*m/tr:.2f} % |\n| pooled precision | {100*m/vc:.2f} % |\n")
    fh.write(f"| per-member recall, median [min, max] | {100*statistics.median(rec):.2f} % [{100*min(rec):.2f}, {100*max(rec):.2f}] |\n")
    fh.write(f"| per-member precision, median [min, max] | {100*statistics.median(pre):.2f} % [{100*min(pre):.2f}, {100*max(pre):.2f}] |\n")
print(f"{len(rows)} members, {len(clusters)} clusters: recall {100*m/tr:.2f} %, precision {100*m/vc:.2f} % (pooled); "
      f"median per member {100*statistics.median(rec):.2f} % / {100*statistics.median(pre):.2f} %")
EOF
    cp -p "${OUT_DIR}_results.tsv" validation/pangenome/vcf_concordance_results.tsv
    echo "wrote ${OUT_DIR}_results.tsv, ${OUT_DIR}/summary.md and the tracked copy"
    exit 0
fi

TASK="${SLURM_ARRAY_TASK_ID:-${1:?usage: bash 02_vcf_concordance.sh <array_idx>|collect}}"
T="${SLURM_CPUS_PER_TASK:-8}"
IDX="results/pangenome/qualifying_clusters.tsv"
if [ -n "${ONLY:-}" ]; then   # the index has CRLF line endings: strip the CR
    CID=$(echo "$ONLY" | tr ',' '\n' | sed -n "${TASK}p")
    read -r REP MEMBERS < <(tr -d '\r' < "$IDX" | awk -F'\t' -v c="$CID" '$2 == c {print $5, $6}')
else
    read -r CID REP MEMBERS < <(tr -d '\r' < "$IDX" | awk -F'\t' -v i="$TASK" '$1 == i {print $2, $5, $6}')
fi
[ -n "${CID:-}" ] || { echo "ERROR: no cluster for index $TASK"; exit 1; }

BUNDLE="results/pangenome/inputs/${CID}/${CID}.fa.gz"
VCF="results/pangenome/release/vcf/${CID}.decomposed.vcf"
TABLE="${OUT_DIR}/${CID}.tsv"
W="${WORK_DIR}/vcf_concordance_work/${CID}"
mkdir -p "$W"
[ -s "$TABLE" ] || printf "cluster\tmember\tevaluable_bp\ttruth_snvs\tvcf_snvs\tmatched\trecall\tprecision\n" > "$TABLE"

source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping                      # minimap2 2.28, paftools.js/k8, samtools
PAFTOOLS="$(command -v paftools.js)"
BCF="$CONDA_BASE/envs/pggb/bin/bcftools"
BGZIP="$CONDA_BASE/envs/pggb/bin/bgzip"
MINLEN=1000

echo "=== ${CID}: representative ${REP} ==="
zcat "$BUNDLE" | grep '^>' | sed 's/^>//' | grep "^${REP}#" > "$W/rep.paths"
samtools faidx "$BUNDLE" -r "$W/rep.paths" > "$W/rep.fa"; samtools faidx "$W/rep.fa"

# released decomposed VCF, normalised once for the cluster (same rule as the truth)
if [ ! -s "$W/release.norm.vcf.gz" ]; then
    "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Oz -o "$W/release.norm.vcf.gz" "$VCF" 2> "$W/norm_release.log"
    "$BCF" index -f "$W/release.norm.vcf.gz"
fi

for M in $(echo "$MEMBERS" | tr ',' ' '); do
    [ "$M" = "$REP" ] && continue
    if awk -F'\t' -v m="$M" 'NR > 1 && $2 == m {f = 1} END {exit !f}' "$TABLE"; then
        echo "-- $M: already in the table, skipping"; continue
    fi
    K="$W/$M"; mkdir -p "$K"
    zcat "$BUNDLE" | grep '^>' | sed 's/^>//' | grep "^${M}#" > "$K/member.paths"
    samtools faidx "$BUNDLE" -r "$K/member.paths" > "$K/member.fa"
    minimap2 -cx asm10 --cs -t "$T" "$W/rep.fa" "$K/member.fa" 2> "$K/mm2.log" | sort -k6,6 -k8,8n > "$K/truth.paf"
    k8 "$PAFTOOLS" call -l $MINLEN -L $MINLEN -f "$W/rep.fa" -s "$M" "$K/truth.paf" > "$K/truth.raw.vcf" 2> "$K/paftools.log"
    k8 "$PAFTOOLS" call -l $MINLEN -L $MINLEN "$K/truth.paf" 2>/dev/null \
      | awk -F'\t' '$1=="R"{print $2"\t"$3"\t"$4}' | sort -k1,1 -k2,2n > "$K/evaluable.bed"
    "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Oz -o "$K/truth.norm.vcf.gz" "$K/truth.raw.vcf" 2> "$K/norm_truth.log"
    "$BCF" view -v snps -H "$K/truth.norm.vcf.gz" | cut -f1,2,4,5 > "$K/truth.snvs"
    "$BCF" view -s "$M" --min-ac 1 -v snps -H "$W/release.norm.vcf.gz" | cut -f1,2,4,5 > "$K/vcf.snvs"
    python3 - "$K" "$CID" "$M" "$TABLE" <<'EOF'
import sys, bisect
k, cid, m, table = sys.argv[1:5]
bed = {}
for l in open(f"{k}/evaluable.bed"):
    c, s, e = l.split("\t")[:3]; bed.setdefault(c, []).append((int(s), int(e)))
starts = {c: [s for s, _ in sorted(v)] for c, v in bed.items()}; ends = {c: [e for _, e in sorted(v)] for c, v in bed.items()}
def inside(c, pos):   # BED half-open, VCF 1-based
    if c not in starts: return False
    i = bisect.bisect_right(starts[c], pos - 1) - 1
    return i >= 0 and pos - 1 < ends[c][i]
def load(p):
    s = set()
    for l in open(p):
        c, pos, ref, alt = l.rstrip("\n").split("\t")
        if len(ref) == 1 and len(alt) == 1 and inside(c, int(pos)): s.add((c, int(pos), ref, alt))
    return s
truth, vcf = load(f"{k}/truth.snvs"), load(f"{k}/vcf.snvs")
matched = len(truth & vcf); ev = sum(e - s for v in bed.values() for s, e in v)
rec = matched / len(truth) if truth else 0.0; pre = matched / len(vcf) if vcf else 0.0
with open(table, "a") as fh:
    fh.write(f"{cid}\t{m}\t{ev}\t{len(truth)}\t{len(vcf)}\t{matched}\t{rec:.4f}\t{pre:.4f}\n")
print(f"-- {m}: evaluable {ev:,} bp, truth {len(truth):,}, vcf {len(vcf):,}, matched {matched:,}, recall {rec:.4f}, precision {pre:.4f}")
EOF
    rm -rf "$K"
done

rm -rf "$W"
echo "done: $TABLE"

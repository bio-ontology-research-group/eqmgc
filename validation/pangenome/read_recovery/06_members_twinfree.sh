#!/bin/bash
#SBATCH --job-name=rr_twinfree
#SBATCH --output=logs/read_recovery/twinfree_%A_%a.out
#SBATCH --error=logs/read_recovery/twinfree_%A_%a.err
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#
# Read-recovery test, members arm without same-strain twins of the hold-out.
#
# The members arm of 02_recover_one_cluster.sh maps the hold-out reads to the N-1 remaining members as one
# linear multi-FASTA. Some remaining members are the same strain as the hold-out; this worker removes them
# and repeats ONLY that arm, with the reads, minimap2 parameters and identity gate of 02_recover_one_cluster.sh.
# Twins = the rows of validation/reference_utility/supplemented_exclusions.tsv for this cluster whose reason
# starts with "identical_strain_of_holdout" (skani ANI >= 99.9 %) or "duplicate_of_holdout" (same culture);
# a twin can be the representative, which is then removed from the members FASTA too.
# The representative arm is recomputed on the regenerated reads as a check: its gated count must equal the
# original metrics.tsv (field 13), which proves the reads are the original ones.
#
# Usage (from the repo root):
#   bash validation/pangenome/read_recovery/06_members_twinfree.sh <CLUSTER>
#   mkdir -p logs/read_recovery
#   ONLY=SC_048,SC_059 sbatch --array=1-2 validation/pangenome/read_recovery/06_members_twinfree.sh
# Reads:  results/validation/pangenome/read_recovery_holdouts.tsv, results/pangenome/inputs/<CLUSTER>/<CLUSTER>.fa.gz,
#         validation/reference_utility/supplemented_exclusions.tsv, results/validation/pangenome/read_recovery/<CLUSTER>/metrics.tsv
# Writes: results/validation/pangenome/read_recovery_twinfree/<CLUSTER>/{metrics.tsv,multi.flagstat,lin.flagstat,twins.txt}
#         (one metrics row: cluster, heldout, rep, n_twins_removed, rep_is_twin, n_members_used, total_reads,
#          multi_gated, lin_gated, lin_gated_original); a cluster with no member left gets n_members_used 0 and NA counts.
# Heavy intermediates (reads, BAMs, FASTAs) in $WORK_DIR/read_recovery_twinfree_work/<CLUSTER>/, deleted at the end.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
cd "$BASE_DIR"

if [ -n "${1:-}" ]; then
    CLUSTER="$1"
else
    IFS=, read -r -a LIST <<<"${ONLY:?set ONLY=<comma-separated cluster ids> for an array run}"
    CLUSTER="${LIST[$((SLURM_ARRAY_TASK_ID-1))]:?no cluster for task ${SLURM_ARRAY_TASK_ID}}"
fi
T="${SLURM_CPUS_PER_TASK:-8}"

HOLD="results/validation/pangenome/read_recovery_holdouts.tsv"
EXCL="validation/reference_utility/supplemented_exclusions.tsv"
ORIG="results/validation/pangenome/read_recovery/${CLUSTER}/metrics.tsv"
BUNDLE="results/pangenome/inputs/${CLUSTER}/${CLUSTER}.fa.gz"
OUT="results/validation/pangenome/read_recovery_twinfree/${CLUSTER}"
W="$WORK_DIR/read_recovery_twinfree_work/${CLUSTER}"
mkdir -p "$OUT" "$W"

REP=$(awk -F'\t' -v c="$CLUSTER" '$1==c{print $3}' "$HOLD")
HELDOUT=$(awk -F'\t' -v c="$CLUSTER" '$1==c{print $4}' "$HOLD")
[ -n "$REP" ] && [ -n "$HELDOUT" ] || { echo "FATAL: $CLUSTER not in $HOLD" >&2; exit 1; }

# --- twins of the hold-out in this cluster -----------------------------------
awk -F'\t' -v c="$CLUSTER" '$3==c && ($2 ~ /^identical_strain_of_holdout/ || $2 ~ /^duplicate_of_holdout/){print $1}' \
    "$EXCL" | sort -u > "$OUT/twins.txt"
NTW=$(wc -l < "$OUT/twins.txt")
REP_TWIN=$(grep -qxF "$REP" "$OUT/twins.txt" && echo 1 || echo 0)

# --- split bundle: held-out / representative / remaining minus twins (as 02_recover_one_cluster.sh) ----
awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/heldout.paths"
awk -v g="$REP"     -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/rep.paths"
awk -v g="$HELDOUT" -v twf="$OUT/twins.txt" -F'\t' 'FILENAME==twf{tw[$1]; next}
    index($1, g"#")!=1 { split($1, p, "#"); if (!(p[1] in tw)) print $1 }' "$OUT/twins.txt" "${BUNDLE}.fai" > "$W/members.paths"
[ -s "$W/heldout.paths" ] && [ -s "$W/rep.paths" ] || { echo "FATAL: path split empty" >&2; exit 1; }
NUSE=$( (cut -d'#' -f1 "$W/members.paths" | sort -u | grep -c .) || true)
LIN_ORIG=$(cut -f13 "$ORIG")

if [ "$NUSE" -eq 0 ]; then
    printf "%s\t%s\t%s\t%s\t%s\t0\tNA\tNA\tNA\t%s\n" "$CLUSTER" "$HELDOUT" "$REP" "$NTW" "$REP_TWIN" "$LIN_ORIG" > "$OUT/metrics.tsv"
    rm -rf "$W"; echo "DONE $CLUSTER (no member left)"; exit 0
fi

conda activate mapping   # minimap2 2.28, samtools 1.22.1 with wgsim, bgzip
samtools faidx "$BUNDLE" -r "$W/heldout.paths" > "$W/heldout.fa"
samtools faidx "$BUNDLE" -r "$W/rep.paths"     > "$W/rep.fa"
samtools faidx "$BUNDLE" -r "$W/members.paths" > "$W/members.fa"
bgzip -f "$W/members.fa"; samtools faidx "$W/members.fa.gz"

# --- regenerate the reads: identical wgsim command and seed to 02_recover_one_cluster.sh ---------
samtools faidx "$W/heldout.fa"
LEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/heldout.fa.fai")
NREADS=$(( LEN * 20 / 300 ))
wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S 42 \
      "$W/heldout.fa" "$W/r1.fq" "$W/r2.fq" > /dev/null 2>&1

# --- members arm, twins removed (same minimap2 call as arm 2) ----------------
minimap2 -ax sr -t "$T" "$W/members.fa.gz" "$W/r1.fq" "$W/r2.fq" 2> "$OUT/minimap2_multi.log" \
  | samtools sort -@ 4 -o "$W/multi.bam" -
samtools flagstat "$W/multi.bam" > "$OUT/multi.flagstat"
# --- representative arm on the same reads: check that the reads are the original ones ------------
minimap2 -ax sr -t "$T" "$W/rep.fa" "$W/r1.fq" "$W/r2.fq" 2> "$OUT/minimap2.log" \
  | samtools sort -@ 4 -o "$W/lin.bam" -
samtools flagstat "$W/lin.bam" > "$OUT/lin.flagstat"

# --- matched quality gate: verbatim from 02_recover_one_cluster.sh -----------
GATE=0.90
gated_bam() {  # primary, mapped alignments passing GATE
  samtools view -F 0x904 "$1" | awk -v gate="$GATE" '
    { nm = -1
      for (i = 12; i <= NF; i++) if ($i ~ /^NM:i:/) { split($i, a, ":"); nm = a[3] }
      if (nm < 0) next
      alen = 0; num = ""
      for (j = 1; j <= length($6); j++) { c = substr($6, j, 1)
        if (c ~ /[0-9]/) num = num c
        else { if (c ~ /[MIDX=]/) alen += num + 0; num = "" } }
      if (alen > 0 && (alen - nm) / alen >= gate) g++ }
    END { print g + 0 }'
}
TOT=$(awk '/primary$/{print $1; exit}' "$OUT/multi.flagstat")
ORIG_TOT=$(cut -f5 "$ORIG")
[ "$TOT" = "$ORIG_TOT" ] || { echo "FATAL: $TOT reads, original run had $ORIG_TOT" >&2; exit 1; }
MUL_GATED=$(gated_bam "$W/multi.bam")
LIN_GATED=$(gated_bam "$W/lin.bam")

printf "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" "$CLUSTER" "$HELDOUT" "$REP" "$NTW" "$REP_TWIN" "$NUSE" \
  "$TOT" "$MUL_GATED" "$LIN_GATED" "$LIN_ORIG" > "$OUT/metrics.tsv"
rm -rf "$W"
echo "DONE $CLUSTER"

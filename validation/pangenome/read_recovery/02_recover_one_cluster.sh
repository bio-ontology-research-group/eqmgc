#!/bin/bash
# Read-recovery worker — one leave-one-out comparison for one cluster. Plain bash core
# (the sbatch array driver is 03_sbatch_array.sh). Run from the repo root.
#
# Usage: bash validation/pangenome/read_recovery/02_recover_one_cluster.sh <CLUSTER> <HELDOUT> <REP>
#
# THREE ARMS, all on the same simulated reads: (1) the single representative
# FASTA, (2) the same N-1 remaining members as a plain linear multi-FASTA, and
# (3) the PGGB graph of those N-1 members. Arm 2 is the control that separates a
# graph-structure effect from a more-reference-sequence effect; only arm3 > arm2
# supports a graph claim. Every arm is also counted under one matched identity
# gate (GATE, default 0.90) so giraffe and minimap2 are measured the same way.
#
# Steps: split the PanSN member bundle into held-out / remaining / representative;
# rebuild the graph from the remaining members (same PGGB parameters as the
# release: -p 90 -s 5000 -k 23); simulate 20x 2x150 bp reads from the held-out
# genome (wgsim, 0.5% error, no extra mutations); map linearly to the
# representative (minimap2 sr) and to the leave-one-out graph (vg giraffe);
# write one metrics row. Work dir is deleted except metrics + stats files.
set -euo pipefail

CLUSTER="${1:?cluster id}"; HELDOUT="${2:?held-out genome id}"; REP="${3:?representative id}"
T="${SLURM_CPUS_PER_TASK:-8}"

source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
VG="$PWD/validation/pangenome/tools/vg"
BUNDLE="results/pangenome/inputs/${CLUSTER}/${CLUSTER}.fa.gz"
W="results/validation/pangenome/${RUN:-read_recovery}/${CLUSTER}"
mkdir -p "$W"

conda activate mapping   # minimap2 2.28, samtools 1.22.1 with wgsim, bgzip

# --- split bundle by PanSN prefix -------------------------------------------
awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/heldout.paths"
awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")!=1{print $1}' "${BUNDLE}.fai" > "$W/remaining.paths"
awk -v g="$REP"     -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/rep.paths"
[ -s "$W/heldout.paths" ] && [ -s "$W/rep.paths" ] || { echo "FATAL: path split empty" >&2; exit 1; }
samtools faidx "$BUNDLE" -r "$W/heldout.paths"   > "$W/heldout.fa"
samtools faidx "$BUNDLE" -r "$W/remaining.paths" > "$W/remaining.fa"
samtools faidx "$BUNDLE" -r "$W/rep.paths"       > "$W/rep.fa"
bgzip -f "$W/remaining.fa"; samtools faidx "$W/remaining.fa.gz"
NREM=$(cut -d'#' -f1 "$W/remaining.paths" | sort -u | wc -l)

# --- rebuild leave-one-out graph --------------------------------------------
conda activate pggb
pggb -i "$W/remaining.fa.gz" -o "$W/pggb" -t "$T" -p 90 -s 5000 -k 23 -n "$NREM" > "$W/pggb.log" 2>&1
GFA=$(ls "$W"/pggb/*.smooth.final.gfa | head -1)

# --- simulate reads from the held-out genome --------------------------------
conda activate mapping
samtools faidx "$W/heldout.fa"
LEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/heldout.fa.fai")
NREADS=$(( LEN * 20 / 300 ))
wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S 42 \
      "$W/heldout.fa" "$W/r1.fq" "$W/r2.fq" > /dev/null 2>&1

# --- linear mapping to the representative -----------------------------------
minimap2 -ax sr -t "$T" "$W/rep.fa" "$W/r1.fq" "$W/r2.fq" 2> "$W/minimap2.log" \
  | samtools sort -@ 4 -o "$W/lin.bam" -
samtools flagstat "$W/lin.bam" > "$W/lin.flagstat"
# keep the ID (indel) section too: identity comparable to vg's needs indel counts,
# and the BAM is deleted below, so anything not kept here cannot be recomputed.
samtools stats "$W/lin.bam" | grep -E '^(SN|ID)' > "$W/lin.stats"
LIN_TOT=$(awk '/primary$/{print $1; exit}' "$W/lin.flagstat")
LIN_MAP=$(awk '/primary mapped /{print $1; exit}' "$W/lin.flagstat")
LIN_ERR=$(awk -F'\t' '$2=="error rate:"{print $3}' "$W/lin.stats")

# --- arm 2: the SAME N-1 genomes as a plain linear multi-FASTA ---------------
# The control that separates "graphs help" from "more reference sequence helps":
# arm 3 (graph) must beat THIS, not just the single representative.
minimap2 -ax sr -t "$T" "$W/remaining.fa.gz" "$W/r1.fq" "$W/r2.fq" 2> "$W/minimap2_multi.log" \
  | samtools sort -@ 4 -o "$W/multi.bam" -
samtools flagstat "$W/multi.bam" > "$W/multi.flagstat"
MUL_TOT=$(awk '/primary$/{print $1; exit}' "$W/multi.flagstat")
MUL_MAP=$(awk '/primary mapped /{print $1; exit}' "$W/multi.flagstat")

# --- matched quality gate: same rule for every arm --------------------------
# A read counts only if its alignment is >=GATE identity over the aligned block.
# Without this, giraffe (which reports low-identity placements) and minimap2
# (which drops them) are not measuring the same thing.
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
LIN_GATED=$(gated_bam "$W/lin.bam")
MUL_GATED=$(gated_bam "$W/multi.bam")

# --- graph mapping with vg giraffe ------------------------------------------
"$VG" autoindex -w giraffe -g "$GFA" -p "$W/idx" -t "$T" > "$W/vg_index.log" 2>&1
"$VG" giraffe -Z "$W/idx.giraffe.gbz" -f "$W/r1.fq" -f "$W/r2.fq" -t "$T" > "$W/aln.gam" 2> "$W/vg_map.log"
"$VG" stats -a "$W/aln.gam" > "$W/gam.stats" 2>&1
G_TOT=$(awk -F': ' '/Total alignments:/{print $2}' "$W/gam.stats")
G_ALN=$(awk -F': ' '/Total aligned:/{print $2}' "$W/gam.stats")
# identity = matches / (matches + substitutions + insertions + deletions)
G_ID=$(awk '/^Matches:/{m=$2} /^Substitutions:/{s=$2} /^Insertions:/{i=$2} /^Deletions:/{d=$2} \
            END{printf "%.6f", m/(m+s+i+d)}' "$W/gam.stats")
# same GATE as the two BAM arms, from vg's own per-alignment identity
G_GATED=$("$VG" view -aj "$W/aln.gam" \
  | grep -o '"identity"[: ]*[0-9.]*' | grep -o '[0-9.]*$' \
  | awk -v gate="$GATE" '$1>=gate{g++} END{print g+0}')

printf "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" \
  "$CLUSTER" "$HELDOUT" "$REP" "$NREM" \
  "$LIN_TOT" "$LIN_MAP" "$LIN_ERR" "$G_TOT" "$G_ALN" "$G_ID" \
  "$MUL_TOT" "$MUL_MAP" "$LIN_GATED" "$MUL_GATED" "$G_GATED" > "$W/metrics.tsv"

# --- cleanup: keep metrics + small stats/logs only --------------------------
rm -rf "$W/pggb" "$W"/idx* "$W/aln.gam" "$W"/r1.fq "$W"/r2.fq \
       "$W/lin.bam" "$W/multi.bam" "$W"/heldout.fa* "$W"/remaining.* "$W"/rep.fa* "$W"/*.paths
echo "DONE $CLUSTER"

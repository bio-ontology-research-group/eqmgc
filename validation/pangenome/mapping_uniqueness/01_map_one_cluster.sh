#!/bin/bash
# Mapping-uniqueness worker — one cluster. Plain bash core (the sbatch array driver is
# 02_sbatch_array.sh). Run from the repo root.
#
# Usage: bash validation/pangenome/mapping_uniqueness/01_map_one_cluster.sh \
#          <CLUSTER> <REP> <MEMBER> <ANI> <N_MEMBERS> <SOURCE>
#
# QUESTION. A single representative genome places reads uniquely but lacks the species'
# accessory sequence. A concatenated FASTA of all members contains everything but is
# redundant, so reads from sequence shared between members have several equally good
# placements and get mapping quality 0. The graph collapses shared sequence into one path
# and should be both complete and unique. This measures that on the RELEASED graphs.
#
# THREE REFERENCES, one set of reads (simulated from one non-representative member):
#   (a) rep    the representative's contigs, pulled from the bundle by PanSN prefix
#   (b) multi  all members' contigs concatenated = the full input bundle, unchanged
#   (c) graph  the released *.smooth.final.gfa, indexed with vg autoindex -w giraffe
# The query member IS in (b) and (c) by design: this test measures placement, not
# completeness — completeness is the read-recovery test, which holds the member out.
#
# Reads: wgsim exactly as read_recovery/02_recover_one_cluster.sh (2x150 bp, 20x,
# -e 0.005 -r 0 -R 0 -X 0 -S 42), so for the 49 read-recovery clusters they are the same
# reads. Mapping: minimap2 -ax sr for (a) and (b), vg giraffe for (c).
#
# Metrics per reference, counted once per read (not per pair) over all simulated reads:
#   records     one per read: BAM primary (-F 0x900, unmapped kept), GAM one per read
#   mapped      BAM flag 0x4 clear / GAM path.mapping non-empty
#   recovered   identity >= GATE over the aligned block; BAM (alen-NM)/alen from CIGAR
#               [MIDX=] and NM, GAM vg's own per-alignment identity — the same rule as
#               read_recovery/02_recover_one_cluster.sh, applied identically to both
#   mapq20      mapping quality >= 20; BAM column 5, GAM mapping_quality from vg view -aj
#   rec_mapq20  recovered AND mapq20 — the discriminating column
#   mapq0       mapped with mapping quality 0 (multi-mapping); reported for all three
#               references, since intra-genome repeats give some MAPQ 0 everywhere
# vg filter -q 20 is not used: identity and mapping quality are needed jointly per read,
# and a filter pass cannot express the AND.
#
# Heavy intermediates live in $WORK_DIR/mapping_uniqueness_work/<CLUSTER> and are deleted on
# success, kept on failure. Only metrics.tsv, the flagstats and the small logs land in the repo
# results tree.
set -euo pipefail

CLUSTER="${1:?cluster id}"; REP="${2:?representative id}"; MEMBER="${3:?query member id}"
ANI="${4:?ani to rep}"; NMEM="${5:?n members}"; SOURCE="${6:?holdout|ani_min}"
T="${SLURM_CPUS_PER_TASK:-8}"
GATE="${GATE:-0.90}"
source "${BASE_DIR:-.}/config.sh"
VG="$PWD/validation/pangenome/tools/vg"
BUNDLE="results/pangenome/inputs/${CLUSTER}/${CLUSTER}.fa.gz"

# NREADS_CAP is a debug knob only: it caps the read count so the worker finishes in
# minutes. A capped run is written to a dryrun_ directory that 03_collect.py never reads.
TAG="$CLUSTER"
[ -n "${NREADS_CAP:-}" ] && TAG="dryrun_${CLUSTER}"
W="$WORK_DIR/mapping_uniqueness_work/${TAG}"
OUT="results/validation/pangenome/mapping_uniqueness/${TAG}"

[ -s "$BUNDLE" ] && [ -s "${BUNDLE}.fai" ] || { echo "FATAL: bundle/fai missing for $CLUSTER" >&2; exit 1; }
GFA=$(ls results/pangenome/graphs/"$CLUSTER"/*.smooth.final.gfa)
[ -s "$GFA" ] || { echo "FATAL: no released GFA for $CLUSTER" >&2; exit 1; }

rm -rf "$W"; mkdir -p "$W" "$OUT"
export TMPDIR="$W"           # vg autoindex and samtools scratch
trap '[ $? -eq 0 ] && rm -rf "$W" || echo "KEPT work dir $W"' EXIT

source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate mapping    # minimap2 2.28, samtools 1.22.1 with wgsim

# --- references (a) and the query member's contigs, by PanSN prefix -----------
awk -v g="$REP"    -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/rep.paths"
awk -v g="$MEMBER" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/member.paths"
[ -s "$W/rep.paths" ] && [ -s "$W/member.paths" ] || { echo "FATAL: PanSN split empty" >&2; exit 1; }
samtools faidx "$BUNDLE" -r "$W/rep.paths"    > "$W/rep.fa"
samtools faidx "$BUNDLE" -r "$W/member.paths" > "$W/member.fa"
samtools faidx "$W/member.fa"

# --- reads: same simulation as the read-recovery worker ----------------------
LEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/member.fa.fai")
NREADS=$(( LEN * 20 / 300 ))
if [ -n "${NREADS_CAP:-}" ] && [ "$NREADS" -gt "$NREADS_CAP" ]; then NREADS="$NREADS_CAP"; fi
wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S 42 \
      "$W/member.fa" "$W/r1.fq" "$W/r2.fq" > /dev/null 2>&1
# wgsim splits -N across contigs with rounding, so on a multi-contig assembly it emits a
# few pairs more or fewer than asked. Count what it actually wrote; that is the denominator.
NR_TOTAL=$(( $(wc -l < "$W/r1.fq") / 4 + $(wc -l < "$W/r2.fq") / 4 ))

# --- one metrics pass over a BAM: records mapped recovered mapq20 rec_mapq20 mapq0 ---
bam_metrics() {
  samtools view -F 0x900 "$1" | awk -v gate="$GATE" '
    { n++
      if (int($2/4)%2 == 1) next          # 0x4 unmapped
      m++
      mq = $5 + 0
      if (mq >= 20) q++
      if (mq == 0) z++
      nm = -1
      for (i = 12; i <= NF; i++) if ($i ~ /^NM:i:/) { split($i, a, ":"); nm = a[3] }
      if (nm < 0) next
      alen = 0; num = ""
      for (j = 1; j <= length($6); j++) { c = substr($6, j, 1)
        if (c ~ /[0-9]/) num = num c
        else { if (c ~ /[MIDX=]/) alen += num + 0; num = "" } }
      if (alen > 0 && (alen - nm) / alen >= gate) { r++; if (mq >= 20) rq++ } }
    END { printf "%d %d %d %d %d %d\n", n+0, m+0, r+0, q+0, rq+0, z+0 }'
}

# --- (a) representative contigs ----------------------------------------------
minimap2 -ax sr -t "$T" "$W/rep.fa" "$W/r1.fq" "$W/r2.fq" 2> "$W/minimap2_rep.log" \
  | samtools view -b -o "$W/rep.bam" -
samtools flagstat "$W/rep.bam" > "$OUT/rep.flagstat"
read -r A_N A_MAP A_REC A_Q A_RQ A_Z <<<"$(bam_metrics "$W/rep.bam")"

# --- (b) all members concatenated = the full input bundle --------------------
minimap2 -ax sr -t "$T" "$BUNDLE" "$W/r1.fq" "$W/r2.fq" 2> "$W/minimap2_multi.log" \
  | samtools view -b -o "$W/multi.bam" -
samtools flagstat "$W/multi.bam" > "$OUT/multi.flagstat"
read -r B_N B_MAP B_REC B_Q B_RQ B_Z <<<"$(bam_metrics "$W/multi.bam")"

# --- (c) the released graph ---------------------------------------------------
"$VG" autoindex -w giraffe -g "$GFA" -p "$W/idx" -t "$T" > "$OUT/vg_index.log" 2>&1
# -Z only: giraffe finds the minimizer/distance indexes autoindex wrote beside the gbz
# (naming differs between vg releases), which is how read_recovery/02 invokes it.
"$VG" giraffe -Z "$W/idx.giraffe.gbz" -f "$W/r1.fq" -f "$W/r2.fq" -t "$T" \
      > "$W/aln.gam" 2> "$OUT/vg_giraffe.log"
"$VG" stats -a "$W/aln.gam" > "$OUT/gam.stats" 2>&1

cat > "$W/gam_metrics.py" <<'PY'
import json, sys
gate = float(sys.argv[1])
n = m = r = q = rq = z = 0
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    a = json.loads(line)
    n += 1
    p = a.get("path") or {}
    if not p.get("mapping"):
        continue                      # unmapped: giraffe emits the read with no path
    m += 1
    mq = int(a.get("mapping_quality", 0) or 0)   # protobuf JSON omits zero fields
    idy = float(a.get("identity", 0.0) or 0.0)
    if mq >= 20:
        q += 1
    if mq == 0:
        z += 1
    if idy >= gate:
        r += 1
        if mq >= 20:
            rq += 1
print(n, m, r, q, rq, z)
PY
read -r C_N C_MAP C_REC C_Q C_RQ C_Z <<<"$("$VG" view -aj "$W/aln.gam" | python3 "$W/gam_metrics.py" "$GATE")"

# --- cross-checks: one record per simulated read everywhere ------------------
G_ALN=$(awk -F': ' '/Total aligned:/{print $2}' "$OUT/gam.stats")
{ echo "nreads_requested=$(( NREADS * 2 )) n_reads=$NR_TOTAL"
  echo "rep_records=$A_N multi_records=$B_N gam_records=$C_N"
  echo "gam_mapped_python=$C_MAP vg_stats_total_aligned=$G_ALN"; } > "$OUT/crosscheck.txt"
[ "$A_N" -eq "$NR_TOTAL" ] && [ "$B_N" -eq "$NR_TOTAL" ] && [ "$C_N" -eq "$NR_TOTAL" ] \
  || { echo "FATAL: record counts differ from $NR_TOTAL reads (see $OUT/crosscheck.txt)" >&2; exit 1; }
[ "$C_MAP" -eq "${G_ALN:-0}" ] || echo "WARN: gam mapped $C_MAP vs vg stats $G_ALN" >> "$OUT/crosscheck.txt"

# --- one self-contained row ---------------------------------------------------
{ printf "cluster_id\tn_members\trep_id\tmember_id\tani_to_rep\tsource\tn_reads"
  for p in rep multi graph; do
    printf "\t%s_mapped\t%s_recovered\t%s_mapq20\t%s_rec_mapq20\t%s_mapq0" "$p" "$p" "$p" "$p" "$p"
  done; printf "\n"
  printf "%s\t%s\t%s\t%s\t%s\t%s\t%s" "$CLUSTER" "$NMEM" "$REP" "$MEMBER" "$ANI" "$SOURCE" "$NR_TOTAL"
  printf "\t%s\t%s\t%s\t%s\t%s" "$A_MAP" "$A_REC" "$A_Q" "$A_RQ" "$A_Z"
  printf "\t%s\t%s\t%s\t%s\t%s" "$B_MAP" "$B_REC" "$B_Q" "$B_RQ" "$B_Z"
  printf "\t%s\t%s\t%s\t%s\t%s\n" "$C_MAP" "$C_REC" "$C_Q" "$C_RQ" "$C_Z"
} > "$OUT/metrics.tsv"

echo "DONE $CLUSTER  reads=$NR_TOTAL  rec_mapq20 rep=$A_RQ multi=$B_RQ graph=$C_RQ  mapq0 multi=$B_Z graph=$C_Z"

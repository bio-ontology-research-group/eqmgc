#!/bin/bash
# Linear structural-variant control for the variant-calling test — one cluster.
# Run from the repo root:
#   bash validation/pangenome/variant_calling/06_linear_sv_control.sh <CLUSTER> <HELDOUT> <REP>
#
# Question: arms L/G0/G showed the graph genotyping shared SVs (>= 50 bp) far better than the
# linear representative, but arm L used bcftools, which cannot call SVs. Would a real linear
# SV caller with the same prior knowledge do as well? Two extra arms, same reads, same single
# linear representative:
#   D   Delly discovery                 delly sr -g rep.fa -o D.bcf lin.bam
#   Dg  Delly genotyping of KNOWN sites  delly sr -g rep.fa -v sites.bcf -o Dg.bcf lin.bam
#       sites.bcf = the SVs the OTHER cluster members carry against the representative, i.e.
#       exactly the prior knowledge the graph arm G0 has (G0 can only genotype alleles the
#       N-1 members carry), expressed as a linear site list. D vs Dg vs G0 therefore separates
#       "the caller can see SVs at all" from "the prior knows where the SVs are" from
#       "the graph carries the alternative sequence".
#
# Two deviations from the brief, both forced by Delly 2.6.0:
#  1. `delly call` no longer exists; the short-read command is `delly sr` (same options,
#     including -v for genotyping a known site list).
#  2. Delly 2.6.0 refuses hand-made site records: with a site BCF built from panel_alleles.tsv.gz
#     it exits with "Delly genotyping requires local SV assembly (INFO/CONSENSUS) and breakpoint
#     (INFO/CONSBP) introduced in delly v1.1.7!" and writes 0 records. This happens with
#     DEL-only, INS-only and single-record files, with CONSENSUS+CONSBP present in both header
#     and records (conventions read off Delly's own output), and also when Delly's own header is
#     pasted onto those records — so it is the records Delly rejects, not the header. Delly's own
#     discovery BCF is accepted as a site list, with or without sample columns.
#     The site list is therefore produced by Delly itself, in Delly's format, from the same
#     information: `delly asm` on the other members' assemblies aligned to the representative.
#     The hand-made panel site list is still written (sites_handmade.vcf.gz) as the record of
#     what was rejected; 06b_make_sv_sites.py builds it.
#
# rep.fa / the simulated reads / lin.bam are regenerated with the identical recipe of
# 01_call_one_cluster.sh (same bundle, same wgsim seed 42, same minimap2 -ax sr in the
# mapping env => minimap2 2.28), because 01 deletes its work dir. Delly needs an @RG SM tag,
# which minimap2 does not write: lin.rg.bam is lin.bam with a read group stamped on by
# `samtools addreplacerg` — the alignment records themselves are untouched.
#
# Heavy intermediates go to $WORK_DIR/sv_control_work (WORK_DIR from config.sh).
# Env knobs:
#   KEEP=1           keep the work dir on success (dev iteration; steps are resumable)
#   REDO_PREP=1      rebuild reads/BAM even if they are already in the work dir
#   FORCE=1          recompute even if Dg.vcf.gz exists
set -euo pipefail

CLUSTER="${1:?cluster id}"; HELDOUT="${2:?held-out genome id}"; REP="${3:?representative id}"
T="${SLURM_CPUS_PER_TASK:-8}"
source "${BASE_DIR:-.}/config.sh"
REPO="$PWD"
VC="$REPO/results/validation/pangenome/variant_calling"
K="$VC/sv_control/$CLUSTER"
W="$WORK_DIR/sv_control_work/$CLUSTER"
PANEL="$VC/$CLUSTER/panel_alleles.tsv.gz"
SITEGEN="$REPO/validation/pangenome/variant_calling/06b_make_sv_sites.py"
BUNDLE="$REPO/results/pangenome/inputs/${CLUSTER}/${CLUSTER}.fa.gz"

[ -s "$PANEL" ] || { echo "FATAL: no panel alleles for $CLUSTER ($PANEL)" >&2; exit 1; }
mkdir -p "$K" "$W"
if [ -f "$K/Dg.vcf.gz" ] && [ -z "${FORCE:-}" ]; then echo "SKIP $CLUSTER (Dg.vcf.gz present)"; exit 0; fi
# clean the work dir on success (unless KEEP=1); keep it on failure for inspection
trap 'rc=$?; if [ $rc -eq 0 ] && [ -z "${KEEP:-}" ]; then rm -rf "$W"; else echo "work dir kept: $W (rc=$rc)" >&2; fi' EXIT
[ -n "${DEBUG:-}" ] && set -x

source "$CONDA_BASE/etc/profile.d/conda.sh"
echo "=== $CLUSTER  heldout=$HELDOUT  rep=$REP  threads=$T  work=$W"
date

conda activate mapping                                  # minimap2 2.28, samtools 1.22.1 with wgsim

# --- 0-2. rep.fa, held-out reads, linear BAM (identical recipe to 01_call_one_cluster.sh) ---
if [ ! -s "$W/lin.rg.bam" ] || [ -n "${REDO_PREP:-}" ]; then
  awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/heldout.paths"
  awk -v g="$REP"     -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/rep.paths"
  [ -s "$W/heldout.paths" ] && [ -s "$W/rep.paths" ] || { echo "FATAL: path split empty" >&2; exit 1; }
  samtools faidx "$BUNDLE" -r "$W/heldout.paths" > "$W/heldout.fa"
  samtools faidx "$BUNDLE" -r "$W/rep.paths"     > "$W/rep.fa"
  samtools faidx "$W/heldout.fa"; samtools faidx "$W/rep.fa"

  LEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/heldout.fa.fai")
  NREADS=$(( LEN * 20 / 300 ))
  wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S 42 \
        "$W/heldout.fa" "$W/r1.fq" "$W/r2.fq" > /dev/null 2> "$W/wgsim.log"

  minimap2 -ax sr -t "$T" "$W/rep.fa" "$W/r1.fq" "$W/r2.fq" 2> "$W/mm2_sr.log" \
    | samtools sort -@ 4 -o "$W/lin.bam" -
  samtools index "$W/lin.bam"
  samtools flagstat "$W/lin.bam" > "$K/lin.flagstat"
  # Delly requires an @RG with SM; minimap2 writes none. Alignments are unchanged.
  samtools addreplacerg -r "@RG\tID:${HELDOUT}\tSM:${HELDOUT}\tPL:ILLUMINA\tLB:${HELDOUT}" \
      -o "$W/lin.rg.bam" "$W/lin.bam"
  samtools index "$W/lin.rg.bam"
  rm -f "$W/r1.fq" "$W/r2.fq"
  echo "-- reads+BAM done: $(samtools view -c -F 0x900 "$W/lin.rg.bam") primary records"
fi

# --- 3. the OTHER members' assemblies aligned to the representative -----------
# Panel = every genome in the bundle except the held-out one and the representative itself,
# the same set 01_call_one_cluster.sh step 5 uses to define the "shared" stratum.
if [ ! -s "$W/member_bams.txt" ] || [ -n "${REDO_PREP:-}" ]; then
  : > "$W/member_bams.txt"
  cut -d'#' -f1 "${BUNDLE}.fai" | sort -u | command grep -vx -e "$HELDOUT" -e "$REP" > "$W/members.txt"
  while read -r M; do
      awk -v g="$M" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/m.paths"
      samtools faidx "$BUNDLE" -r "$W/m.paths" > "$W/m.fa"
      minimap2 -ax asm10 -t "$T" -R "@RG\tID:${M}\tSM:${M}\tPL:ASM" "$W/rep.fa" "$W/m.fa" 2>> "$W/mm2_asm.log" \
        | samtools sort -@ 4 -o "$W/asm_${M}.bam" -
      samtools index "$W/asm_${M}.bam"
      echo "$W/asm_${M}.bam" >> "$W/member_bams.txt"
  done < "$W/members.txt"
  rm -f "$W/m.fa" "$W/m.fa.fai" "$W/m.paths"
  echo "-- panel members aligned: $(wc -l < "$W/member_bams.txt")"
fi
[ -s "$W/member_bams.txt" ] || { echo "FATAL: no panel members for $CLUSTER" >&2; exit 1; }

conda activate delly                                    # delly 2.6.0, bcftools 1.24

# --- 4. ARM D: Delly discovery against the single representative -------------
delly sr -g "$W/rep.fa" -o "$W/D.bcf" -h "$T" "$W/lin.rg.bam" > "$K/delly_discovery.log" 2>&1 || {
    echo "FATAL: delly discovery failed; see $K/delly_discovery.log" >&2; exit 1; }
bcftools view "$W/D.bcf" -Oz -o "$K/D.vcf.gz"; bcftools index -f -t "$K/D.vcf.gz"
echo "-- D: $(bcftools view -H "$K/D.vcf.gz" | wc -l) records"

# --- 5. the known-site list, in Delly's own format ---------------------------
# 5a. record of the hand-made panel site list Delly 2.6.0 rejects (see header note).
python3 "$SITEGEN" --panel "$PANEL" --fasta "$W/rep.fa" --sample "$HELDOUT" \
        --out "$W/sites_handmade.vcf" > "$K/sites_handmade.stats.txt" 2> "$K/sites.log"
bcftools sort "$W/sites_handmade.vcf" -Oz -o "$K/sites_handmade.vcf.gz" 2>> "$K/sites.log"
bcftools index -f -t "$K/sites_handmade.vcf.gz"

# 5b. the site list actually used: delly asm over the other members' assemblies, restricted to
#     deletions and insertions >= 50 bp so it is the SV counterpart of the panel allele set.
delly asm -y squashed -g "$W/rep.fa" -o "$W/asm_all.bcf" $(cat "$W/member_bams.txt" | tr '\n' ' ') \
     > "$K/delly_asm.log" 2>&1 || { echo "FATAL: delly asm failed; see $K/delly_asm.log" >&2; exit 1; }
bcftools view -i '(INFO/SVTYPE=="DEL" || INFO/SVTYPE=="INS") && abs(INFO/SVLEN)>=50' \
    "$W/asm_all.bcf" -Oz -o "$K/sites.vcf.gz"
bcftools index -f -t "$K/sites.vcf.gz"
bcftools view "$K/sites.vcf.gz" -Ob -o "$W/sites.bcf"; bcftools index -f "$W/sites.bcf"
printf "asm_all\t%s\nsites_del_ins_ge50\t%s\n" \
    "$(bcftools view -H "$W/asm_all.bcf" | wc -l)" "$(bcftools view -H "$K/sites.vcf.gz" | wc -l)" \
    > "$K/sites.stats.txt"
echo "-- sites: $(bcftools view -H "$K/sites.vcf.gz" | wc -l) DEL/INS >= 50 bp from $(wc -l < "$W/member_bams.txt") members"

# --- 6. ARM Dg: Delly genotyping of those known sites ------------------------
delly sr -g "$W/rep.fa" -v "$W/sites.bcf" -o "$W/Dg.bcf" -h "$T" "$W/lin.rg.bam" \
     > "$K/delly_genotype.log" 2>&1 || {
     echo "FATAL: delly genotyping failed; see $K/delly_genotype.log" >&2; exit 1; }
bcftools view -s "$HELDOUT" "$W/Dg.bcf" -Oz -o "$K/Dg.vcf.gz" 2>> "$K/delly_genotype.log" \
  || bcftools view "$W/Dg.bcf" -Oz -o "$K/Dg.vcf.gz"
bcftools index -f -t "$K/Dg.vcf.gz"
echo "-- Dg: $(bcftools view -H "$K/Dg.vcf.gz" | wc -l) records"

{ delly 2>&1 | command grep -m1 Version; bcftools --version | head -1; \
  conda activate mapping; minimap2 --version | sed 's/^/minimap2 /'; } > "$K/versions.txt" 2>&1 || true
date
echo "DONE $CLUSTER"

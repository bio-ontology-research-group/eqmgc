#!/bin/bash
# Variant-calling worker — one leave-one-out variant-calling comparison for one cluster.
# Run from the repo root:
#   bash validation/pangenome/variant_calling/01_call_one_cluster.sh <CLUSTER> <HELDOUT> <REP>
#
# Question: does the N-1 PGGB graph reduce reference bias in VARIANT CALLING
# relative to the single linear representative?
#
# TRUTH  minimap2 asm10 --cs of the held-out ASSEMBLY vs the representative,
#        variants from paftools.js call, in representative coordinates.
#        Evaluable region = paftools' R lines (exactly-1-contig coverage).
# ARM L  simulated held-out reads -> minimap2 -ax sr -> bcftools mpileup/call --ploidy 1.
#        ("linear representative")
# ARM G0 same reads -> vg giraffe on the N-1 PGGB graph -> vg pack -> vg call on the
#        un-augmented graph, representative as reference path. ("graph as built")
# ARM G  the same alignments, but the graph is first augmented with them, so novel
#        alleles can also be discovered. ("graph updated with reads")
# STRATUM  every other member of the cluster aligned to the representative the
#        same way; a truth variant is "shared" if its exact allele is carried by
#        at least one other member (i.e. it is available in the N-1 panel/graph).
#
# The read-recovery worker deletes its per-cluster graph, GAM, BAMs, reads and FASTAs,
# so nothing can be reused from disk. This script re-derives them with the identical
# recipe: same bundle, same PGGB parameters (-p 90 -s 5000 -k 23), same wgsim seed
# (-S 42) => byte-identical reads to the read-recovery test.
#
# Heavy intermediates go to $WORK_DIR/variant_calling_work (WORK_DIR from config.sh),
# not into the repo. Only small artefacts are kept
# in results/validation/pangenome/variant_calling/<CLUSTER>/.
set -euo pipefail

CLUSTER="${1:?cluster id}"; HELDOUT="${2:?held-out genome id}"; REP="${3:?representative id}"
T="${SLURM_CPUS_PER_TASK:-8}"
REPO="$PWD"
source "${BASE_DIR:-.}/config.sh"
K="$REPO/results/validation/pangenome/variant_calling/$CLUSTER"
W="$WORK_DIR/variant_calling_work/$CLUSTER"

mkdir -p "$K"
if [ -f "$K/eval.json" ] && [ -z "${FORCE:-}" ]; then echo "SKIP $CLUSTER (eval.json present)"; exit 0; fi
rm -rf "$W"; mkdir -p "$W"
# clean the work dir on success; keep it on failure so the failing step can be inspected
trap 'rc=$?; if [ $rc -eq 0 ]; then rm -rf "$W"; else echo "FAILED rc=$rc at line $LINENO; work dir kept: $W" >&2; fi' EXIT
[ -n "${DEBUG:-}" ] && set -x

VG="$REPO/validation/pangenome/tools/vg"
source "$CONDA_BASE/etc/profile.d/conda.sh"
# bcftools 1.23 from the pggb env, called by full path so it stays the same
# binary through the environment changes below
BCF="$CONDA_BASE/envs/pggb/bin/bcftools"
MINLEN=1000                                             # paftools -l / -L (drafts are fragmented;
                                                        # the 10k/50k defaults drop most contigs)

echo "=== $CLUSTER  heldout=$HELDOUT  rep=$REP  threads=$T  work=$W"
date

conda activate mapping                                  # minimap2 2.28, paftools.js/k8, samtools 1.22.1 with wgsim
PAFTOOLS="$(command -v paftools.js)"

norm_vcf () {   # $1 raw vcf  $2 out .vcf.gz   — one normalisation rule for all three arms
    "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Oz -o "$2" "$1" 2>> "$W/norm.log"
}

# --- 0. split the PanSN bundle into held-out / remaining / representative ----
BUNDLE="$REPO/results/pangenome/inputs/${CLUSTER}/${CLUSTER}.fa.gz"
awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/heldout.paths"
awk -v g="$HELDOUT" -F'\t' 'index($1, g"#")!=1{print $1}' "${BUNDLE}.fai" > "$W/remaining.paths"
awk -v g="$REP"     -F'\t' 'index($1, g"#")==1{print $1}' "${BUNDLE}.fai" > "$W/rep.paths"
[ -s "$W/heldout.paths" ] && [ -s "$W/rep.paths" ] || { echo "FATAL: path split empty" >&2; exit 1; }
samtools faidx "$BUNDLE" -r "$W/heldout.paths"   > "$W/heldout.fa"
samtools faidx "$BUNDLE" -r "$W/remaining.paths" > "$W/remaining.fa"
samtools faidx "$BUNDLE" -r "$W/rep.paths"       > "$W/rep.fa"
samtools faidx "$W/heldout.fa"; samtools faidx "$W/rep.fa"
bgzip -f -@ "$T" "$W/remaining.fa"; samtools faidx "$W/remaining.fa.gz"
NREM=$(cut -d'#' -f1 "$W/remaining.paths" | sort -u | wc -l)
REPLEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/rep.fa.fai")
echo "-- split done: N-1 = $NREM genomes; rep length = $REPLEN bp"

# --- 1. TRUTH: held-out assembly vs representative --------------------------
minimap2 -cx asm10 --cs -t "$T" "$W/rep.fa" "$W/heldout.fa" 2> "$W/mm2_truth.log" \
  | sort -k6,6 -k8,8n > "$W/truth.paf"
k8 "$PAFTOOLS" call -l $MINLEN -L $MINLEN -f "$W/rep.fa" -s "$HELDOUT" "$W/truth.paf" \
  > "$W/truth.raw.vcf" 2> "$K/paftools_truth.log"
k8 "$PAFTOOLS" call -l $MINLEN -L $MINLEN "$W/truth.paf" 2>/dev/null \
  | awk -F'\t' '$1=="R"{print $2"\t"$3"\t"$4}' | sort -k1,1 -k2,2n > "$K/evaluable.bed"
norm_vcf "$W/truth.raw.vcf" "$K/truth.norm.vcf.gz"
echo "-- truth: $(command grep -vc '^#' "$W/truth.raw.vcf" || true) raw records; evaluable intervals $(wc -l < "$K/evaluable.bed")"

# --- 2. simulate reads from the held-out genome (identical to the read-recovery test) --
LEN=$(awk -F'\t' '{s+=$2} END{print s}' "$W/heldout.fa.fai")
NREADS=$(( LEN * 20 / 300 ))
wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N "$NREADS" -S 42 \
      "$W/heldout.fa" "$W/r1.fq" "$W/r2.fq" > /dev/null 2> "$W/wgsim.log"

# --- 3. ARM L: linear representative ----------------------------------------
minimap2 -ax sr -t "$T" "$W/rep.fa" "$W/r1.fq" "$W/r2.fq" 2> "$W/mm2_sr.log" \
  | samtools sort -@ 4 -o "$W/lin.bam" -
samtools index "$W/lin.bam"
samtools flagstat "$W/lin.bam" > "$K/lin.flagstat"
"$BCF" mpileup -q 5 -Ou -f "$W/rep.fa" "$W/lin.bam" 2> "$W/mpileup.log" \
  | "$BCF" call --ploidy 1 -mv -Ou 2>> "$W/mpileup.log" \
  | "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Oz -o "$K/L.norm.vcf.gz" 2>> "$W/norm.log"

# --- 4. ARM G: N-1 PGGB graph -----------------------------------------------
conda activate pggb
pggb -i "$W/remaining.fa.gz" -o "$W/pggb" -t "$T" -p 90 -s 5000 -k 23 -n "$NREM" > "$W/pggb.log" 2>&1
GFA=$(ls "$W"/pggb/*.smooth.final.gfa | head -1)
[ -n "$GFA" ] || { echo "FATAL: no smoothed GFA" >&2; exit 1; }

"$VG" autoindex -w giraffe -g "$GFA" -p "$W/idx" -t "$T" > "$K/vg_index.log" 2>&1
"$VG" giraffe -Z "$W/idx.giraffe.gbz" -f "$W/r1.fq" -f "$W/r2.fq" -t "$T" \
      > "$W/aln.gam" 2> "$K/vg_map.log"
"$VG" stats -a "$W/aln.gam" > "$K/gam.stats" 2>&1

# PGGB paths enter the GBZ as haplotypes; vg call needs a REFERENCE sample.
# --set-reference rewrites only GBWT metadata, so node ids (and the GAM) stay valid.
CALLGBZ="$W/idx.giraffe.gbz"; ROUTE="giraffe.gbz"
if "$VG" gbwt -Z "$W/idx.giraffe.gbz" --set-reference "$REP" -g "$W/idx.ref.gbz" \
        > "$K/vg_gbwt.log" 2>&1 && [ -s "$W/idx.ref.gbz" ]; then
    CALLGBZ="$W/idx.ref.gbz"; ROUTE="set-reference"
fi
echo "$ROUTE" > "$K/graph_route.txt"
"$VG" paths -x "$CALLGBZ" -L > "$W/paths.txt" 2>/dev/null || true
command grep -c "^${REP}#" "$W/paths.txt" > "$K/n_rep_paths.txt" || echo 0 > "$K/n_rep_paths.txt"

# ARM G0 — genotyping only: no augmentation, so only alleles carried by the N-1 members
# (bubbles already in the graph) can be called. A clonal panel yields no calls, by design.
"$VG" pack -x "$CALLGBZ" -g "$W/aln.gam" -Q 5 -o "$W/aln0.pack" -t "$T" > "$W/vg_pack0.log" 2>&1
"$VG" snarls "$CALLGBZ" -t "$T" > "$W/snarls0.pb" 2> "$W/vg_snarls0.log"
"$VG" call "$CALLGBZ" -k "$W/aln0.pack" -r "$W/snarls0.pb" -S "$REP" -d 1 -s "$HELDOUT" -t "$T" \
      > "$W/G0.raw.vcf" 2> "$K/vg_call0.log"
echo "$(command grep -vc '^#' "$W/G0.raw.vcf" || true)" > "$K/n_graph0_calls_raw.txt"

# ARM G — discovery + genotyping: augment the graph with the read alignments (novel alleles
# become new bubbles, alleles carried by other members are genotyped as existing paths).
"$VG" convert -p "$CALLGBZ" > "$W/graph.pg" 2> "$W/vg_convert.log"
"$VG" augment "$W/graph.pg" "$W/aln.gam" -A "$W/aug.gam" -m 4 -q 5 -Q 5 -t "$T" \
      > "$W/aug.pg" 2> "$K/vg_augment.log"
"$VG" pack -x "$W/aug.pg" -g "$W/aug.gam" -Q 5 -o "$W/aln.pack" -t "$T" > "$W/vg_pack.log" 2>&1
"$VG" snarls "$W/aug.pg" -t "$T" > "$W/snarls.pb" 2> "$W/vg_snarls.log"
REFARGS=$(command grep "^${REP}#" "$W/paths.txt" | sed 's/^/-p /' | paste -s -d' ')
# shellcheck disable=SC2086
"$VG" call "$W/aug.pg" -k "$W/aln.pack" -r "$W/snarls.pb" $REFARGS -d 1 -s "$HELDOUT" -t "$T" \
      > "$W/G.raw.vcf" 2> "$K/vg_call.log"
echo "$(command grep -vc '^#' "$W/G.raw.vcf" || true)" > "$K/n_graph_calls_raw.txt"

# vg names contigs by path; TRUTH and ARM L use the full PanSN names from rep.fa.
# Map on the last '#' field (contig names are unique within one genome).
finish_graph_vcf () {   # $1 raw vg-call VCF  $2 arm name (G0 | G)
    local raw="$1" arm="$2"
    { command grep -v '^#' "$raw" || true; } | cut -f1 | sort -u > "$W/${arm}_contigs.txt"
    awk -F'\t' 'NR==FNR{ full[$1]=$1; k=$1; sub(/.*#/,"",k); short[k]=$1; next }
                { if ($1 in full) print $1"\t"$1;
                  else { k=$1; sub(/.*#/,"",k); if (k in short) print $1"\t"short[k] } }' \
        "$W/rep.fa.fai" "$W/${arm}_contigs.txt" > "$W/${arm}_rename.tsv"
    echo "$(wc -l < "$W/${arm}_contigs.txt") $(wc -l < "$W/${arm}_rename.tsv")" > "$K/${arm}_contig_match.txt"
    if [ -s "$W/${arm}_rename.tsv" ]; then
        "$BCF" annotate --rename-chrs "$W/${arm}_rename.tsv" "$raw" -Ou 2> "$W/${arm}_annotate.log" \
          | "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Ou 2>> "$W/norm.log" \
          | "$BCF" view -i 'GT="alt"' -Oz -o "$K/${arm}.norm.vcf.gz"
    else   # no calls: header-only VCF so the evaluator scores recall 0 for this arm
        "$BCF" view -h "$raw" -Oz -o "$K/${arm}.norm.vcf.gz" 2>> "$W/norm.log"
    fi
}
finish_graph_vcf "$W/G0.raw.vcf" G0
finish_graph_vcf "$W/G.raw.vcf"  G

# --- 5. STRATUM: which truth alleles are carried by another cluster member ---
conda activate mapping
: > "$W/panel_alleles.tsv"
mkdir -p "$W/stratum"
for M in $(cut -d'#' -f1 "$W/remaining.paths" | sort -u); do
    [ "$M" = "$REP" ] && continue
    awk -v g="$M" -F'\t' 'index($1, g"#")==1{print $1}' "$W/remaining.fa.gz.fai" > "$W/stratum/m.paths"
    samtools faidx "$W/remaining.fa.gz" -r "$W/stratum/m.paths" > "$W/stratum/m.fa"
    minimap2 -cx asm10 --cs -t "$T" "$W/rep.fa" "$W/stratum/m.fa" 2>/dev/null \
      | sort -k6,6 -k8,8n > "$W/stratum/m.paf"
    k8 "$PAFTOOLS" call -l $MINLEN -L $MINLEN -f "$W/rep.fa" -s "$M" "$W/stratum/m.paf" \
      > "$W/stratum/m.vcf" 2>/dev/null
    "$BCF" norm -f "$W/rep.fa" -m -any -a -c w -Ou "$W/stratum/m.vcf" 2>> "$W/norm.log" \
      | "$BCF" query -f '%CHROM\t%POS\t%REF\t%ALT\n' >> "$W/panel_alleles.tsv"
done
sort -u "$W/panel_alleles.tsv" | gzip -c > "$K/panel_alleles.tsv.gz"
echo "-- panel alleles: $(zcat "$K/panel_alleles.tsv.gz" | wc -l)"

# --- 6. evaluate -------------------------------------------------------------
python3 "$REPO/validation/pangenome/variant_calling/02_eval_vcf.py" \
        "$K" "$CLUSTER" "$HELDOUT" "$REP" "$NREM" "$REPLEN"

date
echo "DONE $CLUSTER"

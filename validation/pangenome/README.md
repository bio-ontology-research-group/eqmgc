# Pangenome graph utility — validation

Three reported tests of the 61 released within-species pangenome graphs (`deposit/pangenome_graphs/`:
GFA, bubble VCF, decomposed VCF, params, stats): round-trip, read recovery and mapping uniqueness.
The three tests are reported in Technical Validation ("Pangenome graphs", restored 2026-10-07). The
variant-content summary is reported in Data Records and ships in the deposit as
`pangenome_graphs/variant_stats.tsv` (2026-10-07, PI email item 16). The variant-calling test is
**exploratory and not reported in the paper** (PI decision 2026-09-16: the descriptor validates
reference utility, not downstream calling); its scripts and records stay as an audit trail. Planned
(after the representative rerun re-calls the VCFs): concordance of the released decomposed-VCF SNVs
with assembly-to-assembly calls per member (minimap2 asm10 + paftools call, bcftools norm) on a subset.
Other inputs: `results/pangenome/inputs/` (the PanSN member bundles the graphs were built from)
and `results/drep/data_tables/Ndb.csv` (pairwise ANI).
Outputs go to `results/validation/pangenome/`; heavy intermediates to `$WORK_DIR/<test>_work/`. Tracked
copies of the summary tables the paper cites (2026-10-07): `gfa_roundtrip_summary.md`,
`read_recovery_results.tsv`, `mapping_uniqueness_results.tsv`.
Run every command from the repo root.

## Round-trip check

`gfa_roundtrip.py` confirms that each released graph contains its input sequence exactly. For every
cluster, each contig of the bundled input FASTA is looked up as a graph path of the same name (via
`odgi paths`) and the two sequences are compared base for base, case-insensitively; the released
`.gfa.gz` is also checksummed against the working graph it was copied from. All 61 clusters
round-trip completely: 10,255 input contigs against 10,255 graph paths, all 10,255
sequence-identical, 2,573,229,305 bp in and 2,573,229,305 bp out, no path present on only one side,
no lowercase or non-ACGT records, and all 61 released copies byte-identical.

## Read-recovery test

`read_recovery/` asks whether reads from a strain absent from the graph are recovered better by the
graph than by a linear reference. Reads from one held-out member are mapped against three
references built from the same remaining members: the single dRep representative FASTA
(minimap2 `-ax sr`), the same N−1 members as a plain linear multi-FASTA (minimap2 `-ax sr`), and
the PGGB graph of those N−1 members (rebuilt with the release parameters `-p 90 -s 5000 -k 23`,
mapped with vg giraffe). The multi-FASTA arm is the control that separates a graph-structure
effect from a more-reference-sequence effect. Hold-out rule: in every cluster with ≥4 members, the
most divergent non-representative member by dRep ANI (`SELECT=min`), which gives 49 clusters.
Reads are simulated from the held-out assembly with wgsim (2×150 bp, 20×, 0.5 % error, no extra
mutations, seed 42). Identity gate: a read counts only if its alignment reaches ≥0.90 identity over
the aligned block, computed from BAM NM/CIGAR for minimap2 and from vg's per-alignment identity for
giraffe, so all three arms are measured the same way.

On the 49 clusters the single representative recovers a median 96.47 % of reads (range
65.02–100.00 %); on the 13 clusters whose hold-out is below 0.990 ANI the median falls to 89.45 %.
The graph minus the linear multi-FASTA is a median −0.02 pp (range −1.24 to +0.07 pp; 0 of 49
clusters better by ≥1 pp). Exemplars, single / multi-FASTA / graph: SC_059 (hold-out ANI 0.9505)
77.12 % / 99.91 % / 99.92 %; SC_054 (the most divergent hold-out, ANI 0.9475) 66.89 % / 94.74 % /
93.51 %. A single representative is therefore insufficient for divergent conspecific strains, and
the graph matches the multi-FASTA of the same members to within 0.1 pp — construction is lossless
with respect to read recovery, but read recovery does not by itself support a graph-structure claim.

## Variant-calling test (exploratory, not reported)

`variant_calling/` asks the same question for variant calls, on the same hold-outs and the same
simulated reads. Three arms: **L**, the single linear representative (bcftools `mpileup -q 5 |
call --ploidy 1 -mv`); **G0**, the N−1 graph as built (vg `pack`/`snarls`/`call` without
augmentation, so only alleles carried by the remaining members can be called); and **G**, the same
graph updated with the reads (vg `augment -m 4 -q 5 -Q 5` before calling, so novel alleles can also
be discovered). Truth is the held-out assembly aligned to the representative (minimap2
`-cx asm10 --cs`, paftools.js `call -l 1000 -L 1000`), in representative coordinates; the evaluable
region is the set of representative bases covered by exactly one held-out contig. Truth, calls and
the panel alleles of every other member pass through one identical `bcftools norm -f rep.fa -m -any
-a -c w`. Scoring is an exact CHROM/POS/REF/ALT match inside the evaluable region, with calls
filtered at QUAL ≥ 20 and INFO/DP ≥ 5; SNVs and indels below 50 bp are scored by `02_eval_vcf.py`,
variants ≥ 50 bp by `05_sv_rescore.py` under a tolerant match (same contig and type, start within
±20 bp, size within 10 %). Truth variants are stratified into *shared* (the identical allele is
carried by at least one other member, so it exists in the N−1 panel) and *private*.

48 of the 49 clusters completed (SC_054, 84 members, exceeded both the 12 h and a 36 h wall time). Small variants: SNV recall
median 0.9052 for L against 0.9060 for G, precision 0.9943 against 0.9332 — a tie on recall, with
the graph worse on precision, since the graph as built cannot carry the strain's own private
alleles. Structural variants ≥ 50 bp that are shared with another member: the graph as built (G0)
recovers 884 of 3,412 (median 60 % per cluster, precision 0.69), the graph updated with reads (G)
885 of 3,412, against 87 of 3,412 for the linear representative; private SVs are 0 for every arm. The linear
structural-variant genotyper control (Delly v2.6.0, `variant_calling/sv_control/sv_control_summary.md`) recovers 875 of 3,412
when given the site list derived from the same members (median 0.67 per cluster) and 480 of 3,412 by discovery without a site list.

## Variant content of the released graphs

`01_variant_stats.py` reads the deposited VCFs and `graph_stats.tsv` and writes one row per
cluster: SNP and indel counts from the decomposed VCF, SV count and size spectrum from the bubble
VCF (≥ 50 bp), accessory fraction (graph sequence content minus representative length, over graph
content) and a Heaps-style fit of graph content against member count across the 61 clusters.
Totals: 2,248,310 SNPs and 400,822 short non-SNV variants (< 50 bp, decomposed track); 22,369 top-level
(INFO/LV = 0) SV alleles ≥ 50 bp in the bubble track, of which 22,334 are 50 bp–1 Mb (median 972 bp) and
35 exceed 1 Mb (28,443 alleles when nested bubbles are included); accessory fraction median 7.5 %,
maximum 54.0 %; exponent γ = 0.155.

## How to run

```bash
# variant content of the released graphs
python3 validation/pangenome/01_variant_stats.py

# round-trip check (checkpointed; escalates oversized clusters to sbatch by itself)
conda activate pggb                     # odgi
python3 validation/pangenome/gfa_roundtrip.py

# read-recovery test
RUN=read_recovery SELECT=min python3 validation/pangenome/read_recovery/01_select_holdouts.py
mkdir -p logs/read_recovery
sbatch --array=1-49 validation/pangenome/read_recovery/03_sbatch_array.sh rest
python3 validation/pangenome/read_recovery/04_collect.py
python3 validation/pangenome/read_recovery/05_paper_numbers.py

# variant-calling test (reuses the read-recovery hold-out table)
bash validation/pangenome/variant_calling/03_sbatch_array.sh
python3 validation/pangenome/variant_calling/04_collect.py
python3 validation/pangenome/variant_calling/05_sv_rescore.py
```

`03_sbatch_array.sh` in `read_recovery/` takes `RUN` (output set) and `ONLY` (comma-separated
cluster ids) as an environment prefix. The variant-calling driver takes `ONLY` (space-separated),
`HOLD`, `CPUS`, `MEM`, `TIME`, `FORCE=1` and `DEBUG=1`, and puts its heavy intermediates in
`$WORK_DIR/variant_calling_work`, not in the repo (`WORK_DIR` from `config.sh`).
`validation/pangenome/tools/vg` is the vg 1.76.1 static binary (download it there from the vg releases).

## Results files

| path | content |
|---|---|
| `results/validation/pangenome/variant_content_cluster_stats.tsv` | one row per cluster: SNP/indel/SV counts, accessory fraction |
| `results/validation/pangenome/gfa_roundtrip/gfa_roundtrip.tsv`, `summary.md` | round-trip check, one row per cluster |
| `results/validation/pangenome/read_recovery_holdouts.tsv` | the 49 held-out members and their ANI to the representative |
| `results/validation/pangenome/read_recovery_results.tsv` | one row per cluster: mapped fraction and gated recovery for the three arms |
| `results/validation/pangenome/read_recovery/<CLUSTER>/` | per-cluster `metrics.tsv`, flagstats, vg/minimap2/pggb logs |
| `results/validation/pangenome/variant_calling/variant_calling_results.tsv`, `summary.md` | SNV and indel recall/precision/F1 per arm |
| `results/validation/pangenome/variant_calling/sv_results.tsv`, `sv_summary.md` | structural variants ≥ 50 bp per arm |
| `results/validation/pangenome/variant_calling/<CLUSTER>/` | normalised truth and per-arm VCFs, evaluable region, panel alleles, `eval.json` |

## Mapping-uniqueness test

`mapping_uniqueness/` asks whether a released graph places reads both completely and
uniquely. The read-recovery test holds a member out and asks about completeness; here the
query member is deliberately present in two of the three references and the question is
placement. Reads from one non-representative member (the read-recovery hold-out in the 49
clusters that have one, otherwise the most divergent member by ANI, which covers the 12
three-member clusters) are simulated with the same wgsim command and seed and mapped to
three references: the representative's contigs alone (minimap2 `-ax sr`), all members'
contigs concatenated — the unchanged input bundle — (minimap2 `-ax sr`), and the released
`*.smooth.final.gfa` (vg autoindex `-w giraffe`, then vg giraffe). Metrics are counted once
per read and reported as a percentage of all simulated reads: mapped; recovered (≥0.90
identity over the aligned block, the read-recovery rule applied to BAM and GAM alike);
mapping quality ≥20; recovered **and** MAPQ ≥20; and mapped with MAPQ 0, reported for all
three references. Design, exact commands and versions: `mapping_uniqueness/README.md`.

Results go to `results/validation/pangenome/mapping_uniqueness/` (`members.tsv`, per-cluster
`metrics.tsv`, `mapping_uniqueness_results.tsv`, `summary.md`); heavy intermediates go to
`$WORK_DIR/mapping_uniqueness_work/`, not the repo (`WORK_DIR` from `config.sh`). Commands:

```bash
mkdir -p logs/mapping_uniqueness
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py main \
        --exclude SC_054,SC_059
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py big --only SC_054,SC_059
sbatch --array=1-59 validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_main.tsv
sbatch --array=1-2 --mem=96G --time=12:00:00 \
       validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_big.tsv
python3 validation/pangenome/mapping_uniqueness/03_collect.py
```

SC_054 (84 members, 481 MB GFA) and SC_059 (29 members, 175 MB GFA) are split into their
own array because they need 96 G and 12 h; the other 59 fit the 8 CPU / 32 G / 4 h default.
`00_make_tasklist.py` refuses to overwrite a task list, so no array can have its list
changed underneath it. One caveat on the result: on SC_112, and only there, giraffe
collected no fragment-length samples and fell back on single-end mapping, so the graph MAPQ
columns of that row are without mate rescue and not comparable with the rest.

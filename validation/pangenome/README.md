# Pangenome graph utility — validation

Three reported tests of the 61 released within-species pangenome graphs (top level of `deposit/`:
`graphs.tar`, `vcf.tar`, `pggb_params.yml`, `pangenome_graphs.tsv`): round-trip, read recovery and mapping uniqueness.
The three tests are reported in Technical Validation ("Pangenome graphs", restored 2026-10-07). The
variant-content summary is reported in Data Records and ships in the deposit, with the graph
statistics and the mapping-uniqueness results, as `pangenome_graphs.tsv` (one row per graph). The variant-calling test is
**exploratory and not reported in the paper** (PI decision 2026-09-16: the descriptor validates
reference utility, not downstream calling) and is stale (see its section). The SNV concordance check
below, reported in Technical Validation, compares the released decomposed VCFs with assembly-to-assembly
calls per member.
Other inputs: `results/pangenome/inputs/` (the PanSN member bundles the graphs were built from)
and `results/drep/data_tables/Ndb.csv` (pairwise ANI).
Outputs go to `results/validation/pangenome/`; heavy intermediates to `$WORK_DIR/<test>_work/`. Tracked
copies of the summary tables the paper cites: `gfa_roundtrip_summary.md`,
`read_recovery_results.tsv`, `mapping_uniqueness_results.tsv`, `vcf_concordance_results.tsv`.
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

On the 49 clusters the single representative recovers a median 97.16 % of reads (range
56.79–100.00 %); on the 12 clusters whose hold-out is below 0.990 ANI the median falls to 88.23 %.
The graph minus the linear multi-FASTA is a median −0.01 pp (range −1.08 to +0.07 pp; 0 of 49
clusters better by ≥1 pp). Exemplars, single / multi-FASTA / graph: SC_059 (hold-out ANI 0.9505)
77.12 % / 99.91 % / 99.92 %; SC_054 (the most divergent hold-out, ANI 0.9475) 73.12 % / 99.46 % /
99.44 %. A single representative is therefore insufficient for divergent conspecific strains, and
the graph matches the multi-FASTA of the same members to within 0.1 pp — construction is lossless
with respect to read recovery, but read recovery does not by itself support a graph-structure claim.

### Members arm without same-strain twins

Decision: the members arm is also reported without the hold-out's same-strain twins, the exclusion the
placement test applies (`validation/reference_utility/supplemented_exclusions.tsv`, reasons
`identical_strain_of_holdout*`, skani ANI >= 99.9 %, and `duplicate_of_holdout*`, same culture). A twin
in the members multi-FASTA makes the arm trivial. Change: `read_recovery/06_members_twinfree.sh` removes
the twins (the representative too when it is one) from the N−1 members and repeats only the members arm
with the reads, minimap2 parameters and identity gate of `02_recover_one_cluster.sh`; it regenerates the
reads with the same wgsim command and seed and checks that the representative-arm gated count equals the
original run. Clusters without twins keep the original value; a cluster whose remaining members are all
twins is NA. A cluster is `comparable` (representative arm vs twin-free members arm) when its
representative is not a twin and at least one non-twin member remains; where only the representative
remains, the members arm equals the representative arm. Table: `read_recovery_twinfree.tsv` (tracked
here; also in results).

Result (reported in the paper, §5.4 and Fig. 3b): 29 of the 49 clusters are comparable; the other 20
have a twin representative, and 12 clusters have no member left. Representative median 91.46 %, twin-free members 95.42 %; the 12 hold-outs
below 0.990 ANI 88.24 % and 94.57 %, the 17 at or above 94.39 % and 97.18 %; SC_054 unchanged at
73.12 % and 99.46 %. The full-set numbers above stay as the record of the original run; the graph
comparison (−0.01 pp) is reported on the full member sets, where it compares two forms of the same
sequences.

```bash
mkdir -p logs/read_recovery
ONLY=<comma-separated clusters with twins, plus one without as a control> \
  sbatch --array=1-<n> validation/pangenome/read_recovery/06_members_twinfree.sh
python3 validation/pangenome/read_recovery/07_collect_twinfree.py
```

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

**Stale:** this test was run with the earlier dRep representatives and their hold-outs and has not been
repeated for the current ones; its results were removed. The scripts are kept as an audit trail only.

## Variant content of the released graphs

`01_variant_stats.py` reads the staged VCFs (`results/pangenome/release/`, the source of the deposit's
`vcf.tar`) and the staged `graph_stats.tsv` and writes one row per
cluster: SNP and indel counts from the decomposed VCF, SV count and size spectrum from the bubble
VCF (≥ 50 bp), accessory fraction (graph sequence content minus representative length, over graph
content) and a Heaps-style fit of graph content against member count across the 61 clusters.
Totals: 2,234,846 SNPs and 402,762 short non-SNV variants (< 50 bp, decomposed track); 22,079 top-level
(INFO/LV = 0) SV alleles ≥ 50 bp in the bubble track, of which 22,044 are 50 bp–1 Mb (median 990 bp) and
35 exceed 1 Mb (28,107 alleles when nested bubbles are included); accessory fraction median 6.5 %,
maximum 56.5 %; exponent γ = 0.155.

## SNV concordance of the released VCFs

`02_vcf_concordance.sh` asks whether the per-member SNVs of the released decomposed VCFs agree with
calls made directly from the member assemblies. For every non-representative member of each of the
61 clusters, the member's assembly is aligned to the representative (minimap2 `-cx asm10 --cs`,
paftools.js `call -l 1000 -L 1000`, the truth recipe of the variant-calling test) and the evaluable
region is the set of representative bases covered by exactly one member contig (paftools' R lines).
The member's genotype column of the released decomposed VCF and the assembly calls pass through one
`bcftools norm -f rep.fa -m -any -a -c w`; a match is an exact CHROM/POS/REF/ALT of a SNV inside the
evaluable region. Recall = matched / assembly SNVs, precision = matched / VCF SNVs.

524 members in 61 clusters, 14.6 M assembly SNVs: pooled recall 96.41 %, precision 99.03 %; per member
median 96.09 % recall and 99.23 % precision; over the 296 members with at least 1,000 assembly SNVs
the medians are 96.3 % recall and 99.3 % precision. Eleven members fall far below these values. One is a
corrupted input contig: D9_ont.1 (SC_051, an MQ bin), whose 8.9 Mb contig diverges by about 50 % from the
representative over 6.6 Mb and is only half merged into the graph. The other ten are local misregistration
in the graph: contigs in reverse orientation to the representative are aligned one repeat unit out of
register at short tandem repeats or an inversion, and `vg deconstruct` reports the identical sequence as
clustered SNVs shared by those members (84 sites in SC_123, 57 in SC_059, 44 in SC_001, an 8.3 kb inversion
in SC_105). Together they account for under 0.5 % of the pooled false calls; without them pooled recall is
96.41 % and precision 99.04 %. Table:
`vcf_concordance_results.tsv` (tracked here); summary: `results/validation/pangenome/vcf_concordance/summary.md`.

## How to run

```bash
# variant content of the released graphs
python3 validation/pangenome/01_variant_stats.py

# SNV concordance of the released VCFs (one task per qualifying cluster; then merge)
mkdir -p logs/vcf_concordance
sbatch validation/pangenome/02_vcf_concordance.sh
bash validation/pangenome/02_vcf_concordance.sh collect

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
| `vcf_concordance_results.tsv` (here, tracked; also in results), `results/validation/pangenome/vcf_concordance/` | one row per member: evaluable bp, assembly and VCF SNVs, matched, recall, precision; per-cluster tables and `summary.md` |
| `results/validation/pangenome/gfa_roundtrip/gfa_roundtrip.tsv`, `summary.md` | round-trip check, one row per cluster |
| `results/validation/pangenome/read_recovery_holdouts.tsv` | the 49 held-out members and their ANI to the representative |
| `results/validation/pangenome/read_recovery_results.tsv` | one row per cluster: mapped fraction and gated recovery for the three arms |
| `results/validation/pangenome/read_recovery/<CLUSTER>/` | per-cluster `metrics.tsv`, flagstats, vg/minimap2/pggb logs |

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
changed underneath it.

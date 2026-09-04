# Pangenome graph utility — validation workstream

Feeds paper §5 "Pangenome graph utility" (`sec:graph-utility`, currently todo-only) and Code
Availability item (5). Framing (PI, kept verbatim in the paper todos): the 171 representatives
improve species-level classification; the within-species graphs extend the resource to strain
resolution. Graphs add value at the alignment/strain/variant layer, not the k-mer layer.

Outputs → `results/graph_utility/` (gitignored). Inputs: `deposit/pangenome_graphs/`
(61 graphs: GFA, bubble VCF, decomposed VCF, params, stats), `results/drep/` (ANI distances),
`data/metadata/ena_submission/reads_runs.tsv` (real ONT reads for A2).

## STATUS — 2026-09-04 — hold-out lookup fixed, demoA4 running

`02_select_holdouts.py` looked members up in `Ndb.csv` as `{genome_id}.fa` only. Genomes assembled
as isolates are stored there as `{genome_id}_assembly.fa` (174 of 722 in Ndb; 124 of the 585
members of clusters with >=4 members). The lookup returned None for all of them, so 14 clusters
whose REPRESENTATIVE is an isolate yielded no candidates at all and were dropped, and inside the
clusters that did run a missed member could not be picked as most divergent.
FIX: `pair_ani` now tries both names at both ends (same normalisation as `kg/05_generate_drep_clusters.py`);
verified no genome id carries both names in Ndb, so the two-name lookup is unambiguous. `IDX` is now
an env override defaulting to `results/pangenome/qualifying_clusters.tsv` (byte-identical to the
deposit copy it used before). `03b` gained `ONLY=<comma-separated cluster ids>` to index a subset of
the hold-out table. New `05_paper_numbers.py` prints the five §5 numbers from a `${RUN}_results.tsv`.

`RUN=demoA4 SELECT=min` → `results/graph_utility/demoA4_holdouts.tsv`: **49 clusters** (was 35);
0 clusters lack ANI — SC_125 and SC_139 resolve once their representative is read as
`MR60-14_assembly.fa` / `MR60-9_assembly.fa`. Versus demoA3: 32 identical, 3 changed
(SC_047 Ht-11.8 0.9932 → MR59-28 0.9918 · SC_048 Ht-16.11 0.9999 → **MR59-25 0.9523** ·
SC_054 Hp-G.11 0.9496 → **D1_8 0.9475**), 14 new (SC_088, 094, 104, 105, 106, 115, 118, 122, 125,
129, 134, 136, 139, 166). The most divergent hold-out overall is now SC_054 (0.9475), not SC_059.
The 17 new/changed clusters were submitted as two arrays into `results/graph_utility/demoA4/`; the
32 unchanged clusters are symlinks to `demoA3/`, so `RUN=demoA4 04_collect_demoA.py` collects the
union. Job ids, index→cluster map, collection and reporting commands:
`results/graph_utility/demoA4/COLLECT.md`. demoA3 outputs and TSVs are untouched.
RESIDUAL (not fixed): `NaB-5`, `Ht-24`, `Ht-35`, `CO-7`, `NaB-P-2` are in `Cdb.csv` but have no
pairwise row in `Ndb.csv` under either name, so they stay out of candidate selection in SC_031,
SC_054, SC_106, SC_123. SC_054's new pick is conditional on Ht-24 being unknown.

## STATUS — 2026-08-30

Demo B COMPUTED (`01_variant_stats.py` → `results/graph_utility/demoB_cluster_stats.tsv`):
2,248,310 SNPs · 400,822 indels · 28,443 SVs (>=50 bp) across the 61 clusters; median SV 926 bp;
accessory fraction median 7.5%, max 54.0% (SC_054, the 84-member Bacillus cluster); openness
gamma = 0.155 (graph bp ~ members^0.155). Caveats: 2/61 bubble-VCF headers also list a second
genome's contigs (records all on the representative; rep length now prefix-filtered); slightly
negative accessory (repeat collapse) clamped to 0; Mb-scale bubble records in large clusters are
unresolved divergent segments, not literal SVs — bound the size window when drafting prose.
Demo A run 1 (median-ANI selection, `results/graph_utility/demoA/`) — 33/35 done, SC_054 + SC_059
still running. RESULT: median delta 0.00 pp, because the median-ANI rule lands on a near-clone
wherever the cluster is tight (28/33 hold-outs at >=0.999 ANI = no headroom). Where there IS
headroom the effect is clear: 8 pairs below 95% dRep alignment coverage give a median +7.9 pp more
reads mapped, max +31.4 pp (SC_046: ANI 0.9999 but only 83.5% alignment coverage — the
representative simply lacks ~16% of the member's content, which is the accessory-genome case and
ties to Demo B's accessory fraction). Stratify by ALIGNMENT COVERAGE, not ANI: pairs >=99% coverage
give exactly 0.00 pp. Run 1 is KEPT as the control arm (snapshots: `demoA_holdouts_median.tsv`,
`demoA_results_median_partial.tsv`).

Demo A run 2 (most-divergent selection) DONE 2026-08-30 (job 51058877, 33/33) →
`results/graph_utility/demoA_minani/`; SC_054 + SC_059 added after (job 51060031).
**BOTH RUNS COMPLETE 35/35 as of 2026-08-31** — nothing pending. 32 of 33 clusters hold out a
DIFFERENT member per run, so each cluster carries a paired before/after at two divergences.

**FINAL POOLED RESULT (69 unique cluster×hold-out comparisons).** ANI divergence predicts the
graph advantage; alignment coverage does not (that run-1-only reading was overfit to 8 pairs):

| held-out member vs representative | n | median extra reads mapped by the graph | max |
|---|---|---|---|
| ANI < 0.990        | 11 | **+7.86 pp** | +20.73 |
| ANI 0.990-0.995    | 8  | +3.41 pp | +8.91 |
| ANI 0.995-0.999    | 7  | +0.04 pp | +0.55 |
| ANI >= 0.999       | 43 | 0.00 pp | +31.49 (SC_046 accessory outlier) |

SC_054 (84-member Bacillus flagship) is itself paired and reproducible: +10.78 pp (ANI 0.9512)
and +11.15 pp (ANI 0.9496) in the two runs — the graph holds ~99.4-100% while linear drops to ~88-89%.

**RUN 3 COMPLETE 35/35 (SC_054 landed 2026-08-31 16:04 after 4h37).** SC_054 (ANI 0.9496):
gated single 86.68% / multi 99.27% / graph 99.23%. FINAL §5 numbers (n=35, gated):
single-rep median **98.59%** overall; divergent subset now n=8, single median **89.62%**;
graph vs multi median **−0.02 pp**, max graph advantage +0.07 pp, 0/35 clusters ≥1 pp.
Paper §5 currently carries the n=34 values (98.71 / n=7 / 89.80 / −0.01) — swap in the n=35
values above at the next approved paper edit. SC_059 exemplar and Demo B numbers unchanged.

🛑 **THE THREE-ARM CONTROL KILLS THE GRAPH CLAIM (run 3, `demoA3`, 2026-08-31, 34/35 clusters).**
Adding the missing control — the same N-1 members as a plain linear multi-FASTA — shows the whole
effect below was "more reference sequence", not graph structure. Under one matched identity gate
(>=0.90 over the aligned block, computed from BAM NM/CIGAR and from vg's per-alignment identity):

| | single rep | multi-FASTA | graph |
|---|---|---|---|
| SC_059 (ANI 0.9505) | 77.12% | **99.91%** | 99.92% |
| SC_103 (ANI 0.9764) | 85.98% | **94.78%** | 94.38% |
| SC_002 (ANI 0.9902) | 91.44% | **100.00%** | 100.00% |

graph vs single: median +0.02 pp (max +34.39) · **graph vs multi-FASTA: median −0.01 pp, best case
+0.07 pp, 0/34 clusters better by >=1 pp**. On the divergent subset (<0.99 ANI, n=7): multi beats
single by +6.38 pp median, graph beats multi by **−0.29 pp** (i.e. very slightly worse). SC_031 is
worse than even the single representative (−1.03 pp).
**Do NOT write "the graph recovers reads a linear reference loses" — a linear multi-FASTA recovers
them equally.** What the data DOES support, and it is worth saying: (1) a single representative is
insufficient for divergent conspecific strains, which justifies shipping all 722 genomes rather
than only the 171 representatives; (2) graph ≈ multi-FASTA to within 0.1 pp means PGGB construction
is **lossless** — the graphs faithfully contain their members' sequence, which is a genuine
data-record validation; (3) the graphs' real value (compact encoding of variation, variant
coordinates, strain profiling) is NOT measured by read-mapping recall and needs Demo C.

**SUPERSEDED FRAMING BELOW — kept for the record; the arm-2 control overturns its interpretation.**
**HEADLINE — SC_059, the same cluster held out twice (paired, most compelling single result):**
hold out its median member (ANI 0.9768) and the linear reference maps 92.77% of reads while the
graph maps 99.96% (+7.20 pp); hold out its most divergent member (ANI 0.9505) and the linear
reference collapses to 79.25% while the graph stays at 99.97% (+20.73 pp). The graph is flat at
~100% regardless of how distant the member is; it is the single representative that degrades.
Same cluster, same machinery, only the held-out member changed — no cluster cherry-picking is
possible. With SC_059 included the pooled correlation rises to r=0.518.

Quote the bins, NOT Pearson r (r=0.288 without SC_059): the relation is a threshold with a floor at ~0.995 ANI,
plus one outlier. Measurement is stable — the paired runs reproduce closely (SC_046 +31.43/+31.49,
SC_155 +7.89/+7.86, SC_002 +8.91/+8.29). SC_046 is a standing special case: ANI 0.9995 but only
82% alignment coverage and +31.5 pp in BOTH runs — the representative lacks ~17% of the member's
content (accessory genome; ties to Demo B). Median across ALL clusters is ~0 and is the wrong
summary: the effect lives in the divergent tail, which is what the paper should report.
Scripts 02/03/03b now take `RUN` (output set), `SELECT` (median|min) and `EXCLUDE` env vars;
defaults reproduce run 1. 15 clusters stay >=0.999 even under the most-divergent rule — genuinely
clonal, a real property of a culture collection worth one sentence in the paper.

⚠ The identity column is NOT usable in run 1: linear identity comes from samtools `error rate`
(mismatches/bases mapped) and graph identity from vg GAM stats — different denominators, so
SC_051 reads as +17.2 pp on a near-clone. 03 now keeps the samtools ID (indel) section so a
matched identity can be recomputed without re-running. Report MAPPED FRACTION until that is fixed.
Not run: A2 / C. No figure yet; no paper prose yet.

## Demos

**B — within-species variant/SV characterization (first; no dependencies).**
From released VCFs + GFAs + `graph_stats.tsv`, per cluster: SNP/indel counts (decomposed VCF),
SV count and size spectrum (bubble VCF, >=50 bp), accessory fraction
(graph sequence content minus representative length, over graph content), openness
(graph content vs member count across the 61 clusters, Heaps-style fit).
Tools: bcftools, python, odgi. Deliverable: per-cluster table + multi-panel figure.
Validates the released VCF/GFA data records.

**A — leave-one-out mappability (second).**
One held-out member per cluster with >=4 members, stratified by ANI distance to the
representative. Simulate 2x150 bp reads (wgsim) from the held-out assembly; map to
(i) representative FASTA with minimap2/bwa and (ii) PGGB graph rebuilt from the remaining
members (reuse `params/SC_NNN.params.yml`) with vg Giraffe. Metrics: reads mapped, mean per-read
identity, breadth of the held-out genome, each as a function of ANI distance. Expectation: the
graph gap widens with divergence. Needs a new `vg` conda env (`envs/vg.yml`). Pilot on 2
clusters before the Slurm batch.

**A2 — real-read supplement to A.**
Same leave-one-out pairs, but with the held-out genome's own deposited ONT reads
(ERR accessions in `reads_runs.tsv`): GraphAligner on the graph vs minimap2 on the
representative. Selling point: reproducible entirely from this paper's own ENA deposit.

**C — PanTax strain profiling of the 550 soil metagenomes (flagship application).**
Step 1 = PILOT on 5-10 samples: PanTax database from the 61 graphs, run, check the 84-member
Bacillus cluster resolves co-occurring strains a single reference collapses. Full 550-sample run
+ StrainGE/StrainPhlAn comparison only after the pilot works AND the WGS deposit decision
(reproducibility gate, `02_methods` todo). Reads are on IBEX; the gate is about what referees
can access, not feasibility.

## Not in scope

Gene-level pangenomics (core/accessory gene analysis) — §4.4 scopes it out of this release.
Ecology/biology readouts — belong to the analysis papers.

## Citations to fetch when drafting prose (PI list)

PanTax (Genome Research 2026) · vg Giraffe, Siren et al. 2021 Science ·
GraphAligner, Rautiainen & Marschall 2020 Genome Biology. vg + reference-bias background
already cited in the Introduction.

# Reference utility — external reference alone vs external + RAK-PR

The validation question of the paper (Technical Validation §5.3): does adding the catalogue to a
public reference let a reuser place more of this environment's reads correctly? Two arms, identical
except for sequence membership: the GTDB release 226 bacterial representative genomes alone, and
the same set plus the catalogue with the 49 held-out genomes removed. Reads simulated from the
held-out genomes (known origin) are mapped to both arms with the same mapper and scored against
one truth. Design as specified by the PI on 2026-09-16 (paper `REVIEW.md`, settled scope).

## Steps

| step | command | what it does |
|---|---|---|
| 1 | `sbatch 01_simulate_holdout_reads.sh [42,43,44] [clusters]` | held-out member split out of its cluster bundle; wgsim 2x150 bp, 20x, 0.5 % error, one read set per seed (recipe of `validation/pangenome/read_recovery/`) |
| 2 | `python3 02_holdout_truth.py` | species and genus taxid of every hold-out (its representative's node in the shared taxonomy), matched/unmatched stratum; self-alignment of every held-out assembly, internal repeats (>= 300 bp, >= 95 % identity) frozen as the ambiguous-region annotation |
| 3 | `sbatch 03_freeze_external_reference.sh` | the 136,646 GTDB r226 bacterial representatives from the GTDB-Tk data package, PanSN-renamed, with an MD5 manifest |
| 4 | `sbatch 04_build_supplemented_reference.sh` | external + catalogue minus the 49 hold-outs and any duplicate deposit of a held-out strain (same source culture and same species cluster; 8 such duplicates of 7 hold-outs, excluded). Sibling bins of other species from the same enrichment are kept and listed; exclusions and per-cluster composition recorded |
| 5 | `sbatch 05_map_arm.sh external` / `supplemented` | minimap2 short-read mapping of all read sets, whole reference indexed in memory (large-memory node), ties retained; then the hit reference contigs, cut into 25 kb windows (20 kb step), aligned to the held-out assemblies (asm20, secondaries kept) = the coordinate projection; windows let a mobile element align onto the hold-out's copy even when its contig as a whole aligns elsewhere |
| 6 | `python3 06_score_placement.py external` / `supplemented` | per read: correct (every tied best placement projects with >= 90 % of its bases, same orientation, onto the simulated origin or onto a copy of it in the hold-out), ambiguous (ties partly consistent with the origin, or ties to distinct other loci), unscorable (projection undecidable), wrong (incl. placements without homology to the hold-out), filter-failing, unmapped; identity and aligned-fraction gates 0.90 |
| 7 | `python3 07_compare_arms.py` | paired gain per cluster (seeds nested), per stratum and pooled; the primary endpoint |
| 8 | `sbatch --array=1-551 ... 08_real_reads_yield.sh subsample`, then `sbatch 08_real_reads_yield.sh external` / `supplemented` | accepted-read and base fractions of a fixed 1 M-pair subsample of each of the 551 real libraries against both arms (yield, not accuracy) |
| 9 | `sbatch 09_nearest_reference.sh` | skani ANI and aligned fraction of every hold-out to its nearest genome in each arm |
| 10 | `sbatch 10_catalogue_recruitment.sh` | the real-read subsamples mapped to the 722 catalogue genomes alone; accepted reads per library and genome |
| 11 | `python3 11_gain_vs_shared_abundance.py` | real-read gain per library against the relative abundance of the 25 species the catalogue shares with the soil MAG catalogue of the companion survey |

Heavy files live in `$WORK_DIR/reference_utility_work/` (reads, held-out assemblies, reference FASTAs,
alignments) and are deleted once the tables below exist. Run every command from the repo root.

## Outputs

| path | content |
|---|---|
| `results/validation/reference_utility/simulated_reads.tsv` | cluster, hold-out, seed, read pairs, genome length |
| `results/validation/reference_utility/holdout_truth.tsv` | species/genus taxid and stratum per hold-out |
| `holdout_repeats.paf.gz` (here, tracked; uncompressed in results) | internal repeats of the 49 held-out assemblies (PAF with CIGAR), the frozen ambiguous-region annotation |
| `results/validation/reference_utility/external_reference_manifest.tsv`, `.md5` | frozen external arm: accession, taxonomy, source file, bytes, MD5 per genome; digest of the manifest and of the FASTA |
| `results/validation/reference_utility/supplemented_exclusions.tsv`, `supplemented_composition.tsv` | genomes left out of the supplemented arm and why; local members kept per cluster |
| `results/validation/reference_utility/<arm>.mapping.log` | mapper versions, command and flagstat |
| `<arm>.per_readset.tsv` (here, tracked; also in results) | per read set verdict counts and rates |
| `placement_gain_per_cluster.tsv` (here, tracked; also in results), `results/.../summary.md` | paired gain per cluster and stratum; medians, pooled counts, seed spread |
| `external_reference_manifest.md5` (here, tracked), `results/.../external_reference_manifest.tsv` | MD5 of the frozen external reference; the 30 MB per-genome manifest is regenerated by step 3 |
| `supplemented_exclusions.tsv`, `supplemented_composition.tsv` (here, tracked; also in results) | genomes excluded from the supplemented set with the reason, and the arm composition |
| `holdout_truth.tsv` (here, tracked; also in results) | species and genus taxid and stratum of every hold-out |
| `<arm>.real_yield.tsv` (here, tracked; also in results) | per library accepted reads and bases on the real-read subsample |
| `nearest_reference.tsv` (here, tracked; also in results) | per hold-out: nearest genome, ANI and aligned fraction in each arm |
| `catalogue_recruitment.tsv` (here, tracked; also in results) | per library and catalogue genome: accepted real reads |
| `gain_vs_shared_abundance.tsv` (here, tracked; also in results) | per library: site, accepted fractions in both arms, gain, summed abundance of the shared species, the two most abundant |

## Results (2026-10-05; 49 hold-outs x 3 seeds, 39.8 M read pairs; minimap2 2.28 short-read preset; scoring rules of step 6)

Supplemented arm after the sequence-provenance audit: 509 local genomes (49 hold-outs, 8 duplicate
deposits and 156 cluster members at >= 99.9 % skani ANI to their hold-out excluded; 12 of the 49 clusters
have no local member left, i.e. every other member is the same strain as the hold-out). Correct placement
as a fraction of all simulated reads, pooled over read sets; paired gain is the per-cluster median.

| stratum | clusters | external | external + RAK-PR | pooled gain | median paired gain [min, max] | precision ext / supp |
|---|---|---|---|---|---|---|
| species in GTDB | 35 | 90.65 % | 93.63 % | +2.98 pp | +2.59 [-1.46, +10.00] | 98.86 / 99.54 % |
| species absent from GTDB | 14 | 47.69 % | 73.60 % | +25.91 pp | +25.05 [-0.70, +81.67] | 94.74 / 99.18 % |
| all | 49 | 77.82 % | 87.65 % | +9.83 pp (+98,301 per million reads) | +2.89 | 98.08 / 99.45 % |

Verdicts pooled, external vs supplemented: wrong 1.53 % vs 0.49 %; ambiguous 0.62 % vs 1.85 %;
unscorable 0.09 % vs 0.04 %; filter-failing 8.31 % vs 3.63 %; unmapped 11.63 % vs 6.36 %. Within the
unmatched stratum the 12 novel species gain a median +27.7 pp; the two novel genera (SC_005, SC_010) have
no local member left and gain nothing. Ten clusters have a negative gain, all within -1.5 pp (SC_054
-1.46, SC_106 -1.12, SC_082 -0.70, SC_166 -0.63, the rest below -0.3); in the 12 clusters without local
members the gain is zero by construction. SC_054 (hold-out at 94.75 % ANI to its representative; a hifiasm
assembly whose 124 contigs are largely duplicates of its closed chromosome): 82.5 % correct against GTDB,
81.0 % supplemented, precision 96.6 to 99.7 %, 11 % of reads ambiguous in the supplemented arm. Per-cluster
rows: `placement_gain_per_cluster.tsv`; full summary: `results/validation/reference_utility/summary.md`.

First run (2026-10-02), superseded: the arm still held the 156 identical strains and gave 95.64 % correct
pooled (+17.83 pp; +4.93 pp for species in GTDB, +48.11 pp for species absent from GTDB). The
nearest-reference audit below is from that arm.

**Real-read yield (step 8, 2026-10-02; 1 M read pairs per library, 551 libraries (F5Dr1 has only 530 pairs and is excluded from the Kraken benchmark), same mapper and acceptance rule).**
Accepted reads as a fraction of the subsample: external median 10.86 % per library (range 0.01 to 64.29 %),
supplemented 10.97 % (0.01 to 64.48 %); pooled 11.98 % vs 12.15 %, +0.17 pp (+1,743 accepted reads per
million); paired gain per library median +0.03 pp (IQR 0.01 to 0.08), positive in 544 of 551 libraries,
largest in three Site 55 libraries (55Sr1 +13.51, S55PRr1 +12.85, 55PRr1 +10.79 pp). Accepted bases rise
by 1.4 %. The fraction of reads with a primary alignment is unchanged (median 42.7 % in both arms).
Reading: the cultured organisms are a small part of the soil communities, so the catalogue changes the
yield of a whole-community mapping little; the simulated hold-outs measure what it adds for reads that do
come from these species. Per-library table: `<arm>.real_yield.tsv` (tracked here).

**Which catalogue genomes recruit the real reads (step 10, 2026-10-04).** Mapped to the 722 catalogue genomes
alone, the subsamples of all 551 libraries place 0.94 % of their reads on the catalogue under the acceptance
rule; the most recruited taxa overall are *Microbacterium* sp001426925 (8.0 % of recruited reads),
*Streptomyces* sp001865245 (7.7 %), *Modicisalibacter* (7.5 %), *Brevundimonas* (6.3 %), Planococcaceae
(5.2 %) and *Escherichia coli* (4.6 %); the last two genera are plausible reagent or laboratory
contaminants of the soil libraries. At Site 55 the catalogue recruits 15 to 18 % of the reads of 55Sr1,
S55PRr1 and 55PRr1: Planococcaceae (8.1 and 4.9 %) and Halomonadaceae (5.0 and 4.3 %) in the two soil
libraries, *Modicisalibacter* (16.3 %) in the root library; all three are taxa without a GTDB species
(the first two without a GTDB genus). Table: `catalogue_recruitment.tsv`.

**Nearest reference per hold-out (step 9, 2026-10-04, skani 0.3.1).** External arm: nearest GTDB genome at
median 98.47 % ANI (96.4 to 99.5; median 89.5 % of the hold-out aligned) for the 35 species in GTDB,
92.05 % ANI (84.1 to 96.6; 65.8 % aligned) for 11 of the 12 novel species, no genome above 70 % ANI for
one novel species and both novel genera. Supplemented arm: nearest local genome at median 99.90 % ANI
(97.3 to 100) and 99.3 % aligned; the nearest local genome is the cluster representative in only 9 of
49 cases. Gain stratified by the nearest local genome: 27 hold-outs have a local genome at >= 99.9 % ANI
over >= 95 % of their length (nine at 100 % ANI and 100 % aligned, i.e. the same strain recovered from a
different culture; median gain +7.3 pp), 18 have one at 99.0 to 99.9 % (median +8.2 pp), and the 4
whose nearest local genome is below 99.0 % ANI, all species GTDB names, gain +0.95 pp (−0.27 to +3.45).
The design excludes the hold-out and its duplicate deposits from the same culture and cluster (sibling bins of other species from that culture stay), as specified; identical strains
from other cultures remained in the arm for 27 hold-outs, which is why the arm is rebuilt without members
at >= 99.9 % ANI to their hold-out (step 4, second run). Table: `nearest_reference.tsv`.

**Where the real-read gain occurs (step 11, 2026-10-04).** The soil MAG catalogue of the companion survey
(5,438 species representatives with relative abundance in each library) shares 25 species with the
cultured catalogue (189 cultured genomes; skani ANI >= 95 %). The summed relative abundance of those 25
species per library has a median of 0.14 % and is zero in 41 libraries. The real-read gain follows it:
Spearman rho 0.63 over 550 libraries; median gain +0.003 pp where the shared species are absent, +0.01 pp
below 0.1 % abundance (n = 235), +0.05 pp at 0.1 to 1 % (n = 285), +0.36 pp at 1 to 5 % (n = 24) and
+10.8 pp in the five libraries above 5 % (four of them at Site 55, where Halomonadaceae and
*Modicisalibacter* reach 4 to 15 %; no culture of the catalogue comes from Site 55). Reading: the
catalogue adds placement where its species occur, and across the survey those species are rare, so
the pooled yield gain is small. Table: `gain_vs_shared_abundance.tsv`.

The simulated reads are shared with `validation/kraken2/heldout_accuracy/`.

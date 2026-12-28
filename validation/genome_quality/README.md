# Genome quality — consensus error, circularization, chimerism

Three checks of the 722 catalogue genomes beyond the marker-based QC (CheckM2, BUSCO) of the pipeline.

**Consensus error.** The assemblies were not polished after hifiasm or Flye (Methods §2.4), and marker
completeness does not detect the frameshift errors an unpolished long-read consensus can leave. The
full-length protein criterion (IDEEL, Watson & Warr 2019) does: take the best hit of every predicted
protein in a protein reference and count the fraction whose length is at least 90 % of the hit.

**Circularization.** A genome is closed when it is one contig that the assembler reported as circular
(hifiasm contig-name suffix `c`; Flye `circ.` column of `assembly_info.txt`); bins inherit the flags of
their contigs. The ENA chromosome lists of the single-contig single-organism assemblies must agree.

**Topology classes and per-contig table (PI email item 9, 2026-10-06).** `05_topology.py` now also reads contig
lengths and writes `topology_per_contig.tsv` (13,704 contigs: genome, contig, length, circular flag) and, per
genome, `total_bp`, `largest_contig_bp`, `largest_contig_circular`, `circular_fraction` and a five-level
`topology`: circular_single_contig (52 single-organism + 218 bins = the 270 closed genomes), linear_single_contig
(20 + 64), circular_largest_contig (75 + 28: a closed chromosome plus further contigs; single-organism median
circular fraction 0.983, their 3,059 other contigs median 9.3 kb with 3,017 below 100 kb; bins median fraction
1.000, their 53 other contigs median 207 kb, 5 above 1 Mb), circular_minor_contigs (6 + 28) and
no_circular_contig (26 + 205). The ENA chromosome-list check is unchanged (72/72 agree). The 52 vs 218 gap is
the one-contig definition, not the assemblers' reporting. Both tables ship in the deposit.

**Chimerism.** GUNC 1.0.6 (Orakov et al. 2021) calls genes with Prodigal, maps them to the proGenomes 2.1
clades and scores how far the contigs of a genome separate into distinct lineages (clade separation
score); a genome fails at CSS > 0.45 at any taxonomic level. GUNC needs the contig of
every gene, which Bakta locus tags do not carry, so it runs on the genome FASTA, not on the step-1 proteomes.

## Steps

| step | command | what it does |
|---|---|---|
| 1 | `bash 01_collect_proteomes.sh` | links the existing Bakta protein predictions of the 722 genomes (annotation tree of the project data) |
| 2 | `sbatch 02_diamond_fulllength.sh` | DIAMOND 2.1.16 blastp, sensitive, best hit vs the UniRef90-based protein sequence clusters of Bakta 6.0 |
| 3 | `python3 03_score.py` | per-genome fraction of full-length proteins; summary by quality tier, cultivation track and assembler |
| 4 | `sbatch 04_gtdb_control.sh` | the same measure on the GTDB r226 representative of each species shared with the catalogue (Prodigal proteins) |
| 5 | `python3 05_topology.py` | contig count and circular-contig count per genome from the assembler flags; checks the ENA chromosome lists |
| 6 | `bash 06_gunc.sh download`, then `sbatch 06_gunc.sh` | GUNC database (13 GB, deleted after step 7), then GUNC on every genome FASTA |
| 7 | `python3 07_gunc_summary.py` | per-genome GUNC table and pass rates by tier and deposit type |
| 8 | `sbatch --array=1-37 08_prodigal_catalogue.sh` | Prodigal proteins of all 722 catalogue genomes (20 genomes per task) and their best DIAMOND hits in the same database |
| 9 | `python3 09_score_one_caller.py` | full-length protein fraction under Prodigal for HQ, MQ and the GTDB references, at or above 0.90 and within 0.90-1.10 of the best-hit length (`one_caller_per_genome.tsv`, `one_caller_summary.md`) |

Intermediates in `$WORK_DIR/genome_quality_work/` (proteins, hits, GUNC database and outputs), deleted once the tables below are tracked.

## Outputs

| path | content |
|---|---|
| `fulllength_per_genome.tsv` (here, tracked; also in results) | genome, tier, track, assembler, proteins, with hit, full-length, fractions |
| `gtdb_controls.tsv`, `gtdb_controls_fulllength.tsv` | the 112 control genomes and their fractions |
| `topology_per_genome.tsv` | genome, assembler, n_contigs, n_circular_contigs, topology |
| `gunc_per_genome.tsv` | genome, tier, deposit type, GUNC clade separation score, contamination portion, pass |
| `results/validation/genome_quality/summary.md` | medians and ranges per group (consensus error) |

## Results: circularization (2026-10-01)

| | closed (one circular contig) | one linear contig | several contigs |
|---|---|---|---|
| single-organism assemblies (179) | 52 | 20 | 107 |
| bins (543) | 218 | 64 | 261 |
| all (722) | 270 | 84 | 368 |

All 72 ENA chromosome lists agree with the assembler flags. Of the 368 fragmented genomes, 19 have every
contig circular and 137 at least one.

## Results: chimerism (2026-10-01, GUNC 1.0.6, proGenomes 2.1, Prodigal gene calls)

| | n | pass | flagged |
|---|---|---|---|
| single-organism assemblies | 179 | 171 | 8 |
| bins | 543 | 539 | 4 |
| all | 722 | 710 (98.3 %) | 12 |

Median clade separation score 0 (573 genomes resolve at kingdom level, no separation); 28 genomes
above 0.3. Flagged, with the discordant portion of genes: MR59-77, MR59-83, MR60-9, S2_4, S2_6, P-G.2,
NaB-G.22 at 3 to 4 %; MR59-32, MO-G.16, NaB-G.50 at 6 to 9 %; MR59-1 (26 %) and MR60-6 (21 %). CheckM2
contamination is below 5 % in all but MO-G.16 (8.8 %), so these are lineage-discordant contigs that the
marker-based measure does not see. Per-genome scores: `gunc_per_genome.tsv`; the deposit genome table
carries `gunc_clade_separation_score` and `gunc_pass`. Reference representation (median 0.89, four
genomes below 0.5) is adequate for the test across the catalogue.

## Results (2026-10-01, 722 genomes, Bakta 1.12.0 proteomes vs Bakta DB 6.0 PSC / UniRef90, DIAMOND 2.1.16 sensitive)

| group | n | median full-length fraction | min | max |
|---|---|---|---|---|
| HQ | 521 | 0.943 | 0.685 | 0.982 |
| MQ | 201 | 0.855 | 0.552 | 0.982 |
| hifiasm 0.25.0 | 202 | 0.944 | | |
| Flye 2.9.5 | 343 | 0.926 | | |
| Flye 2.9.1 | 177 | 0.943 | | |

94 % of HQ genomes are at or above 0.90; HQ single-organism assemblies (0.942, n = 164) and HQ bins
(0.945, n = 357) have the same median, and the assembler medians (hifiasm 0.944, Flye 2.9.1 0.943,
Flye 2.9.5 0.926) differ less than the depth strata below; depth was not adjusted for in the assembler
comparison. The fraction depends on read depth: median 0.863 below 20x (n = 209),
0.944 to 0.947 above 20x (n = 513); Spearman rho with coverage 0.46, with CheckM2 completeness 0.36.
The ten lowest values (0.55 to 0.62) are all MQ enrichment bins with 52 to 84 % completeness and a
median depth of 4.3x. All stratified figures are recomputed by `03_score.py` into `summary.md`. Reading: the unpolished consensus of well-covered genomes carries no detectable
frameshift burden; residual errors concentrate in low-depth MQ bins, which the tier already flags.
Lineage novelty does not drive it: HQ genomes in GTDB-matched clusters 0.943 (n = 439) vs unmatched
0.946 (n = 82); MQ 0.853 vs 0.859. Per-genome values: `fulllength_per_genome.tsv`.

Control (step 4): the GTDB r226 representative genome of the species of each of the 112 catalogue
representatives with an exact GTDB species match, Prodigal 2.6.3 proteins, same search: median 0.951, range 0.682 to 0.988, 88 % at
or above 0.90 (`gtdb_controls_fulllength.tsv`, tracked here). The RAK-PR HQ median (0.943, 94 % at or
above 0.90) is therefore within the range of public reference assemblies of the same species; the
measure itself varies between references (an *Escherichia coli* representative scores 0.78), which is
why the control, not a literature range, is the comparison.

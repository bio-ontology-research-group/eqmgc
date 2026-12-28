# Held-out classification accuracy

The read-classification benchmark on the 550 real libraries (`../`) measures label yield: the merge
rule can only add species labels, so it says nothing about whether the labels are right. This test
supplies the accuracy half with reads of known origin: the simulated reads of the 49 held-out genomes
(`validation/reference_utility/01_simulate_holdout_reads.sh`) are classified against the GTDB r226
index and against the RAK-PR representative database, merged per read with the same rule as the real
libraries, and every read is scored against the species and genus of its origin. The hold-out genomes
are absent from both databases (the RAK-PR database holds the 171 representatives only), but in 20 of
the 49 clusters the representative is the same strain as the hold-out (at least 99.9 % ANI; column
`rep_is_twin` of `validation/pangenome/read_recovery_twinfree.tsv`), so the database holds the
hold-out's own strain. Decision (2026-10-19): the result is reported on the other 29 clusters, the rule
the read-recovery test applies; the all-49 table below is the record of the full run.

Reported (29 clusters, pooled over reads; the paper, §5.2 and Fig. 3a): every read is scored against
the GTDB species of its own hold-out genome (`03_score_own_species.py`), so the hold-outs of the two
clusters that merge GTDB species (SC_054 *Bacillus haynesii*, SC_059 *Bacillus_A anthracis*) are
correct only under their own species. Species named in GTDB (24): species accuracy 75.11 % → 78.64 %
(control index 77.66 %), another species of the right genus 13.25 → 14.06 %, outside the genus lineage
4.04 → 4.10 %, unclassified 3.20 → 2.31 %, species precision 81.55 → 81.46 %. Species absent from
GTDB (5): 0.00 % → 11.22 % (control index 0), outside the lineage 6.02 → 6.09 %, unclassified
7.24 → 2.07 %. Full tables, the tally by merge component and the two merged clusters:
`summary_own_species.md`, `per_readset_own_species.tsv`, `merge_components.tsv`. The control index is
described in `../control_index/`. `02_score.py` and `per_readset.tsv` are the earlier scoring against
the species of the cluster representative, kept as the record of that run.

## Steps

| step | command | what it does |
|---|---|---|
| 1 | `sbatch --partition=largemem --mem=1000G 01_classify.sh [readset list]` | concatenates the read sets (names prefixed `<cluster>.s<seed>|`), one Kraken2 run per database (the GTDB index needs about 700 GB; the scheduler places requests below 1 TB on ordinary nodes, so ask for 1 TB on the large-memory partition) |
| 2 | `python3 03_score_own_species.py` (after `../control_index/02_classify_heldout.sh` for the control arm) | truth = the hold-out's own GTDB species; verdicts species / other species of the genus / genus / higher / wrong / unclassified; merge components |
| 2a | `python3 02_score.py` | merge rule per read; verdict species / genus / higher / wrong / unclassified; per read set and pooled, matched and unmatched clusters separately |

## Outputs

| path | content |
|---|---|
| `results/validation/kraken2/heldout_accuracy/{gtdb,eq}.kraken2.output.gz`, `.report` | per-read calls of the two searches |
| `per_readset.tsv` (here, tracked; also in results) | one row per cluster x seed x arm: counts and rates |
| `results/validation/kraken2/heldout_accuracy/summary.md` | medians and paired gains per stratum, pooled counts |

## Full run, all 49 clusters including same-strain representatives (49 hold-outs x 3 seeds, 40.4 M read pairs; Kraken2 2.1.3, GTDB r226 index + 171-representative database)

Pooled over reads; paired gain is the per-cluster median (seeds pooled per cluster).

| stratum | metric | GTDB alone | GTDB + RAK-PR (merge rule) | median paired gain [min, max] |
|---|---|---|---|---|
| species in GTDB (36 clusters) | species accuracy | 72.58 % | 77.13 % | +4.31 pp [+0.55, +12.75] |
| | genus or better | 92.50 % | 94.44 % | +1.59 [+0.22, +9.25] |
| | wrong | 3.54 % | 3.58 % | +0.01 [0.00, +0.88] |
| | unclassified | 3.00 % | 1.65 % | -1.06 [-8.26, 0.00] |
| species absent from GTDB (13 clusters) | species accuracy | 0.00 % | 22.52 % | +15.28 [+8.01, +60.42] |
| | genus or better | 68.34 % | 85.10 % | +7.63 [+4.47, +60.42] |
| | wrong | 13.72 % | 13.76 % | +0.00 [0.00, +0.16] |
| | unclassified | 12.07 % | 0.89 % | -6.50 [-47.09, -1.99] |

Reading: the merge rule adds species labels (and genus-or-better labels for reads GTDB left
unclassified) without raising the wrong rate, so the label-yield gain measured on the real libraries
(`../`) is not bought with misclassification. The accuracy gain is bounded by Kraken2's lowest common
ancestor: reads of a novel species that share k-mers with GTDB members of the genus stop at the genus,
which is why species accuracy for species absent from GTDB stays low (11 % on the 29 clusters) even with
the species node present. Per read set: `per_readset.tsv`; strata: `summary.md` under results.

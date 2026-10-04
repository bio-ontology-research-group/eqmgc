# Held-out classification accuracy

The read-classification benchmark on the 550 real libraries (`../`) measures label yield: the merge
rule can only add species labels, so it says nothing about whether the labels are right. This test
supplies the accuracy half with reads of known origin: the simulated reads of the 49 held-out genomes
(`validation/reference_utility/01_simulate_holdout_reads.sh`) are classified against the GTDB r226
index and against the RAK-PR representative database, merged per read with the same rule as the real
libraries, and every read is scored against the species and genus of its origin. The hold-outs are
absent from both databases by construction (the RAK-PR database holds the 171 representatives only).

## Steps

| step | command | what it does |
|---|---|---|
| 1 | `sbatch --partition=largemem --mem=1000G 01_classify.sh [readset list]` | concatenates the read sets (names prefixed `<cluster>.s<seed>|`), one Kraken2 run per database (the GTDB index needs about 700 GB; the scheduler places requests below 1 TB on ordinary nodes, so ask for 1 TB on the large-memory partition) |
| 2 | `python3 02_score.py` | merge rule per read; verdict species / genus / higher / wrong / unclassified; per read set and pooled, matched and unmatched clusters separately |

## Outputs

| path | content |
|---|---|
| `results/validation/kraken2/heldout_accuracy/{gtdb,eq}.kraken2.output.gz`, `.report` | per-read calls of the two searches |
| `per_readset.tsv` (here, tracked; also in results) | one row per cluster x seed x arm: counts and rates |
| `results/validation/kraken2/heldout_accuracy/summary.md` | medians and paired gains per stratum, pooled counts |

## Results (2026-10-04; 49 hold-outs x 3 seeds, 39.8 M read pairs; Kraken2 2.1.3, GTDB r226 index + 171-representative database)

Pooled over reads; paired gain is the per-cluster median (seeds pooled per cluster).

| stratum | metric | GTDB alone | GTDB + RAK-PR (merge rule) | median paired gain [min, max] |
|---|---|---|---|---|
| species in GTDB (35 clusters) | species accuracy | 71.63 % | 76.22 % | +3.79 pp [+0.51, +19.45] |
| | genus or better | 93.93 % | 95.74 % | +1.51 [+0.22, +9.25] |
| | wrong | 2.90 % | 2.96 % | +0.01 [0.00, +0.90] |
| | unclassified | 2.37 % | 1.08 % | -1.01 [-8.26, -0.01] |
| species absent from GTDB (14 clusters) | species accuracy | 0.00 % | 21.24 % | +14.82 [+4.83, +60.42] |
| | genus or better | 69.74 % | 85.60 % | +7.52 [+4.12, +60.42] |
| | wrong | 13.45 % | 13.49 % | +0.01 [0.00, +0.16] |
| | unclassified | 11.25 % | 0.69 % | -5.89 [-47.09, -1.99] |

Reading: the merge rule adds species labels (and genus-or-better labels for reads GTDB left
unclassified) without raising the wrong rate, so the label-yield gain measured on the real libraries
(`../`) is not bought with misclassification. The accuracy gain is bounded by Kraken2's lowest common
ancestor: reads of a novel species that share k-mers with GTDB members of the genus stop at the genus,
which is why species accuracy for species absent from GTDB reaches only 21 % even with the species node
present. Per read set: `per_readset.tsv`; strata: `summary.md` under results.

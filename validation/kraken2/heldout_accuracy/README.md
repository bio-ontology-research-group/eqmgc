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
| 1 | `sbatch 01_classify.sh [readset list]` | concatenates the read sets (names prefixed `<cluster>.s<seed>|`), one Kraken2 run per database (700 GB node for the GTDB index) |
| 2 | `python3 02_score.py` | merge rule per read; verdict species / genus / higher / wrong / unclassified; per read set and pooled, matched and unmatched clusters separately |

## Outputs

| path | content |
|---|---|
| `results/validation/kraken2/heldout_accuracy/{gtdb,eq}.kraken2.output.gz`, `.report` | per-read calls of the two searches |
| `per_readset.tsv` (here, tracked; also in results) | one row per cluster x seed x arm: counts and rates |
| `results/validation/kraken2/heldout_accuracy/summary.md` | medians and paired gains per stratum, pooled counts |

## Results

Pending.

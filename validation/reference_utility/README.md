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
| 2 | `python3 02_holdout_truth.py` | species and genus taxid of every hold-out (its representative's node in the shared taxonomy), matched/unmatched stratum |
| 3 | `sbatch 03_freeze_external_reference.sh` | the 136,646 GTDB r226 bacterial representatives from the GTDB-Tk data package, PanSN-renamed, with an MD5 manifest |
| 4 | `sbatch 04_build_supplemented_reference.sh` | external + catalogue minus the 49 hold-outs and every genome from the same source culture as a hold-out (exclusions and per-cluster composition recorded) |
| 5 | `sbatch 05_map_arm.sh external` / `supplemented` | minimap2 short-read mapping of all read sets, whole reference indexed in memory (large-memory node), ties retained; then the hit reference contigs aligned to the held-out assemblies (asm20) = the coordinate projection |
| 6 | `python3 06_score_placement.py external` / `supplemented` | per read: correct (>= 90 % of bases on the simulated origin, same orientation), wrong, ambiguous, unscorable, filter-failing, unmapped; identity and aligned-fraction gates 0.90 |
| 7 | `python3 07_compare_arms.py` | paired gain per cluster (seeds nested), per stratum and pooled; the primary endpoint |
| 8 | `sbatch 08_real_reads_yield.sh external` / `supplemented` | accepted-read and base fractions of a fixed 1 M-pair subsample of each of the 551 real libraries against both arms (yield, not accuracy) |

Heavy files live in `$WORK_DIR/reference_utility_work/` (reads, held-out assemblies, reference FASTAs,
alignments) and are deleted once the tables below exist. Run every command from the repo root.

## Outputs

| path | content |
|---|---|
| `results/validation/reference_utility/simulated_reads.tsv` | cluster, hold-out, seed, read pairs, genome length |
| `results/validation/reference_utility/holdout_truth.tsv` | species/genus taxid and stratum per hold-out |
| `results/validation/reference_utility/external_reference_manifest.tsv`, `.md5` | frozen external arm: accession, taxonomy, source file, bytes, MD5 per genome; digest of the manifest and of the FASTA |
| `results/validation/reference_utility/supplemented_exclusions.tsv`, `supplemented_composition.tsv` | genomes left out of the supplemented arm and why; local members kept per cluster |
| `results/validation/reference_utility/<arm>.mapping.log`, `<arm>.per_readset.tsv` | mapper versions, command and flagstat; per read set verdict counts and rates |
| `placement_gain_per_cluster.tsv` (here, tracked; also in results), `results/.../summary.md` | paired gain per cluster and stratum; medians, pooled counts, seed spread |
| `results/validation/reference_utility/<arm>.real_yield.tsv` | per library accepted reads and bases on the real-read subsample |

## Results

Pending.

The simulated reads are shared with `validation/kraken2/heldout_accuracy/`.

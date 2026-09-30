# Mapping-uniqueness test

Does a released pangenome graph place reads both completely and uniquely?

A single representative genome places reads uniquely but lacks the species' accessory
sequence. A concatenated FASTA of every member contains all of it but is redundant, so a
read from sequence shared between members has several equally good placements and is
reported with mapping quality 0. A graph collapses that shared sequence into one path, so
it should be complete like the concatenation and unique like the single genome. This test
measures that on the 61 **released** graphs, not on rebuilds.

This is not the read-recovery test. There the query member is *held out*, and the question
is completeness. Here the query member is **part of** references (b) and (c) by design, and
the question is placement.

## Design

One query member per cluster, always a non-representative member, so reference (a) never
contains it:

| source | clusters | rule |
|---|---|---|
| `holdout` | 49 | the member already held out by the read-recovery test (`results/validation/pangenome/read_recovery_holdouts.tsv`) |
| `ani_min` | 12 | the remaining (three-member) clusters: the non-representative member most divergent from the representative by dRep ANI (`results/drep/data_tables/Ndb.csv`) |

ANI lookup tries all three dRep file-name forms (`{id}.fa`, `{id}_assembly.fa`,
`{id}.1.fa`), as in `read_recovery/01_select_holdouts.py`. All 12 `ani_min` clusters
resolved; ANI to the representative runs 0.9680–1.0000 there.

**Reads.** Simulated from the query member's contigs, extracted from the PanSN bundle by
`{member}#` prefix, with the same command as `read_recovery/02_recover_one_cluster.sh`:

```
wgsim -e 0.005 -r 0 -R 0 -X 0 -1 150 -2 150 -N $((LEN*20/300)) -S 42 member.fa r1.fq r2.fq
```

2×150 bp, 20×, 0.5 % sequencing error, no extra mutations, seed 42. For the 49 `holdout`
clusters these are the same reads as the read-recovery test (same member, same seed).

**Three references, one set of reads.**

| ref | what | mapper |
|---|---|---|
| `rep` | the representative's contigs, pulled from the bundle by PanSN prefix | `minimap2 -ax sr` |
| `multi` | all members' contigs concatenated = `results/pangenome/inputs/<C>/<C>.fa.gz`, unchanged | `minimap2 -ax sr` |
| `graph` | the released `results/pangenome/graphs/<C>/*.smooth.final.gfa` | `vg autoindex -w giraffe -g <GFA>` then `vg giraffe -Z <gbz>` |

## Metrics

Counted **once per read** (not per pair) and reported as a percentage of all simulated
reads. One BAM record per read is guaranteed by `samtools view -F 0x900` (secondary and
supplementary dropped, unmapped kept); giraffe emits one GAM record per read, unmapped
included. The worker asserts that all three record counts equal the number of reads wgsim
actually wrote. That number is counted from the FASTQ, not taken from `-N`: wgsim splits
`-N` across contigs with rounding, so a multi-contig assembly gets a few pairs more or
fewer than requested.

| column | definition |
|---|---|
| `mapped` | BAM: flag `0x4` clear. GAM: `path.mapping` non-empty. |
| `recovered` | identity ≥ 0.90 over the aligned block. BAM: `(alen − NM)/alen`, `alen` summed over CIGAR `[MIDX=]`. GAM: vg's own per-alignment `identity`. Same rule as `read_recovery/02_recover_one_cluster.sh`, applied identically to both. |
| `mapq20` | mapping quality ≥ 20. BAM: column 5. GAM: `mapping_quality` from `vg view -aj`. |
| `rec_mapq20` | `recovered` **and** `mapq20` — the discriminating column. |
| `mapq0` | mapped with mapping quality 0. Reported for all three references, not only `multi`: intra-genome repeats give some MAPQ 0 everywhere, so the expected pattern is `multi` ≫ `graph` ≈ `rep`. |

`vg filter -q 20` is not used: identity and mapping quality are needed jointly per read and
a filter pass cannot express the AND. `vg view -aj` gives both on one record. Protobuf JSON
omits zero-valued fields, so a missing `mapping_quality` or `identity` is read as 0.

## Commands

```bash
mkdir -p logs/mapping_uniqueness

# 61-cluster member record + one task list per submission (never overwritten)
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py pilot --only SC_004
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py main \
        --exclude SC_004,SC_054,SC_059
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py big --only SC_054,SC_059

sbatch --array=1-1  validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_pilot.tsv
sbatch --array=1-58 validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_main.tsv
sbatch --array=1-2 --mem=96G --time=12:00:00 \
       validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_big.tsv

python3 validation/pangenome/mapping_uniqueness/03_collect.py
```

Defaults per task: `--cpus-per-task=8 --mem=32G --time=04:00:00`; SC_054 (84 members,
481 MB GFA) and SC_059 (29 members, 175 MB GFA) get 96 G and 12 h on the command line.
`NREADS_CAP=<n>` caps the simulated reads for a debug run and diverts its output to
`dryrun_<CLUSTER>/`, which `03_collect.py` never reads.

Heavy intermediates (reads, BAMs, GAM, vg indexes) go to
`$WORK_DIR/mapping_uniqueness_work/<CLUSTER>` (`WORK_DIR` from `config.sh`), deleted
on success and kept on failure. `TMPDIR` is set there for `vg autoindex`.

## Outputs

| path | content |
|---|---|
| `results/validation/pangenome/mapping_uniqueness/members.tsv` | the 61 query members, ANI to the representative, selection rule |
| `results/validation/pangenome/mapping_uniqueness/tasks_*.tsv` | the task list each array read |
| `results/validation/pangenome/mapping_uniqueness/<CLUSTER>/metrics.tsv` | one self-contained row of per-read counts |
| `results/validation/pangenome/mapping_uniqueness/<CLUSTER>/` | `rep.flagstat`, `multi.flagstat`, `gam.stats`, `crosscheck.txt`, vg logs |
| `results/validation/pangenome/mapping_uniqueness/mapping_uniqueness_results.tsv` | one row per cluster, every metric as a percentage of reads, plus the two graph-minus-reference deltas |
| `results/validation/pangenome/mapping_uniqueness/summary.md` | medians and ranges across clusters |

## Versions

minimap2 2.28-r1209 · samtools 1.22.1 · wgsim (samtools distribution, conda env
`mapping`) · vg v1.76.1 (`validation/pangenome/tools/vg`) · graphs built by
PGGB with the release parameters `-p 90 -s 5000 -k 23`.

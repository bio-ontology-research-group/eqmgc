# Mapping uniqueness — collection

Run this from the repo root once the arrays below have drained:

```bash
python3 validation/pangenome/mapping_uniqueness/03_collect.py
```

It writes `results/validation/pangenome/mapping_uniqueness/mapping_uniqueness_results.tsv` and
`summary.md`, and prints which clusters still lack a `metrics.tsv`. It never fails on a
partial set, so it is safe to run early — just re-run it after the stragglers land.

## Jobs, 2026-09-06

| job | array | task list | resources | clusters |
|---|---|---|---|---|
| 51387114 | 1-1 | `tasks_pilot.tsv` | 8 CPU, 32 G, 4 h | SC_004 pilot, superseded by the v2 run |
| 51387190 | 1-58 | `tasks_main.tsv` | 8 CPU, 32 G, 4 h | **cancelled**, superseded |
| 51387191 | 1-2 | `tasks_big.tsv` | 8 CPU, 96 G, 12 h | **cancelled**, superseded |
| **51387283** | 1-59 | `tasks_v2main.tsv` | 8 CPU, 32 G, 4 h | all clusters except SC_054, SC_059 |
| **51387342** | 1-2 | `tasks_v2big.tsv` | 8 CPU, **96 G, 12 h** | SC_054 (84 members), SC_059 (29 members) |

The first submission asserted that every reference produced exactly `2 × -N` records and
died on multi-contig assemblies, because wgsim splits `-N` across contigs with rounding and
writes a few pairs more or fewer than requested. The worker now counts the reads wgsim
actually wrote and uses that as the denominator. All 61 clusters were re-run from the fixed
worker (jobs 51387283 and 51387342), so every row of the table comes from one code version.
Each array reads its own task list; no list is shared between submissions.

## Checking on them

```bash
squeue -u velazqal -n map_uniq
sacct -j 51387283,51387342 --format=JobID,State,Elapsed,MaxRSS,ExitCode | grep -v '\.ba\|\.ex'
ls results/validation/pangenome/mapping_uniqueness/SC_*/metrics.tsv | wc -l   # want 61
find results/validation/pangenome/mapping_uniqueness/logs -name 'map_uniq_51387283_*.err' -size +0
find results/validation/pangenome/mapping_uniqueness/logs -name 'map_uniq_51387342_*.err' -size +0
```

At the end of the session 59 of 61 clusters had landed. SC_054 and SC_112 were still
running, both healthy (~15 min in, well inside their limits). Re-run `03_collect.py` to
pick both up.

**SC_112 caveat.** Giraffe collected no fragment-length samples on that graph
(`Fragment length distribution: mean=0, stdev=1`) and logged
`warning[vg::giraffe]: Falling back on single-end mapping`. It is the only cluster of the
61 to do so (`command grep -l "Falling back on single-end"
results/validation/pangenome/mapping_uniqueness/*/vg_giraffe.log`), and it is unexplained: the
graph contains the query member's own contigs, and minimap2 pairs the same reads at
100.00 % properly paired against the concatenated members. The metric definitions are
unchanged — everything is still counted once per read — but without mate rescue the graph
MAPQ columns on that row are not directly comparable to the paired minimap2 arms, nor to
the graph column of the other 60 clusters. Read `graph_mapq20_pct`, `graph_rec_mapq20_pct`
and `graph_mapq0_pct` for SC_112 as a floor, not a like-for-like value.

## If a task failed

Its work dir under `/ibex/user/velazqal/mapping_uniqueness_work/<CLUSTER>` is kept (it is
deleted only on success), and `results/validation/pangenome/mapping_uniqueness/<CLUSTER>/` holds
whatever logs it got to. Re-run one cluster with a fresh task list:

```bash
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py retry1 --only SC_NNN
sbatch --array=1-1 validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_retry1.tsv
```

Most clusters finish in two to three minutes of node time (SC_004 at full depth, 503,632
reads, took under three), so a task that approaches the 4 h wall limit is a real problem,
not a queue effect. Stale `metrics.tsv` files must be deleted before a re-run if the worker
changes, since `03_collect.py` reads whatever is on disk.

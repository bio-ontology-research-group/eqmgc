# Mapping uniqueness — collection

Run this from the repo root once the arrays have drained:

```bash
python3 validation/pangenome/mapping_uniqueness/03_collect.py
```

It writes `results/validation/pangenome/mapping_uniqueness/mapping_uniqueness_results.tsv` and
`summary.md`, and prints which clusters still lack a `metrics.tsv`. It never fails on a
partial set, so it is safe to run early — just re-run it after the stragglers land.

The worker counts the reads wgsim actually wrote and uses that as the denominator (wgsim splits
`-N` across contigs with rounding and writes a few pairs more or fewer than requested).

## If a task failed

Its work dir under `$WORK_DIR/mapping_uniqueness_work/<CLUSTER>` is kept (it is deleted only on
success), and `results/validation/pangenome/mapping_uniqueness/<CLUSTER>/` holds whatever logs it
got to. Re-run one cluster with a fresh task list:

```bash
python3 validation/pangenome/mapping_uniqueness/00_make_tasklist.py retry1 --only SC_NNN
sbatch --array=1-1 validation/pangenome/mapping_uniqueness/02_sbatch_array.sh \
       results/validation/pangenome/mapping_uniqueness/tasks_retry1.tsv
```

Most clusters finish in a few minutes of node time, so a task that approaches the 4 h wall
limit is a real problem, not a queue effect. Stale `metrics.tsv` files must be deleted before a
re-run if the worker changes, since `03_collect.py` reads whatever is on disk.

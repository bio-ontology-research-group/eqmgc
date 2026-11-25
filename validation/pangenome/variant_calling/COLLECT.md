# Linear SV control — how to collect

Array 51386258 (47 clusters) plus the build run on SC_047 completed on 2026-09-06; all 48 clusters
have `D.vcf.gz`, `Dg.vcf.gz` and `sites.vcf.gz`, and `08_sv_control_score.py` has been run.
SC_054 is excluded — its main-test job 51385914 was still running.

The scoring command (re-run after adding clusters; ~5 min, it re-reads every arm's VCF):

```bash
cd "$BASE_DIR"                                       # repository root
squeue -u "$USER" -n sv_control                     # empty = finished
ls -d results/validation/pangenome/variant_calling/sv_control/SC_*/Dg.vcf.gz | wc -l   # expect 48
python3 validation/pangenome/variant_calling/08_sv_control_score.py
```

Writes `results/validation/pangenome/variant_calling/sv_control/sv_control_results.tsv` (long format,
one row per cluster x variant type x arm) and `sv_control_summary.md` (pooled tables). The
summary lists any cluster with `eval.json` but no `sv_control` output, so a partial array is
visible rather than silently averaged away.

Re-run a failed cluster (work dir is kept on failure at
`$WORK_DIR/sv_control_work/<CLUSTER>`):

```bash
ONLY="SC_XXX" FORCE=1 bash validation/pangenome/variant_calling/07_sbatch_sv_control.sh
```

Add SC_054 once its main-test job has written `results/validation/pangenome/variant_calling/SC_054/eval.json`:

```bash
SKIP="" ONLY="SC_054" bash validation/pangenome/variant_calling/07_sbatch_sv_control.sh
```

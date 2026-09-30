# Kraken2 benchmark — run record

## Status (2026-09-02)

- Steps 01–07 done. Classification ran on 554 libraries (`libraries_554.txt`). Cohort = the 551 canonical
  soil metagenomes (`cohort_551.txt`, the MAGs paper's sample set); the paper reports 550 (the cohort
  minus `F5Dr1`, rule ≥ 10,000 read pairs, in `07_cohort_stats.py`).
- Excluded from the cohort: `48PRR1`, `T8DDr2`, `T8DDr3` (real libraries, non-canonical IDs).
  Excluded from the test: `F5Dr1` (616 read pairs). `51Sr1` (no assembly) stays: reads classified fine.
- A ≥ 1 M read-pair rule would also drop `F45PRr3` (548,275 pairs) and give n = 549; the 10,000
  threshold keeps n = 550.
- Steps 08–11 (refinement split) ran on the 550 test samples 2026-09-04.

## Run log

| step | status | n | notes |
|---|---|---|---|
| 01 GTDB classification | done | 554/554 | `results/validation/kraken2/01_gtdb/` |
| 02 custom database | done | 171 reps | hash rebuilt clean; 171/171 genomes mapped |
| 03 custom-database classification | done | 554/554 | 14Dr2 and 51Sr1 first ran out of memory, rerun at 64 GB |
| 04 per-read merge | done | 554/554 | `results/validation/kraken2/03_merged/` |
| 05 collect summary | done | 554 | `merge_summary.tsv` |
| 06 HTML report | optional | — | not regenerated |
| 07 cohort tables | done | 551 / 550 | `kraken_summary_551.tsv`, `kraken_stats.tsv` (2026-09-02) |
| 08–11 refinement split | done | 550 | `results/validation/kraken2/refinement_split.tsv`, `refinement_split_summary.md` |

## Script history (reviewed 2026-04-27)

| script | change |
|---|---|
| `01_kraken2_gtdb.sh` | added `--output` (per-read file); removed `--unclassified-out`; array 554 |
| `02_build_eq_db.sh` | `DB_DIR` → `results/validation/kraken2/custom_db`; Bracken build removed |
| `03_kraken2_eq.sh` | renamed from `04b_kraken2_eq_allreads.sh`; array 554 |
| `04_merge_perread.sh` / `.py` | renamed from `05b_*`; `is_descendant()` lineage check added |
| `05_collect_summary.py` | renamed from `05c_collect_summary.py`; Wilcoxon signed-rank test added |
| `06_html_report.py` | result directory paths updated |
| `08–11` | moved in from the former `results/kraken2/scripts/` 2026-09-06 (outputs now under `results/validation/kraken2/`) |

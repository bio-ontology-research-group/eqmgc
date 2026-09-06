# Kraken2 classification benchmark

Tests whether adding the 171 RAK-PR representative genomes to a GTDB r226 Kraken2 database
improves species-level read classification of Rub' al-Khali soil metagenomes. Every library is
classified twice, against GTDB alone and against a database built from the RAK-PR
representatives; the two per-read assignments are merged by keeping the deeper,
lineage-consistent one; the gain is tested across samples. Run every command from the repo root.

## Inputs

- Reads: 554 paired-end Illumina soil metagenome libraries, `<ID>_R1.fastq.gz` and `<ID>_R2.fastq.gz`
  in `READS_DIR` (`config.sh`); IDs in `libraries_554.txt`. The reads are not yet on ENA, so the
  folder is site-local until the deposit lands.
- `cohort_551.txt`: the 551 canonical libraries reported (the MAGs paper's sample set; the other three
  carry non-canonical IDs). `test_550.txt`: the paired test set, cohort libraries with ≥ 10,000 read
  pairs (drops `F5Dr1`).
- Library naming `{trip}{site}{compartment}r{replicate}`: no prefix = trip 1 (March 2023), T/F/S/V =
  trips 2–5; D = deep soil, PR = rhizosphere, S = surface soil. Campground (C*), P34 and control
  libraries are excluded.
- GTDB r226 Kraken2 database (`KRAKEN2_DB` in `config.sh`); `results/drep/dereplicated_genomes/`
  (171 representatives) and `data/all_qc_results.tsv` (GTDB taxonomy) for the custom database.

## Design

```
reads → [01] GTDB r226 database      → per-read output (results/validation/01_gtdb/)
reads → [03] RAK-PR database         → per-read output (results/validation/02_eq/)
                 ↓
           [04] per-read merge: rescued  (GTDB unclassified, RAK-PR classified)
                                refined  (RAK-PR deeper and a lineage-consistent descendant)
                                unchanged otherwise
           [05] aggregate + Wilcoxon (554)   [07] cohort tables (551; test n = 550)
           [08–11] refinement gain split: newly minted RAK-PR taxids vs pre-existing GTDB taxids
```

Custom database (`02_build_eq_db.sh`): of the 171 representatives, 111 match a GTDB species exactly
and keep its taxid; each of the 52 novel species gets a new species node under its genus, and each of
the 8 novel genera gets a new genus and species node under its family: 60 new species nodes and 8 new
genus nodes, recorded in `genome_taxid_map.tsv` and shipped with the augmented `names.dmp`/`nodes.dmp`
in the Zenodo deposit (`kraken2_reference/`). Two separate classifications are merged per read
instead of rebuilding one merged database (the 645 GB GTDB database is impractical to rebuild); the
result is equivalent. No Bracken: classification rate only, no abundance estimation. Metric:
species-level classification gain (merged minus GTDB-only), one-sided Wilcoxon signed-rank test
over the 550 test samples.

## Commands

```bash
mkdir -p logs/kraken2
sbatch --array=1-554 validation/kraken2/01_kraken2_gtdb.sh        # per library, GTDB database
sbatch validation/kraken2/02_build_eq_db.sh                        # custom database (in parallel with 01)
sbatch --array=1-554 validation/kraken2/03_kraken2_eq.sh           # after 01 and 02
N=$(comm -12 <(ls results/validation/01_gtdb/*.kraken2.output | xargs -n1 basename | sed 's/.kraken2.output//' | sort) \
            <(ls results/validation/02_eq/*.kraken2.output   | xargs -n1 basename | sed 's/.kraken2.output//' | sort) | wc -l)
sbatch --array=1-$N validation/kraken2/04_merge_perread.sh         # per-read merge
python3 validation/kraken2/05_collect_summary.py                   # all 554 libraries
python3 validation/kraken2/06_html_report.py                       # optional report
python3 validation/kraken2/07_cohort_stats.py                      # 551 / 550 tables
sbatch --array=1-550 validation/kraken2/09_sbatch_split.sh         # 08 per test sample
python3 validation/kraken2/10_collect_split.py
python3 validation/kraken2/11_finalize_breakdown.py
```

Each array script also runs for one library without SLURM: `bash <script> <line number>`.

## Versions

`envs/kraken2.yml`: Kraken2 2.1.3 (the published run used the IBEX module build of the same
version). GTDB release 226.

## Results

Species-level classification 52.33 % → 53.26 % on the 550 test samples: mean gain 0.93 pp, median
0.81 pp, 550 of 550 samples positive, one-sided Wilcoxon signed-rank p = 4.3 × 10⁻⁹²; refined
reads 0.97 %, rescued 0.08 %; overall classification 79.04 % → 79.12 %. Of the species-level gain,
a mean 0.31 pp comes from reads refined to newly minted RAK-PR species, 0.56 pp from reads refined
to pre-existing GTDB species and 0.07 pp from rescued reads; minted taxids carry 36 % of the
refinement gain and 40 % of the total gain.

## Outputs

| path | content |
|---|---|
| `results/validation/01_gtdb/`, `02_eq/` | per-library reports and per-read outputs for each database |
| `results/validation/custom_db/` | the RAK-PR Kraken2 database; `genome_taxid_map.tsv` |
| `results/validation/03_merged/` | per-library merged reports; `merge_summary.tsv` (554) |
| `validation/kraken2/kraken_summary_551.tsv` (tracked) | one row per cohort library, `test_set` flag |
| `validation/kraken2/kraken_stats.tsv` (tracked) | summary blocks for the 551 cohort and the 550 test set |
| `results/kraken2/per_sample/`, `refinement_split.tsv`, `refinement_split_summary.md` | refinement split |

Run history: `COLLECT.md`.

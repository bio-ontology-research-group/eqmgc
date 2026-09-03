# Kraken2 Classification Benchmark — RAK-PR

## STATUS (2026-09-02)

- Steps 01–07 done. Classification ran on 554 libraries (`r1_list.txt`). Cohort = the **551 canonical
  soil metagenomes** (`cohort_551.txt` = the MAGs paper's sample set); the paper reports **550** (the
  cohort minus `F5Dr1`, ≥ 10,000 read pairs). The rule lives here and in `07_cohort_stats.py`, not in the paper.
- Excluded from the cohort: `48PRR1`, `T8DDr2`, `T8DDr3` (real libraries, non-canonical IDs).
  Excluded from the test: `F5Dr1` (616 read pairs). `51Sr1` (no assembly) stays: reads classified fine.
- Rule note: a ≥ 1 M read-pair rule would also drop `F45PRr3` (548,275 pairs) and give n=549;
  the 10,000 threshold keeps the decided n=550.
- Headline (n=550, `kraken_stats.tsv`): species-level 52.33% → 53.26%, mean gain 0.93 pp,
  median 0.81 pp, 550/550 gain > 0, one-sided Wilcoxon W=151,525, p=4.3e-92; refined 0.97%,
  rescued 0.08%; overall 79.04% → 79.12%.
- Tracked outputs: `kraken_summary_551.tsv` (per sample, `test_set` flag), `kraken_stats.tsv`
  (cohort_551 + test_550 blocks). Figure: `pipeline/05_figures/make_paper_figures.py` reads the
  551 table, asserts n=550.
- Open: WGS reads not deposited (MAGs repo, `notes/WGS_DEPOSIT_HANDOVER.md`); Demo C pilot (S6).


## Goal

Demonstrate the utility of the Rub' al-Khali Pangenome Reference (RAK-PR) by showing
that adding it to GTDB r226 improves species-level read classification in Rub' al-Khali
soil metagenomes.

---

## Dataset

- **551 canonical paired-end Illumina WGS soil metagenomes** from the Rub' al-Khali transect
  (554 libraries classified; `cohort_551.txt` names the 551; `F5Dr1` excluded from the paired test)
- 5 sampling trips (2023–2025), ~60 sites
- Naming: `{trip}{site}{compartment}r{replicate}`
  - No prefix = Trip 1 (March 2023), T = Trip 2, F = Trip 3, S = Trip 4, V = Trip 5
  - Compartment: D = deep soil, PR = rhizosphere, S = surface soil
- Excluded: C* (campground), P34, SPositive, SNTC, qc
- Reads: `/ibex/scratch/projects/c2014/EmptyQuarter_Data/soil/wgs_assemblies/processed_reads/`
- Sample lists: `r1_list.txt`, `r2_list.txt` (554 lines each, gitignored); cohort: `cohort_551.txt` (tracked)

**Note on circularity:** RAK-PR genomes come from specific microhabitats (oasis water,
biofilm, saline sediment, enrichment cultures) — not bulk soil. The WGS metagenomes are
bulk soil samples. Cross-environment comparison is valid; this is testing whether microhabitat
organisms are detectable across the broader desert landscape.

---

## Strategy

Two independent Kraken2 classifications per sample; per-read merge takes the deeper
(more specific) taxonomic assignment:

```
All reads → [01] GTDB r226       → per-read output (01_gtdb/)
All reads → [03] EQ custom DB    → per-read output (02_eq/)
                   ↓
             [04] Per-read merge
             - rescued: GTDB=unclassified, EQ=classified → use EQ
             - refined:  EQ gives deeper rank AND is a
                         lineage-consistent descendant    → use EQ
             - unchanged: GTDB same/deeper or EQ lineage
                         conflicts with GTDB              → keep GTDB
                   ↓
             [05] Aggregate stats + Wilcoxon test (554)
             [06] HTML report
             [07] 551-cohort tables + Wilcoxon (n=550)
```

**Key metric:** species-level classification gain (merged % − GTDB-only %)
**Statistical test:** Wilcoxon signed-rank (one-sided, gain > 0) across the 550 cohort samples with ≥ 10,000 read pairs

---

## Custom EQ Database

Built from 171 RAK-PR dereplicated representative genomes using GTDB taxonomy:
- Known species → existing GTDB taxid
- Novel species (known genus) → new taxid as child of GTDB genus
- Novel genus (known family) → new genus + species taxids as children of GTDB family

DB location: `results/validation/custom_db/`
Genome-to-taxid map: `results/validation/custom_db/genome_taxid_map.tsv`

**Rebuild needed** if representative genomes change (current: 171 reps from RAK-PR v1).

---

## Scripts

| Script | Description | SLURM array |
|--------|-------------|-------------|
| `01_kraken2_gtdb.sh` | Classify all reads vs GTDB r226; save per-read output + report | 1–554 |
| `02_build_eq_db.sh` | Build custom EQ Kraken2 DB from 171 rep genomes | single job |
| `03_kraken2_eq.sh` | Classify all reads vs EQ custom DB; save per-read output | 1–554 |
| `04_merge_perread.sh` | SLURM wrapper: call `04_merge_perread.py` per sample | dynamic |
| `04_merge_perread.py` | Per-read merge logic (descendant check for refined reads) | — |
| `05_collect_summary.py` | Aggregate stats TSV + Wilcoxon signed-rank test | single run |
| `06_html_report.py` | Generate self-contained HTML report with charts | single run |
| `07_cohort_stats.py` | Subset to `cohort_551.txt`; write `kraken_summary_551.tsv` + `kraken_stats.tsv` (n=551 and n=550 blocks) | single run |

**Execution order:**
```bash
# Steps 01 and 02 can run in parallel
sbatch 01_kraken2_gtdb.sh
sbatch 02_build_eq_db.sh

# After 01 and 02
sbatch 03_kraken2_eq.sh

# After 01 and 03
NSAMPLES=$(comm -12 \
  <(ls results/validation/01_gtdb/*.kraken2.output | xargs -n1 basename | sed 's/.kraken2.output//' | sort) \
  <(ls results/validation/02_eq/*.kraken2.output   | xargs -n1 basename | sed 's/.kraken2.output//' | sort) | wc -l)
sbatch --array=1-${NSAMPLES} 04_merge_perread.sh

# After 04
python3 05_collect_summary.py
python3 06_html_report.py
python3 07_cohort_stats.py
```

---

## Results directory

```
results/validation/
├── 01_gtdb/        GTDB r226 reports + per-read outputs (one file per sample × 2)
├── 02_eq/          EQ custom DB per-read outputs + reports
├── 03_merged/      Per-sample merged reports, stats TSVs, merge_summary.tsv (554)
├── custom_db/      EQ Kraken2 DB (hash.k2d, taxonomy/, genome_taxid_map.tsv)
└── report.html     Self-contained HTML comparison report (optional, step 06)
```
Tracked in `validation/kraken2/`: `cohort_551.txt`, `kraken_summary_551.tsv`, `kraken_stats.tsv`.

---

## Script status (last reviewed 2026-04-27)

All scripts verified clean — no stale path references, no dead code.

| Script | Fix applied |
|--------|-------------|
| `01_kraken2_gtdb.sh` | Added `--output` (per-read file); removed `--unclassified-out`; array → 554 |
| `02_build_eq_db.sh` | Fixed `DB_DIR` path → `results/validation/custom_db`; removed Bracken build step; fixed downstream comment |
| `03_kraken2_eq.sh` | Renamed from `04b_kraken2_eq_allreads.sh`; array → 554; fixed log names and dependency comment |
| `04_merge_perread.sh` | Renamed from `05b_merge_perread.sh`; fixed log names and Python call path |
| `04_merge_perread.py` | Renamed from `05b_merge_perread.py`; added `is_descendant()` lineage check for refined reads |
| `05_collect_summary.py` | Renamed from `05c_collect_summary.py`; added Wilcoxon signed-rank test; top-10 by species gain |
| `06_html_report.py` | Updated result directory paths |

---

## Run status

| Step | Status | N samples | Notes |
|------|--------|-----------|-------|
| 01 GTDB classification | ✅ done | 554/554 | All completed; results in `results/validation/01_gtdb/` |
| 02 Build EQ DB | ✅ done | 171 reps | Hash rebuilt clean; DB at `results/validation/custom_db/`; 171/171 genomes mapped |
| 03 EQ classification | ✅ done | 554/554 | 14Dr2 and 51Sr1 first OOM'd, rerun at 64 GB |
| 04 Per-read merge | ✅ done | 554/554 | `results/validation/03_merged/` |
| 05 Collect summary | ✅ done | 554 | `merge_summary.tsv` |
| 06 HTML report | ⬜ optional | — | not regenerated |
| 07 Cohort stats | ✅ done | 551 / 550 | `kraken_summary_551.tsv`, `kraken_stats.tsv` (2026-09-02) |

---

## Key decisions

- No Bracken — classification rate comparison only, no abundance estimation
- Sequential classification (not combined DB) — GTDB 645 GB DB rebuild impractical;
  per-read merge achieves equivalent result with independent DBs
- Descendant check added to refined reads (04_merge_perread.py) — prevents lineage-
  inconsistent EQ assignments from overriding GTDB genus assignments
- Excluded campground (C*) samples — different environment (thermophilic soil survey),
  not comparable to the main transect WGS dataset
- Reported cohort = 551 canonical samples (MAGs paper set); paired test on n=550 (≥ 10,000 read
  pairs, drops F5Dr1). Scripts and sample lists stay at 554: that is what ran (2026-09-02)

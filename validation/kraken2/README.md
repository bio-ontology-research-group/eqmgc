# Kraken2 classification benchmark

Measures how many additional species-level labels the 171 RAK-PR representative genomes add to a
GTDB r226 Kraken2 classification of Rub' al-Khali soil metagenomes (label yield under a merge rule,
not accuracy; the held-out correctness check is in `heldout_accuracy/`). Every library is
classified twice, against GTDB alone and against a database built from the RAK-PR
representatives; the two per-read assignments are merged by keeping the deeper,
lineage-consistent one; the gain is tested across samples. Run every command from the repo root.

## Inputs

- Reads: 551 paired-end Illumina soil metagenome libraries, `<ID>_R1.fastq.gz` and `<ID>_R2.fastq.gz`
  in `READS_DIR` (`config.sh`); IDs in `cohort_551.txt`, the canonical libraries reported (the MAGs
  paper's sample set; `libraries_554.txt` adds three libraries with non-canonical IDs that are not
  classified). The cohort is ENA study PRJEB125153 (hold until 2026-11-01); accessions per library in
  `data/metadata/wgs_libraries.tsv`. `test_550.txt`: the paired test set, cohort libraries with
  ≥ 10,000 read pairs (drops `F5Dr1`).
- Library naming `{trip}{site}{compartment}r{replicate}`: no prefix = trip 1 (March 2023), T/F/S/V =
  trips 2–5; D = deep soil, PR = rhizosphere, S = surface soil. Campground (C*), P34 and control
  libraries are excluded.
- GTDB r226 Kraken2 database (`KRAKEN2_DB` in `config.sh`); `results/drep/dereplicated_genomes/`
  (171 representatives) and `catalogue.tsv` (GTDB taxonomy) for the custom database.

## Design

```
reads → [01] GTDB r226 database      → per-read output (results/validation/kraken2/01_gtdb/)
reads → [03] RAK-PR database         → per-read output (results/validation/kraken2/02_eq/)
                 ↓
           [04] per-read merge: rescued  (GTDB unclassified, RAK-PR classified)
                                refined  (RAK-PR deeper and a lineage-consistent descendant)
                                unchanged otherwise
           [05] aggregate per sample (551)   [07] cohort tables (551; test n = 550)
           [08–11] refinement gain split: newly minted RAK-PR taxids vs pre-existing GTDB taxids
```

Custom database (`02_build_eq_db.sh`): of the 171 representatives, 112 match a GTDB species exactly
and keep its taxid; each of the 51 novel species gets a new species node under its genus, and each of
the 8 novel genera gets a new genus and species node under its family: 59 new species nodes and 8 new
genus nodes, recorded in `genome_taxid_map.tsv` and shipped in the Zenodo deposit as
`kraken2_genome_taxids.tsv` and `kraken2_new_taxa.tsv` (no GTDB file is redistributed). Two separate classifications are merged per read
instead of rebuilding one merged database (the 645 GB GTDB database is impractical to rebuild); a
combined index would assign reads by a single lowest common ancestor and could differ. No Bracken:
classification rate only, no abundance estimation. Metric: species-level classification gain (merged
minus GTDB-only) per sample. The merge rule can only add labels, so every sample gains by
construction; no significance test is reported.

## Commands

```bash
mkdir -p logs/kraken2
sbatch --array=1-551 validation/kraken2/01_kraken2_gtdb.sh        # per cohort library, GTDB database
sbatch validation/kraken2/02_build_eq_db.sh                        # custom database (in parallel with 01)
sbatch --array=1-551 validation/kraken2/03_kraken2_eq.sh           # after 01 and 02
N=$(comm -12 <(ls results/validation/kraken2/01_gtdb/*.kraken2.output.gz | xargs -n1 basename | sed 's/.kraken2.output.gz//' | sort) \
            <(ls results/validation/kraken2/02_eq/*.kraken2.output.gz | xargs -n1 basename | sed 's/.kraken2.output.gz//' | sort) | wc -l)
sbatch --array=1-$N validation/kraken2/04_merge_perread.sh         # per-read merge
python3 validation/kraken2/05_collect_summary.py                   # all 551 libraries
python3 validation/kraken2/06_html_report.py                       # optional report
python3 validation/kraken2/07_cohort_stats.py                      # 551 / 550 tables
sbatch --array=1-550 validation/kraken2/09_sbatch_split.sh         # 08 per test sample
python3 validation/kraken2/10_collect_split.py
python3 validation/kraken2/11_finalize_breakdown.py
```

Each array script also runs for one library without SLURM: `bash <script> <line number>`.

## Held-out classification accuracy

`heldout_accuracy/` classifies simulated reads of known origin (the 49 held-out genomes of the
reference-utility test, three seeds) against the same two databases and applies the same merge rule,
scoring every read against its true species and genus. It supplies the accuracy result this benchmark
cannot (see its README).

`control_index/` builds an index of the same structure from GTDB genomes alone (the GTDB representative
of each of the 112 named species) and measures how much of the species-level gain a sparse second index
yields without catalogue sequence, on the hold-out reads and on a subsample of the 550 libraries.

## Versions and index identity

`envs/kraken2.yml`: Kraken2 2.1.3. GTDB release 226.

GTDB index: the pre-built GTDB r226 Kraken2 database installed by the KAUST Supercomputing Lab
at `/ibex/reference/KSL/kraken2/kraken2_dbs/gtdb` (`KRAKEN2_DB` in `config.sh`; source noted
there as the Langmead k2 index collection), read by `01_kraken2_gtdb.sh` (700 GB allocation). `gtdb_index_manifest.tsv` (tracked here; `12_index_manifest.sh`) records the
build options Kraken2 stored with the index (k 35, l 31, spaced and toggle masks, 181,961 taxonomy
nodes, table size) and the size, modification time and MD5 digest of each of its 16 files
(`hash.k2d` 691,496,649,904 bytes, built 2025-06-01). Custom database: built by `02_build_eq_db.sh`
from the 171 representatives (`results/validation/kraken2/custom_db/`, 1.2 GB;
`genome_taxid_map.tsv` and the nodes appended to `names.dmp`/`nodes.dmp` are shipped in the deposit
as `kraken2_genome_taxids.tsv` and `kraken2_new_taxa.tsv`).

## Results

Species-level classification 52.33 % → 53.27 % on the 550 test samples: mean gain 0.94 pp, median
0.81 pp (nonnegative in every sample by construction of the merge rule); refined
reads 0.98 %, rescued 0.07 %; overall classification 79.04 % → 79.11 %. Of the species-level gain,
a mean 0.31 pp comes from reads refined to newly minted RAK-PR species, 0.56 pp from reads refined
to pre-existing GTDB species and 0.07 pp from rescued reads; minted taxids carry 36 % of the
refinement gain and 40 % of the total gain.

## Outputs

| path | content |
|---|---|
| `results/validation/kraken2/01_gtdb/`, `02_eq/` | per-library reports and per-read outputs (gzipped: classification flag, read id, taxid) for each database; the per-read files are deleted after steps 04 and 08 |
| `results/validation/kraken2/custom_db/` | the RAK-PR Kraken2 database; `genome_taxid_map.tsv` |
| `results/validation/kraken2/03_merged/` | per-library merged reports; `merge_summary.tsv` (551) |
| `validation/kraken2/kraken_summary_551.tsv` (tracked) | one row per cohort library, `test_set` flag |
| `validation/kraken2/kraken_stats.tsv` (tracked) | summary blocks for the 551 cohort and the 550 test set |
| `results/validation/kraken2/per_sample/` | per-sample refinement split (regenerable by steps 08–10) |
| `validation/kraken2/refinement_split.tsv`, `refinement_split_summary.md` (tracked) | per-sample and summary decomposition of the species-level gain: refined to minted taxids, refined to pre-existing GTDB species, rescued; closure check 0 violations |

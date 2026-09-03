#!/usr/bin/env python3
"""
Restate the Kraken2 benchmark on the 551 canonical soil metagenomes.

Classification (steps 01-05) ran on all 554 libraries in r1_list.txt. The paper
reports the 551 canonical libraries (cohort_551.txt, the MAGs paper's sample set;
drops 48PRR1, T8DDr2, T8DDr3, three libraries with non-canonical IDs) and tests
the 550 of them with >= MIN_PAIRS read pairs (drops F5Dr1, 616 pairs).

Run from the repo root after 05_collect_summary.py:
    python3 validation/kraken2/07_cohort_stats.py

Writes (tracked):
    validation/kraken2/kraken_summary_551.tsv   per-sample table + test_set flag
    validation/kraken2/kraken_stats.tsv         n, means, medians, deltas, Wilcoxon
"""

import os
import pandas as pd
from scipy.stats import wilcoxon

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.environ.get("BASE_DIR", os.path.dirname(os.path.dirname(HERE)))
MERGE_TSV = f"{BASE_DIR}/results/validation/03_merged/merge_summary.tsv"
COHORT_TXT = f"{HERE}/cohort_551.txt"
OUT_SUMMARY = f"{HERE}/kraken_summary_551.tsv"
OUT_STATS = f"{HERE}/kraken_stats.tsv"

MIN_PAIRS = 10_000  # minimum read pairs for the paired test (excludes F5Dr1 only)

METRICS = [
    ("gtdb_classified_pct", "classified, GTDB alone (%)"),
    ("merged_classified_pct", "classified, GTDB + RAK-PR (%)"),
    ("gtdb_species_pct", "species-level, GTDB alone (%)"),
    ("merged_species_pct", "species-level, GTDB + RAK-PR (%)"),
    ("species_gain_pp", "species-level gain (pp)"),
    ("classified_gain_pp", "overall classification gain (pp)"),
    ("rescued_pct", "rescued read pairs (%)"),
    ("refined_pct", "refined read pairs (%)"),
]


def main():
    cohort = [l.strip() for l in open(COHORT_TXT) if l.strip()]
    assert len(cohort) == 551, len(cohort)

    df = pd.read_csv(MERGE_TSV, sep="\t")
    n_all = len(df)
    df = df[df["sample"].isin(cohort)].copy()
    missing = sorted(set(cohort) - set(df["sample"]))
    assert not missing, f"cohort samples absent from merge_summary: {missing}"
    assert len(df) == 551, len(df)

    df["species_gain_pp"] = df["merged_species_pct"] - df["gtdb_species_pct"]
    df["classified_gain_pp"] = df["merged_classified_pct"] - df["gtdb_classified_pct"]
    df["test_set"] = (df["total_reads"] >= MIN_PAIRS).astype(int)
    df = df.sort_values("sample")
    df.to_csv(OUT_SUMMARY, sep="\t", index=False, float_format="%.4f")

    excluded = df.loc[df["test_set"] == 0, ["sample", "total_reads"]]
    test = df[df["test_set"] == 1]

    rows = []
    for name, sub in (("cohort_551", df), ("test_550", test)):
        rows.append((name, "n_samples", len(sub), ""))
        for col, label in METRICS:
            rows.append((name, f"mean_{col}", f"{sub[col].mean():.4f}", label))
            rows.append((name, f"median_{col}", f"{sub[col].median():.4f}", label))
        rows.append((name, "n_species_gain_gt0", int((sub["species_gain_pp"] > 0).sum()),
                     "samples with species-level gain > 0"))
        rows.append((name, "n_species_gain_ge0", int((sub["species_gain_pp"] >= 0).sum()),
                     "samples with species-level gain >= 0"))
        W, p = wilcoxon(sub["species_gain_pp"], alternative="greater")
        rows.append((name, "wilcoxon_W", f"{W:.1f}", "one-sided paired signed-rank, gain > 0"))
        rows.append((name, "wilcoxon_p", f"{p:.3e}", ""))
    rows.append(("test_550", "min_read_pairs_rule", MIN_PAIRS, "libraries below this are excluded"))
    for s, r in excluded.itertuples(index=False):
        rows.append(("test_550", "excluded_sample", s, f"{r} read pairs"))
    rows.append(("cohort_551", "classified_libraries", n_all,
                 "libraries classified in steps 01-05 (r1_list.txt)"))
    rows.append(("cohort_551", "dropped_non_canonical",
                 ",".join(sorted(set(pd.read_csv(MERGE_TSV, sep='\t')['sample']) - set(cohort))),
                 "non-canonical library IDs not in cohort_551.txt"))

    pd.DataFrame(rows, columns=["set", "stat", "value", "note"]).to_csv(
        OUT_STATS, sep="\t", index=False)

    print(f"classified libraries: {n_all}; cohort: {len(df)}; test set: {len(test)}")
    print(f"excluded from test: {excluded.to_dict('records')}")
    for name, sub in (("cohort_551", df), ("test_550", test)):
        W, p = wilcoxon(sub["species_gain_pp"], alternative="greater")
        print(f"[{name}] n={len(sub)} species mean {sub['gtdb_species_pct'].mean():.2f}->"
              f"{sub['merged_species_pct'].mean():.2f} gain mean {sub['species_gain_pp'].mean():.2f} "
              f"median {sub['species_gain_pp'].median():.2f} | overall {sub['gtdb_classified_pct'].mean():.2f}->"
              f"{sub['merged_classified_pct'].mean():.2f} | refined {sub['refined_pct'].mean():.2f} "
              f"rescued {sub['rescued_pct'].mean():.2f} | gain>0 {(sub['species_gain_pp']>0).sum()} "
              f">=0 {(sub['species_gain_pp']>=0).sum()} | W={W:.0f} p={p:.2e}")


if __name__ == "__main__":
    main()

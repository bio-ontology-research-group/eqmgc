#!/usr/bin/env python3
"""
Collect per-sample stats TSVs into one final merge_summary.tsv.

Run after all 04_merge_perread.sh array tasks complete:
    python3 validation/kraken2/05_collect_summary.py
"""

import glob
import statistics
from pathlib import Path
from scipy.stats import wilcoxon

REPO = Path(__file__).resolve().parents[2]
OUT_DIR  = f"{REPO}/results/validation/kraken2/03_merged"

stats_files = sorted(glob.glob(f"{OUT_DIR}/*.stats.tsv"))
print(f"Found {len(stats_files)} stats files")

rows = []
header = None

for f in stats_files:
    with open(f) as fh:
        lines = fh.read().splitlines()
        if len(lines) < 2:
            continue
        if header is None:
            header = lines[0]
        rows.append(lines[1])

if not rows:
    print("No stats files found. Did 05b complete?")
    exit(1)

summary_path = f"{OUT_DIR}/merge_summary.tsv"
with open(summary_path, "w") as f:
    f.write(header + "\n")
    for row in rows:
        f.write(row + "\n")

print(f"Written: {summary_path}  ({len(rows)} samples)")

# Quick overall stats
fields = header.split("\t")
data = [dict(zip(fields, r.split("\t"))) for r in rows]

def mean(vals): return statistics.mean(vals)
def median(vals): return statistics.median(vals)

gtdb_class    = [float(r["gtdb_classified_pct"])  for r in data]
merged_class  = [float(r["merged_classified_pct"]) for r in data]
rescued       = [float(r["rescued_pct"])           for r in data]
refined       = [float(r["refined_pct"])           for r in data]
filter_block  = [float(r["filter_blocked_pct"])    for r in data]
gtdb_sp       = [float(r["gtdb_species_pct"])      for r in data]
merged_sp     = [float(r["merged_species_pct"])     for r in data]

print(f"\n=== Overall Summary ({len(data)} samples) ===")
print(f"{'Metric':<38} {'Mean':>8}  {'Median':>8}")
print(f"{'-'*58}")
print(f"{'GTDB classified %':<38} {mean(gtdb_class):>8.2f}  {median(gtdb_class):>8.2f}")
print(f"{'Merged classified %':<38} {mean(merged_class):>8.2f}  {median(merged_class):>8.2f}")
print(f"{'Gain (merged - GTDB) %':<38} {mean(merged_class)-mean(gtdb_class):>8.2f}")
print(f"{'Rescued reads %':<38} {mean(rescued):>8.4f}  {median(rescued):>8.4f}")
print(f"{'Refined reads %':<38} {mean(refined):>8.4f}  {median(refined):>8.4f}")
print(f"{'Filter-blocked reads %':<38} {mean(filter_block):>8.4f}  {median(filter_block):>8.4f}")
print(f"{'GTDB species-level reads %':<38} {mean(gtdb_sp):>8.2f}  {median(gtdb_sp):>8.2f}")
print(f"{'Merged species-level reads %':<38} {mean(merged_sp):>8.2f}  {median(merged_sp):>8.2f}")

# Wilcoxon signed-rank test: merged species% vs GTDB species%
sp_gain = [float(r["merged_species_pct"]) - float(r["gtdb_species_pct"]) for r in data]
stat, pval = wilcoxon(sp_gain, alternative='greater')
print(f"\n=== Wilcoxon signed-rank test (species-level gain > 0) ===")
print(f"  statistic={stat:.1f}  p-value={pval:.2e}  n={len(sp_gain)}")

# Flag top improved samples
print(f"\n=== Top 10 samples by species gain ===")
top = sorted(data, key=lambda r: float(r["merged_species_pct"]) - float(r["gtdb_species_pct"]), reverse=True)[:10]
for r in top:
    gain = float(r["merged_species_pct"]) - float(r["gtdb_species_pct"])
    print(f"  {r['sample']:<20} species_gain={gain:+.2f}%  refined={float(r['refined_pct']):.4f}%")

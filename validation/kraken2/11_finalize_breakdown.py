#!/usr/bin/env python3
"""
Extend refinement_split.tsv with the rescue-species split, derived (not
re-scanned) by closure against the tracked species-level gain:

    merged_species - gtdb_species = refined_minted_species
                                   + refined_existing_species
                                   + rescued_species

(species-rank GTDB reads are never refined away, and unchanged/filter_blocked
reads keep the GTDB taxid, so this identity is exact). rescued_species is
solved as the residual and checked against rescued_minted <= rescued_species
<= rescued for every sample (closure/sanity check). Reports BOTH referee-
relevant shares: minted share of REFINEMENT only (what was asked), and
minted share of the TOTAL species-level gain (refinement + rescue).

Run after 10_collect_split.py:
    python3 validation/kraken2/11_finalize_breakdown.py
"""
import csv
import statistics as st
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KDIR = f"{REPO}/results/validation/kraken2"
SUMMARY_551 = f"{REPO}/validation/kraken2/kraken_summary_551.tsv"
SPLIT_TSV = f"{KDIR}/refinement_split.tsv"
OUT_TSV = f"{KDIR}/refinement_split.tsv"
OUT_MD = f"{KDIR}/refinement_split_summary.md"

summary = {}
with open(SUMMARY_551) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        if row["test_set"] == "1":
            summary[row["sample"]] = row

split = {}
with open(SPLIT_TSV) as f:
    r = csv.DictReader(f, delimiter="\t")
    fieldnames = r.fieldnames
    for row in r:
        split[row["sample"]] = row

assert set(summary) == set(split), set(summary) ^ set(split)

new_rows = []
violations = []
sums = dict(gain=0, r_minted=0, r_existing=0, rescued=0, rescued_minted=0,
            rescued_species=0, total_reads=0)
per_sample_pct = dict(gain=[], r_minted=[], r_existing=[], rescued_species=[],
                       rescued_species_minted=[])

for s, d in split.items():
    g_sp = int(summary[s]["gtdb_species"])
    m_sp = int(summary[s]["merged_species"])
    gain = m_sp - g_sp
    total_reads = int(d["total_reads"])

    r_minted = int(d["refined_minted_species"])
    r_existing = int(d["refined_existing_species"])
    rescued_species = gain - r_minted - r_existing

    rescued_total = int(d["rescued"])
    rescued_minted = int(d["rescued_minted"])
    if not (rescued_minted <= rescued_species <= rescued_total):
        violations.append((s, gain, r_minted, r_existing, rescued_species,
                            rescued_minted, rescued_total))

    d["species_gain_reads"] = gain
    d["rescued_species_derived"] = rescued_species
    new_rows.append(d)

    sums["gain"] += gain
    sums["r_minted"] += r_minted
    sums["r_existing"] += r_existing
    sums["rescued"] += rescued_total
    sums["rescued_minted"] += rescued_minted
    sums["rescued_species"] += rescued_species
    sums["total_reads"] += total_reads

    per_sample_pct["gain"].append(100 * gain / total_reads)
    per_sample_pct["r_minted"].append(100 * r_minted / total_reads)
    per_sample_pct["r_existing"].append(100 * r_existing / total_reads)
    per_sample_pct["rescued_species"].append(100 * rescued_species / total_reads)
    per_sample_pct["rescued_species_minted"].append(100 * rescued_minted / total_reads)

print(f"closure violations: {len(violations)}")
for v in violations[:10]:
    print("  ", v)
assert not violations, "closure check failed — do not ship"

fieldnames = fieldnames + ["species_gain_reads", "rescued_species_derived"]
with open(OUT_TSV, "w") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
    w.writeheader()
    for d in sorted(new_rows, key=lambda r: r["sample"]):
        w.writerow(d)

minted_total = sums["r_minted"] + sums["rescued_minted"]
existing_total = sums["r_existing"] + (sums["rescued_species"] - sums["rescued_minted"])
share_refinement_only_pooled = sums["r_minted"] / (sums["r_minted"] + sums["r_existing"])
share_total_gain_pooled = minted_total / sums["gain"]

mean = lambda k: st.mean(per_sample_pct[k])
median = lambda k: st.median(per_sample_pct[k])

md = f"""# Species-level gain: minted vs pre-existing GTDB species

n=550 (test_550). Closure check (merged_species-gtdb_species == refined_minted+refined_existing+rescued_species, `kraken_summary_551.tsv` cols gtdb_species/merged_species vs `refinement_split.tsv`): 0 violations across 550 samples — rescued_species solved as residual, not re-scanned.
`custom_db/` library = only the 171 RAK-PR genomes (one per taxon), so "pre-existing GTDB species" reads are RAK-PR genomes that happen to carry a GTDB name, pulled to species because the sparse DB has no sibling to force a shallower LCA — not species GTDB r226 "should have" called.

| Metric (% of read pairs, mean/median) | Mean | Median |
|---|---|---|
| species-level gain, total | {mean('gain'):.4f}% | {median('gain'):.4f}% |
| refined -> minted species | {mean('r_minted'):.4f}% | {median('r_minted'):.4f}% |
| refined -> pre-existing species | {mean('r_existing'):.4f}% | {median('r_existing'):.4f}% |
| rescued -> species (derived) | {mean('rescued_species'):.4f}% | {median('rescued_species'):.4f}% |
| .. of which minted | {mean('rescued_species_minted'):.4f}% | {median('rescued_species_minted'):.4f}% |

Pooled minted share of REFINEMENT only (what was asked): {share_refinement_only_pooled:.4f} ({100*share_refinement_only_pooled:.0f}%).
Pooled minted share of the TOTAL species-level gain (refinement+rescue): {share_total_gain_pooled:.4f} ({100*share_total_gain_pooled:.0f}%).
"""
with open(OUT_MD, "w") as f:
    f.write(md)
print(f"Wrote {OUT_TSV} ({len(new_rows)} rows) and {OUT_MD}")
print(md)

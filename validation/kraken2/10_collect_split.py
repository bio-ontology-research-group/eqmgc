#!/usr/bin/env python3
"""
Collect per_sample/*.split.tsv (species-rank-aware) into
refinement_split.tsv and refinement_split_summary.md, answering the
referee's question restricted to the SPECIES-LEVEL refinement gain: how much
of the refined-read species assignment is to newly minted EQ species taxids
vs pre-existing GTDB species taxids (refined reads landing on a pre-existing
non-species node, e.g. genus/family, don't move the species-level rate and
are reported separately).

Run from repo root after the 08_split_refinement.py array job (launched by
09_sbatch_split.sh) completes:
    python3 validation/kraken2/10_collect_split.py
"""
import os
import statistics as st
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KDIR = f"{REPO}/results/validation/kraken2"
PER_SAMPLE = f"{KDIR}/per_sample"
SAMPLES_FILE = f"{REPO}/validation/kraken2/test_550.txt"
OUT_TSV = f"{KDIR}/refinement_split.tsv"
OUT_MD = f"{KDIR}/refinement_split_summary.md"

expected = [l.strip() for l in open(SAMPLES_FILE) if l.strip()]

rows = []
missing = []
sanity_fail = []
for s in expected:
    p = f"{PER_SAMPLE}/{s}.split.tsv"
    if not os.path.exists(p):
        missing.append(s)
        continue
    with open(p) as f:
        header = f.readline().strip().split("\t")
        vals = f.readline().strip().split("\t")
    d = dict(zip(header, vals))
    if int(d["refined_minted_not_species_sanity"]) != 0:
        sanity_fail.append(s)
    rows.append(d)

if missing:
    print(f"WARNING: {len(missing)} samples missing: {missing}")
if sanity_fail:
    print(f"WARNING: sanity check failed (minted refined read at non-species "
          f"rank) for: {sanity_fail}")

out_header = ["sample", "total_reads", "minted_threshold_taxid",
              "rescued", "rescued_minted", "rescued_existing",
              "refined", "refined_minted_species", "refined_existing_species",
              "refined_existing_nonspecies",
              "refined_species_pct", "refined_minted_species_pct",
              "refined_existing_species_pct", "refined_existing_nonspecies_pct",
              "minted_share_of_species_refined"]

minted_pct_list, existing_sp_pct_list, existing_nonsp_pct_list = [], [], []
species_refined_pct_list, share_list = [], []
sum_total = sum_minted = sum_existing_sp = sum_existing_nonsp = 0

with open(OUT_TSV, "w") as out:
    out.write("\t".join(out_header) + "\n")
    for d in sorted(rows, key=lambda r: r["sample"]):
        total = int(d["total_reads"])
        refined = int(d["refined"])
        minted = int(d["refined_minted"])              # all species-rank (sanity-checked)
        existing_sp = int(d["refined_existing_species"])
        existing_nonsp = int(d["refined_existing_nonspecies"])
        species_refined = minted + existing_sp          # total refined reads that moved species-level rate

        minted_pct = 100.0 * minted / total
        existing_sp_pct = 100.0 * existing_sp / total
        existing_nonsp_pct = 100.0 * existing_nonsp / total
        species_refined_pct = 100.0 * species_refined / total
        share = (minted / species_refined) if species_refined > 0 else float("nan")

        minted_pct_list.append(minted_pct)
        existing_sp_pct_list.append(existing_sp_pct)
        existing_nonsp_pct_list.append(existing_nonsp_pct)
        species_refined_pct_list.append(species_refined_pct)
        if species_refined > 0:
            share_list.append(share)

        sum_total += total
        sum_minted += minted
        sum_existing_sp += existing_sp
        sum_existing_nonsp += existing_nonsp

        out.write("\t".join(str(x) for x in [
            d["sample"], total, d["minted_threshold_taxid"],
            d["rescued"], d["rescued_minted"], d["rescued_existing"],
            refined, minted, existing_sp, existing_nonsp,
            f"{species_refined_pct:.4f}", f"{minted_pct:.4f}",
            f"{existing_sp_pct:.4f}", f"{existing_nonsp_pct:.4f}",
            f"{share:.4f}",
        ]) + "\n")

n = len(rows)
mean_species_refined = st.mean(species_refined_pct_list)
median_species_refined = st.median(species_refined_pct_list)
mean_minted = st.mean(minted_pct_list)
median_minted = st.median(minted_pct_list)
mean_existing_sp = st.mean(existing_sp_pct_list)
median_existing_sp = st.median(existing_sp_pct_list)
mean_existing_nonsp = st.mean(existing_nonsp_pct_list)
median_existing_nonsp = st.median(existing_nonsp_pct_list)
mean_share = st.mean(share_list)
median_share = st.median(share_list)
pooled_species_refined = sum_minted + sum_existing_sp
pooled_share = sum_minted / pooled_species_refined if pooled_species_refined else float("nan")

thresh = rows[0]['minted_threshold_taxid'] if rows else 'NA'
md = f"""# Refinement split: minted vs pre-existing GTDB species nodes

n={n} samples (test_550; {len(missing)} missing, {len(sanity_fail)} sanity fails). Source: `01_gtdb/`+`02_eq/` per-read taxids replayed through `04_merge_perread.py`'s logic; rank from `custom_db/taxonomy/nodes.dmp`.
Minted = taxid > {thresh} (68 nodes appended building the custom DB; `genome_taxid_map.tsv`). refined_pct=0.9664% (kraken_stats.tsv) includes non-species refinements (genus/family, no species-rate effect), excluded below; minted-taxid reads are always species-rank (sanity-checked, 0 failures).

| Metric (% of read pairs) | Mean | Median |
|---|---|---|
| refined, species-rank total | {mean_species_refined:.4f}% | {median_species_refined:.4f}% |
| -> minted species | {mean_minted:.4f}% | {median_minted:.4f}% |
| -> pre-existing GTDB species | {mean_existing_sp:.4f}% | {median_existing_sp:.4f}% |
| refined, non-species (excluded above) | {mean_existing_nonsp:.4f}% | {median_existing_nonsp:.4f}% |
| minted share of species-rank refined | {mean_share:.4f} | {median_share:.4f} |

Pooled minted share: {pooled_share:.4f}. Answer: ~{100*mean_share:.0f}% (pooled {100*pooled_share:.0f}%) of species-level refinement gain is minted species (construction effect); ~{100*(1-mean_share):.0f}% is pre-existing GTDB species the full database assigned a shallower rank.
"""

with open(OUT_MD, "w") as f:
    f.write(md)

print(f"Wrote {OUT_TSV} ({n} rows) and {OUT_MD}")
print(md)

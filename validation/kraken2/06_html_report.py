#!/usr/bin/env python3
"""
Generate a self-contained HTML report for the Kraken2 GTDB-only vs Merged comparison.
Uses matplotlib for static charts embedded as base64 PNGs — no internet needed.
"""

import csv
import os
import io
import base64
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

# ── Paths ─────────────────────────────────────────────────────────────────────
REPO = Path(__file__).resolve().parents[2]
SUMMARY      = f"{REPO}/results/validation/kraken2/03_merged/merge_summary.tsv"
TAXID_MAP    = f"{REPO}/results/validation/kraken2/custom_db/genome_taxid_map.tsv"
GTDB_DIR     = f"{REPO}/results/validation/kraken2/01_gtdb"
MERGED_DIR   = f"{REPO}/results/validation/kraken2/03_merged"
OUT_HTML     = f"{REPO}/results/validation/kraken2/report.html"

# ── Load data ─────────────────────────────────────────────────────────────────
with open(SUMMARY) as f:
    rows = list(csv.DictReader(f, delimiter="\t"))

for r in rows:
    r["_total"]        = int(r["total_reads"])
    r["_gtdb_cl_pct"]  = float(r["gtdb_classified_pct"])
    r["_mrg_cl_pct"]   = float(r["merged_classified_pct"])
    r["_gtdb_sp_pct"]  = float(r["gtdb_species_pct"])
    r["_mrg_sp_pct"]   = float(r["merged_species_pct"])
    r["_refined_pct"]  = float(r["refined_pct"])
    r["_rescued_pct"]  = float(r["rescued_pct"])
    r["_refined"]      = int(r["refined"])
    r["_rescued"]      = int(r["rescued"])
    r["_sp_gain"]      = r["_mrg_sp_pct"] - r["_gtdb_sp_pct"]
    r["_cl_gain"]      = r["_mrg_cl_pct"] - r["_gtdb_cl_pct"]

n = len(rows)
samples      = [r["sample"]        for r in rows]
gtdb_sp      = [r["_gtdb_sp_pct"]  for r in rows]
mrg_sp       = [r["_mrg_sp_pct"]   for r in rows]
sp_gain      = [r["_sp_gain"]      for r in rows]
gtdb_cl      = [r["_gtdb_cl_pct"]  for r in rows]
mrg_cl       = [r["_mrg_cl_pct"]   for r in rows]
refined_pct  = [r["_refined_pct"]  for r in rows]
rescued_pct  = [r["_rescued_pct"]  for r in rows]
total_reads  = [r["_total"]        for r in rows]

# Summary stats
mean_gtdb_sp   = statistics.mean(gtdb_sp)
mean_mrg_sp    = statistics.mean(mrg_sp)
mean_gtdb_cl   = statistics.mean(gtdb_cl)
mean_mrg_cl    = statistics.mean(mrg_cl)
mean_refined   = statistics.mean(refined_pct)
mean_rescued   = statistics.mean(rescued_pct)
mean_sp_gain   = statistics.mean(sp_gain)
n_improved     = sum(1 for g in sp_gain if g > 0)

# ── Per-genome contribution analysis ──────────────────────────────────────────
print("Loading genome taxid map...")
taxid_to_genome = {}   # taxid (int) -> {genome, match_type, species_name}
with open(TAXID_MAP) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        tid = int(row["taxid"])
        taxid_to_genome[tid] = row
        # For novel_genus_under_family, the genus taxid = species_taxid - 1
        if row["match_type"] == "novel_genus_under_family":
            taxid_to_genome[tid - 1] = {
                "genome": row["genome"],
                "match_type": "novel_genus_under_family",
                "species_name": row["species_name"].split(" sp_EQ_")[0],  # genus name
            }

all_taxids = set(taxid_to_genome.keys())

def parse_report_direct(path):
    """Return dict: taxid (int) -> direct_reads (int) for all taxa in report."""
    d = {}
    if not os.path.exists(path):
        return d
    with open(path) as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 6:
                continue
            try:
                tid    = int(parts[4].strip())
                direct = int(parts[2])
                d[tid] = direct
            except ValueError:
                continue
    return d

# genome -> {n_samples, total_reads, per_sample: {sample: reads}}
genome_stats = defaultdict(lambda: {"n_samples": 0, "total_reads": 0, "per_sample": {}})

sample_list = [r["sample"] for r in rows]
print(f"Parsing {len(sample_list)} report pairs for per-genome contribution...")

for sample in sample_list:
    gtdb_counts   = parse_report_direct(f"{GTDB_DIR}/{sample}.kraken2.report")
    merged_counts = parse_report_direct(f"{MERGED_DIR}/{sample}.kraken2.report")

    for tid in all_taxids:
        contrib = max(0, merged_counts.get(tid, 0) - gtdb_counts.get(tid, 0))
        if contrib > 0:
            genome = taxid_to_genome[tid]["genome"]
            genome_stats[genome]["n_samples"]   += 1
            genome_stats[genome]["total_reads"] += contrib
            genome_stats[genome]["per_sample"][sample] = \
                genome_stats[genome]["per_sample"].get(sample, 0) + contrib

# Merge per-genome stats back with taxid_map info
genome_rows = []
processed = set()
with open(TAXID_MAP) as f:
    for row in csv.DictReader(f, delimiter="\t"):
        g = row["genome"]
        if g in processed:
            continue
        processed.add(g)
        s = genome_stats.get(g, {"n_samples": 0, "total_reads": 0, "per_sample": {}})
        n_s = s["n_samples"]
        tot = s["total_reads"]
        mean_r = (tot / n_s) if n_s > 0 else 0
        genome_rows.append({
            "genome":       g,
            "species_name": row["species_name"],
            "match_type":   row["match_type"],
            "n_samples":    n_s,
            "total_reads":  tot,
            "mean_reads":   mean_r,
            "pct_samples":  100 * n_s / len(sample_list),
        })

genome_rows.sort(key=lambda r: r["total_reads"], reverse=True)
n_contributing = sum(1 for r in genome_rows if r["n_samples"] > 0)
top_genome     = genome_rows[0] if genome_rows else {}

print(f"  {n_contributing}/167 genomes contribute reads in at least 1 sample")

# ── Chart helper ──────────────────────────────────────────────────────────────
BLUE   = "#2B6CB0"
GREEN  = "#276749"
ORANGE = "#C05621"
GRAY   = "#718096"

def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()

def styled_fig(w=7, h=4):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(labelsize=9)
    return fig, ax

# ── Chart 1: GTDB vs Merged species% scatter ─────────────────────────────────
fig, ax = styled_fig(6, 5)
sc = ax.scatter(gtdb_sp, mrg_sp, c=sp_gain, cmap="RdYlGn", s=30, alpha=0.8,
                vmin=min(sp_gain), vmax=max(sp_gain))
lims = [min(min(gtdb_sp), min(mrg_sp)) - 1, max(max(gtdb_sp), max(mrg_sp)) + 1]
ax.plot(lims, lims, "k--", lw=0.8, alpha=0.4, label="No change")
ax.set_xlabel("GTDB-only: species-level reads (%)", fontsize=10)
ax.set_ylabel("Merged: species-level reads (%)", fontsize=10)
ax.set_title("Species-level Classification: GTDB-only vs Merged", fontsize=11, fontweight="bold")
plt.colorbar(sc, ax=ax, label="Species % gain")
ax.legend(fontsize=8)
chart1 = fig_to_b64(fig)

# ── Chart 2: Histogram of species% gain ──────────────────────────────────────
fig, ax = styled_fig(6, 4)
ax.hist(sp_gain, bins=30, color=GREEN, edgecolor="white", linewidth=0.5)
ax.axvline(0, color="black", lw=1, linestyle="--", alpha=0.5)
ax.axvline(mean_sp_gain, color=ORANGE, lw=1.5, linestyle="-", label=f"Mean: {mean_sp_gain:.2f}%")
ax.set_xlabel("Species % gain (Merged − GTDB-only)", fontsize=10)
ax.set_ylabel("Number of samples", fontsize=10)
ax.set_title("Distribution of Species-level Classification Gain", fontsize=11, fontweight="bold")
ax.legend(fontsize=8)
chart2 = fig_to_b64(fig)

# ── Chart 3: Refined reads% per sample (top 30 sorted) ───────────────────────
rows_sorted_refined = sorted(rows, key=lambda r: r["_refined_pct"], reverse=True)[:30]
fig, ax = styled_fig(9, 4)
ax.bar([r["sample"] for r in rows_sorted_refined],
       [r["_refined_pct"] for r in rows_sorted_refined],
       color=BLUE, edgecolor="white", linewidth=0.5)
ax.axhline(mean_refined, color=ORANGE, lw=1.2, linestyle="--", label=f"Mean: {mean_refined:.4f}%")
ax.set_ylabel("Refined reads (%)", fontsize=10)
ax.set_title("Top 30 Samples: Reads Refined to Deeper Classification by EQ DB", fontsize=11, fontweight="bold")
ax.set_xticks(range(len(rows_sorted_refined)))
ax.set_xticklabels([r["sample"] for r in rows_sorted_refined], rotation=45, ha="right", fontsize=7)
ax.legend(fontsize=8)
chart3 = fig_to_b64(fig)

# ── Chart 4: Rescued reads% per sample (top 30 sorted) ───────────────────────
rows_sorted_rescued = sorted(rows, key=lambda r: r["_rescued_pct"], reverse=True)[:30]
fig, ax = styled_fig(9, 4)
ax.bar([r["sample"] for r in rows_sorted_rescued],
       [r["_rescued_pct"] for r in rows_sorted_rescued],
       color=ORANGE, edgecolor="white", linewidth=0.5)
ax.axhline(mean_rescued, color=BLUE, lw=1.2, linestyle="--", label=f"Mean: {mean_rescued:.4f}%")
ax.set_ylabel("Rescued reads (%)", fontsize=10)
ax.set_title("Top 30 Samples: Unclassified Reads Rescued by EQ DB", fontsize=11, fontweight="bold")
ax.set_xticks(range(len(rows_sorted_rescued)))
ax.set_xticklabels([r["sample"] for r in rows_sorted_rescued], rotation=45, ha="right", fontsize=7)
ax.legend(fontsize=8)
chart4 = fig_to_b64(fig)

# ── Chart 5: Histogram refined reads% ────────────────────────────────────────
fig, ax = styled_fig(6, 4)
ax.hist(refined_pct, bins=30, color=BLUE, edgecolor="white", linewidth=0.5)
ax.axvline(mean_refined, color=ORANGE, lw=1.5, linestyle="-", label=f"Mean: {mean_refined:.4f}%")
ax.set_xlabel("Refined reads % (genus → species via EQ DB)", fontsize=10)
ax.set_ylabel("Number of samples", fontsize=10)
ax.set_title("Distribution of Refined Reads", fontsize=11, fontweight="bold")
ax.legend(fontsize=8)
chart5 = fig_to_b64(fig)

# ── Chart 6: Histogram rescued reads% ────────────────────────────────────────
fig, ax = styled_fig(6, 4)
ax.hist(rescued_pct, bins=30, color=ORANGE, edgecolor="white", linewidth=0.5)
ax.axvline(mean_rescued, color=BLUE, lw=1.5, linestyle="-", label=f"Mean: {mean_rescued:.4f}%")
ax.set_xlabel("Rescued reads % (unclassified → classified via EQ DB)", fontsize=10)
ax.set_ylabel("Number of samples", fontsize=10)
ax.set_title("Distribution of Rescued Reads", fontsize=11, fontweight="bold")
ax.legend(fontsize=8)
chart6 = fig_to_b64(fig)

# ── Chart 7: GTDB classified% vs species% gain scatter ───────────────────────
fig, ax = styled_fig(6, 4)
ax.scatter(gtdb_cl, sp_gain, c=BLUE, s=25, alpha=0.7)
ax.axhline(0, color="black", lw=0.8, linestyle="--", alpha=0.4)
ax.set_xlabel("GTDB-only classified reads (%)", fontsize=10)
ax.set_ylabel("Species % gain (Merged − GTDB-only)", fontsize=10)
ax.set_title("Baseline Classification vs Species-level Gain", fontsize=11, fontweight="bold")
chart7 = fig_to_b64(fig)

# ── Chart 8: Paired bar: GTDB vs Merged (species & classified) means ──────────
fig, ax = styled_fig(6, 4)
cats   = ["Classified\n(any rank)", "Species-level"]
gtdb_v = [mean_gtdb_cl, mean_gtdb_sp]
mrg_v  = [mean_mrg_cl,  mean_mrg_sp]
x = np.arange(len(cats))
w = 0.35
b1 = ax.bar(x - w/2, gtdb_v, w, label="GTDB-only", color=GRAY,   edgecolor="white")
b2 = ax.bar(x + w/2, mrg_v,  w, label="Merged",     color=GREEN,  edgecolor="white")
for bar in list(b1) + list(b2):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
            f"{bar.get_height():.2f}%", ha="center", va="bottom", fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels(cats, fontsize=10)
ax.set_ylabel("Mean % of total reads", fontsize=10)
ax.set_title("Mean Classification Rates Across All Samples", fontsize=11, fontweight="bold")
ax.legend(fontsize=9)
ax.set_ylim(0, max(gtdb_v + mrg_v) * 1.15)
chart8 = fig_to_b64(fig)

# ── Chart 9: Top 30 genomes by number of samples ─────────────────────────────
top30_prev = sorted(genome_rows, key=lambda r: r["n_samples"], reverse=True)[:30]
colors_prev = [GREEN if r["match_type"] != "species_exact" else BLUE for r in top30_prev]
fig, ax = styled_fig(10, 4.5)
bars = ax.barh([r["species_name"] for r in reversed(top30_prev)],
               [r["n_samples"]    for r in reversed(top30_prev)],
               color=list(reversed(colors_prev)), edgecolor="white", linewidth=0.5)
ax.axvline(len(sample_list), color="black", lw=0.8, linestyle="--", alpha=0.3, label=f"All {len(sample_list)} samples")
ax.set_xlabel("Number of samples with contribution > 0 reads", fontsize=10)
ax.set_title("EQ Genome Prevalence: Samples Where Each Genome Contributes Reads", fontsize=11, fontweight="bold")
ax.tick_params(axis="y", labelsize=7)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=GREEN, label="Novel (new species/genus)"),
                   Patch(color=BLUE,  label="Species exact (GTDB known)"),
                   Patch(color="black", linestyle="--", label=f"All {len(sample_list)} samples")],
          fontsize=8, loc="lower right")
chart9 = fig_to_b64(fig)

# ── Chart 10: Top 30 genomes by total reads contributed ───────────────────────
top30_reads = sorted(genome_rows, key=lambda r: r["total_reads"], reverse=True)[:30]
colors_reads = [GREEN if r["match_type"] != "species_exact" else BLUE for r in top30_reads]
fig, ax = styled_fig(10, 4.5)
ax.barh([r["species_name"] for r in reversed(top30_reads)],
        [r["total_reads"]  for r in reversed(top30_reads)],
        color=list(reversed(colors_reads)), edgecolor="white", linewidth=0.5)
ax.set_xlabel("Total reads contributed across all samples", fontsize=10)
ax.set_title("EQ Genome Impact: Total Reads Contributed to Classification", fontsize=11, fontweight="bold")
ax.tick_params(axis="y", labelsize=7)
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}M" if x >= 1e6 else f"{x/1e3:.0f}K"))
from matplotlib.patches import Patch as Patch2
ax.legend(handles=[Patch2(color=GREEN, label="Novel (new species/genus)"),
                   Patch2(color=BLUE,  label="Species exact (GTDB known)")],
          fontsize=8, loc="lower right")
chart10 = fig_to_b64(fig)

# ── Chart 11: Rank-contribution curve (all 167 genomes, log scale) ────────────
sorted_by_reads = sorted(genome_rows, key=lambda r: r["total_reads"], reverse=True)
ranks  = list(range(1, len(sorted_by_reads) + 1))
totals = [r["total_reads"] for r in sorted_by_reads]
colors_rank = [GREEN if r["match_type"] != "species_exact" else BLUE for r in sorted_by_reads]

fig, ax = styled_fig(7, 5)
ax.scatter(ranks, totals, c=colors_rank, s=28, alpha=0.85, zorder=3)
ax.set_yscale("log")
ax.set_xlabel("Genome rank (sorted by total reads contributed)", fontsize=10)
ax.set_ylabel("Total reads contributed (log scale)", fontsize=10)
ax.set_title("Contribution Curve: All 167 EQ Genomes", fontsize=11, fontweight="bold")
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}M" if x >= 1e6 else (f"{x/1e3:.0f}K" if x >= 1e3 else str(int(x)))))
# Label top 10
for i, r in enumerate(sorted_by_reads[:10]):
    label = " ".join(r["species_name"].split()[:3])
    ax.annotate(label, xy=(i+1, r["total_reads"]),
                xytext=(5, 2), textcoords="offset points", fontsize=6, alpha=0.85)
from matplotlib.patches import Patch as Patch3
ax.legend(handles=[Patch3(color=GREEN, label="Novel species/genus"),
                   Patch3(color=BLUE,  label="Species exact")],
          fontsize=8)
chart11 = fig_to_b64(fig)

# ── Chart 12: Novel vs species_exact contribution breakdown ───────────────────
novel_total = sum(r["total_reads"] for r in genome_rows if r["match_type"] != "species_exact")
exact_total = sum(r["total_reads"] for r in genome_rows if r["match_type"] == "species_exact")
novel_n     = sum(1 for r in genome_rows if r["match_type"] != "species_exact" and r["n_samples"] > 0)
exact_n     = sum(1 for r in genome_rows if r["match_type"] == "species_exact"  and r["n_samples"] > 0)
fig, axes = plt.subplots(1, 2, figsize=(8, 4))
for ax in axes:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
labels = ["Novel\nspecies/genus", "Species exact\n(GTDB known)"]
axes[0].bar(labels, [novel_total, exact_total], color=[GREEN, BLUE], edgecolor="white")
axes[0].set_ylabel("Total reads contributed", fontsize=10)
axes[0].set_title("Total Reads by Genome Type", fontsize=10, fontweight="bold")
axes[0].yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/1e6:.1f}M" if x >= 1e6 else f"{x/1e3:.0f}K"))
axes[1].bar(labels, [novel_n, exact_n], color=[GREEN, BLUE], edgecolor="white")
axes[1].set_ylabel("Genomes contributing (≥1 sample)", fontsize=10)
axes[1].set_title("Contributing Genomes by Type", fontsize=10, fontweight="bold")
fig.tight_layout()
chart12 = fig_to_b64(fig)

# ── Build per-genome table ─────────────────────────────────────────────────────
genome_table_html = ""
for r in genome_rows:
    mt = r["match_type"]
    if mt == "species_exact":
        badge = '<span class="badge gray">species exact</span>'
    elif mt == "novel_species_under_genus":
        badge = '<span class="badge green">novel species</span>'
    else:
        badge = '<span class="badge green">novel genus</span>'
    reads_fmt = f"{r['total_reads']:,}" if r["total_reads"] > 0 else "—"
    mean_fmt  = f"{r['mean_reads']:,.0f}"  if r["n_samples"] > 0  else "—"
    samp_fmt  = f"{r['n_samples']}"        if r["n_samples"] > 0  else "0"
    pct_fmt   = f"{r['pct_samples']:.1f}%" if r["n_samples"] > 0  else "0%"
    genome_table_html += f"""
    <tr>
        <td><code style="font-size:0.85em">{r['genome']}</code></td>
        <td>{r['species_name']}</td>
        <td>{badge}</td>
        <td>{samp_fmt} ({pct_fmt})</td>
        <td>{reads_fmt}</td>
        <td>{mean_fmt}</td>
    </tr>"""

# ── Build per-sample table ─────────────────────────────────────────────────────
rows_for_table = sorted(rows, key=lambda r: r["_refined_pct"], reverse=True)

table_rows_html = ""
for r in rows_for_table:
    sp_g = r["_sp_gain"]
    color = "#276749" if sp_g > 0 else "#C05621" if sp_g < 0 else "#718096"
    sign  = "+" if sp_g >= 0 else ""
    table_rows_html += f"""
    <tr>
        <td>{r['sample']}</td>
        <td>{r['_total']:,}</td>
        <td>{r['_gtdb_cl_pct']:.2f}%</td>
        <td>{r['_mrg_cl_pct']:.2f}%</td>
        <td>{r['_gtdb_sp_pct']:.2f}%</td>
        <td>{r['_mrg_sp_pct']:.2f}%</td>
        <td style="color:{color};font-weight:600">{sign}{sp_g:.2f}%</td>
        <td>{r['_refined']:,} ({r['_refined_pct']:.4f}%)</td>
        <td>{r['_rescued']:,} ({r['_rescued_pct']:.4f}%)</td>
    </tr>"""

# ── Render HTML ───────────────────────────────────────────────────────────────
html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Kraken2 Classification Report: GTDB-only vs Merged (GTDB+EQ)</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         background: #f7fafc; color: #2d3748; margin: 0; padding: 0; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px; }}
  h1 {{ font-size: 1.8em; font-weight: 700; color: #1a202c; margin-bottom: 4px; }}
  h2 {{ font-size: 1.2em; font-weight: 600; color: #2d3748; margin: 32px 0 12px; border-bottom: 2px solid #e2e8f0; padding-bottom: 6px; }}
  .subtitle {{ color: #718096; font-size: 0.95em; margin-bottom: 28px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 32px; }}
  .card {{ background: white; border-radius: 10px; padding: 18px 22px; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
           min-width: 160px; flex: 1; }}
  .card .label {{ font-size: 0.78em; color: #718096; text-transform: uppercase; letter-spacing: 0.05em; }}
  .card .value {{ font-size: 1.7em; font-weight: 700; color: #1a202c; margin-top: 4px; }}
  .card .sub   {{ font-size: 0.82em; color: #718096; margin-top: 2px; }}
  .card.green .value {{ color: #276749; }}
  .card.blue  .value {{ color: #2B6CB0; }}
  .card.orange .value {{ color: #C05621; }}
  .charts-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 28px; }}
  .chart-box {{ background: white; border-radius: 10px; padding: 16px; box-shadow: 0 1px 4px rgba(0,0,0,0.08); }}
  .chart-box.wide {{ grid-column: 1 / -1; }}
  .chart-box img {{ width: 100%; border-radius: 4px; }}
  .chart-box .caption {{ font-size: 0.82em; color: #718096; margin-top: 8px; text-align: center; }}
  table {{ width: 100%; border-collapse: collapse; background: white; border-radius: 10px;
           overflow: hidden; box-shadow: 0 1px 4px rgba(0,0,0,0.08); font-size: 0.85em; }}
  thead {{ background: #2B6CB0; color: white; }}
  th {{ padding: 10px 12px; text-align: left; font-weight: 600; font-size: 0.82em; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #e2e8f0; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #ebf8ff; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px;
            font-size: 0.78em; font-weight: 600; }}
  .badge.green  {{ background: #c6f6d5; color: #276749; }}
  .badge.gray   {{ background: #e2e8f0; color: #4a5568; }}
  .method-box {{ background: #ebf8ff; border-left: 4px solid #2B6CB0; border-radius: 6px;
                 padding: 14px 18px; margin-bottom: 28px; font-size: 0.9em; line-height: 1.6; }}
  .method-box strong {{ color: #2B6CB0; }}
</style>
</head>
<body>
<div class="container">

<h1>Kraken2 Classification Report</h1>
<p class="subtitle">GTDB r226 only (DB-A) vs GTDB r226 + Empty Quarter genomes (DB-B, merged) &mdash; {n} samples</p>

<div class="method-box">
  <strong>Method:</strong> Reads classified against <strong>GTDB r226</strong> and independently against a
  <strong>custom EQ database</strong> (167 dereplicated Empty Quarter genomes). For each read, the deeper
  (more specific) taxonomic classification is kept. Reads previously <em>unclassified</em> by GTDB but
  classified by EQ are counted as <strong>rescued</strong>. Reads classified at a higher rank by GTDB
  but resolved deeper by EQ are counted as <strong>refined</strong>.
</div>

<div class="cards">
  <div class="card">
    <div class="label">Samples</div>
    <div class="value">{n}</div>
    <div class="sub">total analyzed</div>
  </div>
  <div class="card">
    <div class="label">GTDB species-level (mean)</div>
    <div class="value">{mean_gtdb_sp:.1f}%</div>
    <div class="sub">of total reads</div>
  </div>
  <div class="card green">
    <div class="label">Merged species-level (mean)</div>
    <div class="value">{mean_mrg_sp:.1f}%</div>
    <div class="sub">of total reads</div>
  </div>
  <div class="card green">
    <div class="label">Species-level gain</div>
    <div class="value">+{mean_sp_gain:.2f}%</div>
    <div class="sub">mean across samples</div>
  </div>
  <div class="card blue">
    <div class="label">Refined reads (mean)</div>
    <div class="value">{mean_refined:.2f}%</div>
    <div class="sub">pushed to deeper rank by EQ</div>
  </div>
  <div class="card orange">
    <div class="label">Rescued reads (mean)</div>
    <div class="value">{mean_rescued:.4f}%</div>
    <div class="sub">unclassified → classified by EQ</div>
  </div>
  <div class="card green">
    <div class="label">Samples improved</div>
    <div class="value">{n_improved}/{n}</div>
    <div class="sub">gained species-level reads</div>
  </div>
  <div class="card blue">
    <div class="label">EQ genomes contributing</div>
    <div class="value">{n_contributing}/167</div>
    <div class="sub">in at least 1 sample</div>
  </div>
  <div class="card green">
    <div class="label">Top contributor</div>
    <div class="value" style="font-size:1em">{top_genome.get('species_name','—')}</div>
    <div class="sub">{top_genome.get('n_samples',0)} samples / {top_genome.get('total_reads',0):,} reads</div>
  </div>
</div>

<h2>Classification Overview</h2>
<div class="charts-grid">
  <div class="chart-box">
    <img src="data:image/png;base64,{chart8}" alt="Mean classification rates">
    <div class="caption">Mean % of reads classified at any rank and at species level, GTDB-only vs Merged</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart1}" alt="Species scatter">
    <div class="caption">Per-sample species-level reads: GTDB-only vs Merged. Color = species % gain.</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart2}" alt="Species gain histogram">
    <div class="caption">Distribution of species-level classification gain across all {n} samples</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart7}" alt="Baseline vs gain">
    <div class="caption">Baseline GTDB classification rate vs species-level gain per sample</div>
  </div>
</div>

<h2>Refined &amp; Rescued Reads</h2>
<div class="charts-grid">
  <div class="chart-box wide">
    <img src="data:image/png;base64,{chart3}" alt="Refined reads top 30">
    <div class="caption">Top 30 samples by reads refined to a deeper taxonomic level by EQ custom DB</div>
  </div>
  <div class="chart-box wide">
    <img src="data:image/png;base64,{chart4}" alt="Rescued reads top 30">
    <div class="caption">Top 30 samples by previously unclassified reads rescued by EQ custom DB</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart5}" alt="Refined histogram">
    <div class="caption">Distribution of refined reads % across all {n} samples</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart6}" alt="Rescued histogram">
    <div class="caption">Distribution of rescued reads % across all {n} samples</div>
  </div>
</div>

<h2>EQ Genome Contributions</h2>
<p style="font-size:0.85em;color:#718096">
  For each EQ genome, contribution = reads in merged report at that genome's taxid − reads in GTDB-only report at the same taxid.
  Novel genomes (new species/genus not in GTDB) have zero baseline, so all their reads are new.
  Species-exact genomes show reads that EQ pushed from genus → species level.
</p>
<div class="charts-grid">
  <div class="chart-box wide">
    <img src="data:image/png;base64,{chart9}" alt="Genome prevalence">
    <div class="caption">Top 30 EQ genomes by number of samples where they contribute classified reads. Green = novel; Blue = species known in GTDB.</div>
  </div>
  <div class="chart-box wide">
    <img src="data:image/png;base64,{chart10}" alt="Genome total reads">
    <div class="caption">Top 30 EQ genomes by total reads contributed across all {n} samples</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart11}" alt="Rank-contribution curve">
    <div class="caption">Rank-contribution curve for all 167 EQ genomes (log scale). Shows whether a few genomes dominate or contributions are broadly distributed. Top 10 labelled.</div>
  </div>
  <div class="chart-box">
    <img src="data:image/png;base64,{chart12}" alt="Novel vs exact breakdown">
    <div class="caption">Total reads and contributing genome count split by novel vs GTDB-known genomes</div>
  </div>
</div>

<h3 style="font-size:1em;font-weight:600;color:#2d3748;margin:24px 0 8px">All 167 EQ Genomes — Contribution Summary</h3>
<p style="font-size:0.85em;color:#718096;margin-bottom:12px">Sorted by total reads contributed. Mean reads = average per contributing sample only.</p>
<table>
  <thead>
    <tr>
      <th>Genome</th>
      <th>Species name</th>
      <th>Type</th>
      <th>Samples</th>
      <th>Total reads</th>
      <th>Mean reads/sample</th>
    </tr>
  </thead>
  <tbody>
    {genome_table_html}
  </tbody>
</table>

<h2>Per-sample Summary</h2>
<p style="font-size:0.85em;color:#718096">Sorted by refined reads %. Refined = reads reclassified to a deeper rank by EQ DB. Rescued = previously unclassified reads now classified by EQ DB.</p>
<table>
  <thead>
    <tr>
      <th>Sample</th>
      <th>Total reads</th>
      <th>GTDB classified</th>
      <th>Merged classified</th>
      <th>GTDB species</th>
      <th>Merged species</th>
      <th>Species gain</th>
      <th>Refined</th>
      <th>Rescued</th>
    </tr>
  </thead>
  <tbody>
    {table_rows_html}
  </tbody>
</table>

<p style="margin-top:28px;font-size:0.8em;color:#a0aec0;text-align:center;">
Generated from {SUMMARY}
</p>

</div>
</body>
</html>"""

with open(OUT_HTML, "w") as f:
    f.write(html)

print(f"Report written: {OUT_HTML}")
sz = os.path.getsize(OUT_HTML) / 1024
print(f"Size: {sz:.0f} KB")

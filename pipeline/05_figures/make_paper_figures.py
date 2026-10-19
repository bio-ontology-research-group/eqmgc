#!/usr/bin/env python3
"""Make Fig. 2 (genome QC scatter) and Fig. 3 (read-classification gain).

Reads only from existing repo tables. Writes vector PDFs to paper/figures/.
Run from the repo root.

Outputs
-------
  paper/figures/fig2_qc_quality.pdf            Genome QC scatter (722 genomes)
  paper/figures/fig3_kraken_classification.pdf Per-sample species-level gain (550)

Each figure prints a one-line summary stat for sanity-checking.
"""

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ============================================================================
# === constants: palette + paths + sizes ===
# ============================================================================

# Palette matched to Fig. 1 (iTOL muted hues). See manuscript / task spec.
OLIVE = "#8B9942"
BLUE = "#3155A4"
AMBER = "#D4A02C"
MAGENTA = "#D81B60"  # "RAK-PR contribution / novel"
GREY = "#9E9E9E"     # "known / baseline"
TEXT_GREY = "#555555"
GUIDE_GREY = "#aaaaaa"

# Fig. 2 quality tiers (ordered by quality).
TIER_COLORS = {"HQ": OLIVE, "NC": BLUE, "MQ": AMBER}
TIER_ORDER = ["HQ", "NC", "MQ"]
TIER_LABELS = {"HQ": "High quality", "NC": "Near complete", "MQ": "Medium quality"}

# Paths (relative to working directory).
QC_TSV = "data/all_qc_results.tsv"
MERGE_TSV = "validation/kraken2/kraken_summary_551.tsv"  # from 07_cohort_stats.py
OUT_DIR = "paper/figures"

# Shared typography / sizing for visual coherence across both PDFs.
matplotlib.rcParams.update({
    "pdf.fonttype": 42,          # embed TrueType fonts (no Type-3)
    "ps.fonttype": 42,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 8,
    "axes.labelsize": 9,
    "axes.titlesize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 7.5,
    "axes.linewidth": 0.7,
    "xtick.major.width": 0.7,
    "ytick.major.width": 0.7,
    "axes.edgecolor": TEXT_GREY,
    "text.color": TEXT_GREY,
    "axes.labelcolor": TEXT_GREY,
    "xtick.color": TEXT_GREY,
    "ytick.color": TEXT_GREY,
})


def _despine(ax, keep=("left", "bottom")):
    """Drop top/right (and any not-kept) spines for a clean, minimal frame."""
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(side in keep)


# ============================================================================
# === data loaders (one function per source TSV) ===
# ============================================================================

def load_qc():
    """Load genome QC table, strip Windows CRs, keep the 722-genome catalogue.

    The file has Windows line endings; the last column (quality_tier) reads as
    e.g. 'LQ\\r' unless stripped. Filtering quality_tier != 'LQ' then yields the
    722 catalogue genomes (1301 -> 722).
    """
    df = pd.read_csv(QC_TSV, sep="\t", dtype=str)
    # Strip stray CRs / whitespace from every string cell (covers the tier col).
    for col in df.columns:
        df[col] = df[col].str.strip()
    df["checkm2_completeness"] = df["checkm2_completeness"].astype(float)
    df["checkm2_contamination"] = df["checkm2_contamination"].astype(float)
    cat = df[df["quality_tier"] != "LQ"].copy()
    return cat


def load_merge():
    """Load the 551-cohort classification table; keep the 550-sample test set.

    kraken_summary_551.tsv (07_cohort_stats.py) restricts merge_summary.tsv to
    the 551 canonical soil libraries; test_set == 1 drops the one library
    below the 10,000-read-pair rule (F5Dr1).
    """
    df = pd.read_csv(MERGE_TSV, sep="\t")
    df = df[df["test_set"] == 1]
    df = df[["sample", "gtdb_species_pct", "merged_species_pct"]].copy()
    df["delta"] = df["merged_species_pct"] - df["gtdb_species_pct"]
    return df


# ============================================================================
# === figure 2 builder ===
# ============================================================================

# SUPERSEDED: Fig. 2 is now built by make_fig2_quality.py (four panels). This builder still writes
# paper/figures/fig2_qc_quality.pdf when main() runs; rerun make_fig2_quality.py afterwards.
def build_fig2(cat):
    """Genome QC scatter: tier-coloured points with MIMAG threshold guides.

    Marginal histograms were dropped: the distribution is so concentrated
    (>74% of genomes at >=99% completeness, >76% at <=1% contamination) that
    each marginal collapses to a single dominant bar and conveys nothing the
    scatter doesn't. The recovered canvas is spent on a larger, legible scatter.

    No HQ region is shaded: the tier call is NOT a CheckM2-only threshold but a
    conjunction (CheckM2 >=90 & contamination <=5 & BUSCO >=90 & rRNA/tRNA
    present), so a CheckM2-axes box would wrongly enclose 45 non-HQ genomes.
    """
    fig, ax = plt.subplots(figsize=(6.3, 4.7))
    fig.subplots_adjust(left=0.085, right=0.975, bottom=0.115, top=0.965)

    comp = cat["checkm2_completeness"].values
    cont = cat["checkm2_contamination"].values
    ymax = max(11, cont.max() * 1.08)
    xlo, xhi = 45, 101

    # MIMAG threshold guides (drawn under the points).
    for x in (50, 90):
        ax.axvline(x, color=GUIDE_GREY, ls="--", lw=0.7, zorder=1)
    for y in (5, 10):
        ax.axhline(y, color=GUIDE_GREY, ls="--", lw=0.7, zorder=1)

    # Scatter, one layer per tier, drawn MQ -> NC -> HQ so the HQ points sit on
    # top of the dense right-edge pile (PI review 2026-10-05, item 20); the legend
    # keeps quality order. Small markers + transparency keep the pile readable.
    handles = {}
    for z, tier in enumerate(reversed(TIER_ORDER), start=3):
        m = (cat["quality_tier"] == tier).values
        handles[tier] = ax.scatter(comp[m], cont[m], s=11, c=TIER_COLORS[tier],
                                   edgecolors="none", alpha=0.6, zorder=z,
                                   label=f"{TIER_LABELS[tier]} ({int(m.sum())})")

    ax.set_xlabel("CheckM2 completeness (%)")
    ax.set_ylabel("CheckM2 contamination (%)")
    ax.set_xlim(xlo, xhi)
    ax.set_ylim(-0.4, ymax)
    _despine(ax)

    # Threshold values labelled OUTSIDE the axes so they never overlap points:
    # completeness above the top spine, contamination beyond the right spine.
    for x, lab in ((50, "50%"), (90, "90%")):
        ax.annotate(lab, xy=(x, 1.0), xycoords=("data", "axes fraction"),
                    xytext=(0, 3), textcoords="offset points",
                    color=GUIDE_GREY, fontsize=6.5, ha="center", va="bottom")
    for y, lab in ((5, "5%"), (10, "10%")):
        ax.annotate(lab, xy=(1.0, y), xycoords=("axes fraction", "data"),
                    xytext=(4, 0), textcoords="offset points",
                    color=GUIDE_GREY, fontsize=6.5, ha="left", va="center")

    # Legend tucked just inside the corner formed by the 50% and 10% guides.
    ax.legend(handles=[handles[t] for t in TIER_ORDER],
              loc="upper left", bbox_to_anchor=(50, 10),
              bbox_transform=ax.transData, frameon=False, handletextpad=0.3,
              borderpad=0.6, labelspacing=0.4, markerscale=1.6)

    out = f"{OUT_DIR}/fig2_qc_quality.pdf"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    counts = {t: int((cat["quality_tier"] == t).sum()) for t in TIER_ORDER}
    print(f"[fig2] {out}  n={len(cat)} genomes  "
          f"(HQ={counts['HQ']}, NC={counts['NC']}, MQ={counts['MQ']})")
    return len(cat)


# ============================================================================
# === figure 3 builder ===
# SUPERSEDED by make_fig3_utility.py (paper/figures/fig3_reference_utility.pdf).
# Kept while the .tex still cites fig3_kraken_classification.pdf.
# ============================================================================

def build_fig3(merge):
    """Per-sample gain (merged minus GTDB alone, pp) against the GTDB-only rate.

    Every sample lies on or above zero: the catalogue improves species-level
    classification universally. The gain is small in magnitude but consistent;
    plotting it directly makes it visible, which a merged-vs-GTDB diagonal did
    not (points sat on y = x).
    """
    fig, ax = plt.subplots(figsize=(5.0, 5.0))
    fig.subplots_adjust(left=0.125, right=0.965, bottom=0.115, top=0.965)
    g = merge["gtdb_species_pct"].values
    m = merge["merged_species_pct"].values
    above = int((m >= g).sum())

    gain = m - g                      # percentage points, merged minus GTDB alone

    # Gain against the GTDB-only rate (PI review 2026-10-05, item 20): on a
    # merged-vs-GTDB diagonal the gain is invisible; here the zero line is the
    # no-change reference and every sample sits on or above it.
    lo = np.floor(g.min()) - 2
    hi = np.ceil(g.max()) + 2
    ax.axhline(0, ls="--", lw=1.0, color=GUIDE_GREY, zorder=1, label="no change")
    ax.scatter(g, gain, s=15, c=MAGENTA, edgecolors="none", alpha=0.55, zorder=3)

    ax.set_xlim(lo, hi)
    ax.set_ylim(min(-0.1, gain.min() - 0.1), gain.max() * 1.08)
    ax.set_xlabel("Species-level reads classified, GTDB alone (%)")
    ax.set_ylabel("Gain with GTDB + RAK-PR (percentage points)")
    _despine(ax)

    ax.legend(loc="upper right", frameon=False, handletextpad=0.5)

    # Stats (universality + mean/median gain + Wilcoxon p) live in the caption,
    # not in an in-figure inset, to keep the canonical numbers in one place.

    out = f"{OUT_DIR}/fig3_kraken_classification.pdf"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print(f"[fig3] {out}  n={len(merge)} samples  "
          f"{above}/{len(merge)} on/above y=x  "
          f"mean delta={merge['delta'].mean():.2f}pp")
    return len(merge)


# ============================================================================
# === main: build both PDFs, print one-line summary per figure ===
# ============================================================================

def main():
    import os

    cat = load_qc()
    n_qc = build_fig2(cat)
    assert n_qc == 722, f"expected 722 catalogue genomes, got {n_qc}"

    merge = load_merge()
    n_merge = build_fig3(merge)
    assert n_merge == 550, f"expected 550 samples, got {n_merge}"

    print("\nOutput PDFs:")
    for name in ("fig2_qc_quality.pdf", "fig3_kraken_classification.pdf"):
        p = f"{OUT_DIR}/{name}"
        print(f"  {p}  ({os.path.getsize(p)/1024:.1f} KB)")


if __name__ == "__main__":
    main()

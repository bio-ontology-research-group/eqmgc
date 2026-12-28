#!/usr/bin/env python3
"""Make Fig. 3: what the catalogue adds as a reference (Technical Validation 5.2 to 5.4).

Two panels side by side, 160 x 65 mm (the manuscript's \\textwidth): a 82 mm, b 74 mm. Each panel has one
left-aligned label column (bold group headers, row labels indented) and its plot area starts after it.
  a  species level: correct placement (minimap2) and species-level accuracy (Kraken2) of held-out reads,
     GTDB alone (grey) against GTDB plus the catalogue (navy), pooled by stratum (all 49 species, 36 named
     in GTDB, 13 absent from GTDB); dumbbells with both values printed at their ends. The two Kraken2 rows
     use only the 29 clusters whose representative is a different strain from the hold-out
     (rep_is_twin == false; 24 named in GTDB, 5 absent).
  b  strain level, twin-free rerun: reads of the held-out member recovered at identity >= 0.90 against
     the representative alone (grey) and the remaining members as a linear multi-FASTA with the hold-out's
     own strain (identical or duplicate genomes) removed (navy). Only the 29 comparable hold-outs of the
     49 are drawn (the representative is not itself a twin of the hold-out). The 12 below 99 % ANI to the
     representative are one row each, sorted by ANI (row labels); the 17 at or above 99 % ANI are two
     jittered strips (representative, members) with black median ticks. The graph is not drawn.
Set FIG3_ALIGN=R for labels right-aligned to the axis, FIG3_PREVIEW=<png> for a preview without the PDF.

The panels carry no explanatory text; n, medians and definitions go in the caption. Every number the
text quotes is asserted before plotting; the script stops if the data drift.

Reads   validation/reference_utility/*.tsv, validation/kraken2/heldout_accuracy/per_readset_own_species.tsv,
        validation/kraken2/kraken_summary_551.tsv, validation/pangenome/read_recovery_twinfree.tsv
Writes  paper/figures/fig3_reference_utility.pdf (160 x 65 mm, final size)
        results/figures/fig3_reference_utility.png (300 dpi preview)

Run from the repo root, in the drep environment (-s skips the user site, whose dateutil breaks pandas):
  python3 -s pipeline/05_figures/make_fig3_utility.py
"""

import os

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D

# ============================================================================
# paths
# ============================================================================
RU = "validation/reference_utility"
GAIN_TSV = f"{RU}/placement_gain_per_cluster.tsv"
NEAREST_TSV = f"{RU}/nearest_reference.tsv"
COMPOSITION_TSV = f"{RU}/supplemented_composition.tsv"
PLACE_TSV = {"external": f"{RU}/external.per_readset.tsv", "supplemented": f"{RU}/supplemented.per_readset.tsv"}
YIELD_TSV = {"external": f"{RU}/external.real_yield.tsv", "supplemented": f"{RU}/supplemented.real_yield.tsv"}
KRAKEN_HELDOUT_TSV = "validation/kraken2/heldout_accuracy/per_readset_own_species.tsv"
KRAKEN_REAL_TSV = "validation/kraken2/kraken_summary_551.tsv"
TWINFREE_TSV = "validation/pangenome/read_recovery_twinfree.tsv"
OUT_PDF = "paper/figures/fig3_reference_utility.pdf"
OUT_PNG = "results/figures/fig3_reference_utility.png"
FONT_DIR = os.environ.get("FONT_DIR", "/usr/share/fonts/liberation-sans")
SUBSAMPLE_READS = 2_000_000          # 1 M read pairs per library (08_real_reads_yield.sh)
SITE55 = ["55Sr1", "S55PRr1", "55PRr1"]

# ============================================================================
# data, panel a (reference utility and Kraken2 held-out accuracy)
# ============================================================================
gain = pd.read_csv(GAIN_TSV, sep="\t")
nearest = pd.read_csv(NEAREST_TSV, sep="\t")
comp = pd.read_csv(COMPOSITION_TSV, sep="\t")
clus = gain.merge(nearest[["cluster", "external_ani"]], on="cluster", how="left") \
           .merge(comp[["cluster", "n_local_kept"]], on="cluster", how="left")
clus["named"] = clus["match_type"] == "species_exact"
clus["zero_by_design"] = clus["n_local_kept"] == 0
seed_lo_hi = clus["gain_pp_correct_frac_seed_range"].str.split(r"\.\.", expand=True).astype(float)
clus["seed_lo"], clus["seed_hi"] = seed_lo_hi[0], seed_lo_hi[1]
seed_width = clus["seed_hi"] - clus["seed_lo"]

PLACE_CLASSES = ["correct", "wrong", "ambiguous", "unscorable", "filter_failing", "unmapped"]
place = pd.concat([pd.read_csv(p, sep="\t") for p in PLACE_TSV.values()], ignore_index=True)
place["named"] = place["match_type"] == "species_exact"

KRAKEN_CLASSES = ["species", "other_species", "genus", "higher", "wrong", "unclassified"]
kh = pd.read_csv(KRAKEN_HELDOUT_TSV, sep="\t")
kh["named"] = kh["species_in_gtdb"].astype(str).str.lower() == "true"   # the hold-out's own species


def load_yield(path):
    y = pd.read_csv(path, sep="\t")
    return y.set_index("library")["accepted"].astype(int)


y_ext, y_sup = load_yield(YIELD_TSV["external"]), load_yield(YIELD_TSV["supplemented"])
yield_gain = (100 * (y_sup - y_ext) / SUBSAMPLE_READS).sort_values()
kr = pd.read_csv(KRAKEN_REAL_TSV, sep="\t")
kr_test = kr[kr["test_set"] == 1]
kraken_gain = kr_test["species_gain_pp"].sort_values()


def pooled(df, classes, mask, arm_col, arm):
    sub = df[mask & (df[arm_col] == arm)]
    tot = sub[classes].sum(axis=0)
    assert (sub[classes].sum(axis=1) == sub["n_reads"]).all(), "outcome classes do not sum to n_reads"
    return 100 * tot / sub["n_reads"].sum()


ALL = pd.Series(True, index=place.index)
P = {(s, a): pooled(place, PLACE_CLASSES, m, "arm", a)
     for s, m in (("all", ALL), ("named", place["named"]), ("absent", ~place["named"]))
     for a in ("external", "supplemented")}
_tf = pd.read_csv(TWINFREE_TSV, sep="\t")
DIFF_STRAIN = set(_tf.loc[_tf["rep_is_twin"].astype(str).str.lower() == "false", "cluster_id"])
assert len(DIFF_STRAIN) == 29, f"expected 29 clusters whose representative is a different strain, got {len(DIFF_STRAIN)}"
kh["diff_strain"] = kh["cluster"].isin(DIFF_STRAIN)
N_K_NAMED = kh[kh["diff_strain"] & kh["named"]]["cluster"].nunique()
N_K_ABSENT = kh[kh["diff_strain"] & ~kh["named"]]["cluster"].nunique()
K = {(s, a): pooled(kh, KRAKEN_CLASSES, m & kh["diff_strain"], "arm", a)
     for s, m in (("named", kh["named"]), ("absent", ~kh["named"])) for a in ("gtdb", "merged")}


def prec(s, a):
    return 100 * P[(s, a)]["correct"] / (P[(s, a)]["correct"] + P[(s, a)]["wrong"] + P[(s, a)]["ambiguous"])


# ============================================================================
# assertions, panel a: every number the text quotes (5.2, 5.3); fail loudly on drift
# ============================================================================
def near(x, target, tol=0.005):
    return abs(x - target) < tol


mt = clus["match_type"].value_counts()
assert len(clus) == 49, f"expected 49 clusters, got {len(clus)}"
assert mt.get("species_exact") == 36 and mt.get("novel_species_under_genus") == 11 \
    and mt.get("novel_genus_under_family") == 2, f"expected 36/11/2 clusters, got {mt.to_dict()}"
z = clus[clus["zero_by_design"]]["match_type"].value_counts()
assert clus["zero_by_design"].sum() == 12, f"expected 12 clusters without a local genome, got {clus['zero_by_design'].sum()}"
assert (~clus["zero_by_design"]).sum() == 37, "expected 37 clusters with a local genome left"
assert z.get("species_exact") == 7 and z.get("novel_species_under_genus") == 3 \
    and z.get("novel_genus_under_family") == 2, f"expected 7/3/2 clusters without a local genome, got {z.to_dict()}"
no_ani = sorted(clus.loc[clus["external_ani"].isna(), "cluster"])
assert no_ani == ["SC_005", "SC_007", "SC_010"], f"expected SC_005, SC_007, SC_010 without a GTDB genome > 70 % ANI, got {no_ani}"
assert near(seed_width.median(), 0.055, 0.001) and near(seed_width.max(), 0.24), \
    f"seed range median {seed_width.median():.3f} / max {seed_width.max():.3f} pp, expected 0.055 / 0.24"
assert near(clus["gain_pp_correct_frac"].median(), 2.60, 0.005), "median paired gain, all 49, expected +2.60 pp"
top, bottom_ = clus.loc[clus["gain_pp_correct_frac"].idxmax()], clus.loc[clus["gain_pp_correct_frac"].idxmin()]
assert top["cluster"] == "SC_024" and near(top["gain_pp_correct_frac"], 81.67), \
    f"largest gain expected +81.67 at SC_024, got {top['gain_pp_correct_frac']:.3f} at {top['cluster']}"
assert bottom_["cluster"] == "SC_106" and near(bottom_["gain_pp_correct_frac"], -1.16), \
    f"smallest gain expected -1.16 at SC_106, got {bottom_['gain_pp_correct_frac']:.3f} at {bottom_['cluster']}"
sc054_ru = clus.set_index("cluster").loc["SC_054"]
assert near(100 * sc054_ru["external_correct_frac"], 88.9, 0.05) and near(100 * sc054_ru["supplemented_correct_frac"], 95.3, 0.05), \
    "SC_054 expected 88.9 -> 95.3 % correct"
assert near(sc054_ru["gain_pp_correct_frac"], 6.4, 0.05) and \
    near(sc054_ru["gain_pp_correct_frac"], 100 * (sc054_ru["supplemented_correct_frac"] - sc054_ru["external_correct_frac"]), 0.01), \
    f"SC_054 gain {sc054_ru['gain_pp_correct_frac']:.3f} pp, expected 95.3 - 88.9 = 6.4"

assert len(place) == 2 * 147, f"expected 147 placement read sets per arm, got {len(place)}"
for (s, a, cls), target in {
        ("all", "external", "correct"): 77.05, ("all", "supplemented", "correct"): 86.76,
        ("named", "external", "correct"): 89.24, ("named", "supplemented", "correct"): 92.28,
        ("absent", "external", "correct"): 44.62, ("absent", "supplemented", "correct"): 72.06,
        ("all", "external", "wrong"): 1.65, ("all", "supplemented", "wrong"): 0.68,
        ("all", "external", "ambiguous"): 0.67, ("all", "supplemented", "ambiguous"): 1.69,
        ("all", "external", "unmapped"): 12.19, ("all", "supplemented", "unmapped"): 7.05}.items():
    assert near(P[(s, a)][cls], target), f"placement {s} {a} {cls}: {P[(s, a)][cls]:.3f} %, text says {target} %"
assert near(prec("all", "external"), 97.08) and near(prec("all", "supplemented"), 97.35), \
    f"precision {prec('all', 'external'):.3f} / {prec('all', 'supplemented'):.3f}, text says 97.08 / 97.35"

assert len(kh) == 441, f"expected 441 Kraken2 held-out rows (49 x 3 seeds x 3 arms), got {len(kh)}"
assert (N_K_NAMED, N_K_ABSENT) == (24, 5), f"expected 24 named + 5 absent clusters among the 29, got {N_K_NAMED} + {N_K_ABSENT}"
for (s, a, cls), target in {
        ("named", "gtdb", "species"): 75.11, ("named", "merged", "species"): 78.64,
        ("named", "gtdb", "other_species"): 13.25, ("named", "merged", "other_species"): 14.06,
        ("absent", "gtdb", "species"): 0.00, ("absent", "merged", "species"): 11.22,
        ("named", "gtdb", "wrong"): 4.04, ("named", "merged", "wrong"): 4.10,
        ("absent", "gtdb", "wrong"): 6.02, ("absent", "merged", "wrong"): 6.09,
        ("named", "gtdb", "unclassified"): 3.20, ("named", "merged", "unclassified"): 2.31,
        ("absent", "gtdb", "unclassified"): 7.24, ("absent", "merged", "unclassified"): 2.07}.items():
    assert near(K[(s, a)][cls], target, 0.006), f"Kraken2 {s} {a} {cls}: {K[(s, a)][cls]:.3f} %, text says {target} %"
assert K[("absent", "gtdb")]["species"] == 0, "GTDB alone must label no read of an absent species at species rank"

assert len(y_ext) == 550 and len(y_sup) == 550 and set(y_ext.index) == set(y_sup.index), "expected 550 libraries in both yield tables"
pool_ext = 100 * y_ext.sum() / (SUBSAMPLE_READS * 550)
pool_sup = 100 * y_sup.sum() / (SUBSAMPLE_READS * 550)
assert near(pool_ext, 12.00) and near(pool_sup, 12.18), f"pooled yield {pool_ext:.3f} -> {pool_sup:.3f} %, text says 12.00 -> 12.18"
assert near(yield_gain.median(), 0.03), f"median yield gain {yield_gain.median():.4f} pp, text says 0.03"
s55 = yield_gain.loc[SITE55]
assert near(s55.min(), 10.8, 0.05) and near(s55.max(), 13.5, 0.05) and yield_gain.nlargest(3).index.isin(SITE55).all(), \
    f"Site 55 gains {s55.round(2).to_dict()}, text says 10.8 to 13.5 pp and the three largest"
assert len(kr_test) == 550, f"expected 550 Kraken2 test libraries, got {len(kr_test)}"
assert near(kraken_gain.mean(), 0.94) and near(kraken_gain.median(), 0.81), \
    f"Kraken2 gain mean {kraken_gain.mean():.3f} / median {kraken_gain.median():.3f}, text says 0.94 / 0.81"
assert (kraken_gain >= 0).all(), "a Kraken2 test library has a negative species-level gain"

# the five dumbbells of panel a: (label, GTDB alone, GTDB + catalogue)
ROWS_A = [("all species (49)", P[("all", "external")]["correct"], P[("all", "supplemented")]["correct"]),
          ("named in GTDB (36)", P[("named", "external")]["correct"], P[("named", "supplemented")]["correct"]),
          ("absent from GTDB (13)", P[("absent", "external")]["correct"], P[("absent", "supplemented")]["correct"]),
          (f"named in GTDB ({N_K_NAMED})", K[("named", "gtdb")]["species"], K[("named", "merged")]["species"]),
          (f"absent from GTDB ({N_K_ABSENT})", K[("absent", "gtdb")]["species"], K[("absent", "merged")]["species"])]
for (_, lo, hi), (t_lo, t_hi) in zip(ROWS_A, [(77.05, 86.76), (89.24, 92.28), (44.62, 72.06),
                                              (75.11, 78.64), (0.0, 11.22)]):
    assert near(lo, t_lo, 0.006) and near(hi, t_hi, 0.006), f"dumbbell {lo:.2f} -> {hi:.2f}, text says {t_lo} -> {t_hi}"

# ============================================================================
# data and assertions, panel b (twin-free read recovery: members exclude the hold-out's own strain;
# only the 29 comparable hold-outs, whose representative is not itself a twin, are drawn)
# gated = alignment identity >= 0.90 over the aligned block, no MAPQ gate
# ============================================================================
tf = pd.read_csv(TWINFREE_TSV, sep="\t")
assert len(tf) == 49, f"twin-free read recovery: expected 49 clusters, got {len(tf)}"
assert tf["multi_gated_pct_twinfree"].isna().sum() == 12, "expected 12 hold-outs without a twin-free members set (NA)"
assert (tf["rep_is_twin"].astype(str).str.lower() == "true").sum() == 20, "expected 20 hold-outs whose representative is a twin"
rr = tf[tf["comparable"].astype(str).str.lower() == "true"].reset_index(drop=True)
assert len(rr) == 29, f"expected 29 comparable hold-outs, got {len(rr)}"
for col in ("ani_to_rep", "lin_gated_pct", "multi_gated_pct_twinfree"):
    assert rr[col].notna().all(), f"comparable hold-outs: missing values in {col}"

ani = 100 * rr["ani_to_rep"].to_numpy()
CLUSTER_ID = rr["cluster_id"].to_numpy()
rep = rr["lin_gated_pct"].to_numpy()
mem = rr["multi_gated_pct_twinfree"].to_numpy()
div = ani < 99.0
assert div.sum() == 12 and (~div).sum() == 17, f"expected 12 + 17 comparable hold-outs around 99 % ANI, got {div.sum()} + {(~div).sum()}"
med_div = np.median(rep[div])
for name, v, target in (("divergent representative", rep[div], 88.235), ("divergent members", mem[div], 94.57),
                        ("near-identical representative", rep[~div], 94.39), ("near-identical members", mem[~div], 97.18),
                        ("all-29 representative", rep, 91.46), ("all-29 members", mem, 95.42)):
    assert near(np.median(v), target, 1e-6 if name == "divergent representative" else 0.005), \
        f"{name} median {np.median(v):.4f}, text {target}"
sc054 = rr.set_index("cluster_id").loc["SC_054"]
assert abs(sc054["lin_gated_pct"] - 73.12) < 1e-9 and abs(sc054["multi_gated_pct_twinfree"] - 99.46) < 1e-9, \
    f"SC_054 {sc054['lin_gated_pct']} -> {sc054['multi_gated_pct_twinfree']}, text 73.12 -> 99.46"

DIV_IDX = np.flatnonzero(div)[np.argsort(ani[div], kind="stable")]       # lowest ANI on top
NEAR_IDX = np.flatnonzero(~div)
assert rr["cluster_id"].iloc[DIV_IDX[0]] == "SC_054", "SC_054 must be the lowest-ANI hold-out (top row)"
assert min(rep.min(), mem.min()) >= 50, "panel b axis starts at 50 %"
Q_NEAR = {arm: np.percentile(v[NEAR_IDX], [25, 50, 75]) for arm, v in (("rep", rep), ("mem", mem))}

print("assertions passed: 49 = 36/11/2 clusters, placement and Kraken2 pooled rates, 550 + 550 libraries, "
      "twin-free read recovery 29 = 12 + 17 comparable, medians 88.235/94.57, 94.39/97.18, 91.46/95.42, "
      "SC_054 73.12 -> 99.46")
print(f"panel b: divergent representative median {med_div:.4f} %; ANI >= 99 % medians "
      f"{Q_NEAR['rep'][1]:.2f} -> {Q_NEAR['mem'][1]:.2f} %")

# ============================================================================
# style (as Fig. 2: Liberation Sans, ticks 7 pt, axis titles 8 pt, keys 7 pt, letters 9 pt bold)
# ============================================================================
GREY, NAVY = "#9A9A9A", "#3C5488"
LINK = "#D0D0D0"       # dumbbell bar
GRID = "#E6E6E6"
INK = "#222222"
SOFT = "#5A5A5A"       # secondary text
LETTER_PT, ANNOT_PT = 9, 7
DOT = 20               # marker area, pt^2
MM = 1 / 25.4
FIG_W_MM, FIG_H_MM = 160, 65
BASE, TOP = 11.0, 52.0                 # shared x-axis baseline and plot top line (mm)
KEY_Y = TOP + 6.5                      # key row, outside the plots
A_W, B_W = 82.0, 74.0                  # panel slot widths (b's data sit at 70 to 100 %, so b is narrower)
A_X0, B_X0 = 0.0, FIG_W_MM - B_W       # panel slot left edges

for f in ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf"):
    font_manager.fontManager.addfont(os.path.join(FONT_DIR, f))
matplotlib.rcParams.update({
    "pdf.fonttype": 42, "ps.fonttype": 42,
    "font.family": "sans-serif", "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
    "font.size": 7, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": INK, "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "savefig.bbox": None,   # keep the page at exactly 160 x 65 mm
})


def add_axes(fig, left, bottom, width, height):
    """Axes placed in millimetres, so labels can be checked against the page."""
    return fig.add_axes([left / FIG_W_MM, bottom / FIG_H_MM, width / FIG_W_MM, height / FIG_H_MM])


def letter(fig, x_mm, text):
    fig.text(x_mm / FIG_W_MM, 1 - 1.0 / FIG_H_MM, text, fontsize=LETTER_PT, fontweight="bold", va="top", ha="left")


def key(fig, x_mm, labels, y_mm=KEY_Y):
    """One-row key above the plot, as in Fig. 2. labels: (colour, text)."""
    h = [Line2D([], [], marker="o", ls="", ms=4.2, mfc=c, mec="none", label=t) for c, t in labels]
    fig.legend(handles=h, loc="center left", bbox_to_anchor=(x_mm / FIG_W_MM, y_mm / FIG_H_MM), ncol=len(h),
               frameon=False, handletextpad=0.1, borderaxespad=0, borderpad=0, columnspacing=1.2,
               handlelength=1.2)


XLABEL_DROP_MM = 5.2                  # x-axis title baseline below the plot, same in both panels


def x_pct(ax, lo, hi, step, label, xr):
    ax.set_xticks(np.arange(lo, hi + 1, step))
    ax.spines["bottom"].set_bounds(lo, hi)
    ax.grid(axis="x", color=GRID, lw=0.4, zorder=0)
    ax.set_axisbelow(True)
    ax.set_xlabel(label, va="top")
    ax.xaxis.set_label_coords(((lo + hi) / 2 - xr[0]) / (xr[1] - xr[0]), -XLABEL_DROP_MM / (TOP - BASE))


def dumbbell(ax, y, lo, hi, s=DOT, lw=1.6):
    ax.plot([lo, hi], [y, y], color=LINK, lw=lw, solid_capstyle="butt", zorder=2)
    ax.scatter([lo], [y], s=s, color=GREY, lw=0, zorder=3, clip_on=False)
    ax.scatter([hi], [y], s=s, color=NAVY, lw=0, zorder=4, clip_on=False)


ALIGN = os.environ.get("FIG3_ALIGN", "L")   # L: left-aligned label column (table); R: right-aligned to the axis
COL_MM = 2.0           # label column start, from the panel's left edge (letter at 0.5 mm)
INDENT_MM = 2.0        # row labels under a header (L)
GAP_MM = 2.0           # label column to plot area (L)
PAD_MM = 1.5           # label right edge to axis line (R)


def label_column(fig, ax, slot_x0, right_mm, items, col_mm=COL_MM, col_header=None):
    """Draw the row labels and bold group headers of one panel, then fit the plot area to them.

    items: (y in data units, text, is_header). The texts are measured at 300 dpi, the plot area's left
    edge is moved so no label reaches it, and the labels are aligned per ALIGN (see top of the style block).
    Returns the plot area's left edge in mm.
    """
    from matplotlib.transforms import blended_transform_factory
    tr = blended_transform_factory(fig.transFigure, ax.transData)
    texts = [(fig.text(0, y, s, transform=tr, va="center", fontsize=ANNOT_PT,
                       fontweight="bold" if hdr else "normal"), hdr) for y, s, hdr in items]
    fig.set_dpi(300)                   # measure at the export resolution (low-dpi hinting widens text)
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    width = {id(t): t.get_window_extent(r).width / fig.dpi * 25.4 for t, _ in texts}
    col = slot_x0 + col_mm
    if ALIGN == "L":
        for t, hdr in texts:
            t.set_x((col + (0 if hdr else INDENT_MM)) / FIG_W_MM)
            t.set_ha("left")
        left = max(col + (0 if hdr else INDENT_MM) + width[id(t)] for t, hdr in texts) + GAP_MM
    else:
        left = col + max(width.values()) + PAD_MM
        for t, _ in texts:
            t.set_x((left - PAD_MM) / FIG_W_MM)
            t.set_ha("right")
    pos = ax.get_position()
    ax.set_position([left / FIG_W_MM, pos.y0, (right_mm - left) / FIG_W_MM, pos.height])
    if col_header:                     # small column header above the plot top line
        x = col if ALIGN == "L" else left
        fig.text(x / FIG_W_MM, (TOP + 2.2) / FIG_H_MM, col_header, ha="left", va="center", fontsize=ANNOT_PT)
    return left


# ============================================================================
# a: dumbbells, both values printed at the ends
# ============================================================================
LABEL_W = 21.0                         # mm for row labels
YS_A = [0.0, 1.0, 2.0, 3.75, 4.75]
YLIM_A = (5.05, -1.05)


def panel_a(fig):
    left = A_X0 + LABEL_W + 1.5
    w = A_W - LABEL_W - 1.5 - 1.5
    ax = add_axes(fig, left, BASE, w, TOP - BASE)
    xr = (-7, 112)                     # room left of 0 for the "0" value label only
    ax.set_xlim(*xr)
    ax.set_ylim(*YLIM_A)
    x_pct(ax, 0, 100, 20, "reads correctly assigned (%)", xr)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    for y, (_, lo, hi) in zip(YS_A, ROWS_A):
        dumbbell(ax, y, lo, hi)
        ax.text(lo - (3.2 if lo > 0 else 3.4), y, f"{lo:.1f}" if lo > 0 else "0", ha="right", va="center",
                fontsize=ANNOT_PT, color=SOFT)
        ax.text(hi + 3.2, y, f"{hi:.1f}", ha="left", va="center", fontsize=ANNOT_PT, color=NAVY)
    items = [(-0.75, "Read mapping", True)] + [(y, r[0], False) for y, r in zip(YS_A[:3], ROWS_A[:3])] \
        + [(3.0, "Kraken2 classification", True)] + [(y, r[0], False) for y, r in zip(YS_A[3:], ROWS_A[3:])]
    left = label_column(fig, ax, A_X0, A_X0 + A_W - 1.5, items)
    key(fig, A_X0 + COL_MM, [(GREY, "GTDB alone"), (NAVY, "GTDB + catalogue")])   # keys start at the label column


# ============================================================================
# b: divergent hold-outs one row each (by ANI), near-identical ones as two strips
# ============================================================================
def panel_b(fig):
    left = 24.0                          # room for the y title left of the row-label column
    w = B_W - left - 2.5
    ax = add_axes(fig, B_X0 + left, BASE, w, TOP - BASE)
    ys = 1.0 + np.arange(len(DIV_IDX))           # the 12 divergent hold-outs, one row each
    y_hdr = ys[-1] + 1.9                          # block label, one row of space after the 12 rows (as in a)
    y_strip = [y_hdr + 1.25, y_hdr + 2.6]         # strip rows: representative, members
    ax.set_ylim(y_strip[-1] + 0.85, -0.6)
    xr = (49, 101)
    ax.set_xlim(*xr)
    x_pct(ax, 50, 100, 10, "reads recovered (%)", xr)
    for y, i in zip(ys, DIV_IDX):
        dumbbell(ax, y, rep[i], mem[i], s=12, lw=0.9)
    # strip block: all 17 values per arm, jittered within the row, with a black median tick
    rng = np.random.default_rng(3)
    for y, arm, vals, col in ((y_strip[0], "rep", rep, GREY), (y_strip[1], "mem", mem, NAVY)):
        v = vals[NEAR_IDX]
        ax.scatter(v, y + rng.uniform(-0.3, 0.3, len(v)), s=6, color=col, alpha=0.6, lw=0, zorder=3,
                   clip_on=False)
        m = Q_NEAR[arm][1]
        assert near(m, np.median(v), 1e-9)
        ax.plot([m, m], [y - 0.42, y + 0.42], color="black", lw=1.0, zorder=5, solid_capstyle="butt")
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    items = [(0.0, f"{len(DIV_IDX)} hold-outs", True)] + [(y, f"{CLUSTER_ID[i]}  {ani[i]:.2f}", False) for y, i in zip(ys, DIV_IDX)] \
        + [(y_hdr, f"{len(NEAR_IDX)} hold-outs", True), (y_strip[0], "rep.", False), (y_strip[1], "members", False)]
    # y title rotated in the slot's left margin, left of the label column so the column keeps one left edge
    left = label_column(fig, ax, B_X0, B_X0 + B_W - 2.5, items, col_mm=COL_MM + 11.5)
    from matplotlib.transforms import blended_transform_factory
    fig.text((B_X0 + 0.5) / FIG_W_MM, (ys[0] + ys[-1]) / 2, "cluster, ANI to representative (%)", rotation=90,
             transform=blended_transform_factory(fig.transFigure, ax.transData), ha="left", va="center",
             fontsize=8)
    key(fig, B_X0 + COL_MM + 11.5, [(GREY, "representative alone"), (NAVY, "remaining members")])


def build(pdf=OUT_PDF, png=OUT_PNG):
    fig = plt.figure(figsize=(FIG_W_MM * MM, FIG_H_MM * MM))
    panel_a(fig)
    panel_b(fig)
    letter(fig, A_X0 + 0.5, "a")
    letter(fig, B_X0 + 0.5, "b")
    if pdf:
        os.makedirs(os.path.dirname(pdf), exist_ok=True)
        fig.savefig(pdf)
    os.makedirs(os.path.dirname(png), exist_ok=True)
    fig.savefig(png, dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    # FIG3_PREVIEW=<png> renders a preview only (no PDF), e.g. to compare FIG3_ALIGN=L and R
    preview = os.environ.get("FIG3_PREVIEW")
    build(pdf=None if preview else OUT_PDF, png=preview or OUT_PNG)
    print(f"wrote {preview or OUT_PDF + ' and ' + OUT_PNG} (align {ALIGN}, {FIG_W_MM} x {FIG_H_MM} mm)")

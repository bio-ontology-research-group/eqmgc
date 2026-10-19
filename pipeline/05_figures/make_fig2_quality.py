#!/usr/bin/env python3
"""Make Fig. 2: genome quality, consensus accuracy and contiguity of the 722 catalogue genomes.

Three panels in two rows, serving Technical Validation section 5.1 (paper/sections/05_validation.tex).
Top row: a (about 55 % of the width, with its marginals and the tier key above) and b side by side.
Bottom row: c, one wide short panel across the full width. Colours (default palette npg_forest): HQ navy
#3C5488, MQ red #E64B35 in a and b; c on a forest-to-mint green ramp; grey only for context (GTDB
references). Other palettes for comparison via FIG2_PALETTE (preview PNG only).
  a  CheckM2 completeness against contamination for all 722 genomes, coloured by tier (HQ, MQ), on
     piecewise-linear axes (segments sized by the square root of the genome count in each), with the
     HQ region (>= 90 / <= 5) and the MQ limits (>= 50 / <= 10) dashed and marginal histograms in
     percent of genomes, stacked HQ over MQ (Parks et al. 2017, Nat Microbiol, Fig. 1a).
  b  fraction of full-length proteins in the four read-depth strata of the text (<20x, 20-50x,
     50-100x, >=100x): jittered genomes coloured by tier, black median dot and IQR bar per stratum,
     n under the tick labels, against the median of the GTDB r226 representatives of the 112 shared
     species (dashed grey line, labelled outside the axes).
  c  topology of the 179 single-organism assemblies and the 543 bins, 100 % bars in five classes
     (closed, circular largest contig, circular minor contigs only, single linear contig, no circular
     contig) on one green ramp, counts inside the segments; the bars start at a's plot-area left edge
     and the class key is a column to their right, ending at the figure's right edge.

The panels carry no explanatory text; medians, n and thresholds are stated in the caption. Every
number the text or caption states is asserted before plotting; the script stops if the data drift.

Reads   deposit/genomes.tsv (read depth = column mean_depth, the ENA manifest COVERAGE)
        validation/genome_quality/gtdb_controls_fulllength.tsv
Writes  paper/figures/fig2_qc_quality.pdf (160 x 105 mm, final size)
        /home/velazqal/.claude/jobs/4fe223ea/tmp/fig2_final.png (300 dpi preview)

Run from the repo root, in the `drep` conda env:
  python3 -s pipeline/05_figures/make_fig2_quality.py
"""

import csv
import os
import statistics
from collections import Counter

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

GENOMES_TSV = "deposit/genomes.tsv"
CONTROLS_TSV = "validation/genome_quality/gtdb_controls_fulllength.tsv"
OUT_PDF = "paper/figures/fig2_qc_quality.pdf"
OUT_PNG = "/home/velazqal/.claude/jobs/4fe223ea/tmp/fig2_final.png"

MM = 1 / 25.4
FIG_W_MM, FIG_H_MM = 160, 105   # the manuscript's \textwidth (A4, 2.5 cm margins)

# ---------------------------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------------------------


def read_tsv(path):
    with open(path) as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


genomes = read_tsv(GENOMES_TSV)
controls = [float(r["frac_full_length"]) for r in read_tsv(CONTROLS_TSV)]

TIERS = ["HQ", "MQ"]
tier = np.array([r["quality_tier"] for r in genomes])
comp = np.array([float(r["checkm2_completeness"]) for r in genomes])
cont = np.array([float(r["checkm2_contamination"]) for r in genomes])
frac = np.array([float(r["fulllength_protein_fraction"]) for r in genomes])
depth = np.array([float(r["mean_depth"]) if r.get("mean_depth") else np.nan for r in genomes])
dtype = np.array([r["ena_assembly_accession"][:3] for r in genomes])   # GCA single-organism, ERZ bin
topo = np.array([r["topology"] for r in genomes])
n_rrna = np.array([sum(r[k] == "1" for k in ("has_16S", "has_23S", "has_5S")) for r in genomes])
trna_aa = np.array([int(r["n_trna_aa"]) for r in genomes])
busco = np.array([float(r["busco_complete"]) for r in genomes])
is_hq = tier == "HQ"
in_hq_box = (comp >= 90) & (cont <= 5)
# MQ genomes that pass every HQ completeness and contamination threshold and miss only the rRNA or tRNA criterion
rrna_gap = (tier == "MQ") & in_hq_box & (busco >= 90)

# read-depth strata of panel b, as in the text: <20x, 20-50x, 50-100x, >=100x
DEPTH_EDGES = [0, 20, 50, 100, np.inf]
DEPTH_NAMES = ["<20", "20-50", "50-100", ">=100"]
# topology classes of panel c (the five deposit classes collapse to three)
TOPO3 = {"circular_single_contig": "closed", "linear_single_contig": "linear",
         "circular_largest_contig": "several", "circular_minor_contigs": "several",
         "no_circular_contig": "several"}
topo3 = np.array([TOPO3[t] for t in topo])


def med(x):
    return float(statistics.median(x))


def near(x, target, tol=5e-4):
    """True when x prints as target at the precision of the text (half a unit in the last place)."""
    return abs(x - target) <= tol


def in_bin(i):
    return (depth >= DEPTH_EDGES[i]) & (depth < DEPTH_EDGES[i + 1])


# ---------------------------------------------------------------------------------------------
# assertions against the numbers of section 5.1 and the caption (fail loudly on drift)
# ---------------------------------------------------------------------------------------------

n_tier = Counter(tier)
n_type = Counter(dtype)
n_topo = Counter(topo)
n_topo_type = Counter(zip(dtype, topo))
n_topo3 = Counter(topo3)
n_topo3_type = Counter(zip(dtype, topo3))
m_tier = {t: med(frac[tier == t]) for t in TIERS}
m_ctrl = med(controls)
bin_n = [int(in_bin(i).sum()) for i in range(len(DEPTH_NAMES))]
bin_med = [med(frac[in_bin(i)]) for i in range(len(DEPTH_NAMES))]

assert len(genomes) == 722, f"expected 722 catalogue genomes, got {len(genomes)}"
assert n_tier == {"HQ": 521, "MQ": 201}, f"tier counts drifted: {dict(n_tier)}"
assert n_type == {"GCA": 179, "ERZ": 543}, f"deposit types drifted (179 GCA / 543 ERZ): {dict(n_type)}"
assert len(controls) == 112, f"expected 112 GTDB control genomes, got {len(controls)}"
assert np.isfinite(depth).sum() == 722, f"genomes without read depth: {int((~np.isfinite(depth)).sum())}"
assert near(m_tier["HQ"], 0.943), f"HQ median fraction {m_tier['HQ']:.4f}, text 0.943"
assert near(m_ctrl, 0.951), f"control median fraction {m_ctrl:.4f}, text 0.951"
assert near(m_tier["MQ"], 0.855), f"MQ median fraction {m_tier['MQ']:.4f}, text 0.855"
assert bin_n == [209, 85, 67, 361], f"depth strata n {bin_n}, caption 209/85/67/361"
assert all(near(m, t) for m, t in zip(bin_med, (0.863, 0.944, 0.947, 0.945))), \
    f"stratum medians {bin_med}, text 0.863 / 0.944 / 0.947 / 0.945"
# panel a: every genome inside the plotted MQ limits, every HQ genome inside the HQ box
assert comp.min() >= 50 and cont.max() <= 10, "a genome outside the MQ limits; panel a range would clip"
assert in_hq_box[is_hq].all(), "an HQ genome outside the CheckM2 HQ region"
assert in_hq_box[tier == "MQ"].sum() == 49, f"MQ inside the CheckM2 HQ region: {in_hq_box[tier == 'MQ'].sum()}"
assert rrna_gap.sum() == 4, f"MQ genomes passing BUSCO inside the CheckM2 HQ region: {rrna_gap.sum()}"
assert (n_rrna[rrna_gap] == 2).all(), f"the 4 MQ genomes should each lack one rRNA gene: {n_rrna[rrna_gap]}"
assert (trna_aa[rrna_gap] >= 18).all(), "one of the 4 MQ genomes misses the tRNA criterion"
assert ((comp == 100).sum(), (cont == 0).sum()) == (350, 60), \
    f"genomes at 100 % completeness / 0 % contamination: {(comp == 100).sum()} / {(cont == 0).sum()}"
# panel c
assert n_topo == {"circular_single_contig": 270, "linear_single_contig": 84, "circular_largest_contig": 103,
                  "circular_minor_contigs": 34, "no_circular_contig": 231}, f"topology counts drifted: {dict(n_topo)}"
assert n_topo3 == {"closed": 270, "linear": 84, "several": 368}, f"three-class topology drifted: {dict(n_topo3)}"
assert [n_topo3_type[("GCA", k)] for k in ("closed", "linear", "several")] == [52, 20, 107], \
    f"single-organism topology {[n_topo3_type[('GCA', k)] for k in ('closed', 'linear', 'several')]}, text 52/20/107"
assert [n_topo3_type[("ERZ", k)] for k in ("closed", "linear", "several")] == [218, 64, 261], \
    f"bin topology {[n_topo3_type[('ERZ', k)] for k in ('closed', 'linear', 'several')]}, text 218/64/261"
assert n_topo_type[("GCA", "circular_largest_contig")] == 75, "circular largest contig, assemblies, text 75"
assert n_topo_type[("ERZ", "circular_largest_contig")] == 28, "circular largest contig, bins, text 28"
# five classes in the order of panel c: closed, circular largest, circular minor only, single linear, none
_five = ["circular_single_contig", "circular_largest_contig", "circular_minor_contigs",
         "linear_single_contig", "no_circular_contig"]
assert [n_topo_type[("GCA", k)] for k in _five] == [52, 75, 6, 20, 26], \
    f"single-organism five-class topology {[n_topo_type[('GCA', k)] for k in _five]}, text 52/75/6/20/26"
assert [n_topo_type[("ERZ", k)] for k in _five] == [218, 28, 28, 64, 205], \
    f"bin five-class topology {[n_topo_type[('ERZ', k)] for k in _five]}, text 218/28/28/64/205"

# ---------------------------------------------------------------------------------------------
# style: two tier colours plus greys, 7 pt Liberation Sans
# ---------------------------------------------------------------------------------------------

# Palettes for comparison renders. The default (FIG2_PALETTE unset) is "npg_forest" and is the only one that
# writes the paper PDF; FIG2_PALETTE=<name> writes only a preview PNG, fig2_pal_<name>.png.
# hq / mq: tier colours in every panel; mq_edge: dark edge on MQ points in b (light MQ colours only);
# topo: ramp for the five topology classes of c, darkest (closed) to lightest (no circular contig).
PALETTES = {
    "okabe": dict(hq="#0072B2", mq="#E69F00", mq_edge=None,          # Okabe-Ito blue / orange, green ramp
                  topo=["#00573F", "#009E73", "#5CC4A0", "#A8DCC8", "#DDF1E9"]),
    "npg": dict(hq="#3C5488", mq="#E64B35", mq_edge=None,            # navy / red, teal ramp from #00A087
                topo=["#005F52", "#00A087", "#4DC4AE", "#9ADBCF", "#D5F0EA"]),
    "npg_sage": dict(hq="#3C5488", mq="#E64B35", mq_edge=None,       # navy / red, sage-olive ramp
                     topo=["#3F5E3A", "#6B8F5E", "#9DB88F", "#C8D9BE", "#E8F0E3"]),
    "npg_forest": dict(hq="#3C5488", mq="#E64B35", mq_edge=None,     # navy / red, forest-to-mint ramp
                       topo=["#1B4332", "#2D6A4F", "#52B788", "#95D5B2", "#D8F3DC"]),
    "npg_emerald": dict(hq="#3C5488", mq="#E64B35", mq_edge=None,    # navy / red, ColorBrewer Greens
                        topo=["#00441B", "#238B45", "#74C476", "#BAE4B3", "#EDF8E9"]),
    "parks": dict(hq="#E5554F", mq="#9CC3E6", mq_edge="0.3",         # red / light blue, navy ramp
                  topo=["#1F3A5F", "#3C5488", "#7A8DB5", "#B4C0D9", "#E2E7F1"]),
}
PALETTE_NAME = os.environ.get("FIG2_PALETTE", "")
DEFAULT_PALETTE = "npg_forest"
PAL = PALETTES[PALETTE_NAME or DEFAULT_PALETTE]
if PALETTE_NAME:
    OUT_PDF = None
    OUT_PNG = f"/home/velazqal/.claude/jobs/4fe223ea/tmp/fig2_pal_{PALETTE_NAME}.png"

HQ_COL = PAL["hq"]     # HQ in every panel
MQ_COL = PAL["mq"]     # MQ in every panel
# panel c topology classes: dict order is the bar and key order, darkest (closed) to lightest
TOPO_COL = dict(zip(["circular_single_contig", "circular_largest_contig", "circular_minor_contigs",
                     "linear_single_contig", "no_circular_contig"], PAL["topo"]))
TOPO_TXT = {"circular_single_contig": "white", "circular_largest_contig": "white",
            "circular_minor_contigs": "#222222", "linear_single_contig": "#222222",
            "no_circular_contig": "#222222"}
TOPO_NAME = {"circular_single_contig": "closed (one circular contig)",
             "linear_single_contig": "single linear contig",
             "circular_largest_contig": "circular largest contig",
             "circular_minor_contigs": "circular minor contigs only",
             "no_circular_contig": "no circular contig"}
CLS5 = list(TOPO_COL)
assert CLS5 == _five
BREAK_GRID = "#DDDDDD"  # faint lines across panel a at the axis segment boundaries
EDGE = "0.25"          # dark edge of the scatter points
INK = "#222222"
SOFT = "#5A5A5A"       # secondary text
GRID = "#E6E6E6"
REF = "#7A7A7A"        # GTDB reference line

matplotlib.rcParams.update({
    "pdf.fonttype": 42, "ps.fonttype": 42,
    "font.family": "sans-serif", "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
    # one size per role: tick labels 7 pt, axis titles 8 pt, keys, counts and annotations 7 pt
    "font.size": 7, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.minor.size": 0, "ytick.minor.size": 0,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": INK, "text.color": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK,
    "savefig.bbox": None,   # keep the page at exactly 160 x 105 mm
})


def add_axes(fig, left, bottom, width, height):
    """Axes placed in millimetres, so labels can be checked against the page."""
    return fig.add_axes([left / FIG_W_MM, bottom / FIG_H_MM, width / FIG_W_MM, height / FIG_H_MM])


def letter(fig, x_mm, text):
    fig.text(x_mm / FIG_W_MM, 1 - 1.0 / FIG_H_MM, text, fontsize=LETTER_PT, fontweight="bold", va="top",
             ha="left")


LETTER_PT = 9          # panel letters
ANNOT_PT = 7           # keys, in-bar counts, n row, reference-line label


# ---------------------------------------------------------------------------------------------
# panel a: completeness vs contamination on piecewise-linear axes, marginals in percent
# ---------------------------------------------------------------------------------------------

XK, YK = [50, 90, 99, 100], [0, 0.5, 2, 10]          # segment breaks
XLO, XHI, YLO, YHI = 49.3, 100.06, -0.025, 10.25
SPINE_OUT = 4                                          # pt; the 50 % MQ limit must not sit on the spine
N = len(genomes)


def sqrt_fracs(v, knots):
    """Segment widths proportional to sqrt(number of genomes in the segment); last edge inclusive."""
    n = np.histogram(v, bins=np.r_[knots[:-1], knots[-1] + 1e-9])[0]
    assert n.sum() == N
    s = np.sqrt(n)
    return np.r_[0, np.cumsum(s / s.sum())]


def piecewise(knots_in, knots_out):
    """Monotone piecewise-linear map with linear extrapolation at both ends (forward, inverse)."""
    ki, ko = np.asarray(knots_in, float), np.asarray(knots_out, float)

    def f(v, a, b):
        v = np.asarray(v, float)
        out = np.interp(v, a, b)
        s0 = (b[1] - b[0]) / (a[1] - a[0])
        s1 = (b[-1] - b[-2]) / (a[-1] - a[-2])
        out = np.where(v < a[0], b[0] + (v - a[0]) * s0, out)
        return np.where(v > a[-1], b[-1] + (v - a[-1]) * s1, out)

    return (lambda v: f(v, ki, ko)), (lambda v: f(v, ko, ki))


def axfrac(fwd, v, lo, hi):
    return float((fwd(v) - fwd(lo)) / (fwd(hi) - fwd(lo)))


BRK_HALF_MM, BRK_RISE_MM, BRK_GAP_MM = 0.75, 1.3, 0.55   # '//' glyph: half-run, half-rise, half-gap
A_TICK_PAD = 6.5                                          # pt; keeps tick labels clear of the glyphs


def break_mark(ax, where, axis):
    """Bold '//' on the axis line at a scale change; sizes in mm, positions in axes fraction."""
    k = dict(transform=ax.transAxes, color=INK, lw=0.8, clip_on=False, zorder=5, solid_capstyle="butt")
    k2 = dict(transform=ax.transAxes, color="white", lw=2.2, clip_on=False, zorder=4)
    bb = ax.get_position()
    w_mm, h_mm = bb.width * FIG_W_MM, bb.height * FIG_H_MM
    if axis == "x":
        dx, dy, g = BRK_HALF_MM / w_mm, BRK_RISE_MM / h_mm, BRK_GAP_MM / w_mm
        ax.plot([where - g, where + g], [0, 0], **k2)
        for off in (-g, g):
            ax.plot([where + off - dx, where + off + dx], [-dy, dy], **k)
    else:
        dy, dx, g = BRK_HALF_MM / h_mm, BRK_RISE_MM / w_mm, BRK_GAP_MM / h_mm
        x0 = -SPINE_OUT / 72 * 25.4 / w_mm
        ax.plot([x0, x0], [where - g, where + g], **k2)
        for off in (-g, g):
            ax.plot([x0 - dx, x0 + dx], [where + off - dy, where + off + dy], **k)


def seg_bins(knots, fr, total=40):
    """Bin edges uniform within each segment, bin count proportional to on-screen width."""
    e = []
    for a, b, w in zip(knots[:-1], knots[1:], np.diff(fr)):
        e.append(np.linspace(a, b, max(2, int(round(w * total))) + 1)[:-1])
    return np.r_[np.concatenate(e), knots[-1]]


def fmt(v, _):
    return f"{v:g}"


def panel_a(ax, hx, hy):
    xf, yf = sqrt_fracs(comp, XK), sqrt_fracs(cont, YK)
    fx, fy = piecewise(XK, xf), piecewise(YK, yf)
    for a in (ax, hx):
        a.set_xscale("function", functions=fx)
        a.set_xlim(XLO, XHI)
    for a in (ax, hy):
        a.set_yscale("function", functions=fy)
        a.set_ylim(YLO, YHI)
    ax.spines["left"].set_position(("outward", SPINE_OUT))
    ax.xaxis.set_major_locator(FixedLocator([50, 70, 90, 99, 99.5, 100]))
    ax.yaxis.set_major_locator(FixedLocator([0, 0.25, 0.5, 1, 2, 5, 10]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(fmt))
    ax.yaxis.set_major_formatter(FuncFormatter(fmt))
    ax.tick_params(axis="both", which="major", pad=A_TICK_PAD)
    # faint lines across the plot at the segment boundaries, behind everything
    for v in XK[1:-1]:
        ax.axvline(v, color=BREAK_GRID, lw=0.4, zorder=0.5)
    for v in YK[1:-1]:
        ax.axhline(v, color=BREAK_GRID, lw=0.4, zorder=0.5)
    # HQ box (90 / 5) and MQ limits (50 / 10), dashed
    box = dict(color=INK, lw=0.5, ls=(0, (3, 2)), zorder=1)
    ax.plot([90, 90], [YLO, 5], **box)
    ax.plot([90, XHI], [5, 5], **box)
    ax.plot([50, 50], [YLO, 10], **box)
    ax.plot([50, XHI], [10, 10], **box)
    pt = dict(s=5, alpha=0.6, edgecolors=EDGE, linewidths=0.3)
    ax.scatter(comp[~is_hq], cont[~is_hq], color=MQ_COL, zorder=2, **pt)
    ax.scatter(comp[is_hq], cont[is_hq], color=HQ_COL, zorder=3, **pt)
    for k in XK[1:-1]:
        break_mark(ax, axfrac(fx[0], k, XLO, XHI), "x")
    for k in YK[1:-1]:
        break_mark(ax, axfrac(fy[0], k, YLO, YHI), "y")
    ax.set_xlabel("CheckM2 completeness (%)", labelpad=2)
    ax.set_ylabel("CheckM2 contamination (%)", labelpad=1)
    # key with counts in one row above the top marginal, left-aligned with it; nothing inside the scatter
    h = [Line2D([], [], marker="o", ls="", ms=3.2, mfc=c, mec=EDGE, mew=0.3, label=f"{t} ({n_tier[t]})")
         for c, t in ((HQ_COL, "HQ"), (MQ_COL, "MQ"))]
    hx.legend(handles=h, loc="lower left", bbox_to_anchor=(0.0, 1.06), ncol=2, frameon=False,
              handletextpad=0.1, borderaxespad=0, borderpad=0, columnspacing=1.2, handlelength=1.2)

    # marginals in percent of all genomes, stacked HQ (bottom) then MQ
    w = np.full(N, 100 / N)
    bx, by = seg_bins(XK, xf), seg_bins(YK, yf)
    hx.hist([comp[is_hq], comp[~is_hq]], bins=bx, weights=[w[is_hq], w[~is_hq]], stacked=True,
            color=[HQ_COL, MQ_COL], linewidth=0)
    hy.hist([cont[is_hq], cont[~is_hq]], bins=by, weights=[w[is_hq], w[~is_hq]], stacked=True,
            color=[HQ_COL, MQ_COL], linewidth=0, orientation="horizontal")
    # each marginal gets its own percent range so the contamination one is not flattened
    tx = 10 * np.ceil(np.histogram(comp, bx)[0].max() * 100 / N / 10)
    ty = 5 * np.ceil(np.histogram(cont, by)[0].max() * 100 / N / 5)
    hx.set_ylim(0, tx)
    hy.set_xlim(0, ty)
    hx.yaxis.set_major_locator(FixedLocator([0, tx]))
    hy.xaxis.set_major_locator(FixedLocator([0, ty]))
    hx.yaxis.set_major_formatter(FuncFormatter(fmt))
    hy.xaxis.set_major_formatter(FuncFormatter(fmt))
    hx.tick_params(axis="x", bottom=False, labelbottom=False)
    hy.tick_params(axis="y", left=False, labelleft=False)
    hx.spines["bottom"].set_visible(False)
    hy.spines["left"].set_visible(False)
    hx.spines["left"].set_position(("outward", SPINE_OUT))
    # "%" set like the axis titles (7 pt), horizontal, next to its axis
    hx.set_ylabel("%", rotation=0, ha="right", va="center", labelpad=3)
    hy.set_xlabel("%", rotation=0, labelpad=2)


# ---------------------------------------------------------------------------------------------
# panel b: full-length protein fraction by read-depth stratum
# ---------------------------------------------------------------------------------------------

B_YLIM = (0.54, 1.0)
STRATUM_LABELS = ["<20x", "20-50x", "50-100x", "≥100x"]


def panel_b(ax):
    rng = np.random.default_rng(2)
    ax.axhline(m_ctrl, color=REF, ls=(0, (4, 2)), lw=0.8, zorder=2)
    # label at the right end of the line, outside the axes
    ax.text(1.02, m_ctrl, "GTDB\nreferences", transform=ax.get_yaxis_transform(), fontsize=ANNOT_PT, color=SOFT,
            ha="left", va="center", linespacing=1.05, clip_on=False)
    jit = rng.uniform(-0.3, 0.3, N)
    xpos = np.full(N, np.nan)
    for i in range(len(DEPTH_NAMES)):
        xpos[in_bin(i)] = i
    assert np.isfinite(xpos).all()
    for t, col, ec in (("HQ", HQ_COL, None), ("MQ", MQ_COL, PAL["mq_edge"])):
        sel = tier == t
        ax.scatter(xpos[sel] + jit[sel], frac[sel], s=2.7, c=col, alpha=0.6, zorder=1,
                   edgecolors=ec or "none", linewidths=0.2 if ec else 0)
    # median and IQR on top, with a thin white outline so they stay visible over the points
    halo = [patheffects.withStroke(linewidth=2.2, foreground="white")]
    for i in range(len(DEPTH_NAMES)):
        sel = in_bin(i)
        q1, q3 = np.percentile(frac[sel], [25, 75])
        ax.vlines(i, q1, q3, color="black", lw=1.2, zorder=3, path_effects=halo)
        ax.scatter([i], [bin_med[i]], s=14, c="black", edgecolors="white", lw=0.5, zorder=4)
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(*B_YLIM)
    ax.set_xticks(range(4))
    ax.set_xticklabels(STRATUM_LABELS)
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([0.6, 0.7, 0.8, 0.9, 1.0])
    ax.set_yticklabels(["0.6", "0.7", "0.8", "0.9", "1.0"])
    ax.set_xlabel("read depth", labelpad=14)
    ax.set_ylabel("full-length proteins (fraction)", labelpad=2)
    # n per stratum, one row under the tick labels
    tr = ax.get_xaxis_transform()
    for i, n in enumerate(bin_n):
        ax.text(i, -0.085, str(n), transform=tr, ha="center", va="top", fontsize=ANNOT_PT, color=SOFT)


# ---------------------------------------------------------------------------------------------
# panel c: topology in five classes, 100 % bars per deposit type
# ---------------------------------------------------------------------------------------------

A_LEFT_MM, B_RIGHT_MM = 20.0, 146.0   # a's plot-area left edge (= panel c bar start), b's right edge
C_KEY_MM = 40.0                       # panel c key column plus its gap, at the figure's right edge
C_W_MM = FIG_W_MM - C_KEY_MM - A_LEFT_MM   # width of the panel c bars
MIN_INSIDE_MM = 2.8   # narrower segments get their count outside the bar


def panel_c(ax, fig, key_xy):
    bars = [("GCA", "Single-organism\n(n = 179)"), ("ERZ", "Bins\n(n = 543)")]
    assert [int((dtype == c).sum()) for c, _ in bars] == [179, 543]
    h = 0.5
    ys = [1, 0]
    for y, (code, _) in zip(ys, bars):
        total = int((dtype == code).sum())
        segs, left = [], 0.0
        for k in CLS5:
            n = n_topo_type[(code, k)]
            w = 100 * n / total
            ax.barh(y, w, left=left, height=h, color=TOPO_COL[k], edgecolor="white", lw=0.5)
            segs.append((k, n, left, w))
            left += w
        # counts inside when the segment holds them, else just outside (above the top bar, below the bottom one)
        narrow = [s for s in segs if s[3] * C_W_MM / 100 < MIN_INSIDE_MM]
        for s in segs:
            if s not in narrow:
                k, n, l0, w = s
                ax.text(l0 + w / 2, y, str(n), ha="center", va="center", fontsize=ANNOT_PT, color=TOPO_TXT[k])
        up = y == 1
        edge = y + h / 2 if up else y - h / 2
        sgn = 1 if up else -1
        for j, (k, n, l0, w) in enumerate(narrow):
            xc = l0 + w / 2
            # two neighbouring narrow segments: left label right-aligned, right label left-aligned
            pair_left = j + 1 < len(narrow) and abs(narrow[j + 1][2] - (l0 + w)) < 1e-9
            pair_right = j > 0 and abs(narrow[j - 1][2] + narrow[j - 1][3] - l0) < 1e-9
            ha, dx = ("right", 0.6) if pair_left else (("left", -0.6) if pair_right else ("center", 0))
            ax.plot([xc, xc], [edge + sgn * 0.02, edge + sgn * 0.10], color=SOFT, lw=0.5)
            ax.text(xc + dx, edge + sgn * 0.12, str(n), ha=ha, va="bottom" if up else "top",
                    fontsize=ANNOT_PT, color=INK)
    ax.set_yticks(ys)
    ax.set_yticklabels([b[1] for b in bars], linespacing=1.1)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.42 if not narrow else -0.62, 1.42)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("genomes (%)", labelpad=1)
    ax.spines["left"].set_visible(False)
    # class key outside the plot, one column to the right of the bars
    hd = [Patch(facecolor=TOPO_COL[k], edgecolor="none", label=TOPO_NAME[k]) for k in CLS5]
    fig.legend(handles=hd, loc="center left", bbox_to_anchor=key_xy, ncol=1, frameon=False,
               handlelength=0.9, handleheight=0.9, handletextpad=0.4, labelspacing=0.3, borderaxespad=0,
               borderpad=0)


def build(pdf=OUT_PDF, png=OUT_PNG):
    fig = plt.figure(figsize=(FIG_W_MM * MM, FIG_H_MM * MM))
    # top row: a (scatter + marginals + key row) and b share the x-axis baseline and the top line
    # bottom row: c, bars from a's plot-area left edge, class key column to their right
    base, top = 47.0, FIG_H_MM - 7.5
    a_w, a_h = 52.0, 39.0                 # scatter plot area
    b_left = 103.0
    ax_a = add_axes(fig, A_LEFT_MM, base, a_w, a_h)
    hx_a = add_axes(fig, A_LEFT_MM, base + a_h + 1.5, a_w, top - base - a_h - 1.5)
    hy_a = add_axes(fig, A_LEFT_MM + a_w + 3.0, base, 11.0, a_h)
    ax_b = add_axes(fig, b_left, base, B_RIGHT_MM - b_left, top - base)
    c_base, c_h = 10.0, 16.0
    ax_c = add_axes(fig, A_LEFT_MM, c_base, C_W_MM, c_h)
    panel_a(ax_a, hx_a, hy_a)
    panel_b(ax_b)
    panel_c(ax_c, fig, ((A_LEFT_MM + C_W_MM + 3.0) / FIG_W_MM, (c_base + c_h / 2) / FIG_H_MM))
    letter(fig, 0.5, "a")
    letter(fig, 89.0, "b")
    fig.text(0.5 / FIG_W_MM, (c_base + c_h + 7.0) / FIG_H_MM, "c", fontsize=LETTER_PT, fontweight="bold",
             va="top", ha="left")
    if pdf:
        os.makedirs(os.path.dirname(pdf), exist_ok=True)
        fig.savefig(pdf)
    if png:
        os.makedirs(os.path.dirname(png), exist_ok=True)
        fig.savefig(png, dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    build()
    print(f"[fig2] {OUT_PDF or OUT_PNG}  palette {PALETTE_NAME or DEFAULT_PALETTE}  n = {len(genomes)} genomes, {len(controls)} controls; all assertions passed")
    print(f"  medians: HQ {m_tier['HQ']:.3f}  control {m_ctrl:.3f}  MQ {m_tier['MQ']:.3f}")
    print(f"  depth strata {dict(zip(DEPTH_NAMES, bin_n))}  medians {', '.join(f'{m:.3f}' for m in bin_med)}")
    print(f"  preview {OUT_PNG}")

#!/usr/bin/env python3
"""Make Fig. 1: circular maximum-likelihood tree of the 171 species representatives.

Draws the tree and its annotation rings with matplotlib only (no iTOL service, no network).
The rings are read from the DATA sections of the iTOL track files written by
pipeline/03_phylogeny/03_generate_itol_annotations.py, so the figure follows that script.

Reads
-----
  results/phylogeny/iqtree/eqmgc_reps.treefile                 IQ-TREE 3 tree (LG+F+G4, 1000 UFBoot)
  results/phylogeny/iqtree/01_itol_phylum.txt                  colour strip, innermost ring
  results/phylogeny/iqtree/02_itol_class_refined.txt           colour strip, class ring
  results/phylogeny/iqtree/03_itol_cultivation_novelty_symbols.txt
                                                               tip symbols (shape = cultivation,
                                                               fill = novelty)
  results/phylogeny/iqtree/04_itol_pangenome_status.txt        colour strip, outermost ring

Writes
------
  results/figures/fig1_phylogeny_symbols.{pdf,png}   archive of the earlier tip-symbol design
  (the paper's Fig. 1 is made by make_fig1_phylogeny_rings.py, which imports this module)

Layout follows the iTOL export the figure replaces (paper/figures/itol_tree.svg): the tree is
rooted on the edge between Terrabacteria (Bacillota, Actinomycetota) and the other phyla,
branch lengths to scale (substitutions per site), leaves clockwise over ~350
degrees, tip symbols on a ring just outside the deepest tip and the strips just outside it.
Tip symbols have one size per shape and sit on a common ring just outside the deepest tip, evenly
spaced, with faint dotted leaders from shorter branches.
Internal nodes with ultrafast bootstrap >= SUPPORT_MIN carry a dot; a scale bar gives
substitutions per site. The class ring leaves the "other phyla" category blank.

Run from the repo root, in the `drep` conda env (numpy, matplotlib, Biopython):
  source ~/miniconda3/etc/profile.d/conda.sh; conda activate drep
  python3 -s pipeline/05_figures/make_fig1_phylogeny.py
"""

import os
from collections import Counter

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Wedge
from Bio import Phylo

# ============================================================================
# === constants: paths + geometry + typography ===
# ============================================================================

TREE = "results/phylogeny/iqtree/eqmgc_reps.treefile"
TRACK_DIR = "results/phylogeny/iqtree"
PHYLUM_TRACK = f"{TRACK_DIR}/01_itol_phylum.txt"
CLASS_TRACK = f"{TRACK_DIR}/02_itol_class_refined.txt"
SYMBOL_TRACK = f"{TRACK_DIR}/03_itol_cultivation_novelty_symbols.txt"
PANGENOME_TRACK = f"{TRACK_DIR}/04_itol_pangenome_status.txt"
OUT_DIR = "results/figures"        # archive of the tip-symbol design; the paper's Fig. 1 is
PREVIEW_DIR = "results/figures"    # written by make_fig1_phylogeny_rings.py
N_TIPS = 171

TEXT_GREY = "#555555"
BRANCH_COLOR = "#333333"
LIGHT_FILL = "#E6E6E6"   # drawn in place of the "Singleton" colour of the pangenome track
NEAR_WHITE = {"#EEEEEE"}  # "Singleton" (pangenome track): data, drawn light grey
NOT_APPLICABLE = {"#F5F5F5"}  # "other phyla" (class track): left blank, so it never reads as a category
BLANK = "#FFFFFF"
LEGEND_EDGE = "#BBBBBB"   # outline of the blank legend patch
SUPPORT_MIN = 95.0        # ultrafast bootstrap threshold for the node dots
SUPPORT_DOT = 1.3         # points
SCALE_BAR = 0.5           # substitutions per site
LEADER_COLOR = "#BBBBBB"  # dotted line from a branch end to its symbol on the ring

ARC_SPAN = 352.0         # degrees used by the leaves (iTOL: 2.0588 deg per leaf, ~8 deg open)
GAP_CENTRE = 155.0       # open sector at upper left (degrees, counter-clockwise from east)
R_TREE = 1.0             # radius of the deepest tip
RING_CLEAR = 0.006       # radial clearance between the deepest symbol and the first strip
RING_UNIT = 0.0012       # radius per iTOL STRIP_WIDTH unit (phylum 25 -> 0.030, others 18 -> 0.022)
RING_GAP = 0.008         # gap between consecutive strips
MARKER_SIZE = {"s": 2.6, "o": 2.8, "*": 5.0}  # points (star drawn larger: its area is smaller)
LEGEND_MARKER = 4.0      # points, symbol handles in the legend
ITOL_SHAPE = {"1": "s", "2": "o", "3": "*"}   # iTOL symbol codes: rectangle, circle, star

# Typography: Liberation Sans 7/8 pt, as in make_fig2_quality.py and make_fig3_utility.py.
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


def fill(colour):
    """Track colour as drawn: the singleton near-white becomes LIGHT_FILL so it does not read as a
    hole; the class track's "other phyla" stays blank (not applicable)."""
    c = colour.upper()
    if c in NOT_APPLICABLE:
        return BLANK
    return LIGHT_FILL if c in NEAR_WHITE else colour


# ============================================================================
# === inputs ===
# ============================================================================

def read_itol(path):
    """Parse an iTOL DATASET_COLORSTRIP / DATASET_SYMBOL file into header fields and rows."""
    header, data, in_data = {}, {}, False
    with open(path, encoding="utf-8") as f:
        lines = [ln.rstrip("\n") for ln in f]
    sep = "\t"
    if lines[1].startswith("SEPARATOR"):
        sep = {"TAB": "\t", "COMMA": ",", "SPACE": " "}[lines[1].split()[1]]
    for ln in lines[2:]:
        if not ln.strip():
            continue
        if in_data:
            fields = ln.split(sep)
            assert fields[0] not in data, f"{path}: duplicate tip {fields[0]}"
            data[fields[0]] = fields[1:]
        elif ln == "DATA":
            in_data = True
        else:
            key, *vals = ln.split(sep)
            header[key] = vals if len(vals) > 1 else vals[0]
    return {"type": lines[0].strip(), "header": header, "data": data, "path": path}


ROOT_SIDE = {"Bacillota", "Actinomycetota"}   # Terrabacteria; the other side holds the Gracilicutes phyla


def read_tree(phylum):
    """Tree rooted at the clade that separates ROOT_SIDE phyla (phylum track) from the rest; the run
    stops if no single edge separates them. Support values are keyed by bipartition before rerooting,
    because Biopython leaves each confidence on its node while the branch it describes moves."""
    tree = Phylo.read(TREE, "newick")
    for clade in tree.find_clades():
        if clade.branch_length is None:
            clade.branch_length = 0.0
    tips = {t.name for t in tree.get_terminals()}
    support = {frozenset(t.name for t in c.get_terminals()): c.confidence
               for c in tree.find_clades() if c.confidence is not None}
    side = {n for n in tips if phylum["data"][n][1] in ROOT_SIDE}
    split = next((c for c in tree.find_clades() if c is not tree.root
                  and {t.name for t in c.get_terminals()} in (side, tips - side)), None)
    assert split is not None, f"no edge separates {sorted(ROOT_SIDE)} from the other phyla"
    tree.root_with_outgroup(split)
    for c in tree.find_clades():
        s = frozenset(t.name for t in c.get_terminals())
        c.confidence = support.get(s, support.get(frozenset(tips) - s))
    tree.root.confidence = None
    tree.ladderize()
    return tree


# ============================================================================
# === layout ===
# ============================================================================

def layout(tree):
    """Return per-clade (angle in degrees, radius) with leaves evenly spaced over ARC_SPAN,
    running clockwise from the open sector as in iTOL."""
    tips = tree.get_terminals()
    step = ARC_SPAN / len(tips)
    start = GAP_CENTRE - (360.0 - ARC_SPAN) / 2.0   # first leaf just clockwise of the open sector
    pos = {}
    for i, tip in enumerate(tips):
        pos[tip] = [start - (i + 0.5) * step, None]

    depths = tree.depths()
    scale = R_TREE / max(depths[t] for t in tips)
    for clade in tree.find_clades(order="postorder"):
        if not clade.is_terminal():
            pos[clade] = [np.mean([pos[c][0] for c in clade.clades]), None]
        pos[clade][1] = depths[clade] * scale
    return pos, step, scale, start


def polar(theta_deg, r):
    t = np.deg2rad(theta_deg)
    return r * np.cos(t), r * np.sin(t)


# ============================================================================
# === drawing ===
# ============================================================================

def draw_tree(ax, tree, pos):
    parent_of = {c: p for p in tree.find_clades() for c in p.clades}
    segs = []
    for clade in tree.find_clades():
        th, r = pos[clade]
        if clade is not tree.root:
            r_parent = pos[parent_of[clade]][1]
            segs.append([polar(th, r_parent), polar(th, r)])
        if not clade.is_terminal():
            angles = [pos[c][0] for c in clade.clades]
            arc = np.linspace(min(angles), max(angles), max(2, int(max(angles) - min(angles)) + 2))
            segs.append(list(zip(*polar(arc, r))))
    ax.add_collection(LineCollection(segs, colors=BRANCH_COLOR, linewidths=0.4,
                                     capstyle="round", joinstyle="round", zorder=2))


def draw_strip(ax, track, tips, pos, step, r_in, width):
    """Draw one colour strip: a base ring (LIGHT_FILL, or blank where the track has a
    not-applicable category), then merged runs of the other colours."""
    colours = [fill(track["data"][t.name][0]) for t in tips]
    base = BLANK if BLANK in colours else LIGHT_FILL

    def span(a, b):
        ta, tb = pos[a][0], pos[b][0]
        return min(ta, tb) - step / 2, max(ta, tb) + step / 2

    th_lo, th_hi = span(tips[0], tips[-1])
    if base != BLANK:
        ax.add_patch(Wedge((0, 0), r_in + width, th_lo, th_hi, width=width,
                           facecolor=base, edgecolor="none", zorder=1))
    i = 0
    while i < len(tips):
        j = i
        while j + 1 < len(tips) and colours[j + 1] == colours[i]:
            j += 1
        if colours[i] != base:
            th1, th2 = span(tips[i], tips[j])
            ax.add_patch(Wedge((0, 0), r_in + width, th1, th2, width=width,
                               facecolor=colours[i], edgecolor=colours[i], linewidth=0.15,
                               zorder=1.5))
        i = j + 1


def symbol_radius_pt():
    """Largest circumscribed symbol radius in points (circle and star: size/2; square: size/sqrt 2)."""
    return max(MARKER_SIZE[m] * (2 ** -0.5 if m == "s" else 0.5) for m in MARKER_SIZE)


def draw_symbols(ax, track, tips, pos, r_sym, r_gap):
    """Tip symbols of one size per shape on a common ring at radius r_sym (even angular spacing,
    so they never overlap); a faint dotted leader joins each shorter branch end to its symbol.
    Stars (thermophilic) are drawn on top."""
    leaders = []
    for tip in tips:
        shape_code, _size, colour = track["data"][tip.name][:3]
        th, r_tip = pos[tip]
        if r_sym - r_gap - r_tip > 1e-3:
            leaders.append([polar(th, r_tip), polar(th, r_sym - r_gap)])
        x, y = polar(th, r_sym)
        ax.plot(x, y, marker=ITOL_SHAPE[shape_code], markersize=MARKER_SIZE[ITOL_SHAPE[shape_code]],
                color=colour, markeredgewidth=0, linestyle="none",
                zorder=4 if ITOL_SHAPE[shape_code] == "*" else 3)
    ax.add_collection(LineCollection(leaders, colors=LEADER_COLOR, linewidths=0.3,
                                     linestyles=(0, (1, 1.5)), zorder=1.8))
    return len(leaders)


def draw_support(ax, tree, pos):
    """A dot on every internal node whose ultrafast bootstrap support is >= SUPPORT_MIN.
    Returns (dotted, internal nodes with a support value)."""
    nodes = [c for c in tree.get_nonterminals() if c is not tree.root and c.confidence is not None]
    strong = [c for c in nodes if c.confidence >= SUPPORT_MIN]
    xy = np.array([polar(*pos[c]) for c in strong])
    ax.plot(xy[:, 0], xy[:, 1], marker="o", markersize=SUPPORT_DOT, color=BRANCH_COLOR,
            markeredgewidth=0, linestyle="none", zorder=2.5)
    return len(strong), len(nodes)


def draw_scale_bar(ax, scale, lim):
    """SCALE_BAR substitutions per site, drawn in the empty lower-right corner of the tree axes."""
    length = SCALE_BAR * scale
    x0, y0 = lim * 0.97 - length, -lim * 0.97
    ax.plot([x0, x0 + length], [y0, y0], color=BRANCH_COLOR, linewidth=0.8,
            solid_capstyle="butt", zorder=2)
    ax.text(x0 + length / 2, y0 + 0.02, f"{SCALE_BAR:g} substitutions per site",
            ha="center", va="bottom", fontsize=6.5)


def legend_handles(track):
    h = track["header"]
    shapes, colours, labels = (h[k] for k in ("LEGEND_SHAPES", "LEGEND_COLORS", "LEGEND_LABELS"))
    if track["type"] == "DATASET_COLORSTRIP":
        return [Patch(facecolor=fill(c), label=l, linewidth=0.5,
                      edgecolor=LEGEND_EDGE if fill(c) == BLANK else "none")
                for c, l in zip(colours, labels)]
    return [Line2D([], [], marker=ITOL_SHAPE[s], color=c, linestyle="none", markeredgewidth=0,
                   markersize=LEGEND_MARKER * (1.4 if ITOL_SHAPE[s] == "*" else 1.0), label=l)
            for s, c, l in zip(shapes, colours, labels)]


# ============================================================================
# === checks + main ===
# ============================================================================

def check_inputs(tips, tracks):
    names = [t.name for t in tips]
    assert len(names) == N_TIPS, f"expected {N_TIPS} tips, got {len(names)}"
    assert len(set(names)) == N_TIPS, "duplicate tip names in tree"
    print(f"tips in tree: {len(names)}")
    for tr in tracks:
        keys = set(tr["data"])
        missing, extra = set(names) - keys, keys - set(names)
        assert not missing and not extra, (
            f"{tr['path']}: missing {sorted(missing)[:5]} extra {sorted(extra)[:5]}")
        h = tr["header"]
        if tr["type"] == "DATASET_SYMBOL":
            # legend entries: shapes carry the dark neutral colour, fills carry the circle shape
            shape_lab = {s: l.split(" (")[0] for s, c, l in
                         zip(h["LEGEND_SHAPES"], h["LEGEND_COLORS"], h["LEGEND_LABELS"])
                         if c.upper() == "#555555"}
            fill_lab = {c.upper(): l.split(" (")[0] for c, l in
                        zip(h["LEGEND_COLORS"], h["LEGEND_LABELS"]) if c.upper() != "#555555"}
            counts = Counter(f"{shape_lab[v[0]]}/{fill_lab[v[2].upper()]}" for v in tr["data"].values())
        else:
            colour_lab = {c.upper(): l for c, l in zip(h["LEGEND_COLORS"], h["LEGEND_LABELS"])}
            counts = Counter(colour_lab[v[0].upper()] for v in tr["data"].values())
        print(f"  {os.path.basename(tr['path'])}: {len(keys & set(names))}/{len(names)} tips matched; "
              + ", ".join(f"{k}={n}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1])))


def main():
    phylum, klass, symbols, pangenome = (read_itol(p) for p in
                                         (PHYLUM_TRACK, CLASS_TRACK, SYMBOL_TRACK, PANGENOME_TRACK))
    tree = read_tree(phylum)
    tips = tree.get_terminals()
    check_inputs(tips, (phylum, klass, symbols, pangenome))

    pos, step, scale, start = layout(tree)

    fig_w, fig_h = 7.1, 4.4
    fig = plt.figure(figsize=(fig_w, fig_h))
    ax = fig.add_axes([0.31, 0.0, 0.69, 1.0])
    ax.set_aspect("equal")
    ax.axis("off")

    w_phylum = float(phylum["header"]["STRIP_WIDTH"]) * RING_UNIT
    w_class = float(klass["header"]["STRIP_WIDTH"]) * RING_UNIT
    w_pan = float(pangenome["header"]["STRIP_WIDTH"]) * RING_UNIT
    rings_width = w_phylum + w_class + w_pan + 2 * RING_GAP

    # the symbol ring sits just outside the deepest tip; its width in data units depends on the
    # data->pt scale, which depends on where the strips end: iterate to the fixed point
    box = ax.get_position()
    side_in = min(box.width * fig_w, box.height * fig_h)
    r_ring0 = R_TREE + RING_CLEAR
    for _ in range(5):
        lim = r_ring0 + rings_width + 0.02
        pt_per_unit = side_in * 72 / (2 * lim)
        sym_r = symbol_radius_pt() / pt_per_unit
        r_sym = R_TREE + RING_CLEAR + sym_r
        r_ring0 = r_sym + sym_r + RING_CLEAR
    spacing_pt = np.deg2rad(step) * r_sym * pt_per_unit
    print(f"tip symbols: one size per shape on a ring; spacing {spacing_pt:.2f} pt, "
          f"largest symbol {2 * symbol_radius_pt():.2f} pt")

    draw_tree(ax, tree, pos)
    n_strong, n_nodes = draw_support(ax, tree, pos)
    print(f"support dots: {n_strong}/{n_nodes} internal nodes with UFBoot >= {SUPPORT_MIN:g}")
    n_lead = draw_symbols(ax, symbols, tips, pos, r_sym, sym_r)
    print(f"dotted leaders: {n_lead}/{len(tips)} tips")
    draw_scale_bar(ax, scale, lim)
    r = r_ring0
    draw_strip(ax, phylum, tips, pos, step, r, w_phylum)
    r += w_phylum + RING_GAP
    draw_strip(ax, klass, tips, pos, step, r, w_class)
    r += w_class + RING_GAP
    draw_strip(ax, pangenome, tips, pos, step, r, w_pan)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)

    # legends: one compact column on the left, inner ring first, symbols last
    lax = fig.add_axes([0.0, 0.0, 0.30, 1.0])
    lax.axis("off")
    y = 0.86   # block of four legends roughly centred on the tree
    for tr in (phylum, klass, pangenome, symbols):
        handles = legend_handles(tr)
        leg = lax.legend(handles=handles, title=tr["header"]["LEGEND_TITLE"], loc="upper left",
                         bbox_to_anchor=(0.0, y), frameon=False, alignment="left",
                         fontsize=7, handlelength=1.0, handleheight=0.7, handletextpad=0.5,
                         labelspacing=0.2, borderaxespad=0.0, borderpad=0.0,
                         title_fontproperties={"size": 7.5})
        lax.add_artist(leg)
        fig.canvas.draw()
        bb = leg.get_window_extent().transformed(lax.transAxes.inverted())
        y = bb.y0 - 0.04

    for out_dir, ext, kw in ((OUT_DIR, "pdf", {}), (PREVIEW_DIR, "png", {"dpi": 200})):
        os.makedirs(out_dir, exist_ok=True)
        out = f"{out_dir}/fig1_phylogeny_symbols.{ext}"
        fig.savefig(out, bbox_inches="tight", pad_inches=0.05, **kw)
        print(f"wrote {out}")
    plt.close(fig)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Make Fig. 1, ring design: circular maximum-likelihood tree of the 171 species representatives.

Design follows published genome-catalogue trees (novelty on branches and a ring, annotations in
rings against the tips, no tip symbols): magenta terminal branches and a magenta ring mark the
representatives without a GTDB species; rings outside the tips give, inner to outer, GTDB species
assignment, cultivation track (grey levels), taxon (class within Pseudomonadota and Bacillota,
phylum otherwise) and pangenome status. Open circles mark internal nodes with ultrafast bootstrap
below SUPPORT_MIN; a scale bar gives substitutions per site. Tree, rooting and layout are those of
make_fig1_phylogeny.py (imported), which keeps the earlier tip-symbol design as an archive copy.
This is the paper's Fig. 1 (chosen 2026-10-09).

Reads   the tree and the four iTOL tracks of pipeline/03_phylogeny/ (see make_fig1_phylogeny.py)
Writes  paper/figures/fig1_phylogeny.pdf, results/figures/fig1_phylogeny.png (preview)

Run from the repo root, in the `drep` conda env:
  python3 -s pipeline/05_figures/make_fig1_phylogeny_rings.py
"""

import os
import sys
from collections import Counter

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Wedge

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_fig1_phylogeny as base   # tree, rooting, layout, track parsing, typography

plt.rcParams["font.sans-serif"] = ["Liberation Sans", "Arial", "Helvetica", "DejaVu Sans"]
plt.rcParams["font.size"] = 7        # all text 7 pt, legend titles 8 pt (set below)

OUT_PDF = "paper/figures/fig1_phylogeny.pdf"        # the paper's Fig. 1
OUT_PNG = "results/figures/fig1_phylogeny.png"       # raster preview

NOVEL = "#D81B60"            # no GTDB species: terminal branch + ring (magenta, as in Fig. 3)
BRANCH = base.BRANCH_COLOR
SUPPORT_MIN = 95.0
SCALE_BAR = 0.5              # substitutions per site

# taxon ring: class within Pseudomonadota and Bacillota, phylum otherwise (hue families per phylum)
TAXON_ORDER = ["Gammaproteobacteria", "Alphaproteobacteria", "Bacilli", "Clostridia",
               "Actinomycetota", "Bacteroidota", "Verrucomicrobiota", "Spirochaetota"]
TAXON_COLOR = {
    "Gammaproteobacteria": "#1F4E9A",   # dark blue
    "Alphaproteobacteria": "#9CC3E6",   # light blue
    "Bacilli":             "#E8A05C",   # light orange
    "Clostridia":          "#8C4A1C",   # dark brown
    "Actinomycetota":      "#2A9D6F",   # bluish green
    "Bacteroidota":        "#6A3D9A",   # purple
    "Verrucomicrobiota":   "#C77CB0",   # pink-mauve
    "Spirochaetota":       "#E6C229",   # yellow
}
SPLIT_PHYLA = {"Pseudomonadota", "Bacillota"}
PARENT_PHYLUM = {"Gammaproteobacteria": "Pseudomonadota", "Alphaproteobacteria": "Pseudomonadota",
                 "Bacilli": "Bacillota", "Clostridia": "Bacillota"}

# cultivation ring: grey levels, so hue stays with taxonomy and novelty
CULT_ORDER = ["enrichment", "isolate", "thermophilic"]
CULT_COLOR = {"enrichment": "#D9D9D9", "isolate": "#8C8C8C", "thermophilic": "#262626"}
CULT_OF_SHAPE = {"2": "enrichment", "1": "isolate", "3": "thermophilic"}   # iTOL symbol codes

# pangenome ring: singleton blank, pair light teal, graph teal
PAN_ORDER = ["Pair (2 genomes)", "Pangenome graph (≥3 genomes)"]
PAN_COLOR = {"Singleton (1 genome)": None, "Pair (2 genomes)": "#A8D5D1",
             "Pangenome graph (≥3 genomes)": "#2E8B86"}
PAN_LABEL = {"Pair (2 genomes)": "pair (2 genomes)", "Pangenome graph (≥3 genomes)": "pangenome graph (≥3)"}

# ring widths and gaps (data units; deepest tip at radius 1)
RING_CLEAR = 0.012
W_NOVEL, W_CULT, W_TAXON, W_PAN = 0.022, 0.020, 0.034, 0.022
GAP = 0.006


def categories(tips, phylum, klass, symbols, pangenome):
    taxon, novel, cult, pan = {}, {}, {}, {}
    for t in tips:
        n = t.name
        ph = phylum["data"][n][1]
        taxon[n] = klass["data"][n][1] if ph in SPLIT_PHYLA else ph
        shape, _size, colour = symbols["data"][n][:3]
        novel[n] = colour.upper() == NOVEL
        cult[n] = CULT_OF_SHAPE[shape]
        pan[n] = pangenome["data"][n][1]
    assert set(taxon.values()) <= set(TAXON_COLOR), set(taxon.values()) - set(TAXON_COLOR)
    return taxon, novel, cult, pan


def draw_tree(ax, tree, pos, novel):
    parent_of = {c: p for p in tree.find_clades() for c in p.clades}
    black, magenta = [], []
    for clade in tree.find_clades():
        th, r = pos[clade]
        if clade is not tree.root:
            seg = [base.polar(th, pos[parent_of[clade]][1]), base.polar(th, r)]
            (magenta if clade.is_terminal() and novel[clade.name] else black).append(seg)
        if not clade.is_terminal():
            angles = [pos[c][0] for c in clade.clades]
            arc = np.linspace(min(angles), max(angles), max(2, int(max(angles) - min(angles)) + 2))
            black.append(list(zip(*base.polar(arc, r))))
    ax.add_collection(LineCollection(black, colors=BRANCH, linewidths=0.4, capstyle="round", zorder=2))
    ax.add_collection(LineCollection(magenta, colors=NOVEL, linewidths=0.9, capstyle="round", zorder=2.2))


def draw_ring(ax, tips, pos, step, values, colour_of, r_in, width):
    """Merged runs of equal values; None colour = blank."""
    i = 0
    while i < len(tips):
        j = i
        while j + 1 < len(tips) and values[tips[j + 1].name] == values[tips[i].name]:
            j += 1
        c = colour_of(values[tips[i].name])
        if c:
            ta, tb = pos[tips[i]][0], pos[tips[j]][0]
            ax.add_patch(Wedge((0, 0), r_in + width, min(ta, tb) - step / 2, max(ta, tb) + step / 2,
                               width=width, facecolor=c, edgecolor=c, linewidth=0.15, zorder=1.5))
        i = j + 1


def draw_weak_support(ax, tree, pos):
    nodes = [c for c in tree.get_nonterminals() if c is not tree.root and c.confidence is not None]
    weak = [c for c in nodes if c.confidence < SUPPORT_MIN]
    xy = np.array([base.polar(*pos[c]) for c in weak])
    ax.plot(xy[:, 0], xy[:, 1], marker="o", markersize=2.4, markerfacecolor="white",
            markeredgecolor=BRANCH, markeredgewidth=0.5, linestyle="none", zorder=3)
    return len(weak), len(nodes)


def draw_scale_bar(ax, scale, lim):
    length = SCALE_BAR * scale
    x0, y0 = -lim * 0.97, lim * 0.90
    ax.plot([x0, x0 + length], [y0, y0], color=BRANCH, linewidth=0.8, solid_capstyle="butt")
    ax.text(x0 + length / 2, y0 + 0.02, f"{SCALE_BAR:g} substitutions per site",
            ha="center", va="bottom", fontsize=7)


def main():
    phylum, klass, symbols, pangenome = (base.read_itol(p) for p in
                                         (base.PHYLUM_TRACK, base.CLASS_TRACK, base.SYMBOL_TRACK,
                                          base.PANGENOME_TRACK))
    tree = base.read_tree(phylum)
    tips = tree.get_terminals()
    base.check_inputs(tips, (phylum, klass, symbols, pangenome))
    taxon, novel, cult, pan = categories(tips, phylum, klass, symbols, pangenome)
    n_tax, n_cult, n_pan = Counter(taxon.values()), Counter(cult.values()), Counter(pan.values())
    n_novel = sum(novel.values())
    print(f"taxon: {dict(n_tax)}\ncultivation: {dict(n_cult)}\npangenome: {dict(n_pan)}\nno GTDB species: {n_novel}")

    pos, step, scale, _start = base.layout(tree)

    fig_w, fig_h = 160 / 25.4, 160 / 25.4 / 1.515   # paper \textwidth, built unscaled; aspect of the earlier 7.1 x 4.6 in build
    fig = plt.figure(figsize=(fig_w, fig_h))
    ax = fig.add_axes([0.345, 0.0, 0.655, 1.0])   # tree to the right, clear of the legend column
    ax.set_aspect("equal")
    ax.axis("off")

    r = base.R_TREE + RING_CLEAR
    rings = []
    for values, colour_of, w in ((novel, lambda v: NOVEL if v else None, W_NOVEL),
                                 (cult, CULT_COLOR.get, W_CULT),
                                 (taxon, TAXON_COLOR.get, W_TAXON),
                                 (pan, PAN_COLOR.get, W_PAN)):
        rings.append((values, colour_of, r, w))
        r += w + GAP
    lim = r + 0.01

    draw_tree(ax, tree, pos, novel)
    n_weak, n_nodes = draw_weak_support(ax, tree, pos)
    print(f"open circles: {n_weak}/{n_nodes} internal nodes with UFBoot < {SUPPORT_MIN:g}")
    for values, colour_of, r_in, w in rings:
        draw_ring(ax, tips, pos, step, values, colour_of, r_in, w)
    draw_scale_bar(ax, scale, lim)
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)

    # one compact legend column, inner ring first
    lax = fig.add_axes([0.0, 0.0, 0.25, 1.0])
    lax.axis("off")
    blocks = [
        ("GTDB species", [Line2D([], [], color=NOVEL, linewidth=1.6,
                                 label=f"not assigned ({n_novel})")]),
        ("Cultivation", [Patch(facecolor=CULT_COLOR[c], edgecolor="none", label=f"{c} ({n_cult[c]})")
                         for c in CULT_ORDER]),
        ("Taxon", [Patch(facecolor=TAXON_COLOR[t], edgecolor="none",
                         label=f"{t} ({PARENT_PHYLUM[t]}, {n_tax[t]})" if t in PARENT_PHYLUM
                         else f"{t} ({n_tax[t]})")
                   for t in TAXON_ORDER]),
        ("Pangenome", [Patch(facecolor=PAN_COLOR[p], edgecolor="none", label=f"{PAN_LABEL[p]} ({n_pan[p]})")
                       for p in PAN_ORDER]),
        ("Branch support", [Line2D([], [], marker="o", markersize=3.2, markerfacecolor="white",
                                   markeredgecolor=BRANCH, markeredgewidth=0.6, linestyle="none",
                                   label=f"UFBoot < {SUPPORT_MIN:g}%")]),
    ]
    y = 0.95
    for title, handles in blocks:
        leg = lax.legend(handles=handles, title=title, loc="upper left", bbox_to_anchor=(0.0, y),
                         frameon=False, alignment="left", fontsize=7, handlelength=1.0,
                         handleheight=0.7, handletextpad=0.5, labelspacing=0.18, borderaxespad=0.0,
                         borderpad=0.0, title_fontproperties={"size": 8, "weight": "bold"})
        lax.add_artist(leg)
        fig.canvas.draw()
        y = leg.get_window_extent().transformed(lax.transAxes.inverted()).y0 - 0.035

    for out, kw in ((OUT_PDF, {}), (OUT_PNG, {"dpi": 200})):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        fig.savefig(out, **kw)   # no tight bbox: the page size stays exactly 160 mm wide
        print(f"wrote {out}")
    plt.close(fig)


if __name__ == "__main__":
    main()

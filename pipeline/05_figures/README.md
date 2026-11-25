# Paper figures

Draws the three paper figures from the tables listed under Inputs: the phylogeny of the representatives (Fig. 1)
from the IQ-TREE tree and the four annotation tracks written by `pipeline/03_phylogeny/`; genome
quality, consensus accuracy and topology (Fig. 2) from the deposit; the catalogue as a reference
(Fig. 3) from the validation tables. The Fig. 2 and Fig. 3 scripts assert every number the paper
states before drawing, so a figure cannot drift from the text. All figures are built at the paper's
text width (160 mm). Run from the repo root in the `drep` env with `python3 -s`.

## Inputs

- `results/phylogeny/iqtree/eqmgc_reps.treefile` and `01`–`04_itol_*.txt` (Fig. 1)
- `deposit/genomes.tsv` and `validation/genome_quality/gtdb_controls_fulllength.tsv` (Fig. 2)
- `validation/reference_utility/*.tsv`, `validation/kraken2/heldout_accuracy/per_readset.tsv` and `validation/pangenome/read_recovery_twinfree.tsv` (Fig. 3)

## Command

```bash
python3 -s pipeline/05_figures/make_fig1_phylogeny_rings.py   # Fig. 1; Biopython; tree + the four iTOL tracks of pipeline/03_phylogeny/
python3 -s pipeline/05_figures/make_fig1_phylogeny.py         # shared module imported by the rings script; run alone it draws the earlier tip-symbol design (results/figures/fig1_phylogeny_symbols.*)
python3 -s pipeline/05_figures/make_fig2_quality.py           # Fig. 2; asserts the section 5.1 numbers; FIG2_PALETTE switches palettes for previews
python3 -s pipeline/05_figures/make_fig3_utility.py           # Fig. 3; asserts the section 5.2 to 5.4 numbers; FIG3_PREVIEW writes a preview only
```

Python 3 with pandas, numpy and matplotlib; Liberation Sans (metric-compatible with Arial).

## Outputs

| path | content |
|---|---|
| `paper/figures/fig1_phylogeny.pdf` (PNG preview in `results/figures/`) | circular tree of the 171 representatives, rooted between Terrabacteria and the other phyla; magenta terminal branches and innermost ring = no GTDB species; rings for cultivation track, taxon (class within Pseudomonadota and Bacillota) and pangenome status; open circles on nodes with UFBoot < 95; scale bar |
| `paper/figures/fig2_qc_quality.pdf` | `make_fig2_quality.py`: a CheckM2 completeness against contamination by tier (piecewise axes, marginal histograms), b full-length protein fraction by read-depth stratum (median, IQR) with the GTDB-reference median, c contig topology of single-organism assemblies and bins (five classes) |
| `paper/figures/fig3_reference_utility.pdf` | `make_fig3_utility.py`: a held-out reads correctly placed (read mapping) and classified at species rank (Kraken2), GTDB alone against GTDB + catalogue, all species and by whether GTDB names the species; b read recovery of the hold-out against the representative alone and against the remaining members without the hold-out's strain, for the 29 clusters with a representative of another strain (12 below 99 % ANI as rows, 17 at or above as strips) |
| `results/figures/fig1_phylogeny_symbols.{pdf,png}` | earlier tip-symbol design, kept for comparison |

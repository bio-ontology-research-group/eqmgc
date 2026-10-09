# Paper figures

Draws the phylogeny of the representatives (Fig. 1) from the IQ-TREE tree and the four annotation
tracks written by `pipeline/03_phylogeny/`, and the genome-quality scatter (Fig. 2) and the
per-sample Kraken2 classification gain (Fig. 3) from tracked tables only. Run from the repo root.

## Inputs

- `results/phylogeny/iqtree/eqmgc_reps.treefile` and `01`–`04_itol_*.txt` (Fig. 1)
- `data/all_qc_results.tsv` (1,301 processed genomes with quality tier; LQ rows are filtered at plot time, leaving the 722 catalogue genomes)
- `validation/kraken2/kraken_summary_551.tsv` (550 tested samples, `test_set` flag)

## Command

```bash
python3 pipeline/05_figures/make_paper_figures.py
python3 -s pipeline/05_figures/make_fig1_phylogeny_rings.py   # Fig. 1; drep env (Biopython); tree + the four iTOL tracks of pipeline/03_phylogeny/
python3 -s pipeline/05_figures/make_fig1_phylogeny.py         # archive of the earlier tip-symbol design (results/figures/fig1_phylogeny_symbols.*)
```

Python 3 with pandas, numpy and matplotlib (any current version; the script prints one
summary statistic per figure to check against the paper).

## Outputs

| path | content |
|---|---|
| `paper/figures/fig2_qc_quality.pdf` | completeness against contamination, coloured by tier |
| `paper/figures/fig3_kraken_classification.pdf` | species-level gain per sample, n = 550 |
| `paper/figures/fig1_phylogeny.pdf` (PNG preview in `results/figures/`) | circular tree of the 171 representatives, rooted between Terrabacteria and the other phyla; magenta terminal branches and innermost ring = no GTDB species; rings for cultivation track, taxon (class within Pseudomonadota and Bacillota) and pangenome status; open circles on nodes with UFBoot < 95; scale bar |
| `results/figures/fig1_phylogeny_symbols.{pdf,png}` | earlier tip-symbol design, kept for comparison |

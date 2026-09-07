# Paper figures 2 and 3

Draws the genome-quality scatter (Fig. 2) and the per-sample Kraken2 classification gain
(Fig. 3) from tracked tables only. Figure 1 (the tree) is assembled in iTOL from the tracks
written by `pipeline/03_phylogeny/`. Run from the repo root.

## Inputs

- `data/all_qc_results.tsv` (1,301 processed genomes with quality tier; LQ rows are filtered at plot time, leaving the 722 catalogue genomes)
- `validation/kraken2/kraken_summary_551.tsv` (550 tested samples, `test_set` flag)

## Command

```bash
python3 pipeline/05_figures/make_paper_figures.py
```

Python 3 with pandas, numpy and matplotlib (any current version; the script prints one
summary statistic per figure to check against the paper).

## Outputs

| path | content |
|---|---|
| `paper/figures/fig2_qc_quality.pdf` | completeness against contamination, coloured by tier |
| `paper/figures/fig3_kraken_classification.pdf` | species-level gain per sample, n = 550 |

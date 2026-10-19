# Paper figures

Draws the four paper figures from tracked tables only: the phylogeny of the representatives (Fig. 1)
from the IQ-TREE tree and the four annotation tracks written by `pipeline/03_phylogeny/`; genome
quality, consensus accuracy and topology (Fig. 2) from the deposit; reference utility (Fig. 3) and
pangenome graph validation (Fig. 4) from the validation tables. Each of the Fig. 2 to 4 scripts
asserts every number the paper states before drawing, so a figure cannot drift from the text.
Run from the repo root in the `drep` env with `python3 -s`. `make_paper_figures.py` holds the
superseded first-draft Fig. 2 and Fig. 3 and still writes `fig2_qc_quality.pdf`; run
`make_fig2_quality.py` after it.

## Inputs

- `results/phylogeny/iqtree/eqmgc_reps.treefile` and `01`–`04_itol_*.txt` (Fig. 1)
- `deposit/genomes.tsv` and `validation/genome_quality/gtdb_controls_fulllength.tsv` (Fig. 2)
- `validation/reference_utility/*.tsv` and `validation/kraken2/{heldout_accuracy/per_readset.tsv,kraken_summary_551.tsv}` (Fig. 3)
- `validation/pangenome/{read_recovery_results,vcf_concordance_results}.tsv` (Fig. 4)
- `data/all_qc_results.tsv`, `validation/kraken2/kraken_summary_551.tsv` (superseded `make_paper_figures.py` only)

## Command

```bash
python3 pipeline/05_figures/make_paper_figures.py
python3 -s pipeline/05_figures/make_fig1_phylogeny_rings.py   # Fig. 1; drep env (Biopython); tree + the four iTOL tracks of pipeline/03_phylogeny/
python3 -s pipeline/05_figures/make_fig1_phylogeny.py         # archive of the earlier tip-symbol design (results/figures/fig1_phylogeny_symbols.*)
python3 -s pipeline/05_figures/make_fig2_quality.py           # Fig. 2, drep env; reads deposit/genomes.tsv + validation/genome_quality/gtdb_controls_fulllength.tsv, asserts the section 5.1 numbers; run AFTER make_paper_figures.py, whose old Fig. 2 writes the same file
python3 -s pipeline/05_figures/make_fig4_pangenome.py         # Fig. 4; drep env; read recovery + SNV concordance from validation/pangenome/*_results.tsv, asserts every paper number first
python3 -s pipeline/05_figures/make_fig3_utility.py           # Fig. 3 (fig3_reference_utility.pdf); drep env; held-out placement gain, placement and Kraken2 outcomes, real-read gain ECDF from validation/reference_utility/ + validation/kraken2/, asserts the section 5.2 and 5.3 numbers first; supersedes the old Fig. 3 of make_paper_figures.py
```

Python 3 with pandas, numpy and matplotlib (any current version; the script prints one
summary statistic per figure to check against the paper).

## Outputs

| path | content |
|---|---|
| `paper/figures/fig2_qc_quality.pdf` | `make_fig2_quality.py`: a CheckM2 completeness against contamination with tier counts (the 4 MQ genomes without a full rRNA set marked), b full-length protein fraction by read-depth stratum (median, IQR) with the GTDB-reference median as a line, c topology of single-organism assemblies and bins (closed / single linear / several contigs); the single-panel scatter of `make_paper_figures.py` is superseded |
| `paper/figures/fig3_reference_utility.pdf` | `make_fig3_utility.py`: a dumbbells GTDB alone to GTDB + catalogue (placement, all and by stratum; Kraken2 species accuracy by stratum), b per-cluster placement gain against nearest-GTDB ANI (49 hold-outs, blue = species GTDB names, magenta = species it lacks, hollow = no catalogue genome of the species remained); replaces the first-draft Kraken2 gain scatter; the environmental-library yield is text only |
| `paper/figures/fig4_pangenome_validation.pdf` | `make_fig4_pangenome.py`: a read recovery against hold-out ANI, representative alone to remaining members (49 clusters; graph asserted equal to the members, not drawn), b SNV recall and precision by assembly-SNV bin (median, IQR; 493 of 524 members, the 31 with no assembly SNVs stated in the caption) |
| `paper/figures/fig1_phylogeny.pdf` (PNG preview in `results/figures/`) | circular tree of the 171 representatives, rooted between Terrabacteria and the other phyla; magenta terminal branches and innermost ring = no GTDB species; rings for cultivation track, taxon (class within Pseudomonadota and Bacillota) and pangenome status; open circles on nodes with UFBoot < 95; scale bar |
| `results/figures/fig1_phylogeny_symbols.{pdf,png}` | earlier tip-symbol design, kept for comparison |

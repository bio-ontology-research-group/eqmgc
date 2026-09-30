# Genome quality — consensus-error check

The assemblies were not polished after hifiasm or Flye (Methods §2.4). The marker-based QC (CheckM2,
BUSCO) does not detect the frameshift errors an unpolished long-read consensus can leave, so this test
applies the full-length protein criterion (IDEEL, Watson & Warr 2019): take the best hit of every
predicted protein in a protein reference and count the fraction whose length is at least 90 % of the
hit. Frameshifts truncate proteins and lower that fraction.

## Steps

| step | command | what it does |
|---|---|---|
| 1 | `bash 01_collect_proteomes.sh` | links the existing Bakta protein predictions of the 722 genomes (annotation tree of the project data) |
| 2 | `sbatch 02_diamond_fulllength.sh` | DIAMOND 2.1.16 blastp, sensitive, best hit vs the UniRef90-based protein sequence clusters of Bakta 6.0 |
| 3 | `python3 03_score.py` | per-genome fraction of full-length proteins; summary by quality tier, cultivation track and assembler |

Intermediates in `$WORK_DIR/genome_quality_work/` (proteins, hits), deleted after step 3.

## Outputs

| path | content |
|---|---|
| `fulllength_per_genome.tsv` (here, tracked; also in results) | genome, tier, track, assembler, proteins, with hit, full-length, fractions |
| `results/validation/genome_quality/summary.md` | medians and ranges per group |

## Results

Pending.

# Dereplication

Clusters every catalogue genome at 95 % ANI with dRep and picks one representative per
species cluster. Always runs on the whole catalogue, so a new batch can join an existing
cluster. Run from the repo root.

## Inputs

- `catalogue.tsv` (quality metrics of the passing genomes)
- `inputs.tsv` (genome paths, joined on `genome_id`; the file name of each genome is its dRep name,
  `<genome_id>.fa` for bins and `<genome_id>_assembly.fa` for single-organism assemblies, so the five
  reclassified bins deposited as assemblies (CO-7, Ht-24, Ht-35, NaB-5, NaB-P-2) point to symlinks of that form)

## Commands

```bash
mkdir -p logs/drep
sbatch pipeline/02_dereplication/01_drep.sh     # 32 CPU, 128 GB, ~1 day on 722 genomes
bash   pipeline/02_dereplication/01_drep.sh     # same, without SLURM
```

## Versions

`envs/drep.yml`: dRep 3.6.2 with skani. Settings: secondary ANI 0.95, minimum
completeness 50, maximum contamination 10 (the MQ thresholds). The representative of a
cluster is the genome with the highest dRep score: completeness − 5 × contamination +
0.5 log10 N50 + centrality, with the CheckM2 values of `catalogue.tsv`.

## Outputs

| path | content |
|---|---|
| `results/drep/dereplicated_genomes/` | one FASTA per representative genome |
| `results/drep/data_tables/Cdb.csv` | cluster membership (`secondary_cluster`) |
| `results/drep/data_tables/Wdb.csv` | representative per cluster |
| `results/drep/data_tables/Ndb.csv` | pairwise ANI |

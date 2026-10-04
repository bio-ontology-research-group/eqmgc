# Assembly and binning

Turns basecalled Nanopore reads into the genomes that enter `pipeline/01_genome_qc/`. One
assembler per cultivation track, then binning wherever an assembly holds more than one
organism. Run from the repo root.

These scripts carry the commands and flags used for the published catalogue, parameterised
over the sample. Basecalling was done by the sequencing provider and is not part of this
repository.

## Inputs

- Basecalled, demultiplexed reads per sample, `<sample>.fastq.gz` (deposited at ENA under study PRJEB111735)
- For binning: the assembly to bin, and the same sample's reads

## Commands

```bash
# pure-culture and thermophilic isolates: one organism per sample
bash pipeline/00_assembly_binning/01_assemble_isolate.sh <sample> <reads.fastq.gz> <out_dir>

# selective enrichments: a community, assembled in metagenome mode
bash pipeline/00_assembly_binning/02_assemble_enrichment.sh <sample> <reads.fastq.gz> <out_dir>

# binning: every enrichment assembly, plus any isolate assembly whose CheckM2
# contamination exceeded 10 %
bash pipeline/00_assembly_binning/03_bin_metagenome.sh <sample> <assembly.fasta> <reads.fastq.gz> <out_dir>
```

On a cluster, submit the same script with the same arguments: `mkdir -p logs/assembly`,
then `sbatch <script> <arguments>`. The resource requests in each header are what the
published run used.

## Versions

`envs/assembly.yml`: hifiasm 0.25.0 (`--ont`); Flye 2.9.5 (`--nano-hq --meta`) for the 123
main-stage enrichment assemblies and Flye 2.9.1 for the 23 pilot-stage ones (15 ONT `--nano-hq`,
8 PacBio `--pacbio-hifi`, all `--meta`; from every `flye.log`); MetaBAT2 2.15 (`--unbinned`,
depths from `jgi_summarize_bam_contig_depths` 2.15), minimap2 2.24 (`-ax map-ont`), samtools
1.16.1. The catalogue was assembled with these versions as cluster environment modules; the
environment file is the portable equivalent. The binning versions are named in the surviving
binning logs (February 2026 run) and were the only installed or default module versions during
the 2025 binning runs; no binning log of those runs survives.

## Outputs

| path | content |
|---|---|
| `<out_dir>/<sample>.asm.bp.p_ctg.gfa` | hifiasm primary contigs; converted to FASTA for QC |
| `<out_dir>/assembly.fasta` | Flye metagenome assembly |
| `<out_dir>/depth.txt` | per-contig coverage from the sample's own reads |
| `<out_dir>/bins/bin.*.fa` | MetaBAT2 bins, the MAGs that enter `pipeline/01_genome_qc/` |

Assemblies and bins are listed in `inputs.tsv` with `status=pending` to start quality
assessment.

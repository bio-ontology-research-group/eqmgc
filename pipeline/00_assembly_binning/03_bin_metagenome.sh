#!/bin/bash
#SBATCH --job-name=binning
#SBATCH --output=logs/assembly/binning_%j.out
#SBATCH --error=logs/assembly/binning_%j.err
#SBATCH --cpus-per-task=32
#SBATCH --mem=60G
#SBATCH --time=03:00:00
#
# Bins one assembly into MAGs. Applied to every enrichment assembly, and to any isolate
# or thermophilic assembly whose CheckM2 contamination exceeded 10 % (Methods).
# Coverage comes from mapping the sample's own reads back onto its assembly.
#
# Usage (from the repo root):
#   bash   pipeline/00_assembly_binning/03_bin_metagenome.sh <sample_id> <assembly.fasta> <reads.fastq.gz> <out_dir>
#   sbatch pipeline/00_assembly_binning/03_bin_metagenome.sh <same arguments>   # after mkdir -p logs/assembly
#
# Output: <out_dir>/bins/bin.*.fa, the MAGs that enter pipeline/01_genome_qc.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"

SAMPLE="${1:?usage: bash 03_bin_metagenome.sh <sample_id> <assembly.fasta> <reads.fastq.gz> <out_dir>}"
ASSEMBLY="${2:?assembly}"
READS="${3:?reads}"
OUT="${4:?output directory}"
THREADS="${SLURM_CPUS_PER_TASK:-32}"

mkdir -p "$OUT/bins"

minimap2 -ax map-ont -t "$THREADS" "$ASSEMBLY" "$READS" \
	| samtools sort -@ $(( THREADS / 2 )) -o "$OUT/${SAMPLE}.bam"
samtools index "$OUT/${SAMPLE}.bam"

jgi_summarize_bam_contig_depths --outputDepth "$OUT/depth.txt" "$OUT/${SAMPLE}.bam"

metabat2 -i "$ASSEMBLY" -a "$OUT/depth.txt" -o "$OUT/bins/bin" -t "$THREADS" --unbinned

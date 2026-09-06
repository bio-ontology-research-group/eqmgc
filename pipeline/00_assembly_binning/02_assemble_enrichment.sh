#!/bin/bash
#SBATCH --job-name=metaflye
#SBATCH --output=logs/assembly/metaflye_%j.out
#SBATCH --error=logs/assembly/metaflye_%j.err
#SBATCH --cpus-per-task=32
#SBATCH --mem=100G
#SBATCH --time=03:00:00
#
# Assembles one selective-enrichment culture from its Nanopore reads, in metagenome
# mode: an enrichment is a community, not a single organism.
#
# Usage (from the repo root):
#   bash   pipeline/00_assembly_binning/02_assemble_enrichment.sh <sample_id> <reads.fastq.gz> <out_dir>
#   sbatch pipeline/00_assembly_binning/02_assemble_enrichment.sh <same arguments>   # after mkdir -p logs/assembly
#
# Output: <out_dir>/assembly.fasta, the input to 03_bin_metagenome.sh.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"

SAMPLE="${1:?usage: bash 02_assemble_enrichment.sh <sample_id> <reads.fastq.gz> <out_dir>}"
READS="${2:?reads}"
OUT="${3:?output directory}"
THREADS="${SLURM_CPUS_PER_TASK:-32}"

flye --nano-hq "$READS" \
	--out-dir "$OUT" \
	--threads "$THREADS" \
	--meta

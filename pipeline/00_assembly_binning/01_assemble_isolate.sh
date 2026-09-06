#!/bin/bash
#SBATCH --job-name=hifiasm
#SBATCH --output=logs/assembly/hifiasm_%j.out
#SBATCH --error=logs/assembly/hifiasm_%j.err
#SBATCH --cpus-per-task=32
#SBATCH --mem=700G
#SBATCH --time=5-00:00:00
#
# Assembles one pure-culture or thermophilic isolate from its Nanopore reads.
#
# Usage (from the repo root):
#   bash   pipeline/00_assembly_binning/01_assemble_isolate.sh <sample_id> <reads.fastq.gz> <out_dir>
#   sbatch pipeline/00_assembly_binning/01_assemble_isolate.sh <same arguments>   # after mkdir -p logs/assembly
#
# Output: <out_dir>/<sample_id>.asm.bp.p_ctg.gfa and the other hifiasm products.
# The primary contig GFA is converted to FASTA and becomes the genome that enters
# pipeline/01_genome_qc.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"

SAMPLE="${1:?usage: bash 01_assemble_isolate.sh <sample_id> <reads.fastq.gz> <out_dir>}"
READS="${2:?reads}"
OUT="${3:?output directory}"
THREADS="${SLURM_CPUS_PER_TASK:-32}"

mkdir -p "$OUT"

hifiasm -o "$OUT/${SAMPLE}.asm" \
	--ont \
	-t "$THREADS" \
	"$READS"

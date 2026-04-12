#!/bin/bash
#SBATCH --job-name=ppan_global
#SBATCH --output=logs/ppanggolin_%j.out
#SBATCH --error=logs/ppanggolin_%j.err
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=12:00:00
#SBATCH --partition=batch

# Global pangenome graph using PPanGGOLiN
# Requires Bakta GFF3 annotations (run externally before this step)
# GFF3_TSV: two-column TSV: genome_name <tab> path/to/genome.gff3
#
# Usage: sbatch 09_ppanggolin.sh <gff3_tsv>
# Example: sbatch 09_ppanggolin.sh /path/to/all_genomes_gff3.tsv

if [ -z "$1" ]; then
    echo "ERROR: GFF3 TSV file not provided"
    echo "Usage: sbatch $0 <gff3_tsv>"
    echo "GFF3 TSV format: genome_name<TAB>path/to/genome.gff3"
    exit 1
fi

GFF3_TSV="$1"
# BASE_DIR is set via config.sh — source it before submitting jobs
OUTDIR="${BASE_DIR}/results/pangenome/global"

if [ ! -f "${GFF3_TSV}" ]; then
    echo "ERROR: GFF3 TSV not found: ${GFF3_TSV}"
    exit 1
fi

mkdir -p "${OUTDIR}" "${BASE_DIR}/logs"

echo "========================================"
echo "PPanGGOLiN Global Pangenome"
echo "Input:   ${GFF3_TSV} ($(wc -l < ${GFF3_TSV}) genomes)"
echo "Output:  ${OUTDIR}"
echo "Started: $(date)"
echo "========================================"

source ~/miniconda3/etc/profile.d/conda.sh
conda activate ppanggolin

ppanggolin all \
    --anno "${GFF3_TSV}" \
    --output "${OUTDIR}" \
    --cpu "${SLURM_CPUS_PER_TASK}" \
    --force

ppanggolin draw \
    --pangenome "${OUTDIR}/pangenome.h5" \
    --ucurve \
    --output "${OUTDIR}/figures/" \
    --force

ppanggolin write_pangenome \
    --pangenome "${OUTDIR}/pangenome.h5" \
    --output "${OUTDIR}/flat_files/" \
    --stats --gene_families --partitions \
    --force

ppanggolin info \
    --pangenome "${OUTDIR}/pangenome.h5" \
    --content

echo ""
echo "Done: $(date)"
echo "Results: ${OUTDIR}"

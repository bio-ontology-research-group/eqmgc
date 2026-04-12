#!/usr/bin/env bash
# ============================================================
# EQMGC — User configuration
# Edit this file for your system, then run:
#   bash setup.sh
# This applies your settings to all pipeline scripts.
# ============================================================

# ── Project root ─────────────────────────────────────────────
# Absolute path to the directory containing this file.
BASE_DIR="/path/to/eqmgc"

# ── SLURM ────────────────────────────────────────────────────
PARTITION="batch"

# ── Conda ────────────────────────────────────────────────────
CONDA_BASE="/path/to/miniconda3"

# ── Reference databases ──────────────────────────────────────

# GTDB-Tk release r226 database
# Download: https://gtdb.ecogenomic.org/downloads
# For conda installs, set the GTDBTK_DATA environment variable to this path.
GTDBTK_DB="/path/to/gtdb-tk/release226"

# Kraken2 GTDB r226 database (651 GB — use --memory-mapping, never load into RAM)
# Download: https://benlangmead.github.io/aws-indexes/k2
KRAKEN2_DB="/path/to/kraken2_dbs/gtdb"

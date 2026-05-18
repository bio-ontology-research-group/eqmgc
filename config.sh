#!/usr/bin/env bash
# ============================================================
# RAK-PR — User configuration
# Edit this file for your system, then run:
#   bash setup.sh
# This applies your settings to all pipeline scripts.
# ============================================================

# ── Project root ─────────────────────────────────────────────
# Absolute path to the directory containing this file.
export BASE_DIR="/ibex/scratch/projects/c2014/alelopezv/eqmgc"

# ── Conda ────────────────────────────────────────────────────
export CONDA_BASE="/home/velazqal/miniconda3"

# ── Reference databases ──────────────────────────────────────

# GTDB-Tk release r226 database
# Download: https://gtdb.ecogenomic.org/downloads
export GTDBTK_DB="/ibex/reference/KSL/gtdb-tk/release226"

# Kraken2 GTDB r226 database
# Download: https://benlangmead.github.io/aws-indexes/k2
export KRAKEN2_DB="/ibex/reference/KSL/kraken2/kraken2_dbs/gtdb"

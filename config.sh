#!/usr/bin/env bash
# RAK-PR site configuration. Every script sources this file.
# Edit the database, reads and scratch locations for your site; BASE_DIR needs no editing.

# Repository root = the directory holding this file
export BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

# Conda installation; scripts run: source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate <env>
export CONDA_BASE="${CONDA_BASE:-$HOME/miniconda3}"

# Heavy intermediates of every validation test, as $WORK_DIR/<test>_work/, deleted once the test's tables are
# tracked. Summaries and collected tables go to results/validation/<test>/. Override WORK_DIR to use another
# filesystem (e.g. /ibex/user/$USER) when the project filesystem is short of space.
export WORK_DIR="${WORK_DIR:-$BASE_DIR/results/work}"

# SLURM partition used by the drivers
export PARTITION="${PARTITION:-batch}"

# Java 17+ for the knowledge-graph validation (ROBOT, Apache Jena ShEx)
export JAVA_HOME="${JAVA_HOME:-/sw/rl9c/java/19.0.1/rl9_binary/jdk-19.0.1}"

# GTDB-Tk release 226 database — https://gtdb.ecogenomic.org/downloads
export GTDBTK_DB="/ibex/reference/KSL/gtdb-tk/release226"

# Kraken2 GTDB r226 database — https://benlangmead.github.io/aws-indexes/k2
export KRAKEN2_DB="/ibex/reference/KSL/kraken2/kraken2_dbs/gtdb"

# Soil metagenome reads for validation/kraken2: <ID>_R1.fastq.gz and <ID>_R2.fastq.gz,
# IDs in validation/kraken2/libraries_554.txt (ENA deposit pending)
export READS_DIR="/ibex/scratch/projects/c2014/EmptyQuarter_Data/soil/wgs_assemblies/processed_reads"

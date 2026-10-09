#!/bin/bash
#SBATCH --job-name=build_kr2_eq
#SBATCH --output=logs/kraken2/kraken2_build_%j.out
#SBATCH --error=logs/kraken2/kraken2_build_%j.err
#SBATCH --cpus-per-task=32
#SBATCH --mem=128G
#SBATCH --time=12:00:00

# Build a custom Kraken2 database from Empty Quarter dereplicated genomes
# using GTDB taxonomy from the reference GTDB Kraken2 DB.
#
# Each genome is mapped to its correct GTDB taxid based on GTDB-Tk annotations:
#   - Known species  → uses existing GTDB taxid
#   - Novel species  → new taxid under the correct genus
#   - Novel genus    → new taxid under the correct family
#
# Requires:
#   - Dereplicated genomes in GENOME_DIR
#   - GTDB-Tk taxonomy in TAXONOMY_TSV (catalogue.tsv: genome_id column 1, gtdb_taxonomy column located by header)
#
# Downstream: 03_kraken2_eq.sh
#
# Usage: sbatch validation/kraken2/02_build_eq_db.sh

source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kraken2

THREADS="${SLURM_CPUS_PER_TASK:-32}"

GENOME_DIR="${BASE_DIR}/results/drep/dereplicated_genomes"
GTDB_REF_DB="${KRAKEN2_DB}"
DB_DIR="${BASE_DIR}/results/validation/kraken2/custom_db"
TAXONOMY_TSV="${BASE_DIR}/catalogue.tsv"
TAX_COL=$(head -1 "${TAXONOMY_TSV}" | tr '\t' '\n' | grep -n -x gtdb_taxonomy | cut -d: -f1)

mkdir -p ${DB_DIR}/taxonomy ${DB_DIR}/library ${BASE_DIR}/logs/kraken2

# ── Verify genomes exist ─────────────────────────────────────────────────────
GENOMES=$(ls ${GENOME_DIR}/*.fa ${GENOME_DIR}/*.fasta ${GENOME_DIR}/*.fna 2>/dev/null)
N_GENOMES=$(echo "${GENOMES}" | grep -c .)

if [ "${N_GENOMES}" -eq 0 ]; then
    echo "ERROR: No genomes found in ${GENOME_DIR}"
    exit 1
fi
echo "Found ${N_GENOMES} genomes to add to custom DB"

# ── Step 1: Copy GTDB taxonomy from reference DB ─────────────────────────────
echo "=== Copying GTDB taxonomy ==="
cp ${GTDB_REF_DB}/names.dmp ${DB_DIR}/taxonomy/names.dmp
cp ${GTDB_REF_DB}/nodes.dmp ${DB_DIR}/taxonomy/nodes.dmp

# Build lookup: species/genus name → taxid from the GTDB reference DB
# names.dmp format: taxid\t|\tname\t|\t-\t|\tscientific name\t|
awk -F'\t' '{gsub(/^ +| +$/, "", $1); gsub(/^ +| +$/, "", $3); print $3"\t"$1}' \
    ${DB_DIR}/taxonomy/names.dmp > ${DB_DIR}/name_to_taxid.tsv

# Get max existing taxid so new ones don't collide
MAX_TAXID=$(awk -F'\t' '{gsub(/^ +| +$/, "", $1); if ($1+0 > max) max=$1+0} END {print max}' \
    ${DB_DIR}/taxonomy/names.dmp)
echo "Max existing GTDB taxid: ${MAX_TAXID}"

# ── Step 2: Map genomes to GTDB taxids ───────────────────────────────────────
echo "=== Mapping genomes to GTDB taxids ==="

TAXID_MAP="${DB_DIR}/genome_taxid_map.tsv"
PREPARED_DIR="${DB_DIR}/prepared_genomes"
mkdir -p ${PREPARED_DIR}

TAXID_COUNTER=$((MAX_TAXID + 1))

echo -e "genome\ttaxid\tspecies_name\tmatch_type" > ${TAXID_MAP}

for GENOME in ${GENOMES}; do
    GNAME=$(basename ${GENOME} | sed 's/\.\(fa\|fasta\|fna\)$//' | sed 's/_assembly$//')

    # Look up GTDB taxonomy in catalogue.tsv (column 1 = genome_id; the gtdb_taxonomy column is found by header)
    GTDB_TAX=$(awk -F'\t' -v name="${GNAME}" -v col="${TAX_COL}" '$1 == name {print $col}' ${TAXONOMY_TSV})

    if [ -z "${GTDB_TAX}" ] || [ "${GTDB_TAX}" = "Unclassified" ] || [ "${GTDB_TAX}" = "Unclassified Bacteria" ]; then
        echo "SKIP: ${GNAME} — no GTDB taxonomy, skipping"
        continue
    fi

    # Parse GTDB taxonomy string
    # Format: d__X;p__X;c__X;o__X;f__X;g__X;s__X
    SPECIES=$(echo "${GTDB_TAX}" | grep -oP 's__\K[^;]*')
    GENUS=$(echo "${GTDB_TAX}" | grep -oP 'g__\K[^;]*')
    FAMILY=$(echo "${GTDB_TAX}" | grep -oP 'f__\K[^;]*')

    MATCH_TYPE=""
    TAXID=""

    if [ -n "${SPECIES}" ]; then
        # Known species — look up taxid
        TAXID=$(awk -F'\t' -v sp="${SPECIES}" '$1 == sp {print $2; exit}' ${DB_DIR}/name_to_taxid.tsv)
        if [ -n "${TAXID}" ]; then
            MATCH_TYPE="species_exact"
        fi
    fi

    if [ -z "${TAXID}" ] && [ -n "${GENUS}" ]; then
        # Novel species under known genus — create new taxid
        GENUS_TAXID=$(awk -F'\t' -v g="${GENUS}" '$1 == g {print $2; exit}' ${DB_DIR}/name_to_taxid.tsv)
        if [ -n "${GENUS_TAXID}" ]; then
            TAXID=${TAXID_COUNTER}
            SPECIES_NAME="${GENUS} sp_EQ_${GNAME}"
            # Add new species node to taxonomy
            echo -e "${TAXID}\t|\t${SPECIES_NAME}\t|\t-\t|\tscientific name\t|" >> ${DB_DIR}/taxonomy/names.dmp
            echo -e "${TAXID}\t|\t${GENUS_TAXID}\t|\tspecies\t|\t-\t|" >> ${DB_DIR}/taxonomy/nodes.dmp
            TAXID_COUNTER=$((TAXID_COUNTER + 1))
            MATCH_TYPE="novel_species_under_genus"
        fi
    fi

    if [ -z "${TAXID}" ] && [ -n "${FAMILY}" ]; then
        # Novel genus under known family — create genus + species taxids
        FAMILY_TAXID=$(awk -F'\t' -v f="${FAMILY}" '$1 == f {print $2; exit}' ${DB_DIR}/name_to_taxid.tsv)
        if [ -n "${FAMILY_TAXID}" ]; then
            # Create genus
            GENUS_TAXID=${TAXID_COUNTER}
            GENUS_NAME="${GENUS:-EQ_genus_${GNAME}}"
            echo -e "${GENUS_TAXID}\t|\t${GENUS_NAME}\t|\t-\t|\tscientific name\t|" >> ${DB_DIR}/taxonomy/names.dmp
            echo -e "${GENUS_TAXID}\t|\t${FAMILY_TAXID}\t|\tgenus\t|\t-\t|" >> ${DB_DIR}/taxonomy/nodes.dmp
            TAXID_COUNTER=$((TAXID_COUNTER + 1))

            # Create species
            TAXID=${TAXID_COUNTER}
            SPECIES_NAME="${GENUS_NAME} sp_EQ_${GNAME}"
            echo -e "${TAXID}\t|\t${SPECIES_NAME}\t|\t-\t|\tscientific name\t|" >> ${DB_DIR}/taxonomy/names.dmp
            echo -e "${TAXID}\t|\t${GENUS_TAXID}\t|\tspecies\t|\t-\t|" >> ${DB_DIR}/taxonomy/nodes.dmp
            TAXID_COUNTER=$((TAXID_COUNTER + 1))
            MATCH_TYPE="novel_genus_under_family"
        fi
    fi

    if [ -z "${TAXID}" ]; then
        echo "WARN: ${GNAME} — could not resolve taxonomy: ${GTDB_TAX}"
        continue
    fi

    # Prepend kraken:taxid to all sequence headers
    sed "s/^>/>kraken:taxid|${TAXID}|/" ${GENOME} > ${PREPARED_DIR}/${GNAME}.fa
    echo -e "${GNAME}\t${TAXID}\t${SPECIES:-${SPECIES_NAME}}\t${MATCH_TYPE}" >> ${TAXID_MAP}
    echo "  ${GNAME} → taxid ${TAXID} (${MATCH_TYPE}): ${SPECIES:-${SPECIES_NAME}}"

done

N_MAPPED=$(tail -n +2 ${TAXID_MAP} | wc -l)
echo "Mapped ${N_MAPPED}/${N_GENOMES} genomes to GTDB taxids"
echo "New taxids created: $((TAXID_COUNTER - MAX_TAXID - 1))"

if [ "${N_MAPPED}" -eq 0 ]; then
    echo "ERROR: No genomes could be mapped to GTDB taxonomy"
    exit 1
fi

# ── Step 3: Add genomes to Kraken2 library ───────────────────────────────────
echo "=== Adding genomes to library ==="
for FA in ${PREPARED_DIR}/*.fa; do
    kraken2-build --add-to-library ${FA} --db ${DB_DIR}
done

# ── Step 4: Build Kraken2 database ───────────────────────────────────────────
echo "=== Building Kraken2 database ==="
kraken2-build --build \
    --db ${DB_DIR} \
    --threads ${THREADS}

# ── Step 5: Clean up intermediate files ──────────────────────────────────────
echo "=== Cleaning up ==="
rm -rf ${PREPARED_DIR}
rm -f ${DB_DIR}/name_to_taxid.tsv
# NOTE: kraken2-build --clean is intentionally omitted to preserve taxonomy/
#       nodes.dmp and names.dmp for downstream per-read merge analysis.

echo "Custom Kraken2 DB build complete: ${DB_DIR}"
ls -lh ${DB_DIR}/*.k2d 2>/dev/null
echo "Genome-to-taxid mapping: ${TAXID_MAP}"
cat ${TAXID_MAP}

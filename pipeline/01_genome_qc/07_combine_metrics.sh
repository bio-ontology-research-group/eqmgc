#!/bin/bash
# Combine CheckM2, GTDB-Tk, BUSCO, rRNA, and tRNA results
# Quality tiers (MIMAG, completeness required under both CheckM2 and BUSCO):
#   HQ : completeness >=90%, contamination <=5%, all 3 rRNAs present, tRNAs for >=18 of the 20 standard amino acids
#   MQ : completeness >=50%, contamination <=10% (includes HQ-threshold genomes missing an rRNA or the tRNA criterion)
#   LQ : everything else
#
# Usage: bash 07_combine_metrics.sh <genome_id> <batch_dir>

if [ -z "$1" ] || [ -z "$2" ]; then
    echo "ERROR: Missing arguments"
    echo "Usage: bash $0 <genome_id> <batch_dir>"
    exit 1
fi

GENOME_ID="$1"
BATCH_DIR="$2"
source "${BASE_DIR:-.}/config.sh"
QC_DIR="${BASE_DIR}/results/qc/${GENOME_ID}"

CHECKM2_REPORT="${BATCH_DIR}/checkm2/quality_report.tsv"
GTDBTK_BAC="${BATCH_DIR}/gtdbtk/gtdbtk.bac120.summary.tsv"
GTDBTK_ARC="${BATCH_DIR}/gtdbtk/gtdbtk.ar53.summary.tsv"
BUSCO_DIR="${QC_DIR}/busco"
RRNA_DIR="${QC_DIR}/rrna"
TRNA_DIR="${QC_DIR}/trna"
COMBINED_REPORT="${QC_DIR}/combined_quality_report.tsv"

echo "========================================"
echo "Combining quality metrics"
echo "Genome:    ${GENOME_ID}"
echo "Batch dir: ${BATCH_DIR}"
echo "========================================"

if [ ! -f "${CHECKM2_REPORT}" ]; then
    echo "ERROR: CheckM2 report not found: ${CHECKM2_REPORT}"
    exit 1
fi
if [ ! -f "${GTDBTK_BAC}" ] && [ ! -f "${GTDBTK_ARC}" ]; then
    echo "ERROR: No GTDB-Tk results found in ${BATCH_DIR}/gtdbtk/"
    exit 1
fi

export GENOME_ID CHECKM2_REPORT BUSCO_DIR GTDBTK_BAC GTDBTK_ARC RRNA_DIR TRNA_DIR COMBINED_REPORT

python3 << 'EOF'
import pandas as pd
import os, glob, re

genome_id      = os.environ['GENOME_ID']
checkm2_file   = os.environ['CHECKM2_REPORT']
busco_dir      = os.environ['BUSCO_DIR']
gtdbtk_bac     = os.environ['GTDBTK_BAC']
gtdbtk_arc     = os.environ['GTDBTK_ARC']
rrna_dir       = os.environ['RRNA_DIR']
trna_dir       = os.environ['TRNA_DIR']
output_file    = os.environ['COMBINED_REPORT']

os.makedirs(os.path.dirname(output_file), exist_ok=True)

# ── CheckM2 — filter to this genome ──────────────────────────────────────────
checkm2_df = pd.read_csv(checkm2_file, sep='\t')
checkm2_df['key'] = checkm2_df['Name'].str.replace('_assembly', '', regex=False)
checkm2_df = checkm2_df[checkm2_df['key'] == genome_id]

if checkm2_df.empty:
    print(f"ERROR: {genome_id} not found in CheckM2 report")
    import sys; sys.exit(1)

# ── BUSCO ─────────────────────────────────────────────────────────────────────
busco_records = []
for f in glob.glob(f"{busco_dir}/*_busco/short_summary.*.txt"):
    name = re.sub(r'_busco$', '', os.path.basename(os.path.dirname(f)))
    complete = dup = None
    with open(f) as fh:
        for line in fh:
            m = re.search(r'C:([\d.]+)%\[S:[\d.]+%,D:([\d.]+)%\]', line)
            if m:
                complete, dup = float(m.group(1)), float(m.group(2))
    if complete is not None:
        busco_records.append({'key': name.replace('_assembly',''), 'busco_complete': complete, 'busco_duplicated': dup})
busco_df = pd.DataFrame(busco_records) if busco_records else pd.DataFrame(columns=['key','busco_complete','busco_duplicated'])

# ── GTDB-Tk — filter to this genome ──────────────────────────────────────────
gtdb_frames = []
for f in [gtdbtk_bac, gtdbtk_arc]:
    if os.path.exists(f):
        tmp = pd.read_csv(f, sep='\t')[['user_genome','classification']]
        gtdb_frames.append(tmp)
taxonomy_df = pd.concat(gtdb_frames).rename(columns={'user_genome':'key','classification':'gtdb_taxonomy'})
taxonomy_df['key'] = taxonomy_df['key'].str.replace('_assembly','', regex=False)
taxonomy_df = taxonomy_df[taxonomy_df['key'] == genome_id]

# ── rRNA ──────────────────────────────────────────────────────────────────────
def parse_rrna(gff_path):
    r = {'has_16S': 0, 'has_23S': 0, 'has_5S': 0}
    if not os.path.exists(gff_path):
        return r
    with open(gff_path) as f:
        for line in f:
            if 'Name=16S_rRNA' in line: r['has_16S'] = 1
            if 'Name=23S_rRNA' in line: r['has_23S'] = 1
            if 'Name=5S_rRNA'  in line: r['has_5S']  = 1
    return r

# ── tRNA ──────────────────────────────────────────────────────────────────────
STANDARD_AA = {'Ala','Arg','Asn','Asp','Cys','Gln','Glu','Gly','His','Ile','Leu','Lys',
               'Met','Phe','Pro','Ser','Thr','Trp','Tyr','Val'}
AA_FOLD = {'fMet': 'Met', 'Ile2': 'Ile'}   # initiator Met and Ile2 (CAT-decoding) count for their amino acid

def count_trnas(trna_path):
    """Return (tRNA gene count, number of distinct standard amino acids with a tRNA).
    tRNAscan-SE table: 3 header lines; column 5 = isotype. Undet/Sup/Sec are ignored."""
    if not os.path.exists(trna_path):
        return 0, 0
    with open(trna_path) as f:
        lines = f.readlines()
    genes, aa = 0, set()
    for l in lines[3:]:
        cols = l.split()
        if len(cols) < 5:
            continue
        genes += 1
        iso = AA_FOLD.get(cols[4], cols[4])
        if iso in STANDARD_AA:
            aa.add(iso)
    return genes, len(aa)

rrna = parse_rrna(os.path.join(rrna_dir, f"{genome_id}_rrna.gff"))
n_trna, n_trna_aa = count_trnas(os.path.join(trna_dir, f"{genome_id}_trna.txt"))
rrna_df = pd.DataFrame([{'key': genome_id, **rrna, 'n_trnas': n_trna, 'n_trna_aa': n_trna_aa}])

# ── Merge ─────────────────────────────────────────────────────────────────────
df = checkm2_df[['key','Completeness','Contamination']].merge(
    taxonomy_df, on='key', how='left'
).merge(busco_df, on='key', how='left'
).merge(rrna_df,  on='key', how='left'
).rename(columns={
    'key':           'genome',
    'Completeness':  'checkm2_completeness',
    'Contamination': 'checkm2_contamination',
})

# ── MIMAG quality tier ────────────────────────────────────────────────────────
def assign_quality(r):
    c, x = r['checkm2_completeness'], r['checkm2_contamination']
    bc = r['busco_complete'] if pd.notna(r['busco_complete']) else 0
    if c >= 90 and x <= 5 and bc >= 90:
        rrna_ok = r['has_16S'] == 1 and r['has_23S'] == 1 and r['has_5S'] == 1
        trna_ok = r['n_trna_aa'] >= 18   # MIMAG: tRNAs for at least 18 of the 20 standard amino acids
        return 'HQ' if (rrna_ok and trna_ok) else 'MQ'
    elif c >= 50 and x <= 10 and bc >= 50:
        return 'MQ'
    return 'LQ'

df['quality_tier'] = df.apply(assign_quality, axis=1)
df['sample_id'] = genome_id

cols = ['genome','sample_id','checkm2_completeness','checkm2_contamination',
        'busco_complete','busco_duplicated','gtdb_taxonomy',
        'has_16S','has_23S','has_5S','n_trnas','n_trna_aa','quality_tier']
df[cols].to_csv(output_file, sep='\t', index=False)

tier = df['quality_tier'].iloc[0]
comp = df['checkm2_completeness'].iloc[0]
cont = df['checkm2_contamination'].iloc[0]
print(f"\n{genome_id}: {tier}  (completeness={comp:.1f}%, contamination={cont:.2f}%)")
print(f"Results: {output_file}")
EOF

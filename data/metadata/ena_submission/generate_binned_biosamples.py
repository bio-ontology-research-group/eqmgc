#!/usr/bin/env python3
"""
Record of the completed ENA submission (543 binned BioSamples registered 2026-05-12).
Not part of the reusable pipeline.

Generate ERC000050 binned metagenome BioSample spreadsheet for 548 bins.

Output: binned_biosamples.tsv — ready for Webin Portal sample registration.

Assembly quality is derived from actual FASTA contig count + rRNA/tRNA data:
  1 contig                                  → "Single contiguous sequence..."
  multi-contig + 16S + 23S + 5S + ≥18 tRNA → "Multiple fragments... 23S 16S 5S..."
  otherwise                                 → "Many fragments with little to no review..."
"""
import csv
import os
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from pipeline.utils.gtdb_to_ncbi_organism import GtdbToNcbi

# ── Paths ─────────────────────────────────────────────────────────────────────
ENA_DIR   = str(REPO / "data/metadata/ena_submission")
MAGS_TSV     = os.path.join(ENA_DIR, "mags.tsv")
CULTURES_TSV = os.path.join(ENA_DIR, "cultures_ena.tsv")
BAC120       = str(REPO / "resources/gtdb_mappings/bac120_metadata.tsv")
OUT_TSV   = os.path.join(ENA_DIR, "binned_biosamples.tsv")

# ── Constants ─────────────────────────────────────────────────────────────────
STUDY      = "PRJEB111735"
PROJECT    = "Empty Quarter Microbial Genome Catalogue"
CHECKM_SW  = "CheckM2 1.0.2"
BINNING_SW = "MetaBat2"
TAX_MARKER = "GTDB-Tk 2.6.1, GTDB r226"
COUNTRY    = "Saudi Arabia"
FALLBACK_TAXID  = "1869227"
FALLBACK_SCINAME = "bacterium"

# ERC000050 assembly quality permitted values
AQ_SINGLE = ("Single contiguous sequence without gaps or ambiguities with a "
             "consensus error rate equivalent to Q50 or better")
AQ_HQ     = ("Multiple fragments where gaps span repetitive regions. Presence of "
             "the 23S, 16S, and 5S rRNA genes and at least 18 tRNAs")
AQ_MQ     = ("Many fragments with little to no review of assembly other than "
             "reporting of standard assembly statistics")

# isolation_source keyword → (metagenome taxid, metagenome scientific name)
ISO_TO_METAGENOME = {
    "soil":        ("410658",  "soil metagenome"),
    "sediment":    ("749907",  "sediment metagenome"),
    "biofilm":     ("718308",  "biofilm metagenome"),
    "water":       ("1169740", "aquatic metagenome"),
    "rhizosphere": ("410658",  "soil metagenome"),
}

# GTDB novel genus → NCBI genus (same as generate_taxon_registration.py)
GTDB_TO_NCBI_GENUS = {
    "Bacillus_AB": "Bacillus", "Bacillus_AZ": "Mesobacillus",
    "Bacillus_A":  "Bacillus",
    "Paenibacillus_AE": "Paenibacillus", "Paenibacillus_B": "Paenibacillus",
    "Sediminibacillus_A": "Sediminibacillus",
    "Arthrobacter_D": "Arthrobacter",
    "Pseudomonas_E": "Pseudomonas",
    "Pararheinheimera": "Rheinheimera",
    "Modicisalibacter": "Modicisalibacter",
    "Domibacillus": "Domibacillus",
    "Vreelandella": "Vreelandella",
    "Rossellomorea": "Rossellomorea",
    "Pontibacter": "Pontibacter",
    "Brevibacillus": "Brevibacillus",
    "Idiomarina": "Idiomarina",
    "Rheinheimera": "Rheinheimera",
    "Ectobacillus": "Ectobacillus",
    "Metabacillus": "Metabacillus",
    "Allorhizobium": "Allorhizobium",
    "Prescottella": "Rhodococcus (subgen. Prescottella)",   # NCBI keeps Prescottella as a subgenus
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def count_contigs(fasta_path):
    n = 0
    with open(fasta_path) as f:
        for line in f:
            if line.startswith('>'):
                n += 1
    return n


def assembly_quality(n_contigs, has_16S, has_23S, has_5S, n_trnas):
    if n_contigs == 1:
        return AQ_SINGLE
    if has_16S == '1' and has_23S == '1' and has_5S == '1' and int(n_trnas) >= 18:
        return AQ_HQ
    return AQ_MQ


def parse_lat_lon(lat_lon_str):
    """'20.539777 N 51.946106 E' → ('20.539777', '51.946106')"""
    m = re.match(r'([\d.]+)\s*([NS])\s+([\d.]+)\s*([EW])', lat_lon_str.strip())
    if not m:
        return '', ''
    lat = m.group(1) if m.group(2) == 'N' else '-' + m.group(1)
    lon = m.group(3) if m.group(4) == 'E' else '-' + m.group(3)
    return lat, lon


def gtdb_species(taxonomy):
    m = re.search(r';s__([^;]*)$', taxonomy)
    return m.group(1).strip() if m else ''


def gtdb_genus(taxonomy):
    m = re.search(r';g__([^;]+)', taxonomy)
    return m.group(1) if m else ''


def iso_to_metagenome(iso_src):
    iso_lower = iso_src.lower()
    for kw, val in ISO_TO_METAGENOME.items():
        if kw in iso_lower:
            return val
    return ("410658", "soil metagenome")  # default fallback


print("Loading bac120_metadata...")
gtdb_converter = GtdbToNcbi(BAC120, genus_map=GTDB_TO_NCBI_GENUS)


def get_taxon(taxonomy):
    return gtdb_converter.resolve(taxonomy)


# ── Build ERS → ENVO mapping from env_samples_ena.tsv (sequential ERS assignment)
ENV_TSV   = os.path.join(ENA_DIR, "env_samples_ena.tsv")
BASE_ERS  = 29723896
with open(ENV_TSV) as f:
    env_lines = f.readlines()
env_headers = env_lines[1].strip().split('\t')
env_envo = {}
for i, line in enumerate(env_lines[3:]):
    if not line.strip():
        continue
    row = dict(zip(env_headers, line.strip().split('\t')))
    ers = f'ERS{BASE_ERS + i}'
    env_envo[ers] = {
        'broad': row['broad-scale environmental context'],
        'local': row['local environmental context'],
        'medium': row['environmental medium'],
    }
print(f"Loaded ENVO terms for {len(env_envo)} environmental samples")

# ── Load culture metadata (isolation_source, lat_lon, collection_date, metagenomic source)
culture_meta = {}  # sample_alias → dict

with open(CULTURES_TSV) as f:
    lines = f.readlines()
headers = lines[1].strip().split('\t')
for line in lines[3:]:
    if not line.strip():
        continue
    row = dict(zip(headers, line.strip().split('\t')))
    alias = row.get('sample_alias', '').strip()
    if not alias:
        continue
    lat, lon = parse_lat_lon(row.get('lat_lon', ''))
    if row.get('batch') == 'enrichment':
        meta_taxid   = row.get('tax_id', '').strip()
        meta_sciname = row.get('scientific_name', '').strip()
    else:
        meta_taxid, meta_sciname = iso_to_metagenome(row.get('isolation_source', ''))
    env_ers = row.get('sample_derived_from', '').strip()
    envo    = env_envo.get(env_ers, {})
    culture_meta[alias] = {
        'isolation_source': row.get('isolation_source', ''),
        'collection_date':  row.get('collection date', ''),
        'lat': lat,
        'lon': lon,
        'meta_taxid':   meta_taxid,
        'meta_sciname': meta_sciname,
        'broad': envo.get('broad', ''),
        'local': envo.get('local', ''),
        'medium': envo.get('medium', ''),
    }

print(f"Loaded metadata for {len(culture_meta)} cultures")


# ── ERC000050 column order (matches checklist template) ───────────────────────
COLS = [
    'tax_id', 'scientific_name', 'sample_alias', 'sample_title',
    'sample_description', 'metagenomic source', 'sample derived from',
    'project name', 'completeness score', 'completeness software',
    'contamination score', 'binning software', 'assembly quality',
    'binning parameters', 'taxonomic identity marker', 'isolation_source',
    'collection date', 'geographic location (latitude)',
    'geographic location (longitude)', 'broad-scale environmental context',
    'local environmental context', 'environmental medium',
    'geographic location (country and/or sea)', 'assembly software',
]

# ── Generate rows ─────────────────────────────────────────────────────────────
mags = list(csv.DictReader(open(MAGS_TSV), delimiter='\t'))
rows = []
quality_counts = Counter()

for r in mags:
    gid     = r['genome_id']
    sample  = r['sample_alias']
    ers     = r['SAMPLE']
    fasta   = r['fasta_path']
    program = r['PROGRAM']
    gtdb    = r['gtdb_taxonomy']

    tax_id, sci_name = get_taxon(gtdb)

    n_contigs = count_contigs(fasta)
    aq = assembly_quality(n_contigs, r['has_16S'], r['has_23S'], r['has_5S'], r['n_trnas'])
    quality_counts[aq[:20]] += 1

    meta  = culture_meta.get(sample, {})
    meta_taxid   = meta.get('meta_taxid', '410658')
    meta_sciname = meta.get('meta_sciname', 'soil metagenome')

    rows.append({
        'tax_id':          tax_id,
        'scientific_name': sci_name,
        'sample_alias':    gid,
        'sample_title':    f"Binned metagenome {gid}",
        'sample_description': (
            f"This sample represents a metagenomic bin from the metagenomic sample {ers}. "
            f"GTDB-Tk r226: {gtdb_species(gtdb) or gtdb_genus(gtdb) or 'unclassified'}."
        ),
        'metagenomic source': meta_sciname,
        'sample derived from': ers,
        'project name':    PROJECT,
        'completeness score':    r['checkm2_completeness'],
        'completeness software': CHECKM_SW,
        'contamination score':   r['checkm2_contamination'],
        'binning software':      BINNING_SW,
        'assembly quality':      aq,
        'binning parameters':    'default parameters',
        'taxonomic identity marker': TAX_MARKER,
        'isolation_source':      meta.get('isolation_source', ''),
        'collection date':       meta.get('collection_date', ''),
        'geographic location (latitude)':  meta.get('lat', ''),
        'geographic location (longitude)': meta.get('lon', ''),
        'broad-scale environmental context': meta.get('broad', ''),
        'local environmental context':       meta.get('local', ''),
        'environmental medium':              meta.get('medium', ''),
        'geographic location (country and/or sea)': COUNTRY,
        'assembly software': program,
    })

# ── Write TSV ─────────────────────────────────────────────────────────────────
with open(OUT_TSV, 'w', newline='') as f:
    # Header rows required by ERC000050
    f.write('Checklist\tERC000050:1.6\tENA binned metagenome\n')
    f.write('\t'.join(COLS) + '\n')
    f.write('#units\t\t\t\t\t\t\t\t%\t\t%\t\t\t\t\t\t\tDD\tDD\t\t\t\t\t\n')
    w = csv.DictWriter(f, fieldnames=COLS, delimiter='\t', extrasaction='ignore')
    w.writerows(rows)

print(f"\nWrote {len(rows)} rows to {OUT_TSV}")
print(f"\nAssembly quality breakdown:")
for k, v in quality_counts.items():
    print(f"  {k!r}... : {v}")

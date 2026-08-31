#!/usr/bin/env python3
"""
Record of the completed ENA submission (taxon registration fulfilled 2026-07-07);
site-specific paths are intentional. Not part of the reusable pipeline.

Generate taxon registration spreadsheet for ENA Webin Portal.
Covers 64 clone-or-isolate assemblies needing new NCBI taxon entries.

Output: taxon_registration.tsv  — one row per unique taxon name to register
        biosample_taxon_updates.tsv — one row per assembly: ERS + proposed taxon name
"""
import csv
import re
from collections import defaultdict

# ── GTDB novel genus → NCBI genus mapping (from bac120_metadata.tsv analysis)
GTDB_TO_NCBI_GENUS = {
    "Bacillus_AB":        "Bacillus",
    "Bacillus_AZ":        "Mesobacillus",
    "Paenibacillus_AE":   "Paenibacillus",
    "Sediminibacillus_A": "Sediminibacillus",
    "Arthrobacter_D":     "Arthrobacter",
    "Pseudomonas_E":      "Pseudomonas",
    "Ectobacillus":       "Ectobacillus",
    "Metabacillus":       "Metabacillus",
    "Allorhizobium":      "Allorhizobium",
    "Pararheinheimera":   "Rheinheimera",   # Pararheinheimera not in NCBI; maps to Rheinheimera
    "Modicisalibacter":   "Modicisalibacter",
    "Domibacillus":       "Domibacillus",
    "Vreelandella":       "Vreelandella",
    "Rossellomorea":      "Rossellomorea",
    "Pontibacter":        "Pontibacter",
    "Brevibacillus":      "Brevibacillus",
    "Idiomarina":         "Idiomarina",
    "Rheinheimera":       "Rheinheimera",
}

# GTDB family → NCBI family for no-genus cases (GTDB-specific suffixes stripped)
GTDB_TO_NCBI_FAMILY = {
    "Bacillaceae_B":  "Bacillaceae",
    "Planococcaceae": "Planococcaceae",
}

# 5 enrichment samples already fixed via BioSample MODIFY — exclude
ALREADY_FIXED = {"CO-7", "Ht-24", "Ht-35", "NaB-5", "NaB-P-2"}

# 7 mislabeled Idiomarina Sol25 — need new taxon despite passing validation
MISLABELED = {"MR59-4", "MR59-53", "MR59-74", "MR59-75", "MR59-79", "MR59-93", "sample11"}


def extract_gtdb_genus(taxonomy):
    m = re.search(r';g__([^;]+)', taxonomy)
    return m.group(1) if m else ""


def extract_gtdb_species(taxonomy):
    m = re.search(r';s__([^;]*)$', taxonomy)
    return m.group(1).strip() if m else ""


def extract_gtdb_family(taxonomy):
    m = re.search(r';f__([^;]+)', taxonomy)
    return m.group(1) if m else ""


def get_ncbi_genus(gtdb_genus, gtdb_species):
    """Return best NCBI genus for naming, accounting for GTDB-novel genera."""
    if not gtdb_genus:
        return None
    # Strip sp###### from species to get the genus name
    genus_raw = gtdb_genus
    return GTDB_TO_NCBI_GENUS.get(genus_raw, genus_raw)


def classify_sample(sample_alias, gtdb_genus, gtdb_species):
    """Return (category, reason) for why this sample needs new taxon."""
    if sample_alias in MISLABELED:
        return "mislabeled", "Registered as Idiomarina sp. Sol25 (another lab's strain)"
    if not gtdb_genus:
        return "no_genus", "No GTDB genus assignment — unclassified Bacillota"
    if not gtdb_species:
        return "genus_only", f"GTDB genus-level only: {gtdb_genus}"
    if re.search(r'sp\d{6}', gtdb_species):
        return "sp_cluster", f"GTDB unnamed species cluster: {gtdb_species}"
    return "named_ok", f"Named species: {gtdb_species}"


def propose_taxon_name(sample_alias, gtdb_genus, gtdb_species, category, gtdb_family=""):
    """Generate proposed NCBI taxon name following ENA informal name rules."""
    if not gtdb_genus:
        # No genus: use highest known rank (family) + bacterium + identifier
        ncbi_family = GTDB_TO_NCBI_FAMILY.get(gtdb_family, gtdb_family)
        return f"{ncbi_family} bacterium {sample_alias}"

    ncbi_genus = get_ncbi_genus(gtdb_genus, gtdb_species)
    if not ncbi_genus:
        return f"Bacteria bacterium {sample_alias}"

    return f"{ncbi_genus} sp. {sample_alias}"


# ── Load GTDB taxonomy from all_qc_results.tsv
qc_path = "/ibex/project/c2014/alelopezv/eqmgc/data/all_qc_results.tsv"
qc_taxonomy = {}  # genome_id -> gtdb_taxonomy
with open(qc_path) as f:
    reader = csv.DictReader(f, delimiter='\t')
    for row in reader:
        qc_taxonomy[row['genome_id']] = row['gtdb_taxonomy']

# ── Load isolation_source from BioSample registration files
isolation_source = {}  # sample_alias -> isolation_source string
for fpath in [
    "/ibex/project/c2014/alelopezv/eqmgc/data/metadata/ena_submission/isolates_ena.tsv",
    "/ibex/project/c2014/alelopezv/eqmgc/data/metadata/ena_submission/thermophilic_ena.tsv",
]:
    with open(fpath) as f:
        lines = f.readlines()
    headers = lines[1].strip().split('\t')
    for line in lines[3:]:
        cols = line.strip().split('\t')
        row = dict(zip(headers, cols))
        alias = row.get('sample_alias', '').strip()
        if alias:
            isolation_source[alias] = row.get('isolation_source', '').strip()

# ── Load assemblies.tsv: clone or isolate rows only
assemblies_path = "/ibex/project/c2014/alelopezv/eqmgc/data/metadata/ena_submission/assemblies.tsv"
clone_isolate = []  # list of (sample_alias, ers, gtdb_taxonomy)
with open(assemblies_path) as f:
    reader = csv.DictReader(f, delimiter='\t')
    for row in reader:
        if row['ASSEMBLY_TYPE'] != 'clone or isolate':
            continue
        alias = row['sample_alias']
        ers = row['SAMPLE']
        gtdb = qc_taxonomy.get(alias, "")
        clone_isolate.append((alias, ers, gtdb))

print(f"Total clone or isolate assemblies: {len(clone_isolate)}")

# ── Classify each
needs_registration = []
already_ok = []

for alias, ers, gtdb in clone_isolate:
    if alias in ALREADY_FIXED:
        already_ok.append((alias, ers, "ALREADY FIXED via BioSample MODIFY"))
        continue

    gtdb_genus = extract_gtdb_genus(gtdb)
    gtdb_species = extract_gtdb_species(gtdb)
    gtdb_family = extract_gtdb_family(gtdb)
    category, reason = classify_sample(alias, gtdb_genus, gtdb_species)

    if category == "named_ok":
        already_ok.append((alias, ers, reason))
        continue

    proposed = propose_taxon_name(alias, gtdb_genus, gtdb_species, category, gtdb_family)
    iso_src = isolation_source.get(alias, '')
    needs_registration.append({
        'sample_alias': alias,
        'ERS': ers,
        'gtdb_taxonomy': gtdb,
        'gtdb_genus': gtdb_genus,
        'gtdb_species': gtdb_species,
        'gtdb_family': gtdb_family,
        'isolation_source': iso_src,
        'category': category,
        'reason': reason,
        'proposed_taxon_name': proposed,
    })

print(f"Samples already OK (named species or fixed): {len(already_ok)}")
print(f"Samples needing new taxon registration: {len(needs_registration)}")

# ── Breakdown
from collections import Counter
cats = Counter(r['category'] for r in needs_registration)
print(f"\nBreakdown: {dict(cats)}")

# ── Write biosample_taxon_updates.tsv (one row per assembly)
out_updates = "/ibex/project/c2014/alelopezv/eqmgc/data/metadata/ena_submission/biosample_taxon_updates.tsv"
with open(out_updates, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['sample_alias', 'ERS', 'category', 'gtdb_genus',
                                       'gtdb_species', 'proposed_taxon_name', 'isolation_source', 'reason'],
                       delimiter='\t')
    w.writeheader()
    for r in sorted(needs_registration, key=lambda x: x['category']):
        w.writerow({k: r[k] for k in ['sample_alias', 'ERS', 'category', 'gtdb_genus',
                                        'gtdb_species', 'proposed_taxon_name', 'isolation_source', 'reason']})
print(f"\nWrote: {out_updates}")

# ── Build description per sample
def build_description(r):
    iso = r['isolation_source'] or "Rub' al Khali, Saudi Arabia"
    category  = r['category']
    gtdb_genus   = r['gtdb_genus']
    gtdb_species = r['gtdb_species']
    ncbi_genus   = get_ncbi_genus(gtdb_genus, gtdb_species) if gtdb_genus else None
    ncbi_family  = GTDB_TO_NCBI_FAMILY.get(r['gtdb_family'], r['gtdb_family'])

    if category == 'no_genus':
        # Family known, no genus — show family with qualifier
        gtdb_label = f"{ncbi_family} (no genus placement)"

    elif category in ('sp_cluster', 'mislabeled'):
        # Named sp###### cluster; if GTDB genus maps to a different NCBI genus, note it
        if gtdb_genus and ncbi_genus and gtdb_genus != ncbi_genus:
            gtdb_label = f"{gtdb_species} (NCBI genus: {ncbi_genus})"
        else:
            gtdb_label = gtdb_species  # e.g. "Bacillus sp026790065"

    elif category == 'genus_only':
        if gtdb_genus and ncbi_genus and gtdb_genus != ncbi_genus:
            # GTDB-novel genus (_XX suffix) mapped to a different NCBI genus
            gtdb_label = f"{ncbi_genus} sp. (GTDB: {gtdb_genus})"
        else:
            gtdb_label = f"{gtdb_genus} sp. (no species placement)"

    else:
        gtdb_label = gtdb_species or gtdb_genus or 'unclassified'

    return (f"Pure culture bacterial isolate from {iso}, Saudi Arabia. "
            f"GTDB-Tk r226: {gtdb_label}. "
            f"Empty Quarter Microbial Genome Catalogue (PRJEB111735).")

# ── Write taxon_registration.tsv (unique taxon names — for Webin Portal upload)
# Webin Portal "Register taxonomy" → "Register using spreadsheet" template format:
#   proposed_name | name_type | host | project_id | description
out_reg = "/ibex/project/c2014/alelopezv/eqmgc/data/metadata/ena_submission/taxon_registration.tsv"
with open(out_reg, 'w', newline='') as f:
    w = csv.writer(f, delimiter='\t')
    w.writerow(['proposed_name', 'name_type', 'host', 'project_id', 'description'])
    for r in sorted(needs_registration, key=lambda x: x['proposed_taxon_name']):
        name_type = 'Novel Species'
        w.writerow([
            r['proposed_taxon_name'],
            name_type,
            '',
            'PRJEB111735',
            build_description(r),
        ])
print(f"Wrote: {out_reg}")

# ── Print summary table
print("\n=== SAMPLES NEEDING NEW TAXON ===")
for cat in ['no_genus', 'genus_only', 'sp_cluster', 'mislabeled']:
    group = [r for r in needs_registration if r['category'] == cat]
    if not group:
        continue
    print(f"\n--- {cat.upper()} ({len(group)}) ---")
    for r in sorted(group, key=lambda x: x['sample_alias']):
        print(f"  {r['sample_alias']:<12}  {r['proposed_taxon_name']}")

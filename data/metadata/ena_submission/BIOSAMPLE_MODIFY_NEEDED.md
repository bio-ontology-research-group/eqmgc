# BioSamples requiring ENA XML MODIFY

---

## MODIFY batch 1 — 5 enrichment samples ✅ COMPLETE (2026-05-02)

Five enrichment cultures assembled to a single complete contig (CheckM2 <0.3% contamination, BUSCO >97%) reclassified from `primary metagenome` → `clone or isolate`. BioSample taxons updated from metagenome taxids to species-level taxids. MODIFY submitted and confirmed success="true".

**Manifest changes applied:** `ASSEMBLY_TYPE` changed, `CHROMOSOME_LIST` added.

---

## Samples to update

| ERS accession | sample_alias | Current scientific_name | Current tax_id | New scientific_name | New tax_id |
|---|---|---|---|---|---|
| ERS29724654 | CO-7 | soil metagenome | 410658 | Pseudomonas rhodesiae | 76760 |
| ERS29724672 | Ht-24 | sediment metagenome | 749907 | Bacillus haynesii | 1925021 |
| ERS29724680 | Ht-35 | soil metagenome | 410658 | Halomonas caseinilytica | 438744 |
| ERS29724754 | NaB-5 | biofilm metagenome | 718308 | Cytobacillus firmus | 1399 |
| ERS29724760 | NaB-P-2 | sediment metagenome | 749907 | Pseudomonas rhodesiae | 76760 |

Taxids confirmed via majority vote in `bac120_metadata.tsv` (GTDB r226).

---

## How to modify via ENA

1. Log in to https://www.ebi.ac.uk/ena/submit/webin/
2. Go to **Samples** → find each ERS accession
3. Edit `scientific_name` and `tax_id` fields
4. Submit as MODIFY

Or via XML:
```xml
<SAMPLE_SET>
  <SAMPLE alias="CO-7" accession="ERS29724654">
    <SAMPLE_NAME>
      <TAXON_ID>76760</TAXON_ID>
      <SCIENTIFIC_NAME>Pseudomonas rhodesiae</SCIENTIFIC_NAME>
    </SAMPLE_NAME>
  </SAMPLE>
</SAMPLE_SET>
```
Submit with action `MODIFY` via Webin REST API.

---

## MODIFY batch 2 — 64 clone-or-isolate samples ⏳ WAITING FOR TAXIDS

64 `clone or isolate` assemblies have BioSamples registered with generic pool taxids (e.g. taxid 1409 "Bacillus sp.") or wrong taxa — rejected by Webin-CLI genome validator or scientifically incorrect.

**Step 1 — done:** `taxon_registration.tsv` uploaded to the Webin Portal (Register taxonomy → Register using spreadsheet). Awaiting new taxids from ENA — tracked as RT #868419, open since early May 2026; follow-up may be warranted as the typical 2–3 week SLA has elapsed.

**Step 2 (after taxids received):** MODIFY all 64 BioSamples using `biosample_taxon_updates.tsv` (columns: sample_alias, ERS, proposed_taxon_name, isolation_source). Same XML MODIFY process as batch 1.

**Breakdown of 64:**
- 27 GTDB unnamed species clusters (`sp######`) with generic pool taxids
- 29 genus-only GTDB assignments with generic taxids
- 6 mislabeled as "Idiomarina sp. Sol25" (another lab's strain — passes validation but scientifically wrong)
- 2 no-genus assignments needing family-level names

**Special cases in batch 2:**
- MR59-45: changing genus Bacillus → Mesobacillus (GTDB reclassification; original BioSample used old name)
- MR60-18: changing family Halomonadaceae → Planococcaceae (original BioSample was wrong phylum)

---

## MODIFY batch 2 — reference files

| File | Purpose |
|---|---|
| `taxon_registration.tsv` | Upload to Webin Portal to request 64 new taxids |
| `biosample_taxon_updates.tsv` | ERS accessions + proposed names for XML MODIFY |
| `generate_taxon_registration.py` | Script to regenerate both files if needed |

---

## Excluded from submission

**MR59-59** — isolate culture reclassified to `primary metagenome` due to high contamination.
Not submitted: 1 contig, CheckM2 66.7% contamination, BUSCO 72.4% duplicated (LQ).
BioSample (ERS accession in isolates_ena.tsv) registered as `Bacterium` (1869227) — correct
given mixed/contaminated status. Manifest removed 2025-05-01. No assembly or bin to submit.

---

## Assembly chromosome topology (from Flye assembly_info.txt)

| Assembly | Contig | Topology |
|---|---|---|
| CO-7_assembly | contig_1 | Circular |
| Ht-24_assembly | contig_1 | Circular |
| Ht-35_assembly | contig_1 | Linear |
| NaB-5_assembly | contig_1 | Circular |
| NaB-P-2_assembly | contig_1 | Circular |

# RAK-PR IRI Registry

Namespace: `https://rubalkhali.science/kb/` (prefix `rak:`)  
RAK-PR sub-ranges only; the companion KG's blocks are listed under "TBox ranges".

All individual IRIs follow the companion KG sequential numbering convention.
Each prefix encodes individual type; the 6-digit suffix is assigned sequentially
(sort input by stable key, assign in order, write mapping file for downstream generators).

## Process individuals (RAK_P)

| Sub-range           | Class       | Process type                | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_P500001–500999  | RAK_0001014 | Cultivation process         | 349        |
| RAK_P501001–501999  | RAK_0001012 | ONT sequencing run          | ≤349       |
| RAK_P502001–502999  | RAK_0001013 | PacBio sequencing run       | ≤349       |
| RAK_P503001–503999  | RAK_0001005 | Genome assembly process     | 349        |
| RAK_P504001–504999  | RAK_0001018 | Binning process             | ≤349       |
| RAK_P505001–505999  | RAK_0001006 | QC assessment process       | 722        |
| RAK_P506001–506999  | RAK_0001021 | Taxonomy assignment process | ≤722       |
| RAK_P507001–507999  | RAK_0000309 | DNA extraction process (companion class) | 342 |
| RAK_P508001–508999  | RAK_0000041 | DNA concentration measurement process | 342 |
| RAK_P509001–509999  | RAK_0000024 | Sampling process            | 36         |

Sort key: sample_id (sampling), run_alias (sequencing), ASSEMBLYNAME (assembly/binning), genome_id (QC/taxonomy), extraction_id (DNA extraction).

## Material individuals (RAK_6)

| Sub-range           | Class                          | Material type        | Max needed |
|---------------------|--------------------------------|----------------------|------------|
| RAK_6100001–100999  | RAK_0000020/21/22 or SIO_001050 | Environmental sample | 36         |
| RAK_6200001–200999  | RAK_0001001/002                | Culture sample       | 326        |
| RAK_6300001–300999  | RAK_0000040                    | DNA extract          | 342        |
| RAK_6400001–400999  | obo:NCBITaxon_* (⊑ obo:OBI_0100026) | Organism, one per catalogue genome | 722 |
| RAK_6500001–500999  | obo:MICRO_*                    | Culture medium, one per distinct medium string | 33 |

Sort key: sample_id (env samples), sample_name across all tracks (cultures), extraction_id (DNA extracts), genome_id (organisms), culture_medium string (media).

## Dataset individuals (RAK_7)

| Sub-range           | Class       | Dataset type                | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_7100001–100999  | RAK_0000063 | FASTQ Dataset (companion)   | 349        |
| RAK_7200001–200999  | RAK_0001003 | Isolate/thermophilic genome | 203        |
| RAK_7300001–300999  | RAK_0001017 | Metagenome assembly (draft) | 146        |
| RAK_7400001–400999  | RAK_0001004 | MAG                         | 543        |
| RAK_7500001–500999  | RAK_0001010 | dRep species cluster        | 171        |

Sort key: run_alias (reads), ASSEMBLYNAME (assemblies), genome_id (MAGs), SC id of `results/pangenome/cluster_index.tsv` (clusters; dc:identifier = SC_001..SC_171).

## Measurement value individuals (RAK_4)

| Sub-range           | Class       | Value type                  | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_4100001–100999  | RAK_0001007 | CheckM2 completeness value (subclass of RAK_0001025) | 722 |
| RAK_4101001–101999  | RAK_0001008 | CheckM2 contamination value | 722        |
| RAK_4102001–102999  | RAK_0001009 | BUSCO completeness value    | 722        |
| RAK_4103001–103999  | RAK_0001016 | Coverage value              | ≤349       |
| RAK_4104001–104999  | RAK_0001022 | Taxonomy annotation         | ≤722       |
| RAK_4105001–105999  | PATO_0000033 | DNA concentration quantity | 342        |

Sort key: genome_id (from catalogue.tsv, QC-passing genomes only); extraction_id (DNA concentration).

## Quality individuals (RAK_5) — BFO-realist measurement pattern

Quality individuals are the per-genome × per-tool quality entities in the canonical
4-individual measurement split (bearer / quality / value / process). See
`RAKPR_KG_schema.md` Module 5 and the companion `docs/MEASUREMENT_PATTERN.md`.

| Sub-range           | Class       | Quality type                       | Max needed |
|---------------------|-------------|------------------------------------|------------|
| RAK_5100001–100999  | RAK_0001028 | CheckM2 completeness quality       | 722        |
| RAK_5101001–101999  | RAK_0001030 | Genome contamination quality       | 722        |
| RAK_5102001–102999  | RAK_0001029 | BUSCO completeness quality         | 722        |
| RAK_5103001–103999  | RAK_0000043 | DNA concentration quality (companion class) | 322 |

Sort key: genome_id (catalogue, qualities at RAK_5100001-102999); extraction_id
(DNA concentration qualities at RAK_5103001+). Quality IRIs aligned 1:1 with the
corresponding RAK_4 value IRIs (e.g. `RAK_5100001` is the quality whose value is
`RAK_4100001`; `RAK_5103001` is the quality whose value is `RAK_4105001`).

## Study individuals (RAK_E) — reused from companion range

The `RAK_E` range is owned by the companion KG (umbrella + amplicon study). RAK-PR adds one
entry for its own ENA BioProject; merging the two graphs is consistent because all three
share the same `rak:` namespace.

| IRI         | Class       | Label                                     | ENA accession   |
|-------------|-------------|-------------------------------------------|-----------------|
| RAK_E000010 | sio:SIO_001066 | Rub' al-Khali umbrella project         | PRJEB104209 (companion-asserted) |
| RAK_E000011 | sio:SIO_001066 | Rub' al-Khali 16S amplicon study       | PRJEB106069 (companion-asserted) |
| RAK_E000012 | sio:SIO_001066 | RAK-PR whole-genome sequencing study    | PRJEB111735     |

`RAK_E000012` is emitted by gen 04 and linked via `sio:SIO_000068` (isPartOf) to
`RAK_E000010`. The umbrella individual is referenced by IRI only — its type/label is
asserted by the companion KG, not re-asserted here.

## Software individuals (RAK_S)

| IRI         | Label                       | Used by                       |
|-------------|-----------------------------|-------------------------------|
| RAK_S000001 | Flye 2.9.5                  | RAK_0001005 (main-stage enrichment assemblies, ONT) |
| RAK_S000002 | hifiasm 0.25.0              | RAK_0001005 (isolate and thermophilic assemblies, ONT) |
| RAK_S000003 | MetaBat2 2.15.0             | RAK_0001018 (binning)         |
| RAK_S000004 | CheckM2 1.0.2               | RAK_0001006 (QC)              |
| RAK_S000005 | BUSCO 5.8.3                 | RAK_0001006 (QC)              |
| RAK_S000006 | GTDB-Tk 2.6.1 (GTDB r226)   | RAK_0001021 (taxonomy)        |
| RAK_S000007 | Flye 2.9.1                  | RAK_0001005 (23 pilot-stage enrichment assemblies, ONT and PacBio) |

dRep 3.6.2 ran the species clustering on the 722 catalogue genomes (isolate assemblies + MAGs;
metagenome assemblies are not clustered) but is **not instantiated** in the ABox — clusters
(`RAK_0001010`) are pure grouping entities with `hasMember` + `isRepresentativeOf` only.

## Device and kit individuals (RAK_D) — companion family; RAK-PR block RAK_D000101+

| IRI         | Class       | Label                                          |
|-------------|-------------|------------------------------------------------|
| RAK_D000005 | RAK_0000052 | PowerSoil Pro Kit Instance (companion-owned, referenced only) |
| RAK_D000101 | RAK_0001019 | Nanobind HT CBB Kit Instance                   |
| RAK_D000102 | RAK_0001020 | Monarch HMW DNA Extraction Kit Instance        |
| RAK_D000103 | RAK_0001024 | Promega Wizard HMW DNA Extraction Kit Instance |
| RAK_D000104 | RAK_0001023 | Qubit Fluorometer Instance                     |

Extraction processes link to the kit individual via `RAK_2000014`; concentration measurement
processes link to the Qubit via `sio:SIO_000132`.

## TBox ranges

| Range                    | Content                       |
|--------------------------|-------------------------------|
| RAK_0001000–RAK_0001099  | RAK-PR-specific classes        |
| RAK_2000200–RAK_2000299  | RAK-PR-specific properties     |

Retired: `RAK_0001026` (DNA extraction process), replaced on 2026-10-18 by the companion class `RAK_0000309`; not to be reassigned.

Companion KG (TBox v3.0.1, live 2026-10-06): classes RAK_0000001–RAK_0000591 (with gaps; QC ladder at
RAK_0000200–0000224, XRF at 0000100–0000191 and 0000500–0000591, controls staged at 0000300–0000323),
taxonomy classes RAK_0010001+, properties RAK_2000001–RAK_2000098. Individual blocks never overlap RAK-PR's
(companion values/qualities/processes sit below RAK_4100001 / RAK_5100001 / RAK_P500001).
`kg/validation/merge_gate.sh` re-checks both RAK-PR blocks against the live companion TBox.

## Cross-generator mapping files

Written to `kg/output/maps/`; each generator reads the maps produced by its predecessor.

| File                     | Written by | Read by | Columns                        |
|--------------------------|------------|---------|--------------------------------|
| `env_sample_map.tsv`     | gen 02     | gen 03  | sample_id, ena_accession, iri  |
| `culture_sample_map.tsv` | gen 03     | gen 04  | sample_name, iri               |
| `dna_extract_map.tsv`    | gen 06     | gen 04  | run_alias, extract_iri         |
| `genome_map.tsv`         | gen 04     | gen 05  | genome_id, iri                 |

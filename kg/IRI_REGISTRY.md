# EQMGC IRI Registry

Namespace: `https://rubalkhali.science/kb/` (prefix `rak:`)  
Companion paper occupies ranges not listed here. EQMGC-specific sub-ranges only.

All individual IRIs follow the companion KG sequential numbering convention.
Each prefix encodes individual type; the 6-digit suffix is assigned sequentially
(sort input by stable key, assign in order, write mapping file for downstream generators).

## Process individuals (RAK_P)

| Sub-range           | Class       | Process type                | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_P500001–500999  | RAK_0000214 | Cultivation process         | 349        |
| RAK_P501001–501999  | RAK_0000212 | ONT sequencing run          | ≤349       |
| RAK_P502001–502999  | RAK_0000213 | PacBio sequencing run       | ≤349       |
| RAK_P503001–503999  | RAK_0000205 | Genome assembly process     | 349        |
| RAK_P504001–504999  | RAK_0000218 | Binning process             | ≤349       |
| RAK_P505001–505999  | RAK_0000206 | QC assessment process       | 722        |
| RAK_P506001–506999  | RAK_0000221 | Taxonomy assignment process | ≤722       |
| RAK_P507001–507999  | SIO_000994  | DNA extraction process      | 342        |
| RAK_P508001–508999  | RAK_0000041 | DNA concentration measurement process | 342 |

Sort key: run_alias (sequencing), ASSEMBLYNAME (assembly/binning), genome_id (QC/taxonomy), extraction_id (DNA extraction).

## Material individuals (RAK_6)

| Sub-range           | Class                          | Material type        | Max needed |
|---------------------|--------------------------------|----------------------|------------|
| RAK_6100001–100999  | RAK_0000020/21/22 or SIO_001050 | Environmental sample | 36         |
| RAK_6200001–200999  | RAK_0000201/202                | Culture sample       | 326        |
| RAK_6300001–300999  | RAK_0000040                    | DNA extract          | 342        |

Sort key: sample_id (env samples), sample_name across all tracks (cultures), extraction_id (DNA extracts).

## Dataset individuals (RAK_7)

| Sub-range           | Class       | Dataset type                | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_7100001–100999  | RAK_0000215 | Reads dataset               | 349        |
| RAK_7200001–200999  | RAK_0000203 | Isolate/thermophilic genome | 203        |
| RAK_7300001–300999  | RAK_0000217 | Metagenome assembly (draft) | 146        |
| RAK_7400001–400999  | RAK_0000204 | MAG                         | 543        |
| RAK_7500001–500999  | RAK_0000210 | dRep species cluster        | 171        |

Sort key: run_alias (reads), ASSEMBLYNAME (assemblies), genome_id (MAGs), cluster_id (clusters).

## Measurement value individuals (RAK_4)

| Sub-range           | Class       | Value type                  | Max needed |
|---------------------|-------------|-----------------------------|------------|
| RAK_4100001–100999  | RAK_0000207 | CheckM2 completeness value (subclass of RAK_0000225) | 722 |
| RAK_4101001–101999  | RAK_0000208 | CheckM2 contamination value | 722        |
| RAK_4102001–102999  | RAK_0000209 | BUSCO completeness value    | 722        |
| RAK_4103001–103999  | RAK_0000216 | Coverage value              | ≤349       |
| RAK_4104001–104999  | RAK_0000222 | Taxonomy annotation         | ≤722       |
| RAK_4105001–105999  | PATO_0000033 | DNA concentration quantity | 342        |

Sort key: genome_id (from catalogue.tsv, QC-passing genomes only); extraction_id (DNA concentration).

## Software individuals (RAK_S)

| IRI         | Label                       | Used by                       |
|-------------|-----------------------------|-------------------------------|
| RAK_S000001 | Flye 2.9.5                  | RAK_0000205 (ONT assembly)    |
| RAK_S000002 | hifiasm 0.25.0              | RAK_0000205 (PacBio assembly) |
| RAK_S000003 | MetaBat2 2.15.0             | RAK_0000218 (binning)         |
| RAK_S000004 | CheckM2 1.0.2               | RAK_0000206 (QC)              |
| RAK_S000005 | BUSCO 5.8.3                 | RAK_0000206 (QC)              |
| RAK_S000006 | GTDB-Tk 2.6.1 (GTDB r226)   | RAK_0000221 (taxonomy)        |
| RAK_S000007 | dRep 3.6.2                  | species clustering            |

## TBox ranges

| Range                    | Content                       |
|--------------------------|-------------------------------|
| RAK_0000200–RAK_0000299  | EQMGC-specific classes        |
| RAK_2000100–RAK_2000199  | EQMGC-specific properties     |

Companion uses RAK_0000001–RAK_0000199 (classes) and RAK_2000001–RAK_2000099 (properties).

## Cross-generator mapping files

Written to `kg/output/maps/`; each generator reads the maps produced by its predecessor.

| File                     | Written by | Read by | Columns                        |
|--------------------------|------------|---------|--------------------------------|
| `env_sample_map.tsv`     | gen 02     | gen 03  | sample_id, ena_accession, iri  |
| `culture_sample_map.tsv` | gen 03     | gen 04  | sample_name, iri               |
| `dna_extract_map.tsv`    | gen 06     | gen 04  | run_alias, extract_iri         |
| `genome_map.tsv`         | gen 04     | gen 05  | genome_id, iri                 |

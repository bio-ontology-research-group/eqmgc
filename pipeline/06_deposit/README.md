# Zenodo data deposit

Assembles the upload-ready deposit as one flat directory of 19 files (`deposit/` by default,
`--out <dir>` otherwise): six joined tables, the knowledge-graph modules and shapes, the released
pangenome graphs, the Kraken2 reference extension, a data dictionary, the CC BY 4.0 license, a
SHA-256 manifest and the deposit README with every count computed at build time. A Zenodo record
has no folders, so grouped files ship as archives. Idempotent: the files it owns are replaced, and
the build stops if the output directory holds anything else. Run from the repo root in the `kg`
environment (rdflib counts the graph), after `pipeline/04_pangenome/05_stage_for_deposit.py` and
`kg/run_generators.sh`.

## Inputs

- `data/all_qc_results.tsv` (with `n_trna_aa`, see `pipeline/01_genome_qc/08_backfill_n_trna_aa.py`),
  `catalogue.tsv`, `data/metadata/*.tsv`, `data/metadata/ena_submission/{assemblies,mags,cultures_ena}.tsv`
- `results/drep/data_tables/{Cdb,Wdb}.csv`, `results/pangenome/cluster_index.tsv`
- `results/pangenome/release/` (per-cluster GFA, VCFs, parameters, statistics)
- `results/validation/kraken2/custom_db/genome_taxid_map.tsv` and `taxonomy/{names,nodes}.dmp`
  (from `validation/kraken2/02_build_eq_db.sh`)
- `kg/output/rakpr_*.ttl`, `kg/shex/*.shex`, `kg/IRI_REGISTRY.md`, `kg/RAKPR_KG_schema.pdf`
- `LICENSE_CC-BY-4.0.txt` (the CC BY 4.0 legal code, verbatim from creativecommons.org)

## Command

```bash
source "$CONDA_BASE/etc/profile.d/conda.sh"; conda activate kg
python3 pipeline/06_deposit/build_zenodo_deposit.py            # writes deposit/
python3 pipeline/06_deposit/build_zenodo_deposit.py --out <dir>  # writes <dir>/
```

## Outputs

All at the top level of the output directory.

| file | content |
|---|---|
| `genomes.tsv`, `sites_environments.tsv`, `cultures.tsv`, `drep_clusters.tsv`, `metagenome_libraries.tsv`, `contig_topology.tsv` | joined tables |
| `knowledge_graph.tar.gz` | members under `knowledge_graph/`: TBox + ABox Turtle modules, IRI registry, schema PDF, `shex/` (ShEx shapes), `validation/` (archived validation reports) |
| `cluster_index.tsv`, `graph_stats.tsv`, `variant_stats.tsv` | per-graph tables; `graph_stats.tsv` `gfa_path` is the member name in `graphs.tar` (the build fails otherwise) |
| `graphs.tar`, `vcf.tar`, `viz.tar.gz` | per-cluster gzipped GFAs, bgzip-compressed VCFs (cached in `results/pangenome/release/vcf_bgzip/`) and PNGs, members named `SC_NNN.<ext>` |
| `pggb_params.yml` | one PGGB invocation for all graphs (the 61 per-cluster files are asserted identical apart from paths and the two per-cluster values) |
| `kraken2_reference.tar.gz` | members under `kraken2_reference/`: representative-to-taxid map and the augmented GTDB `names.dmp` / `nodes.dmp` |
| `DATA_DICTIONARY.tsv` | one row per column of every table in the deposit, archive members named by member path; the build fails if a table and its dictionary entry disagree |
| `LICENSE` | CC BY 4.0 |
| `README.md` | deposit description; counts computed from the files just written |
| `MANIFEST.tsv` | path, archive, bytes and SHA-256: one row per file, then one per archive member with the archive it sits in (written last) |

Zenodo accepts at most 100 files per record (verified in its FAQ, 2026-09-06); the build warns if the deposit
exceeds that. `bgzip` is taken from PATH or from `$CONDA_BASE/envs/pggb/bin`.

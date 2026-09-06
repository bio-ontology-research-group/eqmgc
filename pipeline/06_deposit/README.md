# Zenodo data deposit

Assembles the upload-ready deposit under `deposit/` (gitignored): four joined tables,
the knowledge-graph modules and shapes, the released pangenome graphs, and the deposit
README. Idempotent; the directories it owns are cleared and rebuilt. Run from the repo root,
after `pipeline/04_pangenome/05_stage_for_deposit.py` and `kg/run_generators.sh`.

## Inputs

- `data/all_qc_results.tsv`, `data/metadata/*.tsv`, `data/metadata/ena_submission/{assemblies,mags}.tsv`
- `results/drep/data_tables/{Cdb,Wdb}.csv`, `results/pangenome/cluster_index.tsv`
- `results/pangenome/release/` (per-cluster GFA, VCFs, parameters, statistics)
- `kg/output/rakpr_*.ttl`, `kg/shex/*.shex`, `kg/IRI_REGISTRY.md`, `kg/RAKPR_KG_schema.pdf`

## Command

```bash
python3 pipeline/06_deposit/build_zenodo_deposit.py
```

Python 3 standard library only.

## Outputs

| path | content |
|---|---|
| `deposit/genomes.tsv`, `sites_environments.tsv`, `cultures.tsv`, `drep_clusters.tsv` | joined tables |
| `deposit/knowledge_graph/` | TBox + ABox Turtle modules, ShEx shapes, IRI registry, schema PDF |
| `deposit/pangenome_graphs/` | hardlinks to `results/pangenome/release/` |
| `deposit/README.md` | deposit description with the counts computed at build time |

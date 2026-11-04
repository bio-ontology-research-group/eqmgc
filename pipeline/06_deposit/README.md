# Zenodo data deposit

Assembles the upload-ready deposit as one flat directory of 23 files (`deposit/` by default,
`--out <dir>` otherwise): seven joined tables, the QC metrics of the genomes below the catalogue thresholds, the representatives' tree and alignment, the released
pangenome graphs with one statistics table, the Kraken2 taxonomy extension as two tables, the
external-reference manifest of the placement test, the knowledge-graph archive, a data dictionary,
the CC BY 4.0 license, a SHA-256 manifest and the deposit README with every count computed at build
time. A Zenodo record has no folders, so grouped files ship as archives. Every count the README
quotes is asserted, and the build stops on a mismatch. Idempotent: the files it owns are replaced,
and the build stops if the output directory holds anything else. Run from the repo root in the `kg`
environment (rdflib counts the graph), after `pipeline/04_pangenome/05_stage_for_deposit.py`,
`kg/run_generators.sh` and `kg/validation/run_all.sh`.

## Inputs

- `data/all_qc_results.tsv` (with `n_trna_aa`, see `pipeline/01_genome_qc/08_backfill_n_trna_aa.py`),
  `catalogue.tsv`, `data/metadata/*.tsv`,
  `data/metadata/ena_submission/{assemblies,mags,cultures_ena,reads_runs}.tsv`
- `results/drep/data_tables/{Cdb,Wdb}.csv`, `results/pangenome/cluster_index.tsv`
- `results/phylogeny/iqtree/eqmgc_reps.treefile` and its input alignment `user_msa.fasta`
  (`pipeline/03_phylogeny/02_iqtree.sh`)
- `results/pangenome/release/` (per-cluster GFA, VCFs, parameters, graph statistics, cluster index)
- `results/validation/pangenome/variant_content_cluster_stats.tsv`,
  `validation/pangenome/mapping_uniqueness_results.tsv`
- `results/validation/kraken2/custom_db/genome_taxid_map.tsv` and `taxonomy/{names,nodes}.dmp`
  (from `validation/kraken2/02_build_eq_db.sh`), `validation/kraken2/gtdb_index_manifest.tsv`
- `results/validation/reference_utility/external_reference_manifest.tsv` and its recorded MD5
  `validation/reference_utility/external_reference_manifest.md5`
- `kg/output/rakpr_*.ttl`, `kg/shex/*.shex`, `kg/IRI_REGISTRY.md`, `kg/RAKPR_KG_schema.pdf`,
  `kg/validation/reports/`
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
| `genomes.tsv`, `species_clusters.tsv`, `cultures.tsv`, `sites_environments.tsv`, `sequencing_runs.tsv`, `contig_topology.tsv`, `metagenome_libraries.tsv` | joined tables; `species_clusters.tsv` = dRep clusters + `has_graph` (members are `genomes.tsv` `drep_species_cluster`, asserted against dRep); `sequencing_runs.tsv` = `reads_runs.tsv` without local paths and checksums, plus the primary assembly's ENA accession joined on the run |
| `genomes_failed_qc.tsv` | the 579 LQ genomes of `data/all_qc_results.tsv`: CheckM2, BUSCO, rRNA and tRNA metrics and `failed_criteria` (thresholds of `pipeline/01_genome_qc/07_combine_metrics.sh` they fail); source culture from the id stem or, for D-series bins, `DNA_extraction.tsv` `run_aliases`; asserted to partition `all_qc_results.tsv` with `genomes.tsv` |
| `representatives_tree.nwk`, `representatives_bac120_msa.fasta.gz` | IQ-TREE tree and its input alignment with tip and sequence names set to `genome_id` (`<alias>_assembly` → `<alias>`); the build asserts 171/171 names and an otherwise byte-identical tree |
| `pangenome_graphs.tsv` | one row per graph: graph statistics + variant content + mapping-uniqueness results, asserted to agree on clusters, sizes and representatives |
| `graphs.tar`, `vcf.tar`, `viz.tar.gz` | per-cluster gzipped GFAs, bgzip-compressed VCFs (cached in `results/pangenome/release/vcf_bgzip/`) and PNGs, members named `SC_NNN.<ext>` |
| `pggb_params.yml` | one PGGB invocation for all graphs (the 61 per-cluster files are asserted identical apart from paths and the two per-cluster values) |
| `kraken2_genome_taxids.tsv`, `kraken2_new_taxa.tsv` | representative-to-taxid map and the 67 nodes appended to the GTDB taxonomy; the augmented `.dmp` files minus those lines must reproduce the GTDB MD5s in `validation/kraken2/gtdb_index_manifest.tsv`; no GTDB file is shipped |
| `validation_external_reference_manifest.tsv.gz` | the external-reference manifest of the placement test, checked against its recorded MD5 |
| `knowledge_graph.tar.gz` | members under `knowledge_graph/`: TBox + ABox Turtle modules, IRI registry, schema PDF, `shex/` (ShEx shapes), `validation/` (archived validation reports, copied from `kg/validation/reports/`) |
| `DATA_DICTIONARY.tsv` | one row per column of every table in the deposit, including the six competency-query result tables in the knowledge-graph archive (named by member path); the build fails if a table and its dictionary entry disagree |
| `LICENSE` | CC BY 4.0 |
| `README.md` | deposit description; counts computed from the files just written |
| `MANIFEST.tsv` | path, archive, bytes and SHA-256: one row per file, then one per archive member with the archive it sits in (written last) |

Zenodo accepts at most 100 files per record (verified in its FAQ, 2026-09-06); the build warns if the deposit
exceeds that. `bgzip` is taken from PATH or from `$CONDA_BASE/envs/pggb/bin`.

## Zenodo upload

`zenodo_upload.py` sends `deposit/` to a Zenodo draft with a reserved DOI (legacy deposit API) and
never publishes. The upload set is every `MANIFEST.tsv` file row (archive members excluded) plus
`MANIFEST.tsv`: 23 files, each checked against its MANIFEST SHA-256 locally and against Zenodo's MD5
after upload; reruns skip files already in the draft. Metadata come from `deposit_metadata.json`.
The token is read from `~/.zenodo_token` (scope `deposit:write`, `chmod 600`) and never printed. The
tool stops if the file is missing. `--sandbox` (token `~/.zenodo_sandbox_token`) is kept for
rehearsals. State (record id, DOI, links) goes to `results/zenodo_state.zenodo.org.json`. In the `kg`
environment:

```bash
python3 pipeline/06_deposit/zenodo_upload.py upload   --production --dry-run  # file list and checks, sends nothing
python3 pipeline/06_deposit/zenodo_upload.py create   --production            # draft + reserved DOI
python3 pipeline/06_deposit/zenodo_upload.py metadata --production            # push deposit_metadata.json
python3 pipeline/06_deposit/zenodo_upload.py upload   --production            # resumable
python3 pipeline/06_deposit/zenodo_upload.py status   --production            # draft files, sizes, MD5
```

- Rebuild the deposit and check `MANIFEST.tsv` first. `create` refuses if the state file already
  holds a draft.
- `create` prints the reserved DOI and stores it in the state file. Put it in the paper's Data
  Records and Data Availability. It resolves only after publication.
- `metadata` refuses on `--production` while `_todo_owner` in `deposit_metadata.json` lists anything
  (the final author list with ORCIDs). Remove each item once settled. Keep `version` 1.0.0, and keep
  the GitHub URL identical to the code record and `CITATION.cff`.
- Check the draft page. `link` prints the draft URL. To give a reviewer a preview link, use the web
  UI (draft, Share, Get a link).
- Publish in the web UI when the paper is accepted or the editor asks. This cannot be undone and
  locks the files. Then check that the DOI resolves.

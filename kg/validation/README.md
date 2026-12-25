# Knowledge-graph validation

Six checks on the modules in `kg/output/`, run in this order from the repo root after
`bash kg/run_generators.sh`. Each shell script runs with `bash` or `sbatch` (logs in `logs/kg/`).

| step | command | what it checks |
|---|---|---|
| 1 | `bash kg/validation/merge_gate.sh` | fetches the live companion TBox and SIO into `kg/validation/cache/` (network) and verifies that every reused IRI exists and no RAK-PR class or property overlaps the companion ranges |
| 2 | `python3 kg/validation/build_shape_maps.py` | writes one `*.shexmap` per module from the current Turtle |
| 3 | `bash kg/validation/run_validation.sh` | ShEx conformance of every module against `kg/shex/*.shex` (Apache Jena 4.10) |
| 4 | `bash kg/validation/run_elk.sh` | ELK consistency of TBox + ABox + companion TBox + SIO (ROBOT 1.9.10); writes `kg/output/rakpr_inferred.ttl` |
| 5 | `bash kg/validation/run_competency.sh` | the six SPARQL competency questions in `competency_queries/` (ROBOT query); each header declares `expected_rows` and, where useful, `expected_sum`, taken from the source tables; any mismatch fails the run. The merged graph is rebuilt when any module is newer than the cache |
| 6 | `bash kg/validation/run_all.sh` | steps 1–5 in sequence plus ROBOT OWL 2 profile reports (EL and DL) on the merged graph, with every log, shape map, profile report and query result archived in `reports/` (tracked, shipped in the deposit) |

## Coverage policy

The shape maps cover 12,575 of the 12,622 individuals: every individual minted by the RAK-PR
generators except the 36 sampling processes (typed by the reused companion class `RAK_0000024`),
the seven software and the four instrument individuals, which have no shape and are
checked by ELK alone.

## Profile scope

The merged graph (RAK-PR + companion TBox + SIO) is inside OWL 2 DL and outside OWL 2 EL for two
reasons recorded in `reports/owl_profile_EL_merged.txt`: the 3,209 measurement values typed
`xsd:double` (EL has no double datatype) and SIO's inverse, symmetric, cardinality and union axioms.
ELK ignores those axioms, so its consistency result covers the EL fragment. `HERMIT=1 bash
kg/validation/run_all.sh` adds a HermiT (OWL 2 DL) run over the same merge (about 45 min; run with `HERMIT_MEM=300g`, 48 GB is too little);
`reports/hermit_consistency.log` records the 2026-12-25 run: consistent.

## Requirements

- `envs/kg.yml` (Python 3.11, rdflib 7.6.0, PyYAML) for steps 1 and 2
- Java 17 or newer (`JAVA_HOME` in `config.sh`)
- ShEx classpath, primed once: `groovy kg/validation/fetch_shex_jars.groovy` (writes `.shex_classpath`)
- `kg/validation/robot.jar`: https://github.com/ontodev/robot/releases/download/v1.9.10/robot.jar

## Expected result

85,174 triples and 12,622 individuals across the six modules; 12,575 individuals shape-mapped
and conformant; ELK consistent; six competency queries at their expected values (722 · 171 ·
156 with 543 MAGs · 179 · 3 with 321 measurements · 6 with 722 genomes). Step 3 finishes in
about 15 s with a 12 GB heap; `run_all.sh` in about 6 min.

The path handling is deliberate: Jena matches shape-map IRIs by string. `build_shape_maps.py`
writes them relative to the map (`<../shex/<file>.shex#Shape>`), Jena resolves them against the
map's location, and the run scripts pass the `.shex` and `.shexmap` files under one `BASE_DIR`
(a physical path from `config.sh`), so both sides give the same IRI and the maps carry no site path.

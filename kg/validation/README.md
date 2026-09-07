# Knowledge-graph validation

Five checks on the modules in `kg/output/`, run in this order from the repo root after
`bash kg/run_generators.sh`. Each shell script runs with `bash` or `sbatch` (logs in `logs/kg/`).

| step | command | what it checks |
|---|---|---|
| 1 | `bash kg/validation/merge_gate.sh` | fetches the live companion TBox and SIO into `kg/validation/cache/` (network) and verifies that every reused IRI exists and no RAK-PR class or property overlaps the companion ranges |
| 2 | `python3 kg/validation/build_shape_maps.py` | writes one `*.shexmap` per module from the current Turtle |
| 3 | `bash kg/validation/run_validation.sh` | ShEx conformance of every module against `kg/shex/*.shex` (Apache Jena 4.10) |
| 4 | `bash kg/validation/run_elk.sh` | ELK consistency of TBox + ABox + companion TBox + SIO (ROBOT 1.9.10); writes `kg/output/rakpr_inferred.ttl` |
| 5 | `bash kg/validation/run_competency.sh` | the six SPARQL competency questions in `competency_queries/` (ROBOT query); results in `cq_results/` |

## Requirements

- `envs/kg.yml` (Python 3.11, rdflib 7.6.0, PyYAML) for steps 1 and 2
- Java 17 or newer (`JAVA_HOME` in `config.sh`)
- ShEx classpath, primed once: `groovy kg/validation/fetch_shex_jars.groovy` (writes `.shex_classpath`)
- `kg/validation/robot.jar`, gitignored: https://github.com/ontodev/robot/releases/download/v1.9.10/robot.jar

## Expected result

82,280 triples and 11,866 individuals across the six modules; 11,820 individuals shape-mapped
and conformant; ELK consistent; six competency queries return rows. Step 3 finishes in about
15 s with a 12 GB heap.

The path handling is deliberate: Jena resolves shape-map IRIs by string, so
`build_shape_maps.py` (`Path(__file__).resolve()`) and the run scripts (`BASE_DIR`, a physical
path from `config.sh`) must produce the same repository path.

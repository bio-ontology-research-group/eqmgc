# Read-recovery test

Asks whether reads from a strain absent from a graph are recovered better by the graph than
by a linear reference. Design and results are summarised in the parent
`validation/pangenome/README.md`; this file holds the operational detail. Run every command
from the repo root.

## Inputs

- `results/pangenome/inputs/<CLUSTER>/` — the PanSN member bundles the released graphs were built from
- `results/drep/data_tables/Ndb.csv` — pairwise ANI, used to pick the held-out member
- `deposit/pangenome_graphs/` — the released graphs, for cluster membership

## Design

One member is held out per cluster with at least four members: the most divergent
non-representative by dRep ANI (`SELECT=min`), which gives 49 clusters. Reads are simulated
from the held-out assembly with wgsim (2 × 150 bp, 20 ×, 0.5 % error, no extra mutations,
seed 42) and mapped against three references built from the same remaining members:

1. the single dRep representative FASTA (minimap2 `-ax sr`),
2. those same N−1 members as a plain linear multi-FASTA (minimap2 `-ax sr`),
3. the PGGB graph of those N−1 members, rebuilt with the release parameters `-p 90 -s 5000 -k 23` and mapped with vg giraffe.

Arm 2 is the control that separates a graph-structure effect from a more-reference-sequence
effect: only arm 3 above arm 2 supports a graph claim. All three arms pass the same identity
gate (`GATE`, default 0.90), computed from BAM NM/CIGAR for minimap2 and from vg's
per-alignment identity for giraffe, so they are measured alike.

## Commands

```bash
mkdir -p logs/read_recovery
RUN=read_recovery SELECT=min python3 validation/pangenome/read_recovery/01_select_holdouts.py
sbatch --array=1-49 validation/pangenome/read_recovery/03_sbatch_array.sh rest
python3 validation/pangenome/read_recovery/04_collect.py
python3 validation/pangenome/read_recovery/05_paper_numbers.py
```

One cluster without a scheduler:

```bash
bash validation/pangenome/read_recovery/02_recover_one_cluster.sh <CLUSTER> <HELDOUT> <REP>
```

The driver takes `RUN` (which output set to use) and `MODE` (which rows of
`<RUN>_holdouts.tsv` the array indexes) as an environment prefix; defaults per task are
16 CPUs, 64 GB and 12 h. Unlike the other two tests, this worker keeps its intermediates
(rebuilt graph, reads, BAMs, GAM) inside `results/graph_utility/<RUN>/<CLUSTER>/`, which is
gitignored but on the project filesystem.

## Outputs

| path | content |
|---|---|
| `results/graph_utility/read_recovery_holdouts.tsv` | the 49 held-out members and their ANI to the representative |
| `results/graph_utility/read_recovery/<CLUSTER>/metrics.tsv` | per-cluster counts for the three arms |
| `results/graph_utility/read_recovery/<CLUSTER>/` | rebuilt graph, simulated reads, flagstats, vg, minimap2 and PGGB logs |
| `results/graph_utility/read_recovery_results.tsv` | one row per cluster: mapped fraction and gated recovery per arm |

## Versions

minimap2 2.28-r1209 · samtools 1.22.1 · wgsim (samtools distribution, conda env `mapping`) ·
vg v1.76.1 (`validation/pangenome/tools/vg`, gitignored) · graph rebuilds with `envs/pggb.yml`
(PGGB 0.7.2).

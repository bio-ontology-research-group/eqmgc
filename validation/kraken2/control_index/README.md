# Control index: what a sparse second index gains without catalogue sequence

The RAK-PR representative index holds one genome per taxon. A read can reach species rank there
because no sibling genome forces a shallower lowest common ancestor, so part of the species-level
gain of the merge rule comes from the structure of the index and not from the catalogue genomes.
The control index has the same structure and no catalogue sequence: the GTDB r226 representative
genome of each of the 112 GTDB-named species that a RAK-PR representative matches
(`../../genome_quality/gtdb_controls.tsv`), under the same taxonomy and the same merge rule.

| step | command | what it does |
|---|---|---|
| 1 | `sbatch 01_build_control_db.sh` | builds the index (`control_genome_taxids.tsv` lists genome, taxid, species) |
| 2 | `sbatch 02_classify_heldout.sh` | classifies the simulated reads of the 49 hold-outs; scored by `../heldout_accuracy/03_score_own_species.py` |
| 3 | `sbatch 03_classify_libraries.sh` | first 100,000 read pairs of each of the 550 libraries against GTDB, the RAK-PR index and the control index (the GTDB index needs 1 TB of memory) |
| 4 | `python3 04_score_libraries.py` | merge rule with either small index; species-level gain split as in `../08_split_refinement.py` |

Result on the 550 libraries (55 million read pairs; mean % of read pairs per library, `libraries_summary.md`,
`per_library.tsv`): the RAK-PR index reproduces the split of the full libraries (refined to minted species
0.31, refined to GTDB-named species 0.56, rescued to minted species 0.07); the control index refines 0.74 %
of read pairs to GTDB-named species, more than the RAK-PR index in all 550 libraries. Refinement to
GTDB-named species is therefore an effect of the sparse index; the gain specific to the catalogue is
the 0.38 % of read pairs assigned to species that GTDB lacks. Result on the hold-outs:
`../heldout_accuracy/summary_own_species.md`.

Software: Kraken2 2.1.3 (`module load kraken2/2.1.3` on Ibex, or the `kraken2` conda environment).

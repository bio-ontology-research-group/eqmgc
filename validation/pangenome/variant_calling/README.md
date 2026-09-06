# Variant calling — leave-one-out: pangenome graph vs linear representative

Question: for a strain absent from the graph, does calling variants against the N−1 PGGB
graph of its species cluster recover the strain's true variants better than calling against
the single dRep representative?

Three arms, all on the same simulated reads and the same coordinate system:

- **L** — linear representative: the single dRep representative FASTA.
- **G0** — graph as built: the N−1 PGGB graph, genotyped without augmentation.
- **G** — graph updated with reads: the same graph augmented with the read alignments,
  so alleles absent from the N−1 members can also be discovered.

Design (per cluster with ≥4 members; hold-out = most divergent member, from
`results/graph_utility/read_recovery_holdouts.tsv`):

| Step | Tool | Detail |
|---|---|---|
| Truth | minimap2 2.28 `-cx asm10 --cs`, paftools.js `call -l 1000 -L 1000` | held-out assembly vs representative; evaluable region = representative bases covered by exactly one held-out contig |
| Reads | wgsim | 2×150 bp, 20×, 0.5 % error, seed 42 (identical to the read-recovery test) |
| Arm L | minimap2 `-ax sr`, bcftools 1.23.1 `mpileup -q 5 | call --ploidy 1 -mv` | single linear representative |
| Graph | pggb (`-p 90 -s 5000 -k 23`) on the N−1 members, vg 1.76.1 `autoindex -w giraffe`, `giraffe`, `gbwt --set-reference <rep>` | same recipe and reads as the read-recovery test |
| Arm G0 | vg `pack -Q 5`, `snarls`, `call -d 1 -S <rep>` on the un-augmented graph | genotyping only: only alleles carried by the N−1 members can be called |
| Arm G | vg `convert -p`, `augment -m 4 -q 5 -Q 5`, `pack -Q 5`, `snarls`, `call -d 1` on the representative paths | discovery + genotyping: the graph is augmented with the read alignments |
| Normalisation | bcftools `norm -f rep.fa -m -any -a -c w` | identical for truth and all arms |
| Scoring | `02_eval_vcf.py` | exact CHROM/POS/REF/ALT match within the evaluable region; calls filtered QUAL ≥ 20 and INFO/DP ≥ 5; SNVs and indels (< 50 bp) separately; truth stratified into *shared* (identical allele carried by ≥1 other member, aligned the same way) and *private* |

Scripts: `01_call_one_cluster.sh` (one cluster), `03_sbatch_array.sh` (SLURM array driver, `ONLY=`,
`MEM=`, `TIME=`, `DEBUG=1`), `04_collect.py` (aggregate to
`results/graph_utility/variant_calling/variant_calling_results.tsv` + `summary.md`).
Heavy intermediates live in `/ibex/user/velazqal/variant_calling_work/<cluster>` (override with
`EXPA_WORK`) and are deleted on success.

`05_sv_rescore.py` re-scores variants ≥ 50 bp from the same per-cluster outputs (tolerant match:
same contig and type, start within ±20 bp, size within 10 %) →
`results/graph_utility/variant_calling/sv_results.tsv` + `sv_summary.md`.

Result on 48 of the 49 hold-out clusters (SC_054 did not complete within the 12 h wall time):
small variants — SNV recall median 0.9052 for L vs 0.9060 for G, precision 0.9943 vs 0.9332
(a tie on recall, the graph worse on precision; the graph as built cannot call the strain's own
private variants). Structural variants ≥ 50 bp that are shared with another member: G0 recovers
884/3,412 (median 60 % per cluster, precision 0.69) and G recovers 885/3,412, against 87/3,412
for the linear representative. Private SVs: 0 for every arm. A linear structural-variant genotyper control
(the SV counterpart of the multi-FASTA arm in the read-recovery test) is still pending, so the
SV result is not yet attributable to graph structure rather than to extra reference sequence.

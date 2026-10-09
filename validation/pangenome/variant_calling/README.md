# Variant calling — leave-one-out: pangenome graph vs linear representative

**Exploratory, not reported in the paper** (PI decision 2026-09-16; see `../README.md`). Kept as an audit
trail: every arm, filter and known discrepancy is documented below and nothing here supports a claim.

**Stale:** run with the earlier dRep representatives and their hold-outs; not repeated for the current
ones. The numbers below and in `COLLECT.md` describe that run only; its results were removed.

Question: for a strain absent from the graph, does calling variants against the N−1 PGGB
graph of its species cluster recover the strain's true variants better than calling against
the single dRep representative?

Three arms, all on the same simulated reads and the same coordinate system:

- **L** — linear representative: the single dRep representative FASTA.
- **G0** — graph as built: the N−1 PGGB graph, genotyped without augmentation.
- **G** — graph updated with reads: the same graph augmented with the read alignments,
  so alleles absent from the N−1 members can also be discovered.

Design (per cluster with ≥4 members; hold-out = most divergent member, from
`results/validation/pangenome/read_recovery_holdouts.tsv`):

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
`results/validation/pangenome/variant_calling/variant_calling_results.tsv` + `summary.md`).
Heavy intermediates live in `$WORK_DIR/variant_calling_work/<cluster>` (`WORK_DIR` from
`config.sh`) and are deleted on success.

`05_sv_rescore.py` re-scores variants ≥ 50 bp from the same per-cluster outputs (tolerant match:
same contig and type, start within ±20 bp, size within 10 %) →
`results/validation/pangenome/variant_calling/sv_results.tsv` + `sv_summary.md`.

Result on 48 of the 49 hold-out clusters (SC_054, 84 members, did not complete within 12 h or 36 h wall time):
small variants — SNV recall median 0.9052 for L vs 0.9060 for G, precision 0.9943 vs 0.9332
(a tie on recall, the graph worse on precision; the graph as built cannot call the strain's own
private variants). Structural variants ≥ 50 bp that are shared with another member: G0 recovers
884/3,412 (median 60 % per cluster, precision 0.69) and G recovers 885/3,412, against 87/3,412
for the linear representative. Private SVs: 0 for every arm.

## Linear SV control

Arm L used bcftools, which cannot call structural variants, so the SV result above could not be
attributed to the graph rather than to the caller. Two further arms use a real linear SV caller
against the **same single representative** and the **same reads**:

- **D** — Delly discovery: `delly sr -g rep.fa -o D.bcf lin.bam` (no prior knowledge).
- **Dg** — Delly genotyping of known sites: `delly sr -g rep.fa -v sites.bcf -o Dg.bcf lin.bam`,
  where `sites.bcf` holds the deletions and insertions >= 50 bp that the **other cluster
  members** carry against the representative — the prior knowledge arm G0 has.
- **SITES** — the site list itself, scored the same way with the genotype ignored: the ceiling Dg
  can reach.

`rep.fa`, the wgsim reads (seed 42) and `lin.bam` are regenerated with the commands of
`01_call_one_cluster.sh` (mapping env, minimap2 2.28) because that script deletes its work dir;
`lin.flagstat` is identical to the main test's. `lin.rg.bam` is `lin.bam` with
`samtools addreplacerg` adding the `@RG SM:` Delly requires; alignment records are unchanged.

Two forced deviations, both from Delly 2.6.0:

1. `delly call` no longer exists — the short-read command is `delly sr` (same options, `-v` for
   genotyping a site list).
2. **Delly 2.6.0 refuses hand-made site records.** A site BCF built from `panel_alleles.tsv.gz`
   (symbolic `<DEL>`/`<INS>`, `SVTYPE`/`END`/`CHR2`/`CT`/`SVLEN`/`INSLEN`, plus `CONSENSUS` and
   `CONSBP` built from `rep.fa` with the conventions read off Delly's own output) is rejected with
   *"Delly genotyping requires local SV assembly (INFO/CONSENSUS) and breakpoint (INFO/CONSBP)
   introduced in delly v1.1.7!"* and 0 records out. Same failure for DEL-only, INS-only and
   single-record files, and when Delly's own header is pasted onto those records — so Delly
   rejects the records, not the header; its own discovery BCF is accepted with or without sample
   columns. The site list is therefore built by Delly itself from the same information:
   `minimap2 -ax asm10` of each other member against the representative, then
   `delly asm -y squashed -g rep.fa <member BAMs>`, filtered to DEL/INS with `|SVLEN| >= 50`.
   The rejected hand-made list is still written to `sites_handmade.vcf.gz` as the record of what
   was tried; `06b_make_sv_sites.py` builds it.

Scoring (`08_sv_control_score.py`) reuses the matching rule of `05_sv_rescore.py` verbatim — same
contig and type, start within +-20 bp, size within 10 %, greedy one-to-one, inside
`evaluable.bed` — and re-scores L/G0/G from the existing per-cluster files so all five arms are
one table. Sizes come from `END - POS` (DEL) and `SVLEN` (INS). Filters: L/G0/G `QUAL >= 20` and
`INFO/DP >= 5` (unchanged); D/Dg non-reference `GT`, `FORMAT/FT == PASS`, `FORMAT/GQ >= 20` and
`DR+DV+RR+RV >= 5`. Site-level `QUAL`/`FILTER` are deliberately not used for Dg, because in `-v`
mode Delly carries them over from the input site record. `*_nofilt` columns keep only the
non-reference-genotype requirement. Delly `DUP`/`INV`/`BND` records are not scored; the `D_dupins`
row adds Delly's `DUP` calls as insertions at their far end, as a sensitivity check.

Scripts: `06_linear_sv_control.sh` (one cluster), `06b_make_sv_sites.py` (the rejected hand-made
site list), `07_sbatch_sv_control.sh` (SLURM array over every cluster with `eval.json`, `ONLY=`,
`SKIP=`, `FORCE=`), `08_sv_control_score.py` -> `results/validation/pangenome/variant_calling/sv_control/`
`sv_control_results.tsv` + `sv_control_summary.md`. `COLLECT.md` has the collection command.
Versions: Delly 2.6.0, bcftools 1.24 / htslib 1.24 (conda env `delly`); minimap2 2.28 and wgsim from
`mapping`, as in the main test (which used bcftools 1.23.1 from `pggb`).

Result on the same 48 clusters (4,150 truth SVs >= 50 bp, 3,412 shared with another member).
Recall on shared SVs, pooled TP/3,412 and per-cluster median: L 87 (0.0255, median 0.023);
D 480 (0.1407, median 0.309); Dg 875 (0.2564, median 0.670); G0 884 (0.2591, median 0.596);
G 885 (0.2594, median 0.591). Precision: L 0.760, D 0.589, Dg 0.834, G0 0.634, G 0.629.
The site list itself reaches 3,394/3,412 (0.995), so Dg is not limited by its prior.
Deletions (2,666 shared): L 0.029, D 0.177, Dg 0.185, G0 0.194, G 0.195.
Insertions (746 shared): L 0.012, D 0.012, Dg 0.512, G0 0.491, G 0.489 — Delly's short-read
discovery finds essentially no insertions, and the prior is what recovers them.
On the 738 private SVs, pooled TP: D 133, L 27, G 9, G0 4, Dg 1 (the per-cluster median is 0.000
for every arm, which is the "0" quoted for the main test above).

Dg therefore matches G0 on shared SVs (0.2564 vs 0.2591 pooled; median 0.670 vs 0.596) at higher
precision (0.834 vs 0.634), while D, without the prior, recovers 480/3,412 shared and is the only
arm recovering an appreciable number of private ones.

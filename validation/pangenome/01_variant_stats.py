#!/usr/bin/env python3
"""Variant-content summary of the released pangenome graphs (within-species variants and SVs).

Reads the deposited per-cluster VCFs and graph statistics; no graph tools needed.
Run from the repo root. Pure stdlib; streams VCFs line by line.

Inputs  (all under deposit/pangenome_graphs/)
  vcf/SC_NNN.vcf              bubble VCF against the dRep representative
  vcf/SC_NNN.decomposed.vcf   atomic-variant decomposition
  graph_stats.tsv             per-cluster segments/links/paths/sequence content
  cluster_index.tsv           per-cluster member list

Outputs
  results/graph_utility/variant_content_cluster_stats.tsv   one row per cluster
  stdout                                                    aggregate summary for the paper

Definitions
  SNP    decomposed VCF record with len(REF)==len(ALT)==1
  indel  decomposed record with 1 < max(len) < 50
  SV     bubble-VCF record with max(len(REF), len(ALT)) >= 50 (any ALT)
  accessory fraction = (graph sequence content - representative length) / graph content
    representative length = sum of the bubble-VCF ##contig lengths whose PanSN ID
    starts with the representative genome id (2 of 61 headers also list a second
    genome's contigs; all variant records are on the representative). Slightly
    negative values (repeat collapse: seqwish stores repeated sequence once) are
    clamped to 0.
"""
from __future__ import annotations

import csv
import math
import re
import sys
from pathlib import Path

DEP = Path("deposit/pangenome_graphs")
OUT_DIR = Path("results/graph_utility")
SV_MIN = 50


def stream_vcf(path: Path):
    """Yield (ref, alts, contig_lengths_dict_done) minimally; header contigs first."""
    contig_len = {}
    with open(path) as fh:
        for line in fh:
            if line.startswith("##contig"):
                m = re.search(r"ID=([^,>]+).*?length=(\d+)", line)
                if m:
                    contig_len[m.group(1)] = int(m.group(2))
                continue
            if line.startswith("#"):
                continue
            f = line.split("\t", 6)
            if len(f) < 5:
                continue
            yield f[3], f[4].split(","), contig_len


def main() -> None:
    stats_rows = {r["cluster_id"]: r for r in csv.DictReader(open(DEP / "graph_stats.tsv"), delimiter="\t")}
    index_rows = {r["cluster_id"]: r for r in csv.DictReader(open(DEP / "cluster_index.tsv"), delimiter="\t")}
    clusters = sorted(stats_rows)
    assert len(clusters) == 61, f"expected 61 clusters, found {len(clusters)}"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "variant_content_cluster_stats.tsv"
    cols = ["cluster_id", "n_members", "rep_length_bp", "graph_seq_bp", "accessory_frac",
            "snps", "indels", "svs", "sv_bp_total", "sv_max_bp"]
    sv_sizes_all: list[int] = []
    rows_out = []

    for cid in clusters:
        n_members = int(index_rows[cid]["n_members"]) if "n_members" in index_rows[cid] else \
            len(index_rows[cid]["member_genome_ids"].split(","))
        graph_bp = int(stats_rows[cid]["total_sequence_bp"])

        snps = indels = svs = sv_bp = sv_max = 0
        rep_len = 0
        # atomic variants -> SNP/indel counts
        for ref, alts, contigs in stream_vcf(DEP / "vcf" / f"{cid}.decomposed.vcf"):
            for alt in alts:
                m = max(len(ref), len(alt))
                if len(ref) == 1 and len(alt) == 1:
                    snps += 1
                elif m < SV_MIN:
                    indels += 1
        # bubble VCF -> SVs + representative length from header contigs
        contigs_seen: dict[str, int] = {}
        for ref, alts, contigs in stream_vcf(DEP / "vcf" / f"{cid}.vcf"):
            contigs_seen = contigs
            for alt in alts:
                m = max(len(ref), len(alt))
                if m >= SV_MIN:
                    svs += 1
                    sv_bp += m
                    sv_sizes_all.append(m)
                    sv_max = max(sv_max, m)
        rep_id = index_rows[cid]["representative_genome_id"]
        rep_len = sum(v for k, v in contigs_seen.items() if k.startswith(f"{rep_id}#"))

        acc = (graph_bp - rep_len) / graph_bp if graph_bp and rep_len else float("nan")
        acc = max(acc, 0.0)
        rows_out.append(dict(zip(cols, [cid, n_members, rep_len, graph_bp, f"{acc:.4f}",
                                        snps, indels, svs, sv_bp, sv_max])))

    with open(out_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows_out)

    # aggregate summary
    def col(name, cast=float):
        return [cast(r[name]) for r in rows_out]

    tot_snp, tot_indel, tot_sv = sum(col("snps", int)), sum(col("indels", int)), sum(col("svs", int))
    accs = sorted(a for a in col("accessory_frac") if not math.isnan(a))
    med_acc = accs[len(accs) // 2]
    # Heaps-style openness: log graph_bp vs log n_members across clusters
    xs = [math.log(v) for v in col("n_members", int)]
    ys = [math.log(v) for v in col("graph_seq_bp", int)]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    gamma = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)

    print(f"clusters: {len(rows_out)}")
    print(f"totals:   {tot_snp:,} SNPs · {tot_indel:,} indels · {tot_sv:,} SVs (>= {SV_MIN} bp)")
    print(f"SV size:  median {sorted(sv_sizes_all)[len(sv_sizes_all)//2]:,} bp · max {max(sv_sizes_all):,} bp")
    print(f"accessory fraction: median {med_acc:.1%} · range {accs[0]:.1%}-{accs[-1]:.1%}")
    print(f"openness exponent (log graph bp ~ log members): gamma = {gamma:.3f}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()

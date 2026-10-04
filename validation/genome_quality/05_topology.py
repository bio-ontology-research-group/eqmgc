#!/usr/bin/env python3
"""Circularization criteria, per catalogue genome, from the assembler's own contig flags.

hifiasm marks a circular contig with a trailing `c` in its name (`ptg000001c`) and a linear one with `l`;
Flye records `circ.` Y/N per contig in `assembly_info.txt` next to the assembly. A bin inherits the flags
of its contigs from the parent assembly. A genome counts as a closed circular genome when it is one contig
and that contig is flagged circular. The ENA chromosome lists submitted for the single-contig
single-organism assemblies must agree with these flags; the script stops if any disagrees.

Usage:  python3 validation/genome_quality/05_topology.py
Reads:  catalogue.tsv; data/metadata/ena_submission/{assemblies,mags}.tsv (fasta_path, PROGRAM, parent);
        the assembly FASTAs and Flye assembly_info.txt files they point to; the ENA chromosome lists
Writes: validation/genome_quality/topology_per_genome.tsv (tracked) and its copy under results/validation/
"""
import csv, glob, gzip, os, sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENA = REPO / "data/metadata/ena_submission"
OUT = REPO / "validation/genome_quality/topology_per_genome.tsv"
MIRROR = REPO / "results/validation/genome_quality/topology_per_genome.tsv"


def read_tsv(p):
    with open(p, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def headers(fasta):
    op = gzip.open if str(fasta).endswith(".gz") else open
    with op(fasta, "rt") as fh:
        return [line[1:].split()[0] for line in fh if line.startswith(">")]


_info_cache = {}


def flye_circular(parent_fasta):
    info = Path(os.path.realpath(parent_fasta)).parent / "assembly_info.txt"
    if info not in _info_cache:
        if not info.exists():
            sys.exit(f"missing {info}")
        _info_cache[info] = {r["#seq_name"]: r["circ."] == "Y" for r in read_tsv(info)}
    return _info_cache[info]


def main():
    assemblies = {r["ASSEMBLYNAME"]: r for r in read_tsv(ENA / "assemblies.tsv")}
    mags = {r["genome_id"]: r for r in read_tsv(ENA / "mags.tsv")}
    rows, by_type = [], Counter()
    for r in read_tsv(REPO / "catalogue.tsv"):
        gid = r["genome_id"]
        if gid in mags:
            m = mags[gid]
            fasta, program, kind = m["fasta_path"], m["PROGRAM"], "bin"
            parent = assemblies[m["parent_assembly_name"]]["fasta_path"]
        else:
            a = assemblies.get(gid) or assemblies.get(f"{gid}_assembly")
            if a is None:
                sys.exit(f"{gid}: not in assemblies.tsv or mags.tsv")
            fasta, program, kind = a["fasta_path"], a["PROGRAM"], "single-organism assembly"
            parent = fasta
        contigs = headers(fasta)
        if program.startswith("hifiasm"):
            circ = [c.endswith("c") for c in contigs]
        elif program.startswith("Flye"):
            flags = flye_circular(parent)
            circ = [flags[c] for c in contigs]
        else:
            sys.exit(f"{gid}: unknown assembler {program}")
        n, nc = len(contigs), sum(circ)
        topology = "circular_single_contig" if n == 1 and nc == 1 else "linear_single_contig" if n == 1 else "multiple_contigs"
        rows.append({"genome_id": gid, "assembler": program, "n_contigs": n, "n_circular_contigs": nc, "topology": topology})
        by_type[(kind, r["quality_tier"], topology)] += 1

    # ENA chromosome lists (one per single-contig single-organism assembly) must agree with the flags.
    flag_by_name = {}
    for row in rows:
        for name in (row["genome_id"], f'{row["genome_id"]}_assembly'):
            flag_by_name[name] = row["topology"]
    mismatches, n_lists = [], 0
    for p in glob.glob(str(ENA / "manifests/assemblies/chromlists/*.chromlist.gz")):
        name = Path(p).name.replace(".chromlist.gz", "")
        with gzip.open(p, "rt") as fh:
            ena = {"Circular-Chromosome": "circular_single_contig", "Linear-Chromosome": "linear_single_contig"}[fh.readline().split("\t")[2].strip()]
        n_lists += 1
        if flag_by_name.get(name) != ena:
            mismatches.append((name, ena, flag_by_name.get(name)))
    if mismatches:
        sys.exit(f"ENA chromosome lists disagree with the assembler flags: {mismatches}")

    rows.sort(key=lambda x: x["genome_id"])
    for p in (OUT, MIRROR):
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n")
            w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} genomes; {n_lists} ENA chromosome lists all agree with the assembler flags -> {OUT}")
    for (kind, tier, topo), c in sorted(by_type.items()):
        print(f"{kind}\t{tier}\t{topo}\t{c}")
    multi = [r for r in rows if r["topology"] == "multiple_contigs"]
    print(f"multiple_contigs: {len(multi)} genomes, of which {sum(1 for r in multi if r['n_circular_contigs'] == r['n_contigs'])} have every contig circular "
          f"and {sum(1 for r in multi if r['n_circular_contigs'] > 0)} have at least one circular contig")


if __name__ == "__main__":
    main()

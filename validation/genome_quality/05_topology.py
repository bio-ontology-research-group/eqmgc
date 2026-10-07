#!/usr/bin/env python3
"""Circularization criteria, per catalogue genome and per contig, from the assembler's own contig flags.

hifiasm marks a circular contig with a trailing `c` in its name (`ptg000001c`) and a linear one with `l`;
Flye records `circ.` Y/N per contig in `assembly_info.txt` next to the assembly. A bin inherits the flags
of its contigs from the parent assembly. A genome counts as a closed circular genome when it is one contig
and that contig is flagged circular. Multi-contig genomes are classed by where the circular contigs sit:
`circular_largest_contig` (the largest contig is circular: a closed chromosome plus further contigs),
`circular_minor_contigs` (circular contigs only among the smaller ones), `no_circular_contig`.
The ENA chromosome lists submitted for the single-contig single-organism assemblies must agree with these
flags; the script stops if any disagrees.

Usage:  python3 validation/genome_quality/05_topology.py
Reads:  catalogue.tsv; data/metadata/ena_submission/{assemblies,mags}.tsv (fasta_path, PROGRAM, parent);
        the assembly FASTAs and Flye assembly_info.txt files they point to; the ENA chromosome lists
Writes: validation/genome_quality/topology_per_genome.tsv and topology_per_contig.tsv (tracked) and their
        copies under results/validation/genome_quality/
"""
import csv, glob, gzip, os, sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENA = REPO / "data/metadata/ena_submission"
OUT_DIR = REPO / "validation/genome_quality"
MIRROR_DIR = REPO / "results/validation/genome_quality"
PER_GENOME = "topology_per_genome.tsv"
PER_CONTIG = "topology_per_contig.tsv"


def read_tsv(p):
    with open(p, newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def contigs_with_length(fasta):
    """[(name, length_bp)] in file order."""
    op = gzip.open if str(fasta).endswith(".gz") else open
    out, name, length = [], None, 0
    with op(fasta, "rt") as fh:
        for line in fh:
            if line.startswith(">"):
                if name is not None:
                    out.append((name, length))
                name, length = line[1:].split()[0], 0
            else:
                length += len(line.strip())
    if name is not None:
        out.append((name, length))
    return out


_info_cache = {}


def flye_circular(parent_fasta):
    info = Path(os.path.realpath(parent_fasta)).parent / "assembly_info.txt"
    if info not in _info_cache:
        if not info.exists():
            sys.exit(f"missing {info}")
        _info_cache[info] = {r["#seq_name"]: r["circ."] == "Y" for r in read_tsv(info)}
    return _info_cache[info]


def classify(contigs):
    """contigs = [(name, length, circular)] -> topology class."""
    n, nc = len(contigs), sum(c for _, _, c in contigs)
    if n == 1:
        return "circular_single_contig" if nc == 1 else "linear_single_contig"
    if nc == 0:
        return "no_circular_contig"
    largest = max(contigs, key=lambda t: t[1])
    return "circular_largest_contig" if largest[2] else "circular_minor_contigs"


def main():
    assemblies = {r["ASSEMBLYNAME"]: r for r in read_tsv(ENA / "assemblies.tsv")}
    mags = {r["genome_id"]: r for r in read_tsv(ENA / "mags.tsv")}
    rows, contig_rows, by_type = [], [], Counter()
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
        named = contigs_with_length(fasta)
        if program.startswith("hifiasm"):
            contigs = [(c, L, c.endswith("c")) for c, L in named]
        elif program.startswith("Flye"):
            flags = flye_circular(parent)
            contigs = [(c, L, flags[c]) for c, L in named]
        else:
            sys.exit(f"{gid}: unknown assembler {program}")
        total = sum(L for _, L, _ in contigs)
        circ_bp = sum(L for _, L, c in contigs if c)
        largest = max(contigs, key=lambda t: t[1])
        topology = classify(contigs)
        rows.append({"genome_id": gid, "assembler": program, "n_contigs": len(contigs),
                     "n_circular_contigs": sum(c for _, _, c in contigs), "total_bp": total,
                     "largest_contig_bp": largest[1], "largest_contig_circular": str(largest[2]).lower(),
                     "circular_fraction": f"{circ_bp / total:.4f}", "topology": topology})
        for name, L, c in contigs:
            contig_rows.append({"genome_id": gid, "contig": name, "length_bp": L, "circular": str(c).lower()})
        by_type[(kind, topology)] += 1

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
    contig_rows.sort(key=lambda x: (x["genome_id"], -int(x["length_bp"]), x["contig"]))
    for fname, data in ((PER_GENOME, rows), (PER_CONTIG, contig_rows)):
        for d in (OUT_DIR, MIRROR_DIR):
            d.mkdir(parents=True, exist_ok=True)
            with open(d / fname, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n")
                w.writeheader(); w.writerows(data)
    print(f"{len(rows)} genomes, {len(contig_rows)} contigs; {n_lists} ENA chromosome lists all agree with the assembler flags -> {OUT_DIR}")
    for (kind, topo), c in sorted(by_type.items()):
        print(f"{kind}\t{topo}\t{c}")
    for kind in ("single-organism assembly", "bin"):
        sel = [r for r in rows if r["topology"] == "circular_largest_contig" and
               ((r["genome_id"] in mags) == (kind == "bin"))]
        if sel:
            fr = sorted(float(r["circular_fraction"]) for r in sel)
            print(f"{kind}: circular_largest_contig n={len(sel)}, median circular fraction {fr[len(fr) // 2]:.3f}")


if __name__ == "__main__":
    main()

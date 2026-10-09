#!/usr/bin/env python3
"""
Build per-cluster PGGB input bundles.

For each qualifying cluster (>=3 members) from qualifying_clusters.tsv:
  1. Look up each member's FASTA path:
       - MAGs    → data/metadata/ena_submission/mags.tsv      (col fasta_path)
       - Isolates → data/metadata/ena_submission/assemblies.tsv (col fasta_path)
  2. Stream the FASTA and rewrite every contig header to PanSN format:
       >{genome_id}#1#{original_contig_name}
     PanSN = PanGenome Sequence Naming. <sample>#<haplotype>#<contig>.
     Bacteria are haploid; we use haplotype id 1 for every genome.
  3. Concatenate all members into one gzipped bundle:
       results/pangenome/inputs/<SC_NNN>/<SC_NNN>.fa.gz
     Representative genome first, other members appended in stable alphabetical order of
     genome_id. PGGB is reference-free (all-versus-all alignment); input order only sets node
     numbering and the layout; VCFs are called against the representative path by name (-V).
  4. Write members.tsv next to the bundle: genome_id, source_path, n_contigs, total_length.

Run from the repo root:
  python pipeline/04_pangenome/02_prepare_fastas.py
"""

import csv
import gzip
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
QUAL = REPO / "results/pangenome/qualifying_clusters.tsv"
ASSEMBLIES = REPO / "data/metadata/ena_submission/assemblies.tsv"
MAGS       = REPO / "data/metadata/ena_submission/mags.tsv"
INPUTS_DIR = REPO / "results/pangenome/inputs"


def load_fasta_paths():
    """Return two dicts: {sample_alias: path} for isolate assemblies and {genome_id: path} for MAGs."""
    isolate_paths = {}
    with open(ASSEMBLIES, newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("ASSEMBLY_TYPE", "").strip() == "clone or isolate":
                isolate_paths[row["sample_alias"].strip()] = row["fasta_path"].strip()
    mag_paths = {}
    with open(MAGS, newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            mag_paths[row["genome_id"].strip()] = row["fasta_path"].strip()
    return isolate_paths, mag_paths


def resolve_path(genome_id, isolate_paths, mag_paths):
    """MAGs and isolates have disjoint genome_id namespaces in the catalogue."""
    if genome_id in mag_paths:
        return mag_paths[genome_id]
    if genome_id in isolate_paths:
        return isolate_paths[genome_id]
    raise KeyError(f"no FASTA path for genome_id={genome_id!r}")


def open_fasta(path):
    """Open .fa or .fa.gz for reading text."""
    if path.endswith(".gz"):
        return gzip.open(path, "rt")
    return open(path, "rt")


def stream_pansn(genome_id, src_path, dst_handle):
    """Stream src FASTA, prefix each header with `{genome_id}#1#`. Return (n_contigs, total_length)."""
    n = 0
    total = 0
    cur_len = 0
    with open_fasta(src_path) as fh:
        for line in fh:
            if line.startswith(">"):
                if cur_len:
                    total += cur_len
                    cur_len = 0
                # original contig name (everything after >, up to first whitespace)
                orig = line[1:].split()[0]
                dst_handle.write(f">{genome_id}#1#{orig}\n")
                n += 1
            else:
                dst_handle.write(line)
                cur_len += len(line.strip())
    total += cur_len
    return n, total


def main():
    isolate_paths, mag_paths = load_fasta_paths()
    print(f"Loaded {len(isolate_paths)} isolate FASTA paths + {len(mag_paths)} MAG FASTA paths")

    with open(QUAL, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))

    INPUTS_DIR.mkdir(parents=True, exist_ok=True)

    for row in rows:
        cid = row["cluster_id"]
        members = row["member_genome_ids"].split(",")
        out_dir = INPUTS_DIR / cid
        out_dir.mkdir(parents=True, exist_ok=True)
        bundle = out_dir / f"{cid}.fa.gz"
        members_tsv = out_dir / "members.tsv"

        records = []
        with gzip.open(bundle, "wt") as gz:
            for genome_id in members:
                src = resolve_path(genome_id, isolate_paths, mag_paths)
                n, length = stream_pansn(genome_id, src, gz)
                records.append((genome_id, src, n, length))

        with open(members_tsv, "w", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(["genome_id", "source_path", "n_contigs", "total_length_bp"])
            for genome_id, src, n, length in records:
                w.writerow([genome_id, src, n, length])

        print(f"{cid}: {len(records)} genomes, "
              f"{sum(r[2] for r in records)} contigs, "
              f"{sum(r[3] for r in records):,} bp → {bundle.name}")


if __name__ == "__main__":
    sys.exit(main())

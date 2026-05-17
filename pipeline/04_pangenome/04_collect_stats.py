#!/usr/bin/env python3
"""
Collect per-cluster graph statistics from PGGB outputs.

For each qualifying cluster, locate the final smooth GFA in
results/pangenome/graphs/<SC_NNN>/ and report basic graph stats (nodes, edges,
paths, total sequence length, max node length).

Writes:
  results/pangenome/graph_stats.tsv

Run after step 03 has completed (interactive — fast; no SLURM needed):
  python pipeline/04_pangenome/04_collect_stats.py
"""

import csv
import gzip
import sys
from pathlib import Path
from typing import Optional

REPO = Path(__file__).resolve().parents[2]
QUAL = REPO / "results/pangenome/qualifying_clusters.tsv"
GRAPHS = REPO / "results/pangenome/graphs"
OUT = REPO / "results/pangenome/graph_stats.tsv"


def find_final_gfa(graph_dir: Path) -> Optional[Path]:
    """PGGB writes several intermediate GFAs; the final one ends with .smooth.final.gfa."""
    cands = sorted(graph_dir.glob("*.smooth.final.gfa")) + sorted(graph_dir.glob("*smooth.final.gfa"))
    if cands:
        return cands[0]
    # PGGB version variations: some emit *.gfa as the final
    cands = sorted(graph_dir.glob("*.gfa"))
    return cands[-1] if cands else None


def gfa_stats(path: Path):
    """Pass over the GFA, count S (segments), L (links), P (paths), total seq length."""
    n_s = n_l = n_p = 0
    total_seq = 0
    max_seg = 0
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as fh:
        for line in fh:
            if not line:
                continue
            tag = line[0]
            if tag == "S":
                parts = line.rstrip().split("\t")
                if len(parts) >= 3:
                    seq = parts[2]
                    seq_len = len(seq) if seq != "*" else 0
                    n_s += 1
                    total_seq += seq_len
                    if seq_len > max_seg:
                        max_seg = seq_len
            elif tag == "L":
                n_l += 1
            elif tag == "P":
                n_p += 1
    return n_s, n_l, n_p, total_seq, max_seg


def main():
    with open(QUAL, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))

    with open(OUT, "w", newline="") as out:
        w = csv.writer(out, delimiter="\t")
        w.writerow(["cluster_id", "n_members", "gfa_path", "status",
                    "n_segments", "n_links", "n_paths",
                    "total_sequence_bp", "max_segment_bp"])
        n_ok = n_missing = 0
        for row in rows:
            cid = row["cluster_id"]
            n_mem = int(row["n_members"])
            gfa = find_final_gfa(GRAPHS / cid)
            if not gfa or not gfa.exists():
                w.writerow([cid, n_mem, "", "MISSING", "", "", "", "", ""])
                n_missing += 1
                continue
            n_s, n_l, n_p, total_seq, max_seg = gfa_stats(gfa)
            w.writerow([cid, n_mem, str(gfa.relative_to(REPO)), "OK",
                        n_s, n_l, n_p, total_seq, max_seg])
            n_ok += 1

    print(f"Wrote {OUT}")
    print(f"  OK:      {n_ok}")
    print(f"  MISSING: {n_missing}")


if __name__ == "__main__":
    sys.exit(main())

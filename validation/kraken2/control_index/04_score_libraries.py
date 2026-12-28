#!/usr/bin/env python3
"""Species-level gain of the merge rule on real reads, with the RAK-PR index and with the control index.

Replays the merge rule of 04_merge_perread.py on the per-read calls of 03_classify_libraries.sh and
splits the reads that gain a species-level call as 08_split_refinement.py does: refined or rescued,
to a node minted for RAK-PR or to a species already in GTDB. Rates are per library (percent of read
pairs), then mean and median over libraries.

Reads:  results/validation/kraken2/control_libraries/{gtdb,eq,control}.kraken2.output.gz
        results/validation/kraken2/custom_db/taxonomy/nodes.dmp, custom_db/genome_taxid_map.tsv
Writes: results/validation/kraken2/control_libraries/{per_library.tsv,summary.md}; tracked copies beside this script
"""
from pathlib import Path
import csv, gzip, shutil, statistics
from collections import defaultdict, Counter

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "results/validation/kraken2/control_libraries"
DB = REPO / "results/validation/kraken2/custom_db"
HERE = Path(__file__).resolve().parent
RANK_DEPTH = {"root": 0, "domain": 1, "superkingdom": 1, "phylum": 2, "class": 3, "order": 4,
              "family": 5, "genus": 6, "species": 7}


def main():
    parent, rank = {}, {}
    with open(DB / "taxonomy/nodes.dmp") as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            parent[int(f[0])] = int(f[1]); rank[int(f[0])] = f[2]
    tmap = list(csv.DictReader(open(DB / "genome_taxid_map.tsv"), delimiter="\t"))
    minted = {int(r["taxid"]) for r in tmap if r["match_type"] != "species_exact"}
    lin_cache = {}

    def lineage(t):
        if t not in lin_cache:
            out, x = [], t
            while x in parent and x != parent[x]:
                out.append(x); x = parent[x]
            out.append(x); lin_cache[t] = out
        return lin_cache[t]

    def depth(t):
        return -1 if t == 0 else RANK_DEPTH.get(rank.get(t, ""), 7)

    def at_species(t):
        return t != 0 and any(rank.get(x) == "species" for x in lineage(t))

    def calls(name):
        with gzip.open(OUT / f"{name}.kraken2.output.gz", "rt") as fh:
            for line in fh:
                f = line.split("\t")
                yield f[1], int(f[2])

    c = defaultdict(Counter)                       # Kraken2 writes calls in input order: the three files run in step
    for (rid, g), (rid_e, e_eq), (rid_c, e_ctrl) in zip(calls("gtdb"), calls("eq"), calls("control")):
        assert rid == rid_e == rid_c, f"read order differs at {rid}"
        lib = rid.split("|", 1)[0]
        c[lib]["pairs"] += 1
        c[lib]["gtdb_species"] += at_species(g)
        for arm, e in (("eq", e_eq), ("control", e_ctrl)):
            if e == 0 or at_species(g) or not at_species(e):
                continue
            if g == 0:
                kind = "rescued"
            elif depth(e) > depth(g) and g in lineage(e):
                kind = "refined"
            else:
                continue
            target = "minted" if any(x in minted for x in lineage(e)) else "in_gtdb"
            c[lib][f"{arm}_{kind}_{target}"] += 1
    keys = ["gtdb_species"] + [f"{a}_{k}_{t}" for a in ("eq", "control") for k in ("refined", "rescued") for t in ("minted", "in_gtdb")]
    rows = [{"library": lib, "pairs": v["pairs"], **{k: v[k] for k in keys}} for lib, v in sorted(c.items())]
    with open(OUT / "per_library.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    shutil.copy(OUT / "per_library.tsv", HERE / "per_library.tsv")
    lines = [f"# Species-level gain on real reads: RAK-PR index against the control index (n = {len(rows)} libraries, "
             f"{sum(r['pairs'] for r in rows):,} read pairs)", "",
             "| quantity (% of read pairs per library) | mean | median |", "|---|---|---|"]
    for k in keys:
        v = [100 * r[k] / r["pairs"] for r in rows]
        lines.append(f"| {k} | {statistics.mean(v):.4f} | {statistics.median(v):.4f} |")
    for a in ("eq", "control"):
        v = [100 * sum(r[f"{a}_{k}_{t}"] for k in ("refined", "rescued") for t in ("minted", "in_gtdb")) / r["pairs"] for r in rows]
        lines.append(f"| {a}: total species-level gain | {statistics.mean(v):.4f} | {statistics.median(v):.4f} |")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n"); shutil.copy(OUT / "summary.md", HERE / "libraries_summary.md")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

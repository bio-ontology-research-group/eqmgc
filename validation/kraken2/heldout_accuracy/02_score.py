#!/usr/bin/env python3
"""Score the held-out classifications against the known origin of every simulated read.

Arms: GTDB alone (g) and GTDB + RAK-PR under the merge rule of 04_merge_perread.py (m):
  g == 0 and e != 0                                      -> e   (rescued)
  e != 0, depth(e) > depth(g), e descends from g         -> e   (refined)
  otherwise                                              -> g
Verdict of a taxid t for a read whose true species is S (genus G):
  unclassified  t == 0
  species       t == S
  genus         t == G, or t is another species/strain under G     (right genus, not the species)
  higher        t is an ancestor of G                               (correct but less specific)
  wrong         anything else
Endpoints per cluster x seed and pooled, matched (species_exact) and unmatched clusters separately:
  species accuracy = species / total; genus accuracy = (species + genus) / total;
  species precision = species / reads assigned at species rank; wrong rate = wrong / total;
  paired gain = merged - gtdb on each of them.

Reads:  results/validation/kraken2/heldout_accuracy/{gtdb,eq}.kraken2.output.gz
        results/validation/reference_utility/holdout_truth.tsv
        results/validation/kraken2/custom_db/taxonomy/nodes.dmp
Writes: results/validation/kraken2/heldout_accuracy/per_readset.tsv   (one row per cluster x seed x arm)
        results/validation/kraken2/heldout_accuracy/summary.md
        validation/kraken2/heldout_accuracy/per_readset.tsv           (tracked copy of the result table)
"""
from pathlib import Path
import csv, gzip, statistics
from collections import defaultdict, Counter

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "results/validation/kraken2/heldout_accuracy"
TRUTH = REPO / "results/validation/reference_utility/holdout_truth.tsv"
NODES = REPO / "results/validation/kraken2/custom_db/taxonomy/nodes.dmp"
TRACKED = REPO / "validation/kraken2/heldout_accuracy/per_readset.tsv"
RANK_DEPTH = {"root": 0, "domain": 1, "superkingdom": 1, "phylum": 2, "class": 3, "order": 4,
              "family": 5, "genus": 6, "species": 7}


def load_nodes():
    parent, rank = {}, {}
    with open(NODES) as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            parent[int(f[0])] = int(f[1]); rank[int(f[0])] = f[2]
    return parent, rank


def lineage(t, parent):
    out = []
    while t in parent and t != parent[t]:
        out.append(t); t = parent[t]
    out.append(t)
    return out


def depth(t, rank):
    return -1 if t == 0 else RANK_DEPTH.get(rank.get(t, ""), 7)


def merge(g, e, parent, rank):
    if g == 0 and e == 0:
        return 0
    if g == 0:
        return e
    if e != 0 and depth(e, rank) > depth(g, rank) and g in lineage(e, parent):
        return e
    return g


def verdict(t, S, G, parent, rank):
    if t == 0:
        return "unclassified"
    if t == S:
        return "species"
    lin = lineage(t, parent)
    if G is not None and (t == G or G in lin):
        return "genus"
    if t in lineage(S, parent):
        return "higher"
    return "wrong"


def read_calls(path):
    calls = {}
    with gzip.open(path, "rt") as fh:
        for line in fh:
            f = line.split("\t")
            calls[f[1]] = int(f[2])
    return calls


def main():
    parent, rank = load_nodes()
    truth = {r["cluster"]: r for r in csv.DictReader(open(TRUTH), delimiter="\t")}
    g_calls = read_calls(OUT / "gtdb.kraken2.output.gz")
    e_calls = read_calls(OUT / "eq.kraken2.output.gz")
    counts = defaultdict(Counter)          # (readset, arm) -> verdict counts
    at_species = defaultdict(Counter)      # (readset, arm) -> reads assigned at species rank
    for rid, g in g_calls.items():
        readset = rid.split("|", 1)[0]
        cluster = readset.split(".s")[0]
        S = int(truth[cluster]["species_taxid"]); G = int(truth[cluster]["genus_taxid"] or 0) or None
        e = e_calls.get(rid, 0)
        m = merge(g, e, parent, rank)
        for arm, t in (("gtdb", g), ("merged", m)):
            counts[(readset, arm)][verdict(t, S, G, parent, rank)] += 1
            if t != 0 and rank.get(t) == "species":
                at_species[(readset, arm)]["n"] += 1
                at_species[(readset, arm)]["correct"] += (t == S)
    rows = []
    for (readset, arm), c in sorted(counts.items()):
        cluster, seed = readset.split(".s")
        tot = sum(c.values()); sp = c["species"]; ge = c["genus"]
        ns = at_species[(readset, arm)]["n"]
        rows.append({"cluster": cluster, "seed": seed, "arm": arm, "match_type": truth[cluster]["match_type"],
                     "n_reads": tot, "species": sp, "genus": ge, "higher": c["higher"], "wrong": c["wrong"],
                     "unclassified": c["unclassified"],
                     "species_acc": round(sp / tot, 5), "genus_acc": round((sp + ge) / tot, 5),
                     "species_precision": round(at_species[(readset, arm)]["correct"] / ns, 5) if ns else "",
                     "wrong_rate": round(c["wrong"] / tot, 5), "unclassified_rate": round(c["unclassified"] / tot, 5)})
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    for path in (OUT / "per_readset.tsv", TRACKED):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)

    # summary: paired gains per cluster (mean over seeds), by stratum; pooled counts
    lines = ["# Held-out classification accuracy: GTDB alone vs GTDB + RAK-PR (merge rule)", ""]
    for stratum in ("species_exact", "novel"):
        sel = [r for r in rows if (r["match_type"] == "species_exact") == (stratum == "species_exact")]
        clusters = sorted({r["cluster"] for r in sel})
        if not clusters:
            continue
        lines.append(f"## {'GTDB-matched clusters' if stratum == 'species_exact' else 'GTDB-unmatched clusters'} (n = {len(clusters)}, seeds pooled per cluster)")
        lines.append("")
        lines.append("| metric | GTDB alone (median) | merged (median) | paired gain, median [min, max] pp |")
        lines.append("|---|---|---|---|")
        for metric in ("species_acc", "genus_acc", "wrong_rate", "unclassified_rate"):
            per = {}
            for cl in clusters:
                for arm in ("gtdb", "merged"):
                    vals = [float(r[metric]) for r in sel if r["cluster"] == cl and r["arm"] == arm]
                    per[(cl, arm)] = statistics.mean(vals)
            gains = [100 * (per[(cl, "merged")] - per[(cl, "gtdb")]) for cl in clusters]
            lines.append(f"| {metric} | {100 * statistics.median(per[(cl, 'gtdb')] for cl in clusters):.2f} % | "
                         f"{100 * statistics.median(per[(cl, 'merged')] for cl in clusters):.2f} % | "
                         f"{statistics.median(gains):+.2f} [{min(gains):+.2f}, {max(gains):+.2f}] |")
        pooled = {arm: Counter() for arm in ("gtdb", "merged")}
        for r in sel:
            for k in ("n_reads", "species", "genus", "wrong", "unclassified"):
                pooled[r["arm"]][k] += int(r[k])
        lines.append("")
        lines.append("Pooled reads: " + "; ".join(
            f"{arm}: species {100 * pooled[arm]['species'] / pooled[arm]['n_reads']:.2f} %, genus-or-better "
            f"{100 * (pooled[arm]['species'] + pooled[arm]['genus']) / pooled[arm]['n_reads']:.2f} %, wrong "
            f"{100 * pooled[arm]['wrong'] / pooled[arm]['n_reads']:.2f} %, unclassified "
            f"{100 * pooled[arm]['unclassified'] / pooled[arm]['n_reads']:.2f} % (n = {pooled[arm]['n_reads']:,})"
            for arm in ("gtdb", "merged")))
        lines.append("")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

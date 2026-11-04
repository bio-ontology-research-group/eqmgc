#!/usr/bin/env python3
"""Paired comparison of the two arms (§5.3 primary endpoint).

Per cluster (seeds nested): gain in correctly placed reads, supplemented minus external, in percentage
points of all simulated reads and as additional correct placements per million reads; correct base
fraction and precision alongside. Reported for GTDB-matched and unmatched clusters separately, with
per-cluster rows, medians, pooled counts with denominators, and the spread across seeds.

Reads:  results/validation/reference_utility/{external,supplemented}.per_readset.tsv
Writes: results/validation/reference_utility/placement_gain_per_cluster.tsv, summary.md
        validation/reference_utility/placement_gain_per_cluster.tsv (tracked copy)
"""
import csv, statistics
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "results/validation/reference_utility"
TRACKED = REPO / "validation/reference_utility/placement_gain_per_cluster.tsv"
METRICS = ("correct_frac", "correct_base_frac", "precision")


def load(arm):
    d = defaultdict(dict)
    for r in csv.DictReader(open(OUT / f"{arm}.per_readset.tsv"), delimiter="\t"):
        d[r["cluster"]][r["seed"]] = r
    return d


def main():
    ext, sup = load("external"), load("supplemented")
    rows = []
    for cluster in sorted(ext):
        seeds = sorted(set(ext[cluster]) & set(sup[cluster]))
        if not seeds:
            continue
        row = {"cluster": cluster, "match_type": ext[cluster][seeds[0]]["match_type"], "n_seeds": len(seeds),
               "n_reads_per_seed": ext[cluster][seeds[0]]["n_reads"]}
        def metric(table, s, m):
            r = table[cluster][s]
            if m == "precision":   # correct over correct, wrong and ambiguous placements
                d = int(r["correct"]) + int(r["wrong"]) + int(r["ambiguous"])
                return int(r["correct"]) / d if d else 0.0
            return float(r[m] or 0)
        for m in METRICS:
            e = [metric(ext, s, m) for s in seeds]; u = [metric(sup, s, m) for s in seeds]
            gains = [100 * (b - a) for a, b in zip(e, u)]
            row[f"external_{m}"] = round(statistics.mean(e), 5); row[f"supplemented_{m}"] = round(statistics.mean(u), 5)
            row[f"gain_pp_{m}"] = round(statistics.mean(gains), 3)
            row[f"gain_pp_{m}_seed_range"] = f"{min(gains):+.3f}..{max(gains):+.3f}"
        row["gain_per_million_correct"] = round(10000 * row["gain_pp_correct_frac"], 0)
        for k in ("correct", "wrong", "ambiguous", "unscorable", "filter_failing", "unmapped", "n_reads"):
            row[f"external_{k}"] = sum(int(ext[cluster][s][k]) for s in seeds)
            row[f"supplemented_{k}"] = sum(int(sup[cluster][s][k]) for s in seeds)
        rows.append(row)
    cols = list(rows[0].keys())
    for path in (OUT / "placement_gain_per_cluster.tsv", TRACKED):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)

    lines = ["# Reference utility: external (GTDB r226 bacterial representatives) vs external + RAK-PR", ""]
    for stratum, label in (("species_exact", "GTDB-matched clusters"), ("novel", "GTDB-unmatched clusters"), ("all", "all clusters")):
        sel = [r for r in rows if stratum == "all" or (r["match_type"] == "species_exact") == (stratum == "species_exact")]
        if not sel:
            continue
        lines += [f"## {label} (n = {len(sel)})", "", "| metric | external, median | supplemented, median | paired gain, median [min, max] pp |", "|---|---|---|---|"]
        for m in METRICS:
            g = [r[f"gain_pp_{m}"] for r in sel]
            lines.append(f"| {m} | {100 * statistics.median(r[f'external_{m}'] for r in sel):.2f} % | "
                         f"{100 * statistics.median(r[f'supplemented_{m}'] for r in sel):.2f} % | "
                         f"{statistics.median(g):+.2f} [{min(g):+.2f}, {max(g):+.2f}] |")
        pooled = {}
        for arm in ("external", "supplemented"):
            n = sum(r[f"{arm}_n_reads"] for r in sel); c = sum(r[f"{arm}_correct"] for r in sel)
            w_ = sum(r[f"{arm}_wrong"] for r in sel) + sum(r[f"{arm}_ambiguous"] for r in sel)   # precision: ambiguous placements count as errors
            pooled[arm] = (c, w_, n)
        ce, we, ne = pooled["external"]; cs, ws, ns = pooled["supplemented"]
        lines += ["", f"Pooled: external {ce:,}/{ne:,} correct ({100 * ce / ne:.2f} %, precision {100 * ce / max(ce + we, 1):.2f} %); "
                  f"supplemented {cs:,}/{ns:,} correct ({100 * cs / ns:.2f} %, precision {100 * cs / max(cs + ws, 1):.2f} %); "
                  f"gain {100 * (cs / ns - ce / ne):+.2f} pp = {1e6 * (cs / ns - ce / ne):+,.0f} additional correct placements per million reads.", ""]
        lines += ["Ambiguous / unscorable / filter-failing / unmapped, pooled: " + "; ".join(
            f"{arm} {sum(r[f'{arm}_ambiguous'] for r in sel):,} / {sum(r[f'{arm}_unscorable'] for r in sel):,} / "
            f"{sum(r[f'{arm}_filter_failing'] for r in sel):,} / {sum(r[f'{arm}_unmapped'] for r in sel):,}" for arm in ("external", "supplemented")), ""]
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Does the real-read placement gain (step 8) appear where the catalogue's species occur in the soil?

Independent presence signal: the soil MAG catalogue of the companion survey (5,438 species representatives,
relative abundance per library from read mapping). 25 of those representatives share a species with a
cultured genome (skani ANI >= 95 %, `shared_species.tsv` of the overlap analysis). Per library, the summed
relative abundance of those 25 species is compared with the paired real-read gain, supplemented minus
external, from step 8.

Usage:  python3 validation/reference_utility/11_gain_vs_shared_abundance.py
Reads:  results/validation/reference_utility/{external,supplemented}.real_yield.tsv
        $MAG_ABUNDANCE (representatives x libraries, relative abundance in percent), $MAG_SAMPLE_DESIGN (sample_id, site)
        $SHARED_SPECIES (cultured_genome, mag_rep, mag_gtdb, ...)
Writes: results/validation/reference_utility/gain_vs_shared_abundance.tsv and a tracked copy here
        (library, site, external_accepted_pct, supplemented_accepted_pct, gain_pp, shared_species_abundance_pct, top_shared_species)
"""
import csv, os, statistics as st
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "results/validation/reference_utility"
ROB = "/ibex/scratch/projects/c2014/rob/metagenomics/10_thermal/abundance"
ABUND = os.environ.get("MAG_ABUNDANCE", f"{ROB}/rep_relative_abundance.tsv")
DESIGN = os.environ.get("MAG_SAMPLE_DESIGN", f"{ROB}/sample_design.tsv")
SHARED = os.environ.get("SHARED_SPECIES", "/ibex/project/c2014/alelopezv/eqmags_poc/05_rakpr_overlap/results/shared_species.tsv")
N_READS = 2_000_000                                  # 1 M pairs per library


def load_yield(p):
    return {r[0]: int(r[2]) for r in csv.reader(open(p), delimiter="\t") if r[0] != "library" and len(r) == 4}


def spearman(x, y):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = rank(x), rank(y); n = len(x)
    return 1 - 6 * sum((a - b) ** 2 for a, b in zip(rx, ry)) / (n * (n * n - 1))


def main():
    ext, sup = load_yield(OUT / "external.real_yield.tsv"), load_yield(OUT / "supplemented.real_yield.tsv")
    def label(tax):                                   # most specific named rank, e.g. "g__Bacillus" for an unnamed species
        return next((x for x in reversed(tax.split(";")) if len(x) > 3), tax)
    shared_tax = {r["mag_rep"]: label(r["mag_gtdb"]) for r in csv.DictReader(open(SHARED), delimiter="\t")}
    site = {r["sample_id"]: r["site"] for r in csv.DictReader(open(DESIGN), delimiter="\t")}
    per_lib = defaultdict(dict)
    with open(ABUND) as fh:
        samples = next(fh).rstrip("\n").split("\t")[1:]
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if f[0] in shared_tax:
                for s, v in zip(samples, f[1:]):
                    per_lib[s][f[0]] = float(v) if v not in ("", "NA") else 0.0
    rows = []
    for lib in sorted(set(ext) & set(sup) & set(samples)):
        ab = per_lib[lib]; total = sum(ab.values())
        top = sorted(ab.items(), key=lambda kv: -kv[1])[:2]
        rows.append({"library": lib, "site": site.get(lib, ""),
                     "external_accepted_pct": round(100 * ext[lib] / N_READS, 3),
                     "supplemented_accepted_pct": round(100 * sup[lib] / N_READS, 3),
                     "gain_pp": round(100 * (sup[lib] - ext[lib]) / N_READS, 3),
                     "shared_species_abundance_pct": round(total, 4),
                     "top_shared_species": "; ".join(f"{shared_tax[k]} {v:.2f}" for k, v in top if v > 0)})
    for p in (OUT / "gain_vs_shared_abundance.tsv", REPO / "validation/reference_utility/gain_vs_shared_abundance.tsv"):
        with open(p, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    g = [r["gain_pp"] for r in rows]; a = [r["shared_species_abundance_pct"] for r in rows]
    print(f"{len(rows)} libraries; Spearman rho(gain, shared-species abundance) = {spearman(a, g):.3f}")
    print(f"shared-species abundance per library: median {st.median(a):.3f} %, zero in {sum(x == 0 for x in a)} libraries (their median gain {st.median(r['gain_pp'] for r in rows if r['shared_species_abundance_pct'] == 0):+.3f} pp)")
    for lo, hi in ((0, 0.1), (0.1, 1), (1, 5), (5, 100)):
        grp = [r for r in rows if lo <= r["shared_species_abundance_pct"] < hi]
        if grp:
            print(f"abundance {lo} to {hi} %: n = {len(grp)}, median gain {st.median(r['gain_pp'] for r in grp):+.3f} pp, max {max(r['gain_pp'] for r in grp):+.2f}")
    print("libraries with the largest gain:")
    for r in sorted(rows, key=lambda r: -r["gain_pp"])[:6]:
        print(f"  {r['library']} (site {r['site']}): gain {r['gain_pp']:+.2f} pp, shared species {r['shared_species_abundance_pct']:.2f} %: {r['top_shared_species']}")


if __name__ == "__main__":
    main()

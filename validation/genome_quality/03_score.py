#!/usr/bin/env python3
"""Consensus-error check, step 3: per-genome fraction of full-length proteins.

For each predicted protein with a hit, ratio = query length / hit length; a protein is full-length
when the ratio is at least 0.9 (IDEEL: Watson & Warr 2019). Frameshift errors in an unpolished
consensus truncate proteins and lower this fraction; a well-corrected long-read assembly sits above
about 0.9 (short-read reference isolates typically 0.93-0.97). Reported per genome and summarised by
quality tier, cultivation track and assembler; the deposit is not changed.

Reads:  $WORK_DIR/genome_quality_work/hits/<genome_id>.tsv (step 2), catalogue.tsv,
        data/metadata/ena_submission/{assemblies,mags}.tsv (PROGRAM per genome)
Writes: results/validation/genome_quality/fulllength_per_genome.tsv, summary.md
        validation/genome_quality/fulllength_per_genome.tsv (tracked copy)
"""
from pathlib import Path
import csv, os, statistics
from collections import defaultdict

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("WORK_DIR", REPO / "results/work")) / "genome_quality_work"
OUT = REPO / "results/validation/genome_quality"
TRACKED = REPO / "validation/genome_quality/fulllength_per_genome.tsv"
THRESH = 0.9


def programs():
    prog = {}
    for path, key in ((REPO / "data/metadata/ena_submission/assemblies.tsv", "ASSEMBLYNAME"),
                      (REPO / "data/metadata/ena_submission/mags.tsv", "genome_id")):
        for r in csv.DictReader(open(path), delimiter="\t"):
            prog[r[key].replace("_assembly", "")] = r["PROGRAM"]
    return prog


def main():
    prog = programs()
    rows = []
    if not (WORK / "hits").is_dir() and TRACKED.exists():
        # intermediates already deleted: the tracked per-genome table is the record
        rows = list(csv.DictReader(open(TRACKED), delimiter="\t"))
    for r in ([] if rows else csv.DictReader(open(REPO / "catalogue.tsv"), delimiter="\t")):
        gid = r["genome_id"]
        hits = WORK / "hits" / f"{gid}.tsv"
        faa = WORK / "proteins" / f"{gid}.faa"
        if not hits.exists() or not faa.exists():
            continue
        n_prot = sum(1 for line in open(faa) if line.startswith(">"))
        best = {}
        for h in csv.reader(open(hits), delimiter="\t"):
            if h[0] not in best:                       # first line per query = best hit (max-target-seqs 1)
                best[h[0]] = int(h[4]) / int(h[5])
        n_hit = len(best)
        n_full = sum(v >= THRESH for v in best.values())
        rows.append({"genome_id": gid, "quality_tier": r["quality_tier"], "track": r["batch"],
                     "program": prog.get(gid, ""), "n_proteins": n_prot, "n_with_hit": n_hit,
                     "n_full_length": n_full,
                     "frac_with_hit": round(n_hit / n_prot, 4) if n_prot else "",
                     "frac_full_length": round(n_full / n_hit, 4) if n_hit else ""})
    OUT.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    for path in (OUT / "fulllength_per_genome.tsv", TRACKED):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)

    def summarise(key):
        groups = defaultdict(list)
        for r in rows:
            if r["frac_full_length"] != "":
                groups[r[key]].append(float(r["frac_full_length"]))
        return [(k, len(v), statistics.median(v), min(v), max(v)) for k, v in sorted(groups.items())]

    lines = [f"# Full-length protein fraction (ratio >= {THRESH}, best DIAMOND hit vs Bakta PSC / UniRef90)", "",
             f"{len(rows)} genomes scored.", ""]
    for key, label in (("quality_tier", "quality tier"), ("track", "cultivation track"), ("program", "assembler")):
        lines += [f"## By {label}", "", "| group | n | median | min | max |", "|---|---|---|---|---|"]
        lines += [f"| {k} | {n} | {med:.3f} | {lo:.3f} | {hi:.3f} |" for k, n, med, lo, hi in summarise(key)]
        lines.append("")

    # stratified statistics quoted in the paper: depth, isolate vs bin, GTDB-matched vs unmatched, ten lowest
    def spearman(x, y):
        def rank(v):
            s = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
            for i, j in enumerate(s):
                r[j] = i
            return r
        rx, ry = rank(x), rank(y); mx, my = statistics.mean(rx), statistics.mean(ry)
        den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
        return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / den if den else float("nan")
    cov = {}
    for path, key in ((REPO / "data/metadata/ena_submission/assemblies.tsv", "ASSEMBLYNAME"),
                      (REPO / "data/metadata/ena_submission/mags.tsv", "genome_id")):
        for r in csv.DictReader(open(path), delimiter="\t"):
            if r.get("COVERAGE"):
                cov[r[key].replace("_assembly", "")] = float(r["COVERAGE"])
    single = {r["ASSEMBLYNAME"].replace("_assembly", "") for r in csv.DictReader(open(REPO / "data/metadata/ena_submission/assemblies.tsv"), delimiter="\t")}
    taxmap = {r["genome"]: r["match_type"] for r in csv.DictReader(open(REPO / "results/validation/kraken2/custom_db/genome_taxid_map.tsv"), delimiter="\t")}
    deposit_genomes = list(csv.DictReader(open(REPO / "deposit/genomes.tsv"), delimiter="\t"))
    rep_of_cluster = {r["drep_species_cluster"]: r["genome_id"] for r in deposit_genomes if r["is_representative"] == "true"}
    g2rep = {r["genome_id"]: rep_of_cluster[r["drep_species_cluster"]] for r in deposit_genomes}
    scored = [r for r in rows if r["frac_full_length"] != "" and r["genome_id"] in cov]
    f = [float(r["frac_full_length"]) for r in scored]
    lines += ["## Stratified (quoted in Technical Validation §5.1)", ""]
    lines.append(f"Spearman rho with read depth {spearman(f, [cov[r['genome_id']] for r in scored]):.2f}; "
                 f"with CheckM2 completeness {spearman(f, [float(r['checkm2_completeness']) for r in csv.DictReader(open(REPO / 'catalogue.tsv'), delimiter=chr(9)) if r['genome_id'] in {s['genome_id'] for s in scored}]):.2f}.")
    for lo, hi in ((0, 20), (20, 50), (50, 100), (100, 1e12)):
        sel = [float(r["frac_full_length"]) for r in scored if lo <= cov[r["genome_id"]] < hi]
        if sel:
            lines.append(f"- depth {lo}-{'inf' if hi > 1e9 else hi}x: n = {len(sel)}, median {statistics.median(sel):.3f}")
    hq = [r for r in scored if r["quality_tier"] == "HQ"]
    hq_iso = [float(r["frac_full_length"]) for r in hq if r["genome_id"] in single]
    hq_bin = [float(r["frac_full_length"]) for r in hq if r["genome_id"] not in single]
    lines.append(f"- HQ single-organism assemblies n = {len(hq_iso)} median {statistics.median(hq_iso):.3f}; HQ bins n = {len(hq_bin)} median {statistics.median(hq_bin):.3f}; "
                 f"HQ at or above {THRESH}: {100 * sum(float(r['frac_full_length']) >= THRESH for r in hq) / len(hq):.1f} %")
    for tier in ("HQ", "MQ"):
        for stratum, label in ((True, "GTDB-matched"), (False, "unmatched")):
            sel = [float(r["frac_full_length"]) for r in scored if r["quality_tier"] == tier and (taxmap[g2rep[r["genome_id"]]] == "species_exact") == stratum]
            if sel:
                lines.append(f"- {tier} {label} clusters: n = {len(sel)}, median {statistics.median(sel):.3f}")
    low = sorted(scored, key=lambda r: float(r["frac_full_length"]))[:10]
    lines.append(f"- ten lowest: {min(float(r['frac_full_length']) for r in low):.2f}-{max(float(r['frac_full_length']) for r in low):.2f}, tiers {sorted({r['quality_tier'] for r in low})}, "
                 f"completeness {min(float(c['checkm2_completeness']) for c in csv.DictReader(open(REPO / 'catalogue.tsv'), delimiter=chr(9)) if c['genome_id'] in {r['genome_id'] for r in low}):.0f}-"
                 f"{max(float(c['checkm2_completeness']) for c in csv.DictReader(open(REPO / 'catalogue.tsv'), delimiter=chr(9)) if c['genome_id'] in {r['genome_id'] for r in low}):.0f} %, "
                 f"median depth {statistics.median(cov[r['genome_id']] for r in low):.1f}x")
    lines.append("")

    # control: GTDB r226 representatives of the shared species (04_gtdb_control.sh), same measure
    ctrl_list = OUT / "gtdb_controls.tsv"
    ctrl_hits = WORK / "controls" / "hits"
    ctrl_tracked = REPO / "validation/genome_quality/gtdb_controls_fulllength.tsv"
    crows = []
    if ctrl_list.exists() and not ctrl_hits.is_dir() and ctrl_tracked.exists():
        # intermediates already deleted: the tracked control table is the record
        crows = list(csv.DictReader(open(ctrl_tracked), delimiter="\t"))
    elif ctrl_list.exists() and ctrl_hits.is_dir():
        for r in csv.DictReader(open(ctrl_list), delimiter="\t"):
            hits = ctrl_hits / f"{r['gtdb_accession']}.tsv"; faa = WORK / "controls" / "proteins" / f"{r['gtdb_accession']}.faa"
            if not hits.exists() or not faa.exists():
                continue
            n_prot = sum(1 for line in open(faa) if line.startswith(">"))
            best = {}
            for h in csv.reader(open(hits), delimiter="\t"):
                if h[0] not in best:
                    best[h[0]] = int(h[4]) / int(h[5])
            n_full = sum(v >= THRESH for v in best.values())
            crows.append({"species": r["species"], "gtdb_accession": r["gtdb_accession"], "n_proteins": n_prot,
                          "n_with_hit": len(best), "n_full_length": n_full,
                          "frac_full_length": round(n_full / len(best), 4) if best else ""})
    if crows:
        with open(OUT / "gtdb_controls_fulllength.tsv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(crows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(crows)
        vals = [float(c["frac_full_length"]) for c in crows if c["frac_full_length"] != ""]
        hq_matched = [float(r["frac_full_length"]) for r in rows if r["quality_tier"] == "HQ" and r["frac_full_length"] != ""]
        lines += ["## Control: GTDB r226 representatives of the shared species", "",
                  f"{len(vals)} reference genomes, same proteins-vs-PSC measure (Prodigal 2.6.3 predictions): "
                  f"median {statistics.median(vals):.3f}, range {min(vals):.3f}-{max(vals):.3f}; "
                  f"{100 * sum(v >= 0.9 for v in vals) / len(vals):.0f} % at or above 0.90. "
                  f"RAK-PR HQ genomes: median {statistics.median(hq_matched):.3f}.", ""]
    (OUT / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

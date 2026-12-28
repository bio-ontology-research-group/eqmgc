#!/usr/bin/env python3
"""Held-out classification accuracy, scored against the GTDB species of each hold-out itself.

02_score.py scores every hold-out against the species of its cluster representative. Two clusters merge
several GTDB species (SC_054, SC_059), so their hold-outs (Bacillus haynesii, Bacillus_A anthracis)
belong to a species other than the representative's. Here the truth is the hold-out's own GTDB-Tk
species (column heldout_gtdb_taxonomy of holdout_truth.tsv); a hold-out without a GTDB species keeps
the node minted for its representative.

Verdict of a taxid t for a read of true species S in genus G:
  unclassified   t == 0
  species        t is S
  other_species  t is a species of G other than S            (wrong species, right genus)
  genus          t is G                                        (right genus, no species call)
  higher         t is an ancestor of G
  wrong          anything else
species precision = species / reads assigned at species rank.

Arms: gtdb (GTDB alone), merged (GTDB + RAK-PR representative index, merge rule of 04_merge_perread.py)
and, when control.kraken2.output.gz exists, control (GTDB + control index of the GTDB representatives
of the same named species, control_index/). For the two merged arms every read whose call the merge
changed is also tallied by component (rescued / refined), by target (node minted for RAK-PR or node
already in GTDB) and by verdict.

Reads:  results/validation/kraken2/heldout_accuracy/{gtdb,eq,control}.kraken2.output.gz
        results/validation/reference_utility/holdout_truth.tsv
        results/validation/kraken2/custom_db/taxonomy/{nodes,names}.dmp, custom_db/genome_taxid_map.tsv
        validation/pangenome/read_recovery_twinfree.tsv (rep_is_twin)
Writes: results/validation/kraken2/heldout_accuracy/{per_readset_own_species,merge_components,summary_own_species}.*
        and tracked copies of the three files beside this script
"""
from pathlib import Path
import csv, gzip, shutil
from collections import defaultdict, Counter

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "results/validation/kraken2/heldout_accuracy"
TRUTH = REPO / "results/validation/reference_utility/holdout_truth.tsv"
DB = REPO / "results/validation/kraken2/custom_db"
TWIN = REPO / "validation/pangenome/read_recovery_twinfree.tsv"
HERE = Path(__file__).resolve().parent
RANK_DEPTH = {"root": 0, "domain": 1, "superkingdom": 1, "phylum": 2, "class": 3, "order": 4,
              "family": 5, "genus": 6, "species": 7}
VERDICTS = ("species", "other_species", "genus", "higher", "wrong", "unclassified")


def load_taxonomy():
    parent, rank, taxid_of = {}, {}, {}
    with open(DB / "taxonomy/nodes.dmp") as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            parent[int(f[0])] = int(f[1]); rank[int(f[0])] = f[2]
    with open(DB / "taxonomy/names.dmp") as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            if f[3] == "scientific name":
                taxid_of.setdefault(f[1], int(f[0]))
    return parent, rank, taxid_of


def lineage(t, parent):
    out = []
    while t in parent and t != parent[t]:
        out.append(t); t = parent[t]
    out.append(t)
    return out


def depth(t, rank):
    return -1 if t == 0 else RANK_DEPTH.get(rank.get(t, ""), 7)


def merge(g, e, parent, rank):
    if g == 0:
        return e
    if e != 0 and depth(e, rank) > depth(g, rank) and g in lineage(e, parent):
        return e
    return g


def read_calls(path):
    calls = {}
    with gzip.open(path, "rt") as fh:
        for line in fh:
            f = line.split("\t")
            calls[f[1]] = int(f[2])
    return calls


def main():
    parent, rank, taxid_of = load_taxonomy()
    tmap = list(csv.DictReader(open(DB / "genome_taxid_map.tsv"), delimiter="\t"))
    minted = {int(r["taxid"]) for r in tmap if r["match_type"] != "species_exact"}
    minted |= {parent[int(r["taxid"])] for r in tmap if r["match_type"] == "novel_genus_under_family"}
    twin = {r["cluster_id"]: r["rep_is_twin"] == "true" for r in csv.DictReader(open(TWIN), delimiter="\t")}
    truth = {}
    for r in csv.DictReader(open(TRUTH), delimiter="\t"):
        own = r["heldout_gtdb_taxonomy"].split("s__")[-1].strip()
        S = taxid_of[own] if own else int(r["species_taxid"])
        truth[r["cluster"]] = {"S": S, "G": int(r["genus_taxid"]), "named": bool(own),
                               "own_species": own or r["species_name"], "rep_species": r["species_name"],
                               "twin": twin[r["cluster"]]}
    sp_cache = {}

    def species_of(t):                      # the species node at or above t, or None
        if t not in sp_cache:
            sp_cache[t] = next((x for x in lineage(t, parent) if rank.get(x) == "species"), None)
        return sp_cache[t]

    anc = {c: set(lineage(v["G"], parent)) for c, v in truth.items()}

    def verdict(t, c):
        v = truth[c]
        if t == 0:
            return "unclassified"
        s = species_of(t)
        if s == v["S"]:
            return "species"
        lin = lineage(t, parent)
        if v["G"] in lin:
            return "genus" if s is None else "other_species"
        if t in anc[c]:
            return "higher"
        return "wrong"

    g_calls = read_calls(OUT / "gtdb.kraken2.output.gz")
    second = {"merged": read_calls(OUT / "eq.kraken2.output.gz")}
    if (OUT / "control.kraken2.output.gz").exists():
        second["control"] = read_calls(OUT / "control.kraken2.output.gz")
        assert len(second["control"]) == len(g_calls), "control run covers other reads than the GTDB run"
    counts = defaultdict(Counter); at_species = defaultdict(Counter); comp = defaultdict(Counter)
    for rid, g in g_calls.items():
        readset = rid.split("|", 1)[0]
        c = readset.split(".s")[0]
        calls = {"gtdb": g}
        for arm, e_calls in second.items():
            e = e_calls.get(rid, 0)
            m = merge(g, e, parent, rank)
            calls[arm] = m
            if m != g:
                key = (c, arm, "rescued" if g == 0 else "refined",
                       "minted" if (m in minted or species_of(m) in minted) else "in_gtdb",
                       "species_rank" if species_of(m) is not None else "above_species")
                comp[key][verdict(m, c)] += 1
        for arm, t in calls.items():
            counts[(readset, arm)][verdict(t, c)] += 1
            if species_of(t) is not None:
                at_species[(readset, arm)]["n"] += 1
                at_species[(readset, arm)]["correct"] += species_of(t) == truth[c]["S"]
    rows = []
    for (readset, arm), cn in sorted(counts.items()):
        c, seed = readset.split(".s"); tot = sum(cn.values()); ns = at_species[(readset, arm)]["n"]
        row = {"cluster": c, "seed": seed, "arm": arm, "own_species": truth[c]["own_species"],
               "species_in_gtdb": truth[c]["named"], "rep_is_twin": truth[c]["twin"], "n_reads": tot}
        row.update({v: cn[v] for v in VERDICTS})
        row["at_species_rank"] = ns; row["species_correct_at_rank"] = at_species[(readset, arm)]["correct"]
        rows.append(row)
    comp_rows = [dict(zip(("cluster", "arm", "component", "target", "call_rank"), k),
                      species_in_gtdb=truth[k[0]]["named"], rep_is_twin=truth[k[0]]["twin"],
                      **{v: cn[v] for v in VERDICTS}) for k, cn in sorted(comp.items())]

    def write(name, data):
        with open(OUT / name, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0].keys()), delimiter="\t", lineterminator="\n")
            w.writeheader(); w.writerows(data)
        shutil.copy(OUT / name, HERE / name)

    write("per_readset_own_species.tsv", rows); write("merge_components.tsv", comp_rows)

    arms = ["gtdb"] + list(second)
    lines = ["# Held-out classification accuracy against each hold-out's own GTDB species", "",
             "Pooled over reads. `other species` = a species of the right genus other than the true one;",
             "`genus` = the right genus without a species call; precision = correct / reads called at species rank.", ""]
    for title, keep in (("29 clusters whose representative is another strain", lambda r: not r["rep_is_twin"]),
                        ("all 49 clusters", lambda r: True)):
        for named in (True, False):
            sel = [r for r in rows if keep(r) and r["species_in_gtdb"] == named]
            n = len({r["cluster"] for r in sel})
            lines += [f"## {title}: species {'named in' if named else 'absent from'} GTDB (n = {n})", "",
                      "| arm | species | other species | genus | higher | wrong | unclassified | species precision | reads |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for arm in arms:
                p = Counter()
                for r in sel:
                    if r["arm"] == arm:
                        for k in VERDICTS + ("n_reads", "at_species_rank", "species_correct_at_rank"):
                            p[k] += r[k]
                prec = f"{100 * p['species_correct_at_rank'] / p['at_species_rank']:.2f} %" if p["at_species_rank"] else "none called"
                lines.append(f"| {arm} | " + " | ".join(f"{100 * p[v] / p['n_reads']:.2f} %" for v in VERDICTS)
                             + f" | {prec} | {p['n_reads']:,} |")
            lines.append("")
            lines += ["Reads whose call the merge changed, at species rank:", "",
                      "| arm | component | target node | reads | % of all reads | correct species | other species of the genus | wrong |",
                      "|---|---|---|---|---|---|---|---|"]
            tot = sum(r["n_reads"] for r in sel if r["arm"] == "gtdb")
            for arm in arms[1:]:
                for component in ("refined", "rescued"):
                    for target in ("minted", "in_gtdb"):
                        p = Counter()
                        for r in comp_rows:
                            if (r["arm"], r["component"], r["target"], r["call_rank"]) == (arm, component, target, "species_rank") \
                                    and keep(r) and r["species_in_gtdb"] == named:
                                for v in VERDICTS:
                                    p[v] += r[v]
                        k = sum(p.values())
                        if k:
                            lines.append(f"| {arm} | {component} | {target} | {k:,} | {100 * k / tot:.2f} % | "
                                         f"{100 * p['species'] / k:.2f} % | {100 * p['other_species'] / k:.2f} % | "
                                         f"{100 * (p['wrong'] + p['higher'] + p['genus']) / k:.2f} % |")
            lines.append("")
    lines += ["## Hold-outs of the two clusters that merge GTDB species", "",
              "| cluster | own species | arm | species | other species | genus | wrong | unclassified |", "|---|---|---|---|---|---|---|---|"]
    for c in ("SC_054", "SC_059"):
        for arm in arms:
            p = Counter()
            for r in rows:
                if r["cluster"] == c and r["arm"] == arm:
                    for k in VERDICTS + ("n_reads",):
                        p[k] += r[k]
            lines.append(f"| {c} | {truth[c]['own_species']} | {arm} | " + " | ".join(
                f"{100 * p[v] / p['n_reads']:.2f} %" for v in ("species", "other_species", "genus", "wrong", "unclassified")) + " |")
    (OUT / "summary_own_species.md").write_text("\n".join(lines) + "\n")
    shutil.copy(OUT / "summary_own_species.md", HERE / "summary_own_species.md")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

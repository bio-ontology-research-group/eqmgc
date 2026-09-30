#!/usr/bin/env python3
"""Truth table for the held-out genomes: species and genus taxids in the taxonomy the Kraken2
databases share (results/validation/kraken2/custom_db/taxonomy/, the GTDB r226 dump augmented with
the 60 species and 8 genus nodes minted for the representatives).

The species of a held-out member is the species of its cluster representative (dRep 95 % ANI); the
representative's taxid comes from genome_taxid_map.tsv (species_exact = an existing GTDB species,
novel_* = a minted node), so the matched/unmatched stratum of each hold-out follows from match_type.

Reads:  results/validation/pangenome/read_recovery_holdouts.tsv
        results/validation/kraken2/custom_db/genome_taxid_map.tsv
        results/validation/kraken2/custom_db/taxonomy/{names,nodes}.dmp
        catalogue.tsv (gtdb_taxonomy of the held-out genome itself, for the record)
Writes: results/validation/reference_utility/holdout_truth.tsv
        cluster, heldout, rep, ani_to_rep, match_type, species_taxid, species_name, genus_taxid, genus_name,
        heldout_gtdb_taxonomy
"""
from pathlib import Path
import csv

REPO = Path(__file__).resolve().parents[2]
HOLD = REPO / "results/validation/pangenome/read_recovery_holdouts.tsv"
TAXMAP = REPO / "results/validation/kraken2/custom_db/genome_taxid_map.tsv"
TAXDIR = REPO / "results/validation/kraken2/custom_db/taxonomy"
CATALOGUE = REPO / "catalogue.tsv"
OUT = REPO / "results/validation/reference_utility/holdout_truth.tsv"


def load_taxonomy():
    parent, rank, name = {}, {}, {}
    with open(TAXDIR / "nodes.dmp") as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            parent[int(f[0])] = int(f[1]); rank[int(f[0])] = f[2]
    with open(TAXDIR / "names.dmp") as fh:
        for line in fh:
            f = [x.strip() for x in line.split("|")]
            if f[3] == "scientific name":
                name[int(f[0])] = f[1]
    return parent, rank, name


def ancestor_of_rank(taxid, wanted, parent, rank):
    t = taxid
    while t in parent and t != parent[t]:
        if rank.get(t) == wanted:
            return t
        t = parent[t]
    return None


def main():
    parent, rank, name = load_taxonomy()
    taxmap = {r["genome"]: r for r in csv.DictReader(open(TAXMAP), delimiter="\t")}
    gtdb = {r["genome_id"]: r["gtdb_taxonomy"] for r in csv.DictReader(open(CATALOGUE), delimiter="\t")}
    rows = []
    for r in csv.DictReader(open(HOLD), delimiter="\t"):
        rep = r["rep_id"]
        m = taxmap[rep]
        s = int(m["taxid"])
        g = ancestor_of_rank(s, "genus", parent, rank)
        assert rank[s] == "species", (rep, s, rank[s])
        rows.append({
            "cluster": r["cluster_id"], "heldout": r["heldout_id"], "rep": rep, "ani_to_rep": r["ani_to_rep"],
            "match_type": m["match_type"], "species_taxid": s, "species_name": name[s],
            "genus_taxid": g, "genus_name": name.get(g, ""),
            "heldout_gtdb_taxonomy": gtdb.get(r["heldout_id"], ""),
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    n_exact = sum(r["match_type"] == "species_exact" for r in rows)
    print(f"{len(rows)} hold-outs: {n_exact} in GTDB-matched clusters, {len(rows) - n_exact} in unmatched clusters -> {OUT}")


if __name__ == "__main__":
    main()

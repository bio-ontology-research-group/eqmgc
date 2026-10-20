#!/usr/bin/env python3
"""Read-recovery test, step 7: members arm without same-strain twins, one row per hold-out.

Clusters with twins take the rerun of 06_members_twinfree.sh; clusters without twins keep the original
multi_gated_pct. A cluster whose remaining members are all twins gets NA. lin_gated_pct is the original value.
Checks that every rerun reproduces the original representative-arm gated count (same reads), and that a
no-twin cluster rerun as a control reproduces the original members value to 0.01 pp.

Run from the repo root.
Writes results/validation/pangenome/read_recovery_twinfree.tsv and the tracked copy
validation/pangenome/read_recovery_twinfree.tsv
"""
import csv
import statistics
from pathlib import Path

HOLD = Path("results/validation/pangenome/read_recovery_holdouts.tsv")
ORIG = Path("results/validation/pangenome/read_recovery_results.tsv")
EXCL = Path("validation/reference_utility/supplemented_exclusions.tsv")
RUN = Path("results/validation/pangenome/read_recovery_twinfree")
OUTS = [Path("results/validation/pangenome/read_recovery_twinfree.tsv"),
        Path("validation/pangenome/read_recovery_twinfree.tsv")]
COLS = ["cluster_id", "heldout_id", "rep_id", "n_twins_removed", "rep_is_twin", "n_members_used",
        "total_reads", "multi_gated", "lin_gated", "lin_gated_original"]

hold = {r["cluster_id"]: r for r in csv.DictReader(open(HOLD), delimiter="\t")}
orig = {r["cluster_id"]: r for r in csv.DictReader(open(ORIG), delimiter="\t")}
twins = {}
for r in csv.DictReader(open(EXCL), delimiter="\t"):
    if r["reason"].startswith(("identical_strain_of_holdout", "duplicate_of_holdout")):
        twins.setdefault(r["cluster"], set()).add(r["genome_id"])

rows, failures = [], []
for cid, h in sorted(hold.items()):
    o = orig[cid]
    n_rem = int(h["n_members"]) - 1
    m = RUN / cid / "metrics.tsv"
    run = dict(zip(COLS, open(m).read().rstrip("\n").split("\t"))) if m.exists() else None
    if run and run["lin_gated"] != "NA" and run["lin_gated"] != run["lin_gated_original"]:
        failures.append(f"{cid}: representative arm {run['lin_gated']} gated reads, original {run['lin_gated_original']}")
    tw = twins.get(cid, set())
    rep_twin = h["rep_id"] in tw
    if not tw:
        val, used, note = o["multi_gated_pct"], n_rem, "no twins; original value"
        if run:
            new = 100 * int(run["multi_gated"]) / int(run["total_reads"])
            ok = abs(new - float(o["multi_gated_pct"])) <= 0.01
            note += f"; rerun as control {new:.2f} ({'matches' if ok else 'DIFFERS'})"
            if not ok:
                failures.append(f"{cid}: control rerun {new:.2f} vs table {o['multi_gated_pct']}")
    else:
        if run is None:
            raise SystemExit(f"{cid} has twins but no rerun metrics in {m}")
        used = int(run["n_members_used"])
        assert int(run["n_twins_removed"]) == len(tw), cid
        assert used == n_rem - len(tw), cid
        if used == 0:
            val, note = "NA", f"rerun without {len(tw)} twin(s); no non-twin member left"
        else:
            val = f"{100 * int(run['multi_gated']) / int(run['total_reads']):.2f}"
            note = f"rerun without {len(tw)} twin(s)"
            if used == 1 and not rep_twin:
                note += "; only the representative is left, members arm equals representative arm"
    comparable = (not rep_twin) and used >= 1
    if rep_twin:
        note += "; representative is a twin (excluded from the members set; representative arm is same-strain)"
    rows.append({"cluster_id": cid, "heldout_id": h["heldout_id"], "ani_to_rep": h["ani_to_rep"],
                 "n_twins_removed": len(tw), "rep_is_twin": str(rep_twin).lower(),
                 "n_members_used": used, "n_nontwin_members_used": used,
                 "comparable": str(comparable).lower(),
                 "lin_gated_pct": o["lin_gated_pct"], "multi_gated_pct_original": o["multi_gated_pct"],
                 "multi_gated_pct_twinfree": val, "note": note})

for out in OUTS:
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}")

for f in failures:
    print("CHECK FAILED:", f)


def summary(label, sel):
    test = [r for r in sel if r["multi_gated_pct_twinfree"] != "NA"]
    comp = [r for r in sel if r["comparable"] == "true"]
    print(f"{label}: {len(sel)} hold-outs, {len(test)} with a twin-free members value, {len(comp)} comparable")
    for name, s in (("testable", test), ("comparable", comp)):
        if s:
            lin = [float(r["lin_gated_pct"]) for r in s]
            mul = [float(r["multi_gated_pct_twinfree"]) for r in s]
            print(f"  {name}: median representative {statistics.median(lin):.2f} %, "
                  f"median members twin-free {statistics.median(mul):.2f} %")


summary("ANI < 0.990", [r for r in rows if float(r["ani_to_rep"]) < 0.990])
summary("ANI >= 0.990", [r for r in rows if float(r["ani_to_rep"]) >= 0.990])
summary("all", rows)

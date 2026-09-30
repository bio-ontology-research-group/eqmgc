#!/usr/bin/env python3
"""Score the linear structural-variant control against the three original arms.

Arms scored side by side, all on the same simulated held-out reads and the same
representative coordinate system:

  L        linear representative, bcftools mpileup/call        (existing, results/.../<C>/L.norm.vcf.gz)
  G0       N-1 PGGB graph, genotyping only                     (existing, G0.norm.vcf.gz)
  G        N-1 PGGB graph augmented with the reads             (existing, G.norm.vcf.gz)
  D        linear representative, Delly 2.6.0 discovery        (sv_control/<C>/D.vcf.gz)
  Dg       linear representative, Delly genotyping of the      (sv_control/<C>/Dg.vcf.gz)
           known sites carried by the other cluster members
           (the same prior knowledge G0 has)
  D_dupins sensitivity arm: D with Delly's DUP calls also offered as insertions at END
  SITES    not a caller: the Dg site list itself (sv_control/<C>/sites.vcf.gz), scored the same
           way with the genotype ignored. Its recall on shared truth SVs is the ceiling Dg can
           reach, i.e. how much of the panel prior Delly's site list actually contains.

MATCHING RULE — copied verbatim from 05_sv_rescore.py so the numbers are comparable:
same contig, same type (insertion vs deletion), start within +-20 bp, allele-length change
within 10 % of the truth, greedy one-to-one, restricted to the evaluable region (evaluable.bed).
A truth SV is "shared" if a panel allele (some other cluster member) matches it under the same
rule; that is the stratum the graph and the Dg site list can both see.

FILTERS (stated exactly):
  L, G0, G   QUAL >= 20 and INFO/DP >= 5           (identical to 02_eval_vcf.py / 05_sv_rescore.py)
  D, Dg      SVTYPE in {DEL, INS} (DUP/INV/BND ignored; see D_dupins), |SVLEN| >= 50,
             sample genotype non-reference (GT contains a 1), FORMAT/FT == PASS,
             FORMAT/GQ >= 20, and site read depth DR+DV+RR+RV >= 5.
             Site-level QUAL/FILTER are NOT used for Dg because in `-v` genotyping mode Delly
             carries them over from the hand-made site record, so they carry no evidence.
  *_nofilt columns drop every filter except non-reference GT (L/G0/G: no QUAL/DP filter).
Sizes: DEL = END - POS, INS = SVLEN (== INSLEN in Delly's output); POS follows the same
anchor-base convention as paftools' truth records, and the +-20 bp window absorbs the rest.

Run from the repo root:  python3 validation/pangenome/variant_calling/08_sv_control_score.py
Writes results/validation/pangenome/variant_calling/sv_control/sv_control_results.tsv (long format,
one row per cluster x variant type x arm) and sv_control_summary.md.
"""
import glob
import gzip
import json
import os
import statistics as st
from bisect import bisect_right

ROOT = "results/validation/pangenome/variant_calling"
SVC = f"{ROOT}/sv_control"
MIN_SV = 50
WINDOW = 20
LEN_TOL = 0.10
QUAL_MIN, DP_MIN = 20.0, 5
GQ_MIN, DELLY_DP_MIN = 20, 5
VCF_ARMS = ("L", "G0", "G")
DELLY_ARMS = ("D", "D_dupins", "Dg", "SITES")
DELLY_SRC = {"D": "D", "D_dupins": "D", "Dg": "Dg", "SITES": "sites"}


# ---------- evaluable region + matching: verbatim from 05_sv_rescore.py ----------
def load_bed(path):
    per = {}
    for line in open(path):
        f = line.rstrip("\n").split("\t")
        if len(f) >= 3:
            per.setdefault(f[0], []).append((int(f[1]), int(f[2])))
    out = {}
    for c, iv in per.items():
        iv.sort()
        m = []
        for s, e in iv:
            if m and s <= m[-1][1]:
                m[-1][1] = max(m[-1][1], e)
            else:
                m.append([s, e])
        out[c] = ([s for s, _ in m], [e for _, e in m])
    return out


def in_region(bed, chrom, pos1):
    hit = bed.get(chrom)
    if not hit:
        return False
    s, e = hit
    i = bisect_right(s, pos1 - 1) - 1
    return i >= 0 and pos1 - 1 < e[i]


def match(truth, calls):
    """Greedy one-to-one matching; returns (tp, fp, fn, matched_truth_flags)."""
    used = [False] * len(calls)
    hit = [False] * len(truth)
    by_chrom = {}
    for j, c in enumerate(calls):
        by_chrom.setdefault((c[0], c[2]), []).append((c[1], c[3], j))
    for i, (chrom, pos, kind, size) in enumerate(truth):
        best = None
        for p, sz, j in by_chrom.get((chrom, kind), []):
            if used[j] or abs(p - pos) > WINDOW or abs(sz - size) > LEN_TOL * size:
                continue
            score = abs(p - pos) + abs(sz - size)
            if best is None or score < best[0]:
                best = (score, j)
        if best:
            used[best[1]] = True
            hit[i] = True
    tp = sum(hit)
    return tp, len(calls) - sum(used), len(truth) - tp, hit


def read_svs(path, bed, filt):
    """Sequence-resolved VCF (truth, L, G0, G) -> [(chrom, pos, kind, size)]."""
    out = []
    op = gzip.open(path, "rt") if path.endswith(".gz") else open(path)
    with op as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            chrom, pos, ref, alts = f[0], int(f[1]), f[3], f[4].split(",")
            if filt:
                try:
                    q = float(f[5])
                except ValueError:
                    q = 0.0
                dp = None
                for kv in f[7].split(";"):
                    if kv.startswith("DP="):
                        try:
                            dp = int(kv[3:])
                        except ValueError:
                            pass
                if q < QUAL_MIN or (dp is not None and dp < DP_MIN):
                    continue
            if not in_region(bed, chrom, pos):
                continue
            for alt in alts:
                if alt.startswith("<") or alt in ("*", "."):
                    continue
                d = len(alt) - len(ref)
                if abs(d) >= MIN_SV:
                    out.append((chrom, pos, "ins" if d > 0 else "del", abs(d)))
    return out


def read_panel(path):
    out = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) == 4:
                d = len(f[3]) - len(f[2])
                if abs(d) >= MIN_SV:
                    out.append((f[0], int(f[1]), "ins" if d > 0 else "del", abs(d)))
    return out


# ---------- Delly symbolic VCF ----------
def read_delly(path, bed, filt, dup_as_ins=False, ignore_gt=False):
    """Delly VCF (<DEL>/<INS>/<DUP>...) -> [(chrom, pos, kind, size)]."""
    out = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            chrom, pos, info = f[0], int(f[1]), f[7]
            kv = {}
            for it in info.split(";"):
                k, _, v = it.partition("=")
                kv[k] = v
            svtype = kv.get("SVTYPE", "")
            if svtype not in ("DEL", "INS") and not (dup_as_ins and svtype == "DUP"):
                continue
            end = int(kv.get("END", pos))
            svlen = int(kv.get("SVLEN", 0))
            if svtype == "DEL":
                kind, size, at = "del", end - pos, pos
            elif svtype == "INS":
                kind, size, at = "ins", abs(svlen) or int(kv.get("INSLEN", 0)), pos
            else:                                    # DUP offered as an insertion at its far end
                kind, size, at = "ins", abs(svlen), end
            if size < MIN_SV or not in_region(bed, chrom, at):
                continue
            fmt = f[8].split(":") if len(f) > 9 else []
            smp = dict(zip(fmt, f[9].split(":"))) if len(f) > 9 else {}
            gt = smp.get("GT", "./.").replace("|", "/")
            if not ignore_gt and "1" not in gt.split("/"):   # reference or no-call: not a call
                continue
            if filt:
                if smp.get("FT", "PASS") != "PASS":
                    continue
                try:
                    if int(smp.get("GQ", 0)) < GQ_MIN:
                        continue
                except ValueError:
                    continue
                dp = 0
                for tag in ("DR", "DV", "RR", "RV"):
                    try:
                        dp += int(smp.get(tag, 0))
                    except ValueError:
                        pass
                if dp < DELLY_DP_MIN:
                    continue
            out.append((chrom, pos if svtype != "DUP" else at, kind, size))
    return out


def sub(items, kind):
    return [x for x in items if x[2] == kind]


rows, missing = [], []
for d in sorted(glob.glob(f"{ROOT}/SC_*")):
    cl = os.path.basename(d)
    if not os.path.exists(f"{d}/eval.json"):
        continue
    kd = f"{SVC}/{cl}"
    if not os.path.exists(f"{kd}/Dg.vcf.gz"):
        missing.append(cl)
        continue
    meta = json.load(open(f"{d}/eval.json"))
    bed = load_bed(f"{d}/evaluable.bed")
    truth_all = read_svs(f"{d}/truth.norm.vcf.gz", bed, filt=False)
    panel_all = read_panel(f"{d}/panel_alleles.tsv.gz")

    calls, calls_nf = {}, {}
    for arm in VCF_ARMS:
        calls[arm] = read_svs(f"{d}/{arm}.norm.vcf.gz", bed, filt=True)
        calls_nf[arm] = read_svs(f"{d}/{arm}.norm.vcf.gz", bed, filt=False)
    for arm in DELLY_ARMS:
        p = f"{kd}/{DELLY_SRC[arm]}.vcf.gz"
        if not os.path.exists(p):
            continue
        dup = arm == "D_dupins"
        ig = arm == "SITES"                       # the site list is a prior, not a genotype call
        calls[arm] = read_delly(p, bed, filt=not ig, dup_as_ins=dup, ignore_gt=ig)
        calls_nf[arm] = read_delly(p, bed, filt=False, dup_as_ins=dup, ignore_gt=ig)

    for kind in ("del", "ins", "all"):
        truth = truth_all if kind == "all" else sub(truth_all, kind)
        panel = panel_all if kind == "all" else sub(panel_all, kind)
        shared = match(truth, panel)[3]
        n_shared = sum(shared)
        for arm in [a for a in ("L", "G0", "G") + DELLY_ARMS if a in calls]:
            c = calls[arm] if kind == "all" else sub(calls[arm], kind)
            cn = calls_nf[arm] if kind == "all" else sub(calls_nf[arm], kind)
            tp, fp, fn, hit = match(truth, c)
            tpn, _, _, hitn = match(truth, cn)
            tp_sh = sum(h for h, s in zip(hit, shared) if s)
            tp_pr = tp - tp_sh
            tp_sh_n = sum(h for h, s in zip(hitn, shared) if s)
            rows.append({
                "cluster": cl, "heldout": meta["heldout"], "n_remaining": meta["n_remaining"],
                "type": kind, "arm": arm,
                "n_truth": len(truth), "n_truth_shared": n_shared,
                "n_truth_private": len(truth) - n_shared,
                "n_calls": len(c), "tp": tp, "fp": fp,
                "tp_shared": tp_sh, "tp_private": tp_pr,
                "recall_shared": round(tp_sh / n_shared, 4) if n_shared else None,
                "recall_private": round(tp_pr / (len(truth) - n_shared), 4) if len(truth) - n_shared else None,
                "recall": round(tp / len(truth), 4) if truth else None,
                "precision": round(tp / len(c), 4) if c else None,
                "n_calls_nofilt": len(cn), "tp_nofilt": tpn, "tp_shared_nofilt": tp_sh_n,
            })

cols = ["cluster", "heldout", "n_remaining", "type", "arm", "n_truth", "n_truth_shared",
        "n_truth_private", "n_calls", "tp", "fp", "tp_shared", "tp_private",
        "recall_shared", "recall_private", "recall", "precision",
        "n_calls_nofilt", "tp_nofilt", "tp_shared_nofilt"]
os.makedirs(SVC, exist_ok=True)
with open(f"{SVC}/sv_control_results.tsv", "w") as fh:
    fh.write("\t".join(cols) + "\n")
    for r in rows:
        fh.write("\t".join("" if r[c] is None else str(r[c]) for c in cols) + "\n")

# ---------- pooled summary ----------
clusters = sorted({r["cluster"] for r in rows})
arms = [a for a in ("L", "G0", "G", "D", "D_dupins", "Dg", "SITES")
        if any(r["arm"] == a for r in rows)]
NAMES = {"L": "L  linear rep, bcftools", "G0": "G0 graph as built", "G": "G  graph + reads",
         "D": "D  linear rep, Delly discovery", "D_dupins": "D+ Delly discovery, DUP as INS",
         "Dg": "Dg linear rep, Delly genotyping of the known sites",
         "SITES": "(site list itself — ceiling for Dg, not a caller)"}

L = [f"# Linear SV control — Delly against the single representative, {len(clusters)} clusters",
     "",
     f"Truth/call matching: same contig and type, start within +-{WINDOW} bp, size within "
     f"{int(LEN_TOL*100)} %, inside the evaluable region (identical to 05_sv_rescore.py).",
     "Shared = the truth SV is carried by at least one other cluster member (the panel), i.e. it is "
     "inside the prior knowledge of both G0 and the Dg site list.",
     f"Filters: L/G0/G QUAL >= {int(QUAL_MIN)} and INFO/DP >= {DP_MIN}; D/Dg non-reference GT, "
     f"FT == PASS, GQ >= {GQ_MIN}, DR+DV+RR+RV >= {DELLY_DP_MIN}.",
     ""]
for kind, label in (("del", "deletions"), ("ins", "insertions"), ("all", "all SVs")):
    sel0 = [r for r in rows if r["type"] == kind]
    nt = sum(r["n_truth"] for r in sel0 if r["arm"] == "L")
    ns = sum(r["n_truth_shared"] for r in sel0 if r["arm"] == "L")
    L += ["", f"## {label} >= {MIN_SV} bp — truth {nt}, of which shared {ns}", "",
          "| arm | calls | TP | TP shared | recall shared (pooled) | recall shared (median/cluster) | precision (pooled) |",
          "|---|---|---|---|---|---|---|"]
    for a in arms:
        s = [r for r in sel0 if r["arm"] == a]
        if not s:
            continue
        nc = sum(r["n_calls"] for r in s)
        tp = sum(r["tp"] for r in s)
        tps = sum(r["tp_shared"] for r in s)
        nsa = sum(r["n_truth_shared"] for r in s)
        m = [r["recall_shared"] for r in s if r["recall_shared"] is not None]
        L.append(f"| {NAMES[a]} | {nc} | {tp} | {tps} | "
                 f"{tps/nsa:.4f} | {(f'{st.median(m):.4f} (n={len(m)})') if m else 'n/a'} | "
                 f"{(f'{tp/nc:.4f}') if nc else 'n/a'} |")
if missing:
    L += ["", f"Clusters with eval.json but no sv_control output ({len(missing)}): " + " ".join(missing)]
with open(f"{SVC}/sv_control_summary.md", "w") as fh:
    fh.write("\n".join(L) + "\n")
print("\n".join(L))
print(f"\nwrote {SVC}/sv_control_results.tsv ({len(rows)} rows) and sv_control_summary.md")

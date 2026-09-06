#!/usr/bin/env python3
"""Variant-calling evaluator — compare the three arms (L linear representative,
G0 graph as built, G graph updated with reads) to the assembly-derived truth set
for one cluster.

Usage: 02_eval_vcf.py <KEEPDIR> <CLUSTER> <HELDOUT> <REP> <N_REMAINING> <REP_LEN_BP>

Reads, from KEEPDIR: truth.norm.vcf.gz, L.norm.vcf.gz, G0.norm.vcf.gz, G.norm.vcf.gz,
evaluable.bed, panel_alleles.tsv.gz.  Writes eval.json and eval.txt.

MATCHING RULE — a call matches a truth variant iff, after the SAME normalisation
for all three files (`bcftools norm -f rep.fa -m -any -a -c w`: split multiallelics,
left-align, atomise complex alleles), the tuple (CHROM, POS, REF, ALT) is identical.
No positional slack. Comparison is restricted to the evaluable region (paftools'
R lines = representative bases covered by exactly one held-out contig).

CLASSES  snv   len(REF) == len(ALT) == 1
         indel len(REF) != len(ALT) and |len(REF)-len(ALT)| < 50
         other MNPs, >=50 bp length changes, '*' and symbolic alleles — counted, not scored.

STRATUM  a truth variant is "shared" if the identical (CHROM,POS,REF,ALT) is produced
         by aligning at least one OTHER cluster member to the representative with the
         same minimap2/paftools/normalisation chain; otherwise "private". The graph
         can only represent a shared allele, so that is the stratum where it can win.
"""
import gzip
import json
import sys
from bisect import bisect_right

MAX_INDEL = 50
QUAL_MIN = 20.0
DP_MIN = 5          # INFO/DP, applied to every arm alike (calls only; truth has no depth)
ARMS = (("L", "L.norm.vcf.gz"), ("G0", "G0.norm.vcf.gz"), ("G", "G.norm.vcf.gz"))


def open_maybe_gz(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def load_bed(path):
    per = {}
    with open(path) as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) < 3:
                continue
            per.setdefault(f[0], []).append((int(f[1]), int(f[2])))
    merged, total = {}, 0
    for chrom, iv in per.items():
        iv.sort()
        out = []
        for s, e in iv:
            if out and s <= out[-1][1]:
                out[-1][1] = max(out[-1][1], e)
            else:
                out.append([s, e])
        merged[chrom] = (
            [s for s, _ in out],
            [e for _, e in out],
        )
        total += sum(e - s for s, e in out)
    return merged, total


def in_region(bed, chrom, pos1):
    """pos1 is 1-based VCF POS; test the 0-based anchor base."""
    hit = bed.get(chrom)
    if hit is None:
        return False
    starts, ends = hit
    p = pos1 - 1
    i = bisect_right(starts, p) - 1
    return i >= 0 and p < ends[i]


def classify(ref, alt):
    if alt in ("*", ".", "") or "<" in alt or "[" in alt or "]" in alt:
        return "other"
    if len(ref) == 1 and len(alt) == 1:
        return "snv" if ref != alt else "other"
    if len(ref) != len(alt) and abs(len(ref) - len(alt)) < MAX_INDEL:
        return "indel"
    return "other"


def read_vcf(path, bed, qual_min=None):
    """-> dict class -> set of keys, plus counters."""
    sets = {"snv": set(), "indel": set()}
    n_other = n_outside = n_lowqual = 0
    with open_maybe_gz(path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            chrom, pos, ref, alt, qual = f[0], int(f[1]), f[3].upper(), f[4].upper(), f[5]
            if qual_min is not None:
                try:
                    q = float(qual)
                except ValueError:
                    q = 0.0
                dp = None
                for kv in f[7].split(";"):
                    if kv.startswith("DP="):
                        try:
                            dp = int(kv[3:])
                        except ValueError:
                            dp = None
                if q < qual_min or (dp is not None and dp < DP_MIN):
                    n_lowqual += 1
                    continue
            if not in_region(bed, chrom, pos):
                n_outside += 1
                continue
            cls = classify(ref, alt)
            if cls == "other":
                n_other += 1
                continue
            sets[cls].add((chrom, pos, ref, alt))
    return sets, {"n_other": n_other, "n_outside": n_outside, "n_lowqual": n_lowqual}


def prf(tp, fp, fn):
    rec = tp / (tp + fn) if (tp + fn) else None
    pre = tp / (tp + fp) if (tp + fp) else None
    f1 = (2 * rec * pre / (rec + pre)) if (rec and pre) else (0.0 if (rec is not None and pre is not None) else None)
    return rec, pre, f1


def main():
    keep, cluster, heldout, rep, nrem, replen = sys.argv[1:7]
    nrem, replen = int(nrem), int(replen)

    bed, ev_bp = load_bed(f"{keep}/evaluable.bed")
    truth, truth_meta = read_vcf(f"{keep}/truth.norm.vcf.gz", bed, qual_min=None)

    panel = set()
    with gzip.open(f"{keep}/panel_alleles.tsv.gz", "rt") as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) == 4:
                panel.add((f[0], int(f[1]), f[2].upper(), f[3].upper()))

    res = {
        "cluster": cluster, "heldout": heldout, "rep": rep,
        "n_remaining": nrem, "rep_len_bp": replen,
        "evaluable_bp": ev_bp,
        "evaluable_frac": round(ev_bp / replen, 4) if replen else None,
        "truth_meta": truth_meta,
        "qual_min": QUAL_MIN, "max_indel": MAX_INDEL,
        "matching_rule": "exact CHROM/POS/REF/ALT after bcftools norm -m -any -a",
    }
    for cls in ("snv", "indel"):
        t = truth[cls]
        shared = {k for k in t if k in panel}
        res[f"n_truth_{cls}"] = len(t)
        res[f"n_truth_{cls}_shared"] = len(shared)
        res[f"n_truth_{cls}_private"] = len(t) - len(shared)
        res[f"truth_{cls}_per_kb"] = round(1000 * len(t) / ev_bp, 4) if ev_bp else None

    for arm, fname in ARMS:
        for tag, qmin in (("", QUAL_MIN), ("_nofilt", None)):
            calls, meta = read_vcf(f"{keep}/{fname}", bed, qual_min=qmin)
            res[f"{arm}{tag}_meta"] = meta
            for cls in ("snv", "indel"):
                t, c = truth[cls], calls[cls]
                tp, fp, fn = len(t & c), len(c - t), len(t - c)
                rec, pre, f1 = prf(tp, fp, fn)
                p = f"{arm}{tag}_{cls}"
                res[f"{p}_n"] = len(c)
                res[f"{p}_tp"], res[f"{p}_fp"], res[f"{p}_fn"] = tp, fp, fn
                res[f"{p}_recall"] = None if rec is None else round(rec, 4)
                res[f"{p}_precision"] = None if pre is None else round(pre, 4)
                res[f"{p}_f1"] = None if f1 is None else round(f1, 4)
                if tag == "":                       # stratified recall, filtered calls only
                    for stratum in ("shared", "private"):
                        sub = {k for k in t if (k in panel) == (stratum == "shared")}
                        r = len(sub & c) / len(sub) if sub else None
                        res[f"{arm}_{cls}_recall_{stratum}"] = None if r is None else round(r, 4)

    for garm in ("G0", "G"):
        for cls in ("snv", "indel"):
            for m in ("recall", "precision", "f1"):
                a, b = res.get(f"{garm}_{cls}_{m}"), res.get(f"L_{cls}_{m}")
                res[f"{garm}mL_{cls}_{m}"] = None if (a is None or b is None) else round(a - b, 4)
            for stratum in ("shared", "private"):
                a, b = res.get(f"{garm}_{cls}_recall_{stratum}"), res.get(f"L_{cls}_recall_{stratum}")
                res[f"{garm}mL_{cls}_recall_{stratum}"] = None if (a is None or b is None) else round(a - b, 4)

    for extra, fname in (("graph_route", "graph_route.txt"), ("n_rep_paths", "n_rep_paths.txt"),
                         ("g_contig_match", "G_contig_match.txt"), ("g0_contig_match", "G0_contig_match.txt")):
        try:
            res[extra] = open(f"{keep}/{fname}").read().strip()
        except OSError:
            res[extra] = None

    with open(f"{keep}/eval.json", "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)

    lines = [f"{cluster}  heldout={heldout} rep={rep} N-1={nrem}",
             f"evaluable {ev_bp:,} bp ({res['evaluable_frac']} of rep) | route={res['graph_route']}"]
    for cls in ("snv", "indel"):
        lines.append(f"[{cls}] truth {res[f'n_truth_{cls}']} "
                     f"(shared {res[f'n_truth_{cls}_shared']} / private {res[f'n_truth_{cls}_private']})")
        for arm, _ in ARMS:
            lines.append(f"   {arm}: n={res[f'{arm}_{cls}_n']} TP={res[f'{arm}_{cls}_tp']} "
                         f"FP={res[f'{arm}_{cls}_fp']} FN={res[f'{arm}_{cls}_fn']} "
                         f"rec={res[f'{arm}_{cls}_recall']} prec={res[f'{arm}_{cls}_precision']} "
                         f"F1={res[f'{arm}_{cls}_f1']} | rec_shared={res[f'{arm}_{cls}_recall_shared']} "
                         f"rec_private={res[f'{arm}_{cls}_recall_private']}")
    txt = "\n".join(lines)
    with open(f"{keep}/eval.txt", "w") as fh:
        fh.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()

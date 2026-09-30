#!/usr/bin/env python3
"""Score read placement in one arm against the simulated origin of every read (§5.3 rules).

Truth: wgsim encodes the source contig and the 1-based start of read 1 and end of read 2 in the
read name; read 1 originates forward from the start, read 2 reverse ending at the end.
Projection: the asm20 alignments of the hit reference contigs to the held-out assemblies
(05_map_arm.sh, PAF with CIGAR) give a piecewise map from reference to held-out coordinates.
Per read (each mate scored once):
  unmapped          no alignment
  filter_failing    no alignment with identity >= 0.90 and aligned fraction >= 0.90
                    (identity = (A - NM) / A over M/I/D/=/X; aligned fraction over M/I/=/X / read length)
  ambiguous         tied best alignments (equal AS) that project to distinct held-out loci
  unscorable        the projection of the placement is itself ambiguous (two held-out loci)
  correct           >= 90 % of the read's bases project onto its simulated origin, same orientation
  wrong             everything else, including placements on contigs without homology to the hold-out
Endpoints per read set and pooled, GTDB-matched and unmatched clusters separately: correct fraction of
all simulated reads, correct base fraction, precision = correct / (correct + wrong).

Usage:  python3 06_score_placement.py external|supplemented
Reads:  $WORK_DIR/reference_utility_work/<arm>.bam, <arm>.projection.paf
        results/validation/reference_utility/holdout_truth.tsv
Writes: results/validation/reference_utility/<arm>.per_readset.tsv
"""
import bisect, csv, os, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WORK = Path(os.environ.get("WORK_DIR", REPO / "results/work")) / "reference_utility_work"
OUT = REPO / "results/validation/reference_utility"
GATE_ID, GATE_AF, GATE_ORIGIN, READLEN = 0.90, 0.90, 0.90, 150
NAME_RE = re.compile(r"^(?P<set>[^|]+)\|(?P<contig>.+)_(?P<p1>\d+)_(?P<p2>\d+)_[0-9a-f]+:[0-9a-f]+:[0-9a-f]+_[0-9a-f]+:[0-9a-f]+:[0-9a-f]+_[0-9a-f]+$")
CIG_RE = re.compile(r"(\d+)([MIDNSHP=X])")


class Block:
    """One PAF alignment of a reference contig (query) to a held-out contig (target)."""
    __slots__ = ("qs", "qe", "strand", "tname", "ts", "te", "qb", "tb", "ident")

    def __init__(self, f):
        self.qs, self.qe, self.strand = int(f[2]), int(f[3]), f[4]
        self.tname, self.ts, self.te = f[5], int(f[7]), int(f[8])
        self.ident = int(f[9]) / max(int(f[10]), 1)
        cg = next((x[5:] for x in f[12:] if x.startswith("cg:Z:")), "")
        qb, tb = [0], [0]           # breakpoints: query offset from qs, target offset from ts (target walked forward)
        q = t = 0
        for n, op in CIG_RE.findall(cg):
            n = int(n)
            if op in "M=X":
                q += n; t += n
            elif op == "I":
                q += n
            elif op == "D":
                t += n
            else:
                continue
            qb.append(q); tb.append(t)
        self.qb, self.tb = qb, tb

    def project(self, q):
        """query coordinate -> target coordinate (None outside the block)."""
        if q < self.qs or q >= self.qe:
            return None
        off = q - self.qs if self.strand == "+" else self.qe - 1 - q
        i = bisect.bisect_right(self.qb, off) - 1
        seg_q, seg_t = self.qb[i + 1] - self.qb[i] if i + 1 < len(self.qb) else 0, self.tb[i + 1] - self.tb[i] if i + 1 < len(self.tb) else 0
        inside = off - self.qb[i]
        t_off = self.tb[i] + (inside if seg_q == seg_t else min(inside, seg_t))
        return self.ts + t_off


def load_projection(paf):
    blocks = defaultdict(list)
    with open(paf) as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            blocks[f[0]].append(Block(f))
    for k in blocks:
        blocks[k].sort(key=lambda b: b.qs)
    return blocks


def project_interval(blocks, contig, rs, re_):
    """Return list of (tname, tstart, tend) loci the reference interval projects to (may be several)."""
    loci = []
    for b in blocks.get(contig, []):
        if b.qe <= rs or b.qs >= re_:
            continue
        a, z = b.project(max(rs, b.qs)), b.project(min(re_, b.qe) - 1)
        if a is None or z is None:
            continue
        loci.append((b.tname, min(a, z), max(a, z) + 1, min(re_, b.qe) - max(rs, b.qs)))
    return loci


def cigar_stats(cig):
    a = al = 0
    for n, op in CIG_RE.findall(cig):
        n = int(n)
        if op in "MI=X":
            a += n; al += n
        elif op == "D":
            a += n
    return a, al


def main():
    arm = sys.argv[1]
    truth = {r["cluster"]: r for r in csv.DictReader(open(OUT / "holdout_truth.tsv"), delimiter="\t")}
    blocks = load_projection(WORK / f"{arm}.projection.paf")
    counts = defaultdict(Counter)                     # readset -> verdict counts
    bases = defaultdict(lambda: [0, 0])               # readset -> [correct bases, total bases]
    proc = subprocess.Popen(["samtools", "view", str(WORK / f"{arm}.bam")], stdout=subprocess.PIPE, text=True)
    cur_key, cur = None, []

    def flush(key, alns):
        name, mate = key
        m = NAME_RE.match(name)
        readset, contig, p1, p2 = m["set"], m["contig"], int(m["p1"]), int(m["p2"])
        cluster = readset.split(".s")[0]
        origin = (contig, p1 - 1, p1 - 1 + READLEN, "+") if mate == 1 else (contig, p2 - READLEN, p2, "-")
        bases[readset][1] += READLEN
        if not alns:
            counts[readset]["unmapped"] += 1; return
        best = max(a["AS"] for a in alns)
        good = [a for a in alns if a["AS"] == best and a["ident"] >= GATE_ID and a["af"] >= GATE_AF]
        if not good:
            counts[readset]["filter_failing"] += 1; return
        loci = []
        for a in good:
            pl = project_interval(blocks, a["rname"], a["rs"], a["re"])
            pl = [x for x in pl if x[3] >= 0.5 * (a["re"] - a["rs"])]
            if len({(x[0], x[1] // 1000) for x in pl}) > 1:
                counts[readset]["unscorable"] += 1; return
            loci.append((pl[0][0], pl[0][1], pl[0][2], a["strand"]) if pl else ("NA", 0, 0, a["strand"]))
        if len({(l[0], l[1] // 1000) for l in loci}) > 1:
            counts[readset]["ambiguous"] += 1; return
        t, s, e, strand = loci[0]
        ov = max(0, min(e, origin[2]) - max(s, origin[1])) if t == origin[0] else 0
        if ov >= GATE_ORIGIN * READLEN and strand == origin[3]:
            counts[readset]["correct"] += 1; bases[readset][0] += ov
        else:
            counts[readset]["wrong"] += 1

    for line in proc.stdout:
        f = line.rstrip("\n").split("\t")
        flag = int(f[1])
        if flag & 0x800:                      # supplementary: skip
            continue
        mate = 2 if flag & 0x80 else 1
        key = (f[0], mate)
        if key != cur_key:
            if cur_key is not None:
                flush(cur_key, cur)
            cur_key, cur = key, []
        if flag & 0x4:
            continue
        a, al = cigar_stats(f[5])
        nm = next((int(x[5:]) for x in f[11:] if x.startswith("NM:i:")), 0)
        asv = next((int(x[5:]) for x in f[11:] if x.startswith("AS:i:")), 0)
        rs = int(f[3]) - 1
        cur.append({"rname": f[2], "rs": rs, "re": rs + a - sum(int(n) for n, op in CIG_RE.findall(f[5]) if op == "I"),
                    "strand": "-" if flag & 0x10 else "+", "ident": (a - nm) / a if a else 0, "af": al / READLEN, "AS": asv})
    if cur_key is not None:
        flush(cur_key, cur)

    rows = []
    for readset, c in sorted(counts.items()):
        cluster, seed = readset.split(".s")
        tot = sum(c.values())
        rows.append({"arm": arm, "cluster": cluster, "seed": seed, "match_type": truth[cluster]["match_type"],
                     "n_reads": tot, "correct": c["correct"], "wrong": c["wrong"], "ambiguous": c["ambiguous"],
                     "unscorable": c["unscorable"], "filter_failing": c["filter_failing"], "unmapped": c["unmapped"],
                     "correct_frac": round(c["correct"] / tot, 5),
                     "correct_base_frac": round(bases[readset][0] / bases[readset][1], 5),
                     "precision": round(c["correct"] / (c["correct"] + c["wrong"]), 5) if c["correct"] + c["wrong"] else ""})
    with open(OUT / f"{arm}.per_readset.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"{arm}: {len(rows)} read sets scored -> {OUT / f'{arm}.per_readset.tsv'}")


if __name__ == "__main__":
    main()

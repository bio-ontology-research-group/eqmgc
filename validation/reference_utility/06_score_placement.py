#!/usr/bin/env python3
"""Score read placement in one arm against the simulated origin of every read (§5.3 rules).

Truth: wgsim encodes the source contig, the 1-based start of the forward mate and the end of the
reverse mate in the read name, and assigns the forward mate to read 1 or read 2 at random; a mate
therefore matches its origin if it covers either interval in that interval's orientation. The
orientation of a placement on the held-out assembly is the read's strand on the reference contig
composed with the strand of the projection block.
Projection: the asm20 alignments of the hit reference contigs to the held-out assemblies
(05_map_arm.sh, PAF with CIGAR) give a piecewise map from reference to held-out coordinates.
Per read (each mate scored once):
  unmapped          no alignment
  filter_failing    no alignment with identity >= 0.90 and aligned fraction >= 0.90
                    (identity = (A - NM) / A over M/I/D/=/X; aligned fraction over M/I/=/X / read length)
  correct           every tied best placement projects, with >= 90 % of the read's bases and in the same
                    orientation, onto the simulated origin or onto a copy of it (internal repeats of the
                    hold-out, holdout_repeats.paf: copies of a homologous locus share one coordinate)
  ambiguous         tied best placements of which some but not all are consistent with the origin, or which
                    project to two or more distinct held-out loci none of which is the origin
  unscorable        no tied placement is consistent with the origin and at least one projects to two or
                    more distinct held-out loci (the projection itself is undecidable)
  wrong             everything else, including placements on contigs without homology to the hold-out
Two projected loci on the same held-out contig overlapping by at least half a read are one locus; a
projection that collapses into an insertion of the alignment (target span below half the query span)
is no projection.
Endpoints per read set and pooled, GTDB-matched and unmatched clusters separately: correct fraction of
all simulated reads, correct base fraction, precision = correct / (correct + wrong + ambiguous).

Usage:  python3 06_score_placement.py external|supplemented
Reads:  $WORK_DIR/reference_utility_work/<arm>.bam, <arm>.projection.paf
        results/validation/reference_utility/holdout_truth.tsv, holdout_repeats.paf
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
    """Blocks per query contig, sorted by query start, with the start list and the longest block for bisection."""
    blocks = defaultdict(list)
    with open(paf) as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            blocks[f[0]].append(Block(f))
    index = {}
    for k, bl in blocks.items():
        bl.sort(key=lambda b: b.qs)
        index[k] = (bl, [b.qs for b in bl], max(b.qe - b.qs for b in bl))
    return index


def project_interval(index, contig, rs, re_):
    """Return list of (tname, tstart, tend, covered_query_bases, block_strand) loci the reference interval projects to."""
    loci = []
    if contig not in index:
        return loci
    bl, starts, longest = index[contig]
    lo, hi = bisect.bisect_left(starts, rs - longest), bisect.bisect_left(starts, re_)
    for b in bl[lo:hi]:
        if b.qe <= rs or b.qs >= re_:
            continue
        a, z = b.project(max(rs, b.qs)), b.project(min(re_, b.qe) - 1)
        if a is None or z is None:
            continue
        covered = min(re_, b.qe) - max(rs, b.qs)
        if max(a, z) + 1 - min(a, z) < 0.5 * covered:
            continue                                  # the interval sits in an insertion of the alignment
        loci.append((b.tname, min(a, z), max(a, z) + 1, covered, b.strand))
    return loci


def distinct(loci):
    """Collapse loci to the distinct ones: two loci on the same held-out contig whose projected intervals
    overlap by at least half a read are one locus (copies of a homologous locus share one coordinate)."""
    reps = []
    for l in loci:
        for r in reps:
            if l[0] == r[0] and (l[0] == "NA" or min(l[2], r[2]) - max(l[1], r[1]) >= 0.5 * READLEN):
                break
        else:
            reps.append(l)
    return reps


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
    repeats = load_projection(OUT / "holdout_repeats.paf")
    counts = defaultdict(Counter)                     # readset -> verdict counts
    bases = defaultdict(lambda: [0, 0])               # readset -> [correct bases, total bases]
    proc = subprocess.Popen(["samtools", "view", str(WORK / f"{arm}.bam")], stdout=subprocess.PIPE, text=True)
    cur_key, cur = None, []

    def flush(key, alns):
        name, mate = key
        m = NAME_RE.match(name)
        readset, contig, p1, p2 = m["set"], m["contig"], int(m["p1"]), int(m["p2"])
        cluster = readset.split(".s")[0]
        origins = [(contig, p1 - 1, p1 - 1 + READLEN, "+"), (contig, p2 - READLEN, p2, "-")]
        for o in list(origins):                      # copies of the origin inside the hold-out
            for x in project_interval(repeats, o[0], o[1], o[2]):
                if x[3] >= 0.5 * READLEN:
                    origins.append((x[0], x[1], x[2], o[3] if x[4] == "+" else ("-" if o[3] == "+" else "+")))
        bases[readset][1] += READLEN
        if not alns:
            counts[readset]["unmapped"] += 1; return
        best = max(a["AS"] for a in alns)
        good = [a for a in alns if a["AS"] == best and a["ident"] >= GATE_ID and a["af"] >= GATE_AF]
        if not good:
            counts[readset]["filter_failing"] += 1; return
        def on_origin(l):                            # overlap of a projected locus with its best origin copy
            return max((max(0, min(l[2], o[2]) - max(l[1], o[1])) for o in origins if l[0] == o[0] and l[3] == o[3]), default=0)
        per_aln = []                                 # per tied placement: distinct projected loci, best overlap
        for a in good:
            pl = [x for x in project_interval(blocks, a["rname"], a["rs"], a["re"]) if x[3] >= 0.5 * (a["re"] - a["rs"])]
            loci = distinct([(x[0], x[1], x[2], a["strand"] if x[4] == "+" else ("-" if a["strand"] == "+" else "+")) for x in pl]) \
                or [("NA", 0, 0, a["strand"])]
            per_aln.append((loci, max(on_origin(l) for l in loci)))
        hits = [ov >= GATE_ORIGIN * READLEN for _, ov in per_aln]
        if all(hits):
            counts[readset]["correct"] += 1; bases[readset][0] += max(ov for _, ov in per_aln)
        elif any(hits):
            counts[readset]["ambiguous"] += 1
        elif any(len(loci) > 1 for loci, _ in per_aln):
            counts[readset]["unscorable"] += 1
        elif len(distinct([l for loci, _ in per_aln for l in loci])) > 1:
            counts[readset]["ambiguous"] += 1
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
                     "precision": round(c["correct"] / (c["correct"] + c["wrong"] + c["ambiguous"]), 5) if c["correct"] + c["wrong"] + c["ambiguous"] else ""})
    with open(OUT / f"{arm}.per_readset.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"{arm}: {len(rows)} read sets scored -> {OUT / f'{arm}.per_readset.tsv'}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build a Delly-style site VCF from the panel alleles of one cluster.

Input  results/validation/pangenome/variant_calling/<CLUSTER>/panel_alleles.tsv.gz
       (CHROM, POS, REF, ALT for every allele any OTHER cluster member carries against the
       representative, produced by 01_call_one_cluster.sh step 5 with the same
       `bcftools norm -f rep.fa -m -any -a -c w`).
Output a sites-only VCF whose records Delly 2.6.0 accepts as `delly sr -v <sites.bcf>`:
       every panel allele with |len(ALT) - len(REF)| >= 50 as SVTYPE=DEL or SVTYPE=INS.

This is the prior knowledge the graph arm G0 has, written down as a linear site list, so the
Delly genotyping arm Dg is the linear counterpart of G0 rather than a de-novo caller.

Record layout (mirrors what `delly sr` itself emits, so Delly's own VCF parser accepts it):
  ALT      symbolic <DEL> / <INS>; REF = the single reference base at POS
  POS/END  DEL: END = POS + len(REF) - 1 (POS is the base before the deleted segment,
           END the last deleted base, so END - POS = deleted length = SVLEN);
           INS: END = POS, SVLEN = INSLEN = inserted length. Both mirror what `delly sr`
           writes for its own DEL/INS calls on this data.
  INFO     PRECISE, SVTYPE, SVMETHOD, CHR2, END, PE=0, MAPQ=60, CT (3to5 for DEL, NtoN for
           INS), CIPOS/CIEND=(-5,5), SRMAPQ=60, INSLEN, HOMLEN=0, SR=2, SRQ=1, SVLEN,
           CONSENSUS, CONSBP, CE
  CONSENSUS  the alternative haplotype with flanks: ref[POS-1-F : POS-1] + ALT +
           ref[POS-1+len(REF) : POS-1+len(REF)+F], with CONSBP = F + 1, the 0-based offset in
           the consensus of the first base after the junction. Both conventions were read off
           Delly's own discovery output on this dataset (left segment ends at POS inclusive;
           the right segment resumes at END + 1). Delly realigns this contig to the genome to
           place the breakpoints for split-read genotyping; without it Delly has only
           paired-end evidence, which for 2x150 bp reads and wgsim's ~500 bp inserts sees
           almost no event below a few hundred bp. --no-consensus writes the same sites
           without it, for the control that measures exactly that.
All panel SV alleles across the 48 clusters are in canonical anchor form (len(ALT)==1 for
deletions, len(REF)==1 for insertions), so these END/SVLEN formulas are exact.

Usage:
  python3 06b_make_sv_sites.py --panel <panel_alleles.tsv.gz> --fasta <rep.fa> \
                               --sample <heldout> --out <sites.vcf> [--no-consensus] [--flank 250]
Prints a one-line-per-field summary on stdout.
"""
import argparse
import gzip
import sys

MIN_SV = 50


def read_fasta(path):
    seqs, name, buf = {}, None, []
    with open(path) as fh:
        for line in fh:
            if line.startswith(">"):
                if name is not None:
                    seqs[name] = "".join(buf)
                name, buf = line[1:].split()[0], []
            else:
                buf.append(line.strip())
    if name is not None:
        seqs[name] = "".join(buf)
    return seqs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", required=True)
    ap.add_argument("--fasta", required=True)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--flank", type=int, default=250)
    ap.add_argument("--no-consensus", action="store_true")
    a = ap.parse_args()

    ref = read_fasta(a.fasta)
    order = list(ref)
    rank = {c: i for i, c in enumerate(order)}

    seen, recs = set(), []
    n_panel = n_sv = n_badchrom = n_refmismatch = n_dup = 0
    op = gzip.open(a.panel, "rt") if a.panel.endswith(".gz") else open(a.panel)
    with op as fh:
        for line in fh:
            f = line.rstrip("\n").split("\t")
            if len(f) != 4:
                continue
            n_panel += 1
            chrom, pos, r, alt = f[0], int(f[1]), f[2].upper(), f[3].upper()
            d = len(alt) - len(r)
            if abs(d) < MIN_SV or alt.startswith("<") or alt in ("*", "."):
                continue
            n_sv += 1
            if chrom not in ref:
                n_badchrom += 1
                continue
            key = (chrom, pos, r, alt)
            if key in seen:
                n_dup += 1
                continue
            seen.add(key)
            p0 = pos - 1                                    # 0-based index of the anchor base
            if ref[chrom][p0:p0 + len(r)] != r:
                n_refmismatch += 1
                continue
            recs.append((chrom, pos, r, alt, d))

    recs.sort(key=lambda x: (rank[x[0]], x[1]))
    n_del = sum(1 for x in recs if x[4] < 0)
    n_ins = len(recs) - n_del

    hdr = [
        "##fileformat=VCFv4.2",
        "##source=06b_make_sv_sites.py (panel alleles of the N-1 cluster members)",
        '##FILTER=<ID=PASS,Description="All filters passed">',
        '##INFO=<ID=CIPOS,Number=2,Type=Integer,Description="PE confidence interval around POS">',
        '##INFO=<ID=CIEND,Number=2,Type=Integer,Description="PE confidence interval around END">',
        '##INFO=<ID=CHR2,Number=1,Type=String,Description="Chromosome for POS2 coordinate in case of a translocation">',
        '##INFO=<ID=POS2,Number=1,Type=Integer,Description="Genomic position for CHR2 in case of a translocation">',
        '##INFO=<ID=END,Number=1,Type=Integer,Description="End position of the structural variant">',
        '##INFO=<ID=PE,Number=1,Type=Integer,Description="Paired-end support of the structural variant">',
        '##INFO=<ID=MAPQ,Number=1,Type=Integer,Description="Median mapping quality of paired-ends">',
        '##INFO=<ID=SRMAPQ,Number=1,Type=Integer,Description="Median mapping quality of split-reads">',
        '##INFO=<ID=SR,Number=1,Type=Integer,Description="Split-read support">',
        '##INFO=<ID=SRQ,Number=1,Type=Float,Description="Split-read consensus alignment quality">',
        '##INFO=<ID=CONSENSUS,Number=1,Type=String,Description="Split-read consensus sequence">',
        '##INFO=<ID=CONSBP,Number=1,Type=Integer,Description="Consensus SV breakpoint position">',
        '##INFO=<ID=CE,Number=1,Type=Float,Description="Consensus sequence entropy">',
        '##INFO=<ID=CT,Number=1,Type=String,Description="Paired-end signature induced connection type">',
        '##INFO=<ID=SVLEN,Number=1,Type=Integer,Description="Length of the SV">',
        '##INFO=<ID=IMPRECISE,Number=0,Type=Flag,Description="Imprecise structural variation">',
        '##INFO=<ID=PRECISE,Number=0,Type=Flag,Description="Precise structural variation">',
        '##INFO=<ID=SVTYPE,Number=1,Type=String,Description="Type of structural variant">',
        '##INFO=<ID=SVMETHOD,Number=1,Type=String,Description="Type of approach used to detect SV">',
        '##INFO=<ID=INSLEN,Number=1,Type=Integer,Description="Predicted length of the insertion">',
        '##INFO=<ID=HOMLEN,Number=1,Type=Integer,Description="Predicted microhomology length using a max. edit distance of 2">',
        '##ALT=<ID=DEL,Description="Deletion">',
        '##ALT=<ID=INS,Description="Insertion">',
    ]
    for c in order:
        hdr.append(f"##contig=<ID={c},length={len(ref[c])}>")
    hdr.append("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO")

    F = a.flank
    out = []
    ndel = nins = 0
    for chrom, pos, r, alt, d in recs:
        p0 = pos - 1
        seq = ref[chrom]
        if d < 0:
            ndel += 1
            sid, svtype, ct = f"DEL{ndel:08d}", "DEL", "3to5"
            end, svlen, inslen = pos + len(r) - 1, d, 0
        else:
            nins += 1
            sid, svtype, ct = f"INS{nins:08d}", "INS", "NtoN"
            end, svlen, inslen = pos, d, d
        info = ["PRECISE", f"SVTYPE={svtype}", "SVMETHOD=PANEL", f"CHR2={chrom}", f"END={end}",
                "PE=0", "MAPQ=60", f"CT={ct}", "CIPOS=-5,5", "CIEND=-5,5", "SRMAPQ=60",
                f"INSLEN={inslen}", "HOMLEN=0", "SR=2", "SRQ=1", f"SVLEN={svlen}"]
        if not a.no_consensus:
            lflank = seq[max(0, p0 - F):p0]
            cons = lflank + alt + seq[p0 + len(r):p0 + len(r) + F]
            info += [f"CONSENSUS={cons}", f"CONSBP={len(lflank) + 1}", "CE=1.9"]
        out.append(f"{chrom}\t{pos}\t{sid}\t{seq[p0]}\t<{svtype}>\t180\tPASS\t" + ";".join(info))

    with open(a.out, "w") as fh:
        fh.write("\n".join(hdr) + "\n")
        if out:
            fh.write("\n".join(out) + "\n")

    print(f"panel_records\t{n_panel}")
    print(f"panel_sv_ge50\t{n_sv}")
    print(f"sites_written\t{len(recs)}")
    print(f"sites_del\t{n_del}")
    print(f"sites_ins\t{n_ins}")
    print(f"dropped_dup\t{n_dup}")
    print(f"dropped_chrom_not_in_rep\t{n_badchrom}")
    print(f"dropped_ref_mismatch\t{n_refmismatch}")
    print(f"consensus\t{'no' if a.no_consensus else f'yes(flank={F})'}")
    if n_refmismatch:
        print(f"WARNING: {n_refmismatch} panel alleles did not match rep.fa", file=sys.stderr)


if __name__ == "__main__":
    main()

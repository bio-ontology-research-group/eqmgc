#!/usr/bin/env python3
"""
Prepare bin FASTAs for ENA submission: gzip each bin's FASTA into bin_fastas/<genome_id>.fa.gz.

Reads mags.tsv to get (genome_id, fasta_path) pairs, follows symlinks, gzips each to the
consolidated bin_fastas/ directory. Resumable — skips entries where the .fa.gz already exists
and is non-empty.

Run before 06_generate_bin_manifests.py.

Usage:  python3 prep_bin_fastas.py [--workers 8]
"""

import argparse
import csv
import gzip
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE      = os.path.dirname(os.path.abspath(__file__))
TSV       = os.path.join(HERE, "mags.tsv")
OUT_DIR   = os.path.join(HERE, "bin_fastas")


def gzip_one(src_path: str, dst_path: str) -> tuple[str, str]:
    """gzip src → dst. Atomic via .tmp. Returns (genome_id_label, status)."""
    label = os.path.basename(dst_path).replace(".fa.gz", "")
    if os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
        return label, "skip (already done)"
    if not os.path.exists(src_path):
        return label, f"MISSING source: {src_path}"
    # Use .partial (not .tmp) to avoid collision with Webin-CLI's own .tmp sentinel files
    partial = dst_path + ".partial"
    try:
        with open(src_path, "rb") as fin, gzip.open(partial, "wb", compresslevel=6) as fout:
            shutil.copyfileobj(fin, fout, length=2**20)
        os.replace(partial, dst_path)
        return label, "OK"
    except Exception as e:
        if os.path.exists(partial):
            os.remove(partial)
        return label, f"ERROR: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8, help="parallel gzip workers (default 8)")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)

    jobs = []
    with open(TSV, newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            row = {k: (v.rstrip("\r") if isinstance(v, str) else v) for k, v in row.items()}
            gid = row["genome_id"].strip()
            src = row["fasta_path"].strip()
            dst = os.path.join(OUT_DIR, f"{gid}.fa.gz")
            jobs.append((gid, src, dst))

    print(f"Total bins: {len(jobs)}  |  workers: {args.workers}  |  output dir: {OUT_DIR}")
    ok, skip, err = 0, 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(gzip_one, src, dst) for _, src, dst in jobs]
        for i, fut in enumerate(as_completed(futs), 1):
            label, status = fut.result()
            if status == "OK":         ok   += 1
            elif "skip" in status:     skip += 1
            else:                      err  += 1; print(f"  [{label}] {status}", file=sys.stderr)
            if i % 50 == 0 or i == len(futs):
                print(f"  Progress: {i}/{len(futs)}  |  OK {ok}  skip {skip}  err {err}", flush=True)

    print(f"\nDone. OK={ok}, skipped={skip}, errors={err}")
    sys.exit(0 if err == 0 else 1)


if __name__ == "__main__":
    main()

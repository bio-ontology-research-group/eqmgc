#!/usr/bin/env python3
"""MODIFY the PROGRAM field of the pilot-stage assembly analyses at ENA.

The 23 pilot-stage enrichment assemblies (15 ONT `D<n>_assembly`, 8 PacBio
`D<n>_pb_assembly`) and the 177 bins derived from them were assembled with
Flye 2.9.1-b1781 (verified 2026-09-30 in every flye.log), but were registered
with PROGRAM "Flye 2.9.5". Nothing else changes.

Targets come from the corrected local tables: every row of assemblies.tsv and
mags.tsv whose PROGRAM is the new value. Like 07/08 this script RETRIEVES the
live analysis record from the Webin drop-box, changes ONLY
ANALYSIS_TYPE/SEQUENCE_ASSEMBLY/PROGRAM, and submits that back with a MODIFY
action; the raw record is kept as modify_xml_program/<name>.orig.xml so
`--mode verify` proves by tree diff that the one field is the only change.

Per-record guards: the record's SEQUENCE_ASSEMBLY/NAME must equal the table
name, exactly one PROGRAM element must exist and carry the expected old value.
A record already carrying the new value is ALREADY_OK (resume-safe).

Usage
-----
  export WEBIN_PASSWORD=$(cat ~/.webin_pass)
  python 09_modify_assembly_program.py --mode dryrun                 # fetch + patch locally, submit nothing
  python 09_modify_assembly_program.py --mode submit --only D11_pb_assembly
  python 09_modify_assembly_program.py --mode verify --only D11_pb_assembly
  python 09_modify_assembly_program.py --mode submit                 # the rest (OK records skipped)
  python 09_modify_assembly_program.py --mode verify

Inputs : assemblies.tsv (ASSEMBLYNAME, PROGRAM, ena_assembly_accession)
         mags.tsv       (genome_id,    PROGRAM, ena_assembly_accession)
Outputs: modify_xml_program/<name>.{orig,analysis,receipt}.xml
         modify_program_preview.tsv, submission_modify_program.log
"""
from __future__ import annotations

import argparse
import csv
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSEMBLIES = HERE / "assemblies.tsv"
MAGS = HERE / "mags.tsv"
XML_DIR = HERE / "modify_xml_program"
PREVIEW = HERE / "modify_program_preview.tsv"
LOG = HERE / "submission_modify_program.log"

WEBIN_USER = "Webin-65194"
ANALYSIS_API = "https://www.ebi.ac.uk/ena/submit/drop-box/analyses/{acc}"
DROPBOX = "https://www.ebi.ac.uk/ena/submit/drop-box/submit/"

OLD_VALUE = "Flye 2.9.5"
NEW_VALUE = "Flye 2.9.1"
EXPECTED_TARGETS = 200          # 23 assemblies + 177 bins

SUBMISSION_XML = (
    '<SUBMISSION_SET>\n  <SUBMISSION>\n    <ACTIONS>\n      <ACTION>\n        <MODIFY/>\n'
    '      </ACTION>\n    </ACTIONS>\n  </SUBMISSION>\n</SUBMISSION_SET>\n'
)


def curl(args: list[str], password: str) -> tuple[int, str]:
    """Run curl; the credential goes via a config file on stdin, not argv."""
    conf = f'user = "{WEBIN_USER}:{password}"\n'
    p = subprocess.run(["curl", "-s", "-m", "120", "-K", "-", *args],
                       input=conf, capture_output=True, text=True)
    return p.returncode, p.stdout


def load_targets() -> list[dict]:
    """Rows of the two tables whose PROGRAM already carries the new value."""
    targets = []
    for path, key, source in ((ASSEMBLIES, "ASSEMBLYNAME", "assembly"), (MAGS, "genome_id", "bin")):
        with open(path) as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["PROGRAM"].strip() == NEW_VALUE:
                    acc = r["ena_assembly_accession"].strip()
                    assert acc.startswith("ERZ"), f"{r[key]}: accession {acc!r} is not an ERZ analysis"
                    targets.append({"name": r[key], "acc": acc, "source": source})
    names = [t["name"] for t in targets]
    assert len(targets) == EXPECTED_TARGETS, f"{len(targets)} targets, expected {EXPECTED_TARGETS}"
    assert len(set(names)) == len(names), "duplicate names"
    assert len({t["acc"] for t in targets}) == len(targets), "duplicate accessions"
    return targets


def fetch_analysis(acc: str, password: str) -> tuple[ET.Element | None, str]:
    rc, body = curl([ANALYSIS_API.format(acc=acc)], password)
    if rc != 0 or not body.strip() or "<ErrorDetails" in body:
        return None, body
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None, body
    el = root if root.tag == "ANALYSIS" else root.find(".//ANALYSIS")
    return el, body


def patch_program(analysis: ET.Element, name: str) -> tuple[str, str]:
    """Strict single-field patch. Returns (PATCHED | ALREADY_OK | FAILED, detail)."""
    sa = analysis.find("./ANALYSIS_TYPE/SEQUENCE_ASSEMBLY")
    if sa is None:
        return "FAILED", "no ANALYSIS_TYPE/SEQUENCE_ASSEMBLY"
    got = (sa.findtext("NAME") or "").strip()
    if got != name:
        return "FAILED", f"record NAME {got!r} != expected {name!r}"
    progs = sa.findall("PROGRAM")
    if len(progs) != 1:
        return "FAILED", f"{len(progs)} PROGRAM elements"
    val = (progs[0].text or "").strip()
    if val == NEW_VALUE:
        return "ALREADY_OK", val
    if val != OLD_VALUE:
        return "FAILED", f"unexpected current PROGRAM {val!r}"
    progs[0].text = NEW_VALUE
    return "PATCHED", val


def element_diffs(a: ET.Element, b: ET.Element, path: str = "") -> list[str]:
    diffs = []
    here = f"{path}/{a.tag}"
    if a.tag != b.tag:
        return [f"{here}: tag {a.tag!r} != {b.tag!r}"]
    if (a.text or "").strip() != (b.text or "").strip():
        diffs.append(f"{here}: text {(a.text or '').strip()!r} != {(b.text or '').strip()!r}")
    if a.attrib != b.attrib:
        diffs.append(f"{here}: attrib {a.attrib!r} != {b.attrib!r}")
    ca, cb = list(a), list(b)
    if len(ca) != len(cb):
        diffs.append(f"{here}: {len(ca)} children != {len(cb)}")
    for i, (x, y) in enumerate(zip(ca, cb)):
        diffs.extend(element_diffs(x, y, f"{here}[{i}]"))
    return diffs


def already_ok() -> set[str]:
    if not LOG.exists():
        return set()
    done = set()
    with open(LOG) as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] in ("OK", "ALREADY_OK"):
                done.add(parts[0])
    return done


def run_verify(targets: list[dict], password: str) -> None:
    n_ok = n_bad = 0
    for t in targets:
        name, acc = t["name"], t["acc"]
        orig_path = XML_DIR / f"{name}.orig.xml"
        if not orig_path.exists():
            print(f"{name:<20} {acc:<13} NO {orig_path.name} — run dryrun first"); n_bad += 1; continue
        root = ET.fromstring(orig_path.read_text())
        orig = root if root.tag == "ANALYSIS" else root.find(".//ANALYSIS")
        live, _ = fetch_analysis(acc, password)
        if live is None:
            print(f"{name:<20} {acc:<13} RETRIEVAL FAILED"); n_bad += 1; continue
        diffs = element_diffs(orig, live)
        allowed = [d for d in diffs if "PROGRAM" in d and OLD_VALUE in d and NEW_VALUE in d]
        others = [d for d in diffs if d not in allowed]
        if len(allowed) == 1 and not others:
            n_ok += 1
        else:
            n_bad += 1
            print(f"{name:<20} {acc:<13} UNEXPECTED DIFFS:")
            for d in (others or diffs)[:10]:
                print(f"    {d}")
            if not diffs:
                print("    (no diff at all — record still carries the old value?)")
    print(f"\n=== VERIFY: {n_ok} OK (exactly the one field changed), {n_bad} not OK ===")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--password", default=os.environ.get("WEBIN_PASSWORD"))
    ap.add_argument("--mode", choices=["dryrun", "submit", "verify"], default="dryrun")
    ap.add_argument("--only", help="process a single assembly or bin name (first test submission)")
    args = ap.parse_args()
    if not args.password:
        sys.exit("ERROR: no password given (--password or WEBIN_PASSWORD).")

    targets = load_targets()
    if args.only:
        targets = [t for t in targets if t["name"] == args.only]
        if not targets:
            sys.exit(f"ERROR: {args.only} not among the {EXPECTED_TARGETS} targets")

    if args.mode == "verify":
        run_verify(targets, args.password)
        return

    skip = already_ok() if args.mode == "submit" else set()
    if skip:
        print(f"Resuming — {len(skip)} already OK in {LOG.name}, skipping those.")
    XML_DIR.mkdir(exist_ok=True)
    (XML_DIR / "submission.xml").write_text(SUBMISSION_XML)
    if args.mode == "submit" and not LOG.exists():
        LOG.write_text("name\tstatus\tdetail\n")

    preview = []
    n_ok = n_fail = n_skip = n_already = 0
    print(f"{'name':<20} {'accession':<13} {'source':<9} status")
    for t in targets:
        name, acc = t["name"], t["acc"]
        if name in skip:
            n_skip += 1; continue
        analysis, body = fetch_analysis(acc, args.password)
        if analysis is None:
            n_fail += 1; preview.append((name, acc, t["source"], "RETRIEVAL_FAILED"))
            print(f"{name:<20} {acc:<13} {t['source']:<9} RETRIEVAL FAILED")
            if args.mode == "submit":
                LOG.open("a").write(f"{name}\tFAILED\tretrieval failed\n")
            continue
        (XML_DIR / f"{name}.orig.xml").write_text(body)
        status, detail = patch_program(analysis, name)
        if status == "ALREADY_OK":
            n_already += 1; preview.append((name, acc, t["source"], "ALREADY_OK"))
            print(f"{name:<20} {acc:<13} {t['source']:<9} already {NEW_VALUE}")
            if args.mode == "submit":
                LOG.open("a").write(f"{name}\tALREADY_OK\t\n")
            continue
        if status == "FAILED":
            n_fail += 1; preview.append((name, acc, t["source"], f"FAILED: {detail}"))
            print(f"{name:<20} {acc:<13} {t['source']:<9} FAILED: {detail}")
            if args.mode == "submit":
                LOG.open("a").write(f"{name}\tFAILED\t{detail[:200]}\n")
            continue
        analysis.set("accession", acc)
        aset = ET.Element("ANALYSIS_SET"); aset.append(analysis)
        xml_path = XML_DIR / f"{name}.analysis.xml"
        ET.ElementTree(aset).write(xml_path, encoding="UTF-8", xml_declaration=True)
        print(f"{name:<20} {acc:<13} {t['source']:<9} {detail} -> {NEW_VALUE}")
        preview.append((name, acc, t["source"], "READY"))
        if args.mode == "dryrun":
            continue
        rc, rbody = curl(["-F", f"SUBMISSION=@{XML_DIR / 'submission.xml'}",
                          "-F", f"ANALYSIS=@{xml_path}", DROPBOX], args.password)
        ok = rc == 0 and 'success="true"' in rbody
        (XML_DIR / f"{name}.receipt.xml").write_text(rbody)
        if ok:
            n_ok += 1; LOG.open("a").write(f"{name}\tOK\t{OLD_VALUE} -> {NEW_VALUE}\n")
        else:
            n_fail += 1
            err = (" | ".join(e.strip() for e in ET.fromstring(rbody).itertext() if e.strip())
                   if rbody.strip().startswith("<") else rbody[:200])
            print(f"  FAILED: {err[:300]}")
            LOG.open("a").write(f"{name}\tFAILED\t{err[:200]}\n")

    if args.mode == "dryrun" and not args.only:
        with open(PREVIEW, "w") as fh:
            fh.write("name\tERZ\tsource\tstatus\n")
            for row in preview:
                fh.write("\t".join(row) + "\n")
    print()
    if args.mode == "dryrun":
        ready = sum(1 for r in preview if r[3] == "READY")
        print(f"DRY RUN — {ready} records patched and ready in {XML_DIR.name}/, {n_already} already OK, "
              f"{n_fail} failed. Nothing submitted.")
    else:
        print(f"=== MODIFY complete: {n_ok} OK, {n_already} already OK, {n_fail} failed, {n_skip} skipped ===")


if __name__ == "__main__":
    main()

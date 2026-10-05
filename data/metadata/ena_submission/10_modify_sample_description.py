#!/usr/bin/env python3
"""MODIFY the DESCRIPTION of the two BioSamples whose medium was recorded as "Simulated Medium A (SIM-A)".

The label had no documented meaning and the isolation protocol uses one simulated desert medium (SIM), so
the metadata tables were relabelled on 2026-10-05 and the ENA records follow. ENA MODIFY replaces the whole
sample record, so the current record is retrieved from the Webin drop-box, only DESCRIPTION is changed, and
the record is submitted back. The two targets are the Site 59 algae isolates sample11 and sample12.

Usage
-----
  export WEBIN_PASSWORD=$(cat ~/.webin_pass)
  python3 10_modify_sample_description.py --mode dryrun     # fetch, patch, show; submit nothing
  python3 10_modify_sample_description.py --mode submit
  python3 10_modify_sample_description.py --mode verify     # re-fetch and confirm only DESCRIPTION changed

Inputs : ../metadata_isolates.tsv (sample_name, culture_medium, ena_accession)
Outputs: modify_xml_description/<alias>.{orig,sample,receipt}.xml, submission_modify_description.log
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
ISOLATES = HERE.parent / "metadata_isolates.tsv"
XML_DIR = HERE / "modify_xml_description"
LOG = HERE / "submission_modify_description.log"
TARGET_ALIASES = ("sample11", "sample12")
OLD_TEXT = "Simulated Medium A (SIM-A)"
NEW_TEXT = "Simulated Medium (SIM)"

WEBIN_USER = "Webin-65194"
SAMPLE_API = "https://www.ebi.ac.uk/ena/submit/drop-box/samples/{acc}"
DROPBOX = "https://www.ebi.ac.uk/ena/submit/drop-box/submit/"
SUBMISSION_XML = (
    '<SUBMISSION_SET>\n  <SUBMISSION>\n    <ACTIONS>\n      <ACTION>\n        <MODIFY/>\n'
    '      </ACTION>\n    </ACTIONS>\n  </SUBMISSION>\n</SUBMISSION_SET>\n'
)


def curl(args: list[str], password: str) -> tuple[int, str]:
    """Run curl; the credential goes via a config file on stdin, not argv."""
    conf = f'user = "{WEBIN_USER}:{password}"\n'
    p = subprocess.run(["curl", "-s", "-m", "120", "-K", "-", *args], input=conf, capture_output=True, text=True)
    return p.returncode, p.stdout


def load_targets() -> list[dict]:
    with open(ISOLATES) as fh:
        rows = {r["sample_name"]: r for r in csv.DictReader(fh, delimiter="\t")}
    targets = []
    for alias in TARGET_ALIASES:
        r = rows[alias]
        assert r["culture_medium"] == NEW_TEXT, f"{alias}: metadata medium is {r['culture_medium']!r}, relabel it first"
        assert r["ena_accession"].startswith("ERS"), f"{alias}: no ERS accession"
        targets.append({"alias": alias, "acc": r["ena_accession"]})
    return targets


def fetch_sample(acc: str, password: str) -> tuple[ET.Element | None, str]:
    rc, body = curl([SAMPLE_API.format(acc=acc)], password)
    if rc != 0 or not body.strip() or "<ErrorDetails" in body:
        return None, body
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None, body
    return (root if root.tag == "SAMPLE" else root.find(".//SAMPLE")), body


def patch_description(sample: ET.Element) -> tuple[str, str]:
    """Strict single-field patch. Returns (PATCHED | ALREADY_OK | FAILED, detail)."""
    d = sample.find("DESCRIPTION")
    if d is None or not d.text:
        return "FAILED", "no DESCRIPTION"
    if OLD_TEXT not in d.text:
        return ("ALREADY_OK", d.text) if NEW_TEXT in d.text else ("FAILED", f"unexpected description {d.text!r}")
    old = d.text
    d.text = d.text.replace(OLD_TEXT, NEW_TEXT)
    return "PATCHED", old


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


def run_verify(targets: list[dict], password: str) -> None:
    n_ok = n_bad = 0
    for t in targets:
        orig_path = XML_DIR / f"{t['alias']}.orig.xml"
        if not orig_path.exists():
            print(f"{t['alias']:<10} {t['acc']:<13} no {orig_path.name}, run dryrun first"); n_bad += 1; continue
        root = ET.fromstring(orig_path.read_text())
        orig = root if root.tag == "SAMPLE" else root.find(".//SAMPLE")
        live, _ = fetch_sample(t["acc"], password)
        if live is None:
            print(f"{t['alias']:<10} {t['acc']:<13} RETRIEVAL FAILED"); n_bad += 1; continue
        diffs = element_diffs(orig, live)
        allowed = [d for d in diffs if "DESCRIPTION" in d and OLD_TEXT in d and NEW_TEXT in d]
        others = [d for d in diffs if d not in allowed]
        if len(allowed) == 1 and not others:
            n_ok += 1; print(f"{t['alias']:<10} {t['acc']:<13} OK: only DESCRIPTION changed")
        else:
            n_bad += 1; print(f"{t['alias']:<10} {t['acc']:<13} UNEXPECTED: {(others or diffs or ['no change'])[:5]}")
    print(f"\n=== VERIFY: {n_ok} OK, {n_bad} not OK ===")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--password", default=os.environ.get("WEBIN_PASSWORD"))
    ap.add_argument("--mode", choices=["dryrun", "submit", "verify"], default="dryrun")
    args = ap.parse_args()
    if not args.password:
        sys.exit("ERROR: no password given (--password or WEBIN_PASSWORD).")
    targets = load_targets()
    if args.mode == "verify":
        run_verify(targets, args.password); return
    XML_DIR.mkdir(exist_ok=True)
    (XML_DIR / "submission.xml").write_text(SUBMISSION_XML)
    if args.mode == "submit" and not LOG.exists():
        LOG.write_text("alias\tstatus\tdetail\n")
    n_ok = n_fail = 0
    for t in targets:
        alias, acc = t["alias"], t["acc"]
        sample, body = fetch_sample(acc, args.password)
        if sample is None:
            n_fail += 1; print(f"{alias:<10} {acc:<13} RETRIEVAL FAILED: {body[:200]}"); continue
        (XML_DIR / f"{alias}.orig.xml").write_text(body)
        status, detail = patch_description(sample)
        if status != "PATCHED":
            print(f"{alias:<10} {acc:<13} {status}: {detail}")
            if status == "FAILED":
                n_fail += 1
            continue
        sample.set("accession", acc)
        sset = ET.Element("SAMPLE_SET"); sset.append(sample)
        xml_path = XML_DIR / f"{alias}.sample.xml"
        ET.ElementTree(sset).write(xml_path, encoding="UTF-8", xml_declaration=True)
        print(f"{alias:<10} {acc:<13} {detail!r} -> {sample.findtext('DESCRIPTION')!r}")
        if args.mode == "dryrun":
            continue
        rc, rbody = curl(["-F", f"SUBMISSION=@{XML_DIR / 'submission.xml'}", "-F", f"SAMPLE=@{xml_path}", DROPBOX], args.password)
        (XML_DIR / f"{alias}.receipt.xml").write_text(rbody)
        if rc == 0 and 'success="true"' in rbody:
            n_ok += 1; LOG.open("a").write(f"{alias}\tOK\t{OLD_TEXT} -> {NEW_TEXT}\n")
        else:
            n_fail += 1
            err = (" | ".join(e.strip() for e in ET.fromstring(rbody).itertext() if e.strip())
                   if rbody.strip().startswith("<") else rbody[:200])
            print(f"  FAILED: {err[:300]}"); LOG.open("a").write(f"{alias}\tFAILED\t{err[:200]}\n")
    print("\nDRY RUN: nothing submitted." if args.mode == "dryrun" else f"\n=== MODIFY complete: {n_ok} OK, {n_fail} failed ===")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""MODIFY the location fields of the thermophile BioSamples: 11 environmental samples, their 72 cultures and the
6 binned-metagenome samples derived from those cultures.

The four thermophile collection points were registered against Sites 50 and 52; the Trip 5 field
sheet places them at Sites 54, 55 and 56 (metadata corrected 2026-10-18, `data/metadata/README.md`).
ENA MODIFY replaces the whole sample record, so each record is retrieved from the Webin drop-box,
only the location fields are changed to the values now in the local tables, and the record is
submitted back. The local tables are the desired state: `env_samples_ena.tsv` for the environmental
samples and `cultures_ena.tsv` for the cultures (both kept in step with `env_samples.tsv` by
`../sync_env_sample_fields.py`).

Fields changed
--------------
  environmental samples : TITLE; attributes "collection date", "geographic location (latitude)",
                          "geographic location (longitude)", "local environmental context"
  culture samples       : attributes "isolation_source", "lat_lon", "collection date",
                          "geographic location (region and locality)"
  binned samples        : attributes "isolation_source", "collection date", "geographic location (latitude)",
                          "geographic location (longitude)", "local environmental context"
                          (`binned_biosamples.tsv`; accession = SAMPLE column of `mags.tsv`)

Usage
-----
  export WEBIN_PASSWORD=$(cat ~/.webin_pass)
  python3 11_modify_sample_location.py --mode dryrun            # fetch, patch, show; submit nothing
  python3 11_modify_sample_location.py --mode submit --only EQ-C1-D
  python3 11_modify_sample_location.py --mode submit
  python3 11_modify_sample_location.py --mode verify            # re-fetch, confirm only these fields changed

Outputs: modify_xml_location/<alias>.{orig,sample,receipt}.xml, submission_modify_location.log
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
ENV_SAMPLES = HERE.parent / "env_samples.tsv"
ENV_ENA = HERE / "env_samples_ena.tsv"
CULTURES_ENA = HERE / "cultures_ena.tsv"
XML_DIR = HERE / "modify_xml_location"
LOG = HERE / "submission_modify_location.log"
ENV_PREFIX = "EQ-C"

ENV_FIELDS = {   # ENA attribute tag -> env_samples_ena.tsv column
    "collection date": "collection date",
    "geographic location (latitude)": "geographic location (latitude)",
    "geographic location (longitude)": "geographic location (longitude)",
    "local environmental context": "local environmental context",
}
CULTURE_FIELDS = {   # ENA attribute tag -> cultures_ena.tsv column
    "isolation_source": "isolation_source",
    "lat_lon": "lat_lon",
    "collection date": "collection date",
    "geographic location (region and locality)": "geographic location (region and locality)",
}
BINNED_ENA = HERE / "binned_biosamples.tsv"
MAGS = HERE / "mags.tsv"                     # SAMPLE column = the bin's BioSample accession
BINNED_FIELDS = {   # ENA attribute tag -> binned_biosamples.tsv column (ERC000050 binned metagenome)
    "isolation_source": "isolation_source",
    "collection date": "collection date",
    "geographic location (latitude)": "geographic location (latitude)",
    "geographic location (longitude)": "geographic location (longitude)",
    "broad-scale environmental context": "broad-scale environmental context",
    "local environmental context": "local environmental context",
    "environmental medium": "environmental medium",
}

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


def read_ena_table(path: Path) -> list[dict]:
    """ENA tables carry a checklist line before the header."""
    with open(path, newline="") as fh:
        next(fh)
        return list(csv.DictReader(fh, delimiter="\t"))


def load_targets() -> list[dict]:
    """One target per BioSample: alias, accession, kind, desired title (env only) and attribute values."""
    with open(ENV_SAMPLES, newline="") as fh:
        env = {r["sample_id"]: r for r in csv.DictReader(fh, delimiter="\t") if r["sample_id"].startswith(ENV_PREFIX)}
    ers = {r["ena_accession"]: r["sample_id"] for r in env.values()}
    targets = []
    for r in read_ena_table(ENV_ENA):
        if r["sample_alias"] in env:
            targets.append({"alias": r["sample_alias"], "acc": env[r["sample_alias"]]["ena_accession"], "kind": "env",
                            "title": r["sample_title"], "attrs": {tag: r[col] for tag, col in ENV_FIELDS.items()}})
    for r in read_ena_table(CULTURES_ENA):
        if r["sample_derived_from"] in ers:
            acc = r.get("ena_accession") or ""
            targets.append({"alias": r["sample_alias"], "acc": acc, "kind": "culture", "title": None,
                            "attrs": {tag: r[col] for tag, col in CULTURE_FIELDS.items()},
                            "derived_from": r["sample_derived_from"]})
    for t in targets:
        if not t["acc"]:
            # culture accessions live in the metadata table, not in cultures_ena.tsv
            t["acc"] = culture_accession(t["alias"])
        assert t["acc"].startswith("ERS"), f"{t['alias']}: no ERS accession"
    # binned-metagenome BioSamples derived from those cultures (their location is the culture's)
    culture_ers = {t["acc"] for t in targets if t["kind"] == "culture"}
    with open(MAGS, newline="") as fh:
        bin_acc = {r["genome_id"]: r["SAMPLE"] for r in csv.DictReader(fh, delimiter="\t")}
    for r in read_ena_table(BINNED_ENA):
        if r["sample derived from"] in culture_ers:
            acc = bin_acc.get(r["sample_alias"], "")
            assert acc.startswith("ERS"), f"{r['sample_alias']}: no bin BioSample accession in mags.tsv"
            targets.append({"alias": r["sample_alias"], "acc": acc, "kind": "binned", "title": None,
                            "attrs": {tag: r[col] for tag, col in BINNED_FIELDS.items()},
                            "derived_from": r["sample derived from"]})
    return targets


def culture_accession(alias: str) -> str:
    with open(HERE.parent / "metadata_thermophilic.tsv", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["sample_name"] == alias:
                return r["ena_accession"]
    return ""


def fetch_sample(acc: str, password: str) -> tuple[ET.Element | None, str]:
    rc, body = curl([SAMPLE_API.format(acc=acc)], password)
    if rc != 0 or not body.strip() or "<ErrorDetails" in body:
        return None, body
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None, body
    return (root if root.tag == "SAMPLE" else root.find(".//SAMPLE")), body


def patch(sample: ET.Element, target: dict) -> tuple[str, list[str]]:
    """Set the target fields; returns (PATCHED | ALREADY_OK | FAILED, list of 'tag: old -> new')."""
    changes = []
    if target["title"] is not None:
        t = sample.find("TITLE")
        if t is None:
            return "FAILED", ["no TITLE element"]
        if (t.text or "") != target["title"]:
            changes.append(f"TITLE: {t.text!r} -> {target['title']!r}")
            t.text = target["title"]
    attrs = {a.findtext("TAG"): a for a in sample.iter("SAMPLE_ATTRIBUTE")}
    for tag, new in target["attrs"].items():
        a = attrs.get(tag)
        if a is None:
            return "FAILED", [f"attribute {tag!r} missing from the live record"]
        v = a.find("VALUE")
        if (v.text or "") != new:
            changes.append(f"{tag}: {v.text!r} -> {new!r}")
            v.text = new
    return ("PATCHED" if changes else "ALREADY_OK"), changes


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
        status, remaining = patch(live, t)          # live already at the desired state -> ALREADY_OK
        diffs = element_diffs(orig, live)
        allowed_keys = set(t["attrs"]) | ({"TITLE"} if t["title"] is not None else set())
        unexpected = [d for d in diffs if not any(k in d for k in allowed_keys)
                      and "SAMPLE_ATTRIBUTE" not in d and "VALUE" not in d and "TITLE" not in d]
        if status == "ALREADY_OK" and not unexpected:
            n_ok += 1; print(f"{t['alias']:<10} {t['acc']:<13} OK: live record at the corrected location")
        else:
            n_bad += 1; print(f"{t['alias']:<10} {t['acc']:<13} NOT OK: {(remaining or unexpected)[:4]}")
    print(f"\n=== VERIFY: {n_ok} OK, {n_bad} not OK ===")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--password", default=os.environ.get("WEBIN_PASSWORD"))
    ap.add_argument("--mode", choices=["dryrun", "submit", "verify"], default="dryrun")
    ap.add_argument("--only", help="comma-separated aliases")
    args = ap.parse_args()
    if not args.password:
        sys.exit("ERROR: no password given (--password or WEBIN_PASSWORD).")
    targets = load_targets()
    if args.only:
        keep = set(args.only.split(","))
        targets = [t for t in targets if t["alias"] in keep]
    print(f"{len(targets)} BioSamples ({sum(t['kind'] == 'env' for t in targets)} environmental, "
          f"{sum(t['kind'] == 'culture' for t in targets)} cultures, {sum(t['kind'] == 'binned' for t in targets)} bins)")
    if args.mode == "verify":
        run_verify(targets, args.password); return
    XML_DIR.mkdir(exist_ok=True)
    (XML_DIR / "submission.xml").write_text(SUBMISSION_XML)
    if args.mode == "submit" and not LOG.exists():
        LOG.write_text("alias\tstatus\tdetail\n")
    n_ok = n_fail = n_same = 0
    for t in targets:
        alias, acc = t["alias"], t["acc"]
        sample, body = fetch_sample(acc, args.password)
        if sample is None:
            n_fail += 1; print(f"{alias:<10} {acc:<13} RETRIEVAL FAILED: {body[:200]}"); continue
        (XML_DIR / f"{alias}.orig.xml").write_text(body)
        status, changes = patch(sample, t)
        if status == "FAILED":
            n_fail += 1; print(f"{alias:<10} {acc:<13} FAILED: {changes}"); continue
        if status == "ALREADY_OK":
            n_same += 1; print(f"{alias:<10} {acc:<13} already at the corrected location"); continue
        sample.set("accession", acc)
        sset = ET.Element("SAMPLE_SET"); sset.append(sample)
        xml_path = XML_DIR / f"{alias}.sample.xml"
        ET.ElementTree(sset).write(xml_path, encoding="UTF-8", xml_declaration=True)
        print(f"{alias:<10} {acc:<13} " + "; ".join(changes))
        if args.mode == "dryrun":
            continue
        rc, rbody = curl(["-F", f"SUBMISSION=@{XML_DIR / 'submission.xml'}", "-F", f"SAMPLE=@{xml_path}", DROPBOX], args.password)
        (XML_DIR / f"{alias}.receipt.xml").write_text(rbody)
        if rc == 0 and 'success="true"' in rbody:
            n_ok += 1; LOG.open("a").write(f"{alias}\tOK\t{'; '.join(changes)}\n")
        else:
            n_fail += 1
            err = (" | ".join(e.strip() for e in ET.fromstring(rbody).itertext() if e.strip())
                   if rbody.strip().startswith("<") else rbody[:200])
            print(f"  FAILED: {err[:300]}"); LOG.open("a").write(f"{alias}\tFAILED\t{err[:200]}\n")
    print("\nDRY RUN: nothing submitted." if args.mode == "dryrun"
          else f"\n=== MODIFY complete: {n_ok} OK, {n_same} unchanged, {n_fail} failed ===")


if __name__ == "__main__":
    main()

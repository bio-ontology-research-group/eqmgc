#!/usr/bin/env python3
"""MODIFY the `project name` attribute on 579 BioSamples to the RAK-PR name.

Targets (decision 2026-09-01, see notes/ENA_SESSION_HANDOFF.md):
  - 36 environmental samples ERS29723896-ERS29723931 (current value: "eqmgc")
  - 543 binned BioSamples  ERS30139820-ERS30140362 (current value:
    "Empty Quarter Microbial Genome Catalogue")
New value: "Rub' al-Khali Pangenome Reference (RAK-PR)". Nothing else changes.
The 326 culture BioSamples never carried the attribute and are never touched.

ENA MODIFY replaces the whole sample record, so each submission must carry the
sample's full metadata. Like 07_modify_biosamples.py this script RETRIEVES the
current record from ENA, changes ONLY the one attribute value, and submits that
back. It never composes a record from the local sheets (a rebuild silently
loses center_name, IDENTIFIERS and checklist version). The raw fetched record
is kept as modify_xml_projname/<alias>.orig.xml so `--mode verify` can prove,
by tree diff, that the one VALUE is the only thing that changed.

Per-record safety: the fetch is keyed by ERS; the record's own alias must match
the expected alias (join guard), and the record must carry EXACTLY ONE
attribute with TAG `project name` whose value is the expected old value.
Anything else (absent, duplicated, case/whitespace-differing tag, unexpected
value) fails that record loudly and submits nothing for it. A record already
carrying the new value is skipped as ALREADY_OK (resume-safe).

Usage
-----
  # 1. preview: fetch all 579 live records, patch locally, write the preview
  #    table, submit nothing
  python 08_modify_project_name.py --mode dryrun

  # 2. submit ONE sample and verify before doing the rest
  python 08_modify_project_name.py --mode submit --only C-1.1
  python 08_modify_project_name.py --mode verify --only C-1.1

  # 3. submit the remaining samples (already-OK aliases are skipped)
  python 08_modify_project_name.py --mode submit

  # 4. prove only the one field changed (all records, or --sample 25)
  python 08_modify_project_name.py --mode verify

Password: WEBIN_PASSWORD env var or --password; typically
  WEBIN_PASSWORD=$(cat ~/.webin_pass) python 08_modify_project_name.py ...
The credential is passed to curl as an in-memory config on stdin, never in
argv (ps-visible on a shared node) and never printed.

Inputs : ../env_samples.tsv                      (36 env aliases + ERS)
         Webin-accessions-2026-05-12T08_57_51.030+01_00.txt  (543 bin aliases + ERS)
         env_samples_ena.tsv / binned_biosamples.tsv          (alias cross-check only)
Outputs: modify_xml_projname/<alias>.orig.xml    (record as fetched)
         modify_xml_projname/<alias>.sample.xml  (patched record)
         modify_xml_projname/<alias>.receipt.xml (submit mode)
         modify_projname_preview.tsv             (dryrun preview table)
         submission_modify_projname.log          (alias, status, detail)
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_MAP = HERE.parent / "env_samples.tsv"
BIN_MAP = HERE / "Webin-accessions-2026-05-12T08_57_51.030+01_00.txt"
ENV_SHEET = HERE / "env_samples_ena.tsv"
BIN_SHEET = HERE / "binned_biosamples.tsv"
XML_DIR = HERE / "modify_xml_projname"
PREVIEW = HERE / "modify_projname_preview.tsv"
LOG = HERE / "submission_modify_projname.log"

WEBIN_USER = "Webin-65194"
# Private samples are NOT served by the public browser API (404 even with auth);
# the Webin drop-box returns the full submitted record.
SAMPLE_API = "https://www.ebi.ac.uk/ena/submit/drop-box/samples/{acc}"
DROPBOX = "https://www.ebi.ac.uk/ena/submit/drop-box/submit/"

ATTR_TAG = "project name"
NEW_VALUE = "Rub' al-Khali Pangenome Reference (RAK-PR)"
OLD_ENV = "eqmgc"
OLD_BIN = "Empty Quarter Microbial Genome Catalogue"

ENV_ERS_FIRST, ENV_ERS_LAST = "ERS29723896", "ERS29723931"
BIN_ERS_FIRST, BIN_ERS_LAST = "ERS30139820", "ERS30140362"

SUBMISSION_XML = (
    '<SUBMISSION_SET>\n'
    '  <SUBMISSION>\n'
    '    <ACTIONS>\n'
    '      <ACTION>\n'
    '        <MODIFY/>\n'
    '      </ACTION>\n'
    '    </ACTIONS>\n'
    '  </SUBMISSION>\n'
    '</SUBMISSION_SET>\n'
)


def curl(args: list[str], password: str) -> tuple[int, str]:
    """Run curl; the credential goes via a config file on stdin, not argv."""
    conf = f'user = "{WEBIN_USER}:{password}"\n'
    p = subprocess.run(["curl", "-s", "-m", "120", "-K", "-", *args],
                       input=conf, capture_output=True, text=True)
    return p.returncode, p.stdout


def sheet_aliases(path: Path) -> set[str]:
    """sample_alias column of a 3-line-header ENA registration sheet
    (line 1 = checklist, line 2 = header, line 3 = #units)."""
    lines = path.read_text().splitlines()
    header = lines[1].split("\t")
    idx = header.index("sample_alias")
    return {ln.split("\t")[idx] for ln in lines[3:] if ln.strip()}


def load_targets() -> list[dict]:
    """579 targets: alias, ERS, expected old value; joins asserted up front."""
    env = []
    with open(ENV_MAP) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            env.append({"alias": r["sample_id"], "acc": r["ena_accession"],
                        "old": OLD_ENV, "source": "env"})
    bins = []
    with open(BIN_MAP) as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["TYPE"] == "SAMPLE":
                bins.append({"alias": r["ALIAS"], "acc": r["ACCESSION"],
                             "old": OLD_BIN, "source": "bin"})

    def check(name, rows, n, first, last, sheet):
        assert len(rows) == n, f"{name}: {len(rows)} rows, expected {n}"
        aliases = [r["alias"] for r in rows]
        accs = sorted(r["acc"] for r in rows)
        assert len(set(aliases)) == n, f"{name}: duplicate aliases"
        assert len(set(accs)) == n, f"{name}: duplicate accessions"
        assert accs[0] == first and accs[-1] == last, \
            f"{name}: ERS range {accs[0]}-{accs[-1]}, expected {first}-{last}"
        expected = sheet_aliases(sheet)
        assert set(aliases) == expected, \
            f"{name}: aliases disagree with {sheet.name}: " \
            f"only-here={sorted(set(aliases) - expected)[:5]} " \
            f"only-sheet={sorted(expected - set(aliases))[:5]}"

    check("env", env, 36, ENV_ERS_FIRST, ENV_ERS_LAST, ENV_SHEET)
    check("bin", bins, 543, BIN_ERS_FIRST, BIN_ERS_LAST, BIN_SHEET)
    targets = env + bins
    assert len(targets) == 579
    return targets


def fetch_sample(acc: str, password: str) -> tuple[ET.Element | None, str]:
    """Retrieve the current record; returns (SAMPLE element, raw body)."""
    rc, body = curl([SAMPLE_API.format(acc=acc)], password)
    if rc != 0 or not body.strip() or "<ErrorDetails" in body:
        return None, body
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None, body
    sample = root if root.tag == "SAMPLE" else root.find(".//SAMPLE")
    return sample, body


def patch_project_name(sample: ET.Element, alias: str, expect_old: str) -> tuple[str, str]:
    """Strict single-attribute patch. Returns (status, detail):
    PATCHED / ALREADY_OK / FAILED."""
    got_alias = sample.get("alias")
    if got_alias != alias:
        return "FAILED", f"record alias {got_alias!r} != expected {alias!r}"
    hits = []
    tags = []
    for a in sample.findall("./SAMPLE_ATTRIBUTES/SAMPLE_ATTRIBUTE"):
        tag_el = a.find("TAG")
        tag = tag_el.text if tag_el is not None else None
        tags.append(tag)
        if tag == ATTR_TAG:
            hits.append(a)
    if len(hits) != 1:
        near = [t for t in tags if t and t.strip().lower() == ATTR_TAG]
        return "FAILED", (f"{len(hits)} attributes with TAG {ATTR_TAG!r}"
                          f" (near-matches: {near!r}; all tags: {tags!r})")
    val_el = hits[0].find("VALUE")
    val = val_el.text if val_el is not None else None
    if val == NEW_VALUE:
        return "ALREADY_OK", val
    if val != expect_old:
        return "FAILED", f"unexpected current value {val!r} (expected {expect_old!r})"
    val_el.text = NEW_VALUE
    return "PATCHED", val


def element_diffs(a: ET.Element, b: ET.Element, path: str = "") -> list[str]:
    """Recursive tree diff; returns human-readable difference paths."""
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


def run_verify(targets: list[dict], password: str, sample_n: int | None) -> None:
    """Re-fetch live records; the only allowed diff vs <alias>.orig.xml is the
    project name VALUE (old -> new)."""
    if sample_n:
        targets = random.sample(targets, min(sample_n, len(targets)))
        print(f"Verifying a random sample of {len(targets)} records.")
    n_ok = n_bad = 0
    for t in targets:
        alias, acc = t["alias"], t["acc"]
        orig_path = XML_DIR / f"{alias}.orig.xml"
        if not orig_path.exists():
            print(f"{alias:<12} {acc:<14} NO {orig_path.name} — run dryrun first")
            n_bad += 1
            continue
        orig_root = ET.fromstring(orig_path.read_text())
        orig = orig_root if orig_root.tag == "SAMPLE" else orig_root.find(".//SAMPLE")
        live, _ = fetch_sample(acc, password)
        if live is None:
            print(f"{alias:<12} {acc:<14} RETRIEVAL FAILED")
            n_bad += 1
            continue
        diffs = element_diffs(orig, live)
        allowed = [d for d in diffs
                   if "VALUE" in d and t["old"] in d and NEW_VALUE in d]
        others = [d for d in diffs if d not in allowed]
        if len(allowed) == 1 and not others:
            n_ok += 1
        else:
            n_bad += 1
            print(f"{alias:<12} {acc:<14} UNEXPECTED DIFFS:")
            for d in (others or diffs)[:10]:
                print(f"    {d}")
            if not diffs:
                print("    (no diff at all — record still carries the old value?)")
    print(f"\n=== VERIFY: {n_ok} OK (exactly the one field changed), {n_bad} not OK ===")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--password", default=os.environ.get("WEBIN_PASSWORD"),
                    help="Webin password (or set WEBIN_PASSWORD)")
    ap.add_argument("--mode", choices=["dryrun", "submit", "verify"], default="dryrun")
    ap.add_argument("--only", help="process a single sample_alias (use for the first test submission)")
    ap.add_argument("--sample", type=int,
                    help="verify mode: spot-check N random records instead of all")
    args = ap.parse_args()

    if not args.password:
        sys.exit("ERROR: no password given (--password or WEBIN_PASSWORD).")

    targets = load_targets()
    if args.only:
        targets = [t for t in targets if t["alias"] == args.only]
        if not targets:
            sys.exit(f"ERROR: alias {args.only} not among the 579 targets")

    if args.mode == "verify":
        run_verify(targets, args.password, args.sample)
        return

    skip = already_ok() if args.mode == "submit" else set()
    if skip:
        print(f"Resuming — {len(skip)} already OK in {LOG.name}, skipping those.")

    XML_DIR.mkdir(exist_ok=True)
    (XML_DIR / "submission.xml").write_text(SUBMISSION_XML)

    if args.mode == "submit" and not LOG.exists():
        LOG.write_text("alias\tstatus\tdetail\n")

    preview_rows = []
    n_ok = n_fail = n_skip = n_already = 0
    print(f"{'alias':<12} {'accession':<14} {'old value':<42} -> new value")
    for t in targets:
        alias, acc = t["alias"], t["acc"]
        if alias in skip:
            n_skip += 1
            continue

        sample, body = fetch_sample(acc, args.password)
        if sample is None:
            print(f"{alias:<12} {acc:<14} RETRIEVAL FAILED")
            n_fail += 1
            preview_rows.append((alias, acc, t["source"], "", "RETRIEVAL_FAILED"))
            if args.mode == "submit":
                with open(LOG, "a") as fh:
                    fh.write(f"{alias}\tFAILED\tretrieval failed\n")
            continue
        (XML_DIR / f"{alias}.orig.xml").write_text(body)

        status, detail = patch_project_name(sample, alias, t["old"])
        if status == "ALREADY_OK":
            n_already += 1
            preview_rows.append((alias, acc, t["source"], detail, "ALREADY_OK"))
            print(f"{alias:<12} {acc:<14} already carries the new value — skipping")
            if args.mode == "submit":
                with open(LOG, "a") as fh:
                    fh.write(f"{alias}\tALREADY_OK\t\n")
            continue
        if status == "FAILED":
            n_fail += 1
            preview_rows.append((alias, acc, t["source"], "", f"FAILED: {detail}"))
            print(f"{alias:<12} {acc:<14} FAILED: {detail}")
            if args.mode == "submit":
                with open(LOG, "a") as fh:
                    fh.write(f"{alias}\tFAILED\t{detail[:200]}\n")
            continue

        sample.set("accession", acc)
        sample_set = ET.Element("SAMPLE_SET")
        sample_set.append(sample)
        xml_path = XML_DIR / f"{alias}.sample.xml"
        ET.ElementTree(sample_set).write(xml_path, encoding="UTF-8", xml_declaration=True)

        print(f"{alias:<12} {acc:<14} {detail:<42} -> {NEW_VALUE}")
        preview_rows.append((alias, acc, t["source"], detail, "READY"))

        if args.mode == "dryrun":
            continue

        rc, rbody = curl([
            "-F", f"SUBMISSION=@{XML_DIR / 'submission.xml'}",
            "-F", f"SAMPLE=@{xml_path}",
            DROPBOX,
        ], args.password)
        ok = rc == 0 and 'success="true"' in rbody
        (XML_DIR / f"{alias}.receipt.xml").write_text(rbody)
        if ok:
            n_ok += 1
            with open(LOG, "a") as fh:
                fh.write(f"{alias}\tOK\t{t['old']} -> {NEW_VALUE}\n")
        else:
            n_fail += 1
            err = " | ".join(e.strip() for e in ET.fromstring(rbody).itertext()
                             if e.strip()) if rbody.strip().startswith("<") else rbody[:200]
            print(f"  FAILED: {err[:300]}")
            with open(LOG, "a") as fh:
                fh.write(f"{alias}\tFAILED\t{err[:200]}\n")

    if args.mode == "dryrun" and not args.only:
        with open(PREVIEW, "w") as fh:
            fh.write("sample_alias\tERS\tsource\told_value\tstatus\n")
            for row in preview_rows:
                fh.write("\t".join(row) + "\n")

    print()
    if args.mode == "dryrun":
        ready = sum(1 for r in preview_rows if r[4] == "READY")
        print(f"DRY RUN — {ready} records patched and ready in {XML_DIR.name}/, "
              f"{n_already} already OK, {n_fail} failed. Nothing submitted.")
        if not args.only:
            print(f"Preview table: {PREVIEW.name}")
    else:
        print(f"=== MODIFY complete: {n_ok} OK, {n_already} already OK, "
              f"{n_fail} failed, {n_skip} skipped ===")
        print(f"Log: {LOG}")


if __name__ == "__main__":
    main()

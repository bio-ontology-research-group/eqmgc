#!/usr/bin/env python3
"""MODIFY the 64 clone-or-isolate BioSamples to their newly registered taxids.

ENA MODIFY replaces the whole sample record, so each submission must carry the
sample's full metadata. This script therefore RETRIEVES the current record from
ENA, changes only TAXON_ID and SCIENTIFIC_NAME, and submits that back.

Usage
-----
  # 1. preview: fetch current records, show the diff, submit nothing
  python 07_modify_biosamples.py --password 'PASS' --mode dryrun

  # 2. submit ONE sample and verify before doing the rest
  python 07_modify_biosamples.py --password 'PASS' --mode submit --only MR59-13

  # 3. submit the remaining samples (already-OK aliases are skipped)
  python 07_modify_biosamples.py --password 'PASS' --mode submit

The password may also be supplied as the WEBIN_PASSWORD environment variable.

  # taxon corrections from another table (same three steps, add --targets)
  python 07_modify_biosamples.py --targets taxon_fix.tsv --mode dryrun

  # mirror the live organism back into the local sheets (GET only, submits nothing)
  python 07_modify_biosamples.py --refresh-from-ena --check            # report differing cells
  python 07_modify_biosamples.py --refresh-from-ena [--only A,B,...]   # rewrite them

--refresh-from-ena reads TAXON_ID, SCIENTIFIC_NAME and TITLE of every culture BioSample
(ena_accession of the metadata_*.tsv sheets) and every bin BioSample (mags.tsv) and sets
cultures_ena.tsv and binned_biosamples.tsv (tax_id, scientific_name, sample_title) and the
organism column of metadata_*.tsv to them. Idempotent; line endings and field counts are kept.

Inputs : taxids_received.tsv  (sample_alias, ERS, registered_taxon_name, tax_id, submittable)
         or --targets <table>  (sample_alias, ERS, current_scientific_name, new_scientific_name,
                                new_taxid, submittable); a culture TITLE "<name> <alias>" is
                                set from the new name (see patch_title)
Outputs: modify_xml/<alias>.{orig,sample}.xml, modify_xml/submission.xml
         submission_modify_biosamples.log   (alias, status, detail)
         with --targets <stem>.tsv: modify_xml_<stem>/ and submission_modify_<stem>.log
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
TAXIDS = HERE / "taxids_received.tsv"
CULTURES = HERE / "cultures_ena.tsv"
XML_DIR = HERE / "modify_xml"
LOG = HERE / "submission_modify_biosamples.log"
BINNED = HERE / "binned_biosamples.tsv"
MAGS = HERE / "mags.tsv"
CULTURE_SHEETS = [HERE.parent / f"metadata_{b}.tsv" for b in ("isolates", "enrichments", "thermophilic")]

WEBIN_USER = "Webin-65194"
# Private samples are NOT served by the public browser API (404 even with auth);
# the Webin drop-box returns the full submitted record.
SAMPLE_API = "https://www.ebi.ac.uk/ena/submit/drop-box/samples/{acc}"
DROPBOX = "https://www.ebi.ac.uk/ena/submit/drop-box/submit/"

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

# Spreadsheet column -> ENA sample attribute tag, for the local rebuild fallback.
ATTR_COLUMNS = [
    ("isolation_source", "isolation_source"),
    ("lat_lon", "lat_lon"),
    ("collection date", "collection date"),
    ("geographic location (region and locality)", "geographic location (region and locality)"),
    ("geographic location (country and/or sea)", "geographic location (country and/or sea)"),
    ("strain", "strain"),
    ("sample_derived_from", "sample_derived_from"),
]
CHECKLIST = "ERC000011"


def curl(args: list[str]) -> tuple[int, str]:
    """Run curl, returning (returncode, stdout). Credentials go via stdin-safe argv."""
    p = subprocess.run(["curl", "-s", "-m", "120", *args], capture_output=True, text=True)
    return p.returncode, p.stdout


def load_targets(path: Path) -> list[dict]:
    with open(path) as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for r in rows:   # correction table: map its columns onto the registration ones
        if "new_taxid" in r:
            r["tax_id"], r["registered_taxon_name"] = r["new_taxid"], r["new_scientific_name"]
    bad = [r for r in rows if r["tax_id"] in ("", "MISSING") or r["submittable"] != "true"]
    if bad:
        sys.exit(f"ERROR: {len(bad)} rows lack a submittable taxid; refusing to run.")
    return rows


def load_cultures() -> dict[str, dict]:
    """Registration spreadsheet, keyed by sample_alias (header is on line 2)."""
    with open(CULTURES) as fh:
        lines = fh.read().splitlines()
    header = lines[1].split("\t")
    out = {}
    for line in lines[3:]:
        if not line.strip():
            continue
        vals = line.split("\t")
        rec = dict(zip(header, vals))
        if rec.get("sample_alias"):
            out[rec["sample_alias"]] = rec
    return out


def fetch_current(acc: str, password: str) -> ET.Element | None:
    """Retrieve the sample's current record from ENA (works for private data with auth)."""
    rc, body = curl(["-u", f"{WEBIN_USER}:{password}", SAMPLE_API.format(acc=acc)])
    if rc != 0 or not body.strip() or "<ErrorDetails" in body:
        return None
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return None
    sample = root if root.tag == "SAMPLE" else root.find(".//SAMPLE")
    return sample


def build_from_spreadsheet(alias: str, acc: str, cultures: dict[str, dict]) -> ET.Element:
    """Fallback: rebuild the record from the sheet the samples were registered with."""
    rec = cultures.get(alias)
    if rec is None:
        raise KeyError(f"{alias} not found in {CULTURES.name}")
    sample = ET.Element("SAMPLE", {"alias": alias, "accession": acc})
    if rec.get("sample_title"):
        ET.SubElement(sample, "TITLE").text = rec["sample_title"]
    name = ET.SubElement(sample, "SAMPLE_NAME")
    ET.SubElement(name, "TAXON_ID").text = rec["tax_id"]
    ET.SubElement(name, "SCIENTIFIC_NAME").text = rec["scientific_name"]
    if rec.get("sample_description"):
        ET.SubElement(sample, "DESCRIPTION").text = rec["sample_description"]
    attrs = ET.SubElement(sample, "SAMPLE_ATTRIBUTES")
    for col, tag in ATTR_COLUMNS:
        val = (rec.get(col) or "").strip()
        if val:
            a = ET.SubElement(attrs, "SAMPLE_ATTRIBUTE")
            ET.SubElement(a, "TAG").text = tag
            ET.SubElement(a, "VALUE").text = val
    a = ET.SubElement(attrs, "SAMPLE_ATTRIBUTE")
    ET.SubElement(a, "TAG").text = "ENA-CHECKLIST"
    ET.SubElement(a, "VALUE").text = CHECKLIST
    return sample


def patch_taxon(sample: ET.Element, tax_id: str, sci_name: str) -> tuple[str, str]:
    """Set the new taxon, returning the values that were replaced."""
    name = sample.find("SAMPLE_NAME")
    if name is None:
        name = ET.SubElement(sample, "SAMPLE_NAME")
    tid = name.find("TAXON_ID")
    sci = name.find("SCIENTIFIC_NAME")
    if tid is None:
        tid = ET.SubElement(name, "TAXON_ID")
    if sci is None:
        sci = ET.SubElement(name, "SCIENTIFIC_NAME")
    old = (tid.text or "", sci.text or "")
    tid.text = tax_id
    sci.text = sci_name
    return old


def patch_title(sample: ET.Element, alias: str, sci_name: str) -> bool:
    """Culture titles read "<scientific name> <alias>" (the name alone when it already ends with
    the alias). Only culture records (checklist ERC000011) whose TITLE ends with the alias follow
    that pattern; bin, enrichment and "Unidentified bacterium (isolate X)" titles are left alone."""
    title = sample.find("TITLE")
    checklist = next((a.findtext("VALUE") or "" for a in sample.iter("SAMPLE_ATTRIBUTE")
                      if a.findtext("TAG") == "ENA-CHECKLIST"), "")
    if title is None or not title.text or not checklist.startswith("ERC000011") \
            or not title.text.endswith(alias):
        return False
    expected = sci_name if sci_name.endswith(alias) else f"{sci_name} {alias}"
    if title.text == expected:
        return False
    title.text = expected
    return True


def already_ok() -> set[str]:
    if not LOG.exists():
        return set()
    done = set()
    with open(LOG) as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1] == "OK":
                done.add(parts[0])
    return done


def _read_sheet(path: Path, header_line: int) -> tuple[str, list[str], list[list[str]]]:
    """(line terminator, lines split, header) keeping every field, trailing empties included."""
    with open(path, encoding="utf-8", newline="") as fh:   # newline="" keeps CRLF as found
        text = fh.read()
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    return eol, lines, lines[header_line].split("\t")


def refresh_from_ena(password: str, only: set[str] | None, check: bool) -> int:
    """Set the local organism fields to the live BioSamples; returns the number of differing cells."""
    accs = {}   # alias -> ERS
    for sheet in CULTURE_SHEETS:
        _, lines, h = _read_sheet(sheet, 0)
        for ln in lines[1:]:
            c = ln.split("\t")
            if len(c) == len(h):
                accs[c[h.index("sample_name")]] = c[h.index("ena_accession")]
    with open(MAGS, newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            accs[r["genome_id"]] = r["SAMPLE"]
    if only:
        missing = only - set(accs)
        if missing:
            sys.exit(f"ERROR: aliases not found: {sorted(missing)}")
        accs = {a: e for a, e in accs.items() if a in only}

    live = {}
    for alias, acc in accs.items():
        s = fetch_current(acc, password)
        if s is None or s.get("alias") != alias:
            sys.exit(f"ERROR: could not retrieve {alias} ({acc}) from ENA")
        live[alias] = {"tax_id": s.findtext("SAMPLE_NAME/TAXON_ID", "").strip(),
                       "scientific_name": s.findtext("SAMPLE_NAME/SCIENTIFIC_NAME", "").strip(),
                       "sample_title": s.findtext("TITLE", "").strip()}

    targets = [(CULTURES, 1, "sample_alias", {c: c for c in ("tax_id", "scientific_name", "sample_title")}),
               (BINNED, 1, "sample_alias", {c: c for c in ("tax_id", "scientific_name", "sample_title")})]
    targets += [(s, 0, "sample_name", {"organism": "scientific_name"}) for s in CULTURE_SHEETS]
    total = 0
    for path, hl, key, cols in targets:
        eol, lines, h = _read_sheet(path, hl)
        n = 0
        for i in range(hl + 1, len(lines)):
            c = lines[i].split("\t")
            if len(c) <= h.index(key) or c[h.index(key)] not in live:
                continue
            new = live[c[h.index(key)]]
            for col, field in cols.items():
                j = h.index(col)
                if c[j] != new[field]:
                    print(f"{path.name}\t{c[h.index(key)]}\t{col}\t{c[j]}\t->\t{new[field]}")
                    c[j] = new[field]
                    n += 1
            lines[i] = "\t".join(c)
        print(f"# {path.name}: {n} differing cells")
        total += n
        if n and not check:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(eol.join(lines))
    return total


def main() -> None:
    global XML_DIR, LOG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--password", default=os.environ.get("WEBIN_PASSWORD"),
                    help="Webin password (or set WEBIN_PASSWORD)")
    ap.add_argument("--mode", choices=["dryrun", "submit"], default="dryrun")
    ap.add_argument("--only", help="process these sample_aliases (comma-separated; one alias for the "
                                   "first test submission)")
    ap.add_argument("--refresh-from-ena", action="store_true",
                    help="GET the live BioSamples and rewrite the local organism fields (submits nothing)")
    ap.add_argument("--check", action="store_true",
                    help="with --refresh-from-ena: report differing cells, write nothing, exit 1 if any")
    ap.add_argument("--allow-local-rebuild", action="store_true",
                    help="if ENA retrieval fails, rebuild the record from cultures_ena.tsv")
    ap.add_argument("--targets", type=Path, default=TAXIDS,
                    help="target table (default taxids_received.tsv); another table gets its own "
                         "modify_xml_<stem>/ and submission_modify_<stem>.log")
    args = ap.parse_args()

    if not args.password:
        sys.exit("ERROR: no password given (--password or WEBIN_PASSWORD).")
    only = set(args.only.split(",")) if args.only else None
    if args.refresh_from_ena:
        sys.exit(1 if refresh_from_ena(args.password, only, args.check) and args.check else 0)

    targets_path = args.targets.resolve()
    if targets_path != TAXIDS:
        XML_DIR = HERE / f"modify_xml_{targets_path.stem}"
        LOG = HERE / f"submission_modify_{targets_path.stem}.log"
    targets = load_targets(targets_path)
    if only:
        targets = [t for t in targets if t["sample_alias"] in only]
        if not targets:
            sys.exit(f"ERROR: alias {args.only} not in {targets_path.name}")

    skip = already_ok() if args.mode == "submit" else set()
    if skip:
        print(f"Resuming — {len(skip)} already OK in {LOG.name}, skipping those.")

    cultures = load_cultures()
    XML_DIR.mkdir(exist_ok=True)
    (XML_DIR / "submission.xml").write_text(SUBMISSION_XML)

    if args.mode == "submit" and not LOG.exists():
        LOG.write_text("alias\tstatus\tdetail\n")

    n_ok = n_fail = n_skip = 0
    print(f"{'alias':<12} {'accession':<14} {'old taxon':<38} -> new taxon")
    for t in targets:
        alias, acc = t["sample_alias"], t["ERS"]
        if alias in skip:
            n_skip += 1
            continue

        sample = fetch_current(acc, args.password)
        source = "ena"
        if sample is None:
            if not args.allow_local_rebuild:
                print(f"{alias:<12} {acc:<14} RETRIEVAL FAILED — rerun with --allow-local-rebuild "
                      f"to rebuild from {CULTURES.name}")
                n_fail += 1
                if args.mode == "submit":
                    with open(LOG, "a") as fh:
                        fh.write(f"{alias}\tFAILED\tretrieval failed\n")
                continue
            sample = build_from_spreadsheet(alias, acc, cultures)
            source = "sheet"

        if source == "ena":
            ET.ElementTree(sample).write(XML_DIR / f"{alias}.orig.xml", encoding="UTF-8", xml_declaration=True)
        sample.set("alias", alias)
        sample.set("accession", acc)
        old_tid, old_sci = patch_taxon(sample, t["tax_id"], t["registered_taxon_name"])
        title_patched = patch_title(sample, alias, t["registered_taxon_name"])

        sample_set = ET.Element("SAMPLE_SET")
        sample_set.append(sample)
        xml_path = XML_DIR / f"{alias}.sample.xml"
        ET.ElementTree(sample_set).write(xml_path, encoding="UTF-8", xml_declaration=True)

        print(f"{alias:<12} {acc:<14} {old_tid + ' ' + old_sci:<38} -> {t['tax_id']} {t['registered_taxon_name']}"
              + ("" if source == "ena" else "   [rebuilt from sheet]")
              + (f"   [TITLE -> {sample.findtext('TITLE')}]" if title_patched else ""))

        if args.mode == "dryrun":
            continue

        rc, body = curl([
            "-u", f"{WEBIN_USER}:{args.password}",
            "-F", f"SUBMISSION=@{XML_DIR / 'submission.xml'}",
            "-F", f"SAMPLE=@{xml_path}",
            DROPBOX,
        ])
        ok = rc == 0 and 'success="true"' in body
        (XML_DIR / f"{alias}.receipt.xml").write_text(body)
        if ok:
            n_ok += 1
            with open(LOG, "a") as fh:
                fh.write(f"{alias}\tOK\t{t['tax_id']}\n")
        else:
            n_fail += 1
            err = " | ".join(e.strip() for e in ET.fromstring(body).itertext()
                             if e.strip()) if body.strip().startswith("<") else body[:200]
            print(f"  FAILED: {err[:300]}")
            with open(LOG, "a") as fh:
                fh.write(f"{alias}\tFAILED\t{err[:200]}\n")

    print()
    if args.mode == "dryrun":
        print(f"DRY RUN — {len(targets) - n_fail} records prepared in {XML_DIR}/, nothing submitted.")
        if n_fail:
            print(f"{n_fail} could not be retrieved from ENA.")
    else:
        print(f"=== MODIFY complete: {n_ok} OK, {n_fail} failed, {n_skip} skipped ===")
        print(f"Log: {LOG}")


if __name__ == "__main__":
    main()

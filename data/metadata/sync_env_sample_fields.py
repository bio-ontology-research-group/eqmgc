#!/usr/bin/env python3
"""Propagate environmental-sample fields into the tables that carry copies of them.

`env_samples.tsv` is the source of truth for where and when an environmental sample was taken
(site, collection date, geographic location, coordinates, ENVO contexts). Five other tables repeat
those fields per culture or per ENA record; this script rewrites them from the source so a
correction made once in `env_samples.tsv` reaches every copy. Idempotent: running it twice
changes nothing the second time.

Targets and the fields rewritten
---------------------------------
  metadata_isolates.tsv, metadata_enrichments.tsv, metadata_thermophilic.tsv  (join: env_sample_name)
      collection_date, geo_loc_name, lat_lon, env_broad_scale, env_local_scale, env_medium;
      isolation_source keeps its material part and takes the new local-scale label
      ("Deep soil, campground, Rub' al Khali" -> "Deep soil, dune, Rub' al Khali")
  ena_submission/env_samples_ena.tsv  (join: sample_alias)
      collection date, latitude, longitude, the three environmental contexts, and sample_title
      ("Deep soil sample from campground" -> "Deep soil sample from dune")
  ena_submission/cultures_ena.tsv  (join: sample_derived_from = the env sample's ENA accession)
      isolation_source, lat_lon, collection date, geographic location (region and locality)

The ENA tables are the local mirror of the submitted records; after a change, the corresponding
BioSamples are updated at ENA with the MODIFY scripts of ena_submission/.

Usage (from anywhere):  python3 data/metadata/sync_env_sample_fields.py [--check] [--only ID[,ID...]]
  --check  report what would change and exit 1 if anything would, without writing
  --only   restrict the run to these environmental sample ids (prefix match, e.g. EQ-C)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE / "env_samples.tsv"
CULTURE_TABLES = [HERE / f for f in ("metadata_isolates.tsv", "metadata_enrichments.tsv", "metadata_thermophilic.tsv")]
ENV_ENA = HERE / "ena_submission" / "env_samples_ena.tsv"
CULTURES_ENA = HERE / "ena_submission" / "cultures_ena.tsv"
BINNED_ENA = HERE / "ena_submission" / "binned_biosamples.tsv"   # bins inherit the location of their culture's environmental sample

SOURCE_RE = re.compile(r"^(?P<material>.+), (?P<label>[^,]+), Rub' al Khali$")
TITLE_RE = re.compile(r"^(?P<material>.+) sample from (?P<label>.+)$")
LATLON_RE = re.compile(r"^(?P<lat>[0-9.]+) (?P<ns>[NS]) (?P<lon>[0-9.]+) (?P<ew>[EW])$")


_EOL: dict = {}   # line terminator of each table as found on disk (some are CRLF exports); written back unchanged


def read_rows(path: Path, header_line: int = 0):
    """Return (preamble lines, header list, rows as lists). ENA tables carry a checklist line first."""
    with path.open(encoding="utf-8", newline="") as fh:
        text = fh.read()
    _EOL[path] = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(_EOL[path])
    if lines and lines[-1] == "":
        lines.pop()
    preamble = lines[:header_line]
    header = lines[header_line].split("\t")
    rows = [ln.split("\t") for ln in lines[header_line + 1:]]
    return preamble, header, rows


def write_rows(path: Path, preamble, header, rows):
    eol = _EOL.get(path, "\n")
    out = preamble + ["\t".join(header)] + ["\t".join(r) for r in rows]
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(eol.join(out) + eol)


def label_of(local_scale: str) -> str:
    return local_scale.split(" [")[0].strip()


def same_coordinates(a: str, b: str) -> bool:
    """'20.65626 N 54.635868 E' and '20.656260 N 54.635868 E' are the same place."""
    ma, mb = LATLON_RE.match(a or ""), LATLON_RE.match(b or "")
    if not (ma and mb):
        return False
    return (ma["ns"], ma["ew"]) == (mb["ns"], mb["ew"]) and \
        abs(float(ma["lat"]) - float(mb["lat"])) < 1e-6 and abs(float(ma["lon"]) - float(mb["lon"])) < 1e-6


def same_number(a: str, b: str) -> bool:
    try:
        return abs(float(a) - float(b)) < 1e-6
    except ValueError:
        return False


def set_cell(row, idx, value, changes, where):
    if row[idx] == value:
        return
    if where.endswith(" lat_lon") and same_coordinates(row[idx], value):
        return   # same point, different number formatting: keep the submitted text
    if where.endswith((" latitude", " longitude")) and same_number(row[idx], value):
        return
    changes.append(f"{where}: {row[idx]!r} -> {value!r}")
    row[idx] = value


def main(check_only: bool, only: list[str]) -> int:
    _, eh, erows = read_rows(ENV)
    e = {h: i for i, h in enumerate(eh)}
    env = {r[e["sample_id"]]: r for r in erows
           if not only or any(r[e["sample_id"]].startswith(p) for p in only)}
    erows = list(env.values())
    total = 0

    # culture metadata tables
    for path in CULTURE_TABLES:
        pre, h, rows = read_rows(path)
        c = {k: i for i, k in enumerate(h)}
        changes = []
        for r in rows:
            src = env.get(r[c["env_sample_name"]])
            if src is None:
                continue
            where = f"{path.name} {r[c['sample_name']]}"
            for col in ("collection_date", "geo_loc_name", "lat_lon", "env_broad_scale", "env_local_scale", "env_medium"):
                set_cell(r, c[col], src[e[col]], changes, f"{where} {col}")
            m = SOURCE_RE.match(r[c["isolation_source"]])
            if m:
                set_cell(r, c["isolation_source"], f"{m['material']}, {label_of(src[e['env_local_scale']])}, Rub' al Khali",
                         changes, f"{where} isolation_source")
            else:
                print(f"  [skip] {where}: isolation_source does not follow the pattern: {r[c['isolation_source']]!r}")
        report(path, changes, check_only, pre, h, rows)
        total += len(changes)

    # ENA environmental samples (checklist line, then header)
    pre, h, rows = read_rows(ENV_ENA, header_line=1)
    c = {k: i for i, k in enumerate(h)}
    changes = []
    for r in rows:
        src = env.get(r[c["sample_alias"]])
        if src is None:
            continue
        where = f"{ENV_ENA.name} {r[c['sample_alias']]}"
        ll = LATLON_RE.match(src[e["lat_lon"]])
        if not ll:
            sys.exit(f"{where}: cannot parse lat_lon {src[e['lat_lon']]!r}")
        lat = ("-" if ll["ns"] == "S" else "") + ll["lat"]
        lon = ("-" if ll["ew"] == "W" else "") + ll["lon"]
        set_cell(r, c["collection date"], src[e["collection_date"]], changes, f"{where} collection date")
        set_cell(r, c["geographic location (latitude)"], lat, changes, f"{where} latitude")
        set_cell(r, c["geographic location (longitude)"], lon, changes, f"{where} longitude")
        set_cell(r, c["broad-scale environmental context"], src[e["env_broad_scale"]], changes, f"{where} broad")
        set_cell(r, c["local environmental context"], src[e["env_local_scale"]], changes, f"{where} local")
        set_cell(r, c["environmental medium"], src[e["env_medium"]], changes, f"{where} medium")
        m = TITLE_RE.match(r[c["sample_title"]])
        if m:
            set_cell(r, c["sample_title"], f"{m['material']} sample from {label_of(src[e['env_local_scale']])}",
                     changes, f"{where} sample_title")
        else:
            print(f"  [skip] {where}: sample_title does not follow the pattern: {r[c['sample_title']]!r}")
    report(ENV_ENA, changes, check_only, pre, h, rows)
    total += len(changes)

    # ENA culture samples: joined through the environmental sample's ENA accession
    by_ers = {r[e["ena_accession"]]: r for r in erows if r[e["ena_accession"]]}
    pre, h, rows = read_rows(CULTURES_ENA, header_line=1)
    c = {k: i for i, k in enumerate(h)}
    changes = []
    for r in rows:
        src = by_ers.get(r[c["sample_derived_from"]])
        if src is None:
            continue
        where = f"{CULTURES_ENA.name} {r[c['sample_alias']]}"
        set_cell(r, c["lat_lon"], src[e["lat_lon"]], changes, f"{where} lat_lon")
        set_cell(r, c["collection date"], src[e["collection_date"]], changes, f"{where} collection date")
        region = src[e["geo_loc_name"]].split(": ", 1)[-1]
        set_cell(r, c["geographic location (region and locality)"], region, changes, f"{where} region")
        m = SOURCE_RE.match(r[c["isolation_source"]])
        if m:
            set_cell(r, c["isolation_source"], f"{m['material']}, {label_of(src[e['env_local_scale']])}, Rub' al Khali",
                     changes, f"{where} isolation_source")
        else:
            print(f"  [skip] {where}: isolation_source does not follow the pattern: {r[c['isolation_source']]!r}")
    report(CULTURES_ENA, changes, check_only, pre, h, rows)
    total += len(changes)

    # ENA binned-metagenome samples: joined through the culture's ENA accession (culture -> environmental sample)
    env_of_culture_ers = {}
    for path in CULTURE_TABLES:
        _, h, rows = read_rows(path)
        c = {k: i for i, k in enumerate(h)}
        for r in rows:
            if r[c["ena_accession"]] and r[c["env_sample_name"]] in env:
                env_of_culture_ers[r[c["ena_accession"]]] = env[r[c["env_sample_name"]]]
    pre, h, rows = read_rows(BINNED_ENA, header_line=1)
    c = {k: i for i, k in enumerate(h)}
    changes = []
    for r in rows:
        src = env_of_culture_ers.get(r[c["sample derived from"]])
        if src is None:
            continue
        where = f"{BINNED_ENA.name} {r[c['sample_alias']]}"
        ll = LATLON_RE.match(src[e["lat_lon"]])
        if not ll:
            sys.exit(f"{where}: cannot parse lat_lon {src[e['lat_lon']]!r}")
        set_cell(r, c["collection date"], src[e["collection_date"]], changes, f"{where} collection date")
        set_cell(r, c["geographic location (latitude)"], ("-" if ll["ns"] == "S" else "") + ll["lat"], changes, f"{where} latitude")
        set_cell(r, c["geographic location (longitude)"], ("-" if ll["ew"] == "W" else "") + ll["lon"], changes, f"{where} longitude")
        set_cell(r, c["broad-scale environmental context"], src[e["env_broad_scale"]], changes, f"{where} broad")
        set_cell(r, c["local environmental context"], src[e["env_local_scale"]], changes, f"{where} local")
        set_cell(r, c["environmental medium"], src[e["env_medium"]], changes, f"{where} medium")
        m = SOURCE_RE.match(r[c["isolation_source"]])
        if m:
            set_cell(r, c["isolation_source"], f"{m['material']}, {label_of(src[e['env_local_scale']])}, Rub' al Khali",
                     changes, f"{where} isolation_source")
        else:
            print(f"  [skip] {where}: isolation_source does not follow the pattern: {r[c['isolation_source']]!r}")
    report(BINNED_ENA, changes, check_only, pre, h, rows)
    total += len(changes)

    print(f"{'would change' if check_only else 'changed'} {total} cells")
    return 1 if (check_only and total) else 0


def report(path, changes, check_only, pre, h, rows):
    print(f"{path.name}: {len(changes)} cell(s)")
    for ch in changes[:6]:
        print(f"  {ch}")
    if len(changes) > 6:
        print(f"  ... {len(changes) - 6} more")
    rows_changed = sorted({ch.split(": ")[0].rsplit(" ", 1)[0] for ch in changes})
    if rows_changed:
        print(f"  rows changed: {len(rows_changed)}; e.g. {', '.join(rows_changed[:8])}")
    if changes and not check_only:
        write_rows(path, pre, h, rows)


if __name__ == "__main__":
    args = sys.argv[1:]
    only = []
    if "--only" in args:
        only = args[args.index("--only") + 1].split(",")
    sys.exit(main("--check" in args, only))

#!/usr/bin/env python3
"""Upload the RAK-PR data deposit to a Zenodo draft record (never publishes).

Sends the flat deposit built by ``build_zenodo_deposit.py`` to a Zenodo draft
with a reserved DOI, through the legacy deposit API (``/api/deposit/depositions``,
https://developers.zenodo.org/). That API reserves the DOI in the create call
(``metadata.prereserve_doi``) and takes each file in one streaming
``PUT {links.bucket}/{key}``; the InvenioRDM API (``/api/records``) is not
called. Publishing is done by the owner in the Zenodo web UI.

Subcommands:
  create    new draft with a reserved DOI; prints record id, DOI and draft URL
            and writes them to the state file (refuses if one already exists)
  metadata  PUT the metadata JSON (legacy schema) onto the draft; refuses on
            --production while ``_todo_owner`` items remain
  upload    upload the deposit, resumable: the upload set is every MANIFEST.tsv
            row with an empty ``archive`` column plus MANIFEST.tsv itself,
            Zenodo key = file name
  status    list the draft's files, sizes and MD5s
  link      print the draft URL, the reserved DOI and how to make a preview link

Integrity: every file is hashed once for SHA-256 (must equal MANIFEST.tsv) and
MD5 (compared with the checksum Zenodo reports, to skip files already uploaded
and to check each upload). The deposit directory must hold exactly the files of
the upload set, no subdirectories.

Token: read from ``~/.zenodo_token`` (--production) or
``~/.zenodo_sandbox_token`` (--sandbox), sent only in the Authorization header,
never printed, logged or accepted as an argument. The tool stops if the token
file is missing. --dry-run reads no token, sends nothing and writes no state.

Inputs (read-only):
    deposit/  (from pipeline/06_deposit/build_zenodo_deposit.py; --deposit <dir> otherwise)
    pipeline/06_deposit/deposit_metadata.json  (--metadata <file> otherwise)

State (record id, DOI, links, hash cache; no token):
    results/zenodo_state.<host>.json  (--state <file> otherwise)

Usage (from the repo root, in the ``kg`` conda environment for requests):
    python3 pipeline/06_deposit/zenodo_upload.py <create|metadata|upload|status|link> \
        --production [--dry-run] [--deposit <dir>] [--state <file>]
    (``--sandbox`` targets sandbox.zenodo.org instead; one of the two is required)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
DEPOSIT_DIR = ROOT / "deposit"
METADATA_JSON = ROOT / "pipeline" / "06_deposit" / "deposit_metadata.json"
RESULTS_DIR = ROOT / "results"

HOSTS = {
    "production": ("zenodo.org", Path.home() / ".zenodo_token"),
    "sandbox": ("sandbox.zenodo.org", Path.home() / ".zenodo_sandbox_token"),
}
MAX_FILES = 100          # Zenodo per-record file cap
MAX_RETRIES = 5
TIMEOUT = (30, 600)      # connect, read (seconds); uploads override read
OWNER_MARKERS = ("TODO-OWNER",)


# ----------------------------------------------------------------------------
# HTTP
# ----------------------------------------------------------------------------

class Client:
    def __init__(self, host: str, token_file: Path, dry_run: bool):
        self.base = f"https://{host}/api"
        self.dry_run = dry_run
        self.session = requests.Session()
        if dry_run:
            return
        if not token_file.is_file():
            sys.exit(f"[ERR] token file {token_file} not found; refusing to run")
        if token_file.stat().st_mode & 0o077:
            print(f"[WARN] {token_file} is readable by group or others; chmod 600 it")
        token = token_file.read_text().strip()
        if not token:
            sys.exit(f"[ERR] token file {token_file} is empty")
        self.session.headers["Authorization"] = f"Bearer {token}"

    def request(self, method: str, url: str, *, body_path: Path | None = None,
                json_body=None, expect=(200, 201, 204), timeout=TIMEOUT):
        """Send one request with bounded retries on 429, 5xx and connection errors.

        A file body is reopened on every attempt so a retry restarts the stream."""
        if not url.startswith("http"):
            url = self.base + url
        if self.dry_run:
            what = f"<file {body_path.name} {body_path.stat().st_size:,} B>" if body_path else \
                   (json.dumps(json_body, indent=2, ensure_ascii=False) if json_body is not None else "")
            print(f"[DRY] {method} {url} {what}")
            return None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if body_path is not None:
                    with body_path.open("rb") as fh:
                        r = self.session.request(method, url, data=fh, timeout=timeout,
                                                 headers={"Content-Type": "application/octet-stream"})
                else:
                    r = self.session.request(method, url, json=json_body, timeout=timeout)
            except (requests.ConnectionError, requests.Timeout) as e:
                wait = min(2 ** attempt, 60)
                print(f"[WARN] {method} {url}: {type(e).__name__}; retry {attempt}/{MAX_RETRIES} in {wait}s")
                time.sleep(wait)
                continue
            if r.status_code in expect:
                return r.json() if r.content else None
            if r.status_code == 429 or r.status_code >= 500:
                wait = _retry_wait(r, attempt)
                print(f"[WARN] {method} {url}: HTTP {r.status_code}; retry {attempt}/{MAX_RETRIES} in {wait}s")
                time.sleep(wait)
                continue
            sys.exit(f"[ERR] {method} {url}: HTTP {r.status_code}: {r.text[:500]}")
        sys.exit(f"[ERR] {method} {url}: gave up after {MAX_RETRIES} attempts")


def _retry_wait(r: requests.Response, attempt: int) -> int:
    if r.headers.get("Retry-After", "").isdigit():
        return min(int(r.headers["Retry-After"]), 300)
    reset = r.headers.get("X-RateLimit-Reset", "")
    if reset.isdigit():
        return max(1, min(int(reset) - int(time.time()), 300))
    return min(2 ** attempt, 60)


# ----------------------------------------------------------------------------
# State and local files
# ----------------------------------------------------------------------------

def load_state(path: Path) -> dict:
    return json.loads(path.read_text()) if path.is_file() else {}


def save_state(path: Path, state: dict, dry_run: bool) -> None:
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(path)


def require_record(state: dict, sp: Path, dry_run: bool) -> str:
    if "record_id" in state:
        return str(state["record_id"])
    if dry_run:
        return "<record_id>"
    sys.exit(f"[ERR] no draft recorded in {sp}; run `create` first")


def read_layout(deposit: Path) -> list[tuple[str, Path, int, str]]:
    """(Zenodo key, local path, bytes, sha256) for every file of the upload set.

    The upload set is every MANIFEST.tsv row with an empty ``archive`` column
    (archive-member rows are skipped) plus MANIFEST.tsv itself, which does not
    list itself. The deposit is flat: a shipped path with a folder, a basename
    collision, a subdirectory or a file not in the set is fatal."""
    manifest = deposit / "MANIFEST.tsv"
    rows = []
    with manifest.open(newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["archive"]:
                continue
            if "/" in r["path"]:
                sys.exit(f"[ERR] MANIFEST ships {r['path']} inside a folder; the deposit must be flat")
            rows.append((r["path"], deposit / r["path"], int(r["bytes"]), r["sha256"]))
    rows.append(("MANIFEST.tsv", manifest, manifest.stat().st_size, ""))
    keys = [k for k, *_ in rows]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        sys.exit(f"[ERR] duplicate file names in MANIFEST: {', '.join(dupes)}")
    if len(rows) > MAX_FILES:
        sys.exit(f"[ERR] {len(rows)} files exceed the Zenodo cap of {MAX_FILES}")
    entries = list(deposit.iterdir())
    subdirs = sorted(p.name for p in entries if p.is_dir())
    if subdirs:
        sys.exit(f"[ERR] deposit holds subdirectories: {', '.join(subdirs)}")
    on_disk = {p.name for p in entries}
    if on_disk != set(keys):
        sys.exit(f"[ERR] deposit and MANIFEST disagree; not in MANIFEST: {sorted(on_disk - set(keys))}; "
                 f"missing on disk: {sorted(set(keys) - on_disk)}")
    return rows


def hashes(path: Path, cache: dict) -> tuple[str, str]:
    """(sha256, md5) of a file, cached by name, size and mtime."""
    st = path.stat()
    sig = f"{st.st_size}:{st.st_mtime_ns}"
    hit = cache.get(path.name)
    if hit and hit["sig"] == sig:
        return hit["sha256"], hit["md5"]
    s, m = hashlib.sha256(), hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            s.update(chunk)
            m.update(chunk)
    cache[path.name] = {"sig": sig, "sha256": s.hexdigest(), "md5": m.hexdigest()}
    return s.hexdigest(), m.hexdigest()


def draft_files(client: Client, record_id: str) -> dict[str, dict]:
    """Zenodo's view of the draft: key -> {id, size, md5}."""
    listing = client.request("GET", f"/deposit/depositions/{record_id}/files")
    out = {}
    for f in listing or []:
        out[f["filename"]] = {"id": f["id"], "size": int(f["filesize"]),
                              "md5": f["checksum"].removeprefix("md5:")}
    return out


def flag_owner_todos(obj, where="metadata") -> list[str]:
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            hits += flag_owner_todos(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits += flag_owner_todos(v, f"{where}[{i}]")
    elif isinstance(obj, str) and any(m in obj for m in OWNER_MARKERS):
        hits.append(where)
    return hits


# ----------------------------------------------------------------------------
# Subcommands
# ----------------------------------------------------------------------------

def cmd_create(a, client, state, sp):
    if "record_id" in state:
        sys.exit(f"[ERR] {sp} already holds draft {state['record_id']} ({state.get('doi')}); "
                 "delete the state file only if that draft was discarded")
    dep = client.request("POST", "/deposit/depositions",
                         json_body={"metadata": {"upload_type": "dataset", "prereserve_doi": True}},
                         expect=(201,))
    if dep is None:
        return
    doi = _reserved_doi(dep)
    if doi is None:   # in case the DOI is filled only on a later read
        doi = _reserved_doi(client.request("GET", f"/deposit/depositions/{dep['id']}"))
    state.update({"host": a.host, "record_id": dep["id"], "doi": doi,
                  "bucket": dep["links"]["bucket"], "html": dep["links"].get("html"),
                  "latest_draft_html": dep["links"].get("latest_draft_html"), "hash_cache": {}})
    save_state(sp, state, a.dry_run)
    print(f"record id     {dep['id']}\nreserved DOI  {doi or 'NOT RESERVED by the API'}\n"
          f"draft URL     {dep['links'].get('html')}\nstate file    {sp}")
    if doi is None:
        print("[WARN] press 'Get a DOI now' on the draft page, then copy the DOI into the state file")


def _reserved_doi(dep: dict | None) -> str | None:
    if not dep:
        return None
    pre = dep.get("metadata", {}).get("prereserve_doi")
    return (pre.get("doi") if isinstance(pre, dict) else None) or dep.get("doi") or None


def cmd_metadata(a, client, state, sp):
    record_id = require_record(state, sp, a.dry_run)
    top = json.loads(Path(a.metadata).read_text())
    raw = top.get("metadata", top)
    todos = [f"_todo_owner.{k}: {v}" for k, v in
             {**top.get("_todo_owner", {}), **raw.get("_todo_owner", {})}.items()]
    meta = {k: v for k, v in raw.items() if not k.startswith("_")}   # drop _todo_owner
    todos += flag_owner_todos(meta)
    if todos and a.target == "production":
        sys.exit("[ERR] fields still awaiting the owner (remove each `_todo_owner` item once settled):\n  "
                 + "\n  ".join(todos))
    if todos and not a.allow_todo:
        sys.exit("[ERR] fields still awaiting the owner (--allow-todo pushes anyway, sandbox only):\n  "
                 + "\n  ".join(todos))
    meta["prereserve_doi"] = True   # keep the reserved DOI on a full-metadata PUT
    dep = client.request("PUT", f"/deposit/depositions/{record_id}", json_body={"metadata": meta})
    if dep is not None:
        print(f"[OK] metadata set on {record_id}: {dep['metadata'].get('title')}")


def cmd_upload(a, client, state, sp):
    deposit = Path(a.deposit)
    record_id = require_record(state, sp, a.dry_run)
    cache = state.setdefault("hash_cache", {})
    layout = read_layout(deposit)
    for key, _, size, _ in layout:
        print(f"{size:>14,}  {key}")
    print(f"[..] {len(layout)} files, {sum(b for _, _, b, _ in layout):,} B")
    local = {}
    for key, path, size, sha in layout:
        if sha and path.stat().st_size != size:
            sys.exit(f"[ERR] {key}: {path.stat().st_size} B on disk, {size} B in MANIFEST")
        got_sha, md5 = hashes(path, cache)
        if sha and got_sha != sha:
            sys.exit(f"[ERR] {key}: SHA-256 differs from MANIFEST; rebuild the deposit")
        local[key] = (path, md5)
    save_state(sp, state, a.dry_run)
    print("[OK] every file matches its MANIFEST SHA-256")

    remote = {} if a.dry_run else draft_files(client, record_id)
    stray = sorted(set(remote) - set(local))
    if stray:
        print(f"[WARN] in the draft but not in the upload set (left alone): {', '.join(stray)}")
    bucket = state.get("bucket", f"https://{a.host}/api/files/<bucket-id>")
    for key, (path, md5) in local.items():
        have = remote.get(key)
        if have and have["md5"] == md5:
            print(f"[SKIP] {key} (already in draft, MD5 matches)")
            continue
        if have:
            if not a.replace_mismatched:
                sys.exit(f"[ERR] {key} is in the draft with a different MD5; "
                         "rerun with --replace-mismatched to delete and re-upload it")
            client.request("DELETE", f"/deposit/depositions/{record_id}/files/{have['id']}")
        print(f"[UP] {key} ({path.stat().st_size / 1e6:.1f} MB)")
        resp = client.request("PUT", f"{bucket}/{key}", body_path=path,
                              expect=(200, 201), timeout=(30, 3600))
        if resp is not None and resp.get("checksum", "").removeprefix("md5:") != md5:
            sys.exit(f"[ERR] {key}: Zenodo checksum {resp.get('checksum')} != local md5:{md5}")

    if a.dry_run:
        return
    final = draft_files(client, record_id)
    bad = [k for k, (_, md5) in local.items() if final.get(k, {}).get("md5") != md5]
    if bad:
        sys.exit(f"[ERR] after upload, missing or mismatched in draft: {', '.join(bad)}")
    stray = sorted(set(final) - set(local))
    if stray:
        sys.exit(f"[ERR] draft holds files not in MANIFEST (delete them in the UI): {', '.join(stray)}")
    print(f"[OK] {len(local)} files in draft {record_id}; every Zenodo MD5 matches the local file, "
          "every local file matches MANIFEST SHA-256")


def cmd_status(a, client, state, sp):
    record_id = require_record(state, sp, a.dry_run)
    files = {} if a.dry_run else draft_files(client, record_id)
    for key in sorted(files):
        print(f"{files[key]['size']:>14,}  md5:{files[key]['md5']}  {key}")
    print(f"{len(files)} files, {sum(f['size'] for f in files.values()) / 1e6:.1f} MB "
          f"in draft {record_id} (reserved DOI {state.get('doi')})")


def cmd_link(a, client, state, sp):
    record_id = require_record(state, sp, a.dry_run)
    dep = client.request("GET", f"/deposit/depositions/{record_id}")
    links = (dep or {}).get("links", {})
    print(f"draft (owner only)  {links.get('latest_draft_html') or links.get('html') or state.get('html')}")
    print(f"reserved DOI        {state.get('doi')}  (resolves only after publication)")
    print("preview link for reviewers: the legacy API does not expose one. In the web UI open the\n"
          "draft -> Share -> Get a link -> 'Can view', copy it.")


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    target = common.add_mutually_exclusive_group(required=True)
    target.add_argument("--production", dest="target", action="store_const", const="production",
                        help="zenodo.org, token from ~/.zenodo_token")
    target.add_argument("--sandbox", dest="target", action="store_const", const="sandbox",
                        help="sandbox.zenodo.org, token from ~/.zenodo_sandbox_token")
    common.add_argument("--dry-run", action="store_true",
                        help="print the requests; read no token, send nothing, write nothing")
    common.add_argument("--deposit", default=str(DEPOSIT_DIR),
                        help="deposit directory holding MANIFEST.tsv (default: deposit/)")
    common.add_argument("--state", default=None,
                        help="state JSON (default: results/zenodo_state.<host>.json)")

    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("create", "metadata", "upload", "status", "link"):
        s = sub.add_parser(name, parents=[common])
        if name == "metadata":
            s.add_argument("--metadata", default=str(METADATA_JSON),
                           help="legacy-schema metadata JSON (default: pipeline/06_deposit/deposit_metadata.json)")
            s.add_argument("--allow-todo", action="store_true",
                           help="push despite `_todo_owner` items (sandbox only)")
        if name == "upload":
            s.add_argument("--replace-mismatched", action="store_true",
                           help="delete and re-upload draft files whose MD5 differs")
    a = p.parse_args()

    host, token_file = HOSTS[a.target]
    a.host = host
    deposit = Path(a.deposit)
    if not (deposit / "MANIFEST.tsv").is_file():
        sys.exit(f"[ERR] {deposit}/MANIFEST.tsv not found")
    sp = Path(a.state) if a.state else RESULTS_DIR / f"zenodo_state.{host}.json"
    state = load_state(sp)
    if state.get("host", host) != host:
        sys.exit(f"[ERR] {sp} belongs to {state['host']}")
    print(f"[..] {a.target} ({host}){' DRY RUN' if a.dry_run else ''}; state {sp}")
    client = Client(host, token_file, a.dry_run)
    {"create": cmd_create, "metadata": cmd_metadata, "upload": cmd_upload,
     "status": cmd_status, "link": cmd_link}[a.cmd](a, client, state, sp)
    return 0


if __name__ == "__main__":
    sys.exit(main())

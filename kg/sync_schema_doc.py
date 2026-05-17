#!/usr/bin/env python3
"""
Sync class/property/software tables in EQMGC_KG_schema.md from schema.yml.

Only the sections between AUTO-GEN markers are replaced.
All narrative, examples, and SPARQL sections are left untouched.

Usage:
    python sync_schema_doc.py
"""

import re
import yaml
from pathlib import Path

SCHEMA  = Path(__file__).parent / "schema.yml"
DOC     = Path(__file__).parent / "EQMGC_KG_schema.md"

MARKER_START = "<!-- AUTO-GEN:{tag} -->"
MARKER_END   = "<!-- END-AUTO-GEN:{tag} -->"


def replace_block(text, tag, new_content):
    start = MARKER_START.format(tag=tag)
    end   = MARKER_END.format(tag=tag)
    pattern = re.compile(
        re.escape(start) + r".*?" + re.escape(end),
        re.DOTALL
    )
    replacement = f"{start}\n{new_content}\n{end}"
    if pattern.search(text):
        return pattern.sub(replacement, text)
    print(f"  WARNING: marker '{tag}' not found in doc — block not updated")
    return text


def build_classes_table(schema):
    rows = ["| IRI | Label | Parent | Notes |",
            "|-----|-------|--------|-------|"]
    for c in schema.get("classes", []):
        parents = c["parent"] if isinstance(c["parent"], list) else [c["parent"]]
        parent_cell = ", ".join(f"`{p}`" for p in parents)
        note   = c.get("note", "")
        rows.append(f"| `{c['id']}` | {c['label']} | {parent_cell} | {note} |")
    return "\n".join(rows)


def build_datatype_props_table(schema):
    rows = ["| IRI | Label | Domain | Range | Notes |",
            "|-----|-------|--------|-------|-------|"]
    for p in schema.get("datatype_properties", []):
        vals = ", ".join(p["allowed_values"]) if "allowed_values" in p else ""
        note = f"values: {vals}" if vals else ""
        rows.append(
            f"| `{p['id']}` | {p['label']} | `{p['domain']}` | `{p['range']}` | {note} |"
        )
    return "\n".join(rows)


def build_object_props_table(schema):
    rows = ["| IRI | Label | Domain | Range | Notes |",
            "|-----|-------|--------|-------|-------|"]
    for p in schema.get("object_properties", []):
        note = p.get("note", "")
        rows.append(
            f"| `{p['id']}` | {p['label']} | `{p['domain']}` | `{p['range']}` | {note} |"
        )
    return "\n".join(rows)


def build_software_table(schema):
    rows = ["| Individual IRI | Label | Used by (process class) |",
            "|----------------|-------|------------------------|"]
    for sw in schema.get("software", []):
        used = ", ".join(f"`{u}`" for u in sw.get("used_by", [])) or "—"
        rows.append(f"| `{sw['id']}` | {sw['label']} | {used} |")
    return "\n".join(rows)


def build_data_sources_table(schema):
    rows = ["| Entity | File | Key | Count | Notes |",
            "|--------|------|-----|-------|-------|"]
    for key, ds in schema.get("data_sources", {}).items():
        entity = ds.get("entity", key)
        file_  = ds.get("file", "")
        col    = ds.get("key", "")
        count  = ds.get("count", "")
        note   = ds.get("role", ds.get("discriminator_col", ""))
        rows.append(f"| {entity} | `{file_}` | `{col}` | {count} | {note} |")
    return "\n".join(rows)


def build_pending_table(schema):
    rows = ["| Item | Detail | Action |",
            "|------|--------|--------|"]
    for p in schema.get("pending", []):
        rows.append(
            f"| {p['item']} | {p.get('detail','')} | {p.get('action','')} |"
        )
    return "\n".join(rows)


def main():
    schema = yaml.safe_load(SCHEMA.read_text())
    text   = DOC.read_text()

    updates = {
        "classes":       build_classes_table(schema),
        "datatype-props": build_datatype_props_table(schema),
        "object-props":  build_object_props_table(schema),
        "software":      build_software_table(schema),
        "data-sources":  build_data_sources_table(schema),
        "pending":       build_pending_table(schema),
    }

    for tag, content in updates.items():
        text = replace_block(text, tag, content)
        print(f"  Updated block: {tag}")

    DOC.write_text(text)
    print(f"Synced: {DOC}")


if __name__ == "__main__":
    main()

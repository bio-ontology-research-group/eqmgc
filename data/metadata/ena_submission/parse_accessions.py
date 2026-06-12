#!/usr/bin/env python3
"""
Fold ENA assembly-accessioning emails into the submission TSVs.

ENA emails one "your genome assembly has been accessioned" notification per
batch. Each carries a pipe-delimited table:

  ASSEMBLY_NAME | ASSEMBLY_ACC | STUDY_ID | SAMPLE_ID | CONTIG_ACC | SCAFFOLD_ACC | CHROMOSOME_ACC

This script reads every ena_email*.txt in this folder, takes ASSEMBLY_NAME and
ASSEMBLY_ACC, and writes the accession into the ena_assembly_accession column of:

  assemblies.tsv   primary assemblies   (name ends in _assembly)
  mags.tsv         MAG bins             (dotted X.N name)

ena_assembly_accession is the only column written -- it is the sole field the
KG generator (kg/04_generate_assemblies.py) reads from these files. The MAG
parent link is carried by parent_assembly_name (a name, resolved against
assemblies.tsv); mags.tsv's parent_ena_assembly_accession is a frozen artifact
of the bin-submission step (see ASSEMBLIES_SUBMISSION_PLAN.md), read by no code,
and is deliberately left untouched.

Accession policy: one value per genome. ENA assigns GCA_######### only to
`clone or isolate` assemblies; `primary metagenome` and `binned metagenome`
assemblies get an ERZ######## accession that is final -- they never receive a
GCA. If a later email re-lists an isolate with its GCA, that GCA replaces its
earlier ERZ (GCA > ERZ precedence); this never happens for metagenome-type rows.

The raw ena_email*.txt files are the archive / source of truth; contig,
scaffold and chromosome accessions live there and are copied nowhere.
Re-running rebuilds the column from scratch -- idempotent. To process the next
email, drop it in as ena_email<N>.txt and re-run; nothing else to do.

  python parse_accessions.py
"""

import os
import re
import sys
from pathlib import Path

HERE       = Path(__file__).parent
ASSEMBLIES = HERE / "assemblies.tsv"
MAGS       = HERE / "mags.tsv"
STUDY      = "PRJEB111735"
ACC_RE     = re.compile(r"^(GCA_\d+|ERZ\d+)$")


def parse_emails():
    """Read every ena_email*.txt; return {assembly_name: accession}.

    GCA wins over ERZ when a genome appears in more than one email. Genuine
    clashes (two different GCAs, or two different ERZs) are reported and the
    first-seen value is kept.
    """
    emails = sorted(HERE.glob("ena_email*.txt"))
    if not emails:
        sys.exit("ERROR: no ena_email*.txt files found")

    acc = {}
    conflicts = []
    for path in emails:
        n_prim = n_bin = 0
        for line in path.read_text().splitlines():
            if "|" not in line:
                continue
            cells = [c.strip() for c in line.split("|")]
            # a table row: 3rd field is the study id, 2nd is a GCA/ERZ accession
            if len(cells) < 3 or cells[2] != STUDY or not ACC_RE.match(cells[1]):
                continue
            name, new = cells[0], cells[1]
            if name.endswith("_assembly"):
                n_prim += 1
            else:
                n_bin += 1
            old = acc.get(name)
            if old is None or old == new:
                acc[name] = new
            elif new.startswith("GCA_") and old.startswith("ERZ"):
                acc[name] = new                       # upgrade ERZ -> GCA
            elif new.startswith("ERZ") and old.startswith("GCA_"):
                pass                                  # keep the GCA
            else:
                conflicts.append((name, old, new, path.name))
        print(f"  {path.name}: {n_prim + n_bin} rows ({n_prim} primary, {n_bin} bin)")

    for name, old, new, src in conflicts:
        print(f"  CONFLICT {name}: {old} vs {new} ({src}) -- kept {old}", file=sys.stderr)
    return acc


def update_tsv(path, wanted):
    """Set ena_assembly_accession for rows whose ASSEMBLYNAME is in `wanted`.

    Rows not in `wanted` are written back byte-for-byte. Returns
    (n_rows, matched_names, n_value_changed, n_untouched_empty).
    """
    lines  = path.read_text().splitlines()
    header = lines[0].split("\t")
    n_cols = len(header)
    try:
        i_name = header.index("ASSEMBLYNAME")
        i_acc  = header.index("ena_assembly_accession")
    except ValueError as e:
        sys.exit(f"ERROR: {path.name} missing column ({e})")

    matched = set()
    changed = untouched_empty = 0
    out = [lines[0]]
    for line in lines[1:]:
        cells = line.split("\t")
        if len(cells) < n_cols:
            cells += [""] * (n_cols - len(cells))
        name = cells[i_name]
        if name in wanted:
            matched.add(name)
            if cells[i_acc] != wanted[name]:
                changed += 1
            cells[i_acc] = wanted[name]
            out.append("\t".join(cells))
        else:
            if cells[i_acc] == "":
                untouched_empty += 1
            out.append(line)                          # untouched -> verbatim

    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("\n".join(out) + "\n")
    os.replace(tmp, path)
    return len(lines) - 1, matched, changed, untouched_empty


def main():
    print("Parsing ENA emails:")
    acc = parse_emails()
    n_gca = sum(1 for v in acc.values() if v.startswith("GCA_"))
    print(f"  {len(acc)} genomes accessioned ({n_gca} GCA, {len(acc) - n_gca} ERZ)\n")

    primary = {n: a for n, a in acc.items() if n.endswith("_assembly")}
    bins    = {n: a for n, a in acc.items() if not n.endswith("_assembly")}

    for path, wanted in ((ASSEMBLIES, primary), (MAGS, bins)):
        rows, matched, changed, empty = update_tsv(path, wanted)
        print(f"{path.name}: {rows} rows -- {len(matched)} matched "
              f"({changed} value changed), {rows - len(matched)} untouched "
              f"({empty} still pending)")
        for name in sorted(set(wanted) - matched):
            print(f"  WARNING: '{name}' in email but not in {path.name}", file=sys.stderr)


if __name__ == "__main__":
    main()

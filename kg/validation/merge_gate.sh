#!/bin/bash
#
# Merge gate: RAK-PR modules against the LIVE companion TBox (https://rubalkhali.science/kb/).
#
# 1. Snapshots the companion ontology graph and SIO into kg/validation/cache/ (gitignored)
#    and records the companion owl:versionIRI.
# 2. Fails if any RAK-PR class/property IRI is already declared by the companion,
#    if any reused companion IRI is missing from the companion TBox,
#    or if any RAK-PR subject carries more than one rdfs:label.
#
# run_elk.sh reasons over RAK-PR + this snapshot + SIO (via catalog-v001.xml), so the
# ELK consistency result covers the merged graph, not RAK-PR alone.
#
# Usage: bash kg/validation/merge_gate.sh        (network access required)
# Exit:  0 pass · 1 gate failure · 2 download failure

set -u

source "${BASE_DIR:-.}/config.sh"

REPO="$BASE_DIR"
KGV="$REPO/kg/validation"
CACHE="$KGV/cache"
ENDPOINT="https://rubalkhali.science/sparql"
ONTOLOGY_GRAPH="https://rubalkhali.science/ontology/"
SIO_URL="http://semanticscience.org/ontology/sio/v1.59/sio-release.owl"   # the companion TBox import IRI; resolves to the current SIO release (1.61 on 2026-09-04)
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kg
PY=python3

mkdir -p "$CACHE"
cd "$REPO"

echo "── Snapshot companion ontology graph ($ONTOLOGY_GRAPH)"
curl -sf -m 300 -G --data-urlencode "query=CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <$ONTOLOGY_GRAPH> { ?s ?p ?o } }" \
     -H 'Accept: text/turtle' "$ENDPOINT" -o "$CACHE/companion_tbox_raw.ttl" || { echo "ERROR: endpoint download failed"; exit 2; }
[ -s "$CACHE/sio-release.owl" ] || curl -sfL -m 300 -o "$CACHE/sio-release.owl" "$SIO_URL" || { echo "ERROR: SIO download failed"; exit 2; }

"$PY" - <<'EOF'
import os, re, sys, yaml, collections
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL, URIRef, BNode
REPO = Path(os.environ["BASE_DIR"])
CACHE = REPO / "kg/validation/cache"
RAK = "https://rubalkhali.science/kb/"
schema = yaml.safe_load((REPO / "kg/schema.yml").read_text())

raw = Graph(); raw.parse(CACHE / "companion_tbox_raw.ttl", format="turtle")
# Keep the companion's own terms only (rak: subjects + their anonymous restriction nodes); the live
# ontology graph also carries imported-ontology fragments, which are reasoned from SIO 1.59 instead.
comp = Graph()
keep = [s for s in set(raw.subjects()) if isinstance(s, URIRef) and str(s).startswith(RAK)]
while keep:
    s = keep.pop()
    for p, o in raw.predicate_objects(s):
        if p == OWL.imports:
            continue
        comp.add((s, p, o))
        if isinstance(o, BNode) and (o, None, None) not in comp:
            keep.append(o)
comp.serialize(CACHE / "companion_tbox.ttl", format="turtle")
versions = sorted(str(o) for o in comp.objects(URIRef(RAK), OWL.versionIRI))
print(f"   companion TBox: {len(comp)} triples, versionIRI {versions}")
sio = Graph(); sio.parse(CACHE / "sio-release.owl", format="xml")
print(f"   SIO snapshot: versionInfo {[str(o) for o in sio.objects(None, OWL.versionInfo)][:1]} (the companion's v1.59 import IRI resolves to the current release file)")
pinned = schema["meta"]["companion_tbox_version"].split()[0]
if not any(v.rstrip("/").endswith(pinned) for v in versions):
    print(f"   WARNING: live versionIRI {versions} != schema.yml companion_tbox_version {pinned}")

fail = 0
comp_terms = {s for s in comp.subjects() if isinstance(s, URIRef) and str(s).startswith(RAK)}

# (1) RAK-PR class/property IRIs must not exist in the companion TBox
ours = [c["id"] for c in schema["classes"]] + [p["id"] for p in schema["datatype_properties"] + schema["object_properties"]]
clash = [i for i in ours if URIRef(RAK + i) in comp_terms]
print(f"   RAK-PR terms: {len(ours)}; declared by companion: {len(clash)} {clash[:5]}")
fail |= bool(clash)

# (2) every reused companion term must exist in the companion TBox
reuse = [c["id"] for c in schema["companion_reuse"]["classes"]]
reuse += [p["id"] for k in ("object_properties", "datatype_properties") for p in schema["companion_reuse"].get(k, [])]
missing = [i for i in reuse if URIRef(RAK + i) not in comp_terms]
print(f"   reused companion terms: {len(reuse)}; missing: {missing}")
fail |= bool(missing)

# (3) label uniqueness over the RAK-PR modules (companion contract: one rdfs:label per RAK_ subject)
g = Graph()
for m in ("tbox", "sites_env_samples", "cultures", "dna_extraction", "assemblies", "drep_clusters"):
    g.parse(REPO / f"kg/output/rakpr_{m}.ttl", format="turtle")
labels = collections.defaultdict(set)
for s, o in g.subject_objects(RDFS.label):
    labels[s].add(str(o))
multi = [str(s).replace(RAK, "rak:") for s, v in labels.items() if len(v) > 1]
print(f"   subjects with >1 rdfs:label: {len(multi)} {multi[:5]}")
fail |= bool(multi)

# (4) no non-RAK_ local names minted in the shared namespace
bad = sorted({str(x).replace(RAK, "rak:") for t in g for x in t
              if isinstance(x, URIRef) and str(x).startswith(RAK) and not re.match(r"RAK_[0-9A-Z]", str(x)[len(RAK):])})
bad = [b for b in bad if b not in ("rak:", "rak:rakpr")]   # namespace IRI (owl:imports) and our ontology IRI
print(f"   non-RAK_ local names in rak: namespace: {len(bad)} {bad[:5]}")
fail |= bool(bad)

print("MERGE GATE:", "FAIL" if fail else "PASS")
sys.exit(1 if fail else 0)
EOF

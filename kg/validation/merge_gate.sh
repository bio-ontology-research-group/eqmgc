#!/bin/bash
#
# Merge gate: RAK-PR modules against the LIVE companion TBox (https://rubalkhali.science/kb/).
#
# 1. Locates the named graph that carries the companion ontology header (<https://rubalkhali.science/kb/>
#    owl:versionIRI; since release 3.0.1 the TBox, its imports and the ABox share one graph), snapshots the
#    companion's own TBox terms from it and SIO into kg/validation/cache/ (gitignored), and records the versionIRI.
# 2. Fails if any RAK-PR class/property IRI is already declared by the companion,
#    if any reused companion IRI is missing from the companion TBox,
#    or if any RAK-PR subject carries more than one rdfs:label.
#
# run_elk.sh reasons over RAK-PR + this snapshot + SIO (via catalog-v001.xml), so the
# ELK consistency result covers the merged graph, not RAK-PR alone.
#
# Usage: bash kg/validation/merge_gate.sh        (network access required)
#        COMPANION_ENDPOINT=http://host:port/sparql bash kg/validation/merge_gate.sh
# Exit:  0 pass · 1 gate failure · 2 download failure

set -u

source "${BASE_DIR:-.}/config.sh"

REPO="$BASE_DIR"
KGV="$REPO/kg/validation"
CACHE="$KGV/cache"
ENDPOINT="${COMPANION_ENDPOINT:-https://rubalkhali.science/sparql}"   # set COMPANION_ENDPOINT to check against a release that is not public yet
COMPANION_ONTOLOGY="https://rubalkhali.science/kb/"
# SIO 1.64, pinned by commit: the versioned semanticscience.org addresses all redirect to the latest release.
SIO_URL="https://raw.githubusercontent.com/MaastrichtU-IDS/semanticscience/36eb02dd700c79c9f39a372a8851c3cec2625fec/ontology/sio/release/sio-release.owl"
SIO_SHA256="b06eed118ff809099c1e3772f6b83958264d031a496619f62bf0b0b0b9f6ffce"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate kg
PY=python3

mkdir -p "$CACHE"
cd "$REPO"

echo "── Locate the named graph carrying the companion ontology header (<$COMPANION_ONTOLOGY> owl:versionIRI)"
ONTOLOGY_GRAPH=$(curl -sf -m 300 -G \
     --data-urlencode "query=SELECT ?g WHERE { GRAPH ?g { <$COMPANION_ONTOLOGY> <http://www.w3.org/2002/07/owl#versionIRI> ?v } } LIMIT 1" \
     -H 'Accept: text/csv' "$ENDPOINT" | tail -n +2 | tr -d '\r"')
[ -n "$ONTOLOGY_GRAPH" ] || { echo "ERROR: no named graph at $ENDPOINT carries the companion ontology header"; exit 2; }
echo "   graph: $ONTOLOGY_GRAPH"

echo "── Snapshot the companion TBox terms from that graph: declared classes and properties in the companion's term blocks (RAK_00…, RAK_20…; the RAK_CT block holds per-sample control classes, not reusable terms) plus the ontology header, with their anonymous restriction nodes"
TBOX_QUERY="PREFIX owl: <http://www.w3.org/2002/07/owl#>
CONSTRUCT { ?s ?p ?o . ?o ?p2 ?o2 . ?o2 ?p3 ?o3 }
WHERE { GRAPH <$ONTOLOGY_GRAPH> {
  { ?s a owl:Class } UNION { ?s a owl:ObjectProperty } UNION { ?s a owl:DatatypeProperty }
  UNION { ?s a owl:AnnotationProperty } UNION { ?s a owl:Ontology }
  FILTER(STRSTARTS(STR(?s), '${COMPANION_ONTOLOGY}RAK_00') || STRSTARTS(STR(?s), '${COMPANION_ONTOLOGY}RAK_20') || ?s = <$COMPANION_ONTOLOGY>)
  ?s ?p ?o .
  FILTER(?p != <http://semanticscience.org/resource/SIO_000008>)   # per-sample abundance attributes on the punned taxon classes are data, not schema
  OPTIONAL { FILTER(isBlank(?o)) ?o ?p2 ?o2 . OPTIONAL { FILTER(isBlank(?o2)) ?o2 ?p3 ?o3 } }
} }"
curl -sf -m 300 -G --data-urlencode "query=$TBOX_QUERY" \
     -H 'Accept: text/turtle' "$ENDPOINT" -o "$CACHE/companion_tbox_raw.ttl" || { echo "ERROR: endpoint download failed"; exit 2; }
[ -s "$CACHE/companion_tbox_raw.ttl" ] || { echo "ERROR: empty companion TBox download"; exit 2; }
# Property chains the companion places on SIO properties: they act on RAK-PR data and must be reasoned with it.
CHAIN_QUERY="PREFIX owl: <http://www.w3.org/2002/07/owl#> PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
SELECT ?s ?l ?a ?b ?c WHERE { GRAPH <$ONTOLOGY_GRAPH> {
  ?s owl:propertyChainAxiom ?l . ?l rdf:first ?a ; rdf:rest ?r1 . ?r1 rdf:first ?b ; rdf:rest ?r2 .
  OPTIONAL { ?r2 rdf:first ?c ; rdf:rest ?r3 . FILTER(?r3 = rdf:nil) }
  FILTER(?r2 = rdf:nil || BOUND(?c)) } }"
curl -sf -m 300 -G --data-urlencode "query=$CHAIN_QUERY" \
     -H 'Accept: text/csv' "$ENDPOINT" -o "$CACHE/companion_chains.csv" || { echo "ERROR: endpoint download failed"; exit 2; }
N_CHAINS=$(curl -sf -m 300 -G --data-urlencode "query=SELECT (COUNT(*) AS ?n) WHERE { GRAPH <$ONTOLOGY_GRAPH> { ?s <http://www.w3.org/2002/07/owl#propertyChainAxiom> ?l } }" \
     -H 'Accept: text/csv' "$ENDPOINT" | tail -n 1 | tr -d '\r"')
export N_CHAINS SIO_SHA256
echo "$SIO_SHA256  $CACHE/sio-release.owl" | sha256sum -c --status 2>/dev/null || curl -sfL -m 300 -o "$CACHE/sio-release.owl" "$SIO_URL" || { echo "ERROR: SIO download failed"; exit 2; }
echo "$SIO_SHA256  $CACHE/sio-release.owl" | sha256sum -c --status || { echo "ERROR: SIO file differs from the pinned release"; exit 2; }

"$PY" - <<'EOF'
import csv, os, re, sys, yaml, collections
from pathlib import Path
from rdflib import Graph, RDF, RDFS, OWL, URIRef, BNode
from rdflib.collection import Collection
REPO = Path(os.environ["BASE_DIR"])
CACHE = REPO / "kg/validation/cache"
RAK = "https://rubalkhali.science/kb/"
schema = yaml.safe_load((REPO / "kg/schema.yml").read_text())

raw = Graph(); raw.parse(CACHE / "companion_tbox_raw.ttl", format="turtle")
# Keep the companion's own terms only (rak: subjects + their anonymous restriction nodes); the live
# ontology graph also carries imported-ontology fragments, which are reasoned from the SIO release the
# pinned file (recorded in the gate log) instead. The property chains the companion places on SIO properties are added below.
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
chains = list(csv.DictReader(open(CACHE / "companion_chains.csv")))
if len(chains) != int(os.environ["N_CHAINS"]):
    sys.exit(f"ERROR: {len(chains)} property chains read, {os.environ['N_CHAINS']} in the companion graph")
# chains on properties of the other imported ontologies (RO in PATO and ENVO) do not touch RAK-PR data
chains = [r for r in chains if r["s"].startswith(("http://semanticscience.org/resource/", RAK))]
for row in chains:
    node = BNode()
    Collection(comp, node, [URIRef(row[k]) for k in ("a", "b", "c") if row.get(k)])
    comp.add((URIRef(row["s"]), OWL.propertyChainAxiom, node))
comp.serialize(CACHE / "companion_tbox.ttl", format="turtle")
print(f"   property chains of the companion on SIO properties: {len(chains)}")
versions = sorted(str(o) for o in comp.objects(URIRef(RAK), OWL.versionIRI))
print(f"   companion TBox: {len(comp)} triples, versionIRI {versions}")
sio = Graph(); sio.parse(CACHE / "sio-release.owl", format="xml")
print(f"   SIO snapshot: versionInfo {[str(o) for o in sio.objects(None, OWL.versionInfo)][:1]} (pinned by commit)")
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
bad = [b for b in bad if b not in ("rak:", "rak:rakpr") and not b.startswith("rak:rakpr/v")]   # namespace IRI (owl:imports), our ontology IRI and its owl:versionIRI
print(f"   non-RAK_ local names in rak: namespace: {len(bad)} {bad[:5]}")
fail |= bool(bad)

print("MERGE GATE:", "FAIL" if fail else "PASS")
sys.exit(1 if fail else 0)
EOF

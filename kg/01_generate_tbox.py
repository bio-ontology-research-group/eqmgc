#!/usr/bin/env python3
"""
Generate RAK-PR TBox from schema.yml.

Reads:  kg/schema.yml
Output: kg/output/rakpr_tbox.ttl
"""

import yaml
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC

SCHEMA = Path(__file__).parent / "schema.yml"
OUT    = Path(__file__).parent / "output" / "rakpr_tbox.ttl"

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")


def resolve(ref):
    """Resolve a parent reference to a full URI string."""
    if isinstance(ref, str) and ref.startswith("sio:"):
        return str(SIO[ref[4:]])
    if isinstance(ref, str) and "://" in ref:
        return ref
    return str(RAK[str(ref)])


def main():
    schema = yaml.safe_load(SCHEMA.read_text())

    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("dc", DC)

    # ── Classes ──────────────────────────────────────────────────────────────
    for c in schema.get("classes", []):
        uri = RAK[c["id"]]
        g.add((uri, RDF.type, OWL.Class))
        g.add((uri, RDFS.label, Literal(c["label"], lang="en")))
        parents = c["parent"] if isinstance(c["parent"], list) else [c["parent"]]
        for p in parents:
            g.add((uri, RDFS.subClassOf, URIRef(resolve(p))))
        if c.get("note"):
            g.add((uri, RDFS.comment, Literal(c["note"], lang="en")))

    # ── Datatype properties ───────────────────────────────────────────────────
    for p in schema.get("datatype_properties", []):
        uri = RAK[p["id"]]
        g.add((uri, RDF.type, OWL.DatatypeProperty))
        g.add((uri, RDFS.label, Literal(p["label"], lang="en")))
        g.add((uri, RDFS.domain, URIRef(resolve(p["domain"]))))
        g.add((uri, RDFS.range, URIRef(resolve(p["range"]))))

    # ── Object properties ─────────────────────────────────────────────────────
    for p in schema.get("object_properties", []):
        uri = RAK[p["id"]]
        g.add((uri, RDF.type, OWL.ObjectProperty))
        g.add((uri, RDFS.label, Literal(p["label"], lang="en")))
        g.add((uri, RDFS.domain, URIRef(resolve(p["domain"]))))
        g.add((uri, RDFS.range, URIRef(resolve(p["range"]))))

    # ── Software individuals ──────────────────────────────────────────────────
    for sw in schema.get("software", []):
        uri = RAK[sw["id"]]
        g.add((uri, RDF.type, OWL.NamedIndividual))
        g.add((uri, RDFS.label, Literal(sw["label"], lang="en")))
        g.add((uri, DC["identifier"], Literal(sw["label"])))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(OUT), format="turtle")
    print(f"Written: {OUT}  ({len(g)} triples)")
    print(f"  {len(schema['classes'])} classes")
    print(f"  {len(schema['datatype_properties'])} datatype properties")
    print(f"  {len(schema['object_properties'])} object properties")
    print(f"  {len(schema['software'])} software individuals")


if __name__ == "__main__":
    main()

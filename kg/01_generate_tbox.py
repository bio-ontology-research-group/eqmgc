#!/usr/bin/env python3
"""
Generate RAK-PR TBox from schema.yml.

Reads:  kg/schema.yml
Output: kg/output/rakpr_tbox.ttl
"""

import yaml
from pathlib import Path
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD, DC, DCTERMS

SCHEMA = Path(__file__).parent / "schema.yml"
OUT    = Path(__file__).parent / "output" / "rakpr_tbox.ttl"

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")
OBO = Namespace("http://purl.obolibrary.org/obo/")

PREFIXES = {
    "sio":  str(SIO),
    "obo":  str(OBO),
    "owl":  str(OWL),
    "rdfs": str(RDFS),
    "xsd":  str(XSD),
}


def resolve(ref):
    """Resolve a CURIE or bare RAK id to a full URI string."""
    ref = str(ref)
    if "://" in ref:
        return ref
    prefix, _, local = ref.partition(":")
    if local and prefix in PREFIXES:
        return PREFIXES[prefix] + local
    return str(RAK[ref])


def main():
    schema = yaml.safe_load(SCHEMA.read_text())
    meta = schema["meta"]

    g = Graph()
    g.bind("rak", RAK)
    g.bind("sio", SIO)
    g.bind("obo", OBO)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("dc", DC)
    g.bind("dcterms", DCTERMS)

    # ── Ontology header ──────────────────────────────────────────────────────
    ont = URIRef(meta["ontology_iri"])
    g.add((ont, RDF.type, OWL.Ontology))
    g.add((ont, RDFS.label, Literal("RAK-PR TBox extension")))
    g.add((ont, OWL.imports, URIRef(meta["companion_tbox"])))
    g.add((ont, OWL.versionInfo, Literal(meta["version"])))
    g.add((ont, OWL.versionIRI, URIRef(f"{meta['namespace']}rakpr/v{meta['version']}/")))   # companion pattern kb/v3.0.1/
    g.add((ont, DCTERMS.modified, Literal(meta["modified"], datatype=XSD.date)))
    g.add((ont, DCTERMS.description, Literal(
        f"Extends the Rub' al-Khali knowledge graph TBox {meta['companion_tbox_version']}.")))

    # ── Classes ──────────────────────────────────────────────────────────────
    for c in schema.get("classes", []):
        uri = RAK[c["id"]]
        g.add((uri, RDF.type, OWL.Class))
        g.add((uri, RDFS.label, Literal(c["label"])))
        parents = c["parent"] if isinstance(c["parent"], list) else [c["parent"]]
        for p in parents:
            g.add((uri, RDFS.subClassOf, URIRef(resolve(p))))
        if c.get("note"):
            g.add((uri, RDFS.comment, Literal(c["note"])))

    # ── Datatype properties ───────────────────────────────────────────────────
    for p in schema.get("datatype_properties", []):
        uri = RAK[p["id"]]
        g.add((uri, RDF.type, OWL.DatatypeProperty))
        g.add((uri, RDFS.label, Literal(p["label"])))
        g.add((uri, RDFS.domain, URIRef(resolve(p["domain"]))))
        g.add((uri, RDFS.range, URIRef(resolve(p["range"]))))

    # ── Object properties ─────────────────────────────────────────────────────
    for p in schema.get("object_properties", []):
        uri = RAK[p["id"]]
        g.add((uri, RDF.type, OWL.ObjectProperty))
        g.add((uri, RDFS.label, Literal(p["label"])))
        g.add((uri, RDFS.domain, URIRef(resolve(p["domain"]))))
        g.add((uri, RDFS.range, URIRef(resolve(p["range"]))))

    # ── Software individuals ──────────────────────────────────────────────────
    for sw in schema.get("software", []):
        uri = RAK[sw["id"]]
        g.add((uri, RDF.type, OWL.NamedIndividual))
        g.add((uri, RDFS.label, Literal(sw["label"])))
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

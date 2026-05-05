#!/usr/bin/env python3
"""
EQMGC TBox: defines new OWL classes and properties for the EQMGC knowledge graph.

Reuses the rak: namespace (https://rubalkhali.science/kb/) for consistency with
the companion RAK data paper, starting at RAK_0000200 for classes and RAK_2000100
for properties to avoid collisions with the parent ontology.

Output: kg/output/eqmgc_tbox.ttl
"""

from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, OWL, XSD
from pathlib import Path

RAK = Namespace("https://rubalkhali.science/kb/")
SIO = Namespace("http://semanticscience.org/resource/")

g = Graph()
g.bind("rak", RAK)
g.bind("sio", SIO)
g.bind("owl", OWL)
g.bind("rdfs", RDFS)

def owl_class(local_id, label, parent_uri):
    uri = RAK[local_id]
    g.add((uri, RDF.type, OWL.Class))
    g.add((uri, RDFS.label, Literal(label, lang="en")))
    g.add((uri, RDFS.subClassOf, URIRef(parent_uri)))
    return uri

def datatype_prop(local_id, label, domain_uri, range_uri):
    uri = RAK[local_id]
    g.add((uri, RDF.type, OWL.DatatypeProperty))
    g.add((uri, RDFS.label, Literal(label, lang="en")))
    g.add((uri, RDFS.domain, URIRef(domain_uri)))
    g.add((uri, RDFS.range, URIRef(range_uri)))
    return uri

def object_prop(local_id, label, domain_uri, range_uri):
    uri = RAK[local_id]
    g.add((uri, RDF.type, OWL.ObjectProperty))
    g.add((uri, RDFS.label, Literal(label, lang="en")))
    g.add((uri, RDFS.domain, URIRef(domain_uri)))
    g.add((uri, RDFS.range, URIRef(range_uri)))
    return uri

# ── Classes ──────────────────────────────────────────────────────────────────

# Culture samples (SIO_001050 = specimen)
owl_class("RAK_0000200", "culture sample",          str(SIO["SIO_001050"]))
owl_class("RAK_0000201", "isolation culture",        str(RAK["RAK_0000200"]))
owl_class("RAK_0000202", "enrichment culture",       str(RAK["RAK_0000200"]))

# Genome assemblies (SIO_000089 = dataset)
owl_class("RAK_0000203", "genome assembly",             str(SIO["SIO_000089"]))
owl_class("RAK_0000204", "metagenome-assembled genome", str(RAK["RAK_0000203"]))
owl_class("RAK_0000217", "metagenome assembly",         str(RAK["RAK_0000203"]))

# Processes (RAK_0000070 = bioinformatic workflow)
owl_class("RAK_0000205", "genome assembly process",         str(RAK["RAK_0000070"]))
owl_class("RAK_0000206", "genome quality assessment process", str(RAK["RAK_0000070"]))
owl_class("RAK_0000211", "sequencing run",                  str(RAK["RAK_0000070"]))
owl_class("RAK_0000212", "ONT sequencing run",              str(RAK["RAK_0000211"]))
owl_class("RAK_0000213", "PacBio sequencing run",           str(RAK["RAK_0000211"]))
owl_class("RAK_0000218", "binning process",                 str(RAK["RAK_0000070"]))

# Cultivation and sequencing intermediate artefacts
owl_class("RAK_0000214", "cultivation process",  str(SIO["SIO_000006"]))  # sio:process
owl_class("RAK_0000215", "reads dataset",        str(SIO["SIO_000089"]))  # sio:dataset

# Measurement values (SIO_000070 = measurement value)
owl_class("RAK_0000207", "genome completeness measurement value", str(SIO["SIO_000070"]))
owl_class("RAK_0000208", "genome contamination measurement value", str(SIO["SIO_000070"]))
owl_class("RAK_0000209", "BUSCO completeness measurement value",  str(SIO["SIO_000070"]))
owl_class("RAK_0000216", "coverage measurement value",            str(SIO["SIO_000070"]))

# dRep species cluster (SIO_001096 = collection)
owl_class("RAK_0000210", "dRep species cluster", str(SIO["SIO_001096"]))

# ── Datatype Properties ───────────────────────────────────────────────────────

datatype_prop("RAK_2000100", "hasCompleteness",
              str(RAK["RAK_0000207"]), str(XSD.double))
datatype_prop("RAK_2000101", "hasContamination",
              str(RAK["RAK_0000208"]), str(XSD.double))
datatype_prop("RAK_2000102", "hasBUSCOCompleteness",
              str(RAK["RAK_0000209"]), str(XSD.double))
datatype_prop("RAK_2000103", "hasQualityTier",
              str(RAK["RAK_0000203"]), str(XSD.string))
datatype_prop("RAK_2000106", "hasCoverage",
              str(RAK["RAK_0000216"]), str(XSD.double))

# ── Object Properties ─────────────────────────────────────────────────────────

object_prop("RAK_2000104", "hasCultureMedium",
            str(RAK["RAK_0000200"]), str(OWL.Thing))
object_prop("RAK_2000105", "isRepresentativeOf",
            str(RAK["RAK_0000203"]), str(RAK["RAK_0000210"]))

# ── Write ─────────────────────────────────────────────────────────────────────

out = Path(__file__).parent / "output" / "eqmgc_tbox.ttl"
out.parent.mkdir(parents=True, exist_ok=True)
g.serialize(destination=str(out), format="turtle")
print(f"Written: {out}  ({len(g)} triples)")

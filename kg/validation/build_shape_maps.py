#!/usr/bin/env python3
"""Generate shape maps for each RAK-PR ABox module from the emitted Turtle.

For each (module.ttl, shape_file, shape_name → selector) mapping below,
this script finds all subjects in the TTL with rdf:type matching the class
and writes one line per (subject, shape) to a .shexmap file. Jena ShEx is
strict about the FOCUS triple-pattern syntax — explicit enumeration is
robust and simple. A selector prefixed with IRI_PREFIX selects subjects by
IRI prefix instead (organisms and media carry variable OBO types).

Output: kg/validation/<module>.shexmap (one per module).
"""

from pathlib import Path
from rdflib import Graph, URIRef, RDF

# Shape IRIs are written relative to the shape map (<../shex/<file>#Shape>); Jena resolves them
# against the shape map's own location, so they match the schema BASE (the .shex file's location)
# both in kg/validation/ and in the deposit archive (knowledge_graph/validation/ next to
# knowledge_graph/shex/), and no site path is written into the maps.
KG = Path(__file__).resolve().parents[1]
OUT_DIR = KG / "validation"
TTL_DIR = KG / "output"
SHEX_DIR = KG / "shex"

RAK = "https://rubalkhali.science/kb/"
SIO = "http://semanticscience.org/resource/"
SF  = "http://www.opengis.net/ont/sf#"
OBO = "http://purl.obolibrary.org/obo/"
IRI_PREFIX = "iri-prefix:"   # selector marker: subjects whose IRI starts with the given string

# (ttl_file, shex_file, [(shape_name, [class_iri | IRI_PREFIX + iri_start, ...])])
PLAN = [
    ("rakpr_sites_env_samples.ttl", "sites_env_samples.shex", [
        ("EnvSampleShape",    [SIO + "SIO_001050",
                               RAK + "RAK_0000020",
                               RAK + "RAK_0000021",
                               RAK + "RAK_0000022"]),
    ]),
    ("rakpr_cultures.ttl", "cultures.shex", [
        ("CultivationProcessShape", [RAK + "RAK_0001014"]),
        ("CultureSampleShape",      [RAK + "RAK_0001000",
                                     RAK + "RAK_0001001",
                                     RAK + "RAK_0001002"]),
        ("CultureMediumShape",      [IRI_PREFIX + RAK + "RAK_65"]),
    ]),
    ("rakpr_dna_extraction.ttl", "dna_extraction.shex", [
        ("ExtractionProcessShape",         [RAK + "RAK_0000309"]),
        ("DNAExtractShape",                [RAK + "RAK_0000040"]),
        ("ConcentrationMeasProcessShape",  [RAK + "RAK_0000041"]),
        ("ConcentrationQualityShape",      [RAK + "RAK_0000043"]),
        ("ConcentrationValueShape",        [RAK + "RAK_0000044"]),
    ]),
    ("rakpr_assemblies.ttl", "assemblies.shex", [
        ("AssemblyProcessShape",     [RAK + "RAK_0001005"]),
        ("GenomeAssemblyShape",      [RAK + "RAK_0001003"]),
        ("OrganismShape",            [IRI_PREFIX + RAK + "RAK_64"]),
        ("MetagenomeAssemblyShape",  [RAK + "RAK_0001017"]),
        ("BinningProcessShape",      [RAK + "RAK_0001018"]),
        ("MAGShape",                 [RAK + "RAK_0001004"]),
        ("QCProcessShape",           [RAK + "RAK_0001006"]),
        ("QCQualityShape",           [RAK + "RAK_0001028",
                                      RAK + "RAK_0001029",
                                      RAK + "RAK_0001030"]),
        ("QCValueShape",             [RAK + "RAK_0001007",
                                      RAK + "RAK_0001008",
                                      RAK + "RAK_0001009"]),
        ("CoverageValueShape",       [RAK + "RAK_0001016"]),
        ("TaxonomyProcessShape",     [RAK + "RAK_0001021"]),
        ("TaxAnnotationShape",       [RAK + "RAK_0001022"]),
    ]),
    ("rakpr_assemblies.ttl", "sequencing.shex", [
        ("SequencingRunShape", [RAK + "RAK_0001012", RAK + "RAK_0001013"]),
        ("ReadsDatasetShape",  [RAK + "RAK_0000063"]),
    ]),
    ("rakpr_assemblies.ttl", "study.shex", [
        ("StudyShape", [SIO + "SIO_001066"]),
    ]),
    ("rakpr_drep_clusters.ttl", "drep_clusters.shex", [
        ("dRepClusterShape",    [RAK + "RAK_0001010"]),
        ("GenomeAssemblyShape", [RAK + "RAK_0001003",
                                 RAK + "RAK_0001004"]),
    ]),
]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    total_lines = 0
    for ttl_name, shex_name, shapes in PLAN:
        ttl_path = TTL_DIR / ttl_name
        shex_path = SHEX_DIR / shex_name
        if not ttl_path.exists():
            print(f"SKIP {ttl_name} — not found")
            continue
        g = Graph()
        g.parse(ttl_path, format="turtle")
        # Output shape map name: same stem as the shex file
        out_path = OUT_DIR / (shex_name.replace(".shex", ".shexmap"))
        lines = []
        for shape_name, class_iris in shapes:
            seen = set()
            for cls in class_iris:
                if cls.startswith(IRI_PREFIX):
                    start = cls[len(IRI_PREFIX):]
                    subjects = sorted({s for s in g.subjects() if str(s).startswith(start)}, key=str)
                else:
                    subjects = g.subjects(RDF.type, URIRef(cls))
                for s in subjects:
                    if str(s) not in seen:
                        seen.add(str(s))
                        lines.append(f"<{s}>@<../shex/{shex_path.name}#{shape_name}>")
            print(f"  {shex_name} / {shape_name}: {len(seen)} instances")
        out_path.write_text("\n".join(lines) + ("\n" if lines else ""))
        print(f"  → {out_path.name} ({len(lines)} lines)")
        total_lines += len(lines)
    print(f"\nTOTAL shape-map lines across all modules: {total_lines}")


if __name__ == "__main__":
    main()

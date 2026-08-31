#!/usr/bin/env python3
"""Generate shape maps for each RAK-PR ABox module from the emitted Turtle.

For each (module.ttl, shape_file, shape_name → class_iri) mapping below,
this script finds all subjects in the TTL with rdf:type matching the class
and writes one line per (subject, shape) to a .shexmap file. Jena ShEx is
strict about the FOCUS triple-pattern syntax — explicit enumeration is
robust and simple.

Output: kg/validation/<module>.shexmap (one per module).
"""

from pathlib import Path
from rdflib import Graph, URIRef, RDF

KG = Path("/ibex/scratch/projects/c2014/alelopezv/eqmgc/kg")
OUT_DIR = KG / "validation"
TTL_DIR = KG / "output"
SHEX_DIR = KG / "shex"

RAK = "https://rubalkhali.science/kb/"
SIO = "http://semanticscience.org/resource/"
SF  = "http://www.opengis.net/ont/sf#"
OBO = "http://purl.obolibrary.org/obo/"

# (ttl_file, shex_file, [(shape_name, [class_iri, ...])])
PLAN = [
    ("rakpr_sites_env_samples.ttl", "sites_env_samples.shex", [
        ("SamplingSiteShape", [RAK + "RAK_0000002"]),
        ("PointShape",        [SF  + "Point"]),
        ("EnvSampleShape",    [SIO + "SIO_001050",
                               RAK + "RAK_0000020",
                               RAK + "RAK_0000021",
                               RAK + "RAK_0000022"]),
    ]),
    ("rakpr_cultures.ttl", "cultures.shex", [
        ("CultivationProcessShape", [RAK + "RAK_0000214"]),
        ("CultureSampleShape",      [RAK + "RAK_0000200",
                                     RAK + "RAK_0000201",
                                     RAK + "RAK_0000202"]),
        ("CultureMediumShape",      []),  # MICRO-typed; no fixed RAK class
    ]),
    ("rakpr_dna_extraction.ttl", "dna_extraction.shex", [
        ("ExtractionProcessShape",         [RAK + "RAK_0000226"]),
        ("DNAExtractShape",                [RAK + "RAK_0000040"]),
        ("ConcentrationMeasProcessShape",  [RAK + "RAK_0000041"]),
        ("ConcentrationQualityShape",      [RAK + "RAK_0000043"]),
        ("ConcentrationValueShape",        [RAK + "RAK_0000044"]),
        ("KitShape",                       [RAK + "RAK_0000052",
                                            RAK + "RAK_0000219",
                                            RAK + "RAK_0000220",
                                            RAK + "RAK_0000224"]),
    ]),
    ("rakpr_assemblies.ttl", "assemblies.shex", [
        ("AssemblyProcessShape",     [RAK + "RAK_0000205"]),
        ("GenomeAssemblyShape",      [RAK + "RAK_0000203"]),
        ("MetagenomeAssemblyShape",  [RAK + "RAK_0000217"]),
        ("BinningProcessShape",      [RAK + "RAK_0000218"]),
        ("MAGShape",                 [RAK + "RAK_0000204"]),
        ("QCProcessShape",           [RAK + "RAK_0000206"]),
        ("QCQualityShape",           [RAK + "RAK_0000228",
                                      RAK + "RAK_0000229",
                                      RAK + "RAK_0000230"]),
        ("QCValueShape",             [RAK + "RAK_0000207",
                                      RAK + "RAK_0000208",
                                      RAK + "RAK_0000209"]),
        ("CoverageValueShape",       [RAK + "RAK_0000216"]),
        ("TaxonomyProcessShape",     [RAK + "RAK_0000221"]),
        ("TaxAnnotationShape",       [RAK + "RAK_0000222"]),
    ]),
    ("rakpr_assemblies.ttl", "sequencing.shex", [
        ("SequencingRunShape", [RAK + "RAK_0000212", RAK + "RAK_0000213"]),
        ("ReadsDatasetShape",  [RAK + "RAK_0000063"]),
    ]),
    ("rakpr_assemblies.ttl", "study.shex", [
        ("StudyShape", [SIO + "SIO_001080"]),
    ]),
    ("rakpr_drep_clusters.ttl", "drep_clusters.shex", [
        ("dRepClusterShape",    [RAK + "RAK_0000210"]),
        ("GenomeAssemblyShape", [RAK + "RAK_0000203",
                                 RAK + "RAK_0000204"]),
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
                for s in g.subjects(RDF.type, URIRef(cls)):
                    if str(s) not in seen:
                        seen.add(str(s))
                        lines.append(f"<{s}>@<file://{shex_path.absolute()}#{shape_name}>")
            print(f"  {shex_name} / {shape_name}: {len(seen)} instances")
        out_path.write_text("\n".join(lines) + ("\n" if lines else ""))
        print(f"  → {out_path.name} ({len(lines)} lines)")
        total_lines += len(lines)
    print(f"\nTOTAL shape-map lines across all modules: {total_lines}")


if __name__ == "__main__":
    main()

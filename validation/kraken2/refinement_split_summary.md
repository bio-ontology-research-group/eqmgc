# Species-level gain: minted vs pre-existing GTDB species

n=550 (test_550). Closure check (merged_species-gtdb_species == refined_minted+refined_existing+rescued_species, `kraken_summary_551.tsv` cols gtdb_species/merged_species vs `refinement_split.tsv`): 0 violations across 550 samples — rescued_species solved as residual, not re-scanned.
`custom_db/` library = only the 171 RAK-PR genomes (one per taxon), so "pre-existing GTDB species" reads are RAK-PR genomes that happen to carry a GTDB name, pulled to species because the sparse DB has no sibling to force a shallower LCA — not species GTDB r226 "should have" called.

| Metric (% of read pairs, mean/median) | Mean | Median |
|---|---|---|
| species-level gain, total | 0.9326% | 0.8047% |
| refined -> minted species | 0.3054% | 0.2702% |
| refined -> pre-existing species | 0.5576% | 0.4908% |
| rescued -> species (derived) | 0.0695% | 0.0111% |
| .. of which minted | 0.0628% | 0.0089% |

Pooled minted share of REFINEMENT only (what was asked): 0.3561 (36%).
Pooled minted share of the TOTAL species-level gain (refinement+rescue): 0.3970 (40%).

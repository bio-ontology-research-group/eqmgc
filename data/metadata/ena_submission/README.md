# ENA submission record

Scripts and tables of the completed submission to ENA study PRJEB111735: 349 sequencing
runs and all 722 catalogue genomes (179 clone-or-isolate assemblies, 543 binned genomes).
This folder is a record, not a pipeline: nothing here needs to be rerun to reproduce the
paper, and the accessions are already in the tracked tables below. Scripts read
`config.sh` for paths and take the Webin password from the `WEBIN_PASS` environment
variable; `webin-cli.jar` (from ENA) sits at the repository root.

## Order in which the scripts were used

| script | step |
|---|---|
| `00_upload_ftp.sh` | upload of read files to the Webin FTP area (SLURM) |
| `01_generate_manifests.py` | Webin-CLI manifests for the reads |
| `02_submit_webin.sh`, `03_sbatch_submit.sh` | validate and submit manifests (plain bash, SLURM wrapper) |
| `generate_taxon_registration.py` | taxon registration request for 64 novel strains |
| `generate_binned_biosamples.py` | BioSample sheet for the binned genomes (ERC000050) |
| `prep_bin_fastas.py` | gzip the bin FASTAs for submission |
| `05_generate_assembly_manifests.py`, `06_generate_bin_manifests.py` | assembly manifests, primary and binned |
| `parse_accessions.py` | fold accessioning e-mails into the tables |
| `07_modify_biosamples.py`, `08_modify_project_name.py` | BioSample updates (taxids; project name) |
| `09_modify_assembly_program.py` | analysis update 2026-09-30: PROGRAM "Flye 2.9.5" → "Flye 2.9.1" on the 23 pilot-stage assemblies and their 177 bins (verified in every flye.log; tables corrected first) |
| `10_modify_sample_description.py` | BioSample update 2026-10-05: DESCRIPTION "Simulated Medium A (SIM-A)" → "Simulated Medium (SIM)" on the two Site 59 algae isolates sample11 and sample12 (ERS29724587, ERS29724588); the isolation protocol has one simulated medium, tables relabelled first |
| `11_modify_sample_location.py` | BioSample update 2026-10-18: the four thermophile collection points moved from Sites 50/52 to Sites 54, 55 and 56 (Trip 5 field sheet): title, date, coordinates and local context on the 11 environmental samples; isolation source, lat_lon, date and region on their 72 cultures; location fields on the 6 bins derived from those cultures. Local tables first (`../sync_env_sample_fields.py`), then dryrun / submit / verify |
| `07_modify_biosamples.py --targets taxon_fix.tsv` | BioSample update 2026-11-01 (`taxon_fix.tsv`): TAXON_ID and SCIENTIFIC_NAME of 26 bins from another lab's "Genus sp. <strain>" node to the generic "Genus sp." node of their GTDB genus ("Rhodococcus (subgen. Prescottella) sp." for Prescottella, "Bacillus sp. (in: firmicutes)" for Bacillus); culture MR59-75 to Idiomarina sp. (1874361, the node of its bin) and MR59-2 to Nocardiopsis halophila (141692, of which N. baichengensis is an NCBI synonym); TITLE "<scientific name> <alias>" on 9 cultures whose title carried a superseded name. Dryrun / submit / verify, then the tables |

## Tables (the record)

`reads_runs.tsv` (runs), `assemblies.tsv` (349 primary assemblies), `mags.tsv` (543 bins),
`cultures_ena.tsv` and `env_samples_ena.tsv` (BioSamples), `binned_biosamples.tsv`,
`taxon_registration.tsv` and `taxids_received.tsv` (64 new taxids), `biosample_taxon_updates.tsv`,
`taxon_fix.tsv` (taxon and title corrections of 2026-11-01).

`COVERAGE` in `assemblies.tsv` and `mags.tsv` is the length-weighted mean depth of the sample's own reads mapped to its
assembly with minimap2 2.24: from `samtools coverage` 1.16.1 (hifiasm and pilot assemblies and their bins; per-contig
tables in `coverage/`, gitignored) or from the MetaBAT2 depth file of the binning run (main-stage enrichment assemblies and
their bins). The mapping scripts were not kept; the Slurm logs of 30 April 2026 are in `logs/`.

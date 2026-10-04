#!/bin/bash
#SBATCH --job-name=ru_nearest
#SBATCH --output=logs/reference_utility/nearest_%j.out
#SBATCH --error=logs/reference_utility/nearest_%j.err
#SBATCH --partition=batch
#SBATCH --cpus-per-task=32
#SBATCH --mem=32G
#SBATCH --time=08:00:00
#
# Nearest reference of every held-out genome in each arm (§5.3: "report nearest-reference ANI and aligned
# fraction for both arms"): skani ANI and aligned fraction of the hold-out against every genome of the
# external arm (the frozen GTDB r226 bacterial representatives, read from the GTDB-Tk data package via the
# manifest) and against the local members kept in the supplemented arm; the supplemented arm's nearest
# reference is the better of the two.
#
# Usage:  sbatch validation/reference_utility/09_nearest_reference.sh
# Reads:  $WORK_DIR/reference_utility_work/holdouts/<cluster>.fa (step 1)
#         results/validation/reference_utility/external_reference_manifest.tsv (step 3; source_file column)
#         results/validation/reference_utility/supplemented_exclusions.tsv (step 4), catalogue.tsv,
#         data/metadata/ena_submission/{assemblies,mags}.tsv (genome FASTA paths)
# Writes: results/validation/reference_utility/nearest_reference.tsv and a tracked copy here
#         (cluster, heldout, match_type, external nearest / ANI / aligned fraction, supplemented nearest / ANI / aligned fraction)
# Idempotent: the skani outputs are recomputed; nothing heavy is kept.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
source "$CONDA_BASE/etc/profile.d/conda.sh"
conda activate drep
command -v skani >/dev/null || { echo "skani not in the drep environment"; exit 1; }
cd "$BASE_DIR"
W="$WORK_DIR/reference_utility_work"; OUT="results/validation/reference_utility"; T="${SLURM_CPUS_PER_TASK:-32}"
TMP="$W/nearest"; mkdir -p "$TMP" logs/reference_utility
ENA="data/metadata/ena_submission"

ls "$W"/holdouts/*.fa > "$TMP/holdouts.txt"
tail -n +2 "$OUT/external_reference_manifest.tsv" | awk -F'\t' -v d="$GTDBTK_DB/skani/" '{print d $3}' > "$TMP/external.txt"
# local members kept in the supplemented arm = catalogue minus hold-outs and duplicate deposits
awk -F'\t' 'NR>1 && ($2=="held_out" || $2 ~ /^duplicate_of_holdout/) {print $1}' "$OUT/supplemented_exclusions.tsv" | sort > "$TMP/excluded.txt"
: > "$TMP/local.txt"
tail -n +2 catalogue.tsv | cut -f1 | sort | comm -23 - "$TMP/excluded.txt" | while read -r GID; do
    P=$(awk -F'\t' -v g="$GID" 'NR>1 && $2==g {print $13; exit}' "$ENA/mags.tsv")
    [ -n "$P" ] || P=$(awk -F'\t' -v g="$GID" 'NR>1 && ($4==g || $4==g"_assembly") {print $11; exit}' "$ENA/assemblies.tsv")
    [ -s "$P" ] || { echo "$GID: FASTA not found"; exit 1; }
    echo "$P" >> "$TMP/local.txt"
done
echo "$(date) hold-outs $(wc -l < "$TMP/holdouts.txt"); external $(wc -l < "$TMP/external.txt"); local kept $(wc -l < "$TMP/local.txt"); skani $(skani --version)"

# The hold-outs are the sketched database and the reference genomes stream through as queries, so the
# memory footprint is 49 sketches, not 136,646.
skani sketch -t "$T" -l "$TMP/holdouts.txt" -o "$TMP/holdouts_db" > /dev/null
skani search -t "$T" -s 70 -d "$TMP/holdouts_db" --ql "$TMP/external.txt" -o "$TMP/external.skani.tsv"
skani search -t "$T" -s 70 -d "$TMP/holdouts_db" --ql "$TMP/local.txt"    -o "$TMP/local.skani.tsv"

python3 - "$TMP" "$OUT" <<'PY'
import csv, sys, os
tmp, out = sys.argv[1], sys.argv[2]
truth = {r["cluster"]: r for r in csv.DictReader(open(f"{out}/holdout_truth.tsv"), delimiter="\t")}
def best(path):
    """Per hold-out (the skani reference), the query genome with the highest ANI; aligned fraction of the hold-out."""
    b = {}
    for r in csv.DictReader(open(path), delimiter="\t"):
        c = os.path.basename(r["Ref_file"]).replace(".fa", "")
        ani, af = float(r["ANI"]), float(r["Align_fraction_ref"])
        if c not in b or (ani, af) > (b[c][1], b[c][2]):
            name = os.path.basename(r["Query_file"]).replace("_genomic.fna.gz", "").replace(".fa", "")
            b[c] = (name, ani, af)
    return b
ext, loc = best(f"{tmp}/external.skani.tsv"), best(f"{tmp}/local.skani.tsv")
rows = []
for c in sorted(truth):
    e = ext.get(c, ("none_above_70", "", ""))
    l = loc.get(c)
    s = e if l is None or (e[1] != "" and (e[1], e[2]) >= (l[1], l[2])) else l
    rows.append({"cluster": c, "heldout": truth[c]["heldout"], "match_type": truth[c]["match_type"],
                 "external_nearest": e[0], "external_ani": e[1], "external_aligned_fraction": e[2],
                 "supplemented_nearest": s[0], "supplemented_ani": s[1], "supplemented_aligned_fraction": s[2]})
for p in (f"{out}/nearest_reference.tsv", "validation/reference_utility/nearest_reference.tsv"):
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
print(f"{len(rows)} hold-outs -> nearest_reference.tsv")
PY
rm -rf "$TMP"
echo "$(date) done"

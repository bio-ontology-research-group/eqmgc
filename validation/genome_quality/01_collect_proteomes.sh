#!/bin/bash
#
# Consensus-error check, step 1: collect the Bakta protein predictions of the 722 catalogue genomes.
# The proteomes exist in the annotation tree (`$ANNOTATION_DIR/<track>/bakta/<id>/<id>.faa`); this
# step links them under one folder keyed by catalogue genome_id, resolving the three naming
# differences: an `_assembly` suffix on some isolate ids, and a `.1` bin suffix on the five
# single-organism enrichment assemblies.
#
# Usage:  bash validation/genome_quality/01_collect_proteomes.sh
# Reads:  catalogue.tsv; $ANNOTATION_DIR (default: the cultures annotation tree of the project data)
# Writes: $WORK_DIR/genome_quality_work/proteins/<genome_id>.faa  (symlinks)
# Fails if any genome has no proteome.

set -euo pipefail
source "${BASE_DIR:-.}/config.sh"
cd "$BASE_DIR"
ANNOTATION_DIR="${ANNOTATION_DIR:-/ibex/scratch/projects/c2014/EmptyQuarter_Data/cultures/annotation}"
W="$WORK_DIR/genome_quality_work/proteins"
mkdir -p "$W"
n=0; missing=0
while IFS=$'\t' read -r GID _; do
    [ "$GID" = "genome_id" ] && continue
    SRC=""
    for cand in "$GID" "${GID}_assembly" "$GID.1"; do
        for track in enrichment isolates thermophilic; do
            f="$ANNOTATION_DIR/$track/bakta/$cand/$cand.faa"
            [ -s "$f" ] && { SRC="$f"; break 2; }
        done
    done
    if [ -z "$SRC" ]; then echo "NO PROTEOME: $GID"; missing=$((missing+1)); continue; fi
    ln -sfn "$SRC" "$W/$GID.faa"; n=$((n+1))
done < catalogue.tsv
echo "$n proteomes linked in $W; $missing missing"
[ "$missing" -eq 0 ]

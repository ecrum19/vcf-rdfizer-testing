#!/usr/bin/env bash
# Family 09's awkward_missing_values cell (Comunica on the HDT artifact), run again three times.
# In core_09 (2026-12-01) it ended EXECUTION_FAILED: 26 of 27 queries passed, and
# preflight_record_cardinality got "connection refused" after the Comunica worker crashed twice
# on the runner's service-description probe (ERR_HTTP_HEADERS_SENT after a 400). It passed with
# v3.3.3. Three runs tell a one-off from a repeatable failure. The original cell is not touched.
#
# Same release, image digest, harness (harness-core at 75828db), fixture and command as the
# original: the cell goes through the harness's own bm_run, with 09_awkward_inputs.sh's arguments.
# Each run's command.txt is compared with the original's (only --out may differ).
# Waits until run_v334_ae.sh has finished (state/FINISHED) and run_v334_whole.sh is no longer
# running, so nothing else shares the host. Writes only core_rerun09/, logs/rerun09.*, run.log
# and state/RERUN09_FINISHED.
#   setsid nohup bash ~/vrdev-test/v334-ae/run_v334_rerun09.sh > ~/vrdev-test/v334-ae/rerun09.out 2>&1 < /dev/null &
set -uo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
LOG="$C/run.log"
note() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }
OUT="$C/core_rerun09"
ORIG="$CORE_OUT/09_awkward_inputs/awkward_missing_values"
REPS=3

cell() {  # cell <rep>: one run, exactly as 09_awkward_inputs.sh runs it under the biomedsem profile
  cd "$CORE_HARNESS" || return 1
  export PATH="$VENV/bin:$PATH" BM_IMAGE_VERSION="$IMAGE_VERSION" BM_CORPUS_WHOLE=HG005_GRCh38.vcf.gz \
    BM_VCF_DATA="$DATA" BM_DERIVED="$DATA/derived" BM_RESULTS="$OUT/rep$1" BM_VALIDATION_ENGINES=comunica
  source "$CORE_HARNESS/benchmarks/lib/common.sh"
  bm_run "09_awkward_inputs" "awkward_missing_values" -- \
    --mode full \
    --input "$BM_ROOT/fixtures/awkward_missing_values.vcf" \
    --rdf-storage-mode space-optimized \
    --hdt-strategy partitioned \
    --representations hdt \
    --rdf-compression none \
    --validate \
    --validate-artifacts all \
    --validation-engine "${BM_VALIDATION_ENGINES:-comunica}" \
    --spark-partitions "${BM_SPARK_PARTITIONS:-8}"
  bm_record_outcome "awkward input: a refusal is a valid outcome, not a defect"
}

until [ -e "$C/state/FINISHED" ] && ! pgrep -fx "bash run_v334_whole.sh" > /dev/null; do sleep 300; done
note "=== v3.3.4 rerun of 09 awkward_missing_values (Comunica on HDT), $REPS runs"
got=$(docker image inspect "$IMAGE" --format '{{join .RepoDigests " "}}')
case "$got" in *"$DIGEST"*) ;; *) note "rerun09: image $IMAGE is not $DIGEST ($got); nothing started"; exit 1;; esac
[ -f "$ORIG/command.txt" ] || { note "rerun09: no original cell at $ORIG; nothing started"; exit 1; }
mkdir -p "$C/logs" "$OUT"

for rep in $(seq 1 "$REPS"); do
  if [ -n "$(docker ps -q)" ]; then note "rerun09 rep$rep: another container is running; stopping"; break; fi
  note "rerun09 rep$rep start"
  t0=$SECONDS
  ( cell "$rep" ) >> "$C/logs/rerun09.rep$rep.log" 2>&1
  rc=$?
  dir="$OUT/rep$rep/09_awkward_inputs/awkward_missing_values"
  if diff <(sed 's/ --out .*//' "$ORIG/command.txt") <(sed 's/ --out .*//' "$dir/command.txt") > /dev/null 2>&1; then
    same="same command as the original"
  else
    same="COMMAND DIFFERS from the original"
  fi
  # Per validation report (the N-Triples source and the HDT artifact): its query statuses, counted.
  statuses=$(for s in "$dir"/out/run_metrics/*/reports/validation/*/summary.json; do
    [ -f "$s" ] || continue
    printf '[%s:%s] ' "$(basename "$(dirname "$s")")" \
      "$(grep -o '"status": *"[A-Z_]*"' "$s" | sed 's/.*"\([A-Z_]*\)"$/\1/' | sort | uniq -c | tr -s ' \n' ' ')"
  done)
  note "rerun09 rep$rep done after $((SECONDS - t0)) s, exit $rc, validation: ${statuses:-no summary}, $same"
done

python3 "$C/prune.py" "$OUT" "$C/excluded-files.tsv" | tee -a "$LOG"
note "=== rerun09 finished"
touch "$C/state/RERUN09_FINISHED"

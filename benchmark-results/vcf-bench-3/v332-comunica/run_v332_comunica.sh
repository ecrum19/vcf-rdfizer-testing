#!/usr/bin/env bash
# Rerun of the two native Comunica cells of the large-graph retrieval
# (1,000,000 HG005 records; Comunica-HDT and Comunica-COTTAS, the 13 core
# queries, 1 replicate, 24 GB Node heap) with the published VCF-RDFizer v3.3.2.
#
# Why: in the v3.3.1 run (~/vrdev-test/v331, 2026-10-08/09) one failure cost the
# rest of each suite. HDT's q05 hit Comunica's 60-minute timeout and q06-q13 were
# refused; COTTAS's worker crashed in q06 (V8 fatal error, SIGTRAP) and q07-q13
# were refused or reset. v3.3.2 restarts the endpoint after a timeout (#35) or a
# crash (#37) and resumes with the next query, so every query gets its own result.
#
# Everything else is the v3.3.1 bench3 role: the same harness (6f2239ff), the
# same v3.1.0 graphs in scale_store/, the same cells, heap and watchdog.
# Waits until the v3.3.2 tag and image exist. Writes only under
# ~/vrdev-test/v332-comunica; inputs are read in place.
set -uo pipefail
V="$HOME/vrdev-test/v332-comunica"; L="$V/run.log"; mkdir -p "$V/results" "$V/tmp"
IMAGE="ecrum19/vcf-rdfizer:3.3.2"
TOOL_URL="https://github.com/ecrum19/VCF-RDFizer/archive/refs/tags/v3.3.2.tar.gz"
HARNESS="6f2239ff7c527573e9ab221514eea71374089ddc"
HARNESS_TGZ="$HOME/vrdev-test/v331/harness-${HARNESS:0:8}.tar.gz"
STORE="$HOME/vcf-rdfizer-testing/scale_store"
log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }

# ---- the published release: tag archive and image ------------------------------
if [[ ! -d "$V/vcf-rdfizer-v3.3.2" ]]; then
  until curl -sfL -o "$V/v3.3.2.tar.gz" "$TOOL_URL"; do log "waiting for tag v3.3.2"; sleep 300; done
  tar -xzf "$V/v3.3.2.tar.gz" -C "$V" && mv "$V/VCF-RDFizer-3.3.2" "$V/vcf-rdfizer-v3.3.2"
  echo "VCF-RDFizer v3.3.2, archive sha256 $(sha256sum "$V/v3.3.2.tar.gz" | cut -c1-64)" \
    > "$V/vcf-rdfizer-v3.3.2/SOURCE.txt"
fi
log "$(cat "$V/vcf-rdfizer-v3.3.2/SOURCE.txt")"
grep -q '^version = "3.3.2"$' "$V/vcf-rdfizer-v3.3.2/pyproject.toml" \
  || { log "tag archive is not version 3.3.2"; exit 1; }
until docker pull -q "$IMAGE" > /dev/null 2>&1; do log "waiting for $IMAGE"; sleep 300; done
log "image $(docker image inspect "$IMAGE" --format '{{index .RepoDigests 0}}')"
# A tag is not a digest: check the image really carries both endpoint restarts.
for marker in restart_after is_endpoint_lost_error; do
  docker run --rm --entrypoint grep "$IMAGE" -q "$marker" /opt/vcf-rdfizer/validation/validation_runner.py \
    || { log "image lacks $marker: not the v3.3.2 runner"; exit 1; }
done

# ---- the harness of the v3.3.1 run ---------------------------------------------
if [[ ! -d "$V/vcf-rdfizer-testing" ]]; then
  tar -xzf "$HARNESS_TGZ" -C "$V"
  echo "vcf-rdfizer-testing $HARNESS (benchmarks/, scripts/)" > "$V/vcf-rdfizer-testing/SOURCE.txt"
fi
TOOL="$V/vcf-rdfizer-v3.3.2/vcf_rdfizer.py"; B="$V/vcf-rdfizer-testing/benchmarks"
PY="$HOME/vrdev-test/venv/bin/python"; [[ -x "$PY" ]] || PY="$HOME/vrdev-test/layered/venv/bin/python"
common_env=(VCF_RDFIZER="$TOOL" PYTHON="$PY" BM_IMAGE_VERSION=3.3.2 BM_RESULTS="$V/results")

# ---- one job, timed, with the memory watchdog of the earlier runs ---------------
job() {  # job <name> <command...>
  local name="$1"; shift; local pid t0 rc
  [[ -e "$V/done.$name" ]] && { log "$name already done, skipping"; return 0; }
  docker ps -q | sort > "$V/containers_before.$name"
  log "$name start"; t0=$(date +%s)
  "$@" > "$V/$name.stdout.log" 2> "$V/$name.stderr.log" & pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    local avail; avail=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
    echo "$(date -u +%FT%TZ) $avail $(df --output=avail -BG "$V" | tail -1 | tr -dc 0-9)" >> "$V/resources.$name.tsv"
    if (( avail < 2000000 )); then
      log "$name watchdog: MemAvailable ${avail} kB, stopping"
      kill "$pid" 2>/dev/null
      comm -13 "$V/containers_before.$name" <(docker ps -q | sort) | xargs -r docker kill > /dev/null
      break
    fi
    sleep 60
  done
  wait "$pid"; rc=$?
  log "$name exit $rc after $(( $(date +%s) - t0 )) s"
  [[ $rc -eq 0 ]] && touch "$V/done.$name"
  return 0
}

comunica() {  # the two native Comunica cells, as in the v3.3.1 bench3 role's last step
  # (16_scale_retrieval.sh is not executable in the harness tree, so run it with bash)
  ( cd "$B" && export "${common_env[@]}" BM_SCALE_STORE="$STORE" &&
    BM_SCALE_CELLS="hdt:hdt cottas:cottas" BM_REPS=1 BM_SCALE_NODE_HEAP_MB=24576 \
      bash 16_scale_retrieval.sh r1000000 )
}

# Record what the cells read: the same graphs as the v3.3.1 run.
sha256sum "$STORE"/r1000000/HG005_GRCh38_r1000000/HG005_GRCh38_r1000000.{hdt,cottas} \
  "$HOME/vcf-rdfizer-testing/vcf_data/derived/HG005_GRCh38_r1000000.vcf.gz" 2>/dev/null > "$V/inputs.sha256"
job comunica comunica
log "V332-COMUNICA-DONE"

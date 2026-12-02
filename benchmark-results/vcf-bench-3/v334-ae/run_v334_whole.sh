#!/usr/bin/env bash
# Group D's three complete-graph QLever cells (N-Triples, HDT, COTTAS; 3 replicates each),
# which run_v334_ae.sh's scale_retrieval stage skipped on 2026-11-30: the harness's disk check
# wants 657,425,805 triples x 201 bytes = 132 GB free, and 127 GB was free. The v3.3.3 rerun
# passed the check with 134 GB free, and free space on / then bottomed out at 19 GiB, so the
# cells used about 106 GiB. This driver waits for run_v334_ae.sh to finish, then runs them with
# the check off, only if at least $NEED_GIB GiB is free. The disk guard (3 GB) still applies.
# Same release, image digest, harness and scale store as run_v334_ae.sh. Output: scale_outputs_whole/.
#   nohup setsid bash ~/vrdev-test/v334-ae/run_v334_whole.sh > ~/vrdev-test/v334-ae/whole.out 2>&1 &
# Rerun RQ1's validation groups with the published VCF-RDFizer v3.3.4 on vcf-bench-3, so the
# paper cites one release (v3.3.4) for every rerun instead of v3.3.2 and v3.3.3. Same stages
# as the v3.3.3 rerun (~/vrdev-test/v333-ae), plus the native Comunica cells of v3.3.2.
#
#   E  groupE          the release's mutation harness, four cells
#   C  consumer_wgs    NG131FQA1I first 250,000 records, converted and validated, the reported command
#   -  bridge          v3.3.4's conversion of 100,000 HG005 records against v3.1.0's sorted triples
#   D  scale_retrieval QLever on the reported 1M-record and complete HG005 graphs (v3.1.0
#                      conversion, unchanged since), the v3.3.1 rerun's QLever cells
#   D  comunica_native the native Comunica-HDT and Comunica-COTTAS cells on 1M records, as
#                      the v3.3.2 rerun ran them (~/vrdev-test/v332-comunica)
#   E  complete_shacl  the full profile's 44 SPARQL constraints on the complete HG005 graph
#   A  core_<NN>       the five core families behind A's 78 validation runs (00 09 11 12 13 06),
#                      converted and validated with v3.3.4, then their bulky files pruned
# B (artifact decoding) runs separately, in place, on vcf-bench-1 and vcf-bench-2.
#
# Writes only under this directory. ~/vcf-rdfizer-testing (with the v3.1.0 scale store) is
# read, never written, and is inventoried before and after. analysis/provenance.py is never called.
#
# Started by start.sh, which waits for the published v3.3.4 tag and image and pins them:
#   nohup setsid bash ~/vrdev-test/v334-ae/start.sh > ~/vrdev-test/v334-ae/driver.out 2>&1 &
set -uo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
mkdir -p "$C/state" "$C/logs" "$RESULTS"
LOG="$C/run.log"
note() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG"; }

# stage <name> <memory watchdog 0|1> <command...>
# Runs once (a done marker skips it on a restart). Resources are logged every minute. The
# disk guard stops a stage below 3 GB free, and the memory watchdog (as in the v3.3.1 rerun)
# below 2 GB available. A failed stage is recorded and the driver goes on.
stage() {
  local name="$1" watch="$2"; shift 2
  if [ -e "$C/state/done.$name" ]; then note "$name already done"; return 0; fi
  docker ps -q | sort > "$C/state/containers_before.$name"
  note "$name start"
  local t0=$SECONDS pid rc reason=""
  # A new session, so a guard can stop the stage and everything it started.
  setsid bash "$C/run_v334_whole.sh" __run "$@" >> "$C/logs/$name.log" 2>&1 & pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    local mem disk
    mem=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
    disk=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
    echo "$(date -u +%FT%TZ) $mem $disk" >> "$C/logs/resources.$name.tsv"
    if (( disk < 3 )); then reason="disk guard: ${disk} GB free"
    elif [ "$watch" = 1 ] && (( mem < 2000000 )); then reason="memory watchdog: MemAvailable ${mem} kB"; fi
    if [ -n "$reason" ]; then
      note "$name $reason, stopping"
      kill -- -"$pid" 2>/dev/null
      comm -13 "$C/state/containers_before.$name" <(docker ps -q | sort) | xargs -r docker kill > /dev/null
      break
    fi
    sleep 60
  done
  wait "$pid"; rc=$?
  if [ "$rc" = 0 ] && [ -z "$reason" ]; then
    touch "$C/state/done.$name"; note "$name done after $((SECONDS - t0)) s"
  else
    note "$name FAILED (exit $rc) after $((SECONDS - t0)) s; see logs/$name.log"
  fi
  return 0
}
done_() { [ -e "$C/state/done.$1" ]; }

protected_unchanged() { python3 "$C/inventory.py" check "$PROTECTED" "$C/baseline/protected-inventory.tsv"; }

# ---- E: the mutation harness, four cells in parallel, from the v3.3.4 release -----------------
groupE() {
  local R="$RESULTS/groupE"; mkdir -p "$R"
  cell() {  # cell <name> <profile> <engine> <port>
    docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --memory 6g \
      -e VCF_RDFIZER_MUTATION_SHACL="$2" -e VCF_RDFIZER_MUTATION_SHACL_ENGINE="$3" \
      -e VCF_RDFIZER_MUTATION_QLEVER_PORT="$4" -e VCF_RDFIZER_MUTATION_REPORT=/out/$1.json \
      -v "$TOOLDIR:/src:ro" -v "$R:/out" -w /src --entrypoint /usr/bin/time "$IMAGE" \
      -v -o /out/$1.time /opt/pycottas-venv/bin/python -m unittest test.test_validation_mutation_unit \
      > "$R/$1.log" 2>&1
    local rc=$?; echo "$(date -u +%FT%TZ) $1 exit $rc" >> "$R/run.log"; return $rc
  }
  cell none "" "" 7101 & local a=$!
  cell core core pyshacl 7102 & local b=$!
  cell full_pyshacl full pyshacl 7103 & local c=$!
  cell full_qlever full qlever 7104 & local d=$!
  local rc=0; for p in $a $b $c $d; do wait "$p" || rc=1; done
  return $rc
}

# ---- C: consumer WGS validation, as reported, with the release -----------------------------------
consumer_wgs() {
  python3 "$TOOL" --mode full --input "$DATA/derived/NG131FQA1I_first250000.vcf.gz" \
    --sample-representation expanded --rdf-storage-mode space-optimized --rdf-compression gzip \
    --representations none --validate --validation-engine qlever --image "$IMAGE" --no-build \
    --out "$RESULTS/consumer_wgs__NG131FQA1I__first250000/out"
}

# ---- D: the reported graphs, queried with the release's runner (QLever cells only) ---------------
scale_retrieval() {
  cd "$SCALE_HARNESS/benchmarks" &&
    export VCF_RDFIZER="$TOOL" PYTHON=python3 BM_IMAGE_VERSION="$IMAGE_VERSION" BM_RESULTS="$SCALE_OUT" \
      BM_SCALE_STORE="$SCALE_STORE" BM_VCF_DATA="$DATA" BM_DERIVED="$DATA/derived" &&
    BM_SCALE_CELLS="qlever:nt.gz qlever:hdt qlever:cottas" BM_REPS=3 bash 16_scale_retrieval.sh whole &&
    BM_SCALE_CELLS="qlever:nt.gz" BM_REPS=3 bash 16_scale_retrieval.sh r1000000
}

# ---- D: the native Comunica cells, as the v3.3.2 rerun ran them -----------------------------------
# 1,000,000 HG005 records, Comunica-HDT and Comunica-COTTAS, the 13 core queries, 1 replicate,
# a 24 GB Node heap. The runner restarts the endpoint after a timeout or crash (since v3.3.2).
comunica_native() {
  cd "$SCALE_HARNESS/benchmarks" &&
    export VCF_RDFIZER="$TOOL" PYTHON=python3 BM_IMAGE_VERSION="$IMAGE_VERSION" BM_RESULTS="$NATIVE_OUT" \
      BM_SCALE_STORE="$SCALE_STORE" BM_VCF_DATA="$DATA" BM_DERIVED="$DATA/derived" &&
    sha256sum "$SCALE_STORE"/r1000000/HG005_GRCh38_r1000000/HG005_GRCh38_r1000000.{hdt,cottas} \
      > "$C/state/native-inputs.sha256" &&
    BM_SCALE_CELLS="hdt:hdt cottas:cottas" BM_REPS=1 BM_SCALE_NODE_HEAP_MB=24576 \
      bash 16_scale_retrieval.sh r1000000
}

# ---- the release conversion check, as in the v3.3.1 rerun -----------------------------------------
bridge() {
  local out="$RESULTS/bridge" n
  mkdir -p "$out" "$C/tmp"
  python3 "$TOOL" --mode full --input "$DATA/derived/HG005_GRCh38_r100000.vcf.gz" \
    --sample-representation expanded --rdf-storage-mode space-optimized --representations none \
    --rdf-compression gzip --artifact-compression none --spark-partitions 8 --image "$IMAGE" --no-build \
    --out "$out/out" || return 1
  local new="$out/out/HG005_GRCh38_r100000/HG005_GRCh38_r100000.nt.gz"
  local sha; sha=$(zcat "$new" | LC_ALL=C sort -S 4G -T "$C/tmp" | tee >(wc -l > "$C/tmp/n334") | sha256sum | cut -c1-64)
  sleep 1; n=$(cat "$C/tmp/n334")
  { echo "v3.3.4  $sha lines=$n"; echo "v3.1.0  $BRIDGE_SHA lines=17098746 (vcf-bench-2, recorded by the v3.3.1 rerun)"; } > "$out/sorted_triples.sha256"
  [ "$sha" = "$BRIDGE_SHA" ]
}

# ---- E: the full profile's SPARQL constraints on the complete HG005 graph (v3.1.0 conversion) -----------------------
complete_shacl() {
  local G="$SCALE_STORE/whole/HG005_GRCh38" R="$RESULTS/complete_shacl" W="$C/work/complete_shacl"
  mkdir -p "$R" "$W"
  { date -u +%FT%TZ; df -h / | tail -1; free -g | sed -n 2p; sha256sum "$G/HG005_GRCh38.nt.gz"; } > "$R/preflight.txt"
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --memory 29g --memory-swap 29g \
    -v "$C/complete_sparql.py:/run/complete_sparql.py:ro" -v "$TOOLDIR:/src:ro" -v "$G:/graph:ro" \
    -v "$R:/out" -v "$W:/work" --entrypoint /usr/bin/time "$IMAGE" -v -o /out/run.time \
    /opt/pycottas-venv/bin/python /run/complete_sparql.py /src /graph/HG005_GRCh38.nt.gz /out /work 20 \
    > "$R/run.log" 2>&1
  local rc=$?
  du -sh "$W" >> "$R/run.log" 2>&1; rm -rf "$W"
  return $rc
}

# ---- A and B: the core benchmark -----------------------------------------------------------------
core_env() {
  export PATH="$VENV/bin:$PATH" BM_IMAGE_VERSION="$IMAGE_VERSION" BM_CORPUS_WHOLE=HG005_GRCh38.vcf.gz \
    BM_VCF_DATA="$DATA" BM_DERIVED="$DATA/derived"
}
core_family() {  # core_family <NN>: the September profile, one family, then its bulky files pruned
  cd "$CORE_HARNESS" && core_env && export BM_RESULTS="$CORE_OUT" || return 1
  ./benchmarks/run_all.sh biomedsem "$1"
  local rc=$? dir
  for dir in "$CORE_OUT"/"$1"_*; do
    [ -d "$dir" ] && python3 "$C/prune.py" "$dir" "$C/excluded-files.tsv"
  done
  return $rc
}

# ---- provenance: what ran, for the archive ---------------------------------------------------------
provenance() {
  C="$C" TOOLDIR="$TOOLDIR" IMAGE="$IMAGE" CORE="$CORE_HARNESS" SCALE="$SCALE_HARNESS" python3 - <<'PY'
import datetime, json, os, socket, subprocess
def sh(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
git = lambda r, *a: sh("git", "-C", r, *a)
image = os.environ["IMAGE"]
rec = {
    "recorded_at": datetime.datetime.now().astimezone().isoformat(),
    "host": socket.gethostname(),
    "tool_repo": {"head": git(os.environ["TOOLDIR"], "rev-parse", "HEAD"),
                  "describe": git(os.environ["TOOLDIR"], "describe", "--tags"),
                  "dirty": git(os.environ["TOOLDIR"], "status", "--porcelain")},
    "harness_core": {"head": git(os.environ["CORE"], "rev-parse", "HEAD"),
                     "dirty": git(os.environ["CORE"], "status", "--porcelain", "--untracked-files=no")},
    "harness_scale": {"head": git(os.environ["SCALE"], "rev-parse", "HEAD"),
                      "dirty": git(os.environ["SCALE"], "status", "--porcelain", "--untracked-files=no")},
    "image": {"tag": image, "id": sh("docker", "image", "inspect", image, "--format", "{{.Id}}"),
              "repo_digests": sh("docker", "image", "inspect", image, "--format", "{{json .RepoDigests}}"),
              "created": sh("docker", "image", "inspect", image, "--format", "{{.Created}}")},
    "platform": {"kernel": sh("uname", "-r"), "os": sh("bash", "-c", ". /etc/os-release; echo $PRETTY_NAME"),
                 "docker": sh("docker", "--version"), "python": sh("python3", "--version"),
                 "cpu_model": sh("bash", "-c", "grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-").strip(),
                 "cpu_count": os.cpu_count(),
                 "mem_total_kb": sh("bash", "-c", "grep MemTotal /proc/meminfo | awk '{print $2}'")},
}
path = os.path.join(os.environ["C"], "provenance.json")
json.dump(rec, open(path, "w"), indent=2, sort_keys=True)
print("wrote", path)
PY
}

# stage() runs each step as `run_v334_whole.sh __run <function>`.


NEED_GIB=112
WHOLE_OUT="$C/scale_outputs_whole"

scale_whole() {
  cd "$SCALE_HARNESS/benchmarks" &&
    export VCF_RDFIZER="$TOOL" PYTHON=python3 BM_IMAGE_VERSION="$IMAGE_VERSION" BM_RESULTS="$WHOLE_OUT" \
      BM_SCALE_STORE="$SCALE_STORE" BM_VCF_DATA="$DATA" BM_DERIVED="$DATA/derived" &&
    BM_SCALE_SKIP_DISK_CHECK=1 BM_SCALE_CELLS="qlever:nt.gz qlever:hdt qlever:cottas" BM_REPS=3 \
      bash 16_scale_retrieval.sh whole
}

if [ "${1:-}" = __run ]; then shift; "$@"; exit $?; fi

until [ -e "$C/state/FINISHED" ]; do sleep 300; done
note "=== v3.3.4 complete-graph QLever cells on $(hostname)"
free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
got=$(docker image inspect "$IMAGE" --format '{{join .RepoDigests " "}}')
if (( free < NEED_GIB )); then note "only ${free} GiB free, ${NEED_GIB} needed; nothing started"; exit 1; fi
case "$got" in *"$DIGEST"*) ;; *) note "image $IMAGE is not $DIGEST ($got); nothing started"; exit 1;; esac
if [ -n "$(docker ps -q)" ]; then note "another container is running; nothing started"; exit 1; fi
note "${free} GiB free, image $DIGEST"
stage scale_whole 1 scale_whole
[ -d "$WHOLE_OUT" ] && python3 "$C/prune.py" "$WHOLE_OUT" "$C/excluded-files.tsv" | tee -a "$LOG"
stage protected_after_whole 0 protected_unchanged
note "=== whole finished"
touch "$C/state/WHOLE_FINISHED"

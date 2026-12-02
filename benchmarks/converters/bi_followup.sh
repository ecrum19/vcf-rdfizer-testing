#!/usr/bin/env bash
# BioInterchange follow-up to experiment 18 (reviewer 2, revised manuscript).
#
#   benchmarks/converters/bi_followup.sh <HG005_GRCh38_r100000.vcf[.gz]> <out-dir>
#
# 1. The HG005 header: the header and the first record of experiment 18's HG005 input are
#    converted (without a record BioInterchange writes no header document), and every line of
#    the output that is not valid JSON is reported, with its context, in header/invalid.txt.
# 2. Three VCFs with missing values go through experiment 18's four steps for BioInterchange
#    (convert, JSON-LD to N-Triples, riot, compare Q1-Q8 with the source-derived oracle):
#      awkward_half_and_haploid_calls  benchmarks/fixtures, the core benchmark's difficult input
#      awkward_missing_values          benchmarks/fixtures, the core benchmark's difficult input
#      bi_partly_missing_genotypes     benchmarks/converters/fixtures, five records, two samples
#    Each fixture's results are in fixtures/<name>/, its comparison in compare/comparison.csv.
#
# Uses the images experiment 18 builds (run.sh, compose.yaml) and the pins in pins.env. Override
# with BI_IMAGE, RIOT_IMAGE and VCFRDFIZER_IMAGE. Every container runs as the calling user with
# --network none. <out-dir> must be new or empty. steps.tsv records each step's exit status; a
# failing step is recorded, not fatal, because a converter failure is a result.
set -uo pipefail
CONV="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPO="$(cd -- "$CONV/../.." && pwd -P)"
[ $# -eq 2 ] || { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
HG005="$(cd -- "$(dirname -- "$1")" && pwd -P)/$(basename -- "$1")"
[ -f "$HG005" ] || { echo "no such file: $1" >&2; exit 2; }
mkdir -p "$2"
OUT="$(cd -- "$2" && pwd -P)"
[ -z "$(ls -A "$OUT")" ] || { echo "$OUT is not empty" >&2; exit 2; }

# shellcheck source=pins.env
source "$CONV/pins.env"
BI_IMAGE="${BI_IMAGE:-vcf-conv/biointerchange:$CONV_BI_COMMIT}"
RIOT_IMAGE="${RIOT_IMAGE:-vcf-conv/riot:$CONV_JENA_VERSION}"
VCFRDFIZER_IMAGE="${VCFRDFIZER_IMAGE:-$CONV_VCFRDFIZER_IMAGE}"
run() { docker run --rm --user "$(id -u):$(id -g)" --network none \
          -v "$REPO:$REPO:ro" -v "$OUT:$OUT" -e HOME=/tmp "$@"; }
step() {  # step <name> <step> <command...>: run, log, record the exit status
  local name="$1" what="$2"; shift 2
  "$@"; local rc=$?
  printf '%s\t%s\t%s\n' "$name" "$what" "$rc" >> "$OUT/steps.tsv"
  echo "$name $what exit $rc"
  return 0
}

{
  echo "started $(date -u +%FT%TZ) on $(hostname)"
  if head="$(git -C "$REPO" rev-parse HEAD 2>/dev/null)"; then
    echo "harness $head$(git -C "$REPO" diff --quiet HEAD -- benchmarks || echo ' (benchmarks/ modified)')"
  else
    echo "harness: not a git checkout (CONV_REPO_COMMIT=${CONV_REPO_COMMIT:-unset}); the file hashes below identify it"
  fi
  echo "harness files (sha256):"
  (cd "$REPO" && sha256sum benchmarks/converters/{bi_followup.sh,bi_jsonld_to_nquads.py,riot_normalise.sh,compare_converters.py,pins.env} \
     benchmarks/converters/queries/biointerchange/*.rq benchmarks/fixtures/awkward_{half_and_haploid_calls,missing_values}.vcf \
     benchmarks/converters/fixtures/bi_partly_missing_genotypes.vcf | sed 's/^/  /')
  echo "input $(sha256sum "$HG005")"
  for i in "$BI_IMAGE" "$RIOT_IMAGE" "$VCFRDFIZER_IMAGE"; do
    echo "image $i $(docker image inspect "$i" --format '{{.Id}}' 2>/dev/null || echo MISSING)"
  done
} > "$OUT/environment.txt"
printf 'fixture\tstep\texit\n' > "$OUT/steps.tsv"

# 1. The HG005 header, plus the first record so that the header document is written.
H="$OUT/header"; mkdir -p "$H"
gzip -cdf "$HG005" | awk '/^#/ { print; next } { print; exit }' > "$H/input.vcf"
step header convert run --entrypoint biointerchange "$BI_IMAGE" -o "$H/graph.ldj" "$H/input.vcf" \
  > "$H/convert.log" 2>&1
python3 -I - "$H/graph.ldj" > "$H/invalid.txt" <<'PY'
import json, sys
bad = 0
for n, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    try:
        json.loads(line)
    except ValueError as e:
        bad += 1
        print(f"line {n}: {e}")
        print("context:", repr(line[max(0, e.pos - 200):e.pos + 80]))
print(f"{bad} invalid line(s)")
PY

# 2. The fixtures, through experiment 18's four steps.
for vcf in "$REPO/benchmarks/fixtures/awkward_half_and_haploid_calls.vcf" \
           "$REPO/benchmarks/fixtures/awkward_missing_values.vcf" \
           "$CONV/fixtures/bi_partly_missing_genotypes.vcf"; do
  f="$(basename "$vcf" .vcf)"; d="$OUT/fixtures/$f"; mkdir -p "$d"
  cp "$vcf" "$d/input.vcf"
  step "$f" convert run --entrypoint biointerchange "$BI_IMAGE" -o "$d/graph.ldj" "$d/input.vcf" \
    > "$d/convert.log" 2>&1
  step "$f" jsonld run --entrypoint python3 "$BI_IMAGE" -I "$CONV/bi_jsonld_to_nquads.py" \
    /opt/biointerchange/vcf-f1.json "$d/graph.ldj" "$d/graph.nt" > "$d/jsonld.log" 2>&1
  step "$f" riot run --entrypoint sh "$RIOT_IMAGE" "$CONV/riot_normalise.sh" ntriples \
    "$d/graph.nt" "$d/norm.nt" "$d/riot-warnings.log.gz" > "$d/riot.log" 2>&1
  step "$f" compare run --entrypoint /opt/pycottas-venv/bin/python "$VCFRDFIZER_IMAGE" \
    "$CONV/compare_converters.py" --tool biointerchange --vcf "$d/input.vcf" --graph "$d/norm.nt" \
    --queries "$CONV/queries/biointerchange" --out "$d/compare" --scratch "$d/scratch" > "$d/compare.log" 2>&1
  rm -rf "$d/scratch"
done
echo "finished $(date -u +%FT%TZ)" >> "$OUT/environment.txt"
echo BI-FOLLOWUP-DONE

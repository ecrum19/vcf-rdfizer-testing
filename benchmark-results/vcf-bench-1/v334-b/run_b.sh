#!/usr/bin/env bash
# Group B with VCF-RDFizer v3.3.4 on this host: decode each HDT/COTTAS artifact the core
# benchmark recorded here, from a copy, with the release's validator. Writes only under
# ~/vrdev-test/v334-b. ~/vcf-rdfizer-testing is read only (inventoried before and after).
#   nohup setsid bash ~/vrdev-test/v334-b/run_b.sh > ~/vrdev-test/v334-b/driver.out 2>&1 &
set -uo pipefail
C="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
IMAGE=ecrum19/vcf-rdfizer:3.3.4
# sha256 of the two fixed preflight queries (VCF-RDFizer #39): proof the image is v3.3.4
FIXED_RQ_SHA="ff7a5237ec3e2fb2e1291178449e418cc4d37f2f8405418ad22f40107729ea74 a927a2ef981428fdb5574c3c4efe42e30f0e3c400af378b41bdb0abde1377a23"
RQ=/opt/vcf-rdfizer/validation/queries/common
PROTECTED="$HOME/vcf-rdfizer-testing/benchmarks_outputs"
note() { echo "$(date -u +%FT%TZ) $*" | tee -a "$C/run.log"; }
note "=== group B decode, $(hostname)"
# Waits (polling every 5 minutes) until the published image pulls and carries the fix.
image_ready() {
  docker pull -q "$IMAGE" > /dev/null 2>&1 || return 1
  [ "$(docker run --rm --entrypoint sh "$IMAGE" -c \
    "sha256sum $RQ/preflight_missing_token_conformance.rq $RQ/preflight_missing_token_conformance_count.rq" \
    | cut -c1-64 | tr '\n' ' ' | sed 's/ $//')" = "$FIXED_RQ_SHA" ]
}
note "waiting for $IMAGE"
until image_ready; do sleep 300; done
DIGEST=$(docker image inspect "$IMAGE" --format '{{index .RepoDigests 0}}' | sed 's/.*@//')
echo "$DIGEST" > "$C/image.digest"
note "image $IMAGE $DIGEST"
python3 "$C/inventory.py" snapshot "$PROTECTED" "$C/protected-inventory.tsv" | tee -a "$C/run.log"
python3 "$C/plan_b.py" > "$C/plan.json"
python3 "$C/decode_b.py" "$C/plan.json" "$C" "$IMAGE" >> "$C/run.log" 2>&1
note "decode exit $?"
python3 "$C/inventory.py" check "$PROTECTED" "$C/protected-inventory.tsv" | tee -a "$C/run.log"
note "=== finished"

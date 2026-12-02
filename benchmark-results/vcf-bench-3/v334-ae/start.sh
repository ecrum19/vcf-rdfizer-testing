#!/usr/bin/env bash
# Wait for the published VCF-RDFizer v3.3.4, pin it, then run the A-E driver.
#   nohup setsid bash ~/vrdev-test/v334-ae/start.sh > ~/vrdev-test/v334-ae/driver.out 2>&1 &
# 1. Polls GitHub every 5 minutes until tag v3.3.4 exists, then clones it into VCF-RDFizer/.
# 2. Polls Docker Hub until ecrum19/vcf-rdfizer:3.3.4 pulls and carries the two fixed
#    preflight queries (a tag is not a digest), then pins the digest in release.env.
# 3. Snapshots the protected tree (~/vcf-rdfizer-testing) as the baseline, then runs
#    run_v334_ae.sh, whose preflight re-checks all of this before any stage starts.
set -uo pipefail
C="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "$C/env.sh"
mkdir -p "$C/state" "$C/baseline"
note() { echo "$(date -u +%FT%TZ) $*" | tee -a "$C/run.log"; }
REPO=https://github.com/ecrum19/VCF-RDFizer
RQ=/opt/vcf-rdfizer/validation/queries/common

note "=== waiting for VCF-RDFizer v3.3.4"
until git ls-remote --exit-code --tags "$REPO" refs/tags/v3.3.4 > /dev/null 2>&1; do sleep 300; done
if [ ! -d "$TOOLDIR/.git" ]; then
  git clone -q "$REPO" "$TOOLDIR" && git -C "$TOOLDIR" -c advice.detachedHead=false checkout -q v3.3.4 \
    || { note "clone of v3.3.4 failed"; exit 1; }
fi
grep -q '^version = "3.3.4"$' "$TOOLDIR/pyproject.toml" || { note "the tag is not version 3.3.4"; exit 1; }
commit=$(git -C "$TOOLDIR" rev-parse HEAD)
note "tag v3.3.4 at $commit"

image_ready() {
  docker pull -q "$IMAGE" > /dev/null 2>&1 || return 1
  local got
  got=$(docker run --rm --entrypoint sh "$IMAGE" -c \
    "sha256sum $RQ/preflight_missing_token_conformance.rq $RQ/preflight_missing_token_conformance_count.rq" \
    | cut -c1-64 | tr '\n' ' ' | sed 's/ $//')
  [ "$got" = "$FIXED_RQ_SHA" ]
}
until image_ready; do sleep 300; done
digest=$(docker image inspect "$IMAGE" --format '{{index .RepoDigests 0}}' | sed 's/.*@//')
printf 'DIGEST=%s\nTOOL_COMMIT=%s\n' "$digest" "$commit" > "$C/release.env"
note "image $IMAGE $digest, with the fixed preflight queries"

python3 "$C/inventory.py" snapshot "$PROTECTED" "$C/baseline/protected-inventory.tsv" | tee -a "$C/run.log"
exec bash "$C/run_v334_ae.sh"

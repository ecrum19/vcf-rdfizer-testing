#!/usr/bin/env bash
# Read-only readiness checks for the v3.3.3 A-E rerun. Exits non-zero if any fails.
set -uo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/env.sh"
export GIT_OPTIONAL_LOCKS=0
fail=0
check() {
  if eval "$2" >/dev/null 2>&1; then printf 'PASS  %s\n' "$1"
  else printf 'FAIL  %s%s\n' "$1" "${3:+ ($3)}"; fail=1; fi
}
echo "== $(hostname), $(date -u +%FT%TZ)"
check "tool is the v3.3.3 tag" '[ "$(git -C "$TOOLDIR" describe --tags --exact-match)" = v3.3.3 ] && git -C "$TOOLDIR" rev-parse HEAD | grep -q "^$TOOL_COMMIT" && git -C "$TOOLDIR" diff --quiet'
check "core harness is at 75828db" '[ "$(git -C "$CORE_HARNESS" rev-parse HEAD)" = "$CORE_HARNESS_COMMIT" ]'
check "scale harness is at 6f2239ff" '[ "$(git -C "$SCALE_HARNESS" rev-parse HEAD)" = "$SCALE_HARNESS_COMMIT" ]'
check "image $IMAGE has the v3.3.3 digest" 'docker image inspect "$IMAGE" --format "{{join .RepoDigests \" \"}}" | grep -q "$DIGEST"'
check "venv has pyshacl 0.30.1 and rdflib" '[ "$("$VENV/bin/python" -c "import pyshacl, rdflib; print(pyshacl.__version__)")" = 0.30.1 ]'
check "every input matches its recorded sha256" '(cd "$DATA" && sha256sum --quiet -c "$C/inputs.sha256")'
for t in test-100.vcf test-1k.vcf test-10k.vcf test-larger.vcf.gz test-larger-multisample.vcf.gz; do
  check "test VCF $t is in the tool" '[ -e "$TOOLDIR/test/test_vcf_files/$t" ]'
done
check "the conformant sites-only fixture is staged" \
  '[ "$(sha256sum "$CORE_HARNESS/benchmarks/fixtures/awkward_sites_only.vcf" | cut -d" " -f1)" = "$SITES_ONLY_SHA" ]'
check "the protected tree has a baseline inventory" '[ -s "$C/baseline/protected-inventory.tsv" ]'
check "no other benchmark or container is running" \
  '! pgrep -f "run_all.sh|vcf_rdfizer.py|16_scale|15_scale" && [ -z "$(docker ps -q)" ]'
free_gb="$(df --output=avail -BG / | tail -1 | tr -dc 0-9)"
check "at least 60 GB free" '[ "$free_gb" -ge 60 ] || [ -e "$C/state/started" ]' "${free_gb} GB free"
[ "$fail" = 0 ] && echo "READY" || echo "NOT READY"
exit "$fail"

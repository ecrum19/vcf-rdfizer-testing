#!/usr/bin/env bash
# Group B with VCF-RDFizer v3.3.3 on this host: decode each HDT/COTTAS artifact the core
# benchmark recorded here, from a copy, with the release's validator. Writes only under
# ~/vrdev-test/v333-b. ~/vcf-rdfizer-testing is read only (inventoried before and after).
#   nohup setsid bash ~/vrdev-test/v333-b/run_b.sh > ~/vrdev-test/v333-b/driver.out 2>&1 &
set -uo pipefail
C="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
IMAGE=ecrum19/vcf-rdfizer:3.3.3
DIGEST=sha256:d3b857819ecd2834016e26f383c3bc81185e7c1f0f985db3184f7da61890b558
PROTECTED="$HOME/vcf-rdfizer-testing/benchmarks_outputs"
note() { echo "$(date -u +%FT%TZ) $*" | tee -a "$C/run.log"; }
note "=== group B decode, $(hostname)"
docker pull -q "$IMAGE" > /dev/null || { note "pull failed"; exit 1; }
docker image inspect "$IMAGE" --format '{{join .RepoDigests " "}}' | grep -q "$DIGEST" || { note "digest mismatch"; exit 1; }
note "image $IMAGE $DIGEST"
[ -s "$C/protected-inventory.tsv" ] || python3 "$C/inventory.py" snapshot "$PROTECTED" "$C/protected-inventory.tsv" | tee -a "$C/run.log"
python3 "$C/plan_b.py" > "$C/plan.json"
python3 "$C/decode_b.py" "$C/plan.json" "$C" "$IMAGE" >> "$C/run.log" 2>&1
note "decode exit $?"
python3 "$C/inventory.py" check "$PROTECTED" "$C/protected-inventory.tsv" | tee -a "$C/run.log"
note "=== finished"

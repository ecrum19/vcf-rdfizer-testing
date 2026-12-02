#!/usr/bin/env bash
# Step 2 check: the branch's validation runner, full shape profile, on HG005 slices.
# pyshacl validates the node-local shapes in record batches; the 40 SPARQL constraints
# run on QLever. The SPARQL query suite runs on QLever too.   bash e2e.sh 3000 12000 100000
set -u
S=~/vrdev-test/rudof-spike; IMG=ecrum19/vcf-rdfizer:3.3.2; SH=/src/vcf_rdfizer_data/shacl
for n in "$@"; do
  out=$S/out/e2e/$n; work=$S/work/$n; rm -rf "$out" "$work"; mkdir -p "$out" "$work"
  df -h ~ | tail -1 >> "$S/out/e2e/driver.log"
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp --memory 26g \
    -v "$S:/spike" -v "$S/branch4:/src:ro" -v "$work:/work" --entrypoint /usr/bin/time "$IMG" \
    -v -o /spike/out/e2e/$n.time /opt/pycottas-venv/bin/python /src/src/validation/validation_runner.py \
    --vcf /spike/slices/HG005_first$n.vcf.gz --rdf /spike/slices/HG005_first$n.nt --rdf-format nt \
    --engine qlever --qlever-memory-gb 12 --representation expanded \
    --shacl-shapes $SH/vcf-core-vocabulary.shacl.ttl,$SH/vcf-core-consistency.shacl.ttl,$SH/vcf-core-vocabulary-sparql.shacl.ttl,$SH/vcf-rdfizer-agreement.shacl.ttl \
    --shacl-ontology /src/vcf_rdfizer_data/ontology/vcf-core-vocabulary.bundle.ttl \
    --shacl-workers 4 --results-dir /spike/out/e2e/$n --dataset-id HG005_first$n --scratch-dir /work \
    > "$out.log" 2>&1
  echo "$(date -u +%FT%TZ) e2e $n exit $?" >> "$S/out/e2e/driver.log"
  rm -rf "$work"
done
echo E2E-DONE >> "$S/out/e2e/driver.log"

#!/usr/bin/env bash
# Group E rerun: VCF-RDFizer's mutation harness on the sorted fixture, in the image,
# four cells: queries alone, + core shapes, + full shapes (pyshacl), + full shapes (QLever).
set -u
S=~/vrdev-test/rudof-spike; IMG=ecrum19/vcf-rdfizer:3.3.2; R=$S/out/groupE; mkdir -p "$R"
run() {  # run <cell> <profile> <engine> <port>
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --memory 6g \
    -e VCF_RDFIZER_MUTATION_SHACL="$2" -e VCF_RDFIZER_MUTATION_SHACL_ENGINE="$3" \
    -e VCF_RDFIZER_MUTATION_QLEVER_PORT="$4" -e VCF_RDFIZER_MUTATION_REPORT=/out/$1.json \
    -v "$S/branch4:/src:ro" -v "$R:/out" -w /src --entrypoint /usr/bin/time "$IMG" \
    -v -o /out/$1.time /opt/pycottas-venv/bin/python -m unittest test.test_validation_mutation_unit \
    > "$R/$1.log" 2>&1
  echo "$(date -u +%FT%TZ) $1 exit $?" >> "$R/driver.log"
}
run none "" "" 7101 &
run core core pyshacl 7102 &
run full_pyshacl full pyshacl 7103 &
run full_qlever full qlever 7104 &
wait
echo GROUPE-DONE >> "$R/driver.log"

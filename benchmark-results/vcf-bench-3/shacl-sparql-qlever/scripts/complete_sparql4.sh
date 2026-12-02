#!/usr/bin/env bash
# Complete HG005 VCF graph (657.4M triples, the large-graph retrieval graph), full profile's
# SPARQL constraints on QLever, with the branch in branch2. Waits for group E to finish.
set -u
S=~/vrdev-test/rudof-spike; IMG=ecrum19/vcf-rdfizer:3.3.2
G=~/vcf-rdfizer-testing/scale_store/whole/HG005_GRCh38
R=$S/out/complete; W=$S/work/complete; mkdir -p "$R" "$W"
{ date -u +%FT%TZ; df -h ~ | tail -1; free -g | sed -n 2p; sha256sum "$G/HG005_GRCh38.nt.gz"; } > "$R/preflight.txt"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 --memory 29g --memory-swap 29g \
  -v "$S:/spike" -v "$S/branch4:/src:ro" -v "$G:/graph:ro" -v "$R:/out" -v "$W:/work" \
  --entrypoint /usr/bin/time "$IMG" -v -o /out/run.time \
  /opt/pycottas-venv/bin/python /spike/complete_sparql.py /src /graph/HG005_GRCh38.nt.gz /out /work 20 \
  > "$R/run.log" 2>&1
echo "$(date -u +%FT%TZ) complete exit $?" >> "$R/driver.log"
du -sh "$W" >> "$R/driver.log" 2>&1; rm -rf "$W"
echo COMPLETE-DONE >> "$R/driver.log"

#!/usr/bin/env bash
# Read-only checks before run_v332_comunica.sh. Prints READY or what is missing.
set -uo pipefail
V="$HOME/vrdev-test/v332-comunica"
STORE="$HOME/vcf-rdfizer-testing/scale_store/r1000000/HG005_GRCh38_r1000000"
ok=1
need() { if eval "$2"; then echo "ok    $1"; else echo "MISS  $1"; ok=0; fi; }

need "harness archive of the v3.3.1 run"  '[[ -s $HOME/vrdev-test/v331/harness-6f2239ff.tar.gz ]]'
need "python venv"                        '[[ -x $HOME/vrdev-test/venv/bin/python || -x $HOME/vrdev-test/layered/venv/bin/python ]]'
need "1M-record VCF (oracle input)"       '[[ -s $HOME/vcf-rdfizer-testing/vcf_data/derived/HG005_GRCh38_r1000000.vcf.gz ]]'
need "1M-record HDT"                      '[[ -s $STORE/HG005_GRCh38_r1000000.hdt ]]'
need "1M-record HDT index (no write into scale_store)" 'compgen -G "$STORE/HG005_GRCh38_r1000000.hdt.index*" > /dev/null'
need "1M-record COTTAS"                   '[[ -s $STORE/HG005_GRCh38_r1000000.cottas ]]'
need "scale_store manifest for r1000000"  'compgen -G "$HOME/vcf-rdfizer-testing/scale_store/r1000000/*manifest*" > /dev/null || compgen -G "$STORE/*manifest*" > /dev/null'
need "docker reachable"                   'docker info > /dev/null 2>&1'
need "no rerun directory yet"             '[[ ! -e $V/run.log ]]'
need "v3.3.1 run finished (not running)"  'grep -q V331-bench3-DONE $HOME/vrdev-test/v331/run.log'

echo "--- store";   ls -la "$STORE" 2>&1 | sed 's/^/      /'
echo "--- disk";    df -h "$HOME/vrdev-test" | sed 's/^/      /'
echo "--- memory";  free -g | sed 's/^/      /'
echo "--- running containers"; docker ps --format '      {{.Image}}  {{.Status}}  {{.Names}}' 2>&1
echo "--- other heavy processes"; ps -eo pid,etime,rss,comm --sort=-rss | head -6 | sed 's/^/      /'
echo "--- peak disk use of the v3.3.1 Comunica cells (GB free, min)"
awk '{print $3}' "$HOME/vrdev-test/v331/resources.scale.tsv" 2>/dev/null | sort -n | head -1 | sed 's/^/      /'
(( ok )) && echo READY || echo "NOT READY"

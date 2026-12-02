#!/usr/bin/env bash
# Two BioInterchange reruns for Reviewer 2, with the experiment-18 images and harness (run-e3743590).
# 1. The HG005 header alone: find the unescaped text that makes the header document invalid JSON.
# 2. Difficult-input test VCFs with missing and half calls, through the same four steps and Q5.
set -u
B=~/vrdev-test/conv/rerun-r2; R=~/vrdev-test/conv/run-e3743590/repo; IN=~/vrdev-test/conv/run-e3743590/work/inputs
BI=vcf-conv/biointerchange:49d570125cc6c6c9c8b4a7d2cd39700365258d15; RIOT=vcf-conv/riot:6.2.0
VR=ecrum19/vcf-rdfizer@sha256:3ad71b1a54612142e3be43b24e7e4a38551949cb641f4421bcae9bf051102993
mkdir -p $B/header $B/fixtures
U="--user $(id -u):$(id -g) --network none"
M="-v $R:$R:ro -v $B:$B"

# 1. Header
grep '^#' $IN/HG005_GRCh38_r100000.vcf > $B/header/HG005_header.vcf
docker run --rm $U $M -v $IN:$IN:ro --entrypoint biointerchange $BI -o $B/header/header.ldj $B/header/HG005_header.vcf > $B/header/convert.log 2>&1
echo "header convert exit $?"
python3 - "$B/header/header.ldj" > $B/header/invalid.txt <<'P'
import json, sys
for n, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    try:
        json.loads(line)
    except ValueError as e:
        print(f"line {n}: {e}")
        print("context:", repr(line[max(0, e.pos - 200):e.pos + 80]))
P
cat $B/header/invalid.txt

# 2. Fixtures
for f in awkward_half_and_haploid_calls awkward_missing_values; do
  d=$B/fixtures/$f; mkdir -p $d
  cp $R/benchmarks/fixtures/$f.vcf $d/input.vcf
  docker run --rm $U $M --entrypoint biointerchange $BI -o $d/graph.ldj $d/input.vcf > $d/convert.log 2>&1; echo "$f convert $?"
  docker run --rm $U $M --entrypoint python3 $BI -I $R/benchmarks/converters/bi_jsonld_to_nquads.py /opt/biointerchange/vcf-f1.json $d/graph.ldj $d/graph.nt > $d/jsonld.log 2>&1; echo "$f jsonld $?"
  docker run --rm $U $M --entrypoint sh $RIOT $R/benchmarks/converters/riot_normalise.sh ntriples $d/graph.nt $d/norm.nt $d/riot-warnings.log.gz > $d/riot.log 2>&1; echo "$f riot $?"
  ls $d
  g=$(ls $d/norm.nt* | head -1)
  docker run --rm $U $M -e HOME=/tmp --entrypoint /opt/pycottas-venv/bin/python $VR $R/benchmarks/converters/compare_converters.py \
    --tool biointerchange --vcf $d/input.vcf --graph $g --queries $R/benchmarks/converters/queries/biointerchange \
    --out $d/compare --scratch $d/scratch > $d/compare.log 2>&1; echo "$f compare $?"
  cat $d/compare/comparison.csv 2>/dev/null
done
echo RERUN-DONE

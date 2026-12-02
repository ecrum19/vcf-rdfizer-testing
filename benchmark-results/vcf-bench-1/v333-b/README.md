# RQ1 group B decode check with VCF-RDFizer v3.3.3 (vcf-bench-1)

Run 2026-11-27/28 in `~/vrdev-test/v333-b` on vcf-bench-1.

- Image: `ecrum19/vcf-rdfizer:3.3.3`, digest `sha256:d3b857819ecd2834016e26f383c3bc81185e7c1f0f985db3184f7da61890b558` (tag v3.3.3, commit 566524f).
- `plan_b.py` lists every HDT and COTTAS artifact that the September core benchmark recorded in `stages/compression/*.json` on this host (95 of the 152).
- `decode_b.py` copies each artifact into a scratch directory, records its sha256 and decodes the copy with v3.3.3's `validate_compression.py --source-triples <recorded N-Triples count>`. The original artifacts are never opened for writing.
- `results.jsonl` has one line per check. `pass` means the decoded count equals the recorded source count.
- `protected-inventory.tsv` is the inventory of `~/vcf-rdfizer-testing/benchmarks_outputs` before the run. `run.log` ends with the check after the run (0 added, 0 removed, 0 changed).

Combined with the other host: 152/152 pass (118 HDT, 34 COTTAS).
Known difference: `12_modes_smoke/phaseA_convert/out/test-1k/test-1k.cottas` is 179,107 bytes now against 172,244 recorded in September. It still decodes to the recorded 94,919 triples.

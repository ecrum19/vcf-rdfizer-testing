# RQ1 group B, artifact decoding, with VCF-RDFizer v3.3.4 (vcf-bench-1)

Run 2026-11-30 in `~/vrdev-test/v334-b` on vcf-bench-1.

- Image: `ecrum19/vcf-rdfizer:3.3.4`, digest `sha256:658c840e82fe27d5cf7a75a3f3c292c8fd5daffc8de4b3b461377b4e0cd9c99f` (tag v3.3.4, commit 041f3f5), recorded in `image.digest`.
- `plan_b.py` lists every HDT and COTTAS artifact that the September core benchmark recorded in `stages/compression/*.json` on this host (95 of the 152).
- `decode_b.py` copies each artifact into a scratch directory, records its sha256 and decodes the copy with v3.3.4's `validate_compression.py --source-triples <recorded N-Triples count>`. The original artifacts are never opened for writing.
- `results.jsonl` has one line per check. `pass` means the decoded count equals the recorded source count.
- `protected-inventory.tsv` is the inventory of `~/vcf-rdfizer-testing/benchmarks_outputs` before the run. `run.log` ends with the check after the run (0 added, 0 removed, 0 changed).

Result on this host: 95/95 pass. Combined with the other host: 152/152 pass (118 HDT, 34 COTTAS), as with v3.3.3.
Known difference: `12_modes_smoke/phaseA_convert/out/test-1k/test-1k.cottas` is 179,107 bytes now against 172,244 recorded in September. It still decodes to the recorded 94,919 triples.

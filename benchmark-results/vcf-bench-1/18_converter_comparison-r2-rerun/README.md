# BioInterchange follow-up for Reviewer 2 (vcf-bench-1, 2026-11-25)

Two reruns with experiment 18's own images and harness (`~/vrdev-test/conv/run-e3743590`), run by
`bi_rerun.sh`. Images: `vcf-conv/biointerchange:49d57012…` (BioInterchange 2.0.5),
`vcf-conv/riot:6.2.0`, and `ecrum19/vcf-rdfizer@sha256:3ad71b1a…2993` (v3.3.1) for the comparison.
Every step ran with `--network none`, as in the experiment.

## Why the HG005 header document is invalid JSON

`hg005-header-invalid.json` is the failing part of line 2 of the archived experiment output
(`convert__biointerchange__HG005_GRCh38_r100000__r1/out/graph.ldj` on vcf-bench-1). The text is
the first `##CL` header line, a `vcffilter` command whose JavaScript argument contains `\"`.
BioInterchange escaped the backslash but not the quotation mark, so the mark ends the JSON
string at column 325. `header/` converts the header alone: with no records, BioInterchange writes
only its summary document, so the header document is not written and nothing fails.

## Missing genotypes and values

Neither experiment input has a missing genotype, so `fixtures/` runs the same four steps
(convert, JSON-LD to N-Triples, `riot`, compare) on:

| Input | Result |
| --- | --- |
| `awkward_half_and_haploid_calls` (difficult-input test VCF) | Q5 MISMATCH: `./1`, `.` and `./.` have no genotype and lose DP. The other seven questions pass |
| `awkward_missing_values` (difficult-input test VCF) | Segmentation fault (exit 139) on record 1, which has missing QUAL, FILTER and INFO. No output, every question fails |
| `extra` (five records, two samples, written for this test) | `0/.` becomes `AA` (homozygous reference), `1/.` becomes `BA`, `.|1` becomes `AB`, `./.` loses its genotype and DP. `INFO DP=.` is written as `"depth":.`, which is not JSON |

VCF-RDFizer passes both difficult-input test VCFs in the core benchmark (supplement, Table S6).

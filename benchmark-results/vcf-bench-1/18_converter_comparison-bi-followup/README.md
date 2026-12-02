# BioInterchange follow-up, scripted (vcf-bench-1, 2026-12-01)

This is the archived run of [`benchmarks/converters/bi_followup.sh`](../../../benchmarks/converters/bi_followup.sh).
It replaces the hand-run [`18_converter_comparison-r2-rerun`](https://github.com/ecrum19/vcf-rdfizer-testing/tree/legacy/benchmark-results/vcf-bench-1/18_converter_comparison-r2-rerun) (2026-11-25, on the legacy branch) with a script that takes its paths as arguments.
It also adds the five-record VCF, which the earlier run converted but never compared.
The two difficult-input VCFs give the same results as before.

```
benchmarks/converters/bi_followup.sh <HG005_GRCh38_r100000.vcf> <out-dir>
```

| | |
| --- | --- |
| Harness | This repository's `benchmarks/converters` and `benchmarks/fixtures`, copied to vcf-bench-1 before `bi_followup.sh` was committed. `environment.txt` lists the SHA-256 of every file used, including the script itself. The experiment-18 files it uses (`bi_jsonld_to_nquads.py`, `riot_normalise.sh`, `compare_converters.py`, the BioInterchange queries and the two difficult-input VCFs) are unchanged since experiment 18's harness commit `e3743590`. |
| Images | The experiment-18 images. Their IDs in `environment.txt` match [`18_converter_comparison/environment/images.tsv`](../18_converter_comparison/environment/images.tsv): BioInterchange 2.0.5 `9055de9f…`, riot 6.2.0 `28cf101e…`, VCF-RDFizer v3.3.1 `3ad71b1a…` (used only for the comparison step) |
| HG005 input | experiment 18's `HG005_GRCh38_r100000.vcf`, sha256 `773eb0eb…`, as in [`inputs.sha256`](../18_converter_comparison/environment/inputs.sha256) |
| Isolation | Every container ran as the calling user with `--network none` |
| Status | `steps.tsv` gives each step's exit status. All steps exited 0 except the conversion of `awkward_missing_values` (139, a segmentation fault) |

## Results

| Input | Q1–Q8 matching the oracle | What differs |
| --- | --- | --- |
| HG005 header + first record (`header/`) | not compared | Line 2, the header document, is not valid JSON (`header/invalid.txt`). The first `##CL` line records a `vcffilter` command with `\"` inside it. BioInterchange escapes the backslash but not the quotation mark, so the string ends at column 325. In experiment 18 this lost Q7 and Q8 on HG005. Without a record, BioInterchange writes no header document, which is why the script converts the first record too. |
| `awkward_half_and_haploid_calls` (core benchmark difficult-input VCF) | 7/8 | Q5: the three calls with a missing allele (`./1`, `.`, `./.`) have no genotype and lose their DP |
| `awkward_missing_values` (core benchmark difficult-input VCF) | 0/8 | Segmentation fault (exit 139) on record 1, which has missing QUAL, FILTER and INFO. Nothing is written. |
| `bi_partly_missing_genotypes` (five records, two samples, [`benchmarks/converters/fixtures`](../../../benchmarks/converters/fixtures/bi_partly_missing_genotypes.vcf)) | 2/8 (Q7, Q8) | Record 5's document is invalid JSON (`INFO DP=.` is written as `"depth":.`), so record 5 is lost (`graph.nt.invalid.json`). That moves Q1–Q4 and Q6. In Q5, S1's `0/.` becomes HOM_REF and `1/.` and `.\|1` become HET, against MISSING in the oracle. S2's `./.` calls have no genotype (NO_GT_FIELD). |

VCF-RDFizer converts and validates both difficult-input VCFs in the core benchmark (v3.1.0, `benchmarks_outputs/09_awkward_inputs/`), with all 13 questions matching the oracle.

## Files

- `environment.txt`: host, harness file hashes, input hash, image IDs, start and end
- `steps.tsv`: exit status per step
- `header/`: the converted header and the invalid-JSON report
- `fixtures/<name>/` per VCF:
  - `input.vcf`
  - `graph.ldj`: BioInterchange's JSON-LD
  - `graph.nt.invalid.json`: lines that could not be read
  - `compare/`: `comparison.csv`, `comparison.json`, rendered queries, raw QLever answers
  - the four step logs

`graph.nt` and `norm.nt` are not tracked, because the repository ignores `*.nt`. `bi_followup.sh` regenerates them from `graph.ldj`.

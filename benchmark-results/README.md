# Benchmark results

The run records behind every number in the BioMedSem 2026 manuscript and its
supplement, from the three benchmark hosts. A run record is everything a run
writes except the data it generates:
- its command, tool commit and image digest;
- its exit status, timings and resource samples;
- its logs, comparisons and validation reports.

These records are archived on Zenodo with the rest of the repository:
[doi:10.5281/zenodo.23301185](https://doi.org/10.5281/zenodo.23301185) (all versions);
v1.0.0, the version the manuscript reports, is
[doi:10.5281/zenodo.23301186](https://doi.org/10.5281/zenodo.23301186).

**Only the runs whose results the manuscript reports are here.** Pre-release,
superseded, stalled and failed runs are on the repository's
[`legacy` branch](https://github.com/ecrum19/vcf-rdfizer-testing/tree/legacy/benchmark-results),
at the same paths. That includes those the supplement cites as evidence of the defects the reported
runs corrected. Its README says what each one is and which statement cites it.

The generated RDF and the input VCFs are not here either; see [What is not here](#what-is-not-here).

## Where each reported result comes from

Figure and table numbers are the manuscript's (main text) and the supplement's
(prefix S). [`benchmarks/README.md`](../benchmarks/README.md) describes the
script behind each.

| Manuscript result | Release | Records |
| --- | --- | --- |
| Core benchmark: fidelity and validation, record and sample scaling, storage, corpus breadth, configuration coverage, query cost (Figures 4, 7, S5–S8; Tables S6, S12, S14–S15) | v3.1.0 | `vcf-bench-1/benchmarks_outputs/`, `vcf-bench-2/benchmarks_outputs/`; integrated in `summary.json` |
| Default-profile mutation rerun (Figure 4b) | v3.1.0 | `vcf-bench-2/review-runs/` ([README](vcf-bench-2/review-runs/README.md)) |
| Minimal RDF setup and the repeated-question crossover (Figure 7a) | v3.1.0 | `vcf-bench-2/nt-only/` ([README](vcf-bench-2/nt-only/README.md)) |
| Consumer WGS validation run (Figure 4a; Section S4.2) | v3.3.1 | `vcf-bench-2/v331-rerun/results/consumer_wgs__NG131FQA1I__first250000/` |
| Linked workflow, Scenarios 1–2, with the MyVariant.info tier (Figures 5, S3–S4; Tables S7–S11) | v3.3.1 | `vcf-bench-1/v331-rerun/results/17_use_case_acmg/`, `…__cohort/` ([README](vcf-bench-1/v331-rerun/README.md)) |
| Linked workflow, Scenarios 3–4 (Figures 5, S3–S4; Tables S7–S11) | v3.3.1 | `vcf-bench-2/v331-rerun/results/17_use_case_acmg__wgs/`, `…__layered/` ([README](vcf-bench-2/v331-rerun/README.md)) |
| Regional retrieval (Figures 7c, S9a–b; Table S18) | v3.3.1 | `vcf-bench-1/v331-rerun/results/14_regional_access/` |
| Large-graph retrieval (Figure 4a; Table S17) | v3.3.1 on v3.1.0 graphs | `vcf-bench-3/v331-rerun/results/16_scale_retrieval/`; the graphs' builds in `vcf-bench-3/benchmarks_outputs/15_scale_prepare/` and their manifests in `vcf-bench-3/scale-store-manifests/` ([README](vcf-bench-3/README.md)) |
| Large-graph retrieval, native Comunica-HDT and Comunica-COTTAS on one million records (revised manuscript; Table S17) | v3.3.2 on v3.1.0 graphs | `vcf-bench-3/v332-comunica/results/16_scale_retrieval/` ([README](vcf-bench-3/v332-comunica/README.md)) |
| RQ1 rerun, groups A, C, D and E (revised manuscript; Figure 4; Tables S5, S9): A's 78 validation runs reconverted and validated, C, D's QLever cells on the v3.1.0 graphs, E's 113 faults and the complete-VCF SHACL check, and the release conversion check | v3.3.3 | `vcf-bench-3/v333-ae/` ([README](vcf-bench-3/v333-ae/README.md)) |
| RQ1 rerun, group B: the 152 recorded HDT and COTTAS artifacts decoded again (revised manuscript; Table S9) | v3.3.3 | `vcf-bench-1/v333-b/`, `vcf-bench-2/v333-b/` ([README](vcf-bench-1/v333-b/README.md)) |
| Release conversion check: both releases write the same graph (Section S6.2) | v3.1.0, v3.3.1 | `vcf-bench-2/v331-rerun/bridge/` |
| Shared-input converter comparison (Figure 6; Section S2; Tables S2–S3) | v3.3.1 | `vcf-bench-1/18_converter_comparison/` ([README](vcf-bench-1/18_converter_comparison/README.md)) |
| Index storage: the bgzipped VCF with its tabix index against the QLever index, for the 100,000-record slice and the complete HG005 VCF (Figure 7b) | v3.3.1 | `vcf-bench-3/19_index_storage/` ([README](vcf-bench-3/19_index_storage/README.md)) |

Images:
- v3.1.0 is `ecrum19/vcf-rdfizer@sha256:1904e96dde12ab2e2e70d8ee1267765c293ab100a8bd1b14d5b009b2bf8e34aa`
  (commit `d3b34d5`).
- v3.3.1 is `ecrum19/vcf-rdfizer@sha256:3ad71b1a54612142e3be43b24e7e4a38551949cb641f4421bcae9bf051102993`
  (commit `b25fb7b`).
- v3.3.2 is `ecrum19/vcf-rdfizer@sha256:9e482afc58559e5753ff98b7749c975541be17ab6ce5e947409728248aa00c96`
  (commit `f1942b3`). It changes only the validation runner.
- v3.3.3 is `ecrum19/vcf-rdfizer@sha256:d3b857819ecd2834016e26f383c3bc81185e7c1f0f985db3184f7da61890b558`
  (commit `566524f`). It changes only SHACL validation. The RQ1 results above that name v3.1.0 or v3.3.1
  are the original runs. The revised manuscript and the results site report the v3.3.3 rerun.

Every v3.3.1 result outside the converter comparison and the index-storage
measurement comes from one rerun of whatever a pre-release build first produced. Each host's `v331-rerun/README.md`
gives that host's jobs and results.

## Layout

```
vcf-bench-1/                       the core benchmark's first host
  benchmarks_outputs/              experiments 00, 01, 04, 07-13 of the v3.1.0 core benchmark
  sites-only-rerun/                the driver and log of 09's sites-only cell, rerun with a conformant fixture (v3.1.0)
  v331-rerun/                      the v3.3.1 rerun: Scenarios 1-2, the MyVariant.info tier, regional retrieval
  18_converter_comparison/         experiment 18
  18_converter_comparison-r2-rerun/ the BioInterchange missing-value follow-up (revised manuscript)
  v333-b/                          the v3.3.3 rerun of RQ1 group B (decoding), this host's artifacts
vcf-bench-2/                       the core benchmark's second host
  benchmarks_outputs/              experiments 00, 03, 05, 06 of the v3.1.0 core benchmark
  review-runs/                     the default-profile mutation rerun (v3.1.0)
  nt-only/                         the N-Triples-only rerun (v3.1.0)
  v331-rerun/                      the v3.3.1 rerun: Scenarios 3-4, the consumer WGS validation run, the release check
  v333-b/                          the v3.3.3 rerun of RQ1 group B (decoding), this host's artifacts
vcf-bench-3/                       the large-graph host
  benchmarks_outputs/              experiment 15: the two large graphs, built with v3.1.0
  scale-store-manifests/           those graphs' manifests
  v331-rerun/                      the v3.3.1 rerun: large-graph retrieval
  v332-comunica/                   the v3.3.2 rerun of the two native Comunica cells
  shacl-sparql-qlever/             the first run of E and the complete-VCF SHACL check with the v3.3.3 validation code
  v333-ae/                         the v3.3.3 rerun of RQ1 groups A, C, D and E
  19_index_storage/                experiment 19: tabix and QLever index sizes, both inputs (v3.3.1)
summary.json                       the core benchmark, integrated (below)
input-checksums.tsv                the source VCFs' SHA-256
vcf-input-sizes.json               the source VCFs' sizes
```

A directory is named after the one it was copied from on its host, so each
record can be matched with the host's logs.

Every cell holds:
- `bench.json`: experiment, cell, exit status, wall time, host, tool commit and
  image digest;
- `command.txt` and `command.json`;
- `stdout.log`, `stderr.log`, and `workspace_bytes.tsv`;
- its own `out/` tree, without the generated RDF.

## summary.json

[`scripts/build_run_summary.py`](../scripts/build_run_summary.py) integrates the
core benchmark's cells (experiments 00–13 in the `benchmarks_outputs` trees) into
one record:
- one record per cell (143), each tagged with its host, experiment, tool commit
  and resolved image digest;
- per-experiment roll-ups;
- host provenance;
- an integrity block.

Of the 143 cells, 137 are OK, 1 recorded (the truncated gzip's intended refusal),
2 refused as required, and 3 skipped by a stated guard (Table S12).

```bash
python3 scripts/build_run_summary.py benchmark-results \
    --output benchmark-results/summary.json
```

It exits non-zero if any experiment spans two hosts, which would confound that
experiment's internal comparison.

## Before citing a number

**Cite the image digest, not the tag.** Two hosts that build the same local tag
independently get different images. `summary.json` resolves every cell's tag to
the digest its host recorded.

**One core-benchmark cell is a later rerun.** `09_awkward_inputs/awkward_sites_only`
ran again on 2026-10-10, on the same host with the same image and arguments,
because the core benchmark's sites-only fixture was malformed and its paired
validation could not run. It now converts and passes, which brings the core benchmark to
78 of 78 completed validations and 1,006 equal query comparisons
([`vcf-bench-1/sites-only-rerun/`](vcf-bench-1/sites-only-rerun/README.md)). The
first run is on `legacy`.

**A non-zero exit is not always a failure.**
- `06` asserts two refusals: `--hdt-strategy single` beside COTTAS, and beside a
  gzip aggregate.
- `09` runs awkward fixtures, where a refusal is a valid outcome.
- `bench.json` carries an `assertion` field (`ok`, `refusal` or `recorded`), and
  `summary.json` classifies on it.
- For cells recorded before that field existed, `build_run_summary.py` recovers
  the assertion from the scripts' documented behaviour.

**`06_equivalence` queries COTTAS through DuckDB.** It uses the
`@elias.crum/query-sparql-cottas` endpoint (DuckDB over the Parquet, behind the
same endpoint the other engines use). It finishes the condensed encoding's
`q05_sample_genotype_counts` in 99.8 min; the experiment takes 8.98 h, and all four
engines agree on every artifact. The two earlier runs through pycottas' rdflib
Store did not finish that query (supplement, defects table) and are on `legacy`.

## What is not here

- **The generated RDF:** about 196 GB of `.nt`, `.hdt` and `.cottas` from the
  core benchmark, plus the later experiments' graphs and release views. Every cell
  records the command, commit and image digest that produced it, so any artifact
  can be rebuilt; the large-graph manifests record the SHA-256 of every artifact.
- **Large files of the v3.3.1 rerun:** its graphs, derived VCFs, per-record
  decision logs and any file over 5 MB. Each host's `v331-rerun/excluded-files.tsv`
  lists them with size and SHA-256.
- **The source VCFs.** They are downloaded from their providers (repository
  README, Datasets), and `input-checksums.tsv` gives their SHA-256.
- **Runs the manuscript does not report:** on the
  [`legacy` branch](https://github.com/ecrum19/vcf-rdfizer-testing/tree/legacy/benchmark-results)
  (see above and [`LEGACY.md`](../LEGACY.md)).

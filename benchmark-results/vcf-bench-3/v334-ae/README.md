# RQ1 groups A-E with VCF-RDFizer v3.3.4 (vcf-bench-3)

Purpose: run every RQ1 validation group, and the native Comunica cells of the large-graph
retrieval, with the published v3.3.4 release. The revised paper then cites three releases:
v3.1.0 (the core benchmark: conversion has not changed since), v3.3.1 (the linked workflow
and policy plug-in, unchanged since) and v3.3.4 (every rerun, replacing the v3.3.2 and v3.3.3
reruns). Set up 2026-11-30 at the user's request. Same plan as the v3.3.3 rerun
(`~/vrdev-test/v333-ae`), plus the native Comunica cells of the v3.3.2 rerun
(`~/vrdev-test/v332-comunica`). Both earlier reruns are on the
[`legacy` branch](https://github.com/ecrum19/vcf-rdfizer-testing/tree/legacy/benchmark-results/vcf-bench-3).

v3.3.4 differs from v3.3.3 only in the two missing-token preflight queries (VCF-RDFizer #39),
which no longer time out on the COTTAS engine.

| | |
| --- | --- |
| Tool | `VCF-RDFizer/`, git clone of tag `v3.3.4` (commit in `release.env`) |
| Image | `ecrum19/vcf-rdfizer:3.3.4`, digest pinned in `release.env` once published. `start.sh` accepts it only if it carries the two fixed queries (sha256 `ff7a5237…`, `a927a2ef…`) |
| Core harness (A) | `harness-core/`, vcf-rdfizer-testing `75828db` (the 22 Sept campaign), with the conformant sites-only fixture of 10 Oct (sha256 `6e872d68…`) in place of the malformed one, so that cell runs once |
| Scale harness (D) | `harness-scale/`, vcf-rdfizer-testing `6f2239ff` (the v3.3.1 rerun) |
| Inputs | `vcf_data/`, copied from the v3.3.3 rerun's copy of vcf-bench-2's `~/vcf-rdfizer-testing/vcf_data` (`inputs.sha256`) |
| 08's host Python | `venv/`: pyshacl 0.30.1, rdflib 7.6.0 (unused: 08 is not rerun) |

## Start

`start.sh` waits for tag v3.3.4 on GitHub and the image on Docker Hub (polling every 5
minutes), pins both in `release.env`, snapshots the protected tree as the baseline, then
runs `run_v334_ae.sh`, whose `preflight.sh` checks everything again before any stage starts.

## Stages (`run_v334_ae.sh`, in order)

| Stage | Group | What |
| --- | --- | --- |
| `groupE` | E | The release's fault-injection harness: queries only, + default SHACL shapes, + full SHACL profile on pyshacl, + full SHACL profile on QLever |
| `consumer_wgs` | C | NG131FQA1I, first 250,000 records, converted and validated with the reported command |
| `bridge` | | 100,000 HG005 records converted with v3.3.4; sorted triples compared with v3.1.0's (`661578e7…`) |
| `scale_retrieval` | D | `16_scale_retrieval.sh` on the reported v3.1.0 graphs in `~/vcf-rdfizer-testing/scale_store` (read only): QLever from N-Triples, HDT and COTTAS on the complete graph, and from N-Triples on 1M records, 3 reps each |
| `comunica_native` | D | `16_scale_retrieval.sh r1000000` with `BM_SCALE_CELLS="hdt:hdt cottas:cottas"`, 1 rep, 24 GB Node heap: the v3.3.2 rerun's cells, now with v3.3.4 |
| `complete_shacl` | E | The full SHACL profile's 44 SHACL-SPARQL constraints on the complete HG005 VCF's graph (`complete_sparql.py`, QLever 20 GB) |
| `core_<NN>` | A | The five families behind A's 78 validation runs (`00` environment, `09 11 12 13 06`), run with `run_all.sh biomedsem <NN>`: converted and validated with v3.3.4 |

Group B runs separately on vcf-bench-1 and vcf-bench-2 (`~/vrdev-test/v334-b`): each of the
152 HDT/COTTAS artifacts the core benchmark recorded is copied and decoded with the release's
validator, and its triples counted against September's source count.

After each core family, files of 20 MB or more that are not text records are deleted, with
size, sha256 and path listed in `excluded-files.tsv` first. 09 runs offline (no request to
Ensembl): `link__rsid-ensembl` is skipped. Expected duration, from the v3.3.3 and v3.3.2
reruns: about 50 hours.

## Safety

Writes only under this directory. `~/vcf-rdfizer-testing` is read, never written:
`baseline/protected-inventory.tsv` is checked before and after. `analysis/provenance.py` is never
called. A disk guard stops a stage below 3 GB free, and C and both D stages have the v3.3.1
rerun's memory watchdog (2 GB available).

## Progress

`run.log` has one line per stage, `logs/<stage>.log` its output, `logs/resources.<stage>.tsv`
memory and disk once a minute. `state/FINISHED` marks the end of `run_v334_ae.sh`.

## Follow-up drivers

| Driver | What | Output | End marker |
| --- | --- | --- | --- |
| `run_v334_whole.sh` | D's three complete-HG005 QLever cells (N-Triples, HDT, COTTAS), 3 runs each, which `scale_retrieval` skipped because of the harness's disk check (about 132 GB wanted, 127 GB free). It waited for `state/FINISHED`, required 112 GiB free, the pinned digest and no running container, then ran the cells with `BM_SCALE_SKIP_DISK_CHECK=1` | `scale_outputs_whole/`, `whole.out` | `state/WHOLE_FINISHED` |
| `run_v334_rerun09.sh` | The one run of A that ended `EXECUTION_FAILED` (below), run again 3 times through the harness's own `bm_run`, with the original command (each run's `command.txt` compared with the original's) | `core_rerun09/rep{1,2,3}/`, `rerun09.out`, `logs/rerun09.rep*.log` | `state/RERUN09_FINISHED` |

## Results (2026-11-30 14:28 UTC to 2026-12-02 00:25 UTC)

Every stage finished. The protected tree was unchanged after the main run and again after the
complete-graph cells (55,579 entries: 0 added, 0 removed, 0 changed).

| Stage | Group | v3.3.4 result | Earlier result |
| --- | --- | --- | --- |
| `core_<NN>` | A | 78 validation runs. 77 PASS and 1 `EXECUTION_FAILED` in the first attempt (below). With that run counted through its first rerun: 1,006 of 1,014 query comparisons equal and the other 8 not applicable (no genotypes), 1,160/1,160 internal consistency checks, 78/78 N-Triples syntax checks (rapper), 0 default-shape violations in 60 runs, and all engines agree in the 25 four-engine runs. The missing-token preflight on COTTAS took 25–32 s in the 16 equivalence runs | v3.3.3: 72 PASS, 6 MISMATCH (that preflight timed out on COTTAS). v3.1.0: 78/78, 1,006 equal |
| `groupE` | E | 96, 96 and 113 of 113 faults (queries, default shapes, full SHACL profile), and 106 with all vcfcv shapes. pyshacl 25.9 min, QLever 9.4 min. Condensed control passes, expanded control fails only `GenotypeAlleleAgreementShape` (the haploid phase indicator) | same detections (v3.3.3: 27.2 and 9.8 min) |
| `consumer_wgs` | C | PASS, 13/13, 58,231,176 triples, SHACL in 117 batches, 0 violations, 46 recommendations, 86 min, available memory at least 19.9 GB | same (v3.3.3: 87 min, 20.0 GB) |
| `bridge` | | 100,000 HG005 records: 17,098,746 sorted triples, sha256 `661578e7…94ed`, equal to v3.1.0 | equal |
| `scale_retrieval` | D | One million HG005 records: 13/13 in 3/3 QLever runs from N-Triples. The three complete-HG005 cells (`whole__qlever__*__disk`) were skipped by the disk check and ran later in `scale_outputs_whole/` | |
| `scale_whole` | D | Complete HG005 VCF, QLever from N-Triples, HDT and COTTAS: 13/13 in 3/3 runs each. All 39 normalized answers (13 queries × 3 inputs) are byte-identical to the v3.3.1 run's. Sums of median query times 639.0, 637.6 and 636.6 s, index builds 842–845 s. 8.6 h in all | v3.3.1: 13/13 in 3/3, 646.4, 644.8 and 643.9 s, 881–891 s |
| `comunica_native` | D | One million HG005 records, native engines, one run each. Comunica-HDT 8/13 (Q1–Q5, Q7–Q9) in 11,220.1 s, Q6 and Q10–Q13 timed out at 3,600 s. Comunica-COTTAS 10/13 in 1,812.7 s, Q6 `std::bad_alloc` after 433.0 s, Q9 stopped by the kernel's OOM killer after 856.6 s, Q10 timed out. Endpoint restarts 6.0–7.1 s. Every answer equals QLever's on the same graph | v3.3.2: HDT 7/13 (Q5 timed out), COTTAS 10/13 |
| `complete_shacl` | E | 44/44 SHACL-SPARQL constraints on 657,428,470 triples, 0 violations, 1 warning (`RecommendedHeaderSparqlShape`). Index 44.9 min with 420,628,116 inferred types, constraints 131.7 min, peak 21.3 GB. The two field-cardinality checks 33 min each in 23 parts | same (v3.3.3: 21.4 GB) |

`scale_outputs_whole/16_scale_retrieval/retrieval.csv` and `retrieval-raw.json` were built on
vcf-bench-3 on 2026-12-02 with the scale harness's
`python3 benchmarks/analysis/scale_retrieval.py 16_scale_retrieval` (`BM_RESULTS=scale_outputs_whole`),
which `16_scale_retrieval.sh` names but does not run. `native_outputs/16_scale_retrieval/retrieval.csv`
was built the same way from the two native cells.

**The `EXECUTION_FAILED` run in A.** `09_awkward_inputs/awkward_missing_values`, report
`awkward_missing_values__hdt` (Comunica on the HDT artifact of the missing-values fixture).
26 of its 27 queries ran. `preflight_record_cardinality` got "connection refused": the Comunica
worker had crashed twice on the runner's service-description request (`[400] … could not be
serialized`, then `ERR_HTTP_HEADERS_SENT`). The runner restarted the endpoint and the remaining
queries ran, but the run stopped before its answers were compared. The same run passed with v3.3.3.
`run_v334_rerun09.sh` ran it 3 more times with the same command: each passed in about 35 s, with
13/13 comparisons, 15/15 internal consistency checks, SHACL and no endpoint error. The results site and the paper
count this run through its first rerun, and say so.

**Not part of RQ1.** `09_awkward_inputs/link__rsid-dbsnp` and `link__gene-demo` exited 1 because
vcf-bench-3's host Python has no `pyoxigraph` (the linking step runs on the host), as in the v3.3.3
rerun. They are not among A's 78 validation runs.

## Archive contents

RDF artifacts and HDT indexes (`*.nt*`, `*.hdt*`, `*.cottas*`) under `core_outputs/`,
`scale_outputs_whole/` and `core_rerun09/` are left out. `excluded-artifacts.tsv` lists them (111
files, 157.8 MB) with size and sha256, beside `excluded-files.tsv` from the run's own pruning.
Not copied: the tool and harness clones (`VCF-RDFizer/`, `harness-core/`, `harness-scale/`), `venv/`,
`vcf_data/` (the inputs, listed with their sha256 in `inputs.sha256`), `tmp/` and `work/`. The tool is
tag v3.3.4 (`release.env`), and the harness commits are in `env.sh` and `provenance.json`.
`baseline/protected-inventory.tsv.gz` is the protected tree before the run. `tally_a.py` came over
with the v3.3.3 rerun's scripts and was not used for these results. Its paths name that rerun's directory.

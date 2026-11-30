# RQ1 groups A-E with VCF-RDFizer v3.3.3 (vcf-bench-3)

Purpose: run every RQ1 validation group with the published v3.3.3 release, so the revised
paper can cite v3.3.3 for A-E. Set up 2026-11-27 at the user's request, as a validation-only
rerun: conversion has not changed since v3.1.0 (see `bridge`), so the reported graphs are
validated again rather than rebuilt, except where the validated graph no longer exists.

| | |
| --- | --- |
| Tool | `VCF-RDFizer/`, git clone of tag `v3.3.3` (`566524f`) |
| Image | `ecrum19/vcf-rdfizer:3.3.3`, `sha256:d3b857819ecd2834016e26f383c3bc81185e7c1f0f985db3184f7da61890b558` |
| Core harness (A) | `harness-core/`, vcf-rdfizer-testing `75828db` (the 22 Sept campaign), with the conformant sites-only fixture of 10 Oct (sha256 `6e872d68…`) in place of the malformed one, so that cell runs once |
| Scale harness (D) | `harness-scale/`, vcf-rdfizer-testing `6f2239ff` (the v3.3.1 rerun) |
| Inputs | `vcf_data/`, copied from vcf-bench-2's `~/vcf-rdfizer-testing/vcf_data` (`inputs.sha256`) |
| 08's host Python | `venv/`: pyshacl 0.30.1, rdflib 7.6.0 (unused: 08 is not rerun) |

## Stages (`run_v333_ae.sh`, in order)

| Stage | Group | What |
| --- | --- | --- |
| `groupE` | E | The release's mutation harness: queries only, + core shapes, + full profile on pyshacl, + full profile on QLever |
| `consumer_wgs` | C | NG131FQA1I, first 250,000 records, converted and validated with the reported command |
| `bridge` | | 100,000 HG005 records converted with v3.3.3; sorted triples compared with v3.1.0's (`661578e7…`) |
| `scale_retrieval` | D | `16_scale_retrieval.sh` on the reported v3.1.0 graphs in `~/vcf-rdfizer-testing/scale_store` (read-only mount): QLever from N-Triples, HDT and COTTAS on the complete graph, and from N-Triples on 1M records, 3 reps each. The native Comunica cells are not rerun (v3.3.3 does not change the v3.3.2 query runner) |
| `complete_shacl` | E | The full profile's 44 SPARQL constraints on the complete HG005 graph (`complete_sparql.py`, QLever 20 GB) |
| `core_<NN>` | A | The five families behind A's 78 validation runs (`00` environment, `09 11 12 13 06`), run with `run_all.sh biomedsem <NN>`: converted and validated with v3.3.3, because 22 of the 78 validated N-Triples aggregates were removed after compression in September |

Group B runs separately on vcf-bench-1 and vcf-bench-2 (`~/vrdev-test/v333-b`): each of the
152 HDT/COTTAS artifacts the core benchmark recorded is copied and decoded with the release's
validator, and its triples counted against September's source count.

After each core family, files of 20 MB or more that are not text records are deleted, with
size, sha256 and path listed in `excluded-files.tsv` first. vcf-bench-3 has the same CPU, cores
and memory as vcf-bench-1/2 but Ubuntu 22.04 and kernel 5.15, so its timings are not compared
with September's. 09 runs offline (no request to Ensembl): `link__rsid-ensembl` is skipped.

## Safety

Writes only under this directory. `~/vcf-rdfizer-testing` is read, never written:
`baseline/protected-inventory.tsv` (gzipped in this archive) is checked before and after. `analysis/provenance.py` is never
called. A disk guard stops a stage below 3 GB free, and C and D have the v3.3.1 rerun's memory
watchdog (2 GB available).

## Progress

`run.log` has one line per stage, `logs/<stage>.log` its output, `logs/resources.<stage>.tsv`
memory and disk once a minute. `state/FINISHED` marks the end.

## Results (run 2026-11-27 20:59 UTC to 2026-11-29 12:02 UTC)

All stages finished. The protected tree was unchanged afterwards (55,579 entries: 0 added, 0 removed, 0 changed).

| Group | v3.3.3 | Reported (v3.1.0 / v3.3.x) |
| --- | --- | --- |
| A | 78/78 runs completed. 1,006 of 1,014 query comparisons equal, the other 8 not applicable (no genotypes). 1,160/1,160 invariants and 78/78 rapper checks pass. 72 runs PASS, 6 MISMATCH (see below) | 78/78, 1,006 equal, 8 not applicable |
| B | 152/152 (118 HDT, 34 COTTAS), in `../../vcf-bench-1/v333-b` and `../../vcf-bench-2/v333-b` | 152/152 |
| C | PASS, 13 queries, 58,231,176 triples, SHACL on QLever in 117 batches, 0 violations, 46 recommendations | same |
| D | 13/13 in all 3 replicates for the complete HG005 VCF (N-Triples, HDT, COTTAS) and for 1M records (N-Triples), from `parser.json` vs `sparql.json` | 13/13 |
| E | queries only 96/113, + default shapes 96/113, + VCF Core's shapes only 106/113, + full profile 113/113 on pyshacl and on QLever. Controls as reported | same |
| E, complete graph | 44 SPARQL constraints, 657,428,470 triples, 0 violations, 1 warning (`RecommendedHeaderSparqlShape`) | same |
| bridge | sorted-triple sha256 `661578e7…` and 17,098,746 lines, equal to v3.1.0 | equal |

The 106 row is not a separate report field. It counts the full-profile runs' detections whose
violating shape is in `https://w3id.org/vcf-core/vocab#`.

**The 6 MISMATCH runs in A.** These are three 06_equivalence cells (`encoding__plain__expanded`,
`encoding__space-optimized__expanded`, `mechanism__hdt_single`), with 2 or 3 reports each. In every
one, the COTTAS engine hit the 1,800 s per-query timeout on `preflight_missing_token_conformance`
and its count query. It still answered Q1-Q13, and its answers agreed with Comunica, QLever and
HDT (`engine-agreement.json`), so all 13 query comparisons of these runs are equal and cross-engine
agreement holds in 25/25 runs. In September (v3.1.0) the same preflight took about 37 s on COTTAS.
Commit `f43ec15`, first released in v3.3.0, stops a header's own `Number=.` being reported. It
added `OPTIONAL { ?s vcfc:attributeKey ?attributeKey }` in the same group as the dot filters, so the
left join runs over every triple, and the COTTAS engine evaluates it per triple: 1,766 s and
1,780 s when it finished, a timeout otherwise. Condensed graphs are unaffected. The query is
rewritten (filters in an inner group, then the OPTIONAL) for the next release.

**Not part of RQ1.** `09_awkward_inputs/link__rsid-dbsnp` exited 1 because bench-3's host Python
has no `pyoxigraph` (the linking step runs on the host). It is not one of A's 78 validation runs.

**Archive contents.** RDF artifacts and HDT indexes are left out. `excluded-artifacts.tsv`
lists them with size and sha256, alongside `excluded-files.tsv` from the run's own pruning. The
tool clone, harness clones, venv, input VCFs and scratch space are not included: the tool is tag
v3.3.3, and the harness commits and input checksums are in `env.sh`, `provenance.json` and `inputs.sha256`.

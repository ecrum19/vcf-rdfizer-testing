# VCF-RDFizer v3.3.2 rerun of the native Comunica cells on vcf-bench-3 (2026-11-23)

A rerun of the two native Comunica cells of the large-graph retrieval (experiment 16), for the first review
(Reviewer 1, minor comment 5). In the v3.3.1 run ([`../v331-rerun/`](../v331-rerun/README.md)), one failed query
cost each suite its remaining queries. Comunica-HDT's `Q5` reached the 60-minute limit and `Q6`–`Q13` found no
endpoint. Comunica-COTTAS's worker crashed in `Q6` and `Q7`–`Q13` found no endpoint. v3.3.2 restarts the endpoint
after a timeout or a lost connection and resumes with the next query, so every query gets its own result.

Everything else is the v3.3.1 run's: harness `6f2239ff`, the v3.1.0 graphs in `scale_store/` (same SHA-256,
[`inputs.sha256`](inputs.sha256)), one million HG005 records (170,935,101 triples), the 13 core queries, one
replicate, a 24 GB Node heap and the memory watchdog. v3.3.2 changes only the validation runner, not the conversion.

| | |
| --- | --- |
| Tool | VCF-RDFizer v3.3.2, commit `f1942b3`, [doi:10.5281/zenodo.24460766](https://doi.org/10.5281/zenodo.24460766) |
| Image | `ecrum19/vcf-rdfizer@sha256:9e482afc58559e5753ff98b7749c975541be17ab6ce5e947409728248aa00c96` |
| Tag archive | sha256 `434783ba…01ce1ac` ([`tool-SOURCE.txt`](tool-SOURCE.txt)) |
| Harness | `6f2239ff` ([`harness-SOURCE.txt`](harness-SOURCE.txt)) |
| Driver | [`run_v332_comunica.sh`](run_v332_comunica.sh), checked by [`preflight.sh`](preflight.sh) |

Before running, the driver checked that the image's runner carries both restarts (`restart_after`,
`is_endpoint_lost_error`). The job ran from 10:34 to 21:26 UTC and exited 0. The watchdog never fired
([`resources.comunica.tsv`](resources.comunica.tsv)).

## Results

A query passes when it answers within 3,600 s. Every answered query equals the answer of all three v3.3.1 QLever
runs on the same graph, whose answers agree with the cyvcf2 oracle. Seconds are wall time per query.

| Query | Comunica-HDT | s | Comunica-COTTAS | s |
| --- | --- | ---: | --- | ---: |
| `Q1` | answered | 2,125.5 | answered | 50.7 |
| `Q2` | answered | 2,162.4 | answered | 140.9 |
| `Q3` | answered | 2,162.0 | answered | 133.1 |
| `Q4` | answered | 2,240.1 | answered | 45.9 |
| `Q5` | timed out | 3,600.1 | answered | 362.5 |
| `Q6` | timed out | 3,600.0 | crashed: `std::bad_alloc` | 442.0 |
| `Q7` | answered | 0.0 | answered | 2.9 |
| `Q8` | answered | 0.1 | answered | 2.0 |
| `Q9` | answered | 771.8 | crashed: killed by the kernel's OOM killer | 977.6 |
| `Q10` | timed out | 3,600.1 | timed out | 3,600.0 |
| `Q11` | timed out | 3,600.0 | answered | 185.1 |
| `Q12` | timed out | 3,600.0 | answered | 502.6 |
| `Q13` | timed out | 3,600.0 | answered | 391.3 |
| **Answered** | **7 of 13** | 9,461.9 | **10 of 13** | 1,817.0 |

Totals sum the answered queries. Each restart took 5.6–7.1 s and is recorded as `endpointRestartSeconds` on the
query after the failure. The server logs (`raw/<engine>/engine/<engine>-server.log`) mark each restart with
`=== endpoint restarted after <query> ===`.

- **COTTAS `Q6`.** The worker aborted with `std::bad_alloc` after 442.0 s. In the v3.3.1 run, the same query
  failed after 437.3 s with a V8 fatal error.
- **COTTAS `Q9`.** No error in the server log. The kernel killed the Node worker at 20:07:59 UTC with 30.9 GB
  resident on a 33.6 GB host ([`kernel-oom.log`](kernel-oom.log)), 2 s before the client lost the connection.
  The host clock is CET, so the log was read with `journalctl --utc`.
- **Timings repeat.** HDT `Q1`–`Q4` were 2.0–2.5% faster than in the v3.3.1 run, and COTTAS `Q1`–`Q5` took
  733.0 s against 751.4 s.

Both cells exit 1 (`comunica.stdout.log`) because at least one query failed. That is the runner's verdict, not a
failed job.

## Files

`results/16_scale_retrieval/` holds the two cells. Its `retrieval.csv` and `retrieval-raw.json` were built with
`python3 benchmarks/analysis/scale_retrieval.py 16_scale_retrieval --results benchmark-results/vcf-bench-3/v332-comunica/results`.
The runner wrote no `normalized/` answers because each cell has one engine and failed queries. The comparison above
reads the raw answers in the same way as `sparql_binding_multiset` in `scripts/build_site_data.py`.

Not archived: the 56.7 MB tag archive (its SHA-256 is in `tool-SOURCE.txt`) and the extracted tool and harness trees,
which are the public tag and this repository at `6f2239ff`. No result file was left out
([`excluded-files.tsv`](excluded-files.tsv) is empty).

# Full SHACL profile with its SPARQL constraints on QLever (vcf-bench-3, 2026-11-24/25)

Runs of the VCF-RDFizer branch `feature/shacl-sparql-on-qlever`, which keeps
pyshacl for the node-local shapes and runs the full profile's SPARQL constraints
once each over a QLever index. The full profile now has 44 of them: VCF Core's
40 and the four agreement checks in VCF-RDFizer's
`vcf-rdfizer-agreement.shacl.ttl`. Not part of a release yet.

| | |
| --- | --- |
| Host | vcf-bench-3: 8-core Xeon Silver 4309Y, 31 GB RAM, Ubuntu 22.04.5 |
| Image | `ecrum19/vcf-rdfizer:3.3.2`, `sha256:9e482afc58559e5753ff98b7749c975541be17ab6ce5e947409728248aa00c96`, with the branch's source mounted at `/src` |
| Code | branch commit `5a584e1`, shipped to the host as `branch4.tgz` (sha256 `f6ed507179a115b075804c35d930d262e33275856ae355f190ba976d60b8609c`) |
| Driver | `scripts/chain4.sh`: `groupE4.sh`, then `e2e4.sh 3000 12000 100000`, then `complete_sparql4.sh` |

## groupE/: fault-injection sensitivity

VCF-RDFizer's mutation harness (`test/test_validation_mutation_unit.py`) on the
sorted fixture, whose records now run chr20, chr20, chr20, chr20, chr21, chr21.
A shape detection counts only when a mutation adds a blocking result its
unmutated control does not have.

| Cell | Detected | Shapes detect, of the 17 the queries miss | Wall time |
| --- | ---: | ---: | ---: |
| `none`: queries only | 96/113 | – | 3.8 min |
| `core` | 96/113 | 0 | 5.8 min |
| `full_pyshacl` | 113/113 | 17 | 27.0 min |
| `full_qlever` | 113/113 | 17 (the same, mutation by mutation) | 9.8 min |

VCF Core's shapes catch 10 of the 17. The agreement checks catch the other
seven. The condensed control passes the full profile. The expanded control fails
one check on record 6, the haploid phase indicator
(`vcfc:GenotypeAlleleAgreementShape` on both samples). This is a converter bug
(VCF 4.4 defines an omitted indicator as implicit), held until after the paper
so that conversion does not change.

## e2e/: HG005 slices, end to end

The branch's validation runner with the full profile on the first 3,000, 12,000
and 100,000 HG005 records, expanded representation. QLever had 12 GB.

| Records | Triples | QLever index (with RDFS typing) | 44 SPARQL constraints | Whole shape layer | Run |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3,000 | 0.52M | 2 s | 6 s | 145 s | 2:35 |
| 12,000 | 2.1M | 8 s | 16 s | 188 s | 3:37 |
| 100,000 | 17.1M | 65 s | 158 s | 1,550 s | 29:26 |

All three pass with no violations. Every result is a Warning, from VCF 4.5's
recommended metadata. The field-cardinality checks ran in parts, one per CHROM.
Each directory holds `shacl.json`, `shacl-report.txt`, every SPARQL query as run
(`shacl-sparql/`) and the run's `summary.json`. The `.time` files are
`/usr/bin/time -v`.

## complete/: the complete HG005 VCF graph

`scale_store/whole/HG005_GRCh38/HG005_GRCh38.nt.gz` (the large-graph retrieval
graph: 3,856,856 records, 657.4M triples, sha256 in `preflight.txt`), run by
`scripts/complete_sparql4.sh` with the branch's `validate_shacl_sparql_qlever`.
The graph and the vocabulary were streamed from the `.nt.gz` into QLever's index
builder with their RDFS typing, so no decoded copy was written. QLever had 20 GB.
pyshacl's node-local batches were not run: they need a decoded copy of the
graph, which this host's disk does not hold.

| | |
| --- | --- |
| Index | 1,078,057,935 triples (657.4M graph and vocabulary, 420.6M typing) in 47 min |
| Queries | all 44 constraints ran, in 131 min. No violations, one Warning (VCF 4.5 recommends reference metadata) |
| Slowest | `c07`, `c19` field cardinality (FORMAT, INFO): 33 min each in 23 parts. `c43` `vcfc:forAllele` agreement: 21 min. `c08`, `c20` lexical form: 15 min each |
| Whole run | 2 h 58 min, peak RSS 21.4 GB |

`report.json` holds every constraint's outcome, time and part count,
`shacl-sparql/` every query as run, and `shacl-sparql-results.txt` the results.

## Earlier runs, kept for the record

- `groupE-vcfcore-only/`: group E before the agreement checks (`full_qlever`
  at commit `631b0dd`, the other cells from the tree before `8d92e6f`).
  `full_pyshacl` and `full_qlever` both detected 106/113, 10 of the 17.
- `complete-v1/`: the complete graph before the cardinality split (commit
  `631b0dd`, 40 constraints). 38 ran, in 44 min after a 44 min index. `c07` and
  `c19` exceeded QLever's 20 GB run whole. The whole run took 88.5 min.
- `scripts/groupE.sh`, `chain3.sh`, `complete_sparql.sh` drove those runs.
  `complete_sparql.py` is shared by both complete-graph runs.

#!/usr/bin/env python3
"""The full profile's 44 SPARQL constraints on the complete HG005 VCF graph, with v3.3.3.

The same script as the 2026-11-25 run (benchmark-results/vcf-bench-3/shacl-sparql-qlever),
here pointed at the v3.3.3 release source and the v3.3.3 graph. It calls the release's own
validate_shacl_sparql_qlever: the gzip-compressed graph and the vocabulary are streamed into
QLever's index builder with their RDFS typing, then each constraint runs once over the graph.
pyshacl's node-local batches are not run: they need a decoded copy of the graph.

    python complete_sparql.py SRC GRAPH.nt.gz OUT WORK MEMORY_GB
"""
import importlib.util
import json
import sys
import time
from pathlib import Path

src, graph, out, work, memory = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), int(sys.argv[5])
sys.path.insert(0, str(src))
spec = importlib.util.spec_from_file_location("vr", src / "src" / "validation" / "validation_runner.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)
import vcf_rdfizer  # noqa: E402

shapes, ontology = vcf_rdfizer.resolve_default_shacl_shapes(src, "full")
_rest, constraints = V.shacl_sparql.split_shapes(shapes)
started = time.monotonic()
report = V.validate_shacl_sparql_qlever(
    graph, constraints, ontology, work=work, raw_dir=out / "shacl-sparql",
    options={"port": 7019, "memory_gb": memory, "query_timeout": 7200, "startup_timeout": 3600})
report["wallSeconds"] = time.monotonic() - started
texts = report.pop("resultTexts")
(out / "shacl-sparql-results.txt").write_text("\n\n".join(texts), encoding="utf-8")
results = V.parse_shacl_results("\n\n".join(texts))
report["resultCount"] = len(results)
report["bySeverity"] = {s: sum(r["severity"] == s for r in results) for s in {r["severity"] for r in results}}
report["graph"] = str(graph)
report["shapes"] = [str(p) for p in shapes]
(out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k != "constraints"}, indent=2))

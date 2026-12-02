#!/usr/bin/env python3
"""Build the results site's data files from the benchmark archive.

    python3 scripts/build_site_data.py --out site/data

Standard library only, and no network: everything is read from
benchmark-results/ and benchmarks/use_case/acmg, which hold only the reported
runs: the v3.1.0 core benchmark, the additional v3.1.0 runs, the v3.3.1 rerun, and the
v3.3.4 rerun of the RQ1 checks (A-E), which the site's RQ1 values and large-graph retrieval
times come from. D also compares the v3.3.1 answers on the complete HG005 VCF.
Superseded attempts are on the repository's legacy branch; reported execution
failures remain alongside the successful runs. The
values behind the paper's figures come from the same module make_figures.py
uses (scripts/figure_data.py), so the site and the paper cannot
compute them differently.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import statistics as st
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import figure_data as fd  # noqa: E402
sys.path.insert(0, str(ROOT / "benchmarks" / "analysis"))
import scale_retrieval  # noqa: E402  (the aggregation behind each archived retrieval.csv)
from turtle_text import statement_text, turtle_statements  # noqa: E402

RESULTS = fd.RESULTS
REVIEW = RESULTS / "vcf-bench-2" / "review-runs"
#: The rerun with the published v3.3.1 of every result a pre-release build first produced, per host.
#: The use-case arms and regional retrieval are read from here, and D's v3.3.1 answers on the
#: complete HG005 VCF. The v3.1.0 core benchmark and the v3.1.0 mutation rerun are not rerun.
V331 = {host: RESULTS / host / "v331-rerun" / "results" for host in ("vcf-bench-1", "vcf-bench-2", "vcf-bench-3")}
SCALE_V331 = V331["vcf-bench-3"] / "16_scale_retrieval"
# RQ1 (groups A-E) reports the v3.3.4 rerun: B (decoding) on vcf-bench-1 and vcf-bench-2, and A, C,
# D and E on vcf-bench-3. D's one-million-record cells, QLever and native Comunica, are v3.3.4's.
# Its native cells replace the v3.3.1 ones, where one failure stopped the endpoint for every later
# query: since v3.3.2 the runner restarts the endpoint after a timeout or crash. D's QLever cells on
# the complete HG005 VCF ran with both v3.3.1 (SCALE_V331) and v3.3.4 (SCALE_WHOLE_V334), which give
# byte-identical normalized answers. The large-graph retrieval times are v3.3.4's (SCALE_QLEVER).
RQ1_VERSION = "v3.3.4"
V334 = RESULTS / "vcf-bench-3" / "v334-ae"
V334_DECODE = {host: RESULTS / host / "v334-b" for host in ("vcf-bench-1", "vcf-bench-2")}
SCALE_V334 = V334 / "scale_outputs" / "16_scale_retrieval"
SCALE_WHOLE_V334 = V334 / "scale_outputs_whole" / "16_scale_retrieval"
SCALE_NATIVE = V334 / "native_outputs" / "16_scale_retrieval"
NATIVE_VERSION = RQ1_VERSION  # the release behind SCALE_NATIVE
SCALE_QLEVER = (SCALE_V334, SCALE_WHOLE_V334)  # the QLever cells behind the large-graph retrieval times
SCALE_VERSION = RQ1_VERSION  # the release behind SCALE_QLEVER and SCALE_NATIVE
COMPLETE_GRAPH_VERSIONS = ("v3.3.1", RQ1_VERSION)  # the releases behind D's complete-VCF QLever cells
# A: the core benchmark's 78 validation runs, their inputs reconverted with its harness and
# validated with v3.3.4.
CORE_RUN, CORE_VERSION = V334, RQ1_VERSION
# A run of A that stopped before its answers were compared, and was run again three times with the
# same command. Its counts come from the first rerun (all three passed): in core_09 the Comunica
# endpoint crashed on the runner's readiness probe during a preflight query.
CORE_RERUNS = CORE_RUN / "core_rerun09"
CORE_RERUN_REASON = ("the Comunica endpoint crashed on the runner's readiness probe during a preflight "
                     "query, before the answers were compared")
VCF_CORE_SHAPES = ("https://w3id.org/vcf-core/vocab#", "vcfc:")
NATIVE_ENGINES = ("hdt", "cottas")
ACMG = ROOT / "benchmarks" / "use_case" / "acmg"
REPO_URL = "https://github.com/ecrum19/vcf-rdfizer-testing"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def rel(path: Path | str) -> str:
    return str(Path(path).resolve().relative_to(ROOT))


def report_key(report: Path) -> tuple[str, str, str]:
    """(family, cell, validation id) of a report directory .../<family>/<cell>/out/run_metrics/<run>/reports/validation/<id>."""
    parts = report.parts
    i = parts.index("out")
    return parts[i - 2], parts[i - 1], parts[-1]


def core_reruns() -> dict[tuple[str, str, str], list[Path]]:
    """Reports of the reruns in CORE_RERUNS (rep1, rep2, ...), by report_key."""
    out = defaultdict(list)
    pattern = CORE_RERUNS / "rep*" / "**" / "reports" / "validation" / "*" / "summary.json"
    for path in sorted(glob.glob(str(pattern), recursive=True)):
        report = Path(path).parent
        out[report_key(report)].append(report)
    return out


def first_attempt_report_dirs() -> list[Path]:
    """Every validation report of group A's first attempt: the core benchmark's 78 validation runs,
    as rerun on vcf-bench-3 (their inputs reconverted with the core harness). See CORE_RUN."""
    pattern = CORE_RUN / "core_outputs" / "**" / "reports" / "validation" / "*" / "summary.json"
    return sorted(Path(p).parent for p in glob.glob(str(pattern), recursive=True))


def live_report_dirs() -> list[Path]:
    """Group A's 78 reports, with a run that did not pass replaced by its first rerun, if it has one."""
    reruns = core_reruns()
    out = []
    for report in first_attempt_report_dirs():
        replaced = reruns.get(report_key(report))
        out.append(replaced[0] if replaced and load(report / "summary.json")["status"] != "PASS" else report)
    return out


def rerun_records() -> list[dict]:
    """The runs of A counted through a rerun: the first attempt's status and every rerun's."""
    reruns = core_reruns()
    rows = []
    for report in first_attempt_report_dirs():
        status = load(report / "summary.json")["status"]
        found = reruns.get(report_key(report))
        if status == "PASS" or not found:
            continue
        family, cell, vid = report_key(report)
        rows.append({"family": family, "cell": cell, "validation": vid, "firstStatus": status,
                     "firstSource": rel(report),
                     "reruns": [load(r / "summary.json")["status"] for r in found],
                     "reason": CORE_RERUN_REASON,
                     "rerunCount": words(len(found)),
                     "rerunSource": rel(CORE_RERUNS)})
    return rows


# ---------------------------------------------------------------------------
# Core benchmark
# ---------------------------------------------------------------------------
def campaign() -> dict:
    summary = fd.summary()
    experiments = summary["experiments"]["live"]
    cells = [
        {
            "cell": c["cell"], "experiment": c["experiment"], "host": c["host"],
            "status": c["status"], "wallSeconds": c.get("wrapper_wall_seconds"),
            "toolCommit": (c.get("tool_commit") or "")[:7] or None,
            "imageDigest": c.get("image_digest"),
            "url": f"{REPO_URL}/tree/main/benchmark-results/{c['path']}",
        }
        for c in summary["cells"] if c["branch"] == "live"
    ]
    hosts = {}
    for host, by_commit in summary["provenance"].items():
        platform = by_commit.get("d3b34d5", {}).get("platform")
        if platform:
            hosts[host] = platform
    # Every host behind a reported result, each with the record its details come from:
    # the core benchmark's provenance capture or, for a host whose harness wrote none,
    # a platform record captured afterwards that says why it applies to the runs.
    host_records = [
        {"host": host, **platform, "recorded": "At the core benchmark",
         "record": f"{REPO_URL}/blob/main/{rel(RESULTS / host / 'benchmarks_outputs' / '00_environment' / f'provenance.{host}.d3b34d5.json')}"}
        for host, platform in sorted(hosts.items())
    ]
    for path in sorted(RESULTS.glob("*/00_environment/platform.json")):
        record = load(path)
        host_records.append({"host": record["host"], **record["platform"],
                             "recorded": f"After its runs ({record['captured_utc'][:10]}), unchanged since before them",
                             "record": f"{REPO_URL}/blob/main/{rel(path)}"})
    return {
        "image": next(ref for ref in summary["integrity"]["image_refs"] if ref != "?"),
        "harnessCommit": summary["harness_commit"],
        "experiments": [{"experiment": name, **row} for name, row in sorted(experiments.items())],
        "cells": cells,
        "hosts": hosts,
        "hostRecords": host_records,
        "totals": {
            "cells": len(cells),
            "hours": round(sum(row["wall_hours"] for row in experiments.values()), 2),
            "byStatus": dict(Counter(c["status"] for c in cells)),
        },
    }


# ---------------------------------------------------------------------------
# Fidelity
# ---------------------------------------------------------------------------
FIDELITY_GROUPS = {
    "A": "Core benchmark validation",
    "B": "Artifact decoding",
    "C": "Consumer WGS validation",
    "D": "Large-graph query agreement",
    "E": "Fault-injection sensitivity",
}


def large_graph_agreement() -> dict:
    """RQ1 D: compare saved normalized answers, not execution PASS alone.

    These retrieval runs are TIMING_ONLY: Q1--Q13 were compared with the VCF,
    but preflight and SHACL were omitted. Count a question once per input path
    only if it agrees in every recorded replicate; retain failures explicitly.
    The QLever cells on the v3.1.0 graphs: one million records from the v3.3.4 rerun, and the
    complete HG005 VCF from both the v3.3.1 and the v3.3.4 runs (COMPLETE_GRAPH_VERSIONS), one row
    per release. ``releasesAgree`` says whether every run of an input gave the same answers under
    both releases.
    """
    old, new = COMPLETE_GRAPH_VERSIONS
    cells = ([(RQ1_VERSION, c) for c in sorted(SCALE_V334.glob("r1000000__qlever__*__core__r*"))]
             + [(old, c) for c in sorted(SCALE_V331.glob("whole__qlever__*__core__r*"))]
             + [(new, c) for c in sorted(SCALE_WHOLE_V334.glob("whole__qlever__*__core__r*"))])
    groups = defaultdict(list)
    for release, cell in cells:
        reports = list(cell.glob("out/run_metrics/*/reports/validation/*/summary.json"))
        if len(reports) != 1:
            raise ValueError(f"Expected one retrieval report in {cell}, got {len(reports)}")
        report = reports[0].parent
        summary = load(reports[0])
        parser, sparql = load(report / "parser.json"), load(report / "sparql.json")
        queries = {q: q in parser and q in sparql and parser[q] == sparql[q] for q in fd.QIDS}
        groups[(cell.name.split("__")[0], summary["sourceFormat"], release)].append({
            "source": rel(report), "records": summary["recordCount"],
            "status": summary["status"], "answersAgree": summary["answersAgree"],
            "queries": queries, "answers": {q: sparql.get(q) for q in fd.QIDS},
        })
    rows = []
    for (scale_id, artifact, release), runs in sorted(groups.items()):
        manifest = load(RESULTS / "vcf-bench-3" / "scale-store-manifests" / f"{scale_id}.manifest.json")
        questions = [{"query": q, "status": "PASS" if all(r["queries"][q] for r in runs) else "FAIL"}
                     for q in fd.QIDS]
        everyone = [r for (s, a, _), rs in groups.items() if (s, a) == (scale_id, artifact) for r in rs]
        rows.append({"scale": scale_id, "artifact": artifact, "release": release,
                     "records": runs[0]["records"], "triples": manifest["triples"],
                     "replicates": len(runs), "queries": questions,
                     "passed": sum(q["status"] == "PASS" for q in questions),
                     "total": len(questions),
                     "releasesAgree": all(r["answers"] == everyone[0]["answers"] for r in everyone),
                     "runs": [{k: v for k, v in r.items() if k != "answers"} for r in runs]})
    return {"rows": rows, "source": rel(SCALE_V334),
            "completeSources": [rel(SCALE_V331), rel(SCALE_WHOLE_V334)],
            "version": RQ1_VERSION, "completeVersions": list(COMPLETE_GRAPH_VERSIONS)}


def validation_counts() -> dict:
    """Pass/total for every layer of the core benchmark's validation evidence."""
    comparisons, invariants, rapper, engines = Counter(), Counter(), Counter(), Counter()
    shacl, engine_failures = [], Counter()
    reports = live_report_dirs()
    for report in reports:
        summary = load(report / "summary.json")
        statuses = summary.get("engineStatuses") or {}
        engines[len(statuses)] += 1
        # An engine that failed a preflight check while every answer agreed (in the v3.3.3 rerun, now
        # on the legacy branch: COTTAS on the missing-token check of expanded 10,000-record graphs,
        # fixed in v3.3.4).
        for engine, status in statuses.items():
            if status != "PASS" and summary.get("engineAgreement"):
                engine_failures[engine] += 1
        if (report / "comparison.json").exists():
            comparison = load(report / "comparison.json")
            for result in (comparison.get("queries") or {}).values():
                comparisons[result.get("status")] += 1
            for items in (comparison.get("invariants") or {}).values():
                for item in items:
                    invariants[item["status"]] += 1
        if (report / "rdf-validation.json").exists():
            rapper[load(report / "rdf-validation.json").get("status")] += 1
        if isinstance(summary.get("shacl"), dict) and "wallSeconds" in summary["shacl"]:
            triples = load(report / "rdf-validation.json").get("tripleCount")
            shacl.append({**summary["shacl"], "triples": triples})
    # B: every HDT and COTTAS artifact the core benchmark recorded, decoded again with v3.3.4
    # on the host that built it, and its count compared with the recorded source count.
    decode = Counter()
    for host, run in V334_DECODE.items():
        for line in (run / "results.jsonl").read_text(encoding="utf-8").splitlines():
            check = json.loads(line)
            decode[(check["format"], bool(check["pass"]))] += 1
    return {
        "validations": len(reports),
        "comparisons": dict(comparisons),
        "invariants": dict(invariants),
        "rapper": dict(rapper),
        "enginesAnswering": {str(k): v for k, v in sorted(engines.items())},
        "preflightEngineFailures": dict(engine_failures),
        "version": CORE_VERSION,
        "source": rel(CORE_RUN / "core_outputs"),
        "reruns": rerun_records(),
        "decodeVersion": RQ1_VERSION,
        "decodeSources": [rel(run) for run in V334_DECODE.values()],
        "decode": {f"{label}:{'pass' if ok else 'fail'}": n for (label, ok), n in decode.items()},
        "shacl": {
            "validations": len(shacl),
            "violations": sum(s.get("violationCount") or 0 for s in shacl),
            "seconds": [min(s["wallSeconds"] for s in shacl), max(s["wallSeconds"] for s in shacl)]
            if shacl else None,
            "maxTriples": max((s["triples"] or 0 for s in shacl), default=None),
        },
        "maxValidatedTriples": max(
            (load(r / "rdf-validation.json").get("tripleCount") or 0)
            for r in reports if (r / "rdf-validation.json").exists()),
    }


def mutation_profiles() -> dict:
    """Detection of each mutation under queries only, the default shapes, all vcfcv
    shapes, and the full SHACL profile with VCF-RDFizer's four agreement constraints.

    The v3.3.4 rerun on vcf-bench-3 (benchmark-results/vcf-bench-3/v334-ae). The v3.3.3 rerun
    (v333-ae, on the legacy branch) gave the same detections.
    A shape detection counts only when a mutation adds a violation its control does not
    have. The full SHACL profile ran on QLever and on pyshacl, with the same detections. The
    v3.1.0 run the paper first reported counted any violation, so it is not used.

    All vcfcv shapes is the full run with VCF-RDFizer's four agreement constraints
    left out: a mutation counts if the queries detect it or it adds a violation of a vcfcv
    shape. On the earlier run of the shapes without those constraints
    (shacl-sparql-qlever/groupE-vcfcore-only, on the legacy branch) this gives the same 106, mutation by mutation.
    """
    base = V334 / "results"
    runs = {
        "queries": base / "groupE" / "none.json",
        "core": base / "groupE" / "core.json",
        "full": base / "groupE" / "full_qlever.json",
    }
    scores, detected = {}, defaultdict(dict)
    for profile, path in runs.items():
        data = load(path)
        scores[profile] = {"detected": data["detected"], "total": data["total"], "source": rel(path)}
        for mutation in data["mutations"]:
            key = f"{mutation['id']}|{mutation['representation']}"
            detected[key][profile] = mutation["detected"]
            detected[key]["element"] = mutation["vcfElement"]
            if profile == "full":
                by_queries = mutation["detected"] and not mutation.get("detectedByShacl")
                by_vcf_core = any(str(v[2]).startswith(VCF_CORE_SHAPES)
                                  for v in mutation.get("newShaclViolations") or [])
                detected[key]["vcfCore"] = bool(by_queries or by_vcf_core)
    scores["vcfCore"] = {"detected": sum(row["vcfCore"] for row in detected.values()),
                         "total": len(detected), "source": rel(runs["full"]),
                         "derived": "full SHACL profile, vcfcv shapes only"}
    scores = {k: scores[k] for k in ("queries", "core", "vcfCore", "full")}
    pyshacl = load(base / "groupE" / "full_pyshacl.json")
    assert {(m["id"], m["representation"], m["detected"]) for m in pyshacl["mutations"]} == {
        (m["id"], m["representation"], m["detected"]) for m in load(runs["full"])["mutations"]}
    classes = defaultdict(lambda: Counter())
    for key, row in detected.items():
        if not row["queries"]:  # only the classes the queries miss
            mutation_class = key.split("|")[0]
            classes[mutation_class]["total"] += 1
            for profile in ("core", "vcfCore", "full"):
                classes[mutation_class][profile] += int(row[profile])
    controls = {c["representation"]: c["shaclStatus"] for c in load(runs["full"])["controls"]}
    return {
        "scores": scores,
        "engines": {"pyshaclMinutes": minutes_of(base / "groupE" / "full_pyshacl.time"),
                    "qleverMinutes": minutes_of(base / "groupE" / "full_qlever.time")},
        "controls": controls,
        "missedByQueries": [
            {"class": name, "mutations": c["total"], "core": c["core"], "vcfCore": c["vcfCore"], "full": c["full"]}
            for name, c in sorted(classes.items())
        ],
        "complete": complete_shacl(base / "complete_shacl"),
    }


def minutes_of(time_file: Path) -> float:
    """Wall time from a /usr/bin/time -v report, in minutes."""
    clock = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)", time_file.read_text()).group(1)
    seconds = 0.0
    for part in clock.split(":"):
        seconds = seconds * 60 + float(part)
    return round(seconds / 60, 1)


def complete_shacl(run: Path) -> dict:
    """The SHACL-SPARQL constraints of the full SHACL profile on the complete HG005 VCF graph, on QLever."""
    report = load(run / "report.json")
    return {"constraints": report["constraintCount"],
            "passed": sum(c["status"] == "PASS" for c in report["constraints"]),
            "violations": report["bySeverity"].get("Violation", 0),
            "warnings": report["bySeverity"].get("Warning", 0),
            "triples": report["inputTriples"], "typing": report["rdfsTypingTriples"],
            "indexMinutes": round(report["indexSeconds"] / 60), "queryMinutes": round(report["querySeconds"] / 60),
            "wallMinutes": minutes_of(run / "run.time"),
            "peakGb": round(int(re.search(r"Maximum resident set size \(kbytes\): (\d+)",
                                          (run / "run.time").read_text()).group(1)) / 1e6, 1),
            "parts": max(c.get("parts") or 0 for c in report["constraints"]),
            "source": rel(run)}


def real_genome() -> dict:
    """The consumer WGS validation run: NG131FQA1I's first 250,000 records, validated by v3.3.4.

    The paired comparison on QLever, with the default shapes checked in record batches. The
    v3.3.1 run (vcf-bench-2/v331-rerun, on the legacy branch) gave the same result. The v3.1.0 runs on the same slice, which the
    supplement cites for the oracle's corrections, are on the legacy branch.
    """
    report = Path(glob.glob(str(V334 / "results" / "consumer_wgs__NG131FQA1I__first250000" / "out"
                                / "run_metrics" / "*" / "reports" / "validation" / "NG131FQA1I_first250000"))[0])
    shacl = load(report / "shacl.json")
    sample, records = re.fullmatch(r"(.+)_first(\d+)", report.name).groups()
    return {
        "sample": sample, "records": int(records),
        "triples": load(report / "rdf-validation.json")["tripleCount"],
        "queries": [{"query": q, "status": r["status"]}
                    for q, r in sorted(load(report / "comparison.json")["queries"].items())],
        "shacl": {"status": shacl["status"], "violations": shacl["violationCount"],
                  "advisories": shacl["advisoryCount"], "batches": shacl["batches"],
                  "workers": shacl["workers"], "minutes": round(shacl["wallSeconds"] / 60)},
        "source": rel(report),
    }


# ---------------------------------------------------------------------------
# Conversion cost
# ---------------------------------------------------------------------------
def sample_ladder_records() -> int:
    """The sample ladder's record count, from its derived inputs' names (1000G_<n>r_s<k>)."""
    counts = {int(m.group(1)) for c in fd.summary()["cells"]
              if c["experiment"] == "03_sample_representation" and c["branch"] == "live"
              for m in [re.search(r"_(\d+)r_s\d+\.vcf", " ".join(c.get("command") or []))] if m}
    assert len(counts) == 1, counts
    return counts.pop()


def scaling() -> dict:
    ladder = fd.records_ladder()
    storage = {
        key: {mode: {"peakBytes": st.mean(v[0] for v in runs),
                     "wallSeconds": st.mean(v[1] for v in runs),
                     "triples": runs[0][2]}
              for mode, runs in modes.items()}
        for key, modes in fd.storage_modes().items()
    }
    return {
        "records": {"rungs": ladder["rungs"], "median": ladder["median"],
                    "meanWall": [st.mean(ladder["runs"][n]["wall"]) for n in ladder["rungs"]],
                    "replicates": len(ladder["runs"][ladder["rungs"][0]]["wall"]),
                    "wholeFileRecords": fd.HG005_WHOLE_RECORDS},
        "storage": storage,
        "samples": {**fd.sample_ladder(), "records": sample_ladder_records()},
        "corpus": fd.corpus_rows(),
    }


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
REGIONAL = V331["vcf-bench-1"] / "14_regional_access"


def regional() -> dict:
    """Median over questions of each question's median per arm and window size."""
    out = {}
    for graph in ("small", "slice"):
        path = REGIONAL / graph / "out" / "regional.csv"
        times = defaultdict(list)
        executions = failures = disagreements = 0
        for row in fd.tidy(path):
            executions += 1
            failures += row["status"] != "OK"
            disagreements += row["agrees_with_reference"] != "True"
            if row["status"] == "OK":
                times[(row["arm"], int(row["window_size"]), row["query_id"])].append(
                    float(row["wall_seconds"]))
        per_arm = defaultdict(lambda: defaultdict(list))
        for (arm, size, _query), values in times.items():
            per_arm[arm][size].append(st.median(values))
        meta = load(path.with_name("regional.json"))
        setup = meta.get("setup") or {}
        windows = load(path.with_name("windows.json"))
        out[graph] = {
            "records": windows["totalRecords"], "questions": len(meta["queries"]),
            "windowsPerSize": windows["windowsPerSize"], "scanWindowsPerSize": meta["scanWindowsPerSize"],
            "replicates": meta["replicates"],
            "ms": {arm: {str(size): round(1000 * st.median(v), 2) for size, v in sorted(sizes.items())}
                   for arm, sizes in per_arm.items()},
            "executions": executions, "failures": failures, "disagreements": disagreements,
            "setupSeconds": {
                "qlever": setup.get("engineSetupSeconds", {}).get("qlever"),
                "bgzipAndTabix": (setup.get("vcfIndex") or {}).get("totalSetupSeconds"),
            },
        }
    return out


def qlever_scale_cells() -> list[Path]:
    """The v3.3.4 QLever cells on one million records and on the complete HG005 VCF."""
    return sorted((c for d in SCALE_QLEVER for c in d.glob("*__qlever__*__core__r*")), key=lambda c: c.name)


def scale_cells() -> list[Path]:
    """The reported retrieval cells: QLever and native Comunica, both from the v3.3.4 rerun."""
    return sorted(qlever_scale_cells() + list(SCALE_NATIVE.glob("*__*__core__r*")), key=lambda c: c.name)


def scale_rows() -> list[tuple[Path | None, dict]]:
    """Per-query retrieval rows of the reported cells, each with the retrieval.csv it came from.

    The one-million-record QLever cells have no retrieval.csv, so the QLever rows are aggregated
    from the cells with the function that wrote each archived retrieval.csv.
    """
    qlever = scale_retrieval.aggregate([r for c in qlever_scale_cells() for r in scale_retrieval.cell_rows(c)])
    rows = [(None, {k: str(v) for k, v in r.items()}) for r in qlever]
    return rows + [(SCALE_NATIVE / "retrieval.csv", r) for r in fd.tidy(SCALE_NATIVE / "retrieval.csv")]


def scale() -> dict:
    rows = []
    for path, row in scale_rows():
        status = row["statuses"]
        # A successful wrapper exit need not be a completed query response: v3.3.1
        # recorded native HDT Q5's truncated !TIMEDOUT! response as a pass. Since v3.3.2 the
        # runner records a timeout as a failure, which is named a timeout here as well.
        if row["engine"] != "qlever":
            responses = list(path.parent.glob(
                f"{row['scale']}__{row['engine']}__*/out/run_metrics/*/reports/validation/*/raw/"
                f"{row['engine']}/{row['query_id']}.sparql.json"))
            if len(responses) != int(row["replicates"]):
                raise ValueError(f"Missing native query response: {row['engine']} {row['query_id']}")
            for response in responses:
                raw = response.read_text(encoding="utf-8")
                if "!TIMEDOUT!" in raw:
                    status = "TIMEOUT"
                elif status == "PASS":
                    try:
                        json.loads(raw)["results"]["bindings"]
                    except (json.JSONDecodeError, KeyError):
                        status = "INVALID_RESULT"
        rows.append({
            "scale": row["scale"], "engine": row["engine"], "artifact": row["artifact"],
            "query": row["query_id"], "status": status, "reportedStatus": row["statuses"],
            "seconds": float(row["median_query_seconds"]) if row["median_query_seconds"] and status == "PASS" else None,
            "setup": float(row["median_setup_seconds"]) if row["median_setup_seconds"] else None,
        })
    return {"rows": rows, "sources": [rel(d) for d in SCALE_QLEVER], "nativeSource": rel(SCALE_NATIVE),
            "version": SCALE_VERSION}


def sparql_binding_multiset(result: dict) -> Counter:
    """Compare raw answers without row-order or numeric datatype differences.

    Native runs that stop early have no consolidated sparql.json. Their complete
    raw answers can still be compared with a QLever run whose normalized answers
    were checked against the source VCF. Preserve duplicate rows and RDF terms.
    """
    numeric = {"integer", "int", "long", "decimal", "double", "float", "nonNegativeInteger",
               "positiveInteger", "unsignedInt", "unsignedLong", "short", "byte"}

    def term(value):
        datatype = value.get("datatype", "")
        if datatype.startswith("http://www.w3.org/2001/XMLSchema#") and datatype.split("#")[-1] in numeric:
            return ("number", Decimal(value["value"]))
        return (value["type"], value["value"], value.get("xml:lang", ""), datatype)

    return Counter(tuple(sorted((key, term(value)) for key, value in row.items()))
                   for row in result["results"]["bindings"])


def scale_comparison() -> dict:
    """Per-query completion and stage costs, directly from the scale run reports.

    Missing engine/scale combinations are explicitly unmeasured, never zero-time
    successes or failures. Query totals follow the paper's sum-of-medians rule;
    decoding and indexing use separate replicate medians (not a single timed run).
    """
    groups = defaultdict(list)
    references = {}
    for cell in (c for c in qlever_scale_cells() if "__qlever__nt_gz__" in c.name):
        report = next(cell.glob("out/run_metrics/*/reports/validation/*/summary.json")).parent
        references.setdefault(cell.name.split("__")[0], report)
    for cell in scale_cells():
        scale_id, engine, artifact_id, _, _ = cell.name.split("__")
        artifact = {"nt_gz": "nt.gz"}.get(artifact_id, artifact_id)
        report = next(cell.glob("out/run_metrics/*/reports/validation/*/summary.json")).parent
        summary = load(report / "summary.json")
        bench = load(cell / "bench.json")
        command = bench["command"]
        timings = {r["query_id"]: r for r in fd.tidy(report / "benchmark.csv") if r["engine"] == engine}
        parser = load(report / "parser.json")
        normalized = load(report / "sparql.json") if engine == "qlever" else None
        reference = references[scale_id]
        reference_parser = load(reference / "parser.json")
        reference_answers = load(reference / "sparql.json")
        queries = []
        for q, label in fd.QUERIES:
            execution = summary.get("queryExecutions", {}).get(q, {})
            timing = timings[q]
            error = execution.get("error", "")
            response = report / "raw" / engine / f"{q}.sparql.json"
            raw = response.read_text(encoding="utf-8")
            agrees = None
            if "!TIMEDOUT!" in raw:
                status = "TIMEOUT"
            elif "Connection refused" in error or "Connection reset by peer" in error:
                status = "ENDPOINT_UNAVAILABLE"
            elif "endpoint was lost" in error:
                # Since v3.3.2: the engine died during this query, and the endpoint was restarted for the next one.
                status = "CRASHED"
            elif timing["status"] != "PASS":
                status = "EXECUTION_FAILED"
            else:
                # Parsing must succeed even when the wrapper reports PASS.
                answer = sparql_binding_multiset(json.loads(raw))
                if engine == "qlever":
                    agrees = q in normalized and q in parser and normalized[q] == parser[q]
                else:
                    reference_raw = load(reference / "raw" / "qlever" / f"{q}.sparql.json")
                    agrees = (answer == sparql_binding_multiset(reference_raw)
                              and parser[q] == reference_parser[q] == reference_answers[q])
                status = "PASS" if agrees else "MISMATCH"
            queries.append({"query": q, "label": label, "status": status,
                            "reportedStatus": timing["status"], "answerAgrees": agrees,
                            "seconds": float(timing["wall_seconds"]), "error": error,
                            "restartSeconds": execution.get("endpointRestartSeconds"),
                            "source": rel(response)})
        groups[(scale_id, engine, artifact)].append({
            "source": rel(report), "status": summary["status"],
            "host": bench["host"], "image": bench["image_ref"],
            "nodeHeapMb": int(command[command.index("--node-heap-mb") + 1]) if "--node-heap-mb" in command else None,
            "records": parser["totalRecords"], "queries": queries,
            "decodeSeconds": load(report / "materialization.json")["wallSeconds"],
            "indexSeconds": summary["benchmark"]["engineSetupSeconds"][engine],
        })

    paths = [("qlever", "nt.gz"), ("qlever", "hdt"), ("qlever", "cottas"),
             ("hdt", "hdt"), ("cottas", "cottas")]
    cells, stages, graphs = [], [], []
    for scale_id in ("r1000000", "whole"):
        manifest = load(RESULTS / "vcf-bench-3" / "scale-store-manifests" / f"{scale_id}.manifest.json")
        records = groups[(scale_id, "qlever", "nt.gz")][0]["records"]
        graphs.append({"scale": scale_id, "records": records, "triples": manifest["triples"]})
        for engine, artifact in paths:
            runs = groups[(scale_id, engine, artifact)]
            questions = []
            for i, (q, label) in enumerate(fd.QUERIES):
                measured = [r["queries"][i] for r in runs]
                statuses = {m["status"] for m in measured}
                status = next(iter(statuses)) if len(statuses) == 1 else "MIXED" if statuses else "NOT_RUN"
                values = [m["seconds"] for m in measured]
                questions.append({"query": q, "label": label, "status": status,
                                  "seconds": st.median(values) if values else None,
                                  "minSeconds": min(values) if values else None,
                                  "maxSeconds": max(values) if values else None,
                                  "sources": [m["source"] for m in measured]})
            cells.append({"scale": scale_id, "engine": engine, "artifact": artifact,
                          "records": records, "triples": manifest["triples"], "replicates": len(runs),
                          "completed": sum(q["status"] == "PASS" for q in questions) if runs else None,
                          "total": len(questions), "queries": questions, "runs": runs})
            if scale_id == "whole" and engine == "qlever":
                for stage, values in (("Decode to N-Triples", [r["decodeSeconds"] for r in runs]),
                                      ("Build QLever index", [r["indexSeconds"] for r in runs]),
                                      ("Run all queries", [sum(q["seconds"] for q in r["queries"]) for r in runs])):
                    if not all(q["status"] == "PASS" for q in questions):
                        raise ValueError(f"Incomplete QLever workload: {scale_id} {artifact}")
                    seconds = (sum(q["seconds"] for q in questions) if stage == "Run all queries"
                               else st.median(values))
                    stages.append({"artifact": artifact, "stage": stage, "seconds": seconds,
                                   "minSeconds": min(values), "maxSeconds": max(values),
                                   "replicates": len(runs), "sources": [r["source"] for r in runs]})
    return {"cells": cells, "graphs": graphs, "wholeStages": stages,
            "sources": [rel(d) for d in SCALE_QLEVER], "nativeSource": rel(SCALE_NATIVE),
            "version": SCALE_VERSION}


def qlever_cost_by_size() -> list[dict]:
    """The thirteen questions' QLever time per graph size, as the sum of per-question medians.

    The two smaller graphs ran on vcf-bench-1 (13_query_cost, N-Triples), the two
    larger on vcf-bench-3 (16_scale_retrieval, gzip N-Triples).
    """
    series = []
    for size in ("small", "large"):
        times, triples = defaultdict(list), None
        for rep_dir in sorted((fd.B1 / "13_query_cost").glob(f"{size}__r*")):
            for report in rep_dir.glob("out/run_metrics/*/reports/validation/*"):
                if "__" in report.name:  # the HDT and COTTAS validations
                    continue
                triples = load(report / "rdf-validation.json")["tripleCount"]
                for row in fd.tidy(report / "benchmark.csv"):
                    if row["engine"] == "qlever" and row["query_id"] in fd.QIDS and row["status"] == "PASS":
                        times[row["query_id"]].append(float(row["wall_seconds"]))
        series.append({"graph": size, "host": "vcf-bench-1", "triples": triples,
                       "seconds": sum(st.median(v) for v in times.values())})
    manifests = RESULTS / "vcf-bench-3" / "scale-store-manifests"
    rows = scale()["rows"]
    for name, manifest in (("r1000000", "r1000000"), ("whole", "whole")):
        seconds = [r["seconds"] for r in rows
                   if r["scale"] == name and r["engine"] == "qlever" and r["artifact"] == "nt.gz"]
        series.append({"graph": name, "host": "vcf-bench-3",
                       "triples": load(manifests / f"{manifest}.manifest.json")["triples"],
                       "seconds": sum(seconds)})
    for row in series:
        row["perMillion"] = row["seconds"] / (row["triples"] / 1e6)
    return series


def retrieval() -> dict:
    data = fd.retrieval()
    return {
        "perQuestion": [
            {"query": qid, "label": label,
             "sparql": st.mean(data["engine_q"][qid]), "parser": st.mean(data["oracle_q"][qid])}
            for qid, label in fd.QUERIES
        ],
        "batch": {"sparql": data["ql_batch"], "setup": data["ql_setup"], "parser": data["parser_batch"]},
        "engines": {e: {"mean": st.mean(r), "min": min(r), "max": max(r), "runs": len(r),
                        "setup": [min(data["small_setup"][e]), max(data["small_setup"][e])]}
                    for e, r in data["engine_runs"].items()},
        "artifacts": {t: st.mean(v) for t, v in data["per_target"].items()},
        "regional": regional(),
        "scale": scale(),
        "scaleComparison": scale_comparison(),
        "costBySize": qlever_cost_by_size(),
        "breakEven": {k: v for k, v in fd.breakeven().items() if k != "conversion_runs"},
    }


# ---------------------------------------------------------------------------
# Shared-input converter comparison (experiment 18; Figure 6, Section S2)
# ---------------------------------------------------------------------------
CONVERTERS = RESULTS / "vcf-bench-1" / "18_converter_comparison"
CONVERTER_NAMES = {"vcf-rdfizer": "VCF-RDFizer", "jvarkit": "JVarkit", "togovar": "TogoVar",
                   "sparqling-genomics": "SPARQLing Genomics", "biointerchange": "BioInterchange"}


def converters() -> dict:
    """Which content questions each converter's graph answers as the oracle does, and its conversion cost."""
    summary = CONVERTERS / "summary"
    outcomes = [{"tool": r["tool"], "input": r["input"], "question": r["question"], "status": r["status"]}
                for r in fd.tidy(summary / "outcomes.csv")]
    runs = defaultdict(list)
    for r in fd.tidy(summary / "conversions.csv"):
        runs[(r["tool"], r["input"])].append(r)
    conversions = [{"tool": tool, "input": data, "replicates": len(rs),
                    "wallSeconds": st.median(float(r["wall_seconds"]) for r in rs),
                    "peakRssGb": max(int(r["peak_rss_kb"]) for r in rs) * 1024 / 1e9,
                    "outputBytes": st.median(int(r["native_output_bytes"]) for r in rs)}
                   for (tool, data), rs in sorted(runs.items())]
    labels = dict(fd.QUERIES)
    questions = sorted({o["question"] for o in outcomes})
    inputs = {"HG005_GRCh38_r100000": "HG005, 100,000 records, one sample",
              "1000G_10000r_s16": "1000 Genomes, 10,000 records, 16 samples"}
    return {"tools": [{"id": k, "name": v} for k, v in CONVERTER_NAMES.items()],
            "inputs": [{"id": k, "label": v} for k, v in inputs.items()],
            "questions": [{"id": q, "label": labels[q]} for q in questions],
            "outcomes": outcomes, "conversions": conversions, "source": rel(CONVERTERS),
            "bioInterchange": biointerchange_comparison(outcomes, conversions)}


# The reviewer-2 follow-up: BioInterchange on the core benchmark's difficult-input VCFs (S2),
# the archived run of benchmarks/converters/bi_followup.sh.
BI_FOLLOWUP = RESULTS / "vcf-bench-1" / "18_converter_comparison-bi-followup"
AWKWARD = RESULTS / "vcf-bench-1" / "benchmarks_outputs" / "09_awkward_inputs"
BI_FIXTURES = {"awkward_half_and_haploid_calls": "Half and haploid calls",
               "awkward_missing_values": "Missing QUAL, FILTER and INFO"}


def biointerchange_comparison(outcomes: list, conversions: list) -> list:
    """Where BioInterchange and VCF-RDFizer differ beyond the shared Q1-Q8 outcomes.

    Rows are (group, aspect, tool) cells. ``assessment`` is ``kept`` (the source is kept or the
    questions agree), ``altered`` (partly), ``lost`` (failed or lost) or ``measured`` (a cost,
    no judgement). Outcome and cost cells are read from the archives; the representation and
    availability cells restate Supplementary Section S2 and the converters README.
    """
    rows = []

    def add(group, aspect, tool, value, assessment, source=None, detail=""):
        rows.append({"group": group, "aspect": aspect, "tool": CONVERTER_NAMES[tool], "value": value,
                     "assessment": assessment, "detail": detail, "source": source})

    shared = "Shared inputs, Q1–Q8"
    for data, aspect in (("1000G_10000r_s16", "1000 Genomes, 10,000 records"),
                         ("HG005_GRCh38_r100000", "HG005, 100,000 records")):
        for tool in ("biointerchange", "vcf-rdfizer"):
            got = [o["status"] for o in outcomes if o["tool"] == tool and o["input"] == data]
            ok = sum(s == "PASS" for s in got)
            detail = ("Its header document is invalid JSON (an unescaped quotation mark), so the "
                      "header questions Q7 and Q8 cannot be answered.") if tool == "biointerchange" and ok < len(got) else ""
            add(shared, aspect, tool, f"{ok}/{len(got)}", "kept" if ok == len(got) else "altered",
                rel(CONVERTERS / f"compare__{tool}__{data}"), detail)

    difficult = "Difficult-input VCFs, Q1–Q8"
    with (BI_FOLLOWUP / "steps.tsv").open(encoding="utf-8") as handle:
        convert_exit = {r["fixture"]: int(r["exit"]) for r in csv.DictReader(handle, delimiter="\t")
                        if r["step"] == "convert"}
    for fixture, aspect in BI_FIXTURES.items():
        if convert_exit.get(fixture, 0) != 0:
            add(difficult, aspect, "biointerchange", f"crash (exit {convert_exit[fixture]})", "lost",
                rel(BI_FOLLOWUP / "fixtures" / fixture),
                "Segmentation fault on the first record: no output, so no question can be answered.")
        else:
            got = fd.tidy(BI_FOLLOWUP / "fixtures" / fixture / "compare" / "comparison.csv")
            ok = sum(r["status"] == "PASS" for r in got)
            add(difficult, aspect, "biointerchange", f"{ok}/{len(got)}", "kept" if ok == len(got) else "altered",
                rel(BI_FOLLOWUP / "fixtures" / fixture),
                "Calls with a missing allele (./1, . and ./.) lose their genotype and read depth." if ok < len(got) else "")
        reports = list(AWKWARD.glob(f"{fixture}/out/run_metrics/*/reports/validation/{fixture}/comparison.json"))
        if len(reports) != 1:
            raise ValueError(f"Expected one VCF-RDFizer comparison for {fixture}, got {len(reports)}")
        got = load(reports[0])["queries"]
        q8 = [q for q in got if q[:3] in {f"q0{i}" for i in range(1, 9)}]
        ok = sum(got[q]["status"] == "PASS" for q in q8)
        add(difficult, aspect, "vcf-rdfizer", f"{ok}/{len(q8)}", "kept" if ok == len(q8) else "altered",
            rel(AWKWARD / fixture), "Core benchmark (v3.1.0), converted and validated against the source.")

    graph = "Graph content"
    for aspect, bi, vr in (
            ("Records, alleles, samples", ("blank nodes", "altered",
                                           "No persistent reference across linksets, release views or conversions."),
             ("persistent IRIs", "kept", "")),
            ("Spanning deletion *", ("empty string", "lost", ""),
             ("typed allele", "kept", "vcfc:OverlappingDeletionAllele, with the * kept.")),
            ("##fileformat", ("drops 'VCFv'", "altered", ""), ("as in the file", "kept", ""))):
        add(graph, aspect, "biointerchange", bi[0], bi[1], rel(BI_FOLLOWUP), bi[2])
        add(graph, aspect, "vcf-rdfizer", vr[0], vr[1], None, vr[2])

    cost = "Conversion cost, HG005 slice"
    for tool in ("biointerchange", "vcf-rdfizer"):
        c = next(c for c in conversions if c["tool"] == tool and c["input"] == "HG005_GRCh38_r100000")
        span = ("Its own run summary: every stage, with container start-ups." if tool == "vcf-rdfizer"
                else "time -v around the converter process.")
        add(cost, "Wall time (median of 3)", tool, f"{c['wallSeconds']:.1f} s", "measured", rel(CONVERTERS), span)
        add(cost, "Peak resident memory", tool, f"{c['peakRssGb'] * 1e9 / 2**30:.2f} GiB", "measured", rel(CONVERTERS))
    return rows


# ---------------------------------------------------------------------------
# Use case
# ---------------------------------------------------------------------------
ARMS = {
    "arm1": V331["vcf-bench-1"] / "17_use_case_acmg",
    "arm2": V331["vcf-bench-1"] / "17_use_case_acmg__cohort",
    "arm3": V331["vcf-bench-2"] / "17_use_case_acmg__wgs",
    "arm4": V331["vcf-bench-2"] / "17_use_case_acmg__layered",
}


def reported_cells(arm: Path, prefix: str) -> list[Path]:
    """The cells the paper reports: unsuffixed, so not __phase1, __failed_* or __before_*."""
    return [p for p in sorted(arm.glob(f"{prefix}__*")) if p.is_dir() and "__" not in p.name[len(prefix) + 2:]]


def wall(cells: list[Path]) -> float:
    return sum(load(c / "bench.json")["wrapper_wall_seconds"] for c in cells if (c / "bench.json").exists())


def usecase_inputs(arm: Path) -> dict:
    """Converted files, records and triples, with public annotations counted separately.

    Use the final conversion-stage report, not a counterfactual conversion or
    a sum of intermediate metrics. These are the same v3.3.1 cells as the
    match comparisons and stage-cost reader below; links are excluded.
    """
    groups = defaultdict(Counter)
    for cell in reported_cells(arm, "convert"):
        source = cell.name.split("__", 1)[1]
        group = source if source in ("clinvar", "panel") else "genomes"
        reports = list((cell / "out" / "run_metrics").glob("*/stages/conversion/*.json"))
        if len(reports) != 1:
            raise ValueError(f"Expected one conversion report in {cell}, got {len(reports)}")
        report = load(reports[0])
        if report["exit_code"] != 0:
            raise ValueError(f"Unsuccessful conversion: {reports[0]}")
        groups[group].update(files=1, records=report["sample_representation"]["records"],
                             triples=report["artifacts"]["output_triples"]["TOTAL"])
    return {group: dict(counts) for group, counts in groups.items()}


def stage_costs(arm: Path) -> dict:
    """Seconds per stage: one value for the once-per-arm stages, one per requester otherwise.

    The view is the govern cell. The harness checks a view between that cell and
    the next requester's, so a check is the gap between consecutive govern cells;
    the last requester's gap also holds other work and is not used. Index and
    query are the query cell's setup and median replicate.
    """
    def bench(cell):
        return load(cell / "bench.json")

    def cells(prefix):
        return [c for c in reported_cells(arm, prefix) if (c / "bench.json").exists()]

    govern = sorted(cells("govern"), key=lambda c: bench(c)["started_epoch"])
    out = {"convert": [wall(cells("convert"))], "link": [wall(cells("link"))],
           "view": [], "check": [], "index": [], "query": [], "empty": set()}
    for i, cell in enumerate(govern):
        requester = cell.name.split("__", 1)[1]
        out["view"].append((requester, bench(cell)["wrapper_wall_seconds"]))
        if i + 1 < len(govern):
            out["check"].append((requester, bench(govern[i + 1])["started_epoch"] - bench(cell)["ended_epoch"]))
        summary = load(cell / "out" / "summary.json")
        out.setdefault("released", {})[requester] = (summary["records_released"], summary["triples_released"])
        if summary["records_released"] == 0:
            out["empty"].add(requester)
    for timing in sorted(arm.glob("query/*/timing.json")):
        requester = timing.parent.name
        data = load(timing)
        replicates = data["replicates"]
        replicates = replicates["carriers"] if isinstance(replicates, dict) else replicates
        if requester == "unrestricted":
            out["unrestricted"] = (data["setup_seconds"], st.median(replicates))
            continue
        out["index"].append((requester, data["setup_seconds"]))
        out["query"].append((requester, st.median(replicates)))
    out["triples"] = load(arm / "query" / "unrestricted" / "timing.json")["triples"]
    return out


def stage_cost_table(arm: Path) -> dict:
    """stage_costs() for the site: once-per-arm stages, then one row per requester (Figure S4, Table S11)."""
    costs = stage_costs(arm)
    per = defaultdict(dict)
    for stage in ("view", "check", "index", "query"):
        for requester, seconds in costs[stage]:
            per[requester][stage] = seconds
    for requester, (records, triples) in costs["released"].items():
        per[requester].update(records=records, triples=triples, empty=requester in costs["empty"])
    # The conventional workflow is one cell for all requesters, after the same derived inputs.
    conventional = load(arm / "baseline" / "bench.json")["wrapper_wall_seconds"]
    return {"convert": costs["convert"][0], "link": costs["link"][0], "triples": costs["triples"],
            "conventional": conventional, "requesters": dict(per)}


def usecase() -> dict:
    arms = {}
    for name, arm in ARMS.items():
        comparison = load(arm / "comparison.json")
        # Genomes, ClinVar and the cohort's panel file are reported apart.
        linkers = defaultdict(lambda: defaultdict(Counter))
        for cell in reported_cells(arm, "link"):
            source = cell.name.split("__", 1)[1]
            group = source if source in ("clinvar", "panel") else "genomes"
            for path in cell.glob("out/*.links.json"):
                for linker in load(path).get("linkers", []):
                    linkers[group][linker["id"]]["linked"] += linker.get("linked_subjects") or 0
                    linkers[group][linker["id"]]["eligible"] += linker.get("eligible_records") or 0
        queries = {}
        for timing in sorted(arm.glob("query/*/timing.json")):
            data = load(timing)
            # Arm 1 records one query's replicates; later arms record them per query.
            replicates = data["replicates"]
            if isinstance(replicates, list):
                replicates = {"carriers": replicates}
            queries[timing.parent.name] = {"replicates": replicates, "setup": data["setup_seconds"]}
        with (arm / "grid.tsv").open(encoding="utf-8") as handle:
            grid = list(csv.reader(handle, delimiter="\t"))
        arms[name] = {
            "inputs": usecase_inputs(arm),
            "carriers": {r: {k: v for k, v in c.items() if k in ("baseline", "rdf", "agree")}
                         for r, c in comparison.items() if isinstance(c, dict) and "agree" in c},
            "rare": {r: {k: v for k, v in c.items() if k in ("baseline", "rdf", "agree")}
                     for r, c in (comparison.get("rare") or {}).items() if isinstance(c, dict)},
            "grid": {"participants": grid[0][1:], "rows": {row[0]: [int(x) for x in row[1:]] for row in grid[1:]}},
            "linking": {g: {k: dict(v) for k, v in by.items()} for g, by in linkers.items()},
            "stageSeconds": {
                "convert": wall(reported_cells(arm, "convert")),
                "link": wall(reported_cells(arm, "link")),
                "view": {c.name.split("__")[1]: wall([c]) for c in reported_cells(arm, "govern")},
            },
            "queries": queries,
            "records": {r: {k: v for k, v in c.items() if k in ("baseline", "rdf", "agree")}
                        for r, c in (comparison.get("records") or {}).items() if isinstance(c, dict)},
            "costs": stage_cost_table(arm),
            "source": rel(arm),
        }
    images = {load(c / "bench.json").get("image_ref") for arm in ARMS.values()
              for c in reported_cells(arm, "convert") if (c / "bench.json").exists()}
    return {"arms": arms, "effort": load(ACMG / "effort.json"), "study": study(),
            "convertImages": sorted(images - {None}), "myvariant": myvariant()}


def study() -> dict:
    """The question's fixed inputs: genes, participants, consents and requesters."""
    spec = load(ACMG / "use_case.json")
    regions = load(ACMG / "regions.json")
    return {
        "geneList": regions["gene_list"].split(" (")[0],
        "genes": regions["genes"],
        "coordinates": regions["coordinates"].split(" (")[0],
        "participants": [{"id": p["id"], "source": p["source"]} for p in spec["participants"]],
        "consents": spec["policy"]["consents"],
        "requesters": spec["policy"]["requesters"],
        "restrictedGenes": len(spec["policy"]["secondary_findings"]["genes"]),
        "cohort": len(load(ACMG / "cohort" / "cohort.json")["participants"]),
        "wholeGenome": spec["whole_genome"]["participant"],
    }


def myvariant() -> dict:
    """The live tier: how many rsID links MyVariant.info confirmed, and in how many service responses.

    The v3.3.1 run replays the responses recorded on 2026-09-28 rather than
    requesting them again, so its linker reports 0 requests: count the
    responses it used, live or recorded.
    """
    arm = ARMS["arm1"]
    confirmed = load(arm / "tier1_vs_tier3_myvariant.json")
    requests = sum(len(linker.get("responses") or [])
                   for path in arm.glob("link_myvariant__*/out/*.links.json")
                   for linker in load(path).get("linkers", []))
    return {"genomes": {g: {"rsid": c["tier1_links"], "confirmed": c["tier3_links"]} for g, c in confirmed.items()},
            "requests": requests}


# ---------------------------------------------------------------------------
# Release policies (RQ2): how each scenario's ODRL rules decided each release
# ---------------------------------------------------------------------------
#: Each scenario's case file. generate.py writes policy.ttl beside it (arm 1's into acmg/),
#: and test_use_case.py fails if a committed policy.ttl is not what its case generates.
POLICY_CASES = {
    "arm1": ACMG / "use_case.json",
    "arm2": ACMG / "cohort" / "cohort.json",
    "arm3": ACMG / "wgs" / "case.json",
    "arm4": ACMG / "layered" / "case.json",
}
SCENARIO_TITLES = {
    "arm1": "Gene-span slices of {n} single-sample VCFs",
    "arm2": "{n} 1000 Genomes participants",
    "arm3": "The complete {first} VCF",
    "arm4": "The complete {first} VCF under layered consent",
}
OBO = "http://purl.obolibrary.org/obo/"
POLICY_NS = "https://example.org/policy/acmg-use-case/"
CLINICAL_CARE = OBO + "DUO_0000043"  # generate.py's cohort_rule("DUO:0000043")
NO_PERMISSION = "no-permission"      # the engine's default deny


def acmg_generate():
    """benchmarks/use_case/acmg/generate.py (standard library only), for its DUO terms."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("acmg_generate", ACMG / "generate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def purpose_iri(term: str) -> str:
    return OBO + "DUO_" + term.split(":")[1] if term.startswith("DUO:") else term


def purpose_vocabulary(case: dict) -> dict[str, dict]:
    """The purposes a scenario's evaluation knew, each with its broader term.

    generate.py's DUO_TERMS are the plug-in's bundled DUO subset, term for term
    (arms 1-3 ran with that default); a case's own purposes extend it (arm 4's
    purposes.ttl)."""
    terms = {OBO + term: {"label": label, "broader": OBO + broader} for term, label, broader in re.findall(
        r'obo:(DUO_\d+) rdfs:label "([^"]+)" ; rdfs:subClassOf obo:(DUO_\d+)', acmg_generate().DUO_TERMS)}
    for term in case.get("purposes", []):
        terms[term["iri"]] = {"label": term["label"], "broader": purpose_iri(term["broader"])}
    return terms


def within(purpose: str, term: str, vocabulary: dict) -> bool:
    """The engine's rule: a purpose satisfies a term when it is that term or narrower."""
    while purpose:
        if purpose == term:
            return True
        purpose = vocabulary.get(purpose, {}).get("broader")
    return False


def rule_applies(rule: dict, assignee: str, purpose: str, vocabulary: dict) -> bool:
    """vcf_rdfizer_policies.engine.applies(): the assignee matches, and every constraint holds."""
    if rule["assignees"] and assignee not in rule["assignees"]:
        return False
    if rule["operator"]:
        inside = any(within(purpose, term, vocabulary) for term in rule["purposes"])
        return inside == (rule["operator"] == "isAnyOf")
    return True


def policy_rules(case: dict) -> list[dict]:
    """The rules generate.py writes from a case file, in the order it writes them."""
    policy, requesters = case["policy"], case["policy"]["requesters"]
    findings = policy["secondary_findings"]
    rules = [{"id": "cohort", "kind": "prohibition", "subjects": ["ex:cancer-predisposition", "ex:cohort"],
              "asset": POLICY_NS + "cancer-predisposition", "target": {"kind": "genes", "genes": findings["genes"]},
              "assignees": [], "operator": "isNoneOf", "purposes": [CLINICAL_CARE], "rule": findings["rule"]}]
    for participant, consent in policy["consents"].items():
        rules.append({"id": f"consent-{participant}", "kind": "consent", "subjects": [f"ex:consent-{participant}"],
                      "asset": f"file://{participant}.acmg.vcf", "target": {"kind": "file", "participant": participant},
                      "assignees": [], "operator": "isAnyOf", "purposes": [purpose_iri(t) for t in consent["permits"]],
                      "withdrawn": bool(consent.get("withdrawn"))})
    for i, panel in enumerate(policy.get("purpose_panels", []), 1):
        rules.append({"id": f"outside_panel_{i}", "kind": "prohibition",
                      "subjects": [f"ex:OutsidePanel{i}", f"ex:outside-panel-{i}", f"ex:outside_panel_{i}"],
                      "asset": POLICY_NS + f"outside-panel-{i}", "target": {"kind": "outside-panel", "genes": panel["genes"]},
                      "assignees": [], "operator": "isAnyOf", "purposes": [purpose_iri(panel["purpose"])], "rule": panel["rule"]})
    for region in policy.get("regions", []):
        name = f"region-{region['name'].lower()}"
        rules.append({"id": name.replace("-", "_"), "kind": "prohibition", "subjects": [f"ex:{name}", f"ex:{name.replace('-', '_')}"],
                      "asset": POLICY_NS + name,
                      "target": {"kind": "region", **{k: region[k] for k in ("name", "chrom", "start", "end", "source")}},
                      "assignees": [], "operator": "isNoneOf", "purposes": [purpose_iri(t) for t in region["purposes"]],
                      "rule": region["rule"]})
    for i, variant in enumerate(policy.get("variants", []), 1):
        rules.append({"id": f"variant_{i}", "kind": "prohibition", "subjects": [f"ex:variant-{i}", f"ex:variant_{i}"],
                      "asset": POLICY_NS + f"variant-{i}",
                      "target": {"kind": "variant", **{k: variant[k] for k in ("name", "spdi")}},
                      "assignees": [requesters[who]["assignee"] for who in variant["withheld_from"]],
                      "operator": None, "purposes": [], "rule": variant["rule"]})
    return rules


def policy_statements(path: Path) -> dict[str, dict]:
    """Every top-level statement of a policy file, by its subject, as written (with its comment)."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    out = {}
    for first, last in turtle_statements(text):
        subject = lines[first - 1].split()[0]
        if subject.startswith("@"):
            continue
        start, written = statement_text(lines, first, last)
        out[subject] = {"lines": [start, last], "text": written}
    return out


def release_outcome(cell: Path, rules: list[dict], digest: str) -> dict:
    """One requester's release view: what was released, and which rule decided each withheld record.

    The engine names one reason per record (the first prohibition that covers
    it, else the permission that releases it), so the counts per rule add up to
    the records of the file."""
    summary = load(cell / "out" / "summary.json")
    recorded = re.search(r'vcfp:policyDigest "sha256:([0-9a-f]+)"', (cell / "out" / "manifest.ttl").read_text(encoding="utf-8"))
    if not recorded or recorded.group(1) != digest:
        raise ValueError(f"{cell}: the release used a different policy than the committed one")
    by_asset = {rule["asset"]: rule["id"] for rule in rules}
    effects = defaultdict(lambda: {"released": 0, "withheld": 0})
    for reason, records in summary["reasons"].items():
        verdict, _, why = reason.partition(": ")
        rule = NO_PERMISSION if why == "no permission covers it for this purpose" else by_asset[why.split(" on ", 1)[1].strip("<>")]
        effects[rule][verdict] += records
    if sum(e["released"] for e in effects.values()) != summary["records_released"] or \
            sum(e["withheld"] for e in effects.values()) != summary["records_withheld"]:
        raise ValueError(f"{cell}: the reasons do not add up to the released and withheld records")
    files = [{"participant": group.removeprefix("file://").removesuffix(".acmg.vcf"), "released": g["released"],
              "rule": NO_PERMISSION if g["reason"].endswith("no permission covers it for this purpose")
              else by_asset[g["reason"].split(" on ", 1)[1].strip("<>")],
              "recordsReleased": g["records_released"], "recordsWithheld": g["records_withheld"]}
             for group, g in sorted(summary["groups"].items())]
    return {"released": summary["records_released"], "withheld": summary["records_withheld"],
            "triplesReleased": summary["triples_released"], "triplesWithheld": summary["triples_withheld"],
            "effects": dict(effects), "files": files, "source": rel(cell / "out")}


#: The conventional workflow's version of each piece of the policy, as blocks of
#: baseline_carriers.py found by their own comments and definitions (start, end exclusive),
#: so a shifted line cannot misplace them.
CONVENTIONAL_BLOCKS = {
    "purposes": ("# DUO: disease-specific research (DS)", "COLUMNS = ["),
    "within": ("def within(", "def classification("),
    "overlaps": ("def overlaps(", "def carriers("),
    "consent": ('    consent = policy["consents"][carrier["participant"]]', "    # The secondary-findings rule"),
    "cohort": ("    # The secondary-findings rule", "    # Arm 4: a purpose limited to a gene panel"),
    "outside-panel": ("    # Arm 4: a purpose limited to a gene panel", "    # A region is coordinates"),
    "region": ("    # A region is coordinates", "    # A named variant"),
    "variant": ("    # A named variant", "    return True"),
}


def conventional_code() -> dict:
    """Each rule as the conventional workflow's hand-written Python applies it (baseline_carriers.py's
    released()), with the lines the page links to. The script reads the same case file as
    generate.py, never the RDF or the policy."""
    path = ACMG / "baseline_carriers.py"
    lines = path.read_text(encoding="utf-8").splitlines()

    def find(marker: str, after: int = 0) -> int:
        found = [i for i, line in enumerate(lines) if i >= after and line.startswith(marker)]
        if not found:
            raise ValueError(f"{rel(path)}: no line starts with {marker!r}")
        return found[0]

    code = {}
    for name, (start_marker, end_marker) in CONVENTIONAL_BLOCKS.items():
        start = find(start_marker)
        end = find(end_marker, start + 1)
        while not lines[end - 1].strip():
            end -= 1
        code[name] = {"lines": [start + 1, end], "text": "\n".join(lines[start:end]) + "\n"}
    return {"script": rel(path), "driver": rel(ACMG / "baseline.sh"), "derive": rel(ACMG / "derive.sh"), "code": code}


def policies() -> dict:
    """For each scenario: its purposes, its rules (as data and as the Turtle that ran), and for
    each requester which rules applied and what each one withheld, through to the ClinVar
    matches the requester's query returned. Checked against the engine's own records.
    Alongside: the conventional workflow's version of each rule, and both routes' stage times."""
    import hashlib
    scenarios = []
    for arm_id, case_path in POLICY_CASES.items():
        arm, case = ARMS[arm_id], load(case_path)
        policy_path = case_path.parent / "policy.ttl"
        digest = hashlib.sha256(policy_path.read_bytes()).hexdigest()
        vocabulary = purpose_vocabulary(case)
        statements = policy_statements(policy_path)
        rules = policy_rules(case)
        for rule in rules:
            parts = sorted((statements[s] for s in rule.pop("subjects")), key=lambda s: s["lines"][0])
            rule["turtle"] = "\n".join(p["text"].rstrip("\n") for p in parts) + "\n"
            rule["lines"] = [p["lines"] for p in parts]
        comparison = load(arm / "comparison.json")
        requesters = []
        for requester, request in case["policy"]["requesters"].items():
            assignee, purpose = request["assignee"], purpose_iri(request["purpose"])
            outcome = release_outcome(arm / f"govern__{requester}", rules, digest)
            applies = {rule["id"]: rule_applies(rule, assignee, purpose, vocabulary) for rule in rules}
            # The site's reading of the policy must agree with the engine's decisions.
            for rule in rules:
                effect = outcome["effects"].get(rule["id"], {})
                if (effect.get("withheld") and rule["kind"] == "prohibition" or effect.get("released")) and not applies[rule["id"]]:
                    raise ValueError(f"{arm_id} {requester}: {rule['id']} decided records but does not apply")
            for f in outcome["files"]:
                consent = next(r for r in rules if r["id"] == f"consent-{f['participant']}")
                if f["released"] != (applies[consent["id"]] and not consent["withdrawn"]):
                    raise ValueError(f"{arm_id} {requester}: {f['participant']}'s file decision disagrees with its consent")
            requesters.append({
                "id": requester, "assignee": assignee, "purpose": purpose,
                "label": assignee.rstrip("/").rsplit("/", 1)[1].replace("-", " ").capitalize(),
                "applies": applies, **outcome,
                "matches": {k: comparison[requester][k] for k in ("rdf", "baseline", "agree")},
                "records": {k: comparison["records"][requester][k] for k in ("rdf", "baseline", "agree")},
            })
        if {f"govern__{r['id']}" for r in requesters} != {c.name for c in reported_cells(arm, "govern")}:
            raise ValueError(f"{arm_id}: the case's requesters are not the released views")
        participants = [p["id"] for p in case["participants"]]
        scenarios.append({
            "id": arm_id, "number": int(arm_id[-1]),
            "title": SCENARIO_TITLES[arm_id].format(n=words(len(participants)) if len(participants) < 10 else len(participants),
                                                    first=participants[0]),
            "question": case["question"], "participants": participants,
            "policyFile": rel(policy_path), "policyDigest": digest,
            "purposes": [{"iri": iri, **term} for iri, term in vocabulary.items()],
            "purposeFile": rel(case_path.parent / "purposes.ttl") if case.get("purposes") else None,
            "rules": rules, "requesters": requesters,
            "withoutPolicy": {k: comparison["unrestricted"][k] for k in ("rdf", "baseline", "agree")},
            "costs": stage_cost_table(arm),
        })
    return {"scenarios": scenarios, "conventional": conventional_code(), "source": rel(ACMG)}


# ---------------------------------------------------------------------------
# Facts: every number the page's prose quotes, formatted once, here
# ---------------------------------------------------------------------------
WORDS = ("no one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
# Names of the Data Use Ontology terms the simulated consents use.
DUO = {"DUO:0000006": "health research", "DUO:0000007": "disease-specific research",
       "DUO:0000042": "general research", "DUO:0000043": "clinical care"}


def words(n: int) -> str:
    return WORDS[n] if 0 <= n < len(WORDS) else f"{n:,}"


def millions(x: float) -> str:
    return f"{x / 1e6:.{2 if x < 1e6 else 1 if x < 1e8 else 0}f}M"


def short(n: int) -> str:
    """10000 -> 10k, 1000000 -> 1M."""
    return f"{n // 10**6}M" if n % 10**6 == 0 else f"{n // 1000}k" if n % 1000 == 0 else f"{n:,}"


def span(values, digits: int = 1) -> str:
    lo, hi = (f"{x:.{digits}f}" for x in (min(values), max(values)))
    return lo if lo == hi else f"{lo}–{hi}"


def listing(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def facts(d: dict) -> dict[str, str]:
    campaign, fidelity, scaling, retrieval, usecase, conv = (
        d[k] for k in ("campaign", "fidelity", "scaling", "retrieval", "usecase", "converters"))
    v, mutation, real = fidelity["validation"], fidelity["mutation"], fidelity["realGenome"]
    records, samples, storage = scaling["records"], scaling["samples"], scaling["storage"]
    arms, effort, study = usecase["arms"], usecase["effort"], usecase["study"]
    out = {}

    version = lambda image: "v" + image.rsplit(":", 1)[1]  # noqa: E731
    out["campaignImage"] = campaign["image"]
    out["campaignVersion"] = version(campaign["image"])
    out["cells"] = f"{campaign['totals']['cells']:,}"
    out["campaignHosts"] = words(len(campaign["hosts"]))
    out["useCaseVersion"] = listing([version(i) for i in usecase["convertImages"]])
    # The archive release this site belongs to, as CITATION.cff records it.
    out["archiveVersion"] = re.search(r"^version:\s*(\S+)", (ROOT / "CITATION.cff").read_text(encoding="utf-8"), re.M)[1]

    # Fidelity
    total = sum(v["comparisons"].values())
    out["questions"] = words(len(retrieval["perQuestion"]))
    out["qRange"] = f"Q1–Q{len(retrieval['perQuestion'])}"
    out["comparisonsEqual"] = f"{v['comparisons']['PASS']:,}"
    out["comparisons"] = f"{total:,}"
    out["comparisonsOther"] = words(total - v["comparisons"]["PASS"])
    scores = mutation["scores"]
    out["faults"] = f"{scores['queries']['total']:,}"
    out["faultsMissed"] = f"{scores['queries']['total'] - scores['queries']['detected']:,}"
    out["faultClasses"] = words(len(mutation["missedByQueries"]))
    # The release whose validator produced group E and the complete-graph SHACL run.
    out["shaclVersion"] = RQ1_VERSION
    out["rq1Version"] = RQ1_VERSION
    out["coreVersion"] = CORE_VERSION
    out["completeGraphVersion"] = COMPLETE_GRAPH_VERSIONS[0]
    out["completeGraphVersions"] = listing(list(COMPLETE_GRAPH_VERSIONS))
    out["nativeVersion"] = NATIVE_VERSION
    out["scaleVersion"] = SCALE_VERSION
    out["faultsVcfCore"] = words(scores["vcfCore"]["detected"] - scores["queries"]["detected"])
    out["faultsAgreement"] = words(scores["full"]["detected"] - scores["vcfCore"]["detected"])
    out["shaclPyshaclMinutes"] = f"{mutation['engines']['pyshaclMinutes']:.1f}"
    out["shaclQleverMinutes"] = f"{mutation['engines']['qleverMinutes']:.1f}"
    complete = mutation["complete"]
    out["completeShaclConstraints"] = str(complete["constraints"])
    out["completeShaclTriples"] = f"{complete['triples'] / 1e6:.1f}M"
    out["completeShaclIndexMinutes"] = str(complete["indexMinutes"])
    out["completeShaclQueryMinutes"] = str(complete["queryMinutes"])
    out["completeShaclPeakGb"] = f"{complete['peakGb']:.1f}"
    out["shaclMaxTriples"] = millions(v["shacl"]["maxTriples"])
    out["realSample"] = real["sample"]
    out["realRecords"] = f"{real['records']:,}"
    out["realTriples"] = millions(real["triples"])
    out["validations"] = words(v["validations"]) if v["validations"] < len(WORDS) else str(v["validations"])
    out["invariants"] = f"{v['invariants'].get('PASS', 0):,}"
    for label, title in FIDELITY_GROUPS.items():
        out[f"fidelity{label}"] = f"{label}. {title}"

    # Use case
    sources = Counter(p["source"].split()[0] for p in study["participants"])
    out["geneList"] = study["geneList"]
    out["genes"] = str(study["genes"])
    out["ensembl"] = study["coordinates"]
    out["requesters"] = words(len(study["requesters"]))
    out["arm1Genomes"] = words(len(study["participants"]))
    out["arm1Sources"] = listing([f"{words(n)} {name}" for name, n in sources.most_common()])
    out["cohort"] = str(study["cohort"])
    out["wholeGenome"] = study["wholeGenome"]
    out["restrictedGenes"] = str(study["restrictedGenes"])
    out["consents"] = "; ".join(
        f"{pid} " + ("withdrew" if c.get("withdrawn") else
                     "consents to " + listing([DUO.get(term, term) for term in c["permits"]]))
        for pid, c in study["consents"].items())
    # The whole genome against the same participant's arm-1 file, by linked records.
    linked = {arm: sum(load(path)["records"] for path in
                       (ROOT / arms[arm]["source"]).glob(f"link__{study['wholeGenome']}/out/*.links.json"))
              for arm in ("arm1", "arm3")}
    fold = linked["arm3"] / linked["arm1"]
    out["wholeGenomeFold"] = f"{float(f'{fold:.2g}'):,.0f}"
    grid = arms["arm1"]["grid"]
    column = grid["participants"].index(study["wholeGenome"])
    same = all(grid["rows"][r][column] == c["rdf"] for r, c in arms["arm3"]["carriers"].items())
    out["wholeGenomeAgreement"] = "equals" if same else "differs from"
    queries = {arm: a["queries"]["unrestricted"] for arm, a in arms.items()}
    out["queryReplicates"] = words(len(queries["arm1"]["replicates"]["carriers"]))
    out["queryMinutes"] = span([st.median(q["replicates"]["carriers"]) / 60 for q in queries.values()])
    out["wholeGenomeIndexMinutes"] = f"{queries['arm3']['setup'] / 60:.0f}"
    code_only = [s for s in effort["scenarios"]
                 if not any(e["added"] or e["removed"] for f, e in s["edits"]["baseline"].items() if "(data)" not in f)]
    out["dataEdits"] = f"{words(len(code_only))} of {words(len(effort['scenarios']))}"
    for route in ("rdf", "baseline"):
        # "of which ... (data)" lines belong to the file listed before them.
        lines, last = {}, None
        for name, n in effort["inventory"][route].items():
            if name.startswith("of which"):
                lines[last] -= n
            elif "(data)" not in name and n:
                lines[last := name] = n
        out[f"{route}Rules"] = (f"{sum(lines.values())} lines ("
                                + ", ".join(f"{f} {n}" for f, n in lines.items()) + ")")
    mv = usecase["myvariant"]
    out["myvariantGenomes"] = words(len(mv["genomes"]))
    out["myvariantShare"] = span([100 * g["confirmed"] / g["rsid"] for g in mv["genomes"].values()], 0) + "%"
    out["myvariantRequests"] = str(mv["requests"])
    # All four scenarios (Scenario 4 adds the participant's own physician as a requester); the data
    # keys keep the harness's name for a scenario, "arm".
    out["scenarios"] = words(len(arms))
    out["armsAgree"] = words(sum(all(c["agree"] for c in a["carriers"].values()) for a in arms.values()))
    out["arm4Participant"] = arms["arm4"]["grid"]["participants"][0]
    out["arm4Requesters"] = words(sum(r != "unrestricted" for r in arms["arm4"]["carriers"]))
    agree = [name for name, a in arms.items() if all(c["agree"] for c in a["records"].values())]
    differ = {name: a["records"] for name, a in arms.items() if name not in agree}
    out["recordArmsAgree"] = "Scenarios " + listing([n[3:] for n in agree])
    out["recordArmsDiffer"] = listing([f"Scenario {n[3:]}" for n in differ])
    out["recordExtra"] = listing([f"{c['rdf'] - c['baseline']:,}" for a in differ.values() for c in a.values()
                                  if not c["agree"]])
    # Query time of every non-empty release view, over all arms (Section S5.4).
    seconds = [r["query"] for a in arms.values() for r in a["costs"]["requesters"].values()
               if r.get("query") and not r.get("empty")]
    out["querySeconds"] = f"{min(seconds):.0f}–{max(seconds):.0f}"
    # The conventional workflow's one run per scenario, against the RDF workflow's conversion and linking.
    conventional = [a["costs"]["conventional"] for a in arms.values()]
    convert_link = [(a["costs"]["convert"] + a["costs"]["link"]) / 60 for a in arms.values()]
    out["conventionalSeconds"] = f"{min(conventional)}–{max(conventional)}"
    out["convertLinkMinutes"] = f"{min(convert_link):.1f}–{max(convert_link):.0f}"
    # Run records hold whole seconds, so the ratio allows the conventional run one more second.
    fold = min(60 * m / (s + 1) for m, s in zip(convert_link, conventional))
    out["conventionalFold"] = f"{int(fold // 10 * 10)}"

    # Conversion
    rss_gb = [kb * 1024 / 1e9 for kb in records["median"]["rss"]]
    out["recordsFold"] = f"{records['rungs'][-1] / records['rungs'][0]:,.0f}"
    out["ladder"] = listing([short(n) for n in records["rungs"][:-1]])
    out["ladderReplicates"] = words(records["replicates"])
    out["wholeRecords"] = f"{records['wholeFileRecords'] / 1e6:.2f}M"
    out["rssLow"], out["rssHigh"] = f"{min(rss_gb):.1f}", f"{max(rss_gb):.1f}"
    out["diskCut"] = span([m["plain"]["peakBytes"] / m["space-optimized"]["peakBytes"] for m in storage.values()])
    out["spaceTimeCost"] = span([100 * (m["space-optimized"]["wallSeconds"] / m["plain"]["wallSeconds"] - 1)
                                 for m in storage.values()], 0) + "%"
    out["sampleRecords"] = f"{samples['records']:,}"
    out["samplesMin"], out["samplesMax"] = (f"{n:,}" for n in (samples["expanded"]["x"][0], samples["expanded"]["x"][-1]))
    out["tripleRatio"] = f"{samples['expanded']['triples'][-1] / samples['condensed']['triples'][-1]:.0f}"
    out["hdtRatio"] = f"{samples['expanded']['hdt'][-1] / samples['condensed']['hdt'][-1]:.0f}"
    sliced = {int(m.group(1)) for c in campaign["cells"] if c["experiment"] == "05_corpus_breadth"
              for m in [re.search(r"__first(\d+)$", c["cell"])] if m}
    out["corpusRecords"] = listing([f"{n:,}" for n in sorted(sliced)])
    whole = max(scaling["corpus"], key=lambda r: r["triples"])
    out["representationHours"] = f"{(whole['hdt_s'] + whole['cottas_s']) / 3600:.1f}"
    out["wholeHours"] = f"{whole['wall_s'] / 3600:.2f}"

    # Shared-input converter comparison
    outcomes = defaultdict(list)
    for o in conv["outcomes"]:
        outcomes[o["tool"]].append(o["status"] == "PASS")
    names = {t["id"]: t["name"] for t in conv["tools"]}
    out["converters"] = words(len(conv["tools"]) - 1)
    out["converterQuestions"] = words(len(conv["questions"]))
    out["converterRange"] = f"Q1–Q{len(conv['questions'])}"
    out["converterInputs"] = words(len(conv["inputs"]))
    out["converterAllPass"] = listing([names[t] for t, ok in outcomes.items() if all(ok)])

    # Setup amortization: the minimal RDF setup, and the core benchmark's HDT-inclusive one
    be = retrieval["breakEven"]
    out["breakEven"] = f"{be['n_star']:.0f}"
    out["breakEvenWithHdt"] = f"{be['n_star_with_hdt']:.0f}"
    out["breakEvenRange"] = span(list(be["per_question"].values()), 0)
    out["minimalSetup"] = f"{be['setup']:.0f} s"

    # Retrieval
    by_graph = {r["graph"]: r for r in retrieval["costBySize"]}
    engines = retrieval["engines"]
    out["sliceRecords"] = f"{records['rungs'][1]:,}"
    out["sliceTriples"] = millions(by_graph["large"]["triples"])
    out["fixtureTriples"] = millions(by_graph["small"]["triples"])
    out["midTriples"] = millions(by_graph["r1000000"]["triples"])
    out["maxTriples"] = millions(by_graph["whole"]["triples"])
    out["perMillion"] = span([r["perMillion"] for r in retrieval["costBySize"]], 2)
    out["qleverIndex"] = f"{retrieval['batch']['setup']:.1f} s"
    out["engineRuns"] = words(engines["qlever"]["runs"])
    out["engineArtifacts"] = words(len(retrieval["artifacts"]))
    out["engineReplicates"] = words(engines["qlever"]["runs"] // len(retrieval["artifacts"]))
    out["engineFold"] = span([e["mean"] / engines["qlever"]["mean"] for k, e in engines.items() if k != "qlever"], 0)
    scale_cells = retrieval["scaleComparison"]["cells"]
    out["scaleQleverRuns"] = listing(sorted({words(c["replicates"]) for c in scale_cells if c["engine"] == "qlever" and c["replicates"]}))
    out["scaleNativeRuns"] = listing(sorted({words(c["replicates"]) for c in scale_cells if c["engine"] != "qlever" and c["replicates"]}))
    out["scaleNativeHeapMb"] = listing(sorted({f"{r['nodeHeapMb']:,}" for c in scale_cells if c["engine"] != "qlever" for r in c["runs"]}))
    rows = retrieval["scale"]["rows"]
    per_artifact = defaultdict(float)
    for r in rows:
        if r["scale"] == "whole" and r["engine"] == "qlever":
            per_artifact[r["artifact"]] += r["seconds"]
    out["artifactSpread"] = f"{100 * (max(per_artifact.values()) / min(per_artifact.values()) - 1):.1f}%"
    in_place = Counter((r["engine"], r["status"] == "PASS") for r in rows
                       if r["scale"] == "r1000000" and r["engine"] != "qlever")
    failed = {n for (_, ok), n in in_place.items() if not ok}
    out["inPlaceFailed"] = listing([words(n) for n in sorted(failed)])
    answered = {n for (_, ok), n in in_place.items() if ok}
    out["nativeAnswered"] = listing([words(n) for n in sorted(answered)])
    out["nativeHdtAnswered"] = words(in_place[("hdt", True)])
    out["nativeCottasAnswered"] = words(in_place[("cottas", True)])
    regional = retrieval["regional"]
    first = next(iter(regional.values()))
    out["regionalQuestions"] = words(first["questions"])
    out["regionalWindows"] = words(first["windowsPerSize"])
    out["regionalScanWindows"] = words(first["scanWindowsPerSize"])
    out["regionalReplicates"] = words(first["replicates"])
    out["regionalExecutions"] = f"{sum(g['executions'] for g in regional.values()):,}"
    out["regionalFailures"] = words(sum(g["failures"] for g in regional.values()))
    out["regionalDisagreements"] = words(sum(g["disagreements"] for g in regional.values()))
    return out


# ---------------------------------------------------------------------------
def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, check=True,
                              capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def queries() -> dict:
    """Every query with its oracle, as scripts/build_query_catalog.py copied them from the
    pinned VCF-RDFizer tags and this repository; CI has no VCF-RDFizer clone to read."""
    catalog = load(ROOT / "benchmarks" / "query-catalog" / "catalog.json")
    return {"groups": catalog["groups"], "source": rel(ROOT / "benchmarks" / "query-catalog")}


def build(out: Path) -> dict[str, dict]:
    datasets = {
        "campaign": campaign(),
        "fidelity": {"groups": FIDELITY_GROUPS, "validation": validation_counts(),
                     "mutation": mutation_profiles(), "realGenome": real_genome(),
                     "largeGraphs": large_graph_agreement()},
        "scaling": scaling(),
        "retrieval": retrieval(),
        "usecase": usecase(),
        "converters": converters(),
    }
    datasets["facts"] = facts(datasets)
    datasets["queries"] = queries()
    datasets["policies"] = policies()  # fetched when RQ2's policy section opens, like queries.json
    meta = {"builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "repoCommit": git_commit()}
    out.mkdir(parents=True, exist_ok=True)
    for name, data in datasets.items():
        (out / f"{name}.json").write_text(json.dumps({"meta": meta, **data}, indent=1, default=str),
                                          encoding="utf-8")
    return datasets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "site" / "data")
    args = parser.parse_args()
    for name in build(args.out):
        print("wrote", args.out / f"{name}.json")


if __name__ == "__main__":
    main()

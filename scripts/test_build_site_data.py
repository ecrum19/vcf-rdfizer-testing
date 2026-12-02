"""The site's data must say what the paper says.

    python3 -m unittest scripts/test_build_site_data.py

Builds the data files into a temporary directory and checks the values the
paper reports, each audited against the archive. A change to the archive that
moves one of them fails here, before the site deploys, so the site and the
paper cannot drift apart silently.
"""

import re
import statistics
import sys
import tempfile
import unittest
from unittest.mock import patch
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site_data  # noqa: E402


class SiteDataMatchesThePaper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as td:
            cls.data = build_site_data.build(Path(td))
            cls.files = sorted(p.name for p in Path(td).iterdir())

    def test_every_dataset_is_written(self):
        self.assertEqual(self.files, ["campaign.json", "converters.json", "facts.json", "fidelity.json",
                                      "policies.json", "queries.json", "retrieval.json", "scaling.json", "usecase.json"])

    def test_every_query_shows_its_query_and_oracle(self):
        """Each query has its exact text, a pseudo-code oracle, and the exact oracle code;
        preflight checks assert graph properties and may have no oracle code."""
        groups = {g["id"]: g for g in self.data["queries"]["groups"]}
        self.assertEqual(set(groups), {"validation", "preflight", "usecase", "converters", "regional",
                                       "shacl-core", "shacl-consistency", "shacl-sparql", "shacl-agreement"})
        self.assertEqual(len(groups["validation"]["items"]), 13)
        self.assertEqual(len(groups["converters"]["items"]), 8)
        self.assertEqual(len(groups["regional"]["items"]), 5)
        for group in groups.values():
            if group.get("kind") == "shacl":
                continue
            for item in group["items"]:
                self.assertTrue(item["summary"] and item["pseudo"].strip(), item["id"])
                self.assertTrue(item["sparql"] and all(q["text"].strip() for q in item["sparql"]), item["id"])
                if group["id"] != "preflight":
                    self.assertTrue(item["oracleCode"] and all(c["text"].strip() for c in item["oracleCode"]), item["id"])

    def test_every_release_is_explained_by_its_policy(self):
        """RQ2's policy view: every ODRL rule of each scenario's policy file, as written, and for
        each requester what each rule withheld, adding up to the release view's own report.
        (The build itself refuses a policy whose digest differs from a view's manifest, or a
        rule that decided records without applying to the request.)"""
        scenarios = self.data["policies"]["scenarios"]
        self.assertEqual([s["number"] for s in scenarios], [1, 2, 3, 4])
        for s in scenarios:
            text = (build_site_data.ROOT / s["policyFile"]).read_text(encoding="utf-8")
            self.assertEqual(text.count(" a odrl:Set ;"), len(s["rules"]), s["id"])
            lines = text.splitlines()
            for rule in s["rules"]:  # the text shown is the text at the lines the page links to
                self.assertEqual(rule["turtle"], "\n".join("\n".join(lines[a - 1:b]) for a, b in rule["lines"]) + "\n")
            for r in s["requesters"]:
                self.assertEqual(sum(e["released"] for e in r["effects"].values()), r["released"])
                self.assertEqual(sum(e["withheld"] for e in r["effects"].values()), r["withheld"])
                self.assertTrue(r["matches"]["agree"], (s["id"], r["id"]))
        # The released records differ only where the paper says: Scenario 2's symbolic SV records.
        self.assertEqual({(s["id"], r["id"]) for s in scenarios for r in s["requesters"] if not r["records"]["agree"]},
                         {("arm2", "cardio"), ("arm2", "biobank")})
        layered = scenarios[3]
        self.assertEqual([r["id"] for r in layered["rules"] if r["kind"] != "consent"],
                         ["cohort", "outside_panel_1", "region_apoe", "variant_1"])
        withheld = {r["id"]: {k: v["withheld"] for k, v in r["effects"].items() if v["withheld"]} for r in layered["requesters"]}
        self.assertEqual(withheld["biobank"], {"cohort": 2513, "region_apoe": 6, "variant_1": 1})
        self.assertEqual(withheld["own_physician"], {})
        # The conventional workflow's version of each rule: its lines in the script that ran.
        conventional = self.data["policies"]["conventional"]
        lines = (build_site_data.ROOT / conventional["script"]).read_text(encoding="utf-8").splitlines()
        self.assertEqual(set(conventional["code"]), {"purposes", "within", "overlaps", "consent", "cohort",
                                                     "outside-panel", "region", "variant"})
        for name, block in conventional["code"].items():
            a, b = block["lines"]
            self.assertEqual(block["text"], "\n".join(lines[a - 1:b]) + "\n", name)
        self.assertIn("return False", conventional["code"]["variant"]["text"])
        for s in scenarios:
            self.assertGreater(s["costs"]["conventional"], 0, s["id"])

    def test_the_paper_names_fourteen_preflight_queries(self):
        """The site stars what the paper's validation paragraph names, and counts the preflight
        queries the way app.js does (one per query file): eight checks, fourteen queries."""
        groups = {g["id"]: g for g in self.data["queries"]["groups"]}
        preflight = groups["preflight"]["items"]
        files = [len({Path(q["from"][0]["path"]).name for q in item["sparql"]}) for item in preflight]
        self.assertEqual((len(preflight), sum(files)), (8, 14))
        self.assertEqual({k for k, g in groups.items() if g.get("paper")},
                         {"preflight", "shacl-core", "shacl-consistency", "shacl-sparql", "shacl-agreement"})

    def test_every_shape_shows_its_constraints_and_text(self):
        """Every node shape of the four shape files the validator runs, each with its exact
        Turtle text and line range at both releases."""
        groups = {g["id"]: g for g in self.data["queries"]["groups"] if g.get("kind") == "shacl"}
        self.assertEqual({k: len(g["items"]) for k, g in groups.items()},
                         {"shacl-core": 53, "shacl-consistency": 24, "shacl-sparql": 6, "shacl-agreement": 4})
        for group in groups.values():
            # The agreement constraints are new in v3.3.3, shown at the commit its runs used.
            expected = ["5a584e1"] if group["id"] == "shacl-agreement" else ["v3.1.0", "v3.3.1"]
            self.assertEqual([f["rev"] for f in group["file"]], expected)
            for item in group["items"]:
                self.assertIn(item["label"], item["text"], item["id"])
                self.assertTrue(item["summary"] and item["constraints"], item["id"])
                self.assertTrue(all(f["lines"][0] <= f["lines"][1] for f in item["from"]), item["id"])

    def test_paper_links_land_on_a_section(self):
        """Every #section the paper or supplement links to exists: a section id in the page,
        or a query or shape anchor built the way app.js's itemAnchor() builds it."""
        page = (build_site_data.ROOT / "site" / "index.html").read_text(encoding="utf-8")
        ids = re.findall(r'\sid="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)), "duplicate ids in index.html")
        for section in ("rq1-queries", "rq1-checks", "rq2-queries", "rq3-queries", "notes"):
            self.assertIn(section, ids)
        items = {f"{g['rq'].lower()}-{re.sub(r'[^a-z0-9]+', '-', item['id'].lower())}"
                 for g in self.data["queries"]["groups"] for item in g["items"]}
        self.assertFalse(items & set(ids), "a query anchor collides with a section id")
        papers = (build_site_data.ROOT / "BioMedSem_2026" / "paper").glob("*.tex")
        linked = {m for tex in papers for m in re.findall(r"vcf-rdfizer-testing/\\?#([\w-]+)", tex.read_text(encoding="utf-8"))}
        self.assertEqual(linked - set(ids) - items, set())

    def test_every_host_has_its_record(self):
        """Each host behind a reported result is listed, with the record its details come from."""
        hosts = self.data["campaign"]["hostRecords"]
        self.assertEqual([h["host"] for h in hosts], ["vcf-bench-1", "vcf-bench-2", "vcf-bench-3"])
        for host in hosts:
            path = build_site_data.ROOT / host["record"].split("/blob/main/", 1)[1]
            self.assertTrue(path.is_file(), path)
            self.assertTrue(host["cpu_model"] and host["kernel"] and host["docker"] and host["mem_total_kb"], host["host"])

    def test_campaign(self):
        totals = self.data["campaign"]["totals"]
        self.assertEqual(totals["cells"], 143)
        self.assertAlmostEqual(totals["hours"], 96.17, places=2)
        # The one RECORDED cell is the truncated gzip's intended refusal. The
        # sites-only fixture was the second until its rerun with a conformant
        # fixture (2026-10-10); the malformed first run is on the legacy branch.
        self.assertEqual(totals["byStatus"], {"OK": 137, "RECORDED": 1, "REFUSED": 2, "SKIPPED": 3})

    def test_validation_evidence(self):
        v = self.data["fidelity"]["validation"]
        self.assertEqual(v["validations"], 78)
        self.assertEqual(v["comparisons"]["PASS"], 1006)
        # Eight genotype comparisons (Q5, Q6) are verified not applicable: four
        # on the zero-record fixture and four on the sites-only fixture.
        self.assertEqual(v["comparisons"]["NOT_APPLICABLE_VERIFIED_NO_SAMPLES_OR_GT"], 8)
        self.assertEqual(sum(v["comparisons"].values()), 1014)
        self.assertEqual(v["invariants"], {"PASS": 1160})
        self.assertEqual(v["rapper"], {"PASS": 78})
        self.assertEqual(v["enginesAnswering"], {"1": 53, "4": 25})
        self.assertEqual(v["decode"], {"hdt:pass": 118, "cottas:pass": 34})
        self.assertEqual((v["shacl"]["validations"], v["shacl"]["violations"]), (60, 0))
        self.assertEqual(v["maxValidatedTriples"], 17_098_746)
        # One run stopped in its first v3.3.4 attempt (the Comunica endpoint crashed during a
        # preflight query). It is counted through the first of its three reruns, which all passed.
        self.assertEqual([(r["family"], r["cell"], r["validation"], r["firstStatus"], r["reruns"])
                          for r in v["reruns"]],
                         [("09_awkward_inputs", "awkward_missing_values", "awkward_missing_values__hdt",
                           "EXECUTION_FAILED", ["PASS", "PASS", "PASS"])])
        self.assertTrue(all("core_rerun09/rep1/" in str(r) for r in build_site_data.live_report_dirs()
                            if "core_rerun09" in str(r)))

    def test_mutation_scores(self):
        scores = self.data["fidelity"]["mutation"]["scores"]
        self.assertEqual({k: (s["detected"], s["total"]) for k, s in scores.items()},
                         {"queries": (96, 113), "core": (96, 113), "vcfCore": (106, 113), "full": (113, 113)})
        missed = self.data["fidelity"]["mutation"]["missedByQueries"]
        self.assertEqual(len(missed), 10)
        self.assertEqual(sum(m["mutations"] for m in missed), 17)

    def test_real_genome(self):
        """The consumer WGS validation run with v3.3.4: every answer equal, shapes clean."""
        real = self.data["fidelity"]["realGenome"]
        self.assertEqual(real["triples"], 58_231_176)
        self.assertEqual(len(real["queries"]), 13)
        self.assertEqual({q["status"] for q in real["queries"]}, {"PASS"})
        self.assertEqual((real["shacl"]["status"], real["shacl"]["violations"]), ("PASS", 0))
        self.assertEqual((real["shacl"]["batches"], real["shacl"]["advisories"]), (117, 46))

    def test_rq1_groups_match_both_manuscripts(self):
        groups = self.data["fidelity"]["groups"]
        self.assertEqual(list(groups), list("ABCDE"))
        self.assertEqual(groups["B"], "Artifact decoding")
        for label, title in groups.items():
            self.assertEqual(self.data["facts"][f"fidelity{label}"], f"{label}. {title}")
        # Once a manuscript names the groups, it names all five as the site does. (The
        # committed manuscripts predate the groups; the revision that adds them is local.)
        for name in ("submitted.tex", "supplementary.tex"):
            source = (build_site_data.ROOT / "BioMedSem_2026" / "paper" / name).read_text()
            named = [label for label, title in groups.items() if f"{label}: {title}" in source]
            self.assertIn(named, ([], list(groups)), name)

    def test_large_graph_answers_and_denominators(self):
        rows = self.data["fidelity"]["largeGraphs"]["rows"]
        # The complete HG005 VCF ran with v3.3.1 and again with v3.3.4: one row per release.
        self.assertEqual([(r["scale"], r["artifact"], r["release"]) for r in rows],
                         [("r1000000", "nt.gz", "v3.3.4"),
                          ("whole", "cottas", "v3.3.1"), ("whole", "cottas", "v3.3.4"),
                          ("whole", "hdt", "v3.3.1"), ("whole", "hdt", "v3.3.4"),
                          ("whole", "nt.gz", "v3.3.1"), ("whole", "nt.gz", "v3.3.4")])
        self.assertEqual(sum(r["replicates"] * r["total"] for r in rows), 273)
        for row in rows:
            self.assertTrue(row["releasesAgree"], row["artifact"])
            self.assertEqual((row["passed"], row["total"], row["replicates"]), (13, 13, 3))
            self.assertEqual(row["triples"], 170_935_101 if row["scale"] == "r1000000" else 657_425_805)
            for run in row["runs"]:
                self.assertEqual(run["status"], "TIMING_ONLY")
                self.assertTrue(run["answersAgree"])
                self.assertTrue(all(run["queries"].values()))

    def test_large_graph_changed_answer_is_not_hidden_by_success_status(self):
        """One discrepant replicate must fail its question even if summary still says agreement."""
        original_load = build_site_data.load
        changed = False

        def load_with_changed_answer(path):
            nonlocal changed
            data = original_load(path)
            if path.name == "sparql.json" and not changed:
                data["q01_record_density_1mb"] = [{"unexpected": "changed answer"}]
                changed = True
            return data

        with patch.object(build_site_data, "load", side_effect=load_with_changed_answer):
            rows = build_site_data.large_graph_agreement()["rows"]
        self.assertTrue(changed)
        self.assertEqual([r["passed"] for r in rows], [12, 13, 13, 13, 13, 13, 13])

    def test_large_graph_release_disagreement_is_reported(self):
        """A v3.3.4 answer that differs from v3.3.1's on the complete VCF must clear releasesAgree."""
        original_load = build_site_data.load

        def load_with_changed_answer(path):
            data = original_load(path)
            if (path.name == "sparql.json" and "scale_outputs_whole" in str(path)
                    and "whole__qlever__hdt__core__r2" in str(path)):
                data = {**data, "q03_titv": [{"unexpected": "changed answer"}]}
            return data

        with patch.object(build_site_data, "load", side_effect=load_with_changed_answer):
            rows = build_site_data.large_graph_agreement()["rows"]
        agree = {(r["artifact"], r["release"]): r["releasesAgree"] for r in rows if r["scale"] == "whole"}
        self.assertEqual(agree, {("cottas", "v3.3.1"): True, ("cottas", "v3.3.4"): True,
                                 ("hdt", "v3.3.1"): False, ("hdt", "v3.3.4"): False,
                                 ("nt.gz", "v3.3.1"): True, ("nt.gz", "v3.3.4"): True})

    def test_native_timeout_is_not_counted_as_an_answer(self):
        rows = self.data["retrieval"]["scale"]["rows"]
        # With v3.3.4, HDT Q5 answers in 1,941 s. Q6 still reaches the one-hour limit.
        q6 = next(r for r in rows if r["engine"] == "hdt" and r["query"] == "q06_ac_an_distribution")
        self.assertEqual((q6["reportedStatus"], q6["status"], q6["seconds"]), ("EXECUTION_FAILED", "TIMEOUT", None))
        self.assertEqual(self.data["facts"]["nativeHdtAnswered"], "eight")
        self.assertEqual(self.data["facts"]["nativeCottasAnswered"], "ten")

    def test_use_case_carriers(self):
        arms = self.data["usecase"]["arms"]
        expected = {
            "arm1": (7211, 2878, 2988, 1987),
            "arm2": (173102, 63529, 92870, 48207),
            "arm3": (1496, 1496, 0, 0),
        }
        for arm, counts in expected.items():
            with self.subTest(arm=arm):
                carriers = arms[arm]["carriers"]
                got = tuple(carriers[r]["rdf"] for r in ("unrestricted", "clinical", "cardio", "biobank"))
                self.assertEqual(got, counts)
                self.assertTrue(all(c["agree"] for c in carriers.values()))
        # Scenario 4 adds the participant's own physician as a requester (Table S9).
        arm4 = arms["arm4"]["carriers"]
        self.assertEqual({r: c["rdf"] for r, c in arm4.items()},
                         {"unrestricted": 1382, "own_physician": 1382, "clinical": 1382, "cardio": 722, "biobank": 983})
        self.assertTrue(all(c["agree"] for c in arm4.values()))
        rare = arms["arm2"]["rare"]
        self.assertEqual([rare[r]["rdf"] for r in ("unrestricted", "clinical", "cardio", "biobank")],
                         [4154, 1621, 2198, 1144])

    def test_scale_comparison_distinguishes_missing_runs_from_failures(self):
        cells = self.data["retrieval"]["scaleComparison"]["cells"]
        self.assertEqual(len(cells), 10)
        for cell in cells:
            self.assertEqual(len(cell["queries"]), 13)
            if not cell["replicates"]:
                self.assertIsNone(cell["completed"])
                self.assertTrue(all(q["status"] == "NOT_RUN" and q["seconds"] is None and not q["sources"]
                                    for q in cell["queries"]))
            elif cell["engine"] == "qlever":
                self.assertEqual((cell["replicates"], cell["completed"]), (3, 13))
                self.assertTrue(all(q["answerAgrees"] for r in cell["runs"] for q in r["queries"]))
        self.assertEqual({(c["scale"], c["engine"], c["artifact"]) for c in cells if not c["replicates"]},
                         {("whole", "hdt", "hdt"), ("whole", "cottas", "cottas"),
                          ("r1000000", "qlever", "hdt"), ("r1000000", "qlever", "cottas")})
        hdt, cottas = [next(c for c in cells if c["scale"] == "r1000000" and c["engine"] == e)
                      for e in ("hdt", "cottas")]
        # The v3.3.4 rerun: the endpoint restarts after a timeout or crash, so every question has an outcome.
        self.assertEqual([q["status"] for q in hdt["queries"]],
                         ["PASS"] * 5 + ["TIMEOUT"] + ["PASS"] * 3 + ["TIMEOUT"] * 4)
        self.assertEqual([q["status"] for q in cottas["queries"]],
                         ["PASS"] * 5 + ["CRASHED"] + ["PASS"] * 2 + ["CRASHED", "TIMEOUT"] + ["PASS"] * 3)
        for cell in (hdt, cottas):
            self.assertEqual(cell["runs"][0]["image"].split("@")[0].rsplit(":", 1)[-1], "3.3.4")
            failed = [i for i, q in enumerate(cell["queries"]) if q["status"] != "PASS"]
            restarted = {i for i, q in enumerate(cell["runs"][0]["queries"]) if q["restartSeconds"]}
            # The restart happens before the next question and is recorded on it.
            self.assertEqual(restarted, {i + 1 for i in failed if i + 1 < 13})
        for cell, seconds in ((hdt, 11220.1), (cottas, 1812.7)):
            self.assertAlmostEqual(sum(q["seconds"] for q in cell["queries"] if q["status"] == "PASS"), seconds, delta=0.05)
            self.assertTrue(all(q["answerAgrees"] for r in cell["runs"] for q in r["queries"] if q["status"] == "PASS"))
        self.assertAlmostEqual(hdt["queries"][4]["seconds"], 1941.4, delta=0.05)
        self.assertAlmostEqual(hdt["queries"][5]["seconds"], 3600.0, delta=0.05)
        self.assertAlmostEqual(cottas["queries"][5]["seconds"], 433.0, delta=0.05)

    def test_native_changed_answer_is_not_counted_as_agreement(self):
        """Raw-response equality matters even when the process exit was successful."""
        original_read = Path.read_text

        def changed_answer(path, *args, **kwargs):
            text = original_read(path, *args, **kwargs)
            if "r1000000__hdt__hdt" in str(path) and path.name == "q03_titv.sparql.json":
                text = text.replace('"877646"', '"877645"')
            return text

        with patch.object(Path, "read_text", changed_answer):
            cells = build_site_data.scale_comparison()["cells"]
        hdt = next(c for c in cells if c["scale"] == "r1000000" and c["engine"] == "hdt")
        self.assertEqual((hdt["completed"], hdt["queries"][2]["status"]), (7, "MISMATCH"))

    def test_whole_input_costs_follow_paper_aggregation(self):
        comparison = self.data["retrieval"]["scaleComparison"]
        self.assertEqual(len(comparison["wholeStages"]), 9)
        # Table S18: the v3.3.4 runs (decode median, index median, sum of per-question medians).
        expected = {"nt.gz": (188.5, 842.3, 639.0), "hdt": (967.8, 842.1, 637.6),
                    "cottas": (582.4, 844.6, 636.6)}
        for artifact, values in expected.items():
            stages = [s for s in comparison["wholeStages"] if s["artifact"] == artifact]
            self.assertEqual(tuple(round(s["seconds"], 1) for s in stages), values)
            cell = next(c for c in comparison["cells"] if c["scale"] == "whole" and c["engine"] == "qlever" and c["artifact"] == artifact)
            self.assertEqual(stages[-1]["seconds"], sum(q["seconds"] for q in cell["queries"]))
            self.assertEqual({run["image"] for run in cell["runs"]}, {"ecrum19/vcf-rdfizer:3.3.4"})
            for stage in stages:
                self.assertEqual((stage["replicates"], len(stage["sources"])), (3, 3))
                self.assertTrue(all((build_site_data.ROOT / source).exists() for source in stage["sources"]))

    def test_use_case_records_and_costs(self):
        """Released records agree except Scenario 2's symbolic SVs; Scenario 4's once-per-scenario costs (Section S5.4)."""
        arms = self.data["usecase"]["arms"]
        differ = {(arm, r): c["rdf"] - c["baseline"] for arm, a in arms.items()
                  for r, c in a["records"].items() if not c["agree"]}
        self.assertEqual(differ, {("arm2", "cardio"): 110, ("arm2", "biobank"): 58})
        costs = arms["arm4"]["costs"]
        self.assertEqual((round(costs["convert"] / 60, 1), round(costs["link"] / 60, 1)), (88.7, 16.5))
        # The conventional workflow: one run per scenario for all requesters (Table S11).
        self.assertEqual([a["costs"]["conventional"] for a in arms.values()], [4, 77, 54, 91])

    def test_use_case_linking(self):
        arms = self.data["usecase"]["arms"]
        self.assertEqual(arms["arm1"]["linking"]["genomes"]["spdi"]["linked"], 51302)
        self.assertEqual(arms["arm2"]["linking"]["genomes"]["spdi"]["linked"], 1149198)
        self.assertEqual(arms["arm3"]["linking"]["genomes"]["spdi"]["linked"], 3887200)
        self.assertEqual(arms["arm3"]["linking"]["genomes"]["ensembl-genes-grch38"]["linked"], 1704954)
        self.assertEqual(arms["arm1"]["linking"]["clinvar"]["spdi"]["linked"], 331413)

    def test_use_case_figure_inputs_and_timings(self):
        """Figure 5 uses release conversions, with shared annotations counted once."""
        arms = self.data["usecase"]["arms"]
        self.assertEqual(self.data["usecase"]["convertImages"], ["ecrum19/vcf-rdfizer:3.3.1"])
        cohort = arms["arm2"]
        self.assertEqual(cohort["inputs"]["genomes"],
                         {"files": 104, "records": 1150288, "triples": 67848218})
        self.assertEqual(cohort["inputs"]["panel"],
                         {"files": 1, "records": 68635, "triples": 6517672})
        for arm in arms.values():
            self.assertEqual(arm["inputs"]["clinvar"],
                             {"files": 1, "records": 331453, "triples": 33096749})
        self.assertEqual(arms["arm4"]["inputs"]["genomes"],
                         {"files": 1, "records": 5063417, "triples": 1209739110})
        rare = cohort["queries"]["unrestricted"]["replicates"]["rare"]
        self.assertEqual(len(rare), 3)
        self.assertAlmostEqual(statistics.median(rare), 174.429, places=3)
        self.assertAlmostEqual(cohort["queries"]["unrestricted"]["setup"], 191.126, places=3)
        self.assertEqual((cohort["costs"]["convert"], cohort["costs"]["link"]), (2043, 1334))

    def test_use_case_conversion_provenance(self):
        """All plotted graph sizes come from the same pinned published release."""
        digest = "ecrum19/vcf-rdfizer@sha256:3ad71b1a54612142e3be43b24e7e4a38551949cb641f4421bcae9bf051102993"
        for arm in build_site_data.ARMS.values():
            for cell in build_site_data.reported_cells(arm, "convert"):
                with self.subTest(cell=cell.name, arm=arm.name):
                    bench = build_site_data.load(cell / "bench.json")
                    self.assertEqual(bench["image_mode"], "pinned-release")
                    self.assertEqual(bench["image_digest"], digest)

    def test_retrieval(self):
        r = self.data["retrieval"]
        self.assertAlmostEqual(r["batch"]["setup"], 22.8, places=1)
        self.assertAlmostEqual(r["batch"]["parser"], 12.4, places=1)
        self.assertEqual({e: round(x["mean"], 1) for e, x in r["engines"].items()},
                         {"qlever": 1.1, "comunica": 23.4, "cottas": 38.2, "hdt": 45.1})
        regional = r["regional"]["slice"]["ms"]
        self.assertEqual(round(regional["qlever"]["1000"], 1), 10.6)
        self.assertEqual(round(regional["qlever"]["10000000"], 1), 10.3)
        self.assertEqual(round(regional["cyvcf2-indexed"]["1000"], 1), 3.2)
        executions = sum(g["executions"] for g in r["regional"].values())
        self.assertEqual(executions, 11160)
        whole = [row for row in r["scale"]["rows"]
                 if row["scale"] == "whole" and row["engine"] == "qlever" and row["artifact"] == "nt.gz"]
        self.assertAlmostEqual(sum(row["seconds"] for row in whole), 639.0, delta=0.1)
        per_million = [round(row["perMillion"], 2) for row in r["costBySize"]]
        self.assertEqual(per_million, [1.13, 1.0, 0.95, 0.97])
        self.assertEqual(r["scale"]["version"], "v3.3.4")

    def test_break_even(self):
        """The minimal setup crosses over after about eleven questions; with HDT, 44 (Section S9.4)."""
        b = self.data["retrieval"]["breakEven"]
        self.assertEqual((round(b["conversion"], 1), round(b["index"], 1)), (95.7, 25.0))
        self.assertEqual((round(b["scan"], 2), round(b["query"], 2)), (12.28, 1.43))
        self.assertEqual((round(b["n_star"]), round(b["n_star_with_hdt"])), (11, 44))
        self.assertEqual((round(min(b["per_question"].values())), round(max(b["per_question"].values()))), (10, 17))

    def test_converters(self):
        """Only VCF-RDFizer answers all eight content questions as the oracle does, on both inputs (Figure 6)."""
        c = self.data["converters"]
        self.assertEqual(len(c["questions"]), 8)
        passed = {}
        for o in c["outcomes"]:
            passed.setdefault(o["tool"], []).append(o["status"] == "PASS")
        self.assertEqual({t for t, ok in passed.items() if all(ok)}, {"vcf-rdfizer"})
        self.assertEqual(len(c["outcomes"]), 5 * 2 * 8)

    def test_biointerchange_comparison(self):
        """The BioInterchange figure: archived outcomes and costs, one cell per aspect and converter."""
        rows = self.data["converters"]["bioInterchange"]
        cell = {(r["aspect"], r["tool"]): r for r in rows}
        aspects = {r["aspect"] for r in rows}
        self.assertEqual(len(cell), len(rows))
        self.assertEqual(len(rows), 2 * len(aspects))
        self.assertEqual(cell[("HG005, 100,000 records", "BioInterchange")]["value"], "6/8")
        self.assertEqual(cell[("1000 Genomes, 10,000 records", "BioInterchange")]["value"], "8/8")
        self.assertEqual(cell[("Half and haploid calls", "BioInterchange")]["value"], "7/8")
        self.assertEqual(cell[("Missing QUAL, FILTER and INFO", "BioInterchange")]["value"], "crash (exit 139)")
        self.assertTrue(all(r["value"] == "8/8" for r in rows
                            if r["tool"] == "VCF-RDFizer" and "Q1–Q8" in r["group"]))
        self.assertEqual(cell[("Wall time (median of 3)", "VCF-RDFizer")]["value"], "91.6 s")
        self.assertEqual(cell[("Peak resident memory", "VCF-RDFizer")]["value"], "1.85 GiB")
        self.assertTrue(all((build_site_data.ROOT / r["source"]).exists() for r in rows if r["source"]))

    def test_conversion_cost(self):
        s = self.data["scaling"]
        self.assertEqual([round(w, 1) for w in s["records"]["meanWall"][:3]], [40.7, 423.7, 5476.0])
        self.assertEqual(s["records"]["median"]["triples"][-1] > 6.5e8, True)
        expanded, condensed = s["samples"]["expanded"], s["samples"]["condensed"]
        self.assertEqual(round(expanded["triples"][-1] / condensed["triples"][-1]), 432)
        self.assertEqual(round(expanded["hdt"][-1] / condensed["hdt"][-1]), 69)
        cottas = [row["cottas"] / row["nt"] for row in s["corpus"]]
        self.assertEqual((round(min(cottas), 2), round(max(cottas), 2)), (0.37, 0.55))

    def test_facts_quoted_in_the_prose(self):
        facts = self.data["facts"]
        expected = {
            "campaignVersion": "v3.1.0", "cells": "143", "questions": "thirteen",
            "comparisonsEqual": "1,006", "comparisons": "1,014", "comparisonsOther": "eight", "faults": "113", "faultsMissed": "17",
            "faultClasses": "ten", "realTriples": "58.2M",
            "shaclVersion": "v3.3.4", "rq1Version": "v3.3.4", "nativeVersion": "v3.3.4", "completeGraphVersion": "v3.3.1", "faultsVcfCore": "ten", "faultsAgreement": "seven", "completeShaclConstraints": "44",
            "completeShaclTriples": "657.4M", "completeShaclIndexMinutes": "45", "completeShaclQueryMinutes": "132",
            "genes": "81", "requesters": "three", "cohort": "104", "restrictedGenes": "28",
            "wholeGenomeAgreement": "equals", "wholeGenomeFold": "400", "wholeGenomeIndexMinutes": "46",
            "dataEdits": "three of four", "rdfRules": "72 lines (policy.ttl 41, carriers.rq 31)",
            "baselineRules": "131 lines (baseline.sh 33, baseline_carriers.py 98)",
            "myvariantShare": "92–93%", "myvariantRequests": "21",
            "rssLow": "1.0", "rssHigh": "1.7", "diskCut": "7.7–9.2", "tripleRatio": "432", "hdtRatio": "69",
            "representationHours": "14.5", "wholeHours": "16.07", "sliceTriples": "17.1M",
            "fixtureTriples": "0.96M", "midTriples": "171M", "maxTriples": "657M", "qleverIndex": "22.8 s",
            "artifactSpread": "0.4%", "regionalExecutions": "11,160", "regionalFailures": "no",
            "scenarios": "four", "armsAgree": "four", "arm4Requesters": "four", "recordArmsAgree": "Scenarios 1, 3 and 4",
            "recordArmsDiffer": "Scenario 2", "recordExtra": "110 and 58", "querySeconds": "171–233",
            "conventionalSeconds": "4–91", "convertLinkMinutes": "5.7–105", "conventionalFold": "40",
            "converters": "four", "converterQuestions": "eight", "converterAllPass": "VCF-RDFizer",
            "breakEven": "11", "breakEvenWithHdt": "44", "breakEvenRange": "10–17", "invariants": "1,160",
        }
        self.assertEqual({k: facts[k] for k in expected}, expected)


# Names that contain digits but quote no result.
NAMES = re.compile(r"1000 Genomes|HG00\d|NG131FQA1I|NB72462M|GRCh38|cyvcf2|vcf-bench-\d|[Ss]cenarios?[ -]\d|\b\d\d_[a-z_]+"
                   r"|RQ\d|BioMedSem \d{4}")


class PageQuotesNoNumberOfItsOwn(unittest.TestCase):
    """Every number in the page's prose must come from facts.json, not be typed in."""

    def assert_no_digits(self, text, where):
        self.assertIsNone(re.search(r"\d", NAMES.sub("", text)), f"{where}: {text!r}")

    def test_index_html(self):
        class Text(HTMLParser):
            def __init__(self):
                super().__init__()
                self.chunks, self.skip = [], 0

            def handle_starttag(self, tag, attrs):
                self.skip += tag in ("head", "script", "style")

            def handle_endtag(self, tag):
                self.skip -= tag in ("head", "script", "style")

            def handle_data(self, data):
                if not self.skip and data.strip():
                    self.chunks.append(data.strip())

        parser = Text()
        parser.feed((build_site_data.ROOT / "site" / "index.html").read_text(encoding="utf-8"))
        for chunk in parser.chunks:
            self.assert_no_digits(chunk, "index.html")

    def test_chart_text(self):
        source = (build_site_data.ROOT / "site" / "assets" / "app.js").read_text(encoding="utf-8")
        prose = re.findall(r'(?:title|help|caption): "([^"]*)"', source) + re.findall(r'fill\("([^"]*)"\)', source)
        self.assertGreater(len(prose), 20)
        for text in prose:
            self.assert_no_digits(re.sub(r"\{\w+\}", "", text), "app.js")


if __name__ == "__main__":
    unittest.main()

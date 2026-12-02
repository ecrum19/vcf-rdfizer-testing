// VCF-RDFizer results site. Loads the JSON built by scripts/build_site_data.py
// and renders every chart with Vega-Lite. Nothing here computes a reported
// number from scratch: values come from the data files, and the build's tests
// pin them to the paper. Prose quotes them through {placeholders} filled from
// facts.json, so no number is written into this file or the page.
"use strict";

const DATASETS = ["campaign", "fidelity", "scaling", "retrieval", "usecase", "converters", "facts"];
const REPO = "https://github.com/ecrum19/vcf-rdfizer-testing";
const D = {};

// --------------------------------------------------------------- theme
// The categorical palette is the validated reference instance (light and dark
// steps of the same hues): all checks pass; aqua and yellow sit under 3:1 on the
// light surface, so every chart has a legend or direct labels and a data table.
const PALETTE = {
  light: ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"],
  dark: ["#3987e5", "#d95926", "#199e70", "#c98500"],
};
const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

function tokens() {
  const dark = darkQuery.matches;
  return {
    series: PALETTE[dark ? "dark" : "light"],
    context: dark ? "#6f6e69" : "#a8a69f",
    text: dark ? "#f2f2f0" : "#191919",
    muted: dark ? "#c3c2b7" : "#545454",
    grid: dark ? "#2c2c2a" : "#e1e0d9",
    axis: dark ? "#383835" : "#c3c2b7",
    surface: dark ? "#1a1a19" : "#fcfcfb",
    seq: dark ? ["#253447", "#86b6ef"] : ["#e8f0fb", "#1c5cab"],
    onSeqStrong: dark ? "#0d0d0d" : "#ffffff",
  };
}

function vlConfig(t) {
  return {
    background: null,
    font: '"Source Sans 3", "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
    view: { stroke: null },
    axis: {
      labelColor: t.muted, titleColor: t.muted, gridColor: t.grid, domainColor: t.axis,
      tickColor: t.axis, labelFontSize: 11, titleFontSize: 11, titleFontWeight: 600,
    },
    legend: { labelColor: t.muted, titleColor: t.muted, labelFontSize: 11, titleFontSize: 11, orient: "top" },
    header: { labelColor: t.muted, titleColor: t.muted },
    text: { color: t.text, fontSize: 11 },
    bar: { cornerRadiusEnd: 4 },
    line: { strokeWidth: 2 },
    point: { size: 80, filled: true, stroke: t.surface, strokeWidth: 2 },
    range: { category: t.series },
  };
}

// --------------------------------------------------------------- formatting
const num = (x, digits = 0) =>
  x == null || Number.isNaN(x) ? "N/A" : Number(x).toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
const secs = (s) => {
  if (s == null) return "N/A";
  if (s < 1) return `${num(s * 1000, 0)} ms`;
  if (s < 120) return `${num(s, s < 10 ? 2 : 1)} s`;
  if (s < 7200) return `${num(s / 60, 1)} min`;
  return `${num(s / 3600, 2)} h`;
};
const millions = (x) => `${num(x / 1e6, x < 1e6 ? 2 : x < 1e8 ? 1 : 0)}M`;
const fill = (text) => text.replace(/\{(\w+)\}/g, (_, key) => D.facts[key] ?? "N/A");
const pretty = (id) => id.replace(/^q(\d+)_/, "Q$1 ").replace(/_/g, " ");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// The paper's requester abbreviations (Figure 5): own physician (OP), clinical care (CC),
// disease-specific research (DS), general research use (GRU).
const REQUESTERS = [
  ["unrestricted", "All (no policy)"], ["own_physician", "Own physician (OP)"], ["clinical", "Clinical care (CC)"],
  ["cardio", "Disease-specific (DS)"], ["biobank", "General research (GRU)"],
];
const REQUESTER_LABEL = Object.fromEntries(REQUESTERS);
const REQUESTER_SHORT = { unrestricted: "All", own_physician: "OP", clinical: "CC", cardio: "DS", biobank: "GRU" };
const armShort = (arm) => ({ arm2rare: "Scenario 2, rare" })[arm] || `Scenario ${arm.slice(3)}`;
const REQUESTER_ORDER = REQUESTERS.map(([, label]) => label);
const armLabel = (arm) => ({
  arm1: fill("Scenario 1: {arm1Genomes} gene-span slices"), arm2: fill("Scenario 2: cohort of {cohort}"),
  arm2rare: "Scenario 2: rare in the panel", arm3: fill("Scenario 3: complete {wholeGenome} VCF"),
  arm4: fill("Scenario 4: complete {arm4Participant} VCF"),
})[arm] || arm;

function table(columns, rows) {
  const head = columns.map((c) => `<th class="${c.num ? "num" : ""}">${esc(c.label)}</th>`).join("");
  const body = rows.map((r) => `<tr>${columns.map((c) => {
    const v = c.html ? c.html(r) : esc(c.format ? c.format(r[c.key], r) : r[c.key] ?? "N/A");
    return `<td class="${c.num ? "num" : ""}">${v}</td>`;
  }).join("")}</tr>`).join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

const ARTIFACT_LABEL = { "nt.gz": "N-Triples.gz", hdt: "HDT", cottas: "COTTAS" };
const SCALE_OUTCOME = {
  PASS: "Answer agrees", TIMEOUT: "Timeout", CRASHED: "Engine crashed", EXECUTION_FAILED: "Execution failed",
  ENDPOINT_UNAVAILABLE: "Endpoint unavailable", NOT_RUN: "Not run", MISMATCH: "Answer differs", MIXED: "Mixed outcomes",
};
const scalePath = (cell) => cell.engine === "qlever" ? `QLever ← ${ARTIFACT_LABEL[cell.artifact]}` : `Native ${ARTIFACT_LABEL[cell.artifact]}`;
const scaleGraph = (cell) => `${cell.scale === "whole" ? "Complete HG005 VCF" : "HG005 slice"} · ${num(cell.records)} records · ${millions(cell.triples)} triples`;
function scaleQueryRows() {
  return D.retrieval.scaleComparison.cells.flatMap((cell) => cell.queries.map((q) => ({
    ...q, scale: cell.scale, engine: cell.engine, artifact: cell.artifact,
    graph: scaleGraph(cell), path: scalePath(cell), replicates: cell.replicates,
    completed: cell.completed == null ? "Not run" : `${cell.completed}/${cell.total}`,
    question: q.label.split(" ")[0], outcome: SCALE_OUTCOME[q.status] || q.status,
    symbol: { PASS: "✓", TIMEOUT: "T", CRASHED: "×", EXECUTION_FAILED: "×", ENDPOINT_UNAVAILABLE: "–", NOT_RUN: "·" }[q.status] || "?",
  })));
}
const archivedQueryLink = (r) => r.sources.length
  ? r.sources.map((s, i) => `<a href="${REPO}/${s.endsWith('.json') ? 'blob' : 'tree'}/main/${esc(s)}" target="_blank" rel="noopener">Run ${i + 1}</a>`).join(" · ")
  : "Not run";

// --------------------------------------------------------------- charts
// Each chart: title, help (the ⓘ), optional caption, spec(t) and rows() for its table.
const CHARTS = {
  mutationScores: {
    title: "Detection of injected faults by validation layer",
    help: "{faults} targeted changes to coordinates, alleles, filters, metadata, phasing, sample indexes and relationships were injected into a converted graph. Bars give the number detected by the source-comparison queries alone, with the default SHACL shapes, with all vcfcv shapes, and with the full SHACL profile, which adds VCF-RDFizer's four agreement constraints to all vcfcv shapes. A shape detects a fault only when it reports a violation the uncorrupted control graph does not.",
    rows: () => {
      const s = D.fidelity.mutation.scores;
      return [
        { layer: "Source-comparison queries", detected: s.queries.detected, total: s.queries.total },
        { layer: "Queries and default SHACL shapes", detected: s.core.detected, total: s.core.total },
        { layer: "Queries and all vcfcv shapes", detected: s.vcfCore.detected, total: s.vcfCore.total },
        { layer: "Queries and the full SHACL profile", detected: s.full.detected, total: s.full.total },
      ];
    },
    columns: [{ key: "layer", label: "Layer" }, { key: "detected", label: "Detected", num: true }, { key: "total", label: "Injected", num: true }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 160,
        encoding: {
          y: { field: "layer", type: "nominal", sort: null, title: null },
          x: { field: "detected", type: "quantitative", scale: { domain: [0, rows[0].total] }, title: "Faults detected" },
          tooltip: [{ field: "layer", title: "Layer" }, { field: "detected", title: "Detected" }, { field: "total", title: "Injected" }],
        },
        layer: [
          { mark: { type: "bar", color: t.series[0], height: 18 } },
          { mark: { type: "text", align: "right", dx: -6, color: t.onSeqStrong, fontWeight: 600 },
            encoding: { text: { value: { expr: "datum.detected + ' / ' + datum.total" } } } },
        ],
      };
    },
  },

  mutationClasses: {
    title: "The {faultClasses} fault classes not detected by the source-comparison queries",
    help: "Each row is a fault class that the source-comparison queries do not detect. Cells give the number of its faults detected by each set of shapes. The default SHACL shapes check cardinality and datatypes and detect none of them. All vcfcv shapes add the vcfcv SHACL-SPARQL constraints for value agreement, index uniqueness and record order. The full SHACL profile adds VCF-RDFizer's four agreement constraints ({shaclVersion}) for derived values no vcfcv shape reads: allele kind, contig count, per-allele value links and phasing status.",
    caption: "In {shaclVersion}, the SHACL-SPARQL constraints run once each over a QLever index, so they have no graph-size limit.",
    rows: () => D.fidelity.mutation.missedByQueries.flatMap((m) => [
      { class: m.class.replace(/_/g, " "), profile: "Default SHACL shapes", caught: m.core, mutations: m.mutations },
      { class: m.class.replace(/_/g, " "), profile: "All vcfcv shapes", caught: m.vcfCore, mutations: m.mutations },
      { class: m.class.replace(/_/g, " "), profile: "Full SHACL profile", caught: m.full, mutations: m.mutations },
    ]),
    columns: [{ key: "class", label: "Fault class" }, { key: "profile", label: "Shapes" }, { key: "caught", label: "Detected", num: true }, { key: "mutations", label: "Faults", num: true }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 300,
        transform: [{ calculate: "datum.caught / datum.mutations", as: "share" }],
        encoding: {
          y: { field: "class", type: "nominal", title: null },
          x: { field: "profile", type: "nominal", title: null, sort: ["Default SHACL shapes", "All vcfcv shapes", "Full SHACL profile"], axis: { orient: "top", labelAngle: 0 } },
          tooltip: [{ field: "class", title: "Fault class" }, { field: "profile", title: "Shapes" }, { field: "caught", title: "Detected" }, { field: "mutations", title: "Faults" }],
        },
        layer: [
          { mark: { type: "rect", stroke: t.surface, strokeWidth: 2, cornerRadius: 3 },
            encoding: { color: { field: "share", type: "quantitative", scale: { domain: [0, 1], range: t.seq }, legend: null } } },
          { mark: { type: "text", fontWeight: 600 },
            encoding: {
              text: { value: { expr: "datum.caught + ' / ' + datum.mutations" } },
              color: { condition: { test: "datum.share >= 0.5", value: t.onSeqStrong }, value: t.text },
            } },
        ],
      };
    },
  },

  matches: {
    title: "Matches each requester may receive, by scenario",
    help: "Participant–variant–gene matches to a ClinVar classification in an {geneList} gene that each requester may receive under the simulated consents, with the share of the unrestricted answer. The RDF and conventional workflows returned identical match sets in every cell. Only Scenario 4 includes the participant's own physician as a requester.",
    rows: () => {
      const out = [];
      for (const [arm, data] of Object.entries(D.usecase.arms)) {
        const sets = [[arm, data.carriers]];
        if (Object.keys(data.rare || {}).length) sets.push([`${arm}rare`, data.rare]);
        for (const [key, matches] of sets) {
          for (const [r, label] of REQUESTERS) {
            const c = matches[r];
            if (!c) continue;
            out.push({ arm: armLabel(key), armShort: armShort(key), requester: label, requesterShort: REQUESTER_SHORT[r],
                       matches: c.rdf, conventional: c.baseline, agree: c.agree ? "identical" : "DIFFER",
                       share: matches.unrestricted.rdf ? c.rdf / matches.unrestricted.rdf : null });
          }
        }
      }
      return out;
    },
    columns: [{ key: "arm", label: "Scenario" }, { key: "requester", label: "Requester" }, { key: "matches", label: "RDF workflow", num: true, format: (v) => num(v) },
      { key: "conventional", label: "Conventional workflow", num: true, format: (v) => num(v) }, { key: "agree", label: "Match sets" }],
    spec(t, rows, width) {
      // A phone gets the paper's short labels (Figure 5) and counts only, so the five columns stay legible.
      const narrow = width < 600;
      return {
        data: { values: rows }, height: 240,
        encoding: {
          y: { field: narrow ? "armShort" : "arm", type: "nominal", sort: null, title: null, axis: { labelLimit: 260 } },
          x: { field: narrow ? "requesterShort" : "requester", type: "nominal", sort: narrow ? Object.values(REQUESTER_SHORT) : REQUESTER_ORDER,
               title: null, axis: { orient: "top", labelAngle: 0, labelLimit: 150 } },
          tooltip: [{ field: "arm", title: "Scenario" }, { field: "requester", title: "Requester" }, { field: "matches", title: "RDF workflow", format: "," },
            { field: "conventional", title: "Conventional workflow", format: "," }, { field: "agree", title: "Match sets" }, { field: "share", title: "Share of unrestricted", format: ".0%" }],
        },
        layer: [
          { mark: { type: "rect", stroke: t.surface, strokeWidth: 2, cornerRadius: 3 },
            encoding: { color: { field: "share", type: "quantitative", scale: { domain: [0, 1], range: t.seq },
              legend: { title: "Share of unrestricted", format: ".0%", direction: "horizontal", gradientLength: 160 } } } },
          { mark: { type: "text", fontWeight: 600 },
            encoding: {
              text: { value: { expr: narrow ? "datum.matches >= 1000 ? format(datum.matches / 1000, '.1f') + 'k' : format(datum.matches, ',')"
                : "format(datum.matches, ',') + (datum.requester == 'All (no policy)' ? '' : '  (' + format(datum.share, '.0%') + ')')" } },
              color: { condition: { test: "datum.share >= 0.5", value: t.onSeqStrong }, value: t.text },
            } },
        ],
      };
    },
  },

  participants: {
    title: "Scenario 1: matches per participant and requester",
    help: "Per-file consents determine each answer: {consents}. The cohort rule restricts the {restrictedGenes} cancer-predisposition genes to clinical care.",
    rows: () => {
      const g = D.usecase.arms.arm1.grid;
      return Object.entries(g.rows).flatMap(([requester, counts]) =>
        counts.map((c, i) => ({ requester: REQUESTER_LABEL[requester] || requester, participant: g.participants[i], carriers: c })));
    },
    columns: [{ key: "participant", label: "Participant" }, { key: "requester", label: "Requester" }, { key: "carriers", label: "Matches", num: true, format: (v) => num(v) }],
    spec(t, rows, width) {
      const max = Math.max(...rows.map((r) => r.carriers));
      return {
        data: { values: rows }, height: 190,
        encoding: {
          y: { field: "requester", type: "nominal", sort: REQUESTER_ORDER, title: null, axis: { labelLimit: 160 } },
          x: { field: "participant", type: "nominal", sort: null, title: null, axis: { orient: "top", labelAngle: width < 600 ? -40 : 0 } },
          tooltip: [{ field: "participant", title: "Participant" }, { field: "requester", title: "Requester" }, { field: "carriers", title: "Matches", format: "," }],
        },
        layer: [
          { mark: { type: "rect", stroke: t.surface, strokeWidth: 2, cornerRadius: 3 },
            encoding: { color: { field: "carriers", type: "quantitative", scale: { domain: [0, max], range: t.seq }, legend: null } } },
          { mark: { type: "text", fontWeight: 600 },
            encoding: { text: { field: "carriers", format: "," },
                        color: { condition: { test: `datum.carriers >= ${max / 2}`, value: t.onSeqStrong }, value: t.text } } },
        ],
      };
    },
  },

  effort: {
    title: "Lines added and removed by each applied change",
    help: "Four changes were applied to both workflows as edits; after each, both workflows were rerun on a fixture and had to release the same records. Bars to the right of zero are lines added and to the left lines removed (non-blank, non-comment lines), summed over the files each workflow changes.",
    caption: "Initially authored rules, excluding data: RDF workflow {rdfRules}; conventional workflow {baselineRules}.",
    rows: () => D.usecase.effort.scenarios.flatMap((s) => ["rdf", "baseline"].flatMap((route) => {
      const files = Object.entries(s.edits[route]);
      const added = files.reduce((a, [, e]) => a + e.added, 0);
      const removed = files.reduce((a, [, e]) => a + e.removed, 0);
      const touched = files.filter(([, e]) => e.added || e.removed).map(([f, e]) => `${f} +${e.added}/−${e.removed}`).join("; ");
      const label = route === "rdf" ? "RDF workflow" : "Conventional workflow";
      return [{ scenario: s.summary, route: label, kind: "added", lines: added, files: touched },
              { scenario: s.summary, route: label, kind: "removed", lines: -removed, files: touched }];
    })),
    columns: [{ key: "scenario", label: "Change" }, { key: "route", label: "Workflow" }, { key: "kind", label: "" }, { key: "lines", label: "Lines", num: true, format: (v) => num(Math.abs(v)) }, { key: "files", label: "Files" }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 260,
        encoding: {
          y: { field: "scenario", type: "nominal", sort: null, title: null, axis: { labelLimit: 320 } },
          yOffset: { field: "route", sort: ["RDF workflow", "Conventional workflow"] },
          x: { field: "lines", type: "quantitative", title: "Lines removed ← → lines added" },
          color: { field: "route", type: "nominal", scale: { domain: ["RDF workflow", "Conventional workflow"], range: [t.series[0], t.series[1]] }, title: null },
          tooltip: [{ field: "scenario", title: "Change" }, { field: "route", title: "Workflow" }, { field: "kind", title: "Lines" }, { field: "files", title: "Files" }],
        },
        layer: [
          { mark: { type: "bar", height: { band: 0.8 } } },
          { mark: { type: "text", fontSize: 10, align: "left", dx: 4, color: t.muted }, transform: [{ filter: "datum.lines > 0" }],
            encoding: { text: { value: { expr: "'+' + datum.lines" } } } },
          { mark: { type: "text", fontSize: 10, align: "right", dx: -4, color: t.muted }, transform: [{ filter: "datum.lines < 0" }],
            encoding: { text: { value: { expr: "'−' + abs(datum.lines)" } } } },
        ],
      };
    },
  },

  usecaseCost: {
    title: "Stage costs of the RDF workflow by scenario, with the conventional workflow",
    help: "Shown for the clinical-care requester (CC), which is present in every scenario. Conversion and linking are performed once per scenario and include ClinVar; release-view writing, validation and indexing, and the query (median of {queryReplicates} runs), are performed per requester. The conventional workflow is one run for all requesters, including container startup. Neither workflow's time includes the preprocessing they share. The data table lists every requester.",
    caption: "Most linked-workflow cost occurs before the first query and increases with the scenario's graph size, whereas query time remains close to the fixed cost of the ClinVar join. The conventional workflow, run once for all requesters, finished in less time than any RDF conversion.",
    rows: () => {
      const stages = [["convert", "Conversion"], ["link", "Linking"], ["view", "View writing"], ["check", "View validation"], ["index", "View indexing"], ["query", "Query"]];
      return Object.entries(D.usecase.arms).flatMap(([arm, data]) => {
        const c = data.costs;
        return Object.entries(c.requesters).flatMap(([requester, r]) => stages.map(([key, stage]) => ({
          arm: armLabel(arm), requester: REQUESTER_LABEL[requester] || requester, requesterKey: requester, stage,
          seconds: key === "convert" || key === "link" ? c[key] : r[key] ?? null,
          perArm: key === "convert" || key === "link",
        }))).filter((row) => !row.perArm || row.requesterKey === "clinical").concat([{
          arm: armLabel(arm), requester: "All requesters", requesterKey: "all", stage: "Conventional workflow",
          seconds: c.conventional, perArm: true,
        }]);
      }).map((row) => ({ ...row, label: secs(row.seconds) }));
    },
    columns: [{ key: "arm", label: "Scenario" }, { key: "requester", label: "Requester" }, { key: "stage", label: "Stage" }, { key: "seconds", label: "Time", num: true, format: (v) => secs(v) }],
    spec(t, rows, width) {
      const shown = rows.filter((r) => (r.requesterKey === "clinical" || r.requesterKey === "all") && r.seconds > 0);
      return {
        data: { values: shown }, height: 340,
        encoding: {
          y: { field: "stage", type: "nominal", sort: ["Conversion", "Linking", "View writing", "View validation", "View indexing", "Query", "Conventional workflow"], title: null,
               ...(width < 600 ? { axis: { labelExpr: "datum.label == 'Conventional workflow' ? ['Conventional', 'workflow'] : datum.label" } } : {}) },
          yOffset: { field: "arm", sort: null },
          x: { field: "seconds", type: "quantitative", scale: { type: "log" }, title: "Seconds (log scale)",
               axis: { values: [1, 10, 100, 1000, 10000], format: "," } },
          color: { field: "arm", type: "nominal", title: null, sort: null, scale: { range: t.series } },
          tooltip: [{ field: "arm", title: "Scenario" }, { field: "stage", title: "Stage" }, { field: "label", title: "Time" }],
        },
        layer: [
          { mark: "point" },
          ...(width >= 600 ? [{ mark: { type: "text", align: "left", dx: 9, fontSize: 10 }, encoding: { text: { field: "label" }, color: { value: t.muted } } }] : []),
        ],
      };
    },
  },

  converters: {
    title: "Agreement of each converter's graph with the source-derived oracle",
    help: "Each cell is one content question on one input, translated to the converter's vocabulary and compared with the same source-derived oracle, normalization, comparator and QLever build used for VCF-RDFizer. A question is reported as not represented when the graph lacks the required information.",
    ownWidth: true,
    rows: () => {
      const tools = Object.fromEntries(D.converters.tools.map((x) => [x.id, x.name]));
      const inputs = Object.fromEntries(D.converters.inputs.map((x) => [x.id, x.label]));
      const questions = Object.fromEntries(D.converters.questions.map((x) => [x.id, x.label]));
      const outcome = { PASS: "Matches the oracle", MISMATCH: "Differs from the oracle", NOT_REPRESENTED: "Not represented" };
      return D.converters.outcomes.map((o) => ({
        tool: tools[o.tool] || o.tool, input: inputs[o.input] || o.input, question: questions[o.question].split(" ")[0],
        questionLabel: questions[o.question], outcome: outcome[o.status] || o.status,
        mark: { PASS: "✓", MISMATCH: "×", NOT_REPRESENTED: "–" }[o.status] || "?",
      }));
    },
    columns: [{ key: "input", label: "Input" }, { key: "tool", label: "Converter" }, { key: "questionLabel", label: "Question" }, { key: "outcome", label: "Outcome" }],
    spec(t, rows, width) {
      const toolOrder = D.converters.tools.map((x) => x.name);
      const qOrder = D.converters.questions.map((x) => x.label.split(" ")[0]);
      const sideBySide = width >= 760;
      const cell = Math.max(22, Math.min(width > 1000 ? 58 : 46, ((sideBySide ? (width - 180) / 2 : width - 180) - 30) / qOrder.length));
      return {
        data: { values: rows },
        facet: { [sideBySide ? "column" : "row"]: { field: "input", type: "nominal", title: null, sort: D.converters.inputs.map((x) => x.label),
          header: { labelFontSize: 12, labelFontWeight: 600, labelColor: t.text, labelAnchor: "start", labelOrient: "top" } } },
        spec: {
          width: cell * qOrder.length, height: Math.round(cell * 0.68) * toolOrder.length,
          encoding: {
            y: { field: "tool", type: "nominal", sort: toolOrder, title: null, axis: { labelLimit: 170 } },
            x: { field: "question", type: "nominal", sort: qOrder, title: null, axis: { orient: "top", labelAngle: 0 } },
            tooltip: [{ field: "tool", title: "Converter" }, { field: "input", title: "Input" }, { field: "questionLabel", title: "Question" }, { field: "outcome", title: "Outcome" }],
          },
          layer: [
            { mark: { type: "rect", stroke: t.surface, strokeWidth: 2, cornerRadius: 3 },
              encoding: { color: { field: "outcome", type: "nominal", title: null,
                scale: { domain: ["Matches the oracle", "Differs from the oracle", "Not represented"], range: [t.series[0], t.series[1], t.grid] } } } },
            { mark: { type: "text", fontWeight: 700, fontSize: 13 },
              encoding: { text: { field: "mark" }, color: { condition: { test: "datum.outcome == 'Not represented'", value: t.muted }, value: t.onSeqStrong } } },
          ],
        },
        resolve: { scale: { x: "shared", y: "shared" } },
      };
    },
  },

  bioInterchange: {
    title: "BioInterchange and VCF-RDFizer: same answers on the shared inputs, different graphs",
    help: "BioInterchange is the only other converter that answered all eight content questions on one shared input. This compares it with VCF-RDFizer on what the eight questions do not show: the HG005 header, the core benchmark's difficult-input VCFs (BioInterchange in the reviewer follow-up, VCF-RDFizer in the core benchmark), how records and alleles are represented, and conversion cost. Hover a cell for details.",
    caption: "Colour marks whether the source VCF's content is kept; cost cells are measurements, not judgements. BioInterchange converts far faster with less memory, but loses the HG005 header, fails on missing values, and writes records, alleles and samples as blank nodes. On a small VCF written for the follow-up, it also wrote a call with one missing allele as homozygous reference. VCF-RDFizer's time spans all its stages and container start-ups.",
    ownWidth: true,
    rows: () => D.converters.bioInterchange.map((r) => ({ ...r,
      outcome: { kept: "Kept or agrees", altered: "Partly kept", lost: "Lost or failed", measured: "Measured cost" }[r.assessment] })),
    columns: [{ key: "group", label: "Comparison" }, { key: "aspect", label: "Aspect" }, { key: "tool", label: "Converter" },
      { key: "value", label: "Result" }, { key: "outcome", label: "Assessment" }, { key: "detail", label: "Detail" },
      { label: "Archived evidence", html: (r) => r.source ? `<a href="${REPO}/tree/main/${esc(r.source)}" target="_blank" rel="noopener">Open</a>` : "Supplement S2" }],
    spec(t, rows, width) {
      const groups = [...new Set(rows.map((r) => r.group))];
      const outcomes = ["Kept or agrees", "Partly kept", "Lost or failed", "Measured cost"];
      const colors = [t.series[0], t.series[3], t.series[1], t.grid];
      // The aspect labels take a fixed column. The two converter columns share the rest of the card.
      const narrow = width < 600;
      const labelWidth = narrow ? 96 : 210;
      const colWidth = Math.max(narrow ? 80 : 100, Math.floor((width - labelWidth - 40) / 2));
      const fontSize = narrow ? 11 : 12.5;
      return {
        data: { values: rows }, spacing: 18,
        facet: { row: { field: "group", type: "nominal", sort: groups, title: null,
          header: { labelFontSize: 12.5, labelFontWeight: 700, labelColor: t.text, labelAnchor: "start", labelOrient: "top", labelPadding: 6 } } },
        spec: {
          width: colWidth * 2, height: { step: 34 },
          encoding: {
            y: { field: "aspect", type: "nominal", sort: null, title: null,
                 axis: { labelLimit: labelWidth, minExtent: labelWidth, domain: false, ticks: false, labelPadding: 10, labelFontSize: fontSize - 0.5 } },
            x: { field: "tool", type: "nominal", sort: ["BioInterchange", "VCF-RDFizer"], title: null,
                 axis: { orient: "top", labelAngle: 0, labelFontWeight: 700, labelFontSize: 12.5, domain: false, ticks: false, labelPadding: 8 } },
            tooltip: [{ field: "group", title: "Comparison" }, { field: "aspect", title: "Aspect" }, { field: "tool", title: "Converter" },
              { field: "value", title: "Result" }, { field: "outcome", title: "Assessment" }, { field: "detail", title: "Detail" }],
          },
          layer: [
            { mark: { type: "rect", stroke: t.surface, strokeWidth: 4, cornerRadius: 6 },
              encoding: { color: { field: "outcome", type: "nominal", title: null,
                scale: { domain: outcomes, range: colors },
                legend: narrow ? { orient: "bottom", direction: "vertical" } : { orient: "top", direction: "horizontal" } } } },
            { mark: { type: "text", fontWeight: 600, fontSize, limit: colWidth - 8 },
              encoding: { text: { field: "value" },
                color: { condition: { test: "datum.assessment == 'measured'", value: t.text }, value: t.onSeqStrong } } },
          ],
        },
        resolve: { scale: { y: "independent" } },
      };
    },
  },

  records: {
    title: "Record scaling of conversion cost",
    help: "Each line is one measure of conversion on the HG005 record-count series ({ladder} records, {ladderReplicates} replicates each, then the complete {wholeRecords}-record VCF), relative to its value on the smallest input. Medians of the replicates.",
    rows: () => {
      const r = D.scaling.records;
      const measures = { triples: "Triples", wall: "End-to-end time", disk: "Peak workspace", rss: "Mapping-stage resident memory" };
      return r.rungs.flatMap((n, i) => Object.entries(measures).map(([k, label]) => ({
        records: n, measure: label, growth: r.median[k][i] / r.median[k][0],
        value: k === "wall" ? secs(r.median[k][i]) : k === "triples" ? millions(r.median[k][i])
          : k === "disk" ? `${num(r.median[k][i] / 1e9, 2)} GB` : `${num(r.median[k][i] * 1024 / 1e9, 2)} GB`,
      })));
    },
    columns: [{ key: "records", label: "Records", num: true, format: (v) => num(v) }, { key: "measure", label: "Measure" }, { key: "value", label: "Value", num: true }, { key: "growth", label: "× smallest", num: true, format: (v) => num(v, 1) }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 280,
        encoding: {
          x: { field: "records", type: "quantitative", scale: { type: "log" }, title: "Records (HG005)",
               axis: { values: D.scaling.records.rungs, labelExpr: `datum.value == ${D.scaling.records.wholeFileRecords} ? '${D.facts.wholeRecords} (complete)' : format(datum.value, '~s')` } },
          y: { field: "growth", type: "quantitative", scale: { type: "log" }, title: "Growth relative to the smallest input" },
          color: { field: "measure", type: "nominal", title: null, sort: ["Triples", "End-to-end time", "Peak workspace", "Mapping-stage resident memory"] },
          tooltip: [{ field: "measure" }, { field: "records", format: "," }, { field: "value" }, { field: "growth", title: "× smallest", format: ".1f" }],
        },
        layer: [{ mark: "line" }, { mark: "point" }],
      };
    },
  },

  samples: {
    title: "Sample representation: triples and stored bytes",
    help: "The same {sampleRecords} 1000 Genomes records converted with {samplesMin} to {samplesMax} sample columns under both profiles. Select a measure: condensed triple counts remain nearly constant while its stored bytes grow, because per-sample values are encoded in vector literals.",
    rows: () => {
      const s = D.scaling.samples;
      const measures = { triples: "Triples", nt: "Gzip-framed N-Triples (bytes)", hdt: "HDT (bytes)" };
      const out = [];
      for (const [profile, label] of [["expanded", "Expanded"], ["condensed", "Condensed"]]) {
        s[profile].x.forEach((n, i) => {
          for (const [k, m] of Object.entries(measures)) out.push({ samples: n, profile: label, measure: m, value: s[profile][k][i] });
        });
      }
      s.condensed.x.forEach((n, i) => {
        for (const m of ["Gzip-framed N-Triples (bytes)", "HDT (bytes)"]) out.push({ samples: n, profile: "Input VCF", measure: m, value: s.condensed.vcf[i] });
      });
      return out;
    },
    columns: [{ key: "measure", label: "Measure" }, { key: "profile", label: "Series" }, { key: "samples", label: "Samples", num: true, format: (v) => num(v) }, { key: "value", label: "Value", num: true, format: (v) => num(v) }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 280,
        params: [{ name: "measure", value: "Triples",
          bind: { input: "select", options: ["Triples", "Gzip-framed N-Triples (bytes)", "HDT (bytes)"], name: "Measure " } }],
        transform: [{ filter: "datum.measure == measure" }],
        encoding: {
          x: { field: "samples", type: "quantitative", scale: { type: "log" }, title: fill("Sample columns ({sampleRecords} records)"), axis: { values: D.scaling.samples.expanded.x } },
          y: { field: "value", type: "quantitative", scale: { type: "log" }, title: null, axis: { format: "~s" } },
          color: { field: "profile", type: "nominal", title: null,
                   scale: { domain: ["Expanded", "Condensed", "Input VCF"], range: [t.series[1], t.series[0], t.context] } },
          tooltip: [{ field: "profile" }, { field: "samples", format: "," }, { field: "measure" }, { field: "value", format: ",.0f" }],
        },
        layer: [{ mark: "line" }, { mark: "point" }],
      };
    },
  },

  storage: {
    title: "Peak workspace by storage mode",
    help: "Paired runs of the plain and space-optimized storage modes on the same inputs. Both produce identical triples and final artifact sizes; space-optimized storage reduces only the peak transient workspace, with a {spaceTimeCost} increase in time.",
    rows: () => {
      const names = { slice: "HG005 slice", larger: "test-larger" };
      return Object.entries(D.scaling.storage).flatMap(([key, modes]) => Object.entries(modes).map(([mode, m]) => ({
        input: `${names[key] || key} (${millions(m.triples)} triples)`, mode: mode === "plain" ? "Plain" : "Space-optimized",
        gb: m.peakBytes / 1e9, time: secs(m.wallSeconds),
      })));
    },
    columns: [{ key: "input", label: "Input" }, { key: "mode", label: "Storage mode" }, { key: "gb", label: "Peak workspace (GB)", num: true, format: (v) => num(v, 2) }, { key: "time", label: "End-to-end time", num: true }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 130,
        encoding: {
          y: { field: "input", type: "nominal", title: null },
          x: { field: "gb", type: "quantitative", scale: { type: "log" }, title: "Peak workspace (GB, log scale)", axis: { values: [0.1, 1, 10, 100], format: "~g" } },
          tooltip: [{ field: "input", title: "Input" }, { field: "mode", title: "Storage mode" }, { field: "gb", title: "Peak workspace (GB)", format: ".2f" }, { field: "time", title: "End-to-end time" }],
        },
        layer: [
          { mark: { type: "rule", color: t.grid, strokeWidth: 3 }, encoding: { detail: { field: "input" } } },
          { mark: "point", encoding: { color: { field: "mode", type: "nominal", title: null, scale: { domain: ["Plain", "Space-optimized"], range: [t.context, t.series[0]] } } } },
        ],
      };
    },
  },

  representations: {
    title: "Artifact size relative to gzip-framed N-Triples",
    help: "For each corpus input (first {corpusRecords} records; HG005 complete), the size of the HDT and COTTAS artifacts built from the same graph, divided by the size of the gzip-framed N-Triples. Hover for construction times.",
    rows: () => D.scaling.corpus.flatMap((r) => {
      const input = `${r.name.replace("(whole)", "(complete)")} · ${millions(r.triples)}`;
      return [{ input, artifact: "COTTAS", ratio: r.cottas / r.nt, build: secs(r.cottas_s) },
              { input, artifact: "HDT", ratio: r.hdt / r.nt, build: secs(r.hdt_s) }];
    }),
    columns: [{ key: "input", label: "Input" }, { key: "artifact", label: "Artifact" }, { key: "ratio", label: "× N-Triples", num: true, format: (v) => num(v, 2) }, { key: "build", label: "Construction time", num: true }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 260,
        encoding: {
          y: { field: "input", type: "nominal", sort: null, title: null },
          x: { field: "ratio", type: "quantitative", scale: { domain: [0, 2] }, title: "Size ÷ gzip-framed N-Triples" },
          tooltip: [{ field: "input", title: "Input" }, { field: "artifact", title: "Artifact" }, { field: "ratio", title: "× N-Triples", format: ".2f" }, { field: "build", title: "Construction time" }],
        },
        layer: [
          { mark: { type: "rule", color: t.axis, strokeDash: [4, 3] }, encoding: { x: { datum: 1 }, y: null } },
          { mark: { type: "rule", color: t.grid, strokeWidth: 3 }, encoding: { detail: { field: "input" } } },
          { mark: "point", encoding: { color: { field: "artifact", type: "nominal", title: null, scale: { domain: ["COTTAS", "HDT"], range: [t.series[0], t.series[1]] } } } },
        ],
      };
    },
  },

  perQuestion: {
    title: "Individual questions: indexed QLever queries and full cyvcf2 parses",
    help: "Each question on the {sliceTriples}-triple graph of {sliceRecords} HG005 records, mean of {engineReplicates} replicates. Each cyvcf2 answer requires a full parse of the VCF. QLever times exclude the {qleverIndex} index build. The last row compares the {questions}-question batch, which one cyvcf2 pass answers.",
    rows: () => {
      const r = D.retrieval;
      const rows = r.perQuestion.map((q) => ({ question: q.label, sparql: q.sparql, parser: q.parser, speedup: q.parser / q.sparql }));
      rows.push({ question: fill("{questions}-question batch").replace(/^./, (c) => c.toUpperCase()), sparql: r.batch.sparql, parser: r.batch.parser, speedup: r.batch.parser / r.batch.sparql });
      return rows;
    },
    columns: [{ key: "question", label: "Question" }, { key: "sparql", label: "Indexed QLever query", num: true, format: (v) => secs(v) }, { key: "parser", label: "Full cyvcf2 parse", num: true, format: (v) => secs(v) },
      { key: "speedup", label: "Parse time ÷ query time", num: true, format: (v) => `${num(v, v >= 10 ? 0 : 1)}×` }],
    spec(t, rows) {
      const long = rows.flatMap((r) => [{ ...r, side: "Indexed QLever query", seconds: r.sparql }, { ...r, side: "Full cyvcf2 parse", seconds: r.parser }]);
      return {
        data: { values: long }, height: 360,
        encoding: {
          y: { field: "question", type: "nominal", sort: null, title: null },
          x: { field: "seconds", type: "quantitative", scale: { type: "log" }, title: "Seconds (log scale)",
               axis: { values: [0.001, 0.01, 0.1, 1, 10, 100], format: "~g" } },
          tooltip: [{ field: "question", title: "Question" }, { field: "sparql", title: "Indexed QLever query (s)", format: ".3f" }, { field: "parser", title: "Full cyvcf2 parse (s)", format: ".2f" }, { field: "speedup", title: "Parse time ÷ query time", format: ",.1f" }],
        },
        layer: [
          { mark: { type: "rule", color: t.grid, strokeWidth: 3 }, encoding: { detail: { field: "question" } } },
          { mark: "point", encoding: { color: { field: "side", type: "nominal", title: null, scale: { domain: ["Indexed QLever query", "Full cyvcf2 parse"], range: [t.series[0], t.context] } } } },
        ],
      };
    },
  },

  engines: {
    title: "Query time by SPARQL engine",
    help: "Total time for the {questions} questions on the {fixtureTriples}-triple fixture graph under each SPARQL engine: mean of {engineRuns} runs ({engineArtifacts} artifacts in each of {engineReplicates} replicates), with the range. All engines returned the same answers in every run.",
    rows: () => Object.entries(D.retrieval.engines).map(([engine, e]) => ({
      engine: { qlever: "QLever", comunica: "Comunica (N-Triples)", cottas: "Comunica (COTTAS, DuckDB)", hdt: "Comunica (HDT)" }[engine] || engine,
      mean: e.mean, min: e.min, max: e.max, runs: e.runs,
    })).sort((a, b) => a.mean - b.mean),
    columns: [{ key: "engine", label: "Engine" }, { key: "mean", label: "Mean", num: true, format: (v) => secs(v) }, { key: "min", label: "Minimum", num: true, format: (v) => secs(v) }, { key: "max", label: "Maximum", num: true, format: (v) => secs(v) }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 150,
        encoding: {
          y: { field: "engine", type: "nominal", sort: null, title: null },
          tooltip: [{ field: "engine", title: "Engine" }, { field: "mean", format: ".1f", title: "Mean (s)" }, { field: "min", format: ".1f", title: "Minimum (s)" }, { field: "max", format: ".1f", title: "Maximum (s)" }],
        },
        layer: [
          { mark: { type: "bar", color: t.series[0], height: 16 }, encoding: { x: { field: "mean", type: "quantitative", title: `${D.facts.qRange} total (s)` } } },
          { mark: { type: "rule", color: t.muted }, encoding: { x: { field: "min", type: "quantitative" }, x2: { field: "max" } } },
          { mark: { type: "text", align: "left", dx: 6, color: t.muted },
            encoding: { x: { field: "max", type: "quantitative" }, text: { value: { expr: "format(datum.mean, '.1f') + ' s'" } } } },
        ],
      };
    },
  },

  costBySize: {
    title: "QLever query time per million triples, up to {maxTriples} triples",
    help: "QLever time for the {questions} questions (sum of per-question medians) divided by the graph size in millions of triples. The data table lists the host on which each graph was queried.",
    rows: () => D.retrieval.costBySize.map((r) => ({
      graph: { small: "Fixture", large: "HG005 slice", whole: "Complete HG005 VCF" }[r.graph] || r.graph.replace(/^r(\d+)$/, (_, n) => `${num(Number(n) / 1e6)}M records`),
      triples: r.triples, seconds: r.seconds, perMillion: r.perMillion, host: r.host })),
    columns: [{ key: "graph", label: "Graph" }, { key: "triples", label: "Triples", num: true, format: (v) => num(v) }, { key: "seconds", label: "All questions", num: true, format: (v) => secs(v) },
      { key: "perMillion", label: "Seconds per million triples", num: true, format: (v) => num(v, 2) }, { key: "host", label: "Host" }],
    spec(t, rows) {
      const ranked = [...rows].sort((a, b) => a.triples - b.triples).map((r, rank) => ({ ...r, rank }));
      return {
        data: { values: ranked }, height: 220,
        encoding: {
          x: { field: "triples", type: "quantitative", scale: { type: "log", domain: [5e5, 1.5e9] }, title: "Triples (log scale)", axis: { values: [1e6, 1e7, 1e8, 1e9], format: "~s" } },
          y: { field: "perMillion", type: "quantitative", scale: { zero: true }, title: "Seconds per million triples" },
          tooltip: [{ field: "graph", title: "Graph" }, { field: "triples", format: ",", title: "Triples" }, { field: "seconds", format: ".1f", title: "Seconds" }, { field: "perMillion", format: ".2f", title: "Seconds per million triples" }, { field: "host", title: "Host" }],
        },
        layer: [
          { mark: { type: "line", color: t.series[0] } },
          { mark: { type: "point", color: t.series[0] } },
          // Labels alternate above and below the line, and the largest graph's is right-aligned, so
          // neighbouring labels do not collide in a narrow card.
          { mark: { type: "text", dy: -14, color: t.muted }, transform: [{ filter: "datum.rank % 2 == 0" }], encoding: { text: { field: "graph" } } },
          { mark: { type: "text", dy: 16, color: t.muted }, transform: [{ filter: `datum.rank % 2 == 1 && datum.rank < ${rows.length - 1}` }],
            encoding: { text: { field: "graph" } } },
          { mark: { type: "text", dy: 16, dx: 6, align: "right", color: t.muted }, transform: [{ filter: `datum.rank % 2 == 1 && datum.rank == ${rows.length - 1}` }],
            encoding: { text: { field: "graph" } } },
        ],
      };
    },
  },

  scaleCompletion: {
    title: "Same questions, different engines: completion at scale",
    help: "Each cell is one of the {questions} source-comparison questions. QLever cells combine all recorded replicates: an answer must match the source VCF in every run. Completed native answers are checked against the source-verified QLever answers. Native means Comunica over HDT or COTTAS (DuckDB). Hover for timings and open the table for raw responses.",
    caption: "QLever decodes each input to N-Triples and builds its own index, and native engines query the compressed stores directly. QLever ran {scaleQleverRuns} runs per tested path and the native engines {scaleNativeRuns} each, with the endpoint restarted after a timeout or crash so that every question has its own outcome. A dot means not run. The preflight checks and SHACL shapes were omitted.",
    ownWidth: true,
    // QLever was run on the 1M-record subset from N-Triples only, by design: HDT and COTTAS
    // inputs to QLever were measured on the complete VCF. Those two never-run paths are left
    // out rather than drawn as empty rows, which would read as missing data.
    rows: () => scaleQueryRows().filter((r) => !(r.scale === "r1000000" && r.engine === "qlever" && r.status === "NOT_RUN")),
    columns: [{ key: "graph", label: "Graph" }, { key: "path", label: "Engine ← input" },
      { key: "label", label: "Question" }, { key: "outcome", label: "Outcome" },
      { key: "replicates", label: "Runs", num: true }, { key: "completed", label: "Agreeing questions" },
      { key: "seconds", label: "Median elapsed", num: true, format: (v) => secs(v) }, { label: "Raw responses", html: archivedQueryLink }],
    spec(t, rows, width) {
      const questions = [...new Set(rows.map((r) => r.question))];
      // The full path order (QLever inputs, then native engines), so a graph that lacks some
      // paths keeps the same order as the others.
      const paths = [...new Set(scaleQueryRows().map((r) => r.path))].filter((p) => rows.some((r) => r.path === p));
      const outcomes = Object.values(SCALE_OUTCOME).filter((o) => rows.some((r) => r.outcome === o));
      const colors = { "Answer agrees": t.series[0], Timeout: t.series[3], "Engine crashed": t.series[1], "Execution failed": t.series[1],
        "Endpoint unavailable": t.context, "Not run": t.grid, "Answer differs": t.series[1], "Mixed outcomes": t.series[3] };
      return {
        data: { values: rows }, spacing: 20,
        facet: { row: { field: "graph", type: "nominal", sort: [...new Set(rows.map((r) => r.graph))], title: null,
          header: { labelFontSize: 12, labelFontWeight: 600, labelColor: t.text, labelAnchor: "start", labelOrient: "top" } } },
        spec: {
          // Each graph lists only its own paths, so the rows are sized per facet.
          width: Math.max(questions.length * 24, width - 175), height: { step: 30 },
          encoding: {
            y: { field: "path", type: "nominal", sort: paths, title: null, axis: { labelLimit: 160 } },
            x: { field: "question", type: "nominal", sort: questions, title: null, axis: { orient: "top", labelAngle: 0 } },
            tooltip: [{ field: "graph", title: "Graph" }, { field: "path", title: "Engine ← input" },
              { field: "label", title: "Question" }, { field: "outcome", title: "Outcome" },
              { field: "completed", title: "Agreeing questions" }, { field: "replicates", title: "Runs" },
              { field: "seconds", title: "Median elapsed (s)", format: ".3f" }],
          },
          layer: [
            { mark: { type: "rect", stroke: t.surface, strokeWidth: 2, cornerRadius: 3 },
              encoding: { color: { field: "outcome", type: "nominal", title: null,
                scale: { domain: outcomes, range: outcomes.map((o) => colors[o]) }, legend: { columns: 3 } } } },
            { mark: { type: "text", fontSize: 14, fontWeight: 700 },
              encoding: { text: { field: "symbol" }, color: { condition: { test: "datum.status == 'NOT_RUN'", value: t.muted }, value: t.text } } },
          ],
        },
        resolve: { scale: { x: "shared", y: "independent" } },
      };
    },
  },

  nativeQueryCosts: {
    title: "Time per question at {midTriples} triples",
    help: "Same HG005 slice and same questions on vcf-bench-3. QLever points are medians with the replicate range, and native engines have {scaleNativeRuns} run each, with a Node heap setting of {scaleNativeHeapMb} MB. Timeouts and crashes show time spent without a complete answer. Indexing, decoding and endpoint restarts are excluded.",
    caption: "Circles are completed, agreeing answers; triangles are unsuccessful executions. HDT reaches the per-query time limit on six questions. COTTAS runs out of memory on two and reaches the limit on one. The endpoint was restarted after each, so the next question still ran. Partial native workloads must not be compared with a full-workload total.",
    rows: () => scaleQueryRows().filter((r) => r.scale === "r1000000" && ["PASS", "TIMEOUT", "CRASHED", "EXECUTION_FAILED", "MISMATCH"].includes(r.status))
      .map((r) => ({ ...r, completion: r.status === "PASS" ? "Answered" : "No complete answer" })),
    columns: [{ key: "label", label: "Question" }, { key: "path", label: "Engine ← input" },
      { key: "outcome", label: "Outcome" }, { key: "seconds", label: "Elapsed", num: true, format: (v) => secs(v) },
      { key: "minSeconds", label: "Minimum", num: true, format: (v) => secs(v) },
      { key: "maxSeconds", label: "Maximum", num: true, format: (v) => secs(v) }, { label: "Raw responses", html: archivedQueryLink }],
    spec(t, rows) {
      return {
        data: { values: rows }, height: 360,
        encoding: {
          y: { field: "label", type: "nominal", sort: D.retrieval.perQuestion.map((r) => r.label), title: null, axis: { labelLimit: 225 } },
          x: { field: "seconds", type: "quantitative", scale: { type: "log" }, title: "Elapsed seconds (log scale)",
            axis: { values: [0.001, 0.01, 0.1, 1, 10, 100, 1000, 10000], format: "~g" } },
          color: { field: "path", type: "nominal", title: null, sort: [...new Set(rows.map((r) => r.path))] },
          tooltip: [{ field: "label", title: "Question" }, { field: "path", title: "Engine ← input" },
            { field: "outcome", title: "Outcome" }, { field: "seconds", title: "Elapsed (s)", format: ".3f" },
            { field: "minSeconds", title: "Minimum (s)", format: ".3f" }, { field: "maxSeconds", title: "Maximum (s)", format: ".3f" }],
        },
        layer: [
          { mark: { type: "rule", strokeWidth: 2 }, encoding: { x: { field: "minSeconds", type: "quantitative" }, x2: { field: "maxSeconds" } } },
          { mark: { type: "point", opacity: 1, strokeWidth: 1 }, encoding: {
            size: { condition: { test: "datum.status == 'PASS'", value: 70 }, value: 140 },
            shape: { field: "completion", type: "nominal", title: null,
              scale: { domain: ["Answered", "No complete answer"], range: ["circle", "triangle-up"] },
              legend: { symbolFillColor: t.muted, symbolStrokeColor: t.muted } } } },
        ],
      };
    },
  },

  wholeArtifactCosts: {
    title: "Complete HG005 VCF: decoding, indexing and QLever queries",
    help: "Same complete VCF and same {questions} queries, with each input format decoded to N-Triples before QLever indexing. Decoding and index construction are medians across the recorded runs; query time is the sum of per-question medians, as in the supplementary table. The stacked length is the sum of these summaries, not an observed single-run total. The table also gives each stage's observed run range.",
    caption: "Input format mainly changes decoding cost. Indexed query totals differ by only {artifactSpread}. These times start from existing RDF artifacts and exclude their original construction, source-VCF parsing and other validation overhead.",
    rows: () => D.retrieval.scaleComparison.wholeStages.map((r) => ({ ...r, input: ARTIFACT_LABEL[r.artifact], minutes: r.seconds / 60 })),
    columns: [{ key: "input", label: "Input to QLever" }, { key: "stage", label: "Stage" },
      { key: "seconds", label: "Reported time", num: true, format: (v) => secs(v) },
      { key: "minSeconds", label: "Run minimum", num: true, format: (v) => secs(v) },
      { key: "maxSeconds", label: "Run maximum", num: true, format: (v) => secs(v) },
      { key: "replicates", label: "Runs", num: true }, { label: "Archived reports", html: archivedQueryLink }],
    spec(t, rows) {
      const stages = [...new Set(rows.map((r) => r.stage))];
      const offsets = new Map();
      const values = rows.map((r) => {
        const start = offsets.get(r.input) || 0;
        offsets.set(r.input, start + r.minutes);
        return { ...r, order: stages.indexOf(r.stage), labelX: start + r.minutes / 2 };
      });
      return {
        data: { values }, height: 170,
        encoding: {
          y: { field: "input", type: "nominal", sort: Object.values(ARTIFACT_LABEL), title: "Input to QLever" },
          x: { field: "minutes", type: "quantitative", stack: "zero", title: "Minutes" },
          color: { field: "stage", type: "nominal", title: null, scale: { domain: stages, range: [t.context, t.series[1], t.series[0]] } },
          order: { field: "order", type: "quantitative" },
          tooltip: [{ field: "input", title: "Input" }, { field: "stage", title: "Stage" },
            { field: "seconds", title: "Reported time (s)", format: ".1f" },
            { field: "minSeconds", title: "Run minimum (s)", format: ".1f" },
            { field: "maxSeconds", title: "Run maximum (s)", format: ".1f" }],
        },
        layer: [
          { mark: { type: "bar", height: 30, cornerRadiusEnd: 0 } },
          { mark: { type: "text", color: t.text, fontWeight: 600 }, encoding: {
            x: { field: "labelX", type: "quantitative", stack: null }, color: { value: t.text },
            text: { field: "minutes", type: "quantitative", format: ".1f" } } },
        ],
      };
    },
  },

  regional: {
    title: "Regional queries: QLever and tabix-indexed VCF access",
    help: "Median over {regionalQuestions} regional questions of each question's median across {regionalWindows} windows ({regionalScanWindows} for full parses of the unindexed VCF) and {regionalReplicates} replicates. All execution paths apply the same POS-based selection; across both graphs, {regionalExecutions} executions produced {regionalFailures} failures and {regionalDisagreements} disagreements. Select a graph to compare the smaller fixture.",
    rows: () => {
      const arms = { qlever: "QLever (RDF)", "cyvcf2-indexed": "cyvcf2 + tabix", "bcftools-indexed": "bcftools + tabix", "cyvcf2-scan": "cyvcf2, full parse" };
      return Object.values(D.retrieval.regional).flatMap((data) => Object.entries(data.ms).flatMap(([arm, sizes]) =>
        Object.entries(sizes).map(([size, ms]) => ({ graph: `${num(data.records)} records`, arm: arms[arm] || arm, window: Number(size), ms }))));
    },
    columns: [{ key: "graph", label: "Graph" }, { key: "arm", label: "Execution path" }, { key: "window", label: "Window (bp)", num: true, format: (v) => num(v) }, { key: "ms", label: "Median (ms)", num: true, format: (v) => num(v, 1) }],
    spec(t, rows) {
      const graphs = Object.values(D.retrieval.regional).sort((a, b) => b.records - a.records).map((g) => `${num(g.records)} records`);
      return {
        data: { values: rows }, height: 300,
        params: [{ name: "graph", value: graphs[0], bind: { input: "select", options: graphs, name: "Graph " } }],
        transform: [{ filter: "datum.graph == graph" }],
        encoding: {
          x: { field: "window", type: "quantitative", scale: { type: "log" }, title: "Window size (bp, log scale)", axis: { values: [1e3, 1e5, 1e6, 1e7], format: "~s" } },
          y: { field: "ms", type: "quantitative", scale: { type: "log" }, title: "Milliseconds (log scale)" },
          color: { field: "arm", type: "nominal", title: null,
                   sort: ["QLever (RDF)", "bcftools + tabix", "cyvcf2 + tabix", "cyvcf2, full parse"] },
          tooltip: [{ field: "arm", title: "Execution path" }, { field: "window", format: ",", title: "Window (bp)" }, { field: "ms", format: ".1f", title: "Median (ms)" }],
        },
        layer: [{ mark: "line" }, { mark: "point" }],
      };
    },
  },
};

// Charts render into a block-level .chart element: vega-embed turns the element it is given into
// an inline-block, which inside the modal collapsed to the width of its content and drew nothing.
// No export menu: the data table under each chart, and the archive, are the data.
async function renderChart(host, { id = host.dataset.chart, big = false } = {}) {
  const def = CHARTS[id];
  const title = fill(def.title);
  const help = fill(def.help);
  const caption = def.caption ? `<p class="chart-caption">${esc(fill(def.caption))}</p>` : "";
  const t = tokens();
  const rows = def.rows();
  if (big) {
    host.innerHTML = `<div class="chart" role="img" aria-label="${esc(title)}"></div>${caption}`;
  } else {
    host.innerHTML = `
      <div class="chart-head"><h3>${esc(title)}${host.id ? anchorLink(host.id) : ""}</h3>
        <div class="chart-actions">
          <span class="metric-help" tabindex="0" role="note" aria-label="${esc(help)}" data-help="${esc(help)}">i</span>
          <button type="button" class="ghost" data-expand="${id}" aria-label="Expand: ${esc(title)}">Expand</button>
        </div></div>
      <div class="chart" role="img" aria-label="${esc(title)}"></div>
      ${caption}
      <details class="data-table"><summary>Data table</summary><div class="table-wrap">${table(def.columns, rows)}</div></details>`;
  }
  const target = host.querySelector(".chart");
  const spec = def.spec(t, rows, target.clientWidth || 800);
  spec.$schema = "https://vega.github.io/schema/vega-lite/v5.json";
  if (!def.ownWidth) {
    spec.width = "container";
    spec.autosize = { type: "fit-x", contains: "padding" };
  }
  spec.config = vlConfig(t);
  // On a narrow screen a horizontal legend runs off the card: stack it below the chart instead.
  if ((target.clientWidth || 800) < 600) spec.config.legend = { ...spec.config.legend, orient: "bottom", direction: "vertical" };
  if (big && spec.height) spec.height = Math.round(spec.height * 1.6);
  await vegaEmbed(target, spec, { actions: false, renderer: "svg" });
}

function renderAllCharts() {
  const charts = [...document.querySelectorAll("[data-chart]")].map((card) => renderChart(card));
  const modal = document.getElementById("focusModal");
  if (modal.open && modal.dataset.chart) charts.push(renderChart(document.getElementById("focusContent"), { id: modal.dataset.chart, big: true }));
  return Promise.all(charts);
}

// --------------------------------------------------------------- tables and KPIs
function renderKpis() {
  const v = D.fidelity.validation;
  const m = D.fidelity.mutation.scores;
  const arms = Object.values(D.usecase.arms);
  const agreeing = arms.filter((a) => Object.values(a.carriers).every((c) => c.agree)).length;
  const largest = Math.max(...D.retrieval.costBySize.map((r) => r.triples));
  const ownPassed = D.converters.questions.filter((q) => D.converters.outcomes
    .filter((o) => o.tool === "vcf-rdfizer" && o.question === q.id).every((o) => o.status === "PASS")).length;
  // Each card: research question, a short name, the headline value, and one plain sentence.
  // The fault card also lists what each validation layer detected on its own.
  const kpis = [
    { tag: "RQ1", name: "Agreement with the source", value: `${num(v.comparisons.PASS)} / ${num(applicableComparisons(v))}`,
      note: fill("Applicable SPARQL results equal to their source-derived answers. Another {comparisonsOther} were verified as not applicable.") },
    { tag: "RQ1", name: "Injected faults detected", value: `${m.full.detected} / ${m.full.total}`,
      note: "Detected as each validation layer is added:",
      breakdown: [["Source-comparison queries", m.queries.detected], ["Queries and default SHACL shapes", m.core.detected], ["Queries and the full SHACL profile", m.full.detected]] },
    { tag: "RQ2", name: "Linked workflow", value: `${agreeing} / ${arms.length}`, unit: "scenarios",
      note: "The RDF and conventional workflows returned identical match sets for every requester." },
    { tag: "RQ3", name: "Converter comparison", value: `${ownPassed} / ${D.converters.questions.length}`, unit: "questions",
      note: fill("Content questions matched the source-derived oracle on both inputs. {converterAllPass} was the only converter to match all of them.") },
    { tag: "RQ3", name: "Largest graph queried", value: millions(largest), unit: "triples",
      note: "QLever query time grew approximately linearly with graph size." },
    { tag: "RQ3", name: "Break-even", value: `≈ ${D.facts.breakEven}`, unit: "questions",
      note: fill("Separately executed questions after which the minimal RDF setup pays off on the {sliceRecords}-record HG005 slice.") },
  ];
  document.getElementById("kpiGrid").innerHTML = kpis.map((k) => `
    <article class="kpi">
      <header class="kpi-head"><span class="rq-tag">${esc(k.tag)}</span><span class="kpi-name">${esc(k.name)}</span></header>
      <p class="kpi-value">${esc(k.value)}${k.unit ? ` <span class="kpi-unit">${esc(k.unit)}</span>` : ""}</p>
      <p class="kpi-note">${esc(k.note)}</p>
      ${k.breakdown ? `<dl class="kpi-breakdown">${k.breakdown.map(([label, n]) => `<div><dt>${esc(label)}</dt><dd>${esc(n)}</dd></div>`).join("")}</dl>` : ""}
    </article>`).join("");
}

// Not-applicable query slots are recorded separately from applicable comparisons.
function applicableComparisons(v) {
  return Object.entries(v.comparisons).filter(([status]) => !status.startsWith("NOT_APPLICABLE"))
    .reduce((sum, [, n]) => sum + n, 0);
}

function renderEvidence() {
  const v = D.fidelity.validation;
  const total = (c) => Object.values(c).reduce((a, b) => a + b, 0);
  const rows = [
    { check: "N-Triples syntax (rapper)", passed: `${num(v.rapper.PASS ?? 0)} / ${num(total(v.rapper))}`, what: "The serialization parses as N-Triples" },
    { check: `Source-comparison queries (${D.facts.qRange})`, passed: `${num(v.comparisons.PASS)} / ${num(applicableComparisons(v))}`, what: fill("Applicable normalized answers agree; {comparisonsOther} further genotype comparisons are verified not applicable") },
    { check: "Internal consistency", passed: `${num(v.invariants.PASS)} / ${num(total(v.invariants))}`, what: "For example, transitions plus transversions equal biallelic SNVs" },
    { check: "Engines per validation run", passed: Object.entries(v.enginesAnswering).map(([k, n]) => `${n} runs with ${k}`).join("; "),
      what: "Every answering engine agrees; multiple-engine runs test agreement across engines" +
        Object.entries(v.preflightEngineFailures || {}).map(([engine, n]) =>
          `. In ${num(n)} runs, ${engine === "cottas" ? "COTTAS" : engine} answered every query but timed out on one preflight check`).join("") },
    { check: "Default SHACL shapes", passed: `${v.shacl.validations} runs; ${v.shacl.violations} violations`, what: `On graphs up to ${D.facts.shaclMaxTriples} triples; ${secs(v.shacl.seconds[0])}–${secs(v.shacl.seconds[1])} per run` },
  ];
  const reruns = (v.reruns || []).map((r) =>
    `<p class="table-meta">One run, ${esc(r.validation)} in <code>${esc(r.family)}/${esc(r.cell)}</code>, ended ` +
    `<code>${esc(r.firstStatus)}</code> in its first attempt: ${esc(r.reason)}. It was run again ${esc(r.rerunCount)} times ` +
    `with the same command, and ${r.reruns.every((s) => s === "PASS") ? "every rerun passed" : `the reruns ended ${esc(r.reruns.join(", "))}`}. ` +
    `Its counts above are those of the first rerun (<a href="https://github.com/ecrum19/vcf-rdfizer-testing/tree/main/${esc(r.rerunSource)}"><code>${esc(r.rerunSource)}</code></a>).</p>`).join("");
  document.getElementById("evidenceTable").innerHTML = table(
    [{ key: "check", label: "Check" }, { key: "passed", label: "Result", num: true }, { key: "what", label: "Scope" }], rows) + reruns;
  document.getElementById("decodeTable").innerHTML = table(
    [{ key: "artifact", label: "Artifact" }, { key: "passed", label: "Decoded count equals source count", num: true }],
    ["hdt", "cottas"].map((kind) => ({ artifact: kind.toUpperCase(),
      passed: `${num(v.decode[`${kind}:pass`] ?? 0)} / ${num(Object.entries(v.decode)
        .filter(([k]) => k.startsWith(`${kind}:`)).reduce((n, [, count]) => n + count, 0))}` })));
  const real = D.fidelity.realGenome;
  const verdict = (s) => `<span class="status ${s === "PASS" ? "pass" : "fail"}">${esc(s === "PASS" ? "equal" : "mismatch")}</span>`;
  const sh = real.shacl;
  document.getElementById("realGenomeTable").innerHTML =
    `<p class="table-meta">${num(real.triples)} triples, queried on QLever with the ${esc(D.facts.rq1Version)} validator. ` +
    `Default shapes: ${num(sh.batches)} record batches (${sh.minutes} min), ${num(sh.violations)} violations and ${num(sh.advisories)} non-blocking recommendations.</p>` +
    table([{ key: "query", label: "Question", format: (q) => pretty(q) },
      { key: "status", label: "SPARQL result and source-derived answer", html: (r) => verdict(r.status) }], real.queries);
  const large = D.fidelity.largeGraphs;
  document.getElementById("largeGraphTable").innerHTML = table([
    { key: "records", label: "HG005 records", format: (v) => num(v), num: true },
    { key: "triples", label: "Triples", format: (v) => num(v), num: true },
    { key: "artifact", label: "QLever input", format: (v) => v === "nt.gz" ? "N-Triples (gzip)" : v.toUpperCase() },
    { key: "release", label: "Validator" },
    { key: "replicates", label: "Runs", num: true },
    { key: "passed", label: "Queries agreeing in every run", format: (v, r) => `${v} / ${r.total}`, num: true },
    { key: "releasesAgree", label: "Same answers in every run and release", format: (v) => v ? "yes" : "no" },
  ], large.rows);
  const sources = [...new Set([real.source, large.source, ...large.completeSources, ...Object.values(D.fidelity.mutation.scores).map((s) => s.source), D.fidelity.mutation.complete.source])];
  document.getElementById("fidelitySource").innerHTML = `Sources: the ${esc(v.version)} rerun's validation reports (<a href="https://github.com/ecrum19/vcf-rdfizer-testing/tree/main/${esc(v.source)}"><code>${esc(v.source)}</code></a>) ` +
    `and the ${esc(v.decodeVersion)} rerun's decoding checks (${v.decodeSources.map((s) => `<a href="https://github.com/ecrum19/vcf-rdfizer-testing/tree/main/${esc(s)}"><code>${esc(s)}</code></a>`).join(", ")}); ` +
    sources.map((source) => `<a href="https://github.com/ecrum19/vcf-rdfizer-testing/tree/main/${esc(source)}"><code>${esc(source)}</code></a>`).join("; ") + ".";
}

function renderLinking() {
  const arms = D.usecase.arms;
  const linkers = [...new Set(Object.values(arms).flatMap((a) => Object.keys(a.linking.genomes || {})))];
  const rows = linkers.map((id) => ({ linker: id,
    ...Object.fromEntries(Object.entries(arms).map(([arm, a]) => [arm, a.linking.genomes?.[id]])),
    clinvar: arms.arm1.linking.clinvar?.[id] }));
  const cell = (v) => (v ? `${num(v.linked)} of ${num(v.eligible)}` : "—");
  document.getElementById("linkingTable").innerHTML = table([
    { key: "linker", label: "Linker" },
    ...Object.keys(arms).map((arm) => ({ key: arm, label: `Scenario ${arm.slice(3)} VCFs`, num: true, format: cell })),
    { key: "clinvar", label: "ClinVar", num: true, format: cell },
  ], rows) + `<p class="table-meta">${esc(fill("Linked records of eligible records; the gene linker counts records within a gene span from {ensembl}. The MyVariant.info tier confirmed {myvariantShare} of the rsID links in the {myvariantGenomes} PGP files, replaying the {myvariantRequests} recorded service responses."))}</p>`;
  document.getElementById("usecaseSource").innerHTML = `Sources: ${Object.values(arms).map((a) => `<code>${esc(a.source)}</code>`).join(", ")} and <code>benchmarks/use_case/acmg</code>.`;
}

function renderRecords() {
  const rows = Object.entries(D.usecase.arms).flatMap(([arm, a]) => REQUESTERS.filter(([r]) => a.records[r]).map(([r, label]) => {
    const c = a.records[r];
    return { arm: armLabel(arm), requester: label, rdf: c.rdf, conventional: c.baseline, difference: c.rdf - c.baseline, agree: c.agree };
  }));
  const verdict = (r) => `<span class="status ${r.agree ? "pass" : "fail"}">${r.agree ? "equal" : `${r.difference > 0 ? "+" : ""}${num(r.difference)} in the RDF view`}</span>`;
  document.getElementById("recordsTable").innerHTML = table([
    { key: "arm", label: "Scenario" }, { key: "requester", label: "Requester" },
    { key: "rdf", label: "RDF release view", num: true, format: (v) => num(v) },
    { key: "conventional", label: "Conventional workflow", num: true, format: (v) => num(v) },
    { key: "agree", label: "Released records", html: verdict },
  ], rows) + `<p class="table-meta">${esc(fill("Records released to each requester. The additional records in {recordArmsDiffer} are symbolic structural-variant records in restricted genes, to which VCF-RDFizer {useCaseVersion} links no gene; no match changed."))}</p>`;
}

// --------------------------------------------------------------- break-even
const BREAK_EVEN_FIELDS = [
  ["conversion", "Conversion to gzip-framed N-Triples (s)"],
  ["index", "QLever indexing (s)"],
  ["parser", "Full cyvcf2 parse per question (s)"],
  ["sparql", "Indexed QLever query per question (s)"],
];
// The defaults are the paper's minimal setup (Section S9.4): the N-Triples-only rerun's conversion
// and QLever index, its median per-question parse and mean per-question query.
function defaultsForBreakEven() {
  const b = D.retrieval.breakEven;
  return { conversion: b.conversion, index: b.index, parser: b.scan, sparql: b.query };
}
function breakEven(v) {
  const saving = v.parser - v.sparql;
  return saving > 0 ? (v.conversion + v.index) / saving : Infinity;
}
function renderBreakEven() {
  const defaults = defaultsForBreakEven();
  const box = document.getElementById("breakEvenInputs");
  box.innerHTML = BREAK_EVEN_FIELDS.map(([key, label]) =>
    `<label>${esc(label)}<input type="number" min="0" step="any" id="be-${key}" value="${defaults[key].toFixed(key === "sparql" ? 2 : 1)}" /></label>`).join("") +
    `<label>&nbsp;<button type="button" id="be-reset">Reset to measured values</button></label>`;
  const update = () => {
    const v = Object.fromEntries(BREAK_EVEN_FIELDS.map(([k]) => [k, Number(document.getElementById(`be-${k}`).value)]));
    const n = breakEven(v);
    const out = document.getElementById("breakEvenResult");
    if (!Number.isFinite(n)) {
      out.innerHTML = "With these values the indexed query is not faster than a full parse, so the RDF setup is <strong>not amortized</strong> by query time.";
      return;
    }
    out.innerHTML = `Break-even after approximately <strong>${num(n, 0)} separately executed questions</strong> (${num(n, 1)}): ` +
      `${secs(v.conversion + v.index)} of additional RDF setup against a saving of ${secs(v.parser - v.sparql)} per question. ` +
      `The estimate assumes a full VCF parse for each question; one cyvcf2 pass answers all ${D.facts.questions} questions ` +
      `in ${secs(D.retrieval.batch.parser)}, so a single batch does not reach break-even. ` +
      `Including HDT construction in the setup, as in the core benchmark, raises the estimate to ${D.facts.breakEvenWithHdt} questions.`;
  };
  box.addEventListener("input", update);
  document.getElementById("be-reset").addEventListener("click", () => {
    for (const [k] of BREAK_EVEN_FIELDS) document.getElementById(`be-${k}`).value = defaults[k].toFixed(k === "sparql" ? 2 : 1);
    update();
  });
  update();
}

// --------------------------------------------------------------- explorer
const FILTERS = [["exp", "Experiment", "experiment"], ["host", "Host", "host"], ["status", "Status", "status"]];
function renderExplorer() {
  const cells = D.campaign.cells;
  const params = new URLSearchParams(location.search);
  const controls = document.getElementById("explorerControls");
  controls.innerHTML = FILTERS.map(([param, label, key]) => {
    const values = [...new Set(cells.map((c) => c[key]))].sort();
    return `<label>${label}<select data-param="${param}"><option value="">All</option>${values.map((v) =>
      `<option ${params.get(param) === v ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
  }).join("") + `<label>Search cells<input type="search" data-param="q" value="${esc(params.get("q") || "")}" placeholder="e.g. HG005" /></label>`;
  const update = () => {
    const state = Object.fromEntries([...controls.querySelectorAll("[data-param]")].map((el) => [el.dataset.param, el.value]));
    const url = new URLSearchParams(location.search);
    for (const [k, v] of Object.entries(state)) (v ? url.set(k, v) : url.delete(k));
    history.replaceState(null, "", `${location.pathname}${url.toString() ? `?${url}` : ""}${location.hash}`);
    const shown = cells.filter((c) => FILTERS.every(([p, , key]) => !state[p] || c[key] === state[p])
      && (!state.q || c.cell.toLowerCase().includes(state.q.toLowerCase())));
    document.getElementById("explorerMeta").textContent = `${shown.length} of ${cells.length} cells`;
    document.getElementById("explorerTable").innerHTML = table([
      { key: "experiment", label: "Experiment" },
      { key: "cell", label: "Cell", html: (c) => `<a href="${esc(c.url)}">${esc(c.cell)}</a>` },
      { key: "host", label: "Host" }, { key: "status", label: "Status" },
      { key: "wallSeconds", label: "Wall time", num: true, format: (v) => secs(v) },
      { key: "toolCommit", label: "Commit", html: (c) => `<code>${esc(c.toolCommit || "N/A")}</code>` },
    ], shown);
  };
  controls.addEventListener("input", update);
  if (FILTERS.some(([p]) => params.get(p)) || params.get("q")) document.getElementById("explorer").open = true;
  update();
}

function renderHosts() {
  const rows = D.campaign.hostRecords.map((p) => ({ ...p, cpu: `${p.cpu_model} (${p.cpu_count} cores)`,
    memory: `${num(Number(p.mem_total_kb) / 1e6, 1)} GB` }));
  document.getElementById("hostTable").innerHTML = table(
    [{ key: "host", label: "Host" }, { key: "cpu", label: "CPU" }, { key: "memory", label: "Memory", num: true }, { key: "kernel", label: "Kernel" },
      { key: "docker", label: "Docker" }, { key: "recorded", label: "Recorded", html: (r) => `<a href="${esc(r.record)}">${esc(r.recorded)}</a>` }], rows) +
    `<p class="table-meta">Harness commit <code>${esc(D.campaign.harnessCommit)}</code>.</p>`;
}

// --------------------------------------------------------------- section links
// Every section has a stable id (#rq1-checks, #rq3-queries, #notes, ...), offered as a "#"
// link beside its title that also copies the address; each query and shape gets one when
// its section renders. A link to a section opens it, and every section around it.
// The ids the page used before this scheme, so old links still land.
const ID_ALIASES = { coverage: "rq3-coverage", conversion: "rq3-conversion", retrieval: "rq3-retrieval", breakEven: "rq3-break-even" };

function anchorLink(id) {
  return `<a class="anchor-link" href="#${esc(id)}" title="Link to this section (copies the address)" aria-label="Link to this section">#</a>`;
}

// q03_titv in RQ1 is #rq1-q03-titv; shacl-core-VCFRecordShape is #rq1-shacl-core-vcfrecordshape.
function itemAnchor(group, item) {
  return `${group.rq.toLowerCase()}-${item.id.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
}

function addSectionLinks() {
  const titles = [
    ...[...document.querySelectorAll("details[id] > summary")].map((s) => [s.parentElement.id, s]),
    ...[...document.querySelectorAll("h3[id]")].map((h) => [h.id, h]),
    ...[...document.querySelectorAll(".interpretation[id] > h3, .calculator[id] > h3")].map((h) => [h.parentElement.id, h]),
  ];
  for (const [id, title] of titles) title.insertAdjacentHTML("beforeend", anchorLink(id));
  document.addEventListener("click", (event) => {
    const link = event.target.closest(".anchor-link");
    if (!link || !navigator.clipboard) return;
    navigator.clipboard.writeText(`${location.origin}${location.pathname}${link.getAttribute("href")}`).then(() => {
      link.textContent = "link copied";
      link.classList.add("copied");
      setTimeout(() => { link.textContent = "#"; link.classList.remove("copied"); }, 1600);
    }, () => {});
  });
}

async function revealHashTarget() {
  const hash = decodeURIComponent(location.hash.slice(1));
  const id = ID_ALIASES[hash] || hash;
  if (!id) return;
  let target = document.getElementById(id);
  if (!target) {
    // One query or shape: render the section that holds it first.
    const catalog = await loadQueryCatalog().catch(() => null);
    const group = catalog?.groups.find((g) => g.items.some((item) => itemAnchor(g, item) === id));
    const host = group && [...document.querySelectorAll("details.query-catalog[data-groups]")].find((h) => h.dataset.groups.split(" ").includes(group.id));
    if (!host) return;
    await fillCatalog(host);
    target = document.getElementById(id);
    if (!target) return;
  }
  for (let d = target.closest("details"); d; d = d.parentElement?.closest("details")) d.open = true;
  target.scrollIntoView();
}

// ---------- Queries and oracles ----------
// queries.json is fetched the first time a "Queries and oracles" section opens:
// it holds the exact query and oracle code, which most readers never need.
const TOOL_REPO = "https://github.com/ecrum19/VCF-RDFizer";
let catalogRequest = null;
const catalogFills = new Map();

function loadQueryCatalog() {
  if (!catalogRequest) {
    catalogRequest = fetch("./data/queries.json").then((r) => {
      if (!r.ok) throw new Error(`queries.json: HTTP ${r.status}`);
      return r.json();
    });
    catalogRequest.catch(() => { catalogRequest = null; }); // a failed load can be retried
  }
  return catalogRequest;
}

// Renders a section's queries once; a second call waits for the first.
function fillCatalog(host) {
  if (!catalogFills.has(host)) {
    catalogFills.set(host, loadQueryCatalog().then((catalog) => renderQueryGroups(host, catalog), (error) => {
      host.querySelector(".query-groups").textContent = `Could not load the queries: ${error.message}`;
      catalogFills.delete(host);
    }));
  }
  return catalogFills.get(host);
}

function sourceLink(from) {
  const base = from.source === "VCF-RDFizer" ? TOOL_REPO : REPO;
  const lines = from.lines ? `#L${from.lines[0]}-L${from.lines[1]}` : "";
  const range = from.lines ? `, lines ${from.lines[0]}–${from.lines[1]}` : "";
  return `<a href="${base}/blob/${esc(from.commit)}/${esc(from.path)}${lines}">${esc(from.source)} ${esc(from.rev)}: <code>${esc(from.path)}</code>${range}</a>`;
}

function itemSummary(item, group, star = "") {
  const id = itemAnchor(group, item);
  return `<details class="query" id="${esc(id)}"><summary><span class="q-label">${esc(item.label)}</span> ` +
    `${star ? `<span class="paper-star">${esc(star)}</span> ` : ""}<span class="q-summary">${esc(item.summary)}</span>${anchorLink(id)}</summary>`;
}

// ★ marks what the paper names: a group carries the paper's wording, with {queries} standing
// for its query count, which is counted here, one per query file, so it cannot drift.
const queryFiles = (item) => new Set(item.sparql.map((q) => q.from[0].path.split("/").pop())).size;

function renderQueryItem(item, group, star = "") {
  const sparql = item.sparql.map((q) =>
    `<p class="q-sub">${esc(q.label)} <span class="q-from">(${q.from.map(sourceLink).join("; ")})</span></p>` +
    `<pre class="code">${esc(q.text)}</pre>`).join("");
  const extra = [
    item.notes ? `<p class="q-note">${esc(item.notes)}</p>` : "",
    item.differences ? `<p class="q-note"><strong>Between releases:</strong> ${esc(item.differences)}</p>` : "",
    (item.not_represented || []).length ? `<p class="q-note"><strong>Not represented:</strong> ${item.not_represented
      .map((n) => `${esc(n.converter)}, ${esc(n.reason)}`).join("; ")}</p>` : "",
  ].join("");
  const code = item.oracleCode.length ? `<details class="q-code"><summary>Exact ${esc(group.oracleLabel.toLowerCase())} code (${item.oracleCode.length} excerpt${item.oracleCode.length === 1 ? "" : "s"})</summary>` +
    item.oracleCode.map((c) => `<p class="q-sub">${esc(c.note)} <span class="q-from">(${sourceLink(c.from)})</span></p><pre class="code">${esc(c.text)}</pre>`).join("") +
    `</details>` : "";
  return itemSummary(item, group, star) +
    `<div class="q-body"><h5>Query</h5>${sparql}<h5>${esc(group.oracleLabel)}, as pseudo-code</h5><pre class="code">${esc(item.pseudo)}</pre>${extra}${code}</div></details>`;
}

// A SHACL shape: its constraints in words, then the shape exactly as the tool ships it.
const CONSTRAINT_LABELS = { node: "The resource as a whole", sparql: "SHACL-SPARQL constraint" };

function renderShapeItem(item, group) {
  const rows = item.constraints.map((c) => {
    const what = [c.count, ...c.checks].filter(Boolean).map(esc).join("; ");
    return `<li>${c.kind === "property" ? `<code>${esc(c.path)}</code>` : esc(CONSTRAINT_LABELS[c.kind])}` +
      `${what ? `: ${what}` : ""}${c.message ? ` <span class="q-msg">“${esc(c.message)}”</span>` : ""}` +
      `${c.severity === "Violation" ? "" : ` <span class="q-tag">${esc(c.severity.toLowerCase())} only</span>`}</li>`;
  }).join("");
  return itemSummary(item, group) +
    `<div class="q-body"><h5>Constraints</h5><ul class="q-constraints">${rows}</ul>` +
    `<h5>Shape, as written</h5><p class="q-sub"><span class="q-from">(${item.from.map(sourceLink).join("; ")})</span></p>` +
    `<pre class="code">${esc(item.text)}</pre></div></details>`;
}

function renderQueryGroups(host, catalog) {
  const groups = catalog.groups.filter((g) => host.dataset.groups.split(" ").includes(g.id));
  const legend = groups.some((g) => g.paper)
    ? `<p class="paper-legend"><span class="paper-star">★</span> marks what the paper's validation paragraph names.</p>` : "";
  host.querySelector(".query-groups").innerHTML = legend + groups.map((g) => {
    const total = g.kind === "shacl" ? 0 : g.items.reduce((sum, item) => sum + queryFiles(item), 0);
    const counted = g.paper?.includes("{queries}");
    const star = (item) => counted ? `★ ${queryFiles(item)} of the ${total}` : "";
    const paper = g.paper ? ` <span class="paper-star">★ In the paper: ${esc(g.paper.replace("{queries}", total))}</span>` : "";
    const file = g.kind === "shacl" ? ` Shapes file: ${g.file.map(sourceLink).join("; ")}.` : "";
    const items = g.items.map((item) => g.kind === "shacl" ? renderShapeItem(item, g) : renderQueryItem(item, g, star(item))).join("");
    return `<div class="query-group"><h4>${esc(g.title)}${paper}</h4><p class="table-meta">${esc(g.intro)}${file}</p>${items}</div>`;
  }).join("");
}

function wireQueryCatalogs() {
  for (const host of document.querySelectorAll("details.query-catalog[data-groups]")) {
    host.addEventListener("toggle", () => { if (host.open) fillCatalog(host); });
  }
}

// --------------------------------------------------------------- release policies (RQ2)
// policies.json is fetched when the section opens. For each scenario it holds the ODRL rules
// (as data and as the Turtle that ran), and for each requester which rules applied and how
// many records each one withheld, from the release view's own report.
let policyRequest = null;
const policyState = { scenario: "arm4", requester: {} };

function loadPolicies() {
  if (!policyRequest) {
    policyRequest = fetch("./data/policies.json").then((r) => {
      if (!r.ok) throw new Error(`policies.json: HTTP ${r.status}`);
      return r.json();
    });
    policyRequest.catch(() => { policyRequest = null; });
  }
  return policyRequest;
}

const curie = (iri) => iri.replace("http://purl.obolibrary.org/obo/DUO_", "DUO:").replace(/^https?:\/\/example\.org\/purpose\//, "");
const requesterLabel = (r) => REQUESTER_LABEL[r.id] || r.label;
const listWords = (items) => items.length < 3 ? items.join(" and ") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

function purposeLabel(scenario, iri) {
  return scenario.purposes.find((p) => p.iri === iri)?.label || curie(iri);
}

// When a rule applies, in words: the engine's two tests, assignee and purpose.
function ruleCondition(scenario, rule) {
  const labels = listWords(rule.purposes.map((p) => `“${purposeLabel(scenario, p)}”`));
  const who = rule.assignees.length
    ? `the requester is the ${listWords(rule.assignees.map((a) => a.split("/").pop().replace(/-/g, " ")))}, whatever the purpose` : "";
  const why = !rule.operator ? "" : rule.operator === "isAnyOf"
    ? `the purpose is ${labels} or narrower` : `the purpose is not ${labels} (or narrower)`;
  return [who, why].filter(Boolean).join(", and ") || "every request";
}

function ruleTitle(scenario, rule) {
  const t = rule.target;
  if (rule.id === "cohort") return `Cancer-predisposition genes: ${purposeLabel(scenario, rule.purposes[0])} only`;
  if (t.kind === "outside-panel") return `Outside a ${num(t.genes.length)}-gene panel: withheld from ${purposeLabel(scenario, rule.purposes[0])}`;
  if (t.kind === "region") return `${t.name} region: ${purposeLabel(scenario, rule.purposes[0])} only`;
  if (t.kind === "variant") return `${t.name}: never released to the ${listWords(rule.assignees.map((a) => a.split("/").pop().replace(/-/g, " ")))}`;
  return rule.id;
}

function ruleTarget(rule) {
  const t = rule.target;
  if (t.kind === "genes" || t.kind === "outside-panel") {
    const genes = t.genes.map((g) => `<span class="gene">${esc(g)}</span>`).join("");
    return `${t.kind === "genes" ? "Records whose call overlaps one of" : "Every record outside"} these ${num(t.genes.length)} genes (by gene link): <span class="genes">${genes}</span>`;
  }
  if (t.kind === "region") return `Records with POS in ${esc(t.chrom)}:${num(t.start)}–${num(t.end)} (${esc(t.source)})`;
  if (t.kind === "variant") return `The one record linked to the variant identity <code>${esc(t.spdi)}</code>, whatever the file calls the contig`;
  return "";
}

function policySource(scenario, rule) {
  const commit = D.campaign?.meta?.repoCommit || "main";
  return rule.lines.map(([a, b]) => `<a href="${REPO}/blob/${esc(commit)}/${esc(scenario.policyFile)}#L${a}-L${b}">lines ${a}–${b}</a>`).join(", ");
}

function ruleCard(scenario, rule, conventional) {
  return `<article class="rule-card">
      <p class="rule-kind"><span class="rule-badge ${rule.kind}">${rule.kind === "prohibition" ? "Prohibition" : "Permission"}</span></p>
      <h5>${esc(ruleTitle(scenario, rule))}</h5>
      <p><strong>Selects:</strong> ${ruleTarget(rule)}</p>
      <p><strong>Applies when</strong> ${esc(ruleCondition(scenario, rule))}.</p>
      <p class="rule-plain">${esc(rule.rule)}</p>
      <details class="q-code rdf"><summary>RDF workflow: the rule as ODRL, as run (${policySource(scenario, rule)})</summary><pre class="code">${esc(rule.turtle)}</pre></details>
      ${conventionalCode(conventional, CONVENTIONAL_BLOCK[rule.target.kind], "the same rule in Python")}
    </article>`;
}

// The conventional workflow writes each rule as code in baseline_carriers.py's released();
// the gene and panel rules also use its overlaps() test of the record's REF extent.
const CONVENTIONAL_BLOCK = { genes: ["cohort", "overlaps"], "outside-panel": ["outside-panel", "overlaps"],
  region: ["region"], variant: ["variant"], file: ["consent"], purposes: ["purposes", "within"] };

function conventionalCode(conventional, blocks, what) {
  const commit = D.campaign?.meta?.repoCommit || "main";
  const parts = blocks.map((b) => conventional.code[b]);
  const links = parts.map((c) => `<a href="${REPO}/blob/${esc(commit)}/${esc(conventional.script)}#L${c.lines[0]}-L${c.lines[1]}">lines ${c.lines[0]}–${c.lines[1]}</a>`).join(", ");
  return `<details class="q-code conv"><summary>Conventional workflow: ${esc(what)} (<code>${esc(conventional.script.split("/").pop())}</code>, ${links})</summary>
      <pre class="code">${parts.map((c) => esc(c.text)).join("\n…\n\n")}</pre></details>`;
}

// Consents differ only in whose file and which purposes, so they are grouped by what they permit.
function consentCard(scenario, conventional) {
  const consents = scenario.rules.filter((r) => r.kind === "consent");
  const groups = new Map();
  for (const c of consents) {
    const key = `${c.purposes.join(" ")}|${c.withdrawn}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(c);
  }
  const rows = [...groups.values()].sort((a, b) => b.length - a.length).map((group) => {
    const c = group[0];
    const who = group.length === 1 ? esc(c.target.participant) : `${num(group.length)} participants`;
    const permits = listWords(c.purposes.map((p) => `“${esc(purposeLabel(scenario, p))}”`));
    return `<li>${who}: permits ${permits}${c.withdrawn ? " — <strong>withdrawn</strong>: a prohibition on the whole file overrides the permission" : ""}
      <details class="q-code rdf"><summary>RDF workflow: the consent as ODRL, as run${group.length > 1 ? `, for ${esc(c.target.participant)}` : ""} (${policySource(scenario, c)})</summary><pre class="code">${esc(c.turtle)}</pre></details></li>`;
  }).join("");
  return `<article class="rule-card wide">
      <p class="rule-kind"><span class="rule-badge permission">Permission</span></p>
      <h5>Each participant's consent (simulated)</h5>
      <p><strong>Selects:</strong> that participant's whole file. <strong>Applies when</strong> the request's purpose is one the consent permits, or narrower.
        A file no consent covers for the purpose is withheld: the engine denies by default.</p>
      <ul class="consents">${rows}</ul>
      ${conventionalCode(conventional, CONVENTIONAL_BLOCK.file, "the consent check in Python, the same for every participant")}
    </article>`;
}

// The purpose vocabulary as a tree: a request satisfies a term when its purpose is that term or narrower.
function purposeTree(scenario) {
  const known = new Set(scenario.purposes.map((p) => p.iri));
  const askedBy = (iri) => scenario.requesters.filter((r) => r.purpose === iri).map((r) => `<span class="who">${esc(requesterLabel(r))}</span>`).join(" ");
  const node = (p) => {
    const children = scenario.purposes.filter((c) => c.broader === p.iri);
    return `<li><span class="purpose">${esc(p.label)}</span> <code>${esc(curie(p.iri))}</code> ${askedBy(p.iri)}${children.length ? `<ul>${children.map(node).join("")}</ul>` : ""}</li>`;
  };
  return `<ul class="purpose-tree">${scenario.purposes.filter((p) => !known.has(p.broader)).map(node).join("")}</ul>`;
}

// The two workflows as two lanes over the same four stages, each with its measured time.
function workflowLanes(scenario, conventional) {
  const c = scenario.costs;
  const per = Object.values(c.requesters);
  const range = (key) => {
    const values = per.map((r) => r[key]).filter((v) => v != null);
    if (!values.length) return "N/A";
    const lo = Math.min(...values), hi = Math.max(...values);
    return lo === hi || secs(lo) === secs(hi) ? secs(lo) : `${secs(lo)}–${secs(hi)}`;
  };
  const commit = D.campaign?.meta?.repoCommit || "main";
  const file = (path) => `<a href="${REPO}/blob/${esc(commit)}/${esc(path)}"><code>${esc(path.split("/").pop())}</code></a>`;
  const cell = (cls, body, time = "") => `<div class="lane-cell ${cls}">${body}${time ? `<p class="lane-time">${time}</p>` : ""}</div>`;
  return `<div class="lanes" role="table" aria-label="The RDF and conventional workflows, stage by stage">
      <div class="lane-head" role="row"><span></span><span>Prepare the inputs</span><span>Connect the sources</span><span>Apply the release rules</span><span>Answer the question</span></div>
      <div class="lane-label rdf"><span class="lane-tag rdf">RDF workflow</span></div>
      <div class="lane-cell shared">Both workflows start from the same derived files: ${file(conventional.derive)} restricts each VCF to the
        gene spans and normalizes it with bcftools.</div>
      ${cell("rdf", "VCF-RDFizer converts each VCF to RDF; linkers connect its records to SPDI variant identities, Ensembl genes and ClinVar.",
        `once: convert ${secs(c.convert)}, link ${secs(c.link)}`)}
      ${cell("rdf", `The rules are <strong>data</strong>: ${file(scenario.policyFile)} (ODRL). A generic engine writes one release view per requester, which is checked and indexed.`,
        `per requester: write ${range("view")}, index ${range("index")}`)}
      ${cell("rdf", "One SPARQL query per requester, run on that requester's view (QLever).", `per requester: ${range("query")}`)}
      <div class="lane-label conv"><span class="lane-tag conv">Conventional workflow</span></div>
      ${cell("conv", `${file(conventional.driver)}: bcftools renames contigs, annotates each VCF with ClinVar (exact CHROM, POS, REF and ALT) and keeps PASS records with an ALT genotype.`)}
      ${cell("conv", `The rules are <strong>code</strong>: <code>released()</code> in ${file(conventional.script)}, hand-written Python that reads the same case file and decides each record.`)}
      ${cell("conv", "The script lists each requester's carrier rows.")}
      <div class="lane-cell conv lane-total">All four stages, for every requester, in one run: ${secs(c.conventional)}</div>
    </div>`;
}

function releaseBar(released, withheld) {
  const total = released + withheld;
  const share = total ? (100 * released) / total : 0;
  return `<div class="release-bar" role="img" aria-label="${num(released)} of ${num(total)} records released">
      <span class="released" style="width:${share}%"></span><span class="withheld" style="width:${100 - share}%"></span></div>`;
}

// The conventional workflow applies the same rules to the VCF; RQ2's findings explain where it differs.
function recordsVersusConventional(requester) {
  const r = requester.records;
  if (r.agree) return `The conventional workflow released the same ${num(r.baseline)} records.`;
  const extra = r.rdf - r.baseline;
  return `The RDF view released ${num(Math.abs(extra))} ${extra > 0 ? "more" : "fewer"} records than the conventional workflow:
    symbolic structural-variant records in cancer-predisposition genes. The ODRL rule selects records by their gene link,
    and VCF-RDFizer ${esc(D.facts.useCaseVersion)} links no symbolic allele to a gene, so the rule could not select them;
    the conventional script tests each record's REF extent against the gene spans, so it withheld them
    (see the findings below). No match changed.`;
}

function stepThrough(scenario, requester, conventional) {
  const rules = scenario.rules.filter((r) => r.kind !== "consent");
  const effect = (id) => requester.effects[id] || { released: 0, withheld: 0 };
  const files = requester.files;
  const fileWord = (n) => `${num(n)} file${n === 1 ? "" : "s"}`;
  const consentLine = files.length <= 8
    ? `<ul class="file-list">${files.map((f) => {
      const why = f.released ? "consent covers this purpose" : f.rule === "no-permission" ? "no consent covers this purpose"
        : "consent withdrawn";
      return `<li><span class="mark ${f.released ? "yes" : "no"}">${f.released ? "✓" : "✗"}</span> ${esc(f.participant)}: ${why}</li>`;
    }).join("")}</ul>`
    : (() => {
      const released = files.filter((f) => f.released).length;
      const withdrawn = files.filter((f) => !f.released && f.rule !== "no-permission").length;
      const uncovered = files.length - released - withdrawn;
      return `<p>${fileWord(released)} of ${num(files.length)} released: the participant's consent covers this purpose.
        ${uncovered ? `${fileWord(uncovered)} withheld: no consent covers it.` : ""} ${withdrawn ? `${fileWord(withdrawn)} withheld: consent withdrawn.` : ""}</p>`;
    })();
  const defaultDeny = effect("no-permission").withheld;
  const withdrawals = scenario.rules.filter((r) => r.kind === "consent").reduce((n, r) => n + effect(r.id).withheld, 0);
  const ruleRows = rules.map((rule) => {
    const applies = requester.applies[rule.id];
    const withheld = effect(rule.id).withheld;
    const outcome = !applies ? "does not apply" : withheld ? `withheld ${num(withheld)} record${withheld === 1 ? "" : "s"}`
      : "applies; withheld nothing more (any records it selects were already withheld)";
    return `<li class="${applies ? "applies" : "skips"}"><span class="mark ${applies ? "no" : "na"}">${applies ? "✗" : "–"}</span>
      ${esc(ruleTitle(scenario, rule))}: <strong>${outcome}</strong></li>`;
  }).join("");
  const m = requester.matches;
  const r = requester.records;
  const commit = D.campaign?.meta?.repoCommit || "main";
  const codeLink = (block) => {
    const c = conventional.code[block];
    return `<a href="${REPO}/blob/${esc(commit)}/${esc(conventional.script)}#L${c.lines[0]}-L${c.lines[1]}">lines ${c.lines[0]}–${c.lines[1]}</a>`;
  };
  const both = (rdf, conv) => `<div class="step-cols"><div class="lane-cell rdf">${rdf}</div><div class="lane-cell conv">${conv}</div></div>`;
  const agree = (ok, yes, no) => `<span class="status ${ok ? "pass" : "fail"}">${ok ? yes : no}</span>`;
  const ruleCode = rules.map((rule) => `<li>${esc(ruleTitle(scenario, rule))}: ${codeLink(CONVENTIONAL_BLOCK[rule.target.kind][0])}</li>`).join("");
  return `<div class="step-cols step-heads"><span class="lane-tag rdf">RDF workflow</span><span class="lane-tag conv">Conventional workflow</span></div>
    <ol class="steps">
      <li><h6>The request</h6>${both(
        `<p><strong>${esc(requesterLabel(requester))}</strong> (<code>${esc(requester.assignee.split("/").pop())}</code>)
          asks to read the data for <strong>“${esc(purposeLabel(scenario, requester.purpose))}”</strong> <code>${esc(curie(requester.purpose))}</code>:
          an ODRL request the engine evaluates against the policy.</p>`,
        `<p>The script's <code>released()</code> is called for every record with the same purpose and assignee, read from the case file.</p>`)}</li>
      <li><h6>Consent decides which files</h6>${both(
        `${consentLine}${defaultDeny || withdrawals ? `<p class="table-meta">Records withheld at this step: ${num(defaultDeny + withdrawals)}.</p>` : ""}`,
        `<p>The first test in <code>released()</code> (${codeLink("consent")}): a withdrawn consent, or one that does not cover the purpose,
          withholds every record of that participant's file. The purpose hierarchy is written into the script (${codeLink("purposes")}).</p>`)}</li>
      <li><h6>Record rules</h6>${both(
        `<ul class="rule-list">${ruleRows}</ul>
          <p class="table-meta">A record withheld by several rules is counted once, under the rule the release report names.</p>`,
        rules.length ? `<p>Each rule is an <code>if</code> in <code>released()</code>, tested record by record:</p><ul class="rule-list code-list">${ruleCode}</ul>
          <p class="table-meta">The script counts only what it releases, not which rule withheld each record.</p>` : "<p>No record rules.</p>")}</li>
      <li><h6>What is released</h6>${both(
        `${releaseBar(requester.released, requester.withheld)}
          <p><strong>${num(requester.released)}</strong> records in the release view, ${num(requester.withheld)} withheld
          (${num(requester.triplesReleased)} triples).</p>`,
        `${releaseBar(r.baseline, requester.released + requester.withheld - r.baseline)}
          <p><strong>${num(r.baseline)}</strong> records the script releases. ${agree(r.agree, "Same as the RDF view", `${num(Math.abs(r.rdf - r.baseline))} ${r.rdf > r.baseline ? "fewer" : "more"} than the RDF view`)}</p>`)}
        ${r.agree ? "" : `<p class="step-note">${recordsVersusConventional(requester)}</p>`}</li>
      <li><h6>What the query returns</h6>${both(
        `<p>The ClinVar-match SPARQL query on this view returns <strong>${num(m.rdf)}</strong> matches (${num(scenario.withoutPolicy.rdf)} without any policy).</p>`,
        `<p>The script lists <strong>${num(m.baseline)}</strong> carrier matches (${num(scenario.withoutPolicy.baseline)} without any policy).
          ${agree(m.agree, "The same participant–variant–gene tuples", "Different tuples")}</p>`)}</li>
    </ol>`;
}

function policyMatrix(scenario) {
  const rs = scenario.requesters;
  const cell = (r, id) => {
    if (!r.applies[id]) return `<td class="num na" title="does not apply">–</td>`;
    const n = r.effects[id]?.withheld || 0;
    return `<td class="num">${n ? `−${num(n)}` : "0"}</td>`;
  };
  const rows = scenario.rules.filter((r) => r.kind !== "consent").map((rule) =>
    `<tr><th scope="row">${esc(ruleTitle(scenario, rule))}</th>${rs.map((r) => cell(r, rule.id)).join("")}</tr>`).join("");
  const consents = scenario.rules.filter((r) => r.kind === "consent");
  const filesRow = `<tr><th scope="row">Files released by consent</th>${rs.map((r) =>
    `<td class="num">${num(r.files.filter((f) => f.released).length)} of ${num(r.files.length)}</td>`).join("")}</tr>`;
  const uncovered = `<tr><th scope="row">No consent covers the purpose, or withdrawn</th>${rs.map((r) =>
    `<td class="num">${(() => { const n = (r.effects["no-permission"]?.withheld || 0) + consents.reduce((t, c) => t + (r.effects[c.id]?.withheld || 0), 0); return n ? `−${num(n)}` : "0"; })()}</td>`).join("")}</tr>`;
  return `<div class="table-wrap"><table class="policy-matrix">
      <thead><tr><th>Records withheld by</th>${rs.map((r) => `<th class="num">${esc(requesterLabel(r))}</th>`).join("")}</tr></thead>
      <tbody>${filesRow}${uncovered}${rows}
        <tr class="total"><th scope="row"><span class="lane-tag rdf">RDF</span> Records released</th>${rs.map((r) => `<td class="num">${num(r.records.rdf)}</td>`).join("")}</tr>
        <tr class="total"><th scope="row"><span class="lane-tag conv">Conventional</span> Records released</th>${rs.map((r) => {
          const extra = r.records.rdf - r.records.baseline;
          return `<td class="num">${num(r.records.baseline)}${r.records.agree ? "" : ` <span class="status fail">RDF ${extra > 0 ? "+" : "−"}${num(Math.abs(extra))}</span>`}</td>`;
        }).join("")}</tr>
        <tr class="total"><th scope="row"><span class="lane-tag rdf">RDF</span> ClinVar matches (without a policy: ${num(scenario.withoutPolicy.rdf)})</th>${rs.map((r) => `<td class="num">${num(r.matches.rdf)}</td>`).join("")}</tr>
        <tr class="total"><th scope="row"><span class="lane-tag conv">Conventional</span> ClinVar matches</th>${rs.map((r) =>
          `<td class="num">${num(r.matches.baseline)} <span class="status ${r.matches.agree ? "pass" : "fail"}">${r.matches.agree ? "same" : "differ"}</span></td>`).join("")}</tr>
      </tbody></table></div>
    <p class="table-meta">“–”: the rule does not apply to that request. Per-rule counts exist for the RDF workflow only: the conventional script counts what it releases. RDF records released and withheld are from each release view's own report
      (<code>${esc(rs[0].source.replace(/govern__[^/]+/, "govern__*"))}/summary.json</code>).</p>`;
}

function renderPolicyView(host, data) {
  const scenario = data.scenarios.find((s) => s.id === policyState.scenario) || data.scenarios.at(-1);
  const requester = scenario.requesters.find((r) => r.id === policyState.requester[scenario.id]) || scenario.requesters.at(-1);
  const tabs = data.scenarios.map((s) => `<button type="button" class="seg${s.id === scenario.id ? " on" : ""}" data-scenario="${s.id}"
      aria-pressed="${s.id === scenario.id}">Scenario ${s.number}<small>${esc(s.title)}</small></button>`).join("");
  const picks = scenario.requesters.map((r) => `<button type="button" class="seg${r.id === requester.id ? " on" : ""}" data-requester="${r.id}"
      aria-pressed="${r.id === requester.id}">${esc(requesterLabel(r))}</button>`).join("");
  const rules = scenario.rules.filter((r) => r.kind !== "consent");
  host.querySelector(".policy-body").innerHTML = `
    <div class="seg-row" role="group" aria-label="Scenario">${tabs}</div>
    <p class="table-meta">Policy file <a href="${REPO}/blob/${esc(D.campaign?.meta?.repoCommit || "main")}/${esc(scenario.policyFile)}"><code>${esc(scenario.policyFile)}</code></a>:
      the file the release views ran with (its SHA-256 matches every view's manifest). Consents are simulated.</p>
    <h4 class="policy-step"><span>1</span> Two workflows, one question</h4>
    ${workflowLanes(scenario, data.conventional)}
    <h4 class="policy-step"><span>2</span> How the rules are written</h4>
    <div class="policy-grid">
      <div class="rule-cards">${consentCard(scenario, data.conventional)}${rules.map((r) => ruleCard(scenario, r, data.conventional)).join("")}</div>
      <aside class="purposes"><h5>Purposes</h5>
        <p class="table-meta">A request satisfies a term when its purpose is that term or narrower.</p>${purposeTree(scenario)}
        ${conventionalCode(data.conventional, CONVENTIONAL_BLOCK.purposes, "the hierarchy written into the script")}</aside>
    </div>
    <h4 class="policy-step"><span>3</span> What they do to one request</h4>
    <div class="seg-row" role="group" aria-label="Requester">${picks}</div>
    ${stepThrough(scenario, requester, data.conventional)}
    <h4 class="policy-step"><span>4</span> Every requester at once</h4>
    ${policyMatrix(scenario)}`;
}

function wirePolicyView() {
  const host = document.getElementById("rq2-policies");
  if (!host) return;
  let data = null;
  const show = async () => {
    if (!host.open) return;
    try {
      data = data || await loadPolicies();
      renderPolicyView(host, data);
    } catch (error) {
      host.querySelector(".policy-body").textContent = `Could not load the policies: ${error.message}`;
    }
  };
  host.addEventListener("toggle", show);
  host.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-scenario], button[data-requester]");
    if (!button || !data) return;
    if (button.dataset.scenario) policyState.scenario = button.dataset.scenario;
    else policyState.requester[policyState.scenario] = button.dataset.requester;
    renderPolicyView(host, data);
  });
}

// --------------------------------------------------------------- modal
function wireModal() {
  const modal = document.getElementById("focusModal");
  const content = document.getElementById("focusContent");
  document.addEventListener("click", async (event) => {
    const id = event.target.closest("[data-expand]")?.dataset.expand;
    if (!id) return;
    document.getElementById("focusModalTitle").textContent = fill(CHARTS[id].title);
    modal.dataset.chart = id;
    content.innerHTML = "";
    modal.showModal();
    await renderChart(content, { id, big: true });
  });
  document.getElementById("focusClose").addEventListener("click", () => modal.close());
  // A click on the backdrop (the dialog element itself, outside its box) closes it too.
  modal.addEventListener("click", (event) => {
    const box = modal.getBoundingClientRect();
    const inside = event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
    if (event.target === modal && !inside) modal.close();
  });
  modal.addEventListener("close", () => { content.innerHTML = ""; delete modal.dataset.chart; });
}

// --------------------------------------------------------------- start
async function main() {
  const responses = await Promise.all(DATASETS.map((name) => fetch(`./data/${name}.json`).then((r) => {
    if (!r.ok) throw new Error(`${name}.json: HTTP ${r.status}`);
    return r.json();
  })));
  DATASETS.forEach((name, i) => { D[name] = responses[i]; });
  const meta = D.campaign.meta;
  document.getElementById("dataMeta").textContent =
    `VCF-RDFizer releases: ${D.facts.campaignVersion} for the core benchmark, ${D.facts.rq1Version} for the RQ1 checks (A–E) and the large-graph retrieval timings, and ${D.facts.useCaseVersion} for the linked workflow, regional retrieval and the converter comparison. ` +
    `Site built ${meta.builtAt.replace("T", " ").replace("+00:00", " UTC")}` +
    (meta.repoCommit ? ` from commit ${meta.repoCommit}.` : ".");
  if (meta.repoCommit) document.getElementById("commitLink").href = `${REPO}/tree/${meta.repoCommit}`;
  for (const el of document.querySelectorAll("[data-fill]")) el.textContent = D.facts[el.dataset.fill] ?? "N/A";
  // A reads the earlier rerun until its own rerun is archived. Say so only while that is the case.
  const coreNote = document.getElementById("coreVersionNote");
  if (coreNote && D.facts.coreVersion && D.facts.coreVersion !== D.facts.rq1Version) {
    coreNote.textContent = ` A is shown from the ${D.facts.coreVersion} rerun until the ${D.facts.rq1Version} rerun of its validation runs is archived.`;
  }
  renderKpis();
  renderEvidence();
  renderLinking();
  renderRecords();
  renderBreakEven();
  renderExplorer();
  renderHosts();
  document.getElementById("retrievalSource").textContent = "Sources: 18_converter_comparison; 04_scaling_records, " +
    "03_sample_representation, 01_storage_mode and 05_corpus_breadth, through scripts/figure_data.py; 13_query_cost and the " +
    "N-Triples-only rerun (vcf-bench-2/nt-only); 14_regional_access from the v3.3.1 rerun; " +
    `16_scale_retrieval from the ${D.facts.scaleVersion} rerun (vcf-bench-3/v334-ae: QLever in scale_outputs and ` +
    "scale_outputs_whole, native Comunica in native_outputs).";
  wireModal();
  wireQueryCatalogs();
  wirePolicyView();
  addSectionLinks();
  await renderAllCharts();
  // Charts above an anchor change its position after the browser's initial scroll.
  document.getElementById(location.hash.slice(1))?.scrollIntoView();
  darkQuery.addEventListener("change", renderAllCharts);
  // After the charts, so the layout above the target has settled before scrolling.
  revealHashTarget();
  window.addEventListener("hashchange", revealHashTarget);
}

main().catch((error) => {
  document.getElementById("dataMeta").textContent = `Could not load the data: ${error.message}`;
  console.error(error);
});

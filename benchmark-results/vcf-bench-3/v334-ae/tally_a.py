import json, glob, os, sys
from collections import Counter
sept = json.load(open(sys.argv[1])); root = os.path.expanduser("~/vrdev-test/v333-ae/core_outputs")
need = Counter(tuple(x) for x in sept)
comp, st, bad = Counter(), Counter(), []
for (fam, cell, vid), k in sorted(need.items()):
    reps = sorted(glob.glob(f"{root}/{fam}/{cell}/out/run_metrics/*/reports/validation/{vid}/summary.json"))
    if len(reps) != k: print("COUNT", fam, cell, vid, "sept", k, "v333", len(reps))
    for r in reps:
        d = os.path.dirname(r); s = json.load(open(r)); st[s["status"]] += 1
        cj = json.load(open(d + "/comparison.json"))
        for q in cj["queries"].values(): comp[q["status"]] += 1
        if s["status"] != "PASS":
            bad.append((fam, cell, r.split("/run_metrics/")[1].split("/")[0], s["status"], {e: v for e, v in (s.get("engineStatuses") or {}).items() if v != "PASS"}))
print("reports", sum(st.values()), dict(st)); print("comparisons", dict(comp))
for b in bad: print("NOT PASS", b)
if bad:
    fam, cell, run = bad[0][:3]
    d = glob.glob(f"{root}/{fam}/{cell}/out/run_metrics/{run}/reports/validation/*")[0]
    print(sorted(os.listdir(d)))
    s = json.load(open(d + "/summary.json")); print(json.dumps({k: v for k, v in s.items() if k not in ("queries",)}, indent=1)[:2500])

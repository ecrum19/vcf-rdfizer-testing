#!/usr/bin/env python3
"""List the core benchmark's artifact decode checks on this host (group B). Reads only.

One entry per HDT or COTTAS check recorded in a stages/compression/*.json, with the
artifact's recorded path and size, the source triple count, and whether the file is still
on disk at that size.
"""
import glob, json, os, socket, sys
ROOT = os.path.expanduser("~/vcf-rdfizer-testing/benchmarks_outputs")
rows = []
for path in sorted(glob.glob(f"{ROOT}/**/stages/compression/*.json", recursive=True)):
    stage = json.load(open(path))
    for key, fmt in (("hdt_conversion", "hdt"), ("cottas_conversion", "cottas")):
        conv = stage.get(key) or {}
        check = conv.get("validation")
        if not check:
            continue
        art = conv.get(f"output_{fmt}_path")
        size = conv.get(f"output_{fmt}_size_bytes")
        cands = [art] if art else []
        if art and not os.path.isfile(art):
            cands += glob.glob(art + ".*")
        present = [c for c in cands if os.path.isfile(c)]
        rows.append({
            "record": os.path.relpath(path, ROOT), "family": os.path.relpath(path, ROOT).split(os.sep)[0],
            "format": fmt, "artifact": art, "recordedBytes": size,
            "present": present, "presentBytes": [os.path.getsize(p) for p in present],
            "sourceTriples": check.get("source_triples"), "septDecoded": check.get("decoded_triples"),
            "septValid": bool(check.get("valid") and check.get("count_match")),
        })
json.dump({"host": socket.gethostname(), "checks": rows}, sys.stdout, indent=1)

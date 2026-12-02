#!/usr/bin/env python3
"""Group B with v3.3.4: decode every recorded HDT and COTTAS artifact and compare its triples.

  decode_b.py PLAN.json OUTDIR IMAGE

For each check in PLAN.json (from plan_b.py), the artifact is copied into OUTDIR/scratch, so the
original is only read, and the release's own validator (/opt/vcf-rdfizer/validate_compression.py,
the code a conversion runs) decodes the copy in the v3.3.4 image and counts its triples. HDT
also gets the release's index/readability check, which builds a fresh index on the copy. The
count is compared with the source triple count the September conversion recorded, because most
source N-Triples were removed after compression as configured. One JSON line per artifact goes
to OUTDIR/results.jsonl. Finished entries are skipped on a restart.
"""
import hashlib, json, os, shutil, subprocess, sys, time

plan, outdir, image = sys.argv[1], sys.argv[2], sys.argv[3]
scratch = os.path.join(outdir, "scratch")
results = os.path.join(outdir, "results.jsonl")
os.makedirs(scratch, exist_ok=True)
done = set()
if os.path.exists(results):
    done = {(r["record"], r["format"]) for r in map(json.loads, open(results))}

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()

checks = json.load(open(plan))["checks"]
for i, c in enumerate(checks, 1):
    if (c["record"], c["format"]) in done:
        continue
    row = dict(c)
    src = c["artifact"]
    row["presentBytesNow"] = os.path.getsize(src) if os.path.isfile(src) else None
    row["sameSizeAsRecorded"] = row["presentBytesNow"] == c["recordedBytes"]
    work = os.path.join(scratch, f"{i:03d}")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    copy = os.path.join(work, os.path.basename(src))
    t0 = time.time()
    shutil.copyfile(src, copy)
    row["artifactSha256"] = sha256(copy)
    open(os.path.join(work, "source-placeholder.nt"), "w").close()
    cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
           "-v", f"{work}:/w", "--entrypoint", "bash", image, "-c",
           'exec "${COTTAS_PYTHON_BIN:-python3}" /opt/vcf-rdfizer/validate_compression.py '
           f'--source /w/source-placeholder.nt --source-triples {int(c["sourceTriples"])} '
           f'--artifact /w/{os.path.basename(src)} --format {c["format"]} --result-path /w/result.json']
    proc = subprocess.run(cmd, capture_output=True, text=True)
    row["exitCode"] = proc.returncode
    row["stderrTail"] = proc.stderr[-1000:]
    try:
        row["release"] = json.load(open(os.path.join(work, "result.json")))
    except (OSError, json.JSONDecodeError) as exc:
        row["release"] = {"valid": False, "count_match": False, "error": f"no result: {exc}"}
    row["pass"] = bool(row["release"].get("valid") and row["release"].get("count_match"))
    row["wallSeconds"] = round(time.time() - t0, 1)
    shutil.rmtree(work, ignore_errors=True)
    with open(results, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    print(f"{time.strftime('%FT%TZ', time.gmtime())} {i}/{len(checks)} {c['format']} "
          f"{'PASS' if row['pass'] else 'FAIL'} {row['wallSeconds']}s {c['record']}", flush=True)
print("B-DECODE-DONE", flush=True)

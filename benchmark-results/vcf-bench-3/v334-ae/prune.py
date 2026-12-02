#!/usr/bin/env python3
"""Delete the bulky data files of a finished family, keeping every record of them.

  prune.py TREE LEDGER.tsv

Regular files of 20 MB or more are removed unless they are text records (.json, .csv,
.tsv, .log, .txt, .md). Each removed file's bytes, sha256 and path are appended to the
ledger first, so the archive can say exactly what was left out. Nothing outside TREE.
"""
import hashlib
import os
import sys

KEEP = (".json", ".csv", ".tsv", ".log", ".txt", ".md")
LIMIT = 20 * 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def main():
    tree, ledger = os.path.realpath(sys.argv[1]), sys.argv[2]
    new = not os.path.exists(ledger)
    freed = count = 0
    with open(ledger, "a", encoding="utf-8") as out:
        if new:
            out.write("bytes\tsha256\tpath\n")
        for top, _dirs, files in os.walk(tree, followlinks=False):
            for name in files:
                path = os.path.join(top, name)
                if os.path.islink(path) or name.endswith(KEEP):
                    continue
                size = os.path.getsize(path)
                if size < LIMIT:
                    continue
                out.write(f"{size}\t{sha256(path)}\t{path}\n")
                out.flush()
                os.remove(path)
                freed += size
                count += 1
    print(f"pruned {count} files, {freed / 1e9:.1f} GB, under {tree}")


if __name__ == "__main__":
    main()

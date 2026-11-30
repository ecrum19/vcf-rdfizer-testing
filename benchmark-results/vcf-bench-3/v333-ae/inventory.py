#!/usr/bin/env python3
"""List every file under a tree, or check a tree against an earlier list.

  inventory.py snapshot ROOT OUT.tsv   write path, bytes and mtime of each file
  inventory.py check ROOT OLD.tsv      report files added, removed or changed since

Used to show that the v3.1.0 core benchmark outputs are untouched by the v3.3.1 rerun.
Symbolic links are listed by their target text and never followed.
"""
import os
import sys


def walk(root):
    for top, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            path = os.path.join(top, name)
            rel = os.path.relpath(path, root)
            if os.path.islink(path):
                yield rel, "link", os.readlink(path)
            elif name in files:
                st = os.stat(path)
                yield rel, str(st.st_size), str(st.st_mtime_ns)


def read(tsv):
    with open(tsv, encoding="utf-8") as fh:
        next(fh)
        return {rel: (a, b) for rel, a, b in (line.rstrip("\n").split("\t") for line in fh)}


def main():
    mode, root, tsv = sys.argv[1:4]
    if mode == "snapshot":
        rows = sorted(walk(root))
        with open(tsv, "w", encoding="utf-8") as fh:
            fh.write("path\tbytes\tmtime_ns\n")
            for row in rows:
                fh.write("\t".join(row) + "\n")
        total = sum(int(b) for _, b, _ in rows if b != "link")
        print(f"{len(rows)} entries, {total / 1e9:.1f} GB under {root} -> {tsv}")
        return 0
    if mode == "check":
        old, new = read(tsv), {rel: (a, b) for rel, a, b in walk(root)}
        added = sorted(set(new) - set(old))
        removed = sorted(set(old) - set(new))
        changed = sorted(rel for rel in set(old) & set(new) if old[rel] != new[rel])
        for label, items in (("added", added), ("removed", removed), ("changed", changed)):
            for rel in items[:20]:
                print(f"{label}: {rel}")
        print(f"{len(old)} entries checked: {len(added)} added, {len(removed)} removed, {len(changed)} changed")
        return 1 if added or removed or changed else 0
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())

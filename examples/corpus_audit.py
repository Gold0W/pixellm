"""Corpus audit: run the library against real CC0 sprites it did not make.

Every PNG in corpus/ (<=64px single sprites; sheets are listed and skipped)
is loaded exactly (load_png), then checked and reviewed. Prints per-sprite
lines plus a calibration rollup: color-count distribution, verdict counts,
and the most common warning kinds.

This is the external-art counterpart of the golden set: goldens prove the
library keeps its own art valid, the corpus proves the thresholds survive
other people's art. Not a gate - a measurement, like registration().

Sources + licenses are in corpus/SOURCES.md (all CC0 / public domain).
Run: python examples/corpus_audit.py
"""
import glob
import os
from collections import Counter

from pixellm import load_png, check, review


def main() -> int:
    root = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "corpus")
    paths = [p for p in sorted(glob.glob(os.path.join(root, "**", "*.png"),
                                        recursive=True))
             if "_downloads" not in p]
    if not paths:
        print("no corpus PNGs - run the download step in corpus/SOURCES.md")
        return 1
    colors: Counter = Counter()
    verdicts: Counter = Counter()
    warns: Counter = Counter()
    audited = 0
    for p in paths:
        try:
            c = load_png(p)
        except ValueError as e:
            print(f"SKIP {os.path.relpath(p, root)}: {e}")
            continue
        if max(c.w, c.h) > 64:
            print(f"SKIP {os.path.relpath(p, root)}: {c.w}x{c.h} sheet "
                  "(>64px - the Canvas cap; crop first)")
            continue
        audited += 1
        used = sorted({k for r in c.rows() for k in r if k != "."})
        colors[len(used)] += 1
        v = check(c)
        rep = review(c)
        verdict = rep["verdict"]["verdict"]
        verdicts[verdict] += 1
        for m in v.warnings:
            warns[m.split(":")[0].split("(")[0].strip()] += 1
        bad = [m for m in v.warnings if not m.startswith(("unused", "NOTE"))]
        print(f"{os.path.relpath(p, root)}: {c.w}x{c.h} {len(used)}c "
              f"verdict={verdict}" + (f" warns={len(bad)}" if bad else ""))
    print(f"\naudited {audited} sprites")
    print("colors:", dict(sorted(colors.items())))
    print("verdicts:", dict(verdicts))
    print("warn kinds:", dict(warns.most_common(10)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

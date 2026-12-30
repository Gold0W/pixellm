"""pixellm CLI: render / check / text / gif / sheet / review / fix / new / watch.

    python -m pixellm render spec.pix
    python -m pixellm render hero32.txt out/
    python -m pixellm check hero32.txt --json --keeps R y --effect
    python -m pixellm text sprite.png --out sprite.txt
    python -m pixellm gif idle.txt idle2.txt --out idle.gif --bg none --tags contact passing
    python -m pixellm sheet ours.txt ref.txt --out sheet.png
    python -m pixellm review hero.txt refs/ --keeps R y --effect --sheet compare.png
    python -m pixellm fix hero.txt --aggressive --keeps R y --out fixed.txt
    python -m pixellm new brute --size 24 32 --palette hero
    python -m pixellm watch spec.pix
"""
from __future__ import annotations

import argparse
import os
import sys
import time


def _load_any(path: str):
    from .dsl import run_file
    from .export import load_txt
    if path.endswith(".pix"):
        return run_file(path)
    return load_txt(path)


def cmd_render(args) -> int:
    from .export import save_png, save_view
    if args.spec.endswith(".pix"):
        # A .pix spec owns its outputs via save_* directives; just run it,
        # then validate the final canvas. No extra exports (avoids dupes).
        c = _load_any(args.spec)
        for m in c.validate(args.max):
            print("WARN:", m)
        print(f"ran {args.spec} ({c.w}x{c.h}, "
              f"{len({k for r in c.rows() for k in r if k != '.'})} colors)")
        return 0
    c = _load_any(args.spec)
    outdir = args.out or os.path.join(os.path.dirname(os.path.abspath(args.spec)), "out")
    os.makedirs(outdir, exist_ok=True)
    base = os.path.splitext(os.path.basename(args.spec))[0]
    save_png(c, os.path.join(outdir, base + "_1x.png"))
    save_view(c, os.path.join(outdir, base + "_view.png"))
    for m in c.validate(args.max):
        print("WARN:", m)
    print(f"rendered {base} ({c.w}x{c.h}, "
          f"{len({k for r in c.rows() for k in r if k != '.'})} colors)")
    return 0


def _resolve_keeps(args) -> tuple[str, ...] | None:
    """--keeps (flags) union --keeps-file (versioned next to the generator)."""
    keys: list[str] = []
    if getattr(args, "keeps", None):
        keys.extend(args.keeps)
    if getattr(args, "keeps_file", None):
        from .validate import load_keeps
        keys.extend(load_keeps(args.keeps_file))
    seen = []
    for k in keys:
        if k not in seen:
            seen.append(k)
    return tuple(seen) if seen else None


def cmd_check(args) -> int:
    from .validate import check
    from .export import load_txt
    c = load_txt(args.spec)
    if getattr(args, "ink", None):
        c.ink = args.ink
    v = check(c, args.max, keeps=_resolve_keeps(args),
              effect=args.effect, house=args.house)
    if args.json:
        print(v.to_json())
    else:
        print(f"{args.spec}: {c.w}x{c.h} colors={v.colors_used}")
        print(f"fingerprint: {v.fingerprint}")
        for m in v.warnings:
            print("WARN:", m)
        for h in v.hints:
            print("HINT:", h)
    return 0 if v.ok else 1


def cmd_text(args) -> int:
    """sprite.png -> sprite text with ruler + palette (study references)."""
    from PIL import Image
    img = Image.open(args.image).convert("RGBA")
    w, h = img.size
    px = img.load()
    pal: dict[tuple, str] = {}
    keys = "osSHdHwtTlLmMRcbuypgyf..."
    grid: list[list[str]] = []
    for y in range(h):
        row = []
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                row.append(".")
                continue
            key = pal.setdefault((r, g, b), keys[len(pal)] if len(pal) < len(keys) else "?")
            row.append(key)
        grid.append(row)
    if "?" in pal.values():
        print("too many colors for 1-char keys; quantize first", file=sys.stderr)
        return 1
    inv = {v: f"#{k[0]:02x}{k[1]:02x}{k[2]:02x}" for k, v in pal.items()}
    head = "   " + "".join(str(i % 10) for i in range(w))
    lines = [head]
    for y, row in enumerate(grid):
        lines.append(f"{y:2d} {''.join(row)} {y}")
    lines.append(head + "\npalette:")
    for k in sorted(inv):
        lines.append(f"  {k} = {inv[k]}")
    out = "\n".join(lines)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    else:
        print(out)
    return 0


def cmd_gif(args) -> int:
    from .export import save_gif
    frames = [_load_any(p) for p in args.frames]
    durs = args.duration if len(args.duration) > 1 else args.duration[0]
    bg = None if (args.bg or "").lower() == "none" else args.bg
    tags = args.tags if args.tags else None
    save_gif(frames, args.out, args.scale, durs, bg, tags)
    print(f"wrote {args.out} ({len(frames)} frames)"
          + (" transparent" if bg is None else ""))
    return 0


def cmd_sheet(args) -> int:
    from .export import critique_sheet, save_sheet
    import os as _os
    if len(args.specs) < 2:
        print("sheet wants >=2 specs (ours + refs)", file=sys.stderr)
        return 1
    frames = [_load_any(p) for p in args.specs]
    if getattr(args, "padding", 0):
        labels = [_os.path.splitext(_os.path.basename(p))[0]
                  for p in args.specs]
        save_sheet(frames, args.out, args.scale, labels,
                   padding=args.padding)
        print(f"wrote {args.out} (+ atlas, padding {args.padding})")
        return 0
    ours = frames[:1]
    refs = frames[1:]
    critique_sheet(ours, refs, args.out, args.scale)
    print(f"wrote {args.out}")
    return 0


def cmd_folder(args) -> int:
    """Folder-mode review: per-frame verdicts + registration + motion +
    timing rollup. Owns final_gates so nobody hand-rolls it."""
    from .review import review_folder
    rep = review_folder(args.spec, keeps=_resolve_keeps(args),
                        effect=args.effect, house=args.house)
    v = rep["verdict"]
    if args.json:
        import json as _json
        print(_json.dumps(rep, indent=1))
    else:
        print(f"== folder review: {args.spec} "
              f"({len(rep['frames'])} frames) -> {v.upper()} ==")
        for f in rep["frames"]:
            mark = {"keep": "KEEP", "fix": "fix", "redo": "REDO"}[f["verdict"]]
            print(f"  [{mark}] {f['file']} ({', '.join(f['colors'])})")
            for m in f["fix_list"][:5]:
                print(f"    - {m}")
            if len(f["fix_list"]) > 5:
                print(f"    ...plus {len(f['fix_list']) - 5} more "
                      f"(--json for all)")
        reg = rep["registration"]
        for m in reg["notes"]:
            print(f"  [registration] {m}")
        if not reg["notes"]:
            print("  [registration] planted feet pinned, pivots centred")
        mo = rep["motion"]
        if mo["holds"]:
            print(f"  [motion] holds at frames {mo['holds']} "
                  f"(identical to predecessor — deliberate?)")
        ls = mo["loop_seam"]
        print(f"  [motion] last->first diff {ls['diff']} px "
              f"({'closed loop' if ls['closed'] else 'seam — confirm intent'})")
        t = rep["timing"]
        print(f"  [timing] {t['note']}")
        if v == "fix":
            print(f"[verdict: FIX WITH LIST] see: {', '.join(rep['attention'])}")
        elif v == "redo":
            print("[verdict: REDO]")
        else:
            print("[verdict: KEEP]")
        if args.sheet:
            from .export import critique_sheet
            import os as _os
            from .export import load_txt
            frames = [load_txt(_os.path.join(args.spec, f["file"]))
                      for f in rep["frames"]]
            critique_sheet(frames[:1], frames[1:], args.sheet, 4)
            print(f"wrote {args.sheet}")
    codes = {"keep": 0, "fix": 1, "redo": 2}
    return codes[v]


def cmd_review(args) -> int:
    from .review import review
    from .export import critique_sheet
    import os as _os
    if _os.path.isdir(args.spec):
        return cmd_folder(args)
    c = _load_any(args.spec)
    if getattr(args, "ink", None):
        c.ink = args.ink
    refs = [_load_any(p) for p in args.refs]
    rep = review(c, refs or None, keeps=_resolve_keeps(args),
                 effect=args.effect, house=args.house)
    v = rep["verdict"]["verdict"]
    if args.json:
        import json as _json
        print(_json.dumps(rep, indent=1))
    else:
        s = rep["sections"]
        print(f"== review: {args.spec} ({c.w}x{c.h}) -> {v.upper()} ==")
        sil = s["silhouette"]
        print(f"[silhouette] bbox={sil['bbox']} density={sil['density']} "
              f"pieces={len(sil['pieces'])} ({sil['note']})")
        pal = s["palette"]
        print(f"[palette] {len(pal['used'])}/{pal['budget']} used: {pal['used']}")
        for m in pal["house_map"]:
            print(f"  {m['key']} -> house {m['house']} (dist {m['dist']})")
        if pal["off_house"]:
            print(f"  off-house (name it or merge it): {pal['off_house']}")
        for m in pal["suggested_merges"]:
            print(f"  merge suggestion: {m['from']} -> {m['to']} "
                  f"(rgb dist {m['dist']})")
        house = s["house_style"]
        print(f"[house] outline departures: {house['outline_departures_total']}")
        for d in house["outline_departures"]:
            print(f"  {d['fix']} (key {d['key']!r})")
        if house["shade_note"]:
            print(f"  NOTE {house['shade_note']}")
        print(f"  hard edges: yes ({house['hard_edges_why']})")
        tech = s["technical"]
        print(f"[technical] canvas {tech['canvas']}, editable source: yes "
              f"({tech['editable_why']})")
        for i, f in enumerate(tech["frames"]):
            print(f"  frame {i}: ground_y={f['ground_y']} pivot_x={f['pivot_x']}")
        for m in tech["drift_notes"]:
            print(f"  {m}")
        gf = s["game_fit"]
        if gf["palette_overlap"]:
            for o, same in zip(gf["palette_overlap"],
                               gf["same_size_as_refs"]):
                print(f"  [game fit vs ref{o['ref']}] shared {o['shared_count']}: "
                      f"{o['shared']} same_size={same}")
        else:
            print("  [game fit] no refs: roster/size overlap skipped")
        print("  [game fit] human questions:")
        for q in gf["human_questions"]:
            print(f"  - {q}")
        if v == "fix":
            print("[verdict: FIX WITH LIST]")
            shown = rep["verdict"]["fix_list"]
            for m in shown[:20]:
                print(f"  - {m}")
            if len(shown) > 20:
                print(f"  ...plus {len(shown) - 20} more — full list in --json")
        elif v == "redo":
            print("[verdict: REDO]")
            for m in rep["verdict"]["structural"]:
                print(f"  - {m}")
        else:
            print("[verdict: KEEP]")
        if args.sheet:
            ours = [c]
            critique_sheet(ours, refs, args.sheet, 4)
            print(f"wrote {args.sheet}")
    codes = {"keep": 0, "fix": 1, "redo": 2}
    return codes[v]


def cmd_fix(args) -> int:
    from .fix import fix
    from .export import save_txt
    c = _load_any(args.spec)
    if getattr(args, "ink", None):
        c.ink = args.ink
    if not hasattr(c, "grid"):
        print("fix needs a canvas spec (.txt or .pix)", file=sys.stderr)
        return 1
    before = c.rows()
    report = fix(c, aggressive=args.aggressive, keeps=_resolve_keeps(args),
                 house=args.house, dry_run=args.dry_run)
    changed = sum(1 for a, b in zip(before, c.rows()) for x, y in zip(a, b) if x != y)
    if args.dry_run:
        # No file written: preview only. changed counts what WOULD change.
        print(f"would change {changed} pixels (dry run, nothing written)")
        for kind, n in report["fixed"].items():
            print(f"  would fix {kind}: {n}")
        for m in report["remaining"]:
            print(f"  still: {m}")
        for frm, to, d in report["suggested_merges"]:
            print(f"  merge suggestion: {frm} -> {to} (rgb dist {d})")
        return 0
    changed = sum(1 for a, b in zip(before, c.rows()) for x, y in zip(a, b) if x != y)
    if args.out:
        out = args.out
    elif args.in_place:
        out = args.spec if args.spec.endswith(".txt") else args.spec + ".fixed.txt"
        if not args.spec.endswith(".txt"):
            print("refusing --in-place on non-txt spec; use --out", file=sys.stderr)
            return 1
    else:
        stem = args.spec[: -len(".txt")] if args.spec.endswith(".txt") else args.spec
        out = stem + ".fixed.txt"
    save_txt(c, out)
    if args.json:
        import json as _json
        print(_json.dumps({"out": out, "changed": changed, **report}, indent=1))
    else:
        print(f"wrote {out} ({changed} pixels changed)")
        for kind, n in report["fixed"].items():
            print(f"  fixed {kind}: {n}")
        for m in report["remaining"]:
            print(f"  still: {m}")
        for frm, to, d in report["suggested_merges"]:
            print(f"  merge suggestion: {frm} -> {to} (rgb dist {d})")
    return 0


def cmd_new(args) -> int:
    """Scaffold NAME.py: palette import, __main__ guard, frame loop,
    validate+save. Prevents the silent no-op (spec without guard renders
    nothing when run)."""
    from pathlib import Path
    # House palettes + derived shade maps (HOUSE_RAMPS wires ramps
    # to the active house).
    pals = {"hero": ("HERO_PALETTE", "HERO_RAMPS"),
            "pico": ("PICO8", "PICO8_RAMPS"),
            "sweetie": ("SWEETIE16", "SWEETIE16_RAMPS"),
            "endesga": ("ENDESGA16", "ENDESGA16_RAMPS")}
    if args.palette not in pals:
        print(f"unknown palette {args.palette!r}, pick hero|pico|sweetie|endesga",
              file=sys.stderr)
        return 1
    pal, ramps = pals[args.palette]
    w, h = args.size
    if w < 1 or h < 1:
        print(f"size must be >= 1, got {w}x{h}", file=sys.stderr)
        return 1
    out = args.out or f"{args.name}.py"
    # plain lines (no nested f-string tricks): scaffold must run verbatim
    lines = [
        f'"""{args.name}: pixellm sprite ({w}x{h}, {args.palette} palette).',
        "",
        f"Run:   python {Path(out).name}   (guard required — bare specs silently no-op)",
        f"Check: python -m pixellm check sprites/{args.name}/{args.name}.txt",
        '"""',
        f"from pixellm import Canvas",
        f"from pixellm.style import {pal}" + (f", {ramps}" if ramps else ""),
        "",
        "",
        "def build():",
        f"    c = Canvas({w}, {h}, {pal}" + (f", {ramps}" if ramps else "") + ")",
        f"    # stance: cx={w // 2}, head/shoulders/elbows/wrists/hips/knees/ankles",
        "    # masses back-to-front, one upper-left light, auto_ink() ONCE at end",
        "    key = next(k for k in c.palette if k != 'o')",
        f"    c.rect(key, {w // 4}, {h // 4}, {max(2, w // 2)}, {max(2, h // 2)})",
        "    c.auto_ink()",
        "    return c",
        "",
        "",
        "def main():",
        "    c = build()",
        "    for m in c.validate():",
        '        print("WARN:", m)',
        f'    c.save_txt("sprites/{args.name}/{args.name}.txt")',
        f'    c.save_png("sprites/{args.name}/{args.name}_1x.png")',
        f'    c.save_view("sprites/{args.name}/{args.name}_view.png")',
        f'    print("wrote sprites/{args.name}/{args.name}.txt + 1x + view")',
        "    return 0",
        "",
        "",
        'if __name__ == "__main__":',
        "    raise SystemExit(main())",
        "",
    ]
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} ({w}x{h}, {args.palette}) — run: python {out}")
    return 0


def cmd_new_anim(args) -> int:
    """Scaffold NAME_anim.py: per-frame builders + validate + review +
    registration + gif + atlas + timings.json + __main__ guard. Animation
    generators are copy-paste every time without this."""
    from pathlib import Path
    pals = {"hero": ("HERO_PALETTE", "HERO_RAMPS"),
            "pico": ("PICO8", "PICO8_RAMPS"),
            "sweetie": ("SWEETIE16", "SWEETIE16_RAMPS"),
            "endesga": ("ENDESGA16", "ENDESGA16_RAMPS")}
    if args.palette not in pals:
        print(f"unknown palette {args.palette!r}, pick hero|pico|sweetie|endesga",
              file=sys.stderr)
        return 1
    pal, ramps = pals[args.palette]
    w, h = args.size
    if w < 1 or h < 1:
        print(f"size must be >= 1, got {w}x{h}", file=sys.stderr)
        return 1
    frames = list(args.frames or ["idle"])
    if len(frames) < 1:
        print("need at least 1 frame name", file=sys.stderr)
        return 1
    if args.timings and args.timings in ("idle", "walk", "blink", "attack",
                                         "heavy", "hurt", "cast"):
        durs_src = f'anim.TIMINGS["{args.timings}"]'
        tj = f'{{"preset": "{args.timings}"}}'
    elif args.timings:
        try:
            durs = [int(x) for x in args.timings.split(",")]
        except ValueError:
            print(f"bad --timings {args.timings!r}: preset name or comma ms list",
                  file=sys.stderr)
            return 1
        if len(durs) != len(frames):
            print(f"warning: {len(durs)} durations vs {len(frames)} frames — "
                  "review will flag the mismatch", file=sys.stderr)
        durs_src = repr(durs)
        tj = '{"durations": %s}' % (durs,)
    else:
        durs_src = repr([140] * len(frames))
        tj = '{"durations": %s}' % ([140] * len(frames),)
    out = args.out or f"{args.name}_anim.py"
    fnames = ", ".join(f'"{f}"' for f in frames)
    lines = [
        f'"""{args.name} animation generator ({w}x{h}, frames: {", ".join(frames)}).',
        "",
        f"Run:   python {Path(out).name}   (guard required — bare specs silently no-op)",
        f"Check: python -m pixellm review sprites/{args.name}/",
        '"""',
        "from pixellm import Canvas, anim",
        f"from pixellm.style import {pal}, {ramps}",
        "",
        f"FRAMES = [{fnames}]",
        f"DURATIONS = {durs_src}",
        "",
        "",
        "def build_frame(i, name):",
        f"    c = Canvas({w}, {h}, {pal}, {ramps})",
        "    # redraw the pose per frame (never slide parts); keep planted",
        "    # feet pinned, arms oppose legs, hair/cloth lag 1 frame",
        f"    c.rect(next(k for k in c.palette if k != 'o'), {w // 4} + i, {h // 4}, {max(2, w // 2)}, {max(2, h // 2)})",
        "    c.auto_ink()",
        "    return c",
        "",
        "",
        "def main():",
        "    import json as _json, os as _os",
        "    frames = [build_frame(i, n) for i, n in enumerate(FRAMES)]",
        "    for i, (c, n) in enumerate(zip(frames, FRAMES)):",
        "        for m in c.validate():",
        '            print(f"WARN [{n}]:", m)',
        f'    _os.makedirs("sprites/{args.name}", exist_ok=True)',
        "    for c, n in zip(frames, FRAMES):",
        f'        c.save_txt(f"sprites/{args.name}/{args.name}_" + n + ".txt")',
        "    from pixellm import review as _review_fn",
        "    rep = _review_fn(frames[0], frames[1:] or None)",
        '    print("review:", rep["verdict"]["verdict"])',
        "    reg = anim.registration(frames)",
        '    print("registration:", reg["notes"] or "planted feet pinned")',
        "    anim.save_gif(frames, "
        f'"sprites/{args.name}/{args.name}.gif", scale=4, durations=DURATIONS, tags=FRAMES)',
        f'    with open("sprites/{args.name}/timings.json", "w") as fh:',
        f'        _json.dump({tj}, fh)',
        f'    print("wrote sprites/{args.name}/ (frames + gif + timings.json)")',
        "    return 0",
        "",
        "",
        'if __name__ == "__main__":',
        "    raise SystemExit(main())",
        "",
    ]
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} ({w}x{h}, {len(frames)} frames, {args.palette}) — "
          f"run: python {out}")
    return 0


def cmd_watch(args) -> int:
    is_py = args.spec.endswith(".py")
    if is_py and not getattr(args, "exec", False):
        print("watch refuses .py without --exec (re-running scripts on save "
              "executes code — explicit opt-in only)", file=sys.stderr)
        return 2
    print(f"watching {args.spec} (Ctrl+C to stop) — re-renders on save")
    last = 0.0
    while True:
        try:
            mt = os.path.getmtime(args.spec)
            if mt != last:
                last = mt
                try:
                    if is_py:
                        import subprocess
                        r = subprocess.run(
                            [sys.executable, args.spec],
                            capture_output=True, text=True, timeout=120)
                        print(r.stdout, end="")
                        if r.returncode != 0:
                            print(f"ERROR: exit {r.returncode}\n{r.stderr}",
                                  file=sys.stderr)
                    else:
                        cmd_render(argparse.Namespace(spec=args.spec, out=args.out, max=args.max))
                except Exception as e:  # noqa: BLE001 — show DSL errors, keep watching
                    print(f"ERROR: {e}")
            time.sleep(0.5)
        except KeyboardInterrupt:
            return 0


def _utf8_stdio() -> None:
    """Force UTF-8 on stdout/stderr: redirected output (PowerShell '>') uses
    the locale codepage by default and mangles em dashes / box glyphs.
    Streams that cannot reconfigure (test doubles, detached pipes) are left
    alone."""
    import sys as _sys
    for stream in (_sys.stdout, _sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if enc == "utf8":
            continue
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError, OSError):
            continue


def cmd_capabilities(args) -> int:
    """JSON feature map: agents discover what this build can do without
    scraping --help. Commands come from the live parser (never a copy)."""
    import json
    from . import (__version__, PARTS_WINDOWS, PROPS_WINDOWS, HOUSES,
                   FIGURE_SLOTS, ISSUE_CODES, SEVERITIES, __all__ as _exports)
    from . import errors as _errors
    from .style import _KEYRING
    caps = {
        "version": __version__,
        "commands": list(getattr(args, "_commands", ())),
        "canvas": {"min": 1, "max": None,
                   "note": "no upper size cap: any canvas from 1px up; big "
                           "canvases auto-scale save_view and get a 32-color budget"},
        "palette_keys": len(_KEYRING),
        "houses": sorted(HOUSES),
        "parts_windows": sorted(PARTS_WINDOWS),
        "props_windows": sorted(PROPS_WINDOWS),
        "figure_slots": list(FIGURE_SLOTS),
        "severities": list(SEVERITIES),
        "issue_codes": ISSUE_CODES,
        "errors": sorted(_errors.__all__),
        "layering": {
            "paste_over": "Canvas.paste_over(x, y, rows, line='shade'|'ink'|None, cast=(dx,dy))",
            "stack": "Layer(name, rows, x, y, line, cast) + composite(size, layers, palette, ramps)",
            "audit": "overlap_audit(layers, size, palette, ramps) -> overlap_unseparated | layer_hidden",
            "dsl": "over X Y [shade|ink|none] [DX DY] then > rows",
        },
        "exports": sorted(set(_exports) | {"anim"}),
    }
    print(json.dumps(caps, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    import sys as _sys
    _utf8_stdio()
    raw = list(argv) if argv is not None else _sys.argv[1:]
    if "--version" in raw:
        from . import __version__
        print(f"pixellm {__version__}")
        return 0
    ap = argparse.ArgumentParser(prog="pixellm", description="Deterministic pixel-art toolkit (any canvas size): text is truth, findings are structured")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render", help="run a .pix spec (saves per spec) or render a .txt to 1x + view")
    r.add_argument("spec")
    r.add_argument("out", nargs="?")
    r.add_argument("--max", type=int, default=None,
                   help="override the color budget for the size class")
    r.set_defaults(fn=cmd_render)

    c = sub.add_parser("check", help="validate a .txt sprite")
    c.add_argument("spec")
    c.add_argument("--max", type=int, default=None,
                   help="override the color budget for the size class")
    c.add_argument("--json", action="store_true",
                   help="machine-readable report on stdout (CI/agents)")
    c.add_argument("--keeps", nargs="*", default=None,
                   help="extra keep keys (runes/embers/sparks), e.g. --keeps R y")
    c.add_argument("--keeps-file", default=None,
                   help="keeps file (one key per line, # comments), versioned next to the generator")
    c.add_argument("--effect", action="store_true",
                   help="effect frame: skip isolated/fragmentation/ink/saturation")
    c.add_argument("--house", default=None,
                   help="house palette (hero/pico/sweetie/endesga); shared-cast unused lists read as NOTE")
    c.add_argument("--ink", default=None,
                   help="ink key override (default: 'o', else the darkest color)")
    c.set_defaults(fn=cmd_check)

    t = sub.add_parser("text", help="image -> sprite text with ruler")
    t.add_argument("image")
    t.add_argument("--out", help="write the text grid here (default: stdout)")
    t.set_defaults(fn=cmd_text)

    g = sub.add_parser("gif", help="frames -> animation GIF (+ JSON atlas sidecar)")
    g.add_argument("frames", nargs="+")
    g.add_argument("--out", required=True)
    g.add_argument("--scale", type=int, default=4,
                   help="integer NEAREST upscale (default 4)")
    g.add_argument("--duration", type=int, nargs="+", default=[140],
                   help="per-frame ms (repeats last value if shorter than frames)")
    g.add_argument("--bg", default="none",
                   help="matte color, or 'none' for transparent GIF (default: transparent)")
    g.add_argument("--tags", nargs="*", default=None,
                   help="per-frame beat tags, e.g. anticipation smear impact recover")
    g.set_defaults(fn=cmd_gif)

    s = sub.add_parser("sheet", help="ours + refs -> critique sheet")
    s.add_argument("specs", nargs="+")
    s.add_argument("--out", required=True)
    s.add_argument("--scale", type=int, default=4,
                   help="integer NEAREST upscale (default 4)")
    s.add_argument("--padding", type=int, default=0,
                   help="gutter px between frames (rects offset; recorded in atlas meta.spacing)")
    s.set_defaults(fn=cmd_sheet)

    r = sub.add_parser("review", help="structured art verdict: keep / fix-with-list / redo (or folder-mode on a directory)")
    r.add_argument("spec")
    r.add_argument("refs", nargs="*")
    r.add_argument("--json", action="store_true",
                   help="machine-readable report on stdout (full fix_list, never truncated)")
    r.add_argument("--sheet", default=None,
                   help="also write a critique sheet PNG here")
    r.add_argument("--keeps", nargs="*", default=None,
                   help="extra keep keys (runes/embers/sparks)")
    r.add_argument("--keeps-file", default=None,
                   help="keeps file (one key per line, # comments)")
    r.add_argument("--effect", action="store_true",
                   help="effect frame: skip isolated/fragmentation/ink/saturation")
    r.add_argument("--house", default=None,
                   help="house palette (hero/pico/sweetie/endesga); natives stop flagging as off-house")
    r.add_argument("--ink", default=None,
                   help="ink key override (default: 'o', else the darkest color)")
    r.set_defaults(fn=cmd_review)

    f = sub.add_parser("fix", help="auto-repair a sprite (despeckle, fill holes; --aggressive absorbs strays)")
    f.add_argument("spec")
    f.add_argument("--out", default=None,
                   help="write the repaired sprite here (default: next to the input)")
    f.add_argument("--in-place", action="store_true",
                   help="overwrite the input file (snapshots first, one undo away)")
    f.add_argument("--aggressive", action="store_true",
                   help="also absorb strays (keeps are never touched)")
    f.add_argument("--json", action="store_true",
                   help="machine-readable repair report on stdout")
    f.add_argument("--keeps", nargs="*", default=None,
                   help="extra keeps never absorbed, e.g. --keeps R y")
    f.add_argument("--keeps-file", default=None,
                   help="keeps file (one key per line, # comments)")
    f.add_argument("--house", default=None,
                   help="house palette for the final check (shared-cast unused reads as NOTE)")
    f.add_argument("--ink", default=None,
                   help="ink key override, never absorbed (default: 'o', else the darkest color)")
    f.add_argument("--dry-run", action="store_true",
                   help="preview repairs without changing the canvas or writing files")
    f.set_defaults(fn=cmd_fix)

    n = sub.add_parser("new", help="scaffold a sprite script (palette, guard, frame loop, validate+save)")
    n.add_argument("name")
    n.add_argument("--size", nargs=2, type=int, default=[32, 32], metavar=("W", "H"))
    n.add_argument("--palette", default="hero",
                   help="hero | pico | sweetie | endesga")
    n.add_argument("--out", default=None)
    n.set_defaults(fn=cmd_new)

    na = sub.add_parser("new-anim", help="scaffold an animation generator (frames + validate + review + registration + gif + atlas + guard)")
    na.add_argument("name")
    na.add_argument("--size", nargs=2, type=int, default=[32, 32], metavar=("W", "H"))
    na.add_argument("--palette", default="hero",
                    help="hero | pico | sweetie | endesga")
    na.add_argument("--frames", nargs="*", default=["idle", "passing"],
                    help="frame names in order, e.g. contact passing smear impact (tags become gif frameTags)")
    na.add_argument("--timings", default=None,
                    help="TIMINGS preset (idle/walk/blink/attack/heavy/hurt) or comma ms list, e.g. 120,100,120,100")
    na.add_argument("--out", default=None)
    na.set_defaults(fn=cmd_new_anim)

    ap.add_argument("--version", action="store_true",
                    help="print pixellm version and exit (pin skills against it; "
                         "wishlist #38: setup asserts this)")

    w = sub.add_parser("watch", help="re-render a .pix on every save (use --exec to rerun .py generators; explicit opt-in, runs code on save)")
    w.add_argument("spec")
    w.add_argument("out", nargs="?")
    w.add_argument("--max", type=int, default=None,
                   help="override the color budget for the size class")
    w.add_argument("--exec", action="store_true",
                   help="also rerun .py generator scripts on save (executes code)")
    w.set_defaults(fn=cmd_watch)

    cap = sub.add_parser("capabilities",
                         help="print a JSON feature map (version, commands, windows, houses) for agents")
    cap.set_defaults(fn=cmd_capabilities)

    # the capabilities command introspects the live parser, never a copy
    ap.set_defaults(_commands=tuple(sub.choices))
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())

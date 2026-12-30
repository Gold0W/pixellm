"""Strict little language for sprites: LLM writes text, pixellm renders pixels.

Token-cheap (no quotes/parens/imports), deterministic, and every mistake
is an error with a line number instead of a silent bad pixel.

Example (sword16.pix):
    size 16 16
    palette o #201722 ink
    palette s #e8b07a skin
    ramp s S
    rect s 5 6 6 6
    block 6 7
    > SoSSoS
    > SSSSSS
    auto_ink
    validate 16
    save_txt sword16.txt
    save_png out/sword16_1x.png
    save_view out/sword16_view.png
"""
from __future__ import annotations

import os

from .errors import DSLError  # shared hierarchy: DSLError < SpecError < PixellmError, ValueError


def _int(tok: str, n: int, what: str) -> int:
    try:
        return int(tok)
    except ValueError:
        raise DSLError(f"line {n}: {what} must be an integer, got {tok!r}")


def _pt(tok: str, n: int) -> tuple[int, int]:
    if "," not in tok:
        raise DSLError(f"line {n}: point must be x,y, got {tok!r}")
    a, b = tok.split(",", 1)
    return _int(a, n, "x"), _int(b, n, "y")


def _key(tok: str, n: int) -> str:
    if len(tok) != 1:
        raise DSLError(f"line {n}: key must be 1 char, got {tok!r}")
    return tok


def run_dsl(text: str, base_dir: str = "."):
    """Execute .pix source, return the Canvas. Raises DSLError (line numbers)."""
    from .canvas import Canvas
    palette: dict[str, str] = {}
    ramps: dict[str, str] = {}
    buffers: dict[str, list[str]] = {}
    canvas: Canvas | None = None
    lines = text.splitlines()
    i = 0
    n = len(lines)

    def err(msg: str) -> DSLError:
        return DSLError(f"line {i}: {msg}")

    while i < n:
        raw = lines[i]
        i += 1
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        op = parts[0]
        a = parts[1:]

        def need(k: int, use: str) -> None:
            if len(a) != k:
                raise err(f"{op} wants {k} args ({use}), got {len(a)}")

        if op == "size":
            need(2, "size W H")
            w, h = _int(a[0], i, "W"), _int(a[1], i, "H")
            canvas = Canvas(w, h, {"o": "#201722"}, {})
            # real palette arrives via palette lines; swap it in below
            canvas._dsl_pending = True  # type: ignore
        elif op == "palette":
            if len(a) < 2:
                raise err("palette wants KEY #hex [note], e.g. palette s #e8b07a skin")
            k = _key(a[0], i)
            hx = a[1]
            if not hx.startswith("#"):
                raise err(f"palette color must be #hex, got {hx!r}")
            palette[k] = hx
        elif op == "ramp":
            need(2, "ramp KEY DARKER")
            ramps[_key(a[0], i)] = _key(a[1], i)
        else:
            if canvas is None:
                raise err(f"{op} before any 'size W H'")
            # swap the real palette in on first real op
            if getattr(canvas, "_dsl_pending", False):
                if "o" not in palette:
                    raise err("palette missing 'o' ink (palette o #201722 ink)")
                canvas.palette = dict(palette)
                canvas.ramps = dict(ramps)
                canvas._dsl_pending = False  # type: ignore
            try:
                if op == "rect":
                    if len(a) not in (5, 6):
                        raise err("rect wants KEY x y w h [outline]")
                    k = _key(a[0], i)
                    x, y, w, h = (_int(v, i, "rect arg") for v in a[1:5])
                    canvas.rect(k, x, y, w, h, fill=len(a) == 5)
                elif op == "ellipse":
                    if len(a) not in (5, 6):
                        raise err("ellipse wants KEY x y w h [outline]")
                    k = _key(a[0], i)
                    x, y, w, h = (_int(v, i, "ellipse arg") for v in a[1:5])
                    canvas.ellipse(k, x, y, w, h, fill=len(a) == 5)
                elif op == "circle":
                    if len(a) not in (4, 5):
                        raise err("circle wants KEY cx cy r [outline]")
                    k = _key(a[0], i)
                    cx, cy, r = (_int(v, i, "circle arg") for v in a[1:4])
                    canvas.circle(k, cx, cy, r, fill=len(a) == 4)
                elif op == "diamond":
                    if len(a) not in (4, 5):
                        raise err("diamond wants KEY cx cy r [outline]")
                    k = _key(a[0], i)
                    cx, cy, r = (_int(v, i, "diamond arg") for v in a[1:4])
                    canvas.diamond(k, cx, cy, r, fill=len(a) == 4)
                elif op == "limb":
                    need(7, "limb KEY x0 y0 x1 y1 w0 w1")
                    k = _key(a[0], i)
                    x0, y0, x1, y1 = (_int(v, i, "limb arg") for v in a[1:5])
                    w0, w1 = _int(a[5], i, "w0"), _int(a[6], i, "w1")
                    canvas.limb(k, x0, y0, x1, y1, w0, w1)
                elif op == "hband":
                    if len(a) not in (5, 6):
                        raise err("hband wants KEY x0 x1 y thick [sag]")
                    k = _key(a[0], i)
                    x0, x1, y, th = (_int(v, i, "hband arg") for v in a[1:5])
                    sag = _int(a[5], i, "sag") if len(a) == 6 else 1
                    canvas.hband(k, x0, x1, y, th, sag)
                elif op == "robe":
                    if len(a) < 5 or len(a) > 8:
                        raise err("robe wants KEY x0 x1 y hem [folds shade sag], e.g. robe t 11 20 14 10")
                    k = _key(a[0], i)
                    x0, x1, y, hem = (_int(v, i, "robe arg") for v in a[1:5])
                    folds = _int(a[5], i, "folds") if len(a) >= 6 else 2
                    shade = _key(a[6], i) if len(a) >= 7 else None
                    sag = _int(a[7], i, "sag") if len(a) == 8 else 1
                    canvas.robe(k, x0, x1, y, hem, folds, shade, sag)
                elif op == "line":
                    if len(a) < 3:
                        raise err("line wants KEY x1,y1 x2,y2 [...], e.g. line o 12,13 20,13")
                    k = _key(a[0], i)
                    canvas.line(k, [_pt(t, i) for t in a[1:]])
                elif op == "thick":
                    if len(a) < 4:
                        raise err("thick wants KEY w x1,y1 x2,y2 [...], e.g. thick L 2 8,15 8,21")
                    k = _key(a[0], i)
                    wd = _int(a[1], i, "width")
                    canvas.thick_line(k, [_pt(t, i) for t in a[2:]], wd)
                elif op == "px":
                    need(3, "px KEY x y")
                    k = _key(a[0], i)
                    canvas.px(k, _int(a[1], i, "x"), _int(a[2], i, "y"))
                elif op == "poly":
                    if len(a) < 4:
                        raise err("poly wants KEY x1,y1 x2,y2 x3,y3 [...]")
                    k = _key(a[0], i)
                    canvas.poly(k, [(_pt(t, i)) for t in a[1:]])
                elif op == "flood":
                    need(3, "flood KEY x y")
                    k = _key(a[0], i)
                    canvas.flood(k, _int(a[1], i, "x"), _int(a[2], i, "y"))
                elif op == "dither":
                    if len(a) not in (7, 8):
                        raise err("dither wants A B x y w h [checker|bayer]")
                    ka, kb = _key(a[0], i), _key(a[1], i)
                    x, y, w, h = (_int(v, i, "dither arg") for v in a[2:6])
                    canvas.dither(ka, kb, x, y, w, h, a[7] if len(a) == 8 else "checker")
                elif op in ("block", "block_mirror"):
                    if (op == "block" and len(a) != 2) or (op == "block_mirror" and len(a) != 3):
                        raise err("block wants x y  /  block_mirror wants cx x y, then > rows")
                    rows: list[str] = []
                    while i < n and lines[i].strip().startswith(">"):
                        rows.append(lines[i].strip()[1:].strip())
                        i += 1
                    if not rows:
                        raise err(f"{op} needs > rows after it (e.g. '> SddSSddS')")
                    text_rows = "\n".join(rows)
                    if op == "block":
                        canvas.block(_int(a[0], i, "x"), _int(a[1], i, "y"), text_rows)
                    else:
                        canvas.block_mirror(_int(a[0], i, "cx"), _int(a[1], i, "x"),
                                            _int(a[2], i, "y"), text_rows)
                elif op == "over":
                    # over X Y [shade|ink|none] [DX DY]   then > rows
                    if len(a) < 2 or len(a) > 5:
                        raise err("over wants x y [shade|ink|none] [dx dy], then > rows")
                    rows = []
                    while i < n and lines[i].strip().startswith(">"):
                        rows.append(lines[i].strip()[1:].strip())
                        i += 1
                    if not rows:
                        raise err("over needs > rows after it (e.g. '> ssss')")
                    ln: str | None = "shade"
                    rest = a[2:]
                    if rest and rest[0] in ("shade", "ink", "none"):
                        ln = None if rest[0] == "none" else rest[0]
                        rest = rest[1:]
                    cast = None
                    if len(rest) == 2:
                        cast = (_int(rest[0], i, "cast dx"), _int(rest[1], i, "cast dy"))
                    elif rest:
                        raise err("over: after the line policy give dx dy (cast) or nothing")
                    canvas.paste_over(_int(a[0], i, "x"), _int(a[1], i, "y"),
                                      "\n".join(rows), line=ln, cast=cast)
                elif op == "flip_h":
                    need(0, "flip_h")
                    canvas.flip_h()
                elif op == "copy":
                    if len(a) != 5:
                        raise err("copy wants NAME x y w h, e.g. copy head 4 6 8 6")
                    nm = a[0]
                    if not nm.replace("_", "").isalnum() or nm[0].isdigit():
                        raise err(f"copy buffer name must be word, got {nm!r}")
                    x, y, w, h = (_int(v, i, "copy arg") for v in a[1:5])
                    buffers[nm] = canvas.copy_region(x, y, w, h)
                elif op == "paste":
                    if len(a) not in (3, 4):
                        raise err("paste wants NAME x y [mirror], e.g. paste head 4 6")
                    nm = a[0]
                    if nm not in buffers:
                        raise err(f"unknown buffer {nm!r}, copy it first "
                                  f"(have: {sorted(buffers) or 'none'})")
                    mirror = False
                    if len(a) == 4:
                        if a[3] != "mirror":
                            raise err(f"paste 4th arg must be mirror, got {a[3]!r}")
                        mirror = True
                    canvas.paste_region(_int(a[1], i, "x"), _int(a[2], i, "y"),
                                        buffers[nm], mirror=mirror)
                elif op == "flip_v":
                    need(0, "flip_v")
                    canvas.flip_v()
                elif op == "auto_ink":
                    need(0, "auto_ink")
                    canvas.auto_ink()
                elif op == "selout":
                    if len(a) > 4:
                        raise err("selout wants [top left bottom right], e.g. selout top left")
                    sides = tuple(a) if a else ("top", "left")
                    for s in sides:
                        if s not in ("top", "left", "bottom", "right"):
                            raise err(f"selout side must be top|left|bottom|right, got {s!r}")
                    canvas.selout(sides)
                elif op == "despeckle":
                    need(0, "despeckle")
                    canvas.despeckle()
                elif op == "snapshot":
                    canvas.snapshot(" ".join(a))
                elif op == "undo":
                    need(0, "undo")
                    canvas.undo()
                elif op == "print":
                    if len(a) != 4:
                        raise err("print wants x y w h (prints an editable window)")
                    print(canvas.print_window(*(_int(v, i, "print arg") for v in a)))
                elif op == "validate":
                    if len(a) > 1:
                        raise err("validate wants [max_colors], e.g. validate 16 (omit for size-based budget)")
                    mx = _int(a[0], i, "max") if a else None
                    for m in canvas.validate(mx):
                        print("WARN:", m)
                elif op in ("save_txt", "save_png", "save_view", "save_silhouette"):
                    if len(a) < 1 or len(a) > 2:
                        raise err(f"{op} wants PATH [scale], e.g. {op} out/sprite.png")
                    p = os.path.join(base_dir, a[0]) if not os.path.isabs(a[0]) else a[0]
                    d = os.path.dirname(p)
                    if d:
                        os.makedirs(d, exist_ok=True)
                    if op == "save_silhouette":
                        sc = _int(a[1], i, "scale") if len(a) == 2 else 4
                        canvas.silhouette(p, sc)
                    else:
                        getattr(canvas, op)(p)
                    print(f"wrote {a[0]}")
                else:
                    raise err(f"unknown op {op!r}. Known: size palette ramp rect ellipse "
                              "circle diamond limb hband robe line thick px poly flood dither "
                              "block block_mirror over copy paste flip_h flip_v auto_ink selout "
                              "despeckle snapshot undo print validate save_txt save_png save_view "
                              "save_silhouette")
            except (KeyError, ValueError, IndexError) as e:
                if isinstance(e, DSLError):
                    raise
                raise DSLError(f"line {i}: {e}")
    if canvas is None:
        raise DSLError("empty spec: need at least 'size W H'")
    return canvas


def run_file(path: str) -> object:
    """Run a .pix file (saves relative to its folder). Returns the Canvas."""
    base = os.path.dirname(os.path.abspath(path))
    with open(path, encoding="utf-8") as f:
        return run_dsl(f.read(), base)

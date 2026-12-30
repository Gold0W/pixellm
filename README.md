# pixellm

**Deterministic pixel-art toolkit for any canvas size — built for AI agents and
the people who work with them.** Text is the source of truth, renders are
reproducible, and feedback comes back as structured findings, not prose.

You bring the art judgment. pixellm gives you exact operations, proven
windows, measurement, and an honest verdict.

- One cell = one pixel, integer-only, clipped ops, never anti-aliased
- **No size cap** — any canvas from 1px up (large canvases auto-scale their
  previews and get a 32-color budget)
- Named palette keys with an explicit **ink role** (any palette works)
- Scriptable `Canvas` + a tiny `.pix` DSL
- `issues()` → machine-readable findings: `code`, `severity`, `at`, `data`, `fix`
- `review()` → `keep` / `fix-with-list` / `redo` verdict with exact pixels
- 43 proven windows (faces, hair, armor, weapons), 7 props, `assemble_figure()`
- Animation helpers, 16- and 47-tile terrain generators, GIF/sheet/atlas export

**AI agents: read [AGENTS.md](AGENTS.md)** — the operator manual and how-to
knowledge. This README is for humans.

## Download (paste into cmd / PowerShell / terminal)

### 1. One file — `pixellm.py` (recommended)

Everything in a single Python file: `import pixellm` or run the CLI
(`python pixellm.py --version`).

**Windows cmd:**

```bat
curl.exe -L -o pixellm.py https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py
```

**Windows PowerShell:**

```powershell
Invoke-WebRequest -Uri https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py -OutFile pixellm.py
```

**Linux / macOS / Git Bash:**

```bash
curl -L -o pixellm.py https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py
```

Direct link (open / save as):
<https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py>

Then install the dependencies once and check it:

```bat
pip install pillow numpy scipy
python -c "import pixellm; print(pixellm.__version__)"
```

### 2. Zip archive

```bat
curl.exe -L -o pixellm.zip https://github.com/Gold0W/pixellm/archive/refs/heads/main.zip
tar -xf pixellm.zip
pip install ./pixellm-main
```

Direct link: <https://github.com/Gold0W/pixellm/archive/refs/heads/main.zip>

### 3. git clone

```bat
git clone https://github.com/Gold0W/pixellm.git
pip install ./pixellm
```

### 4. pip straight from GitHub

```bat
pip install git+https://github.com/Gold0W/pixellm.git
```

Requirements: Python 3.10+, `pillow`, `numpy`, `scipy` (scipy only for the
optional light engine). See `requirements.txt`.

## 60-second tour

```python
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, issues

c = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)          # any size >= 1
c.ellipse("s", 11, 3, 10, 10)                         # head mass
c.block(12, 7, HUMAN_32)                              # proven 8x6 face window
c.poly("t", [(10, 14), (22, 14), (21, 23), (11, 23)]) # torso
c.hband("l", 11, 21, 22, 2, sag=1)                    # belt
c.auto_ink()                                          # 1px ink ring, once, at the end

for i in issues(c):                                   # structured findings
    print(i["severity"], i["code"], i.get("at"), i["message"])

c.save_txt("hero.txt")            # source of truth: palette + one char per px
c.save_png("hero_1x.png")         # exact 1x
c.save_view("hero_view.png")      # grid + 1x + zoom + silhouette sheet
```

Look at the 1× first, then the zoom, then the solid silhouette. Re-render and
look every loop.

Or the `.pix` DSL (same engine, line-numbered errors):

```
size 16 16
palette o #201722 ink
palette s #e8b07a skin
rect s 2 2 4 4
block 2 2
> ss
> ss
auto_ink
validate 16
save_txt tiny.txt
save_view out/tiny_view.png
```

## Structured feedback (`issues`)

```python
from pixellm import issues, issue
issues(c)            # -> list[dict], always complete (never truncated)

{
  "code": "isolated_pixel",
  "severity": "warn",          # "error" | "warn" | "note"
  "message": "interior single s at (6, 6) — noise: merge into a neighbour or delete",
  "at": [6, 6],                # optional pixel coords
  "data": {"key": "s", "zone": "interior"},
  "fix": "merge into a neighbouring cluster or delete"
}
```

| severity | meaning |
|---|---|
| `error` | the file cannot be judged: ragged row, undefined key, `_` leak, empty canvas, over budget |
| `warn` | probable defect: interior strays, 1px holes, banding, fragmentation, clutter, proportions |
| `note` | informational: rim-light singles, mirror asymmetry, unused shared-cast keys |

Codes (full registry in `ISSUE_CODES`): `ragged_row`, `underscore_leak`,
`undefined_key`, `over_budget`, `empty_canvas`, `unused_palette`,
`unused_palette_cast`, `isolated_pixel`, `interior_hole`, `flat_h`,
`fragmentation`, `banding`, `mirror_note`, `ink_ratio`, `dark_ratio`,
`saturation`, `mud_band`, `too_narrow`, `too_wide`, plus review-level
`outline_departure`, `off_house`, `drift`.

`check(c)` returns a `Validation` with `.ok`, `.warnings`, `.hints`,
`.fingerprint`, `.issues`, `.counts()`, `.by_code(code)`, `.to_json()`.
`review(c, refs=None, keeps=None, effect=False, house=None)` returns the
six-section verdict (`silhouette`, `palette`, `house_style`, `technical`,
`game_fit`, `verdict`) plus `issues`. `fix(c, aggressive=False, keeps=None,
house=None, dry_run=True)` repairs deterministically in place.

## The `.txt` format

```
# pixellm 1.3.0
o = #201722 ink
s = #e8b07a skin
S = #b0703f skin shadow
# ramps: s>S
---
..ss..
.sSss.
..ss..
```

Palette lines `KEY = #rrggbb [note]`, optional `# ramps: a>b ...` shade map,
`---`, then one char per pixel. `.` is transparent; `_` only exists inside
`block()` input (keep underlying pixel). `load_txt` accepts a UTF-8 BOM, CRLF
and trailing whitespace, and reports ragged rows with the real line number and
expected width. `load_png(path [, palette])` reads exact-color PNGs back
(alpha < 128 → `.`, keys dark→light so darkest is `o`, or exact palette mode).

## Ink is a role, not a key

`Canvas.ink` resolves as: explicit `ink=` argument → `'o'` if present → the
darkest palette color. `auto_ink()`, `selout()`, `despeckle()`, `mud_check()`
and every ink readout use the role, so foreign palettes (keys named by
brightness, no `'o'`) load and draw as-is. Override with `--ink KEY` on the CLI.

## Canvas ops (integer, clipped, no AA)

`px · line · thick_line · rect · ellipse · circle · diamond · poly · limb ·
hband · robe · dither · flood · block · block_mirror · paste_over · flip_h ·
flip_v · copy_region · paste_region · recolor · auto_ink · selout ·
despeckle`, plus `snapshot · undo · clone · diff · bbox · window ·
print_window · rows · fingerprint`.

- `limb(key, x0,y0, x1,y1, w0,w1)` — tapered polygon between two joints
- `hband(key, x0,x1, y, thick, sag=1)` — belt/collar/hem with a dip
- `robe(key, x0,x1, y, hem, folds=2, shade=None, sag=1)` — A-line drape
- `recolor(mapping, palette=None, ramps=None)` — colorway swap, returns a new
  Canvas, keeps value steps, carries `ink`
- `block(x, y, rows)` — `_` keeps, `.` erases; accepts a newline string or a
  list of rows (`as_rows()` normalizes). 4-neighbourhood, same-key is the
  cluster rule everywhere.
- `paste_over(x, y, rows, line="shade", cast=None)` — overlap-aware paste:
  `.` and `_` both stay transparent (the back pixels stay), `line=` paints
  the internal outline on the back form around the mask (`"shade"` = one ramp
  step, `"ink"` = the ink key, `None` = no line), `cast=(dx, dy)` adds the 1px
  contact shadow. Returns `{"painted", "line", "cast"}`.
- `auto_ink()` — once, at the end; `selout(sides)` softens lit-side ink, and
  reverts a recolor that would strand a lone pixel.
- Every raster op clips out-of-bounds coordinates; only contract violations
  raise.

## Layering (overlap / occlusion)

The front form owns the overlap edge: draw back-to-front, the front form's
contour runs through, the back form's outline stops against it.

```python
c.paste_over(16, 12, GUN_ROWS, line="shade", cast=(1, 1))   # gun over the chest
c.paste_over(16, 12, HAND_ROWS, line="ink")                 # fingers over the grip
```

`Layer` + `composite(size, layers, palette, ramps)` build the sprite as a
back-to-front stack where each layer carries its own `line` / `cast` policy;
`overlap_audit(layers, size, palette, ramps)` returns structured findings
(same dict shape as `issues()`) for the two mistakes a render cannot show
you: `layer_hidden` (a layer covered by the layers after it — a hand drawn
before the gun it grips) and `overlap_unseparated` (no line, no cast, too
little value contrast at the boundary).

```python
from pixellm import Layer, composite, overlap_audit, HERO_PALETTE, HERO_RAMPS
torso = "tttttttt\ntttttttt\ntttttttt\ntttttttt"
gun = "mMMMMm\nmMMMMm\ncccccc\ncccccc"
hand = "sss\nsss"
layers = [Layer("torso", torso, x=8, y=11, line=None),
          Layer("gun", gun, x=12, y=10, line="ink", cast=(1, 1)),
          Layer("hand", hand, x=13, y=12, line="ink")]   # hand AFTER the gun
c = composite((24, 24), layers, HERO_PALETTE, HERO_RAMPS)
assert overlap_audit(layers, (24, 24), HERO_PALETTE, HERO_RAMPS) == []
```

DSL: `over X Y [shade|ink|none] [DX DY]` then `>` rows. Technique, the
held-gun layer stack and sources: [docs/layering.md](docs/layering.md).

## Windows, props, recipes

`pixellm.parts` — 43 hand-proven windows, each validator-clean standalone and
composed. `PARTS_INFO` (dims + meaning), `PARTS_KEEPS` (deliberate singles per
window; `window_keeps("GOBLIN_32", ...)`), `PARTS_MOUNT` (where it attaches and
which way it faces).

Faces: `HUMAN_32`, `KID_32`, `ELDER_32`, `WOMAN_32`, `GOBLIN_32`, `HAPPY_32`,
`ANGRY_32`, `SAD_32`, `SURPRISED_32`, `PROFILE_32`, `HOOD_32`, `KNIGHT_48`
(alias `KNIGHT_FACE`). Hair: `HAIR_SHORT_32`, `HAIR_SPIKY_32`, `HAIR_LONG_32`,
`HAIR_PONYTAIL_32`. Armor: `TUNIC_32`, `PLATE_32`, `ROBE_BODICE_32`,
`SHIELD_16`, `HELM_NASAL_32`, `HELM_KETTLE_32`, `GREAVE_32`, `PAULDRON_32`.
Hands: `FIST_32`, `GRIP_32`, `OPEN_32`, `FIST_24`, `GRIP_24`, `HAND_16`,
`FOOT_16`. Weapons: `AXE_16`, `SWORD_16`, `SPEAR_16`, `BOW_16`, `HAMMER_16`,
`DAGGER_16`, `STAFF_16`, `GEM_16`. Trims: `TRIM_BAND`, `TRIM_ARC`, `RIVETS_M`.
Misc: `ELF_EARS`, `BOOTS_32`.

`pixellm.props` — scenery: `ROCK_8`, `BUSH_10`, `FLOWER_6`, `TREE_16`,
`CHEST_12`, `BARREL_10`, `TORCH_10`.

`assemble_figure(**slots)` composes a character from proven windows at proven
20×32 offsets in paste order: `shield → hair → face → torso → helm →
pauldron → greave → boots` (override any slot with a window name, literal
rows, or `None`; `FIGURE_SLOTS` / `FIGURE_ORDER` / `FIGURE_KEEPS` are data).

```python
from pixellm import assemble_figure, check, FIGURE_KEEPS
knight = assemble_figure(helm="HELM_NASAL_32", torso="PLATE_32",
                         pauldron="PAULDRON_32", greave="GREAVE_32",
                         boots="BOOTS_32", shield="SHIELD_16")
assert check(knight, keeps=FIGURE_KEEPS).ok
```

## Animation (`pixellm.anim`)

Frames are Canvases — redrawn poses, not slid parts.

`idle_bob`, `shifted`, `walk_cycle`, `blink`, `smear`, `hurt_flash`,
`take_hit`, `arc_trail`, `lagged`, `flip_figure`, `projectile`, `burst`,
`mote_field`, `ground_shadow`, `flash_slab`, `clone`.

`registration(frames)` scores ground/pivot drift; `motion_report(frames,
tips=None)` gives diffs, holds, loop seam, spacing, easing, anticipation.
`TIMINGS` presets: `idle`, `walk`, `blink`, `attack`, `heavy`, `hurt`, `cast`.
`save_gif(frames, path, scale=4, durations=..., tags=...)` writes a
transparent GIF plus a JSON atlas sidecar; `save_sheet`, `save_onion(markers=)`.

## Tiles (`pixellm.tiles`)

- `mask_at`, `blob_to_masks`, `mask47`, `blob_to_masks47` — the honest 47-blob
  index (gated corners; `_BLOB47_KEYS` is the canonical order)
- `grass_set`, `grass47_set`, `stone_set`, `stone47_set` — 16- and 47-tile
  terrain sets
- `assemble`, `assemble47`, `place`, `scene_palette_check`, `seam_test`

## Palette & style (`pixellm.style`)

`HERO_PALETTE` + `HERO_RAMPS` (hand-tuned), `PICO8`, `SWEETIE16`, `ENDESGA16`
and their derived ramps (`derive_ramps`, `HOUSE_RAMPS`, `house_palette`).
`ramp(hex, steps)` builds a hue-shifted ramp; `budget_for_size(w, h)` is the
color budget (≤16px: 12, ≤32px: 16, ≤64px: 24, larger: 32); `load_hex` /
`load_gpl` read Lospec/GIMP palettes. `HERO_TO_ENDESGA` / `ENDESGA_TO_HERO`
are measured remap tables for `remap_window(rows, mapping)`.

## Export (`pixellm.export`)

`save_txt`, `load_txt`, `load_png`, `save_png`, `save_view`, `save_sheet`,
`save_gif`, `save_onion`, `save_silhouette`, `critique_sheet`,
`paste_into_scene`, `sprite_text_with_ruler`.

## CLI

| command | does |
|---|---|
| `pixellm render spec` | run `.pix` or render `.txt` → 1x + view |
| `pixellm check spec [--json] [--keeps K..] [--keeps-file F] [--effect] [--house H] [--ink K] [--max N]` | validate; JSON includes structured `issues`; exit 0 ok / 1 errors |
| `pixellm review spec\|dir [--json] [--sheet out.png] ...` | verdict + fix list; exit 0 keep / 1 fix / 2 redo |
| `pixellm fix spec [--out\|--in-place] [--aggressive] [--dry-run] [--json]` | safe auto-repairs |
| `pixellm text img [--out file.txt]` | PNG → sprite text (rulered) |
| `pixellm gif frames... --out a.gif [--duration ..] [--tags ..] [--bg none]` | GIF + atlas JSON |
| `pixellm sheet specs... --out s.png [--padding N]` | critique/packed sheet |
| `pixellm new NAME [--size W H] [--palette hero\|pico\|sweetie\|endesga]` | sprite scaffold |
| `pixellm new-anim NAME --frames ... [--timings preset]` | animation scaffold |
| `pixellm watch spec [--exec]` | re-render on save |
| `pixellm capabilities` | JSON feature map: commands, windows, houses, issue codes, errors |
| `pixellm --version` | version |

When using the single file, run it as `python pixellm.py <command> ...`
(identical CLI).

## Errors

Everything deliberate raises a subclass of `PixellmError` (also the matching
builtin, so old `except ValueError` / `KeyError` code still works):

```
PixellmError
├── SpecError (ValueError) → PaletteError, GridError, SizeError,
│                            UnknownHouseError, DSLError
├── UnknownKeyError (KeyError)
├── UnknownWindowError (KeyError)
└── HistoryError (IndexError)
```

## What's in this repo

```
pixellm.py       single-file build — the whole library in one downloadable file
pixellm/         the package (same API; `pip install .` works from a clone)
AGENTS.md        AI-agent manual + how-to recipes
README.md        this file
LICENSE          MIT
pyproject.toml   packaging metadata (pip install)
requirements.txt pillow numpy scipy
tools/           build_single_file.py — regenerates pixellm.py from pixellm/
```

## Performance (v1.2.0)

Hot paths were rewritten around per-row bitmasks (one int per row per key)
and span-based rasterizers: `Canvas` drawing ops, `auto_ink`, `selout`,
`clone`, `check` / `issues` / `review` / `fix`, `load_txt` and the tile
generators are several times faster than 1.1 with **bit-identical output**
(verified by old-vs-new fuzzing and the 167-test suite). Large canvases
benefit most: a 256×256 sprite builds ~28× faster, `check` on it ~10×,
`clone` ~70×, `auto_ink` ~29×; small 32px sprites are ~3–4× faster end to end.

## Limits

- Any canvas size from 1px up — no upper cap. One pixel size per scene,
  integer scales only, no partial alpha.
- Not a new language: the DSL lives inside Python.

## License

MIT — see [LICENSE](LICENSE).

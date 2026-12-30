# pixellm

**Deterministic pixel-art toolkit for 8–64px sprites, built for AI agents and
the people who work with them.** Text is the source of truth, renders are
reproducible, and feedback comes back as structured findings — not prose.

You bring the art judgment (you already know pixel art: clusters, silhouettes,
one light, hue-shifted ramps). pixellm gives you exact operations, proven
windows, measurement, and an honest verdict.

- One cell = one pixel, integer-only, clipped ops, never anti-aliased
- Named palette keys with an explicit **ink role** (any palette works)
- Scriptable `Canvas` + a tiny `.pix` DSL
- `issues()` → machine-readable findings: `code`, `severity`, `at`, `data`, `fix`
- `review()` → `keep` / `fix-with-list` / `redo` verdict with exact pixels
- 43 proven windows (faces, hair, armor, weapons), 7 props, `assemble_figure()`
- Animation helpers, 16- and 47-tile terrain generators, GIF/sheet/atlas export
- 161 stdlib `unittest` tests, checked against goldens and a CC0 external corpus

**AI agents: read [AGENTS.md](AGENTS.md) instead of this file.** It is the
short operator manual.

## Install

```powershell
pip install .            # or: pip install -e .
python -m unittest discover -s tests   # 161 tests, ~15 s
python -m pixellm --version
```

Python 3.10+, `pillow`, `numpy`, `scipy` (only the light engine uses scipy).

## 60-second tour

```python
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, issues

c = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)
c.ellipse("s", 11, 3, 10, 10)                         # head mass
c.block(12, 7, HUMAN_32)                              # proven 8x6 face window
c.poly("t", [(10, 14), (22, 14), (21, 23), (11, 23)]) # torso
c.hband("l", 11, 21, 22, 2, sag=1)                    # belt
c.auto_ink()                                          # 1px ink ring, once, at the end

for i in issues(c):                                   # structured findings
    print(i["severity"], i["code"], i.get("at"), i["message"])

c.save_txt("hero.txt")            # source of truth: palette + one char per px
c.save_png("hero_1x.png")         # exact 1x
c.save_view("hero_view.png")      # grid + 1x + 4x inspection sheet
```

Look at the 1× first, then 4×, then the solid silhouette. Re-render and look
every loop.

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
`complete=True` makes the warning *string* list every stray; the structured
`issues` list is always complete. Hints are deduplicated.

`review(c, refs=None, keeps=None, effect=False, house=None)` returns the
six-section verdict (`silhouette`, `palette`, `house_style`, `technical`,
`game_fit`, `verdict`) plus `issues`. `verdict` is `keep`, `fix` (with
`fix_list` naming exact pixels), or `redo` (hard breaks only).
`review_folder(dir)` does the same for a frames folder with registration,
motion and `timings.json` checks.

`fix(c, aggressive=False, keeps=None, house=None, dry_run=True)` repairs
deterministically in place: despeckle, fill 1px interior holes, optionally
absorb strays (never touches `keeps` or ink); returns a report.

## The `.txt` format

```
# pixellm 1.0.0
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
darkest palette color. `auto_ink()`, `selout()`, `despeckle()`,
`mud_check()` and every ink readout use the role, so foreign palettes
(keys named by brightness, no `'o'`) load and draw as-is. Override with
`--ink KEY` on the CLI.

## `.pix` DSL (same engine, fewer tokens)

```
size 32 32
palette o #201722 ink
palette s #e8b07a skin
ramp s S
rect s 10 12 12 10
limb s 10 14 8 22 3 2
hband l 11 21 22 2 1
block 12 7
> sddssdds
> ssoSSoss
auto_ink
selout top left
validate 16
save_txt hero.txt
save_view out/hero_view.png
```

Ops: `size palette ramp rect ellipse circle diamond limb hband robe line
thick px poly flood dither block block_mirror copy paste flip_h flip_v
auto_ink selout despeckle snapshot undo print validate save_txt save_png
save_view save_silhouette`. Errors carry line numbers (`DSLError`, a
`SpecError`). `copy NAME x y w h` / `paste NAME x y [mirror]` reuse regions;
`print x y w h` dumps a rulered window for copy-edit-paste.

## Canvas ops (integer, clipped, no AA)

`px · line · thick_line · rect · ellipse · circle · diamond · poly · limb ·
hband · robe · dither · flood · block · block_mirror · flip_h · flip_v ·
copy_region · paste_region · recolor · auto_ink · selout · despeckle`, plus
`snapshot · undo · clone · diff · bbox · window · print_window · rows ·
fingerprint`.

- `limb(key, x0,y0, x1,y1, w0,w1)` — tapered polygon between two joints
- `hband(key, x0,x1, y, thick, sag=1)` — belt/collar/hem with a dip
- `robe(key, x0,x1, y, hem, folds=2, shade=None, sag=1)` — A-line drape
- `recolor(mapping, palette=None, ramps=None)` — colorway swap, returns a new
  Canvas, keeps value steps, carries `ink`
- `block(x, y, rows)` — `_` keeps, `.` erases; accepts a newline string or a
  list of rows (`as_rows()` normalizes). 4-neighbourhood, same-key is the
  cluster rule everywhere.
- `auto_ink()` — once, at the end; `selout(sides)` softens lit-side ink, and
  reverts a recolor that would strand a lone pixel.
- Every raster op clips out-of-bounds coordinates; only contract violations
  raise.

## Windows, props, recipes

`pixellm.parts` — 43 hand-proven windows, each validator-clean standalone and
composed. `PARTS_INFO` (dims + meaning), `PARTS_KEEPS` (deliberate singles per
window; `window_keeps("GOBLIN_32", ...)`), `PARTS_MOUNT` (where it attaches and
which way it faces).

Faces: `HUMAN_32` (in `faces`), `KID_32`, `ELDER_32`, `WOMAN_32`, `GOBLIN_32`,
`HAPPY_32`, `ANGRY_32`, `SAD_32`, `SURPRISED_32`, `PROFILE_32`, `HOOD_32`,
`KNIGHT_48` (alias `KNIGHT_FACE`). Hair: `HAIR_SHORT_32`, `HAIR_SPIKY_32`,
`HAIR_LONG_32`, `HAIR_PONYTAIL_32`. Armor: `TUNIC_32`, `PLATE_32`,
`ROBE_BODICE_32`, `SHIELD_16`, `HELM_NASAL_32`, `HELM_KETTLE_32`,
`GREAVE_32`, `PAULDRON_32`. Hands: `FIST_32`, `GRIP_32`, `OPEN_32`, `FIST_24`,
`GRIP_24`, `HAND_16`, `FOOT_16`. Weapons: `AXE_16`, `SWORD_16`, `SPEAR_16`,
`BOW_16`, `HAMMER_16`, `DAGGER_16`, `STAFF_16`, `GEM_16`. Trims: `TRIM_BAND`,
`TRIM_ARC`, `RIVETS_M`. Misc: `ELF_EARS`, `BOOTS_32`.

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
`save_gif` and `save_sheet` always emit the Aseprite-style atlas JSON (rects,
durations, `frameTags`, `meta`) validated against `atlas.schema.json`.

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
color budget (≤16px: 12, ≤32px: 16, else 24); `load_hex` / `load_gpl` read
Lospec/GIMP palettes. `HERO_TO_ENDESGA` / `ENDESGA_TO_HERO` are measured
remap tables for `remap_window(rows, mapping)`.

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
| `pixellm fix spec [--out|--in-place] [--aggressive] [--dry-run] [--json]` | safe auto-repairs |
| `pixellm text img [--out file.txt]` | PNG → sprite text (rulered) |
| `pixellm gif frames... --out a.gif [--duration ..] [--tags ..] [--bg none]` | GIF + atlas JSON |
| `pixellm sheet specs... --out s.png [--padding N]` | critique/packed sheet |
| `pixellm new NAME [--size W H] [--palette hero\|pico\|sweetie\|endesga]` | sprite scaffold |
| `pixellm new-anim NAME --frames ... [--timings preset]` | animation scaffold |
| `pixellm watch spec [--exec]` | re-render on save |
| `pixellm capabilities` | JSON feature map: commands, windows, houses, issue codes, errors |
| `pixellm --version` | version |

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

## Example scripts (`examples/`)

| file | shows |
|---|---|
| `quickstart.py` | the v1.0 loop: build → `issues()` → fix the flagged pixel → `review()` → export |
| `hero32.py` | 32×32 hero (grid route) |
| `hero48.py` | 48×48 knight (hand/window route) |
| `npc48.py` | 32×48 construct route (`light.py` Figure engine) |
| `goblin32.py`, `slime16.py`, `picoslime16.py` | enemies, house palette proof |
| `potion16.py` + `potion16.pix` | 16px grid route, Python + DSL |
| `gem16.py` | 16px gem (ramp + selout) |
| `mage32.py` | 4-frame cast golden (blesses `TIMINGS["cast"]`) |
| `attack32.py` | 4-frame slash golden (blesses `TIMINGS["attack"]`) |
| `walk32.py`, `take_hit_demo.py`, `cloth_lag.py` | walk cycle, hit flash, lagged tail |
| `hairstyles.py`, `armory.py`, `parts_gallery.py`, `props_gallery.py` | window proofs + galleries |
| `meadow.py`, `meadow47.py`, `courtyard47.py` | tile scene assembly |
| `coverage_audit.py`, `corpus_audit.py` | window audit, external corpus calibration |

Run any with `python examples/<name>.py` from the repo root.

## Repo layout

```
pixellm/      the package (canvas, validate, review, fix, export, dsl, anim, tiles,
              parts, props, recipes, faces, style, light, errors, __main__)
tests/        161 unittest tests (stdlib only)
examples/     runnable proofs
sprites/      golden outputs (txt + png + gif + json)
corpus/       CC0 external sprites for calibration (see corpus/SOURCES.md)
brute_v2/     PICO-8 brute animation fixture
AGENTS.md     operator manual for AI agents
RESEARCH.md   why the thresholds are what they are (calibration log)
CHANGELOG.md  release notes
WISHLIST.md   remaining pixellm-specific gaps
```

## Corpus

`corpus/` holds 132 CC0 16×16 tiles (Kenney Tiny Dungeon) and 3 CC0 sheets.
`examples/corpus_audit.py` loads them with `load_png`, runs `check` + `review`,
and prints a calibration rollup: 132 sprites, 0 redo, every tile inside the
16px budget, 26 keep / 106 fix (remaining notes are deliberate 1px details and
dark fills).

## Limits

- 8–64px per canvas. 64×64 is the text ceiling; bigger needs a concept + crop.
- One pixel size per scene, integer scales only, no partial alpha.
- Not a new language: the DSL lives inside Python.

## License

MIT — see [LICENSE](LICENSE).

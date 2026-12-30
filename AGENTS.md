# AGENTS.md — using pixellm as an AI agent

You already know pixel art. Do **not** look to this repo for art theory —
clusters, silhouettes, one light, hue-shifted ramps, readability: that is
yours. This file only covers what pixellm is and how to drive it.

pixellm is a Python toolkit that turns **code into exact pixel grids**:

- deterministic drawing ops (integer, clipped, never anti-aliased)
- **any canvas size** (1px and up — no upper cap; big canvases get a 32-color budget and auto-scaled views)
- a named-palette text format (`.txt`) that is the source of truth
- proven windows you can paste instead of redrawing (faces, hair, armor, weapons)
- measurement + structured findings (`issues()`), and a verdict (`review()`)
- animation, tiles, GIF/sheet/atlas export

One file is enough to start:
`curl.exe -L -o pixellm.py https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py`
then `import pixellm` (needs `pip install pillow numpy scipy`). Same API as the package.

## Setup check

```python
import pixellm
print(pixellm.__version__)            # 1.3.0
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
```

```powershell
python -m pixellm capabilities   # JSON: commands, windows, houses, issue codes, errors
python -m pixellm --help
```

## The loop (repeat until `review()` says keep)

1. Build the sprite in code (`Canvas` ops or the `.pix` DSL).
2. `c.save_view("out/x_view.png")` and **look at it** — 1× first, then 4×,
   then the solid silhouette. Re-render after every meaningful change.
3. `issues(c)` → read the structured findings; fix `error` first, then `warn`
   that is a real defect. `note` entries are often intentional.
4. `review(c)` → `keep` / `fix` (with an exact `fix_list`) / `redo`.
5. Export: `save_txt` (source of truth) + `save_png` / `save_view`.

## Canvas in 20 lines

```python
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, issues

c = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)   # any size >= 1 (no upper cap)
c.ellipse("s", 11, 3, 10, 10)                   # x, y, w, h  (fill by default)
c.rect("c", 12, 23, 4, 6, fill=False)           # outline-only when fill=False
c.limb("c", 13, 23, 12, 28, 4, 3)               # tapered quad between joints
c.hband("l", 11, 21, 22, 2, sag=1)              # belt/hem with a dip
c.poly("t", [(10, 14), (22, 14), (21, 23), (11, 23)])
c.block(12, 7, HUMAN_32)                        # paste a proven window
c.px("w", 14, 22)                               # single pixel
c.dither("t", "T", 11, 16, 8, 6, "checker")     # checker | bayer
c.auto_ink()                                    # ONCE at the end (silhouette only)
c.selout(("top", "left"))                       # optional: soften lit-side ink
c.recolor({"t": "u"}, palette={"u": "#4a7bd1"}, ramps={"u": "U"})  # new Canvas
```

Ops: `px line thick_line rect ellipse circle diamond poly limb hband robe
dither flood block block_mirror paste_over flip_h flip_v copy_region
paste_region recolor auto_ink selout despeckle`, plus `snapshot undo clone
diff bbox window print_window rows fingerprint`. `block()` accepts a newline
string or a list of rows; `_` keeps the pixel underneath, `.` erases.
`paste_over()` is the overlap-aware paste (`.` and `_` both stay transparent,
plus `line=` and `cast=`). Every op clips out-of-bounds coordinates instead
of raising.

## Layering (overlap / occlusion)

Pixels on top of pixels: **the front form owns the overlap edge**. Draw
back-to-front; the front form's contour runs through, the back form's outline
stops against it.

- **Order is the z-order**: later draw calls overwrite earlier ones. Far arm →
  legs → torso → head → near sleeve → held object → gripping hand (fingers
  over the grip).
- **Split straddling forms**: if a form is in front in one place and behind
  in another, draw it as two pieces (gun grip behind the fingers, slide in
  front of the chest).
- **Separate the edge**: `line="shade"` for small overlaps (arm over torso,
  hand over grip); `line="ink"` for a major occlusion (gun over chest);
  `line=None` for one continuous form. `cast=(dx, dy)` adds the 1px contact
  shadow on the back form.
- **Cut hidden pixels**: the back form stops at the front mask — no back
  outline running through the front form.
- **Never a tangent**: overlap clearly or leave a 1–2px gap (kissing outlines
  read as one shape).
- **Keep the prop out of the torso silhouette**: a weapon held tight to the
  chest vanishes in the black-fill test.
- **Don't over-ink**: ink for the silhouette + major occlusions, shade rings
  for small overlaps (`ink_ratio` warns above 0.35).

```python
# paste_over: overlap-aware paste ('.' and '_' are transparent - the back stays)
c.paste_over(16, 12, GUN_ROWS, line="shade", cast=(1, 1))   # gun over the chest
c.paste_over(16, 12, HAND_ROWS, line="ink")                 # fingers over the grip

# layer stack: back-to-front, each layer carries its edge policy
from pixellm import Layer, composite, overlap_audit, HERO_PALETTE, HERO_RAMPS

torso = "tttttttt\ntttttttt\ntttttttt\ntttttttt"   # 8x4 back form
gun = "mMMMMm\nmMMMMm\ncccccc\ncccccc"             # 6x4 front form
hand = "sss\nsss"                                  # 3x2 fingers, drawn AFTER the gun
layers = [
    Layer("torso", torso, x=8, y=11, line=None),
    Layer("gun", gun, x=12, y=10, line="ink", cast=(1, 1)),
    Layer("hand", hand, x=13, y=12, line="ink"),
]
c = composite((24, 24), layers, HERO_PALETTE, HERO_RAMPS)
assert overlap_audit(layers, (24, 24), HERO_PALETTE, HERO_RAMPS) == []
```

`overlap_audit(layers, size, palette, ramps)` returns structured findings
(same dict shape as `issues()`): `layer_hidden` (a layer is completely
covered by the layers after it — hand drawn BEFORE the gun) and
`overlap_unseparated` (no line, no cast, too little value contrast at the
boundary).

DSL: `over X Y [shade|ink|none] [DX DY]` then `>` rows (like `block`).

Held-gun stack (side view): far arm → legs → torso → head → near sleeve →
**gun** (slide over the chest) → **hand** (fingers over the grip; 1px of grip
shows beyond the fist). Two-handed: the support hand sits above the shooting
hand. Rifle: stock tucked into the near shoulder, far hand under the barrel.
Full technique + sources: `docs/layering.md`.

## Feedback: `issues()` is the API

```python
from pixellm import issues, check, review, fix

for i in issues(c):           # list[dict], ALWAYS complete (never truncated)
    # {"code", "severity", "message", "at"?: [x, y], "data"?: {...}, "fix"?: str}
    print(i["severity"], i["code"], i.get("at"), i["message"])
```

- `severity`: **error** = file unusable (ragged, undefined key, `_` leak, empty,
  over budget) · **warn** = probable defect · **note** = informational (rim
  singles, mirror asymmetry, unused shared-cast keys).
- The most common codes: `isolated_pixel` (warn interior / note rim),
  `interior_hole`, `banding`, `fragmentation`, `flat_h`, `ink_ratio`,
  `dark_ratio`, `saturation`, `too_narrow`, `too_wide`, `over_budget`,
  `unused_palette`, `mirror_note`. Full registry: `pixellm.ISSUE_CODES`.
- `check(c, keeps=("w","R"), effect=False, house=None, complete=False)` returns
  a `Validation`: `.ok .warnings .hints .fingerprint .issues .counts()
  .by_code(code) .to_json()`.
  - `keeps=`: keys whose singles are deliberate (eyes, glints, runes, embers,
    buttons). `window_keeps("GOBLIN_32")` gives a window's keep set.
  - `effect=True`: smear/impact/burst/slab frames — skips isolated/fragmentation/
    ink/saturation.
  - `house=`: grade against a house palette (`hero` `pico` `sweetie` `endesga`
    or a dict); shared-cast unused keys become notes instead of warnings.
- `review(c, refs=None, keeps=None, effect=False, house=None)` → dict with
  `verdict.verdict` (`keep` | `fix` | `redo`), `verdict.fix_list`,
  `sections` (silhouette, palette, house_style, technical, game_fit, verdict),
  and `issues`. `review_folder(path)` for a frames folder (registration +
  motion + `timings.json`).
- `fix(c, aggressive=False, keeps=None, house=None, dry_run=True)` repairs in
  place (despeckle, fill 1px holes, absorb strays); returns a report. Default
  `dry_run=True` changes nothing.

`review()`'s `redo` is only for hard breaks. Everything else is `fix` with a
pixel-level list, or `keep`.

## Palette and ink

- Palette: `{key: "#rrggbb"}` — single-char keys, `.` reserved. Budget by size:
  `budget_for_size(w, h)` → ≤16px: 12, ≤32px: 16, else 24 (`o` counts).
- `o` ink is the convention but not required: `canvas.ink` = explicit `ink=` >
  `'o'` > darkest color. `auto_ink()`/`selout()`/checks all use the role.
- `HERO_PALETTE` + `HERO_RAMPS` (the house), `PICO8`, `SWEETIE16`, `ENDESGA16`
  (+ `*_RAMPS`, `HOUSE_RAMPS`, `house_palette(name)`), `ramp(hex, steps)` for
  hue-shifted ramps, `load_hex` / `load_gpl` for Lospec/GIMP files.
- `HERO_TO_ENDESGA` / `ENDESGA_TO_HERO` are measured remap tables for
  `remap_window(rows, mapping)`; no universal table exists (measure + eyeball).

## Formats

`NAME.txt` — palette lines, optional `# ramps: a>b`, `---`, one char per pixel:

```
# pixellm 1.3.0
o = #201722 ink
s = #e8b07a skin
# ramps: s>S
---
..ss..
.sSss.
```

`load_txt(path)` tolerates BOM/CRLF/trailing spaces; errors name the real line.
`load_png(path, palette=None)` reads exact-color PNGs (alpha < 128 → `.`,
dark→light keys, no quantization; 36-color cap). `save_txt` writes the version
header; `save_png` / `save_view` / `save_sheet` / `save_gif` / `save_onion` /
`save_silhouette` export. `save_gif` and `save_sheet` always write a JSON atlas
sidecar (rects, durations, `frameTags`, `meta`).

`.pix` DSL — same engine, line-numbered errors, ~40% fewer tokens:

```
size 32 16
palette o #201722 ink
palette s #e8b07a skin
ramp s S
rect s 2 2 8 8
block 4 4
> ss
> ss
auto_ink
selout top left
validate 16
save_txt out/x.txt
save_view out/x_view.png
```

Ops: `size palette ramp rect ellipse circle diamond limb hband robe line thick
px poly flood dither block block_mirror over copy paste flip_h flip_v auto_ink
selout despeckle snapshot undo print validate save_txt save_png save_view
save_silhouette`. Run: `python -m pixellm render spec.pix` or
`run_file("spec.pix")` / `run_dsl(text)` in Python.

## Windows, props, recipes (import, don't redraw)

```python
from pixellm import (HUMAN_32, KID_32, ELDER_32, WOMAN_32, GOBLIN_32,
                     HAPPY_32, ANGRY_32, SAD_32, SURPRISED_32, PROFILE_32,
                     HOOD_32, KNIGHT_48, HAIR_SHORT_32, HAIR_SPIKY_32,
                     HAIR_LONG_32, HAIR_PONYTAIL_32, TUNIC_32, PLATE_32,
                     ROBE_BODICE_32, SHIELD_16, HELM_NASAL_32, HELM_KETTLE_32,
                     GREAVE_32, PAULDRON_32, ELF_EARS, BOOTS_32, FIST_32,
                     GRIP_32, OPEN_32, FIST_24, GRIP_24, HAND_16, FOOT_16,
                     AXE_16, SWORD_16, SPEAR_16, BOW_16, HAMMER_16, DAGGER_16,
                     STAFF_16, GEM_16, TRIM_BAND, TRIM_ARC, RIVETS_M)
from pixellm.props import ROCK_8, BUSH_10, FLOWER_6, TREE_16, CHEST_12, BARREL_10, TORCH_10
from pixellm import PARTS_INFO, PARTS_MOUNT, PARTS_KEEPS, window_keeps
```

- `PARTS_INFO[name] = (w, h, description)`; `PARTS_MOUNT[name]` = where it
  attaches + facing + paste order; `window_keeps(name)` = keep keys for
  `check`/`review`.
- Paste order matters: hair BEFORE face (fringe `_` gaps keep the face); helm
  AFTER face (nasal covers the nose bridge); shield first, torso, then
  pauldrons.
- `assemble_figure(helm="HELM_NASAL_32", torso="PLATE_32", shield="SHIELD_16",
  hair="HAIR_SPIKY_32", ...)` composes a full 20×32 character at proven
  offsets. Slots: `shield hair face torso helm pauldron greave boots`.
  `FIGURE_KEEPS` is the matching keep set. Bare `assemble_figure()` is a
  clean civilian.

## Animation

```python
from pixellm import anim
frames = anim.idle_bob(base, amp=1)          # 2 frames
anim.save_gif(frames, "out/idle.gif", scale=4, durations=anim.TIMINGS["idle"])
anim.registration(frames)                     # ground/pivot drift scores
anim.motion_report(frames, tips=[...])        # diffs, holds, seam, easing
```

Helpers: `walk_cycle(contact, passing)`, `blink`, `smear(base, dx, dy)`,
`hurt_flash`, `take_hit`, `arc_trail`, `lagged`, `flip_figure`, `projectile`,
`burst`, `mote_field`, `ground_shadow`, `flash_slab`. `TIMINGS` presets:
`idle walk blink attack heavy hurt cast`. Frames are redrawn poses, not slid
parts; after mirroring, repaint light/shade bands. Folder review reads
`timings.json` (`{"preset": "attack"}` or `{"durations": [...]}`).

## Tiles

`mask_at`, `blob_to_masks`, `mask47`, `blob_to_masks47` (47-blob autotile
index), `grass_set` / `grass47_set`, `stone_set` / `stone47_set` (catalog of
pre-made sets), `assemble` / `assemble47` (composite a char map to an image),
`place`, `scene_palette_check`, `seam_test(map_rows)`.

## CLI quick table

```
pixellm render spec.pix                 # run DSL (writes what it says)
pixellm render hero.txt out/            # txt -> out/hero_1x.png + hero_view.png
pixellm check hero.txt [--json] [--keeps R y] [--keeps-file f] [--effect] [--house endesga] [--ink K]
pixellm review hero.txt [--json] [--sheet s.png]     # exit 0 keep / 1 fix / 2 redo
pixellm review frames/ [--json]
pixellm fix hero.txt --out fixed.txt [--aggressive] [--dry-run]
pixellm text pic.png --out pic.txt
pixellm gif a.txt b.txt --out idle.gif --duration 220 180 --tags contact passing
pixellm sheet ours.txt ref.txt --out compare.png [--padding 2]
pixellm new NAME --size 24 32 --palette hero
pixellm new-anim NAME --frames gather channel release --timings cast
pixellm watch spec.pix
pixellm capabilities
```

## Errors

Catch `PixellmError` (every deliberate error). Subclasses also inherit the
matching builtin (`ValueError` / `KeyError` / `IndexError`):

`SpecError` → `PaletteError`, `GridError`, `SizeError`, `UnknownHouseError`,
`DSLError`; `UnknownKeyError`; `UnknownWindowError`; `HistoryError`.

## Rules that are product constraints, not art advice

- Any canvas size from 1 px up — no upper cap. One cell per pixel. Fully
  opaque or transparent — no AA, no partial alpha, no resampling (integer
  nearest scales only).
- Every pixel is a palette key. Budget by size (`budget_for_size`: ≤16px 12,
  ≤32px 16, ≤64px 24, larger 32).
- `snapshot()` before risky edits; `undo()` restores. `clone()` deep-copies.
- Don't invent numbers the library already measures: call `issues()`,
  `review()`, `fingerprint`, `motion_report()`.

## Complete recipes (build → check → export)

### A character sprite

```python
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, HAIR_SPIKY_32,
                     TUNIC_32, GREAVE_32, BOOTS_32, issues, review, check)

c = Canvas(20, 32, HERO_PALETTE, HERO_RAMPS)
c.block(4, 0, HAIR_SPIKY_32)        # hair BEFORE face (fringe '_' keeps the face)
c.block(6, 5, HUMAN_32)             # 8x6 proven face
c.block(4, 12, TUNIC_32)            # 12x9 torso + belt seat
c.block(4, 21, GREAVE_32)           # shin plates
c.block(4, 27, BOOTS_32)            # boots
c.auto_ink()                        # once, at the end
for i in issues(c): print(i["severity"], i["code"], i.get("at"))
rep = review(c, keeps=("w",))
print(rep["verdict"]["verdict"], rep["verdict"]["fix_list"])
c.save_txt("hero.txt"); c.save_view("hero_view.png")   # look at 1x first!
```

Or one call: `assemble_figure(hair="HAIR_SPIKY_32", torso="TUNIC_32", ...)`
(slots: `shield hair face torso helm pauldron greave boots`; review with
`keeps=FIGURE_KEEPS`). For a **large** canvas (e.g. 256×256) just pass bigger
numbers to `Canvas(...)` — there is no size cap; `save_view` auto-scales.

### An animation

```python
from pixellm import load_txt, anim
base = load_txt("hero.txt")
frames = anim.idle_bob(base, amp=1)            # 2 frames
anim.save_gif(frames, "idle.gif", scale=4, durations=anim.TIMINGS["idle"])
print(anim.registration(frames))               # ground/pivot drift scores
print(anim.motion_report(frames))              # diffs / holds / loop seam
```

Redraw poses (don't slide parts): `walk_cycle(contact, passing)`, `smear`,
`hurt_flash`, `take_hit`, `arc_trail`, `lagged`, `burst`, `projectile`.
Action beats: `TIMINGS` = `idle walk blink attack heavy hurt cast`.
Folder review: `review_folder("frames/")` reads `timings.json`
(`{"preset": "attack"}` or `{"durations": [...]}`).

### A tile scene

```python
from pixellm import HERO_PALETTE, grass47_set, assemble47, place, load_txt
tiles = grass47_set(HERO_PALETTE)              # 47-blob autotile set
scene, used = assemble47(["gggggg", "gggggg", "gggggg"], {"g": tiles})
place(scene, load_txt("hero.txt"), 32, 16)     # drop the sprite in
scene.save("scene.png")                        # PIL image (1x, NEAREST)
```

`stone47_set` for cut stone, `grass_set`/`stone_set` for the 16-tile sets,
`seam_test(map_rows)` to flag straight runs / holes / 1-wide corridors.

# RESEARCH — what the pixel-art world taught pixellm

Date: 2026-12-05. Method: primary sources first (artist tutorials, tool docs,
Lospec palette pages, GitHub repos), three parallel research tracks plus direct
reads. Every rule below names its source. Measured against our three golden
sprites (`hero32`, `potion16`, `npc48`) before becoming a validator rule —
anything that false-positives on goldens stays a manual (eyeball) rule, not code.

## 1. Clusters are the unit of pixel art

- A **cluster** is a contiguous group of same-color pixels. Clean sprites are a
  small number of deliberately shaped clusters, not scattered noise.
  Source: the-pixel.art, "Pixel Art Banding, Clusters and Orphan Pixels" —
  https://the-pixel.art/articles/pixel-art-clump-orphan-pixels-banding
  (exact slug per fetch: `pixel-art-clusters-orphan-pixels-banding`).
- An **orphan pixel** (lone 1px cluster) reads as dirt. Fix: **absorb** it into
  an adjacent cluster or **delete** it. Honest exceptions: 1px sparkle,
  particle, catchlight, blade tip — isolation is the point there.
- A cluster 1px wide over a long run is barely a cluster (a "wire, not a mass").
- What we did: our `isolated pixels` check already implements absorb-or-delete
  (plus `despeckle()`), and we kept the eye/glint keep-list. Added cluster
  counts to the fingerprint and a fragmentation tripwire (>10 fragments of one
  color = scattered; goldens peak at 7). Wires are *not* auto-warned: our golden
  hero's face grammar is two deliberate 8px-wide 1px-tall bands (skin gap row +
  socket band) — proof that 1px bands can be correct.

## 2. Banding: the diagonal seam

- **Banding** = two clusters hugging along a shared diagonal, forming one long
  unbroken seam that flattens the form (a "fat pixel" stripe that reads as an
  outline nobody drew). Different from dithering (deliberate pattern) and from
  AA (deliberate softening) — never AA a seam to hide it, fix the band.
  Source: same the-pixel.art article.
- Fixes, in order: **interlock** the edges (zipper-like toothed boundary),
  **compress** the transition into a thin strip, **break the repeating angle**.
- The related horizontal form: shading tones in equal-width stripes following
  the outline (pixelart.school "stripes" definition). Our `flat_h` check already
  covers the horizontal case (refs sit near 0.28, warn >0.38).
  Source: pixelart.school, "Pixel Art Terms" — https://pixelart.school/learn/pixel-art-terms
- What we did: new `diagonal banding` validator — a diagonal boundary between
  the *same key pair* running ≥6 steps warns. Measured zero hits on all three
  goldens, so it only fires on real defects.

## 3. Lines: doubles and jaggies (manual rules — researched, NOT automated)

- A **double** is 2 same-color pixels side by side on a 1px diagonal line — the
  line looks thick in one spot. Fix: delete one so the line steps
  corner-to-corner, one pixel wide everywhere. Source: pixelart.school terms.
- **Jaggies**: line/curve runs must progress gradually (3,3,2,1 …), straights
  on clean ratios (1:1, 1:2, 1:3). A jump like 2→6→1 or one off-pixel = broken.
- Why not code: our `auto_ink()` legitimately creates 2×2 ink blocks at concave
  corners and part junctions — measured 7 each on the two character goldens, 0
  on the potion. A naive "no 2×2" rule false-positives on correct outlines
  (corroborated by ITGourmand/OutlineCheck treating outline repair as a
  contour problem, not a block ban). So doubles/jaggies live in `LLM_PROMPT.md`
  as draw-time rules (backed by the pixelart.school checklist: 1px lines, no
  doubles, gradual curves), not in `check()`.
- Relatedatual repo check: arden-deq/pixelwright's 4-check contract
  (dimensions == logical × integer scale, square-cell uniformity, palette
  budget, alpha policy incl. hidden RGB under transparent) matches our pipeline:
  exact-size canvas, NEAREST-only, budget, clean alpha. We note it; our
  renderer already satisfies all four.

## 4. Outlines: hard vs sel-out vs none

- Three styles with real tradeoffs: **hard dark** = max readability on any
  background (comic/UI feel); **none** = light and airy but dies on busy/light
  backgrounds; **sel-out** = dark only where the sprite meets the background on
  the shadow side, lit sides take a lighter tone of the neighbor. Outline color
  should be a *darker version of the body*, not pure `#000` (pure black is for
  UI/cartoon). Internal lines use the darkest step of what they border. Avoid L-corner doubles; 1px mid-tone AA
  at corners only.
  Sources: pixelart.school terms (sel-out); Pixnote "Outlines" + "Outlines &
  AA" (https://pixnote.net/en/learn/outlines/); Slynyrd Pixelblog 57 on knights
  (via palette-track); Lospec "Outlines Pt2"; the-pixel.art sel-out article.
- What we did: new `Canvas.selout()` op — recolors lit-side silhouette ink to
  each neighbor's deep tone (mirrors the light-engine `selout` already in
  `light.py`), plus prompt rules (outline = darker body tone, corner AA only).

## 5. Ramps and hue shifting (with a size caveat)

- A **ramp** = dark→light tones for one material. Don't only change brightness
  (goes muddy/pink): **shadows drift cool** (toward blue/purple, slight
  saturation up), **lights drift warm** (toward yellow, slight desaturation).
  Build 3–5 colors from a midtone; amount is material-dependent (fire red→yellow
  shifts a lot, wood brown barely moves).
  Sources: Saint11 color theory; pixelart.school palette lesson; Pixnote color
  guide; PixelJoint TID11299 (hue-shift thread); the-pixel.art hue-shifting.
- Measured caveat that changed our validator: across 865 CC0 16×16 assets,
  hue shift ≥8° appears in only **2%** of shadow pairs — at ≤16px, **value
  contrast dominates** (lightness Δ median 16.5) and 76% of highlights are
  near-white. Hue shifting pays off at **32px+ with ≥3-step ramps**.
  Source: Pixnote color guide + shading measured data.
- Budgets that fit the data: 16px sprites median 5 colors / max 12; 32px → 8–16
  (per-character 6–12, 2–3 per part); tone stages 16px=2, 32px=3, 48px=3–4.
  Sources: Pixnote resolution/color/shading guides; TJ Hayes palette guide
  (start 16–32 proven: PICO-8, Sweetie 16, DawnBringer 32, Endesga 32).
- What we did: `style.ramp()` builds hue-shifted ramps (cool shadows / warm
  lights, angle-capped);validator applies hue suggestions at 32px+ only;
  `budget_for_size()` maps canvas size → budget (≤16px: 12, ≤32px: 16,
  ≤64px: 24). Value-contrast-first is now a documented rule.

## 6. Palettes: start proven, then custom

- Consensus: begin with a small proven library palette (16–32 colors), match
  mood (bright PICO-8/Endesga = arcade; soft Sweetie/DB = cozy) and project size
  (jam = 16, multi-biome = 32–64), draw the same test sprite in 2–3 palettes
  side by side, and only build custom ramps once you know what's missing. Our
  `critique_sheet` (ours + refs at 4x, heads at 8x) is exactly that side-by-side
  workflow as a command.
     Sources: TJ Hayes palette guide (project sizing + start-proven + side-by-side
   method); Lospec palette pages (hexes, author, download formats) —
   https://lospec.com/palette-list
- Vendored presets (all hexes verified against Lospec pages): PICO-8 (16,
  Lexaloffle), Sweetie16 (16, GrafxKid — full hex list via palette track,
  darkest is blue-black `#1a1c2c` not black), **Endesga16** (16, ENDESGA —
  hexes read directly off https://lospec.com/palette-list/endesga-16:
  `#e4a672 #b86f50 #743f39 #3f2832 #9e2835 #e53b44 #fb922b #ffe762 #63c64d
  #327345 #193d3f #4f6781 #afbfd2 #ffffff #2ce8f4 #0484d1`), plus Endesga32 and
  Resurrect64 structure/usage notes from the palette track for bigger projects.
- Interop lesson (pixtui, RizRiyz/pixtui on GitHub — stdlib-only terminal editor
  with Aseprite import, spritesheet+JSON, GIF89a, headless selftest): support
  **offline** `.hex` / GIMP `.gpl` palette files (Lospec's own download formats)
  instead of hitting the Lospec API per call (bulk-cache pattern per
  lospec-palette-scrapper). What we did: `style.load_hex()` / `load_gpl()`.
  Aseprite `.ase` read/write (mattt/aseprite-py, Apache-2.0) noted as future work,
  not a dependency.

## 7. Dithering and AA: deliberate, small, and late

- Dither math: Bayer 2×2 ≈ 3 in-between steps, Bayer 4×4 ≈ 15; visible shades
  ≈ (colors−1)×cells+1. Helps: limited-palette gradients, large skies/shadows,
  fabric/rock/dirt texture, retro 4-color feel. Hurts: fullscreen fills, 3+
  colors at once, high-brightness pairs (flicker), outlines/silhouettes, ≤16px
  sprites, animated sprites (shimmer). Keep 1px solid outline, start dither 1px
  inside, never dither sprite-vs-background; at 16×16 one checkerboard row at
  the shadow boundary is often enough.
  Sources: Pixnote dithering DOs/DON'Ts; Pixie Haus dithering; pixelart.school.
- Manual AA: 1px (max 2px) mid-tone only at inner corners of long steps, applied
  last, never outward past the silhouette; if invisible at 1x, delete it. ≤16px:
  avoid or a few pixels max. Sources: Pixnote outlines AA rules; pixelart.school
  over-AA; pixel-editor.com outlines article.
- What we did: our `dither()` already offers checker/Bayer as one deliberate
  shape; prompt now carries the placement rules (inside-only, ≤16px caution,
  no animated shimmer). We never AA by construction — documented as a feature.

## 8. Readability, size ladder, and display

- Silhouette first: must read as a solid fill; distinct per character incl.
  props; interior detail lighter than the outer edge; 16px arms can be 1px wide;
  symmetry-breakers (hair/gear) add personality. Size ladder: 8×8 = silhouette
  only; 16×16 = category + eyes/hairstyle (eyes 1×1–1×2); 24 = clothing; 32 =
  SNES detail/equipment/expression (eyes 2×2+highlight); 48+ = portraits.
  Sources: Pixnote character + resolution guides.
- Display (so LLM output survives engines): PNG never JPEG; integer scales
  with nearest-neighbor (`image-rendering: pixelated`); Unity Point, Godot
  Nearest, GameMaker interpolation off; one pixel size per scene; upscalers
  (xBR/HQX) are preview-only — Scale2x is the only deterministic scaler that
  never invents colors. Sources: Pixnote resolution; Godot import docs;
  curiositech pixel-art-scaler skill notes; pixel-grid-tools grid→sample-center
  workflow (closest to our text-is-truth pipeline).
- Our pipeline already complies (exact size, NEAREST-only, no mixed sizes per
  sprite); display rules added to README.

## 9. Animation timings that fit in a validator

- 2-frame bob (idle/blink/flame): 200–400ms/frame. 4-frame walk minimum at 16px:
  contact → passing (both legs under, body −1px) → mirrored contact → mirrored
  passing; arms oppose legs with 1px swing; 100–150ms/frame (7–10fps); 6–8fps
  reads sneaky/tired. Squash/stretch at ≤32px: Δy 1–2px max. Loop check: last
  frame must lead into first, planted foot pinned, no slide, check the seam at 1x.
  Side-view rule: mirror for the other direction BUT repaint shadow/highlight
  bands afterward (light direction is fixed — don't just flip).
  Sources: Pixekai animation basics; Piximelon/Pixeli/Spritefy walk guides;
  pixelart.school walk cycle; the-pixel.art walk cycle + 12-principles piece;
  Prolific Studio + sprite-ai anticipation recipes; Comfy Sprites tables;
  Gridwright/Pixeli/MortMort top-down rules; Neta 16×16 rules.
- What we did: `anim.walk_cycle(contact, passing)` + `anim.blink()` with these
  timings baked in, light-repaint warning in the docstring, and a loop-seam
  checklist in the prompt.
- Conventions pinned (2026-12-05 primary-source pass): walk bob is written
  body -1px (feet planted) — Pixnote writes torso +1px rise on passing; same
  relative motion, opposite sign convention. Smear slot is 70ms upper bound
  (sources cluster at ~50ms single frame 16-24px, 2-3 frames at 32px+; 70ms
  stays readable at 24-32px, treat as tolerance not target). Squash/stretch
  Δy 1-2px at ≤32px is a house synthesis (primaries say "exaggerate harder"
  but give no px cap) — keep as house rule, marked as such.

## 10. What we deliberately did NOT automate

- **Doubles/jaggies as code**: false-positives on correct `auto_ink()` corners
  (7 clean 2×2s per character golden). Manual rules instead.
- **Pillow-shading detector**: our light engine guarantees one light by
  construction; a Canvas-route heuristic would nag correct sprites. Manual rule.
- **Tiles/autotile (16/47-tile, seam tests)**: real discipline (TonyStr,
  RedBlob, Spritefy, Aseprite tilemap docs, Godot 16/47) but no tile example in
  this repo to prove a checker against — noted as the next slice, not this one.
- **Aseprite I/O, diffusion concept route, xBR previews**: noted, unbuilt.

## 11. Calibration notes from building the proof set (hero fix + goblin + slime + walk)

- **Ink-ratio guardrail is size-scoped.** The 0.35 clutter threshold assumes
  enough fill for interior ink to exist. Measured: 16px dome sprites run
  ~100 filled px with the silhouette ring alone at ~0.32–0.39. The check now
  applies at filled >= 150px. Small sprites are judged on silhouette +
  orphans, not ink share.
- **selout must be orphan-safe.** Recoloring lit-side ring pixels one by one
  strands lone pixels where the neighbor mass is 1px. Rule implemented in
  `Canvas.selout`: propose all recolors, then revert any recolored pixel with
  no same-key 4-neighbour back to ink. A recolor survives only as a run.
- **Face misread fix (the "monkey" bug).** A 32px hero read as simian from
  four compounding causes, all fixed and all now rules: (1) full-width dark
  brow band = brow ridge; (2) wide-set eyes on a round head = lemur eyes —
  set eyes inward with 2px skin between; (3) round ear nubs on a round head =
  monkey ears — delete them (or go big-pointed for goblin/elf); (4) a chin
  shadow bar pasted over the mouth row eats the mouth — draw the chin IN the
  last face row. Faces are skin-dominant: S lives at cheek/jaw edges,
  sockets, nose underside, chin — never whole rows. Preset: `faces.HUMAN_32`.
- **Enemy reads (hand-authoring skill):** goblin = big pointed ears + club +
  red accent eyes; slime = dome + highlight + simple face + anchored puddle.
  Hurt = flash-all-to-light + 1px knockback (`anim.hurt_flash`). Walk loop =
  walk-a → stand → walk-b → stand; redraw legs (scissor + plant 1px lower),
  arms oppose 1px, hands ride the stride.

## 12. Review verdict calibration (keep / fix-with-list / redo as code)

- **Redo is file-breaks only.** First cut mapped flat_h + banding to redo;
  the keep-fixture (plain rect) tripped flat_h because the silhouette edge
  itself reads as straight runs. Measured: diamond/ellipse/circle pass clean,
  rect does not. Rule now: redo = ragged grid, undefined keys, empty canvas,
  over budget (the file can't be judged). flat_h + banding carry their own
  fix recipes (`arc hems/belts`, `interlock/compress/break`) so they are fix,
  never redo.
- **Unused palette is informational.** Shared cast palettes (HERO 15 colors)
  legitimately go unused per sprite; warning `unused palette keys` never
  drives fix/redo. Same for `NOTE mirror` (prop/pose asymmetry is intent).
- **Fix list names pixels, never quotes the validator.** `isolated pixels (1):
  ['S@(14,14)']` re-emitted as `stray S at (14, 14): merge into a neighbour
  or delete it`. Outline departures name `(x,y) is key: ink it or shade one
  step`. Drift notes (`ground line moves [...]`, `pivot drifts [...]`) block
  keep — otherwise the animation check is toothless.
- **Selout deeps pass the outline audit.** `ramps` values are allowed rim
  colors; o/w/R never auto-absorbed (eyes/glints/accents need a human).
  Identity fast-path in the house map (H==L, h==l share hexes) so L reports
  as `-> house L`, not `-> house H`.
- **Goldens never redo.** `test_goldens_never_redo` pins hero32/hero48/
  goblin32/slime16/npc48/potion16/gem16 to keep|fix. CLI exit codes: 0 keep,
  1 fix, 2 redo; `--json` for loops, `--sheet` for the blind-judge view.

## 13. Brute_v2 calibration (24x32 PICO profile, 8-frame slam)

- **Ground 31 on all 8, pivot lunges 11.5→9→13.5 (4.5px).** Planted feet never
  drift; pivot drift is intent (lunge), not jitter — `registration()` scores
  it (`ground_drift 0`, `pivot_drift 4.5`, `ok False` with a confirm-the-lunge
  note) instead of gating. Effect frames run hot by category: smear checker
  manufactures singles, sparks/embers/dirt scatter, impact ink hits 0.38 —
  `effect=True` skips isolated/fragmentation/ink/saturation (budget, ragged,
  banding, drift still apply). f2 smear goes 2 actionable → 0; verdict stays
  fix on off-house (PICO vs HERO house — name it, don't auto-merge).
- **Fragmentation counts ≥3px forms.** Brute D is `23+4+4+dust` (11 clusters,
  43px): the 23/4/4 are beard/tails/boots — correctly separate. The seven
  ≤2px bits were double-counted (isolated already owns them). Rule now: big
  clusters only (`len>=3`, `>10` forms + `>12px`); dust is reported as
  isolated. f1/f5 clear; the scatter test uses 3px trominoes + a dust test
  pins the exemption.
- **Ink compares on 2dp, displays 3dp.** f7 raw 0.353 printed as
  `0.35 > 0.35` (float-boundary trip, confirmed). Now `round(x,2) > 0.35`
  with a `0.353` display — borderline reads honest, goldens (0.25-0.30,
  slime exempt <150 filled) unaffected.
- **Keeps-lists, not weaker checks.** f0/f6 carry ~10 permanent singles
  (eye, glint, rune, pommel, spike + beard pins): `keeps=(...)` names them
  once per cast (`check`/`review`/`fix --keeps`), default stays `("o",)`.
  `fix --aggressive --keeps R y` stops eating embers.
- **Flash in place, slab is a card.** f4's fullscreen slab (415 filled, D/o/w
  only) is a hit-stop card, not `hurt_flash` (flash in place + 1px knockback).
  `examples/take_hit_demo.py` proves blink→flash→base with onion markers;
  keep the slab as f4b if the game wants the beat.

## 14. Wishlist round calibration (v0.7, 6 real sprites across 3 versions)

- **Merge floor measured, not picked.** Pairwise RGB distances over golden
  palettes: legit near-dupes sit <50 (HERO duplicate hexes at 0.0, closest
  distinct 31.3 on goblin32, 40.1 on potion16); the absurd f→y suggestion
  sat at 82.8. `MERGE_FLOOR = 50.0` default; `suggest_merges(..., min_dist=)`
  overrides. Goldens never over budget, so the floor binds only real
  over-budget cases.
- **House ramps are derived, marked as such.** `derive_ramps()` picks the
  nearest darker same-hue step, else the hue-nearest darker key, else ink;
  all entries verified darker + in-palette. PICO8 collapses toward ink for
  isolated hues (it has no same-family darks) — honest output of a sparse
  palette, and why derived tables are starting points, not hand-tuned
  ramps. HERO_RAMPS stays hand-written.
- **Per-region ink, global gate.** Silhouette ink (edge cell touches air)
  vs core ink reported separately; hooded figures read edge-heavy and that
  is silhouette, not clutter. Threshold stays flat 0.35 — the readout
  disambiguates, the number doesn't move.
- **Transparent GIF default is breaking on purpose (v0.7).** Four shipped
  cream-backed GIFs are the receipt; cream is now opt-in. Goldens
  re-exported transparent.
- **Cast timings are a starting point.** `TIMINGS["cast"]` follows heavy
  grammar (slow windup, fast release, long hold) but no shipped cast GIF
  was measured — marked provisional in code + docs; bless it only after a
  real cast ships.
- **Folder review trusts files, not flags.** `timings.json` (`preset` or
  `durations`) is the contract; without it only counts are checked. Worst
  verdict wins; fix lists are complete in `--json`, capped at 20 on the
  terminal with a pointer.

## 15. v0.8 calibration (goldens close provisionals, 47-tile art ships)

- **Cast timings blessed by mage32.** 4-frame gather/channel/release/
  dissipate at the preset beats, planted registration, open seam noted
  (loop seam is honest on a one-shot cast). Provisional markers removed
  from code + docs; the blessing *is* this golden.
- **House proof is a slime, not a synthetic.** picoslime16 redraws a known
  design in PICO-8: `--house pico` maps all 4 keys at dist 0.0, unused
  shared-cast keys read as NOTE, saturation fires (correctly — neon green
  is garish by the cloth-tuned rule, same documented exception as gems).
- **47-tile art is generated, like the 16-set.** grass47_set() reuses the
  grass_set visual language (2px rims, mitered convex corners) plus carved
  concave notches with ink rings for gated-absent combos; all 47 validate
  clean. meadow47's bitten islet exercises gated-absent indices end to end;
  straight runs still get flagged (repetition is a human decision).
- **Atlas schema is a contract, not docs.** Every gif/sheet sidecar
  validates against repo-root `atlas.schema.json` in tests (meta,
  spacing, frameTags runs, rect math with padding).
- **OOB policy audited, not assumed.** Every raster op clips via `px`/
  `in_bounds`/`get` or PIL-side clipping; `_check_key` suggests. The only
  raisers left are contract violations (bad keys, bad sizes, empty undo)
  — documented as such in troubleshooting.

## 16. v0.9 calibration (hair composes, remap is measured, DSL copies)

- **Hair is proven like every other window: standalone + composed + 1x.**
  All four validate clean alone AND over HUMAN_32 (fringe row one above
  the brow, hair first then face). Eyeball at 1x caught what the
  validator can't: the first PONYTAIL hid its tie inside the cap mass —
  redesigned with the cap cut back so the `L` band bridges cap to tail.
  LONG's `_` opening is the point (face reads through kept pixels, never
  erased holes) — same `_` vs `.` discipline as OPEN_32 fingers.
- **Remap tables are measured, not guessed, and merges are confessed.**
  Nearest-rgb both directions; the one role-pin (ENDESGA `o` to HERO `o`
  despite `c` winning rgb by 1pt) is the rule ink-stays-ink. Forward
  H/h/L/l to `b` collapse and reverse `a`/`u` to `M` collapse are
  documented in the table comment with dists, not hidden — plus the
  eyeball (remapped HUMAN_32 reads clean, skin/clay/bark order holds).
  No universal table: each cast gets measured + eyeballed or it ships not.
- **DSL copy/paste is buffers, not clipboard magic.** `copy` stores rows,
  `paste` replays them through `paste_region` (so `_` keep semantics
  match `block`). Unknown-buffer and bad-name fail loud with line
  numbers — silent empty paste would be worse than no op.

## 17. v0.10 calibration (armor overlaps, stone joints, slash motion)

- **Paste order is structure: shield first, torso, helm, pauldrons.**
  The first armory build stranded a pauldron M where the shield rim
  overwrote its neighbor — the fix is order (shoulder in front of the
  hung shield), not pixels. Robe skips pauldrons entirely: plate over a
  V throat buries the neckline the window exists to show.
- **Helm nasal is a center strip, not side masses.** First draft guarded
  the cheeks and left the nose bare — inverted. The strip hangs over the
  bridge (face pasted first, helm after), `_` sides keep eyes/cheeks/mouth.
  Brim covers the brows by design (knights show eyes under steel, not
  brows) — that reads as helm, not simian, because the band is steel `m`
  over the forehead, never a dark brow row on skin.
- **Stone is joints, grass is tufts.** Same 47 math, opposite detail:
  mortar rows + crack pocks sit inside the slab the way tufts sit inside
  the fill. Holes (not diagonal notches) prove this set — two pits ringed.
- **Slash blesses attack the way cast blessed cast.** Anticipation is
  clean, smear skips via effect, impact bursts via effect, width/mirror
  notes are prop-driven intent (trail + lunge extend the box), 2px pivot
  drift is the confirmed lunge. The 70ms smear slot reads as motion at 1x,
  not mush — checker + dotted trail, no blur.

## 18. v0.11 calibration (expressions need two rows, props are scenery grammar, recipes are offsets)

- **A one-row mouth cannot curve.** First expression pass reused HUMAN's
  single mouth row and every smile read as a neutral line (or worse, the
  angry face's "frown" read as a grin). The fix is structural: expression
  faces are 8x7 so the mouth gets two rows and the curve direction IS the
  expression (corners-high-over-bar = smile, bar-over-corners = frown,
  2x2 = gasp). Brow weight carries the rest (center band = angry, outer
  heavy = sad) and stays connected runs, never lone d pixels.
- **Props use the scenery grammar, not the cast grammar.** A prop sits on
  terrain, so it carries its own ink ring (unlike body parts, which ink
  against the body silhouette). Every non-ink key still has to form a
  >=2px cluster: the first tree/bow drafts stranded 1px diagonal chains
  (L/l alternating down a curve), and the honest fix is per-row overlap
  (each row shares a column with the next), not a keeps exception.
- **Recipe offsets are data that must be proven, then frozen.** The
  first assemble_figure layout (20x28, armor-tuned) looked right in code
  but hair vanished: the fringe row overlapped the face rows. Moving the
  head to y5 and re-proving every kit fixed it. The lesson is the
  library's own: paste order and offsets are structure; validate them
  composed, never assume from the standalone window test.
- **Expression faces need composed proof too.** The frown's bottom
  corners passed the skin-base standalone test (they touched the skin
  border) but stranded on a transparent figure over a tunic. Chin rows now
  carry an S mass with the mouth corners attached (SSdSSdSS), not s filler
  that only worked on a skin base.

## 19. v0.12 calibration (external CC0 corpus: thresholds vs other people's art)

- **First honest outside-in measurement.** 132 Kenney Tiny Dungeon 16x16
  tiles + 3 OGA sheets (CC0, provenance in corpus/SOURCES.md) loaded
  exactly with the new `load_png()` and run through check/review. Headline:
  **zero redo verdicts** and every tile inside the 16px budget (max 11
  colors, median ~5) - the budget_for_size numbers hold on art the library
  did not make. The 13 keeps are tiles whose every color is a connected
  mass; the 119 fixes are dominated by isolated-pixel notes (deliberate
  1px details in someone else's art: glints, eyes, highlights) and ink
  notes on dark fills - exactly the categories `keeps=` and the house
  mapping exist for, not structural failures.
- **The corpus found a degenerate ink warning and we fixed the rule, not
  the corpus.** A solid one-color tile reported `ink_ratio 1.000` as
  clutter; with a single key there is no fill/ink distinction, so the ink
  gate now requires >=2 colors. Goldens unaffected (all multi-color).
- **PNG -> Canvas was missing from the library.** The only PNG reader was
  the CLI text bridge (26-color cap, ruler output). `load_png()` is the
  real loader: exact colors, alpha cutoff, dark -> light keys (darkest =
  'o', matching load_hex/load_gpl), 36-color keyring cap, or an exact
  palette (unknown hex raises - nearest would be a repaint dressed as a
  load).
- **Sheets stay sheets.** The OGA sprite sheets are >64px, so the audit
  lists and skips them - the Canvas cap is the honest boundary, and a
  corpus is not a reason to raise it.

## 20. v0.13 calibration (external agent feedback: ship the readout, not the silencer)

- **The wishlist arrived from a real user of the library** (an agent drawing a
  64x64 neon stickman fighter for Godot). All 100 items were triaged, then the
  file was pruned to the pixellm-specific gaps with a rule: ideas that
  *silence* a check rank low, ideas that make the check *more precise* rank
  high. Nine shipped. The prune is the point: general pixel-art technique is
  the model's own knowledge, so the docs only carry what the library is.
- **Trailing whitespace is an editor artifact, never a pixel.** `load_txt`
  now strips each grid row and accepts a BOM; a space was never a legal
  palette key, so nothing legal is lost. Ragged errors name the real line
  number (the old index was grid-relative, off by the palette header).
- **Isolated pixels split by position.** Rim singles touch air and are
  usually deliberate rim-light; interior singles are noise. Same count,
  better advice, no new threshold. The 1px hole check reuses `fix()`'s strict
  definition (one non-ink key on all four sides), so a donut stays a shape:
  the check only reports what fix would already repair.
- **UTF-8 stdio is a Windows correctness fix, not a feature.** PowerShell `>`
  redirects through the locale codepage; forcing UTF-8 on stdout/stderr keeps
  em dashes and box glyphs intact in logs.
- **`capabilities` introspects the live parser.** The command list comes from
  `sub.choices`, never a hand-kept copy, so the map cannot drift from `--help`.
- **Rejected with reasons, not silently:** auto-ink detection (implicit magic;
  explicit `--ink` is the honest version), style presets and `--relax`
  (silencing guardrails hides defects), pillow-shading detection (documented
  non-goal), DSL variables/loops (Python is the scripting layer), plugin hooks
  and parallel/cache work (premature). Each is a WISHLIST.md entry with the
  reason, so the next agent doesn't re-litigate it.

## 21. v0.14 calibration (ink is a role; the gate is size-scoped)

- **Ink was a hard key requirement, and that blocked whole palettes.** The
  neon-fighter agent's exporter named keys by brightness; `Canvas` refused
  the file. The strip is not "remove the concept" but "make it a role":
  explicit `ink=` > `'o'` if present > darkest color. That is the same rule
  `load_hex`/`load_gpl`/`load_png` already used (darkest = ink), now applied
  consistently to drawing, repair and checking. Backward compatible by
  construction: when `'o'` exists the role IS `'o'`.
- **Ink ratio is style-biased at 16px, measured.** On the CC0 corpus the
  darkest key is often a fill, so total ink medians at 0.50 (p75 0.64) versus
  our goldens at 0.25-0.36. Core-ink does not separate them either (corpus
  median 0.29 vs golden max 0.16) because a dark fill is interior by nature.
  The ratio cannot tell "outline" from "dark material", so it is now a
  readout at <=16px and a gate only where interior detail exists (>16px),
  which is exactly the RESEARCH 8 size ladder.
- **What we did NOT strip:** cluster/fragmentation checks, the budget, the
  hard-break redo rules, or the no-AA/no-upscale contract - those catch real
  defects on external art too (corpus: 0 redo, every tile under budget).

## 22. v1.0 rework (structured findings for a model that already knows pixel art)

The library's audience changed: the model driving it is now strong at pixel
art itself. So the 1.0 rework moves effort FROM telling the model how to draw
TO giving the model exact, machine-readable state about what the code made.
Four changes, all additive to the old API:

- **Findings became data.** `pixellm.issues(canvas)` returns
  `{code, severity, message, at?, data?, fix?}` dicts; `Validation.issues`
  carries the same list (complete, never truncated, independent of the
  display cap on `warnings`). Severity triage: `error` (file unusable: ragged,
  undefined key, `_` leak, empty, over budget) / `warn` (probable defect) /
  `note` (informational). `ISSUE_CODES` is the registry (22 codes today) so an
  agent can enumerate them from `capabilities` instead of scraping text.
  Per-pixel findings replaced the aggregate-only list: every isolated pixel is
  its own dict with `at` and `zone` (rim = note, interior = warn), every hole
  and banding seam carries coordinates. `review()` merges validator issues
  with review-level ones (`outline_departure`, `off_house`, `drift`).
- **Errors became a hierarchy.** `PixellmError` base; `SpecError` (ValueError)
  → `PaletteError`, `GridError`, `SizeError`, `UnknownHouseError`,
  `DSLError`; `UnknownKeyError`/`UnknownWindowError` (KeyError); `HistoryError`
  (IndexError). Deliberate backward compatibility: every class also inherits
  the builtin it replaced, so the 152 pre-existing tests (which assert
  `ValueError`/`KeyError`) passed unchanged after the conversion.
- **Docs stopped re-teaching art.** The repo now has `AGENTS.md` (the operator
  manual: API, loop, issue codes, windows, CLI) and a short `LLM_PROMPT.md`
  that opens with "you already know pixel art; do not re-derive it from docs".
  `README.md` was rewritten from scratch — the old one still claimed v0.5,
  81 tests and "120 tests" in different sections. Research/calibration history
  stays in this file; the model-facing documents carry only library facts.
- **Packaging for distribution.** `py.typed` marker, `pyproject` metadata
  (readme, keywords, classifiers, package-data), GitHub Actions CI, and the
  repo published as `Gold0W/pixellm`. Public API additions are additive;
  nothing from 0.14 was removed.

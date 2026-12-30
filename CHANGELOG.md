# CHANGELOG — pixellm releases (examples stay in sync per release)


## v1.0.0 - the smart-model rework: structured findings, typed errors, agent docs, GitHub

Reworked for a model that already knows pixel art: the library now returns
data a capable agent can act on instead of prose it has to parse.
- **Structured findings API.** `pixellm.issues(canvas)` (and
  `Validation.issues`, `review()["issues"]`) returns dicts
  `{code, severity, message, at?, data?, fix?}` — complete per-pixel entries,
  never truncated. Severities: `error` / `warn` / `note`. `ISSUE_CODES`
  registry (22 codes), exported via `pixellm capabilities`. `Validation`
  gains `.counts()` and `.by_code()`, `to_json()` now carries `issues` and
  `counts`. Hint strings are deduplicated.
- **Stable exception hierarchy** (`pixellm/errors.py`): `PixellmError` base;
  `SpecError` (ValueError) → `PaletteError`, `GridError`, `SizeError`,
  `UnknownHouseError`, `DSLError`; `UnknownKeyError`, `UnknownWindowError`
  (KeyError); `HistoryError` (IndexError). Every class still inherits the
  builtin it replaced, so existing catches keep working. Canvas, `load_txt`,
  `load_png`, DSL, tiles, parts, recipes and anim raise the typed classes.
- **Agent-first docs.** New `AGENTS.md` (operator manual: loop, API, issue
  codes, windows, CLI); `LLM_PROMPT.md` rewritten as a short paste-in prompt
  that defers art theory to the model; `README.md` rewritten for 1.0
  (accurate install, API, CLI, examples, layout — the old one still said
  v0.5 / 81 tests).
- **Packaging.** `py.typed`, full `pyproject` metadata, GitHub Actions CI
  workflow, repo published at `github.com/Gold0W/pixellm` with tag `v1.0.0`.
- Backward compatible: all 152 pre-1.0 tests pass unchanged; 9 new tests
  cover the issues API, severity rules, error hierarchy, typed load errors,
  capabilities and hint dedupe (161 total).


## v0.14.0 - ink is a role, not a key

Stripping the constraints that lowered creativity for the AI using the library:
- `Canvas.ink` is now a derived ROLE: explicit `ink=` > the conventional `'o'`
  > the darkest palette color. The old hard requirement "palette must contain
  'o' ink color" is gone, so foreign exporters that name keys by brightness
  load and draw as-is. `auto_ink()` / `selout()` / `despeckle()` / `mud_check()`
  and the validator's ink readouts all use the role; `clone()` and `recolor()`
  carry it. `--ink KEY` overrides it on `check` / `review` / `fix`.
  Backward compatible: when `'o'` exists, ink IS `'o'` and nothing changes.
- Ink-ratio gate size-scoped to >16px. Evidence: the CC0 corpus (132
  professional 16px tiles) fires it on ~30% because the darkest key there is
  a fill, not an outline; the size ladder says silhouette + eyes are the read
  at 16px. The ratio stays in the fingerprint readout at every size.
- Banding, holes, fragmentation and keep-sets now honour the ink role too.

Proof: 152 tests green (144 + TestV14 ink role/size gate/CLI); goldens keep|fix.


## v0.13.0 - agent-feedback triage: interop, validator readout, API ergonomics

The 100-idea wishlist from a working agent (64x64 neon stickman fighter)
is triaged and pruned in `WISHLIST.md` (only pixellm-specific gaps stay);
this release ships the subset that is both high-value and safe:
- `load_txt` tolerates editor artifacts (UTF-8 BOM, CRLF, trailing
  whitespace per row) and its errors name the real line number and
  expected width (#4, #6).
- `check` now classifies isolated pixels by position: rim singles (touching
  air) get "often deliberate rim-light", interior singles get "noise"
  (#15), and reports 1px interior holes enclosed by one non-ink key
  (donuts stay exempt; `fix` already repaired them) (#17).
- `pixellm capabilities` prints a JSON feature map (version, commands from
  the live parser, windows, props, houses, figure slots, canvas range) so
  agents discover features without scraping --help (#99).
- Output is forced to UTF-8 on Windows stdout/stderr, so redirected logs
  stop mangling em dashes (#50).
- `Canvas.recolor(mapping, palette=, ramps=)` swaps a material ramp for a
  colorway while keeping the value steps (#82).
- Saved `.txt` files carry a `# pixellm X.Y.Z` reproducibility header
  (ignored on load) (#98).
- Every remaining CLI flag got help text (#66). Triage: 9 shipped, 10
  already covered; rejected ideas stay in WISHLIST.md as one-liners with
  reasons (don't re-litigate them).

Proof: 144 tests green (136 + TestV13); goldens keep|fix.


## v0.12.0 - external CC0 corpus, load_png, ink guard

The library measured against art it did not make:
- `corpus/` (CC0, provenance in `corpus/SOURCES.md`): 132x Kenney Tiny
  Dungeon 16x16 tiles + 3 OGA retro sci-fi sheets. Raw downloads are
  gitignored; only the curated files ship.
- `load_png(path, palette=None)` in `export.py`: exact colors (NEAREST,
  no quantization), alpha <128 -> '.', keys assigned dark -> light from
  the shared keyring so the darkest takes 'o' (house convention), max 36
  colors (quantize first above that), or pass a palette for exact-key
  loading (unknown hexes raise - nearest is a repaint, not a load).
- `examples/corpus_audit.py`: per-sprite check/review over the corpus +
  calibration rollup (color distribution, verdicts, warn kinds). Result
  on 132 external tiles: 0 redo, every tile inside the 16px color budget
  (max 11), 13 keep / 119 fix, isolated-pixel + ink notes dominate.
- Ink guard corrected by the corpus: a one-color sprite reported
  ink_ratio 1.0 as clutter (degenerate - with one key there is no
  fill/ink distinction). The ink rule now requires >=2 colors. Goldens
  unaffected (all multi-color).
- TestV12: load_png round-trip (exact palette keeps keys; auto keys put
  'o' on the darkest), exact-match errors, single-color ink exemption,
  and the whole corpus as a regression test (<=64px, under budget,
  never redo).

Proof: 136 tests green (132 + TestV12); goldens keep|fix.


## v0.11.0 - expression set, more weapons, scenery props, assemble_figure

Windows (+7, 43 total): `HAPPY_32` / `ANGRY_32` / `SAD_32` / `SURPRISED_32`
(8x7 expression faces: the extra row lets the mouth bend — smile = raised
corners over the bar, frown = bar over lowered corners; ANGRY's center brow
band is 4/8 wide by design, half a face is not the simian full-width ridge)
+ `BOW_16` (2px limb, straight string, per-row overlap), `HAMMER_16`
(M-ridged head, haft down the right edge), `DAGGER_16` (blade + guard +
grip). Proven standalone + composed + eyeballed at 1x.
- Props (+4, 7 total): `TREE_16` (canopy + trunk), `CHEST_12` (lid, lock
  keep), `BARREL_10` (hoops + staves), `TORCH_10` (flame w core, no
  saturated R mass). Gallery re-rendered.
- New `assemble_figure()` recipe (`pixellm/recipes.py`): composes a
  character from proven windows at proven 20x32 offsets in paste order
  (shield → hair → face → torso → helm → pauldron → greave → boots),
  slots overridable by window name, literal rows, or None. `FIGURE_SLOTS`
  / `FIGURE_ORDER` / `FIGURE_KEEPS` are exported data; unknown slots and
  windows raise. The head sits at y5 so a full hair window fits above the
  brow row (the first 20x28 layout proved it doesn't).
- Gallery (43 windows), coverage audit 43/43/0 missing.

Proof: 132 tests green (128 + TestV11 expressions/weapons/props/recipe); goldens keep|fix.


## v0.10.0 - armor library, stone47 tiles, attack golden

Windows (+8, 36 total): `TUNIC_32` / `PLATE_32` / `ROBE_BODICE_32`
(12x9 torsos + belt seat; robe V shows throat skin, hem joins `robe()`
drape), `SHIELD_16` (8x10 heater, straight-sided rim, MM boss + `w`
glint keep), `HELM_NASAL_32` / `HELM_KETTLE_32` (paste AFTER the face —
nasal overwrites the nose bridge, `_` sides keep eyes/cheeks/mouth),
`GREAVE_32` (shin plates join boots), `PAULDRON_32` (shoulder plates,
middle gap keeps the neck). Proven standalone + composed (knight /
infantry / robe / squire kits in `examples/armory.py`) + eyeballed at 1x.
- Tiles biome 2: `stone_set()` / `stone47_set()` (`pixellm/tiles.py`,
  slab face / joint shadow / mortar row / crack pocks — the stone answer
  to grass tufts) + `examples/courtyard47.py` (holes prove the inner-corner
  ring, 15 colors under budget).
- Attack golden: `examples/attack32.py` (anticipation / smear+trail /
  impact+burst / recover) blesses `TIMINGS["attack"]` — ground planted,
  2px pivot lunge confirmed intent, smear reads in its 70ms slot.
- Gallery re-rendered (36 windows), coverage audit 36/36/0 missing.

Proof: 128 tests green (124 + TestV10 armor/registry/stone/attack); goldens keep|fix.


## v0.9.0 - hair library, HERO↔ENDESGA remap, DSL copy/paste

Windows (+4, 28 total): `HAIR_SHORT_32` (default cap + fringe + cowlick),
`HAIR_SPIKY_32` (messy spikes, asymmetric on purpose), `HAIR_LONG_32`
(shoulder-length, face reads through the kept `_` opening), `HAIR_PONYTAIL_32`
(side tail with `L` tie band — mirror for the other side). All 12-wide to
cover the 8-wide face; paste hair FIRST one row above the brow, then the
face (fringe gaps are `_` keep, never `.` erase, so a misaligned paste
can't punch holes). Proven standalone + composed over `HUMAN_32` +
eyeballed at 1x (`examples/hairstyles.py` renders all four + sheet).
- Measured `HERO_TO_ENDESGA` / `ENDESGA_TO_HERO` tables (`pixellm/style.py`,
  for `remap_window()`): nearest-rgb per key, inks pinned to inks
  (blind nearest would map ENDESGA `o` to HERO `c` — ink to cloth).
  Close pairs <60 rgb (s→e 13, S→c 19, d→b 19, T→G 19); documented merges:
  H/h/L/l all land on ENDESGA `b` (hair vs leather distinction is lost —
  repaint one side), ENDESGA `a`/`u` (cyan, 132–147) and `f`/`y` collapse
  to `M`/`S`/`s` (no HERO home — repaint by hand). Forward-remapped
  `HUMAN_32` eyeballed clean. No universal table ships, by design.
- DSL gains `copy NAME x y w h` / `paste NAME x y [mirror]` (named buffers,
  unknown-buffer and bad-name are line-numbered errors; `paste` honors
  `_` keep via `paste_region`).
- Gallery re-rendered (28 windows), coverage audit 28/28/0 missing,
  `hairstyles.py` proof added.

Proof: 124 tests green (120 + TestV09 hair/registry/remap/DSL); goldens keep|fix.


## v0.8.0 - wishlist round two: goldens, 47-tile art, DSL robe, atlas schema

Proof first (two goldens close three provisionals):
- mage32 (32x32, 4-frame cast: gather/channel/release/dissipate,
  robe() body, STAFF_16 + hot core, planted registration) blesses
  TIMINGS["cast"] - no longer provisional.
- picoslime16 (16px PICO-8 slime, derived PICO8_RAMPS) proves houses
  end to end: --house pico maps natives at dist 0.0, no off-house flags.
- 47-tile art: grass47_set() builds all 47 variants (gated corners,
  concave inner-corner notches with ink rings) + assemble47() blits by
  47-index; meadow47.py demonstrates on a notch map with seam_test notes.
- DSL gains robe (same args as the Canvas op). House ramps now wired into
  `pixellm new --palette` scaffolds (no more guesswork).
- Atlas sidecars frozen in atlas.schema.json; every gif/sheet JSON is
  validated against it in tests (meta, spacing, frameTags runs, rect math
  with padding).
- Tag naming guide (idle/walk/attack/heavy/hurt/cast/gather/channel/
  release/dissipate/shut/flash/base/contact/passing) in tools-and-export.
- Coverage audit example (24 windows, 24 mounts, 0 missing) + take_hit and
  cloth_lag worked examples stay green; LICENSE (MIT) added and declared
  in pyproject; anim namespace cleaned (annotations dropped, single-source
  durations).

Proof: 120 tests green; goldens keep|fix, never redo (incl. picoslime16).

## v0.7.0 - wishlist round: houses, folder review, helpers, pipeline

Review accuracy (the weak link, rebuilt):
- house= on check/review/fix (+ CLI --house): grades against hero/pico/
  sweetie/endesga or your dict; shared-cast unused reads as NOTE; ENDESGA
  natives stop flagging as off-house. Ramps follow the house (HOUSE_RAMPS,
  seeded by derive_ramps(); HERO_RAMPS stays hand-tuned).
- Folder-mode review: `review frames/` (or review_folder()) - per-frame
  verdicts + registration() + motion_report() (diffs/holds/loop seam) +
  timings.json check (preset or durations) + --json rollup. Worst verdict
  wins; exit codes unchanged.
- Per-region ink: fingerprint ink_edge_ratio/ink_core_ratio; message names
  both (edge-heavy cloaks are silhouette, core-heavy is clutter).
- Motion readout: motion_report(frames, tips) - diffs/holds/loop seam +
  spacing/easing/anticipation; numbers only, never gates.
- Window-aware keeps: PARTS_KEEPS + window_keeps() (GOBLIN eyes/tusks,
  WOMAN lips, STAFF/GEM cores); PARTS_MOUNT socket+facing per window
  (AXE haft documented, not discovered); KNIGHT_FACE honest alias
  (no rename - imports keep working).
- Keeps files: --keeps-file / load_keeps() (one key per line, # comments).
- No truncation: review fix_list is complete in data (--json); terminal
  caps at 20 with a pointer. check(..., complete=True) lists all strays.
- fix --dry-run previews without touching canvas or files; --version prints
  the version (pin skills against it); _check_key did-you-means ('O');
  every raster op clips, never raises (documented, audited); suggest_merges
  gated by MERGE_FLOOR 50.0 (measured: legit <50, absurd f->y at 82.8 out).
- as_rows() coercion helper (the char-iteration shred); block() docstring
  states the 4-neighbour same-key rule straight.

Windows (+4, 24 total): GEM_16 (diamond+facets+hot core), STAFF_16
(socket+hot core+banded haft), HAND_16 + FOOT_16 (16px pair). Gallery
re-rendered (12-wide panel), audit script: 24 windows, 24 mounts, 0 missing.

Construction + animation helpers (each deterministic, palette-closed):
robe() A-line drape (tapered, hem sag, folds - never tubes); projectile /
burst / mote_field (seeded) / ground_shadow (squash-reactive) / flash_slab
(card, distinct from hurt_flash) / flip_figure (mirror + ramp-swap first
pass, repaint after); cast TIMINGS preset [280,120,80,200] (starting point -
measure your cast); cloth_lag + coverage_audit examples.

Pipeline: sheet --padding N (rects offset, meta.spacing); new-anim scaffold
(frames + validate + review + registration + gif + atlas + timings.json +
guard); watch --exec (opt-in .py reruns); tag naming guide (idle/walk/
attack/heavy/hurt/cast/gather/channel/release/dissipate/...); transparent
GIF default (BREAKING: cream is now opt-in via bg - re-export shipped GIFs).

Proof: 109 tests green; goldens keep|fix, never redo; gallery + meadow +
walk/goblin/slime/hit/cloth re-rendered.


## v0.6.0 - engine interchange + tiles depth + DSL parity + 3 windows

Engine interchange (from the engine-integration primary-source pass):
- Atlas v2 on every save_gif/save_sheet JSON: meta (version/size/scale,
  spacing/margin), per-frame rotated:false, trimmed:false,
  spriteSourceSize/sourceSize, frameTags [{name, from, to}] runs.
  Aseprite/TexturePacker loaders get explicit fields instead of guessing.
- Gif transparency proven (transparency in file, indexed); PNG+JSON stays
  the shipping master (GIF = 1-bit, <=256 colors, preview-only).

Tiles depth (the honest 47, no faked art):
- mask47/blob_to_masks47: 8-neighbourhood -> 0..46 via gated corners
  (corner counts only when both adjacent edges set - the 256->47 collapse).
  Table asserted 47 entries, full-connection index 46.
- seam_test(map): automated half of the Spritefy protocol - 1-cell islands,
  holes, >=6 straight runs, 1-wide corridors, diagonal-only notches (flagged
  as needs-full-47, never faked with 16). Art judgment stays manual.

DSL parity:
- selout [sides...] (default top left) - skill step 7s lit-side soften
  finally works in .pix; save_silhouette PATH [scale] proof op.
- Error list updated (unknown-op message names both).

Parts (+3, 20 windows): HOOD_32 cowl, ELF_EARS pair (big triangles, the
deliberate read), BOOTS_32 pair (cuffs + soles). Gallery re-rendered.

Proof: 86 tests green (was 81), goldens unchanged, gallery 20 windows clean.

## v0.5.0 — brute_v2 slice (24x32 PICO profile, 8-frame slam)

Review accuracy (the big bucket):
- `check(keeps=, effect=)` / `review(keeps=, effect=)` / `fix --keeps` /
  `check --effect`: name runes/embers/sparks once; smear/impact/burst/slab
  frames skip isolated/fragmentation/ink/saturation (budget/ragged/banding
  still apply). Brute f2: 2 actionable → 0.
- Fragmentation counts ≥3px forms (dust belongs to isolated). Brute D
  `23+4+4+dust` no longer shatters; scatter test uses 3px trominoes.
- Ink compares on 2dp, displays 3dp (`0.353 > 0.35` reads honest; `0.35`
  passes). Fixed the `0.35 > 0.35` float-boundary trip (f7).

Animation tooling:
- `TIMINGS["heavy"]` 8-beat `[300,100,70,120,140,120,170,230]`
  (windup/anticipation/smear/impact/burst/debris/recover/settle).
- `registration(frames)` scored check (grounds/pivots/drifts/ok/notes).
- `arc_trail()` dotted weapon trail + `lagged()` cloth/hair lag + onion
  `markers=` weapon-tip/planted-foot crosses.
- `examples/take_hit_demo.py` before/after (blink→flash→base, markers).

Parts library (17 windows, `PARTS_INFO` states dims):
- `PROFILE_32` 8x7 three-quarter, `FIST_24`/`GRIP_24` 4x4, `AXE_16` 8x8
  (brute-proven), `SWORD_16` 6x8, `SPEAR_16` 5x8. `KNIGHT_48` naming kept
  (historic), dims documented — no renames, no breakage.

Papercuts (all bitten this session):
- `block()`/`block_mirror()` accept `list[str]`; `ellipse()` clips OOB
  instead of `IndexError`; `thick_line` documents centering (even widths
  bias top-left 1px); `save_gif --bg none` transparent + always writes a
  JSON atlas (durations+tags); `load_txt` round-trip guaranteed in writing.

Pipeline:
- `pixellm new NAME --size 24 32` scaffold (guard, frame loop, validate).
- `text` documented as the PIL bridge; `watch_demo.pix` documents watch;
  `save_gif`/`save_sheet` sidecars are the engine atlas.

Proof: 81 tests green (was 67), brute f0-f7 audited (ground 31 all frames,
pivot lunge 4.5px confirmed intent), parts gallery re-rendered (17 windows),
take_hit + scaffold + transparent gif + markers verified.

## v0.4.0 — review + tiles + parts + anim depth + autofix

- `review()` six-section verdict (keep|fix-with-list|redo) + `review` CLI
  (`--json`, `--sheet`, exit 0/1/2). Redo is file-breaks only.
- 16-mask autotile + `assemble`/`place` + `scene_palette_check`
  (`examples/meadow.py`). Rock/bush/flower props.
- 11-window parts library (5 faces, 3 hands, 3 trims) + gallery.
- `TIMINGS`, `smear()`, `take_hit()`, `save_onion`.
- `fix()` safe auto-repairs + `fix` CLI; ramps round-trip in `.txt`.

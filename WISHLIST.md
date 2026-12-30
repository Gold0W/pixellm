# Wishlist (pixellm-specific gaps only)

The 100-idea list from a working agent was triaged and **pruned**: only what
pixellm itself must gain stays here. General pixel-art technique (clusters,
jaggies, dithering, hue shifting, readability) is knowledge the model already
has — don't re-document it, spend the tokens on what the library actually is.

Kept items use the original list numbers so they can be traced back.

## Do next (ranked)

1. **#67 + #68 Godot `SpriteFrames` `.tres` exporter** (+ speed from
   durations). The one engine exporter worth owning; verify against a headless
   Godot load.
2. **#73 + #56 + #31 Pivot metadata and anchors** — pivot in the atlas JSON,
   feet/hip/head/custom anchors in `registration()`, and it suggests the exact
   re-align offset instead of only reporting drift.
3. **#47 `pixellm.toml`** project config (style, palette, budget, output).
4. **#83 Blink + talk mouth frames** to pair with the expression set.
5. **#79 `two_bone_ik(root, target, l1, l2, pole)`** for posing by foot/hand.
6. **#70 Atlas extrusion** (+ shelf packing) to stop bleeding.
7. **#76 Aseprite-compatible JSON** for artist round-trips.
8. **#3 `pixellm convert`** for foreign `.txt` files (`--ink KEY` shipped in
   v0.14; `load_txt` already tolerates BOM/CRLF/trailing space).
9. **#93 Finish type hints** — `py.typed` shipped in v1.0; annotations are
   still progressive across the 5k-line package.

## Shipped

- **v1.0.0**: #97 structured `issues()` API (code / severity / at / data /
  fix, per-pixel, `ISSUE_CODES` registry); #95 `PixellmError` hierarchy;
  `py.typed` (#93 start); agent-first docs (`AGENTS.md`).
- **v0.14.0**: ink as a role (`Canvas.ink`), `--ink`, size-scoped ink gate.
- **v0.13.0**: `load_txt` artifact tolerance + line-numbered errors,
  rim-vs-interior singles, 1px hole report, UTF-8 stdio, `capabilities`,
  `Canvas.recolor`, versioned `.txt` header, help text on every flag.
- **v0.12.0**: CC0 corpus + `load_png` + single-color ink exemption.
- **v0.11.0**: expression faces, bow/hammer/dagger, tree/chest/barrel/torch,
  `assemble_figure()`.

## Rejected (don't re-litigate)

- **Silence-the-check ideas** (#13 style presets, #14 `--relax`): a check that
  can be muted without fixing the art hides defects. `--house`, `--effect`
  and `--keeps` already cover the legitimate cases.
- **Implicit ink** (#1): solved differently — ink is a role (explicit `ink=` >
  `'o'` > darkest color), documented and overridable with `--ink`.
- **Palette alpha** (#5): pixels are opaque or transparent, never partial.
- **Pillow-shading detection** (#25): documented non-goal — the light engine
  guarantees one light; a heuristic would nag correct sprites.
- **DSL language creep** (#87 variables, #88 loops, #91 params): Python is
  the scripting layer; the DSL stays a straight build script.
- **Premature scale** (#48 cache, #49 parallel, #52 plugin hooks): reviews
  run in milliseconds.
- **Multi-engine exporter sprawl** (#69): one exporter done well beats five
  half-done. (#67 above is the one.)
- **Interactive fix** (#46): an agent-first library wants `--dry-run` +
  `--json`, not a prompt.

## Already covered

`check/review --json` (now with structured `issues`), `text --out`,
`fix --aggressive/--dry-run`, duplicate frames (`motion_report` holds),
documented exit codes 0/1/2, GIF durations, onion skins, atlas beat tags,
`limb()` as the generic tube, corpus verdicts (`examples/corpus_audit.py`).

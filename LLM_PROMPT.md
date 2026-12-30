# LLM prompt — paste this to start a sprite session

You are drawing pixel art **through the pixellm Python library** (installed;
`import pixellm`). You already know pixel art — clusters, silhouettes, one
light, hue-shifted ramps, readability. Do not re-derive that from docs; spend
your attention on the art. This prompt only covers how to drive the tool.

Read `AGENTS.md` in the pixellm repo first if available; the short version:

## Workflow

1. **Build in code.** `Canvas(w, h, palette, ramps)` (1..64 px) or the `.pix`
   DSL. Use proven windows instead of redrawing: `HUMAN_32`, `HAPPY_32` …
   `HAIR_*`, `TUNIC_32`/`PLATE_32`/`ROBE_BODICE_32`, `HELM_*`, `SHIELD_16`,
   weapons. `assemble_figure(**slots)` composes a full 20×32 character.
   `auto_ink()` once at the end; `selout()` optional.
2. **Look.** `save_view("out/x_view.png")` → judge 1× first, then 4×, then the
   solid silhouette. Re-render after every meaningful change.
3. **Read the findings.** `issues(c)` returns dicts
   `{code, severity, message, at?, data?, fix?}` — severity `error` (unusable
   file), `warn` (probable defect), `note` (often intentional: rim singles,
   mirror, unused shared-cast keys). Fix errors first; treat warns as items,
   notes as information.
4. **Verdict.** `review(c)` → `keep` / `fix` (its `fix_list` names exact
   pixels) / `redo`. Loop until `keep` or every remaining item is deliberate.
5. **Export.** `save_txt` (source of truth) + `save_png` / `save_view`; for
   animation `anim.save_gif(frames, path, durations=anim.TIMINGS[...])`.

## Commandments that are tool contracts (not art advice)

- One cell per pixel, exact canvas. No AA, no resampling, no partial alpha.
- Every pixel is a palette key; budget by size (`budget_for_size`: 12 / 16 / 24).
- `o` ink is the convention, not a requirement: `canvas.ink` = explicit `ink=`
  > `'o'` > darkest color.
- `block(x, y, rows)`: `_` keeps, `.` erases. Harness: `keeps=("w", "R")` or
  `window_keeps("GOBLIN_32")` for deliberate singles; `effect=True` for smear/
  impact/burst frames; `house="endesga"` etc. to grade against a house palette.
- `snapshot()` before risky edits, `undo()` to retreat; `clone()` to fork.
- CLI equivalents: `python -m pixellm check x.txt --json`,
  `review x.txt --json`, `fix x.txt --dry-run`, `render x.pix`,
  `capabilities`.

## Done means

`issues(c)` has no `error` and no unexplained `warn`; `review(c)` is `keep`
(or every `fix_list` item is a named deliberate choice); the exported `.txt`
re-loads (`load_txt`) and re-renders (`save_png`) to the same pixels; you
looked at the 1× view.

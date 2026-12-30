"""pixellm test suite: python -m unittest discover -s tests -v (stdlib only)."""
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
from pixellm import run_dsl, DSLError, check, load_txt
from pixellm import Region, Light, Figure, figure_to_canvas
from pixellm import anim


def tiny():
    return Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)


class TestOps(unittest.TestCase):
    def test_px_clips(self):
        c = tiny()
        c.px("s", -1, -1)
        c.px("s", 99, 99)
        self.assertEqual(c.filled(), 0)

    def test_line_horizontal(self):
        c = tiny()
        c.line("o", [(2, 3), (5, 3)])
        self.assertEqual(c.rows()[3][2:6], "oooo")

    def test_ellipse_fills_symmetrically(self):
        c = tiny()
        c.ellipse("s", 4, 4, 8, 8)
        left = sum(r[:8].count("s") for r in c.rows())
        right = sum(r[8:].count("s") for r in c.rows())
        self.assertEqual(left, right)

    def test_block_ragged_raises(self):
        c = tiny()
        with self.assertRaises(ValueError):
            c.block(0, 0, "sss\nss\nsss")

    def test_block_mirror(self):
        c = tiny()
        c.block_mirror(8, 2, 2, "so\nss")
        self.assertEqual(c.get(2, 2), "s")
        # mirrored twin lands at 2*8-2-2=12
        self.assertEqual(c.get(12, 2), "o")

    def test_auto_ink_ring_only(self):
        c = tiny()
        c.rect("s", 4, 4, 2, 2)
        c.auto_ink()
        self.assertEqual(c.get(3, 4), "o")
        self.assertEqual(c.get(4, 4), "s")  # interior untouched

    def test_snapshot_undo(self):
        c = tiny()
        c.snapshot("before")
        c.rect("s", 0, 0, 4, 4)
        self.assertEqual(c.history_depth(), 1)
        c.undo()
        self.assertEqual(c.filled(), 0)

    def test_despeckle_keeps_glints(self):
        c = tiny()
        c.rect("s", 4, 4, 4, 4)
        c.px("w", 0, 0)   # lone glint, kept
        c.px("T", 10, 10)  # lone noise, single-neighbourhood fix
        c.px("s", 10, 11)
        n = c.despeckle()
        self.assertEqual(c.get(0, 0), "w")
        self.assertGreaterEqual(n, 0)


class TestDSL(unittest.TestCase):
    def test_minimal_spec(self):
        c = run_dsl("""
        size 8 8
        palette o #201722 ink
        palette s #e8b07a skin
        rect s 2 2 4 4
        auto_ink
        """)
        self.assertEqual((c.w, c.h), (8, 8))
        self.assertEqual(c.get(3, 3), "s")

    def test_error_has_line_number(self):
        with self.assertRaises(DSLError) as ctx:
            run_dsl("size 8 8\npalette o #201722 ink\nbogus_op foo\n")
        self.assertIn("line 3", str(ctx.exception))

    def test_block_rows(self):
        c = run_dsl("""
        size 8 8
        palette o #201722 ink
        palette s #e8b07a skin
        block 2 2
        > ss
        > ss
        """)
        self.assertEqual(c.get(2, 2), "s")
        self.assertEqual(c.get(3, 3), "s")


class TestGolden(unittest.TestCase):
    def test_hero32_validates(self):
        c = load_txt(os.path.join(ROOT, "sprites", "hero32", "hero32.txt"))
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        self.assertLessEqual(len(v.colors_used), 16)
        self.assertLessEqual(v.fingerprint["flat_h"], 0.38)
        iso = [m for m in v.warnings if m.startswith("isolated")]
        self.assertTrue(iso, "expected the 2 documented glint warnings")
        # every isolated key must be a glint
        import re
        keys = set(re.findall(r"([A-Za-z0-9])@\(", iso[0]))
        self.assertLessEqual(keys, {"w"}, f"unexpected strays: {keys}")

    def test_hero48_validates(self):
        c = load_txt(os.path.join(ROOT, "sprites", "hero48", "hero48.txt"))
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        self.assertLessEqual(len(v.colors_used), 16)
        self.assertLessEqual(v.fingerprint["flat_h"], 0.38)
        # adult read: shoulders wider than the head (arms + pauldrons out)
        self.assertGreater(v.fingerprint["shoulder_w"], v.fingerprint["head_w"])
        iso = [m for m in v.warnings if m.startswith("isolated")]
        self.assertTrue(iso, "expected the 2 documented glint warnings")
        import re
        keys = set(re.findall(r"([A-Za-z0-9])@\(", iso[0]))
        self.assertLessEqual(keys, {"w"}, f"unexpected strays: {keys}")

    def test_roundtrip(self):
        c = load_txt(os.path.join(ROOT, "sprites", "hero32", "hero32.txt"))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "rt.txt")
            c.save_txt(p)
            c2 = load_txt(p)
        self.assertEqual(c.rows(), c2.rows())
        self.assertEqual(c.palette, c2.palette)


class TestLight(unittest.TestCase):
    def test_figure_to_canvas(self):
        pal = {"o": "#201722", "s": "#e8b07a", "S": "#b0703f"}
        ramps = {"skin": ("s", "s", "S", "S")}
        fig = Figure((16, 16), pal, ramps, [
            Region("head", "skin", ((4, 3), (12, 3), (12, 11), (4, 11))),
        ])
        c = figure_to_canvas(fig, {"s": "S"})
        self.assertEqual((c.w, c.h), (16, 16))
        self.assertTrue(all(k in pal or k == "." for r in c.rows() for k in r))


class TestAnim(unittest.TestCase):
    def test_bob_and_gif(self):
        c = load_txt(os.path.join(ROOT, "sprites", "hero32", "hero32.txt"))
        frames = anim.idle_bob(c)
        self.assertEqual(len(frames), 2)
        self.assertGreater(len(c.diff(frames[1])), 0)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "idle.gif")
            anim.save_gif(frames, p, scale=2, durations=140)
            self.assertTrue(os.path.getsize(p) > 100)

    def test_walk_cycle_frames_and_timings(self):
        from pixellm import anim as _anim
        c = load_txt(os.path.join(ROOT, "sprites", "hero32", "hero32.txt"))
        frames = _anim.walk_cycle(c, _anim.shifted(c, 0, -1))
        self.assertEqual(len(frames), 4)
        self.assertEqual(_anim.WALK_DURATIONS, (120, 100, 120, 100))
        self.assertEqual(_anim.IDLE_DURATIONS, (220, 180))

    def test_blink_repaints_eyes(self):
        c = tiny()
        c.rect("s", 4, 4, 8, 4)
        c.px("o", 6, 5)
        frames = anim.blink(c, [(6, 5, "S")])
        self.assertEqual(frames[1].get(6, 5), "S")
        self.assertEqual(frames[0].get(6, 5), "o")

    def test_timings_cover_every_action(self):
        for action in ("idle", "walk", "blink", "attack", "hurt"):
            self.assertIn(action, anim.TIMINGS, f"no timing preset for {action}")
            durs = anim.TIMINGS[action]
            self.assertTrue(all(isinstance(d, int) and d > 0 for d in durs))

    def test_smear_stays_hard_edged(self):
        c = tiny()
        c.rect("s", 4, 4, 4, 8)
        c.auto_ink()
        m = anim.smear(c, 2, 0)
        # only keys already present, canvas unchanged in size
        self.assertEqual((m.w, m.h), (16, 16))
        allowed = set(c.palette) | {"."}
        self.assertTrue(all(k in allowed for r in m.rows() for k in r))
        # union of both frames: smear covers base and shifted silhouettes
        moved = anim.shifted(c, 2, 0)
        for y in range(16):
            for x in range(16):
                if c.grid[y][x] != "." or moved.grid[y][x] != ".":
                    self.assertNotEqual(m.grid[y][x], ".", (x, y))
        with self.assertRaises(ValueError):
            anim.smear(c, 0, 0)

    def test_take_hit_chains_blink_flash_base(self):
        c = tiny()
        c.rect("s", 4, 4, 8, 4)
        c.px("o", 6, 5)
        frames = anim.take_hit(c, [(6, 5, "S")], flash="w", dx=-1)
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[0].get(6, 5), "S")   # shut eye
        self.assertEqual(frames[1].get(4, 5), "w")   # flashed body, knocked back
        self.assertEqual(frames[1].get(5, 5), "o")   # ink eye rides along
        self.assertEqual(frames[2].rows(), c.rows())  # recover == base

    def test_save_onion_writes_strip(self):
        from PIL import Image
        c = tiny()
        c.rect("s", 4, 4, 4, 8)
        frames = [c, anim.shifted(c, 1, 0)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "onion.png")
            anim.save_onion(frames, p, scale=2)
            with Image.open(p) as im:
                self.assertEqual(im.size, (16 * 2 * 2, 16 * 2 + 16))
            with Image.open(os.path.join(d, "onion_1x.png")) as im:
                self.assertEqual(im.size, (16 * 2, 16))


class TestResearchWave(unittest.TestCase):
    def test_endesga16_preset(self):
        from pixellm import ENDESGA16
        self.assertEqual(len(ENDESGA16), 16)
        self.assertIn("o", ENDESGA16)
        import re
        for hx in ENDESGA16.values():
            self.assertTrue(re.fullmatch(r"#[0-9a-f]{6}", hx), hx)

    def test_ramp_hue_shifts(self):
        import colorsys
        from pixellm import ramp

        def hue(hx):
            r, g, b = (int(hx[i:i+2], 16)/255 for i in (1, 3, 5))
            return colorsys.rgb_to_hsv(r, g, b)[0]

        def dist(a, b):
            return min((a - b) % 1.0, (b - a) % 1.0)

        self.assertEqual(len(ramp("#3fa34d", 3)), 3)
        self.assertEqual(len(ramp("#3fa34d", 5)), 5)
        deep, shadow, base, light = ramp("#3fa34d", 4)
        self.assertEqual(base, "#3fa34d")
        # shadows drift cool (toward blue 0.63), lights drift warm (toward 0.13)
        self.assertLess(dist(hue(shadow), 0.63), dist(hue(base), 0.63))
        self.assertLess(dist(hue(light), 0.13), dist(hue(base), 0.13))

    def test_hex_and_gpl_import(self):
        from pixellm import load_hex, load_gpl
        with tempfile.TemporaryDirectory() as d:
            hp = os.path.join(d, "t.hex")
            with open(hp, "w") as f:
                f.write("#201722\n#e8b07a\n#b0703f\n")
            pal = load_hex(hp)
            self.assertEqual(len(pal), 3)
            self.assertIn("o", pal)
            gp = os.path.join(d, "t.gpl")
            with open(gp, "w") as f:
                f.write("GIMP Palette\nName: t\nColumns: 3\n#\n32 23 34 ink\n232 176 122 skin\n")
            pal2 = load_gpl(gp)
            self.assertEqual(len(pal2), 2)
            self.assertEqual(pal2["o"], "#201722")

    def test_selout_recolors_lit_sides(self):
        c = Canvas(10, 10, dict(HERO_PALETTE), dict(HERO_RAMPS))
        c.rect("s", 2, 2, 6, 6)
        c.auto_ink()
        n = c.selout()
        self.assertGreater(n, 0)
        # top/left silhouette ink takes the skin-deep tone, bottom stays ink
        self.assertEqual(c.get(4, 1), "S")
        self.assertEqual(c.get(1, 4), "S")
        self.assertEqual(c.get(4, 8), "o")

    def test_banding_fires_on_long_seam(self):
        pal = {"o": "#201722", "s": "#e8b07a", "S": "#b0703f"}
        c = Canvas(16, 16, pal)
        for y in range(16):
            for x in range(16):
                c.px("s" if x - y < 2 else "S", x, y)
        v = check(c)
        self.assertTrue(any("banding" in m for m in v.warnings), v.warnings)

    def test_fragmentation_fires_on_scatter(self):
        pal = {"o": "#201722", "r": "#c2304a"}
        c = Canvas(16, 16, pal)
        for i in range(11):  # spaced 3px trominoes: 11 form-clusters (>=3px)
            x, y = 4 * (i % 4), 3 * (i // 4)
            c.px("r", x, y)
            c.px("r", x + 1, y)
            c.px("r", x + 2, y)
        v = check(c)
        self.assertTrue(any("fragmentation" in m for m in v.warnings), v.warnings)

    def test_fragmentation_ignores_dust(self):
        # 1-2px bits belong to the isolated check (brute_v2 D: 23+4+4 + dust
        # read as 11 clusters — forms are 3, dust is noise, warn isolated).
        pal = {"o": "#201722", "r": "#c2304a"}
        c = Canvas(16, 16, pal)
        c.rect("r", 2, 2, 6, 4)  # one 24px form
        for i in range(11):  # 11 lone dots elsewhere
            c.px("r", (i * 5) % 16, 12 + (i // 8))
        v = check(c)
        self.assertFalse(any("fragmentation" in m for m in v.warnings),
                         v.warnings)
        self.assertTrue(any("isolated" in m for m in v.warnings), v.warnings)

    def test_size_based_budget(self):
        from pixellm import budget_for_size
        self.assertEqual(budget_for_size(16, 16), 12)
        self.assertEqual(budget_for_size(32, 32), 16)
        self.assertEqual(budget_for_size(48, 48), 24)
        pal = {"o": "#201722"}
        pal.update({chr(ord("a") + i): "#%02x1010" % (20 + i) for i in range(13)})
        c = Canvas(16, 16, pal)
        for i, k in enumerate([k for k in pal if k != "o"]):
            c.px(k, i, 0)
        v = check(c)  # auto budget 12 for 16px, 13 used
        self.assertTrue(any("color budget" in m for m in v.warnings), v.warnings)

    def test_sheet_writes_json_sidecar(self):
        import json
        from pixellm import save_sheet
        c = tiny()
        c.rect("s", 2, 2, 4, 4)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.png")
            save_sheet([c, c.clone()], p, scale=2, labels=["a", "b"])
            with open(os.path.join(d, "s.json")) as f:
                atlas = json.load(f)
        self.assertEqual(atlas["size"], [16, 16])
        self.assertEqual([f["label"] for f in atlas["frames"]], ["a", "b"])

    def test_human_face_window_renders_clean(self):
        from pixellm import HUMAN_32
        rows = [r for r in HUMAN_32.strip().splitlines()]
        self.assertEqual((len(rows[0]), len(rows)), (8, 6))
        c = tiny()
        c.ellipse("s", 2, 2, 12, 12)
        c.block(4, 4, HUMAN_32)
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        self.assertFalse(any("ragged" in m or "undefined" in m for m in v.warnings))

    def test_silhouette_exports_readable_shape(self):
        from PIL import Image
        c = tiny()
        c.ellipse("s", 2, 2, 12, 12)
        c.auto_ink()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sil.png")
            c.silhouette(p, scale=2)
            with Image.open(os.path.join(d, "sil_1x.png")) as im:
                one_size, one_colors = im.size, im.getcolors(maxcolors=10000)
            with Image.open(os.path.join(d, "sil_x2.png")) as im:
                big_size = im.size
        self.assertEqual(one_size, (16, 16))
        self.assertEqual(big_size, (32, 32))
        # silhouette is a single flat color + transparent
        self.assertTrue(one_colors and len(one_colors) <= 2)

    def test_hurt_flash_recolors_and_knocks_back(self):
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        c.auto_ink()
        hurt = anim.hurt_flash(c, flash="w", dx=-1)
        rows = hurt.rows()
        self.assertFalse(any("s" in r for r in rows))  # no base skin left
        self.assertTrue(any("o" in r for r in rows))   # outline preserved
        self.assertTrue(any("w" in r for r in rows))   # flashed
        # knocked back 1px: leftmost body column moved from 4 to 3
        self.assertEqual(hurt.get(3, 5), "w")

    def test_ink_ratio_scoped_to_bigger_sprites(self):
        pal = {"o": "#201722", "s": "#e8b07a"}
        small = Canvas(16, 16, pal)   # filled < 150: ring dominates, no nag
        small.rect("s", 2, 2, 12, 12)
        small.auto_ink()
        self.assertFalse(any("ink_ratio" in m for m in check(small).warnings))
        big = Canvas(32, 32, pal)     # filled >= 150 + interior ink: warns
        big.rect("s", 2, 2, 28, 28)
        big.auto_ink()
        for y in range(6, 27, 2):       # heavy interior outline scribble
            for x in range(4, 28):
                big.px("o", x, y)
        self.assertTrue(any("ink_ratio" in m for m in check(big).warnings))


class TestParts(unittest.TestCase):
    def _rows(self, text):
        return [r for r in text.strip().splitlines()]

    def _paste_on(self, text, base):
        from pixellm import PARTS_WINDOWS
        rows = self._rows(text)
        w = max(len(r) for r in rows)
        c = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
        c.rect(base, 0, 0, c.w, c.h)
        c.block(2, 2, text)
        return c

    def _isolated(self, canvas):
        import re
        out = []
        for m in check(canvas).warnings:
            if m.startswith("isolated"):
                out.extend(re.findall(r"([A-Za-z0-9])@\(", m))
        return out

    def test_windows_rectangular_and_legal(self):
        from pixellm import PARTS_WINDOWS
        allowed = set(HERO_PALETTE) | {"_", "."}
        self.assertGreaterEqual(len(PARTS_WINDOWS), 11)
        for name, text in sorted(PARTS_WINDOWS.items()):
            rows = self._rows(text)
            widths = {len(r) for r in rows}
            self.assertEqual(len(widths), 1, f"{name} ragged: {widths}")
            bad = {ch for r in rows for ch in r} - allowed
            self.assertEqual(bad, set(), f"{name} bad keys: {bad}")

    def test_symmetric_parts_mirror(self):
        from pixellm import (KID_32, ELDER_32, WOMAN_32, GOBLIN_32,
                             TRIM_BAND, TRIM_ARC, RIVETS_M)
        # KNIGHT_48 is verbatim from the hero48 golden (validated in-game,
        # asymmetric row included) — mirror is a design guideline, not law.
        for name, text in [("KID_32", KID_32), ("ELDER_32", ELDER_32),
                            ("WOMAN_32", WOMAN_32), ("GOBLIN_32", GOBLIN_32),
                            ("TRIM_BAND", TRIM_BAND),
                            ("TRIM_ARC", TRIM_ARC), ("RIVETS_M", RIVETS_M)]:
            for r in self._rows(text):
                self.assertEqual(r, r[::-1], f"{name} breaks mirror: {r!r}")

    def test_faces_render_clean(self):
        from pixellm import KID_32, ELDER_32, WOMAN_32
        for name, text in [("KID_32", KID_32), ("ELDER_32", ELDER_32),
                            ("WOMAN_32", WOMAN_32)]:
            c = self._paste_on(text, "s")
            v = check(c)
            self.assertTrue(v.ok, f"{name}: {v.warnings}")
            self.assertEqual(self._isolated(c), [], f"{name} strays")

    def test_knight_face_matches_golden(self):
        # KNIGHT_48 is verbatim from the validated hero48 golden: one edge
        # pixel joins the in-situ cheek mass, so on a bare test canvas it
        # reads as a single documented S (same category as glint keeps).
        from pixellm import KNIGHT_48
        c = self._paste_on(KNIGHT_48, "s")
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        self.assertEqual(self._isolated(c), ["S"])

    def test_goblin_eyes_are_documented_keeps(self):
        from pixellm import GOBLIN_32
        c = self._paste_on(GOBLIN_32, "s")
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        # red accent eyes only — tusks are connected 2px verticals, clean
        self.assertEqual(sorted(self._isolated(c)), ["R", "R"])

    def test_hands_render_clean(self):
        from pixellm import FIST_32, GRIP_32, OPEN_32
        for name, text in [("FIST_32", FIST_32), ("GRIP_32", GRIP_32),
                            ("OPEN_32", OPEN_32)]:
            c = self._paste_on(text, "s")
            v = check(c)
            self.assertTrue(v.ok, f"{name}: {v.warnings}")
            self.assertEqual(self._isolated(c), [], f"{name} strays")

    def test_trims_render_clean(self):
        from pixellm import TRIM_BAND, TRIM_ARC, RIVETS_M
        for name, text in [("TRIM_BAND", TRIM_BAND), ("TRIM_ARC", TRIM_ARC),
                            ("RIVETS_M", RIVETS_M)]:
            c = self._paste_on(text, "t")
            v = check(c)
            self.assertTrue(v.ok, f"{name}: {v.warnings}")
            self.assertEqual(self._isolated(c), [], f"{name} strays")


class TestProps(unittest.TestCase):
    def _rows(self, text):
        return [r for r in text.strip().splitlines()]

    def _isolated(self, canvas):
        import re
        out = []
        for m in check(canvas).warnings:
            if m.startswith("isolated"):
                out.extend(re.findall(r"([A-Za-z0-9])@\(", m))
        return out

    def _paste_bare(self, text):
        # props carry their own ink silhouette: paste on transparency
        from pixellm import PROPS_WINDOWS  # noqa: F401 (registry check below)
        rows = self._rows(text)
        w = max(len(r) for r in rows)
        c = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
        c.block(2, 2, text)
        return c

    def test_props_registered_and_legal(self):
        from pixellm import PROPS_WINDOWS
        allowed = set(HERO_PALETTE) | {"_", "."}
        self.assertGreaterEqual(len(PROPS_WINDOWS), 3)
        for name, text in sorted(PROPS_WINDOWS.items()):
            rows = self._rows(text)
            widths = {len(r) for r in rows}
            self.assertEqual(len(widths), 1, f"{name} ragged: {widths}")
            bad = {ch for r in rows for ch in r} - allowed
            self.assertEqual(bad, set(), f"{name} bad keys: {bad}")

    def test_props_render_clean(self):
        from pixellm import ROCK_8, BUSH_10, FLOWER_6
        for name, text in [("ROCK_8", ROCK_8), ("BUSH_10", BUSH_10),
                            ("FLOWER_6", FLOWER_6)]:
            c = self._paste_bare(text)
            v = check(c)
            self.assertTrue(v.ok, f"{name}: {v.warnings}")
            self.assertEqual(self._isolated(c), [], f"{name} strays")


class TestFix(unittest.TestCase):
    def test_fix_fills_interior_hole(self):
        from pixellm import fix
        c = tiny()
        c.rect("s", 4, 4, 6, 6)
        c.px(".", 7, 7)  # punched hole, fully surrounded by s
        r = fix(c)
        self.assertEqual(r["fixed"].get("holes_filled"), 1)
        self.assertEqual(c.get(7, 7), "s")

    def test_fix_keeps_eyes_and_glints(self):
        from pixellm import fix
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        c.px("o", 6, 5)
        c.px("w", 9, 9)
        r = fix(c)
        self.assertEqual(c.get(6, 5), "o")
        self.assertEqual(c.get(9, 9), "w")
        self.assertEqual(r["fixed"], {})

    def test_fix_aggressive_absorbs_stray(self):
        from pixellm import fix
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        c.px("S", 5, 6)
        c.px("S", 4, 6)   # S pair: only the T stray below is ambiguous ...
        c.px("T", 6, 6)   # ... neighbours split 3x s vs 1x S: default keeps it
        r = fix(c, aggressive=False)
        self.assertEqual(c.get(6, 6), "T")
        r = fix(c, aggressive=True)
        self.assertEqual(r["fixed"].get("absorbed_strays"), 1)
        self.assertEqual(c.get(6, 6), "s")

    def test_fix_suggests_merges_without_applying(self):
        from pixellm import fix
        pal = dict(HERO_PALETTE)
        c = Canvas(16, 16, pal, HERO_RAMPS)
        keys = [k for k in sorted(pal) if k != "o"][:13]  # 13 > budget 12
        for i, k in enumerate(keys):
            c.px(k, 2 * (i % 8), 2 * (i // 8))  # spaced: no painted neighbours
        before = c.rows()
        r = fix(c)
        self.assertEqual(c.rows(), before)  # nothing auto-merged
        self.assertTrue(r["suggested_merges"])
        frm, to, _d = r["suggested_merges"][0]
        self.assertIn(frm, keys)
        self.assertNotEqual(frm, to)

    def test_fix_is_idempotent_on_goldens(self):
        from pixellm import fix, load_txt
        import os
        names = ("hero32", "hero48", "goblin32", "slime16", "npc48",
                 "potion16", "gem16", "picoslime16")
        seen = 0
        for name in names:
            p = os.path.join(ROOT, "sprites", name, name + ".txt")
            if not os.path.exists(p):
                continue
            seen += 1
            c = load_txt(p)
            before = c.rows()
            r = fix(c)
            self.assertEqual(c.rows(), before, f"{name} changed by fix()")
            self.assertEqual(r["fixed"], {}, f"{name} unexpected fixes")
        self.assertGreater(seen, 0, "no golden sprites found")

    def test_fix_cli_writes_output(self):
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "s.txt")
            out = os.path.join(d, "fixed.txt")
            c = tiny()
            c.rect("s", 4, 4, 6, 6)
            c.px(".", 7, 7)
            c.save_txt(src)
            rc = main(["fix", src, "--out", out])
            self.assertEqual(rc, 0)
            c2 = load_txt(out)
            self.assertEqual(c2.get(7, 7), "s")


class TestTiles(unittest.TestCase):
    def test_mask_bits(self):
        from pixellm import mask_at, N, E, S, W
        solid = lambda x, y: (x, y) in {(1, 1), (1, 0), (2, 1)}
        self.assertEqual(mask_at(solid, 1, 1), N | E)
        self.assertEqual(mask_at(solid, 5, 5), 0)
        # out of bounds counts as air: corner sees right+down only
        tiny = lambda x, y: (x, y) == (0, 0) or (x, y) == (1, 0) or (x, y) == (0, 1)
        self.assertEqual(mask_at(tiny, 0, 0), E | S)

    def test_blob_masks(self):
        from pixellm import blob_to_masks
        m = blob_to_masks(["...", ".X.", "..."])
        self.assertEqual(m[1][1], 0)
        self.assertEqual(m[0][0], -1)
        # 3x3 solid: center sees all neighbours, corners see two
        m2 = blob_to_masks(["XXX", "XXX", "XXX"])
        self.assertEqual(m2[1][1], 15)
        self.assertEqual([m2[0][0], m2[2][0], m2[0][2], m2[2][2]],
                         [6, 3, 12, 9])

    def test_grass_set_complete_and_clean(self):
        from pixellm import grass_set, HERO_PALETTE, HERO_RAMPS, check
        ts = grass_set(HERO_PALETTE, fill="t", edge="T", dark="c", tuft="T")
        self.assertEqual(sorted(ts), list(range(16)))
        for mask, c in ts.items():
            self.assertEqual((c.w, c.h), (16, 16), f"mask {mask}")
            v = check(c)
            self.assertTrue(v.ok, f"mask {mask}: {v.warnings}")
            iso = [m for m in v.warnings if m.startswith("isolated")]
            self.assertEqual(iso, [], f"mask {mask} strays: {iso}")

    def test_grass_set_rejects_unknown_keys(self):
        from pixellm import grass_set, HERO_PALETTE
        with self.assertRaises(KeyError):
            grass_set(HERO_PALETTE, fill="t", edge="ZZZ")

    def test_assemble_size_and_palette(self):
        from pixellm import grass_set, assemble, HERO_PALETTE
        ts = grass_set(HERO_PALETTE)
        img, used = assemble(["ggg", "ggg"], {"g": ts})
        self.assertEqual(img.size, (3 * 16, 2 * 16))
        self.assertTrue(used <= set(HERO_PALETTE), used)
        with self.assertRaises(ValueError):
            assemble(["gz"], {"g": ts})

    def test_place_clips(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, place, grass_set
        from PIL import Image
        ts = grass_set(HERO_PALETTE)
        base = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        c = Canvas(4, 4, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 0, 0, 4, 4)
        place(base, c, 30, 30)  # mostly out of bounds: must not crash
        self.assertEqual(base.getpixel((31, 31))[:3], (232, 176, 122))

    def test_scene_palette_check(self):
        from pixellm import scene_palette_check, HERO_PALETTE
        self.assertEqual(scene_palette_check({"s", "S"}, HERO_PALETTE), [])
        bad = scene_palette_check({"s", "Q"}, HERO_PALETTE)
        self.assertTrue(any("undefined" in m for m in bad))
        many = scene_palette_check(set("abcdefghijklmnop"), HERO_PALETTE,
                                   budget=4)
        self.assertTrue(any("budget" in m for m in many))


class TestReview(unittest.TestCase):
    def _clean(self):
        # minimal clean sprite: no unused keys, no strays, symmetric,
        # and no long straight runs (a plain rect trips flat_h: the
        # silhouette edge itself reads as a ruler-straight boundary)
        pal = {"o": "#201722", "s": "#e8b07a", "S": "#b0703f"}
        c = Canvas(16, 16, pal)
        c.diamond("s", 8, 8, 5)
        c.auto_ink()
        return c

    def test_verdict_keep_on_clean(self):
        from pixellm import review
        rep = review(self._clean())
        self.assertEqual(rep["verdict"]["verdict"], "keep")
        self.assertEqual(rep["verdict"]["fix_list"], [])
        self.assertTrue(rep["ok"])

    def test_verdict_fix_names_stray_pixel(self):
        from pixellm import review
        c = self._clean()
        c.px("S", 14, 14)  # lone stray in empty space
        rep = review(c)
        self.assertEqual(rep["verdict"]["verdict"], "fix")
        joined = "\n".join(rep["verdict"]["fix_list"])
        self.assertIn("(14, 14)", joined)

    def test_verdict_redo_on_hard_break(self):
        from pixellm import review
        pal = {"o": "#201722"}
        pal.update({chr(ord("a") + i): "#%02x1010" % (20 + i) for i in range(13)})
        from pixellm import Canvas
        c = Canvas(16, 16, pal)
        for i, k in enumerate([k for k in pal if k != "o"]):
            c.px(k, i % 16, i // 8)
        rep = review(c)
        self.assertEqual(rep["verdict"]["verdict"], "redo")
        self.assertTrue(any("color budget" in m
                            for m in rep["verdict"]["structural"]))

    def test_outline_departures_flag_non_ink_rim(self):
        from pixellm import review
        c = self._clean()
        # recolor one silhouette-edge ink pixel to an unlisted tone
        fouled = False
        for y in range(c.h):
            for x in range(c.w):
                if c.grid[y][x] == "o":
                    c.grid[y][x] = "S"
                    fouled = True
                    fx, fy = x, y
                    break
            if fouled:
                break
        rep = review(c)
        deps = rep["sections"]["house_style"]["outline_departures"]
        self.assertTrue(any((d["x"], d["y"]) == (fx, fy) for d in deps))

    def test_selout_deep_tone_passes_outline(self):
        from pixellm import review, Canvas
        pal = {"o": "#201722", "s": "#e8b07a", "S": "#b0703f"}
        c = Canvas(16, 16, pal, {"s": "S"})
        c.rect("s", 4, 4, 8, 8)
        c.auto_ink()
        found = False
        for y in range(c.h):
            for x in range(c.w):
                if c.grid[y][x] == "o":
                    # paint a connected deep-tone band over the ring
                    c.grid[y][x] = "S"
                    if x + 1 < c.w:
                        c.grid[y][x + 1] = "S"
                    found = (x, y)
                    break
            if found:
                break
        rep = review(c)
        deps = rep["sections"]["house_style"]["outline_departures"]
        self.assertFalse(any((d["x"], d["y"]) == found for d in deps),
                         f"selout-style deep tone flagged: {deps}")

    def test_drift_notes_on_moved_frames(self):
        from pixellm import review, anim
        c = self._clean()
        moved = anim.shifted(c, 0, 2)
        rep = review(c, [moved])
        notes = rep["sections"]["technical"]["drift_notes"]
        self.assertTrue(any("ground line" in m for m in notes), notes)
        rep2 = review(c, [c.clone()])
        self.assertEqual(rep2["sections"]["technical"]["drift_notes"], [])

    def test_house_map_and_off_house(self):
        from pixellm import review
        c = self._clean()
        rep = review(c)
        mapping = {m["key"]: (m["house"], m["dist"])
                   for m in rep["sections"]["palette"]["house_map"]}
        self.assertEqual(mapping["s"][0], "s")
        self.assertEqual(mapping["s"][1], 0)
        self.assertEqual(rep["sections"]["palette"]["off_house"], [])
        pal = dict(c.palette)
        pal["Q"] = "#ff00ff"
        from pixellm import Canvas
        c2 = Canvas(16, 16, pal, c.ramps)
        c2.rect("s", 4, 4, 6, 6)
        c2.px("Q", 6, 6)
        c2.auto_ink()
        rep2 = review(c2)
        self.assertIn("Q", rep2["sections"]["palette"]["off_house"])

    def test_goldens_never_redo(self):
        import os
        from pixellm import review, load_txt
        names = [n for n in ("hero32", "hero48", "goblin32", "slime16",
                            "npc48", "potion16", "gem16")
                 if os.path.exists(os.path.join(ROOT, "sprites", n, n + ".txt"))]
        self.assertTrue(names, "no golden sprites found")
        for name in names:
            c = load_txt(os.path.join(ROOT, "sprites", name, name + ".txt"))
            rep = review(c)
            self.assertIn(rep["verdict"]["verdict"], ("keep", "fix"),
                          f"{name} redo: {rep['verdict']}")

    def test_cli_review_exit_codes(self):
        import json as _json
        import tempfile
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            ok_p = os.path.join(d, "ok.txt")
            c = self._clean()
            c.save_txt(ok_p)
            self.assertEqual(main(["review", ok_p]), 0)
            bad_p = os.path.join(d, "bad.txt")
            c2 = self._clean()
            c2.px("S", 14, 14)
            c2.save_txt(bad_p)
            self.assertEqual(main(["review", bad_p]), 1)
            out = main(["review", bad_p, "--json"])
            self.assertEqual(out, 1)  # prints json, same exit code

    def test_off_house_appears_in_fix_list(self):
        from pixellm import review, Canvas
        pal = dict(self._clean().palette)
        pal["Q"] = "#ff00ff"
        c = Canvas(16, 16, pal, self._clean().ramps)
        c.diamond("s", 8, 8, 5)
        c.px("Q", 8, 8)
        c.auto_ink()
        rep = review(c)
        self.assertEqual(rep["verdict"]["verdict"], "fix")
        joined = "\n".join(rep["verdict"]["fix_list"])
        self.assertIn("Q", joined)

    def test_txt_round_trips_ramps(self):
        import tempfile, os
        from pixellm import Canvas, load_txt
        from pixellm.style import HERO_RAMPS
        c = self._clean()
        c.ramps.update({k: v for k, v in HERO_RAMPS.items()
                        if k in c.palette})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.txt")
            c.save_txt(p)
            c2 = load_txt(p)
            self.assertEqual(c2.ramps.get("s"), c.ramps.get("s"))
            self.assertEqual(c2.rows(), c.rows())


class TestV05(unittest.TestCase):
    def test_block_accepts_list(self):
        c = tiny()
        c.block(2, 2, ["ss", "ss"])
        self.assertEqual(c.get(2, 2), "s")
        c.block_mirror(8, 2, 5, ["sS", "Ss"])
        self.assertEqual(c.get(2, 5), "s")

    def test_ellipse_clips_oob(self):
        c = tiny()
        c.ellipse("s", -4, -4, 8, 8)  # must clip, not IndexError
        c.ellipse("s", 12, 12, 8, 8)
        c.ellipse("s", 14, 14, 8, 8, fill=False)
        self.assertTrue(c.filled() >= 0)

    def test_keeps_silence_named_singles(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.px("R", 13, 13)  # deliberate accent
        v = check(c)
        self.assertTrue(any("isolated" in m for m in v.warnings))
        v2 = check(c, keeps=("o", "w", "R"))
        self.assertFalse(any("R@(13,13)" in m for m in v2.warnings),
                         v2.warnings)

    def test_effect_mode_relaxes_scatter(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 6, 6)
        for i in range(12):
            c.px("w", (i * 3) % 16, 10 + (i // 8))
        v = check(c)
        self.assertTrue(any("isolated" in m for m in v.warnings))
        v2 = check(c, effect=True)
        self.assertFalse(any("isolated" in m for m in v2.warnings),
                         v2.warnings)

    def test_ink_boundary_rounds(self):
        # f7: raw 0.353 must not print as "0.35 > 0.35"
        from pixellm import Canvas, check
        pal = {"o": "#201722", "s": "#e8b07a"}
        c = Canvas(24, 32, pal)
        c.rect("s", 2, 2, 20, 28)
        c.rect("o", 2, 2, 20, 1)
        v = check(c)
        for m in v.warnings:
            if m.startswith("ink_ratio"):
                self.assertIn(".", m.split()[1])
                self.assertEqual(len(m.split()[1].split(".")[1]), 3)

    def test_gif_transparent_and_atlas(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        from pixellm import save_gif
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.gif")
            save_gif([c, c], p, 2, [100, 200], bg=None,
                     tags=["contact", "passing"])
            self.assertTrue(os.path.exists(p))
            aj = json.load(open(p.replace(".gif", ".json")))
            self.assertEqual(aj["bg"], None)
            self.assertEqual(aj["frames"][0]["tag"], "contact")

    def test_registration_scores_still_feet(self):
        from pixellm import anim
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        moved = anim.shifted(c, 0, 2)
        r = anim.registration([c, moved])
        self.assertFalse(r["ok"])
        self.assertEqual(r["ground_drift"], 2)
        r2 = anim.registration([c, c.clone()])
        self.assertTrue(r2["ok"])

    def test_arc_trail_and_lag(self):
        from pixellm import anim
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        t = anim.arc_trail(c, [(2, 2), (10, 10)], "w", "o", width=1)
        self.assertEqual((t.w, t.h), (16, 16))
        l = anim.lagged(c, {"s"}, 1, 0)
        self.assertEqual((l.w, l.h), (16, 16))

    def test_onion_markers(self):
        import tempfile, os
        from pixellm import anim
        c = tiny()
        c.rect("s", 4, 4, 8, 8)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "o.png")
            anim.save_onion([c, c], p, 2, markers=[[(4, 4, "#ff0000")],
                                                  [(5, 5, "#00ff00")]])
            self.assertTrue(os.path.exists(p))

    def test_heavy_timing_exists(self):
        from pixellm import anim
        self.assertEqual(len(anim.TIMINGS["heavy"]), 8)
        self.assertEqual(anim.TIMINGS["heavy"][2], 70)  # smear slot

    def test_new_parts_clean(self):
        from pixellm import (PROFILE_32, FIST_24, GRIP_24, AXE_16, SWORD_16,
                             SPEAR_16, PARTS_INFO)
        self.assertEqual(len(PARTS_INFO["PROFILE_32"]), 3)
        for name, text in [("PROFILE_32", PROFILE_32),
                           ("FIST_24", FIST_24), ("GRIP_24", GRIP_24),
                           ("AXE_16", AXE_16), ("SWORD_16", SWORD_16),
                           ("SPEAR_16", SPEAR_16)]:
            rows = [r for r in text.strip().splitlines()]
            self.assertEqual(len({len(r) for r in rows}), 1, name)
        # pasted-clean (same bar as TestParts faces)
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        for text in (PROFILE_32, FIST_24, AXE_16, SWORD_16, SPEAR_16):
            rows = text.strip().splitlines()
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc)
            self.assertTrue(v.ok)
            self.assertFalse(any("@" in m and "isolated" in m
                                 for m in v.warnings), (text, v.warnings))

    def test_cli_new_scaffold(self):
        import tempfile, os
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "brute.py")
            self.assertEqual(main(["new", "brute", "--size", "24", "32",
                                  "--out", out]), 0)
            src = open(out).read()
            self.assertIn('if __name__ == "__main__":', src)

    def test_cli_keeps_and_effect(self):
        import tempfile, os
        from pixellm.__main__ import main
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.txt")
            c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
            c.rect("s", 2, 2, 8, 8)
            c.px("R", 13, 13)
            c.save_txt(p)
            self.assertEqual(main(["check", p, "--keeps", "o", "w", "R"]), 0)
            self.assertEqual(main(["review", p, "--keeps", "o", "w", "R"]), 1)
            self.assertEqual(main(["check", p, "--effect"]), 0)


class TestV07(unittest.TestCase):
    def test_house_review_endesga_natives(self):
        from pixellm import Canvas, ENDESGA16, review
        c = Canvas(24, 24, ENDESGA16)
        c.rect("s", 4, 4, 12, 12)   # slate
        c.px("a", 8, 8)             # aqua accent
        c.auto_ink()
        base = review(c)
        self.assertTrue(base["verdict"]["off_house"],
                        "HERO-house review must flag endesga natives")
        housed = review(c, house="endesga")
        self.assertEqual(housed["verdict"]["off_house"], [])
        self.assertIn(housed["verdict"]["verdict"], ("keep", "fix"))
        with self.assertRaises(ValueError):
            review(c, house="nope")

    def test_shared_cast_unused_is_note(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        v = check(c)
        self.assertTrue(any(m.startswith("NOTE unused") for m in v.warnings),
                        v.warnings)
        # house subset (fewer keys, same hexes) is also a shared cast
        sub = {k: HERO_PALETTE[k] for k in ("o", "s", "S", "w")}
        from pixellm import Canvas as C2
        cs = C2(16, 16, sub)
        cs.rect("s", 2, 2, 8, 8)
        cs.auto_ink()
        vs = check(cs, house="hero")
        self.assertTrue(any(m.startswith("NOTE unused") for m in vs.warnings),
                        vs.warnings)
        # mixed palette (non-house key present): real warning, never NOTE
        from pixellm import Canvas as C
        c2 = C(16, 16, {"o": "#201722", "s": "#e8b07a", "Q": "#ff00ff"})
        c2.rect("s", 2, 2, 8, 8)
        v2 = check(c2)
        self.assertTrue(any(m.startswith("unused palette keys")
                            for m in v2.warnings))
        self.assertFalse(any(m.startswith("NOTE unused") for m in v2.warnings))

    def test_did_you_mean(self):
        from pixellm import Canvas, HERO_PALETTE
        c = Canvas(8, 8, HERO_PALETTE)
        with self.assertRaises(KeyError) as ctx:
            c.px("O", 1, 1)
        self.assertIn("'o'", str(ctx.exception))

    def test_as_rows(self):
        from pixellm import as_rows
        self.assertEqual(as_rows("ab\ncd"), ["ab", "cd"])
        self.assertEqual(as_rows(["ab", "cd"]), ["ab", "cd"])
        self.assertEqual(as_rows(("ab",)), ["ab"])
        # the shred pattern: iterating a window yields chars; as_rows on a
        # joined char stream stays explicit instead of silently 1-wide
        self.assertEqual(as_rows("\n".join(list("AXE_16")))[0], "A")

    def test_load_keeps(self):
        import tempfile, os
        from pixellm import load_keeps
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "brute.keeps")
            with open(p, "w") as f:
                f.write("# runes and sparks\nR\ny\n\n")
            self.assertEqual(load_keeps(p), ("R", "y"))
            bad = os.path.join(d, "bad.keeps")
            with open(bad, "w") as f:
                f.write("RR\n")
            with self.assertRaises(ValueError):
                load_keeps(bad)

    def test_dry_run_changes_nothing(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, fix
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.px("T", 13, 13)  # stray with no same-key neighbour
        c.px(".", 5, 5)    # interior hole seed? (needs enclosure; harmless)
        before = c.rows()
        depth = c.history_depth()
        r = fix(c, aggressive=True, dry_run=True)
        self.assertEqual(c.rows(), before)
        self.assertEqual(c.history_depth(), depth)
        self.assertTrue(r["fixed"], "dry run must still report what WOULD change")

    def test_complete_lists_every_stray(self):
        from pixellm import Canvas, check
        pal = {"o": "#201722"}
        pal.update({chr(ord("a") + i): "#%02x1010" % (30 + i)
                    for i in range(20)})
        c = Canvas(24, 24, dict(list(pal.items())[:16]))
        import itertools
        keys = [k for k in c.palette if k != "o"][:14]
        for i, k in enumerate(keys):
            c.px(k, 2 + (i % 7) * 3, 2 + (i // 7) * 3)
        v = check(c, max_colors=99)
        iso = [m for m in v.warnings if m.startswith("isolated")]
        self.assertTrue(iso and "..." in iso[0])
        v2 = check(c, max_colors=99, complete=True)
        iso2 = [m for m in v2.warnings if m.startswith("isolated")][0]
        self.assertNotIn("...", iso2)
        self.assertIn("a@(2,2)", iso2)

    def test_merge_floor_blocks_absurd(self):
        from pixellm import suggest_merges, Canvas
        pal = {"o": "#201722", "f": "#ffa300", "y": "#ffec27"}
        c = Canvas(8, 8, pal)
        c.px("f", 1, 1)
        c.px("f", 2, 2)
        c.px("y", 5, 5)
        self.assertEqual(suggest_merges(c, 1), [], "82.8 dist must not suggest")
        got = suggest_merges(c, 1, min_dist=200)[0][:2]
        self.assertEqual(set(got), {"f", "y"})

    def test_folder_review_rollup(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        from pixellm.__main__ import main
        from pixellm.review import review_folder
        with tempfile.TemporaryDirectory() as d:
            for i, n in enumerate(("a", "b")):
                c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
                c.rect("s", 2 + i, 2, 8, 8)
                c.auto_ink()
                c.save_txt(os.path.join(d, f"f{i}.txt"))
            with open(os.path.join(d, "timings.json"), "w") as fh:
                json.dump({"preset": "idle"}, fh)
            rep = review_folder(d)
            self.assertEqual(len(rep["frames"]), 2)
            self.assertIn("registration", rep)
            self.assertIn("loop_seam", rep["motion"])
            self.assertEqual(rep["timing"]["preset"], "idle")
            self.assertTrue(rep["timing"]["length_ok"])
            self.assertEqual(main(["review", d]), 0 if rep["verdict"] == "keep" else 1)
            js = main(["review", d, "--json"])
            self.assertEqual(js, 0 if rep["verdict"] == "keep" else 1)

    def test_per_region_ink(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        v = check(c)
        self.assertIn("ink_edge_ratio", v.fingerprint)
        self.assertIn("ink_core_ratio", v.fingerprint)
        e = v.fingerprint["ink_edge_ratio"]
        self.assertGreaterEqual(e, 0)

    def test_motion_report(self):
        from pixellm import anim, Canvas, HERO_PALETTE, HERO_RAMPS
        a = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        a.rect("s", 2, 2, 6, 6)
        a.auto_ink()
        b = anim.shifted(a, 2, 0)
        c = anim.shifted(a, 5, 0)
        m = anim.motion_report([a, b, c], tips=[(5, 5), (7, 5), (10, 5)])
        self.assertEqual(len(m["diffs"]), 2)
        self.assertEqual(m["holds"], [])
        self.assertFalse(m["loop_seam"]["closed"])
        self.assertEqual(len(m["spacing"]), 3)
        self.assertEqual(len(m["easing"]), 3)
        self.assertIn(m["anticipation"]["impact_frame"], (1, 2))
        same = anim.motion_report([a, a.clone()])
        self.assertEqual(same["holds"], [1])
        self.assertTrue(same["loop_seam"]["closed"])

    def test_window_keeps(self):
        from pixellm import window_keeps, PARTS_KEEPS, PARTS_MOUNT, PARTS_WINDOWS
        self.assertEqual(window_keeps("GOBLIN_32"), ("o", "R", "w"))
        self.assertEqual(window_keeps("GOBLIN_32", "WOMAN_32"),
                         ("o", "R", "w"))
        with self.assertRaises(KeyError):
            window_keeps("NOPE_32")
        for name in PARTS_WINDOWS:
            self.assertIn(name, PARTS_MOUNT, f"{name} missing mount")
            self.assertIn(name, PARTS_KEEPS, f"{name} missing keeps")
        self.assertIn("facing", PARTS_MOUNT["AXE_16"])

    def test_knight_face_alias(self):
        from pixellm import KNIGHT_FACE, KNIGHT_48
        self.assertIs(KNIGHT_FACE, KNIGHT_48)

    def test_robe_is_tapered_and_clean(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)
        c.robe("t", 10, 21, 14, 10)
        w_top = sum(1 for x in range(32) if c.grid[14][x] == "t")
        w_bot = sum(1 for x in range(32) if c.grid[22][x] == "t")
        self.assertGreater(w_bot, w_top, "robe must flare, never tube")
        c.auto_ink()
        v = check(c, keeps=("T",))
        self.assertTrue(v.ok)

    def test_helpers_deterministic_and_closed(self):
        from pixellm import anim, Canvas, HERO_PALETTE, HERO_RAMPS
        base = Canvas(24, 24, HERO_PALETTE, HERO_RAMPS)
        base.rect("s", 8, 8, 8, 8)
        base.auto_ink()
        for maker in (lambda: anim.projectile(base, [(4, 4), (18, 18)], "m", "w", "M"),
                      lambda: anim.burst(base, 12, 12, 5, "w", "R", "m"),
                      lambda: anim.mote_field(base, "w", 6, 12, 12, 2, 6, 0.5, seed=7),
                      lambda: anim.flash_slab(base),
                      lambda: anim.ground_shadow(24, 24, HERO_PALETTE, "c", 12, 23, 10)):
            out = maker()
            self.assertEqual((out.w, out.h), (24, 24))
            bad = {k for r in out.rows() for k in r
                   if k != "." and k not in base.palette}
            self.assertEqual(bad, set())
        twice = anim.flip_figure(anim.flip_figure(base))
        pos = lambda c: {(x, y) for y in range(c.h) for x in range(c.w)
                         if c.grid[y][x] != "."}
        self.assertEqual(pos(twice), pos(base),
                         "double mirror restores geometry (colors: first pass)")
        m1 = anim.mote_field(base, "w", 6, 12, 12, 2, 6, 0.5, seed=7)
        m2 = anim.mote_field(base, "w", 6, 12, 12, 2, 6, 0.5, seed=7)
        self.assertEqual(m1.rows(), m2.rows(), "seeded motes must be deterministic")
        ff = anim.flip_figure(base)
        self.assertEqual(ff.w, base.w)
        # mirror geometry: leftmost painted x maps to mirrored rightmost
        cells = lambda c: [(x, y) for y in range(c.h) for x in range(c.w)
                           if c.grid[y][x] != "."]
        bw = max(x for x, y in cells(base))
        fw = max(x for x, y in cells(ff))
        self.assertEqual(fw, base.w - 1 - min(x for x, y in cells(base)))

    def test_house_ramps_valid(self):
        from pixellm.style import (PICO8_RAMPS, SWEETIE16_RAMPS,
                                  ENDESGA16_RAMPS, PICO8, SWEETIE16,
                                  ENDESGA16, luminance, HOUSE_RAMPS)
        for name, pal, r in (("pico", PICO8, PICO8_RAMPS),
                             ("sweetie", SWEETIE16, SWEETIE16_RAMPS),
                             ("endesga", ENDESGA16, ENDESGA16_RAMPS)):
            for k, v in r.items():
                self.assertIn(v, pal, f"{name}:{k}->{v} outside palette")
                self.assertLess(luminance(pal[v]), luminance(pal[k]),
                                f"{name}:{k}->{v} not darker")
            self.assertIs(HOUSE_RAMPS[name], r)

    def test_sheet_padding_rects(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, save_sheet
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.png")
            save_sheet([c, c], p, 2, labels=["a", "b"], padding=1)
            aj = json.load(open(p.replace(".png", ".json")))
            self.assertEqual(aj["meta"]["spacing"], 1)
            self.assertEqual(aj["frames"][0]["rect"], [0, 0, 16, 16])
            self.assertEqual(aj["frames"][1]["rect"], [17, 0, 16, 16])

    def test_transparent_default(self):
        import tempfile, os
        from PIL import Image
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, save_gif
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.gif")
            save_gif([c], p, 2, 140)
            with Image.open(p) as im:
                im.load()
                self.assertIn("transparency", im.info)

    def test_version_flag(self):
        from pixellm.__main__ import main
        import pixellm
        self.assertEqual(main(["--version"]), 0)
        self.assertTrue(pixellm.__version__.startswith("1."))

    def test_new_anim_scaffold_runs(self):
        import tempfile, os, subprocess, sys
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "mage_anim.py")
            rc = main(["new-anim", "mage", "--size", "24", "32",
                       "--frames", "gather", "channel", "release",
                       "--timings", "cast", "--out", out])
            self.assertEqual(rc, 0)
            src = open(out).read()
            self.assertIn("__main__", src)
            self.assertIn("registration", src)
            self.assertIn("timings.json", src)
            env = dict(os.environ)
            env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
            r = subprocess.run([sys.executable, out], capture_output=True,
                               text=True, cwd=d, env=env, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            self.assertTrue(os.path.exists(os.path.join(d, "sprites", "mage")))

    def test_watch_py_requires_exec(self):
        import tempfile, os
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.py")
            open(p, "w").write("print('hi')\n")
            self.assertEqual(main(["watch", p]), 2)

    def test_new_parts_mounts(self):
        from pixellm import (HAND_16, FOOT_16, STAFF_16, GEM_16,
                             PARTS_WINDOWS, PARTS_INFO, PARTS_MOUNT,
                             window_keeps, remap_window,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PARTS_WINDOWS), 43)
        for name in ("HAND_16", "FOOT_16", "STAFF_16", "GEM_16"):
            self.assertIn(name, PARTS_MOUNT)
            self.assertIn(name, PARTS_INFO)
        for name, text in (("HAND_16", HAND_16), ("FOOT_16", FOOT_16),
                           ("STAFF_16", STAFF_16), ("GEM_16", GEM_16)):
            self.assertIn(name, PARTS_INFO)
            self.assertIn(name, PARTS_MOUNT)
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc)
            self.assertTrue(v.ok)
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))


    def test_remap_window_measured_triple(self):
        import math
        from pixellm import remap_window, PROFILE_32, ENDESGA16
        # HERO skin ramp -> ENDESGA natives, rgb dists measured small
        rows = remap_window(PROFILE_32, {"s": "e", "S": "c", "d": "b",
                                         "o": "o"})
        self.assertEqual(len(rows), len(PROFILE_32.strip().splitlines()))
        def rgb(h):
            h = h.lstrip("#")
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        from pixellm import HERO_PALETTE
        for a, b in (("s", "e"), ("S", "c"), ("d", "b")):
            self.assertLess(math.dist(rgb(HERO_PALETTE[a]), rgb(ENDESGA16[b])),
                            60.0, (a, b))
        self.assertTrue(any("e" in r for r in rows))
        # '_' and '.' pass through untouched
        self.assertEqual(remap_window(["_s.", "s_"], {"s": "e"}),
                         ["_e.", "e_"])


class TestV06(unittest.TestCase):
    def test_atlas_v2_fields(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, save_gif
        from pixellm import save_sheet
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        with tempfile.TemporaryDirectory() as d:
            g = os.path.join(d, "a.gif")
            save_gif([c, c], g, 2, [100, 200], bg=None,
                     tags=["anticipation", "impact"])
            aj = json.load(open(g.replace(".gif", ".json")))
            self.assertEqual(aj["meta"]["version"], "pixellm-atlas-1")
            self.assertIn("frameTags", aj)
            self.assertEqual(aj["frameTags"],
                             [{"name": "anticipation", "from": 0, "to": 0},
                              {"name": "impact", "from": 1, "to": 1}])
            for fr in aj["frames"]:
                self.assertFalse(fr["rotated"])
                self.assertFalse(fr["trimmed"])
                self.assertIn("spriteSourceSize", fr)
            s = os.path.join(d, "s.png")
            save_sheet([c, c], s, 2, labels=["idle", "idle"])
            sj = json.load(open(s.replace(".png", ".json")))
            self.assertEqual(sj["meta"]["version"], "pixellm-atlas-1")
            self.assertEqual(sj["frameTags"],
                             [{"name": "idle", "from": 0, "to": 1}])

    def test_mask47_table_is_47(self):
        from pixellm import tiles
        self.assertEqual(len(tiles._BLOB47_INDEX), 47)
        self.assertEqual(sorted(tiles._BLOB47_INDEX.values()),
                         list(range(47)))
        # gated corners: diagonal-only touch is NOT the corner variant
        iso = tiles.mask47(lambda dx, dy: (dx, dy) == (1, -1), 0, 0)
        full = tiles.mask47(lambda dx, dy: True, 0, 0)
        self.assertNotEqual(iso, full)
        self.assertEqual(full, 46)

    def test_seam_test_finds_island_hole_notch(self):
        from pixellm import seam_test
        self.assertTrue(any("island" in m
                            for m in seam_test(["...", "...", ".g.",
                                               "...", "..."])))
        self.assertTrue(any("hole" in m
                            for m in seam_test(["ggg", "g.g", "ggg"])))
        self.assertTrue(any("diagonal-only" in m
                            for m in seam_test(["g..", ".g.", "..g"])))
        self.assertFalse(any("island" in m or "hole" in m
                             for m in seam_test(["gg", "gg"])))

    def test_dsl_selout_and_silhouette(self):
        import tempfile, os
        from pixellm import run_dsl
        c = run_dsl("size 16 16\npalette o #201722 ink\npalette s #e8b07a skin\n"
                    "ramp s S\nrect s 4 4 8 8\nauto_ink\nselout top left\n"
                    "validate 16\n", ".")
        self.assertEqual((c.w, c.h), (16, 16))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sil.png")
            run_dsl("size 8 8\npalette o #201722 ink\npalette s #e8b07a skin\n"
                    "rect s 2 2 4 4\nsave_silhouette " + p + " 2\n", d)
            self.assertTrue(os.path.exists(p.replace(".png", "_1x.png")))

    def test_new_parts_clean_and_counted(self):
        from pixellm import (HOOD_32, ELF_EARS, BOOTS_32, HAND_16, FOOT_16,
                             STAFF_16, GEM_16, PARTS_WINDOWS, PARTS_INFO,
                             PARTS_MOUNT, PARTS_KEEPS, window_keeps,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PARTS_WINDOWS), 43)
        for name in PARTS_WINDOWS:
            self.assertIn(name, PARTS_INFO, name)
            self.assertIn(name, PARTS_MOUNT, name)
            self.assertIn(name, PARTS_KEEPS, name)
        for name, text in (("HOOD_32", HOOD_32), ("ELF_EARS", ELF_EARS),
                           ("BOOTS_32", BOOTS_32), ("HAND_16", HAND_16),
                           ("FOOT_16", FOOT_16), ("STAFF_16", STAFF_16),
                           ("GEM_16", GEM_16)):
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc)
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))
        self.assertEqual(window_keeps("GOBLIN_32", "STAFF_16"),
                         ("o", "R", "w"))


class TestV08(unittest.TestCase):
    def test_cast_timings_blessed(self):
        from pixellm import anim
        self.assertEqual(anim.TIMINGS["cast"], [280, 120, 80, 200])

    def test_robe_dsl(self):
        from pixellm import run_dsl
        c = run_dsl("size 16 16\npalette o #201722 ink\n"
                    "palette t #3fa34d T\n"
                    "robe t 4 11 4 8\nvalidate 16\n", ".")
        self.assertEqual((c.w, c.h), (16, 16))
        self.assertGreater(c.filled(), 40)

    def test_atlas_schema_conformance(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        from pixellm import save_gif, save_sheet
        schema = json.load(open(os.path.join(ROOT, "atlas.schema.json")))
        self.assertIn("frameTags", schema["properties"])

        def check_sidecar(doc, nframes):
            for k in schema["required"]:
                self.assertIn(k, doc, k)
            self.assertEqual(len(doc["frames"]), nframes)
            for fr in doc["frames"]:
                for k in ("index", "rect"):
                    self.assertIn(k, fr)
                self.assertEqual(len(fr["rect"]), 4)
            total = 0
            for t in doc["frameTags"]:
                self.assertLessEqual(t["from"], t["to"])
                total += t["to"] - t["from"] + 1
            self.assertEqual(total, nframes)

        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        with tempfile.TemporaryDirectory() as d:
            g = os.path.join(d, "a.gif")
            save_gif([c, c, c], g, 2, [100, 100, 200],
                     tags=["gather", "gather", "release"])
            check_sidecar(json.load(open(g.replace(".gif", ".json"))), 3)
            s = os.path.join(d, "s.png")
            save_sheet([c, c], s, 2, labels=["a", "b"], padding=1)
            sj = json.load(open(s.replace(".png", ".json")))
            check_sidecar(sj, 2)
            self.assertEqual(sj["meta"]["spacing"], 1)
            self.assertEqual(sj["frames"][1]["rect"][0], 17)

    def test_grass47_all_clean(self):
        from pixellm import grass47_set, HERO_PALETTE, check
        ts = grass47_set(HERO_PALETTE)
        self.assertEqual(len(ts), 47)
        self.assertEqual(sorted(ts), list(range(47)))
        notoches = 0
        for i, c in sorted(ts.items()):
            v = check(c)
            self.assertTrue(v.ok, (i, v.warnings))
            rows = c.rows()
            if any("." in r for r in rows):
                notoches += 1
        # gated-absent combos must actually carve transparent notches
        self.assertGreater(notoches, 0)

    def test_assemble47_notch_map(self):
        from pixellm import (grass47_set, assemble47, blob_to_masks47,
                             _BLOB47_KEYS, HERO_PALETTE, check)
        # corner blob: (0,0) has E+S solid, SE diagonal air -> gated-absent
        rows = ["gg.",
                "g..",
                "..."]
        mm = blob_to_masks47(rows)
        self.assertGreaterEqual(mm[0][0], 0)
        ts = grass47_set(HERO_PALETTE)
        scene, used = assemble47(rows, {"g": ts})
        self.assertEqual(scene.size, (3 * 16, 3 * 16))
        pairs = [(0, 1), (2, 1), (2, 3), (0, 3)]
        used_idx = {v for r in mm for v in r if v != -1}
        notch = [i for i in used_idx
                 if any(not _BLOB47_KEYS[i][4 + j]
                        and _BLOB47_KEYS[i][a] and _BLOB47_KEYS[i][b]
                        for j, (a, b) in enumerate(pairs))]
        self.assertTrue(notch, "corner blob must exercise a gated-absent tile")

    def test_meadow47_example_map(self):
        import importlib.util
        from pixellm import (assemble47, grass47_set, seam_test,
                             HERO_PALETTE, scene_palette_check)
        spec = importlib.util.spec_from_file_location(
            "meadow47", os.path.join(ROOT, "examples", "meadow47.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        scene, used = assemble47(mod.MAP, {"g": grass47_set(HERO_PALETTE)})
        self.assertEqual(scene.size, (12 * 16, 8 * 16))
        self.assertEqual(scene_palette_check(used, HERO_PALETTE, budget=24),
                         [])
        notes = seam_test(mod.MAP)
        self.assertTrue(any("hole" in m for m in notes),
                        "demo map must show at least one inner-corner ring")

    def test_house_ramps_wired(self):
        from pixellm.style import HOUSE_RAMPS, HERO_RAMPS, luminance
        self.assertIs(HOUSE_RAMPS["hero"], HERO_RAMPS)
        for name, pal in (("pico", None), ("sweetie", None),
                          ("endesga", None)):
            from pixellm import style as _s
            pal = {"pico": _s.PICO8, "sweetie": _s.SWEETIE16,
                   "endesga": _s.ENDESGA16}[name]
            r = HOUSE_RAMPS[name]
            for k, v in r.items():
                self.assertIn(v, pal, (name, k, v))
                self.assertLess(luminance(pal[v]), luminance(pal[k]),
                                (name, k, v))

    def test_new_palette_wired_to_ramps(self):
        import tempfile, os, subprocess, sys
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "pico.py")
            self.assertEqual(main(["new", "p", "--size", "16", "16",
                                   "--palette", "pico", "--out", out]), 0)
            src = open(out).read()
            self.assertIn("PICO8_RAMPS", src)
            env = dict(os.environ)
            env["PYTHONPATH"] = ROOT + os.pathsep + env.get("PYTHONPATH", "")
            r = subprocess.run([sys.executable, out], capture_output=True,
                               text=True, cwd=d, env=env, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])

    def test_as_rows(self):
        from pixellm import as_rows
        self.assertEqual(as_rows("ab\ncd"), ["ab", "cd"])
        self.assertEqual(as_rows(["ab", "cd"]), ["ab", "cd"])
        self.assertEqual(as_rows(("ab",)), ["ab"])

    def test_folder_timings_durations(self):
        import tempfile, os, json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        from pixellm.review import review_folder
        with tempfile.TemporaryDirectory() as d:
            for i in range(3):
                c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
                c.rect("s", 2 + i, 2, 8, 8)
                c.auto_ink()
                c.save_txt(os.path.join(d, f"f{i}.txt"))
            with open(os.path.join(d, "timings.json"), "w") as fh:
                json.dump({"durations": [100, 100, 100]}, fh)
            rep = review_folder(d)
            self.assertTrue(rep["timing"]["length_ok"])
            self.assertEqual(rep["timing"]["durations"], [100, 100, 100])
            with open(os.path.join(d, "timings.json"), "w") as fh:
                json.dump({"durations": [100, 100]}, fh)
            rep2 = review_folder(d)
            self.assertFalse(rep2["timing"]["length_ok"])

    def test_knight_face_alias(self):
        from pixellm import KNIGHT_FACE, KNIGHT_48, PARTS_WINDOWS, PARTS_MOUNT
        self.assertIs(KNIGHT_FACE, KNIGHT_48)
        self.assertNotIn("KNIGHT_FACE", PARTS_WINDOWS)
        for name in PARTS_WINDOWS:
            self.assertIn(name, PARTS_MOUNT, name)


class TestV09(unittest.TestCase):
    def test_hair_registry_complete(self):
        from pixellm import (PARTS_WINDOWS, PARTS_INFO, PARTS_MOUNT,
                             PARTS_KEEPS, HAIR_SHORT_32, HAIR_SPIKY_32,
                             HAIR_LONG_32, HAIR_PONYTAIL_32, HUMAN_32,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PARTS_WINDOWS), 43)
        names = ("HAIR_SHORT_32", "HAIR_SPIKY_32", "HAIR_LONG_32",
                 "HAIR_PONYTAIL_32")
        for name in names:
            self.assertIn(name, PARTS_WINDOWS, name)
            self.assertIn(name, PARTS_INFO, name)
            self.assertIn(name, PARTS_MOUNT, name)
            self.assertIn(name, PARTS_KEEPS, name)
        self.assertEqual(PARTS_INFO["HAIR_SHORT_32"][:2], (12, 5))
        self.assertEqual(PARTS_INFO["HAIR_SPIKY_32"][:2], (12, 5))
        self.assertEqual(PARTS_INFO["HAIR_LONG_32"][:2], (12, 9))
        self.assertEqual(PARTS_INFO["HAIR_PONYTAIL_32"][:2], (12, 7))
        # fringe gaps are '_' keep, never '.' erase (misaligned paste
        # must not punch holes the way OPEN_32 fingers do)
        for name, text in (("HAIR_SHORT_32", HAIR_SHORT_32),
                           ("HAIR_SPIKY_32", HAIR_SPIKY_32),
                           ("HAIR_LONG_32", HAIR_LONG_32),
                           ("HAIR_PONYTAIL_32", HAIR_PONYTAIL_32)):
            self.assertIn("_", text, name)
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc)
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))

    def test_hair_composed_clean(self):
        from pixellm import (HAIR_SHORT_32, HAIR_SPIKY_32, HAIR_LONG_32,
                             HAIR_PONYTAIL_32, HUMAN_32,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        cases = {"HAIR_SHORT_32": (HAIR_SHORT_32, (2, 1), (4, 6)),
                 "HAIR_SPIKY_32": (HAIR_SPIKY_32, (2, 1), (4, 6)),
                 "HAIR_LONG_32": (HAIR_LONG_32, (2, 0), (4, 6)),
                 "HAIR_PONYTAIL_32": (HAIR_PONYTAIL_32, (2, 1), (4, 6))}
        for name, (hair, hxy, fxy) in cases.items():
            c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
            c.block(*hxy, hair)
            c.block(*fxy, HUMAN_32)
            c.auto_ink()
            v = check(c, keeps=("o",))
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any(m.startswith("isolated") for m in v.warnings),
                             (name, v.warnings))

    def test_hero_endesga_tables_measured(self):
        import math
        from pixellm import (HERO_TO_ENDESGA, ENDESGA_TO_HERO,
                             HERO_PALETTE, ENDESGA16, remap_window)
        self.assertEqual(set(HERO_TO_ENDESGA), set(HERO_PALETTE),
                         "forward table covers every HERO key")
        self.assertEqual(set(ENDESGA_TO_HERO), set(ENDESGA16),
                         "reverse table covers every ENDESGA key")
        for k, v in HERO_TO_ENDESGA.items():
            self.assertIn(v, ENDESGA16, (k, v))
        for k, v in ENDESGA_TO_HERO.items():
            self.assertIn(v, HERO_PALETTE, (k, v))
        # inks pinned to inks (nearest-rgb alone would drift ENDESGA o
        # to HERO c by 1pt — ink to cloth, so this is role, not rgb)
        self.assertEqual(HERO_TO_ENDESGA["o"], "o")
        self.assertEqual(ENDESGA_TO_HERO["o"], "o")

        def rgb(h):
            h = h.lstrip("#")
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

        # close pairs stay close (<60 rgb); far pairs are documented
        # merges (browns collapse to b, cyan collapses to M), not bugs
        for a, b in (("s", "e"), ("S", "c"), ("d", "b"), ("T", "G"),
                     ("w", "w"), ("R", "r"), ("c", "n")):
            self.assertLess(math.dist(rgb(HERO_PALETTE[a]),
                                      rgb(ENDESGA16[b])), 60.0, (a, b))
        # lossless subset round-trips (merging keys H/h/L/l->b and
        # a/u/s->M deliberately do not round-trip — documented above)
        for k in ("s", "S", "w", "T", "c", "o"):
            fwd = HERO_TO_ENDESGA[k]
            self.assertEqual(ENDESGA_TO_HERO[fwd], k, k)
        self.assertTrue(any("e" in r for r in
                            remap_window("sss", HERO_TO_ENDESGA)))
        self.assertEqual(remap_window(["_s.", "s_"], HERO_TO_ENDESGA),
                         ["_e.", "e_"])

    def test_dsl_copy_paste(self):
        from pixellm import run_dsl
        from pixellm.dsl import DSLError
        c = run_dsl("size 16 16\npalette o #201722 ink\n"
                    "palette s #e8b07a skin\n"
                    "rect s 4 4 4 4\ncopy head 4 4 4 4\n"
                    "rect s 0 0 1 1\npaste head 10 10\n"
                    "paste head 0 10 mirror\n", ".")
        for x in range(10, 14):
            for y in range(10, 14):
                self.assertEqual(c.get(x, y), "s", (x, y))
        # mirror of a solid block pastes the same solid block
        for x in range(0, 4):
            for y in range(10, 14):
                self.assertEqual(c.get(x, y), "s", (x, y))
        with self.assertRaises(DSLError):
            run_dsl("size 8 8\npalette o #201722 ink\npaste nope 0 0\n", ".")
        with self.assertRaises(DSLError):
            run_dsl("size 8 8\npalette o #201722 ink\n"
                    "rect s 0 0 2 2\ncopy 1bad 0 0 2 2\n", ".")


class TestV10(unittest.TestCase):
    def test_armor_registry_complete(self):
        from pixellm import (PARTS_WINDOWS, PARTS_INFO, PARTS_MOUNT,
                             PARTS_KEEPS, TUNIC_32, PLATE_32,
                             ROBE_BODICE_32, SHIELD_16, HELM_NASAL_32,
                             HELM_KETTLE_32, GREAVE_32, PAULDRON_32,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PARTS_WINDOWS), 43)
        names = ("TUNIC_32", "PLATE_32", "ROBE_BODICE_32", "SHIELD_16",
                 "HELM_NASAL_32", "HELM_KETTLE_32", "GREAVE_32",
                 "PAULDRON_32")
        for name in names:
            self.assertIn(name, PARTS_WINDOWS, name)
            self.assertIn(name, PARTS_INFO, name)
            self.assertIn(name, PARTS_MOUNT, name)
            self.assertIn(name, PARTS_KEEPS, name)
        self.assertEqual(PARTS_INFO["TUNIC_32"][:2], (12, 9))
        self.assertEqual(PARTS_INFO["PLATE_32"][:2], (12, 9))
        self.assertEqual(PARTS_INFO["ROBE_BODICE_32"][:2], (12, 9))
        self.assertEqual(PARTS_INFO["SHIELD_16"][:2], (8, 10))
        self.assertEqual(PARTS_INFO["HELM_NASAL_32"][:2], (12, 6))
        self.assertEqual(PARTS_INFO["HELM_KETTLE_32"][:2], (12, 5))
        self.assertEqual(PARTS_INFO["GREAVE_32"][:2], (12, 6))
        self.assertEqual(PARTS_INFO["PAULDRON_32"][:2], (12, 4))
        self.assertEqual(PARTS_KEEPS["SHIELD_16"], ("w",))
        for name, text in (("TUNIC_32", TUNIC_32), ("PLATE_32", PLATE_32),
                           ("ROBE_BODICE_32", ROBE_BODICE_32),
                           ("SHIELD_16", SHIELD_16),
                           ("HELM_NASAL_32", HELM_NASAL_32),
                           ("HELM_KETTLE_32", HELM_KETTLE_32),
                           ("GREAVE_32", GREAVE_32),
                           ("PAULDRON_32", PAULDRON_32)):
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc, keeps=("w",) if name == "SHIELD_16" else ())
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))

    def test_armor_composed_clean(self):
        from pixellm import (TUNIC_32, PLATE_32, ROBE_BODICE_32, SHIELD_16,
                             HELM_NASAL_32, HELM_KETTLE_32, GREAVE_32,
                             PAULDRON_32, HUMAN_32,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        # knight: plate + nasal + pauldrons + greaves + shield
        c = Canvas(20, 26, HERO_PALETTE, HERO_RAMPS)
        c.block(6, 1, HUMAN_32)
        c.block(0, 11, SHIELD_16)
        c.block(4, 8, PLATE_32)
        c.block(4, 0, HELM_NASAL_32)
        c.block(4, 7, PAULDRON_32)
        c.block(4, 17, GREAVE_32)
        c.auto_ink()
        v = check(c, keeps=("o", "w"))
        self.assertTrue(v.ok, v.warnings)
        self.assertFalse(any(m.startswith("isolated") for m in v.warnings),
                         v.warnings)
        # robe: bodice, no plate shoulders (V throat must stay open)
        c2 = Canvas(20, 26, HERO_PALETTE, HERO_RAMPS)
        c2.block(6, 1, HUMAN_32)
        c2.block(4, 8, ROBE_BODICE_32)
        c2.block(4, 17, GREAVE_32)
        c2.auto_ink()
        v2 = check(c2, keeps=("o",))
        self.assertTrue(v2.ok, v2.warnings)
        self.assertFalse(any(m.startswith("isolated") for m in v2.warnings),
                         v2.warnings)

    def test_stone47_validates(self):
        from pixellm import (stone_set, stone47_set, assemble47, seam_test,
                             HERO_PALETTE, check)
        t16 = stone_set(HERO_PALETTE)
        t47 = stone47_set(HERO_PALETTE)
        self.assertEqual(len(t16), 16)
        self.assertEqual(len(t47), 47)
        for idx, c in list(t16.items()) + list(t47.items()):
            v = check(c)
            self.assertTrue(v.ok, (idx, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (idx, v.warnings))
        scene, used = assemble47(["ssss", "ssss"], {"s": t47})
        self.assertEqual(scene.size, (4 * 16, 2 * 16))
        notes = seam_test(["ssssssss", "sssiss sss".replace(" ", ""),
                           "ssssssss".replace("i", ".")])
        self.assertIsInstance(notes, list)

    def test_attack_timings_blessed(self):
        from pixellm import anim
        self.assertEqual(anim.TIMINGS["attack"], [140, 70, 160, 200])
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        smeared = anim.smear(c, 2, 0)
        v = check(smeared, effect=True)
        self.assertTrue(v.ok, v.warnings)
        rep = anim.motion_report([c, smeared])
        self.assertEqual(len(rep["diffs"]), 1)
        self.assertGreater(rep["diffs"][0], 0)


class TestV11(unittest.TestCase):
    def test_expression_and_weapon_registry(self):
        from pixellm import (PARTS_WINDOWS, PARTS_INFO, PARTS_MOUNT,
                             PARTS_KEEPS, HAPPY_32, ANGRY_32, SAD_32,
                             SURPRISED_32, BOW_16, HAMMER_16, DAGGER_16,
                             Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PARTS_WINDOWS), 43)
        cases = (("HAPPY_32", HAPPY_32, (8, 7)), ("ANGRY_32", ANGRY_32, (8, 7)),
                 ("SAD_32", SAD_32, (8, 7)),
                 ("SURPRISED_32", SURPRISED_32, (8, 7)),
                 ("BOW_16", BOW_16, (7, 12)), ("HAMMER_16", HAMMER_16, (8, 8)),
                 ("DAGGER_16", DAGGER_16, (4, 8)))
        for name, text, dims in cases:
            self.assertIn(name, PARTS_WINDOWS, name)
            self.assertIn(name, PARTS_MOUNT, name)
            self.assertIn(name, PARTS_KEEPS, name)
            self.assertEqual(PARTS_INFO[name][:2], dims, name)
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            cc = Canvas(w + 4, len(rows) + 4, HERO_PALETTE, HERO_RAMPS)
            cc.rect("s", 0, 0, cc.w, cc.h)
            cc.block(2, 2, text)
            v = check(cc)
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))

    def test_expressions_compose_on_body(self):
        from pixellm import (HAPPY_32, ANGRY_32, SAD_32, SURPRISED_32,
                             TUNIC_32, Canvas, HERO_PALETTE, HERO_RAMPS, check)
        for face in (HAPPY_32, ANGRY_32, SAD_32, SURPRISED_32):
            c = Canvas(16, 18, HERO_PALETTE, HERO_RAMPS)
            c.block(4, 1, face)
            c.block(2, 8, TUNIC_32)
            c.auto_ink()
            v = check(c, keeps=("o",))
            self.assertTrue(v.ok, (face, v.warnings))
            self.assertFalse(any(m.startswith("isolated") for m in v.warnings),
                             (face, v.warnings))

    def test_new_props_clean(self):
        from pixellm import (PROPS_WINDOWS, TREE_16, CHEST_12, BARREL_10,
                             TORCH_10, Canvas, HERO_PALETTE, HERO_RAMPS, check)
        self.assertEqual(len(PROPS_WINDOWS), 7)
        for name, text in (("TREE_16", TREE_16), ("CHEST_12", CHEST_12),
                           ("BARREL_10", BARREL_10), ("TORCH_10", TORCH_10)):
            self.assertIn(name, PROPS_WINDOWS, name)
            rows = text.strip().splitlines()
            self.assertEqual(len({len(r) for r in rows}), 1, name)
            w = max(len(r) for r in rows)
            c = Canvas(w, len(rows), HERO_PALETTE, HERO_RAMPS)
            c.block(0, 0, "\n".join(rows))
            v = check(c)
            self.assertTrue(v.ok, (name, v.warnings))
            self.assertFalse(any("isolated" in m for m in v.warnings),
                             (name, v.warnings))

    def test_assemble_figure(self):
        from pixellm import (assemble_figure, figure_slots, FIGURE_SLOTS,
                             FIGURE_ORDER, FIGURE_KEEPS, check)
        self.assertEqual(FIGURE_ORDER[0], "shield")
        self.assertEqual(FIGURE_ORDER[-1], "boots")
        self.assertEqual(FIGURE_KEEPS, ("o", "w"))
        slots = figure_slots()
        slots["face"]["default"] = "MUTATED"
        self.assertEqual(FIGURE_SLOTS["face"]["default"], "HUMAN_32",
                         "figure_slots returns a copy, never the table")
        base = assemble_figure()
        self.assertEqual((base.w, base.h), (20, 32))
        vb = check(base, keeps=("o", "w"))
        self.assertTrue(vb.ok, vb.warnings)
        knight = assemble_figure(helm="HELM_NASAL_32", torso="PLATE_32",
                                 pauldron="PAULDRON_32", greave="GREAVE_32",
                                 boots="BOOTS_32", shield="SHIELD_16")
        vk = check(knight, keeps=("o", "w"))
        self.assertTrue(vk.ok, vk.warnings)
        self.assertFalse(any(m.startswith("isolated") for m in vk.warnings),
                         vk.warnings)
        hairy = assemble_figure(hair="HAIR_SPIKY_32")
        vh = check(hairy, keeps=("o", "w"))
        self.assertTrue(vh.ok, vh.warnings)
        self.assertFalse(any(m.startswith("isolated") for m in vh.warnings),
                         vh.warnings)
        with self.assertRaises(KeyError):
            assemble_figure(helmet="HELM_NASAL_32")
        with self.assertRaises(KeyError):
            assemble_figure(helm="NO_SUCH_WINDOW")
        lit = assemble_figure(face=["ss"], torso=None)
        self.assertEqual(lit.get(6, 5), "s")


class TestV12(unittest.TestCase):
    def test_load_png_roundtrip(self):
        import tempfile, os
        from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, load_png,
                             save_png)
        c = Canvas(12, 10, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 1, 1, 4, 4)
        c.rect("t", 6, 4, 3, 3)
        c.px("w", 3, 3)
        c.auto_ink()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "rt.png")
            save_png(c, p)
            back = load_png(p, HERO_PALETTE)
            self.assertEqual((back.w, back.h), (12, 10))
            self.assertEqual(back.rows(), c.rows(), "exact palette keeps keys")
            auto = load_png(p)
            self.assertEqual((auto.w, auto.h), (12, 10))
            # darkest color takes 'o' (house convention, dark -> light keys)
            from pixellm import luminance
            darkest = min({k for r in c.rows() for k in r if k != "."},
                          key=lambda k: luminance(c.palette[k]))
            self.assertEqual(auto.palette["o"], c.palette[darkest])

    def test_load_png_color_cap_and_exact_palette(self):
        import tempfile, os
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, load_png, save_png
        c = Canvas(8, 8, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 0, 0, 8, 8)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.png")
            save_png(c, p)
            with self.assertRaises(ValueError):
                # exact match only: HERO has s, but pass a palette without it
                load_png(p, {"o": "#201722"})

    def test_single_color_ink_exempt(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        solid = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        solid.rect("o", 0, 0, 16, 16)
        self.assertFalse(any(m.startswith("ink_ratio")
                             for m in check(solid).warnings))
        clutter = Canvas(20, 20, HERO_PALETTE, HERO_RAMPS)
        clutter.rect("o", 0, 0, 20, 20)
        clutter.rect("s", 8, 8, 4, 4)
        self.assertTrue(any(m.startswith("ink_ratio")
                            for m in check(clutter).warnings))

    def test_corpus_cc0_clean(self):
        import glob, os
        from pixellm import load_png, check, review, budget_for_size
        root = os.path.join(ROOT, "corpus", "kenney_tiny_dungeon")
        paths = sorted(glob.glob(os.path.join(root, "*.png")))
        self.assertTrue(paths, "corpus missing (see corpus/SOURCES.md)")
        for p in paths:
            c = load_png(p)
            self.assertLessEqual(max(c.w, c.h), 64, p)
            used = {k for r in c.rows() for k in r if k != "."}
            self.assertLessEqual(len(used), budget_for_size(c.w, c.h), p)
            self.assertNotEqual(review(c)["verdict"]["verdict"], "redo", p)
            v = check(c)
            self.assertTrue(v.ok, (p, v.warnings))


class TestV13(unittest.TestCase):
    def test_load_txt_tolerates_editor_artifacts(self):
        import tempfile, os
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, load_txt
        c = Canvas(4, 3, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 0, 0, 4, 3)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.txt")
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                f.write("o = #201722\ns = #e8b07a\n---\r\nssss   \r\nssss\r\nssss\t\r\n")
            back = load_txt(p)
            self.assertEqual((back.w, back.h), (4, 3))
            self.assertEqual(back.rows(), c.rows())

    def test_load_txt_ragged_names_line_and_width(self):
        import tempfile, os
        from pixellm import load_txt
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("s = #e8b07a\n---\nssss\nsss\n")
            with self.assertRaises(ValueError) as ctx:
                load_txt(p)
            msg = str(ctx.exception)
            self.assertIn("line 4", msg)
            self.assertIn("expected 4", msg)

    def test_save_txt_version_header(self):
        import tempfile, os
        from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, save_txt,
                             load_txt, __version__)
        c = Canvas(4, 4, HERO_PALETTE, HERO_RAMPS)
        c.rect("s", 1, 1, 2, 2)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "h.txt")
            save_txt(c, p)
            first = open(p, encoding="utf-8").readline()
            self.assertEqual(first, f"# pixellm {__version__}\n")
            self.assertEqual(load_txt(p).rows(), c.rows())

    def test_recolor_colorway(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
        c = Canvas(6, 6, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 1, 1, 3, 3)
        c.px("T", 2, 2)
        blue = c.recolor({"t": "u", "T": "U"},
                         palette={"u": "#4a7bd1", "U": "#2e4a8c"},
                         ramps={"u": "U"})
        self.assertEqual(blue.grid[1][1], "u")
        self.assertEqual(blue.grid[2][2], "U")
        self.assertEqual(blue.palette["u"], "#4a7bd1")
        self.assertEqual(blue.ramps["u"], "U")
        # original untouched (returns a new canvas)
        self.assertEqual(c.grid[1][1], "t")
        with self.assertRaises(KeyError):
            c.recolor({"Q": "s"})
        with self.assertRaises(KeyError):
            c.recolor({"t": "z"})  # no hex supplied for z

    def test_isolated_rim_vs_interior(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(12, 12, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 2, 2, 8, 8)
        c.px("s", 6, 6)   # interior single
        c.px("w", 2, 6)   # rim single (touches air on the left)
        msgs = [m for m in check(c).warnings if m.startswith("isolated")]
        self.assertEqual(len(msgs), 1)
        msg = msgs[0]
        self.assertIn("interior", msg)
        self.assertIn("s@(6,6)", msg)
        self.assertIn("rim", msg)
        self.assertIn("w@(2,6)", msg)

    def test_interior_hole_reported(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check, fix
        c = Canvas(10, 10, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 2, 2, 5, 5)
        c.px(".", 4, 4)
        holes = [m for m in check(c).warnings if m.startswith("interior holes")]
        self.assertEqual(len(holes), 1)
        self.assertIn("t@(4,4)", holes[0])
        rep = fix(c, aggressive=False)   # in place; returns the report
        self.assertEqual(c.get(4, 4), "t")
        self.assertEqual(rep["fixed"].get("holes_filled"), 1)
        # a donut ring of one key around air is NOT a 1px hole (mixed borders
        # stay exempt): ring of t with a 2x2 air center
        ring = Canvas(10, 10, HERO_PALETTE, HERO_RAMPS)
        ring.rect("t", 2, 2, 6, 6)
        ring.rect(".", 4, 4, 2, 2)
        self.assertFalse(any(m.startswith("interior holes")
                             for m in check(ring).warnings))

    def test_capabilities_json(self):
        import io, json
        from contextlib import redirect_stdout
        from pixellm.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["capabilities"]), 0)
        caps = json.loads(buf.getvalue())
        self.assertIn("check", caps["commands"])
        self.assertIn("capabilities", caps["commands"])
        self.assertIn("HAPPY_32", caps["parts_windows"])
        self.assertIn("TREE_16", caps["props_windows"])
        self.assertIn("endesga", caps["houses"])
        self.assertEqual(caps["canvas"]["max"], 64)
        self.assertEqual(caps["figure_slots"][0], "shield")

    def test_utf8_stdio_guard(self):
        from pixellm.__main__ import _utf8_stdio
        _utf8_stdio()  # never raises, even on non-reconfigurable streams


class TestV14(unittest.TestCase):
    def test_ink_role_derived(self):
        from pixellm import Canvas
        pal = {"s": "#e8b07a", "S": "#b0703f", "k": "#101010"}
        c = Canvas(8, 8, pal)
        self.assertEqual(c.ink, "k", "no 'o' -> darkest color is the ink role")
        hero = Canvas(8, 8, {"o": "#201722", "s": "#e8b07a"})
        self.assertEqual(hero.ink, "o", "'o' wins when present (backward compat)")
        forced = Canvas(8, 8, pal, ink="S")
        self.assertEqual(forced.ink, "S", "explicit ink= wins")
        with self.assertRaises(ValueError):
            Canvas(8, 8, pal, ink="Q")

    def test_auto_ink_uses_ink_role(self):
        from pixellm import Canvas
        pal = {"s": "#e8b07a", "k": "#101010"}
        c = Canvas(8, 8, pal)
        c.rect("s", 2, 2, 4, 4)
        c.auto_ink()
        self.assertEqual(c.get(1, 2), "k", "ring is drawn in the ink role")
        self.assertNotIn("o", c.rows()[0])

    def test_check_foreign_palette_no_crash(self):
        from pixellm import Canvas, check
        pal = {"s": "#e8b07a", "S": "#b0703f", "k": "#101010"}
        c = Canvas(12, 12, pal)
        c.rect("s", 2, 2, 8, 8)
        c.auto_ink()
        v = check(c)
        self.assertTrue(v.ok, v.warnings)
        self.assertEqual(v.fingerprint["ink_ratio"] > 0, True)

    def test_load_txt_foreign_palette(self):
        import tempfile, os
        from pixellm import load_txt
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "foreign.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("a = #e8b07a\nz = #101010\n---\naaaz\naaaz\n")
            c = load_txt(p)
            self.assertEqual(c.ink, "z")

    def test_selout_uses_ink_role(self):
        from pixellm import Canvas
        pal = {"s": "#e8b07a", "S": "#b0703f", "k": "#101010"}
        c = Canvas(10, 10, pal, {"s": "S"})
        c.rect("s", 3, 3, 4, 4)
        c.auto_ink()
        kept = c.selout(("top", "left"))
        self.assertGreaterEqual(kept, 0)
        self.assertNotIn("o", c.rows()[0])

    def test_clone_and_recolor_carry_ink(self):
        from pixellm import Canvas
        pal = {"s": "#e8b07a", "k": "#101010"}
        c = Canvas(6, 6, pal)
        self.assertEqual(c.clone().ink, "k")
        r = c.recolor({"k": "s"})
        self.assertEqual(r.ink, "s", "ink follows the mapping")

    def test_ink_gate_size_scoped(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        small = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
        small.rect("o", 0, 0, 16, 16)
        small.rect("s", 4, 4, 6, 6)
        self.assertFalse(any(m.startswith("ink_ratio")
                             for m in check(small).warnings),
                         "<=16px: silhouette is the read, ink share is not gated")
        big = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)
        big.rect("o", 0, 0, 32, 32)
        big.rect("s", 10, 10, 12, 12)
        self.assertTrue(any(m.startswith("ink_ratio")
                            for m in check(big).warnings),
                        "32px+: core-heavy ink still warns")

    def test_cli_ink_override(self):
        import tempfile, os
        from pixellm.__main__ import main
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("a = #e8b07a\nb = #b0703f\nz = #101010\n---\n"
                        "aaaz\naaaz\naaaz\naaaz\n")
            self.assertEqual(main(["check", p]), 0)
            self.assertEqual(main(["check", p, "--ink", "b"]), 0)


class TestV15(unittest.TestCase):
    """v1.0.0 rework: structured findings + stable exceptions."""

    def test_issue_schema_and_isolated_split(self):
        import json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, issues
        c = Canvas(12, 12, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 2, 2, 8, 8)
        c.px("s", 6, 6)   # interior single
        c.px("w", 2, 6)   # rim single (touches air)
        out = issues(c)
        self.assertTrue(out)
        for i in out:
            self.assertIn(i["severity"], ("error", "warn", "note"))
            self.assertIsInstance(i["code"], str)
            self.assertIsInstance(i["message"], str)
            json.dumps(i)
        iso = [i for i in out if i["code"] == "isolated_pixel"]
        self.assertEqual(len(iso), 2, iso)
        interior = [i for i in iso if i["data"]["zone"] == "interior"]
        rim = [i for i in iso if i["data"]["zone"] == "rim"]
        self.assertEqual(interior[0]["severity"], "warn")
        self.assertEqual(interior[0]["at"], [6, 6])
        self.assertEqual(interior[0]["data"]["key"], "s")
        self.assertIn("fix", interior[0])
        self.assertEqual(rim[0]["severity"], "note")
        self.assertEqual(rim[0]["at"], [2, 6])

    def test_issue_codes_error_vs_warn(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check, issues
        c = Canvas(8, 8, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 1, 1, 4, 4)
        c.px(".", 3, 3)   # 1px interior hole
        v = check(c)
        self.assertTrue(v.ok, "an interior hole is a warn, not a hard break")
        holes = [i for i in issues(c) if i["code"] == "interior_hole"]
        self.assertEqual(len(holes), 1)
        self.assertEqual(holes[0]["at"], [3, 3])
        self.assertEqual(holes[0]["severity"], "warn")
        big = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)  # 16px budget = 12
        for i, k in enumerate(list(HERO_PALETTE)[:13]):
            big.px(k, i, 0)
        v2 = check(big)
        self.assertFalse(v2.ok)
        errs = [i for i in v2.issues if i["severity"] == "error"]
        self.assertTrue(any(i["code"] == "over_budget" for i in errs), errs)
        self.assertEqual(v2.counts()["error"], len(errs))
        self.assertTrue(v2.by_code("over_budget"))

    def test_banding_issue_carries_location_and_data(self):
        from pixellm import Canvas, issues
        pal = {"o": "#201722", "s": "#e8b07a", "S": "#b0703f"}
        c = Canvas(16, 16, pal)
        for y in range(16):
            for x in range(16):
                c.px("s" if x - y < 2 else "S", x, y)
        b = [i for i in issues(c) if i["code"] == "banding"]
        self.assertTrue(b)
        self.assertIn("at", b[0])
        self.assertEqual(set(b[0]["data"]), {"a", "b", "length", "direction"})
        self.assertGreaterEqual(b[0]["data"]["length"], 6)

    def test_validation_json_and_complete_issues(self):
        import json
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(20, 20, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 2, 2, 16, 16)
        for n in range(15):  # 15 interior strays (> the 12 cap on the string)
            c.px("s", 4 + (n % 5) * 2, 4 + (n // 5) * 3)
        v = check(c)
        stray = v.by_code("isolated_pixel")
        self.assertEqual(len(stray), 15, "structured issues are never truncated")
        js = json.loads(v.to_json())
        self.assertIn("issues", js)
        self.assertIn("counts", js)
        self.assertEqual(sum(js["counts"].values()), len(js["issues"]))
        self.assertEqual(len(js["issues"]), len(v.issues))

    def test_review_returns_issues(self):
        from pixellm import review, load_txt
        c = load_txt(os.path.join(ROOT, "sprites", "hero32", "hero32.txt"))
        rep = review(c)
        self.assertIn("issues", rep)
        self.assertIsInstance(rep["issues"], list)
        for i in rep["issues"]:
            self.assertIn(i["severity"], ("error", "warn", "note"))
            self.assertIn("code", i)
            self.assertIn("message", i)

    def test_error_hierarchy(self):
        from pixellm import (PixellmError, SpecError, PaletteError, GridError,
                             SizeError, UnknownHouseError, DSLError,
                             UnknownKeyError, UnknownWindowError, HistoryError)
        from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, house_palette,
                             window_keeps, assemble_figure, run_dsl)
        self.assertTrue(issubclass(DSLError, PixellmError))
        self.assertTrue(issubclass(DSLError, SpecError))
        self.assertTrue(issubclass(SpecError, ValueError))
        self.assertTrue(issubclass(UnknownKeyError, KeyError))
        self.assertTrue(issubclass(UnknownWindowError, KeyError))
        self.assertTrue(issubclass(HistoryError, IndexError))
        self.assertTrue(issubclass(UnknownHouseError, ValueError))
        with self.assertRaises(PixellmError):
            Canvas(0, 4, HERO_PALETTE)
        with self.assertRaises(SizeError):
            Canvas(0, 4, HERO_PALETTE)
        with self.assertRaises(PaletteError):
            Canvas(4, 4, {".": "#000000"})
        c = Canvas(4, 4, HERO_PALETTE, HERO_RAMPS)
        with self.assertRaises(UnknownKeyError):
            c.px("Q", 0, 0)
        with self.assertRaises(HistoryError):
            c.undo()
        with self.assertRaises(UnknownHouseError):
            house_palette("nope")
        with self.assertRaises(UnknownWindowError):
            window_keeps("NOPE")
        with self.assertRaises(UnknownWindowError):
            assemble_figure(helmet="HELM_NASAL_32")
        with self.assertRaises(SpecError):
            run_dsl("size 8 8\npalette o #201722\nbogus_op x\n")
        with self.assertRaises(GridError):
            c.block(0, 0, "ss\ns")
        # old broad catches still work
        with self.assertRaises(ValueError):
            Canvas(0, 4, HERO_PALETTE)
        with self.assertRaises(KeyError):
            c.px("Q", 0, 0)

    def test_load_txt_errors_are_typed(self):
        from pixellm import GridError, PaletteError
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("o = #201722\n---\nss\nsss\n")
            with self.assertRaises(GridError):
                load_txt(p)
            with open(p, "w", encoding="utf-8") as f:
                f.write("o = #201722\n---\nsoo\n")
            with self.assertRaises(PaletteError):
                load_txt(p)

    def test_capabilities_lists_issue_codes_and_errors(self):
        import io, json
        from contextlib import redirect_stdout
        from pixellm.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main(["capabilities"]), 0)
        caps = json.loads(buf.getvalue())
        self.assertIn("isolated_pixel", caps["issue_codes"])
        self.assertIn("banding", caps["issue_codes"])
        self.assertIn("PixellmError", caps["errors"])
        self.assertEqual(caps["severities"], ["error", "warn", "note"])
        self.assertIn("issues", caps["exports"])
        self.assertEqual(caps["version"].split(".")[0], "1")

    def test_hints_deduplicated(self):
        from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, check
        c = Canvas(20, 20, HERO_PALETTE, HERO_RAMPS)
        c.rect("t", 2, 2, 16, 16)
        for x in range(4, 18, 2):
            c.px("s", x, 8)  # many strays -> isolated hint
        v = check(c)
        self.assertEqual(len(v.hints), len(set(v.hints)))


if __name__ == "__main__":
    unittest.main()

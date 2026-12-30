"""Meadow47 scene demo: the honest 47-blob set on a notch-heavy island.

Proves the 47 pipeline end to end: blob_to_masks47 indexes every cell
(including diagonal-only notches), assemble47() composites them, and a
seam_test() run documents exactly which notches forced the 47 (a 16-tile
set would have to fake them). Same palette discipline as meadow.py.
Run: $env:PYTHONPATH="."; python examples/meadow47.py
"""
from pixellm import (HERO_PALETTE, load_txt, anim, grass47_set, assemble47,
                     place, scene_palette_check, seam_test, ROCK_8)

MAP = [
    "....gggg..gg",  # bitten islet top-right: (10,0) touches solid only
    "..ggggggggg.",  # via N+S, diagonal (11,1) is air -> gated-absent notch
    ".gggggggggg.",
    ".ggggg.gggg.",
    "gggggggggggg",
    "gggggggggggg",
    ".ggggg.gggg.",
    "..gggggggg..",
]

PROPS = {  # name, tile-x, tile-y, dime offset px
    ("ROCK_8", 8, 5, 4, 6),
}


def prop_canvas(rows: list[str]):
    from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
    w = max(len(r) for r in rows)
    c = Canvas(w, len(rows), HERO_PALETTE, HERO_RAMPS)
    c.block(0, 0, "\n".join(rows))
    return c


def main() -> None:
    import os
    os.makedirs("sprites/meadow47", exist_ok=True)
    tiles = grass47_set(HERO_PALETTE)
    assert len(tiles) == 47, len(tiles)
    scene, used = assemble47(MAP, {"g": tiles})
    for name, tx, ty, ox, oy in sorted(PROPS):
        p = prop_canvas({"ROCK_8": ROCK_8}[name].strip().splitlines())
        place(scene, p, tx * 16 + ox, ty * 16 + oy)
        used.update(k for r in p.rows() for k in r if k != ".")
    hero = load_txt("sprites/hero32/hero32.txt")
    place(scene, hero, 5 * 16 - 4, 4 * 16 - 8)
    used.update(k for r in hero.rows() for k in r if k != ".")
    for m in scene_palette_check(used, HERO_PALETTE, budget=24):
        print("WARN:", m)
    for m in seam_test(MAP):
        print("SEAM:", m)
    print(f"scene {scene.size}, {len(used)} colors: {sorted(used)}")
    from PIL import Image
    from pixellm.canvas import hex_rgba
    scene.save("sprites/meadow47/meadow47_1x.png")
    # Display composite: air pockets (holes/coves) read as shadowed pits
    # on dark earth instead of viewer-black voids. The _1x stays exact
    # (transparent), only the presentation PNG gets a ground.
    ground = Image.new("RGBA", scene.size, hex_rgba("#201722"))
    ground.alpha_composite(scene)
    ground.resize((scene.width * 3, scene.height * 3),
                  Image.NEAREST).save("sprites/meadow47/meadow47.png")
    anim.save_sheet(list(tiles.values()), "sprites/meadow47/tiles47_sheet.png",
                    scale=2, labels=[f"b{i}" for i in sorted(tiles)])
    print("wrote sprites/meadow47/meadow47.png (+ _1x) + tiles47_sheet.png")


if __name__ == "__main__":
    main()

"""Meadow scene demo: autotile a grass island, drop in props, pose the hero.

Proves the tiles pipeline end to end: blob_to_masks picks each tile,
assemble() composites with NEAREST only, props paste on top, and the scene
gets the same palette-budget discipline as sprites (scene_palette_check).
Run: $env:PYTHONPATH="."; python examples/meadow.py
"""
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, load_txt, anim,
                     grass_set, assemble, place, scene_palette_check,
                     ROCK_8, BUSH_10, FLOWER_6)

MAP = [
    "....gggg....",
    "..gggggggg..",
    ".gggggggggg.",
    ".gggggggggg.",
    "gggggggggggg",
    "gggggggggggg",
    ".gggggggggg.",
    "..gggggggg..",
]

PROPS = {  # name, tile-x, tile-y, dime offset px
    ("BUSH_10", 1, 2, 3, 4),
    ("ROCK_8", 8, 5, 4, 6),
    ("FLOWER_6", 4, 6, 5, 5),
    ("FLOWER_6", 7, 3, 2, 7),
}

PARTS = {"ROCK_8": ROCK_8, "BUSH_10": BUSH_10, "FLOWER_6": FLOWER_6}


def prop_canvas(rows: list[str]):
    from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
    w = max(len(r) for r in rows)
    c = Canvas(w, len(rows), HERO_PALETTE, HERO_RAMPS)
    c.block(0, 0, "\n".join(rows))
    return c


def main() -> None:
    import os
    os.makedirs("sprites/meadow", exist_ok=True)
    tiles = grass_set(HERO_PALETTE)
    scene, used = assemble(MAP, {"g": tiles})
    for name, tx, ty, ox, oy in sorted(PROPS):
        p = prop_canvas(PARTS[name].strip().splitlines())
        place(scene, p, tx * 16 + ox, ty * 16 + oy)
        used.update(k for r in p.rows() for k in r if k != ".")
    hero = load_txt("sprites/hero32/hero32.txt")
    place(scene, hero, 5 * 16 - 4, 4 * 16 - 8)
    used.update(k for r in hero.rows() for k in r if k != ".")
    for m in scene_palette_check(used, HERO_PALETTE, budget=24):
        print("WARN:", m)
    print(f"scene {scene.size}, {len(used)} colors: {sorted(used)}")
    from PIL import Image
    scene.save("sprites/meadow/meadow_1x.png")
    scene.resize((scene.width * 3, scene.height * 3),
                 Image.NEAREST).save("sprites/meadow/meadow.png")
    anim.save_sheet(list(tiles.values()), "sprites/meadow/tiles_sheet.png",
                    scale=4, labels=[f"m{m}" for m in sorted(tiles)])
    print("wrote sprites/meadow/meadow.png (+ _1x) + tiles_sheet.png (+ _1x/.json)")


if __name__ == "__main__":
    main()

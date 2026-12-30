"""Courtyard47 scene demo: cut-stone 47-blob set on a notch-heavy ward.

Proves the stone pipeline end to end: stone47_set() indexes every cell
(including diagonal-only notches), assemble47() composites, seam_test()
documents the notches a 16-tile set would fake. Same discipline as
meadow47.py, distinct visual language (slab face, joint shadows, mortar
rows, crack pocks — the stone answer to grass tufts).
Run: python examples/courtyard47.py
"""
from pixellm import (HERO_PALETTE, load_txt, anim, stone47_set, assemble47,
                     place, scene_palette_check, seam_test, GEM_16)

MAP = [
    "..ssssssss..",
    ".ssssssssss.",
    "ssssssssssss",
    "sssss.ssssss",
    "ssssssssssss",
    "sssss.ssssss",
    ".ssssssssss.",
    "..ssssssss..",
]

PROPS = {
    ("GEM_16", 5, 2, 4, 2),
}


def prop_canvas(rows: list[str]):
    from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
    w = max(len(r) for r in rows)
    c = Canvas(w, len(rows), HERO_PALETTE, HERO_RAMPS)
    c.block(0, 0, "\n".join(rows))
    return c


def main() -> None:
    import os
    os.makedirs("sprites/courtyard47", exist_ok=True)
    tiles = stone47_set(HERO_PALETTE)
    assert len(tiles) == 47, len(tiles)
    scene, used = assemble47(MAP, {"s": tiles})
    for name, tx, ty, ox, oy in sorted(PROPS):
        p = prop_canvas({"GEM_16": GEM_16}[name].strip().splitlines())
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
    scene.save("sprites/courtyard47/courtyard47_1x.png")
    ground = Image.new("RGBA", scene.size, hex_rgba("#201722"))
    ground.alpha_composite(scene)
    ground.resize((scene.width * 3, scene.height * 3),
                  Image.NEAREST).save("sprites/courtyard47/courtyard47.png")
    anim.save_sheet(list(tiles.values()), "sprites/courtyard47/tiles47_sheet.png",
                    scale=2, labels=[f"b{i}" for i in sorted(tiles)])
    print("wrote sprites/courtyard47/courtyard47.png (+ _1x) + tiles47_sheet.png")


if __name__ == "__main__":
    main()

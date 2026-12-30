"""Hairstyles proof: the 4 v0.9 HAIR_* windows composed over HUMAN_32.

Each panel pastes hair FIRST then the face (fringe gaps are '_' keep, so a
misaligned paste can't punch holes), auto_inks, and must validate clean.
Run: python examples/hairstyles.py -> sprites/hairstyles/ sheet + views.
"""
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, check,
                     PARTS_WINDOWS, anim)
from pixellm.parts import (HAIR_SHORT_32, HAIR_SPIKY_32, HAIR_LONG_32,
                           HAIR_PONYTAIL_32)

CASES = [
    ("SHORT", HAIR_SHORT_32, (2, 1), (4, 6)),
    ("SPIKY", HAIR_SPIKY_32, (2, 1), (4, 6)),
    ("LONG", HAIR_LONG_32, (2, 0), (4, 6)),
    ("PONYTAIL", HAIR_PONYTAIL_32, (2, 1), (4, 6)),
]


def build(name, hair, hxy, fxy):
    c = Canvas(16, 16, HERO_PALETTE, HERO_RAMPS)
    c.block(*hxy, hair)
    c.block(*fxy, HUMAN_32)
    c.auto_ink()
    v = check(c, keeps=("o",))
    bad = [m for m in v.warnings if not m.startswith(("unused", "NOTE"))]
    print(f"{name}: ok={v.ok} " + (f"WARN {bad}" if bad else "clean"))
    assert v.ok, (name, v.warnings)
    assert not any(m.startswith("isolated") for m in v.warnings), (name, v.warnings)
    return c


def main():
    panels = []
    labels = []
    for name, hair, hxy, fxy in CASES:
        c = build(name, hair, hxy, fxy)
        c.save_txt(f"sprites/hairstyles/{name.lower()}.txt")
        c.save_png(f"sprites/hairstyles/{name.lower()}_1x.png")
        c.save_view(f"sprites/hairstyles/{name.lower()}_view.png")
        panels.append(c)
        labels.append(name)
    anim.save_sheet(panels, "sprites/hairstyles/sheet.png", scale=4,
                    labels=labels)
    print("wrote sprites/hairstyles/ (4 txt + 1x + view + sheet)")


if __name__ == "__main__":
    main()

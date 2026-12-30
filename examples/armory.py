"""Armory proof: v0.10 armor windows composed on figures.

Four kits (knight / infantry / robe / squire) paste face + torso + helm +
greaves + pauldrons + shield in the documented order, auto_ink, and must
validate clean (shield w glint is the only keep). Run:
python examples/armory.py -> sprites/armory/ (4 views + sheet).
"""
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, check, anim,
                     TUNIC_32, PLATE_32, ROBE_BODICE_32, SHIELD_16,
                     HELM_NASAL_32, HELM_KETTLE_32, GREAVE_32, PAULDRON_32)

KITS = [
    ("knight", PLATE_32, HELM_NASAL_32, True, True),
    ("infantry", TUNIC_32, HELM_KETTLE_32, True, True),
    ("robe", ROBE_BODICE_32, None, False, False),
    ("squire", TUNIC_32, None, True, True),
]


def build(torso, helm, shielded, plated):
    c = Canvas(20, 26, HERO_PALETTE, HERO_RAMPS)
    c.block(6, 1, HUMAN_32)
    if shielded:
        c.block(0, 11, SHIELD_16)
    c.block(4, 8, torso)
    if helm is not None:
        c.block(4, 0, helm)
    if plated:
        c.block(4, 7, PAULDRON_32)
    c.block(4, 17, GREAVE_32)
    c.auto_ink()
    return c


def main():
    import os
    os.makedirs("sprites/armory", exist_ok=True)
    panels, labels = [], []
    for name, torso, helm, shielded, plated in KITS:
        c = build(torso, helm, shielded, plated)
        v = check(c, keeps=("o", "w"))
        bad = [m for m in v.warnings if not m.startswith(("unused", "NOTE"))]
        print(f"{name}: ok={v.ok} " + ("clean" if not bad else str(bad)))
        assert v.ok, (name, v.warnings)
        assert not any(m.startswith("isolated") for m in v.warnings), (name, v.warnings)
        c.save_txt(f"sprites/armory/{name}.txt")
        c.save_png(f"sprites/armory/{name}_1x.png")
        c.save_view(f"sprites/armory/{name}_view.png")
        panels.append(c)
        labels.append(name)
    anim.save_sheet(panels, "sprites/armory/sheet.png", scale=4, labels=labels)
    print("wrote sprites/armory/ (4 kits + sheet)")


if __name__ == "__main__":
    main()

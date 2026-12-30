"""Attack32 slash golden: anticipation -> smear -> impact -> recover.

Blesses TIMINGS["attack"] with a shipped slash (was provisional): sword
raised back (anticipation), arc-trail + smear in-between, lunge + burst
at the tip (impact), settle to base (recover). Ground planted, pivot
lunge confirmed intent (registration notes, not a gate).
Run: python examples/attack32.py
"""
from pixellm import load_txt, anim

BASE = "sprites/hero32/hero32.txt"


def build() -> list:
    base = load_txt(BASE)
    # anticipation: sword arm cocked up-back (redraw right arm + sword high)
    ant = base.clone()
    ant.rect(".", 21, 18, 6, 14)  # erase sword arm zone
    ant.limb("t", 22, 15, 25, 12, 4, 3)
    ant.rect("l", 24, 9, 2, 2)
    ant.rect("L", 22, 11, 5, 2)
    ant.rect("m", 24, 5, 1, 5)
    ant.rect("M", 25, 5, 1, 5)
    ant.block(23, 9, "sss\nsSs\nsSs\nsS_")
    ant.px("t", 24, 17)  # join the orphaned sleeve-shadow tip into the raised arm
    ant.auto_ink()
    # smear: union of ant and a 3px-right shift blended checker + trail dots
    sme = anim.smear(ant, 3, 1)
    sme = anim.arc_trail(sme, [(26, 8), (29, 12), (29, 17)], "w", "o", 1, True)
    sme.auto_ink()
    # impact: lunge forward 2px (pivot drift is intent), burst at tip
    imp = base.clone()
    imp.rect(".", 21, 18, 6, 14)
    imp.limb("t", 22, 15, 26, 18, 4, 3)
    imp.rect("l", 26, 17, 2, 2)
    imp.rect("L", 24, 19, 5, 2)
    imp.rect("m", 26, 20, 1, 5)
    imp.rect("M", 27, 20, 1, 5)
    imp.block(25, 16, "sss\nsSs\nsSs\nsS_")
    imp = anim.burst(imp, 27, 22, 2, "w", "m", "w", shards=6)
    imp.auto_ink()
    rec = base.clone()
    return [ant, sme, imp, rec]


def main() -> int:
    import json as _json
    import os as _os
    frames = build()
    tags = ["anticipation", "smear", "impact", "recover"]
    for i, (c, t) in enumerate(zip(frames, tags)):
        if t == "smear":
            kw = {"effect": True}
        elif t == "impact":
            kw = {"effect": True}
        else:
            kw = {"keeps": ("o", "w")}
        for m in c.validate(**kw):
            print(f"WARN [{t}]:", m)
    _os.makedirs("sprites/attack32", exist_ok=True)
    for c, t in zip(frames, tags):
        c.save_txt(f"sprites/attack32/attack32_{t}.txt")
    frames[2].save_png("sprites/attack32/attack32_1x.png")
    frames[2].save_view("sprites/attack32/attack32_view.png")
    anim.save_gif(frames, "sprites/attack32/attack32_slash.gif",
                  scale=4, durations=anim.TIMINGS["attack"], tags=tags)
    with open("sprites/attack32/timings.json", "w") as fh:
        _json.dump({"preset": "attack"}, fh)
    reg = anim.registration(frames)
    print("registration:", reg["notes"] or "planted")
    mr = anim.motion_report(frames)
    print("motion:", mr["diffs"], "seam:", mr["loop_seam"])
    print("wrote sprites/attack32/ (4 frames + gif + timings.json)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

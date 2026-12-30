"""32x32 mage cast golden: gather -> channel -> release -> dissipate.

Blesses TIMINGS["cast"] with a real shipped cast (was provisional).
Robe body via robe() (tapered, never tubes), HUMAN_32 face, staff haft
with GEM_16 socket, planted staff (body crouches, staff stays).
Run: $env:PYTHONPATH="."; python examples/mage32.py
"""
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, STAFF_16,
                      GRIP_32, FIST_32, anim)

W, H = 32, 32


def build(dy_body: int = 0, gem_flash: bool = False,
          sparks: bool = False) -> Canvas:
    c = Canvas(W, H, HERO_PALETTE, HERO_RAMPS)
    # -- robe: waist 11..20 at y13, hem 17 rows to the ground --
    c.robe("t", 11, 20, 13, 17, folds=2)
    # belt + buckle over the drape
    c.hband("l", 12, 20, 21, 2, sag=1)
    c.rect("m", 15, 22, 3, 2)
    c.px("w", 15, 22)  # buckle glint (deliberate)
    # -- head: egg + hair cap + proven face, shifted by stance --
    dy = dy_body
    c.ellipse("s", 11, 3 + dy, 10, 10)
    c.ellipse("S", 18, 4 + dy, 3, 8)
    c.ellipse("H", 10, 2 + dy, 12, 5)
    c.rect("H", 10, 5 + dy, 2, 3)
    c.rect("H", 20, 5 + dy, 2, 3)
    c.rect("H", 11, 6 + dy, 10, 1)
    c.block(12, 7 + dy, HUMAN_32)
    c.line("o", [(12, 13 + dy), (20, 13 + dy)])
    if dy > 0:
        # crouch drops the jaw off the chin line: join the exposed robe
        # corner to the face mass or it strands as a single (see review).
        c.px("S", 20, 13)
    # -- staff: planted haft + STAFF_16 socket head (stands beside the
    # head, never over it — windows erase where they are '.', so a wide
    # socket pasted over the face eats it). Socket core blooms on channel.
    c.rect("L", 24, 12, 2, 17)          # haft (joins the socket stub)
    c.rect("l", 24, 15, 2, 1)           # wrap bands
    c.rect("l", 24, 20, 2, 1)
    c.rect("l", 24, 25, 2, 1)
    c.block(22, 0, STAFF_16)            # socket ring + hot core
    if gem_flash:
        # bloom sits ON TOP of the socket (joins the hot core below it);
        # repainting the ring itself would orphan its corners (reviewed,
        # rejected — the ring is structure, not noise)
        c.px("w", 24, 0)
        c.px("w", 25, 0)
    if sparks:
        for sx, sy in ((20, 3), (20, 4), (28, 6), (28, 7)):
            c.px("w", sx, sy)           # release sparks: 2px pairs, never singles
    # -- hands: grip over haft, fist at robe edge --
    c.block(22, 19 + dy, GRIP_32)
    c.block(7, 20 + dy, FIST_32)
    c.auto_ink()
    return c


def main() -> int:
    import json as _json
    import os as _os
    frames = [build(1, False, False),    # gather: crouched anticipation
              build(0, True, False),     # channel: upright, gem blooms
              build(-1, True, True),     # release: risen, flash + sparks
              build(0, False, False)]    # dissipate: settle to base
    tags = ["gather", "channel", "release", "dissipate"]
    for i, (c, t) in enumerate(zip(frames, tags)):
        keeps = ("o", "w", "R") if t == "release" else ("o", "w")
        for m in c.validate(keeps=keeps):
            print(f"WARN [{t}]:", m)
    _os.makedirs("sprites/mage32", exist_ok=True)
    for c, t in zip(frames, tags):
        c.save_txt(f"sprites/mage32/mage32_{t}.txt")
    frames[1].save_png("sprites/mage32/mage32_1x.png")
    frames[1].save_view("sprites/mage32/mage32_view.png")
    anim.save_gif(frames, "sprites/mage32/mage32_cast.gif",
                  scale=4, durations=anim.TIMINGS["cast"], tags=tags)
    with open("sprites/mage32/timings.json", "w") as fh:
        _json.dump({"preset": "cast"}, fh)
    reg = anim.registration(frames)
    print("registration:", reg["notes"] or "planted")
    print("wrote sprites/mage32/ (4 frames + gif + timings.json)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

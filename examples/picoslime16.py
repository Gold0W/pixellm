"""16x16 PICO-8 slime golden: the non-hero house proof.

Same grammar as slime16 (dome + highlight + simple face + anchored puddle),
redrawn on PICO-8 with its derived shade map (g->m). Reviewed with
--house pico: natives must not flag as off-house.
Run: $env:PYTHONPATH="."; python examples/picoslime16.py
"""
from pixellm import Canvas, PICO8, PICO8_RAMPS, anim


def build(squash: int = 0) -> Canvas:
    c = Canvas(16, 16, PICO8, PICO8_RAMPS)
    # dome: wide ellipse, squash drops 1px on the idle frame
    c.ellipse("g", 2, 4 + squash, 12, 9 - squash)
    # shadow mass, lower right (upper-left light)
    c.ellipse("m", 9, 8 + squash, 5, 5 - squash)
    # highlight: 2px upper-left + 1px glint (deliberate)
    c.px("w", 5, 6 + squash)
    c.px("w", 6, 6 + squash)
    c.px("w", 5, 5 + squash)
    # face: 2x1 eyes + 2px mouth, all ink
    c.px("o", 6, 9 + squash)
    c.px("o", 9, 9 + squash)
    c.px("o", 7, 11 + squash)
    c.px("o", 8, 11 + squash)
    # puddle anchors the dome (no floating slime)
    c.ellipse("m", 3, 12, 10, 3)
    c.auto_ink()
    return c


def main() -> int:
    a = build(0)
    b = build(1)  # squash frame: 1px shorter, 1px lower
    for name, c in (("contact", a), ("squash", b)):
        v = c.validate(house="pico")
        print(f"[{name}] colors={sorted({k for r in c.rows() for k in r if k != '.'})}")
        for m in v:
            print(f"WARN [{name}]:", m)
    a.save_txt("sprites/picoslime16/picoslime16.txt")
    b.save_txt("sprites/picoslime16/picoslime16_squash.txt")
    a.save_png("sprites/picoslime16/picoslime16_1x.png")
    a.save_view("sprites/picoslime16/picoslime16_view.png")
    anim.save_gif([a, b], "sprites/picoslime16/picoslime16_idle.gif",
                  scale=6, durations=[250, 250],
                  tags=["contact", "squash"])
    print("wrote sprites/picoslime16/ (txt + views + idle gif)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""take_hit demo: blink -> flash+knockback -> base, before/after views.

Proves hurt_flash / take_hit do what the brute hand-rolled past:
flash in place (no fullscreen slab), 1px knockback, TIMINGS["hurt"] beats.
Run: $env:PYTHONPATH="."; python examples/take_hit_demo.py
"""
from pixellm import load_txt, anim

BASE = "sprites/hero32/hero32.txt"
EYES = [(14, 8, "S"), (17, 8, "S")]  # hero32 eye cells -> socket lid


def main() -> None:
    c = load_txt(BASE)
    shut, hurt, base = anim.take_hit(c, EYES)
    # take_hit returns 3 frames (shut/hurt/base); hurt beats are [flash, hold]
    # so the chain plays shut 90ms -> flash 220ms -> base hold 400ms.
    anim.save_gif([shut, hurt, base], "sprites/hero32/hero32_hit.gif",
                  scale=4, durations=[90, 220, 400],
                  tags=["shut", "flash", "base"])
    anim.save_sheet([c, shut, hurt], "sprites/hero32/hero32_hit_sheet.png",
                    scale=4, labels=["base", "shut", "flash"])
    anim.save_onion([c, shut, hurt], "sprites/hero32/hero32_hit_onion.png",
                    scale=4, markers=[[], [(14, 8, "#ff0000"),
                                           (17, 8, "#ff0000")], []])
    for m in hurt.validate():
        print("WARN:", m)
    print("wrote hero32_hit.gif (+ .json) + sheet + onion")


if __name__ == "__main__":
    raise SystemExit(main())

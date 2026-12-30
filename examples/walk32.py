"""Walk + idle animation: every frame is redrawn, nothing is slid.

Idle = contact/passing bob (body -1px). Walk = scissored legs redrawn per
pose (longer leg plants 1px lower, arms oppose 1px), looping
walk-a -> stand -> walk-b -> stand. GIFs use the research timings.
"""
from pixellm import load_txt, anim
from pixellm.anim import WALK_DURATIONS

HERO = "sprites/hero32/hero32.txt"


def redraw_legs(f, left_fwd: bool) -> None:
    """Erase the leg/boot zone (hips row y23 stays) and draw a step pose."""
    # clear old legs, boots, gap ink, hands, buckle bottom row
    f.rect(".", 9, 24, 14, 7)    # x9-22 y24-30: legs + boots
    f.rect(".", 6, 21, 4, 4)     # left hand zone
    f.rect(".", 22, 21, 4, 4)    # right hand zone

    if left_fwd:
        f.limb("c", 13, 23, 10, 29, 4, 3)    # left leg plants lower
        f.rect("L", 8, 28, 5, 2)
        f.rect("l", 8, 30, 5, 1)
        f.limb("c", 19, 23, 20, 27, 4, 3)    # right leg lifts
        f.rect("L", 18, 26, 5, 2)
        f.rect("l", 18, 28, 5, 1)
        lx, rx = 6, 23                        # arms oppose: L back, R fwd
    else:
        f.limb("c", 19, 23, 22, 29, 4, 3)
        f.rect("L", 19, 28, 5, 2)
        f.rect("l", 19, 30, 5, 1)
        f.limb("c", 13, 23, 12, 27, 4, 3)
        f.rect("L", 9, 26, 5, 2)
        f.rect("l", 9, 28, 5, 1)
        lx, rx = 8, 21

    # buckle bottom row lived in the erased zone — restore it
    f.rect("m", 14, 24, 3, 1)

    # hands grip at hip height, shifted with the stride
    f.block(lx, 21, """
sss
sSs
sSs
_Ss
""")
    f.block(rx, 21, """
sss
sSs
sSs
sS_
""")
    # the hand erase orphaned the sleeve-shadow tip at (25,20): merge it
    # into the adjacent grip cluster (guard reads 1px wider, no stray)
    f.px("l", 25, 20)
    f.auto_ink()


def main() -> None:
    base = load_txt(HERO)

    idle = anim.idle_bob(base, amp=1)
    anim.save_gif(idle, "sprites/hero32/hero32_idle.gif", scale=6, durations=[160, 110])
    anim.save_sheet(idle, "sprites/hero32/hero32_idle_sheet.png", scale=4,
                    labels=["contact", "passing (-1)"])

    step_a = base.clone()
    redraw_legs(step_a, left_fwd=True)
    step_b = base.clone()
    redraw_legs(step_b, left_fwd=False)
    walk = [step_a, base.clone(), step_b, base.clone()]
    for i, fr in enumerate(walk):
        print(f"-- walk frame {i} --")
        for m in fr.validate():
            print("WARN:", m)
    anim.save_gif(walk, "sprites/hero32/hero32_walk.gif", scale=6,
                  durations=list(WALK_DURATIONS))
    anim.save_sheet(walk, "sprites/hero32/hero32_walk_sheet.png", scale=4,
                    labels=["walk-a", "stand", "walk-b", "stand"])
    step_a.save_txt("sprites/hero32/hero32_walk_a.txt")
    step_a.save_view("sprites/hero32/hero32_walk_a_view.png")
    step_a.silhouette("sprites/hero32/hero32_walk_a_sil")
    print("wrote idle + walk gifs/sheets, hero32_walk_a.txt")


if __name__ == "__main__":
    main()

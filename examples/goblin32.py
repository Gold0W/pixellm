"""32x32 goblin enemy — proves the library on a second character read.

Enemy read (skill: goblin = ears + club): big pointed ears, red accent eyes,
angled brows, hook nose, fang, knob club. Same canvas/light/family as the
hero so the cast matches; deliberate asymmetry (club right) is the point.
Club lift idle is redrawn per frame; hurt frame via anim.hurt_flash.
Front view, upper-left light.
"""
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, anim

W, H, CX = 32, 32, 16

# No hair, no bright metal on a goblin: subset palette, same keys/roles.
GOBLIN_PALETTE = {k: HERO_PALETTE[k] for k in
                  ("o", "s", "S", "d", "t", "T", "L", "l", "M", "R", "c", "w")}


def build() -> Canvas:
    c = Canvas(W, H, GOBLIN_PALETTE, HERO_RAMPS)

    # legs: dark trousers, back layer; bare goblin feet (skin) to differ
    c.limb("c", 13, 23, 12, 28, 4, 3)
    c.limb("c", 19, 23, 20, 28, 4, 3)
    c.rect("t", 11, 27, 4, 2)   # left foot
    c.rect("t", 17, 27, 4, 2)   # right foot
    c.line("o", [(12, 28), (14, 28)])  # toe lines
    c.line("o", [(18, 28), (20, 28)])
    c.line("o", [(15, 28), (16, 28)])  # gap between feet

    # torso: lanky green, narrower than the hero
    c.poly("t", [(11, 14), (21, 14), (20, 23), (12, 23)])
    c.rect("T", 18, 15, 2, 8)   # shadow side (single light, left)
    # ragged loincloth: dark triangle over the hips
    c.poly("c", [(12, 22), (20, 22), (16, 27)])
    c.rect("l", 12, 21, 8, 1)   # waist cord

    # arms: bare green, hang to hip height
    c.limb("t", 11, 15, 9, 21, 4, 3)
    c.limb("T", 12, 15, 10, 21, 1, 1)

    # head: green egg; ears FIRST (behind head) — big CHUNKY pointed
    # triangles (2px tips, never 1px wires). No separate inner-shadow wedge:
    # thin wedges shatter into orphan pixels on the ear edge; the ears read
    # by silhouette + outline + the head shadow beside their base.
    c.poly("t", [(11, 6), (6, 3), (10, 12)])   # left ear
    c.poly("t", [(21, 6), (26, 3), (22, 12)])  # right ear
    c.ellipse("t", 11, 4, 10, 9)
    c.ellipse("T", 18, 5, 3, 7)   # head shadow side
    # junction merges (read at 1x, each deliberate): shadow wraps the head
    # top, cheek shadow joins at the jaw, torso corners merge into the legs.
    c.px("T", 18, 5)
    c.px("T", 18, 11)
    c.px("c", 12, 23)
    c.px("c", 20, 23)

    # face: RED accent eyes (pop vs green), stepped angry brows (each step
    # is 2 connected px — 1px diagonals come out dotted), hook nose with
    # dark underside, jagged mouth + one white side fang. `_` keepers only.
    c.rect("d", 12, 6, 2, 1)   # left brow, outer step
    c.rect("d", 14, 7, 2, 1)   # left brow, inner step (lower = angry)
    c.rect("d", 18, 6, 2, 1)   # right brow, outer step
    c.rect("d", 16, 7, 2, 1)   # right brow, inner step
    c.block(12, 8, """
SSRSSRSS
__sdds__
__ssss__
_ddwdd__
__ssss__
""")
    return c


def main() -> None:
    idle0 = build()
    idle1 = build()  # same base; the club lift below is redrawn per frame
    # club (right hand, tucked close): 2px shaft, knob head — drawn per
    # frame so the lift is a redrawn pose, not a slid part.
    for fr, dy in ((idle0, 0), (idle1, -2)):
        fr.thick_line("L", [(23, 20 + dy), (25, 27 + dy)], 2)
        fr.ellipse("L", 21, 13 + dy, 6, 5)    # knob
        fr.ellipse("M", 24, 14 + dy, 2, 3)    # knob shade
        fr.rect("l", 22, 17 + dy, 4, 1)       # knob band
        fr.px("w", 22, 14 + dy)               # knob glint
    # hands grip the shaft (front layer, over shaft)
    for fr in (idle0, idle1):
        fr.block(22, 21, """
sss
sSs
sSs
sS_
""")
        fr.block(7, 21, """
sss
sSs
sSs
_Ss
""")
        fr.auto_ink()

    for i, fr in enumerate((idle0, idle1)):
        print(f"-- frame {i} --")
        for m in fr.validate():
            print("WARN:", m)

    idle0.save_txt("sprites/goblin32/goblin32.txt")
    idle0.save_png("sprites/goblin32/goblin32_1x.png")
    idle0.save_view("sprites/goblin32/goblin32_view.png")
    idle0.silhouette("sprites/goblin32/goblin32_sil")
    anim.save_gif([idle0, idle1], "sprites/goblin32/goblin32_idle.gif", scale=6,
                  durations=[200, 150])
    anim.save_sheet([idle0, idle1], "sprites/goblin32/goblin32_sheet.png", scale=4,
                    labels=["idle0 club-low", "idle1 club-high"])
    hurt = anim.hurt_flash(idle0)
    hurt.save_png("sprites/goblin32/goblin32_hurt_1x.png")
    print("wrote sprites/goblin32/ (txt + views + idle gif/sheet + hurt frame)")


if __name__ == "__main__":
    main()

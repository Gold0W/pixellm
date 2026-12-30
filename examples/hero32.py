"""32x32 hero demo — proves pixellm helps LLMs. Front view, upper-left light."""
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS
from pixellm.faces import HUMAN_32

W, H = 32, 32
CX = 16  # centre line

c = Canvas(W, H, HERO_PALETTE, HERO_RAMPS)

# -- stance joints (comment first, then shapes) --
# centre 16; head 11..20 y3..12; shoulders y14; elbows y18; wrists y22
# hips y23; knees y26; ankles y28; feet 3px, gap 1px at centre

# legs (trousers, back layer)
c.limb("c", 13, 23, 12, 28, 4, 3)
c.limb("c", 19, 23, 20, 28, 4, 3)

# boots: cuff + sole so they don't read as trousers
c.rect("L", 10, 27, 5, 2)   # left boot cuff
c.rect("L", 17, 27, 5, 2)   # right boot cuff
c.rect("l", 10, 29, 5, 1)   # soles
c.rect("l", 17, 29, 5, 1)
c.line("o", [(15, 28), (15, 29)])  # gap / ink between boots
c.line("o", [(16, 28), (16, 29)])

# torso tunic: tapered poly, not capsule (shoulders 10..22, waist 11..21)
c.poly("t", [(10, 14), (22, 14), (21, 23), (11, 23)])
# tunic shadow: right side 2 cols + under arms (single light from left)
c.rect("T", 19, 15, 2, 8)
c.poly("T", [(10, 19), (12, 19), (11, 23), (10, 23)])
c.poly("T", [(22, 19), (20, 19), (21, 23), (22, 23)])

# tunic folds: 2 short tapered shadows rising from waist (clothes are layered, not slabs)
# set 1px in from shadow edges so no 1px base sliver gets isolated
c.line("T", [(14, 19), (14, 21)])
c.line("T", [(18, 19), (18, 21)])

# collar + belt: curved bands dipping toward viewer (top-down 3/4 camera)
c.hband("L", 12, 20, 13, 2, sag=1)   # collar
c.hband("l", 11, 21, 22, 2, sag=1)   # belt
c.rect("m", 14, 22, 3, 3)            # buckle (3x3 covers belt dip so no isolated l)
c.px("w", 14, 22)                    # buckle glint (deliberate isolated pixel)

# chest gem: 2 identifying px + glint, small accent area only
c.rect("R", 15, 17, 2, 2)
c.px("w", 15, 17)

# arms: sleeve (tunic) upper, skin hands hang at hip height
c.limb("t", 10, 15, 8, 21, 4, 3)
c.limb("t", 22, 15, 24, 21, 4, 3)
# sleeve shadow edge (right side of each sleeve)
c.limb("T", 11, 15, 9, 21, 1, 1)
c.limb("T", 23, 15, 25, 21, 1, 1)

# sword BEFORE hands so hands grip over it (back-to-front)
# grip peeks 1px above hand, guard peeks 1px each side, blade below

# head base: egg (skin), 10 wide x 10 tall
c.ellipse("s", 11, 3, 10, 10)
# head shadow side: 2 cols on right (light from upper left)
c.ellipse("S", 18, 4, 3, 8)
# hair: SHORT cap on the crown only. Fringe ends above the brows with
# forehead skin showing; short sideburns stop at y8; NO ear nubs, NO long
# cheek locks (round ears + cheek ruff is what read as monkey). A 2px
# cowlick breaks the ball silhouette on top.
c.ellipse("H", 10, 2, 12, 5)
c.rect("H", 10, 5, 2, 3)    # short sideburn, left (ends y7)
c.rect("H", 20, 5, 2, 3)    # short sideburn, right
c.rect("h", 10, 6, 2, 2)    # sideburn shadow
c.rect("h", 20, 6, 2, 2)
c.rect("H", 11, 6, 10, 1)   # fringe row (hairline sits right above the brows)
c.px("H", 13, 1)            # cowlick tuft (touches cap at (13,2))
c.px("H", 14, 1)

# face 8x6 at (12,7): proven HUMAN_32 window (see pixellm/faces.py for why
# each row is the way it is — the short version: skin-dominant, inward
# eyes, chin drawn in-block, never a bar over the mouth).
c.block(12, 7, HUMAN_32)

# sword held in right hand, pointing down beside leg:
# grip overlaps hand, guard above blade, blade 2 wide with pointed tip
c.rect("l", 23, 20, 2, 2)   # grip (hand at 22,21 overlaps this)
c.rect("L", 21, 22, 5, 2)   # guard (5x2: 1x2 peeks each side, connected so no stray warning)
c.rect("m", 23, 23, 1, 6)   # blade light edge
c.rect("M", 24, 23, 1, 6)   # blade shadow edge
c.poly("m", [(23, 28), (25, 28), (24, 30)])  # tip
c.px("w", 23, 23)           # fuller glint at top (blade stays connected below)

# hands AFTER sword: mittens grip over guard/grip (front layer)
c.block(7, 21, """
sss
sSs
sSs
_Ss
""")
c.block(22, 21, """
sss
sSs
sSs
sS_
""")

# collar overlap line under the chin (chin cleft lives in the face block)
c.line("o", [(12, 13), (20, 13)])

# ink last: silhouette ring only (no per-part seams)
c.auto_ink()

warns = c.validate(max_colors=16)
print(f"size {W}x{H} colors {sorted({k for r in c.rows() for k in r if k != '.'})}")
for m in warns:
    print("WARN:", m)

c.save_txt("sprites/hero32/hero32.txt")
c.save_png("sprites/hero32/hero32_1x.png")
c.save_view("sprites/hero32/hero32_view.png")
print("wrote sprites/hero32/hero32.txt + 1x + view")

"""48px construct-route demo: kid NPC built by the light engine (Figure).

Code builds the figure (one light, clean ink); the face/hands are drawn
as full-size windows. Ends in the same txt/png/view + validator pipeline.
View: front, top-down 3/4. Outline: dark plum ink. Light: upper left.
"""
from pixellm import HERO_PALETTE, HERO_RAMPS, Region, Light, Figure
from pixellm.light import limb, band, pair, figure_to_canvas

CX = 16.0
W, H = 32, 48

RAMPS = {
    "skin": ("s", "s", "S", "d"),
    "hair": ("H", "H", "h", "o"),
    "tunic": ("t", "t", "T", "o"),
    "leather": ("L", "L", "l", "o"),
    "trouser": ("c", "c", "c", "o"),
    "ball": ("R", "R", "R", "o"),
}

regions: list[Region] = []
# legs: short, slim, taper 4->3 (kid). Realistic limbs, not capsules.
regions.append(Region("leg_l", "trouser", limb((13, 32), (12, 40), 4, 3)))
regions.append(Region("leg_r", "trouser", limb((19, 32), (20, 40), 4, 3)))
# boots: cuff + slab reads as boot only with both; soles drawn in ops.
# Flat panels (volume=0): leather goods shade as one tone, no speckle.
regions.append(Region("boot_l", "leather", ((10, 40), (15, 43)), line="ink",
                      volume=0.0))
regions.append(Region("boot_r", "leather", ((17, 40), (22, 43)), line="ink",
                      volume=0.0))
# torso: tapered poly, shoulders show their top plane (tilt up).
regions.append(Region("torso", "tunic", ((9, 20), (23, 20), (22, 32), (10, 32)),
                         tilt=(0.0, -0.3)))
# arms hang at hip height, close to the body, overlap torso edge.
regions += pair("arm", "tunic", limb((10, 21), (7, 30), 4, 3), CX,
                tilt=(0.2, 0.0), cast=(1, 1))
# collar + belt: curved bands, dipping toward viewer (camera is above).
# Flat (volume=0) so the bands read as single tones, not noisy shading.
regions.append(Region("collar", "leather", band(12, 20, 19, 2, 1),
                      line="shade", volume=0.0))
regions.append(Region("belt", "leather", band(10, 22, 31, 2, 1),
                      line="shade", volume=0.0))
# head: egg 12x14 (kid head ~37% of 41px figure). Ears drawn in ops.
regions.append(Region("head", "skin", ((10, 4), (22, 18)), ellipse=True,
                      tilt=(0.0, 0.0), cast=(1, 2), volume=0.8))
# hair: cap covering upper ~40%, sides join the face as one clump.
# volume 0.6: round but calm — full volume speckles the cap edge.
regions.append(Region("hair", "hair", ((9, 2), (23, 11)), ellipse=True,
                      line="shade", groups=("hair",), volume=0.6))
# prop: red ball held at the side (circle + shine = reads as ball).
regions.append(Region("ball", "ball", ((24, 32), (29, 37)), ellipse=True,
                      line="ink"))

fig = Figure(
    size=(W, H),
    palette={k: HERO_PALETTE[k] for k in
             ("o", "s", "S", "d", "H", "h", "t", "T", "L", "l", "R", "c", "w")},
    ramps=RAMPS,
    regions=regions, light=Light(direction=(-0.5, -0.7, 0.9)),
    ops=[
        # ears: 1-2px bumps, never a smooth disc head
        ("block", (8, 10), "ss\nSS"),
        ("block", (22, 10), "ss\nSS"),
        # face 8x6 at full size: socket band, 1px eyes, 2px nose,
        # one skin gap row, short 2px kid mouth
        ("block", (12, 9), "SddSSddS\nSoSSSSoS\nSSSSSSSS\nSSSddSSS\n"
                           "ssssssss\nSSSddSSS"),
        # hands: inked mittens, shadowed underside, at hip height
        ("block", (6, 30), "sss\nsSs\nsSs\n_Ss"),
        ("block", (23, 30), "sss\nsSs\nsSs\nsS_"),
        # boot soles so boots don't read as trousers
        ("line", "o", [(10, 43), (15, 43)]),
        ("line", "o", [(17, 43), (22, 43)]),
        ("line", "l", [(10, 42), (15, 42)]),
        ("line", "l", [(17, 42), (22, 42)]),
        # tunic folds: 2 tapered shadows rising from the waist
        ("line", "T", [(13, 28), (13, 31)]),
        ("line", "T", [(19, 28), (19, 31)]),
        # ball shine: one shape, not speckles
        ("line", "w", [(25, 33), (25, 35)]),
        # junction merges (each read at 1x, each deliberate):
        # ear/hair junction into the cap, cheek into the socket band,
        # collar tips into the belt, sleeve speckle into the sleeve,
        # boot-cuff tops into the leg/boot separation ink.
        ("px", "H", [(10, 10)]),
        ("px", "S", [(11, 11)]),
        ("px", "l", [(20, 20), (16, 21)]),
        ("px", "t", [(7, 29)]),
        ("px", "o", [(12, 41), (19, 41)]),
    ],
)

c = figure_to_canvas(fig, HERO_RAMPS)
c.despeckle()  # merge light-engine single-tone speckles (eyes/glints kept)

for m in c.validate(16):
    print("WARN:", m)
print("fingerprint:", c.fingerprint())

c.save_txt("sprites/npc48/npc48.txt")
c.save_png("sprites/npc48/npc48_1x.png")
c.save_view("sprites/npc48/npc48_view.png")
print("wrote sprites/npc48/npc48.txt + 1x + view")

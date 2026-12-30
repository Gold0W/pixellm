"""48x48 deluxe hero — knight of the same cast as hero32, built to prove the
library scales past 32px on the construct route.

Code builds the figure (regions, one light, clean ink); face, fists and
details are drawn as full-size windows. View: front, top-down 3/4.
Outline: dark plum ink. Light: upper left.
"""
from pixellm import HERO_PALETTE, HERO_RAMPS, Region, Light, Figure
from pixellm.light import limb, band, pair, figure_to_canvas

CX = 24.0
W, H = 48, 48

# Stance joints (comment first): centre x=24; helm y2..13, face y11..19,
# gorget y19..20, shoulders y20, elbows y27, wrists y32, fists y30..35,
# hips y33, knees y38, ankles y42, boots y42..46, sword point-down right.
# Figure is y2..46 (44 tall); head ~15px, ~34% — reads adult.

RAMPS = {
    "skin": ("s", "s", "S", "d"),
    "steel": ("m", "m", "M", "o"),
    "leather": ("L", "L", "l", "o"),
    "tunic": ("t", "t", "T", "o"),
    "trouser": ("c", "c", "c", "o"),
    "plume": ("R", "R", "R", "o"),
}

regions: list[Region] = []
# legs: taper 5->4 (adult, realistic — not tubes).
regions += pair("leg", "trouser", limb((21, 33), (19, 42), 5, 4), CX)
# boots: cuff + sole read as boots (ops draw the soles); flat panels.
regions.append(Region("boot_l", "leather",
                      ((17, 42), (22, 42), (22, 46), (17, 46)), line="ink",
                      volume=0.0))
regions.append(Region("boot_r", "leather",
                      ((26, 42), (31, 42), (31, 46), (26, 46)), line="ink",
                      volume=0.0))
# breastplate: tapered poly, shoulders show their top plane (tilt up).
regions.append(Region("torso", "steel", ((15, 20), (33, 20), (31, 33), (17, 33)),
                      tilt=(0.0, -0.25), groups=("plate",)))
# tabard: cloth panel over steel, swallowtail hem (ink hem edge = chosen).
regions.append(Region("tabard", "tunic",
                      ((20, 24), (28, 24), (27, 34), (24, 37), (21, 34)),
                      line="ink"))
# pauldrons: domes over the shoulders (ink plate-separation line vs torso).
regions.append(Region("pauldron_l", "steel", ((10, 18), (19, 25)),
                       ellipse=True, tilt=(0.0, -0.35), cast=(1, 1)))
regions.append(Region("pauldron_r", "steel", ((29, 18), (38, 25)),
                       ellipse=True, tilt=(0.0, -0.35), cast=(1, 1)))
# arms hang close, overlap the torso edge; sleeves cloth, fists in ops.
regions += pair("arm", "tunic", limb((14, 22), (12, 32), 5, 4), CX,
                tilt=(0.2, 0.0), cast=(1, 1))
# gorget: same steel as the torso (shared group => no seam between them).
regions.append(Region("gorget", "steel", band(19, 19, 29, 2, 1),
                      line=None, groups=("plate",), volume=0.0))
# belt: curved band dipping toward viewer; shade line (detail, not seam).
regions.append(Region("belt", "leather", band(16, 32, 32, 3, 2),
                      line="shade", volume=0.0))
# head: egg; chin over the gorget draws the chosen neckline.
regions.append(Region("head", "skin", ((17, 7), (31, 20)), ellipse=True,
                      tilt=(0.0, 0.0), cast=(1, 2), volume=0.8))
# helm: dome over the crown (ink rim over the face = chosen line).
regions.append(Region("helm", "steel", ((16, 4), (32, 13)), ellipse=True,
                      tilt=(0.0, -0.35), volume=0.8, groups=("helm",)))
# helm band: same steel, no seam (sits on the dome).
regions.append(Region("helmband", "steel", band(17, 11, 31, 2, 1),
                      line=None, groups=("helm",), volume=0.0))
# plume: flame shape above the helm (ink base line = chosen).
regions.append(Region("plume", "plume", ((21, 2), (27, 2), (25, 8), (23, 8)),
                      cast=(0, 1)))
# sword, point down in the right fist: guard, grip, pommel, then blade.
# Guard + grip drawn before the fist block so the hand grips OVER them.
# (Shapes need 4 corners — a 2-point polygon rasterizes as a line, which
# leaves the grip as stray pixels instead of a mass.)
regions.append(Region("guard", "leather", ((32, 35), (41, 35), (41, 37),
                                           (32, 37)), volume=0.0))
regions.append(Region("grip", "leather", ((35, 27), (37, 27), (37, 31),
                                          (35, 31)), volume=0.0))
regions.append(Region("blade", "steel", ((36, 36), (39, 36), (39, 43),
                                         (37, 45), (36, 43)), volume=0.3))

fig = Figure(
    size=(W, H),
    palette={k: HERO_PALETTE[k] for k in
             ("o", "s", "S", "d", "w", "t", "T", "L", "l", "m", "M", "R", "c")},
    ramps=RAMPS,
    regions=regions, light=Light(direction=(-0.5, -0.7, 0.9)),
    ops=[
        # face 12x9 at full size: helm-shadow band, short brows, inward
        # 1px eyes, 4px nose underside, skin gap, 4px mouth, carved chin.
        # Skin-dominant: S lives at edges/sockets/nose/chin, never full rows.
        ("block", (18, 11), "SSSSSSSSSSSS\nsdddssssddds\nsssoSSSSosss\n"
                            "SSsoSSSSosSS\nSsssddddssss\nSssssssssssS\n"
                            "Ssssddddssss\nSSsssSSsssSS\nSSssssssssSS"),
        # fists 6x6: knuckle grooves, shadowed underside, thumb on the
        # sword hand; '_' keeps the arm behind at rounded corners.
        ("block", (9, 29), "sssssS\nsssdsS\nsssdsS\nsssssS\nsSSSSS\n_SSSS_"),
        ("block", (32, 30), "sssssS\nsssssS\ndssssS\ndssssS\nsSSSSS\n_SSSS_"),
        # boot soles + cuff shadow + gap ink (cuff+sole = boots, not trousers)
        ("line", "o", [(17, 46), (22, 46)]),
        ("line", "o", [(26, 46), (31, 46)]),
        ("line", "l", [(17, 45), (22, 45)]),
        ("line", "l", [(26, 45), (31, 45)]),
        ("line", "l", [(17, 42), (22, 42)]),
        ("line", "l", [(26, 42), (31, 42)]),
        ("line", "o", [(24, 42), (24, 45)]),
        # tabard folds: 2 tapered shadows rising from the waist
        ("line", "T", [(22, 28), (21, 34)]),
        ("line", "T", [(26, 28), (27, 34)]),
        # sleeve folds: short diagonals following each arm (self-connecting)
        ("line", "T", [(11, 24), (10, 27)]),
        ("line", "T", [(35, 24), (36, 27)]),
        # leather cuffs above each fist (separate bands, not painted sleeves)
        ("poly", "L", [(9, 27), (13, 27), (13, 29), (9, 29)]),
        ("poly", "L", [(32, 28), (36, 28), (36, 30), (32, 30)]),
        # breastplate center ridge (steel catches light between gorget/tabard)
        ("line", "M", [(24, 21), (24, 24)]),
        # pauldron rim trim: arcs following each dome (separate bands)
        ("line", "M", [(11, 22), (15, 24), (18, 22)]),
        ("line", "M", [(37, 22), (33, 24), (30, 22)]),
        # belt tongue hanging below the buckle (classic hardware)
        ("poly", "l", [(23, 34), (25, 34), (24, 37)]),
        # belt buckle + glint (deliberate isolated pixels)
        ("block", (22, 31), "mmmm\nmmmm\nmmmm"),
        ("px", "w", [(23, 32)]),
        # sword fuller groove + pommel cap + plume fold + helm glint
        # (pommel stays solid m: a w glint in its middle would split it
        # into two strays — glints live on larger masses: helm, buckle)
        ("line", "M", [(37, 37), (37, 42)]),
        ("px", "m", [(35, 26), (36, 26), (37, 26)]),
        ("line", "d", [(24, 3), (24, 7)]),
        ("px", "w", [(19, 6)]),
        # cheek scar: 2px-wide staircase sweeping into the mouth mass (age-line
        # brown, not black — reads as a healed scar, not dirt; a 1px diagonal
        # would dot. Judge at 8x; erase if rash.
        ("line", "d", [(19, 15), (20, 15)]),
        ("line", "d", [(20, 16), (21, 16)]),
        ("px", "d", [(21, 17)]),
        # junction merges (each read at 1x, each deliberate):
        # pauldron light-speckle into the shade mass, fist corner into the
        # fist mass (never strand a 1px silhouette pixel).
        ("px", "M", [(27, 21)]),
        ("px", "S", [(32, 34)]),
        # detail-loop strays, same rule: socket shadow under the eye
        # (orphaned when the scar landed), trim-arc tips into pauldron
        # edge mass, fold ends + torso edge into surrounding masses.
        ("px", "d", [(21, 15)]),
        ("px", "m", [(11, 22), (30, 22), (37, 22)]),
        ("px", "t", [(15, 23), (10, 26)]),
        ("px", "M", [(32, 24)]),
        ("px", "L", [(36, 27)]),
    ],
)

c = figure_to_canvas(fig, HERO_RAMPS)
c.despeckle()  # merge light-engine single-tone speckles (eyes/glints kept)

for m in c.validate(16):
    print("WARN:", m)
print("fingerprint:", c.fingerprint())

c.save_txt("sprites/hero48/hero48.txt")
c.save_png("sprites/hero48/hero48_1x.png")
c.save_view("sprites/hero48/hero48_view.png")
print("wrote sprites/hero48/hero48.txt + 1x + view")

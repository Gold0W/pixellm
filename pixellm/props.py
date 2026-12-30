"""Scenery windows — hand-drawn props in the parts.py style: one character per
pixel, '_' keeps, '.' erases, ink outlines drawn in (props sit on scenery,
not on a body mass). Same rules: no strays except deliberate glints;
clusters not confetti.

Keys (HERO palette): o ink (outlines only — validator skips ink),
s/S/d skin ramp (mushroom? no — kept out; this set is rock/bush/flower),
t/T cloth green (foliage), L/l leather browns (bark/soil), m/M steel greys
(rock values — keys are values, not materials), R accent red (berries/bloom,
deliberate), w glints, c dark soil.
"""

# 8x7 rock: light dome upper-left, shadow mass lower-right, 2px crevice.
# Ink ring drawn in (props need their own silhouette on scenery).
ROCK_8 = """..oooo..
.ommmMMo
ommmmMMo
omMcMMMo
omMcMMMo
oMMMMMMo
.oooooo."""

# 10x8 bush: foliage blob, shade pockets right + underside (reads grounded),
# ink silhouette + grass-green base. Asymmetric on purpose — natural objects
# don't mirror; clusters stay chunky so nothing flags.
BUSH_10 = """...oooo...
..otttto..
.otttttTo.
otttttTTTo
ottTTTTToo
.oTTTTTTTo
..oTTTTTo.
...oooo..."""

# 6x4 wildflowers: paired R buds on stems (pairs, never lone dots).
FLOWER_6 = """.R..R.
.R..R.
.t..t.
.t..t."""

# 11x14 tree: canopy t/T with ink ring, 2px-wide trunk columns (L over l)
# so every strand belongs to a run. Canopy shade is T on the right/under
# side (one light, upper-left). Place behind characters (alpha_composite
# order), trunk base sits on the ground row.
TREE_16 = """...oooo....
..otttto...
.otttttTo..
ottttttTTo.
ottttTTTTTo
otTTTTTTTTo
.oTTTTTTTo.
..ooTTToo..
...oLlo....
...oLlo....
...oLlo....
...oLlo....
...oLlo....
...oooo...."""

# 10x8 treasure chest: m lid with M band, L body, w lock (deliberate keep
# pair, 2px so it is a cluster not a glint), ink outline all around.
CHEST_12 = """.oooooooo.
ommmmmmmmo
ommmmmMMmo
oooooooooo
oLLLLLLLLo
oLLLwwLLLo
oLLLLLLLLo
oooooooooo"""

# 8x9 barrel: M hoops over L staves, l shading pairs inside the staves.
BARREL_10 = """.oooooo.
oMMMMMMo
oLLLLLLo
oLLLllLo
oMMMMMMo
oLLLLLLo
oLLLllLo
oMMMMMMo
.oooooo."""

# 5x10 torch: s flame with w hot core, l/L handle. No saturated R mass
# (flame is warm by hue, not by garish saturation). Holds a light source
# for lighting setups; the flame is the only non-body detail.
TORCH_10 = """..s..
.sss.
.ssws
.ssws
.sss.
..l..
..l..
..L..
..L..
..L.."""

PROPS = {
    "ROCK_8": ROCK_8,
    "BUSH_10": BUSH_10,
    "FLOWER_6": FLOWER_6,
    "TREE_16": TREE_16,
    "CHEST_12": CHEST_12,
    "BARREL_10": BARREL_10,
    "TORCH_10": TORCH_10,
}

__all__ = ["PROPS", "ROCK_8", "BUSH_10", "FLOWER_6", "TREE_16", "CHEST_12",
           "BARREL_10", "TORCH_10"]

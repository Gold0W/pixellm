"""Proven face windows — hand-drawn, validator-clean patterns.

Paste with ``block(x, y, HUMAN_32)``. Every pattern below earned its place
by fixing a real misread (see notes). Adapt colors to the character's ramp,
never the geometry: moving features breaks the spacing rules the validator
checks (eye gap, nose/mouth gap, symmetry).

Design rules baked in (pixel-art-studio characters + RESEARCH.md):
- SKIN-dominant. A full socket-shadow mask reads simian — S lives only at
  the cheek/jaw edges, eye sockets, nose underside and chin.
- Eyes INWARD with >=2px skin between. Wide-set eyes on a round head = lemur.
- Short 2px brows above the eyes only. No full-width dark brow band
  (that is a simian brow ridge).
- Nose = 2px underside. One skin gap row. Mouth 2-3px.
- The chin (cleft/shadow) is drawn IN the last window row. Never paste a
  chin/shadow bar over the mouth row — it eats the mouth and the face
  collapses into a muzzle.
"""

# 8x6 front face for ~32px figures. Origin: top-left of the window.
# Rows: brows / eyes / nose-bridge+cheeks / nose / gap / mouth+chin.
HUMAN_32 = """sddssdds
ssoSSoss
SssddssS
SssssssS
SssddssS
SSsSSssS"""

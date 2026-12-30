"""16px grid-route demo 2: cut gemstone. Proves the research wave end to end:
a hue-shifted ramp built from one midtone, cluster-disciplined facets (few
chunky shapes, never shattered), and sel-out on the lit sides.

Note: the saturation guardrail is cloth-tuned — a cut gem is all mid-ramp
jewel tones, so it legitimately exceeds it (same category as deliberate
glints). Gems and fire are saturated on purpose; tunics are not."""
from pixellm import Canvas
from pixellm.style import ramp

deep, shadow, base, light = ramp("#0484d1", 4)  # cool shadows, warm lights
PAL = {"o": "#3f2832", "D": deep, "B": shadow, "b": base, "L": light,
       "w": "#ffffff"}
RAMPS = {"b": "B", "B": "D", "D": "o", "L": "b", "w": "L"}

c = Canvas(16, 16, PAL, RAMPS)

# body first: table x6-9, girdle x3-12, pavilion point x7-8 — one b cluster.
c.poly("b", [(6, 2), (9, 2), (12, 6), (8, 13), (7, 13), (3, 6)])
# table light (touches the light facet below: still one L cluster).
c.rect("L", 6, 2, 4, 1)
c.poly("L", [(5, 3), (7, 3), (4, 6)])
# right shadow facet — own cluster, no overlap with the light one.
c.poly("B", [(8, 3), (10, 3), (11, 6), (9, 6)])
# pavilion deep — own cluster below the girdle line.
c.poly("D", [(6, 7), (9, 7), (8, 13)])
# one deliberate glint, upper left, inside the light facet.
c.px("w", 5, 4)
# girdle wraps: light rounds the left tip, shadow the right tip (symmetric,
# and both join their facet — no stranded tip pixels).
c.px("L", 3, 6)
c.px("B", 12, 6)

c.auto_ink()
n = c.selout()  # lit top/left ink -> deep tones; loners revert to ink
print(f"selout recolored {n}px")

for m in c.validate():
    print("WARN:", m)
print("fingerprint:", c.fingerprint())

c.save_txt("sprites/gem16/gem16.txt")
c.save_png("sprites/gem16/gem16_1x.png")
c.save_view("sprites/gem16/gem16_view.png")
print("wrote sprites/gem16/gem16.txt + 1x + view")

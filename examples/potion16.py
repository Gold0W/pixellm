"""16x16 grid-route demo: corked potion. The whole sprite fits in one view."""
from pixellm import Canvas

PAL = {
    "o": "#201722",  # ink
    "C": "#d9a066",  # cork light
    "c": "#a0683a",  # cork
    "k": "#6b3f2a",  # cork shadow
    "g": "#bfd8e0",  # glass
    "G": "#7f9aa8",  # glass shadow
    "w": "#fff8ec",  # glint
    "R": "#f0645c",  # potion light
    "r": "#c2304a",  # potion
    "d": "#7a1f3d",  # potion shadow
}
RAMPS = {"C": "c", "c": "k", "k": "o", "g": "G", "G": "o",
         "R": "r", "r": "d", "d": "o", "w": "g"}

c = Canvas(16, 16, PAL, RAMPS)

# cork: light left, mid, shadow right (3 tones, not a flat slab)
c.rect("C", 6, 1, 4, 1)
c.rect("c", 6, 2, 4, 1)
c.rect("k", 8, 1, 2, 2)
# neck + round body (egg, not disc)
c.rect("g", 6, 3, 4, 2)
c.ellipse("g", 3, 5, 10, 10)
# glass shadow: right side, starting below the neck curve (no 1px slivers)
c.ellipse("G", 9, 7, 3, 7)
# liquid: body + deep base, both curved (meniscus from the ellipse top,
# base shadow with an arched boundary — never a ruler-straight band)
c.ellipse("r", 4, 9, 8, 5)
c.ellipse("d", 4, 11, 8, 4)
c.rect("R", 5, 10, 2, 1)   # liquid light: one 2px shape, upper left
# cork sits in glass: ink where forms overlap, shade for the lip
c.line("o", [(6, 3), (10, 3)])
# glints: 1 vertical shape + 1 dot (scattered dots would read as noise)
c.line("w", [(5, 6), (5, 9)])
c.px("w", 10, 6)

c.auto_ink()

for m in c.validate(16):
    print("WARN:", m)
print("fingerprint:", c.fingerprint())

c.save_txt("sprites/potion16/potion16.txt")
c.save_png("sprites/potion16/potion16_1x.png")
c.save_view("sprites/potion16/potion16_view.png")
print("wrote sprites/potion16/potion16.txt + 1x + view")

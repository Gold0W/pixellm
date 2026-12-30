"""16x16 slime — proves squash-stretch + translucency-core + face-on-blob.

Slime read (skill: dome +span): round dome, light crescent upper-left,
darker right side, simple face, puddle base that never moves (grounded).
Squash frame is redrawn (wider dome, face rides down 2px), not a scaled copy:
scaling breaks the grid. Slow pulse GIF. Front view, upper-left light."""
from pixellm import Canvas, anim

PAL = {"o": "#201722",  # ink
       "m": "#cdd6e0",  # slime light (crescent + core)
       "M": "#7f8ea3",  # slime base
       "c": "#2e3b4e",  # slime deep (right side, hue-compatible slate)
       "w": "#fff8ec"}  # glint
RAMPS = {"m": "M", "M": "c", "c": "o", "w": "m"}


def build(squashed: bool = False) -> Canvas:
    c = Canvas(16, 16, PAL, RAMPS)
    if not squashed:
        c.ellipse("M", 3, 6, 10, 8)    # dome y6-13
        c.rect("M", 2, 12, 12, 2)      # puddle base (never moves)
        c.rect("m", 5, 7, 3, 2)        # light patch, upper left, fully inside
        c.ellipse("m", 5, 9, 6, 4)      # translucent core
        c.ellipse("c", 10, 7, 3, 6)     # deep right side
        c.px("w", 5, 7)                 # shine, inside the light patch
        c.rect("o", 4, 9, 2, 1)         # left eye
        c.rect("o", 10, 9, 2, 1)        # right eye
        c.rect("o", 7, 11, 2, 1)        # mouth
    else:
        c.ellipse("M", 2, 8, 12, 6)    # squashed dome: wider, shorter
        c.rect("M", 2, 12, 12, 2)      # same puddle (grounded)
        c.rect("m", 4, 9, 3, 2)
        c.ellipse("m", 4, 10, 6, 3)
        c.ellipse("c", 9, 9, 3, 3)
        c.px("w", 4, 9)
        c.rect("o", 4, 11, 2, 1)
        c.rect("o", 10, 11, 2, 1)
        c.rect("o", 7, 12, 2, 1)
    c.auto_ink()
    return c


def main() -> None:
    a, b = build(False), build(True)
    for i, fr in enumerate((a, b)):
        print(f"-- frame {i} --")
        for m in fr.validate():
            print("WARN:", m)
    a.save_txt("sprites/slime16/slime16.txt")
    a.save_png("sprites/slime16/slime16_1x.png")
    a.save_view("sprites/slime16/slime16_view.png")
    a.silhouette("sprites/slime16/slime16_sil")
    anim.save_gif([a, b], "sprites/slime16/slime16_idle.gif", scale=6, durations=[250, 250])
    anim.save_sheet([a, b], "sprites/slime16/slime16_sheet.png", scale=4,
                    labels=["round", "squash"])
    print("wrote slime16.txt + views + idle gif/sheet")


if __name__ == "__main__":
    main()

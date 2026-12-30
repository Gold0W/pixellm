"""Parts gallery: renders every window in pixellm/parts.py at readable scale.

Proof the part library is real pixels, not a doc sketch: each window is
pasted as-is onto its own panel, validator-clean, then sheeted with labels
+ JSON atlas. Run: $env:PYTHONPATH="."; python examples/parts_gallery.py
"""
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, PARTS_WINDOWS, anim

PANEL_W, PANEL_H = 12, 12  # biggest window (STAFF_16 6x12); smaller ones center


def main() -> None:
    names = sorted(PARTS_WINDOWS)
    panels = []
    for name in names:
        rows = PARTS_WINDOWS[name].strip().splitlines()
        w = max(len(r) for r in rows)
        c = Canvas(PANEL_W, PANEL_H, HERO_PALETTE, HERO_RAMPS)
        c.block((PANEL_W - w) // 2, (PANEL_H - len(rows)) // 2,
                PARTS_WINDOWS[name])
        panels.append(c)
    anim.save_sheet(panels, "sprites/parts/gallery_sheet.png", scale=4,
                    labels=names)
    print("wrote sprites/parts/gallery_sheet.png (+ _1x + .json)")


if __name__ == "__main__":
    main()

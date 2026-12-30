"""Props gallery: renders every window in pixellm/props.py at readable scale.

Proof the scenery set is real pixels, not a doc sketch: each prop is pasted
as-is onto transparent canvas (props carry their own ink silhouette), then
sheeted with labels + JSON atlas.
Run: $env:PYTHONPATH="."; python examples/props_gallery.py
"""
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, PROPS_WINDOWS, anim

PANEL_W, PANEL_H = 12, 10  # biggest window (BUSH_10); smaller ones center


def main() -> None:
    names = sorted(PROPS_WINDOWS)
    panels = []
    for name in names:
        rows = PROPS_WINDOWS[name].strip().splitlines()
        w = max(len(r) for r in rows)
        c = Canvas(PANEL_W, PANEL_H, HERO_PALETTE, HERO_RAMPS)
        c.block((PANEL_W - w) // 2, (PANEL_H - len(rows)) // 2,
                PROPS_WINDOWS[name])
        panels.append(c)
    anim.save_sheet(panels, "sprites/props/gallery_sheet.png", scale=4,
                    labels=names)
    print("wrote sprites/props/gallery_sheet.png (+ _1x + .json)")


if __name__ == "__main__":
    main()

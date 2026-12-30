"""cloth_lag: headband-tail follow-through via anim.lagged().

A 2-frame tail swing: frame 0 tail right, frame 1 body steps left while the
tail lags one frame behind (drawn, not slid — lagged() shifts only the tail
keys). Proves the #25 ask: hand-rolled FK headband tails become one call.
Run: $env:PYTHONPATH="."; python examples/cloth_lag.py
"""
from pixellm import Canvas, HERO_PALETTE, HERO_RAMPS, anim

W, H = 24, 24


def build(dx_tail: int):
    c = Canvas(W, H, HERO_PALETTE, HERO_RAMPS)
    # head mass + band
    c.ellipse("s", 8, 6, 8, 8)
    c.hband("R", 8, 15, 8, 2, sag=1)  # headband (accent, deliberate)
    # tail streams right; lag shifts it per frame
    tail = Canvas(W, H, HERO_PALETTE, HERO_RAMPS)
    tail.line("R", [(16, 8), (16 + 6, 8 + dx_tail)])
    tail.line("R", [(16, 10), (16 + 4, 10 + dx_tail)])
    for y in range(H):
        for x in range(W):
            if tail.grid[y][x] != ".":
                c.grid[y][x] = tail.grid[y][x]
    c.auto_ink()
    return c


def main() -> int:
    f0 = build(0)
    # frame 1: body steps left 1px, tail keeps frame-0 pose = 1 frame behind
    f1 = anim.shifted(f0, -1, 0)
    tail_only = anim.lagged(f0, {"R"}, 1, 0)  # tail lags right while body goes left
    for i, c in enumerate((f0, tail_only)):
        for m in c.validate():
            print(f"WARN [f{i}]:", m)
    anim.save_gif([f0, tail_only], "sprites/cloth_lag/cloth_lag.gif",
                  scale=6, durations=[220, 180], tags=["contact", "lag"])
    anim.save_onion([f0, tail_only], "sprites/cloth_lag/cloth_lag_onion.png",
                    markers=[[], [(12, 8, "#ff0000")]])
    reg = anim.registration([f0, tail_only])
    print("registration:", reg["notes"] or "planted")
    print("wrote sprites/cloth_lag/ (gif + onion)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

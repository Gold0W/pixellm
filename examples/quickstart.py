"""Quickstart: the v1.0 loop — build, read structured issues, fix, review, export.

Runs from the repo root with no arguments. Prints `issues()` dicts so you can
see the machine-readable feedback shape: {code, severity, message, at?, data?,
fix?}. Run: python examples/quickstart.py
"""
from pixellm import (Canvas, HERO_PALETTE, HERO_RAMPS, HUMAN_32, issues,
                     check, review)


def build(stray: bool) -> Canvas:
    c = Canvas(32, 32, HERO_PALETTE, HERO_RAMPS)
    # legs + boots
    c.limb("c", 13, 23, 12, 28, 4, 3)
    c.limb("c", 19, 23, 20, 28, 4, 3)
    c.rect("L", 10, 27, 5, 2)
    c.rect("L", 17, 27, 5, 2)
    c.rect("l", 10, 29, 5, 1)
    c.rect("l", 17, 29, 5, 1)
    # torso + belt
    c.poly("t", [(10, 14), (22, 14), (21, 23), (11, 23)])
    c.rect("T", 19, 15, 2, 8)
    c.hband("l", 11, 21, 22, 2, sag=1)
    c.rect("m", 14, 22, 3, 3)
    c.px("w", 14, 22)                     # buckle glint (deliberate single)
    # arms
    c.limb("t", 10, 15, 8, 21, 4, 3)
    c.limb("t", 22, 15, 24, 21, 4, 3)
    # head + proven face
    c.ellipse("s", 11, 3, 10, 10)
    c.ellipse("S", 18, 4, 3, 8)
    c.ellipse("H", 10, 2, 12, 5)
    c.rect("H", 10, 5, 2, 3)
    c.rect("H", 20, 5, 2, 3)
    c.rect("H", 11, 6, 10, 1)
    c.block(12, 7, HUMAN_32)
    c.block(7, 21, "sss\nsSs\nsSs\n_Ss")
    c.block(22, 21, "sss\nsSs\nsSs\nsS_")
    if stray:
        c.px("R", 16, 16)                 # an accidental lone red pixel
    c.auto_ink()
    return c


def show(title: str, c: Canvas) -> None:
    print(f"--- {title} ---")
    for i in issues(c):
        loc = f" at {i['at']}" if "at" in i else ""
        print(f"  {i['severity']:4} {i['code']}{loc}: {i['message']}")


def main() -> None:
    c = build(stray=True)
    show("draft with a stray", c)

    # Fix: the stray overwrote a tunic pixel — restore 't' there.
    if c.get(16, 16) != ".":
        c.px("t", 16, 16)
    show("after restoring the tunic pixel", c)
    v = check(c, keeps=("w",))
    assert v.ok, v.warnings
    rep = review(c, keeps=("w",))
    print("review verdict:", rep["verdict"]["verdict"],
          "| issues:", len(rep["issues"]),
          "| codes:", sorted({i["code"] for i in rep["issues"]}))

    c.save_txt("sprites/quickstart/quickstart.txt")
    c.save_png("sprites/quickstart/quickstart_1x.png")
    c.save_view("sprites/quickstart/quickstart_view.png")
    print("wrote sprites/quickstart/ (txt + 1x + view)")


if __name__ == "__main__":
    main()

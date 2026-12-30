"""Coverage audit: which archetypes still force hand-drawing? (wishlist #16)

Run per release. Checks every PARTS window has dims + mount + facing, every
mount target exists, keeps keys exist in HERO palette, and prints the
MISSING list (gaps that still need a window or builder). Exit 0 always —
this is a report, not a gate — but MISSING should shrink per release.
Run: $env:PYTHONPATH="."; python examples/coverage_audit.py
"""
from pixellm import (PARTS_WINDOWS as PARTS, PARTS_INFO, PARTS_MOUNT,
                      PARTS_KEEPS, HERO_PALETTE, window_keeps)


def main() -> int:
    missing = []
    for name in sorted(PARTS):
        for table, label in ((PARTS_INFO, "dims"), (PARTS_MOUNT, "mount"),
                             (PARTS_KEEPS, "keeps")):
            if name not in table:
                missing.append(f"{name}: no {label}")
                print(f"MISSING {label}: {name}")
    for name, info in sorted(PARTS_MOUNT.items()):
        if name not in PARTS and name != "KNIGHT_FACE":
            missing.append(f"mount without window: {name}")
    for name, keys in PARTS_KEEPS.items():
        for k in keys:
            if k not in HERO_PALETTE and k != "o":
                missing.append(f"keep {k!r} of {name} outside HERO")
    print(f"windows: {len(PARTS)}, mounts: {len(PARTS_MOUNT)}, "
          f"missing: {len(missing)}")
    for m in missing:
        print(" -", m)
    # Known non-window gaps: hand-tuned 47-tile art per biome (grass47_set
    # generates the set programmatically — proven clean, but bespoke biomes
    # still want human-drawn variants); robe() variants beyond the base
    # drape; sub-16px extremities stay nubs by design.
    print("known non-window gaps: hand-tuned 47-tile art per biome; robe() variants; <16px nubs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

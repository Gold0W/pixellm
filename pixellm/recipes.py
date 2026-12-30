"""Proven-window recipes: compose a whole character from the parts library.

Every offset below earned its place in the armory proof (examples/armory.py)
and the v0.9/v0.10 compose tests: pasting windows at these coordinates is
validator-clean on a 20x28 figure. Slots are paste-ordered, and the order is
structure, not preference:

    shield  (behind everything: the rim overwrites nothing it shouldn't)
    hair    (before the face: fringe '-' gaps are keeps)
    face    (the proven 8x6 HUMAN_32 grammar)
    torso   (below the chin, 1 skin neck row showing)
    helm    (after the face: the nasal covers the nose bridge)
    pauldron (over the torso shoulders, gap keeps the neck)
    greave  (over the legs, hem joins the boots)
    boots   (under the greave hem)

Swap a slot's window for any registered part (or pass literal rows), drop it
with None, and the rest still lands at proven coordinates. "assemble_figure
does not draw" is the point: it composes what the library already proved.
"""
from .canvas import Canvas
from .style import HERO_PALETTE, HERO_RAMPS
from .faces import HUMAN_32
from . import parts as _parts

#: Slot -> (x, y) offset on the default 20x32 canvas, plus the window each
#: slot uses when you don't override it (None = empty unless you pass one).
#: The head sits at y5 so a full hair window (up to 9 rows) fits above the
#: face's brow row; everything below follows the chin row.
FIGURE_SLOTS: dict[str, dict] = {
    "shield": {"offset": (0, 15), "default": None},
    "hair": {"offset": (4, 0), "default": None},
    "face": {"offset": (6, 5), "default": "HUMAN_32"},
    "torso": {"offset": (4, 12), "default": "TUNIC_32"},
    "helm": {"offset": (4, 4), "default": None},
    "pauldron": {"offset": (4, 11), "default": None},
    "greave": {"offset": (4, 21), "default": None},
    "boots": {"offset": (4, 27), "default": None},
}
"""Slot offsets proven on a 20x32 canvas (see the module docstring)."""

#: Paste order. Never reorder without re-proving: later slots overwrite
#: earlier ones where they overlap.
FIGURE_ORDER = tuple(FIGURE_SLOTS)
"""slots in paste order (shield first, boots last)."""

#: Union into keeps= when you review an assembled figure: the shield's boss
#: glint and face eye/glint cells are deliberate singles.
FIGURE_KEEPS = ("o", "w")
"""Deliberate-single palette keys for an assembled figure."""

_WINDOWS: dict[str, str] = dict(_parts.PARTS)
_WINDOWS["HUMAN_32"] = HUMAN_32


def figure_slots() -> dict[str, dict]:
    """Copy of FIGURE_SLOTS (edit the copy, never the table)."""
    return {k: dict(v) for k, v in FIGURE_SLOTS.items()}


def assemble_figure(width: int = 20, height: int = 32,
                    palette: dict | None = None,
                    ramps: dict | None = None, ink: bool = True,
                    **slots) -> Canvas:
    """Compose a character from proven windows at proven offsets.

    Slot values: a window name (``"HAPPY_32"``, ``"PLATE_32"``,
    ``"HUMAN_32"``...), literal rows (list/tuple of equal-width strings), or
    None to skip. Unknown slot names raise (typo'd slots silently doing
    nothing is worse than loud); unknown window names raise with the list.

    Defaults are face + tunic only, so the bare call is a clean civilian.
    ``ink=True`` runs auto_ink once at the end (silhouette only).
    """
    from .errors import UnknownWindowError
    unknown = sorted(set(slots) - set(FIGURE_SLOTS))
    if unknown:
        raise UnknownWindowError(f"unknown slot(s) {unknown}, pick from "
                                 f"{list(FIGURE_ORDER)}")
    palette = HERO_PALETTE if palette is None else palette
    ramps = HERO_RAMPS if ramps is None else ramps
    c = Canvas(width, height, palette, ramps)
    for slot in FIGURE_ORDER:
        spec = FIGURE_SLOTS[slot]
        name = slots.get(slot, spec["default"])
        if name is None:
            continue
        x, y = spec["offset"]
        if isinstance(name, str):
            if name not in _WINDOWS:
                raise UnknownWindowError(f"unknown window {name!r} for slot {slot!r}, "
                                         f"pick from {sorted(_WINDOWS)}")
            c.block(x, y, _WINDOWS[name])
        else:
            c.block(x, y, list(name))
    if ink:
        c.auto_ink()
    return c

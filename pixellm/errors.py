"""Exception hierarchy for pixellm.

Every error the library raises on purpose derives from :class:`PixellmError`,
so a caller can do::

    try:
        c = load_txt("hero.txt")
    except PixellmError as e:
        ...

Backward compatibility: each subclass ALSO inherits the builtin it used to
raise (ValueError / KeyError / IndexError), so existing ``except ValueError``
and ``except KeyError`` blocks keep working unchanged.

    PixellmError
    ├── SpecError (ValueError)
    │   ├── PaletteError      palette lines / hexes / ink key problems
    │   ├── GridError         ragged rows, missing '---', bad blocks
    │   ├── SizeError         canvas or window out of range
    │   ├── UnknownHouseError house name not in HOUSES
    │   └── DSLError          .pix parse/run error (carries a line number)
    ├── UnknownKeyError (KeyError)     palette key not present
    ├── UnknownWindowError (KeyError)  part window / slot name not present
    └── HistoryError (IndexError)      undo() with an empty stack
"""
from __future__ import annotations


class PixellmError(Exception):
    """Base class for every deliberate pixellm error."""


class SpecError(PixellmError, ValueError):
    """Malformed spec input: palette lines, grid rows, sizes, DSL text."""


class PaletteError(SpecError):
    """Palette problem: bad hex, bad key, reserved '.', missing ink key."""


class GridError(SpecError):
    """Grid problem: ragged rows, missing '---' separator, bad block."""


class SizeError(SpecError):
    """Size problem: canvas outside 1..64, window too large, size mismatch."""


class UnknownHouseError(SpecError):
    """House palette name not found in HOUSES."""


class DSLError(SpecError):
    """Error inside a .pix spec. str(e) always starts with 'line N:'."""


class UnknownKeyError(PixellmError, KeyError):
    """A palette key was used that is not in the palette."""


class UnknownWindowError(PixellmError, KeyError):
    """A part/window/slot name was used that is not in the registry."""


class HistoryError(PixellmError, IndexError):
    """undo() called with no snapshot on the stack."""


__all__ = ["PixellmError", "SpecError", "PaletteError", "GridError",
           "SizeError", "UnknownHouseError", "DSLError", "UnknownKeyError",
           "UnknownWindowError", "HistoryError"]

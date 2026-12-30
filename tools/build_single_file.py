"""Build pixellm.py — the single-file distribution — from the pixellm/ package.

The package stays the source of truth. This script embeds every module's
source in one downloadable file; at import time the file registers itself as
the `pixellm` package plus `pixellm.<module>` submodules (so the package's
relative imports resolve unchanged) and then executes `__init__.py` in its
own namespace. The CLI works too: `python pixellm.py --version`.

Run from the repo root:   python tools/build_single_file.py
Output:                   pixellm.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "pixellm"
OUT = ROOT / "pixellm.py"

# dependency order: every module's top-level relative imports are satisfied
# by the modules listed before it
ORDER = [
    "errors", "style", "canvas", "faces", "parts", "props", "recipes",
    "dsl", "validate", "fix", "review", "layers", "tiles", "export", "anim",
    "light", "palette", "__main__",
]

HEADER = '''"""pixellm {version} — single-file build (auto-generated from the pixellm/ package).

Same API as the pixellm package, in ONE downloadable file:

    curl.exe -L -o pixellm.py https://raw.githubusercontent.com/Gold0W/pixellm/main/pixellm.py

    import pixellm
    c = pixellm.Canvas(64, 64, pixellm.HERO_PALETTE, pixellm.HERO_RAMPS)
    ...
    for i in pixellm.issues(c): print(i)

CLI:  python pixellm.py --version | capabilities | check x.txt --json | review x.txt | ...

Requires: pillow, numpy (scipy for the light engine) — pip install pillow numpy scipy.
Rebuild from the package:  python tools/build_single_file.py
"""
'''

BOOT = '''

import sys as _sys
import types as _types

_SINGLE_FILE = True
_VERSION = {version!r}
_MODULES = {order!r}


def _load_pixellm():
    """Register this file as the `pixellm` package + submodules, exec each
    embedded module in dependency order, then run __init__.py in our namespace."""
    this = _sys.modules[__name__]
    pkg = _sys.modules.get("pixellm")
    if pkg is None:
        pkg = this
        _sys.modules["pixellm"] = pkg
    if not hasattr(pkg, "__path__"):
        pkg.__path__ = []
    pkg.__package__ = "pixellm"
    for _name in _MODULES:
        _full = "pixellm." + _name
        _mod = _types.ModuleType(_full)
        _mod.__package__ = "pixellm"
        _mod.__file__ = "pixellm/" + _name + ".py"
        _sys.modules[_full] = _mod
        setattr(pkg, _name, _mod)
        exec(compile(_SOURCES[_name], _mod.__file__, "exec"), _mod.__dict__)
    exec(compile(_SOURCES["__init__"], "pixellm/__init__.py", "exec"), pkg.__dict__)
    return pkg


_pixellm = _load_pixellm()

if __name__ == "__main__":
    _sys.exit(_sys.modules["pixellm.__main__"].main(_sys.argv[1:]))
'''


def main() -> int:
    sys.path.insert(0, str(ROOT))
    import pixellm as real  # noqa: F401  (for the version string)

    version = real.__version__
    parts = [HEADER.format(version=version), "_SOURCES = {\n"]
    names = ORDER + ["__init__"]
    for name in names:
        src = (PKG / f"{name}.py").read_text(encoding="utf-8")
        # repr() gives a safe Python string literal; newlines stay escaped
        parts.append(f"    {name!r}: {src!r},\n")
    parts.append("}\n")
    parts.append(BOOT.format(version=version, order=ORDER))
    OUT.write_text("".join(parts), encoding="utf-8", newline="\n")
    size = OUT.stat().st_size
    print(f"wrote {OUT.name} ({size:,} bytes, {len(names)} modules, v{version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

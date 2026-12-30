"""Forward-compat shim: everything lives in style.py now."""
from .style import (HERO_PALETTE, HERO_RAMPS, PICO8, SWEETIE16, ENDESGA16,
                    parse_palette_line, darken, lighten, luminance,
                    suggest_shadow, mud_check, ramp, budget_for_size,
                    load_hex, load_gpl)

__all__ = ["HERO_PALETTE", "HERO_RAMPS", "PICO8", "SWEETIE16", "ENDESGA16",
           "parse_palette_line", "darken", "lighten", "luminance",
           "suggest_shadow", "mud_check", "ramp", "budget_for_size",
           "load_hex", "load_gpl"]

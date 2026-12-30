"""pixellm v1.3 — deterministic pixel-art toolkit for any canvas size.

Text is truth; renders are deterministic; findings are structured.
Start with AGENTS.md (AI agents) or README.md (humans).
"""
__version__ = "1.3.0"
from .errors import (PixellmError, SpecError, PaletteError, GridError,
                     SizeError, UnknownHouseError, DSLError, UnknownKeyError,
                     UnknownWindowError, HistoryError)
from .canvas import Canvas, hex_rgba, mirror_pts, as_rows
from .style import (HERO_PALETTE, HERO_RAMPS, PICO8, SWEETIE16, ENDESGA16,
                    PICO8_RAMPS, SWEETIE16_RAMPS, ENDESGA16_RAMPS,
                    HOUSES, HOUSE_RAMPS, house_palette, derive_ramps,
                    parse_palette_line, darken, lighten, luminance,
                    suggest_shadow, mud_check, ramp, budget_for_size,
                    load_hex, load_gpl, HERO_TO_ENDESGA, ENDESGA_TO_HERO)
from .faces import HUMAN_32
from .parts import PARTS as PARTS_WINDOWS, PARTS_INFO, PARTS_KEEPS, PARTS_MOUNT
from .parts import (KID_32, ELDER_32, WOMAN_32, GOBLIN_32, KNIGHT_48,
                    HAPPY_32, ANGRY_32, SAD_32, SURPRISED_32,
                    KNIGHT_FACE, PROFILE_32, HOOD_32, ELF_EARS, BOOTS_32,
                    HAIR_SHORT_32, HAIR_SPIKY_32, HAIR_LONG_32,
                    HAIR_PONYTAIL_32,
                    FIST_32, GRIP_32, OPEN_32, FIST_24, GRIP_24,
                    HAND_16, FOOT_16,
                    AXE_16, SWORD_16, SPEAR_16, BOW_16, HAMMER_16,
                    DAGGER_16, STAFF_16, GEM_16,
                    TRIM_BAND, TRIM_ARC, RIVETS_M,
                    TUNIC_32, PLATE_32, ROBE_BODICE_32, SHIELD_16,
                    HELM_NASAL_32, HELM_KETTLE_32, GREAVE_32, PAULDRON_32,
                    window_keeps,
                    remap_window)
from .props import (ROCK_8, BUSH_10, FLOWER_6, TREE_16, CHEST_12,
                    BARREL_10, TORCH_10, PROPS as PROPS_WINDOWS)
from .recipes import (FIGURE_SLOTS, FIGURE_ORDER, FIGURE_KEEPS,
                      figure_slots, assemble_figure)
from .light import Region, Light, Figure, build, figure_to_canvas
from .light import limb as flimb, mirror as fmirror, centred as fcentred
from .light import pair as fpair, arc_pts as farc, band as fband
from .dsl import run_dsl, run_file, DSLError
from .validate import (check, Validation, load_keeps, issues, issue,
                       SEVERITIES, ISSUE_CODES)
from .layers import Layer, composite, overlap_audit
from .fix import fix, suggest_merges, MERGE_FLOOR
from .review import review
from .tiles import (N, E, S, W, NE, SE, SW, NW, mask_at, mask47, _BLOB47_KEYS,
                    blob_to_masks, blob_to_masks47, seam_test, grass_set,
                    grass47_set, stone_set, stone47_set,
                    assemble, assemble47, place,
                    scene_palette_check)
from .export import (save_txt, load_txt, load_png, save_png, save_view, save_sheet,
                     save_gif, critique_sheet, paste_into_scene,
                     save_silhouette, sprite_text_with_ruler, save_onion)
from . import anim

__all__ = ["Canvas", "hex_rgba", "mirror_pts", "as_rows",
           "HERO_PALETTE", "HERO_RAMPS", "PICO8", "SWEETIE16", "ENDESGA16",
           "PICO8_RAMPS", "SWEETIE16_RAMPS", "ENDESGA16_RAMPS",
           "HOUSES", "HOUSE_RAMPS", "house_palette", "derive_ramps",
           "parse_palette_line", "darken", "lighten", "luminance",
           "suggest_shadow", "mud_check", "ramp", "budget_for_size",
           "load_hex", "load_gpl", "HERO_TO_ENDESGA", "ENDESGA_TO_HERO", "HUMAN_32",
           "PARTS_WINDOWS", "PARTS_INFO", "PARTS_KEEPS", "PARTS_MOUNT",
           "window_keeps", "remap_window", "KID_32", "ELDER_32", "WOMAN_32", "GOBLIN_32",
           "HAPPY_32", "ANGRY_32", "SAD_32", "SURPRISED_32",
           "KNIGHT_48", "KNIGHT_FACE", "PROFILE_32", "HOOD_32", "ELF_EARS",
           "BOOTS_32", "HAIR_SHORT_32", "HAIR_SPIKY_32", "HAIR_LONG_32",
           "HAIR_PONYTAIL_32", "HAND_16", "FOOT_16",
           "FIST_32", "GRIP_32", "OPEN_32",
           "FIST_24", "GRIP_24", "AXE_16", "SWORD_16",
           "SPEAR_16", "BOW_16", "HAMMER_16", "DAGGER_16",
           "STAFF_16", "GEM_16",
           "TRIM_BAND", "TRIM_ARC", "RIVETS_M",
           "TUNIC_32", "PLATE_32", "ROBE_BODICE_32", "SHIELD_16",
           "HELM_NASAL_32", "HELM_KETTLE_32", "GREAVE_32", "PAULDRON_32",
           "PROPS_WINDOWS", "ROCK_8", "BUSH_10", "FLOWER_6",
           "TREE_16", "CHEST_12", "BARREL_10", "TORCH_10",
           "FIGURE_SLOTS", "FIGURE_ORDER", "FIGURE_KEEPS", "figure_slots",
           "assemble_figure",
           "Region", "Light", "Figure", "build", "figure_to_canvas",
           "flimb", "fmirror", "fcentred", "fpair", "farc", "fband",
           "run_dsl", "run_file", "DSLError",
           "check", "Validation", "load_keeps", "fix", "suggest_merges",
           "MERGE_FLOOR", "review",
           "issues", "issue", "SEVERITIES", "ISSUE_CODES",
           "Layer", "composite", "overlap_audit",
           "PixellmError", "SpecError", "PaletteError", "GridError",
           "SizeError", "UnknownHouseError", "UnknownKeyError",
           "UnknownWindowError", "HistoryError",
           "N", "E", "S", "W", "NE", "SE", "SW", "NW", "mask_at", "mask47", "_BLOB47_KEYS",
           "blob_to_masks", "blob_to_masks47", "seam_test", "grass_set",
           "grass47_set", "stone_set", "stone47_set",
           "assemble", "assemble47", "place",
           "scene_palette_check",
           "save_txt", "load_txt", "load_png", "save_png", "save_view", "save_sheet",
           "save_gif", "critique_sheet", "paste_into_scene",
           "save_silhouette", "sprite_text_with_ruler", "save_onion", "anim"]


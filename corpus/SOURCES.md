# Corpus sources (external art, all CC0 / public domain)

This folder is the external-art counterpart of `sprites/` (our goldens):
real sprites from other artists, used to measure whether pixellm's
thresholds survive art the library did not make. Nothing here is
required to use the library; `examples/corpus_audit.py` is the reader.

Every file is CC0 (public domain dedication) as released by its author.
Provenance is recorded per folder; the raw downloads are gitignored
(`corpus/_downloads/`) and only the curated files are kept.

## kenney_tiny_dungeon/ (132 tiles, 16x16)

- Source: https://kenney.nl/assets/tiny-dungeon (Tiny Dungeon 1.0,
  created 2022-07-05 by Kenney, https://www.kenney.nl)
- License: CC0 (Creative Commons Zero) —
  https://creativecommons.org/publicdomain/zero/1.0/
  (see `License.txt`, shipped by the pack)
- Kept: every file in the pack's `Tiles/` folder (individual 16x16 PNGs).
- Why: a modern, coherent 16px set with characters, items and dungeon
  props in one visual language — the best cheap breadth for calibration.

## oga_retro_scifi/ (3 sprite sheets)

- Source: https://opengameart.org/content/16x16-retro-sci-fi-pixel-art-sampler-pack-cc0-0
  (OpenGameArt, retro sci-fi sampler pack)
- License: CC0 (100% commercial & personal royalty-free, no attribution
  required, as stated on the OGA page)
- Kept: the PNG sheets (`characters`, `props_items`, `tileset`).
- Why: a second, unrelated visual style. Sheets are >64px so the audit
  lists and skips them by design (the Canvas cap) — they stay as
  reference material for cropping experiments.

## Download recipe (how these were fetched)

```powershell
# Kenney: the site's own signed-link endpoint (UA + Referer required)
$id = "6173736574732f74696e792d64756e67656f6e"    # base64 "assets/tiny-dungeon"
$json = curl.exe -s -H "User-Agent: Mozilla/5.0" -H "Referer: https://kenney.nl/assets/tiny-dungeon" "https://kenney.nl/download-link/$id"
$url = ($json | ConvertFrom-Json).url
curl.exe -s -L -H "User-Agent: Mozilla/5.0" -H "Referer: https://kenney.nl/assets/tiny-dungeon" -o kenney_tiny-dungeon.zip $url
Expand-Archive kenney_tiny-dungeon.zip tinydungeon
# OpenGameArt: direct file URL from the asset page
curl.exe -s -L -o retro_scifi_16x16_spritepack.zip https://opengameart.org/sites/default/files/retro_scifi_16x16_spritepack.zip
```

Run `python examples/corpus_audit.py` after curating to re-measure.

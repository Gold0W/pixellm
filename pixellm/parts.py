"""Proven part windows — hand-drawn, validator-clean text blocks for the LLM
detail pass. Every window earned its place by fixing a real misread.

Rules baked in (pixel-art-studio + RESEARCH.md):
- SKIN-dominant faces. A full socket-shadow mask reads simian — S lives only
  at cheek/jaw edges, eye sockets, nose underside and chin.
- Eyes INWARD with >=2px skin between. Wide-set eyes on a round head = lemur.
- Short 2px brows above the eyes only. No full-width dark brow band
  (that is a simian brow ridge).
- Nose = dark underside + skin gap row. Mouth 2-4px (R = lips on WOMAN_32).
  The chin is drawn IN the last window row — never paste a shadow bar over
  the mouth row, it eats the mouth and the face collapses into a muzzle.
- Hands read by knuckle grooves + shadowed underside + thumb on grip hands.
- Trims/rivets sit ON a mass (never strand a lone edge pixel — the keep-list
  is eyes/glints/buttons, and validator flags the rest).

Key roles (HERO palette): s skin, S skin shadow, d deep/detail, o ink
(skipped by the isolated-pixel check), w white, H/h hair, t/T cloth,
L/l leather, m metal, R accent red (goblin eyes, lips — deliberate keeps).
"""

# 8x6 front face, child: rounder cheeks, tiny 2px nose, full-skin gap row,
# soft chin (no cleft). Rows: brows / eyes / cheeks / nose / gap / mouth+chin.
KID_32 = """sddssdds
ssoSSoss
SssssssS
SssddssS
SssssssS
SssddssS"""

# 8x7 front face, elder: bushy 3px brows, white-free beard mass (H/h) with
# mustache wings, open dark mouth. Beard sits below the chin — same keys as
# hair, swap to grey ramp for a greybeard. Mustache corners are S (shadow
# taper) so the cheek column stays one connected mass — a full d row would
# strand the socket shadow above it. Rows: brows / eyes / nose / mustache /
# mouth+beard / beard shadow / beard taper ('_' keeps neck/shirt below).
ELDER_32 = """dddssddd
ssoSSoss
SssddssS
SddssddS
HHddddHH
HHhhhhHH
_HHHHHH_"""

# 8x6 front face, woman: same proven grammar + R lipstick (accent red, small
# areas only — deliberate connected pair, no stray) + soft narrow chin.
WOMAN_32 = """sddssdds
ssoSSoss
SssddssS
SssssssS
SssRRssS
SSssssSS"""

# 8x6 front face, goblin: stepped angry brows live OUTSIDE this window
# (drawn as ops so they can angle down toward the nose), R accent eyes,
# wide flat bulb nose, twin w tusk fangs (2px vertical = connected, clean).
# R eyes + w tusks are DELIBERATE keeps (validator flags them; keep them —
# glint precedent, see gem16). Rows: brows / eyes / nose / cheeks /
# tusks+mouth / heavy jaw.
GOBLIN_32 = """sddssdds
sSRSSRSs
SSddddSS
SswSSwsS
SswddwsS
SSssssSS"""

# Expression faces are 8x7 (ELDER's height) because a one-row mouth cannot
# curve: the extra row lets the mouth bend (smile = raised corners over the
# bar, frown = bar over lowered corners). Same grammar as HUMAN_32 for
# brows/eyes/nose/chin; only the mouth rows and brow weights change.
# Rows: brows / eyes / cheeks / nose / gap / mouth / mouth+chin.
# Smile: corners sit on row 5, the bar on row 6 (a U).
HAPPY_32 = """sddssdds
ssoSSoss
SssssssS
SssddssS
SssssssS
SsdssdsS
SSddddSS"""

# Angry: 4px center brow band (half the face, not the simian full-width
# ridge) + frown (bar on row 5, corners on row 6, an upside-down U).
ANGRY_32 = """ssddddss
ssoSSoss
SssddssS
SssssssS
SssddssS
SSddddSS
SSdSSdSS"""

# Sad: outer-heavy brows (inner ends lifted) + the same frown shape.
SAD_32 = """ddssssdd
ssoSSoss
SssssssS
SssddssS
SssssssS
SSddddSS
SSdSSdSS"""

# Surprised: standard brows, open 2x2 mouth (reads as a gasp "o").
SURPRISED_32 = """sddssdds
ssoSSoss
SssssssS
SssddssS
SssssssS
SSsddssS
SSsddssS"""

# 12x9 front face, adult knight (larger canvas): helm-shadow band, short
# brows, inward 1px eyes, 4px nose underside, skin gap, 4px mouth, carved
# chin. Copied verbatim from the validated hero48 golden — do not retype
# from memory, import this. Rows: shadow band / brows / eyes / nose-bridge /
# nose / gap / mouth / chin / jaw.
KNIGHT_48 = """SSSSSSSSSSSS
sdddssssddds
sssoSSSSosss
SSsoSSSSosSS
Ssssddddssss
SssssssssssS
Ssssddddssss
SSsssSSsssSS
SSssssssssSS"""

# 5x5 back-of-hand fist: knuckle groove, shadowed right edge + underside.
# '_' keeps the arm behind at rounded corners.
FIST_32 = """sssss
ssddS
ssssS
ssssS
_SSSS"""

# 5x5 gripping fist: thumb bar down the left edge, knuckle groove, shadowed
# underside. Mirror it for a left-hand grip (block_mirror flips handedness).
GRIP_32 = """sssss
dsddS
dsssS
ssssS
_SSSS"""

# 5x5 open palm, fingers up: 1px fingers separated by '.' (erases to bg =
# separated fingers — deliberate), palm mass + shadowed edge/underside.
OPEN_32 = """s.s.s
sssss
ssssS
ssssS
_SSSS"""

# 8x2 straight trim band: light row over shade row. Paste over cloth/leather
# as cuffs, collars, hem bands (arc bands come from hband()).
TRIM_BAND = """tttttttt
TTTTTTTT"""

# 10x3 arc trim tab: dips toward the viewer (sag reads as curved, not ruler).
# Paste as a hem tab, collar front, or shield top.
TRIM_ARC = """___tttt___
__tttttt__
_TTTTTTTT_"""

# 6x2 rivet pair: 2px vertical rivets (highlight over shade = connected,
# validator-clean). Set them straddling a trim edge. Deliberate, like glints —
# keep to 1-2 per band or it reads as rash.
RIVETS_M = """_m__m_
_m__m_"""

# 12x9 tunic torso for ~32px figures: collar dip, chest mass, fold shading,
# belt seat (l rows join legs below). Paste below the chin with 1 skin neck
# row showing; arms meet the side edges. Verified clean alone and composed
# over HUMAN_32 + SHIELD_16.
TUNIC_32 = """__tttttttt__
_tttttttttt_
tttttttttttt
tTttttttttTt
tTttttttttTt
ttTttttttTtt
ttTttttttTtt
lll______lll
lll______lll"""

# 12x9 plate cuirass: metal mass, M ridge + cross bands, leather belt seat.
# Same mount as TUNIC_32 (collar row under chin). The MM bands are 2px+
# runs (connected, never lone pixels — verified, not eyeballed).
PLATE_32 = """__mmmmmmmm__
_mmmmmmmmmm_
mmmmmmmmmmmm
mMmmmmmmmmMm
mMmmmmmmmmMm
mmmMMmmMMmmm
mmmMMmmMMmmm
lll______lll
lll______lll"""

# 12x9 robe bodice: V throat (s skin, the point of a robe neckline), chest
# mass, fold shading, flared l hem that joins robe() drape below. Paste
# above the robe() waist so the hem overlaps the drape top by 1 row.
ROBE_BODICE_32 = """__tttttttt__
_tttsttsttt_
ttttsttstttt
tTttttttttTt
tTttttttttTt
tttTttttTttt
_ttTttttTtt_
_llllllllll_
__llllllll__"""

# 8x10 heater shield for ~16px hands: straight-sided rim (diagonal-step rims
# strand — this rim runs vertical so every m touches orthogonally), t face,
# MM boss bar + w glint (deliberate keep). Grip side meets GRIP_32.
SHIELD_16 = """..mmmm..
.mmmmmm.
mmttttmm
mmttttmm
mmttwMmm
mmttMMmm
..tMMt..
..tMMt..
...tt...
...tt..."""

# 12x6 nasal helm: dome + full brim (covers brows — eyes show below, the
# helm look) + center nasal strip over the nose bridge. Paste AFTER the
# face (nasal overwrites nose bridge, '_' sides keep eyes/cheeks/mouth).
# Brim is 1 full m row, never a brow-band d row (that reads simian).
HELM_NASAL_32 = """__mmmmmmmm__
_mmmmmmmmmm_
mmmmmmmmmmmm
____mmmm____
____mmmm____
_____mm_____"""

# 12x5 kettle helm (infantry): narrower flat cap so the full-width brim
# overhangs 3px a side (wide-brim read), short center nasal. Same paste
# order as HELM_NASAL_32. The pair reads as knight vs infantry at 1x.
HELM_KETTLE_32 = """___mmmmmm___
_mmmmmmmmmm_
mmmmmmmmmmmm
____mmmm____
_____mm_____"""

# 12x6 greave pair (shin armor): knee masses + m/M shin plates over the
# legs, l hem joins BOOTS_32 cuffs below. Middle gap keeps trousers.
GREAVE_32 = """MM________MM
MMm______mMM
_Mmm____mmM_
_Mmm____mmM_
_MMllllllMM_
_llllllllll_"""

# 12x4 pauldron pair (shoulder plates): M-ridge masses over the sleeve
# tops, middle gap keeps the neck/collar. Mirror symmetric (armor, not hair).
PAULDRON_32 = """_mmmm__mmmm_
mMmmM__MmmMm
mMmmM__MmmMm
_mmm____mmm_"""

# 8x7 profile face, facing right (three-quarter): same proven grammar as the
# front faces, asymmetric by design (hair mass left, single inward eye right
# of centre). Rows: hair cap / brows / eye+cheek / cheek / nose underside /
# mouth 2px / chin. Do NOT mirror-check this one (profile is intent).
# Pasted on a skin base it renders validator-clean (only the shared-cast
# unused-keys note). Brute_v2 is the in-game proof.
PROFILE_32 = """HHHHHHHH
Hssddsss
HsssoSSs
HSsSSSSs
HSsSddSS
HSsSSddS
HHSSSSSS"""

# Hair, 12-wide to cover the 8-wide face with side margin (face cols 2-9).
# Paste with the fringe row one row ABOVE the face brow row so the fringe
# never eats the brows; paste hair FIRST, face second (face overwrites
# nothing — the fringe gaps are '_' keep, never '.' erase, so a misaligned
# paste can't punch holes in the face the way OPEN_32 fingers do).
HAIR_SHORT_32 = """....HHH.....
..HHHHHHH...
.HHHHHHHHH..
.HHHHHhhhHH.
HHHHH__HHHHH"""

# Messy spikes: every tip 1px wide but each connects downward (no lone
# pixels — verified, not eyeballed). Asymmetric on purpose: messy, not
# mirrored. Zigzag fringe gaps sit over skin, never over both brow cells.
HAIR_SPIKY_32 = """.H..H....H..
.HHHHH..HHH.
HHHHHHHHHHHH
.HHHHHhhhHH.
HH_HHHHH_HHH"""

# Shoulder-length: side locks fall beside the cheeks, face reads through
# the '_' opening (kept, never erased — a misaligned paste can't eat the
# face). h inner columns shade the locks; bottom taper keeps every strand
# connected. Pairs with HOOD_32's rule: hair beside the face, not over it.
# Verified clean both alone and composed over HUMAN_32.
HAIR_LONG_32 = """..HHHHHHHH..
.HHHHHHHHHH.
HHHHHHHHHHHH
HHhHHHHHHhHH
HHhHHHHHHhHH
HH________HH
HH________HH
HH________HH
_HH______HH_"""

# Side ponytail: cap mass, L tie band bridging cap to tail (the tie is the
# only thing holding the tail on — it must touch both), tail hangs 3 rows
# with shaded outer column, blunt 2px tip (tapered tips strand). Asymmetric
# on purpose: ponytails sweep; mirror the window for the other side.
# Verified clean both alone and composed (tail clears the eyes by 1 row).
HAIR_PONYTAIL_32 = """..HHHHHHHH..
.HHHHHHHHHH.
HHHHHHHHHHHH
HHHHHHHLL...
________HHhh
________HHhh
_________Hhh"""

# 4x4 gripping fist for ≤24px figures: knuckle groove + shadowed edge/underside.
# Same grammar as FIST_32, one step smaller (mitten + shade, no fingers).
FIST_24 = """ssss
sddS
sssS
_SSS"""

# 4x4 gripping hand for ≤24px figures: thumb bar + knuckle groove + shade.
GRIP_24 = """ssss
ddSS
dssS
_SSS"""

# 8x8 bearded axe head (metal m/M only — haft is a limb() handle, not glass):
# edge + beard + socket mass. Paste with the haft running down-right;
# proven on brute_v2 (hand-rolled twice before this window existed).
AXE_16 = """mm______
mmm_____
mMmm____
mMMmm___
mMMmmm__
_mMMmmm_
_mmMMm__
__mmMm__"""

# 6x8 sword: blade (mm/M) + 6px guard + leather grip. Two features ≥2px
# (blade, guard+grip). Hand grips the LL.
SWORD_16 = """__mm__
__mm__
__mm__
_mMMm_
_mMMm_
MMMMMM
MMMMMM
__LL__"""

# 5x8 spear tip: leaf blade (m/M) + collar + short haft stub. Hand grips L.
SPEAR_16 = """__m__
__m__
_MMm_
_MMm_
MMMMM
_MMM_
__L__
__L__"""

# 7x12 bow: 2px leather limb (L) bulging left, straight o string on the
# right connecting both tips. Each row overlaps the next by one column so
# every L belongs to the connected limb (diagonal-only chains strand).
# Tip-to-tip string is the closed shape; nock an arrow under the grip hand.
BOW_16 = """.....LL
....LLo
...LL.o
..LL..o
.LL...o
LL....o
LL....o
.LL...o
..LL..o
...LL.o
....LLo
.....LL"""

# 8x8 war hammer: M-ridged head mass (2px+ bands), haft L hangs down the
# right edge from the head's socket row. Grip the L run mid-haft.
HAMMER_16 = """mmmmmmm_
mMMMMMm_
mMMMMMmL
mmmmmmmL
_______L
_______L
_______L
_______L"""

# 4x8 dagger: 1px blade (m) with M edge, crossguard, leather grip. Two
# features >=2px (blade, guard+grip). Grip the LL pair.
DAGGER_16 = """__m_
__m_
_mMm
_mMm
mMMM
mmmm
_LL_
_LL_"""

# 8x7 hood (hair alternative: H/h cowl with skin face opening). Pairs with
# any front face block pasted inside the opening. Rows: cap / brow opening /
# cheeks / wide opening / wide opening / chin taper / cowl base.
HOOD_32 = """HHHHHHHH
HHssssHH
HHsSSsHH
HssSSssH
HssSSssH
HHsSSsHH
HHSSSSHH"""

# 12x4 elf ears (pair): BIG pointed triangles flanking the head, widening
# inward so tips never strand. Paste at face height; the face block goes in
# the middle gap. The deliberate read for elf/goblin variants (1px nubs read
# as monkey ears — go big or skip).
ELF_EARS = """ss________ss
sss______sss
ssss____ssss
sssss__sssss"""

# 12x4 boot pair: cuffs (L) + dark soles (l), 2px gap between boots, soles
# taper 1px at the outer edge. Paste under legs; tops join the trousers.
BOOTS_32 = """LLLLL__LLLLL
LLLLL__LLLLL
lllll__lllll
_llll__llll_"""

# 3x3 mitten for 16px figures: full mini of FIST_24 grammar (knuckle groove
# + shadowed edge/underside). Below this size hands become 1-2px nubs.
HAND_16 = """sss
sSs
_Ss"""

# 8x3 boot pair for 16px figures: cuffs + dark soles, 2px gap. Paste under
# legs; the taper reads as feet at game size.
FOOT_16 = """LLL__LLL
lll__lll
_l____l_"""

# 6x12 staff/wand: m/M socket ring with hot w core up top, L haft with l
# wrap bands every third row. The other half of the crystal ask: socket
# without a crystal is a cup, not a staff — pair with GEM_16's language
# (bright core, dark ring) when the design mounts one.
STAFF_16 = """..MM..
.MwwM.
.MwwM.
..MM..
..LL..
..LL..
..ll..
..LL..
..LL..
..ll..
..LL..
..LL.."""

# 10x10 cut gem: diamond + light/shade facet split + hot w core band.
# Hand-drew twice (staff crystal, burst cores) before this window existed.
GEM_16 = """...mm.....
..mmmm....
.mmmmmM...
.mmmMMMM..
mmmmwMMMmm
mmmmwMMMmm
.mmmMMMM..
.mmmmmM...
..mmmm....
...mm....."""

PARTS = {
    "KID_32": KID_32,
    "ELDER_32": ELDER_32,
    "WOMAN_32": WOMAN_32,
    "HAIR_SHORT_32": HAIR_SHORT_32,
    "HAIR_SPIKY_32": HAIR_SPIKY_32,
    "HAIR_LONG_32": HAIR_LONG_32,
    "HAIR_PONYTAIL_32": HAIR_PONYTAIL_32,
    "GOBLIN_32": GOBLIN_32,
    "HAPPY_32": HAPPY_32,
    "ANGRY_32": ANGRY_32,
    "SAD_32": SAD_32,
    "SURPRISED_32": SURPRISED_32,
    "KNIGHT_48": KNIGHT_48,
    "PROFILE_32": PROFILE_32,
    "HOOD_32": HOOD_32,
    "ELF_EARS": ELF_EARS,
    "BOOTS_32": BOOTS_32,
    "FIST_32": FIST_32,
    "GRIP_32": GRIP_32,
    "OPEN_32": OPEN_32,
    "FIST_24": FIST_24,
    "GRIP_24": GRIP_24,
    "HAND_16": HAND_16,
    "FOOT_16": FOOT_16,
    "AXE_16": AXE_16,
    "SWORD_16": SWORD_16,
    "SPEAR_16": SPEAR_16,
    "BOW_16": BOW_16,
    "HAMMER_16": HAMMER_16,
    "DAGGER_16": DAGGER_16,
    "STAFF_16": STAFF_16,
    "GEM_16": GEM_16,
    "TRIM_BAND": TRIM_BAND,
    "TRIM_ARC": TRIM_ARC,
    "RIVETS_M": RIVETS_M,
    "TUNIC_32": TUNIC_32,
    "PLATE_32": PLATE_32,
    "ROBE_BODICE_32": ROBE_BODICE_32,
    "SHIELD_16": SHIELD_16,
    "HELM_NASAL_32": HELM_NASAL_32,
    "HELM_KETTLE_32": HELM_KETTLE_32,
    "GREAVE_32": GREAVE_32,
    "PAULDRON_32": PAULDRON_32,
}

# Window dims + what each number means. The KNIGHT_48 name is historic: it is
# the 12x9 face for 48px figures (the number is the figure, not the window).
# New names state the window: AXE_16 is an 8x8 head for ~16px weapons.
PARTS_INFO = {
    "KID_32": (8, 6, "front face, child, for ~32px figures"),
    "ELDER_32": (8, 7, "front face, elder, for ~32px figures"),
    "WOMAN_32": (8, 6, "front face, woman, for ~32px figures"),
    "HAIR_SHORT_32": (12, 5, "short cap + fringe + cowlick, default hair for ~32px figures"),
    "HAIR_SPIKY_32": (12, 5, "messy spikes, asymmetric on purpose for ~32px figures"),
    "HAIR_LONG_32": (12, 9, "shoulder-length, face reads through the kept opening, for ~32px figures"),
    "HAIR_PONYTAIL_32": (12, 7, "side ponytail with tie band, mirror for the other side, for ~32px figures"),
    "GOBLIN_32": (8, 6, "front face, goblin, for ~32px figures"),
    "HAPPY_32": (8, 7, "front face, happy (2-row smile), for ~32px figures"),
    "ANGRY_32": (8, 7, "front face, angry (center brow band + frown)"),
    "SAD_32": (8, 7, "front face, sad (outer brows + frown)"),
    "SURPRISED_32": (8, 7, "front face, surprised (open 2x2 mouth)"),
    "KNIGHT_48": (12, 9, "front face, adult knight, for ~48px figures"),
    "PROFILE_32": (8, 7, "profile/three-quarter face, for ~24-32px figures"),
    "HOOD_32": (8, 7, "hood cowl, hair alternative, pairs with front faces"),
    "ELF_EARS": (12, 4, "elf ear pair, paste at face height"),
    "BOOTS_32": (12, 4, "boot pair (cuffs + soles), paste under legs"),
    "FIST_32": (5, 5, "fist, for ~32px arms"),
    "GRIP_32": (5, 5, "grip, for ~32px arms"),
    "OPEN_32": (5, 5, "open palm, for ~32px arms"),
    "FIST_24": (4, 4, "fist, for <=24px arms"),
    "GRIP_24": (4, 4, "grip, for <=24px arms"),
    "HAND_16": (3, 3, "mitten hand, for 16px figures"),
    "FOOT_16": (8, 3, "boot pair, for 16px figures"),
    "AXE_16": (8, 8, "bearded axe head, for ~16px weapons"),
    "SWORD_16": (6, 8, "sword blade+guard+grip, for ~16px weapons"),
    "SPEAR_16": (5, 8, "spear tip+collar+haft, for ~16px weapons"),
    "BOW_16": (7, 12, "bow limb + string, nock the arrow at the grip"),
    "HAMMER_16": (8, 8, "war hammer head + haft, for ~16px weapons"),
    "DAGGER_16": (4, 8, "dagger blade+guard+grip, for ~16px weapons"),
    "STAFF_16": (6, 12, "staff/wand: socket ring + hot core + banded haft"),
    "GEM_16": (10, 10, "cut gem: diamond + facets + hot core"),
    "TRIM_BAND": (8, 2, "straight trim band"),
    "TRIM_ARC": (10, 3, "arc trim tab"),
    "RIVETS_M": (6, 2, "rivet pair"),
    "TUNIC_32": (12, 9, "tunic torso + belt seat, for ~32px figures"),
    "PLATE_32": (12, 9, "plate cuirass + belt seat, for ~32px figures"),
    "ROBE_BODICE_32": (12, 9, "robe bodice + flared hem, joins robe() drape"),
    "SHIELD_16": (8, 10, "heater shield + boss glint, for ~16px hands"),
    "HELM_NASAL_32": (12, 6, "nasal helm + center guard, paste after face"),
    "HELM_KETTLE_32": (12, 5, "kettle helm, wide brim + short nasal"),
    "GREAVE_32": (12, 6, "greave pair, joins boots below"),
    "PAULDRON_32": (12, 4, "pauldron pair, over sleeve tops"),
}

# Deliberate-single keys per window: palette keys that are MEANT to sit
# alone inside the window (eyes, glints, tusks, lips). Union them into
# keeps= when you review a sprite built from these windows instead of
# re-typing the list every frame: keeps=window_keeps("GOBLIN_32").
# Boundary singles of a correct window are structure, not noise.
PARTS_KEEPS = {
    "KID_32": ("o",),
    "ELDER_32": ("o",),
    "WOMAN_32": ("o", "R"),
    "HAIR_SHORT_32": (),
    "HAIR_SPIKY_32": (),
    "HAIR_LONG_32": (),
    "HAIR_PONYTAIL_32": (),
    "GOBLIN_32": ("o", "R", "w"),
    "HAPPY_32": ("o",),
    "ANGRY_32": ("o",),
    "SAD_32": ("o",),
    "SURPRISED_32": ("o",),
    "KNIGHT_48": ("o", "w"),
    "PROFILE_32": ("o",),
    "HOOD_32": (),
    "ELF_EARS": (),
    "BOOTS_32": (),
    "FIST_32": (),
    "GRIP_32": (),
    "OPEN_32": (),
    "FIST_24": (),
    "GRIP_24": (),
    "HAND_16": (),
    "FOOT_16": (),
    "AXE_16": (),
    "SWORD_16": (),
    "SPEAR_16": (),
    "BOW_16": (),
    "HAMMER_16": (),
    "DAGGER_16": (),
    "STAFF_16": ("w",),
    "GEM_16": ("w",),
    "TRIM_BAND": (),
    "TRIM_ARC": (),
    "RIVETS_M": (),
    "TUNIC_32": (),
    "PLATE_32": (),
    "ROBE_BODICE_32": (),
    "SHIELD_16": ("w",),
    "HELM_NASAL_32": (),
    "HELM_KETTLE_32": (),
    "GREAVE_32": (),
    "PAULDRON_32": (),
}


def window_keeps(*names: str) -> tuple[str, ...]:
    """Union of PARTS_KEEPS deliberate-single keys for the named windows.
    Pass straight into check()/review()/fix() keeps= (or --keeps). Unknown
    window names raise — typo'd keeps silently keep nothing, which is worse
    than loud."""
    out: list[str] = []
    for n in names:
        if n not in PARTS_KEEPS:
            from .errors import UnknownWindowError
            raise UnknownWindowError(f"unknown window {n!r}, pick from {sorted(PARTS_KEEPS)}")
        for k in PARTS_KEEPS[n]:
            if k not in out:
                out.append(k)
    return tuple(out)


def remap_window(text: str | list[str],
                 mapping: dict[str, str]) -> list[str]:
    """Re-key window rows through mapping (old key -> new palette key),
    e.g. a HERO skin ramp onto an ENDESGA cast (measured, not guessed):
    {"s": "e", "S": "c", "d": "b", "o": "o"} (rgb dists ~10-25).
    Unmapped keys pass through; '_' and '.' always pass through.
    Returns rows, ready for block(). Mapping tables are cast-specific —
    measure rgb distances and eyeball the result; there is no universal
    HERO->X table, and this function deliberately does not ship one."""
    rows = text.split("\n") if isinstance(text, str) else list(text)
    out = []
    for r in rows:
        if r.strip() == "":
            continue
        out.append("".join(mapping.get(ch, ch) if ch not in ("_", ".") else ch
                           for ch in r.rstrip("\n")))
    return out


# Mount + facing per window: where the window attaches and which way it
# looks. AXE_16's haft runs down-right from the socket — discovered
# empirically (4-render mount test); now it's data, not lore. Facing is
# "front" | "profile-right" | "profile-left" (mirror the window for left) |
# "omnidirectional" (trims read the same everywhere).
PARTS_MOUNT = {
    "KID_32": {"mount": "chin row", "facing": "front",
               "note": "paste with neck/shirt below the last row"},
    "ELDER_32": {"mount": "beard mass", "facing": "front",
                 "note": "beard continues below the window"},
    "WOMAN_32": {"mount": "chin row", "facing": "front",
                 "note": "R lipstick pair is deliberate, keep it"},
    "HAIR_SHORT_32": {"mount": "fringe row over brow row", "facing": "front",
                      "note": "paste hair FIRST one row above brow, then face; fringe gaps are '_' keep"},
    "HAIR_SPIKY_32": {"mount": "fringe row over brow row", "facing": "front",
                      "note": "asymmetric spikes read messy not mirrored; do not symmetrize"},
    "HAIR_LONG_32": {"mount": "cap over crown, locks beside cheeks", "facing": "front",
                     "note": "face reads through the '_' opening; paste hair first then face"},
    "HAIR_PONYTAIL_32": {"mount": "cap over crown, tail clears eyes by 1 row", "facing": "front",
                         "note": "L tie bridges cap to tail; mirror window for other side"},
    "GOBLIN_32": {"mount": "heavy jaw", "facing": "front",
                  "note": "angry brow wedges live OUTSIDE the window as ops; R eyes + w tusks are keeps"},
    "HAPPY_32": {"mount": "chin row (1 lower than HUMAN_32's)", "facing": "front",
                 "note": "7 rows: 2-row smile lives at the bottom; mouth bar is row 6"},
    "ANGRY_32": {"mount": "chin row", "facing": "front",
                 "note": "center brow band is 4/8 wide by design (simian is full-width); frown bends down"},
    "SAD_32": {"mount": "chin row", "facing": "front",
               "note": "outer-heavy brows lift the inner ends; frown shape shares ANGRY's mouth"},
    "SURPRISED_32": {"mount": "chin row", "facing": "front",
                     "note": "2x2 open mouth is the read; pair with a recoil pose, not a walk"},
    "KNIGHT_48": {"mount": "jaw row", "facing": "front",
                  "note": "copied verbatim from the hero48 golden"},
    "PROFILE_32": {"mount": "chin/jaw right edge", "facing": "profile-right",
                   "note": "mirror the window for profile-left"},
    "HOOD_32": {"mount": "cowl base", "facing": "front",
                "note": "paste a front face inside the opening"},
    "ELF_EARS": {"mount": "head sides at eye height", "facing": "front",
                 "note": "pair spans the head; face goes in the middle gap"},
    "BOOTS_32": {"mount": "cuff tops", "facing": "front",
                 "note": "paste under legs, 2px gap between boots"},
    "FIST_32": {"mount": "wrist (top rows)", "facing": "front",
                "note": "arm meets the top edge"},
    "GRIP_32": {"mount": "wrist + haft", "facing": "front",
                "note": "thumb bar runs down the haft side"},
    "OPEN_32": {"mount": "wrist (bottom rows)", "facing": "front",
                "note": "fingers point up, separated by '.'"},
    "FIST_24": {"mount": "wrist (top rows)", "facing": "front",
                "note": "<=24px arms only"},
    "GRIP_24": {"mount": "wrist + haft", "facing": "front",
                 "note": "<=24px arms only"},
    "HAND_16": {"mount": "wrist (top row)", "facing": "front",
                "note": "16px figures only; below this hands become nubs"},
    "FOOT_16": {"mount": "cuff tops", "facing": "front",
                "note": "16px figures only; paste under legs, 2px gap"},
    "AXE_16": {"mount": "haft socket, lower-right mass", "facing": "profile-right",
               "note": "haft runs down-right from the socket; on a vertical haft it reads as lightning — rotate the design, not the window"},
    "SWORD_16": {"mount": "grip (bottom LL rows)", "facing": "front",
                 "note": "hand grips the LL over the guard"},
    "SPEAR_16": {"mount": "haft stub (bottom L rows)", "facing": "front",
                 "note": "hand grips the stub below the collar"},
    "BOW_16": {"mount": "grip (limb waist rows LL)", "facing": "front",
               "note": "string side faces the archer; nock the arrow under the grip hand, mirror for the other hand"},
    "HAMMER_16": {"mount": "haft (right-edge L run)", "facing": "front",
                  "note": "head mass sits above the grip; swing arcs come from the pose, not the window"},
    "DAGGER_16": {"mount": "grip (bottom LL pair)", "facing": "front",
                  "note": "short reach: pair with a close-lunge pose, not an extended slash"},
    "STAFF_16": {"mount": "haft (bottom L rows)", "facing": "front",
                 "note": "wraps every third row; crystal socket on top takes a GEM_16-core beat"},
    "GEM_16": {"mount": "table facet (top rows)", "facing": "omnidirectional",
               "note": "w core band is the hot pixel row; pair with STAFF_16's socket language"},
    "TRIM_BAND": {"mount": "any mass edge", "facing": "omnidirectional",
                  "note": "paste over cloth/leather"},
    "TRIM_ARC": {"mount": "hem/collar/shield top", "facing": "omnidirectional",
                 "note": "arc dips toward the viewer"},
    "RIVETS_M": {"mount": "trim edge", "facing": "omnidirectional",
                 "note": "1-2 per band max, reads as rash past that"},
    "TUNIC_32": {"mount": "collar row under chin", "facing": "front",
                 "note": "leave 1 skin neck row; arms meet side edges; belt rows join legs"},
    "PLATE_32": {"mount": "gorget row under chin", "facing": "front",
                 "note": "MM ridge stays centered; same mount as TUNIC_32"},
    "ROBE_BODICE_32": {"mount": "neckline V at throat", "facing": "front",
                       "note": "s V is throat skin; hem overlaps robe() drape top by 1 row"},
    "SHIELD_16": {"mount": "rim (top rows), grip side", "facing": "front",
                  "note": "grip side meets GRIP_32; w boss glint is keep"},
    "HELM_NASAL_32": {"mount": "brim over brow row, nasal over nose", "facing": "front",
                      "note": "paste AFTER face; '_' sides keep eyes/cheeks/mouth"},
    "HELM_KETTLE_32": {"mount": "brim over brow row, short nasal", "facing": "front",
                       "note": "flat cap + wide brim reads infantry vs nasal knight"},
    "GREAVE_32": {"mount": "knee masses over legs, hem to boots", "facing": "front",
                  "note": "middle gap keeps trousers; l hem overlaps boot cuffs"},
    "PAULDRON_32": {"mount": "shoulder tops over sleeves", "facing": "front",
                    "note": "symmetric armor pair; middle gap keeps neck"},
}

# Honest name for the historic one: KNIGHT_48 is a 12x9 window, the 48 is
# the figure. Alias, not rename — existing imports keep working.
KNIGHT_FACE = KNIGHT_48

__all__ = ["PARTS"] + sorted(PARTS)

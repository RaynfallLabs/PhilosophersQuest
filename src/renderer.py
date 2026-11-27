import os
import math
import pygame
from dungeon import WALL, FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR, ALTAR, WATER, LAVA, FOUNTAIN, GRAVE, THRONE, ICE
from paths import data_path

TILE_SIZE = 40  # kept for UI/font sizing outside the renderer

_SPRITE_DIR       = data_path('assets', 'tiles', 'monsters')
_ITEM_SPRITE_DIR  = data_path('assets', 'tiles', 'items')
_ENV_SPRITE_DIR   = data_path('assets', 'tiles', 'env')


PIXEL_ART_MAX = 64      # a source this small is pixel art, not a painting
def fit_sprite(raw: 'pygame.Surface', w: int, h: int) -> 'pygame.Surface':
    """A sprite at the size it will be drawn.

    A painting (large source) is smooth-scaled down. Pixel art is first
    enlarged by a whole number with hard edges, then smooth-scaled to the
    target: every source pixel stays a crisp square with a clean edge at any
    tile size. Smooth-scaling 32px art straight to a 40px tile, as this did,
    blurs every edge."""
    sw, sh = raw.get_size()
    if (sw, sh) == (w, h):
        return raw
    if max(sw, sh) <= PIXEL_ART_MAX:
        k = max(2, -(-2 * max(w, h) // max(sw, sh)))      # at least twice the target
        raw = pygame.transform.scale(raw, (sw * k, sh * k))
    return pygame.transform.smoothscale(raw, (w, h))


# --- Item sprite path resolution -------------------------------------------
# Weapons/armor are instanced as "<material>_<template>" (e.g. "iron_maul"), and
# each combo normally ships its own art file. Some legitimate materials never
# got art generated (e.g. "tin" — a real weapon material), so those items fell
# back to a bare ASCII glyph ("("). When a per-material sprite is missing, fall
# back to a representative SAME-BASE sprite so the item still shows its weapon /
# armor icon instead of a glyph. Kept as module-level pure-filesystem helpers
# (no pygame) so they are unit-testable headlessly.
_MATERIAL_IDS = None                                  # sorted longest-first
_BASE_SPRITE_FALLBACK: dict[str, 'str | None'] = {}   # base -> representative file
_ACCESSORY_SPRITE_FALLBACK: dict[str, 'str | None'] = {}  # collapsed ring/amulet id -> rep file
_INGREDIENT_IDS = None                                # set of ingredient ids (cached)

# Art-less ACTIVE uniques mapped to the closest existing sprite so they show an
# icon instead of a bare glyph. (Composite items + rings/amulets are handled by
# the fallbacks below.) Only spawnable items belong here -- orphaned/disabled
# uniques never render, and code must not name them (test_quest_item_lifecycle).
_UNIQUE_SPRITE_FALLBACK = {
    'lions_thorn':      'toxic_thorn',
    'cuthberts_gospel': 'book_of_thoth',
    'duck_of_doom':  'adamantine_great_helm',
    # The Mooble's Starnut Tart is a food cooked to carry: it shows the
    # picture of the dish it is (dish_art: a pie, tier 2, Special) until it
    # has one of its own (assets/tiles/items/starnut_tart.png wins).
    'starnut_tart':  'dish_pie_t2_special',
}
# (hand_of_glory, ruby_rod, amulet_of_hippolyta and ring_of_solomons_authority
# borrowed pictures here until bug bash 4, call 17 gave each its own.)
# Generic icon for a cooking ingredient that ships no picture of its own (every
# kitchen ingredient has one since the 2026-11-14 rebuild; this is the safety
# net). A meat-cut stand-in reads as "a cooking ingredient" far better than a
# punctuation glyph.
_INGREDIENT_FALLBACK_SPRITE = 'prime_beef'

# Since bug bash 4 (call 17) every current scroll, wand and spellbook ships its own
# picture; the three effect/family maps below are only a safety net for a NEW id
# added without art, and tests/test_item_art_borrowing.py fails if one is used.
# v2.10.0 scroll rebuild: ~75 tier-graded scroll variants share a small set
# of EFFECTS (heal / mapping / identify / enchant_weapon / ...). Rather than
# generate art for every tier variant, we map each new scroll id to a
# representative sprite via effect-keyword matching -- so scroll_of_cure_wounds,
# scroll_of_vigor, and scroll_of_rejuvenation all share scroll_of_heal.png.
# Loaded lazily from scroll.json to avoid a hard dep on the data-loader path
# during renderer import.
_SCROLL_EFFECT_SPRITE = {
    'heal':               'scroll_of_heal',
    'mapping':            'scroll_of_mapping',
    'identify':           'scroll_of_identify',
    'enchant_weapon':     'scroll_of_enchant_weapon',
    'enchant_armor':      'scroll_of_enchant_armor',
    'enchant_accessory':  'scroll_of_enchant_accessory',
    'enchant_item':       'scroll_of_enchantment',
    'remove_curse':       'scroll_of_remove_curse',
    'protection':         'scroll_of_protection',
    'confuse_monsters':   'scroll_of_confuse_monsters',
    'sleep_monsters':     'scroll_of_sleep',
    'haste_self':         'scroll_of_haste',
    'teleport_self':      'scroll_of_teleportation',
    'charging':           'scroll_of_charging',
    'full_light':         'scroll_of_light',
    'earth':              'scroll_of_earth',
    'annihilate':         'scroll_of_annihilation',
    'genocide':           'scroll_of_genocide',
    'time_stop_scroll':   'scroll_of_time_stop',
    'great_power':        'scroll_of_great_power',
    'dead_sea_map':       'scroll_of_mapping',  # Dead Sea Scroll shares mapping art
}
_SCROLL_ID_TO_SPRITE_CACHE: dict[str, 'str | None'] = {}

# v2.11.0 wand rebuild: ~90 tier-graded wand variants share a small set of
# EFFECTS (fire_bolt / lightning_bolt / cold_bolt / heal / sleep_monster / ...).
# Same shape as _SCROLL_EFFECT_SPRITE: each new wand id resolves to a
# representative same-effect sprite via effect-keyword matching, so all fire
# bolts (spark / bolt / fireball / storm / cataclysm) share wand_of_fire.png
# without generating art for every tier variant. Loaded lazily from wand.json.
_WAND_EFFECT_SPRITE = {
    'fire_bolt':              'wand_of_fire',
    'lightning_bolt':         'wand_of_lightning',
    'cold_bolt':              'wand_of_frost',
    'acid_spray':             'wand_of_acid',
    'magic_missile':          'wand_of_magic_missile',
    'striking':               'wand_of_striking',
    'heal':                   'wand_of_healing',
    'restore_body':           'wand_of_restore_body',
    'sleep_monster':          'wand_of_sleep',
    'slow_monster':           'wand_of_slow',
    'confuse_monster':        'wand_of_confusion',
    'paralyze_monster':       'wand_of_paralysis',
    'fear_monster':           'wand_of_fear',
    'blind_monster':          'wand_of_blindness',
    'turn_undead':            'wand_of_turning',
    'polymorph_monster':      'wand_of_polymorph',
    'charm_monster':          'wand_of_charm_monster',
    'light':                  'wand_of_light',
    'sunlight':               'wand_of_light',
    'wonder':                 'wand_of_wonder',
    'digging':                'wand_of_digging',
    'cancellation':           'wand_of_cancellation',
    'drain_magic':            'wand_of_drain_magic',
    'dispel_magic':           'wand_of_dispelling',
    'teleport_monster':       'wand_of_teleport_monster',
    'poison_monster':         'wand_of_poison',
    'disease_monster':        'wand_of_disease',
    'curse_monster':          'wand_of_curse',
    # The dusty-rose wand with the hourglass of Elli (old age) was painted for
    # this wand but filed as "wand_of_empowerment", which read as the opposite.
    'weaken_monster':         'wand_of_weaken_monster',
    'secret_door_detection':  'wand_of_detect_treasure',
    'opening':                'wand_of_locksmithing',
    'probing':                'wand_of_detect_monster',
    'death_ray':              'wand_of_death',
    'disintegrate':           'wand_of_disintegration',
    'drain_life':             'wand_of_drain_life',
    'iron_mortar':            'iron_mortar_wand',
    # MONSTERS AND MAGIC 2026-11-19 (each has its own picture; these are the
    # fallbacks a later tier of the same effect would take)
    'unstring_monster':       'wand_of_unstringing',
    'family_rout':            'krotala_of_athena',
}
_WAND_ID_TO_SPRITE_CACHE: dict[str, 'str | None'] = {}

# v2.12.0 spellbook rebuild: ~55 tier-graded spellbook variants share a
# small set of FAMILIES (fire / cold / lightning / healing / force / ...).
# Same shape as _SCROLL_EFFECT_SPRITE and _WAND_EFFECT_SPRITE: each new
# spellbook id resolves to a representative same-family sprite via
# spell_family keyword matching, so all fire spellbooks (spark / bolt /
# fireball / meteor / cataclysm) share spellbook_fireball.png without
# generating art for every tier variant. Loaded lazily from spellbook.json.
_SPELLBOOK_FAMILY_SPRITE = {
    'fire':               'spellbook_fireball',
    'cold':               'spellbook_ice_storm',
    'lightning':          'spellbook_lightning_bolt',
    'force':              'spellbook_magic_missile',
    'acid':               'spellbook_acid_arrow',
    'healing':            'spellbook_heal',
    'sleep':              'spellbook_sleep',
    'slow':               'spellbook_slow',
    'paralyze':           'spellbook_paralyze',
    'fear':               'spellbook_fear',
    'confuse':            'spellbook_confusion',
    'buff_shield':        'spellbook_shield',
    'haste':              'spellbook_haste',
    'invisibility':       'spellbook_invisibility',
    'displacement':       'spellbook_displacement',
    'detect_magic':       'spellbook_detect_magic',
    'detect_monsters':    'spellbook_detect',
    'mapping':            'spellbook_mapping',
    'teleport':           'spellbook_blink',
    'teleport_away':      'spellbook_teleport_away',
    'turn_undead':        'spellbook_turn_undead',
    'polymorph':          'spellbook_polymorph',
    'drain_life':         'spellbook_drain_life',
    'light':              'spellbook_light',
    'knock':              'spellbook_knock',
    'cleanse':            'spellbook_cleanse',
    'empower':            'spellbook_empower',
    'levitate':           'spellbook_levitate',
    'smite':              'spellbook_smite',
    'dispel_magic':       'spellbook_dispel_magic',
    'counterspell':       'spellbook_counterspell',
    'summon':             'spellbook_summon_guardian',
    'disintegrate':       'spellbook_disintegrate',
    'power_word_kill':    'spellbook_power_word_kill',
    'wish':               'spellbook_wish',
    'imprisonment':       'spellbook_imprisonment',
    'banishment':         'spellbook_banishment',
    'army_of_darkness':   'spellbook_army_of_darkness',
    # MONSTERS AND MAGIC 2026-11-19 (each book has its own picture)
    'galdr':              'spellbook_stayed_spear',
    'silence':            'spellbook_tacitas_seal',
    'entangle':           'spellbook_dionysus_vine',
    'sanctuary':          'spellbook_sanctuary',
    'darkness':           'spellbook_darkness_of_egypt',
    'veil':               'spellbook_mist_of_manannan',
}
_SPELLBOOK_ID_TO_SPRITE_CACHE: dict[str, 'str | None'] = {}


def _material_ids() -> list:
    global _MATERIAL_IDS
    if _MATERIAL_IDS is None:
        ids: set = set()
        try:
            from items import load_materials
            for cat in ('weapons', 'armor'):
                ids.update(load_materials(cat).keys())
        except Exception:
            ids = set()
        # longest first so "cold_iron_maul" matches "cold_iron", not "iron"
        _MATERIAL_IDS = sorted(ids, key=len, reverse=True)
    return _MATERIAL_IDS


def _representative_base_sprite(base: str) -> 'str | None':
    """An existing `<somematerial>_<base>.png` to stand in when a specific
    material's own art is missing. Prefers iron/steel, else first available."""
    if base in _BASE_SPRITE_FALLBACK:
        return _BASE_SPRITE_FALLBACK[base]
    chosen = None
    for pref in ('iron', 'steel'):
        cand = os.path.join(_ITEM_SPRITE_DIR, f"{pref}_{base}.png")
        if os.path.exists(cand):
            chosen = cand
            break
    if chosen is None:
        try:
            suffix = f"_{base}.png"
            names = sorted(n for n in os.listdir(_ITEM_SPRITE_DIR)
                           if n.endswith(suffix))
        except OSError:
            names = []
        if names:
            chosen = os.path.join(_ITEM_SPRITE_DIR, names[0])
    _BASE_SPRITE_FALLBACK[base] = chosen
    return chosen


def _representative_accessory_sprite(item_id: str) -> 'str | None':
    """A stand-in sprite for a COLLAPSED common ring/amulet id.

    The one-cosmetic appearance merge renamed many common accessories to a
    canonical "<cat>_of_<effect>" id (e.g. ring_of_searching), but their art is
    still filed under the OLD per-variant names (ring_searching_silver.png). Map
    the canonical id to a representative same-effect sprite so the item shows a
    ring/amulet icon instead of a bare '=' / '"' glyph. Identity is per-type --
    matching how every other accessory already renders -- while the random
    per-run appearance still drives the displayed name + glyph-fallback colour.
    """
    if item_id in _ACCESSORY_SPRITE_FALLBACK:
        return _ACCESSORY_SPRITE_FALLBACK[item_id]
    cat = ('ring' if item_id.startswith('ring_')
           else 'amulet' if item_id.startswith('amulet_') else None)
    chosen = None
    if cat:
        eff = item_id[len(cat) + 1:]
        if eff.startswith('of_'):
            eff = eff[3:]
        # normalise effect words to how the art is named, drop power-tier words
        _SYN = {'resist': 'res', 'resistance': 'res', 'regeneration': 'regen'}
        toks = [_SYN.get(t, t) for t in eff.split('_')
                if t and t not in ('greater', 'master')]
        root = '_'.join(toks)            # 'fire_res', 'strength', 'searching'
        prim = toks[0] if toks else ''
        try:
            names = sorted(n for n in os.listdir(_ITEM_SPRITE_DIR)
                           if n.endswith('.png') and n.startswith(cat + '_'))
        except OSError:
            names = []
        for needle in (root, prim):      # full effect first, then primary token
            if not needle:
                continue
            hit = next((n for n in names if needle in n[:-4]), None)
            if hit:
                chosen = os.path.join(_ITEM_SPRITE_DIR, hit)
                break
        if chosen is None and names:
            # last resort: a neutral same-category band so a unique with no art
            # (e.g. ring_of_solomons_authority) still shows jewellery, not a
            # glyph. Prefer a plain iron/silver/bronze piece for neutrality.
            pref = next((n for n in names
                         if any(m in n for m in ('iron', 'silver', 'bronze'))), None)
            chosen = os.path.join(_ITEM_SPRITE_DIR, pref or names[0])
    _ACCESSORY_SPRITE_FALLBACK[item_id] = chosen
    return chosen


def _named_sprite(basename: str) -> 'str | None':
    """Path to `<basename>.png` if it exists, else None."""
    p = os.path.join(_ITEM_SPRITE_DIR, f"{basename}.png")
    return p if os.path.exists(p) else None


def _ingredient_ids() -> set:
    """All cooking-ingredient ids (cached). Used to give the 550+ art-less
    ingredients a generic meat-cut icon instead of a '~'/'*' glyph."""
    global _INGREDIENT_IDS
    if _INGREDIENT_IDS is None:
        try:
            import json
            with open(data_path('data', 'items', 'ingredient.json'),
                      encoding='utf-8') as f:
                _INGREDIENT_IDS = set(json.load(f).keys())
        except Exception:
            _INGREDIENT_IDS = set()
    return _INGREDIENT_IDS


def _scroll_effect_sprite(item_id: str) -> 'str | None':
    """v2.10.0 fallback: a scroll id whose per-id art doesn't ship gets the
    sprite of the canonical scroll for its EFFECT (heal / mapping / ...).
    Reads data/items/scroll.json once, caches per id. Returns a full path or
    None (None -> caller lets the outer resolver decide the next fallback).
    """
    if item_id in _SCROLL_ID_TO_SPRITE_CACHE:
        return _SCROLL_ID_TO_SPRITE_CACHE[item_id]
    resolved: 'str | None' = None
    try:
        import json
        with open(data_path('data', 'items', 'scroll.json'),
                  encoding='utf-8') as f:
            scrolls = json.load(f)
        sdef = scrolls.get(item_id)
        if sdef:
            eff = sdef.get('effect', '')
            sprite_key = _SCROLL_EFFECT_SPRITE.get(eff)
            if sprite_key:
                resolved = _named_sprite(sprite_key)
    except Exception:
        resolved = None
    _SCROLL_ID_TO_SPRITE_CACHE[item_id] = resolved
    return resolved


def _wand_effect_sprite(item_id: str) -> 'str | None':
    """v2.11.0 fallback: a wand id whose per-id art doesn't ship gets the
    sprite of the canonical wand for its EFFECT. Same shape as
    _scroll_effect_sprite -- reads data/items/wand.json once, caches per id.
    """
    if item_id in _WAND_ID_TO_SPRITE_CACHE:
        return _WAND_ID_TO_SPRITE_CACHE[item_id]
    resolved: 'str | None' = None
    try:
        import json
        with open(data_path('data', 'items', 'wand.json'),
                  encoding='utf-8') as f:
            wands = json.load(f)
        wdef = wands.get(item_id)
        if wdef:
            eff = wdef.get('effect', '')
            sprite_key = _WAND_EFFECT_SPRITE.get(eff)
            if sprite_key:
                resolved = _named_sprite(sprite_key)
    except Exception:
        resolved = None
    _WAND_ID_TO_SPRITE_CACHE[item_id] = resolved
    return resolved


def _spellbook_family_sprite(item_id: str) -> 'str | None':
    """v2.12.0 fallback: a spellbook id whose per-id art doesn't ship gets
    the sprite of the canonical spellbook for its FAMILY. Reads
    data/items/spellbook.json once, resolves the spell_id back to
    spells.LEARNABLE_SPELLS to fetch spell_family, then looks up the
    representative sprite from _SPELLBOOK_FAMILY_SPRITE. Cached per id.
    """
    if item_id in _SPELLBOOK_ID_TO_SPRITE_CACHE:
        return _SPELLBOOK_ID_TO_SPRITE_CACHE[item_id]
    resolved: 'str | None' = None
    try:
        import json
        with open(data_path('data', 'items', 'spellbook.json'),
                  encoding='utf-8') as f:
            books = json.load(f)
        bdef = books.get(item_id)
        if bdef:
            spell_id = bdef.get('spell_id', '')
            if spell_id:
                try:
                    from spells import LEARNABLE_SPELLS
                    family = LEARNABLE_SPELLS.get(spell_id, {}).get('spell_family', '')
                    sprite_key = _SPELLBOOK_FAMILY_SPRITE.get(family)
                    if sprite_key:
                        resolved = _named_sprite(sprite_key)
                except Exception:
                    pass
    except Exception:
        resolved = None
    _SPELLBOOK_ID_TO_SPRITE_CACHE[item_id] = resolved
    return resolved


def _resolve_item_sprite_path(item_id: str) -> 'str | None':
    """Filesystem path of the sprite to draw for `item_id`, or None.

    Order: exact `<id>.png`; an explicit stand-in for an art-less unique; a
    generic corpse sprite for `corpse_*`; a representative same-base sprite for
    material items missing per-material art (e.g. "tin_maul"); a same-effect
    band for collapsed ring/amulet ids; finally a generic meat-cut icon for any
    cooking ingredient. Returns None only for ids that are none of these.
    """
    if not item_id:
        return None
    path = os.path.join(_ITEM_SPRITE_DIR, f"{item_id}.png")
    if os.path.exists(path):
        return path
    if item_id in _UNIQUE_SPRITE_FALLBACK:
        hit = _named_sprite(_UNIQUE_SPRITE_FALLBACK[item_id])
        if hit:
            return hit
    if item_id.startswith('corpse_'):
        corpse = os.path.join(_ITEM_SPRITE_DIR, "corpse.png")
        return corpse if os.path.exists(corpse) else None
    # Ingredients are an authoritative set and are checked BEFORE the material
    # loop: some ids start with a material word ("iron_golem_prime") that would
    # otherwise be misread as a composite and resolve to None.
    if item_id in _ingredient_ids():
        return _named_sprite(_INGREDIENT_FALLBACK_SPRITE)
    for mat in _material_ids():
        if item_id.startswith(mat + '_'):
            return _representative_base_sprite(item_id[len(mat) + 1:])
    if item_id.startswith(('ring_', 'amulet_')):
        return _representative_accessory_sprite(item_id)
    # v2.10.0: fall back to the effect-canonical scroll art for any
    # scroll_of_* id that doesn't ship its own .png. Handles the ~55
    # new tier-graded scroll variants added in the scroll-system rebuild.
    if item_id.startswith('scroll_of_') or item_id == 'dead_sea_scroll':
        hit = _scroll_effect_sprite(item_id)
        if hit:
            return hit
    # v2.11.0: fall back to the effect-canonical wand art for any wand_of_*
    # id that doesn't ship its own .png. Handles the ~90 tier-graded wand
    # variants added in the wand-system rebuild.
    if item_id.startswith('wand_of_'):
        hit = _wand_effect_sprite(item_id)
        if hit:
            return hit
    # v2.12.0: fall back to the family-canonical spellbook art for any
    # spellbook_* id that doesn't ship its own .png. Handles the tier-graded
    # spellbook variants added in the spellbook-system rebuild.
    if item_id.startswith('spellbook_'):
        hit = _spellbook_family_sprite(item_id)
        if hit:
            return hit
    return None

# Map tile constants to sprite filenames (SECRET_DOOR looks like WALL)
_TILE_SPRITE = {
    WALL:        'wall',
    FLOOR:       'floor',
    STAIRS_UP:   'stairs_up',
    STAIRS_DOWN: 'stairs_down',
    DOOR:        'door',
    SECRET_DOOR: 'wall',
    ALTAR:       'altar',
    WATER:       'water',
    LAVA:        'lava',
    FOUNTAIN:    'fountain',
    GRAVE:       'grave',
    THRONE:      'throne',
    ICE:         'ice',
}

_SOLID = (WALL, SECRET_DOOR)


def _floor_variants() -> tuple:
    """The floor pictures in the env folder, plain slabs listed more often than
    the busier ones. Empty when there is only floor.png."""
    have = [n for n in ('floor_2', 'floor_3', 'floor_4', 'floor_5', 'floor_6')
            if os.path.exists(os.path.join(_ENV_SPRITE_DIR, n + '.png'))]
    if not have:
        return ()
    weight = {'floor_2': 4, 'floor_6': 3}
    out = ['floor'] * 5
    for n in have:
        out += [n] * weight.get(n, 1)
    return tuple(out)


_FLOOR_VARIANTS = _floor_variants()


_THEMED_CACHE: dict = {}


def _themed(theme, name: str) -> str:
    """The floor's theme's picture for ``name`` (themes/<theme>/<name>.png)
    when it has one, else the base picture. A missing themed picture never
    breaks a floor (src/decor.py)."""
    if not theme or not name:
        return name
    key = (theme, name)
    hit = _THEMED_CACHE.get(key)
    if hit is None:
        rel = f'themes/{theme}/{name}'
        hit = rel if os.path.exists(os.path.join(_ENV_SPRITE_DIR, rel + '.png')) else name
        if hit == name and name.startswith('floor_'):
            # A theme with fewer floor variants uses its plain floor.
            plain = f'themes/{theme}/floor'
            if os.path.exists(os.path.join(_ENV_SPRITE_DIR, plain + '.png')):
                hit = plain
        _THEMED_CACHE[key] = hit
    return hit


def _tile_sprite_name(dungeon, tx: int, ty: int, tile) -> 'str | None':
    """The picture for a map tile, in the floor's theme (src/decor.py). A
    per-tile override (``tile_art``: a dragon's hoard bed) comes first."""
    art = getattr(dungeon, 'tile_art', None)
    if art:
        over = art.get((tx, ty))
        if over:
            return _themed(getattr(dungeon, 'theme', None), over)
    return _themed(getattr(dungeon, 'theme', None), _base_tile_sprite_name(dungeon, tx, ty, tile))


def _base_tile_sprite_name(dungeon, tx: int, ty: int, tile) -> 'str | None':
    """The base picture for a map tile. A wall with nothing but wall around it is
    solid rock and is drawn dark and plain; brickwork shows only where a wall
    faces something. (A secret door counts as wall here as everywhere, so
    the rock gives nothing away.)"""
    if tile in _SOLID:
        tiles = dungeon.tiles
        h, w = len(tiles), len(tiles[0])
        for ny in (ty - 1, ty, ty + 1):
            if 0 <= ny < h:
                row = tiles[ny]
                for nx in (tx - 1, tx, tx + 1):
                    if 0 <= nx < w and row[nx] not in _SOLID:
                        return 'wall'
        return 'rock'
    if tile == FLOOR and _FLOOR_VARIANTS:
        # the same flagstone on every tile reads as wallpaper: each tile takes one of
        # a few, fixed by where it is, so the floor does not change as you move
        return _FLOOR_VARIANTS[((tx * 73856093) ^ (ty * 19349663)) % len(_FLOOR_VARIANTS)]
    return _TILE_SPRITE.get(tile)


# Visible tile colors
_VISIBLE = {
    WALL:        (130, 130, 140),
    FLOOR:       ( 60,  55,  50),
    STAIRS_UP:   (255, 240,  80),
    STAIRS_DOWN: (200, 185,  50),
    DOOR:        (139,  90,  43),
    SECRET_DOOR: (130, 130, 140),
    ALTAR:       (200, 170,  80),
    WATER:       ( 30,  60, 180),   # deep blue
    LAVA:        (220,  80,  20),   # hot orange-red
    FOUNTAIN:    ( 80, 140, 220),   # bright blue
    GRAVE:       (120, 110, 100),   # grey stone
    THRONE:      (200, 170,  40),   # gold
    ICE:         (160, 200, 230),   # light blue
}

# Explored-but-not-currently-visible (dimmed) colors
_EXPLORED = {
    WALL:        ( 60,  60,  65),
    FLOOR:       ( 25,  22,  20),
    STAIRS_UP:   ( 90,  85,  30),
    STAIRS_DOWN: ( 70,  65,  25),
    DOOR:        ( 55,  35,  18),
    SECRET_DOOR: ( 60,  60,  65),
    ALTAR:       ( 80,  65,  30),
    WATER:       ( 12,  25,  70),
    LAVA:        ( 85,  30,   8),
    FOUNTAIN:    ( 30,  55,  85),
    GRAVE:       ( 45,  42,  38),
    THRONE:      ( 75,  65,  15),
    ICE:         ( 60,  75,  88),
}

_UNEXPLORED = (0, 0, 0)
_PLAYER     = (255, 255, 255)


class Renderer:
    def __init__(self, screen: pygame.Surface,
                 viewport_tiles_w: int, viewport_tiles_h: int):
        self.screen = screen
        self.vw     = viewport_tiles_w
        self.vh     = viewport_tiles_h

        self.map_tile_size = TILE_SIZE
        self.map_offset_x  = 0
        self.map_offset_y  = 0
        self.view_origin_x = 0
        self.view_origin_y = 0

        self._sym_font = pygame.font.SysFont(
            'consolas,courier new,dejavu sans mono,liberation mono,noto mono,monospace',
            max(8, TILE_SIZE - 8), bold=True)
        self._sprite_cache: dict[str, pygame.Surface | None] = {}
        self._item_sprite_cache: dict[str, pygame.Surface | None] = {}
        self._env_sprite_cache: dict[str, pygame.Surface | None] = {}
        self._player_sprite: pygame.Surface | None = None

    def set_dungeon(self, dungeon_w: int, dungeon_h: int, game_w: int, game_h: int):
        """Compute tile size and centering offsets to fit the entire dungeon in the game panel."""
        ts = min(game_w // dungeon_w, game_h // dungeon_h)
        self._apply_tile_size(max(4, ts), dungeon_w, dungeon_h, game_w, game_h)

    def set_view_origin(self, x: int, y: int = 0):
        """Set the screen-space origin of the map viewport."""
        self.view_origin_x = int(x)
        self.view_origin_y = int(y)

    def set_close_up(self, player_x: int, player_y: int,
                     dungeon_w: int, dungeon_h: int,
                     game_w: int, game_h: int, tile_size: int = TILE_SIZE):
        """Set up a close-up view centered on the player with a fixed tile size."""
        self._apply_tile_size(tile_size, dungeon_w, dungeon_h, game_w, game_h,
                              center_x=player_x, center_y=player_y)

    def _apply_tile_size(self, ts: int, dungeon_w: int, dungeon_h: int,
                         game_w: int, game_h: int,
                         center_x: int | None = None, center_y: int | None = None):
        """Internal: set tile size and offsets. If center coords given, scroll to them."""
        old_ts = self.map_tile_size
        self.map_tile_size = ts
        self.vw = dungeon_w
        self.vh = dungeon_h

        if center_x is not None and center_y is not None:
            # Camera centered on player; offset so player is at center of game area
            self.map_offset_x = game_w  // 2 - center_x * ts - ts // 2
            self.map_offset_y = game_h // 2 - center_y * ts - ts // 2
        else:
            # Fit-all: center the whole map
            self.map_offset_x = (game_w  - dungeon_w * ts) // 2
            self.map_offset_y = (game_h  - dungeon_h * ts) // 2

        if ts != old_ts:
            font_size = max(8, ts - 2)
            self._sym_font = pygame.font.SysFont(
                'consolas,courier new,dejavu sans mono,liberation mono,noto mono,monospace',
                font_size, bold=True)
            self._sprite_cache.clear()
            self._item_sprite_cache.clear()
            self._env_sprite_cache.clear()
            self.__dict__.pop('_big_sprite_cache', None)
            self._player_sprite = None

    def world_to_screen(self, wx: int, wy: int) -> tuple[int, int]:
        """Convert world tile coords to screen pixel coords."""
        return (self.view_origin_x + wx * self.map_tile_size + self.map_offset_x,
                self.view_origin_y + wy * self.map_tile_size + self.map_offset_y)

    def _get_env_sprite(self, name: str, tint=None) -> 'pygame.Surface | None':
        """An environment picture (assets/tiles/env/<name>.png), fitted to the
        map tile. ``tint``: a colour laid over it, so a Clan Mark reuses a
        picture the game already has (honey turned to green slime, candles
        burning blue: data/fixtures.json, data/clan_marks.json)."""
        key = name if not tint else f"{name}#{tuple(int(c) for c in tint)}"
        if key in self._env_sprite_cache:
            return self._env_sprite_cache[key]
        if tint:
            base = self._get_env_sprite(name)
            surf = None
            if base is not None:
                surf = base.copy()
                surf.fill(tuple(int(c) for c in tint[:3]) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            self._env_sprite_cache[key] = surf
            return surf
        path = os.path.join(_ENV_SPRITE_DIR, f"{name}.png")
        if os.path.exists(path):
            raw  = pygame.image.load(path).convert_alpha()
            surf = fit_sprite(raw, self.map_tile_size, self.map_tile_size)
            self._env_sprite_cache[name] = surf
        else:
            self._env_sprite_cache[name] = None
        return self._env_sprite_cache[name]

    def _get_item_sprite(self, item_id: str) -> 'pygame.Surface | None':
        if item_id in self._item_sprite_cache:
            return self._item_sprite_cache[item_id]
        path = _resolve_item_sprite_path(item_id)
        if path:
            raw  = pygame.image.load(path).convert_alpha()
            surf = fit_sprite(raw, self.map_tile_size, self.map_tile_size)
            self._item_sprite_cache[item_id] = surf
        else:
            self._item_sprite_cache[item_id] = None
        return self._item_sprite_cache[item_id]

    def _get_sprite(self, mid: str) -> 'pygame.Surface | None':
        if mid in self._sprite_cache:
            return self._sprite_cache[mid]
        # Every creature has its own painted art (v3.1.0; a test holds it).
        # The old borrow-a-same-symbol-sprite fallback is gone: it would
        # silently show a different creature if a file were renamed.
        path = os.path.join(_SPRITE_DIR, f"{mid}.png")
        if os.path.exists(path):
            raw  = pygame.image.load(path).convert_alpha()
            surf = fit_sprite(raw, self.map_tile_size, self.map_tile_size)
            self._sprite_cache[mid] = surf
        else:
            self._sprite_cache[mid] = None
        return self._sprite_cache[mid]

    def _get_big_sprite(self, mid: str, w: int, h: int) -> 'pygame.Surface | None':
        """A multi-tile monster's sprite, scaled from the source file (not
        from the already tile-sized copy, which doubled the blur)."""
        key = (mid, w, h)
        cache = self.__dict__.setdefault('_big_sprite_cache', {})
        if key not in cache:
            path = os.path.join(_SPRITE_DIR, f"{mid}.png")
            cache[key] = (fit_sprite(pygame.image.load(path).convert_alpha(), w, h)
                          if path and os.path.exists(path) else None)
        return cache[key]

    # Pre-built overlay surfaces for explored-tile dimming, keyed by tile size
    _dim_overlay_cache: dict[int, pygame.Surface] = {}

    def _get_dim_overlay(self, T: int) -> pygame.Surface:
        if T not in self._dim_overlay_cache:
            # One per tile size in use: every window size made a new one.
            if len(self._dim_overlay_cache) >= 4:
                self._dim_overlay_cache.clear()
            ov = pygame.Surface((T, T), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 155))   # ~60% dark overlay
            self._dim_overlay_cache[T] = ov
        return self._dim_overlay_cache[T]

    def _onscreen_tile_range(self, w: int, h: int) -> tuple[int, int, int, int]:
        """(tx0, ty0, tx1, ty1), end exclusive: the map tiles any part of
        which falls inside the screen's clip area."""
        T = max(1, self.map_tile_size)
        clip = self.screen.get_clip()
        ox = self.view_origin_x + self.map_offset_x
        oy = self.view_origin_y + self.map_offset_y
        tx0 = max(0, (clip.left - ox) // T)
        ty0 = max(0, (clip.top - oy) // T)
        tx1 = min(w, -(-(clip.right - ox) // T))
        ty1 = min(h, -(-(clip.bottom - oy) // T))
        return tx0, ty0, max(tx0, tx1), max(ty0, ty1)

    def _draw_fog(self, tx0: int, tx1: int, ty: int) -> None:
        """Never-seen tiles tx0 to tx1 (end exclusive) of one row, as one
        rect: a rect a tile was over a third of a frame at 2560 (3.6.0)."""
        T = self.map_tile_size
        sx, sy = self.world_to_screen(tx0, ty)
        pygame.draw.rect(self.screen, _UNEXPLORED, (sx, sy, (tx1 - tx0) * T, T))

    # cam_x / cam_y kept for signature compat but ignored (always 0,0)
    def draw_dungeon(self, dungeon, visible: set, cam_x: int = 0, cam_y: int = 0):
        T   = self.map_tile_size
        dim = self._get_dim_overlay(T)
        # Everything in sight is explored, drawn or not (this used to happen
        # only for tiles the loop below reached).
        w, h = dungeon.width, dungeon.height
        dungeon.explored.update(p for p in visible
                                if 0 <= p[0] < w and 0 <= p[1] < h)
        # Only the tiles that land on the screen are drawn: at a close zoom
        # most of the 4,000 are off it (UI-19).
        tx0, ty0, tx1, ty1 = self._onscreen_tile_range(w, h)
        explored = dungeon.explored
        for ty in range(ty0, ty1):
            fog_from = None     # where the run of never-seen tiles began
            for tx in range(tx0, tx1):
                seen = (tx, ty) in visible
                if not seen and (tx, ty) not in explored:
                    if fog_from is None:
                        fog_from = tx
                    continue
                if fog_from is not None:
                    self._draw_fog(fog_from, tx, ty)
                    fog_from = None
                sx, sy = self.world_to_screen(tx, ty)
                tile   = dungeon.tiles[ty][tx]

                if seen:
                    sprite_name = _tile_sprite_name(dungeon, tx, ty, tile)
                    sprite = self._get_env_sprite(sprite_name) if sprite_name else None
                    if sprite:
                        self.screen.blit(sprite, (sx, sy))
                    else:
                        color = _VISIBLE.get(tile, _VISIBLE[FLOOR])
                        pygame.draw.rect(self.screen, color, (sx, sy, T, T))
                        # Lava glow: pulse red channel with a sine wave
                        if tile == LAVA:
                            ticks = pygame.time.get_ticks()
                            pulse = int(20 * math.sin(ticks / 400.0))
                            glow_r = max(0, min(255, color[0] + pulse))
                            glow_surf = pygame.Surface((T, T), pygame.SRCALPHA)
                            glow_surf.fill((glow_r, color[1], color[2], 80))
                            self.screen.blit(glow_surf, (sx, sy))
                        # Water shimmer: vary blue channel per tile position and time
                        elif tile == WATER:
                            ticks = pygame.time.get_ticks()
                            phase = (tx + ty + ticks // 500) % 3
                            shimmer_b = color[2] + (0, 20, 40)[phase]
                            shimmer_b = max(0, min(255, shimmer_b))
                            shimmer_surf = pygame.Surface((T, T), pygame.SRCALPHA)
                            shimmer_surf.fill((color[0], color[1], shimmer_b, 60))
                            self.screen.blit(shimmer_surf, (sx, sy))

                else:
                    sprite_name = _tile_sprite_name(dungeon, tx, ty, tile)
                    sprite = self._get_env_sprite(sprite_name) if sprite_name else None
                    if sprite:
                        self.screen.blit(sprite, (sx, sy))
                        self.screen.blit(dim, (sx, sy))
                    else:
                        color = _EXPLORED.get(tile, _EXPLORED[FLOOR])
                        pygame.draw.rect(self.screen, color, (sx, sy, T, T))

            if fog_from is not None:
                self._draw_fog(fog_from, tx1, ty)

        # Stone bridges over water (the Black Knight's): floor tiles drawn
        # as a bridge deck, along the way the corridor runs.
        for (bx, by), axis in (getattr(dungeon, 'bridge_tiles', None) or {}).items():
            if (bx, by) not in visible and (bx, by) not in dungeon.explored:
                continue
            sprite = self._get_env_sprite('bridge_v' if axis == 'v' else 'bridge_h')
            if sprite:
                sx, sy = self.world_to_screen(bx, by)
                self.screen.blit(sprite, (sx, sy))
                if (bx, by) not in visible:
                    self.screen.blit(dim, (sx, sy))

        self._draw_fixtures(dungeon, visible, dim)
        self._draw_marks(dungeon, visible)

        # Draw revealed traps with per-type sprites
        for (tx, ty), trap in getattr(dungeon, 'traps', {}).items():
            if trap.get('revealed') and (tx, ty) in visible:
                sx, sy = self.world_to_screen(tx, ty)
                trap_type = trap.get('type', '')
                rewired = trap.get('safe_for_player', False)
                # A clan's trap names the picture it reuses (data/clan_marks.json
                # 'art', with a 'tint' laid over it).
                _art = trap.get('art') or f'trap_{trap_type}'
                _tint = trap.get('tint')
                sprite_key = f'{_art}_rewired' if rewired else _art
                sprite = (self._get_env_sprite(sprite_key, _tint) if (_tint and not rewired)
                          else self._get_env_sprite(sprite_key))
                if not sprite and rewired:
                    # No picture of its own: the trap's ordinary picture in a
                    # cyan frame (it used to fall to a bare "^").
                    sprite = (self._get_env_sprite(_art, _tint) if _tint
                              else self._get_env_sprite(_art))
                    if sprite:
                        self.screen.blit(sprite, (sx, sy))
                        pygame.draw.rect(self.screen, (80, 230, 255), (sx, sy, T, T), max(1, T // 16))
                        continue
                if sprite:
                    self.screen.blit(sprite, (sx, sy))
                else:
                    # Fallback: rewired traps render cyan ^, normal traps use per-type color.
                    trap_color = (80, 230, 255) if rewired else trap.get('color', (255, 200, 0))
                    label = self._sym_font.render('^', True, trap_color)
                    lw, lh = label.get_size()
                    self.screen.blit(label, (sx + (T - lw) // 2, sy + (T - lh) // 2))

        # Draw dug pits (dark brown hollow square)
        _PIT_COLOR = (80, 50, 20)
        for (px, py) in getattr(dungeon, 'pits', set()):
            if (px, py) in visible:
                sx, sy = self.world_to_screen(px, py)
                pad = max(2, T // 6)
                pygame.draw.rect(self.screen, _PIT_COLOR,
                                 (sx + pad, sy + pad, T - pad * 2, T - pad * 2), 2)

    def _draw_marks(self, dungeon, visible) -> None:
        """Marks drawn in code (slice 6): fresh cracks where Asterion walked
        through a wall, and Ariadne's red thread along the way through the
        Labyrinth."""
        T = self.map_tile_size
        for (cx, cy), _left in (getattr(dungeon, 'wall_cracks', None) or {}).items():
            if (cx, cy) not in visible:
                continue
            sx, sy = self.world_to_screen(cx, cy)
            w = max(1, T // 16)
            col = (35, 25, 20)
            pts = [(sx + T * 0.2, sy + T * 0.1), (sx + T * 0.45, sy + T * 0.4),
                   (sx + T * 0.35, sy + T * 0.6), (sx + T * 0.6, sy + T * 0.9)]
            pygame.draw.lines(self.screen, col, False, pts, w)
            pygame.draw.line(self.screen, col, (sx + T * 0.45, sy + T * 0.4),
                             (sx + T * 0.75, sy + T * 0.3), w)
            dust = pygame.Surface((T, T), pygame.SRCALPHA)
            dust.fill((200, 190, 170, 50))
            self.screen.blit(dust, (sx, sy))
        route = getattr(dungeon, 'thread_route', None)
        if route:
            seen = dungeon.explored
            pts = []
            for (rx, ry) in route:
                if (rx, ry) not in seen:
                    if len(pts) > 1:
                        pygame.draw.lines(self.screen, (190, 30, 30), False, pts, max(1, T // 12))
                    pts = []
                    continue
                sx, sy = self.world_to_screen(rx, ry)
                pts.append((sx + T // 2, sy + T // 2))
            if len(pts) > 1:
                pygame.draw.lines(self.screen, (190, 30, 30), False, pts, max(1, T // 12))

    def _draw_fixtures(self, dungeon, visible, dim) -> None:
        """Fixtures (src/decor.py): floor decals first, then what stands or
        hangs. Seen ones in full, remembered ones dimmed like the tiles. A
        blocking fixture with no picture yet is drawn as a plain block, so a
        statue is never invisible; a decal with no picture is not drawn."""
        fixtures = getattr(dungeon, 'fixtures', None)
        if not fixtures:
            return
        import decor
        T = self.map_tile_size
        explored = dungeon.explored
        spent = getattr(dungeon, 'fixture_state', None) or {}
        sealed = dungeon.__dict__.get('sealed_vents') or ()
        tx0, ty0, tx1, ty1 = self._onscreen_tile_range(dungeon.width, dungeon.height)
        order = sorted(fixtures.items(),
                       key=lambda kv: 0 if decor.fixture_def(kv[1]).get('layer') == 'floor' else 1)
        for (fx, fy), fid in order:
            if not (tx0 <= fx < tx1 and ty0 <= fy < ty1):
                continue
            seen = (fx, fy) in visible
            if not seen and (fx, fy) not in explored:
                continue
            sx, sy = self.world_to_screen(fx, fy)
            state = spent.get((fx, fy))
            sprite = None
            if state == 'fire':
                # A fire vent on its beat (hazards.py): its jet of fire.
                sprite = self._get_env_sprite(f'fixtures/{fid}_active')
            elif (fx, fy) in sealed:
                # A vent the prayer shut: the crack stopped, and no smoke.
                sprite = self._get_env_sprite(f'fixtures/{fid}_sealed')
            if sprite is None:
                # A fixture may name the picture it reuses ('art') and a colour
                # laid over it ('tint'): the Clan Marks (data/fixtures.json).
                _fd = decor.fixture_def(fid)
                _pic = _fd.get('art') or f'fixtures/{fid}'
                sprite = (self._get_env_sprite(_pic, _fd['tint']) if _fd.get('tint')
                          else self._get_env_sprite(_pic))
            if sprite is None:
                defn = decor.fixture_def(fid)
                if not defn.get('blocks'):
                    continue
                pad = max(1, T // 6)
                pygame.draw.rect(self.screen, tuple(defn.get('color', (110, 110, 110))),
                                 (sx + pad, sy + pad, T - pad * 2, T - pad * 2),
                                 border_radius=max(1, T // 8))
            else:
                self.screen.blit(sprite, (sx, sy))
            if state in ('glow', 'fire') and seen:
                # The turn before it breathes, a vent glows white-hot.
                glow = pygame.Surface((T, T), pygame.SRCALPHA)
                glow.fill((255, 200, 120, 90) if state == 'glow' else (255, 120, 40, 120))
                self.screen.blit(glow, (sx, sy))
            if state == 'spent' and (fx, fy) not in sealed:
                # (A shut vent's own picture says so; dimmed, it was a black square.)
                self.screen.blit(dim, (sx, sy))
            if not seen:
                self.screen.blit(dim, (sx, sy))

    def draw_player(self, player, cam_x: int = 0, cam_y: int = 0,
                    sprite_name: str = 'player'):
        T      = self.map_tile_size
        sx, sy = self.world_to_screen(player.x, player.y)
        sprite = self._get_env_sprite(sprite_name) or self._get_env_sprite('player')
        if sprite:
            self.screen.blit(sprite, (sx, sy))
        else:
            pad = max(1, T // 8)
            pygame.draw.rect(self.screen, _PLAYER,
                             (sx + pad, sy + pad, T - pad * 2, T - pad * 2))

    def draw_entity(self, x: int, y: int, color: tuple,
                    cam_x: int = 0, cam_y: int = 0, visible=None, mid: str = '',
                    tint: tuple = None,
                    footprint: tuple = (1, 1),
                    symbol: str = ''):
        """Draw a monster or dim dot. Pass visible=None to always draw.

        For multi-tile monsters (`footprint != (1, 1)`), the sprite is
        scaled to cover the full footprint (W×TILE_SIZE × H×TILE_SIZE)
        and visibility is "any tile in FOV" — if any occupied tile is
        in `visible`, the whole monster renders. Anchor is NW.

        tint: optional (R,G,B,A) overlay applied via BLEND_RGBA_MULT."""
        fw, fh = footprint
        # Visibility: any occupied tile in FOV is enough to render the
        # whole monster (Cogmind's rule — partial-FOV becomes "show all
        # if any part is seen").
        if visible is not None:
            any_visible = False
            for dy in range(fh):
                for dx in range(fw):
                    if (x + dx, y + dy) in visible:
                        any_visible = True
                        break
                if any_visible:
                    break
            if not any_visible:
                return
        T = self.map_tile_size
        sx, sy = self.world_to_screen(x, y)
        if mid:
            sprite = self._get_sprite(mid)
            if sprite:
                # Scale to footprint if multi-tile. smoothscale gives a
                # coherent look without per-monster art changes.
                if fw != 1 or fh != 1:
                    target_w = fw * T
                    target_h = fh * T
                    if sprite.get_size() != (target_w, target_h):
                        sprite = self._get_big_sprite(mid, target_w, target_h) or sprite
                if tint:
                    sprite = sprite.copy()
                    overlay = pygame.Surface(sprite.get_size(), pygame.SRCALPHA)
                    overlay.fill(tint)
                    sprite.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                self.screen.blit(sprite, (sx, sy))
                return
        # Fallback: filled rect covering the footprint. Overlay the monster's
        # glyph (symbol) on top so the player can tell what the colored box
        # is — otherwise a sprite-less Vine Horror is indistinguishable from
        # a dark-green blob. Mirrors the item-fallback behavior at draw_item.
        # Added 2026-10-03 after the "seedling" (= sprite-less Vine Horror)
        # playtest hit.
        full_w = fw * T
        full_h = fh * T
        pad = max(1, T // 7)
        pygame.draw.rect(self.screen, color,
                         (sx + pad, sy + pad,
                          full_w - pad * 2, full_h - pad * 2))
        if symbol:
            # Pick a contrasting glyph color: dark glyph on light rects, light
            # glyph on dark rects. Luminance approximation (BT.601 weights).
            r, g, b = color[0], color[1], color[2]
            lum = (r * 0.299 + g * 0.587 + b * 0.114)
            glyph_color = (0, 0, 0) if lum > 140 else (240, 240, 240)
            surf = self._sym_font.render(symbol, True, glyph_color)
            # Scale glyph to roughly 70% of the footprint height.
            sw, sh = surf.get_size()
            target_h = max(8, int(min(full_w, full_h) * 0.7))
            if sh != target_h and sh > 0:
                scale = target_h / sh
                target_w = max(1, int(sw * scale))
                surf = pygame.transform.smoothscale(surf, (target_w, target_h))
            gx = sx + (full_w - surf.get_width()) // 2
            gy = sy + (full_h - surf.get_height()) // 2
            self.screen.blit(surf, (gx, gy))

    def draw_state_mark(self, x: int, y: int, mark: str, cam_x: int = 0, cam_y: int = 0):
        """A small letter in a creature's top-right corner: 'z' asleep."""
        T = self.map_tile_size
        if T < 12:
            return
        sx, sy = self.world_to_screen(x, y)
        key = ('state_mark', mark, T)
        cache = self.__dict__.setdefault('_state_mark_cache', {})
        surf = cache.get(key)
        if surf is None:
            size = max(8, T // 3)
            font = pygame.font.Font(None, size + 4)
            glyph = font.render(mark, True, (200, 225, 255))
            shadow = font.render(mark, True, (10, 10, 30))
            surf = pygame.Surface((glyph.get_width() + 2, glyph.get_height() + 2), pygame.SRCALPHA)
            surf.blit(shadow, (1, 1))
            surf.blit(glyph, (0, 0))
            cache[key] = surf
        self.screen.blit(surf, (sx + T - surf.get_width(), sy - 1))

    def draw_disguise(self, x: int, y: int, item_id: str = None, visible: set = None,
                      tile: str = None, explored: set = None):
        """A mimic still in disguise, drawn as the item it poses as (a chest,
        a hoard) or the map feature (the Hellmouth's down stair): exactly the
        picture the real thing has. A map feature is remembered like the real
        one, dimmed on an explored tile out of sight, or looking away would
        tell the false stair from the true one (bug bash 5 INT-10)."""
        remembered = False
        if visible is not None and (x, y) not in visible:
            if not (tile and explored is not None and (x, y) in explored):
                return
            remembered = True
        sprite = self._get_env_sprite(tile) if tile else self._get_item_sprite(item_id)
        if sprite:
            pos = self.world_to_screen(x, y)
            self.screen.blit(sprite, pos)
            if remembered:
                self.screen.blit(self._get_dim_overlay(self.map_tile_size), pos)

    def draw_shimmer(self, x: int, y: int, color: tuple, turn: int = 0,
                     visible: set = None):
        """The faint shimmer of something unseen the hero has felt on a tile:
        a soft pale ring that breathes a little from turn to turn."""
        if visible is not None and (x, y) not in visible:
            return
        T = self.map_tile_size
        sx, sy = self.world_to_screen(x, y)
        alpha = 40 + 25 * (abs((turn % 8) - 4) / 4.0)
        surf = pygame.Surface((T, T), pygame.SRCALPHA)
        pygame.draw.ellipse(surf, (*color, int(alpha)),
                            (T // 6, T // 10, T - T // 3, T - T // 5), max(1, T // 12))
        self.screen.blit(surf, (sx, sy))

    def draw_item_remembered(self, item, cam_x: int = 0, cam_y: int = 0):
        """An item the hero knows of but cannot see now (the Fern-Flower's
        treasure sight): its own picture, dimmed."""
        item_id = getattr(item, 'id', None)
        sprite = self._get_item_sprite(item_id) if item_id else None
        if sprite is None:
            return
        sx, sy = self.world_to_screen(item.x, item.y)
        dim = sprite.copy()
        dim.set_alpha(140)
        self.screen.blit(dim, (sx, sy))

    def draw_item(self, item, cam_x: int = 0, cam_y: int = 0, visible: set = None):
        """Draw an item sprite (or glyph fallback) only when visible."""
        if visible is not None and (item.x, item.y) not in visible:
            return
        T = self.map_tile_size
        sx, sy = self.world_to_screen(item.x, item.y)

        # An item is drawn as what it is, identified or not: a player who has
        # seen enough of them learns to know a thing by sight.
        item_id = getattr(item, 'id', None)
        # A trader is a person: drawn with his own painted figure from the
        # creature art (data/traders.json 'sprite', with a stand-in until a
        # new one is painted).
        person = getattr(item, 'sprite_id', None) if getattr(item, 'item_class', '') == 'merchant' else None
        if person:
            sprite = (self._get_sprite(person)
                      or self._get_sprite(getattr(item, 'sprite_fallback', '') or 'merchant_npc'))
            if sprite:
                self.screen.blit(sprite, (sx, sy))
                return
        if item_id:
            sprite = self._get_item_sprite(item_id)
            if sprite:
                self.screen.blit(sprite, (sx, sy))
                return

        # Fallback: glyph rendering (containers get a box outline first)
        from items import Container
        if isinstance(item, Container):
            pad = max(1, T // 10)
            pygame.draw.rect(self.screen, (30, 20, 10),
                             (sx + pad, sy + pad, T - pad * 2, T - pad * 2),
                             border_radius=2)
            pygame.draw.rect(self.screen, item.color,
                             (sx + pad, sy + pad, T - pad * 2, T - pad * 2),
                             1, border_radius=2)

        surf = self._sym_font.render(item.symbol, True, item.color)
        ox   = (T - surf.get_width())  // 2
        oy   = (T - surf.get_height()) // 2
        self.screen.blit(surf, (sx + ox, sy + oy))

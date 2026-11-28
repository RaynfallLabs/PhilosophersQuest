"""Dark rooms, pure: what the dark hides (data/lights.json 'dark').

A dark room (``dungeon.dark_rooms``, by its centre; dungeon._assign_dark_rooms
from floor 5) hides its own floor from every eye. 2026-11-27 play-test: the
dark only closed in once the hero stood inside, so a dark room was seen
whole from its corridor; and neither dark vision nor a light did anything
in it. Now:

* A dark room's floor (its inner tiles; the wall ring and its doors are
  not dark) is seen only within the hero's REACH IN THE DARK, wherever he
  stands: in the room, at its door or down the corridor.
* The reach is ``reach`` (1, the tiles beside him) + a step for every
  ``per_step`` points of Perception over 10 + the brightest light he has
  (lights.light_bonus: a torch 2, a lantern 3 or 4, the Light spell 3). A
  light makes a pool of light about him; it does not light the room.
* A hero with a sense that sees in the dark (``senses``: dark vision, true
  sight; the Hand of Glory's passive_dark_vision) is not limited at all.
* Standing in a dark room he sees out of it as ever: the dark hides what is
  IN it, not the lit corridor beyond its door.

Tiles the other senses add through walls (a mantle's hearing, the ravens)
are not eyes and are not touched: the Game applies this to its eyes' view
only (Game._refresh_fov).
"""
from __future__ import annotations

from typing import Iterable


_RULES: dict | None = None


def rules() -> dict:
    """data/lights.json's 'dark' section (read once)."""
    global _RULES
    if _RULES is None:
        import lights
        _RULES = dict(lights.rules().get('dark') or {})
    return _RULES


def dark_tiles(dungeon) -> frozenset:
    """Every dark floor tile of ``dungeon``: the inner tiles of each room
    whose centre is in ``dungeon.dark_rooms``. Kept on the dungeon until its
    dark rooms or its rooms change."""
    centres = frozenset(getattr(dungeon, 'dark_rooms', None) or ())
    rooms = list(getattr(dungeon, 'rooms', None) or ())
    if not centres:
        return frozenset()
    key = (centres, len(rooms), id(getattr(dungeon, 'rooms', None)))
    kept = getattr(dungeon, '_dark_tiles_kept', None)
    if kept is not None and kept[0] == key:
        return kept[1]
    tiles = set()
    for room in rooms:
        if room.center in centres:
            tiles.update(room.inner_tiles())
    out = frozenset(tiles)
    try:
        dungeon._dark_tiles_kept = (key, out)
    except AttributeError:
        pass
    return out


def sees_in_dark(player) -> bool:
    """A sense that the dark does not stop: dark vision or true sight (the
    statuses named in the data), or a worn Hand of Glory."""
    has = getattr(player, 'has_effect', None)
    if callable(has):
        for eff in rules().get('senses') or ('dark_vision', 'truesight'):
            if has(eff):
                return True
    for acc in getattr(player, 'equipped_accessories', None) or ():
        if getattr(acc, 'passive_dark_vision', False):
            return True
    return False


def reach(player, light: int = 0) -> int:
    """How far the hero sees into the dark: the tiles beside him, a step for
    every ``per_step`` of Perception over 10, and ``light`` (his brightest
    light's sight: lights.light_bonus)."""
    r = rules()
    base = int(r.get('reach', 1))
    step = max(1, int(r.get('per_step', 5)))
    per = int(getattr(player, 'PER', 10) or 10)
    return base + max(0, (per - 10) // step) + max(0, int(light or 0))


def hide(visible: Iterable, dark: frozenset, px: int, py: int, r: int) -> set:
    """``visible`` less every dark tile farther than ``r`` (a square, as the
    dark has always been measured) from the hero at (px, py)."""
    if not dark:
        return set(visible)
    return {(x, y) for x, y in visible
            if (x, y) not in dark or (abs(x - px) <= r and abs(y - py) <= r)}

"""The spell menu's order and keys, pure (data/spell_groups.json).

2026-11-27 play-test: M listed every known spell in the order learned, eight
to a page, and its letters stopped at z. Now:

* Spells stand in groups by what they do (Attack, Hinder, Protect and Heal,
  Find and Know, Move), and within a group by family (the order of
  ``LEARNABLE_SPELLS``), then tier, then name.
* Each spell keeps ONE letter for the whole run, a-z then A-Z (52), given in
  the order the spells were learned. Old saves had a-z by that same order, so
  a spell keeps the letter it always had. A spell past the 52nd has none (the
  cursor still reaches it).
* The menu opens on the spell last cast (``Player.last_spell_cast``).
"""
from __future__ import annotations

import json
import string

from paths import data_path

LETTERS = string.ascii_lowercase + string.ascii_uppercase

_DATA: dict | None = None


def data() -> dict:
    global _DATA
    if _DATA is None:
        with open(data_path('data', 'spell_groups.json'), encoding='utf-8') as f:
            _DATA = json.load(f)
    return _DATA


def groups() -> list[str]:
    return list(data().get('groups') or [])


def group_of(spell_id: str, spell: dict | None = None) -> str:
    """The group a spell stands in: its own entry, else its family's, else
    the last group (a family nobody mapped still shows, at the end)."""
    d = data()
    own = (d.get('spells') or {}).get(spell_id)
    if own:
        return own
    if spell is None:
        from spells import LEARNABLE_SPELLS
        spell = LEARNABLE_SPELLS.get(spell_id, {})
    fam = (spell or {}).get('spell_family')
    g = (d.get('families') or {}).get(fam)
    return g or (groups()[-1] if groups() else '')


def ordered(spell_ids) -> list[str]:
    """``spell_ids`` in menu order: group, family, tier, name."""
    from spells import LEARNABLE_SPELLS
    gorder = {g: i for i, g in enumerate(groups())}
    fam_order: dict = {}
    for s in LEARNABLE_SPELLS.values():
        fam_order.setdefault(s.get('spell_family'), len(fam_order))

    def key(sid):
        s = LEARNABLE_SPELLS.get(sid, {})
        return (gorder.get(group_of(sid, s), len(gorder)),
                fam_order.get(s.get('spell_family'), len(fam_order)),
                int(s.get('quiz_tier', 1) or 1),
                str(s.get('name', sid)))
    return sorted(spell_ids, key=key)


def sync_letters(player) -> dict:
    """Give every known spell without a letter the next free one, in the
    order learned; a letter once given is kept for the run (even if the
    spell is lost and learned again). Returns ``player.spell_letters``."""
    letters = getattr(player, 'spell_letters', None)
    if not isinstance(letters, dict):
        letters = {}
    used = set(letters.values())
    free = [c for c in LETTERS if c not in used]
    for sid in (getattr(player, 'known_spells', None) or {}):
        if sid not in letters and free:
            letters[sid] = free.pop(0)
    player.spell_letters = letters
    return letters


def letter_for_key(key: int, shift: bool) -> str | None:
    """The letter a key press names: a-z, or A-Z with Shift (pygame key
    codes for a-z are the lowercase ASCII codes)."""
    if ord('a') <= key <= ord('z'):
        c = chr(key)
        return c.upper() if shift else c
    return None

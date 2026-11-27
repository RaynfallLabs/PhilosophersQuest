"""Ring and amulet kinds (bug bash 3.3.2, armour plan section 8).

data/ring_kinds.json. A common ring or amulet is one KIND (Protection,
Spell Turning, Regeneration, Invisibility, Sustenance, Wizardry; amulets of
Life Saving, Wisdom, Intellect, Constitution) at an enchantment level 1-10
rolled when it is found, on the same bells as armour (gear.roll_level):
tier = ceil(level / 2) is its quiz tier and its ladder's step, so a ring
found deep is a stronger ring. Odd levels are a tier's plain form ("Ring
of Protection II"), even levels its stronger half ("Ring of Protection
II+"), as for the minor-slot enchantments (enchantments.level_value,
tier_mark); a blessed ring works a level higher, a cursed one a level lower.
No ring or amulet gives AC.

The level is fixed when the ring is made (LORE NOT FLOOR); `relevel` is
what an Enchant Ring scroll or a save repair calls. The hooks read what
the worn rings do: Protection and Spell Turning through guards.guard_keep,
the rest from their own systems (regeneration tick, hunger, spell cost,
life saving, the worn stats).
"""
from __future__ import annotations

import json
from functools import lru_cache

import enchantments as _ench

ROMAN = _ench.ROMAN


@lru_cache(maxsize=1)
def data() -> dict:
    from paths import data_path
    with open(data_path('data', 'ring_kinds.json'), encoding='utf-8') as f:
        return json.load(f)


def kinds() -> dict:
    return data()['kinds']


def get(kind: str) -> dict | None:
    return kinds().get(kind or '')


def kind_of(item) -> dict | None:
    return get(getattr(item, 'kind', '') or '')


def value(kind: dict, level: int) -> float:
    """The kind's ladder at level 1-10 (each tier's plain and plus forms)."""
    v = _ench.level_value(kind, level)
    return float(round(v)) if kind.get('whole') else v


def first_level(kind: dict) -> int:
    """The lowest level the kind is made at (its first tier's plain form)."""
    return 2 * int(kind.get('from_tier', 1) or 1) - 1


# ---------------------------------------------------- Regeneration's price
# Mending is hungry work (2026-11-27). Each share of health the Ring of
# Regeneration mends runs the hunger clock on by the turns rest would take to
# mend it (the kind's 'hunger_turns_per_bar'), so the ring mends sooner than
# rest, never on less food. Game._tick_sp turns the owed clock into points of
# stamina through the same pace as all hunger (Sustained, a Ring of
# Sustenance), and on an empty belly the ring cannot mend.

_PACE_WORDS = {1.5: 'half again', 2.0: 'about twice', 2.5: 'about two and a half times',
               3.0: 'about three times', 3.5: 'about three and a half times',
               4.0: 'about four times', 4.5: 'about four and a half times',
               5.0: 'about five times'}


def hunger_pace(kind: dict, v: float) -> float:
    """How many times as fast hunger comes while a ring of this kind mends
    at share `v` a tick (1.0 for a kind with no price)."""
    tpb = float(kind.get('hunger_turns_per_bar', 0) or 0)
    if tpb <= 0 or v <= 0:
        return 1.0
    from status_effects import REGEN_PERIOD
    return 1.0 + v * tpb / REGEN_PERIOD


def _pace_words(pace: float) -> str:
    half = max(1.5, min(5.0, round(pace * 2) / 2))
    return _PACE_WORDS.get(half, f"about {half:g} times")


def regen_mend(player, base_share: float) -> tuple:
    """(share of max health this regeneration tick mends, the share of it the
    Ring of Regeneration charges food for). Without the ring: the status's
    own `base_share`, free. With it: its ladder's share, or nothing at all on
    an empty belly unless something else worn lends the mending (the Crown of
    Brahma), whose own share stays free."""
    ring, v = best(player, 'regeneration')
    if ring is None or v <= 0:
        return base_share, 0.0
    other = _other_regen(player)
    if float(getattr(player, 'sp', 1) or 0) <= 0:
        return (base_share if other else 0.0), 0.0
    share = max(base_share, v)
    return share, max(0.0, share - (base_share if other else 0.0))


def _other_regen(player) -> bool:
    """Does something worn other than a Ring of Regeneration lend the
    mending (a second ring of the kind is the same price, not a free one)?
    The same places Player._still_granted looks."""
    worn = [getattr(player, a, None) for a in
            ('shield', 'amulet_slot', 'belt_slot')]
    worn.extend(getattr(player, 'armor_slots', None) or ())
    worn.extend(getattr(player, 'accessory_slots', None) or ())
    try:
        from chain_equip import grants_chain_status
    except ImportError:
        def grants_chain_status(_p, it, st):
            return st in (getattr(it, '_chain_statuses', None) or ())
    from items import worn_statuses
    for it in worn:
        if it is None or getattr(it, 'kind', '') == 'regeneration':
            continue
        if getattr(it, 'on_equip_status', '') == 'regenerating':
            return True
        try:
            if grants_chain_status(player, it, 'regenerating'):
                return True
        except Exception:
            pass
        fx = getattr(it, 'effects', None) or {}
        if isinstance(fx, dict) and 'effect_chance' not in fx                 and 'regenerating' in worn_statuses(fx):
            return True
    for it in (getattr(player, 'weapon', None), getattr(player, 'ranged_weapon', None)):
        if it is not None and (getattr(it, 'on_equip_status', '') == 'regenerating'
                               or 'regenerating' in (getattr(it, '_chain_statuses', None) or ())):
            return True
    quirks = (getattr(player, 'quirk_progress', None) or {}).get('quirk_statuses') or ()
    return 'regenerating' in quirks


def owe_regen_hunger(player, mended: int, share: float, charged: float) -> None:
    """The ring mended `mended` health of a tick worth `share`, `charged` of
    which is its own: the hunger clock it owes for that (Game._tick_sp)."""
    if mended <= 0 or charged <= 0 or share <= 0:
        return
    kind = get('regeneration') or {}
    tpb = float(kind.get('hunger_turns_per_bar', 0) or 0)
    mx = max(1, int(getattr(player, 'max_hp', 1) or 1))
    if tpb > 0:
        owed = (mended / mx) * (charged / share) * tpb
        player._regen_hunger = float(getattr(player, '_regen_hunger', 0.0) or 0.0) + owed


def regen_hunger_due(player, interval: float) -> int:
    """Whole points of stamina the ring's mending owes at this hunger pace
    (`interval` turns a point, the one Game._tick_sp uses); the rest waits.
    Nothing is owed on an empty belly (the ring cannot mend there)."""
    owed = float(getattr(player, '_regen_hunger', 0.0) or 0.0)
    if owed <= 0:
        return 0
    if float(getattr(player, 'sp', 0) or 0) <= 0:
        player._regen_hunger = 0.0
        return 0
    n = int(owed // max(1.0, float(interval)))
    player._regen_hunger = owed - n * max(1.0, float(interval))
    return n


# ------------------------------------------------------------------ making

def display_name(item, kind: dict, level: int) -> str:
    """'Ring of Protection II' / 'Amulet of Wisdom IV+' (enchantments.tier_mark)."""
    noun = 'Amulet' if kind.get('slot') == 'amulet' else 'Ring'
    return f"{noun} of {kind['name']} {_ench.tier_mark(level)}"


def describe(kind: dict, level: int) -> str:
    v = value(kind, level)
    pct = f"{round(100 * v * float(kind.get('show', 1.0)))}%"
    text = str(kind.get('text', '')).format(
        pct=pct, n=int(v), stat=_ench.tier_of(level), pace=_pace_words(hunger_pace(kind, v)))
    return text[:1].upper() + text[1:] + '.'


def card_text(item, buc_known: bool = False) -> str:
    """A kind ring's line as this copy works (``special`` says its own
    level): once its blessing or curse is known, at the level ``_worn``
    reads (effective_level), so a cursed Amulet of Life Saving III no longer
    promises the 25% it does not give. A stat kind lends its tier whatever
    its blessing (level_fields), so its line stands."""
    sp = str(getattr(item, 'special', '') or '')
    kind = kind_of(item)
    level = int(getattr(item, 'ench_level', 0) or 0)
    if not kind or level <= 0 or not buc_known or kind.get('stat'):
        return sp
    lv = _ench.effective_level(item)
    if lv == level or sp != describe(kind, level):
        return sp
    return describe(kind, lv)


def level_fields(item, level: int) -> dict:
    """What a kind ring at `level` is: its level, tier, equip threshold,
    name, line, and effects (a stat kind's amount is its tier). Empty for a
    ring that is not a kind. Accessory.relevel writes them."""
    import gear
    kind = kind_of(item)
    if not kind:
        return {}
    level = max(first_level(kind), min(gear.MAX_LEVEL, int(level or 0)))
    t = gear.tier_for_level(level)
    fx = dict(getattr(item, 'effects', None) or {})
    if kind.get('stat'):
        fx['stat'] = kind['stat']
        fx['amount'] = t
    return {'ench_level': level, 'tier': t,
            'equip_threshold': gear.accessory_threshold(kind.get('slot', 'ring'), level),
            'name': display_name(item, kind, level), 'special': describe(kind, level),
            'effects': fx}


def relevel(item, level: int) -> None:
    """Set a kind ring's level and everything that follows from it (the
    item's own Accessory.relevel). The caller re-syncs worn stats
    (Player.sync_worn_stats) if it is worn."""
    if kind_of(item) and hasattr(item, 'relevel'):
        item.relevel(level)


def dress(item, floor: int, rng) -> None:
    """A kind ring found as loot on `floor`: its level by the armour bells
    (never plain: a ring is its power), at least the kind's first level."""
    import gear
    kind = kind_of(item)
    if not kind:
        return
    relevel(item, gear.roll_level(floor, rng, plain_ok=False))


# ------------------------------------------------------------------ hooks

def _worn(player):
    seen = set()
    for it in list(getattr(player, 'equipped_accessories', None) or ()):
        if it is None or id(it) in seen:
            continue
        seen.add(id(it))
        kind = kind_of(it)
        if kind and int(getattr(it, 'ench_level', 0) or 0) > 0:
            yield it, kind, _ench.effective_level(it)


def best(player, kind_id: str) -> tuple:
    """(the strongest worn ring of a kind, its value) or (None, 0.0)."""
    top, top_v = None, 0.0
    for it, kind, lv in _worn(player):
        if it.kind == kind_id:
            v = value(kind, lv)
            if top is None or v > top_v:
                top, top_v = it, v
    return top, top_v


def guard_parts(player):
    """[(family, rider, damage, ring)] for worn guard kinds (guards.guard_keep):
    Protection shrugs off riders, Spell Turning takes damage off. Two rings
    of one kind do not add: the stronger counts (as for the worn stats)."""
    out = []
    for kind_id, kind in kinds().items():
        if kind.get('lane') != 'guard':
            continue
        it, v = best(player, kind_id)
        if it is None or v <= 0:
            continue
        rider = v if kind.get('guards') == 'rider' else 0.0
        dmg = v if kind.get('guards') == 'damage' else 0.0
        out.append((kind.get('family') or {}, rider, dmg, it))
    return out


def regen_share(player) -> float:
    """Share of max health a Ring of Regeneration mends each regeneration
    tick (status_effects.REGEN_PERIOD turns); 0 without one, and 0 on an
    empty belly (its price: regen_mend)."""
    if float(getattr(player, 'sp', 1) or 0) <= 0:
        return 0.0
    return best(player, 'regeneration')[1]


def hunger_interval(player, base: int) -> int:
    """Moves per point of stamina with a Ring of Sustenance on (hunger
    comes on its share more slowly); `base` without one. The ring works on
    the plain pace (floor_curve.HUNGER_EVERY); Sustained, already slower,
    keeps its own when that is slower still."""
    cut = best(player, 'sustenance')[1]
    if cut <= 0:
        return base
    from floor_curve import HUNGER_EVERY
    return max(base, int(round(HUNGER_EVERY / max(0.05, 1.0 - cut))))


def spell_cost(player, cost: int) -> int:
    """A spell's mana cost through a Ring of Wizardry (never under 1)."""
    cut = best(player, 'wizardry')[1]
    if cut <= 0 or cost <= 0:
        return cost
    return max(1, int(round(cost * (1.0 - cut))))


def life_saving_share(item) -> float:
    """Share of max health an Amulet of Life Saving leaves you with; 0 for
    anything else that saves a life (those leave you at 1)."""
    kind = kind_of(item)
    if not kind or getattr(item, 'kind', '') != 'life_saving':
        return 0.0
    return value(kind, _ench.effective_level(item))


# ----------------------------------------------------------- invisibility
# The ring's veil: invisible while you keep quiet, slipping when you strike
# (AD&D's ring breaks on an attack) and settling again after the ring's
# number of quiet turns (fewer on a deeper ring).

def veil_turns(player) -> int:
    """Quiet turns before a worn Ring of Invisibility veils you; 0 if none."""
    ring, v = None, 0.0
    for it, kind, lv in _worn(player):
        if it.kind == 'invisibility':
            n = value(kind, lv)
            if ring is None or n < v:
                ring, v = it, n
    return int(v) if ring is not None else 0


def tick(player) -> str:
    """Once a turn: settle the veil after enough quiet turns, or lift it
    if the ring came off. Returns a line for the log ('' for none).

    The turn the hero struck is not a quiet one (on_strike marks it): the
    ring's "settles again after N quiet turns" settled after N - 1. The
    first veil says "You fade from sight."; "again" is for a veil that
    slipped."""
    n = veil_turns(player)
    se = player.status_effects
    struck = player.__dict__.pop('_veil_struck', False)
    if n <= 0:
        player.__dict__.pop('_veil_slipped', None)
        if getattr(player, '_veil_on', False):
            player._veil_on = False
            if se.get('invisible') == -1 and not player._still_granted('invisible', None):
                del se['invisible']
        return ''
    if struck:
        return ''                    # the striking turn: not quiet
    if se.get('invisible'):
        return ''                    # veiled already (the ring, or a potion)
    player._veil_quiet = int(getattr(player, '_veil_quiet', 0) or 0) + 1
    if player._veil_quiet >= n:
        player._veil_on = True
        se['invisible'] = -1
        if player.__dict__.pop('_veil_slipped', False):
            return 'You fade from sight again.'
        return 'You fade from sight.'
    return ''


def on_strike(player) -> str:
    """The hero attacks: the ring's veil slips (a potion's does not). The
    turn of the strike does not count towards the veil settling again."""
    player._veil_quiet = 0
    player._veil_struck = True
    if not getattr(player, '_veil_on', False):
        return ''
    player._veil_on = False
    se = player.status_effects
    if se.get('invisible') == -1 and not player._still_granted('invisible', None):
        del se['invisible']
        player._veil_slipped = True
        return 'Your veil slips as you strike.'
    return ''

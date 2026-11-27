"""War-bands: groups that fight like a unit (Dungeon Alive slice 5, C1).

Brandon: monsters must "pose a real challenge and players need to pay
attention to lore, weaknesses, abilities". A floor used to be a random
sample: fourteen unrelated kinds, one to a room, none with a job. A band
makes camp in one room (data/war_bands.json):

* **A leader.** While he lives his followers hold their nerve, and when any
  one of the band spots the hero the whole band is roused.
* **Guards** keep beside him. **Shooters** keep their distance. **Casters**
  hang back. **Healers** finally have someone to mend.
* **Morale.** When the leader falls the band breaks its own way:
  - a 'rout' band (goblins, gnolls, bandits, a cult, a hunt): each follower
    tests his nerve (2026-11-22, ``leader_falls``: his kind's morale less the
    band's penalty), not fear for all; the biggest guard may take up the
    lead first. One that breaks runs its own way (morale.start_flight);
  - a necromancer's dead crumble;
  - devils turn on one another.
  When half the band is down, the rest may flee. A great blow on the leader
  (a long chain that staggers him: data ``great_blow``) can break their
  nerve before he falls.
* **Knowing pays.** A hero who knows the leader's family hears the band's
  make-up on arrival.

Only kinds the floor's own spawn pool allows are used, so a band is never
out of its depth (LORE, NOT FLOOR). Pure module: no pygame, no Game.
"""
from __future__ import annotations

import json
import random
import random_streams

_DATA: dict | None = None


def data() -> dict:
    global _DATA
    if _DATA is None:
        from paths import data_path
        with open(data_path('data', 'war_bands.json'), encoding='utf-8') as f:
            _DATA = json.load(f)
    return _DATA


ROLES = ('guard', 'shooter', 'caster', 'healer')


def pick_band(level: int, pool: dict, rng):
    """(band id, {'leader': kind, role: [kinds]}) for a band that can live on
    this floor, or None."""
    d = data()
    fits = []
    for bid, b in d['bands'].items():
        lo, hi = b['floors']
        if not lo <= level <= hi:
            continue
        leaders = [k for k in b['leader'] if k in pool]
        guards = [k for k in b.get('guard', ()) if k in pool]
        if leaders and guards:
            fits.append(bid)
    if not fits:
        return None
    bid = rng.choice(fits)
    b = d['bands'][bid]
    roster = {'leader': rng.choice([k for k in b['leader'] if k in pool])}
    for role in ROLES:
        kinds = [k for k in b.get(role, ()) if k in pool]
        lo, hi = (b.get('counts') or {}).get(role, [0, 0])
        n = rng.randint(int(lo), int(hi)) if kinds else 0
        roster[role] = [rng.choice(kinds) for _ in range(n)]
    # A small band has at most so many followers in all, whatever each role
    # rolled (the top floors' bands, sized for a new hero: 2026-11-16).
    most = b.get('most_followers')
    if most is not None:
        while sum(len(roster[r]) for r in ROLES) > int(most):
            role = rng.choice([r for r in ROLES if roster[r]])
            roster[role].pop(rng.randrange(len(roster[role])))
    return bid, roster


def _protected(m) -> bool:
    """A creature a band may never displace: a named foe, a seal demon, a
    mini-boss or legend, a person of an encounter, anything the run needs."""
    try:
        if m._is_named_foe():
            return True
    except Exception:
        pass
    return bool(getattr(m, 'is_seal_demon', False) or getattr(m, 'is_mini_boss', False)
                or 'legendary' in (getattr(m, 'tags', None) or ())
                or getattr(m, 'is_allied', False)
                or getattr(m, '_npc_encounter_tag', None)
                or getattr(m, '_flavor_encounter_tag', None)
                or getattr(m, '_is_unicorn', False) or getattr(m, '_is_abandoned_emberpup', False))


def _band_room(dungeon, rng, monsters=()):
    special = dungeon.__dict__.get('special_rooms') or {}
    first = dungeon.rooms[0] if dungeon.rooms else None

    def holds_protected(r):
        return any(_protected(m) and r.x <= m.x < r.x + r.width and r.y <= m.y < r.y + r.height
                   for m in monsters or ())

    # Never the down stair's room either (bug bash 3.5.1 C): a hero who
    # comes up from below would arrive in the camp, and every hero would
    # have to pass it to go on.
    from dungeon import STAIRS_DOWN

    def holds_down_stair(r):
        return any(dungeon.tiles[y][x] == STAIRS_DOWN
                   for y in range(max(0, r.y), min(dungeon.height, r.y + r.height))
                   for x in range(max(0, r.x), min(dungeon.width, r.x + r.width)))
    # Nor the floor's clan's seat (src/clan_marks.py): the clan lives there.
    import clan_marks
    seats = {id(r) for r in clan_marks.seat_rooms(dungeon)}
    rooms = [r for r in dungeon.rooms
             if r is not first and tuple(r.center) not in special
             and (r.width - 2) * (r.height - 2) >= 30 and not holds_protected(r)
             and not holds_down_stair(r) and id(r) not in seats]
    if not rooms:
        return None
    rooms.sort(key=lambda r: -(r.width * r.height))
    return rng.choice(rooms[:max(1, len(rooms) // 2)])


def place_band(dungeon, monsters: list, level: int, rng=None) -> list:
    """Maybe set a war-band down on this floor. Returns its members (already
    added to ``monsters``)."""
    rng = rng or random_streams.own_stream()
    d = data()
    if level < int(d.get('first_floor', 3)) or rng.random() >= float(d.get('chance', 0.4)):
        return []
    from dungeon import _floor_pool
    from monster import Monster
    pool = _floor_pool(level, dungeon)
    picked = pick_band(level, pool, rng)
    if not picked:
        return []
    bid, roster = picked
    room = _band_room(dungeon, rng, monsters)
    if room is None:
        return []

    def inside(m):
        return room.x <= m.x < room.x + room.width and room.y <= m.y < room.y + room.height

    # The band takes the room: whatever the ordinary roll put there goes
    # (never a named foe or anything the run needs: _protected).
    monsters[:] = [m for m in monsters if not inside(m) or _protected(m)]
    taken = {(m.x, m.y) for m in monsters}
    tiles = [(x, y) for y in range(room.y + 1, room.y + room.height - 1)
             for x in range(room.x + 1, room.x + room.width - 1)
             if dungeon.is_walkable(x, y) and (x, y) not in taken]
    if len(tiles) < 6:
        return []
    cx, cy = room.center
    tiles.sort(key=lambda t: max(abs(t[0] - cx), abs(t[1] - cy)))
    uid = f'{bid}@{room.x},{room.y}'
    members = []

    def put(kind, role, near_center):
        if not tiles:
            return None
        spot = tiles.pop(0) if near_center else tiles.pop(rng.randrange(len(tiles)))
        defn = {**pool[kind], 'id': kind}
        if tuple(defn.get('footprint', [1, 1])) != (1, 1):
            return None
        m = Monster(defn, spot[0], spot[1])
        m._band = uid
        m._band_id = bid
        m._band_role = role
        members.append(m)
        return m

    leader = put(roster['leader'], 'leader', True)
    if leader is None:
        return []
    for role in ROLES:
        for kind in roster.get(role, ()):
            m = put(kind, role, role in ('guard', 'healer'))
            if m is not None:
                m._band_leader = leader
    # A sentry keeps watch by the fire; the rest sleep, or all stand guard.
    sleeping = rng.random() < 0.5
    lo, hi = 300, 700
    for i, m in enumerate(members):
        m._home = (m.x, m.y)
        m._job_fixed = True
        if sleeping and i > 1:
            m._job = 'sleep'
            # Its own rest (see senses.py's idle sleep): not a spell, so the
            # dead's status_immune to sleep does not keep a band awake.
            m.status_effects['sleeping'] = max(int(m.status_effects.get('sleeping', 0) or 0),
                                               rng.randint(lo, hi))
        else:
            m._job = 'guard'
    monsters.extend(members)
    dungeon.band = {'id': bid, 'uid': uid, 'leader_kind': roster['leader'],
                    'room': (room.x, room.y, room.width, room.height),
                    'counts': {r: len(roster.get(r, ())) for r in ROLES},
                    'said': False}
    return members


def camp_tiles(dungeon) -> set:
    """Every tile of the room a war-band has made camp in (dungeon.band
    'room'), or an empty set. The people of the run (the Road's anchors and
    story folk, a trader's stall, the Emberpup, Old Nickel, the unicorn) are
    set down after the band and never in its camp: a trader's stall or a
    wounded stranger among a sleeping gang of footpads meant fighting the
    band to talk (bug bash 3.5.1, with bands from floor 1)."""
    band = getattr(dungeon, 'band', None) if dungeon is not None else None
    room = band.get('room') if isinstance(band, dict) else None
    if not room:
        return set()
    x, y, w, h = (int(v) for v in room)
    return {(tx, ty) for ty in range(y, y + h) for tx in range(x, x + w)}


def outside_camp(dungeon, rooms) -> list:
    """``rooms`` without the war-band's camp (all of them when the camp is
    the only one)."""
    camp = camp_tiles(dungeon)
    if not camp:
        return list(rooms)
    return [r for r in rooms
            if (getattr(r, 'x', None), getattr(r, 'y', None)) not in camp] or list(rooms)


def roster_text(band: dict) -> str:
    d = data()
    names = d.get('role_names', {})
    ones = d.get('role_names_one', {})
    parts = [names.get('leader', 'a leader')]
    for role in ROLES:
        n = int((band.get('counts') or {}).get(role, 0))
        if n == 1 and ones.get(role):
            # One of a role is singular: "one archer" ("one archers" was
            # said of every gang of footpads, which has one).
            parts.append(ones[role])
        elif n:
            word = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five'}.get(n, str(n))
            parts.append(names.get(role, '{n}').replace('{n}', word))
    if len(parts) == 1:
        text = parts[0]
    else:
        text = ', '.join(parts[:-1]) + ' and ' + parts[-1]
    return text[:1].upper() + text[1:]


def arrival_line(band: dict, knows_family: bool) -> str:
    """The band heard on arrival; named, with its make-up, only for a hero
    who knows the leader's kind (family_lore.knowledge KNOWN). A cue: how to
    break it is the leader's Observe line (2026-11-22)."""
    b = data()['bands'].get(band.get('id', ''), {})
    if knows_family and b.get('known_line'):
        return b['known_line'].replace('{roster}', roster_text(band))
    return b.get('line', '')


def observe_line(b: dict, role: str, knows: bool, m=None) -> str:
    """What Observe says of band member ``m`` (data/war_bands.json
    'observe'), in his own pronoun. Anyone can see who the others watch;
    what happens when he falls is for a hero who knows the leader's kind."""
    from monster import fill
    o = data().get('observe') or {}
    if role != 'leader':
        return fill(m, o.get('member', ''), name=b.get('name', 'a band'))
    if not knows:
        return fill(m, o.get('leader', ''))
    morale = (o.get('morale') or {}).get(b.get('morale', 'rout'), '')
    return fill(m, ' '.join(p for p in (o.get('leader_known', ''), morale) if p))


def members_of(monsters, uid: str) -> list:
    return [m for m in monsters or () if getattr(m, '_band', None) == uid]


def leader_of(monsters, uid: str):
    return next((m for m in members_of(monsters, uid)
                 if getattr(m, '_band_role', '') == 'leader'), None)


def alarm(m, all_monsters, x: int, y: int) -> int:
    """One of the band has spotted the hero: rouse the rest to the place."""
    uid = getattr(m, '_band', None)
    if not uid or m.has_effect('babbled') or m.has_effect('silenced'):
        return 0                       # babbling, his call means nothing (the Confusion of Tongues);
                                       # silenced, he has none
    import senses
    n = 0
    for o in members_of(all_monsters, uid):
        if o is m or not o.alive or o.__dict__.get('_tracking') or o.has_effect('babbled'):
            continue
        senses.rouse(o, x, y)
        n += 1
    return n


def leader_falls_spec(bid: str) -> dict:
    """The leader's-fall numbers and lines for band ``bid``: the default
    (data/war_bands.json leader_falls) with the band's own over it."""
    lf = data().get('leader_falls') or {}
    own = (lf.get('bands') or {}).get(bid or '') or {}
    spec = {k: v for k, v in lf.items() if k not in ('bands', 'lines') and not k.startswith('_')}
    spec.update({k: v for k, v in own.items() if k != 'lines'})
    spec['lines'] = dict(lf.get('lines') or {}, **(own.get('lines') or {}))
    return spec


def _can_lead(m) -> bool:
    """Awake, free and his own master: one who could take up the lead."""
    import morale
    st = getattr(m, 'status_effects', None) or {}
    if any(int(st.get(e, 0) or 0) > 0 for e in ('sleeping', 'paralyzed', 'stunned', 'frozen',
                                                 'feared', 'charmed', 'confused', 'babbled')):
        return False
    d = getattr(m, '__dict__', {})
    if int(getattr(m, '_flee_timer', 0) or 0) > 0 or d.get('_yielded') or d.get('_cowed'):
        return False
    return morale.ruled(m) and morale.style(m) != 'never'


def successor_of(dead, followers) -> object:
    """The band's biggest guard who could take up the lead (the most health
    to lose, then the most left), or None."""
    guards = [m for m in followers if getattr(m, '_band_role', '') == 'guard' and _can_lead(m)]
    if not guards:
        return None
    return max(guards, key=lambda m: (int(m.max_hp), int(m.hp), -guards.index(m)))


def leader_falls(monsters, dead, followers, b: dict, player=None, rng=random) -> dict:
    """A 'rout' band's leader has fallen: a morale test for each follower
    (morale.breaks, the band's penalty), not fear for all. The biggest
    guard may take up the lead first (his own test, no penalty), and then
    the rest test at the rallied penalty. One that breaks breaks its own
    way (morale.start_flight); with no hero to run from (a test of the
    rule), its test waits for its next turn. Returns {'line', 'successor',
    'broke', 'held'}."""
    import morale
    spec = leader_falls_spec(getattr(dead, '_band_id', ''))
    new = None
    if spec.get('successor', True):
        cand = successor_of(dead, followers)
        if cand is not None and not morale.breaks(cand, 0, rng):
            new = cand
    if new is not None:
        new._band_role = 'leader'
        new._band_leader = None
        new._took_lead = True
    pen = int(spec.get('rallied_penalty', 1) if new is not None else spec.get('penalty', 3))
    broke, held = [], []
    for m in followers:
        if m is new:
            continue
        m._band_leader = new
        if not morale.ruled(m) or morale.style(m) == 'never':
            held.append(m)
            continue
        if player is None:
            m._morale_check = 'leader'
            m._morale_penalty = pen
            continue
        if morale.breaks(m, pen, rng):
            if new is not None:
                m._band_leader = None            # he does not follow the new man
            morale.start_flight(m, player, monsters, rng)
            broke.append(m)
        else:
            held.append(m)
    lines = spec.get('lines') or {}
    if new is not None:
        from monster import fill
        line = fill(new, lines.get('rally', ''))
    elif held or player is None:
        from monster import fill
        line = fill(dead, lines.get('hold', ''))
    else:
        line = b.get('rout_line', '')
    return {'line': line[:1].upper() + line[1:] if line else '', 'successor': new,
            'broke': broke, 'held': held}


def on_death(monsters, dead, player=None, rng=random) -> dict:
    """What the band does when ``dead`` falls: {'line', 'effect', 'fall':
    [members who fall with him], 'successor'}. Applies the leader's-fall
    test (a rout band), the fear or the quarrel itself."""
    uid = getattr(dead, '_band', None)
    out = {'line': '', 'effect': '', 'fall': [], 'successor': None}
    if not uid:
        return out
    d = data()
    b = d['bands'].get(getattr(dead, '_band_id', ''), {})
    alive = [m for m in members_of(monsters, uid) if m.alive and m is not dead]
    if getattr(dead, '_band_role', '') == 'leader':
        effect = b.get('morale', 'rout')
        out['effect'] = effect
        out['line'] = b.get('rout_line', '')
        dead._band_role = 'fallen'               # he leads no one now (a captain who begs lives)
        if effect == 'rout':
            got = leader_falls(monsters, dead, alive, b, player, rng)
            out['line'] = got['line']
            out['successor'] = got['successor']
            return out
        for m in alive:
            m._band_leader = None
            if effect == 'crumble':
                if getattr(m, 'family', '') == 'restless_dead':
                    out['fall'].append(m)
                else:
                    _frighten(m, 10)
            elif effect == 'quarrel':
                m.quarrelsome = True
                m.add_effect('confused', 8)
            else:
                _frighten(m, 12)
        return out
    # Half the band down: while a leader leads them they hold for him (his
    # fall-back order gathers them); with none, each of the rest tests his
    # nerve on his next turn (2026-11-22: it was a coin flip of fear for
    # each, leader or no).
    total = len(members_of(monsters, uid))
    if total and len(alive) * 2 <= total and not getattr(dead, '_band_halved', False):
        lead = leader_of(monsters, uid)
        leads = lead is not None and lead.alive and not lead.__dict__.get('_yielded')
        pen = int(leader_falls_spec(getattr(dead, '_band_id', '')).get('half_down_penalty', 2))
        for m in alive:
            m._band_halved = True
            if leads or getattr(m, '_band_role', '') == 'leader':
                continue
            m._morale_check = 'half'
            m._morale_penalty = pen
    return out


def is_great_blow(leader, chain: int, damage=None) -> bool:
    """A blow that staggers the leader (data/war_bands.json great_blow): a
    long enough chain, and (when the blow's damage is known) a big enough
    share of his health in it."""
    g = data().get('great_blow') or {}
    if int(chain) < int(g.get('chain', data().get('nerve_chain', 6))):
        return False
    if damage is None:
        return True
    return float(damage) >= float(g.get('share', 0.0)) * max(1, int(getattr(leader, 'max_hp', 1) or 1))


def on_great_blow(monsters, leader, chain: int, damage=None, dungeon=None) -> str:
    """A great blow (is_great_blow) on a band's living leader shakes the
    followers who see it (awake, its eyes open, the leader in its sight:
    sees_blow): each falters `falter` of the time. Returns the line, said
    only when one did falter (a follower its nature keeps from fear, an
    undead of the procession, is not shaken). It shook every follower on
    the floor, asleep or in another room, and said the line when none could
    be frightened."""
    d = data()
    if (not getattr(leader, '_band', None) or getattr(leader, '_band_role', '') != 'leader'
            or not leader.alive or not is_great_blow(leader, chain, damage)):
        return ''
    g = d.get('great_blow') or {}
    b = d['bands'].get(getattr(leader, '_band_id', ''), {})
    shaken = 0
    for m in members_of(monsters, leader._band):
        if m is leader or not m.alive or not sees_blow(m, leader, dungeon):
            continue
        if random.random() < float(g.get('falter', 0.5)):
            if _frighten(m, int(g.get('turns', 4))):
                shaken += 1
    return b.get('break_line', '') if shaken else ''


_UNSEEING = ('sleeping', 'paralyzed', 'stunned', 'frozen', 'blinded')


def sees_blow(m, leader, dungeon=None) -> bool:
    """A follower who saw the blow on his leader: awake, his eyes open, the
    leader within his sight with nothing between (no dungeon: a test of the
    rule, the sight's reach only)."""
    st = getattr(m, 'status_effects', None) or {}
    if any(int(st.get(e, 0) or 0) > 0 for e in _UNSEEING):
        return False
    import senses
    if 'blind' in senses.senses_of(m):
        return False
    if max(abs(m.x - leader.x), abs(m.y - leader.y)) > senses.sight_range(m):
        return False
    return dungeon is None or senses.clear_view(m.x, m.y, leader.x, leader.y, dungeon)


def break_hold(monsters, uid: str) -> int:
    """The band's leader loses his hold on it, as when he falls (the
    Sceptre of Agamemnon's assembly): its followers no longer hold their
    nerve for him. Returns how many were held."""
    n = 0
    for m in members_of(monsters, uid):
        if getattr(m, '_band_role', '') == 'leader' or not m.alive:
            continue
        if getattr(m, '_band_leader', None) is not None:
            m._band_leader = None
            n += 1
    return n


def _frighten(m, turns: int) -> bool:
    """Fear for ``turns`` turns; True if it took (never on the fearless or a
    nature that knows none)."""
    if getattr(m, 'fearless', False):
        return False
    try:
        if m.resists_control('feared'):
            return False
    except Exception:
        pass
    return bool(m.add_effect('feared', turns))


def holds_nerve(m) -> bool:
    """A follower whose leader still lives does not run when hurt (unless
    he is babbling and cannot understand his leader: the Confusion of
    Tongues)."""
    lead = getattr(m, '_band_leader', None)
    return (lead is not None and getattr(lead, 'alive', False)
            and not getattr(lead, '__dict__', {}).get('_yielded')     # he begs (morale.py)
            and not (getattr(m, 'status_effects', None) or {}).get('babbled', 0) > 0)

"""Clan Marks: the family that holds a floor leaves marks on it the hero can
see, read and learn (Brandon, 2026-11-27).

Brandon, play-testing 3.7.0: "when floors are generated, do we do enough
with changing the DUNGEON? I noticed studying goblins and orcs give
trap-wise, but does a level with them on it at generation actually add more
traps?" It did not: a floor's clan (src/hazards.py pick_clan) only weighed
the spawn pool and named itself on arrival. Now, from data/clan_marks.json:

* **Its seat.** One or two big rooms are the clan's seat, picked as the floor
  is peopled (``pick_seats``). The seat's creatures are the clan's own kinds,
  and the first seat is never empty (dungeon.populate_floor). A special room
  the floor makes leans to the clan's own (orcs a barracks, the dead a
  graveyard, a dragon a treasury) and is set in a seat (``lean_room``).
* **Its marks**, laid only when the clan really holds the floor once it is
  peopled (``judge_hold``: the arrival line's rule, audit G6), by
  ``lay`` from decor.dress_floor:
  - signs in the seat (a war camp's fire, bedrolls, banner and gong; a
    dragon's bed of gold; webs across a nest's doorways) and about the
    floor (slime trails, scorch marks, frost footprints), on the fixture
    and hazard layers. Observe (O) says what each is and does;
  - one or two hidden traps of the clan's own make (snares, fairy rings,
    fire sigils...), half of them at the ways into the seat;
  - its stash in the seat (stolen coin and gear, a hoard, grave goods).
* **What study pays** (src/game_clan_marks.py): at Recognise, Observe on a
  mark names the family; at Forewarned it says where the clan's traps lie;
  at Hunter the clan's traps show to the hero when they come into sight
  (the family's Hunter ability's `clan_traps` part, data/monster_families
  .json), so goblinkin's Trap-Wise does what its name says. A clan's trap
  meets the hero's ward against its family, as a blow of the family's
  would (``maker``).
* **The war camp's gong** (src/alarm.py's kind of shout): a goblin near it
  who first sees the hero beats it and the camp comes; the hero can lift
  it down first.

Every number is lore, never the floor number (CLAUDE.md, LORE NOT FLOOR).
The generator is the floor builder's own (random_streams.own_stream), so a
seed gives the same marks in every process. Pure module: no pygame, no Game.
"""
from __future__ import annotations

import json
import random

_DATA: dict | None = None


def data() -> dict:
    global _DATA
    if _DATA is None:
        from paths import data_path
        with open(data_path('data', 'clan_marks.json'), encoding='utf-8') as f:
            _DATA = json.load(f)
    return _DATA


def rules() -> dict:
    return data().get('rules') or {}


def families() -> dict:
    return data().get('families') or {}


def family(fid) -> dict:
    return families().get(fid or '') or {}


def has_marks(fid) -> bool:
    return bool(family(fid))


def trap_kind(tid: str) -> dict:
    """A fresh copy of one of the clans' trap kinds (data 'trap_kinds')."""
    t = dict((data().get('trap_kinds') or {}).get(tid) or {})
    if 'color' in t:
        t['color'] = tuple(t['color'])
    if 'tint' in t:
        t['tint'] = tuple(t['tint'])
    return t


def _pair(v, default=(1, 1)) -> tuple:
    v = list(v if v is not None else default)
    return int(v[0]), int(v[-1])


def _key(room) -> tuple:
    return (int(room.x), int(room.y), int(room.width), int(room.height))


def _room_of_key(dungeon, key):
    for r in dungeon.rooms:
        if _key(r) == tuple(key):
            return r
    return None


# ---------------------------------------------------------------------------
# The seat (dungeon.populate_floor)
# ---------------------------------------------------------------------------

def _holds_stair(dungeon, room) -> bool:
    from dungeon import STAIRS_UP, STAIRS_DOWN
    for y in range(max(0, room.y), min(dungeon.height, room.y + room.height)):
        for x in range(max(0, room.x), min(dungeon.width, room.x + room.width)):
            if dungeon.tiles[y][x] in (STAIRS_UP, STAIRS_DOWN):
                return True
    return False


def _inner_count(dungeon, room) -> int:
    import decor
    return len(decor._inner(room, dungeon))


def pick_seats(dungeon, rooms, rng) -> list:
    """The clan's seat: one or two of the bigger rooms (never the arrival
    room or a stair's room). Kept on the floor as ``clan_seats``. Returns
    the rooms, the first the one that is never empty."""
    clan = getattr(dungeon, 'clan', None)
    if not clan or not has_marks(clan):
        return []
    first = dungeon.rooms[0] if dungeon.rooms else None
    least = int(rules().get('seat_min_inner', 12))
    cands = [r for r in rooms if r is not first and not _holds_stair(dungeon, r)
             and _inner_count(dungeon, r) >= least]
    if not cands:
        return []
    cands.sort(key=lambda r: (-(r.width * r.height), r.x, r.y))
    top = cands[:max(1, (len(cands) + 1) // 2)]
    lo, hi = _pair(rules().get('seats'), (1, 2))
    want = min(len(top), rng.randint(lo, hi))
    rng.shuffle(top)
    seats = top[:want]
    dungeon.clan_seats = [_key(r) for r in seats]
    return seats


def seat_rooms(dungeon) -> list:
    return [r for r in (_room_of_key(dungeon, k) for k in dungeon.__dict__.get('clan_seats') or ())
            if r is not None]


def is_seat(dungeon, room) -> bool:
    return room is not None and _key(room) in set(map(tuple, dungeon.__dict__.get('clan_seats') or ()))


def seat_pool(eligible: dict, clan) -> dict:
    """The floor's spawn pool narrowed to the clan's own kinds."""
    return {k: v for k, v in eligible.items() if v.get('family') == clan
            and not v.get('is_boss') and not v.get('is_mini_boss')}


# ---------------------------------------------------------------------------
# Does the clan hold the floor? (LevelManager.generate, once it is peopled)
# ---------------------------------------------------------------------------

def hold_share() -> float:
    return float(rules().get('hold_share', 0.25))


def clan_share(dungeon, monsters) -> float:
    clan = getattr(dungeon, 'clan', None)
    foes = [m for m in monsters if getattr(m, 'alive', True)
            and not getattr(m, 'is_allied', False) and getattr(m, 'family', None)]
    if not clan or not foes:
        return 0.0
    return sum(1 for m in foes if m.family == clan) / len(foes)


def judge_hold(dungeon, monsters) -> bool:
    """The clan holds the floor when it is at least ``hold_share`` of the
    creatures on it (the arrival line's rule, audit G6: a clue never names
    a family that is not there). Sets ``clan_holds``."""
    held = bool(getattr(dungeon, 'clan', None)) and (
        clan_share(dungeon, monsters) >= hold_share()
        or bool(dungeon.__dict__.get('_qa_hold')))         # the QA key Shift+X
    dungeon.clan_holds = held
    return held


def holder(dungeon):
    """The family whose marks lie on this floor, or None."""
    if dungeon is None or not dungeon.__dict__.get('clan_holds'):
        return None
    clan = getattr(dungeon, 'clan', None)
    return clan if has_marks(clan) else None


# ---------------------------------------------------------------------------
# The special room's lean (dungeon.spawn_items)
# ---------------------------------------------------------------------------

def lean_room(dungeon, candidates, rng):
    """The clan's own special room, if the floor may make it here and the
    lean comes up; else None."""
    clan = getattr(dungeon, 'clan', None)
    room = family(clan).get('room')
    if not room or room not in candidates:
        return None
    return room if rng.random() < float(rules().get('room_lean', 0.6)) else None


def free_seat(dungeon, used: set):
    """A seat room no special room has taken yet, or None."""
    for r in seat_rooms(dungeon):
        if (r.x, r.y) not in used:
            return r
    return None


# ---------------------------------------------------------------------------
# Laying the marks (decor.dress_floor)
# ---------------------------------------------------------------------------

def marks_of(dungeon) -> dict:
    """{(x, y): family} for every sign the clan laid (a fixture)."""
    return dungeon.__dict__.setdefault('clan_marks', {})


def mark_at(dungeon, x: int, y: int):
    """The family whose sign stands on (x, y), while it still stands."""
    import decor
    fam = (dungeon.__dict__.get('clan_marks') or {}).get((x, y))
    if fam and decor.fixture_at(dungeon, x, y):
        return fam
    return None


def sign_rooms(dungeon) -> list:
    return [r for r in (_room_of_key(dungeon, k) for k in dungeon.__dict__.get('clan_sign_rooms') or ())
            if r is not None]


def _near_stairs(dungeon) -> set:
    from dungeon import STAIRS_UP, STAIRS_DOWN
    out = set()
    for y in range(dungeon.height):
        for x in range(dungeon.width):
            if dungeon.tiles[y][x] in (STAIRS_UP, STAIRS_DOWN):
                out |= {(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
    return out


def _pick_sign_rooms(dungeon, monsters) -> list:
    """Where the signs go: the seats the floor made, less any another use
    took (the war-band's camp, a special room that is not the clan's own);
    failing those, the room where most of the clan stands."""
    import decor
    clan = getattr(dungeon, 'clan', None)
    own = family(clan).get('room')
    special = dungeon.__dict__.get('special_rooms') or {}
    skip = {id(r) for r in decor._skip_rooms(dungeon)
            if special.get(tuple(r.center)) != own or own is None}
    first = dungeon.rooms[0] if dungeon.rooms else None
    least = int(rules().get('seat_min_inner', 12))

    def fits(r):
        return (r is not first and id(r) not in skip and not _holds_stair(dungeon, r)
                and _inner_count(dungeon, r) >= min(least, 9))

    out = [r for r in seat_rooms(dungeon) if fits(r)]
    if out:
        return out
    count = {}
    for m in monsters or ():
        if getattr(m, 'alive', True) and getattr(m, 'family', None) == clan:
            for r in dungeon.rooms:
                if r.x < m.x < r.x + r.width - 1 and r.y < m.y < r.y + r.height - 1 and fits(r):
                    count[id(r)] = count.get(id(r), 0) + 1
    best = sorted((r for r in dungeon.rooms if id(r) in count),
                  key=lambda r: (-count[id(r)], r.x, r.y))
    return best[:1]


def _room_openings(room, dungeon) -> list:
    """Inner tiles of the room beside a way in (a door or a corridor)."""
    import decor
    from dungeon import WALL
    inner = set(decor._inner(room, dungeon))
    out = []
    for (x, y) in sorted(inner):
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + ox, y + oy
            if (nx, ny) in inner or not dungeon.in_bounds(nx, ny):
                continue
            if room.x < nx < room.x + room.width - 1 and room.y < ny < room.y + room.height - 1:
                continue
            if dungeon.tiles[ny][nx] != WALL:
                out.append((x, y))
                break
    return out


def _near_opening(dungeon, room, pos) -> bool:
    ops = _room_openings(room, dungeon)
    return any(max(abs(pos[0] - o[0]), abs(pos[1] - o[1])) <= 1 for o in ops)


def _clear_of_blocks(pos, placed_blocks) -> bool:
    return not any(max(abs(pos[0] - b[0]), abs(pos[1] - b[1])) <= 1 for b in placed_blocks)


def _place(dungeon, pos, fid, clan, taken, placed_blocks) -> None:
    import decor
    decor.place(dungeon, pos, fid)
    taken.add(pos)
    marks_of(dungeon)[pos] = clan
    if decor.fixture_def(fid).get('blocks'):
        placed_blocks.append(pos)


def _patch(dungeon, start, size, inner_set, taken, rng) -> list:
    patch = [start]
    tries = 0
    while len(patch) < size and tries < size * 12:
        tries += 1
        x, y = rng.choice(patch)
        nxt = (x + rng.choice((-1, 0, 1)), y + rng.choice((-1, 0, 1)))
        if nxt in inner_set and nxt not in patch and nxt not in taken:
            patch.append(nxt)
    return patch


def _lay_piece(dungeon, room, piece, clan, taken, placed_blocks, avoid, rng) -> int:
    import decor
    fid = piece['id']
    at = piece.get('at', 'open')
    lo, hi = _pair(piece.get('count'))
    want = rng.randint(lo, hi)
    if want <= 0 or not decor.fixture_def(fid):
        return 0
    blocks = bool(decor.fixture_def(fid).get('blocks'))
    inner = [t for t in decor._inner(room, dungeon) if t not in taken and t not in avoid]
    if at == 'cluster':
        before = set(decor.fixtures_of(dungeon))
        n = decor._place_cluster(dungeon, room, {fid: 1}, want, taken, rng)
        for pos in set(decor.fixtures_of(dungeon)) - before:
            marks_of(dungeon)[pos] = clan
        return n
    if at == 'wall':
        spots = [t for t in decor._ring_walls(room, dungeon) if t not in decor.fixtures_of(dungeon)]
    elif at == 'stand':
        spots = [t for t in decor._against_wall_spots(room, dungeon, taken) if t not in avoid]
    elif at == 'centre':
        cx, cy = room.center
        spots = sorted((t for t in inner if not _near_opening(dungeon, room, t)),
                       key=lambda t: (max(abs(t[0] - cx), abs(t[1] - cy)), t))
    elif at == 'ring':
        cx, cy = room.center
        spots = [t for t in inner if 2 <= max(abs(t[0] - cx), abs(t[1] - cy)) <= 3]
    elif at == 'doorway':
        spots = [t for t in _room_openings(room, dungeon) if t in set(inner)]
    elif at == 'patch':
        if not inner:
            return 0
        start = rng.choice(inner)
        n = 0
        for pos in _patch(dungeon, start, want, set(inner), taken, rng):
            _place(dungeon, pos, fid, clan, taken, placed_blocks)
            n += 1
        return n
    else:                                   # 'open'
        spots = inner
    if at != 'centre':
        spots = list(spots)
        rng.shuffle(spots)
    n = 0
    for pos in spots:
        if n >= want:
            break
        if pos in taken and at != 'wall':
            continue
        if blocks and not _clear_of_blocks(pos, placed_blocks):
            continue
        _place(dungeon, pos, fid, clan, taken, placed_blocks)
        n += 1
    return n


def _corridor_tiles(dungeon, taken, avoid) -> list:
    import decor
    return [t for t in decor._corridor_tiles(dungeon, taken) if t not in avoid]


def _lay_about(dungeon, spec, clan, seats, taken, placed_blocks, avoid, rng) -> int:
    """The clan's marks elsewhere on the floor: webs across doorways, slime
    along corridors, scorch marks, bones in another room."""
    import decor
    first = dungeon.rooms[0] if dungeon.rooms else None
    skip = {id(r) for r in decor._skip_rooms(dungeon)} | {id(r) for r in seats}
    others = [r for r in dungeon.rooms if r is not first and id(r) not in skip]
    n = 0
    for piece in spec.get('about') or ():
        fid = piece['id']
        if not decor.fixture_def(fid):
            continue
        where = piece.get('where', 'scatter')
        lo, hi = _pair(piece.get('count'))
        if where == 'doorway':
            spots = []
            for r in others:
                spots += [t for t in _room_openings(r, dungeon) if t not in taken and t not in avoid]
            rng.shuffle(spots)
            for pos in spots[:rng.randint(lo, hi)]:
                _place(dungeon, pos, fid, clan, taken, placed_blocks)
                n += 1
        elif where == 'scatter':
            spots = _corridor_tiles(dungeon, taken, avoid)
            for r in others:
                spots += [t for t in decor._inner(r, dungeon) if t not in taken and t not in avoid]
            rng.shuffle(spots)
            for pos in spots[:rng.randint(lo, hi)]:
                _place(dungeon, pos, fid, clan, taken, placed_blocks)
                n += 1
        elif where == 'corridor_run':
            corridor = set(_corridor_tiles(dungeon, taken, avoid))
            rlo, rhi = _pair(piece.get('run'), (3, 5))
            for _ in range(rng.randint(lo, hi)):
                if not corridor:
                    break
                pos = rng.choice(sorted(corridor))
                run = [pos]
                while len(run) < rng.randint(rlo, rhi):
                    x, y = run[-1]
                    nxt = [t for t in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                           if t in corridor and t not in run]
                    if not nxt:
                        break
                    run.append(rng.choice(sorted(nxt)))
                for p in run:
                    _place(dungeon, p, fid, clan, taken, placed_blocks)
                    corridor.discard(p)
                    n += 1
        elif where == 'rooms':
            rlo, rhi = _pair(piece.get('rooms'))
            pool = list(others)
            rng.shuffle(pool)
            for r in pool[:rng.randint(rlo, rhi)]:
                at = 'open' if decor.fixture_def(fid).get('flat') else 'cluster'
                n += _lay_piece(dungeon, r, {'id': fid, 'at': at, 'count': [lo, hi]},
                                clan, taken, placed_blocks, avoid, rng)
    return n


def _weighted(table: dict, rng) -> str:
    keys = sorted(table)
    total = sum(float(table[k]) for k in keys)
    roll = rng.random() * total
    for k in keys:
        roll -= float(table[k])
        if roll <= 0:
            return k
    return keys[-1]


def lay_trap(dungeon, pos, tid: str, clan) -> dict:
    """One trap of the clan's make, hidden, on ``pos``."""
    t = trap_kind(tid)
    t['revealed'] = False
    t['made_by'] = clan
    t['clan_trap'] = tid
    dungeon.traps[tuple(pos)] = t
    return t


def _lay_traps(dungeon, spec, clan, seats, taken, avoid, rng) -> list:
    """One or two hidden traps of the clan's make, on top of the floor's
    own: the first share of them at the ways into its seat, the rest
    anywhere the hero walks (never by a stair or in the arrival room)."""
    from dungeon import FLOOR
    kinds = spec.get('traps') or {}
    if not kinds:
        return []
    lo, hi = _pair(rules().get('traps'), (1, 2))
    want = rng.randint(lo, hi)
    rad = int(rules().get('approach_radius', 2))
    first = dungeon.rooms[0] if dungeon.rooms else None

    def free(t):
        x, y = t
        return (dungeon.in_bounds(x, y) and dungeon.tiles[y][x] == FLOOR and t not in taken
                and t not in avoid and t not in dungeon.traps
                and not (first is not None and first.x <= x < first.x + first.width
                         and first.y <= y < first.y + first.height))

    approach = []
    for r in seats:
        for (ox, oy) in _room_openings(r, dungeon):
            for dx in range(-rad, rad + 1):
                for dy in range(-rad, rad + 1):
                    t = (ox + dx, oy + dy)
                    if t not in approach and free(t):
                        approach.append(t)
    approach.sort()
    rng.shuffle(approach)
    anywhere = sorted(t for t in ((x, y) for y in range(dungeon.height) for x in range(dungeon.width))
                      if free(t))
    rng.shuffle(anywhere)
    n_near = int(round(want * float(rules().get('approach', 0.5)) + 0.49))
    laid = []
    for i in range(want):
        pool = approach if (i < n_near and approach) else anywhere
        pos = next((t for t in pool if free(t)), None)
        if pos is None:
            continue
        lay_trap(dungeon, pos, _weighted(kinds, rng), clan)
        taken.add(pos)
        laid.append(pos)
    return laid


def _lay_stash(dungeon, level, spec, room, items, taken, avoid, rng) -> int:
    """What the clan keeps in its seat (data 'stash'): coin as a share of the
    floor's income, treasure, gear, food or writings. Returns pieces laid."""
    import decor
    st = spec.get('stash') or {}
    if not st or room is None or items is None:
        return 0
    free = [t for t in decor._inner(room, dungeon) if t not in taken and t not in avoid]
    bed = st.get('bed')
    beds = sorted(p for p, f in decor.fixtures_of(dungeon).items()
                  if f == bed and room.x <= p[0] < room.x + room.width
                  and room.y <= p[1] < room.y + room.height
                  and not any(getattr(i, 'x', None) == p[0] and getattr(i, 'y', None) == p[1]
                              for i in items))
    rng.shuffle(free)
    laid = 0

    def take_tile():
        if not free:
            return None
        t = free.pop()
        taken.add(t)
        return t

    import treasure
    tval = 0
    tr = st.get('treasure')
    if tr and rng.random() < float(tr.get('chance', 1.0)):
        plo, phi = _pair(tr.get('pieces'))
        spots = beds[1:] + free
        before = len(items)
        tval = treasure.place(items, spots, level, rng, rng.randint(plo, phi), tr.get('kinds'))
        for it in items[before:]:
            t = (it.x, it.y)
            taken.add(t)
            if t in free:
                free.remove(t)
        laid += len(items) - before
    if st.get('coin'):
        import economy
        from items import add_gold_to_tile
        spot = beds[0] if beds else take_tile()
        if spot is not None:
            coin = economy.roll_share(rng, level, tuple(st['coin']))
            add_gold_to_tile(items, treasure.coin_after_treasure(coin, tval), spot[0], spot[1])
            taken.add(spot)
            laid += 1
    from dungeon import dress_spawn, _assign_buc, _assign_enchant
    glo, ghi = _pair(st.get('gear'), (0, 0))
    for _ in range(rng.randint(glo, ghi) if st.get('gear') else 0):
        from items import pick_random_weapon_for_floor, pick_random_armor_for_floor
        gear = (pick_random_weapon_for_floor(level, rng) if rng.random() < 0.5
                else pick_random_armor_for_floor(level, rng))
        spot = take_tile() if gear is not None else None
        if spot is not None:
            dress_spawn(gear, level, rng, buc=False)
            _assign_buc(gear, level, rng)
            _assign_enchant(gear, level, rng)
            gear.x, gear.y = spot
            items.append(gear)
            laid += 1
    if st.get('food'):
        import copy
        from items import load_items
        from dungeon import _food_eligible
        flo, fhi = _pair(st['food'])
        foods = _food_eligible(load_items('food'), level)
        for _ in range(rng.randint(flo, fhi)):
            spot = take_tile() if foods else None
            if spot is None:
                break
            it = copy.copy(rng.choice(foods))
            it.x, it.y = spot
            items.append(it)
            laid += 1
    if st.get('scrolls'):
        import copy
        from items import load_items, is_random_loot
        from dungeon import _item_eligible_weighted
        slo, shi = _pair(st['scrolls'])
        pool = _item_eligible_weighted(
            [i for i in load_items('scroll') + load_items('spellbook') if is_random_loot(i)], level, rng)
        for _ in range(rng.randint(slo, shi)):
            spot = take_tile() if pool else None
            if spot is None:
                break
            it = copy.copy(rng.choice(pool))
            dress_spawn(it, level, rng)
            it.x, it.y = spot
            items.append(it)
            laid += 1
    dungeon.clan_stash = _key(room)
    return laid


def lay(dungeon, level: int, monsters, items, taken: set, placed_blocks: list, rng=None) -> int:
    """Lay the holding clan's marks: its signs in its seat and about the
    floor, its traps, its stash. Called by decor.dress_floor once the floor
    is peopled and furnished, before the domain's own dressing. Returns how
    many fixtures it set down."""
    clan = holder(dungeon)
    if not clan:
        return 0
    import random_streams
    rng = rng or random_streams.own_stream()
    spec = family(clan)
    seats = _pick_sign_rooms(dungeon, monsters)
    dungeon.clan_sign_rooms = [_key(r) for r in seats]
    avoid = _near_stairs(dungeon)
    n = 0
    for room in seats:
        for piece in spec.get('seat') or ():
            n += _lay_piece(dungeon, room, piece, clan, taken, placed_blocks, avoid, rng)
    n += _lay_about(dungeon, spec, clan, seats, taken, placed_blocks, avoid, rng)
    _lay_traps(dungeon, spec, clan, seats, taken, avoid, rng)
    _lay_stash(dungeon, level, spec, seats[0] if seats else None, items, taken, avoid, rng)
    return n


def clan_traps(dungeon, clan=None) -> dict:
    """{pos: trap} for the traps a clan made on this floor (its own laid
    marks and any pack of its family's, such as kobolds' snares)."""
    return {p: t for p, t in (getattr(dungeon, 'traps', None) or {}).items()
            if t.get('made_by') and (clan is None or t.get('made_by') == clan)}


# ---------------------------------------------------------------------------
# Reading them: Observe, the Hunter tier, the Bestiary, a trap's maker
# ---------------------------------------------------------------------------

def trap_label(trap: dict) -> str:
    """What a trap is called ("snare", "fairy ring", "pit trap")."""
    name = (trap or {}).get('name')
    if name:
        return str(name)
    noun = str((trap or {}).get('type') or '').replace('_', ' ').strip()
    if noun.endswith(' trap'):
        noun = noun[:-5].strip()
    return f"{noun} trap" if noun else 'trap'


def trap_look(trap: dict) -> str:
    look = (trap or {}).get('look')
    if look:
        return str(look)
    return str((data().get('base_trap_looks') or {}).get((trap or {}).get('type', ''), ''))


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def maker_words(fid) -> str:
    """'The goblins and orcs' (the family's kin, data/monster_families.json)."""
    import family_lore
    kin = (family_lore.family(fid) or {}).get('kin') or family_lore.family_name(fid)
    return _cap(str(kin))


def observe_trap_lines(player, trap: dict) -> list:
    """Observe on a trap the hero has found: what it is and does, and at
    Recognise of its maker's family, who set it."""
    import family_lore
    from paths import a_or_an
    label = trap_label(trap)
    lines = []
    look = trap_look(trap)
    head = f"You see {a_or_an(label)}."
    lines.append(f"{head} {look}".strip())
    fam = trap.get('made_by')
    if fam and family_lore.tier(player, fam) >= 1:
        lines.append(f"{maker_words(fam)} set it.")
    if trap.get('safe_for_player'):
        lines.append("You rewired it, and it will spring only on a monster.")
    return lines


def observe_mark_lines(player, dungeon, x: int, y: int) -> list:
    """Observe on one of the clan's signs: at Recognise the family is named,
    at Forewarned where its traps lie."""
    import family_lore
    fam = mark_at(dungeon, x, y)
    if not fam:
        return []
    t = family_lore.tier(player, fam)
    spec = family(fam)
    out = []
    if t >= 1 and spec.get('named'):
        out.append(spec['named'])
    if t >= 2 and spec.get('warn'):
        out.append(spec['warn'])
    return out


def shows_traps(player, fam):
    """The hero's ability that shows this family's traps (its Hunter tier's
    `clan_traps` part), or None."""
    if not fam:
        return None
    import family_edges
    got = family_edges.parts(player, fam, 'clan_traps')
    return got[0][0] if got else None


def reveal_in_sight(player, dungeon, visible) -> list:
    """Every trap a family made that the hero's Hunter tier of it shows, now
    in sight and not yet found: found. Returns [(pos, trap, family)]."""
    out = []
    if dungeon is None or not visible:
        return out
    for pos, trap in sorted((getattr(dungeon, 'traps', None) or {}).items()):
        fam = trap.get('made_by')
        if not fam or trap.get('revealed') or pos not in visible:
            continue
        if shows_traps(player, fam) is None:
            continue
        trap['revealed'] = True
        out.append((pos, trap, fam))
    return out


def bestiary_line(fid) -> str:
    return str(family(fid).get('bestiary') or '')


class _Maker:
    """Stands for the family that set a trap, so a ward the hero has learned
    against that family (Grave-Salt, Antivenom, Coat Turned Inside Out) meets
    its trap as it meets a blow of theirs (status_effects._family_ward)."""
    kind = ''
    ai_pattern = ''
    alive = True
    is_allied = False
    footprint = (1, 1)

    def __init__(self, fam, x=0, y=0):
        self.family = fam
        self.name = 'trap'
        self.x, self.y = int(x), int(y)
        self.status_effects = {}
        self._aware = True

    def has_effect(self, _effect) -> bool:
        return False

    def _is_named_foe(self) -> bool:
        return False


def maker(trap: dict, pos=(0, 0)):
    fam = (trap or {}).get('made_by')
    return _Maker(fam, *pos) if fam else None


# ---------------------------------------------------------------------------
# The war camp's gong (src/alarm.py's kind of shout)
# ---------------------------------------------------------------------------

def gong_rules() -> dict:
    return rules().get('gong') or {}


def gong_hangs(dungeon, pos) -> bool:
    import decor
    fid = gong_rules().get('fixture', 'alarm_gong')
    return (decor.fixture_at(dungeon, *pos) == fid
            and (dungeon.__dict__.get('fixture_state') or {}).get(tuple(pos)) != 'spent')


def gongs(dungeon) -> list:
    import decor
    fid = gong_rules().get('fixture', 'alarm_gong')
    return sorted(p for p, f in decor.fixtures_of(dungeon).items() if f == fid)


def silence_gong(dungeon, pos) -> bool:
    """The hero lifts the gong down: it will not sound. True if it hung."""
    if not gong_hangs(dungeon, pos):
        return False
    dungeon.__dict__.setdefault('fixture_state', {})[tuple(pos)] = 'spent'
    return True


def beat_gong(m, monsters, player, dungeon, rng=random) -> int:
    """``m`` has just seen the hero for the first time. If it is of the
    gong's families and stands within reach of a gong still hanging, it
    beats it: every creature of its family the boom reaches is roused to
    him (a sleeper wakes as to any loud noise; the Hand of Glory keeps
    sleepers asleep). Once: the gong is spent. Returns how many it roused."""
    g = gong_rules()
    if dungeon is None or m is None or not g:
        return 0
    fam = getattr(m, 'family', None)
    if fam not in (g.get('families') or ()):
        return 0
    import kind_data
    if (kind_data.named(m) or m.has_effect('sleeping') or m.has_effect('feared')
            or m.has_effect('silenced')):
        return 0
    reach = int(g.get('reach', 8))
    near = [p for p in gongs(dungeon) if gong_hangs(dungeon, p)
            and max(abs(p[0] - m.x), abs(p[1] - m.y)) <= reach]
    if not near:
        return 0
    gx, gy = min(near, key=lambda p: (max(abs(p[0] - m.x), abs(p[1] - m.y)), p))
    dungeon.__dict__.setdefault('fixture_state', {})[(gx, gy)] = 'spent'
    import senses
    import sleepers
    radius = int(g.get('radius', 24))
    heard = senses.sound_map(dungeon, gx, gy, radius)
    n = 0
    for o in monsters or ():
        if o is m or not senses._listens(o) or getattr(o, 'family', None) != fam:
            continue
        if kind_data.named(o) or (o.x, o.y) not in heard:
            continue
        if o.has_effect('sleeping') and sleepers.factor(player, 'take') <= 0:
            continue
        senses.rouse(o, player.x, player.y)
        n += 1
    import ai_lines
    ai_lines.say(m, ai_lines.fill(m, g.get('line', '')), str(g.get('line_unseen', '') or ''))
    return n

"""Clan Marks (Brandon, 2026-11-27): the family that holds a floor leaves marks
on it the hero can see, read and learn (src/clan_marks.py,
src/game_clan_marks.py, data/clan_marks.json).

* every family that can hold a floor has marks: signs, traps, a room, a
  stash, its Observe lines and a Hunter tier that shows its traps;
* the marks land only on a floor the clan really holds, and only its own;
* the same seed lays the same marks, in every process;
* the Hunter tier shows the clan's traps in sight (goblinkin's Trap-Wise does
  what its name says), Recognise names a mark and Forewarned tells its traps;
* the war camp's gong rouses the camp, and the hero can lift it down;
* a clan's own marks never catch its own kind, and its traps meet the hero's
  ward against the family;
* nothing scales with the floor number.
"""
import collections
import json
import os
import random
import subprocess
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'balance'))

import pygame  # noqa: E402
import pytest  # noqa: E402

import clan_marks  # noqa: E402
import decor  # noqa: E402
import family_lore  # noqa: E402
import hazards  # noqa: E402

SPECIAL_ROOMS = {'treasury', 'library', 'shrine', 'monster_den', 'zoo', 'beehive', 'graveyard',
                 'barracks', 'swamp', 'throne_room'}
# Trap kinds the hero's trap code knows by name (Game._check_floor_trap);
# any other must say what it does through an 'effect' or its damage.
KNOWN_TYPES = {'pit', 'arrow', 'alarm', 'acid', 'teleport', 'fire', 'sleep_gas', 'bear_trap',
               'squeaky_board', 'rust', 'polymorph', 'snare', 'caltrop'}
ENV = os.path.join(ROOT, 'assets', 'tiles', 'env')


def _no_bones(monkeypatch):
    import bones
    monkeypatch.setattr(bones, 'load_bones', lambda *a, **k: None)


def _holders() -> set:
    """Every family that can hold an ordinary floor somewhere in the dungeon
    (hazards.pick_clan's own test)."""
    import tier_census
    return set(tier_census.clan_reach())


def _build(level, seed, clan=None):
    """One ordinary floor, built as the game builds it (LevelManager.generate),
    optionally held by ``clan`` (the QA key's path)."""
    import items
    from level_manager import LevelManager
    items.bind_unique_registry(set())
    random.seed(seed)
    lm = LevelManager()
    if clan:
        lm._qa_force_clan = clan
    return lm.generate(level)


# ---------------------------------------------------------------------------
# The data
# ---------------------------------------------------------------------------

def test_every_family_that_can_hold_a_floor_has_marks():
    can = _holders()
    assert len(can) >= 18, sorted(can)
    never = set(decor.config()['clans']['never'])
    every = set(decor.config()['clan_lines'])
    assert can <= set(clan_marks.families())
    # Every family the clan lines name (all but legend and celestials) has
    # marks, even one that cannot hold a floor today (the gorgons).
    assert every - never <= set(clan_marks.families())
    assert not (set(clan_marks.families()) & never)


def test_the_marks_data_is_whole():
    fx = decor.fixture_defs()
    kinds = clan_marks.data()['trap_kinds']
    used_kinds = set()
    for fid, spec in clan_marks.families().items():
        assert spec.get('seat_name') and spec.get('named') and spec.get('warn'), fid
        assert spec.get('trap_words') and spec.get('hunter_line') and spec.get('bestiary'), fid
        assert spec.get('journal'), fid
        assert spec.get('seat'), f'{fid}: no signs in its seat'
        for piece in spec['seat']:
            assert piece['id'] in fx, (fid, piece)
            assert piece.get('at', 'open') in ('centre', 'ring', 'cluster', 'wall', 'stand', 'open',
                                               'patch', 'doorway'), (fid, piece)
        for piece in spec.get('about') or ():
            assert piece['id'] in fx, (fid, piece)
            assert piece.get('where') in ('doorway', 'corridor_run', 'scatter', 'rooms'), (fid, piece)
        assert spec.get('traps'), f'{fid}: no traps of its own make'
        for tid, w in spec['traps'].items():
            assert tid in kinds and float(w) > 0, (fid, tid)
            used_kinds.add(tid)
        assert spec.get('room') in SPECIAL_ROOMS | {None}, (fid, spec.get('room'))
        st = spec.get('stash') or {}
        assert st, f'{fid}: keeps nothing'
        assert set(st) <= {'coin', 'treasure', 'gear', 'food', 'scrolls', 'bed'}, (fid, st)
        if st.get('bed'):
            assert st['bed'] in fx, fid
        # Its Hunter tier shows its traps (goblinkin's Trap-Wise and each
        # family's equivalent), and says so in its own text.
        hunter = family_lore.family(fid)['tiers'][3]['abilities'][0]
        assert any(p.get('effect') == 'clan_traps' for p in hunter.get('also') or ()), fid
        assert spec['trap_words'] in hunter['text'] or fid == 'goblinkin', (fid, hunter['text'])
    assert used_kinds == set(kinds), set(kinds) - used_kinds
    for tid, t in kinds.items():
        assert t.get('name') and t.get('look') and t.get('message'), tid
        assert t['type'] in KNOWN_TYPES or t.get('effect') or t.get('damage', '0') != '0', tid
        assert os.path.exists(os.path.join(ENV, t['art'] + '.png')), (tid, t['art'])
        if t.get('tint'):
            assert len(t['tint']) == 3, tid


def test_trap_wise_keeps_its_old_parts():
    a = family_lore.family('goblinkin')['tiers'][3]['abilities'][0]
    assert a['name'] == 'Trap-Wise'
    assert a['effect'] == 'save_bonus' and set(a['params']['effects']) == {'feared', 'bleeding'}
    assert [p['effect'] for p in a['also']] == ['no_ambush', 'clan_traps']
    import family_edges
    assert not family_edges.validate(a)


def test_a_clans_marks_never_catch_its_own_kind():
    hz = hazards.data()['hazards']
    for fid, spec in clan_marks.families().items():
        for piece in (spec.get('seat') or []) + (spec.get('about') or []):
            h = hz.get(piece['id'])
            if h and h.get('trigger') == 'step' and (h.get('status') or h.get('damage')):
                assert fid in (h.get('spares') or ()), (fid, piece['id'])


def test_the_census_sees_clan_marks_in_every_tier():
    import tier_census
    rows = {r['category']: r for r in tier_census.census()['rows']}
    r = rows['Clan marks (families holding floors)']
    assert r['verdict'] == 'ok', r['counts']


def test_nothing_reads_the_floor_number():
    """LORE, NOT FLOOR: the marks take nothing from the floor number but what
    the floor already gives (its spawn pool, its loot pools, the economy's
    share of its income)."""
    src = open(os.path.join(ROOT, 'src', 'clan_marks.py'), encoding='utf-8').read()
    import re
    assert not re.search(r'level\s*[*/+-]\s*\d|\d\s*[*/]\s*level|level\s*//', src)
    assert 'dungeon.level' not in src


# ---------------------------------------------------------------------------
# On the floor
# ---------------------------------------------------------------------------

def test_marks_land_only_on_a_floor_the_clan_holds(monkeypatch):
    _no_bones(monkeypatch)
    held = unheld = 0
    for seed in range(6):
        for level in (4, 13, 27, 46, 66, 87):
            d, mons, items = _build(level, seed)
            marks = d.__dict__.get('clan_marks') or {}
            made = [t for t in d.traps.values() if t.get('clan_trap')]
            if d.clan_holds:
                held += 1
                assert d.clan and clan_marks.has_marks(d.clan)
                assert marks, (seed, level, d.clan)
                assert set(marks.values()) == {d.clan}
                assert made and all(t['made_by'] == d.clan for t in made)
                assert all(t['clan_trap'] in clan_marks.family(d.clan)['traps'] for t in made)
                lo, hi = clan_marks.rules()['traps']
                assert lo <= len(made) <= hi
                assert d.clan_stash is not None and d.clan_sign
                assert clan_marks.clan_share(d, mons) >= clan_marks.hold_share()
            else:
                unheld += 1
                assert not marks and not made and d.clan_stash is None, (seed, level, d.clan)
                assert not d.clan_sign
    assert held and unheld


def test_the_seat_holds_the_clan_and_nobody_else_takes_it(monkeypatch):
    _no_bones(monkeypatch)
    for fam, level in (('goblinkin', 7), ('giants', 33), ('restless_dead', 55)):
        d, mons, items = _build(level, 4, clan=fam)
        seats = clan_marks.seat_rooms(d)
        assert seats, fam
        first = seats[0]
        inside = [m for m in mons if first.x < m.x < first.x + first.width - 1
                  and first.y < m.y < first.y + first.height - 1]
        assert any(m.family == fam for m in inside), (fam, [m.kind for m in inside])
        band = (d.__dict__.get('band') or {}).get('room')
        assert band is None or tuple(band) not in set(map(tuple, d.clan_seats))
        own = clan_marks.family(fam)['room']
        for (cx, cy), rtype in d.special_rooms.items():
            room = next(r for r in d.rooms if r.center == (cx, cy))
            if clan_marks.is_seat(d, room):
                assert rtype == own, (fam, rtype)


def test_the_special_room_leans_to_the_clan(monkeypatch):
    _no_bones(monkeypatch)
    monkeypatch.setitem(clan_marks.rules(), 'room_lean', 1.0)
    got = collections.Counter()
    for seed in range(12):
        d, mons, items = _build(33, seed, clan='giants')
        got.update(d.special_rooms.values())
    # Whenever the floor made a special room, the first was the giants' own.
    assert got['monster_den'] >= max(1, sum(got.values()) // 2), got


def test_the_same_seed_lays_the_same_marks(monkeypatch):
    _no_bones(monkeypatch)

    def marks(level, fam):
        d, mons, items = _build(level, 9, clan=fam)
        return (sorted(d.clan_marks.items()), sorted((p, str(t)) for p, t in d.traps.items()),
                sorted((p, f) for p, f in decor.fixtures_of(d).items()),
                sorted((str(getattr(i, 'id', '')), i.x, i.y) for i in items))

    for level, fam in ((7, 'goblinkin'), (13, 'vermin'), (45, 'dragons')):
        assert marks(level, fam) == marks(level, fam)


_CHILD = r'''
import json, os, sys, random, hashlib
root, save_dir = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(root, 'src'))
import paths
paths._DEV_SAVE_DIR_OVERRIDE = save_dir
import game_log
game_log._LOG_DIR = save_dir
import items, decor
from level_manager import LevelManager
out = {}
for level, fam in ((7, 'goblinkin'), (13, 'vermin'), (27, 'fair_folk')):
    items.bind_unique_registry(set())
    random.seed(21)
    lm = LevelManager()
    lm._qa_force_clan = fam
    d, mons, its = lm.generate(level)
    print_me = (sorted(d.clan_marks.items()), sorted((p, str(t)) for p, t in d.traps.items()),
                sorted(decor.fixtures_of(d).items()),
                sorted((str(getattr(i, 'id', '')), i.x, i.y) for i in its))
    out[f'{level}/{fam}'] = hashlib.sha1(repr(print_me).encode()).hexdigest()
print('MARKS ' + json.dumps(out, sort_keys=True))
'''


def test_the_marks_are_the_same_in_every_process(tmp_path):
    """Under two string-hash seeds (a set's order changes with it)."""
    res = {}
    for hs in ('0', '7'):
        env = dict(os.environ, PYTHONHASHSEED=hs, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy',
                   PQ_NO_BONES='1')
        sd = tmp_path / f'hs{hs}'
        sd.mkdir()
        p = subprocess.run([sys.executable, '-c', _CHILD, ROOT, str(sd)], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=600)
        line = next((ln for ln in p.stdout.splitlines() if ln.startswith('MARKS ')), None)
        assert p.returncode == 0 and line, p.stderr[-2000:]
        res[hs] = json.loads(line[len('MARKS '):])
    assert res['0'] == res['7']


def test_the_floor_builders_include_clan_marks():
    """The seeded-floor guard reads clan_marks among the floor's builders:
    no generator the operating system seeds."""
    import re
    src = open(os.path.join(ROOT, 'src', 'clan_marks.py'), encoding='utf-8').read()
    assert not re.search(r'\bRandom\(\s*\)', src)
    assert 'from random_streams import' not in src


# ---------------------------------------------------------------------------
# What study pays
# ---------------------------------------------------------------------------

class _Hero:
    def __init__(self, tiers=None):
        self.family_lore_grants = dict(tiers or {})
        self.x = self.y = 0


def test_observe_names_a_mark_at_recognise_and_tells_its_traps_at_forewarned(monkeypatch):
    _no_bones(monkeypatch)
    d, mons, items = _build(7, 3, clan='goblinkin')
    pos = next(p for p in sorted(d.clan_marks) if clan_marks.mark_at(d, *p))
    spec = clan_marks.family('goblinkin')
    assert clan_marks.observe_mark_lines(_Hero(), d, *pos) == []
    assert clan_marks.observe_mark_lines(_Hero({'goblinkin': 1}), d, *pos) == [spec['named']]
    assert clan_marks.observe_mark_lines(_Hero({'goblinkin': 2}), d, *pos) == [spec['named'], spec['warn']]
    # A mark of another family's floor is never read as this one's.
    assert clan_marks.observe_mark_lines(_Hero({'vermin': 5}), d, *pos) == []


def test_the_hunter_tier_shows_the_clans_traps_in_sight(monkeypatch):
    _no_bones(monkeypatch)
    d, mons, items = _build(7, 3, clan='goblinkin')
    mine = clan_marks.clan_traps(d, 'goblinkin')
    assert mine
    # Someone else's trap on the floor (a plain one) stays hidden.
    other = next(p for p in sorted(decor.fixtures_of(d)) if p not in d.traps)
    d.traps[other] = {'type': 'pit', 'damage': '2d6', 'revealed': False}
    sight = set(mine) | {other}
    assert clan_marks.reveal_in_sight(_Hero({'goblinkin': 3}), d, sight) == []
    assert not any(t['revealed'] for t in mine.values())
    away = clan_marks.reveal_in_sight(_Hero({'goblinkin': 4}), d, set())
    assert away == []
    got = clan_marks.reveal_in_sight(_Hero({'goblinkin': 4}), d, sight)
    assert {p for p, _t, _f in got} == set(mine)
    assert all(t['revealed'] for t in mine.values()) and not d.traps[other]['revealed']


def test_trap_wise_shows_a_kobolds_snare_too():
    import packs
    from dungeon import Dungeon, Room, FLOOR, WALL
    tiles = [[FLOOR if 0 < x < 9 and 0 < y < 9 else WALL for x in range(10)] for y in range(10)]
    d = Dungeon(tiles, [Room(0, 0, 10, 10)], 10, 10, 3)

    class Kobold:
        family = 'goblinkin'
        kind = 'kobold'
    t = packs.lay_trap(d, (4, 4), random.Random(1), maker=Kobold())
    assert t['made_by'] == 'goblinkin'
    got = clan_marks.reveal_in_sight(_Hero({'goblinkin': 4}), d, {(4, 4)})
    assert [p for p, _t, _f in got] == [(4, 4)]


def test_a_clans_trap_meets_the_heros_ward_against_the_family():
    import family_edges
    trap = clan_marks.trap_kind('adders_nest')
    trap['made_by'] = 'serpents'
    src = clan_marks.maker(trap, (3, 3))
    hero = _Hero({'serpents': 3})
    assert family_edges.save_bonus(hero, src, 'poisoned', quiet=True) == 1
    assert family_edges.save_bonus(_Hero(), src, 'poisoned', quiet=True) == 0
    ring = clan_marks.trap_kind('fairy_ring_sleep')
    ring['made_by'] = 'fair_folk'
    assert family_edges.save_bonus(_Hero({'fair_folk': 3}), clan_marks.maker(ring), 'sleeping',
                                   quiet=True) == 1


# ---------------------------------------------------------------------------
# The Game's side
# ---------------------------------------------------------------------------

@pytest.fixture
def game(monkeypatch):
    _no_bones(monkeypatch)
    pygame.init()
    screen = pygame.display.set_mode((1, 1))
    from main import Game
    from game_states import STATE_PLAYER
    random.seed(5)
    g = Game(screen, player_name='__test_clan_marks__')
    g.state = STATE_PLAYER
    return g


def _held_floor(g, fam, level):
    g.level_mgr._qa_force_clan = fam
    g.level_mgr._qa_rebuild = level
    g._change_level(level, enter_from_top=True, via='warp')
    assert g.dungeon.clan == fam and g.dungeon.clan_holds
    return g.dungeon


def test_the_game_says_the_hunter_line_once_a_floor(game):
    g = game
    d = _held_floor(g, 'goblinkin', 7)
    g.player.family_lore_grants = {'goblinkin': 4}
    g.visible = set(d.traps)
    before = len(g.msg_log.entries)
    g._clan_marks_turn()
    text = ' '.join(t for t, _k in g.msg_log.entries[before:])
    assert clan_marks.family('goblinkin')['hunter_line'] in text
    lay = next(p for p in sorted(decor.fixtures_of(d)) if p not in d.traps)
    clan_marks.lay_trap(d, lay, 'goblin_snare', 'goblinkin')
    g.visible = {lay}
    mid = len(g.msg_log.entries)
    g._clan_marks_turn()
    text = ' '.join(t for t, _k in g.msg_log.entries[mid:])
    assert clan_marks.family('goblinkin')['hunter_line'] not in text
    assert 'snare' in text and d.traps[lay]['revealed']


def test_observe_on_a_found_trap_and_on_a_sign(game):
    g = game
    d = _held_floor(g, 'vermin', 13)
    g.player.family_lore_grants = {'vermin': 2}
    pos, trap = next(iter(sorted(clan_marks.clan_traps(d, 'vermin').items())))
    assert g._clan_observe_lines(*pos) == [] or not trap['revealed']
    trap['revealed'] = True
    lines = g._clan_observe_lines(*pos)
    assert lines[0].startswith('You see a') and trap['look'] in lines[0]
    assert lines[1] == 'The vermin and spiders set it.'
    sign = next(p for p in sorted(d.clan_marks) if clan_marks.mark_at(d, *p))
    lines = g._clan_observe_lines(*sign)
    assert clan_marks.family('vermin')['warn'] in lines
    assert any(clan_marks.family('vermin')['journal'] == e.get('text') for e in g._chronicle)


def test_the_gong_rouses_the_camp_and_can_be_lifted_down(game):
    g = game
    d = _held_floor(g, 'goblinkin', 7)
    gongs = clan_marks.gongs(d)
    assert gongs, 'a war camp hangs its gong'
    gx, gy = gongs[0]
    from monster import Monster
    import json as _json
    from paths import data_path
    defs = _json.load(open(data_path('data', 'monsters.json'), encoding='utf-8'))
    near = [(gx + dx, gy + dy) for dx in range(-3, 4) for dy in range(-3, 4)
            if d.is_walkable(gx + dx, gy + dy)]
    occ = {(m.x, m.y) for m in g.monsters}
    near = [t for t in near if t not in occ and t != (g.player.x, g.player.y)]
    lookout = Monster({**defs['goblin'], 'id': 'goblin'}, *near[0])
    sleeper = Monster({**defs['orc_warrior'], 'id': 'orc_warrior'}, *near[1])
    rat = Monster({**defs['giant_rat'], 'id': 'giant_rat'}, *near[2])
    for m in (lookout, sleeper, rat):
        m._aware = False
        m._alerted = False
    g.monsters += [lookout, sleeper, rat]
    n = clan_marks.beat_gong(lookout, g.monsters, g.player, d)
    assert n >= 1 and sleeper._alerted and not rat._alerted
    assert not clan_marks.gong_hangs(d, (gx, gy))
    assert clan_marks.beat_gong(lookout, g.monsters, g.player, d) == 0     # once
    # A gong the hero lifted down never sounds.
    d.fixture_state.pop((gx, gy), None)
    turn = g.turn_count
    assert g._clan_mark_bump(gx, gy)
    assert not clan_marks.gong_hangs(d, (gx, gy)) and g.turn_count > turn
    assert clan_marks.beat_gong(sleeper, g.monsters, g.player, d) == 0


def test_a_spider_walks_its_own_web(game):
    g = game
    d = _held_floor(g, 'vermin', 13)
    webs = sorted(p for p, f in decor.fixtures_of(d).items() if f == 'web_strand')
    assert webs
    from monster import Monster
    import json as _json
    from paths import data_path
    defs = _json.load(open(data_path('data', 'monsters.json'), encoding='utf-8'))
    spider = Monster({**defs['cave_spider'], 'id': 'cave_spider'}, *webs[0])
    g._hazard_step_monster(spider)
    assert not spider.has_effect('immobilized')
    assert decor.fixture_at(d, *webs[0]) == 'web_strand'          # not torn
    goblin = Monster({**defs['goblin'], 'id': 'goblin'}, *webs[0])
    g._hazard_step_monster(goblin)
    assert goblin.has_effect('immobilized')


def test_the_bestiary_page_says_what_the_family_leaves(game):
    g = game
    g.player.family_lore_grants = {'dragons': 1}
    text = ' '.join(str(t) for t, _c, _f in g._family_page_lines('dragons'))
    assert 'On Their Floors' in text and clan_marks.bestiary_line('dragons') in text
    g.player.family_lore_grants = {}
    text = ' '.join(str(t) for t, _c, _f in g._family_page_lines('dragons'))
    assert 'On Their Floors' not in text


def test_the_qa_key_stages_the_next_clan(game):
    g = game
    g.player.qa_tools = True
    g._change_level(13, enter_from_top=True, via='warp')
    seen = []
    for _ in range(3):
        g._qa_clan_marks()
        assert g.dungeon.clan_holds and g.dungeon.clan_marks
        seen.append(g.dungeon.clan)
    assert len(set(seen)) == 3
    assert seen[0] in g._qa_clan_order(13)[:len(_holders())]


def test_the_help_page_tells_of_the_floors_clan():
    d = json.load(open(os.path.join(ROOT, 'data', 'ui', 'monster_ways.json'), encoding='utf-8'))
    sec = next(s for s in d['sections'] if s['heading'] == "The floor's clan")
    text = ' '.join(sec['paragraphs'])
    assert 'Hunter' in text and 'gong' in text and '(O)' in text


def test_a_held_floor_keeps_its_marks_through_a_save(monkeypatch):
    import pickle
    _no_bones(monkeypatch)
    d, mons, items = _build(13, 2, clan='vermin')
    back = pickle.loads(pickle.dumps(d))
    assert back.clan_holds and back.clan == 'vermin'
    assert back.clan_marks == d.clan_marks and back.clan_seats == d.clan_seats
    assert {p: t.get('made_by') for p, t in back.traps.items()} == \
        {p: t.get('made_by') for p, t in d.traps.items()}
    # A floor saved before Clan Marks reads as one no clan holds.
    from dungeon import Dungeon
    old = Dungeon.__new__(Dungeon)
    old.__dict__.update({k: v for k, v in d.__dict__.items()
                         if not k.startswith('clan') and k != '_qa_hold'})
    assert clan_marks.holder(old) is None and clan_marks.seat_rooms(old) == []
    assert clan_marks.mark_at(old, 1, 1) is None


def test_the_release_build_carries_the_data():
    spec = open(os.path.join(ROOT, 'PhilosophersQuest.spec'), encoding='utf-8').read()
    assert "'data/clan_marks.json'" in spec


def test_a_war_band_never_camps_in_the_clans_seat(monkeypatch):
    import war_bands
    _no_bones(monkeypatch)
    monkeypatch.setitem(war_bands.data(), 'chance', 1.0)
    camped = 0
    for seed in range(8):
        d, mons, items = _build(25, seed, clan='mortals')
        band = (d.__dict__.get('band') or {}).get('room')
        if band is None:
            continue
        camped += 1
        assert tuple(band) not in set(map(tuple, d.clan_seats)), seed
    assert camped

"""The stronger half of a tier is "+", and the Ring of Regeneration costs food
(2026-11-27).

Brandon, play-testing 3.7.0, found a "Ring of Greater Regeneration I" on an
early floor: "a really weird convention... Greater and a numeric modifier?
and it's just tier 1, too! this seems too powerful... constant healing?"

* Names: a ring, an amulet or an armour enchantment at an even level is its
  tier's stronger half, "II+" (enchantments.tier_mark); "Greater" is gone
  from every name, and old saves take today's name on load (gear_saves).
* Regeneration's price: what the ring mends runs the hunger clock on by the
  turns rest would take to mend as much (data/ring_kinds.json
  'hunger_turns_per_bar'), at the same pace as all hunger (Sustained, a Ring
  of Sustenance), and on an empty belly it cannot mend (rings.regen_mend).
"""
import copy
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

import pygame  # noqa: E402
import pytest  # noqa: E402

pygame.init()

import enchantments as E  # noqa: E402
import gear_saves  # noqa: E402
import items  # noqa: E402
import rings  # noqa: E402
from floor_curve import HUNGER_EVERY  # noqa: E402
from player import Player  # noqa: E402
from status_effects import REGEN_PERIOD, REGEN_SHARE  # noqa: E402

ACCS = {a.id: a for a in items.load_items('accessory')}


def _ring(kind_id, level, buc='uncursed'):
    tpl = next(a for a in ACCS.values() if getattr(a, 'kind', '') == kind_id)
    r = copy.copy(tpl)
    rings.relevel(r, level)
    r.buc = buc
    return r


def _hero(*worn, hp_share=0.3, max_hp=600):
    p = Player()
    p.accessory_slots = [None] * 4
    p.amulet_slot = None
    p.belt_slot = None
    p.shield = None
    p.armor_slots = [None] * len(items.ARMOR_SLOTS)
    p.status_effects = {}
    for i, r in enumerate(worn):
        p.accessory_slots[i] = r
    if any(getattr(r, 'kind', '') == 'regeneration' for r in worn):
        p.status_effects['regenerating'] = -1
    p.max_hp = max_hp
    p.hp = int(max_hp * hp_share)
    p.sp = p.max_sp
    p._regen_hunger = 0.0
    return p


def _mend_ticks(p, n):
    for _ in range(n * REGEN_PERIOD):
        p.tick_effects()


# ------------------------------------------------------------------ names

def test_no_name_says_greater_and_the_stronger_half_is_a_plus():
    for kid, kind in rings.kinds().items():
        for lv in range(rings.first_level(kind), 11):
            name = rings.display_name(None, kind, lv)
            assert 'Greater' not in name, name
            assert name.endswith('+') == (lv % 2 == 0), name
    for eid, ench in E.data()['enchantments'].items():
        for lv in range(1, 11):
            name = E.display_name(ench, lv)
            assert 'Greater' not in name, (eid, name)
            assert name.endswith('+') == (lv % 2 == 0), name
            assert name.startswith('of ')


def test_the_ring_brandon_found_is_regeneration_i_plus():
    r = _ring('regeneration', 2)
    assert r.name == 'Ring of Regeneration I+'
    assert r.quiz_tier == 1
    assert _ring('wisdom', 6).name == 'Amulet of Wisdom III+'
    assert E.display_name(E.get('the_hair_shirt'), 6) == 'of the Hair Shirt III+'


def test_an_old_saves_ring_takes_todays_name_and_line():
    r = _ring('regeneration', 2)
    r.name = 'Ring of Greater Regeneration I'           # as 3.7.0 made it
    r.special = 'Mends about 14% of your health every hundred turns.'
    assert gear_saves.refresh_kind(r)
    assert r.name == 'Ring of Regeneration I+'
    assert 'hungry' in r.special


def test_an_old_saves_enchanted_piece_takes_todays_name():
    helm = items.instantiate_armor('steel_helm', 'damascus_steel', level=4, ench_id='iron_will')
    assert helm.name.endswith(' of Iron Will II+')
    base = helm.name[:-len(' of Iron Will II+')]
    helm.name = f"{base} of Greater Iron Will II"         # a 3.7.0 piece
    gear_saves.enchant_common(helm)
    assert helm.name == f"{base} of Iron Will II+"
    gear_saves.enchant_common(helm)                      # every load: the same
    assert helm.name == f"{base} of Iron Will II+"


def test_a_named_pieces_card_line_says_the_plus_once():
    helm = next(a for a in items.load_items('armor') if a.id == 'helm_of_hades')
    line = E.card_line(helm)
    assert line.startswith('Night Eyes V+: ') and line.count('Night Eyes') == 1
    helm.ench_line = helm.ench_line.replace('Night Eyes V+:', 'Night Eyes V:')   # an older line
    assert E.card_line(helm).count('Night Eyes') == 1


# ----------------------------------------------------------- the price

def test_the_card_says_the_price_in_plain_words():
    r = _ring('regeneration', 1)
    assert 'hungry about twice as fast' in r.special
    assert 'empty belly' in r.special
    assert 'four and a half times' in _ring('regeneration', 10).special


def test_what_the_ring_mends_costs_what_rest_would():
    """Rest mends a fiftieth of the bar every 20 turns, one point of hunger
    every HUNGER_EVERY of them: a whole bar is 1,000 turns of hunger. The
    ring owes the same for what it mends."""
    for lv in (1, 6, 10):
        p = _hero(_ring('regeneration', lv))
        before = p.hp
        _mend_ticks(p, 10)
        mended = p.hp - before
        assert mended > 0
        assert p._regen_hunger == pytest.approx(mended / p.max_hp * 1000, rel=0.02)


def test_the_owed_clock_drains_at_the_hunger_pace():
    p = _hero(_ring('regeneration', 5))
    p._regen_hunger = 10.0
    assert rings.regen_hunger_due(p, HUNGER_EVERY) == 3
    assert p._regen_hunger == pytest.approx(1.0)
    p._regen_hunger = 10.0
    assert rings.regen_hunger_due(p, 2 * HUNGER_EVERY) == 1      # Sustained: half
    assert p._regen_hunger == pytest.approx(4.0)


def test_sustenance_beside_it_slows_its_price():
    p = _hero(_ring('regeneration', 5), _ring('sustenance', 9))
    slow = rings.hunger_interval(p, HUNGER_EVERY)
    assert slow > HUNGER_EVERY
    p._regen_hunger = 120.0
    assert rings.regen_hunger_due(p, slow) < 120 // HUNGER_EVERY


def test_on_an_empty_belly_it_cannot_mend_and_costs_nothing():
    p = _hero(_ring('regeneration', 9))
    p.sp = 0
    before = p.hp
    _mend_ticks(p, 5)
    assert p.hp == before
    assert not p._regen_hunger
    p._regen_hunger = 30.0
    assert rings.regen_hunger_due(p, HUNGER_EVERY) == 0         # never starves him faster
    assert rings.regen_share(p) == 0.0


def test_a_second_ring_of_the_kind_is_no_free_mending():
    p = _hero(_ring('regeneration', 1), _ring('regeneration', 1))
    share, charged = rings.regen_mend(p, REGEN_SHARE)
    assert charged == pytest.approx(share)


def test_without_the_ring_regenerating_is_free():
    p = _hero()
    p.status_effects['regenerating'] = 30                     # a potion's
    before = p.hp
    _mend_ticks(p, 3)
    assert p.hp > before
    assert not getattr(p, '_regen_hunger', 0)


@pytest.fixture
def game(monkeypatch, tmp_path):
    import bones
    import save_system
    from game_states import STATE_PLAYER
    from main import Game
    monkeypatch.setenv('PQ_NO_BONES', '1')
    monkeypatch.setattr(save_system, '_save_path', lambda name: str(tmp_path / f'save_{name}.pkl'))
    monkeypatch.setattr(bones, 'save_bones', lambda *a, **k: None)
    g = Game(pygame.display.set_mode((1, 1)), player_name='__regen_price__', secret_build=None)
    g.monsters = []
    g.pets = []
    g.state = STATE_PLAYER
    return g


def test_the_game_drains_what_the_ring_owes(game):
    p = game.player
    p.status_effects.pop('sustained', None)
    p.sp = p.max_sp
    game._sp_drain_tick = 1                    # the next tick is not a base one
    p._regen_hunger = 4.0 * HUNGER_EVERY       # four points owed
    game._tick_sp()
    assert p.sp == p.max_sp - 4
    assert p._regen_hunger == pytest.approx(0.0)

"""The 2026-11-27 play-test's two layout changes.

1. Quiz answers stand in ONE line in the order of the number keys: maths in
   one row, every other subject in one column (the 2 x 2 grid folded the key
   row 1-4 into a square and players lost the order). A Blinded hero's arrows
   step the light one card.
2. The quick picker is one line per entry, and the spell menu (M) stands in
   groups by what a spell does, each spell on the letter it keeps for the run,
   Tab jumping a group, the menu opening on the spell last cast.

These drive a real headless Game where the behaviour is the Game's.
"""
import os
import pickle
import random
import sys
from types import SimpleNamespace

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PQ_NO_BONES', '1')
ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'src'))

import pygame  # noqa: E402
import pytest  # noqa: E402

pygame.init()

import items  # noqa: E402
import picker_rows  # noqa: E402
import quiz_sight  # noqa: E402
import spell_groups  # noqa: E402
from spells import LEARNABLE_SPELLS  # noqa: E402

_SCREEN = None


def _screen():
    global _SCREEN
    if _SCREEN is None:
        _SCREEN = pygame.display.set_mode((1280, 720))
    return _SCREEN


def _game():
    from main import Game
    from game_states import STATE_PLAYER
    random.seed(7)
    items.bind_unique_registry(set())
    g = Game(_screen(), player_name='__test_answer_line__')
    g.monsters = []
    g.state = STATE_PLAYER
    return g


def _press(g, key, uni='', shift=False):
    pygame.key.set_mods(pygame.KMOD_LSHIFT if shift else 0)
    try:
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=uni,
                                          mod=pygame.KMOD_LSHIFT if shift else 0,
                                          scancode=0))
    finally:
        pygame.key.set_mods(0)


@pytest.fixture(scope='module')
def game():
    return _game()


def _qe(subject, choices, question="Which one is right?"):
    from quiz_engine import QuizMode
    return SimpleNamespace(
        mode=QuizMode.THRESHOLD, subject=subject, confused_order=None,
        current_question={'question': question, 'choices': list(choices),
                          'answer': choices[0]})


# ---------------------------------------------------------------- the quiz

def test_maths_answers_stand_in_one_row_in_key_order(game):
    game.combat_target = None
    L = game._quiz_layout(_qe('math', ['12', '7', '8', '17']))
    rects = L['choice_rects']
    assert L['as_row'] is True and len(rects) == 4
    assert len({r.y for r in rects}) == 1                       # one row
    assert [r.x for r in rects] == sorted(r.x for r in rects)   # 1 to 4, left to right
    assert all(b.x > a.right for a, b in zip(rects, rects[1:]))  # no overlap
    assert len({r.w for r in rects}) == 1


def test_every_other_subject_stands_in_one_column(game):
    game.combat_target = None
    for subject in ('geography', 'philosophy', 'science', 'history', 'theology'):
        L = game._quiz_layout(_qe(subject, [
            'Anyone dreaming feels that very same certainty, so the feeling cannot tell',
            'Certainty is only a strong emotion', 'A one-horned unicorn', 'Mercury']))
        rects = L['choice_rects']
        assert L['as_row'] is False, subject
        assert len({r.x for r in rects}) == 1, subject          # one column
        assert all(b.y > a.bottom for a, b in zip(rects, rects[1:])), subject  # 1 to 4 down
        # Each answer has the panel's whole width.
        assert rects[0].w == L['bw'] - 2 * L['inset'], subject


def test_a_maths_answer_too_wide_for_a_quarter_takes_the_column(game):
    game.combat_target = None
    L = game._quiz_layout(_qe('math', ['the number of apples left in the basket after lunch',
                                       '7', '8', '17']))
    assert L['as_row'] is False


def test_a_fifth_card_extends_the_row(game):
    game.combat_target = None
    L = game._quiz_layout(_qe('math', ['0', '2', '8', '17', '7']))
    assert L['as_row'] is True and len(L['choice_rects']) == 5
    assert len({r.y for r in L['choice_rects']}) == 1


def test_the_blinded_light_steps_one_card_for_any_arrow():
    assert quiz_sight.move_light(0, 1, 0, 4) == 1     # right
    assert quiz_sight.move_light(0, 0, 1, 4) == 1     # down: one card, not a row of two
    assert quiz_sight.move_light(0, 0, -1, 4) == 3    # up from the first: round to the last
    assert quiz_sight.move_light(3, -1, 0, 4) == 2
    assert quiz_sight.move_light(1, 0, 1, 4, skip=2) == 3   # never on a faded false answer


# ---------------------------------------------------------------- the picker

def test_group_headers_come_before_each_group_and_are_never_chosen():
    entries = [{'name': 'a', 'group': 'Attack'}, {'name': 'b', 'group': 'Attack'},
               {'name': 'c', 'group': 'Hinder'}, {'name': 'd'}]
    rows = picker_rows.display_rows(entries)
    assert rows == [('group', 'Attack'), ('entry', 0), ('entry', 1),
                    ('group', 'Hinder'), ('entry', 2), ('entry', 3)]
    assert picker_rows.row_of(rows, 2) == 4


def test_scrolling_up_brings_a_groups_header_with_its_first_spell():
    entries = ([{'name': str(i), 'group': 'Attack'} for i in range(10)]
               + [{'name': str(i), 'group': 'Hinder'} for i in range(10)])
    rows = picker_rows.display_rows(entries)
    top = picker_rows.window(rows, 19, 6, 0)            # at the bottom
    assert top == len(rows) - 6
    top = picker_rows.window(rows, 10, 6, top)          # up to Hinder's first
    assert rows[top] == ('group', 'Hinder')


def test_tab_stops_are_each_groups_first_entry_round_the_ends():
    entries = [{'group': 'A'}, {'group': 'A'}, {'group': 'B'}, {'group': 'C'}, {'group': 'C'}]
    assert picker_rows.group_starts(entries) == [0, 2, 3]
    assert picker_rows.next_group(entries, 1) == 2
    assert picker_rows.next_group(entries, 4) == 0          # round to the first
    assert picker_rows.next_group(entries, 0, -1) == 3      # Shift+Tab from the first


def test_the_pane_cuts_a_detail_at_each_bar():
    assert picker_rows.detail_lines({'detail': 'Charges: 3/5 | Fires a bolt.'}) == \
        ['Charges: 3/5', 'Fires a bolt.']
    assert picker_rows.detail_lines({'detail': 'x', 'full_detail': 'a | b'}) == ['a', 'b']


# ---------------------------------------------------------------- the spell menu

def test_every_spell_family_has_a_group_and_every_group_is_listed():
    d = spell_groups.data()
    groups = set(d['groups'])
    families = {s.get('spell_family') for s in LEARNABLE_SPELLS.values()}
    missing = sorted(f for f in families if f not in d['families'])
    assert not missing, f"spell families with no group: {missing}"
    assert set(d['families'].values()) <= groups
    assert set(d['spells'].values()) <= groups
    assert set(d['spells']) <= set(LEARNABLE_SPELLS), "a group for a spell that does not exist"
    assert d['groups'] == ['Attack', 'Hinder', 'Protect and Heal', 'Find and Know', 'Move']


def test_spells_stand_in_group_order_then_family_then_tier():
    sids = ['blink_spell', 'heal_spell' if 'heal_spell' in LEARNABLE_SPELLS else 'cure_light_wounds_spell',
            'sleep_spell', 'fireball_spell', 'fire_spark_spell', 'mapping_spell']
    sids = [s for s in sids if s in LEARNABLE_SPELLS]
    order = spell_groups.ordered(sids)
    gi = [spell_groups.groups().index(spell_groups.group_of(s)) for s in order]
    assert gi == sorted(gi)
    assert order.index('fire_spark_spell') < order.index('fireball_spell')   # tier 1 before 3


def test_a_spell_keeps_its_letter_as_more_are_learned_and_past_z():
    p = SimpleNamespace(known_spells={}, spell_letters={})
    sids = list(LEARNABLE_SPELLS)
    p.known_spells[sids[0]] = 1
    p.known_spells[sids[1]] = 1
    spell_groups.sync_letters(p)
    first = dict(p.spell_letters)
    assert first == {sids[0]: 'a', sids[1]: 'b'}
    for s in sids[2:60]:
        p.known_spells[s] = 1
    spell_groups.sync_letters(p)
    assert {k: p.spell_letters[k] for k in first} == first     # kept
    assert p.spell_letters[sids[26]] == 'A'                    # a-z, then A-Z
    assert len(p.spell_letters) == 52                          # 52 letters, no more
    assert sids[52] not in p.spell_letters


def test_letters_survive_a_save_and_old_saves_get_the_old_order():
    from player import Player
    p = Player()
    sids = list(LEARNABLE_SPELLS)[:3]
    for s in sids:
        p.known_spells[s] = 1
    spell_groups.sync_letters(p)
    p.last_spell_cast = sids[1]
    q = pickle.loads(pickle.dumps(p))
    assert q.spell_letters == p.spell_letters and q.last_spell_cast == sids[1]
    # An old save (no letters, no last cast): letters in the order learned,
    # the a-z the old menu showed.
    state = p.__dict__.copy()
    state.pop('spell_letters')
    state.pop('last_spell_cast')
    old = Player.__new__(Player)
    old.__setstate__(state)
    assert old.spell_letters == {} and old.last_spell_cast is None
    spell_groups.sync_letters(old)
    assert [old.spell_letters[s] for s in sids] == ['a', 'b', 'c']


def test_letter_keys_a_to_z_and_shift_for_capitals():
    assert spell_groups.letter_for_key(pygame.K_c, False) == 'c'
    assert spell_groups.letter_for_key(pygame.K_c, True) == 'C'
    assert spell_groups.letter_for_key(pygame.K_TAB, False) is None


def _learn(g, sids):
    g.player.known_spells.clear()
    g.player.spell_letters = {}
    g.player.last_spell_cast = None
    for s in sids:
        g.player.known_spells[s] = LEARNABLE_SPELLS[s]['mp_cost']
    g.player.max_mp = g.player.mp = 99


def test_m_groups_the_spells_and_tab_jumps_a_group():
    from game_states import STATE_SPELL_MENU
    g = _game()
    _learn(g, ['mapping_spell', 'fire_spark_spell', 'sleep_spell', 'fireball_spell'])
    _press(g, pygame.K_m, 'm')
    assert g.state == STATE_SPELL_MENU
    assert g.spell_menu_items == ['fire_spark_spell', 'fireball_spell', 'sleep_spell',
                                  'mapping_spell']
    assert g._spell_sel == 0
    _press(g, pygame.K_TAB)
    assert g.spell_menu_items[g._spell_sel] == 'sleep_spell'        # Hinder
    _press(g, pygame.K_TAB)
    assert g.spell_menu_items[g._spell_sel] == 'mapping_spell'      # Find and Know
    _press(g, pygame.K_TAB)
    assert g._spell_sel == 0                                         # round to Attack
    _press(g, pygame.K_TAB, shift=True)
    assert g.spell_menu_items[g._spell_sel] == 'mapping_spell'      # Shift+Tab: back


def test_a_spells_letter_casts_it_wherever_it_stands(monkeypatch):
    g = _game()
    _learn(g, ['mapping_spell', 'fire_spark_spell'])      # learned in this order
    _press(g, pygame.K_m, 'm')
    # mapping was learned first: it is 'a', though it stands second.
    assert g.player.spell_letters == {'mapping_spell': 'a', 'fire_spark_spell': 'b'}
    cast = []
    monkeypatch.setattr(g, '_invoke_spell', lambda sid: cast.append(sid))
    _press(g, pygame.K_a, 'a')
    assert cast == ['mapping_spell']


def test_shift_letter_casts_a_spell_past_z(monkeypatch):
    g = _game()
    sids = list(LEARNABLE_SPELLS)[:28]
    _learn(g, sids)
    _press(g, pygame.K_m, 'm')
    assert g.player.spell_letters[sids[27]] == 'B'
    cast = []
    monkeypatch.setattr(g, '_invoke_spell', lambda sid: cast.append(sid))
    _press(g, pygame.K_b, 'B', shift=True)
    assert cast == [sids[27]]


def test_m_opens_on_the_spell_last_cast():
    from game_states import STATE_PLAYER, STATE_SPELL_MENU
    g = _game()
    _learn(g, ['fire_spark_spell', 'sleep_spell', 'mage_armor_spell'])
    g._invoke_spell('mage_armor_spell')
    assert g.player.last_spell_cast == 'mage_armor_spell'
    g.state = STATE_PLAYER
    g._open_spell_menu()
    assert g.state == STATE_SPELL_MENU
    assert g.spell_menu_items[g._spell_sel] == 'mage_armor_spell'


def test_the_spell_menu_draws_thirty_spells_at_every_size():
    import layout
    g = _game()
    sids = [s for s, d in LEARNABLE_SPELLS.items() if int(d.get('quiz_tier', 1) or 1) <= 3][:30]
    _learn(g, sids)
    for size in ((1280, 720), (1600, 900), (960, 540)):
        screen = pygame.display.set_mode(size)
        g.screen = screen
        layout.update(*size)
        g.on_resize(*size)
        g._open_spell_menu()
        for sel in (0, 15, 29):
            g._spell_sel = sel
            g._draw_spell_menu()
    global _SCREEN
    _SCREEN = pygame.display.set_mode((1280, 720))
    layout.update(1280, 720)

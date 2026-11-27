"""The encounter review (Brandon, 2026-11-27): the Crying Girl gave her trap
away in her scene and in the price on her option, and seeing through her set
three bandits beside him who all struck first. "Punished for doing the
correct thing? Path needs some real review and work."

* ``loss``: what an outcome takes, never quoted on the option and never
  checked against the purse; the log says what it took;
* ``fight_start``: ambush (the nearest tiles, the close's turn is theirs),
  standoff (a few steps off, no free blow) and caught (unready: the hero's
  first action is his too);
* ``truths`` / ``by_truth``: a lure that is sometimes true, rolled once a run
  from the Road's seed and the tag, the scene and the menu the same in every
  truth;
* the validator's new rules on synthetic encounters, and on all the data.

Encounters are rare and their truths random, so these are logic tests on a
headless Game, not a play-test (CLAUDE.md play-test rule).
"""
import copy
import os
import random
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402
import pytest  # noqa: E402

import encounter_schema as es  # noqa: E402

pygame.init()
_SCREEN = None


def _screen():
    global _SCREEN
    if _SCREEN is None:
        _SCREEN = pygame.display.set_mode((1, 1))
    return _SCREEN


def _game(seed=7, name='__test_encounter_review__'):
    from main import Game
    from game_states import STATE_PLAYER
    random.seed(seed)
    g = Game(_screen(), player_name=name)
    g.monsters = []
    g.dungeon.traps = {}
    g.state = STATE_PLAYER
    g.quiz_engine.is_mastered = lambda *_a, **_k: False
    return g


def _result(success):
    from quiz_engine import QuizResult
    return QuizResult(success=success, score=int(success), correct=int(success), asked=1)


def _crying_girl():
    import economy
    import flavor_encounters
    enc = next(e for e in flavor_encounters.FLAVOR_ENCOUNTERS if e['tag'] == 'flv_crying_bait')
    return economy.price_encounter(enc, 6)


def _seed_for(enc, truth):
    """A Road seed that rolls ``truth`` for ``enc``."""
    return next(s for s in range(10_000) if es.roll_truth(enc, s) == truth)


def _open(g, enc, truth=None):
    """Stand the encounter's figure beside the hero and open its scene."""
    if truth is not None:
        g._road_state()['seed'] = _seed_for(enc, truth)
    g._flavor_encounter_levels = {g.dungeon_level: enc}
    npc = g._spawn_encounter_npc(enc, '_flavor_encounter_tag', g.dungeon_level)
    assert npc is not None
    g._start_flavor_encounter(npc)
    g._npc_show_options()
    return npc


def _choose(g, label):
    for i, opt in g._npc_visible_options():
        if opt['label'] == label:
            g._npc_selected_index = i
            g._npc_selected_option = opt
            g._apply_npc_choice(opt)
            return opt
    raise AssertionError(f'no option {label!r}')


def _foes(g):
    return [m for m in g.monsters if m.alive and m.kind == 'bandit_thug']


def _cheb(g, m):
    return max(abs(m.x - g.player.x), abs(m.y - g.player.y))


# ------------------------------------------------------------------ truths (pure)

TWO = {'tag': 'flv_fixture_lure', 'truths': {'bait': 2, 'genuine': 1}}


def test_truths_of_reads_only_good_weights():
    assert es.truths_of({'truths': {'a': 2, 'b': '1', 'c': 0, '': 3, 'd': 'x'}}) == {'a': 2, 'b': 1}
    assert es.truths_of({}) == {}
    assert es.truths_of(None) == {}


def test_roll_truth_is_stable_and_leaves_the_shared_stream_alone():
    random.seed(99)
    before = random.getstate()
    a = [es.roll_truth(TWO, s) for s in range(200)]
    assert random.getstate() == before
    assert a == [es.roll_truth(TWO, s) for s in range(200)]      # same seed, same truth
    assert set(a) == {'bait', 'genuine'}
    # The weights hold: bait about two times in three.
    share = a.count('bait') / len(a)
    assert 0.55 < share < 0.78
    # Another tag rolls on its own.
    other = dict(TWO, tag='flv_other_lure')
    assert [es.roll_truth(other, s) for s in range(200)] != a
    assert es.roll_truth({'tag': 'one_truth'}, 5) is None


def test_resolve_truth_lays_the_reading_over_the_branch():
    b = {'outcome': 'A club finds you.', 'loss': {'type': 'gold_pct', 'amount': 15},
         'fight': 'bandit_thug', 'deeds': ['met.x'],
         'by_truth': {'genuine': {'outcome': 'Her da is there.', 'loss': None, 'fight': None,
                                  'reward': {'type': 'gold', 'amount': 10}}}}
    g = es.resolve_truth(b, 'genuine')
    assert g['outcome'] == 'Her da is there.' and g['reward'] == {'type': 'gold', 'amount': 10}
    assert 'loss' not in g and 'fight' not in g and 'by_truth' not in g
    assert g['deeds'] == ['met.x']
    assert es.source_branch(g) is b and g.truth == 'genuine'
    assert es.resolve_truth(b, 'bait') is b        # not named: the branch as it is
    assert es.resolve_truth(b, None) is b
    assert b['loss'] == {'type': 'gold_pct', 'amount': 15}   # the data is untouched


def test_option_branches_follow_each_truth_and_karma_reads_them():
    opt = {'quiz': {'subject': 'philosophy'},
           'pass': {'outcome': 'p', 'by_truth': {'genuine': {'karma': 1, 'karma_kind': 'judgment'}}},
           'fail': {'outcome': 'f'}}
    branches = es.option_branches(opt)
    assert branches[0] is opt['pass'] and branches[1] is opt['fail']
    assert len(branches) == 3 and es.source_branch(branches[2]) is opt['pass']
    assert es.max_karma(opt) == 1


def test_truth_condition():
    import deeds
    assert deeds.check({'truth': 'genuine'}, {'truth': 'genuine'})
    assert not deeds.check({'truth': 'genuine'}, {'truth': 'bait'})
    assert deeds.check({'truth': ['bait', 'genuine']}, {'truth': 'bait'})
    assert not deeds.check({'truth': 'bait'}, {})


def test_fight_start_default_and_table():
    assert es.fight_start({}) == 'standoff'
    assert es.fight_start({'fight_start': 'caught'}) == 'caught'
    assert es.fight_start({'fight_start': 'nonsense'}) == 'standoff'
    assert set(es.FIGHT_START_RANGE) == set(es.FIGHT_STARTS) == set(es.FIGHT_START_HOLD)


# ------------------------------------------------------------------ the Crying Girl

def test_the_crying_girl_reads_the_same_in_both_truths():
    """The scene and the menu give nothing away: no tell of the trap in the
    text, no price on the road that leads into it."""
    from npc_encounters import gold_pct_label
    enc = _crying_girl()
    assert set(es.truths_of(enc)) == {'bait', 'genuine'}
    text = enc['text'].lower()
    for tell in ('no tracks', 'clean', 'none of them return', 'boots'):
        assert tell not in text, tell
    labels = {}
    for truth in ('bait', 'genuine'):
        ctx = {'truth': truth}
        assert es.resolve_text(enc, ctx) == enc['text']
        labels[truth] = [o['label'] + gold_pct_label(o.get('cost'), 5000, 6)
                         for _i, o in es.visible_options(enc, ctx)]
    assert labels['bait'] == labels['genuine']
    assert labels['bait'][0] == 'Go with her to help her da'         # no "(480 Gold)"


def test_following_her_into_the_bait(monkeypatch):
    g = _game()
    enc = _crying_girl()
    g.player_gold = 1000
    _open(g, enc, 'bait')
    said = []
    _add = g.add_message
    monkeypatch.setattr(g, 'add_message', lambda text, *a, **k: (said.append(text),
                                                                  _add(text, *a, **k)))
    _choose(g, 'Go with her to help her da')
    assert g.player_gold == 850                                     # 15% of the coin
    assert any('150 gold' in s for s in said)                       # said after, not before
    foes = _foes(g)
    assert len(foes) == 2
    assert all(_cheb(g, m) == 1 for m in foes)                      # an ambush: on him
    assert all(m.__dict__.get('_encounter_held_until') is None for m in foes)


def test_following_her_when_her_da_is_truly_hurt():
    g = _game()
    enc = _crying_girl()
    g.player_gold = 1000
    _open(g, enc, 'genuine')
    _choose(g, 'Go with her to help her da')
    assert g.player_gold > 1000                                     # his few coins
    assert not _foes(g)
    assert 'beam' in g._npc_outcome_text


def test_an_empty_purse_can_still_follow_her():
    """The loss is never checked first: a check would refuse the choice and
    so give the trap away."""
    from npc_encounters import can_pay_cost
    enc = _crying_girl()
    naive = enc['options'][0]
    assert naive.get('cost') is None and naive['loss']['type'] == 'gold_pct'
    g = _game()
    assert can_pay_cost(g.player, naive.get('cost'), 0, 6)[0]
    g.player_gold = 0
    _open(g, enc, 'bait')
    _choose(g, 'Go with her to help her da')
    assert g.player_gold == 0


def test_seeing_through_her_catches_the_men_unready():
    g = _game()
    enc = _crying_girl()
    _open(g, enc, 'bait')
    look = _choose(g, 'Look harder before you go in')
    assert g._npc_pending_option[1] is look
    turn = g.turn_count
    g._npc_quiz_done(_result(True))
    foes = _foes(g)
    naive_foes = sum(n for _m, n in es.fight_entries(enc['options'][0]['fight']))
    assert 0 < len(foes) <= naive_foes                              # never more than the trap
    assert all(m.__dict__.get('_encounter_held_until') == turn + 2 for m in foes)
    assert all(2 <= _cheb(g, m) for m in foes)
    assert 'saved.wren' in {d['id'] for d in g._deeds_reg()['log']}


def test_seeing_true_finds_her_father():
    g = _game()
    enc = _crying_girl()
    _open(g, enc, 'genuine')
    _choose(g, 'Look harder before you go in')

    def held():
        return sum(max(1, int(getattr(i, 'count', 1) or 1)) for i in g.player.inventory)
    pack, gold = held(), g.player_gold
    g._npc_quiz_done(_result(True))
    assert not _foes(g)
    assert held() > pack and g.player_gold > gold                   # his wife's flask, his coins
    assert 'splint' in g._npc_outcome_text


def test_a_failed_look_ends_where_the_trap_does():
    g = _game()
    enc = _crying_girl()
    g.player_gold = 1000
    _open(g, enc, 'bait')
    _choose(g, 'Look harder before you go in')
    g._npc_quiz_done(_result(False))
    assert g.player_gold == 850 and len(_foes(g)) == 2


def test_the_truth_holds_after_walking_away_and_back():
    g = _game()
    enc = _crying_girl()
    g._road_state()['seed'] = _seed_for(enc, 'genuine')
    first = g._encounter_truth(enc)
    st = copy.deepcopy(g._road)                  # what a save keeps
    g._road = st
    assert g._encounter_truth(enc) == first == 'genuine'


def test_the_qa_key_sets_each_lure_down_in_each_truth():
    """Titivillus's Shift+J: the Crying Girl first, once in each truth."""
    g = _game()
    steps = g._qa_lure_steps()
    assert steps[:2] == [('flv_crying_bait', 'bait'), ('flv_crying_bait', 'genuine')]
    assert len(steps) == len(set(steps))
    g.player.qa_tools = True
    g._qa_lures()
    g._qa_lures()
    enc = _crying_girl()
    assert g._encounter_truth(enc) == 'genuine'                     # the key's pick holds
    assert any(getattr(m, '_flavor_encounter_tag', None) == 'flv_crying_bait'
               for m in g.monsters if m.alive)


# ------------------------------------------------------------------ fight starts

def _start_fight(g, start, count=3):
    g.monsters = []
    return g._spawn_outcome_fight({'monster_id': 'bandit_thug', 'count': count}, start=start)


def test_an_ambush_lands_beside_him_and_strikes_on_the_close():
    g = _game()
    foes = _start_fight(g, 'ambush')
    assert all(_cheb(g, m) <= 2 for m in foes)
    assert all(m.__dict__.get('_encounter_held_until') is None for m in foes)


def test_a_standoff_squares_up_with_no_free_blow():
    g = _game()
    reach = g._reachable_tiles(g.player.x, g.player.y)
    far = [t for t in reach if 3 <= max(abs(t[0] - g.player.x), abs(t[1] - g.player.y)) <= 5]
    foes = _start_fight(g, 'standoff')
    if len(far) >= 3:
        assert all(3 <= _cheb(g, m) <= 5 for m in foes)
    turn = g.turn_count
    assert all(m._encounter_held_until == turn + 1 for m in foes)
    hp = g.player.hp
    spots = [(m.x, m.y) for m in foes]
    g._advance_turn()                            # the turn the scene closes on
    assert g.player.hp >= hp
    assert [(m.x, m.y) for m in foes] == spots   # they wait it out


def test_caught_unready_they_lose_two_turns():
    g = _game()
    foes = _start_fight(g, 'caught', count=2)
    turn = g.turn_count
    assert all(m._encounter_held_until == turn + 2 for m in foes)
    spots = [(m.x, m.y) for m in foes]
    g._advance_turn()                            # the close
    g._advance_turn()                            # the hero's first action
    assert [(m.x, m.y) for m in foes] == spots
    assert all(not m.__dict__.get('_tracking') for m in foes)   # a backstab still counts


def test_an_outcome_fight_without_a_start_is_a_standoff():
    g = _game()
    g._apply_outcome_deeds({'fight': {'monster_id': 'bandit_thug', 'count': 1}}, 'fx')
    (m,) = _foes(g)
    assert m._encounter_held_until == g.turn_count + 1


# ------------------------------------------------------------------ losses

def test_a_loss_lands_with_the_outcome_and_the_log_says_what(monkeypatch):
    g = _game()
    said = []
    monkeypatch.setattr(g, 'add_message', lambda text, *a, **k: said.append(text))
    g.player_gold = 400
    g._npc_encounter_active = {'tag': 'fx'}
    g._apply_outcome({'outcome': 'A quick hand.', 'loss': {'type': 'gold', 'amount': 60}},
                     is_option=True)
    assert g.player_gold == 340
    assert any('60 gold' in s for s in said)


def test_a_fixed_gold_loss_is_priced_like_any_other_gold():
    import economy
    enc = {'tag': 'fx', 'options': [{'label': 'Go', 'outcome': 'x',
                                     'loss': {'type': 'gold', 'amount': 50},
                                     'by_truth': {'b': {'loss': {'type': 'gold', 'amount': 20}}}}]}
    priced = economy.price_encounter(enc, 5)
    o = priced['options'][0]
    assert o['loss']['amount'] == economy.written_gold(50)
    assert o['by_truth']['b']['loss']['amount'] == economy.written_gold(20)
    assert o['label'] == 'Go'                    # a loss is never quoted


# ------------------------------------------------------------------ the validator

def _base(**over):
    enc = {'tag': 'fx_review', 'name': 'Fixture', 'symbol': '@', 'color': [1, 2, 3],
           'text': 'A man waits by the road.', 'min_level': 3, 'max_level': 9,
           'role': 'story', 'stakes': 'medium',
           'options': [
               {'label': 'Follow him', 'naive': True, 'outcome': 'A club.',
                'loss': {'type': 'gold_pct', 'amount': 10},
                'fight': {'monster_id': 'bandit_thug', 'count': 2}, 'fight_start': 'ambush'},
               {'label': 'Look harder',
                'quiz': {'subject': 'philosophy', 'tier': 2, 'mode': 'threshold',
                         'threshold': 1, 'total_qs': 1},
                'pass': {'outcome': 'You catch them.', 'karma': 1, 'karma_kind': 'judgment',
                         'fight': {'monster_id': 'bandit_thug', 'count': 2},
                         'fight_start': 'caught'},
                'fail': {'outcome': 'A club.', 'loss': {'type': 'gold_pct', 'amount': 10},
                         'fight': {'monster_id': 'bandit_thug', 'count': 2},
                         'fight_start': 'ambush'}},
               {'label': 'Walk on', 'outcome': 'He watches you go.'}]}
    enc.update(over)
    return enc


def _codes(enc):
    from tools.encounters import validate as V
    es.normalise(enc, source='flavor')
    return sorted({i.code for i in V.validate_all([('flavor', enc)])})


def test_the_fixture_is_clean():
    assert _codes(_base()) == []


def test_a_fight_says_how_it_begins():
    enc = _base()
    del enc['options'][0]['fight_start']
    assert 'fight_start' in _codes(enc)
    enc = _base()
    enc['options'][2]['fight_start'] = 'ambush'          # with no fight
    assert 'fight_start' in _codes(enc)


def test_a_gold_price_on_a_road_that_does_not_pay():
    enc = _base()
    enc['options'][0]['cost'] = enc['options'][0].pop('loss')
    assert 'quoted_cost' in _codes(enc)
    enc = _base()
    enc['options'][2]['cost'] = {'type': 'gold', 'amount': 5}
    enc['options'][2]['label'] = 'Toss him a coin and walk on'
    assert 'quoted_cost' not in _codes(enc)


def test_looking_harder_is_never_punished_more():
    enc = _base()
    enc['options'][1]['pass']['fight']['count'] = 3
    enc['options'][1]['pass']['fight_start'] = 'standoff'
    assert 'harsher' in _codes(enc)                      # three to the trap's two
    enc = _base()
    enc['options'][1]['pass']['fight']['count'] = 3      # caught unready: allowed
    assert 'harsher' not in _codes(enc)
    enc = _base()
    enc['options'][1]['fail']['loss']['amount'] = 25
    assert 'harsher' in _codes(enc)                      # a failed look costs more


def test_truths_and_their_readings():
    enc = _base(truths={'bait': 2, 'genuine': 1})
    assert 'truth' in _codes(enc)                        # nothing reads by them
    enc['options'][0]['by_truth'] = {'genuine': {'loss': None, 'fight': None,
                                                 'fight_start': None, 'outcome': 'Her da.'}}
    assert 'harsher' in _codes(copy.deepcopy(enc))   # the failed look still walks into clubs
    enc['options'][1]['fail']['by_truth'] = {'genuine': {'loss': None, 'fight': None,
                                                         'fight_start': None,
                                                         'outcome': 'Her da, after all.'}}
    assert _codes(copy.deepcopy(enc)) == []
    bad = copy.deepcopy(enc)
    bad['options'][0]['by_truth']['genuine']['label'] = 'Other'
    assert 'truth' in _codes(bad)                        # the menu never reads by truth
    bad = copy.deepcopy(enc)
    bad['options'][0]['by_truth']['other'] = {'outcome': 'x'}
    assert 'truth' in _codes(bad)                        # not one of its truths
    bad = copy.deepcopy(enc)
    bad['text_variants'] = [{'when': {'truth': 'genuine'}, 'text': 'A da groans.'}]
    assert 'truth' in _codes(bad)                        # the scene never reads by truth
    ok = copy.deepcopy(enc)
    ok['options'][2]['outcome_variants'] = [{'when': {'truth': 'genuine'}, 'outcome': 'y'}]
    assert _codes(ok) == []


def test_every_reading_obeys_the_harsher_rule():
    enc = _base(truths={'bait': 2, 'genuine': 1})
    enc['options'][0]['by_truth'] = {'genuine': {'loss': None, 'fight': None,
                                                 'fight_start': None, 'outcome': 'Her da.'}}
    enc['options'][1]['fail']['by_truth'] = {'genuine': {'loss': None, 'fight': None,
                                                         'fight_start': None, 'outcome': 'Da.'}}
    assert 'harsher' not in _codes(copy.deepcopy(enc))
    enc['options'][1]['pass']['by_truth'] = {'genuine': {'fight_start': 'standoff'}}
    assert 'harsher' in _codes(enc)                      # two foes where the trap has none


def test_the_data_keeps_the_review_rules():
    """Every shipped encounter: fights say how they begin, no quoted price on
    a road that does not pay, looking is never punished more, truths sound."""
    from tools.encounters import validate as V
    found = [str(i) for i in V.validate_all()
             if i.code in ('fight_start', 'quoted_cost', 'harsher', 'truth')]
    assert found == []

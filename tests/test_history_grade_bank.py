"""The grade-aligned history bank (the 2026-12-24 refresh) keeps its shape.

Brandon, 2026-11-16 and 12-24: tier is school grade (T1 5th ... T5 9th). The
bank is 1,000 questions, exactly 200 a tier, built in one-tier units (a people,
a war, an idea, a life) from a grade-by-grade curriculum map
(bankbuild/history_refresh/), like science, philosophy, animal and geography
before it. T1 is mostly the United States, T2 the ancient world, T3 the Middle
Ages to about 1750, T4 the United States to 1914, T5 the world since 1789,
through 2016. These checks stop the bank drifting back into "every tier feels
the same":
  * 200 questions a tier;
  * every topic is a unit of units.json, all its questions sit in that unit's
    one tier, and no unit is left thinner than 6 questions by the pick;
  * every unit names at least one line of its own grade in the curriculum map;
  * no unit keys the same answer twice;
  * every topic has a teaching card and a title;
  * the United States' share follows the grades (Brandon's ruling 2);
  * a plain date is asked only when it is one "every kid should know" (his
    ruling 3), in its own tier, and once in the bank;
  * a name given with another in brackets is never the only bracketed choice;
and an old save's history record (topics met and read, tier mastery) from the
old bank neither crashes nor shows a blank, nor keeps a mastery it did not
earn on these questions.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
REFRESH = ROOT / 'bankbuild' / 'history_refresh'
QUESTIONS = json.loads((ROOT / 'data' / 'questions' / 'history.json').read_text(encoding='utf-8'))
CARDS = json.loads((ROOT / 'data' / 'question_contexts' / 'history.json').read_text(encoding='utf-8'))
UNITS = {u['id']: u for u in json.loads((REFRESH / 'units.json').read_text(encoding='utf-8'))['units']}
MAP = json.loads((REFRESH / 'curriculum_map.json').read_text(encoding='utf-8'))
LINES = {line['id']: (int(grade), line) for grade, g in MAP['grades'].items() for line in g['lines']}
CONFIG = json.loads((REFRESH / 'config.json').read_text(encoding='utf-8'))
TIER_GRADE = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}

# A choice that is nothing but a date: "1492", "44 BC", "AD 476",
# "1861 to 1865", "December 7, 1941".
_MONTH = (r'(?:January|February|March|April|May|June|July|August|September|'
          r'October|November|December)')
PLAIN_DATE = re.compile(rf'(?:{_MONTH} \d{{1,2}}, )?(?:AD )?\d{{2,4}}(?: BC)?(?: to \d{{4}})?\.?$')
# How each of Brandon's dates starts in the config: "1861-1865 the Civil War".
_LISTED = re.compile(rf'(?:{_MONTH} \d{{1,2}}, )?(?:AD )?\d{{2,4}}(?: BC)?(?:-\d{{4}})?')
ANCHOR_DATES = {int(tier): {_LISTED.match(d).group(0).replace('-', ' to ') for d in dates}
                for tier, dates in CONFIG['anchor_dates'].items() if tier != 'note'}


def _plain_dates():
    return [(q['tier'], q['answer'].strip().rstrip('.'), q['topic']) for q in QUESTIONS
            if PLAIN_DATE.match(q['answer'].strip())]


def test_two_hundred_questions_a_tier():
    assert Counter(q['tier'] for q in QUESTIONS) == {t: 200 for t in range(1, 6)}


def test_every_topic_is_one_unit_in_one_tier():
    tiers = defaultdict(set)
    for q in QUESTIONS:
        tiers[q['topic']].add(q['tier'])
    assert set(tiers) == set(UNITS), sorted(set(tiers) ^ set(UNITS))[:5]
    wrong = {t: (sorted(s), UNITS[t]['tier']) for t, s in tiers.items() if s != {UNITS[t]['tier']}}
    assert not wrong, f'units whose questions are not in the unit\'s one tier: {wrong}'


def test_no_unit_is_left_thin():
    sizes = Counter(q['topic'] for q in QUESTIONS)
    thin = {t: n for t, n in sizes.items() if n < 6}
    assert not thin, f'units under 6 questions: {thin}'


def test_every_unit_names_a_line_of_its_own_grade():
    bad = {}
    for uid, u in UNITS.items():
        grades = {LINES[line][0] for line in u.get('map_lines', []) if line in LINES}
        if TIER_GRADE[u['tier']] not in grades:
            bad[uid] = (u['tier'], u.get('map_lines'))
    assert not bad, f'units with no curriculum line of their grade: {bad}'


def test_no_unit_keys_the_same_answer_twice():
    keys = defaultdict(list)
    for q in QUESTIONS:
        keys[q['topic']].append(q['answer'].strip().lower())
    twice = {t: [a for a, n in Counter(a).items() if n > 1] for t, a in keys.items()}
    assert not {t: a for t, a in twice.items() if a}


def test_every_topic_has_a_card_and_a_title():
    topics = {q['topic'] for q in QUESTIONS}
    missing = sorted(t for t in topics if not str((CARDS.get(t) or {}).get('context_blurb', '')).strip())
    assert not missing, missing[:5]
    assert set(CARDS) == topics, sorted(set(CARDS) ^ topics)[:5]
    assert all(CARDS[t]['title'] == UNITS[t]['title'] for t in topics)


def test_the_united_states_share_follows_the_grades():
    """Brandon, 2026-12-24 (ruling 2): T1 about three in five, T2 none, T3 next
    to none, T4 nearly all, T5 about a quarter."""
    us = Counter(q['tier'] for q in QUESTIONS if UNITS[q['topic']].get('us'))
    share = {t: us[t] / 200 for t in range(1, 6)}
    assert 0.55 <= share[1] <= 0.67, share
    assert share[2] == 0, share
    assert share[3] <= 0.05, share
    assert share[4] >= 0.90, share
    assert 0.18 <= share[5] <= 0.30, share


def test_only_the_dates_every_kid_should_know_are_asked_plain():
    """Brandon, 2026-12-24 (ruling 3): "they need to be truly historical dates
    every kid should know". The list is `anchor_dates` in the config."""
    strays = [d for d in _plain_dates() if d[1] not in ANCHOR_DATES[d[0]]]
    assert not strays, strays


def test_every_date_every_kid_should_know_is_asked_once():
    asked = Counter((t, date) for t, date, _ in _plain_dates())
    wanted = {(t, date) for t, dates in ANCHOR_DATES.items() for date in dates}
    assert set(asked) == wanted, sorted(set(asked) ^ wanted)
    assert not [d for d, n in asked.items() if n > 1]


def test_a_bracketed_name_is_never_alone_among_plain_choices():
    """One bracketed choice among three plain ones gives itself away."""
    alone = [(q['topic'], q['choices']) for q in QUESTIONS
             if sum('(' in c for c in q['choices']) == 1]
    assert not alone, alone[:5]


def test_an_old_save_with_old_history_topics_shows_no_blank():
    import topic_cards
    old = 'history|gorbachev-glasnost-and-perestroika'   # an old-bank ladder, retired
    assert not topic_cards.card('history', old.partition('|')[2])
    new = sorted(UNITS)[0]

    class Hero:
        topics_met = {old, f'history|{new}'}
        topics_read = {old}

    entries = topic_cards.codex_entries(Hero())
    assert [e['_topic'] for e in entries] == [new]
    assert entries[0]['name'] == UNITS[new]['title']


def test_an_old_save_keeps_no_history_mastery_it_did_not_earn():
    from quiz_engine import QuizEngine
    engine = QuizEngine()
    engine.restore_deck_state({'seen': {}, 'retired': {('history', 1): {'An old-bank question?'}},
                               'mastered': [('history', 1)]})
    assert not engine.is_mastered('history', 1)
    assert engine.tier_progress('history', 1) == (0, 200)

"""The grade-aligned geography bank (the 2026-12-16 refresh) keeps its shape.

Brandon, 2026-11-16 and 12-16: tier is school grade (T1 5th ... T5 9th). The
bank is 1,000 questions, exactly 200 a tier, built in one-tier units (a region,
a land or climate idea, a people, a way of mapping) from a grade-by-grade
curriculum map (bankbuild/geography_refresh/), like science, philosophy and
animal before it. Every question carries a hook about its place, the US
follows the grades (most of T4), and no latitude or longitude number is asked
but 0 and 90. These checks stop the bank drifting back into "every tier feels
the same":
  * 200 questions a tier;
  * every topic is a unit of units.json, all its questions sit in that unit's
    one tier, and no unit is left thinner than 6 questions by the pick;
  * every unit names at least one line of its own grade in the curriculum map;
  * no unit keys the same answer twice;
  * every topic has a teaching card and a title;
  * no degree of latitude or longitude other than 0 and 90 in a question, its
    choices or its context, and Taiwan only in the contested-places unit;
  * a name given with its other name in brackets is never the only bracketed
    choice among plain ones;
and an old save's geography record (topics met and read, tier mastery) from
the old bank neither crashes nor shows a blank, nor keeps a mastery it did not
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
REFRESH = ROOT / 'bankbuild' / 'geography_refresh'
QUESTIONS = json.loads((ROOT / 'data' / 'questions' / 'geography.json').read_text(encoding='utf-8'))
CARDS = json.loads((ROOT / 'data' / 'question_contexts' / 'geography.json').read_text(encoding='utf-8'))
UNITS = {u['id']: u for u in json.loads((REFRESH / 'units.json').read_text(encoding='utf-8'))['units']}
MAP = json.loads((REFRESH / 'curriculum_map.json').read_text(encoding='utf-8'))
LINES = {line['id']: (int(grade), line) for grade, g in MAP['grades'].items() for line in g['lines']}
TIER_GRADE = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}
# A latitude or longitude number: degrees with a direction or the word beside
# them ("23.5 degrees north", "15°E", "latitude 40"), or a numbered parallel or
# meridian ("the 38th parallel"). Temperatures, swings and tilts are allowed.
DEGREES = re.compile(
    r'(\d+(?:\.\d+)?)\s*(?:degrees\b|degree\b|°)\s*(?:of\s+)?'
    r'(?:north|south|east|west|latitude|longitude|[NSEW]\b)'
    r'|(?:latitude|longitude)\s+(?:of\s+)?(\d+(?:\.\d+)?)'
    r'|(\d+)(?:st|nd|rd|th)\s+(?:parallel|meridian)', re.I)


def _degree_numbers(text):
    return [(next(g for g in m.groups() if g), text[max(0, m.start() - 30):m.end() + 15])
            for m in DEGREES.finditer(text)]


def test_two_hundred_questions_a_tier():
    assert Counter(q['tier'] for q in QUESTIONS) == {t: 200 for t in range(1, 6)}


def test_every_topic_is_one_unit_in_one_tier():
    tiers = defaultdict(set)
    for q in QUESTIONS:
        tiers[q['topic']].add(q['tier'])
    unknown = sorted(t for t in tiers if t not in UNITS)
    assert not unknown, f'topics that are not units of units.json: {unknown[:5]}'
    split = {t: sorted(s) for t, s in tiers.items() if len(s) > 1}
    assert not split, f'units spread over more than one tier: {split}'
    wrong = {t: (sorted(s), UNITS[t]['tier']) for t, s in tiers.items() if s != {UNITS[t]['tier']}}
    assert not wrong, f'units whose questions are not in the unit\'s tier: {wrong}'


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


def test_no_latitude_or_longitude_number_but_0_and_90():
    """Brandon, 2026-12-16 (ruling 4): degree numbers are out, except 0 and 90."""
    bad = []
    for q in QUESTIONS:
        text = ' '.join([q['question'], q['context'], *q['choices']])
        bad += [(q['topic'], s) for n, s in _degree_numbers(text) if n not in ('0', '90')]
    for t, c in CARDS.items():
        bad += [(t, s) for n, s in _degree_numbers(c['context_blurb']) if n not in ('0', '90')]
    assert not bad, bad[:5]


def test_the_degree_check_tells_latitude_from_temperature():
    found = [n for n, _ in _degree_numbers(
        'the Tropic of Cancer at 23.5 degrees north; 15°E; the 38th parallel; '
        'latitude 40; 90 degrees south; 0 degrees longitude')]
    assert found == ['23.5', '15', '38', '40', '90', '0']
    assert not _degree_numbers('afternoons pass 40°C; it plunged 58 degrees in 27 minutes; '
                               'the tower tilts about 4 degrees off upright; 34 degrees below zero')


def test_taiwan_only_in_the_contested_places_unit():
    bad = sorted({q['topic'] for q in QUESTIONS
                  if 'Taiwan' in ' '.join([q['question'], q['context'], *q['choices']])} - {'contested-places'})
    bad += sorted(t for t, c in CARDS.items() if 'Taiwan' in c['context_blurb'] and t != 'contested-places')
    assert not bad, bad


def test_a_bracketed_name_is_never_alone_among_plain_choices():
    """The US government's name first, the other in brackets (Brandon,
    2026-12-16): one bracketed choice among three plain ones gives itself away."""
    alone = [(q['topic'], q['choices']) for q in QUESTIONS
             if sum('(' in c for c in q['choices']) == 1]
    assert not alone, alone[:5]


def test_an_old_save_with_old_geography_topics_shows_no_blank():
    import topic_cards
    old = 'geography|abu-simbel'   # an old-bank ladder, retired
    assert not topic_cards.card('geography', old.partition('|')[2])
    new = sorted(UNITS)[0]

    class Hero:
        topics_met = {old, f'geography|{new}'}
        topics_read = {old}

    entries = topic_cards.codex_entries(Hero())
    assert [e['_topic'] for e in entries] == [new]
    assert entries[0]['name'] == UNITS[new]['title']


def test_an_old_save_keeps_no_geography_mastery_it_did_not_earn():
    from quiz_engine import QuizEngine
    engine = QuizEngine()
    engine.restore_deck_state({'seen': {}, 'retired': {('geography', 1): {'An old-bank question?'}},
                               'mastered': [('geography', 1)]})
    assert not engine.is_mastered('geography', 1)
    assert engine.tier_progress('geography', 1) == (0, 200)

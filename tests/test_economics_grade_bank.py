"""The grade-aligned economics bank (the 2026-12-25 refresh) keeps its shape.

Brandon, 2026-11-16 and 12-24: tier is school grade (T1 5th ... T5 9th). The
bank is 1,000 questions, exactly 200 a tier, built in one-tier units (an idea,
a story, a financial tool, an economist) from a grade-by-grade curriculum map
(bankbuild/economics_refresh/), like science, philosophy, animal, geography and
history before it. These checks stop the bank drifting back into "every tier
feels the same":
  * 200 questions a tier, shared between the six strands as planned;
  * every topic is a unit of units.json, all its questions sit in that unit's
    one tier, and no unit is left thinner than 6 questions by the pick;
  * every unit names at least one line of its own grade in the curriculum map;
  * no unit keys the same answer twice;
  * every topic has a teaching card and a title;
  * every financial tool is still taught three ways, what it is, how it is
    used and how it is abused (Brandon, 2026-12-25);
  * the whole scene: every question passed a blind reader who saw the stem
    alone (Brandon, 2026-12-25);
  * no plain date is ever asked;
  * the core terms a kid should know are said somewhere;
  * the bank is in American spelling (Brandon, 2026-12-28);
and an old save's economics record (topics met and read, tier mastery) from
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
REFRESH = ROOT / 'bankbuild' / 'economics_refresh'
QUESTIONS = json.loads((ROOT / 'data' / 'questions' / 'economics.json').read_text(encoding='utf-8'))
CARDS = json.loads((ROOT / 'data' / 'question_contexts' / 'economics.json').read_text(encoding='utf-8'))
UNITS = {u['id']: u for u in json.loads((REFRESH / 'units.json').read_text(encoding='utf-8'))['units']}
MAP = json.loads((REFRESH / 'curriculum_map.json').read_text(encoding='utf-8'))
LINES = {line['id']: int(grade) for grade, g in MAP['grades'].items() for line in g['lines']}
CONFIG = json.loads((REFRESH / 'config.json').read_text(encoding='utf-8'))
TIER_GRADE = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}

# Each live question with the fields only its unit's final.json holds (strand, side).
FINAL = {q['question']: q for uid in UNITS
         for q in json.loads((REFRESH / 'units' / uid / 'final.json').read_text(encoding='utf-8'))['questions']}

_MONTH = (r'(?:January|February|March|April|May|June|July|August|September|'
          r'October|November|December)')
PLAIN_DATE = re.compile(rf'(?:In )?(?:{_MONTH} (?:\d{{1,2}}, )?)?(?:AD )?\d{{3,4}}(?: BC)?(?: to \d{{4}})?\.?$')

# config `unit_rule`: "A kid must meet each core term somewhere". Each is a pattern.
CORE_TERMS = (
    r'scarc', r'opportunity cost', r'\bgoods\b', r'\bservices\b', r'speciali[sz]', r'\bsupply\b',
    r'\bdemand\b', r'\bshortage', r'\bsurplus', r'\bcompetition\b', r'\bprofit', r'\binterest\b',
    r'\binflation\b', r'\bbudget\b', r'\bcredit\b', r'\bdebt\b', r'\binsurance\b', r'\bshares?\b',
    r'\bbonds?\b', r'\btariff', r'\bincentive', r'\bbarter\b', r'\bmonopol', r'\brecession\b',
    r'\bdeflation\b', r'\bgold standard\b', r'\bfiat money\b', r'\bcentral bank\b', r'\bmortgage\b',
    r'\bmutual fund', r'\bindex fund', r'\bcompound interest\b', r'\bBitcoin\b', r'\bcryptocurrenc',
)
CORE_NAMES = ('Adam Smith', 'Ricardo', 'Bastiat', 'Marx', 'Menger', 'Böhm-Bawerk', 'Mises', 'Hayek',
              'Keynes', 'Rothbard', 'Hazlitt', 'Kirzner', 'Friedman', 'Sowell', 'Leonard Read')

# The British forms the build kept finding. "Labour" is the name of a party, and
# Adam Smith's own words keep his spelling, so neither is listed.
BRITISH = re.compile(r'\b(?:colour|favour|neighbour|honour|harbour|centre|metre|grey|plough|cheque|'
                     r'jewellery|travell(?:ed|er|ing)|organis|realis|recognis)\w*|\bprogrammes?\b', re.I)


def _everything() -> str:
    return '\n'.join([' '.join([q['question'], *q['choices'], q['context']]) for q in QUESTIONS]
                     + [c['context_blurb'] for c in CARDS.values()])


def test_two_hundred_questions_a_tier():
    assert Counter(q['tier'] for q in QUESTIONS) == {t: 200 for t in range(1, 6)}


def test_each_tier_is_shared_between_the_strands_as_planned():
    missing = [q['question'][:80] for q in QUESTIONS if q['question'] not in FINAL]
    assert not missing, f'live questions that no unit holds: {missing[:3]}'
    counts = defaultdict(Counter)
    for q in QUESTIONS:
        counts[f"T{q['tier']}"][FINAL[q['question']]['strand']] += 1
    assert {t: dict(c) for t, c in counts.items()} == CONFIG['strand_targets_final']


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
    bad = {uid: (u['tier'], u.get('map_lines')) for uid, u in UNITS.items()
           if TIER_GRADE[u['tier']] not in {LINES.get(line) for line in u.get('map_lines', [])}}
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


def test_every_financial_tool_is_taught_three_ways():
    """Brandon, 2026-12-25: "kids need to know what all these financial tools
    are, how they are used, and how they are abused OR dangerously used"."""
    sides = defaultdict(Counter)
    for q in QUESTIONS:
        if UNITS[q['topic']]['shape'] == 'tool':
            sides[q['topic']][FINAL[q['question']].get('side')] += 1
    assert set(sides) == {uid for uid, u in UNITS.items() if u['shape'] == 'tool'}
    lost = {t: dict(s) for t, s in sides.items() if not {'is', 'used', 'abused'} <= set(s)}
    assert not lost, f'a tool that lost one of its three sides: {lost}'


def test_every_question_passed_the_blind_scene_reader():
    """Brandon, 2026-12-25: "You need to make sure the reader understands the
    context around the scenario"."""
    from bankbuild.cards.common import stem_hash
    read = {uid: json.loads((REFRESH / 'units' / uid / 'scene.json').read_text(encoding='utf-8'))
            for uid in UNITS}
    unread = [(q['topic'], stem_hash(q['question'])) for q in QUESTIONS
              if stem_hash(q['question']) not in json.dumps(read[q['topic']])]
    assert not unread, unread[:5]


def test_no_plain_date_is_asked():
    dates = [(q['topic'], q['answer']) for q in QUESTIONS if PLAIN_DATE.match(q['answer'].strip())]
    assert not dates, dates


def test_the_core_terms_and_names_are_all_met():
    text = _everything()
    assert not [t for t in CORE_TERMS if not re.search(t, text, re.I)]
    assert not [n for n in CORE_NAMES if n not in text]


def test_the_bank_is_in_american_spelling():
    found = sorted({m.group(0) for m in BRITISH.finditer(_everything())})
    assert not found, found


def test_an_old_save_with_old_economics_topics_shows_no_blank():
    import topic_cards
    backup = ROOT / 'bankbuild' / 'economics' / '_pre_refresh_backup' / 'economics_questions.json'
    old_topics = {q['topic'] for q in json.loads(backup.read_text(encoding='utf-8'))} - set(UNITS)
    old = 'economics|' + sorted(old_topics)[0]          # an old-bank ladder, retired
    assert not topic_cards.card('economics', old.partition('|')[2])
    new = sorted(UNITS)[0]

    class Hero:
        topics_met = {old, f'economics|{new}'}
        topics_read = {old}

    entries = topic_cards.codex_entries(Hero())
    assert [e['_topic'] for e in entries] == [new]
    assert entries[0]['name'] == UNITS[new]['title']


def test_an_old_save_keeps_no_economics_mastery_it_did_not_earn():
    from quiz_engine import QuizEngine
    engine = QuizEngine()
    engine.restore_deck_state({'seen': {}, 'retired': {('economics', 1): {'An old-bank question?'}},
                               'mastered': [('economics', 1)]})
    assert not engine.is_mastered('economics', 1)
    assert engine.tier_progress('economics', 1) == (0, 200)

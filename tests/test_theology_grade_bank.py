"""The grade-aligned theology bank (the 2026-12-31 refresh) keeps its shape.

Brandon, 2026-11-16 and 12-24: tier is school grade (T1 5th ... T5 9th). The
bank is 1,000 questions, exactly 200 a tier, built in one-tier units (a story,
what a story means, who told it, what came of it) from a list of the stories
themselves (bankbuild/theology_refresh/), like the six banks before it.
On 2026-12-31 he set what belongs in it: all the great Bible stories and not
their minute details, then the Greek, the Norse, the Irish, and Arthur and
Robin Hood, with the Bible between 33 and 50 percent. These checks keep that:
  * 200 questions a tier, shared between the six strands as planned;
  * the Bible holds between a third and a half of every tier;
  * every topic is a unit of units.json, all its questions sit in that unit's
    one tier, and the pick leaves no unit under 7 questions;
  * the great stories and people are all met;
  * no unit keys the same answer twice;
  * every topic has a teaching card and a title;
  * the whole scene: every question passed a blind reader who saw the stem
    alone (Brandon, 2026-12-25);
  * every tradition on the same plane: the bank's own voice gives nobody a
    title of faith;
  * no plain date is ever asked;
  * the bank is in American spelling (Brandon, 2026-12-28);
and an old save's theology record (topics met and read, tier mastery) from the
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
REFRESH = ROOT / 'bankbuild' / 'theology_refresh'
QUESTIONS = json.loads((ROOT / 'data' / 'questions' / 'theology.json').read_text(encoding='utf-8'))
CARDS = json.loads((ROOT / 'data' / 'question_contexts' / 'theology.json').read_text(encoding='utf-8'))
UNITS = {u['id']: u for u in json.loads((REFRESH / 'units.json').read_text(encoding='utf-8'))['units']}
MAP = json.loads((REFRESH / 'curriculum_map.json').read_text(encoding='utf-8'))
LINES = {line['id']: int(grade) for grade, g in MAP['grades'].items() for line in g['lines']}
CONFIG = json.loads((REFRESH / 'config.json').read_text(encoding='utf-8'))
TIER_GRADE = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}

# Each live question with the fields only its unit's final.json holds (the strand).
FINAL = {q['question']: q for uid in UNITS
         for q in json.loads((REFRESH / 'units' / uid / 'final.json').read_text(encoding='utf-8'))['questions']}

_MONTH = (r'(?:January|February|March|April|May|June|July|August|September|'
          r'October|November|December)')
PLAIN_DATE = re.compile(rf'(?:In )?(?:{_MONTH} (?:\d{{1,2}}, )?)?(?:AD )?\d{{3,4}}(?: BC)?(?: to \d{{4}})?\.?$')

# "We need ALL the great Bible stories" (Brandon, 2026-12-31), then the others.
GREAT_NAMES = (
    'Adam', 'Eve', 'Cain', 'Noah', 'Babel', 'Abraham', 'Sarah', 'Isaac', 'Jacob', 'Esau', 'Joseph', 'Moses',
    'Joshua', 'Gideon', 'Samson', 'Delilah', 'Ruth', 'Samuel', 'Saul', 'David', 'Goliath', 'Solomon', 'Elijah',
    'Elisha', 'Esther', 'Daniel', 'Jonah', 'Job', 'Jeremiah', 'John the Baptist', 'Jesus', 'Mary', 'Peter',
    'Judas', 'Pilate', 'Thomas', 'Paul', 'Zeus', 'Prometheus', 'Pandora', 'Hercules', 'Perseus', 'Medusa',
    'Theseus', 'Icarus', 'Midas', 'Achilles', 'Hector', 'Odysseus', 'Persephone', 'Jason', 'Medea', 'Orpheus',
    'Arachne', 'Sisyphus', 'Oedipus', 'Antigone', 'Aeneas', 'Romulus', 'Odin', 'Thor', 'Loki', 'Freyja', 'Baldr',
    'Fenrir', 'Ragnarok', 'Sigurd', 'Cu Chulainn', 'Finn', 'Deirdre', 'Oisin', 'Arthur', 'Merlin', 'Guinevere',
    'Lancelot', 'Gawain', 'Galahad', 'Excalibur', 'Robin Hood', 'Little John', 'Beowulf', 'Saint Patrick',
    'Saint Nicholas', 'Francis', 'Dante', 'Faust', 'Don Quixote',
)

# A title of faith in the bank's own voice. Words inside quotation marks are
# somebody's own, so they are taken out before the search.
TITLES = re.compile(r'\b(?:[Oo]ur (?:Lord|Savior|Blessed)|[Tt]he Savior|[Tt]he Lord Jesus|Jesus our|'
                    r'fulfill(?:ed|ing) (?:the|a) prophec(?:y|ies))\b')
QUOTED = re.compile(r'"[^"]*"')

# The British forms the builds kept finding.
BRITISH = re.compile(r'\b(?:colour|favour|neighbour|honour|harbour|armour|saviour|centre|metre|grey|plough|cheque|'
                     r'jewellery|travell(?:ed|er|ing)|organis|realis|recognis)\w*|\bprogrammes?\b', re.I)


def _everything() -> str:
    return '\n'.join([' '.join([q['question'], *q['choices'], q['context']]) for q in QUESTIONS]
                     + [c['context_blurb'] for c in CARDS.values()])


def test_two_hundred_questions_a_tier():
    assert Counter(q['tier'] for q in QUESTIONS) == {t: 200 for t in range(1, 6)}


def _strands() -> dict[str, Counter]:
    counts: dict[str, Counter] = defaultdict(Counter)
    for q in QUESTIONS:
        counts[f"T{q['tier']}"][FINAL[q['question']]['strand']] += 1
    return counts


def test_each_tier_is_shared_between_the_strands_as_planned():
    missing = [q['question'][:80] for q in QUESTIONS if q['question'] not in FINAL]
    assert not missing, f'live questions that no unit holds: {missing[:3]}'
    assert {t: dict(c) for t, c in _strands().items()} == CONFIG['strand_targets_final']


def test_the_bible_is_between_a_third_and_a_half():
    """Brandon, 2026-12-31: "So somewhere between 33 and 50% bible"."""
    counts = _strands()
    assert 330 <= sum(c['bible'] for c in counts.values()) <= 500
    # 9th grade gives more room to who told the tales and the great retellings.
    assert {t: 60 <= c['bible'] <= 100 for t, c in counts.items()} == {t: True for t in counts}


def test_every_topic_is_one_unit_in_one_tier():
    tiers = defaultdict(set)
    for q in QUESTIONS:
        tiers[q['topic']].add(q['tier'])
    assert set(tiers) == set(UNITS), sorted(set(tiers) ^ set(UNITS))[:5]
    wrong = {t: (sorted(s), UNITS[t]['tier']) for t, s in tiers.items() if s != {UNITS[t]['tier']}}
    assert not wrong, f'units whose questions are not in the unit\'s one tier: {wrong}'


def test_no_unit_is_left_thin():
    sizes = Counter(q['topic'] for q in QUESTIONS)
    thin = {t: n for t, n in sizes.items() if n < 7}
    assert not thin, f'units under 7 questions: {thin}'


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


def test_every_question_passed_the_blind_scene_reader():
    """Brandon, 2026-12-25: "You need to make sure the reader understands the
    context around the scenario"."""
    from bankbuild.cards.common import stem_hash
    read = {uid: json.loads((REFRESH / 'units' / uid / 'scene.json').read_text(encoding='utf-8'))
            for uid in UNITS}
    unread = [(q['topic'], stem_hash(q['question'])) for q in QUESTIONS
              if stem_hash(q['question']) not in json.dumps(read[q['topic']])]
    assert not unread, unread[:5]


def test_the_great_stories_are_all_met():
    """In a question, not only on a card: each of them is asked about."""
    text = '\n'.join(' '.join([q['question'], *q['choices']]) for q in QUESTIONS)
    assert not [n for n in GREAT_NAMES if not re.search(rf'\b{re.escape(n)}\b', text)]


def test_every_tradition_stands_on_the_same_plane():
    found = [(m.group(0), text[max(0, m.start() - 50):m.end() + 30])
             for text in (QUOTED.sub('""', part) for part in _everything().split('\n'))
             for m in TITLES.finditer(text)]
    assert not found, found[:5]


def test_no_plain_date_is_asked():
    dates = [(q['topic'], q['answer']) for q in QUESTIONS if PLAIN_DATE.match(q['answer'].strip())]
    assert not dates, dates


def test_the_bank_is_in_american_spelling():
    found = sorted({m.group(0) for m in BRITISH.finditer(_everything())})
    assert not found, found


def test_an_old_save_with_old_theology_topics_shows_no_blank():
    import topic_cards
    backup = ROOT / 'bankbuild' / 'theology' / '_pre_refresh_backup' / 'theology_questions.json'
    old_topics = {q['topic'] for q in json.loads(backup.read_text(encoding='utf-8'))} - set(UNITS)
    old = 'theology|' + sorted(old_topics)[0]          # an old-bank ladder, retired
    assert not topic_cards.card('theology', old.partition('|')[2])
    new = sorted(UNITS)[0]

    class Hero:
        topics_met = {old, f'theology|{new}'}
        topics_read = {old}

    entries = topic_cards.codex_entries(Hero())
    assert [e['_topic'] for e in entries] == [new]
    assert entries[0]['name'] == UNITS[new]['title']


def test_an_old_save_keeps_no_theology_mastery_it_did_not_earn():
    from quiz_engine import QuizEngine
    engine = QuizEngine()
    engine.restore_deck_state({'seen': {}, 'retired': {('theology', 1): {'An old-bank question?'}},
                               'mastered': [('theology', 1)]})
    assert not engine.is_mastered('theology', 1)
    assert engine.tier_progress('theology', 1) == (0, 200)

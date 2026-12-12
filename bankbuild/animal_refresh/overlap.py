"""What other banks already ask about a unit's animals (lanes, config `lanes`).

    py -m bankbuild.animal_refresh.overlap <unit> [<unit> ...]

For each animal the unit names (units.json `animals`), print the questions in
the science bank whose stem, answer or context names it (singular or plural),
and those in the cooking, geography, history, theology and trivia banks whose
ANSWER names it, so a writer or judge does not key a fact another bank already
keys. Science matters most: its rebuilt bank
teaches the life-science principles through many animals. Also lists the other
refresh units (any tier) that name the same animal, with their keyed answers
when they have questions.
"""
from __future__ import annotations

import json
import re
import sys

from bankbuild.animal_refresh.common import load_units, unit_questions
from bankbuild.cards.common import QDIR

OTHER_BANKS = ('science', 'cooking', 'geography', 'history', 'theology', 'trivia')
STEM_BANKS = ('geography', 'history', 'theology')
# Names whose plain form would match the wrong things.
SEARCH_AS = {'bat': r'\bbats?\b(?! (?:of|in) cricket)', 'seal': r'\bseals?\b(?! (?:of|the) )',
             'ray': r'\b(?:manta |sting|electric )?rays?\b(?! of)', 'fish': r'\bfish(?:es)?\b',
             'mole': r'\bmoles?\b(?! of)', 'crane': r'\bcranes?\b'}


def pattern(name: str) -> re.Pattern:
    key = name.lower().strip()
    if key in SEARCH_AS:
        return re.compile(SEARCH_AS[key], re.IGNORECASE)
    words = key.split()
    last = words[-1]
    if last.endswith('y') and not last.endswith(('ay', 'ey', 'oy', 'uy')):
        plural = last[:-1] + r'(?:y|ies)'
    elif last.endswith(('s', 'x', 'ch', 'sh')):
        plural = re.escape(last) + r'(?:es)?'
    elif last == 'mouse':
        plural = r'(?:mouse|mice)'
    elif last == 'goose':
        plural = r'(?:goose|geese)'
    elif last.endswith('f'):
        plural = re.escape(last[:-1]) + r'(?:f|ves)'
    else:
        plural = re.escape(last) + r's?'
    head = r'\s+'.join(re.escape(w) for w in words[:-1])
    body = (head + r'\s+' if head else '') + plural
    return re.compile(r'\b' + body + r'\b', re.IGNORECASE)


def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    units = {u['id']: u for u in load_units()}
    banks = {}
    for b in OTHER_BANKS:
        try:
            banks[b] = json.loads((QDIR / f'{b}.json').read_text(encoding='utf-8'))
        except FileNotFoundError:
            continue
    for uid in sys.argv[1:]:
        u = units.get(uid)
        if not u:
            print(f'{uid}: no such unit')
            continue
        print(f'=== {uid} (T{u["tier"]})')
        for name in u.get('animals') or []:
            rx = pattern(name)
            hits = []
            for b, qs in banks.items():
                for q in qs:
                    # Science teaches through animals, so every mention counts.
                    # Geography, history and theology often give an animal fact
                    # in the stem and key its neighbour (the coral spawning by
                    # the full moon, the eels' Sargasso), so their stems count
                    # too; cooking and trivia only when they key the animal.
                    if b == 'science':
                        text = ' '.join([q['question'], q['answer'], q.get('context', '')])
                    elif b in STEM_BANKS:
                        text = ' '.join([q['question'], q['answer']])
                    else:
                        text = q['answer']
                    if rx.search(text):
                        hits.append(f'  [{b} T{q["tier"]} {q.get("topic", "")}] {q["question"][:150]} -> {q["answer"][:60]}')
            others = []
            for other in units.values():
                if other['id'] == uid or not any(pattern(n).search(name) or n.lower() == name.lower()
                                                 for n in other.get('animals') or []):
                    continue
                _, qs = unit_questions(other['id'])
                keys = '; '.join(q['answer'][:40] for q in qs) or 'no questions yet (read its scope)'
                others.append(f'  [refresh T{other["tier"]} {other["id"]}] {keys}')
            if hits or others:
                print(f'--- {name}')
                for line in hits[:25]:
                    print(line)
                if len(hits) > 25:
                    print(f'  ... and {len(hits) - 25} more in the other banks')
                for line in others:
                    print(line)


if __name__ == '__main__':
    main()

"""What other banks already ask about a unit's thinkers (lanes, config `lanes`).

    py -m bankbuild.philosophy_refresh.overlap <unit> [<unit> ...]

For each thinker the unit names (units.json `thinkers`), print the questions
in the history, economics and theology banks whose stem, answer or context
names him (by the last word of his name, or the whole name for a one-word
name), so a writer or judge does not re-ask a fact another bank asks. Also
lists the other refresh units (any tier) that name the same thinker, with
their keyed answers when they have questions.
"""
from __future__ import annotations

import json
import re
import sys

from bankbuild.cards.common import QDIR
from bankbuild.philosophy_refresh.common import load_units, unit_questions

OTHER_BANKS = ('history', 'economics', 'theology')
# Short or common surnames that would match the wrong people.
SEARCH_AS = {'Plato': r'\bPlato\b', 'Mill': r'\bJohn Stuart Mill\b|\bJ\. ?S\. Mill\b|\bMill\b(?!s)',
             'More': r'\bThomas More\b', 'James': r'\bWilliam James\b', 'Smith': r'\bAdam Smith\b',
             'Zeno of Citium': r'\bZeno of Citium\b|\bZeno the Stoic\b', 'the Buddha': r'\bBuddha\b'}


def pattern(name: str) -> re.Pattern:
    if name in SEARCH_AS:
        return re.compile(SEARCH_AS[name])
    last = name.split()[-1]
    if last in SEARCH_AS:
        return re.compile(SEARCH_AS[last])
    return re.compile(r'\b' + re.escape(last) + r'\b')


def main() -> None:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    units = {u['id']: u for u in load_units()}
    banks = {b: json.loads((QDIR / f'{b}.json').read_text(encoding='utf-8')) for b in OTHER_BANKS}
    for uid in sys.argv[1:]:
        u = units.get(uid)
        if not u:
            print(f'{uid}: no such unit')
            continue
        print(f'=== {uid} (T{u["tier"]})')
        for name in u.get('thinkers') or []:
            rx = pattern(name)
            print(f'--- {name}')
            for b, qs in banks.items():
                for q in qs:
                    text = ' '.join([q['question'], q['answer'], q.get('context', '')])
                    if rx.search(text):
                        print(f'  [{b} T{q["tier"]}] {q["question"][:160]} -> {q["answer"][:60]}')
            for other in units.values():
                if other['id'] == uid or not any(pattern(n).search(name) or n == name
                                                 for n in other.get('thinkers') or []):
                    continue
                _, qs = unit_questions(other['id'])
                keys = '; '.join(q['answer'][:40] for q in qs) or 'no questions yet'
                print(f'  [refresh T{other["tier"]} {other["id"]}] {keys}')


if __name__ == '__main__':
    main()

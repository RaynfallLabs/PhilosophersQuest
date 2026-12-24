"""What other banks already ask about a unit's names (lanes, config `lanes`).

    py -m bankbuild.history_refresh.overlap <unit> [<unit> ...]

For each name the unit lists (units.json `names`: people, events, documents,
places, things), print the questions in the other banks that name it, those
KEYED on it first, then philosophy's, science's and geography's (the rebuilt
banks), then the rest. History never keys a fact another bank keys, except a
SHARED CORE FACT the writer lists as a `twin` (config `lanes`). Also lists the
other refresh units (any tier) that name the same thing, with their keyed
answers when they have questions.

The OLD history bank (data/questions/history.json) is quarry, not a lane: it
is being replaced.
"""
from __future__ import annotations

import json
import re
import sys

from bankbuild.history_refresh.common import load_units, unit_questions
from bankbuild.cards.common import QDIR, stem_hash

OTHER_BANKS = ('philosophy', 'science', 'geography', 'theology', 'economics', 'trivia', 'animal', 'cooking', 'grammar', 'ai')
REBUILT = ('philosophy', 'science', 'geography', 'animal')
FULL_TEXT_BANKS = ()
# Bare names that would match the wrong things: search a narrower form.
SEARCH_AS = {
    'washington': r'\bWashington\b(?!,? (?:D\.?C|state|State))',
    'caesar': r'\bCaesar\b(?! (?:salad|cipher))',
    'king': r'\bMartin Luther King\b',
    'turkey': r'\bTurkey\b',
}
MAX_HITS = 14   # per name: hits keyed ON the name first, then the rebuilt banks', then the rest


DIRECTIONS = {'North', 'South', 'East', 'West', 'Northeast', 'Northwest', 'Southeast', 'Southwest',
              'Midwest', 'Middle East', 'Far East', 'Near East'}


def pattern(name: str) -> re.Pattern:
    """A proper name (it starts with a capital once "the" is dropped) is matched
    case-sensitively, so "the Nile" finds "Nile" but "Chad" is not "chad"; a
    region named by a direction needs its "the" and no proper noun after it
    (the West, never West Berlin or the West Indies)."""
    key = name.strip()
    if key.lower() in SEARCH_AS:
        return re.compile(SEARCH_AS[key.lower()])
    core = re.sub(r'^(?:the|a|an)\s+', '', key, flags=re.IGNORECASE)
    body = r'\s+'.join(re.escape(w) for w in core.split())
    if core in DIRECTIONS:
        return re.compile(r'\b[Tt]he\s+' + body + r'\b(?!\s+[A-Z])')
    flags = 0 if core[:1].isupper() else re.IGNORECASE
    return re.compile(r'\b' + body + r'\b', flags)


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
        for name in u.get('names') or []:
            rx = pattern(name)
            hits = []
            for b, qs in banks.items():
                for q in qs:
                    parts = [q['question'], q['answer']]
                    if b in FULL_TEXT_BANKS:
                        parts.append(q.get('context', ''))
                    if rx.search(' '.join(parts)):
                        rank = 0 if rx.search(q['answer']) else (1 if b in REBUILT else 2)
                        hits.append((rank, f'  [{b} T{q["tier"]} {q.get("topic", "")} {stem_hash(q["question"])}] {q["question"][:170]} -> {q["answer"][:70]}'))
            hits = [line for _, line in sorted(hits, key=lambda h: h[0])]
            others = []
            for other in units.values():
                if other['id'] == uid or not any(pattern(n).search(name) or n.lower() == name.lower()
                                                 for n in other.get('names') or []):
                    continue
                _, qs = unit_questions(other['id'])
                keys = '; '.join(q['answer'][:40] for q in qs) or 'no questions yet (read its scope)'
                others.append(f'  [refresh T{other["tier"]} {other["id"]}] {keys}')
            if hits or others:
                print(f'--- {name}')
                for line in hits[:MAX_HITS]:
                    print(line)
                if len(hits) > MAX_HITS:
                    print(f'  ... and {len(hits) - MAX_HITS} more in the other banks')
                for line in others:
                    print(line)


if __name__ == '__main__':
    main()

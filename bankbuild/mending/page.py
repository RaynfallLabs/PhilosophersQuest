"""The before-and-after list of the mended questions, for reading (never shortened).

    py -m bankbuild.mending.page <subject> <out.md>               # every mended question
    py -m bankbuild.mending.page <subject> - <hash> [<hash> ...]  # these ones, printed

Reads each unit's `mended.json` (the question as it first shipped) and
`final.json` (the question as it stands). The right answer is in bold.
"""
from __future__ import annotations

import sys
from pathlib import Path

from bankbuild.cards.common import stem_hash
from bankbuild.mending.bank import Bank

GRADE = {1: '5th grade', 2: '6th grade', 3: '7th grade', 4: '8th grade', 5: '9th grade'}


def pairs(b: Bank) -> list[tuple[dict, str, dict, dict]]:
    """(unit, present hash, the first form, the present form), in the units' order."""
    out = []
    for u in b.load_units():
        mended = b.of(u['id'], 'mended.json', {})
        if not mended:
            continue
        for q in b.of(u['id'], 'final.json')['questions']:
            h = stem_hash(q['question'])
            if mended.get(h, {}).get('steps'):
                out.append((u, h, mended[h]['first'], q))
    return out


def lines(q: dict) -> str:
    rows = [f'- **{c}**' if c == q['answer'] else f'- {c}' for c in q['choices']]
    return q['question'] + '\n\n' + '\n'.join(rows)


def block(n: int, first: dict, now: dict) -> str:
    return (f'**{n}. Before.** {lines(first)}\n\n'
            f'**{n}. Now.** {lines(now)}\n\n'
            f'Then: {now["context"]}\n')


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    b, to, chosen = Bank(argv[0]), argv[1], argv[2:]
    rows = pairs(b)
    if to == '-':
        by = {h: (first, now) for _, h, first, now in rows}
        for n, h in enumerate(chosen, 1):
            print(block(n, *by[h]))
        return
    out, tier, unit = [], None, None
    out.append(f'# {b.subject.capitalize()}: the {len(rows)} mended questions, before and now\n')
    out.append('Every question is given whole. The right answer is in **bold**; in the game the '
               'choices come in a mixed order. The line after "Then:" is what the player reads '
               'once he has answered.\n')
    for n, (u, _, first, now) in enumerate(rows, 1):
        if u['tier'] != tier:
            tier = u['tier']
            out.append(f'\n# {GRADE[int(tier)]}\n')
        if u['id'] != unit:
            unit = u['id']
            out.append(f'\n## {u["title"]}\n')
        out.append(block(n, first, now))
    Path(to).write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(f'{len(rows)} questions written to {to}')


if __name__ == '__main__':
    main(sys.argv[1:])

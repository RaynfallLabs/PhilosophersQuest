"""One style of quotation marks for a whole bank: double outside, single only inside double, and a comma or a
full stop inside the closing mark (American style). A mechanical change, so it needs no new reading or check:
the reader's verdict, the checker's verdict and the card's sentences move with the question.

  quotes <subject> show  [unit ...]   print every change, the doubtful ones first; changes nothing
  quotes <subject> apply [unit ...]   write final.json, card.json, scene.json and mended.json

Run it when no mender has a packet out: a stem that changes takes a new hash.
"""
from __future__ import annotations

import json
import re
import sys

from bankbuild.cards.common import stem_hash
from bankbuild.mending.bank import Bank, read_json, write_json
from bankbuild.mending.mend import PARTS, print_of

OPEN = re.compile(r"(?<![\w'\"’.,;:?!)])'(?=[\w$\[(¿¡.…])")
CLOSE = re.compile(r"(?<=[^\s(\[])'(?![\w'])")


def restyle(text: str) -> tuple[str, bool]:
    """(the text in house style, whether a person should look at it)."""
    out, i, doubt, inside = [], 0, False, False
    while i < len(text):
        c = text[i]
        if c == '"':
            inside = not inside
        elif c == "'" and not inside and OPEN.match(text, i):
            ends = [m.start() for m in CLOSE.finditer(text, i + 1)]
            if not ends:
                out.append(c)
                i, doubt = i + 1, True
                continue
            # a plural's apostrophe ("the gods' anger") looks like a closing mark: a full stop or comma beside it says which
            z = ends[0]
            if len(ends) > 1 and text[z - 1] == 's' and re.match(r"' [a-z]", text[z:]):
                doubt = True
            piece = text[i + 1:z]
            if '"' in piece:
                piece, doubt = piece.replace('"', "'"), True
            i = z + 1
            if i < len(text) and text[i] in ',.' and piece[-1] not in ',.?!…' and text[i:i + 3] != '...':
                piece, i = piece + text[i], i + 1
            out.append(f'"{piece}"')
            continue
        out.append(c)
        i += 1
    new = re.sub(r'(\w)"([,.])(?!\.)', r'\1\2"', ''.join(out))
    return new, doubt or new.count('"') % 2 == 1


def main(argv: list[str], restyle=restyle, shown=None) -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    shown = shown or (lambda a, z: re.findall(r'.{0,25}"[^"]*".{0,12}', z))
    b, cmd, only = Bank(argv[0]), argv[1], argv[2:]
    drop, sure, look, n = b.drops(), [], [], 0
    for u in b.load_units():
        uid = u['id']
        if only and uid not in only:
            continue
        d = b.units_dir / uid
        final, card = read_json(d / 'final.json'), read_json(d / 'card.json')
        seen, log = read_json(d / 'scene.json', {}) or {}, read_json(d / 'mended.json', {}) or {}
        moved = {}
        for q in final['questions']:
            h = stem_hash(q['question'])
            if h in drop:
                continue
            was, doubt = {k: q[k] for k in PARTS}, False
            for k in PARTS:
                if k == 'choices':
                    q[k] = [restyle(c)[0] for c in q[k]]
                else:
                    q[k], risky = restyle(q[k])
                    doubt |= risky
            if {k: q[k] for k in PARTS} == was:
                continue
            n += 1
            new = moved[h] = stem_hash(q['question'])
            (look if doubt else sure).append((uid, h, was, q))
            if h in seen:
                v = seen.pop(h)
                if v.get('fits'):
                    v['fits'] = {restyle(str(c))[0]: x for c, x in v['fits'].items()}
                seen[new] = v
            if h in log:
                entry = log.pop(h)
                if entry.get('check', {}).get('of') == print_of(was):
                    entry['check']['of'] = print_of(q)
                log[new] = entry
        blurb, risky = restyle(card['context_blurb'])
        if blurb != card['context_blurb']:
            (look if risky else sure).append((uid, 'card', {'context': card['context_blurb']}, {'context': blurb}))
        card['context_blurb'] = blurb
        card['teaches'] = {moved.get(h, h): restyle(t)[0] for h, t in card['teaches'].items()}
        for h, t in card['teaches'].items():
            if t not in blurb:
                look.append((uid, h, {'context': t}, {'context': 'THE CARD NO LONGER HOLDS THIS SENTENCE'}))
        if cmd == 'apply':
            for name, x in (('final', final), ('card', card), ('scene', seen), ('mended', log)):
                if x:
                    write_json(d / f'{name}.json', x)
    if cmd == 'show':
        for title, group in (('LOOK AT THESE', look), ('SURE', sure)):
            print(f'\n===== {title}: {len(group)}')
            for uid, h, was, now in group:
                for k in was:
                    a, z = (json.dumps(x[k], ensure_ascii=False) if k == 'choices' else x[k] for x in (was, now))
                    if a != z:
                        print(f'{h} {uid} {k}: ' + ' … '.join(shown(a, z)))
    print(f'{n} questions {"restyled" if cmd == "apply" else "to restyle"}, {len(look)} to look at')


if __name__ == '__main__':
    main(sys.argv[1:])

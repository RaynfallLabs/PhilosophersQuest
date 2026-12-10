"""Cross-unit audit of keys and keyed wrong choices (read-only).

Two rules the per-unit gate cannot see, because they span units:
1. A question carries at most ONE wrong choice that another unit keys.
2. No two units key the same answer (the same line or idea to the same thinker).

Matching is by normalised text: exact, or close (difflib ratio >= 0.82, or the
shorter string contained in the longer when it has at least four words). The
close matches are candidates for a reader, not verdicts.

    py -m bankbuild.philosophy_refresh.crosskeys            # final.json where present, else draft.json
    py -m bankbuild.philosophy_refresh.crosskeys --json out.json
    py -m bankbuild.philosophy_refresh.crosskeys --names   # count bare names and titles too

Bare names and titles (Plato, The Republic) are left out by default: they are
the ordinary wrong choices of a who-said-it question, and the rule is about
lines and ideas.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
from pathlib import Path

from bankbuild.cards.common import stem_hash

ROOT = Path(__file__).resolve().parent
UNITS = ROOT / 'units'


def norm(s: str) -> str:
    s = s.lower().replace('’', "'").replace('‘', "'")
    s = s.replace('“', '"').replace('”', '"')
    s = re.sub(r"[^a-z0-9' ]+", ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def close(a: str, b: str) -> str | None:
    if a == b:
        return 'exact'
    short, long_ = sorted((a, b), key=len)
    if len(short.split()) >= 4 and f' {short} ' in f' {long_} ':
        return 'contained'
    if 2 * len(short) / (len(short) + len(long_)) < 0.82:
        return None
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if sm.real_quick_ratio() >= 0.82 and sm.quick_ratio() >= 0.82 and sm.ratio() >= 0.82:
        return 'close'
    return None


SMALL = {'of', 'the', 'de', 'von', 'van', 'al', 'ibn', 'da', 'and', 'a', 'an', 'in', 'on', 'du', 'le', 'la', 'st'}


def is_name(s: str) -> bool:
    """A bare name or title (Plato, The Republic, Mary Wollstonecraft): the
    ordinary wrong choices of a who-said-it question, so not counted."""
    words = re.findall(r"[\w'.-]+", s)
    if not words or len(words) > 6:
        return False
    return all(w[0].isupper() or w.lower() in SMALL or w[0].isdigit() for w in words)


def load() -> list[dict]:
    order = json.loads((ROOT / 'units.json').read_text(encoding='utf-8'))['units']
    rows = []
    for u in order:
        d = UNITS / u['id']
        f = d / 'final.json' if (d / 'final.json').exists() else d / 'draft.json'
        if not f.exists():
            continue
        for q in json.loads(f.read_text(encoding='utf-8'))['questions']:
            rows.append({'unit': u['id'], 'tier': u['tier'], 'file': f.name,
                         'hash': stem_hash(q['question']), 'answer': q['answer'],
                         'wrong': [c for c in q['choices'] if c != q['answer']]})
    return rows


def main() -> None:
    rows = load()
    names = '--names' in sys.argv
    keys = [(r['unit'], r['hash'], norm(r['answer']), r['answer']) for r in rows
            if names or not is_name(r['answer'])]
    over, dupes = [], []
    for r in rows:
        hits = []
        for w in r['wrong']:
            if not names and is_name(w):
                continue
            nw = norm(w)
            for unit, h, nk, raw in keys:
                if unit == r['unit']:
                    continue
                how = close(nw, nk)
                if how:
                    hits.append({'choice': w, 'keyed_by': unit, 'key_hash': h, 'how': how})
                    break
        if len({h['choice'] for h in hits}) > 1:
            over.append({**{k: r[k] for k in ('unit', 'tier', 'hash')}, 'hits': hits})
    seen = set()
    for i, (u1, h1, n1, raw1) in enumerate(keys):
        for u2, h2, n2, raw2 in keys[i + 1:]:
            if u1 == u2 or len(n1.split()) < 2:
                continue
            how = close(n1, n2)
            if how and (h1, h2) not in seen:
                seen.add((h1, h2))
                dupes.append({'a': [u1, h1, raw1], 'b': [u2, h2, raw2], 'how': how})
    print(f'{len(rows)} questions in {len({r["unit"] for r in rows})} units')
    print(f'\n== Questions with MORE THAN ONE wrong choice keyed elsewhere: {len(over)}')
    for o in over:
        print(f"T{o['tier']} {o['unit']} {o['hash']}")
        for h in o['hits']:
            print(f"    [{h['how']}] {h['choice']!r}  <- keyed by {h['keyed_by']} ({h['key_hash']})")
    print(f'\n== Keys shared by two units: {len(dupes)}')
    for d in dupes:
        print(f"[{d['how']}] {d['a'][0]} {d['a'][1]} {d['a'][2]!r}\n          {d['b'][0]} {d['b'][1]} {d['b'][2]!r}")
    if '--json' in sys.argv:
        out = Path(sys.argv[sys.argv.index('--json') + 1])
        out.write_text(json.dumps({'over': over, 'dupes': dupes}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()

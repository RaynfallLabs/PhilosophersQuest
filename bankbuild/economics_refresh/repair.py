"""Put a repairer's changes into the finals (specs/REPAIR.md), keeping the maps in order.

    py -m bankbuild.economics_refresh.repair apply <unit> [<unit> ...]

units/<id>/repair.json: {"<hash now>": {"question": {...whole question...}, "why": "..."}
                         or {"drop": "<why>"}}
A repaired question joins final.json's `revised` map under its new hash (with the hash it had
in the draft, when it had one), so the re-checker reads it; the unit is marked `repaired`.
"""
from __future__ import annotations

import sys

from bankbuild.cards.common import stem_hash
from bankbuild.economics_refresh.common import UNITS_DIR, mark, read_json, write_json


def apply(uid: str) -> str:
    d = UNITS_DIR / uid
    final, rep = read_json(d / 'final.json'), read_json(d / 'repair.json', {}) or {}
    if not final:
        return f'{uid}: no final.json'
    revised, added = final.setdefault('revised', {}), final.setdefault('added', {})
    dropped, out, n = final.setdefault('dropped', []), [], 0
    here = {stem_hash(q['question']) for q in final['questions']}
    lost = sorted(set(rep) - here)
    for q in final['questions']:
        h = stem_hash(q['question'])
        r = rep.get(h)
        if not r:
            out.append(q)
            continue
        n += 1
        if r.get('drop'):
            dropped.append({'old_hash': h, 'question': q['question'], 'why': f"at the repair: {r['drop']}"})
            revised.pop(h, None)
            added.pop(h, None)
            continue
        new = {**q, **r['question']}
        assert new['answer'] in new['choices'] and len(set(new['choices'])) == 4, (uid, h)
        nh = stem_hash(new['question'])
        if h in added:
            added[nh] = f"{added.pop(h)}; repaired: {r.get('why', '')}"
        else:
            old = (revised.pop(h, None) or {'old_hash': h, 'why': ''})
            revised[nh] = {'old_hash': old['old_hash'], 'why': f"{old['why']} | repaired: {r.get('why', '')}".strip(' |')}
        out.append(new)
    final['questions'] = out
    write_json(d / 'final.json', final)
    mark(uid, 'repaired', changed=n)
    return f'{uid}: {n} repaired or dropped, {len(out)} questions' + (f'; NO SUCH QUESTION {lost}' if lost else '')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for u in sys.argv[2:]:
        print(apply(u))

"""Mend a question of a unit that is already finished, card and all.

    py -m bankbuild.theology_refresh.late_mend <mends.json>

mends.json: {"<unit>": {"<hash>": [{"where": ..., "old": ..., "new": ...}, ...]}}, the same mends as
`mend.py` takes. If the stem or a choice changes, the question's old scene reading is thrown away, so a
reader must see it again (`scene.py sheets`); a mend of the context alone keeps it. The card's `teaches` map and the card packet follow the new hash, and the card
gate runs again on the card.
"""
from __future__ import annotations

import sys
from pathlib import Path

from bankbuild.cards.common import batch_path, read_json as cread, stem_hash, write_json as cwrite
from bankbuild.cards.extract import packet as card_packet
from bankbuild.cards.gate import check_card
from bankbuild.theology_refresh.common import SUBJECT, UNITS_DIR, read_json, unit_questions, write_json
from bankbuild.theology_refresh.mend import one


def late(uid: str, mends: dict[str, list[dict]]) -> list[str]:
    d = UNITS_DIR / uid
    final, card = read_json(d / 'final.json'), read_json(d / 'card.json')
    scene, rc = read_json(d / 'scene.json', {}) or {}, read_json(d / 'recheck.json', {}) or {}
    out, left = [], dict(mends)
    for q in final['questions']:
        h = stem_hash(q['question'])
        ms = left.pop(h, None)
        if not ms:
            continue
        err = next((e for e in (one(q, m) for m in ms) if e), None)
        read_still = all(m['where'] == 'context' for m in ms)
        if err:
            return [f'{uid} {h}: {err}; nothing written']
        nh = stem_hash(q['question'])
        for m in (final.get('revised') or {}, final.get('added') or {}, (card or {}).get('teaches') or {}):
            if h in m:
                m[nh] = m.pop(h)
        if not read_still:
            scene.pop(h, None)
        was = (rc.setdefault('questions', {})).pop(h, {})
        rc['questions'][nh] = {**was, 'verdict': 'pass', 'late_mend': ms, 'was_late': h}
        size = len(q['question']) + sum(map(len, q['choices']))
        out.append(f'{uid} {h} -> {nh}: {size} characters')
    if left:
        return [f'{uid}: no such question {list(left)}; nothing written']
    for name, data in (('final', final), ('scene', scene), ('recheck', rc), ('card', card)):
        if data:
            write_json(d / f'{name}.json', data)
    if card:
        pkt = card_packet(SUBJECT, uid, unit_questions(uid, ('final',))[1], None)
        p = batch_path(SUBJECT, card['batch'], 'in')
        whole = cread(p)
        whole['topics'] = [pkt if t['topic'] == uid else t for t in whole['topics']]
        cwrite(p, whole)
        out += [f'  CARD GATE {uid}: {e}' for e in check_card(pkt, card)] or [f'  card gate ok: {uid}']
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for unit, ms in read_json(Path(sys.argv[1])).items():
        print('\n'.join(late(unit, ms)))

"""The gate that every grade-aligned bank's gates.py asks once its scenes have been read (2026-12-27).

Brandon, 2026-12-25: a stem must give the whole scene. A shipping question fails while no scene reader
has read it as it now stands, choices and all, or while he found a gap; and a mended one fails until a
checker has passed it as it now stands.
"""
from __future__ import annotations

from bankbuild.cards.common import stem_hash
from bankbuild.mending.bank import Bank
from bankbuild.mending.mend import print_of
from bankbuild.mending.scene import unread


def scene_problems(subject: str, u: dict, qs: list[dict]) -> list[str]:
    b, uid = Bank(subject), u['id']
    if not (b.units_dir / uid / 'final.json').exists():
        return []
    seen, log, drop, out = b.of(uid, 'scene.json', {}), b.of(uid, 'mended.json', {}), b.drops(), []
    for q in qs:
        h = stem_hash(q['question'])
        if h in drop:
            continue
        why = unread(q, seen)
        if why:
            out.append(f'SCENE {h}: {why}')
        elif seen[h]['verdict'] == 'gap':
            out.append(f"SCENE {h}: the scene reader found a gap: {seen[h].get('needs')}")
        check = log.get(h, {}).get('check') or {}
        if log.get(h, {}).get('steps') and (check.get('of'), check.get('verdict')) != (print_of(q), 'pass'):
            out.append(f'SCENE {h}: mended, and no checker has passed it as it now stands (specs/CHECK_MEND.md)')
    return out

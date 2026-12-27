"""Put a re-checker's small mends into the finals: his own words, exact, before finalize.

    py -m bankbuild.economics_refresh.mend <unit> [<unit> ...]

units/<id>/recheck.json, per question: "verdict": "mend" (sound once this is changed) or "pass"
(with an optional improvement), and
    "mend": [{"where": "question" | "answer" | "choices" | "context", "old": "...", "new": "..."}]
`old` must stand exactly once in that field (for "choices", in one choice). A mend is a clause, not a new
question: the scene reading and the maps move to the new hash, each marked `mended`, and the verdict
becomes `pass`. (A question that was still a `gap` goes back to a scene reader instead.) A mend that cannot be applied leaves the question as the re-checker found it, so finalize
drops it unless he had passed it.
"""
from __future__ import annotations

import sys

from bankbuild.cards.common import stem_hash
from bankbuild.economics_refresh.common import UNITS_DIR, read_json, write_json

MAX_NEW_WORDS = 30      # more than this is a rewrite, and a rewrite needs a reader


def one(q: dict, m: dict) -> str | None:
    """Apply one mend to q in place; return what is wrong with it, or None."""
    where, old, new = m['where'], m['old'], m['new']
    if len(new.split()) - len(old.split()) > MAX_NEW_WORDS:
        return 'too long for a mend'
    if where in ('question', 'context'):
        if q[where].count(old) != 1:
            return f'"{old}" stands {q[where].count(old)} times in the {where}'
        q[where] = q[where].replace(old, new)
        return None
    hit = [i for i, c in enumerate(q['choices']) if old in c]
    if len(hit) != 1:
        return f'"{old}" stands in {len(hit)} choices'
    was = q['choices'][hit[0]]
    q['choices'][hit[0]] = was.replace(old, new)
    if q['answer'] == was:
        q['answer'] = q['choices'][hit[0]]
    return None if len(set(q['choices'])) == 4 else 'two choices came out alike'


def apply(uid: str) -> str:
    d = UNITS_DIR / uid
    final, rc = read_json(d / 'final.json'), read_json(d / 'recheck.json', {}) or {}
    scene, checks = read_json(d / 'scene.json', {}) or {}, rc.get('questions') or {}
    done, bad = 0, []
    for i, q in enumerate(final['questions']):
        h = stem_hash(q['question'])
        mends = (checks.get(h) or {}).get('mend')
        if not mends:
            continue
        new = {**q, 'choices': list(q['choices'])}
        err = next((e for e in (one(new, m) for m in mends) if e), None)
        if err:
            bad.append(f'{h}: {err}')
            continue
        nh = stem_hash(new['question'])
        final['questions'][i] = new
        for key in ('revised', 'added'):
            if h in (final.get(key) or {}):
                final[key][nh] = final[key].pop(h)
        v = checks.pop(h)
        checks[nh] = {**v, 'verdict': 'pass', 'mended': v.pop('mend'), 'was': h}
        if h in scene and scene[h].get('verdict') != 'gap':     # a mended gap is read again
            s = dict(scene[h])
            turned = dict(zip(q['choices'], new['choices']))
            s['fits'] = {turned.get(c, c): w for c, w in (s.get('fits') or {}).items()}
            scene[nh] = {**s, 'mended': 'read before a small mend by the re-checker'}
        done += 1
    write_json(d / 'final.json', final)
    write_json(d / 'recheck.json', {**rc, 'questions': checks})
    write_json(d / 'scene.json', scene)
    return f'{uid}: {done} mended' + (f'; COULD NOT: {bad}' if bad else '')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    for u in sys.argv[1:]:
        print(apply(u))

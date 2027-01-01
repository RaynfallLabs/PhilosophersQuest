"""Put a re-checker's small mends into the finals: his own words, exact, before finalize.

    py -m bankbuild.theology_refresh.mend <unit> [<unit> ...]

units/<id>/recheck.json, per question: "verdict": "mend" (sound once this is changed) or "pass"
(with an optional improvement), and
    "mend": [{"where": "question" | "answer" | "choices" | "context", "old": "...", "new": "..."}]
`old` must stand exactly once in that field (for "choices", in one choice). A mend is a clause, not a new
question: the scene reading and the maps move to the new hash, each marked `mended`, and the verdict
becomes `pass`. A question that was still a `gap`, or whose mend is more than a clause (`heavy`: a new
choice, or more than 8 new words in the stem), goes back to a scene reader instead. A mend that cannot be applied leaves the question as the re-checker found it, so finalize
drops it unless he had passed it.
"""
from __future__ import annotations

import sys

from collections import Counter

from bankbuild.cards.common import stem_hash
from bankbuild.theology_refresh.common import UNITS_DIR, read_json, write_json

MAX_NEW_WORDS = 30      # more than this is a rewrite, and a rewrite needs a reader
HEAVY_STEM, HEAVY_CHOICE = 8, 3     # more new words than this: the old reading no longer holds


def fresh_words(old: str, new: str) -> int:
    return sum((Counter(new.lower().split()) - Counter(old.lower().split())).values())


def heavy(mends: list[dict]) -> bool:
    """Is this more than a clause, so that the question must be read again?"""
    stem = sum(fresh_words(m['old'], m['new']) for m in mends if m['where'] == 'question')
    return stem > HEAVY_STEM or any(fresh_words(m['old'], m['new']) > HEAVY_CHOICE
                                    for m in mends if m['where'] in ('choices', 'answer'))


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
        if h in scene and scene[h].get('verdict') != 'gap' and not heavy(mends):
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

"""The scene reader's sheets and score (specs/SCENE.md).

  scene sheets <name> <unit> [...]   three sheets: stems; stems and choices; the answers
                                     (only the questions that no reader has read as they
                                     now stand, stem and choices)
  scene score  <name>                count the verdicts and print every one that is not clear
  scene save   <name> <unit> [...]   put each unit's verdicts in its scene.json (gates.py reads it)
"""
from __future__ import annotations

import random
import sys

from bankbuild.cards.common import stem_hash
from bankbuild.economics_refresh.common import UNITS_DIR, read_json, unit_questions, write_json
from bankbuild.economics_refresh.brief import BRIEFS, ROOT


VERDICTS = ('clear', 'thin', 'gap')


def unread(q: dict, seen: dict) -> str | None:
    """Why the reading on file does not cover this question as it now stands, or None if it does.
    A reading counts only when it is finished (it has a verdict) and tried these very choices."""
    v = seen.get(stem_hash(q['question']))
    if v is None:
        return 'no scene reader has read this stem'
    if v.get('verdict') not in VERDICTS:
        return 'the scene reading is not finished: it has no verdict'
    tried = {str(c).strip().rstrip('.') for c in (v.get('fits') or {})}
    new = [c for c in q['choices'] if c.strip().rstrip('.') not in tried]
    return f'no scene reader has tried these choices: {new}' if new else None


def sheets(name: str, uids: list[str]) -> list[str]:
    a, b, c = [f'# Sheet A ({name})', ''], [f'# Sheet B ({name})', ''], [f'# Sheet C ({name})', '']
    for uid in uids:
        read = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
        for q in unit_questions(uid)[1]:
            h = stem_hash(q['question'])
            if unread(q, read) is None:
                continue
            ch = list(q['choices'])
            random.Random(h).shuffle(ch)
            grade = q['tier'] + 4
            a += [f'## {h} (grade {grade})', q['question'], '']
            b += [f'## {h}', q['question'], *(f'- {x}' for x in ch), '']
            c += [f'## {h}', q['question'], f"ANSWER: {q['answer']}", '']
    out = []
    for tag, lines in (('A', a), ('B', b), ('C', c)):
        p = BRIEFS / f'scene_{name}_{tag}.txt'
        p.write_text('\n'.join(lines), encoding='utf-8')
        out.append(p.relative_to(ROOT).as_posix())
    brief = BRIEFS / f'scene_{name}.md'
    brief.write_text('\n'.join([
        f'# Brief: scene reader, {name}', '',
        'Read `bankbuild/economics_refresh/specs/SCENE.md` and follow it exactly.', '',
        'The three sheets, to be opened in this order, notes written before the next is opened:',
        *(f'- `{x}`' for x in out), '',
        f'Write your answer to `bankbuild/economics_refresh/_briefs/scene_{name}.json`.', '',
        'Hard rules: do NOT spawn sub-agents or workflows. Never delete or overwrite a path you did not '
        'create. Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Do not run pytest. Do not '
        'touch git. Do not open any other file of the repo.']), encoding='utf-8')
    return [brief.relative_to(ROOT).as_posix(), *out]


def score(name: str) -> dict[str, int]:
    r = read_json(BRIEFS / f'scene_{name}.json', {}) or {}
    n: dict[str, int] = {}
    for h, v in r.items():
        n[v['verdict']] = n.get(v['verdict'], 0) + 1
        if v['verdict'] != 'clear':
            print(f"\n{h} {v['verdict'].upper()}\n  guessed: {v.get('guessed')}\n  could be: {v.get('could_be')}"
                  f"\n  left asking: {v.get('left_asking')}\n  needs: {v.get('needs')}")
    print('\n', n)
    return n


def save(name: str, uids: list[str]) -> None:
    """Verdicts are kept by stem hash, so a changed stem has none until it is read again."""
    r = read_json(BRIEFS / f'scene_{name}.json', {}) or {}
    for uid in uids:
        p = UNITS_DIR / uid / 'scene.json'
        have = read_json(p, {}) or {}
        now = {stem_hash(q['question']) for q in unit_questions(uid)[1]}
        done = {h: v for h, v in r.items() if v.get('verdict') in VERDICTS}
        have = {h: v for h, v in {**have, **done}.items() if h in now}
        write_json(p, have)
        left = sum(unread(q, have) is not None for q in unit_questions(uid)[1])
        print(uid, f'{len(now) - left} of {len(now)} questions read as they now stand')


if __name__ == '__main__':
    if sys.argv[1] == 'save':
        save(sys.argv[2], sys.argv[3:])
    elif sys.argv[1] == 'sheets':
        print('\n'.join(sheets(sys.argv[2], sys.argv[3:])))
    else:
        score(sys.argv[2])

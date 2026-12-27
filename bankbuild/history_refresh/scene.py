"""The scene readers' batches, sheets and verdicts (specs/SCENE.md).

Forked 2026-12-27 from the economics refresh's scene.py, whose check was built after this bank
shipped. The readers' questions are drawn from every unit in a mixed order, so that no question
on a sheet leans on its neighbors, as in the game.

  scene batches <round> [size]   write sheet A and a brief for every shipping question of tiers
                                 3 to 5 that no reader has read as it now stands
  scene next  <batch>            write the reader's next sheet; refuses until the last notes are whole
  scene check <batch>            what is missing from a reader's three files
  scene save  <batch> [...]      put the verdicts in each unit's scene.json (gates.py reads it)
  scene score [round]            count the verdicts, by tier (of one round, or of what stands now)
"""
from __future__ import annotations

import random
import sys
from collections import Counter

from bankbuild.cards.common import stem_hash
from bankbuild.history_refresh.build_bank import drops
from bankbuild.history_refresh.common import HERE, ROOT, UNITS_DIR, load_units, read_json, unit_questions, write_json

WORK = HERE / '_briefs' / 'scene'
VERDICTS = ('clear', 'thin', 'gap')
READ_TIERS = (3, 4, 5)          # Brandon, 2026-12-27: "Mend tiers 3 to 5"
NOTES = {'A': 'notes_A', 'B': 'notes_B', 'C': 'verdicts'}
FIELDS = ('retell', 'guessed', 'could_be')


def unread(q: dict, seen: dict) -> str | None:
    """Why the reading on file does not cover this question as it now stands, or None if it does.
    A reading counts only when it is finished (it has a verdict) and tried these very choices."""
    v = seen.get(stem_hash(q['question']))
    if v is None:
        return 'no scene reader has read this stem'
    if v.get('verdict') not in VERDICTS:
        return 'the scene reading is not finished: it has no verdict'
    tried = {str(c).strip() for c in (v.get('fits') or {})}
    new = [c for c in q['choices'] if c.strip() not in tried]
    return f'no scene reader has tried these choices: {new}' if new else None


def shipping(tiers: tuple[int, ...] = READ_TIERS):
    """(unit id, question) for every question of these tiers that the pick keeps."""
    drop = drops()
    for u in load_units():
        if u['tier'] in tiers:
            for q in unit_questions(u['id'], ('final',))[1]:
                if stem_hash(q['question']) not in drop:
                    yield u['id'], q


def sheet(name: str, tag: str, qs: list[dict]) -> str:
    out = [f'# Sheet {tag} ({name})', '']
    for q in qs:
        h = stem_hash(q['question'])
        out += [f"## {h} (grade {q['tier'] + 4})", q['question']]
        if tag == 'B':
            ch = list(q['choices'])
            random.Random(h).shuffle(ch)
            out += [f'- {c}' for c in ch]
        elif tag == 'C':
            out.append(f"ANSWER: {q['answer']}")
        out.append('')
    p = WORK / f'{name}_sheet_{tag}.txt'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('\n'.join(out), encoding='utf-8')
    return p.relative_to(ROOT).as_posix()


def batches(rnd: str, size: int = 40) -> None:
    todo = []
    for uid, q in shipping():
        if unread(q, read_json(UNITS_DIR / uid / 'scene.json', {}) or {}):
            todo.append({'unit': uid, **{k: q[k] for k in ('tier', 'question', 'answer', 'choices')}})
    todo.sort(key=lambda q: stem_hash(q['question']))
    random.Random(f'scene:{rnd}').shuffle(todo)
    n = max(1, -(-len(todo) // size))
    for i in range(n):
        name, qs = f'{rnd}_b{i + 1:02d}', todo[i::n]
        if not qs or (WORK / f'{name}.json').exists():
            continue
        write_json(WORK / f'{name}.json', qs)
        sheet(name, 'A', qs)
        rel = WORK.relative_to(ROOT).as_posix()
        (WORK / f'{name}_brief.md').write_text(f"""# Brief: scene reader, batch {name} ({len(qs)} questions)

Read `bankbuild/history_refresh/specs/SCENE.md` and follow it exactly.

1. Read `{rel}/{name}_sheet_A.txt` (the stems alone). Write `{rel}/{name}_notes_A.json`.
2. Run `py -m bankbuild.history_refresh.scene next {name}`: it writes `{name}_sheet_B.txt` (the choices).
   Read it and write `{rel}/{name}_notes_B.json`.
3. Run the same command again: it writes `{name}_sheet_C.txt` (the answers). Read it and write
   `{rel}/{name}_verdicts.json`.
4. Run `py -m bankbuild.history_refresh.scene check {name}` and put right anything it names.

Hard rules: do NOT spawn sub-agents or workflows. No web research, no git, no pytest. Open no file of
the repo but SCENE.md, this brief and your own sheets. Write only the three files above. Delete nothing
that you did not make. Change no settings and no environment variables.

Final message, under 100 words: the count of clear / thin / gap, and the three worst.
""", encoding='utf-8')
        print(name, len(qs))
    print(f'{len(todo)} questions unread as they now stand')


def faults(name: str, tag: str) -> list[str]:
    qs = read_json(WORK / f'{name}.json')
    p = WORK / f'{name}_{NOTES[tag]}.json'
    if not p.exists():
        return [f'{p.name} is not written yet']
    notes, bad = read_json(p), []
    for q in qs:
        h = stem_hash(q['question'])
        n = notes.get(h)
        if n is None:
            bad.append(f'{p.name}: no entry for {h}')
        elif tag == 'A':
            bad += [f'{p.name}: {h} lacks {f}' for f in FIELDS if f not in n]
        elif tag == 'B':
            if set(n.get('fits') or {}) != set(q['choices']):
                bad.append(f'{p.name}: {h}: the keys of `fits` are not the four choices, copied exactly')
        elif n.get('verdict') not in VERDICTS or 'left_asking' not in n:
            bad.append(f'{p.name}: {h} lacks a verdict or left_asking')
        elif n['verdict'] != 'clear' and not str(n.get('needs') or '').strip():
            bad.append(f'{p.name}: {h} is {n["verdict"]} but `needs` is empty')
    return bad + [f'{p.name}: unknown hash {h}' for h in sorted(set(notes) - {stem_hash(q["question"]) for q in qs})]


def advance(name: str) -> None:
    qs = read_json(WORK / f'{name}.json')
    for done, new in (('A', 'B'), ('B', 'C')):
        bad = faults(name, done)
        if bad:
            print('Not yet:', *bad, sep='\n  ')
            return
        if not (WORK / f'{name}_sheet_{new}.txt').exists():
            print('written:', sheet(name, new, qs))
            return
    print('Every sheet is out.')


def check(name: str) -> list[str]:
    bad = [b for tag in 'ABC' for b in faults(name, tag)]
    print(*(bad or [f'{name}: whole, {len(read_json(WORK / f"{name}.json"))} read']), sep='\n')
    return bad


def merged(name: str) -> dict[str, dict]:
    a, b, c = (read_json(WORK / f'{name}_{NOTES[t]}.json', {}) or {} for t in 'ABC')
    return {h: {**a.get(h, {}), **b.get(h, {}), **c[h]} for h in c}


def save(names: list[str]) -> None:
    for name in names:
        if check(name):
            continue
        got, by_unit = merged(name), {}
        for q in read_json(WORK / f'{name}.json'):
            by_unit.setdefault(q['unit'], []).append(stem_hash(q['question']))
        for uid, hs in by_unit.items():
            have = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
            have.update({h: {**got[h], 'batch': name} for h in hs})
            write_json(UNITS_DIR / uid / 'scene.json', have)


def score(rnd: str | None = None) -> None:
    n: dict[int, Counter] = {t: Counter() for t in READ_TIERS}
    for uid, q in shipping():
        seen = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
        if rnd is None:
            n[q['tier']]['unread' if unread(q, seen) else seen[stem_hash(q['question'])]['verdict']] += 1
    if rnd is not None:
        for p in sorted(WORK.glob(f'{rnd}_b??.json')):
            v = merged(p.stem)
            for q in read_json(p):
                n[q['tier']][v.get(stem_hash(q['question']), {}).get('verdict', 'unread')] += 1
    for t, c in n.items():
        print(f'T{t}: ' + '  '.join(f'{v} {c[v]}' for v in (*VERDICTS, 'unread')))
    print('all: ' + '  '.join(f'{v} {sum(c[v] for c in n.values())}' for v in (*VERDICTS, 'unread')))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'batches':
        batches(args[0], *(int(x) for x in args[1:]))
    elif cmd == 'save':
        save(args)
    else:
        {'next': advance, 'check': check, 'score': score}[cmd](*args)

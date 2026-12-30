"""The scene readers' batches, sheets and verdicts, for any grade-aligned bank (specs/SCENE.md).

The readers' questions are drawn from every unit in a mixed order, so that no question on a sheet
leans on its neighbors, as in the game. Every command names the bank first:

  scene <subject> batches <round> [size]  write sheet A and a brief for every shipping question that no
                                          reader has read as it now stands
  scene <subject> next  <batch>           write the reader's next sheet; refuses until the last notes are whole
  scene <subject> check <batch>           what is missing from a reader's three files
  scene <subject> save  <batch> [...]     put the verdicts in each unit's scene.json (gate.py reads it)
  scene <subject> show  <batch> [...]     print every question that was not clear, with what it needs
  scene <subject> score [round]           count the verdicts, by tier (of one round, or of what stands now)
"""
from __future__ import annotations

import random
import sys
from collections import Counter

from bankbuild.cards.common import stem_hash
from bankbuild.mending.bank import ROOT, Bank, read_json, write_json

VERDICTS = ('clear', 'thin', 'gap')
TIERS = (1, 2, 3, 4, 5)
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


def shipping(b: Bank):
    """(unit id, question) for every question that the pick keeps."""
    drop = b.drops()
    for u in b.load_units():
        for q in b.unit_questions(u['id'], ('final',))[1]:
            if stem_hash(q['question']) not in drop:
                yield u['id'], q


def sheet(b: Bank, name: str, tag: str, qs: list[dict]) -> str:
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
    p = b.scene / f'{name}_sheet_{tag}.txt'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('\n'.join(out), encoding='utf-8')
    return p.relative_to(ROOT).as_posix()


def batches(b: Bank, rnd: str, size: int = 40) -> None:
    todo = []
    for uid, q in shipping(b):
        if unread(q, b.of(uid, 'scene.json', {}) or {}):
            todo.append({'unit': uid, **{k: q[k] for k in ('tier', 'question', 'answer', 'choices')}})
    todo.sort(key=lambda q: stem_hash(q['question']))
    random.Random(f'scene:{rnd}').shuffle(todo)
    n = max(1, -(-len(todo) // size))
    for i in range(n):
        name, qs = f'{rnd}_b{i + 1:02d}', todo[i::n]
        if qs and (b.scene / f'{name}.json').exists():
            print(f'{name} is already packed and stays as it was: pack what is new under a new round name')
        if not qs or (b.scene / f'{name}.json').exists():
            continue
        write_json(b.scene / f'{name}.json', qs)
        sheet(b, name, 'A', qs)
        rel = b.scene.relative_to(ROOT).as_posix()
        (b.scene / f'{name}_brief.md').write_text(f"""# Brief: scene reader, batch {name} ({len(qs)} questions)

Read `{b.spec('SCENE.md')}` and follow it exactly.
{b.reader_notes()}
1. Read `{rel}/{name}_sheet_A.txt` (the stems alone). Write `{rel}/{name}_notes_A.json`.
2. Run `py -m bankbuild.mending.scene {b.subject} next {name}`: it writes `{name}_sheet_B.txt` (the choices).
   Read it and write `{rel}/{name}_notes_B.json`.
3. Run the same command again: it writes `{name}_sheet_C.txt` (the answers). Read it and write
   `{rel}/{name}_verdicts.json`.
4. Run `py -m bankbuild.mending.scene {b.subject} check {name}` and put right anything it names.

Hard rules: do NOT spawn sub-agents or workflows. No web research, no git, no pytest. Open no file of
the repo but the spec named above, this brief and your own sheets. Write only the three files above. Delete nothing
that you did not make. Change no settings and no environment variables.

Final message, under 100 words: the count of clear / thin / gap, and the three worst.
""", encoding='utf-8')
        print(name, len(qs))
    print(f'{len(todo)} questions unread as they now stand')


def faults(b: Bank, name: str, tag: str) -> list[str]:
    qs = read_json(b.scene / f'{name}.json')
    p = b.scene / f'{name}_{NOTES[tag]}.json'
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


def advance(b: Bank, name: str) -> None:
    qs = read_json(b.scene / f'{name}.json')
    for done, new in (('A', 'B'), ('B', 'C')):
        bad = faults(b, name, done)
        if bad:
            print('Not yet:', *bad, sep='\n  ')
            return
        if not (b.scene / f'{name}_sheet_{new}.txt').exists():
            print('written:', sheet(b, name, new, qs))
            return
    print('Every sheet is out.')


def check(b: Bank, name: str) -> list[str]:
    bad = [x for tag in 'ABC' for x in faults(b, name, tag)]
    print(*(bad or [f'{name}: whole, {len(read_json(b.scene / f"{name}.json"))} read']), sep='\n')
    return bad


def merged(b: Bank, name: str) -> dict[str, dict]:
    one, two, three = (read_json(b.scene / f'{name}_{NOTES[t]}.json', {}) or {} for t in 'ABC')
    return {h: {**one.get(h, {}), **two.get(h, {}), **three[h]} for h in three}


def save(b: Bank, names: list[str]) -> None:
    for name in names:
        if check(b, name):
            continue
        got, by_unit = merged(b, name), {}
        for q in read_json(b.scene / f'{name}.json'):
            by_unit.setdefault(q['unit'], []).append(stem_hash(q['question']))
        for uid, hs in by_unit.items():
            have = b.of(uid, 'scene.json', {}) or {}
            have.update({h: {**got[h], 'batch': name} for h in hs})
            write_json(b.units_dir / uid / 'scene.json', have)


def show(b: Bank, names: list[str]) -> None:
    for name in names:
        got = merged(b, name)
        for q in read_json(b.scene / f'{name}.json'):
            v = got.get(stem_hash(q['question']), {})
            if v.get('verdict') != 'clear':
                print(f"\n{str(v.get('verdict')).upper()} {stem_hash(q['question'])} T{q['tier']} {q['unit']}\n{q['question']}")
                print('  ' + ' | '.join(('*' if c == q['answer'] else '') + c for c in q['choices']))
                print(f"  ASKS: {v.get('left_asking')}\n  NEEDS: {v.get('needs')}")


def score(b: Bank, rnd: str | None = None) -> None:
    n: dict[int, Counter] = {t: Counter() for t in TIERS}
    for uid, q in shipping(b):
        seen = b.of(uid, 'scene.json', {}) or {}
        if rnd is None:
            n[q['tier']]['unread' if unread(q, seen) else seen[stem_hash(q['question'])]['verdict']] += 1
    if rnd is not None:
        for p in sorted(b.scene.glob(f'{rnd}_b??.json')):
            v = merged(b, p.stem)
            for q in read_json(p):
                n[q['tier']][v.get(stem_hash(q['question']), {}).get('verdict', 'unread')] += 1
    for t, c in n.items():
        print(f'T{t}: ' + '  '.join(f'{v} {c[v]}' for v in (*VERDICTS, 'unread')))
    print('all: ' + '  '.join(f'{v} {sum(c[v] for c in n.values())}' for v in (*VERDICTS, 'unread')))


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    b, cmd, args = Bank(argv[0]), argv[1], argv[2:]
    if cmd == 'batches':
        batches(b, args[0], *(int(x) for x in args[1:]))
    elif cmd in ('save', 'show'):
        {'save': save, 'show': show}[cmd](b, args)
    else:
        {'next': advance, 'check': check, 'score': score}[cmd](b, *args)


if __name__ == '__main__':
    main(sys.argv[1:])

"""How often do the shipped questions leave out context that the reader needs?

A measurement only: it reads data/questions/*.json and writes nothing outside this folder.
The reading rules are SCENE.md, copied unchanged from commit 4c4e485c (the economics refresh).

  py bankbuild/scene_check/scene_check.py sample          draw 40 questions a bank (8 a tier) and
                                                          write sheet A and the brief of each
  py bankbuild/scene_check/scene_check.py next <bank>     write the reader's next sheet, and refuse
                                                          until the notes on the last one are whole
  py bankbuild/scene_check/scene_check.py check <bank>    is the reader's file whole?
  py bankbuild/scene_check/scene_check.py score           counts by bank and tier
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BANKS = ('science', 'philosophy', 'animal', 'geography', 'history')
SEED = 20261227
PER_TIER = 8
VERDICTS = ('clear', 'thin', 'gap')
FIELDS = {'A': ('retell', 'guessed', 'could_be'), 'B': ('fits',)}


def stem_hash(stem: str) -> str:
    """The same key as bankbuild/cards/common.py."""
    return hashlib.sha1(stem.strip().encode('utf-8')).hexdigest()[:10]


def read(p: Path):
    return json.loads(p.read_text(encoding='utf-8'))


def sample() -> None:
    out = {}
    for bank in BANKS:
        qs = read(ROOT / 'data' / 'questions' / f'{bank}.json')
        assert len(qs) == 1000, (bank, len(qs))
        rng = random.Random(f'{SEED}:{bank}')
        picked = []
        for tier in range(1, 6):
            pool = sorted((q for q in qs if q['tier'] == tier), key=lambda q: stem_hash(q['question']))
            assert len(pool) == 200, (bank, tier, len(pool))
            picked += rng.sample(pool, PER_TIER)
        for q in picked:
            assert len(q['choices']) == 4 and q['answer'] in q['choices'], q['question']
        out[bank] = [{'hash': stem_hash(q['question']), **q} for q in picked]
        assert len({q['hash'] for q in out[bank]}) == 5 * PER_TIER
    (HERE / 'sample.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for bank in BANKS:
        sheet(bank, 'A', out[bank])
        brief(bank)


def sheet(bank: str, tag: str, qs: list[dict]) -> Path:
    lines = [f'# Sheet {tag} ({bank})', '']
    for q in qs:
        if tag == 'A':
            lines += [f"## {q['hash']} (grade {q['tier'] + 4})", q['question'], '']
        elif tag == 'B':
            ch = list(q['choices'])
            random.Random(q['hash']).shuffle(ch)
            lines += [f"## {q['hash']}", q['question'], *(f'- {c}' for c in ch), '']
        else:
            lines += [f"## {q['hash']}", q['question'], f"ANSWER: {q['answer']}", '']
    p = HERE / f'{bank}_sheet_{tag}.txt'
    p.write_text('\n'.join(lines), encoding='utf-8')
    return p


def brief(bank: str) -> None:
    (HERE / f'{bank}_brief.md').write_text(f"""# Brief: scene reader, the {bank} bank

You are a fresh, blind reader of 40 quiz questions, 8 for each school grade from 5th to 9th.
Read `bankbuild/scene_check/SCENE.md` and follow it exactly. It was written for an economics
bank: wherever it says economics, read {bank}. You are the same sharp, stubborn teenager.

One thing differs from economics. Many of these questions ask for a piece of knowledge (a name,
a place, a cause, a term). That the reader has to KNOW the thing being tested is fair, and is
never by itself `thin` or `gap`. Everything else in SCENE.md stands in full: the scene must be
told, every word and name leaned on must be placed, only one of the four choices may fit what the
stem says, and the answer must satisfy. Judge each question on its own, against SCENE.md and not
against the other questions. There is no right number of gaps to find: do not go easy and do not
invent trouble.

## The sheets, one at a time
The next sheet does not exist until your notes on the last one are saved. Work in this order:
1. Read `bankbuild/scene_check/{bank}_sheet_A.txt` (the stems alone). Write
   `bankbuild/scene_check/{bank}_notes_A.json`: `{{"<hash>": {{"retell": "...", "guessed": ["..."],
   "could_be": ["..."]}}}}` for all 40.
2. Run `py bankbuild/scene_check/scene_check.py next {bank}`. It writes `{bank}_sheet_B.txt`
   (the stems with four choices). Read it and write `bankbuild/scene_check/{bank}_notes_B.json`:
   `{{"<hash>": {{"fits": {{"<each choice, copied exactly>": "no, because ... | could be, unless ..."}}}}}}`
   for all 40.
3. Run the same command again. It writes `{bank}_sheet_C.txt` (the answers). Read it, then write
   `bankbuild/scene_check/{bank}_verdicts.json`: `{{"<hash>": {{"left_asking": "... or none",
   "verdict": "clear|thin|gap", "needs": "..."}}}}` for all 40. Do not go back and change notes A or B.
4. Run `py bankbuild/scene_check/scene_check.py check {bank}` and put right anything it names.

(These three files together hold the fields that SCENE.md asks for in one.)
Keep each note short: a line, not a paragraph. Think about each question for itself; write the
notes by hand and never by a script that fills them in from a pattern.

## Hard rules
- Do NOT spawn sub-agents or workflows. No web research. No git. No pytest.
- Open no file of the repo but SCENE.md, this brief and your own sheets: never `data/`, never
  `sample.json`, never another bank's sheets or notes, never `scene_check.py` itself.
- Write only the three files named above. Delete nothing that you did not make.
- Change no settings and no environment variables (never LOCALAPPDATA, APPDATA, USERPROFILE, HOME).

Final message, under 150 words: the count of clear / thin / gap, and the three worst.
""", encoding='utf-8')


def faults(bank: str, tag: str) -> list[str]:
    """What is missing from the reader's notes on one sheet."""
    qs = read(HERE / 'sample.json')[bank]
    p = HERE / (f'{bank}_verdicts.json' if tag == 'C' else f'{bank}_notes_{tag}.json')
    if not p.exists():
        return [f'{p.name} is not written yet']
    notes, bad = read(p), []
    for q in qs:
        n = notes.get(q['hash'])
        if n is None:
            bad.append(f"{p.name}: no entry for {q['hash']}")
        elif tag == 'C':
            if n.get('verdict') not in VERDICTS or 'left_asking' not in n:
                bad.append(f"{p.name}: {q['hash']} lacks a verdict or left_asking")
            elif n['verdict'] != 'clear' and not str(n.get('needs') or '').strip():
                bad.append(f"{p.name}: {q['hash']} is {n['verdict']} but `needs` is empty")
        else:
            bad += [f"{p.name}: {q['hash']} lacks {f}" for f in FIELDS[tag] if f not in n]
            if tag == 'B' and set(n.get('fits') or {}) != set(q['choices']):
                bad.append(f"{p.name}: {q['hash']}: the keys of `fits` are not the four choices, copied exactly")
    extra = set(notes) - {q['hash'] for q in qs}
    return bad + [f'{p.name}: unknown hash {h}' for h in sorted(extra)]


def advance(bank: str) -> None:
    qs = read(HERE / 'sample.json')[bank]
    for done, new in (('A', 'B'), ('B', 'C')):
        bad = faults(bank, done)
        if bad:
            print('Not yet:', *bad, sep='\n  ')
            return
        if not (HERE / f'{bank}_sheet_{new}.txt').exists():
            print('written:', sheet(bank, new, qs).relative_to(ROOT).as_posix())
            return
    print('Every sheet is out.')


def check(bank: str) -> None:
    bad = [b for tag in 'ABC' for b in faults(bank, tag)]
    print(*(bad or [f'{bank}: whole, 40 of 40 read']), sep='\n')


def score() -> None:
    data = read(HERE / 'sample.json')
    rp = HERE / 'lead_review.json'
    review = read(rp) if rp.exists() else {}
    for label, lead in (('the reader', False), ('after the lead read every gap', True)):
        print(f'\n{label}: clear / thin / gap')
        for bank in BANKS:
            if not (HERE / f'{bank}_verdicts.json').exists():
                continue
            v = read(HERE / f'{bank}_verdicts.json')
            rows = []
            for tier in (1, 2, 3, 4, 5, None):
                got = [review.get(q['hash'], {}).get('verdict', v[q['hash']]['verdict']) if lead
                       else v[q['hash']]['verdict'] for q in data[bank] if tier in (None, q['tier'])]
                rows.append('/'.join(str(got.count(x)) for x in VERDICTS))
            print(f'  {bank:11}', *(f'T{i + 1} {r:7}' for i, r in enumerate(rows[:5])), 'ALL', rows[5])


if __name__ == '__main__':
    {'sample': sample, 'next': advance, 'check': check, 'score': score}[sys.argv[1]](*sys.argv[2:])

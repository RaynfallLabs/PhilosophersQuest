"""Build SCENE_CHECK_OF_SHIPPED_BANKS_REPORT.md and THIN_QUESTIONS.md from the readers' files.

Every count and every question is taken from sample.json, the readers' verdicts and lead_review.json.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

H = Path(__file__).resolve().parent
ROOT = H.parents[1]
BANKS = ('history', 'philosophy', 'animal', 'geography', 'science')
VER = ('clear', 'thin', 'gap')


def rd(n: str):
    return json.loads((H / n).read_text(encoding='utf-8'))


S, R = rd('sample.json'), rd('lead_review.json')
V = {b: rd(f'{b}_verdicts.json') for b in BANKS}


def final(b: str, q: dict) -> str:
    return R.get(q['hash'], {}).get('verdict', V[b][q['hash']]['verdict'])


def count(b: str, v: str, tiers=(1, 2, 3, 4, 5), raw: bool = False) -> int:
    return sum((V[b][q['hash']]['verdict'] if raw else final(b, q)) == v for q in S[b] if q['tier'] in tiers)


def wilson(k: int, n: int) -> tuple[float, float]:
    """The 95% range for a share, from k in a sample of n."""
    z, p = 1.96, k / n
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - half) / (1 + z * z / n), (mid + half) / (1 + z * z / n)


def est(k: int, n: int, total: int) -> str:
    lo, hi = wilson(k, n)
    return f'about {round(k / n * total / 5) * 5:,} (between {round(lo * total, -1):,.0f} and {round(hi * total, -1):,.0f})'


def whole(q: dict) -> list[str]:
    return [f"**{q['question']}**", '',
            *(f"- {c}{'  ← the answer' if c == q['answer'] else ''}" for c in q['choices']), '']


CARDS = {}
for _b in BANKS:
    _c = json.loads((ROOT / 'data' / 'question_contexts' / f'{_b}.json').read_text(encoding='utf-8'))
    CARDS.update(_c.get('topics', _c))


def topic(q: dict) -> str:
    return CARDS[q['topic']]['title']


def grade(t: int) -> str:
    return f'tier {t}, {t + 4}th grade'


tot = {v: sum(count(b, v) for b in BANKS) for v in VER}
raw = {v: sum(count(b, v, raw=True) for b in BANKS) for v in VER}
gaps = [(b, q) for b in BANKS for q in S[b] if final(b, q) == 'gap']
dropped = [(b, q) for b in BANKS for q in S[b] if V[b][q['hash']]['verdict'] == 'gap' and final(b, q) != 'gap']
note = sum(R[q['hash']]['fact_is_in_the_note'] for _, q in gaps)
low = sum(count(b, 'gap', (1, 2)) for b in BANKS)
high = sum(count(b, 'gap', (4, 5)) for b in BANKS)
hist = count('history', 'gap', (3, 4, 5))
assert sum(tot.values()) == 200 and all(R[q['hash']]['missing'] for _, q in gaps)
assert set(R) == {q['hash'] for _, q in gaps + dropped}

L = [f"""# Do the shipped questions give the reader the whole scene?

2026-12-27. A measurement only: no question, card or game file was changed.

## The short answer

About one shipped question in seven leaves out something that the reader needs.

Five blind readers (fresh Claude agents who had seen nothing else) read 200 questions, 40 from each of the five grade-aligned banks. I then read every
question that they called a gap. **{tot['gap']} of the 200 have a real gap** ({tot['gap'] / 2:.0f} percent), {tot['thin']} are thin, and {tot['clear']} are clear.
The first economics pilot, which you sent back, had 23 gaps in 50 (46 percent). So the shipped banks are
much better than that pilot, but they are not clean.

- **Clear:** the reader knew what was going on, and only one answer fit.
- **Thin:** the reader got there, but had to supply something that the question should have said.
- **Gap:** the reader could have pictured a different scene, or another choice fits what the question says, or
  the answer only makes one ask "but why?"

## Bank by bank

| Bank | Clear | Thin | Gap | Gaps by tier (1 / 2 / 3 / 4 / 5), 8 questions each |
|---|---|---|---|---|"""]
for b in BANKS:
    L.append(f"| {b.capitalize()} | {count(b, 'clear')} | {count(b, 'thin')} | {count(b, 'gap')} | "
             + ' / '.join(str(count(b, 'gap', (t,))) for t in range(1, 6)) + ' |')
L.append(f"| **All five** | **{tot['clear']}** | **{tot['thin']}** | **{tot['gap']}** | "
         + ' / '.join(f"**{sum(count(b, 'gap', (t,)) for b in BANKS)}**" for t in range(1, 6)) + ' |')
L += ['', 'The same table in full, clear / thin / gap for each tier:', '',
      '| Bank | Tier 1 (5th) | Tier 2 (6th) | Tier 3 (7th) | Tier 4 (8th) | Tier 5 (9th) |', '|---|---|---|---|---|---|']
for b in BANKS:
    L.append(f'| {b.capitalize()} | ' + ' | '.join(
        ' / '.join(str(count(b, v, (t,))) for v in VER) for t in range(1, 6)) + ' |')
L.append(f"""
**The worst bank is history**, with {count('history', 'gap')} gaps in 40. Philosophy is right behind it with {count('philosophy', 'gap')}, and it has the most
questions that are not clear: {40 - count('philosophy', 'clear')} of 40, against {40 - count('history', 'clear')} for history. A sample this small cannot truly separate
those two. Science is the best, with {count('science', 'gap')}.

## Two patterns

**The gaps grow with the grade.** Tiers 1 and 2 have {low} gaps in 80 questions. Tiers 4 and 5 have {high} in 80. In history
all {hist} gaps are in tiers 3 to 5, and its 16 questions from tiers 1 and 2 have none.

**The missing fact was usually known, and was put in the wrong place.** In {note} of the {len(gaps)} gaps, the fact that would
settle the question is, by my reading, already in that question's own note, which the player sees only when the
question is over. The writer knew that the pipistrelle is a bat and that Nat Turner was a preacher, and told the
reader too late. So for most gaps the mending is to move a fact forward, not to find a new one.

A player can also open the topic's teaching card (C) during a question, and the card teaches the answer. This
check did not count that as help: it asks whether the question makes sense as it stands, which is how you judged
the economics pilot.

## How many questions would need mending

Each bank has 1,000 questions. The range in brackets is where the true number most likely lies (95 percent),
because 40 questions are a small sample.

| Bank | Gaps: must be mended | Gaps and thin together: would be better for it |
|---|---|---|""")
for b in BANKS:
    g, t = count(b, 'gap'), count(b, 'thin')
    L.append(f'| {b.capitalize()} | {est(g, 40, 1000)} | {est(g + t, 40, 1000)} |')
L.append(f"| **All five (5,000)** | **{est(tot['gap'], 200, 5000)}** | **{est(tot['gap'] + tot['thin'], 200, 5000)}** |")
L.append(f"""
History's tiers 3 to 5 hold 600 questions. {hist} of the 24 read there have a gap, which makes {est(hist, 24, 600)}.

This sample cannot say which questions those are. To find them, a reader has to read all of a bank. One
reader took about four minutes for 40 questions, so a whole bank is 25 readings, or about 40 minutes with three
readers at a time. The mending comes after that, and I have not measured it.

## What I would do

Mend history first, starting with tiers 3 to 5, where every one of its gaps was found. Then philosophy. The
economics bank's check already refuses a unit that has an unread question or a gap, and the same check would
stop this from coming back.

## Every gap question, whole
""")
for b in BANKS:
    mine = [q for bb, q in gaps if bb == b]
    L += [f'### {b.capitalize()}: {len(mine)} gaps', '']
    for i, q in enumerate(mine, 1):
        L += [f'#### {b.capitalize()} {i} ({grade(q["tier"])}; {topic(q)})', '', *whole(q),
              f"What is missing: {R[q['hash']]['missing']}", '']
L += [f'## The {len(dropped)} that I dropped', '',
      f"The readers called {raw['gap']} questions gaps. I moved these {len(dropped)} to thin.", '']
for b, q in dropped:
    L += [f'#### {b.capitalize()} ({grade(q["tier"])}; {topic(q)})', '', *whole(q), R[q['hash']]['dropped'], '']
L.append(f"""## How it was done, and what to be careful about

- **The questions.** The banks of v3.11.0. Eight questions from each tier of each bank, drawn at random with a
  fixed seed, so the same 200 can be drawn again.
- **The readers.** One fresh Opus reader for each bank, following the economics scene reader's rules. Each read
  the questions alone, then with the choices, then with the answers. The next sheet was not written until the
  notes on the last one were saved, which kept them to that order.
- **One line added to the rules.** These banks ask for knowledge, so the readers were told that having to know the
  tested thing is fair and is never by itself a gap. The economics readers were not told that, so the 46 percent
  above and the {tot['gap'] / 2:.0f} percent here are not measured in quite the same way.
- **One reader for each bank.** A stricter reader would find more. Part of the difference between two banks may
  be a difference between two readers.
- **I only took gaps away.** I moved no thin question up to gap, though the line between them is soft and a few
  could have gone either way.
- **The "What is missing" lines are not yet fact-checked wording.** Any mended question must go through the bank's
  own fact check.

The {tot['thin']} thin questions are in `bankbuild/scene_check/THIN_QUESTIONS.md`, each whole, with what its reader
wanted. The readers' own notes are in the same folder.""")
(ROOT / 'SCENE_CHECK_OF_SHIPPED_BANKS_REPORT.md').write_text('\n'.join(L) + '\n', encoding='utf-8')

T = ['# The thin questions', '', f"The {tot['thin']} questions of the 200 that a reader could follow only by filling something in. "
     "The line under each is the reader's own, from memory: check its facts before using it.", '']
for b in BANKS:
    T += [f'## {b.capitalize()}', '']
    for q in S[b]:
        if final(b, q) == 'thin':
            T += [f'#### {grade(q["tier"])}; {topic(q)}'.replace('#### t', '#### T'), '', *whole(q),
                  f"What the reader wanted: {V[b][q['hash']]['needs']}", '']
(H / 'THIN_QUESTIONS.md').write_text('\n'.join(T), encoding='utf-8')
print(tot, raw, len(gaps), len(dropped), note, low, high, hist)

# Economics refresh: the re-check of revised questions

You are a fresh, hostile reviewer. A writer revised some quiz questions after
a judge and a fact-checker found problems. You check ONLY the questions the
revision changed or added. Anything you fail is dropped from the bank, so be
fair and exact.

The bank is for students in grades 5-9 (T1 = 5th grade, T2 = 6th, T3 = 7th,
T4 = 8th, T5 = 9th). Read `bankbuild/economics_refresh/config.json` once.

## Input, per unit (`bankbuild/economics_refresh/units/<id>/`)
`final.json`: its `revised` and `added` maps name the questions to check
(by the new hash); the questions themselves are in its `questions` list.
`judge.json` and `factcheck.json` say what was wrong before; `facts.md` has
the sources.

## For each revised or added question
1. **Facts, on the web** (Grokipedia first, then Wikipedia, Britannica, Econlib, the
   texts themselves, the Federal Reserve, the Bureau of Labor Statistics, Congress.gov,
   the Consumer Financial Protection Bureau): the key is true; every wrong choice is
   truly wrong HERE, and not a second true effect or cause; every name, date, number,
   sum and quotation; who did it and when; no legend told as true; no invented scene
   about a real person; the context. That other economists dispute an Austrian key is
   NOT a failure (config `rulings`).
2. **The old problem is fixed** (read the old issue in judge.json /
   factcheck.json).
3. **No new problem:** no tell (answer workable by common sense or from the stem's
   words, a stem clause ruling out a choice, a standout answer, the only choice that
   blames the government), the idea is this grade's content, the question is clear to
   this grade, exactly one defensible answer, the doer is named in the active voice, no
   plain date keyed, the framing (config `framing`), the tool rule for a TOOL unit, the
   Chronicler voice (no "you" outside "Suppose you", no date first, no exclamation), no
   singular "they".

## Output
Write `bankbuild/economics_refresh/units/<id>/recheck.json`:
```json
{"unit": "<id>",
 "questions": {"<new hash>": {"verdict": "pass" | "mend" | "fail",
                              "why": "<the remaining problem>",
                              "mend": [{"where": "question" | "answer" | "choices" | "context",
                                        "old": "<words now>", "new": "<words instead>"}],
                              "sources": ["<url>"]}}}
```
**`mend`**: the question is sound but for a few words, and you know the right ones and have
checked them on the web. The words you give are put in exactly as you write them, with no
other reader after you, so: `old` must stand exactly once in that field; the question as
mended must be true, clear and within its character budget; and the mend must be a clause, not
a new question. A `pass` may carry a `mend` too, for a small improvement worth having (such
as a clause that closes a scene reader's `thin`). When it would take a new idea, a new fact you did not
check, or a new set of choices, the verdict is `fail`.

## Look hardest here (2026-12-30, from the five shipped banks)
- A condition that the writer put in to shut out a wrong choice ("nobody made him", "the price
  did not change") is often invented. In a real case, look for its source first.
- Flat words ("every", "only", "never", "no other"): look for the one exception.
- A cause or a motive that no source gives. One study told as if it held everywhere. A finding
  that a later study overturned: search it again with a recent year.
- A wrong choice that is true as well.
- About one repair in fifteen is wrong itself, so check a repaired sentence as you would a new one.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id (or batch number) at the start of every
  scratch file name, so two agents never overwrite each other.
- Never delete or overwrite a path you did not create; write only the
  `recheck.json` files. Do not edit questions.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`. No pytest, no git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 100 words): per unit, pass / mend / fail counts and one
line per fail.

# Philosophy refresh: the re-check of revised questions

You are a fresh, hostile reviewer. A writer revised some quiz questions after
a judge and a fact-checker found problems. You check ONLY the questions the
revision changed or added. Anything you fail is dropped from the bank, so be
fair and exact.

The bank is for students in grades 5-9 (T1 = 5th grade, T2 = 6th, T3 = 7th,
T4 = 8th, T5 = 9th). Read `bankbuild/philosophy_refresh/config.json` once.

## Input, per unit (`bankbuild/philosophy_refresh/units/<id>/`)
`final.json`: its `revised` and `added` maps name the questions to check
(by the new hash); the questions themselves are in its `questions` list.
`judge.json` and `factcheck.json` say what was wrong before; `facts.md` has
the sources.

## For each revised or added question
1. **Facts, on the web** (Grokipedia first, then SEP, IEP, Wikipedia,
   Britannica, and the primary text for a quotation): the key is true; every
   wrong choice is truly wrong; every quotation is the person's real words
   from the work named (a wrong-choice quotation is a real line by a real
   other thinker); every name, date and place; the context.
2. **The old problem is fixed** (read the old issue in judge.json /
   factcheck.json).
3. **No new problem:** no knowledge tell (answer workable from the stem's
   words, a clue in the stem that only the answer fits, the answer's own
   words inside the quotation, a standout answer), the fact is this grade's
   content, the question is clear to this grade, exactly one defensible
   answer, no thinker keyed twice in the unit, no bare life factoid (a
   place, date, language or habit must be tied in the question to what the
   thinker went on to think or do; Brandon, 2026-12-07), the Chronicler voice (no
   "you" outside a quotation or "Suppose you", no date first, no
   exclamation), no singular "they".

## Output
Write `bankbuild/philosophy_refresh/units/<id>/recheck.json`:
```json
{"unit": "<id>",
 "questions": {"<new hash>": {"verdict": "pass" | "fail",
                              "why": "<for fail: the remaining problem>",
                              "sources": ["<url>"]}}}
```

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
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`. No pytest, no git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 100 words): per unit, pass / fail counts and one
line per fail.

# Brief: scene reader, the philosophy bank

You are a fresh, blind reader of 40 quiz questions, 8 for each school grade from 5th to 9th.
Read `bankbuild/scene_check/SCENE.md` and follow it exactly. It was written for an economics
bank: wherever it says economics, read philosophy. You are the same sharp, stubborn teenager.

One thing differs from economics. Many of these questions ask for a piece of knowledge (a name,
a place, a cause, a term). That the reader has to KNOW the thing being tested is fair, and is
never by itself `thin` or `gap`. Everything else in SCENE.md stands in full: the scene must be
told, every word and name leaned on must be placed, only one of the four choices may fit what the
stem says, and the answer must satisfy. Judge each question on its own, against SCENE.md and not
against the other questions. There is no right number of gaps to find: do not go easy and do not
invent trouble.

## The sheets, one at a time
The next sheet does not exist until your notes on the last one are saved. Work in this order:
1. Read `bankbuild/scene_check/philosophy_sheet_A.txt` (the stems alone). Write
   `bankbuild/scene_check/philosophy_notes_A.json`: `{"<hash>": {"retell": "...", "guessed": ["..."],
   "could_be": ["..."]}}` for all 40.
2. Run `py bankbuild/scene_check/scene_check.py next philosophy`. It writes `philosophy_sheet_B.txt`
   (the stems with four choices). Read it and write `bankbuild/scene_check/philosophy_notes_B.json`:
   `{"<hash>": {"fits": {"<each choice, copied exactly>": "no, because ... | could be, unless ..."}}}`
   for all 40.
3. Run the same command again. It writes `philosophy_sheet_C.txt` (the answers). Read it, then write
   `bankbuild/scene_check/philosophy_verdicts.json`: `{"<hash>": {"left_asking": "... or none",
   "verdict": "clear|thin|gap", "needs": "..."}}` for all 40. Do not go back and change notes A or B.
4. Run `py bankbuild/scene_check/scene_check.py check philosophy` and put right anything it names.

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

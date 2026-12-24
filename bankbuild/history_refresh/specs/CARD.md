# History refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed history bank, whose goal is that a player knows
the human story in order: the great people and what each one did, the events
that made our world and what caused them, about when, and how we know.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier
   story.** For a STORY unit, tell it in the order it happened, one thing
   leading to the next, so the reader could retell it; for a THEME unit, the
   idea and then each case that shows it. Group it into short paragraphs
   (usually 3 to 5).
2. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses plain
   words and short sentences a 10-year-old reads easily; a T5 card (9th grade)
   may use the words the 9th-grade unit teaches. Define each history word in
   plain words where it first appears (a republic, a serf, an armistice).
3. **The opening (40 to 70 words) sets the reader down:** where, about when
   (a century, or "about 250 years ago"), who the sides are, and why it is worth
   knowing.
4. **Dates serve the order.** Give the few dates that hold the story up, not
   every date. An anchor date the unit keys is said once, clearly.
5. **A person did it.** Name who chose, ordered, wrote and fought, in the active
   voice. State a wrong plainly, with who did it to whom and how many; no judging
   adjective, no sermon, no gore.
6. **Say how we know where the grade allows it:** the letter, the law, the ruin,
   the witness. A legend is told as a legend. In an OPEN unit, give each side's
   reasons with who gave them, and no verdict.
7. Everything else is AUTHOR_SPEC: every question's fact taught once, with its
   why; no 6-word run copied from a stem; no long choice pasted; never two of
   one question's wrong choices named (other people and things the unit keys
   may be named, since the card teaches them); a misconception only when named as
   wrong; `teaches` copied word for word; facts only from the questions'
   contexts, stems and the unit's `facts.md`; the length band in the packet;
   no singular "they"; no quiz talk, sources or URLs.

## Your loop
1. Read `_cards/history/bNNN_in.json` (your batch) and, for each topic, the
   unit's `bankbuild/history_refresh/units/<topic>/facts.md`.
2. Write `_cards/history/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate history <batch>`
   (with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).
   Fix every failure; re-run until every card passes.
4. Self-check as a cold reader: from the card alone, could a student of that
   grade pick every keyed answer over its three wrong choices? Check every
   `teaches` sentence carries its own question's key.
5. Your final message: one line per card ("ok" or what you could not fix), the
   gate's summary line, and any "Question errors" you found.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Never delete or overwrite a path you did not create; write only your
  batch's `bNNN_cards.json` (and scratch files in `_cards/history/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- They/them is only plural; every individual is he, she or it.

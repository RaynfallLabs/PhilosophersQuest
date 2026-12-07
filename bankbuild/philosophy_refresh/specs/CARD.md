# Philosophy refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed philosophy bank, whose goal is that a player
knows WHO the great philosophers were, WHEN and WHERE they lived, and can
attribute their quotations and ideas by name.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier
   story.** After the opening, teach the unit's thinkers in the order of
   their lives (or teacher before student), one short paragraph a thinker or
   a theme (usually 3 to 5 paragraphs).
2. **Every thinker the unit keys is introduced with his age and his place**
   ("Epictetus was born a slave in Hierapolis, in what is now Turkey, about
   1,950 years ago, and taught in Rome and then Nicopolis"). Dates as the
   grade reads them: "about 2,400 years ago" or "the 400s BC" at T1-T2, years
   from T3. This is the WHEN and WHERE of the goal.
3. **Quotations: the card must teach whose words they are without copying
   the stem.** The gate forbids a run of 6 or more words shared with any
   stem, and a quote-to-thinker stem prints the quotation. So: name the
   quotation by a SHORT fragment (at most 5 words in a row, in quotation
   marks) and say what it means in your own words, tied to the speaker and
   the work. Example, for a stem that quotes "The unexamined life is not
   worth living": *At his trial, Socrates told the jury that a life without
   questioning is not worth living for a human being: "the unexamined life"
   was no life for him.* Never quote a line the questions do not use, unless
   the fact sheet sources it.
4. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses
   plain words and short sentences a 10-year-old reads easily; a T5 card (9th
   grade) may use the words the unit teaches. Define each term in plain words
   where it first appears.
5. **The opening (40 to 70 words) orients that student:** who these thinkers
   were and why anyone still reads them. A picture a kid can hold (a man
   asking questions in a crowded marketplace) beats a definition.
6. **A misattribution is taught as one** ("the line everyone credits to
   Voltaire was written by Evelyn Beatrice Hall"), never as the wrong
   person's words.
7. Everything else is AUTHOR_SPEC: every question's fact taught once, with
   its why; no 6-word run copied from a stem; no long choice pasted; never
   two of one question's wrong choices named (other thinkers the unit keys
   may be named, since the card teaches them); a misconception only when
   named as wrong; `teaches` copied word for word; facts only from the
   questions' contexts, stems and the unit's `facts.md`; the length band in
   the packet; no singular "they"; no quiz talk, sources or URLs.

## Your loop
1. Read `_cards/philosophy/bNNN_in.json` (your batch) and, for each topic,
   the unit's `bankbuild/philosophy_refresh/units/<topic>/facts.md`.
2. Write `_cards/philosophy/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate philosophy <batch>`
   (with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).
   Fix every failure; re-run until every card passes.
4. Self-check as a cold reader: from the card alone, could a student of that
   grade pick every keyed answer over its three wrong choices? Check every
   `teaches` sentence carries its own question's key.
5. Your final message: one line per card ("ok" or what you could not fix),
   the gate's summary line, and any "Question errors" you found.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Never delete or overwrite a path you did not create; write only your
  batch's `bNNN_cards.json` (and scratch files in `_cards/philosophy/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`. No pytest, no git.
- They/them is only plural; every individual is he, she or it.

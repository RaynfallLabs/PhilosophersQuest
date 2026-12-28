# Economics refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed economics bank, whose goal is that a player knows
core economics and basic financial literacy, and the great economists by what each saw.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier story.** An
   IDEA card says the idea in one plain sentence, then shows it at work case by case.
   A STORY card tells it in the order it happened. A THINKER card gives the man, then
   what he saw, then his own example. A TOOL card has three parts in this order: what
   the tool is, how a careful person uses it, how it goes wrong. Short paragraphs
   (usually 3 to 5).
2. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses plain
   words and short sentences a 10-year-old reads easily; a T5 card (9th grade)
   may use the words the 9th-grade unit teaches. Define each term in plain words where
   it first appears (a shortage, interest, a bond).
3. **The opening (40 to 70 words) sets the reader down** in one concrete scene, says what
   the lesson is about and why it is worth knowing.
4. **Say WHY.** A reader who has the card must be able to work out a case he has not
   seen. Give the chain in plain steps: what buyers do, what sellers do, what is left.
5. **State cause and effect as fact** (config `framing`). No sentence for the other side,
   nothing about who disputes it, no sermon, no judging adjective. Name who did it.
   Meet the common mistake openly and say why it is wrong.
6. **A TOOL card never recommends** a bank, app, fund, coin or company, never forecasts a
   price, and gives a figure that changes only with its year.
7. Everything else is AUTHOR_SPEC: every question's fact taught once, with its
   why; no 6-word run copied from a stem; no long choice pasted; never two of
   one question's wrong choices named (other people and things the unit keys
   may be named, since the card teaches them); a misconception only when named as
   wrong; `teaches` copied word for word; facts only from the questions'
   contexts, stems and the unit's `facts.md`; the length band in the packet;
   no singular "they"; no quiz talk, sources or URLs.
8. **American spelling** (color, labor, center, gray, plow, check, traveled). A proper
   name keeps its own spelling (the Labour Party).

## Your loop
1. Read `_cards/economics/bNNN_in.json` (your batch) and, for each topic, the
   unit's `bankbuild/economics_refresh/units/<topic>/facts.md`.
2. Write `_cards/economics/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate economics <batch>`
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
  batch's `bNNN_cards.json` (and scratch files in `_cards/economics/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- They/them is only plural; every individual is he, she or it.

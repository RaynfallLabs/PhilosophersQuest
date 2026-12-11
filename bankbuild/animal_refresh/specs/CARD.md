# Animal refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed animal bank, whose goal is that a player knows the
animal kingdom: the groups and what makes each one, how animals' bodies work,
how they live, where and with whom, and the deep past, with the most
wonderful animals known by name.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier
   story.** After the opening, teach the unit's facts in the order a teacher
   would: for a GROUP unit, what makes the group and then its members one by
   one; for a THEME unit, the challenge animals face and then each animal's
   answer to it. Group related facts into short paragraphs (usually 3 to 5).
2. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses
   plain words and short sentences a 10-year-old reads easily; a T5 card (9th
   grade) may use the words the 9th-grade unit teaches. Define each science
   word in plain words where it first appears.
3. **The opening (40 to 70 words) orients that student:** what these animals
   are or what this challenge is, where they live, why they are worth
   knowing. A picture a kid can hold (a bat hunting moths in the dark) beats a
   definition.
4. **Show how we know where the grade allows it:** at T1-T2 a thing a kid can
   see or check (a spider's eight legs, a frog's wet skin); at T3-T5 the
   observation or experiment and what it showed.
5. **The animal stays the subject.** Teach the animal; a scientist appears
   only with what he or she found. No feeling stated as fact, no myth told as
   true (name a myth only as a myth), current taxonomy, and never a
   butcher-table frame.
6. Everything else is AUTHOR_SPEC: every question's fact taught once, with its
   why; no 6-word run copied from a stem; no long choice pasted; never two of
   one question's wrong choices named (other animals the unit keys may be
   named, since the card teaches them); a misconception only when named as
   wrong; `teaches` copied word for word; facts only from the questions'
   contexts, stems and the unit's `facts.md`; the length band in the packet;
   no singular "they"; no quiz talk, sources or URLs.

## Your loop
1. Read `_cards/animal/bNNN_in.json` (your batch) and, for each topic, the
   unit's `bankbuild/animal_refresh/units/<topic>/facts.md`.
2. Write `_cards/animal/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate animal <batch>`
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
  batch's `bNNN_cards.json` (and scratch files in `_cards/animal/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- They/them is only plural; every individual is he, she or it.

# Theology refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed theology bank, whose goal is that a player knows the great
stories of the Bible, the Greeks, the Norse, the Irish and the knights, what they mean, and
where they live on.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier story. TELL THE STORY.** A
   STORY card tells it in the order it happened, as you would to a friend, from who these people were to
   how it ended. A MEANING card tells the story or the teaching, then what it says. A LEGACY card takes
   each saying, picture or day with the story inside it. A TELLER card gives the man, then what he did with
   the tale. Short paragraphs (usually 3 to 5).
2. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses plain words and short sentences a
   10-year-old reads easily. Say what a prophet, a titan or a squire is where the word first appears.
3. **The opening (40 to 70 words) sets the reader down** in the story's world: who, where, and what is wrong.
4. **Say WHY.** Why each one did what he did, what he knew and did not know, what the custom was. A reader who
   has the card must be able to retell the story and say what it is about.
5. **One plane** (config `framing`): the same voice for every tradition, "Jesus" and never "the Lord", each
   meaning said as whose it is, no sermon and no sneer. Dark parts plainly, without gore.
6. **The great turns, not the minute details.** A good detail may color a sentence; the card never lists them.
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
1. Read `_cards/theology/bNNN_in.json` (your batch) and, for each topic, the
   unit's `bankbuild/theology_refresh/units/<topic>/facts.md`.
2. Write `_cards/theology/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate theology <batch>`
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
  batch's `bNNN_cards.json` (and scratch files in `_cards/theology/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- They/them is only plural; every individual is he, she or it.

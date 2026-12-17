# Geography refresh: teaching cards for one-tier units

The teaching-card rules are `bankbuild/cards/AUTHOR_SPEC.md` (read it whole,
including the notes from earlier writers). This page says only what is
DIFFERENT for the refreshed geography bank, whose goal is that a player knows
the world: the continents, oceans and great countries and where they lie; the
mountains, rivers and deserts by name; climates and why they fall where they
do; how people live in each region; the world's wonders by name; and from 8th
grade how maps and borders are made.

1. **A unit is one tier, so the card is one lesson, not a tier-by-tier
   story.** After the opening, teach the unit's facts in the order a teacher
   would: for a REGION unit, where the region lies and then its places one by
   one (a short tour, as on a map: north to south, or along a river); for a
   THEME unit, the idea and then each place that shows it. For a map-skills
   unit, teach each skill with a worked example in real places. Group related
   facts into short paragraphs (usually 3 to 5).
2. **Write at the unit's grade, not grade 10.** A T1 card (5th grade) uses
   plain words and short sentences a 10-year-old reads easily; a T5 card (9th
   grade) may use the words the 9th-grade unit teaches. Define each geography
   word in plain words where it first appears (a peninsula, a plateau, a
   meridian).
3. **The opening (40 to 70 words) orients that student:** where on the globe
   this region lies, or what this idea is, and why it is worth knowing. A
   picture a kid can hold (a barge riding the Mississippi past the Gateway
   Arch) beats a definition.
4. **Every place keeps its hook** (Brandon, 2026-12-16): the card tells what
   each place is famous for or what it is like, so a name never arrives bare.
   That is how a player remembers it. A place's culture is welcome flavor
   here (Brandon, 2026-12-16): the jazz of New Orleans, the carpets of Iran,
   the kente cloth of Ghana, a famous ruin or festival, so a strange name
   means something. A place the US government names differently is written
   with the US government's name and the other in brackets, once: the Gulf
   of America (Gulf of Mexico), Mount McKinley (Denali).
5. **Show how we know where the grade allows it:** at T1-T2 a thing a kid can
   see on a map or a globe (the compass rose, the equator); at T3-T5 the
   survey, the satellite or the explorer's record and what it showed.
6. **The place stays the subject.** A person appears only with what he or she
   found or mapped. Climate is descriptive, never alarm; a contested border is
   named as plain fact with each claim attributed; a sacred site is presented
   with its meaning, neither advertised nor dismissed; no legend told as true
   (name a legend only as a legend). No latitude or longitude number beyond the
   equator, the prime meridian and the poles.
7. Everything else is AUTHOR_SPEC: every question's fact taught once, with its
   why; no 6-word run copied from a stem; no long choice pasted; never two of
   one question's wrong choices named (other places the unit keys may be
   named, since the card teaches them); a misconception only when named as
   wrong; `teaches` copied word for word; facts only from the questions'
   contexts, stems and the unit's `facts.md`; the length band in the packet;
   no singular "they"; no quiz talk, sources or URLs.

## Your loop
1. Read `_cards/geography/bNNN_in.json` (your batch) and, for each topic, the
   unit's `bankbuild/geography_refresh/units/<topic>/facts.md`.
2. Write `_cards/geography/bNNN_cards.json`
   (`{"<topic>": {"context_blurb": "...", "teaches": {"<hash>": "<sentence>"}}}`).
3. Run the gate from the repo root:
   `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.cards.gate geography <batch>`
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
  batch's `bNNN_cards.json` (and scratch files in `_cards/geography/work_bNNN/`).
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- They/them is only plural; every individual is he, she or it.

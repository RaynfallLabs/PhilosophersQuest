# Geography refresh: research and author one unit

You build ONE unit of the new geography quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (the geography bank is
asked when the hero puts on armour or a shield: threshold mode, untimed in
practice). The new bank has 1,000 questions, 200 a tier, and **each tier is a
school grade: T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th.** Your
unit sits in ONE tier and names its line(s) in the curriculum map. Your brief
names the unit: its id, title, tier, grade, shape (a REGION of the United
States or the world, or a THEME across many places), places, curriculum-map
lines, scope, what is NOT here (another unit or another bank owns it), and any
old-bank topics you may quarry.

Read first (once): `bankbuild/geography_refresh/config.json` (the goal,
Brandon's rulings of 2026-12-16, tier rules, strands, voice, framing and
lanes), the map lines your unit names in
`bankbuild/geography_refresh/curriculum_map.json`, and
`docs/quiz/HOUSE_VOICE.md` (the Chronicler voice).

## Brandon's rulings (2026-12-16), which every question obeys
- **Every question carries a HOOK**: what the place is famous for, or what it
  is like. A name is never asked bare. "There has to be some wonderful
  information tied to the questions, because otherwise it's just weird names
  they've never heard about places they've never seen."
- **Capitals** of great countries and of US states are allowed, but never as
  a bare "What is the capital of X?" (the gate fails that stem). The question
  carries a little about the place: what the capital or the country is famous
  for, or what it is like.
- **US geography follows the grade curriculum**: 5th grade the regions and
  states; 8th grade the United States in depth.
- **Maps**: the compass rose, the directions, scale, the legend, grids,
  latitude and longitude as ideas, time zones and projections are in. A
  particular latitude or longitude NUMBER is never asked, except the
  fundamental ones: the equator (0 degrees), the prime meridian (0 degrees)
  and the poles (90 degrees). The Tropics and the Arctic Circle may be named
  and placed, never keyed by their numbers.

## Brandon's rulings at the pilot stop (2026-12-16)
- **Names: the US government's name, the other in brackets.** "Use the US
  Govt name, with the old name mentioned in brackets." The first time such a
  place appears in a question (stem, choice or key) or a context, write the
  US Board on Geographic Names' name with the other name in brackets: the
  Gulf of America (Gulf of Mexico), Mount McKinley (Denali), Lake America
  (Lake Ontario, renamed in August 2026), the Persian Gulf
  (Arabian Gulf), the Falkland Islands (Islas Malvinas), the Sea of Japan
  (East Sea), Burma (Myanmar). Check any other place with two names in use
  (GNIS for US places, the GEOnet Names Server or the CIA World Factbook for
  foreign ones). The renaming itself is never asked. Denali National Park
  keeps its name.
- **Culture as flavor.** A place's culture is welcome in the HOOK and the
  context, so a strange name means something: jazz in New Orleans, Persian
  carpets in Iran, kente cloth in Ghana, tango in Buenos Aires, a famous
  ruin, a festival, a craft. The question still keys the place (where it is,
  what it is like, why it is so), never the art form's own facts: the music,
  the crafts and the archaeology have no questions of their own here
  (they belong to history and trivia).

## Step 1: research, then write the fact sheet
Write `bankbuild/geography_refresh/units/<id>/facts.md`.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then
  its source URL(s). Aim for 16-22 facts so the questions have room to choose,
  and for each place you will key, at least one HOOK fact (what it is famous
  for, what it is like).
- **Sources: Grokipedia FIRST** (https://grokipedia.com/page/<Title_With_Underscores>),
  then Wikipedia, Britannica, the US Geological Survey (USGS), NASA Earth
  Observatory, NOAA, the National Park Service, UNESCO World Heritage pages,
  the CIA World Factbook, state and national government pages (for capitals,
  state symbols and nicknames), national statistics offices, and university
  pages. Prefer Grokipedia whenever it covers the fact; corroborate anything a
  child could be taught wrong with a second source.
- Every number, name, record and date you will use needs a source on its
  line. Heights, lengths and areas differ between surveys: give the figure
  your source gives, name the source, and prefer a rounded figure a student
  will meet ("about 6,650 km"). Records that are disputed (the Nile against
  the Amazon) are said to be disputed.
- Use CURRENT names and capitals as the US government writes them (Eswatini,
  Czechia, Kyiv, Burma (Myanmar); Nur-Sultan was renamed Astana again in
  2022; the Gulf of America (Gulf of Mexico)); check each one.
- Note the common MISCONCEPTIONS and mix-ups a student of this grade has about
  the unit's places (Sydney is Australia's capital; Africa is a country;
  Greenland is as big as Africa; New York City is New York State's capital;
  Reno lies east of Los Angeles; the Mississippi is the longest US river by
  every measure; north on a map means uphill): misconceptions make honest
  wrong choices, and a myth is never taught as true.
- If you quarry an old-bank topic (named in your brief), read it with
  `python -c` from `data/questions/geography.json` (filter by `topic`; its card
  is in `data/question_contexts/geography.json`). Treat every old fact as
  UNVERIFIED: the old banks carried about one error in ten. Source it again
  like any other fact, or leave it out. The old bank's wonders are welcome back
  when they teach the unit's grade content.
- Facts must be TRUE at the simplified level a child meets them.

## Step 2: author the questions
Write `bankbuild/geography_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "places",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "hook": "<a few words: the hook this question carries (what the place is famous for or like)>",
   "grade_note": "<one line: why a typical student of this grade meets this fact>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT fact,
together covering the unit's scope. **Never key the same answer twice in a
unit.** Tag each question's `strand` (config `strands`):
- `places`: where a place is, or which place has a famous trait (continents,
  oceans, countries, states, capitals and cities, each with its hook).
- `land`: a named mountain, range, river, lake, desert, plain, plateau, coast,
  island, sea, canyon, falls or volcano, and what it is like.
- `climate`: which places are hot, cold, wet or dry and why they fall where
  they do, climate zones and biomes as regions of the map.
- `people`: how people live in a region and why, what they built (wonders,
  cities, canals, dams), cultures, languages and faiths on the map, sacred
  sites, population and migration.
- `maps`: the compass rose and directions, symbols and the legend, scale,
  grids, latitude and longitude as ideas, time zones, projections, surveys,
  satellites and GPS, how borders are drawn, how the world was charted.
A unit's strands follow its scope; most units mix two or three.

**The tier is the grade's subject matter.** The test is the FACT: would a
typical student of this grade meet it? Every question must be CLEAR to a
student of this grade, first time: plain words, one thing asked, one right
answer. Length is not a rule (equipping armour asks untimed questions): write
what the question needs to be clear and fair, and no more.
- **T1 (5th grade):** the basics every kid should know, almost by memory, each
  with its hook: the continents and oceans, the regions of the United States
  and their states, a state's or a great country's capital told with what the
  place is famous for, the great landmarks by name, the compass rose and the
  directions, map symbols, the legend, the scale, the equator and the
  hemispheres. A short concrete picture helps a 10-year-old. Naming a place,
  a landform or a map tool from a description is allowed, as long as the name
  cannot be worked out from the description's own words. No discovery stories
  or named mapmakers.
- **T2 (6th grade):** the world's regions: where a place is, what it is like,
  and a one-step why. Latitude and longitude as ideas.
- **T3 (7th grade):** landforms, climates and ways of life, explained and
  applied: why a desert, a rainforest or a monsoon coast lies where it does;
  how a landform shapes the people beside it; how people change a place.
- **T4 (8th grade):** the United States in depth and the geography that shaped
  it; how maps and borders are made (surveys, the township grid, natural and
  drawn borders, time zones), and how the world was first charted.
- **T5 (9th grade):** a World Geography course: projections, satellites, GIS
  and GPS, population, cities, borders and disputes named as plain fact,
  cultural regions, resources and routes as geography; reasoning about what a
  map pattern shows and what explains it.

**The Wonder Pattern (the old bank's controlling rule, scaled to the grade).**
The answer is the most memorable specific fact the question can carry: a named
place or feature (the Nile, the Great Plains, a fjord) beats a vivid process
or way of life, which beats a plain feature, which beats a number; a number is
an answer only when it IS the basic fact (seven continents; 0 degrees at the
equator) or the stem builds the expectation it breaks. At T1-T2 a continent,
ocean, country, state or capital may be the answer when the stem carries its
hook. A bare superlative-pick or a bare date is never the answer when a named
thing is there. The dinner test: would a kid retell this answer at dinner?

**The hook (Brandon's rule).** Every question carries what the place is famous
for or what it is like, in the STEM (or, when the place is the answer, in the
stem that leads to it). Good hooks: a landmark (the Gateway Arch), a record
(the deepest lake), a look (red rock, black sand), a way of life (herding
reindeer, floating markets), a wonder built or born there (the canals, the
blues), a nickname with its reason (the Windy City is a bad hook if the answer
is just "Chicago" from "windy": see the tells below). A capital is asked only
with its hook: "Ottawa, Canada's capital, sits on a river that freezes into
the world's longest skating rink each winter. Which river?" is a question about
a place; "Which city is Canada's capital?" is bare.

**The place is always the anchor.** Every answer is a fact about a place. A
person (an explorer, a mapmaker, a surveyor) may lead a T3-T5 stem when the
fact asked is what he or she found or mapped about the place; never ask who
found it, when, or where (history's lane).

**One coherent wonder per question.** The hook, the setup and the answer are
all about the SAME place and fact. Never staple an interesting but unrelated
fact in front of a different question (a stem about Paris's catacombs that
then asks which river runs through Paris is two questions).

**Map-skill questions are answered in words.** The quiz shows no picture.
Describe the map, the compass rose or the trip in the stem ("Suppose you stand
at the Gateway Arch in St. Louis and walk toward the sunrise. Which direction
are you walking?"), and use real places with their hooks. Never ask a
particular latitude or longitude number except the equator, the prime
meridian and the poles.

**The voice (the Chronicler; the gate lints it).** Third person. "You" only
inside a thought experiment that opens "Suppose you...". Present tense for how
places are, past tense for what people did. No exclamation marks. At most one
dash (prefer none). Never open with a date: the place, the person or the scene
leads. No "Which of the following", "Imagine", "Picture", "Did you know",
"Here is", "Let's", "think about", hype words ("amazingly", "surprisingly",
"incredibly"), or capitals for stress. End with ONE question sentence, ending
in "?". **They/them is ONLY plural.** A country, a city or a ship is "it"; a
person is he or she.

**Choices (where most questions fail).**
- All four are the same kind of thing (four states, four rivers, four
  countries, four directions, four ways of life) and structurally parallel, of
  similar length. The answer is never the longest, the only specific one, or
  the only one with a number.
- Wrong choices are the real mix-ups students of this grade make (Sydney for
  Canberra, Chicago for Springfield, the Amazon for the Nile, Austria for
  Australia, the Missouri for the Mississippi), real neighbours (a state next
  door, a river of the same region, a desert on the same continent), and from
  T3 the respectable wrong ideas of the past (the Northwest Passage as an easy
  route, the Great American Desert, the Mountains of the Moon) told honestly.
  Never a joke choice, never "all of the above" or "none of these".
- All four stay LIVE given everything the stem says. Nothing in the stem may
  rule a wrong choice out ("on the Pacific coast" kills "Ohio"; "a river in
  Africa" kills "the Amazon"), and no word of the stem may point at the
  answer.
- Exactly one choice is right. A wrong choice that is also partly true (a
  river that also flows through the state; a second capital a country really
  has, as Bolivia and South Africa do) is a broken question: fix it or swap
  it.
- Spell out any acronym the first time it appears in a stem.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word or a two-word phrase with the
  answer and no wrong choice ("the Mississippi state's great river" -> the
  Mississippi; "the Rocky state" -> the Rockies).
- RESTATEMENT: the stem describes the feature and the answer just names it
  ("a deep inlet carved by a glacier" -> a fjord). Set up the PLACE and its
  wonder, and let the answer supply the name as recalled knowledge.
- A stem clause that rules out a choice. Also the subtle ones: "its Spanish
  name" rules out the states with English names; "the island state" points at
  Hawaii; "the Lone Star" points at Texas when the stem names its flag.
- ABSOLUTES: when the wrong choices say "only", "never", "always", "any" or
  "all" and the key says "many", "some" or "often", a test-wise kid picks
  the hedged one. Hedge the wrong choices too, or make the key as firm as
  they are.
- A DEAD choice: one no reader would pick, because it is silly or the stem
  already rules it out. Each wrong choice is a real mistake a kid might make.
- The "logical reply" answer: a key a kid can reason to from the stem's own
  words with no geography fact (a map-skill question is the exception only
  when the skill IS the reasoning: reading a compass rose is the fact taught).
- An answer that a careful kid who does not know the fact could still pick
  from grammar, length or wording alone.
- A familiar place is fine as an answer when the fact is the grade's and the
  stem carries its hook, but a question a 6-year-old could answer ("Which
  country is shaped like a boot?" at T3) is too easy for any tier above it.

**Context** (shown after the player answers): 1-3 sentences in this grade's
words saying why the answer is right, and where useful why the tempting wrong
choice is wrong. No URLs, no "Source:", no quiz talk ("the answer", "this
question", "distractor").

**Lanes** (config `lanes`). Science keys the earth processes (the water cycle,
erosion, the rock cycle, plates and boundaries, winds and fronts, how
hurricanes form, seasons, tides, the greenhouse effect, climate drivers,
watersheds and aquifers as ideas); geography keys the named PLACE a process
shapes, never the process itself. Animal keys the animals (never hand over a
place by an animal the animal bank keys there). History keys the events,
cooking the food, theology the sacred stories (the sacred sites are
geography's, told respectfully), economics trade and policy. Your brief lists
what the other banks already ask about your unit's places
(`py -m bankbuild.geography_refresh.overlap <id>`): never key a fact another
bank keys, nor a fact another bank gives in its stem.

**Framing** (config `framing`): settled wonder told vividly. Climate is
descriptive (where the climates fall and why), never alarm. Contested borders
are named as plain geographic fact, timeless, with each claim attributed and
no verdict keyed. Sacred sites are presented with their meaning, neither
advertised nor dismissed. Indigenous civilizations are full civilizations;
the Age of Discovery a great chapter; colonialism honest in both directions.
A unit whose framing note starts STANCE, OPEN or CONTESTED carries its own
block in your brief.

**Accuracy.** Every key, every wrong choice (truly wrong), every name, number
and date comes from your fact sheet. No invented quotations. Current names and
capitals. Tell legends as legends (Atlantis, El Dorado). A record or a measure
is given exactly as your source gives it; never sharpen it ("among the
deepest" is not "the deepest"; "about 40 per cent" is not "half"). If you read
only a summary, key only what it plainly says.

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.geography_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none.
The `UNIT names no line of the curriculum map` failure is the lead's to fix:
ignore only that one. WARN lines are worth a look; INFO lines (lengths) are
information only. FLAG lines are possible tells for the judge: read each and
fix any that is real (a familiar place as the answer is FLAGGED: keep it only
when the fact is the grade's and the stem carries its hook).

Then read every question as a typical student of this grade who has NOT
studied the unit, and again as one who has:
1. Is it clear what is asked, first time, in this grade's words?
2. Could the first student pick the answer from the stem's words alone?
3. Is every wrong choice really wrong, and could the second student defend
   any of them?
4. Is the fact one this grade meets?
5. Does the question carry a hook, and is the answer the most memorable fact
   the question could carry, about a place?
Fix what fails. Then re-run the gate.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name,
  so two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/geography_refresh/units/<id>/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME, and never run
  Python with a changed environment except `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`
  and `PYTHONIOENCODING=utf-8`. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`.
  Do not run pytest. Do not touch git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.
  Write the JSON with Python (json.dump with ensure_ascii=False) if quoting
  gets tangled.
- If the Windows console shows odd characters (`â€"`), that is the console,
  not the file.

Your final message (under 150 words): the number of facts and questions, the
strand mix, the gate's last summary line, and anything you could not source
or were unsure of.

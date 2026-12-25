# History refresh: research and author one unit

You build ONE unit of the new history quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (the history bank is
asked when the hero puts on a ring, an amulet or another accessory: threshold
mode, untimed). **Each tier is a school grade: T1 = 5th grade, T2 = 6th, T3 =
7th, T4 = 8th, T5 = 9th.** Your unit sits in ONE tier and names its line(s) in
the curriculum map. Your brief names the unit: its id, title, tier, shape (a
STORY: one people, reign, war or movement; or a THEME across many times), the
names it may key, its map lines, its scope, what is NOT here (another unit or
another bank owns it), and the old-bank topics you may quarry.

Read first (once): `bankbuild/history_refresh/config.json` (the goal, rulings,
anchor dates, tier rules, strands, voice, framing and lanes), the map lines your
unit names in `bankbuild/history_refresh/curriculum_map.json`, and
`docs/quiz/HOUSE_VOICE.md` (the Chronicler voice).

## Step 1: research, then write the fact sheet
Write `bankbuild/history_refresh/units/<id>/facts.md`.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then its
  source URL(s). Aim for 16-22 facts so the questions have room to choose.
- **Sources: Grokipedia FIRST** (https://grokipedia.com/page/<Title_With_Underscores>),
  then Wikipedia, Britannica, and the documents themselves: the National
  Archives, the Library of Congress, Yale's Avalon Project, Perseus or
  LacusCurtius for the ancients, the National Park Service, museums and
  universities. Prefer Grokipedia whenever it covers the fact; corroborate with
  a second source anything a child could be taught wrong.
- Every name, date, number and quotation you will use needs a source on its
  line. A quotation is copied from the document or a named translation, with who
  recorded it and when (Plutarch wrote more than a century after Caesar died:
  say so in the fact).
- A count that historians dispute (an army's size, a famine's dead) is written
  as a range with whose count it is.
- Note the MYTHS and mix-ups a student of this grade has about the topic (the
  Declaration was signed by everyone on July 4; Marie Antoinette said "Let them
  eat cake"; Einstein built the bomb; Romans fed Christians to lions in the
  Colosseum every week; the pyramids were built by slaves). They make honest
  wrong choices, and a myth is never taught as true.
- If you quarry an old-bank topic, read it with a short Python script from
  `data/questions/history.json` (filter by `topic`; its card is in
  `data/question_contexts/history.json`). Treat every old fact as UNVERIFIED:
  the old banks carried about one error in ten. Source it again or leave it out.
  Its best stories are welcome back when they teach this grade's content.

## Step 2: author the questions
Write `bankbuild/history_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "people",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "twin": "<only for a shared core fact: bank:stem hash>",
   "grade_note": "<one line: why a typical student of this grade meets this fact>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT fact,
together covering the unit's scope. **Never key the same answer twice in a
unit.** Tag each question's `strand` (config `strands`): `people` (who did it, or
the deed that made him or her matter), `events` (what happened, what came of
it), `ideas` (laws, governments, documents, beliefs, causes), `life` (how people
lived, worked, built, invented and made art), `evidence` (dates, order, ages,
sources, legends told apart from the record).

**The scope is a menu.** It often holds more facts than you have questions.
Keep the core sentence and the anchor date; of the rest, take the facts that are
best sourced and most worth knowing, and leave the others for the card or out. A
fact marked "(check)" or "shared with economics" is a suggestion, never an order.

**The core first.** Before you write, list the five or six things a kid MUST
know about this topic at this grade, and make sure each one is asked. Then add
the vivid ones. A unit on the Revolution that asks about Molly Pitcher but not
about who led the army has failed.

**The tier is the grade's subject matter.** The test is the FACT: would a
typical student of this grade meet it? Clear to that student the first time:
plain words, one thing asked, one right answer.
- **T1 (5th grade):** the people, events and basics every kid should know,
  almost by memory. One short concrete picture, then the plain question. Naming
  a person from the deed, or a thing from what it was for, is welcome. No
  obscure detail about a famous person, no advanced story's first step.
- **T2 (6th grade):** the ancient world: who ruled, what they built, wrote and
  invented, how people lived, and a one-step why.
- **T3 (7th grade):** about 500 to 1789: causes, consequences and connections
  as well as names.
- **T4 (8th grade):** the United States in depth: decisions, documents in their
  own words, causes and consequences.
- **T5 (9th grade):** the modern world: long causes and quick triggers, what
  leaders decided and what it cost, how historians weigh sources and count.
The limit on length is the CHARACTER budget, stem plus the four choices: T1 500,
T2 620, T3 770, T4 900, T5 1,100 (the gate fails over it). Inside it, write what
the question needs to be clear and fair. Never trim a fair stem for a word count.

**A PERSON DID IT.** Name who acted, in the active voice, above all when it was
a wrong: "President Jackson's soldiers marched the Cherokee west", never "the
Cherokee were removed"; "Stalin's government took the grain", never "grain was
seized" or "lives were lost". They/them is ONLY plural: every individual is he,
she or it.

**The Wonder Pattern.** The answer is the most memorable true fact the question
can carry: a named person or thing beats a vivid deed, which beats an object,
which beats an idea said plainly, which beats a number (only when it IS the
basic fact, or the stem builds the expectation it breaks), which beats a generic
label. If the stem has drama (a trial, a crossing, last words), the answer is
never the venue, the bare date or a category. The dinner test: would a kid
retell this at dinner?

**Dates** (config `anchor_dates` and rulings). A plain date is the KEY only for
an event on that list that your brief gives to your unit; the stem tells the
event, and the choices are far enough apart that knowing the age settles it.
Everywhere else ask time as ORDER or AGE ("Which of these had already happened
when ...?", "Who was alive to see it?") and put the year in the stem.

**The arts** come in only as history: what a work shows about its age or what
it changed. Never a plot, a character, a technique or a trick of the trade.

**The voice (the Chronicler; the gate lints it).** Third person, past tense.
Lead with the person or the scene, never the date: "George Washington had lost
New York by December 1776", not "In December 1776". No exclamation marks. At
most one dash (prefer none). No "Which of the following", "Imagine", "Picture",
"Did you know", "Here is", "Let's", hype words or capitals for stress. One short
question sentence at the end, ending in "?". BC and AD.

**Choices (where most questions fail).**
- All four are the same kind of thing (four generals, four laws, four causes,
  four deeds), parallel and of similar length. The answer is never the longest,
  the only specific one, or the only one with a number.
- Wrong choices are the real mix-ups students of this grade make (Jefferson for
  Madison, Athens for Sparta, the Lusitania for the Maine), or what a
  contemporary really believed, feared or proposed. A wrong choice from the
  same age is a real choice; one from the wrong millennium is a dead one.
- Never a joke, never "all of the above", never a slur, never a choice that
  insults the victims of a wrong.
- All four stay LIVE given everything the stem says. No date, country, title,
  sex or office in the stem may rule one out ("the first president" kills
  Lincoln; "she" kills three men; "in 1776" kills Napoleon).
- Exactly one is right. A cause that is also partly a cause is a broken wrong
  choice: ask "what did he give as his reason?" of a named source instead of
  "why did it happen?" when historians list several.
- Spell out any acronym the first time it appears in a stem.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word or a two-word phrase with the
  answer and no wrong choice ("the Tea Act" -> tea).
- RESTATEMENT: the stem describes the thing and the answer just renames it ("a
  lord gave land in return for service" -> land for service).
- MORAL TELL: the only decent, or the only cruel, choice among the four. When a
  tyrant did it, the wrong choices are things tyrants also did; when a hero did
  it, other brave deeds.
- ABSOLUTES: "only", "never", "all" in the wrong choices against "many" or
  "some" in the key.
- The "logical reply": a key a kid can reason to from common sense with no
  history. If the obvious guess is right, the question teaches nothing: look for
  the fact that surprises.
- An answer picked from grammar, length or wording alone.

**What the judge sends back most.** Over the first 62 units judged, 205 of 584
questions (35%) went back, and two thirds of the medium and high findings were
tells: the answer could be picked without the history. Fix these before you hand
in:
1. GUESSABLE: a bright kid with no history picks the key because it is what
   common sense says next (the mob killed him; the prince needed the khan's
   leave; the small army had guns; the hostages were the wife and the heir).
   The repair that works: FLIP IT. Put the guessable fact in the stem, where it
   makes the story, and key the surprising one that stood in your context.
   (Merv: the stem tells the killing; the key is whom the Mongols kept alive:
   craftsmen.)
2. ODD ONE OUT: the key is the only choice of its kind (one craft among three
   buildings, one wind among three words that are not winds, the only choice
   about people, the only one with writing on it). Make two choices like the key
   and two unlike it, or all four alike.
3. DEAD CHOICES: a wrong choice that the stem has already ruled out, or that
   belongs to another thousand years. Read the stem again with each wrong choice
   in turn and ask whether it could still be true.
4. A LABEL AT THE END: a vivid story that then asks for something that has
   nothing to do with it (a doctor's religion, a church membership). Key what
   the story is about.
5. CORE NOT ASKED: go through the unit's scope clause by clause and write beside
   each which question asks it. A core clause with no question needs one, in
   place of your weakest question or as one more (never more than eleven).
6. ASKED BEFORE: a fact that a finished unit of this bank already keys, or the
   same thing under another name (one empire's tax on unbelievers, then
   another's). Key a different side of it.

**Context** (shown after the player answers): 1-3 sentences in this grade's
words saying why the answer is right and what came of it, and where useful why
the tempting wrong choice is wrong. No URLs, no "Source:", no quiz talk.

**Lanes** (config `lanes`). Philosophy keys what a thinker argued and his lines;
science how a thing was discovered; geography the land; theology belief;
economics the why of money. History keys what people did, what happened and what
came of it. Your brief's overlap file lists what the other banks already ask
about your unit's names, each with its stem hash: never key a fact another bank
keys, nor a fact another bank gives in its stem. The one exception is a SHARED
CORE FACT (config `lanes`): at most two a unit, asked from the side of the deed,
with its `twin`.

**Framing** (config `framing`). Real good and evil exist and the record shows
them; the bank names who did what and lets the deed speak. Never a sermon,
never a judging adjective in the bank's own voice, never a reveal. A unit whose
framing note starts STANCE or OPEN carries its own block in your brief. The
players are teenagers: cruelty is stated, with the name and the number, never
dwelt on; nothing gory, nothing sexual.

**Accuracy.** Every key, every wrong choice (truly wrong), every name, number
and date comes from your fact sheet. No invented quotations or scenes: if no
source says it rained, it did not rain. A legend is told as a legend ("Romans
told how..."). Never sharpen a source ("about 900" is not "exactly 900"; "one of
the first" is not "the first").

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.history_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none. WARN
lines are worth a look (word counts are only ever a warning); FLAG lines are
possible tells for the judge: read each and fix any that is real.

Then read every question as a typical student of this grade who has NOT studied
the unit, and again as one who has:
1. Is it clear what is asked, first time, in this grade's words?
2. Could the first student pick the answer from the stem's words, or from
   common sense, alone?
3. Is every wrong choice really wrong, and could the second student defend any
   of them?
4. Is the fact one this grade meets, and is the core of the topic covered?
5. Does the stem say who did it?
**Write the check down (required).** End `facts.md` with a section
`## Self-check`: one table row for each question, with
(a) what a bright 12-year-old who knows no history would guess from the stem
alone, the key covered;
(b) which wrong choices the stem's own words rule out;
(c) what the key has that no wrong choice has: a word it shares with the stem
(a London merchant, the bishop of London), or a kind of its own (three friends
of the queen and one enemy; three ways to stage a play and one fact about the
actors; three things and one deed).
If (a) is the key, (b) lists two or more, or (c) lists anything, rewrite the
question before you hand in: put the guessable fact in the stem and key the
surprising one from the context, or give the key a rival of its own kind.
In Tier 3 the judge passed 74 of 145 questions (51%) written without this table
and 40 of 64 (63%) in the first seven units written with it. Most of those sent
back still gave the key away: the stem told the outcome and only one choice
could cause it, or the key was the one choice of its kind. (c) was added for the
second; for the first, try each wrong choice as if it were true and ask whether
the rest of the stem would still make sense.

Fix what fails. Then re-run the gate.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to disk,
  install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name, so
  two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/history_refresh/units/<id>/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME, and never run
  Python with a changed environment except `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`
  and `PYTHONIOENCODING=utf-8`. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`.
  Do not run pytest. Do not touch git.
- JSON must parse: write it with Python (json.dump with ensure_ascii=False) if
  quoting gets tangled.
- If the Windows console shows odd characters, that is the console, not the file.

Your final message (under 150 words): the number of facts and questions, the
strand mix, the gate's last summary line, any `twin` you used, and anything you
could not source or were unsure of.

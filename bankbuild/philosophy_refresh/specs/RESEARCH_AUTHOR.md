# Philosophy refresh: research and author one unit

You build ONE unit of the new philosophy quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (philosophy identifies
the items the hero finds: one question, untimed; a wrong answer stuns the hero
for 10 turns). The new bank has 1,000 questions, 200 a tier, and **each tier
is a school grade: T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th.**

**The goal (Brandon, 2026-12-06):** a kid who completes the bank should know
WHO the great philosophers were, WHEN they lived and WHERE, and should be able
to attribute classic quotes and ideas to them by name. The bank teaches
RECOGNITION: a thinker known by his words, his ideas, his life, his time and
his place, and told apart from his neighbours.

Your brief names the unit: its id, title, tier, grade, era, thinkers,
curriculum-map lines, scope, what is NOT here (it belongs to another unit),
and any old-bank topics you may quarry.

Read first (once): `bankbuild/philosophy_refresh/config.json` (the tier rules,
strands, voice, quote rule, when-and-where rule, framing and lanes) and
`docs/quiz/HOUSE_VOICE.md` (the Chronicler voice).

## Step 1: research, then write the fact sheet
Write `bankbuild/philosophy_refresh/units/<id>/facts.md`.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then
  its source URL(s). Aim for 16-24 facts so the questions have room to choose.
- **Sources: Grokipedia FIRST** (https://grokipedia.com/page/<Title_With_Underscores>),
  then the Stanford Encyclopedia of Philosophy (plato.stanford.edu), the
  Internet Encyclopedia of Philosophy (iep.utm.edu), Wikipedia, Britannica,
  and the primary texts themselves (Project Gutenberg, Perseus, the Internet
  Classics Archive, the Chinese Text Project, Wikisource). Prefer Grokipedia
  whenever it covers the fact; corroborate anything a child could be taught
  wrong with a second source.
- **Every thinker in the unit gets a line with his dates and his places**
  (born where, worked where), sourced. Use "c." and say so when dates are
  uncertain (Laozi's are legendary; say that).
- **Quotations (the quote rule; this is where old banks went wrong):**
  - Record each quotation with its WORK and its PLACE in the work (Plato,
    *Apology* 38a; *Analects* 15.24; *Leviathan* ch. 13; Marcus Aurelius,
    *Meditations* 4.3), and the translation for a non-English line (or
    "usually translated").
  - Find it in the primary text or a reputable scholarly source quoting the
    text. A line found only on quote websites (BrainyQuote, Goodreads) is
    DROPPED.
  - A famous paraphrase is recorded as a paraphrase ("often quoted as...").
    A famous misattribution is recorded as one, with who really wrote it.
  - A reported saying is recorded as reported (Heraclitus's river reaches us
    through Plato's *Cratylus* 402a).
- Note the common MISCONCEPTIONS and mix-ups a student has (which Greek
  taught whom, Stoic vs Epicurean, "the ends justify the means" as
  Machiavelli's own words): mix-ups make honest wrong choices.
- If you quarry an old-bank topic (named in your brief), read it with
  `python -c` from `data/questions/philosophy.json` (filter by `topic`).
  Treat every old fact as UNVERIFIED (the old banks carried about one error
  in ten). Source it again like any other fact, or leave it out.
- Facts must be TRUE at the simplified level a child meets them.

## Step 2: author the questions
Write `bankbuild/philosophy_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "words",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "grade_note": "<one line: why a student of this grade meets this fact and can grasp it>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT fact,
together covering the unit's scope. **Never key the same answer twice in a
unit**, so each thinker is an answer at most once. Tag each question's
`strand`:
- `words`: the quote and who said it, either way round.
- `ideas`: the idea and whose it is, either way round, or what a line or a
  thought experiment means.
- `lives`: who, when and where: land, city, century or age, teacher and
  student, the book written, the life fact that matters to the thought.
- `how`: how we know: a source, a translation, a misattribution (mostly T4-T5).
Every unit has at least one `lives` question that places a thinker in his age
and land or city (the when-and-where rule), tied to what it shaped in his
thought, and a spread of the other strands (a mostly-quote unit still asks
what one quote means). A fallacy unit (no thinker of its own) may tag its
questions `ideas` and `how`, and needs no `lives` question.

**The question forms** (mix them; never all one form):
1. **Quote to thinker.** The real line in the stem; four real thinkers of the
   same age, land or school as choices. The player learns to tell Locke from
   Hobbes, not Locke from a dentist.
2. **Thinker to quote.** "Which line did Rousseau write?" Four real lines,
   the wrong three by the other thinkers in the set, of similar length and
   register.
3. **Quote or idea to meaning.** "What did Heraclitus mean...?" The wrong
   choices are other real thinkers' ideas (Parmenides's "nothing changes",
   Thales's "all is water"), said in plain words.
4. **Idea to thinker.** "Which thinker taught that all things are made of
   water?" Four real thinkers of the age.
5. **Who, when, where, and why it mattered.** The thinker's land or city,
   his age (as a century, an era or "about N years ago", NEVER a bare year),
   the order of thinkers, who taught whom, where a book was written: ALWAYS
   tied to what it led to in his thought or work (see "Life facts must
   matter" below).
6. **The famous thought experiment, ONCE in the whole bank** (your brief
   says if your unit owns one): what was it built to show? A second is
   allowed only where it advances the idea.
7. **Who really said it** (T4-T5, or where your brief says): a famous
   misattribution, told honestly: "Who actually wrote...?"

**Life facts must matter (Brandon, 2026-12-07).** "Some of these are not
strong, like 'where did such and such grow up or live?' or 'what language did
random philosopher learn to speak?' Those items need to somehow influence, in
the context of the question, what they went on to do, not just random
factoids." So a `lives` question never asks a bare place, date, language,
habit or oddity. It asks the life fact TOGETHER WITH what it led to or
explains in his thought or work, and the link is in the question: the stem
sets it up, or the answer states it.
- Weak: "Which city was Kant born in?" / "Which language did young Mill
  learn at three?" / "Where is Bentham's preserved body today?"
- Strong: "Mill was drilled in Greek from the age of three to become a
  reasoning machine for Bentham's cause; at twenty he fell into despair. What
  rescued him, and changed what he believed about pleasure?" (the poetry of
  Wordsworth: feelings, not only calculation, matter) / "Hobbes fled England
  as civil war came, and wrote Leviathan in exile. What did the war teach him
  people fear most without a government?" / "Machiavelli wrote The Prince on
  his farm after the Medici dismissed and jailed him. What was he hoping the
  book would win him?"
- The place and the age are still taught (the goal names them), as the
  setting that shaped the thought.

**Fallacy units** (their framing note starts FALLACIES): each question
EXPLAINS a fallacy (what the move does, why it fails, the real distinction it
blurs, where its name comes from, who named it). A short everyday or
historical example inside the stem may illustrate; never a long scenario to
diagnose (that is the old drill), never a current political example. Forms:
"What does a person committing the straw-man fallacy do?", "Why does an
attack on the arguer not answer the argument?", "The red herring takes its
name from what?", "Which philosopher first wrote of the argumentum ad
hominem?". The wrong choices are other real fallacies or real
misunderstandings of the one asked.

**Length.** Brandon, 2026-12-07: "we don't need extremely short sentences
here, although conciseness is beneficial, because these are not timed
quizzes." Write the stem in full sentences that make the question clear and
carry the link between a life and a thought; concise, never clipped.

**The tier is the grade.** The test is the FACT: would a student of this
grade meet it and grasp it? Every question must be CLEAR to a student of this
grade, first time: plain words, one thing asked, one right answer. Length is
not a rule (identification is untimed): write what the question needs to be
clear and fair, and no more.
- **T1 (5th grade):** the household names and their one big saying or idea,
  his land and city, "about 2,500 years ago", who taught whom. Plain basics
  are allowed: what "philosophy" means, the big questions. No -isms or
  technical terms in the choices.
- **T2 (6th grade):** the ancient world (6th-grade world history): the
  famous idea, saying, school or story, and its plain meaning.
- **T3 (7th grade):** the medieval and early modern world (7th-grade world
  history): who argued what, the book, the life that shaped the thought, the
  links between thinkers.
- **T4 (8th grade):** the Enlightenment and the American founding: telling
  rival thinkers apart by their words and ideas; the founders' sources; how
  we know a famous line.
- **T5 (9th grade):** modern thinkers and how we know: an argument told
  plainly, its rivals, what a thought experiment shows, who really said it.

**The voice (the Chronicler; the gate lints it).** Third person. "You" only
inside a quotation or a thought experiment that opens "Suppose you...". Past
tense for what people did and wrote; present tense for what an idea says. No
exclamation marks. At most one dash (prefer none). Never open with a date
("In 1651, ..."): the person or the scene leads. No "Which of the following",
"Imagine", "Picture", "Did you know", "Here is", "Let's", "think about", hype
words ("amazingly", "surprisingly"), or capitals for stress. End with ONE
question sentence, ending in "?". Every individual is he, she or it:
**they/them is ONLY plural, never one person.** Give names their proper
capitals and accents as English books print them (Rene Descartes may be
written René Descartes; Konigsberg as Königsberg); a thinker's full name the
first time in a stem is kind to a 10-year-old.

**Choices (where most questions fail).**
- All four are the same kind of thing (four thinkers, four quotations, four
  ideas, four cities, four centuries) and structurally parallel, of similar
  length. The answer is never the longest, the only specific one, or the only
  one in a different register.
- **Every clue in the stem fits all four choices.** If the stem says "a
  teacher of ancient China", all four are ancient Chinese teachers (never the
  Buddha among them). If it says "a Roman emperor", all four were Romans who
  could plausibly have written it. If it says "at his trial", every choice
  must be someone a student might think was tried. A stem may carry ONE
  supporting clue beside the quote or idea (a scene, a place, an age) when
  that clue is itself the grade's fact, but never a clue that alone gives the
  answer to someone who knows nothing.
- A thinker named in the stem is never the answer. A quotation in the stem
  never contains the answer's own words (the thinker's name, his book's
  title, his school's name).
- Wrong choices are real: real thinkers, real quotations (by someone else),
  real ideas (held by someone else), the mix-ups students really make. Never
  invent a fake quotation as a wrong choice: a wrong-choice line must be a
  real line by a real other thinker, recorded in your fact sheet, or a plain
  statement of another thinker's real idea.
- Exactly one choice is right. A wrong choice that is also true (Plato also
  said something like it) is a broken question: fix it or swap it.
- Never "all of the above", "none of these", or a joke choice.
- Spell out any acronym the first time it appears in a stem.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word or a two-word phrase with the
  answer and no wrong choice (a quotation about "the state" and the answer
  "The Statesman").
- RESTATEMENT: the stem describes the idea and the answer just names it in
  the stem's own words.
- A stem clause that rules out a choice (an era, a land, a gender, a job that
  only one choice fits).
- An answer a careful kid who does not know the fact could still pick from
  grammar, length, register or wording alone.

**Context** (shown after the player answers): 1-3 sentences in this grade's
words: who said it, where and when (the work and roughly the date), what it
means, and where useful why the tempting wrong choice is wrong (whose line or
idea it really is). No URLs, no "Source:", no quiz talk ("the answer", "this
question", "distractor").

**Lanes** (config `lanes`). History keeps the events (wars, reigns,
revolutions); economics keeps Smith, Hayek, Bastiat, Sowell and Marx's
economics; theology keeps scripture, the sayings of Jesus and the four
traditions' stories (philosophy keeps arguments about God as arguments,
told in the strictly symmetric voice); science keeps the scientists; math
keeps Pythagoras's theorem; the AI bank keeps the Turing test and the Chinese
room. The history bank already asks about many of these thinkers (Socrates's
trial, Plato's Academy and cave, Diogenes...). See what it asks with
`py -m bankbuild.philosophy_refresh.overlap <id>`. A CORE fact a student of
the grade must know about a thinker (the line or idea he is known for) MAY be
asked again here, in philosophy's own form (who said it, whose idea, where
and when), but never as a near-copy of a history stem; otherwise prefer the
facts history does not ask.

**Stance** (config `framing`): only where your brief's framing note says
STANCE. Otherwise neutral: a question asks who held what and what it means,
never which thinker was right on an open question.

**Accuracy.** Every key, every wrong choice (truly wrong), every name, date,
place and quotation comes from your fact sheet. Never invent a quotation.

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.philosophy_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none.
The `UNIT names no line of the curriculum map` failure is the lead's to fix:
ignore only that one. WARN lines are worth a look; INFO lines (lengths and
the retired Socratic checks) are information only. FLAG lines are possible
tells for the judge: read each and fix any that is real.

Then read every question as a typical student of this grade who has NOT
studied the unit, and again as one who has:
1. Is it clear what is asked, first time, in this grade's words?
2. Could the first student pick the answer from the stem's words, or from
   a clue that fits only one choice?
3. Is every wrong choice really wrong, and could the second student defend
   any of them?
4. Is every quotation exactly as your fact sheet records it from its source?
5. Is the fact one this grade meets and can grasp?
6. Is every life fact tied, in the question itself, to what it led to in the
   thinker's thought or work? A bare place, date, language or habit fails.
Fix what fails. Then re-run the gate.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name,
  so two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/philosophy_refresh/units/<id>/`.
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

# Animal refresh: research and author one unit

You build ONE unit of the new animal quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (the animal bank is
asked when the hero harvests a slain creature: one question, untimed). The new
bank has 1,000 questions, 200 a tier, and **each tier is a school grade:
T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th.** Your unit sits in ONE
tier and names its line(s) in the curriculum map. Your brief names the unit:
its id, title, tier, grade, shape (a GROUP of related animals, or a THEME
across many animals), animals, curriculum-map lines, scope, what is NOT here
(another unit or the science bank owns it), and any old-bank topics you may
quarry.

Read first (once): `bankbuild/animal_refresh/config.json` (the goal, tier
rules, strands, voice, framing and lanes), the map lines your unit names in
`bankbuild/animal_refresh/curriculum_map.json`, and `docs/quiz/HOUSE_VOICE.md`
(the Chronicler voice).

## Step 1: research, then write the fact sheet
Write `bankbuild/animal_refresh/units/<id>/facts.md`.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then
  its source URL(s). Aim for 16-22 facts so the questions have room to choose.
- **Sources: Grokipedia FIRST** (https://grokipedia.com/page/<Title_With_Underscores>),
  then Wikipedia, the Animal Diversity Web (animaldiversity.org), the IUCN
  Red List, the Smithsonian and other natural-history museums, NOAA Fisheries,
  the US Fish and Wildlife Service, Britannica, university pages, and for a
  T3-T5 discovery the original paper or a reliable account of it. Prefer
  Grokipedia whenever it covers the fact; corroborate anything a child could
  be taught wrong with a second source.
- Every number, name and date you will use needs a source on its line.
  Every scientific name you use must be real and current.
- Note the common MISCONCEPTIONS and mix-ups a student of this grade has
  about the unit's animals (a whale is a fish, a spider is an insect, bats are
  blind, a camel's hump holds water, an ostrich buries its head):
  misconceptions make honest wrong choices, and a myth is never taught as
  true.
- If you quarry an old-bank topic (named in your brief), read it with
  `python -c` from `data/questions/animal.json` (filter by `topic`; its card is
  in `data/question_contexts/animal.json`). Treat every old fact as
  UNVERIFIED: the old banks carried about one error in ten. Source it again
  like any other fact, or leave it out.
- Facts must be TRUE at the simplified level a child meets them.

## Step 2: author the questions
Write `bankbuild/animal_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "kinds",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "grade_note": "<one line: why a typical student of this grade meets this fact>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT fact,
together covering the unit's scope. **Never key the same answer twice in a
unit.** Tag each question's `strand` (config `strands`):
- `kinds`: which group an animal belongs to and why, relatives and
  look-alikes, how animals are sorted and named.
- `bodies`: a body part and its job, a covering, a sense, how the body
  breathes, moves, feeds, keeps warm or cool, defends itself.
- `lives`: life cycle and growth, young and parents, instinct and learning,
  migration and hibernation, communication, hunting and hiding, life in groups.
- `worlds`: habitat and the animals built for it, place in a food web,
  predators and prey, partners and parasites, invaders, why an animal is
  endangered or died out.
- `past`: fossils, dinosaurs and other extinct animals, how a group evolved,
  and a question whose fact IS the method (what an experiment ruled out, a
  famous mistake, how scientists track or test animals).
A unit's strands follow its scope; most units mix two or three.

**The tier is the grade's subject matter.** The test is the FACT: would a
typical student of this grade meet it? Every question must be CLEAR to a
student of this grade, first time: plain words, one thing asked, one right
answer. Length is not a rule (harvesting asks one untimed question): write
what the question needs to be clear and fair, and no more.
- **T1 (5th grade):** the animal basics every kid should know, almost by
  memory: which group an animal belongs to and what makes that group, insects
  and spiders, life cycles, the body parts and coverings that fit an animal
  to its home, herbivores and carnivores, the record-holders, the famous
  extinct animals. Ask plainly ("A bat flies, but which group of animals does
  it belong to?"). A short concrete picture helps a 10-year-old. Naming a
  group, part or behaviour from a description is allowed, as long as the
  name cannot be worked out from the description's own words. No discovery
  stories or named scientists.
- **T2 (6th grade):** a basic fact and its simple why: the job a body part
  does, the reason an animal behaves as it does, what follows from where it
  lives. The animals without backbones join the vertebrates.
- **T3 (7th grade):** apply and explain: classify a new animal, predict,
  explain why; the first discovery stories the grade teaches (what someone
  watched, and what it showed).
- **T4 (8th grade):** how it works, step by step, and the experiment or
  observation that showed it: what was done, what was seen, what it meant.
- **T5 (9th grade):** how we know: what an observation shows, what a control
  rules out, which result would disprove a claim; the animal phyla and body
  plans of a first biology course; deep time and the great extinctions;
  honest open questions said to be open, with both sides, no verdict.

**The Wonder Pattern (the old bank's controlling rule, scaled to the grade).**
The answer is the most memorable specific fact the question can carry: a
named animal or part (the platypus, the baleen, the swim bladder) beats a
vivid action (it sprays blood from its eyes), which beats an object, which
beats a number; a number is an answer only when it IS the basic fact (six
legs, eight legs) or the stem builds the expectation it breaks. A generic
label (a bare class, a period, a date, a place) is never the answer when a
named thing is there, except at T1-T2 where the group IS the grade's fact
("Which group does a bat belong to?"). The dinner test: would a kid retell
this answer at dinner?

**The animal is always the anchor.** Every answer is a fact about an animal
or a group of animals. A scientist may lead a T3-T5 stem when the fact asked
is what he or she found about the animal; never ask who found it, when, or
where. A human appears only as the observer or for a direct comparison the
animal fact needs.

**One coherent wonder per question.** The scene, the setup and the answer
are all about the SAME fact. Never staple an interesting but unrelated fact
in front of a different question (an opening about who found the first
ichthyosaur, then a question about its eyes, is two questions).

**The voice (the Chronicler; the gate lints it).** Third person. "You" only
inside a thought experiment that opens "Suppose you...". Present tense for
how animals are and live, past tense for what people did and for extinct
animals. No exclamation marks. At most one dash (prefer none). Never open
with a date: the animal, the person or the scene leads. No "Which of the
following", "Imagine", "Picture", "Did you know", "Here is", "Let's", "think
about", hype words ("amazingly", "surprisingly", "incredibly"), or capitals
for stress. End with ONE question sentence, ending in "?". **They/them is
ONLY plural.** An animal is "it" unless the stem's point is its sex (the
male seahorse, the queen bee); a person is he or she. "T. rex", never
"T. Rex"; scientific names in their proper form (Homo sapiens style: genus
capitalised, species not).

**Choices (where most questions fail).**
- All four are the same kind of thing (four animals, four groups, four body
  parts, four behaviours, four foods) and structurally parallel, of similar
  length. The answer is never the longest, the only specific one, or the only
  one with a number.
- Wrong choices are the real mix-ups students of this grade make (a whale is
  a fish, a spider is an insect, a bat is a bird), real look-alikes and
  neighbours (an alligator for a crocodile, a moth for a butterfly, a hare for
  a rabbit), and from T3 the respectable wrong ideas of the past (maggots
  from rotting meat, swallows wintering in the mud) told honestly. Never a
  joke choice, never "all of the above" or "none of these".
- All four stay LIVE given everything the stem says. Nothing in the stem may
  rule a wrong choice out ("it has no backbone" kills "a fish"), and no word
  of the stem may point at the answer.
- Exactly one choice is right. A wrong choice that is also partly true (some
  sharks DO give live birth) is a broken question: fix it or swap it.
- Spell out any acronym the first time it appears in a stem.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word or a two-word phrase with the
  answer and no wrong choice.
- RESTATEMENT: the stem describes the solution and the answer just names it
  ("it raises a lump instead when a predator comes" -> "a decoy"). Set up the
  CHALLENGE the animal faces (the predator, the cold, the dark) and let the
  answer supply the solution as new information.
- A stem clause that rules out a choice. Also the subtle ones: "people often
  take it for a lizard" rules out Reptiles; "one famous hunter" points at the
  great white; "a cloud of breath" names the spout.
- ABSOLUTES: when the wrong choices say "only", "never", "always", "any" or
  "all" and the key says "many", "some" or "often", a test-wise kid picks
  the hedged one. Hedge the wrong choices too, or make the key as firm as
  they are. (The pilot's judges caught this four times.)
- A DEAD choice: one no reader would pick, because it is silly or the stem
  already rules it out (a bat's heartbeat on a sound detector). Each wrong
  choice is a real mistake a kid might make.
- The "logical reply" answer: a key a kid can reason to from the stem's own
  words with no animal fact (two matching keys -> "None").
- An answer that a careful kid who does not know the fact could still pick
  from grammar, length or wording alone.
- A familiar animal is fine as an answer when the fact is the grade's, but a
  question a 6-year-old could answer ("Which long-necked animal eats from
  tall trees?") is too easy for any tier.

**Context** (shown after the player answers): 1-3 sentences in this grade's
words saying why the answer is right, and where useful why the tempting wrong
choice is wrong. No URLs, no "Source:", no quiz talk ("the answer", "this
question", "distractor").

**Never a butcher-table frame** (Brandon, 2026-07-03). The game's action is
harvesting, but no question is framed as the player processing a body: no
"harvest table", no "you skin / gut it", no "carcass on the table", no
second-person knife in a living animal, never young pressed to a dead mother.
Set every question in the living animal's world; fossils, museum specimens
and third-person accounts are fine. Predation and scavenging are honest
natural history, told matter-of-fact, never gratuitously gory.

**Lanes** (config `lanes`). The rebuilt science bank teaches the general
principles (what an adaptation is, instinct and learning, food-chain roles,
symbiosis's three kinds, classification as a system, selection, homologous
structures, the transitional fossils, trophic cascades, human body systems)
and keys many facts through animals. Your brief lists what science already
asks about your unit's animals (`py -m bankbuild.animal_refresh.overlap <id>`):
never key a fact science keys. Teach the animal for its own sake, with the
principle as the frame. Cooking owns eating, cuts and preparation; history and
theology own myths, gods, famous animal stories and conservation law;
geography owns places for their own sake.

**Framing** (config `framing`): settled biology told with wonder. Evolution
and deep time stated plainly. Reproductive diversity in other species is
wonder on its own terms, never a comment on people. Open questions (why the
Ice Age giants died, what an animal feels) are said to be open: attribute
each view, key no verdict. No feeling stated as fact ("behaviour that looks
like grief", not "mourns").

**Accuracy.** Every key, every wrong choice (truly wrong), every name, number
and date comes from your fact sheet. No invented quotations. Current taxonomy
(birds ARE dinosaurs; whales descend from land mammals; Brontosaurus is valid
again). Tell famous myths as myths. Say research in progress is in progress.

**An experiment's result, exactly as the paper gives it.** Never sharpen it:
"touched the marks no more than usual" is not "never touched them"; "most
did not" is not "none did"; a result for one condition is not the result for
all. If you read only an abstract or a news story, key only what that source
plainly says, and name it in the fact sheet as abstract-only. A question
whose key needs the full paper and you could not read it: pick another fact.
(The pilot's T5 unit had three fact errors of this kind.)

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.animal_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none.
The `UNIT names no line of the curriculum map` failure is the lead's to fix:
ignore only that one. WARN lines are worth a look; INFO lines (lengths) are
information only. FLAG lines are possible tells for the judge: read each and
fix any that is real.

Then read every question as a typical student of this grade who has NOT
studied the unit, and again as one who has:
1. Is it clear what is asked, first time, in this grade's words?
2. Could the first student pick the answer from the stem's words alone?
3. Is every wrong choice really wrong, and could the second student defend
   any of them?
4. Is the fact one this grade meets?
5. Is the answer the most memorable fact the question could carry, and is it
   a fact about an animal?
Fix what fails. Then re-run the gate.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name,
  so two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/animal_refresh/units/<id>/`.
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

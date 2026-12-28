# History refresh: mending the questions that leave out the scene

Brandon, 2026-12-25: "questions like this are POOR, because they don't give all the necessary
context. You need to make sure the reader understands the context around the scenario." The
history bank shipped before anyone tested it for that. A blind reader has now read every question
(T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th), and Brandon has asked for the poor ones to be mended.
You mend the ones your brief lists.

Read first, once: `bankbuild/history_refresh/config.json` (`rulings`, `framing`, `lanes`,
`anchor_dates`, the tier's `craft`), `bankbuild/history_refresh/specs/SCENE.md` (what the reader
was asked), and `docs/quiz/HOUSE_VOICE.md`. Then your brief and its packets.

## What you are given, per unit
`_in.json`: under `mend`, each question with the reader's notes (what he had to guess, every
answer he thought possible, how each choice stood, what he was left asking, his verdict, what he
says it needs); under `siblings`, the unit's other questions with their answers; `card`, the
teaching card, with the sentence that teaches each question. `facts.md` in the unit's folder is
the sourced fact sheet. A later round also gives `findings`, from the checkers.

## What to do with each question
**Read it as the reader did, then decide.**
- **MEND** every `gap`, and every `thin` where he had to supply something real.
- **KEEP** only when he is plainly wrong (the stem does say it, or his "other answer" cannot be
  squared with the stem). Say why in a line. A `gap` that you keep goes to a second blind reader.
  Not knowing the fact tested is fair, and no reason to mend.

**The rule that outranks every other: the whole scene.** After your mend a sharp kid of that
grade who fills no gaps must be able to say who these people are, where and about when, what
each wants, how the thing works (a serf, a guild, a tariff), and why the question is being asked;
and only one of the four choices may fit what the stem says.

**How to mend, in the order to try:**
1. **Move the fact forward.** In most of these the missing fact already stands in the question's
   own `context` or in `facts.md`. Put it in the stem, in plain words. Then write the context
   again so that it does not only repeat the stem: it says why the answer is right and what came
   of it.
2. **Close the rival.** When another choice also fits, give the fact in the stem that rules it
   out, or change that choice for one that is wrong on what the stem says or on what a student
   who knows the story knows. Do both when you can: a stem fact that kills a choice leaves only
   three live, so give the dead one a live replacement.
3. **Tell the odd fact and ask for its cause.** When the key is a quotation, a number or a detail
   that nobody could reason to or would have been taught, or when the answer only makes one ask
   "but why?", put the odd fact in the stem and key the reason, what it shows, or what came of
   it. (Virginia's lawmakers forbade all Black people to preach after Nat Turner's rising. Tell
   that. Then ask why preaching: he had won his followers as a preacher.)
4. **Cut what does no work.** A stem that spends its words on a detail the question never uses
   (a daughter's marriage, a prize, a second quotation) hides the scene. Move it to the context
   or drop it, and spend the room on the scene.
Use the smallest change that does the whole job. A `thin` often needs one phrase: "the eastern
half of the Roman Empire", "Homer Plessy, who had one Black great-grandparent".

**Keep the fact and the strand** where you can. Never key what a sibling keys, what `lead_notes.md`
gives to another unit, or a plain date that is not on the anchor list. Never let a new stem or
context give away a sibling's answer.

## The five faults, most common first
1. **The rule or circumstance that makes the answer follow is missing.** (Only the baptized could be
   tried by the Inquisition. Prices were fixed by law. The city was not voting that year.)
2. **The stem leans toward a wrong choice.** (A war debt is all the reader hears about, so the tax must
   be for the debt. "But Saladin agreed" makes him the merciful one, so he must have let the poor go.)
3. **The key is an odd line or detail** that nobody could reason to or was ever taught. (Wooden arrows in
   a bailout law. "I do not want to.")
4. **Several choices are true of the thing,** and only their order or their rank decides.
5. **We are not told who somebody is,** what he wants, or what a word means.

## One mend, start to finish
**Before.** "Ludwig Erhard was director of economics for the American and British zones of Germany in
1948, when the old money was nearly worthless and shop windows stood empty. On Sunday, June 20, the
Western armies brought in a new money, the Deutsche Mark. Erhard had a step of his own announced on the
radio, against American guidelines and without asking General Lucius Clay first. On Monday the windows
were full. What had Erhard done?" Key: "Ended price controls on many goods". Wrong: "Ordered shopkeepers
to sell their hidden stock", "Ended the taxes on goods from abroad", "Set new low prices for food and
clothing". The reader: nobody told me there were price controls, and the order to sell fits full
windows exactly.

**After.** "Shop windows in western Germany stood empty in 1948, three years after Hitler's defeat. The
old money was nearly worthless, and the law still fixed the price of almost everything, as it had under
Hitler. On Sunday, June 20, the Western armies brought in a new money, the Deutsche Mark. That same day
Ludwig Erhard, the German in charge of the economy in the American and British zones, had it announced on
the radio that many goods could now be sold at whatever price buyer and seller agreed on. The next
morning the windows were full. Where had the goods been?" Key: "Hidden, because selling them did not
pay". Wrong: "On ships, on their way from America", "In the army's stores, kept for the soldiers", "In
the factories, waiting for coal".

Why it is better: the reader knows how the shops worked and what changed; the odd fact is told, and the
question asks for the reason behind it; "the next morning" is a clue that he can use; and the answer
leaves nobody asking "but why?" (This shows the method. The mender of that unit still checks its facts
and may do better.)

## Do not bring in a new fault
Read your new question against each of these before you hand it in:
- **Tells.** Does the key share a word or idea with the stem that no wrong choice shares? Is it
  the longest choice, the only specific one, the only decent or the only cruel one, or the one
  common sense says next? Then change the CHOICES or ask the deeper question. Never cut context
  to cure a tell.
- **Two right answers.** Read each wrong choice as if it were true. Could a student defend it from
  the stem or from history? Read your new context against each wrong choice too.
- **The doer** is named, in the active voice. They/them is only plural: every individual is he, she or it.
- **The voice.** Third person, past tense. Person or scene first, never the date. No exclamation
  marks; at most one dash, better none; no hype, no judging adjective, no sermon. Plain American
  words and spelling ("costly", not "dear"). "April 18, 1775". One short question at the end.
- **A mended stem must still be a pleasure to read.** The scene is a story told in order, never a
  heap of clauses. Two or three plain sentences beat one crowded one.
- **Length** is never a rule for a scene. The limit is the CHARACTER budget, stem plus the four
  choices: T1 600, T2 700, T3 770, T4 900, T5 1,100. The check fails over it. A 5th grader's scene is
  whole in three or four short sentences.
- **STANCE and OPEN units** (the unit's `framing_note` is in your packet): the lean, or the lack of
  a verdict, stays exactly as it was.

## Facts
Everything you write must be in `facts.md` or in the old question and its context. If the scene
needs a fact that is not there, find it now on the web (Grokipedia first,
https://grokipedia.com/page/<Title_With_Underscores>, then Wikipedia, Britannica, the documents
themselves), read the page, and add it to the unit's `facts.md` as a new numbered line with its URL.
A claim put in only to rule out a choice needs its source like any other. The reader's `needs` line
is from his memory: check it before you use it. No invented detail, no sharpened source.

## The card
The player can open the unit's teaching card during a question, and it must still teach every
answer. The check script moves each `teaches` sentence to the new question for you. Change the
card only if (a) you changed the KEY, so the card must teach the new one with its why; (b) your new
context or stem corrects something the card says; or (c) the check says that your stem and the card
share a run of six words (better: reword your stem). Then give the WHOLE card back in
`card.context_blurb`, changed in as few words as will do, and the new sentence, word for word as
it stands in the card, in `card.teaches`.

## Output
Write one file per unit, at the path your brief names:
```json
{"unit": "<id>",
 "mended": {"<hash from the packet>": {
     "question": "...", "answer": "<copied exactly from the choices>", "choices": ["...", "...", "...", "..."],
     "context": "<2 to 5 sentences shown after the answer>",
     "facts": ["F3", "F31"], "why": "<one line: what was missing, what you did>"}},
 "kept": {"<hash>": "<why the reader is wrong>"},
 "card": {"context_blurb": "<the whole card>", "teaches": {"<hash from the packet>": "<sentence>"}}}
```
`card` only when it changed. Every hash under `mend` is in `mended` or in `kept`.
Write it with Python (`json.dump`, `ensure_ascii=False`) if quoting gets tangled.

Then run `py -m bankbuild.mending.mend history try <round> <unit>` for each unit and fix every FAIL. It
changes nothing. Look at each FLAG: a real tell is yours to fix.

**Last of all, read each new stem cold,** the choices covered, and ask the reader's questions of it:
who, where, when, why, how does it work, what else could it be? Then uncover the choices and try
each one. Mend again what is not plain.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: no downloads to disk, no installs.
- Write only your `_out.json` files, and append lines to `facts.md` in your units. Never touch
  `final.json`, `card.json`, `scene.json` or anything in `data/`. Never delete or overwrite a path you did
  not create. Scratch files carry your batch name and go in `bankbuild/history_refresh/_briefs/mend/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. No pytest, no git.

Final message (under 150 words): per unit, mended / kept; any key you changed; any fact you could not source.

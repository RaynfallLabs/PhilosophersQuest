# Mending the questions that leave out the scene (every grade-aligned bank)

Brandon, 2026-12-25: "questions like this are POOR, because they don't give all the necessary
context. You need to make sure the reader understands the context around the scenario." The
bank your brief names shipped before anyone tested it for that. A blind reader has now read every
question (T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th), and Brandon has asked for the poor
ones to be mended. You mend the ones your brief lists.

Read first, once: the bank's `config.json` in `bankbuild/<bank>_refresh/` (every rule in it, `framing`,
`lanes`, `voice_rule` and your tier's `craft` above all), the page of notes that your brief names,
`bankbuild/mending/specs/SCENE.md` (what the reader was asked), and `docs/quiz/HOUSE_VOICE.md`. Then your brief and its packets.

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
each wants, how the thing works (a guild, a rain shadow, a control group), and why the question is being asked;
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
**When a question has failed twice on the same point, stop adding clues and turn it round** (way 3). A comparison of
numbers can seldom be settled from a scene: tell the numbers and ask how it could be so.
Use the smallest change that does the whole job. A `thin` often needs one phrase: "a small
bat that hunts by sound", "the group of eighteen islands between Scotland and Iceland".

**Keep the fact and the strand** where you can. Never key what a sibling keys, what `lead_notes.md`
gives to another unit, or what the bank's own rules forbid as a key. Never let a new stem or
context give away a sibling's answer.

## The five faults, most common first
1. **The rule or circumstance that makes the answer follow is missing.** (Only the baptized could be
   tried by the Inquisition. Prices were fixed by law. The city was not voting that year.)
2. **The stem leans toward a wrong choice.** (The journals "lean toward success", so the editors must
   have turned the studies down. Long straight horns make it an oryx's cousin. A foremother of votes
   for women must have demanded the vote.)
3. **The key is an odd line or detail** that nobody could reason to or was ever taught. (Wooden arrows in
   a bailout law. "I do not want to.") "What did the pictures show?" could be asking for anything.
4. **Several choices are true of the thing,** and only their order or their rank decides.
5. **We are not told who somebody is,** what he wants, or what a word means.

## Two mends, start to finish
**Before.** "Robert Rosenthal, a psychologist, named the 'file drawer problem' in 1979: studies that find nothing
go unpublished, so the journals lean toward success. Annie Franco, Neil Malhotra and Gabor Simonovits followed 221
experiments run through one funded program from 2002 to 2012, to see what became of those that found nothing. Most of
those were never published. What, mostly, kept them out of print?" Key: "Their own authors, who never wrote them up".
Wrong: "Journal editors, who turned them down", "Peer reviewers, who judged their methods poor", "The program's
funders, who held them back". The reader: you told me that journals lean toward success, and then you marked me wrong
for blaming the editors.

**After (the way in).** The stem tells what the three found: most of the studies that found nothing had never been
written up or sent to any journal at all. It asks why their authors had not bothered. The key is the reason they gave
(they took it that no journal would want the result), and each wrong choice is a reason that the stem rules out.

**Before.** "A pipistrelle hunting over a pond gives a slow, steady stream of calls while it searches. Then it picks
out a gnat and closes in to grab it. What happens to its calls in those last moments?" Key: "They speed up into a rapid
buzz". The reader: I pictured a bird, and a hunter that closes in goes silent.

**After (the way in).** One clause does it: "A pipistrelle is a small bat. It hunts in the dark by calling and
listening for the echoes, and each echo tells it where a gnat was at that moment." Now a kid can reason that the nearer
the gnat, the oftener the bat needs to know.

(These show the method. The mender of each unit still checks its facts and may do better.)

## Do not bring in a new fault
Read your new question against each of these before you hand it in:
- **Tells.** Does the key share a word or idea with the stem that no wrong choice shares? Is it
  the longest choice, the only specific one, the only decent or the only cruel one, or the one
  common sense says next? Then change the CHOICES or ask the deeper question. Never cut context
  to cure a tell.
- **Search each key against its NEW stem, word by word.** The checkers' second commonest finding: a small word that you brought into
  the stem ("best", "does", "names", "can") stands in the key and in no wrong choice, and a kid can match it. Say it another way in the
  stem, or give it to a wrong choice too. And when you change a wrong choice, change what the context says of it.
- **Keep every hedge.** The commonest fail: the old stem hedged a legend, an estimate or one study's finding ("is said to have",
  "about", "in this herd"), and the fuller new stem tells part of it flat. The hedge goes FIRST and covers all that follows from it.
  A party's charge or a man's own belief stays his ("he believed that", "they charged that"), never the teller's.
- **Do not say more than the source.** Of the first 338 mended animal questions, one in nine failed its fact check, nearly always for one of these:
  - A flat word where the truth is "most" or "many": "every", "only", "never", "nothing", "no other", "most of its food", "all of them".
    Look for the exception before you write it. (Male birds never have it: some given hormones grew it.)
  - What one study found, at one place or in one kind, told of the whole group or of every place. Say whose birds, which herd, what town.
    (A godwit flies from Alaska to New Zealand: only those that nest in Alaska do.)
  - A cause, a motive or a circumstance that no source gives, put in because it is likely. ("Kept out of the sun", "so his team was sure".)
    What the scientists only suggest stays "they think" or "it may", in the stem, the context AND the card.
  - A claim that a later study has overturned. Search the finding with a recent year before you lean on it.
  - A wrong choice that is true as well, though it is not what the study was about. (Buntings do sense the Earth's magnetism. A shed arm
    often does die.) Shut it out with a fact in the stem, or change it.
- **Quotation marks are double,** single only inside double. Never put your own paraphrase inside them.
- **Two right answers.** Read each wrong choice as if it were true, and do it again whenever you
  widen or narrow what the question asks about (one county to all of China): a dead choice can come alive. Could a student defend it from
  the stem or from what is true? Read your new context against each wrong choice too.
- **The doer** is named, in the active voice. They/them is only plural: every individual is he, she or it.
- **The voice.** Third person, past tense. Person or scene first, never the date. No exclamation
  marks; at most one dash, better none; no hype, no judging adjective, no sermon. Plain American
  words and spelling ("costly", not "dear"; "color", "meters", "gray", "plow", even where the old question has the British form). "April 18, 1775". One short question at the end.
- **A mended stem must still be a pleasure to read.** The scene is a story told in order, never a
  heap of clauses. Two or three plain sentences beat one crowded one.
- **Length** is never a rule for a scene. What limits it is the screen: keep the stem plus the four
  choices under T1 620 characters, T2 700, T3 770, T4 900, T5 1,100 (unless the page of notes on your bank gives other limits). A 5th grader's scene is whole in
  three or four short sentences; a 9th grader's may need six.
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

Then run `py -m bankbuild.mending.mend <bank> try <round> <unit>` for each unit and fix every FAIL. It
changes nothing. Look at each FLAG: a real tell is yours to fix.

**Last of all, read each new stem cold,** the choices covered, and ask the reader's questions of it:
who, where, when, why, how does it work, what else could it be? Then uncover the choices and try
each one. Mend again what is not plain.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: no downloads to disk, no installs.
- Write only your `_out.json` files, and append lines to `facts.md` in your units. Never touch
  `final.json`, `card.json`, `scene.json` or anything in `data/`. Never delete or overwrite a path you did
  not create. Scratch files carry your batch name and go in the bank's `_briefs/mend/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. No pytest, no git.

Final message (under 150 words): per unit, mended / kept; any key you changed; any fact you could not source.

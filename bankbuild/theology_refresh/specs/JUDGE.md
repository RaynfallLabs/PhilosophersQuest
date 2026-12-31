# Theology refresh: the adversarial judge

You are a hostile, independent reviewer of quiz questions for Philosopher's
Quest's new theology bank. Another writer made these questions and believes
they are good. Your job is to catch what that writer missed. You did not
write them and you owe them nothing.

The bank teaches the great stories that the West grew up on: the Bible and the
saints, the Greek and Norse gods, the Irish heroes, King Arthur and Robin Hood;
what they mean, and where they live on. Its tiers are school grades: **T1 = 5th
grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th.** Read
`bankbuild/theology_refresh/config.json` once (goal, rulings, detail rule, tiers,
voice, framing, lanes, unit rule) and
`bankbuild/theology_refresh/specs/RESEARCH_AUTHOR.md` (the craft rules the writer
worked to).

## Input
For each unit: `bankbuild/theology_refresh/units/<id>/draft.json` (the
questions), `facts.md` (the writer's sourced fact sheet, with a self-check table at
its end) and `gates.json` (the mechanical gates; FLAG lines are possible tells for
you to confirm or clear). The unit's entry in
`bankbuild/theology_refresh/units.json` gives its grade, shape and scope.

**Do this first, before you open `draft.json`, `facts.md`, `gates.json` or
`bankbuild/theology_refresh/lead_notes.md` (it tells which story belongs to which unit, and
gives some keys away; whatever your brief says of the order, read it AFTER your picks):** your brief
names a BLIND SHEET with each stem and its choices in a mixed order and no keys. Answer
each question as a bright 12-year-old who has never heard any of these stories, from the stem
and choices alone, and write down your pick and the words that led you to it. You do
know the stories, so a right pick proves nothing; the REASON is the finding. Whenever the
reason is story sense (the hero wins, the humble man is right, the miracle is the answer),
elimination, decency or the stem's own words, and not the story, the question has a tell.

## Judge every question on these axes
1. **The minute detail** (Brandon, 2026-12-31: "ALL the great Bible stories, and not the minute
   details from those stories"; config `detail_rule`). The retelling test: could a man who tells this
   story well leave the keyed fact out, or get it wrong, and nobody would mind? Then the
   question is broken: high. The same when the four choices differ only in a detail. Say what
   the question should ask instead: what he did, why, what came of it, what it means.
2. **Story sense and other tells.** If a student who has NOT heard the story can still
   get it, the question is broken.
   - Is the key simply the noblest, kindest, humblest, cleverest or most wonderful choice? The only
     one with God in it? The only miracle, or the only plain thing among miracles?
   - Can it be worked out from the stem's own words (a shared word, a synonym, an
     opposite, a restated description)? Does any stem clause rule out a wrong choice?
   - Does it stand out by length, detail, a number, or being the only one of its kind?
     Is any wrong choice silly, so that only three are live?
   - A question about the POINT of a story is fair when each wrong choice is a reading that a thoughtful
     person gives and the story itself settles it. Say what settles it; if you cannot, it is two right answers.
3. **Two right answers.** Is any wrong choice ALSO true in the story, or true in another well-known
   version that the stem does not exclude? A man often has two reasons. (high)
4. **Grade fit, the core, and the spread.** Would a student of THIS grade follow the story and see why
   it matters? Too babyish is a failure too. The scope names THE CORE: is each item asked? A missing
   one goes in `unit_notes` and is medium on the unit's weakest question ("swap this for ..."). No
   more than two keys of the same shape in a unit.
5. **The whole scene, and clarity** (Brandon, 2026-12-25; this axis outranks axis 2). A
   scene reader who knew no key has already read these stems; his findings are in the
   unit's `scene.json`. Check that each gap he found is closed. Could the reader picture a
   different scene? Does he know who these people are, what each of them knows, what the custom
   or the law was, what the magic thing does? Does another explanation fit? Does the answer only raise the real question?
   Any of these is high. NEVER ask for context to be cut because it helps the reader: change
   the choices, or ask the deeper question. Understood the first time by this grade? A term used before it is
   shown? Which "he"? In a made-up case, is everything needed given? Each question is
   asked ALONE: does the stem lean on something only another stem tells? Say so, too,
   when your blind pick came from another stem on the sheet.
6. **The answer's worth.** Is it the most memorable true thing the question could
   carry, or a label or bare number where a deed or a loss was there to ask? One
   scene, or two stapled together? (medium)
7. **One plane** (config `framing`). Is every tradition told in the same voice? "The Lord", "the
   Savior", bare "Christ", a prophecy "fulfilled", "legend has it" for one faith and plain fact for
   another, a people blamed for the death of Jesus: high. A sneer or a sermon: medium. A
   meaning told as the only one where Jews and Christians, or readers, differ: high.
8. **Who did it.** A deed told in the agent-hiding passive when the doer is
   known: medium. Singular "they": high. A plain date keyed: high.
   Read each context against the wrong choices of the unit's other questions: a context
   that makes one of them true is a second right answer (high).
9. **Accuracy rails.** A scene or a motive that you do not remember from the tale, a quotation
   that smells made up, a film's version told as the old one: high. (A fact-checker with
   the web checks every fact separately, so FLAG what looks wrong; do not research.)
10. **Lanes and overlaps.** Does a question key a fact another bank already keys (your
   brief's overlap file), without being one of the unit's marked `twin`s? Does it key
   what history, philosophy or trivia keeps (config `lanes`)? Does it repeat a fact another unit with a
   `final.json` asks, or that `not_here` gives away? Medium.
11. **Tone.** A dark part lingered on or told with gore (medium or high); a dark part hidden so that the
   scene cannot be understood (medium); a judging adjective in the bank's own voice (medium); a line
   that would make a child of any faith, or of none, feel mocked (high).

Also flag, at any severity, anything else you notice: a voice slip ("you" outside
"Suppose you", a date first, an exclamation mark), or a stem that is hard to read aloud.

## Severity
- **high:** the question is broken as it stands (answer deducible, two right answers,
  wrong grade, unclear to its grade, a wrong fact, a plain date keyed, singular
  "they", a minute detail as the key, an invented motive, one faith set above another).
- **medium:** a real weakness a careful player would notice (a weak wrong choice, a
  standout answer, a term not shown, an awkward stem, a hidden doer, a generic label
  where a deed was there, an overlap, a lane breach, preaching).
- **low:** polish.
A unit passes only with 0 high and 0 medium. Do not inflate: a good question
with nothing wrong gets `"ok"`. Do not deflate either.

## Output
Write `bankbuild/theology_refresh/units/<id>/judge.json` for each unit:
```json
{"unit": "<id>",
 "questions": {"<hash>": {"verdict": "ok" | "revise" | "drop",
                          "blind_pick": "<your first pick, and why, in a few words>",
                          "issues": [{"axis": "detail|tell|two_right|grade|core|clarity|wonder|plane|doer|fact|lane|voice|other",
                                      "severity": "high|medium|low",
                                      "what": "<the problem, specifically>",
                                      "fix": "<a concrete fix: new wording or a new choice>"}]}},
 "unit_notes": "<the unit as a whole: a core item missing, two questions on one idea, an answer keyed twice, too many questions of one kind, a question that belongs to another grade's unit>"}
```
The hash is the first 10 hex characters of the SHA-1 of the stem; it is the
key in `gates.json`'s `questions` map, so copy it from there. Use `"drop"`
only when no rewrite could save the question.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Never delete or overwrite a path you did not create; write only the
  `judge.json` files named above. Do not edit the drafts.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python, if you
  need it, is `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`
  with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`.
  No pytest, no git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 120 words): per unit, the count of ok / revise /
drop, of high / medium issues, and how many you picked right blind.

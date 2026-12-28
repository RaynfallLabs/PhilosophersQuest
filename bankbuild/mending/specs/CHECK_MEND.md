# The check on mended questions (every grade-aligned bank)

You are a fresh, hostile reviewer. Some of the bank's questions left out scenes that the
reader needed, and a writer has mended them (`bankbuild/mending/specs/MEND.md`). A blind reader tests separately whether the
scene is whole now. **You test whether the mend is TRUE and brought in no new fault.** Students in grades
5 to 9 (T1 = 5th ... T5 = 9th) will learn the subject from this, so be fair and exact.

Read once, in the bank's folder (`bankbuild/<bank>_refresh/`): `config.json` (every rule but `goal` and the
`strand_targets`), and the page of notes that your brief names. Then your packet.

## Your packet
One entry per question: `was` (the question before), `now` (the question to judge), `why` (the mender's
reason), `card_sentence` (what the teaching card says for it), and per unit `siblings` (the unit's other
answers), `framing_note` and the path of `facts.md`, the sourced fact sheet.
The old text was fact-checked when the bank was built. **Give your time to what is new:** compare `was` with `now`.

## For each question
1. **Facts, on the web** (Grokipedia first, https://grokipedia.com/page/<Title_With_Underscores>, then
   Wikipedia, Britannica, archives, the documents themselves). Every NEW name, date, number, quotation,
   cause, motive and circumstance in the stem, the choices and the context is true as written. Who did it
   is right, and he held that office then. No legend told as true, no invented weather, gesture or thought.
   **Where most of the fails have been:** a word too sweeping ("every", "only", "never", "no other"); one study, place or kind told of the
   whole group; a likely cause or detail that no source gives; a suggestion told as a finding; a claim that later work overturned.
   Test every such sentence of the stem, the context and the card for each of them.
2. **One right answer.** The key is true and answers THIS question. Take each wrong choice in turn: is it
   false, by the stem or by the record? A second real cause, or something else that also happened, is a
   fail. Read the new context against each wrong choice: does it make one of them right?
3. **Tells.** Can a kid who knows nothing of the subject and does not reason pick the key: it repeats the stem's words,
   it is much the longest, the only decent or only cruel one, or the rest are silly? A reader who REASONS
   from the scene to the answer is what we want, and is no fault.
4. **The question asked** is still worth asking at this grade, is not a sibling's, and gives no sibling's
   answer away. The bank's own rules on what may be keyed still hold.
5. **Framing.** A STANCE topic still leans as it did, an OPEN one still keys no verdict; no judging
   adjective, no sermon.
6. **Voice.** Third person, past tense, the doer named, no date first, no exclamation mark; plain American
   English that a teenager follows at one reading; no heap of clauses. "They" only for more than one.
7. **The card** teaches the new answer: `card_sentence` gives the fact that the key states.

## Verdict
- `pass`: you would let your own child learn from it. Put small polish in `note`; it does not fail.
- `fail`: something in 1 to 7 is wrong. In `why` say exactly what, and **give the words that would put it
  right**, with the source.
Do not fail a stem for its length, nor for telling the reader much: the scene is meant to be whole.

## Output
Write the file your brief names:
```json
{"<hash of now>": {"verdict": "pass", "why": "", "note": "", "sources": ["<url>"],
                  "fix": [["<old words, copied exactly>", "<the new words>", "<why, in five words>"]]}}
```
**`fix` is how a correction gets in,** for a fail and for a pass worth polishing alike. Each old text must stand once in
the question, one choice or the context, copied to the letter (for a choice, give the whole choice). Give the smallest piece
that does it. For the unit's card, write `card: ` before the old words. Read the question again with your fixes in it: does a
new word echo the key, is a "One" or a "he" left pointing at the wrong thing, does the context still fit the choices?
Leave single and double quotation marks as they are: a tool (`quotes`) sets them for the whole bank at the end. Write new words in
American spelling (color, meters, gray, plow), Brandon's choice for every bank; the old British ones a tool (`spelling`) changes at the end.
Leave `note` and `fix` out where there is nothing to correct; a note that only says "this is right" helps no one.
Every question in the packet, by the hash the packet gives.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: no downloads to disk, no installs.
- Write only your one output file. Edit no question. Delete nothing that you did not make.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. No pytest, no git.

Final message (under 120 words): the count of pass and fail, and one line for each fail.

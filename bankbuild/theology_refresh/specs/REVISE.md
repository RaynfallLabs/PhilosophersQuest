# Theology refresh: the one revision

You revise one or more units of Philosopher's Quest's new theology bank
(grades 5-9: T1 = 5th grade ... T5 = 9th). Each question has been through the
mechanical gates, a hostile judge and a web fact-check. You get ONE revision
round; whatever still fails after it is dropped. So fix properly, or drop.

Read once: `bankbuild/theology_refresh/config.json`,
`bankbuild/theology_refresh/specs/RESEARCH_AUTHOR.md` (the craft rules the
questions must meet) and `docs/quiz/HOUSE_VOICE.md`.

## Input, per unit (`bankbuild/theology_refresh/units/<id>/`)
`draft.json` (the questions), `facts.md`, `gates.json`, `judge.json`,
`factcheck.json`, `scene.json` (a reader who knew no key says what he had to guess:
close every `gap` and `thin` first, and never cut context to cure a tell).

## What to do
For every question, decide KEEP, REVISE or DROP:
- **KEEP** when the judge said ok, the fact-check said ok, and the gates show
  no FAIL.
- **REVISE** when any of them found a real problem: every fact-check `error`;
  every judge `high` or `medium` issue; every gate FAIL. A `low` issue or an
  `uncertain` fact-check is yours to weigh: fix it when the fix is cheap and
  safe. Use the judge's suggested fix when it is good; write a better one when
  it is not. Keep the question on the SAME fact where you can.
- **DROP** when the question cannot be made right and fair, or when the
  judge said drop and you agree.
A fact-check error is never kept as it is. Any new or changed fact must be
checked on the web now (Grokipedia first), and its source added to
`facts.md` as a new numbered line (append; never rewrite the writer's lines).

You may add a replacement question on a different fact of the unit's scope
when you drop one, but only if you research and source its fact now. A unit
should end with at least 8 questions where its scope allows.

## Output
Write `bankbuild/theology_refresh/units/<id>/final.json`:
```json
{"unit": "<id>",
 "questions": [ {same shape as draft.json, revised where needed} ],
 "revised": {"<new hash>": {"old_hash": "<draft hash>", "why": "<what was wrong, what changed>"}},
 "added":   {"<new hash>": "<why it was added, its fact ids>"},
 "dropped": [{"old_hash": "<draft hash>", "question": "<the stem>", "why": "<reason>"}]}
```
KEEP questions are copied unchanged (their hash stays the same). The hash is
the first 10 hex characters of the SHA-1 of the stem text (stripped, UTF-8).

Then run the gate on the finals:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.theology_refresh.gates --kind final <id>`
and fix every FAIL (ignore only `UNIT names no line of the curriculum map`
if the lead has not filled the unit's map lines yet). A gate-only fix counts
as part of this one revision.

## Before you finish: re-check your own changes the way the re-checker will
A fresh re-checker reads every question you changed or added, and anything it
fails is dropped. In the science build nearly every drop at the re-check was
a NEW tell the revision itself brought in. For each changed or added question,
check these in turn:
1. Read the stem, then each wrong choice. Does any word or clause in the stem
   rule that choice out? If so, reword the stem or swap the choice.
2. Does the key echo a word or idea of the stem that no wrong choice shares?
3. Is the key the longest choice, the only specific one, the only kind, brave or
   miraculous one, or the only one with God in it? Are all four choices the same
   kind of thing?
4. Could a bright 12-year-old who has never heard the story get it by story sense?
   Then put the guessable part in the stem and key the surprising one.
5. Is any wrong choice ALSO true in this story, or in another well-known version of it?
   Narrow the question or change the choice. Is the key now a MINUTE DETAIL (config
   `detail_rule`)? A question mended by going smaller is not mended.
6. Does the new context give away another question's answer in the unit?
7. Does the stem name WHO DID IT, in the active voice, with no judging adjective?
8. Is every tradition still told on one plane (config `framing`), each meaning said as
   whose meaning it is?
9. Does any question now key the same answer as another in the unit, or a
   fact the lead's notes give to another unit or to another bank?
10. Has "in the play by Sophocles", "in Malory's telling" or "Christians say" been lost
   where the key needs it? Shortening a stem is where that happens. Put it back, in the
   stem and in the context.
Fix what fails before you write `final.json`.

## The two readers pull against each other: satisfy both (2026-12-31)
In the first twenty lessons the rewrites pleased the judge, and then a second blind reader called about one in five of them
a gap or thin: in curing the tell, the writer had taken out the clause that the answer hangs on. So, after check 1 above:
- Cover the key. For EACH wrong choice, ask "could it be so, from what the stem says?" A good rival is a fair FIRST guess
  that one clause of the stem, once weighed, tells against. If no clause tells against it, it is a second right
  answer: put the clause in, or change that choice.
- Then ask what in the stem points toward the key. It must be one clause that a careful reader can lean on (that the
  dead goat's bones were all there; that no snake had ever left a bone in Ireland; that her other half was the color of a
  dead body), and it must not say the key.
- Where that clause would give the key away, do not leave the hole. Change the rival that fits, or tell the thing and
  ask what came of it.
- **Read each stem once as a parent would.** No phrase may suggest something darker than what the tale tells. (A rewrite said that
  Hades "did one thing to her in secret, against her will". It meant a seed to eat.)

## Lessons of the six shipped banks
- **Do not say more than the source.** A flat word where the truth is "most" or "many" ("every",
  "only", "never", "nothing"); one study told as if it held everywhere; a cause, a motive or a
  circumstance that is only likely; a finding that a later study overturned. Look for the
  exception before you write the flat word.
- **A condition put in to shut out a wrong choice is often invented.** In a real case it needs a
  source like any other fact. If none is found, change the wrong choice instead. (In a made-up
  scene you may simply state it.)
- **A wrong choice that the stem never shuts out** is the fault that readers find last. Read each
  one as if it were true, and again whenever you widen or narrow what the question asks about.
- Never tell of "a way around" a rule, "a trick" or "a problem" without saying what it was.
- Never close with "What did he argue?" right after telling what he held.
- A closing sentence of more than 30 words FAILS the gate.
- A distance is a straight line unless the text says "by road".

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id (or batch number) at the start of every
  scratch file name, so two agents never overwrite each other.
- Never delete or overwrite a path you did not create, except that you write
  `final.json` and append to `facts.md` in the units you were given.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`. No pytest, no git.
- They/them is only plural; every individual is he, she or it.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 150 words): per unit, kept / revised / dropped /
added, and the gate's last summary line.

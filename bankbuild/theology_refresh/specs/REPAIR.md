# Theology refresh: repair the stems that a reader could not follow

A scene reader who knew no key read the revised questions of these units. Your brief lists
those where he found a `gap` (he could picture another scene, another answer fitted, or the
answer only raised the real question) or called the stem `thin`. You repair them. Every gap is
repaired or dropped; a thin one is repaired when a clause will do it. Nothing else in the
unit is yours to change.

Read once: `bankbuild/theology_refresh/config.json`, `bankbuild/theology_refresh/specs/RESEARCH_AUTHOR.md`
(THE WHOLE SCENE above all), and for each unit its `facts.md` and `final.json`.

## How a gap is closed
- He could not tell what was going on: say it (who they are to each other, what each one knows and
  wants, what the custom or the law was, what the magic thing does, what happened before).
- Another answer fits: give the fact that rules it out, or change that choice, or ask a
  narrower question.
- The answer only raises "but why?": put the answer in the stem and key the reason.
- He had to guess a fact: tell the fact, and ask what it shows or why it was so. Never mend by keying a
  smaller detail (config `detail_rule`).
NEVER cut context to cure a tell. A claim put in only to rule a choice out needs its own
source: find it in the text now, and add it to `facts.md` as a new numbered line.
Then read the new stem and the new context against EACH wrong choice: a context can make a
wrong choice right. Keep the character budget (stem plus four choices: T1 660, T2 770, T3
930, T4 1,100, T5 1,200), the Chronicler voice, he / she / it for every individual, a doer
for every deed, no plain date as a key, and no word that only the key shares with the stem.

## Output
Write `bankbuild/theology_refresh/units/<id>/repair.json` for each unit (never touch
`final.json`; a script puts your work into it):
```json
{"<the question's hash now>": {"question": {"question": "...", "answer": "...",
                                            "choices": ["...", "...", "...", "..."],
                                            "context": "...", "facts": ["F3", "F41"]},
                               "why": "<what the reader lacked and what now tells him>"},
 "<another hash>": {"drop": "<why no wording could save it>"}}
```
Give the five fields whole, also those you did not change. Drop only when nothing honest
will do: the bank needs the question.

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
As in your brief. Python only to write or parse JSON. No sub-agents, no git, no pytest.
Your final message (under 120 words): per unit, repaired / dropped, and any fact you could
not source.

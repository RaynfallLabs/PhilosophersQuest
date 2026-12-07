# The philosophy refresh (2026-12-06)

Brandon, 2026-12-06: "we're going to do the same rebuild we did for the last
bank but with Philosophy this time. Same format, 200 of the best questions per
tier, with the goal tied largely to appropriate content for each tier. 5th
grade at tier 1, 9th grade at tier 5. A kid who completes all this should know
WHO the great philosophers were, including when they lived and where, and
should be able to attribute classic quotes or concepts by name to them."

So: a new philosophy bank of **1,000 questions, exactly 200 a tier**, where
each tier is a school grade (T1 = 5th grade ... T5 = 9th grade). It replaces
the 2,613-question reasoning-move ladder bank (2026-06), whose Socratic "no
X-said-Y" ban Brandon retired on 2026-11-26. The tier is the grade's subject
matter plus clarity; length is never a rule (identification is untimed).

This is the science refresh (`bankbuild/science_refresh/`, v3.7.0) applied to
philosophy. The scripts here are forked from it with the subject swapped.

## What is different from science
- **Units are groups of thinkers**, not pieces of a standards line: a thinker
  and his circle, a school, a rivalry (Hobbes, Locke and Rousseau), the
  teachers of one age and land, or a theme across thinkers.
- **Strands are per question** (`words`, `ideas`, `lives`, `how`), because a
  unit mixes them; units carry an `era` instead.
- **The map** (`curriculum_map.json`) places each thinker at the grade where a
  US student first meets him (California HSS, TEKS social studies, the Core
  Knowledge Sequence, Virginia and Massachusetts as cross-checks), with his
  dates and places sourced.
- **The quote rule**: every quotation is real, located in its work, and
  checked by the fact-checker against the source; misattributions are taught
  as misattributions.
- **No unit keys the same answer twice** (the gate), so each thinker is an
  answer at most once a unit.
- **Gates**: the retired Socratic checks (`forcing_constraint`,
  `scenario_anchored_correct`) and anti_rote's "Who wrote..." pattern are
  information only (see `gates.py`).
- **Cards** quote at most 5 words of a stem's quotation and paraphrase the
  rest (the card gate forbids a 6-word run shared with a stem).

## Files
As in the science refresh: `config.json`, `curriculum_map.json` / `.md`,
`units.json`, `units/<id>/` (facts.md, draft.json, gates.json, judge.json,
factcheck.json, final.json, recheck.json, card.json, state.json), `specs/`.

## One unit, start to finish
1. Research and author (`specs/RESEARCH_AUTHOR.md`).
2. `py -m bankbuild.philosophy_refresh.gates <id>`.
3. Adversarial judge (`specs/JUDGE.md`).
4. Web fact-check (`specs/FACTCHECK.md`), quotations above all.
5. One revision (`specs/REVISE.md`), a fresh re-check (`specs/RECHECK.md`),
   then `py -m bankbuild.philosophy_refresh.finalize <id>`.
6. Teaching card (`specs/CARD.md` on top of `bankbuild/cards/AUTHOR_SPEC.md`):
   `py -m bankbuild.philosophy_refresh.cards packet <batch> <ids>`, the
   writer, `py -m bankbuild.cards.gate philosophy <batch>`,
   `py -m bankbuild.cards.judge packet philosophy <batch>`, a cold reader,
   `py -m bankbuild.cards.judge score philosophy <batch>`, then
   `py -m bankbuild.philosophy_refresh.cards save <batch>`.

The lead's runbook is `specs/LEAD.md`.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

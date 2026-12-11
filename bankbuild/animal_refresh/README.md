# The animal refresh (2026-12-10)

The third grade-aligned rebuild, after science (`bankbuild/science_refresh/`,
v3.7.0) and philosophy (`bankbuild/philosophy_refresh/`, v3.8.0): a new animal
bank of **1,000 questions, exactly 200 a tier**, where each tier is a school
grade (T1 = 5th grade ... T5 = 9th grade). It replaces the 2,188-question
two-shape ladder bank (2026-07). The tier is the grade's subject matter plus
clarity; length is never a rule (harvesting asks one untimed question).
Animal is next because real play asks it most of the banks not yet rebuilt
(about 6% of saved answers, after maths and philosophy).

The scripts here are forked from the philosophy refresh with the subject
swapped.

## What is different from science and philosophy
- **The map** (`curriculum_map.json`) is the animal content of US grades 5-9:
  Core Knowledge, the Texas TEKS and NGSS, and a first-year biology course's
  animal-diversity chapters at 9th grade. T1 gathers what a student has met
  about animals by the end of 5th grade (habitats in 1st, insects and life
  cycles in 2nd, the classes of animals in 3rd), because T1 is "basic facts
  every kid should know, almost by memory".
- **Units are one of two shapes**, the old bank's two ladder shapes cut to one
  tier: a GROUP unit (related animals: the big cats, the octopus and its kin)
  or a THEME unit (one curriculum idea across animals: breathing, camouflage,
  migration). Each names the `animals` it may key.
- **Strands are per question** (`kinds`, `bodies`, `lives`, `worlds`, `past`),
  as in philosophy; `past` (deep time and how we know) rises from 20 at T1 to
  45 at T5.
- **The lane with science** is the one that bites: science's rebuilt bank
  teaches the life-science principles through many animals, so
  `overlap.py` lists science's questions on each unit's animals, and
  `lead_notes.md` lists the science facts no animal unit may key.
- **The old bank's craft carries over** (config `voice_rule`): the animal is
  always the anchor, one coherent wonder per question, the Wonder Pattern, the
  accuracy bans (current taxonomy, no anthropomorphism as fact, myths as
  myths), and no butcher-table frame.
- **Gates**: the animal content gates' strict 30% choice-length parity and
  wonder signal are warnings, their toddler-answer list a FLAG for the judge,
  and the length gates information only (see `gates.py`).
- **Audits**: one combined tone and framing agent a tier (`specs/AUDIT.md`).

## Files
As in the other refreshes: `config.json`, `curriculum_map.json` / `.md`,
`units.json`, `units/<id>/` (facts.md, draft.json, gates.json, judge.json,
factcheck.json, final.json, recheck.json, card.json, state.json), `specs/`.

## One unit, start to finish
1. Research and author (`specs/RESEARCH_AUTHOR.md`).
2. `py -m bankbuild.animal_refresh.gates <id>`.
3. Adversarial judge (`specs/JUDGE.md`).
4. Web fact-check (`specs/FACTCHECK.md`).
5. One revision (`specs/REVISE.md`), a fresh re-check (`specs/RECHECK.md`),
   then `py -m bankbuild.animal_refresh.finalize <id>`.
6. Teaching card (`specs/CARD.md` on top of `bankbuild/cards/AUTHOR_SPEC.md`):
   `py -m bankbuild.animal_refresh.cards packet <batch> <ids>`, the
   writer, `py -m bankbuild.cards.gate animal <batch>`,
   `py -m bankbuild.cards.judge packet animal <batch>`, a cold reader,
   `py -m bankbuild.cards.judge score animal <batch>`, then
   `py -m bankbuild.animal_refresh.cards save <batch>`.

The lead's runbook is `specs/LEAD.md`.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

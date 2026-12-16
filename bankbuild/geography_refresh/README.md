# The geography refresh (2026-12-16)

The fourth grade-aligned rebuild, after science (`bankbuild/science_refresh/`,
v3.7.0), philosophy (`bankbuild/philosophy_refresh/`, v3.8.0) and animal
(`bankbuild/animal_refresh/`, v3.9.0): a new geography bank of **1,000
questions, exactly 200 a tier**, where each tier is a school grade (T1 = 5th
grade ... T5 = 9th grade). It replaces the 2,826-question v2.5.0 story-ladder
bank (405 place and earth-system ladders; 59% of its T1 opened on a story).
The tier is the grade's subject matter plus clarity; length is never a rule
(equipping armour asks threshold questions, untimed in practice).

The scripts here are forked from the animal refresh with the subject swapped.

## What is different from animal
- **Brandon's rulings (2026-12-16, config `rulings_2026_12_16`):** every
  question carries a HOOK (what the place is famous for or what it is like)
  and a name is never asked bare; capitals of great countries and US states
  are allowed with their hook, never as a bare "What is the capital of"; US
  geography follows the grade curriculum (5th: regions and states; 8th: the US
  in depth); map reading and the compass are in, latitude and longitude
  numbers are out except the equator, the prime meridian and the poles.
- **The map** (`curriculum_map.json`) is the geography of US grades 5-9: the
  Texas TEKS social studies, the Core Knowledge Sequence, the National
  Geography Standards, and the high-school World Geography course at 9th
  grade. T1 gathers what a student has met by the end of 5th grade.
- **Units are one of two shapes**, the old bank's two ladder shapes cut to one
  tier: a REGION unit (a region of the United States or the world) or a THEME
  unit (one idea across places: deserts, great rivers, the compass, borders).
  Each names the `places` it may key and carries `us: true` when it is about
  the United States.
- **Strands are per question** (`places`, `land`, `climate`, `people`,
  `maps`); `maps` (maps and how we know) rises from 25 at T1 to 45 at T5.
- **The lane with science** is the one that bites: science keys the earth
  processes (erosion, plates, winds, hurricanes, seasons, tides, climate
  drivers), geography the named place a process shapes. `overlap.py` lists the
  other banks' questions on each unit's places.
- **Gates**: the geography content gates' strict 30% choice-length parity and
  wonder signal are warnings, their toddler-answer list (capitals, Everest,
  the Nile) a FLAG for the judge, and the length gates information only; the
  bare capital-recall stem still FAILS (see `gates.py`).
- **Audits**: one combined tone and framing agent a tier (`specs/AUDIT.md`).

## Files
As in the other refreshes: `config.json`, `curriculum_map.json` / `.md`,
`units.json`, `units/<id>/` (facts.md, draft.json, gates.json, judge.json,
factcheck.json, final.json, recheck.json, card.json, state.json), `specs/`,
`lead_notes.md` (the lead's cross-unit rulings).

## One unit, start to finish
1. Research and author (`specs/RESEARCH_AUTHOR.md`).
2. `py -m bankbuild.geography_refresh.gates <id>`.
3. Adversarial judge (`specs/JUDGE.md`).
4. Web fact-check (`specs/FACTCHECK.md`).
5. One revision (`specs/REVISE.md`), a fresh re-check (`specs/RECHECK.md`),
   then `py -m bankbuild.geography_refresh.finalize <id>`.
6. Teaching card (`specs/CARD.md` on top of `bankbuild/cards/AUTHOR_SPEC.md`):
   `py -m bankbuild.geography_refresh.cards packet <batch> <ids>`, the
   writer, `py -m bankbuild.cards.gate geography <batch>`,
   `py -m bankbuild.cards.judge packet geography <batch>`, a cold reader,
   `py -m bankbuild.cards.judge score geography <batch>`, then
   `py -m bankbuild.geography_refresh.cards save <batch>`.
7. Tone and framing audit (`specs/AUDIT.md`).

The lead's runbook is `specs/LEAD.md`; its untracked helpers are in `_briefs/`
(`lead.py`, `wait.ps1`, `tier_packet.py`, `pick_brief.py`).

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

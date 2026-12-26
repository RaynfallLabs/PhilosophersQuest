# The economics refresh (2026-12-25)

The sixth grade-aligned rebuild, after science, philosophy, animal, geography and
history: a new economics bank where each tier is a school grade (T1 = 5th grade ... T5 =
9th), to replace the 2,294-question ladder bank of 345 topics. The template is
`bankbuild/PIPELINE.md` 17 to 17.4; the scripts are forked from `bankbuild/history_refresh/`.

**STATUS: PILOT.** The plan is `ECONOMICS_REFRESH_PLAN_2026_12_25.md` (root). Brandon
answered its five questions on 2026-12-25 (`config.json` `rulings`). Five pilot units, one a
grade, are built first; then a stop for him. The full build waits for his answers.

## What is different from history
- **Units are ideas, stories, tools or thinkers**, each in one of six strands.
- **Tool units** (23 of them) tag every question `side`: is, used, abused, at least two of
  each. The gate fails a unit without them (Brandon's ruling on financial tools).
- **The great fault is common sense**: the judge answers every question blind first, as a
  bright 12-year-old who was never taught economics. The second is two right answers.
- **No plain date is ever the key**, and no figure that changes is given as fixed.
- **Stance**: cause and effect as fact by the Austrian account (config `framing`).
- **The character budget** in `tools/quizgen` was raised to the rebuilt banks' profile (T1
  500, T2 620, T3 770, T4 900, T5 1,100), since the bank is untimed.

## Files
`config.json`, `curriculum_map.json` / `.md` (the grade map), `standards.md` (the digest it
rests on), `units.json` and `unit_list.md` (127 units), `units/<id>/`, `specs/`,
`lead_notes.md`, `_briefs/` (untracked: the lead's scripts; `map_units_build.py` writes the
map and the units, `config_build.py` the config, `lead.py` runs the loop).

## One unit, start to finish
Research and author, gates, judge, web fact-check, one revision, a fresh re-check,
finalize, card, cold reader, audit: `specs/LEAD.md` is the runbook.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

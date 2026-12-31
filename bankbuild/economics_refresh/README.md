# The economics refresh (2026-12-25)

The sixth grade-aligned rebuild, after science, philosophy, animal, geography and
history: a new economics bank where each tier is a school grade (T1 = 5th grade ... T5 =
9th), to replace the 2,294-question ladder bank of 345 topics. The template is
`bankbuild/PIPELINE.md` 17 to 17.4; the scripts are forked from `bankbuild/history_refresh/`.

**STATUS: BUILT** (2026-12-31): 127 units, 1,269 finished questions, 1,000 picked, `data/questions/economics.json` written. Merged and released as v3.13.0 on Brandon's word ("Merge and release", 2026-12-31). The plan is `ECONOMICS_REFRESH_PLAN_2026_12_25.md` (root); Brandon
answered it the same day (`config.json` `rulings`). Of the pilot (five units, one a grade) he sent the
first edition back for want of context, and all 50 questions were written again
(`ECONOMICS_REFRESH_REVIEW_V2_STOP_FOR_BRANDON_2026_12_25.md`); on 2026-12-27 he said "Build them".

## What is different from history
- **Units are ideas, stories, tools or thinkers**, each in one of six strands.
- **Tool units** (23 of them) tag every question `side`: is, used, abused, at least two of
  each. The gate fails a unit without them (Brandon's ruling on financial tools).
- **The whole scene** (Brandon, 2026-12-25): every stem tells who, why, whether it is allowed,
  how the thing works and what stayed the same. A scene reader who knows no key reads the
  stems alone (`specs/SCENE.md`, `scene.py`), and `gates.py` fails a final unit until he has.
- **The next fault is common sense**: the judge answers every question blind first, as a
  bright 12-year-old who was never taught economics. The second is two right answers.
- **No plain date is ever the key**, and no figure that changes is given as fixed.
- **Stance**: cause and effect as fact by the Austrian account (config `framing`).
- **The character budget** in `tools/quizgen` was raised to the rebuilt banks' profile (T1
  660, T2 770, T3 930, T4 1,100, T5 1,200), since the bank is untimed.

## Files
`config.json`, `curriculum_map.json` / `.md` (the grade map), `standards.md` (the digest it
rests on), `units.json` and `unit_list.md` (127 units), `units/<id>/`, `specs/`,
`lead_notes.md`, `_briefs/` (untracked: the lead's scripts; `map_units_build.py` writes the
map and the units, `config_build.py` the config, `lead.py` runs the loop).

## One unit, start to finish
Research and author, gates, scene reader, judge, web fact-check, one revision, a second scene
reading, a repair of what he could not follow (`specs/REPAIR.md`, `repair.py`), a fresh re-check,
finalize, card, cold reader, audit: `specs/LEAD.md` is the runbook, `status.py` the board.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

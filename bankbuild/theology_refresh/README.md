# The theology refresh (2026-12-31)

The seventh grade-aligned rebuild, after science, philosophy, animal, geography, history and
economics: a new theology bank where each tier is a school grade (T1 = 5th grade ... T5 = 9th), to
replace the 2,488-question ladder bank of 345 topics. The template is `bankbuild/PIPELINE.md` 17 to
17.5; the scripts are forked from `bankbuild/economics_refresh/`.

**STATUS: BUILT** (2027-01-01): 125 units, 1,252 finished questions, 1,000 picked, `data/questions/theology.json` written. Merged and released as v3.14.0 on Brandon's word ("Merge and release", 2027-01-02). Brandon read the five sample units and answered "Build the rest". The
outlines of the other 120 lessons are in `outlines/t1.py` ... `t5.py`; `_briefs/map_units_build.py` joins them to
`story_plan.py` and writes `units.json`. Ask him before any merge, version bump, tag or push.

## What is different from economics
- **The great stories, not the minute details** (Brandon, 2026-12-31; config `detail_rule`): the
  retelling test. The writer writes down the sentence of a two-minute telling that each question asks about.
- **The story list comes first.** `story_plan.py` holds every lesson and its stories, and counts them; no
  school teaches these stories as one subject, so the list is the grade map. `_briefs/map_units_build.py`
  makes `curriculum_map.json`, `units.json` and `unit_list.md` from it.
- **One plane**: every tradition in the same voice; `gates.py` fails words that speak from inside one faith
  or sneer at one (`plain_voice`).
- **The tell to fear is story sense** (the hero wins, the humble son is right). The judge answers every
  question blind first, as a bright 12-year-old who has never heard the stories.
- **Versions**: a wrong choice may be right in another telling. The fact-checker reads the text itself.
- **Who told the story** is asked in 8th and 9th grade only (`tools/quizgen/gates/theology.py`).
- **The character budget** was raised to philosophy's (T1 660 ... T5 1,200), so that a stem can tell its scene.

## One unit, start to finish
Research and author, gates, scene reader, judge, web fact-check, one revision, a second scene reading, a
repair, a fresh re-check, finalize, card, cold reader, audit: `specs/LEAD.md` is the runbook, `status.py`
the board.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none spawning others; never delete what it
did not make; never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

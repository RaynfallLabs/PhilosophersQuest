# Economics refresh: the lead's runbook for the full build

Forked from the history refresh's runbook (2026-12-25). The full build starts
only on Brandon's answers to the pilot stop. This page is for the lead (the
session that schedules the agents). Re-read README.md after any usage wall,
restart or context summary, then this page.

## The loop
**Since 2026-12-27 `_briefs/lead.py` runs it**: `lead.py next` prints a LAUNCH line for each free slot, `lead.py done
<label>` runs the finished step's script and prints the next launches. The order of steps is in `status.py`: research,
scene (up to 4 units), judge (3) beside factcheck (2), revise (3), reread (5), repair (6, only units where the second
reading found a gap; `specs/REPAIR.md`), reread, recheck (3; its small mends go in by `mend.py`), finalize (drops what failed the re-check or is still a gap),
card (3), reader (2 batches). What follows is the same loop by hand.

At most **3 agents at once**, all Opus (`model: "opus"`), all in the
background, none spawning others. When an agent finishes:
1. `py -m bankbuild.economics_refresh.status --done <label>`.
2. Run the lead's script for the step it finished (below).
3. `py -m bankbuild.economics_refresh.status`, then fill the free slots. Take
   the first rule that applies:
   1. **reader**: 2 card batches written and gated (up to 6 units), or the
      last ones at the tail.
   2. **card**: 3 units finalized (fewer at the tail).
   3. **recheck**: 3 units revised with changes (fewer at the tail).
   4. **revise**: 3 units judged and fact-checked (fewer at the tail).
   5. **judge**: 3 units authored (fewer at the tail).
   6. **factcheck**: 1 unit authored.
   7. **research**: the next unit in build order.
   "The tail" means no unit waits at an earlier step to join the batch.
4. Record each launch: `py -m bankbuild.economics_refresh.status --launch <step> <ids> [--batch N]`.
5. Commit the finished units' files now and then (never `_cards/` or `_inflight.json`).

## The lead's scripts between steps
- After **research** and BEFORE the judge: the **scene reader** (`specs/SCENE.md`), up to 3 units at a
  time: `py -m bankbuild.economics_refresh.scene sheets <name> <ids>`, an agent with the brief that it
  prints, then `scene score <name>` and `scene save <name>` (writes each unit's `scene.json`). Every `gap`
  and `thin` goes to the reviser with the judge's findings. After the revision a FRESH reader reads the
  changed stems; a unit is final only when none of its questions is a `gap`. (Brandon, 2026-12-25.)
- After **research**: `py -m bankbuild.economics_refresh.gates <id>`. A FAIL left
  over is fine: the reviser must fix gate FAILs.
- A unit whose judge and fact-check are `ok` on every question, with no
  gate FAIL, skips the reviser. The lead writes `final.json` with the draft's
  questions unchanged and empty `revised`, `added` and `dropped`, then runs
  `finalize`. (Science's `signs-of-a-chemical-change` was the first, on 2026-11-26.)
- After **revise**: `py -m bankbuild.economics_refresh.gates --kind final <ids>`.
  If a unit changed nothing (empty `revised` and `added`), it skips the re-check.
- After **recheck** (or for a unit with nothing changed):
  `py -m bankbuild.economics_refresh.finalize <ids>`.
- Before **card**: `N=$(py -m bankbuild.economics_refresh.status --next-batch)`, then
  `py -m bankbuild.economics_refresh.cards packet N <ids>`. For each unit, add
  `"carded": {"batch": N}` to `state.json` after the writer finishes and
  `py -m bankbuild.cards.gate economics N` passes.
- Before **reader**: `py -m bankbuild.cards.judge packet economics N` for each batch.
- After **reader**: `py -m bankbuild.cards.judge score economics N`, then
  `py -m bankbuild.economics_refresh.cards save N`. If a card is not covered,
  send the reader's misses to its card writer (SendMessage), re-gate, then run
  `py -m bankbuild.cards.judge packet economics N --only <topic>` and a fresh
  reader for that topic.

## Briefs (fill in the ids; the repo root is the worktree)
Every brief ends with: "Hard rules: do NOT spawn sub-agents or workflows.
Never delete or overwrite a path you did not create. Never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Do not run pytest. Do not touch
git." Python is `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`
with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).
- **research**: `specs/RESEARCH_AUTHOR.md`, the unit's entry in units.json and
  its map lines, plus one finished unit of the same tier as the bar to meet
  (the pilot units, one a tier; their ids are in `brief.py` PILOT).
  Every research brief also names the neighbours already written (units on
  the same names), so no question asks a fact another unit asks, and the
  other banks' questions on the same names (overlap.py). From T2 on, a
  question must go a grade deeper and never re-ask a lower tier's fact.
  `lead_notes.md` keeps the cross-unit notes to pass on.
- **judge**: `specs/JUDGE.md` and the unit ids. Ask the judge to check for
  overlaps against every unit with a `final.json`, and to rule on lanes.
- **factcheck**: `specs/FACTCHECK.md` and the unit id.
- **revise**: `specs/REVISE.md` and the unit ids.
- **recheck**: `specs/RECHECK.md` and the unit ids.
- **card**: `specs/CARD.md` (on top of `bankbuild/cards/AUTHOR_SPEC.md`) and
  the batch number.
- **reader**: `bankbuild/cards/JUDGE_SPEC.md` and the batch numbers; the reader
  writes `_cards/economics/bNNN_judge.json` for each.

## Economics-only notes
- Before the full build, every unit but the five pilots needs its full scope, `names`,
  `not_here`, framing note and quarry in `_briefs/map_units_build.py` (then rebuild
  units.json). Write who keys what between neighbours into `lead_notes.md`.
- Brief blocks: STANCE and TOOL are added by `brief.py` from the framing note and shape.
- HISTORY is the lane that bites (1929, the New Deal, war rationing, the assembly line),
  then PHILOSOPHY (Marx's own lines) and MATH (compound interest as a sum).
- A `twin` is approved by the lead, at most two a unit.

## The full build: how the lead runs it
- **Briefs:** `py -m bankbuild.economics_refresh.brief <step> <ids|batch>` writes the brief to `_briefs/` (untracked)
  and prints its path; the agent's prompt is only "Read your brief and follow it exactly: <path>. Do NOT spawn
  sub-agents or workflows." Steps: research (1 unit), factcheck (1 unit), judge / revise / recheck (up to 3 units,
  comma-separated), card (a batch number), reader (batch numbers, comma-separated).
- **Waiting:** `_briefs/wait.ps1` returns when a step file changes or after 9 minutes; agent completion notices
  arrive at the next tool round.
- **Every launch:** `status --launch <step> <ids> [--batch N]`; every finish: `status --done <label>`, then the
  lead's script for that step (above).
- **Commit** finished units now and then: `git add bankbuild/economics_refresh` only (never `_cards/`).

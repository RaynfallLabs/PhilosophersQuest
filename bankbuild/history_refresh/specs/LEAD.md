# History refresh: the lead's runbook for the full build

Forked from the geography refresh's runbook (2026-12-16). The full build starts
only on Brandon's answers to the pilot stop. This page is for the lead (the
session that schedules the agents). Re-read README.md after any usage wall,
restart or context summary, then this page.

## The loop
At most **3 agents at once**, all Opus (`model: "opus"`), all in the
background, none spawning others. When an agent finishes:
1. `py -m bankbuild.history_refresh.status --done <label>`.
2. Run the lead's script for the step it finished (below).
3. `py -m bankbuild.history_refresh.status`, then fill the free slots. Take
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
4. Record each launch: `py -m bankbuild.history_refresh.status --launch <step> <ids> [--batch N]`.
5. Commit the finished units' files now and then (never `_cards/` or `_inflight.json`).

## The lead's scripts between steps
- After **research**: `py -m bankbuild.history_refresh.gates <id>`. A FAIL left
  over is fine: the reviser must fix gate FAILs.
- A unit whose judge and fact-check are `ok` on every question, with no
  gate FAIL, skips the reviser. The lead writes `final.json` with the draft's
  questions unchanged and empty `revised`, `added` and `dropped`, then runs
  `finalize`. (Science's `signs-of-a-chemical-change` was the first, on 2026-11-26.)
- After **revise**: `py -m bankbuild.history_refresh.gates --kind final <ids>`.
  If a unit changed nothing (empty `revised` and `added`), it skips the re-check.
- After **recheck** (or for a unit with nothing changed):
  `py -m bankbuild.history_refresh.finalize <ids>`.
- Before **card**: `N=$(py -m bankbuild.history_refresh.status --next-batch)`, then
  `py -m bankbuild.history_refresh.cards packet N <ids>`. For each unit, add
  `"carded": {"batch": N}` to `state.json` after the writer finishes and
  `py -m bankbuild.cards.gate history N` passes.
- Before **reader**: `py -m bankbuild.cards.judge packet history N` for each batch.
- After **reader**: `py -m bankbuild.cards.judge score history N`, then
  `py -m bankbuild.history_refresh.cards save N`. If a card is not covered,
  send the reader's misses to its card writer (SendMessage), re-gate, then run
  `py -m bankbuild.cards.judge packet history N --only <topic>` and a fresh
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
  writes `_cards/history/bNNN_judge.json` for each.

## Stance and open units
Units whose framing note starts STANCE or OPEN carry that block in every brief
(`brief.py` adds it). History has many: build the ones Brandon's answers can still
reshape LAST, and audit every one against moral_vision 3 and 3.10.

## History-only notes
- Every brief carries the overlap file: the other banks' questions on the unit's
  names, each with its stem hash. PHILOSOPHY is the lane that bites (Socrates,
  Confucius, Ashoka, Locke, Marx, King), then science (Galileo, Newton, Pasteur),
  geography (the Louisiana Purchase, the Erie Canal) and theology (the founders of
  the faiths).
- A `twin` (a shared core fact) is approved by the lead, at most two a unit; the
  ship sweep lists the approved pairs in the report. (`data/question_twins.json`
  works inside ONE subject only, so it cannot hold a history-philosophy pair back.)
- A fact about one person or event belongs to ONE unit. When two units share a
  name, the lead writes who keys what into `lead_notes.md` before the second
  unit's brief.
- An anchor date is keyed once in the bank; `lead_notes.md` says by which unit.

## The full build: how the lead runs it
- **Briefs:** `py -m bankbuild.history_refresh.brief <step> <ids|batch>` writes the brief to `_briefs/` (untracked)
  and prints its path; the agent's prompt is only "Read your brief and follow it exactly: <path>. Do NOT spawn
  sub-agents or workflows." Steps: research (1 unit), factcheck (1 unit), judge / revise / recheck (up to 3 units,
  comma-separated), card (a batch number), reader (batch numbers, comma-separated).
- **Waiting:** `_briefs/wait.ps1` returns when a step file changes or after 9 minutes; agent completion notices
  arrive at the next tool round.
- **Every launch:** `status --launch <step> <ids> [--batch N]`; every finish: `status --done <label>`, then the
  lead's script for that step (above).
- **Commit** finished units now and then: `git add bankbuild/history_refresh` only (never `_cards/`).

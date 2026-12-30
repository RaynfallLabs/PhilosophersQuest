# The history refresh (2026-12-24)

The fifth grade-aligned rebuild, after science (v3.7.0), philosophy (v3.8.0),
animal (v3.9.0) and geography (v3.10.0): a new history bank where each tier is a
school grade (T1 = 5th grade ... T5 = 9th grade), to replace the 4,546-question
story-ladder bank of 759 topics. The template is `bankbuild/PIPELINE.md` 17 to
17.3, and 17.4 is this build; the scripts are forked from `bankbuild/geography_refresh/`.

**STATUS: BUILT 2026-12-25** (1,000 questions, 200 a tier; the bank is live, the old one is in
`bankbuild/history/_pre_refresh_backup/`). The full build started 2026-12-24 on Brandon's answers to the pilot stop
(`HISTORY_REFRESH_REVIEW_STOP_FOR_BRANDON_2026_12_24.md`, worktree root). His rulings
are in `config.json` `rulings` and `lead_notes.md`; the approved unit list (128 units)
is `unit_list.md`.

## What is different from geography
- **The map's lines are topics of their age** (the American Revolution, Ancient
  Egypt), in time order, not strands.
- **Units are one of two shapes**: a STORY unit (one people, reign, war or
  movement) or a THEME unit (one idea across many times). Each names the `names`
  it may key (people, events, documents, places) and carries `us: true` when it
  is about the United States.
- **Strands are per question**: people, events, ideas, life, evidence (time and
  how we know), the last rising from T1 to T5.
- **Dates**: a plain date is keyed only for config `anchor_dates`, once each; the
  gate (`gates.py` `date_key`) fails any other.
- **The core first**: the author lists what a kid MUST know about the topic and
  asks it; the judge checks for a missing core fact.
- **Who did it**: the doer named in the active voice is a judged axis.
- **Stance** is the heaviest of any bank (config `framing`): STANCE units lean in
  the key, OPEN units key no verdict. Two rulings are new: the
  New Deal and 2009-2016 (moral_vision 3.11, 3.12).
- **Shared core facts** (`twin`): a bedrock fact another bank also asks may be
  asked from the deed's side, at most two a unit, approved by the lead.
- **The character budget fails** (stem plus four choices); a word count never does.

## Files
`config.json`, `curriculum_map.json` / `.md`, `units.json`, `units/<id>/`
(facts.md, draft.json, gates.json, judge.json, factcheck.json, final.json,
recheck.json, card.json, state.json, scene.json, mended.json), `specs/`, `lead_notes.md` (the lead's
cross-unit rulings), `_briefs/` (untracked: the lead's scripts and briefs).

## One unit, start to finish
1. Research and author (`specs/RESEARCH_AUTHOR.md`).
2. `py -m bankbuild.history_refresh.gates <id>`.
3. Adversarial judge (`specs/JUDGE.md`).
4. Web fact-check (`specs/FACTCHECK.md`).
5. One revision (`specs/REVISE.md`), a fresh re-check (`specs/RECHECK.md`), then
   `py -m bankbuild.history_refresh.finalize <id>`.
6. Teaching card (`specs/CARD.md` on top of `bankbuild/cards/AUTHOR_SPEC.md`):
   `py -m bankbuild.history_refresh.cards packet <batch> <ids>`, the writer,
   `py -m bankbuild.cards.gate history <batch>`,
   `py -m bankbuild.cards.judge packet history <batch>`, a cold reader,
   `py -m bankbuild.cards.judge score history <batch>`, then
   `py -m bankbuild.history_refresh.cards save <batch>`.
7. Tone and moral-vision audit (`specs/AUDIT.md`).
8. The scene check (added 2026-12-27): a fresh reader who sees
   nothing but the questions says what each stem leaves out, first without the
   choices, then with them, then with the answer (`specs/SCENE.md`).
   `py -m bankbuild.mending.scene history batches <round>`, the reader,
   `scene save <batch>`, `scene score`. A question is `clear`, `thin` or `gap`.

## Mending a question after the bank has shipped
(The tools are `bankbuild/mending/`, shared by every grade-aligned bank; name the bank first.)
1. `py -m bankbuild.mending.mend history plan <round>` packs every question
   that the scene check found thin or with a gap, a unit at a time.
2. A mender rewrites the stem (and the key, the choices, the context and the
   card's sentence where it must), with sources in the unit's `facts.md`
   (`specs/MEND.md`). `mend try <round> <units>` runs every gate on the result;
   `mend apply` writes it and moves the hash wherever a file is keyed by it.
3. A fresh blind reader reads the new stem (step 8 above), and a fresh checker
   looks up everything new in it (`specs/CHECK_MEND.md`): `mend checks <round>`,
   the checker, `mend take <round> <next>`.
4. The lead's own small rewordings go through the same gates:
   `mend polish <round> <file>`, then `mend apply`. A reworded question has
   neither a reading nor a check until it is read and checked again, and
   `mending/gate.py` says so.
5. `mend history ship` writes the live files again, then the tests.

The lead's runbook is `specs/LEAD.md`.

## Rules for every agent
At most 3 at once (across every session on the machine), all Opus, none
spawning others; never delete what it did not make; never override
LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
`PYTHON_MANAGER_AUTOMATIC_INSTALL=false` (and `PYTHONIOENCODING=utf-8`).

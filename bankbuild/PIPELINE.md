# Quiz Bank Rebuild — Complete Runbook

**Trigger:** the user says *"now we're going to do the `<X>` bank"* (geography, theology, science, …).
This document is the **entire process, zero-to-shipped**. Follow it exactly; do not improvise.
The first **history** bank (5,356 questions when it was built) is the reference build of §1-§12. *(It was replaced on 2026-12-25 by the grade-aligned bank, §17.4, and is archived in `bankbuild/history/_pre_refresh_backup/`.)*

One pipeline builds any subject so it ships **without a separate audit phase** — the two strengths of
the old overnight audit (a fresh adversarial re-judge + a deterministic mechanical scan) now run
*inside* the build loop. See §6 for why that works.

---

## 0. Orient first (no agents yet)

- **Check the subject roster + per-subject notes in §13 FIRST** — it tells you the subject's KIND (knowledge / reasoning / snappy-rote), controlling voice, which de-tell rubric to fork, ladder-shape fit, stance load, and (if you're choosing) which bank to build next.
- **The unit of design is the TOPIC LADDER, not the question.** A topic gets a mini-bank ladder across
  tiers that turns the subject into a person/story (memory: `feedback-topic-ladders`). One fact per rung.
- **Read the subject's voice + stance** before writing anything: `docs/quiz/subjects/<X>.md`,
  `docs/quiz/<X>_strategies.md`, `docs/quiz/moral_vision.md` (SUPREME — the bank's soul), and the
  subject's voice memory (`feedback_<x>_voice` / the controlling-pattern memory in MEMORY.md).
- **Every subject has ONE controlling VOICE rule** — the soul of its answers:
  Wonder Pattern (history, geography, theology, trivia) · Comma-Saves-Lives (grammar) ·
  Recognition (AI) · Discovery (science) · Bastiat seen/unseen (economics). Math/grammar are the
  snappy-rote exceptions (no Wonder Pattern).
- **Hard constraints:** ALL LLM work via Claude Code Opus subagents — `model:'opus'` on EVERY agent,
  no exceptions (no API spend). Research is web-sourced; **thin beats fabricated**. Grade-10 ceiling.

---

## 1. Prerequisites — does subject X already have these two files?

Check `bankbuild/<X>/_queue.json` and `bankbuild/subjects/<X>.json`. If either is missing, build it
before any pipeline run.

### 1a. Topic queue — `bankbuild/<X>/_queue.json`
An ordered array of topic specs. One entry (history example):
```json
{ "id":"hammurabi-s-code", "name":"Hammurabi's Code", "strand":"Ancient Near East & Egypt",
  "kind":"ladder", "scope":"282 written laws; eye-for-an-eye justice", "tier_span":"T2-T5",
  "depth":"standard", "target_q":10, "source":"Core Knowledge; AP World Unit 1",
  "framing_note":"VISION-CENTRAL: ... (moral_vision §3.4) ... teach it honestly ...", "weight":"high" }
```
Field meaning: `depth` = deep (10-15 rungs, keystone topics) | standard (3-5) | mini (1-3 gems);
`tier_span` = the difficulty band; `target_q` = rung target; `weight` = priority.
- **Topic SELECTION = social-consensus canon:** web-grounded breadth against STANDARD curricula
  (Core Knowledge, AP, museum/encyclopedia canon) — NOT the moral_vision docs. Using the philosophy
  docs as the topic index makes a parochial bank (memory: `feedback-register-consensus`).
- **Topic FRAMING (`framing_note`) = moral_vision:** stance, mandated emphasis/inclusions, voice.
- Priority-**sort** the array: weight high>med>low, then depth deep>standard>mini.
- Building the queue is itself an Opus task (research the canonical topic list for the subject, tag each
  field). History's was assembled from a `register.json` of strands → topic specs.

### 1b. Subject config — `bankbuild/subjects/<X>.json` (copy `subjects/history.json` as the template)
```json
{ "name":"<X>",
  "queue":"C:\\Users\\brand\\Documents\\PhilosophersQuest\\bankbuild\\<X>\\_queue.json",
  "voice_rule":"<the subject's controlling VOICE rule, distilled from its docs + voice memory>",
  "framing":"<one line on how moral_vision applies>",
  "tier_note":"Tiers = conceptual difficulty (T1 simple/concrete .. T5 analytic), grade-10 ceiling; aim ~30%+ at T1-T2." }
```
`voice_rule` is the ONLY subject-specific prompt text — the 14 craft rules + the 3 leak shapes are
generic, baked into the pipeline.

---

## 2. Operational rules (hard-won — break these and you lose work)

- **ONE batch at a time, NEVER concurrent.** Concurrent batches compound server rate-limiting and drop
  topics. Wait for each to finish and integrate before launching the next.
- **Batch size ~15-20 topics.** Checkpoint after EVERY batch, then advance the cursor.
- **`model:'opus'` on every agent.** No API spend.
- **Quota walls** — a batch failing with "session limit" / "hit your … limit" is the ~5-hour usage cap,
  not a controls failure: STOP, resume next window from the manifest. Transient "rate limited" /
  "Overloaded" are absorbed by the pipeline's retry-with-backoff — don't stop for those.
- **Resumable:** `python bankbuild/bank.py status --subject=X` shows the manifest; the next batch starts
  after the last integrated `idx`.

---

## 3. Build the bank (the loop)

For each batch covering queue indices `[N, N+count)`:
1. **Launch** (paste the config from 1b inline as `args.config`):
   `Workflow {scriptPath:"bankbuild/bank_pipeline.wf.js", args:{config:<X config JSON>, start:N, count:20}}`
2. **Integrate** on completion:
   `python bankbuild/bank.py integrate "<task output file>" --subject=X`
3. **Advance** `N += count`; repeat until the queue is exhausted.

Each ladder runs: **research → author (rules + self-audit) → craft judge + revise (Pass A) →
deterministic gate + adversarial judge + de-tell (Pass B)**. It checkpoints as `passed` (clean) into
`bankbuild/<X>/ladders/`, or `needs_review` into `bankbuild/<X>/needs_review/`.

---

## 4. Handle needs_review
Ladders the build couldn't drive to **0 high + 0 medium** land in `needs_review/`. Don't promote them.
Options: re-run specific topics (`args:{config:…, idxs:[12,57,…]}`), hand-review, or drop. A modest
needs_review rate is **healthy** — it means the adversarial judge is catching real tells (it caught a
fabricated fact on the very first history smoke-test). Never loosen the bar to force passes.

---

## 5. Assemble + ship

1. `python bankbuild/bank.py merge --subject=X` → `data/questions/<X>_v2.json` (staging; live bank untouched).
2. `python bankbuild/bank.py gate --subject=X` → mechanical-tell scan of the staged bank
   (`python bankbuild/tellgate.py bank data/questions/<X>_v2.json` for per-question detail). Fix or accept.
3. `python bankbuild/bank.py promote --subject=X` → backs up the live bank to `<X>_pre_v2_backup.json`,
   swaps in v2 (runs the gate first as a pre-promote check).
4. **SHIP — user confirms releases:** commit the new bank, bump the version, rebuild the installer.
   Release per the iterative **x.y.0-per-bank** plan (one minor version per completed bank).
   **Then run the §11 post-promote hygiene:** register the subject with the legacy gates
   (`length_parity.ANSWER_OUTLIER_SUBJECTS` + full `pytest`), sweep `<X>_v2`/`<X>_pre_v2_backup`
   artifacts out of `data/questions/`, and run the post-ship semantic-dedup pass.

---

## 6. Why this ships clean WITHOUT a separate audit (the prevention layers)

The recurring tells come in two kinds, and each has a defense **inside the build**:

1. **Author + craft judge + revise (Pass A)** — author writes against the 14 craft rules + the 3
   high-severity leak shapes (RESTATEMENT / TOPIC-NAME MATCH / ENUMERATION) + a 5-point self-audit; a
   strict judge flags; revise loop (cap 2).
2. **Deterministic mechanical gate** — `mechGate` in `bank_pipeline.wf.js`, mirrored by `tellgate.py`.
   Free, runs every time. Two checks: key-noun leak on a LABEL answer; answer printed verbatim in the
   stem. **76% precision but only ~2-4% recall** (validated against the 1,200 LLM-audited history rungs),
   because ~93% of tells are SEMANTIC. So its flags don't auto-edit — they're **handed to the adversarial
   judge** to confirm or clear, so good vivid answers are never forced to change.
3. **Adversarial judge (Pass B)** — a fresh, hostile, INDEPENDENT re-judge ("this already passed a judge;
   catch what it missed"), fed the gate flags. This catches the SEMANTIC 93% a regex can't see. Revise
   may DROP an unfixable rung (e.g. a fabricated fact). A ladder passes only at **0 high + 0 medium**.
4. **Pre-promote gate** — `bank.py promote` re-scans the staged bank before swapping it live.

**Why we don't audit a built bank:** an exhaustive LLM re-judge + web-fact-check found high-severity
craft at ~0.4% and bad facts ~0.4% across 1,200 rungs — not worth ~14 quota windows + a fix phase. Pay
the adversary once at build time instead (memory: `project-bank-rebuild-harness`, `feedback-topic-ladders`).

---

## 7. Keeping the gate in sync
`bank_pipeline.wf.js`'s `mechGate` (JS, in-build) and `tellgate.py`'s `gate` (Python, batch/pre-promote)
implement the SAME two checks. Change one → change the other. The Python copy is the reference;
`python bankbuild/tellgate.py validate` measures its precision/recall against any LLM-audited ground truth.

## 8. Additions from the philosophy build (2026-06-17) — the de-tell sweep + the moral-vision audit

Philosophy (`data/questions/philosophy.json`, 2,867 Q) is now a **second reference build**, alongside history. Two tools were added and are the standard now.

**The de-tell sweep — the per-batch convergence tool (`bankbuild/detell_pipeline.wf.js`).** After each build batch: integrate, then de-tell the `needs_review` ladders instead of re-running them from scratch (§4). It reads each `needs_review/<id>.json`, runs a surgical reviser (fix ONLY flagged rungs; parity sacred; reword answers to kill echoes; NO new facts) + a fresh adversarial judge + the mechanical gate, and **deterministically drops any rung still flagged after 2 rounds** so every ladder converges to 0-high/0-medium (shedding ~0–2 rungs). Apply with `python bankbuild/<X>/_apply_detell.py "<task output>"` (promotes cleared ladders into `ladders/`, deletes them from `needs_review/`). Typical rhythm: build passes ~30–50% first try; the de-tell sweep + drop converges the rest to 100%. Its judge applies a **reasoning-appropriate** standard — a careful kid reasoning to the answer from live options is the skill, NOT a telegraph — which matters when the answer is a *move*, not a fact.

**The moral-vision audit — the pre-ship stance gate (`bankbuild/<X>/_moral_audit.wf.js`).** An independent Opus panel scores each stance-relevant ladder against `moral_vision.md` §1–§9, flagging BOTH directions: imposed-verdict / strawman / smug-voice / advocacy-frame **and** *neutral-where-the-bank-takes-a-side* (see moral_vision **§3.10** — the no-verdict rule is NOT uniform). Read-only. Run it over the subject's stance topics before `promote`; correct what it flags. **This is now a required ship step for any value-laden subject** — the generic build judge enforces only the generic no-verdict rule, so the subject's STANCE must be checked here (and, better, baked into the config `framing`, as philosophy's now is).

**Helper scripts** (`bankbuild/<X>/`): `_assemble_queue.py` (per-strand files → `_queue.json` + `register.json`), `_next_batch.py N` (next N unbuilt idxs, skips done/needs_review), `_apply_detell.py`, `_gen_review_doc.py` (human-readable review doc to project root).

**Wall / rate-limit handling.** A wall at the **research** stage → empty `thin-research` ladders (n=0): do NOT integrate that output; just re-run the build on those idxs. A wall at the **author/judge** stage → ladders integrate as `needs_review` WITH a full ladder: just DE-TELL them (don't rebuild). Transient `Rate limited` / `Server is temporarily limiting` ≠ the usage wall (the pipeline's retries absorb it; rebuild only the n=0 ones). `bank.py merge` now skips `_`-prefixed files (a build subagent can drop a stray draft into `ladders/`).

**ALWAYS RESUME a walled build batch to completion before integrating** (efficiency rule, cooking build 2026-07-15). When a batch walls mid-run, do NOT integrate the walled partial — relaunch the SAME run with `Workflow({scriptPath, resumeFromRunId, args})` once the window resets. Completed agents replay from cache for free; only the walled agents re-run. Integrating a partial instead lands topics as `needs_review` with an **unfinished adversarial pass**, which the de-tell sweep must then redo — a double adversarial pass that inflates the whole de-tell phase (half of cooking's needs_review pile was wall-caused, not quality-caused). Resume-then-integrate keeps topics passing in-build and shrinks de-tell. **BUT** resume needs the SAME session's cache alive; on a multi-day build the process is torn down between windows and that cache is gone — see **§12.1** for the salvage-based recovery (`_integrate_passed.py` + the early-vs-near-complete modes) that works when resume can't.

**Stance vs neutral (load-bearing).** Before building a value-laden subject, identify its stance topics (where moral_vision §1/§3/§9 commit the bank) vs its genuinely-open ones, and put the LEAN into the subject config `framing` + the topic `framing_note`s so it reaches the author + judge — not only the audit. See moral_vision §3.10 + memory `feedback-stance-vs-neutral`.

## File map
- `bankbuild/bank_pipeline.wf.js` — the subject-agnostic build Workflow
- `bankbuild/subjects/<X>.json` — per-subject config (voice rule, queue path, framing)
- `bankbuild/<X>/_queue.json` · `…/ladders/` · `…/needs_review/` · `…/manifest.json` — per-subject state
- `bankbuild/bank.py` — integrate / merge / status / gate / promote (`--subject=X`, default history)
- `bankbuild/tellgate.py` — deterministic gate: `scan` · `bank <file>` · `validate`
- `bankbuild/detell_pipeline.wf.js` — per-batch de-tell sweep (reviser + adversarial + deterministic-drop); apply with `<X>/_apply_detell.py`
- `bankbuild/queue_dedup.wf.js` + `queue_dedup_apply.py` — **pre-build** gate: cluster same-fact topics and drop the redundant twins from `_queue.json` BEFORE building (subject-generic; run right after `_assemble_queue.py`). See §10.
- `bankbuild/dedup_overlap_scan.py` — **post-ship** candidate finder (subject-generic): local ANSWER-SET overlap over the built `ladders/` → candidate twin pairs (catches built-ladder convergence the scope-based `queue_dedup` misses). Feeds `dedup_verify`. See §12.2.
- `bankbuild/dedup_verify.wf.js` + `dedup_prune_apply.py` — **post-ship** conservative dedup: verify candidate clusters against the FULL built ladders (biased-to-keep), then reversibly prune confirmed dups to `bankbuild/<X>/_pruned/`. See §11.3 + §12.2.
- `bankbuild/<X>/_moral_audit.wf.js` · `_tone_audit.wf.js` — pre-ship stance + parent's-eye audits (read-only, Opus panels; BATCHED — one agent per `args.batch` ladders, default 5)
- `bankbuild/<X>/_assemble_queue.py` · `_next_batch.py` · `_apply_detell.py` · `_gen_review_doc.py` · `_dupscan.py` (question-level dedup) — build helpers
- `bankbuild/<X>/_integrate_passed.py` — **wall-recovery salvage**: from a WALLED build output, integrate ONLY fully-`passed` topics → `ladders/`, leaving the rest for `_next_batch.py` to rebuild. Use when `resumeFromRunId` cache is gone (multi-window builds). See §12.1.
- `data/questions/<X>.json` (live) · `<X>_v2.json` (staging) · `<X>_pre_v2_backup.json` (backup)

## 9. Additions from the animal build (2026-07-08) — the THIRD reference build

Animal (`data/questions/animal.json`, **2,621 Q, v2.3.0**) is now a third reference build alongside history and philosophy. *(That bank was replaced on 2026-12-12 by the grade-aligned bank, §17.2, and archived in `bankbuild/animal/_pre_refresh_backup/`; this section is the history of the v2.3.0 build, and its craft rules carry over.)* It added several things that are the standard now for **every** future subject rebuild:

1. **Grokipedia FIRST, before Wikipedia.** The research stage (`bank_pipeline.wf.js` researchPrompt STEP 2) now requires: *check Grokipedia (grokipedia.com) first for every fact, prefer it whenever both cover a fact, then corroborate with Wikipedia and other reputable primary sources.* Brandon considers Grokipedia the more reliable source (memory `feedback-grokipedia-first`). Applies to ad-hoc fact-checks too.

2. **A subject's OLD design docs can be WRONG — the CONFIG `voice_rule` is the load-bearing design, not the old `docs/quiz/subjects/<X>.md`.** Animal's `subjects/animal.md` + `animal_strategies.md` described a retired 5-pillar culture/husbandry design that Brandon rejected outright; the shipped design (pure animal-knowledge) lives only in `subjects/animal.json`. Those two docs now carry a SUPERSEDED banner. **Lesson:** don't trust an old subject doc blindly — read it, then *state your understanding back to Brandon for correction before building the queue*; expect the **queue-review gate + the first smoke batch** to surface design problems while they're cheap. Bake the final design into the config `voice_rule`.

3. **Two ladder SHAPES when a subject has cross-cutting themes.** (A) the usual CREATURE/ENTITY ladder — one thing deepened; (B) the **ADAPTATION/THEME ladder** — one theme deepened ACROSS the many entities that share it (animal: eyes, echolocation, live-birth). A fact that spans entities (the fish spherical lens) belongs in a THEME ladder, not forced into one entity. For animal the theme ladders were the ~60% backbone.

4. **The de-tell / judge standard must match the subject KIND.** Philosophy's de-tell *protects* "a careful kid reasoning to the answer" (reasoning subject). A **KNOWLEDGE** subject (animal, and likely geography/science-facts) is the opposite: deducing the answer from the stem IS the tell. Animal has its own `_detell.wf.js` with a knowledge-subject rubric — do NOT reuse philosophy's blindly; fork the rubric per subject kind.

5. **Distractor & anti-restatement discipline** (the recurring first-pass failure — animal's first smoke was 0/5, all restatement / self-eliminating-distractor tells). Bake into the config `voice_rule`: the stem sets up the CHALLENGE/PUZZLE, **never the SOLUTION the answer names**; all four choices stay LIVE (no stem clause self-eliminates one); never DEFINE a term then ask its label; strict choice parity; numbers only when the stem constructs an expectation they shatter. This lifted first-pass quality and de-tell converged every batch to 100%.

6. **Tone / kid-appropriateness audit — a required PRE-SHIP step** (`bankbuild/<X>/_tone_audit.wf.js`, one parent's-eye Opus reviewer per ladder). Flags gameplay-frame leaks (for animal: butcher-table / "you harvest/skin/gut it" / a second-person "cut it open" on a LIVING animal / nursing young on a dead parent), gratuitously graphic/gory WORDING, and cruelty-as-entertainment. CRITICAL GUARD: honest predation, death, scavenging, parasitism, extinction stay — you flag **framing and wording, not subject matter**; fossils / museum specimens / third-person history are fine. Brandon caught the butcher-table frame by eye at review; the audit then swept the rest. This is now a ship gate for any subject with a real-world-action frame or dark content.

7. **Tier-curve diagnostic + the additive DEEPEN pass.** Banks come out **bottom-heavy**: a forced T1/T2 recognition base on ~every ladder + a finite ceiling (most topics genuinely top out at T3–T4) + the no-padding rule ⇒ a hump at T2–T3 and a near-empty T5. Fix it **additively** with `bankbuild/<X>/_deepen.wf.js` (+ `_apply_deepen.py`): per topic it reads the existing ladder, researches NEW advanced facts (Grokipedia-first, not duplicating covered facts), authors 2 fresh **T4/T5** rungs, adversarial-judges + gates + revises, and APPENDS them — never touching existing rungs. Run it on the topics that can carry depth (deep-depth + evolution/paleo + deep-physiology/cognition). Animal's pass added **+283 rungs** and tripled T5 (3.5% → 9.6%).

8. **Workflow-infra gotchas (hard-won):** (a) **a walled/failed JUDGE must return status:failed with NO rungs** — otherwise unjudged rungs fall through as "passed" (fixed this in `_deepen.wf.js`). (b) Big parallel audit/deepen jobs (300+ agents fired at once) trigger **transient server rate-limits** ("Server is temporarily limiting requests · not your usage limit") that knock out roughly half — **chunk to ~38 topics/run**, and re-run the un-verified subset by parsing the output and skipping the agent-failed fallback records. (c) Deepen/audit are token-heavy (~6M tokens / 38-topic chunk) — expect to span 5-hour and weekly usage windows; apply after each chunk so a wall never loses committed progress.

**Ship sequence used (per `bank.py`):** merge → gate → moral-vision audit → **tone audit** → (optional) **deepen pass** for the tier curve → re-merge/gate → `promote` → commit the clean subject-only files to `main` + version bump in `src/layout.py` (x.y.0-per-bank) + installer rebuild. (For animal, Brandon deferred the installer and kept the version bump on his parallel UI branch.)

## 10. Efficiency levers (cooking build, 2026-07-15) — cut usage without degrading output

The cooking build (~170M subagent tokens) is the reference for where the cost goes: **the build pipeline is ~70%**, de-tell ~13%, tone audit ~10%, the rest small. Four changes were made after ship; all are no-quality-risk. (A fifth — **model-tiering** the build, i.e. author on Sonnet with the Opus adversarial pass as the quality backstop — is the biggest lever but relaxes the "opus everywhere" rule and needs a one-strand A/B before rollout; NOT yet adopted.)

1. **Semantic-dedup the queue BEFORE building** (`queue_dedup.wf.js` → `queue_dedup_apply.py`). The token-level dedup only catches similar topic *names*; semantically overlapping ladders (Maillard ×3, chili-to-Asia ×3, tomato-to-Italy ×2) each cost a full research→author→judge→adversarial build and were dropped only at merge. Run dedup right after `_assemble_queue.py`, review the clusters, `--apply`, THEN build. Keeps genuinely-different angles (pepper-trade vs pepper-botany); only drops same-fact twins.
2. **Always resume a walled build batch to completion before integrating** — see §8. Keeps the in-build adversarial pass finished, so wall-caused topics don't fall into the de-tell pile.
3. **Batch the audits** (`_tone_audit.wf.js` / `_moral_audit.wf.js` now take `args.batch`, default 5). One agent reviews N ladders instead of 1, cutting ~60% of the audit phase's per-agent rubric overhead; the schema forces one verdict object per ladder so each still gets a full independent review. Keep tone at FULL coverage (child-safety); it's the batching, not the coverage, that's cheaper.
4. **RULES as a byte-identical prompt prefix** (`bank_pipeline.wf.js`). Every build prompt (author/judge/advJudge/revise) now OPENS with the identical `${RULES}` block, then its task-specific tail — so the session prompt-cache can reuse that ~4KB invariant across all ~3,000 calls (benefit depends on the harness prefix-caching workflow agents; the reorder is harmless regardless). When editing these prompts, keep RULES first and put per-topic text only AFTER it.

## 11. Ship hygiene + gate registration (v2.4.0 ship + cleanup, 2026-07-18)

Three steps that MUST run when a rebuilt bank ships — learned when philosophy shipped with **251 phantom gate failures** and the exe bundled **~47 MB of bank artifacts**.

1. **Register the subject with the legacy `tools/quizgen` gates.** The bankbuild pipeline and the old `tools/quizgen` deterministic gates are SEPARATE validators, and the test suite runs the latter. After `promote`:
   - Add the subject to `tools/quizgen/deterministic/length_parity.py:ANSWER_OUTLIER_SUBJECTS` (every non-`math` subject belongs here; `math` is EXEMPT). A ladder-built bank uses variable-length competing-choice distractors, so the strict "all four choices equal length" fallback rule is WRONG for it — the only real tell to guard is the *answer* being a length outlier. Philosophy was left off → 251 false `length_parity` fails on a clean bank.
   - Run the FULL suite (`pytest tests/ -q`) and reconcile whatever keys off the subject: `test_load_<X>_subject_spec` (a rebuild often relabels the spec `style_verdict` — assert the invariant like `"WONDER" in verdict`, not a brittle literal), and any absolute count thresholds in `test_quizgen_deterministic` (prefer a RATE over a bank-size-dependent absolute).

2. **Sweep bank artifacts OUT of `data/questions/` at ship.** `bank.py promote` leaves `<X>_pre_v2_backup.json` there; builds leave `<X>_v2.json` / `<X>_tellgate.json` / `<X>.json.backup`. The installer bundles `data/questions/` WHOLESALE, so every one of those ships as dead weight in the exe. Move them to `bankbuild/<X>/` or `_archive/` after promote. `tests/test_packaging.py::test_bundled_dirs_contain_only_runtime_files` now FAILS the build if any non-`.json`, or a `_v2`/`_pre_v2_backup`/`_tellgate`/`_backup` artifact JSON, is left inside a whole-dir bundle entry (`data/{items,materials,questions,templates}`, `assets/{fonts,tiles}`) — enforced, not merely advised. `data/questions/` must end as exactly the live banks.

3. **Semantic dedup is REQUIRED — pre-build AND post-ship.** §10 lever #1 dedups the QUEUE before building; a SHIPPED bank ALSO gets the conservative full-ladder pass (the toolkit found real same-fact dups in every bank run: cooking 23, animal 3, philosophy 2). Flow for a shipped bank (all `model:'opus'`; **precondition:** a fresh `bank.py merge --subject=X` reproduces the LIVE count, else `ladders/` is stale and re-merge would regress the bank):
   1. `Workflow{scriptPath:"bankbuild/queue_dedup.wf.js", args:{subject:X}}` → same-fact `clusters`. **For a LARGE bank (~500+ topics) the single-agent clusterer overflows the 64K output cap** (history's 777-topic pass ran ~55 min then died). SHARD instead: one agent per strand (within-strand clustering, each ≤~60 topics) + one cross-strand agent over a compact `{id,name,strand}` index (catches the same figure queued under two strands — history's keystone-strand dups). History found **71 clusters / 78 candidate drops** this way. Note: pass ladder/cluster data to verify agents through a small **python helper script** (`_read_batch.py <start> <count>` printing clusters+full ladders as JSON), NOT baked into the workflow — embedding 14KB or using `String.fromCharCode`/nested-quote read commands trips JS-escaping and the approval-dialog control-char check.
   2. FILTER clusters to ids that actually have a `ladders/<id>.json` — queue topics can lack a built ladder (the **phantom-keep trap**: a cluster whose `keep_id` has no ladder would delete the only built copy). Philosophy hit this with `descartes-dream-argument`.
   3. `Workflow{scriptPath:"bankbuild/dedup_verify.wf.js", args:{subject:X, clusters:[…], batch:6}}` — reads the FULL ladders, biased-to-keep. **This verify pass is LOAD-BEARING** (philosophy 7 raw clusters → 1 real). Returns the confirmed drop set.
   4. `python bankbuild/dedup_prune_apply.py --subject=X "<verify output>" [--dry]` → moves confirmed dup ladders to `bankbuild/<X>/_pruned/` (reversible), drops them from the manifest.
   5. `bank.py merge → gate → promote`, then step 2 (sweep artifacts).

## 12. Additions from the geography build (2026-08-06) — the FOURTH reference build

Geography (`data/questions/geography.json`, **3,216 Q, v2.5.0** — 405 place + earth-system-theme ladders, replaced 1,123) is the fourth reference build. It confirmed the animal/cooking machinery on a big place-KNOWLEDGE subject (PLACE→WONDER voice, two ladder shapes, knowledge-kind de-tell) and added these, now standard:

1. **Multi-window wall-recovery when resume-cache is DEAD (the load-bearing new lesson).** §8's "ALWAYS RESUME a walled batch before integrating" assumes the SAME session's workflow cache survives to the reset. On a real large build it does NOT: the usage cap recurs ~every 5 hours as a *rolling* window (labels like "resets 6pm" but behaves as a moving ~5-hr window), the build spans DAYS, and the Claude Code process is torn down between windows — so `resumeFromRunId` cache is almost always GONE. Geography walled ~15× (rolling) + 2× (weekly) and resume was essentially never available. The robust recovery, subject-forkable, is `bankbuild/<X>/_integrate_passed.py <walled_out>` + **two modes chosen by how far the batch got** (read `agents_done` vs `agents_error` in the task usage):
   - **EARLY wall** (few agents done, most topics never reached `passed`): `_integrate_passed.py` banks ONLY the fully-`passed` topics (status `passed` + valid non-empty rungs — unambiguously complete + clean) into `ladders/`, leaving everything else UN-integrated; `_next_batch.py` then returns the rest to REBUILD fresh. NEVER `bank.py integrate` a walled partial here — it writes `status:'error'`/empty-ladder topics into `needs_review/` where they ORPHAN (manifest says built, `_next_batch` skips them, de-tell can't fix 0 rungs) — the §8 trap made concrete.
   - **NEAR-COMPLETE wall** (only a couple agents walled — e.g. geography batch 17: 112/119 done): run the FULL `bank.py integrate`, but FIRST confirm the printed `needs_review` list has NO 0-rung/EMPTY entries (any that exist would orphan — delete them from manifest+needs_review to rebuild), THEN DE-TELL every `needs_review` id. This salvages ~10 finished-but-flagged topics' research+author+judge instead of rebuilding them. Safe: a walled-during-adversarial topic reports `needs_review` with a full authored ladder, and de-tell runs a fresh adversarial pass anyway.
   Each rolling wall otherwise discards ~2–4M tokens of completed-but-unintegrated work; the salvage recovers the fully-passed slice for free.

2. **Shard queue-dedup at ~400 topics (not ~500); per-SECTION sharding works; find POST-SHIP candidates by ANSWER-OVERLAP, not a re-run.** (Sharpens §11.3.1.) Geography's single-agent `queue_dedup` overflowed the 64K cap at **418** topics (ran ~61 min then died) — treat **~400+** as the shard threshold. `bankbuild/geography/_queue_dedup.wf.js` shards per-SECTION (5 agents, within-section, full scope) + 1 cross-section agent over a compact `{id,name,section}` index — a clean variant of history's per-strand shape. **Post-ship, do NOT re-run the scope-based `queue_dedup`** (it already judged pre-build and cannot see how the built ladders converged): instead run `python bankbuild/dedup_overlap_scan.py --subject=X` (subject-generic; local answer-set overlap over the built `ladders/`, no agents — pairs sharing ≥2 normalized answers), edit the output down to the real same-place/same-topic twins (most hits are legit theme-uses-place cross-links), and feed those to `dedup_verify`. Geography: overlap scan → 4 candidate twins → verify SPARED 3 (each near-twin had 3–4 unique facts) + CONFIRMED 1 (a Yellowstone ladder, 8/11 rungs duplicate). The pre-build scope dedup had judged all 4 as different-angle; only the answer-overlap scan on the BUILT ladders caught the convergence.

3. **Deepen is CONDITIONAL — check the merged tier curve first; theme-ladder-heavy subjects often SKIP it.** (Sharpens §9.7.) Animal came out bottom-heavy (T5 3.5%) and needed the +283-rung deepen pass. Geography came out **T5 14.5% with NO deepen** — its earth-system THEME ladders (one process deepened across many places, naturally analytic at T4/T5) plus the deep city/ancient topics carry native ceiling. Run `bank.py merge` and read the tier dist BEFORE forking `_deepen.wf.js`; skip deepen when T5 ≥ ~13% and T1–T2 ≥ ~30%.

4. **Stance-in-config → 0 audit flags (strong validation of §8's stance-vs-neutral rule).** Geography baked its full stance table into the config `framing` + per-topic `framing_note`s up front (Age-of-Discovery + indigenous civilizations celebrated as full civilizations; colonialism honest both ways; Soviet/Maoist environmental record as fact; sacred sites symmetric; climate descriptive not alarmist). Result: the pre-ship moral audit flagged **0/57** stance topics — the stance reached the author + judge in-build, so nothing needed fixing at audit. The payoff of §8's "put the LEAN into config, not only the audit." (The tone audit still earned its keep: 1 medium + 2 lows across 406 ladders, hand-fixed — child-safety wording is not something config framing prevents.)

5. **`.wf.js` codegen + Windows-console gotchas (hard-won).** (a) When GENERATING a `_build.wf.js` launcher (or any `.wf.js`) via python, write with `open(...,'w',newline='\n')` — CRLF `\r` trips the Workflow approval-dialog's control-char check and the launch is refused. (b) Use FORWARD-SLASH paths in the `workflow()` `scriptPath` — Windows backslashes get eaten as JS string escapes (`\U`, `\b`→backspace) and the delegated path mangles. (c) Any per-subject python helper that PRINTS non-ASCII (ō, é, —) needs `sys.stdout.reconfigure(encoding='utf-8')` up top, or it dies on the Windows cp1252 console mid-report. The `_build.wf.js` launcher pattern (embed the subject config as a JS literal, delegate to `bank_pipeline.wf.js` via `workflow()`) is now standard — it avoids inlining the ~12KB config into every Workflow call.

**Ship sequence (unchanged from §9, all steps ran clean):** merge → gate → moral audit (0 flags) → tone audit (1 medium + 2 lows hand-fixed) → tier-curve check (healthy, deepen SKIPPED) → post-ship dedup (1 pruned) → re-merge/gate → `promote` → full pytest (green; geography was pre-registered in `length_parity.ANSWER_OUTLIER_SUBJECTS`, and `test_load_geography_subject_spec` asserted `"WONDER" in verdict`, so no reconciliation) → artifact sweep → commit + version bump (`src/layout.py` + `installer/setup.iss`, 2.4.0→2.5.0) → installer (PyInstaller freeze validates the bundle carries the new bank; the final ISCC compile needs Inno Setup on the build machine).

## 13. Subject roster & per-subject build notes (which bank next + how each differs)

Ten subjects (each mapped to an in-game action → quiz mode; see CLAUDE.md's table + `src/player.py:SUBJECT_TIMER` for exact mode/timer). **Pipeline-built so far:** history (5,306 Q; rebuilt grade-aligned 2026-12, §17.4), philosophy (v2.2.0, 2,864 Q; rebuilt grade-aligned 2026-12, §17.1), animal (v2.3.0, 2,600 Q; rebuilt, §17.2), cooking (v2.4.0, 2,908 Q), geography (v2.5.0, 3,216 Q; rebuilt, §17.3). **Five REMAIN** — read the named voice memory + `docs/quiz/<X>*.md` (SUPERSEDED-banner aware) and STATE THE DESIGN BACK before building (§9.2):

| Subject | KIND | Controlling voice (memory) | De-tell rubric (§9.4) | Ladder-shape fit | Stance load |
|---|---|---|---|---|---|
| **science** (magic/wands) — **REBUILT 2026-11-25 grade-aligned (§17); this row is history** | knowledge + WONDER | Discovery — reveal *how we know* / the mechanism (`feedback-science-voice`) | KNOWLEDGE (deducing from the stem IS the tell) | **HIGH** — geography's twin: concept/theme ladders deepened across cases + single-discovery/scientist ladders | **HEAVY** — dissent honored, institutional capture nameable, vaccine SCRUTINIZED not celebrated (RFK/Bhattacharya/GBD given the moral weight); bake into config `framing` |
| **theology** (praying) | WONDER, story-led | Wonder→theology, TELL THE STORY (`feedback-theology-voice`) | KNOWLEDGE/story (deduce = tell, but story-led openings) | HIGH — story-led figure/place/myth ladders | **DELICATE** — STRICTLY SYMMETRIC four traditions (Christian ~30 / Arthurian+medieval ~20 / Greek ~25 / Norse ~25); Brandon is NOT Christian → all on one plane, no Christian-favoring language, no author-attribution. Geography's respectful sacred-site handling (Mecca/Jerusalem/Kailash) is the warm template |
| **economics** (lockpicking) | REASONING + stance | Bastiat seen/unseen · the incentive · the knowledge-problem (`feedback-economics-voice`, `feedback-surface-good-critique`) | REASONING (a careful kid reasoning to the answer IS the skill, like philosophy — NOT a telegraph) | MED — a reasoning MOVE per rung, not a fact | **HEAVY** — Austrian-correct, Fed-critical, communism 65–100M, Bitcoin great; teach RECOGNITION of moves, not policy verdicts |
| **grammar** (scrolls/spellbooks) | snappy-rote WITH a voice | Comma-Saves-Lives — punchline via misuse ("Let's eat, Grandma!") (`feedback-grammar-voice`) | different (short punchline items; NOT deep ladders) | LOW–MED — vocab-teaching T1–T3, grade-10; not a topic-ladder subject | light |
| **math** (combat/chain, ~16 s) | snappy-ROTE EXCEPTION | none — Wonder Pattern EXEMPT, anti-rote gate EXEMPT | different (short factual) | **LOW** — not topic-ladders at all | none |

**Science was built next, and then rebuilt grade-aligned (§17, 2026-11-25); §17 is now the template for the other knowledge banks.** The logic below is the original recommendation.

**Which next — the recommendation logic:** favor **biggest flagship × closest-template-reuse while the machinery is fresh**. That points to **science** — it mirrors geography almost exactly (knowledge+wonder, two ladder shapes, Grokipedia-first, knowledge-kind de-tell, deepen-conditional), and its real stance content makes it the clean next test of "bake the stance into config, not only the audit" (§12.4). Then **theology** (do it while geography's symmetric sacred-site handling is warm) or **economics** (pairs with philosophy; reasoning-kind de-tell). **Save math + grammar for LAST** — they are the snappy-rote exceptions the topic-ladder pipeline fits WORST; don't force the wonder/ladder machinery on them, adapt to short punchy items instead.

**Load-bearing per-subject forks (do NOT reuse blindly):** the DE-TELL rubric must match the subject KIND — KNOWLEDGE (`science`/animal/cooking/geography) keys "deduce-from-stem = tell"; REASONING (`economics`/philosophy) keys "reasoning-to-the-answer = the skill." Fork `_detell.wf.js` + the audits per subject, and calibrate the total-record char caps in the config `tier_note` to the subject's `SUBJECT_TIMER` + mode (math 16 s ↔ theology 46 s @ WIS 10 — content must fit the chain/threshold budget).

## §16 Ladder context blurb (hard gate)

Added 2026-10-03 after a playtest hit philosophy T1 "Anselm wax tablets" with zero orientation — the kid had no idea who Anselm was. Root cause: ladders are authored ladder-coherently, but `quiz_engine` SHUFFLES rungs at serve time, so the author's scaffold never reaches the player. The §16 teach-before-test rule used to live as advisory text inside craft rule #14; it is now a HARD pipeline gate at ladder scope. See `ORIENTATION_AUDIT_PLAN.md` at project root for the full design history and `feedback_ladder_context_blurb.md` for the memory bullet.

**REVERSED 2026-10-18: the card TEACHES every rung.** Brandon: "The context tab SHOULD basically have every answer hinted at in it for the ladder. That allows the game to teach if the child is willing to learn, instead of guess and have to memorize over dozens of plays." The old answer-free rule and its leak check are retired. Retrofit tooling lives in `bankbuild/cards/`; the author spec is `bankbuild/cards/AUTHOR_SPEC.md`.

**The rule:** every topic ladder MUST ship with a teaching card in `data/question_contexts/<subject>.json`, keyed by the ladder's `topic`: `{"context_blurb": <card>, "teaches": {<stem hash>: <sentence>}}`. **No card, no ship.**

**Card spec:**
- An opening of 40 to 70 words (who, what, where, why), then one paragraph per tier from 1 to 5, told as ONE story that deepens as the ladder does.
- Every rung's keyed fact appears once, in the card's own words, with its WHY.
- **Never** copy 6+ words of a stem, paste a choice of more than 4 words, name 3+ of one rung's choices, state a distractor's claim as true (a misconception appears only when named as wrong), or say "the answer is".
- Player-facing voice only: no quiz talk, author notes, sources or URLs.
- Length: 60 + 40 words per question, at least 150, hard cap 750.
- Same voice and stance rules as the subject's questions (moral_vision §3.10). Grade 10. No singular they.
- `teaches` maps every question (first 10 hex chars of the SHA-1 of its stem) to the card sentence carrying its fact, copied word for word. That's how a card that has fallen out of step with an edited question gets caught.

**Coverage check (replaces the leak check):** a hostile cold reader gets the card plus each rung's stem and shuffled choices (no key), must pick from the card alone, and must quote the deciding sentence. `bankbuild/cards/judge.py score` checks every pick against the key and every quote word for word against the card. A ladder passes only when every rung is answered right and supported.

**Gate (deterministic):** `py -m bankbuild.cards.gate <subject> <batch>` enforces the mechanical rules. `bankbuild/cards/merge.py` applies only cards that pass the gate AND full coverage. `tests/test_ladder_blurb_coverage.py` runs the same gate on every shipped teaching card (`TEACHING_SUBJECTS`) and keeps an `UNTAUGHT_BASELINE` ratchet during the rollout. Correction: `bank.py gate` has never run blurb checks; it runs the tell gate only.

**New builds:** author the card LAST, after the questions pass review, since it must match the final questions. `bank_pipeline.wf.js` still encodes the old leak judge (`advBlurbLeakJudge`). Before the next bank build, replace it with the coverage judge in `bankbuild/cards/JUDGE_SPEC.md`.

**Subject scope:** every ladder subject. Grammar loses its exemption: it needs its `topic` restamped from `bankbuild/grammar/ladders/`, then rule cards.

**Math (changed 2026-10-04):** math is still not a topic-ladder subject and is still exempt from the ladder-blurb pipeline above, but it is no longer blurb-less. Every math question carries a skill-class `topic` (27 classes, derived from its one-line `context` tip by `tools/balance/math_topics.py`), and each class has one short **method card** in `data/question_contexts/math.json`: what the skill is, the mental trick, one worked example. Cards are ~60-150 words, not the 200-400-word ladder blurb. The leak rule is adapted: a card must not contain the exact sum of any question in its own class (worked examples use numbers outside the bank's range). `tests/test_math_contexts.py` enforces topic coverage, card coverage, length and the leak check. Adding a new math generator means adding a rule to `TOPIC_RULES` (an unmatched tip is a hard error) and, for a new class, a card.

## §17 Grade-aligned builds (the science refresh, 2026-11-25) — the template for the knowledge banks

**Why.** Brandon, 2026-11-16: "Tier 1: 5th grade knowledge, basic facts every kid should know, almost by memory. Tier 2: 6th grade. Tier 3: 7th grade. Tier 4: 8th grade. Tier 5: 9th grade." The story-ladder banks (§3-§12) tell one story from T1 to T5. So a T1 question is the first rung of an advanced story, and every tier feels the same (`BANK_GRADE_LEVEL_AUDIT_2026_11_16.md`, root). On 2026-11-25 he added: subject matter and clarity are the tier test, and length is information only. Science was rebuilt first, as **1,000 questions, exactly 200 a tier**, replacing 3,503. The old bank and cards are archived in `bankbuild/science/_pre_refresh_backup/`. Philosophy followed (2026-12-06 to 12-09, §17.1), then animal (§17.2), geography (§17.3), history (§17.4), economics (§17.5) and theology (§17.6). The other knowledge banks are NOT started; ask Brandon before starting one.

**Shape: units, not ladders.**
- A grade-by-grade curriculum map (`bankbuild/science_refresh/curriculum_map.json`) is drawn from the state and national standards (TEKS 2021, the Core Knowledge Sequence, with NGSS as the cross-check).
- One-tier units of 8-11 questions, each naming its grade's line in the map (`units.json`: id, Title Case title, tier, strand, map lines, scope, framing note, the old-bank topics it may quarry).
- Strand keep-targets per tier set the mix. For science these are physical / life / earth / method, with method rising 10 → 45 from T1 to T5.
- A topic id is a unit id; a unit lives in one tier only.
- **Cross-tier rule:** a higher tier goes a grade deeper and never re-asks a lower tier's fact. The lead writes who-owns-what rulings into `lead_notes.md` before each research brief. Each brief lists the lower-tier finals' keyed facts (grep `units/*/final.json`).
- **Lanes:**
  - named places → geography;
  - animal biology for its own sake → animal;
  - the kitchen → cooking;
  - arithmetic beyond easy-in-head → maths;
  - politics and court history → history (as setting only).
- **Stance** (moral_vision §3.10, the subject config `framing`) only at T4-T5, in units tagged for it, built LAST. Every stance brief carries the "present, never preach / attribute / steel-man / banned words / one answer defensible on the record" block.

**The per-unit pipeline** (`bankbuild/science_refresh/README.md`; one spec per step in `specs/`):
1. research+author;
2. mechanical gates (`gates.py`);
3. adversarial judge (grade fit, knowledge tells, clarity, overlaps, lanes);
4. web fact-check;
5. ONE revision with a self-check;
6. a fresh re-check of every changed question;
7. `finalize` (drops what still fails);
8. a teaching card per unit (§16, batched as card packets);
9. a cold reader;
10. `cards save`.

Each step leaves its file, so a wall costs only the step in flight.
- **The lead's scheduler:** `status.py` shows units by step and records launches and completions. At most 3 Opus agents at once. Fill free slots in priority order: reader > card > recheck > revise > judge > factcheck > research. Batch up to 3 units per agent, fewer at the tail. Late in the build the remaining research is the critical path; give it a slot rather than letting a single-unit revise wait for company.
- **The lead's exact fixes:** when the re-checker or the card writer gives an exact one-phrase fix, the lead applies it to `final.json` rather than letting the question drop. For a stem change, re-hash it and rename the hash in `revised`/`added`, `recheck.json`, the card packet and `teaches`, and log it in `lead_edits`. Fixes that need more than a phrase are allowed to drop.
- **A card the two-distractor rule blocks** from teaching a closed set (the planets) gets a named, reasoned exception in `bankbuild/cards/gate.py` (`MAY_NAME`). Never loosen the rule.
- **Measured:** about 0.7M tokens a unit with batching; 93-96% of drafted questions kept. Each tier writes about 10% over its 200, and the pick keeps the best 200.

**The whole-bank finish:**
1. The tone audit and the moral audit of the stance units.
2. The pick of 200 a tier against the strand targets (`pick.json` lists the drops with a reason).
3. `py -m bankbuild.science_refresh.build_bank --write`. It refuses while a unit is unfinished, archives the old bank once, and writes the questions and cards (`teaches` trimmed to the kept questions).
4. The sweep:
   - unit titles in `bankbuild/cards/topic_titles.json`;
   - the subject's entries in `data/question_twins.json`;
   - the old bank's lines in the singular-they allow list;
   - `UNTAUGHT_BASELINE`;
   - the anti-rote gate: T1-T2 of a grade-aligned bank are exempt (`GRADE_ALIGNED_LOW_TIERS` in `tools/quizgen/deterministic/anti_rote.py`, and moral_vision §6);
   - a structure test (`tests/test_science_grade_bank.py`: 200 a tier, one unit one tier, a map line of the unit's own grade, a card and a title for every topic, old saves safe).
5. Old saves need no migration:
   - the Lore Codex skips topics with no card;
   - run mastery re-checks against the bank as it is now.

### §17.1 The philosophy refresh (2026-12-06 to 12-09): what a thinker bank adds

Philosophy was rebuilt second, on the §17 machine (`bankbuild/philosophy_refresh/`, forked from science's), as **1,000 questions, 200 a tier, in 109 one-tier units**. It replaced the 2,613-question reasoning-move ladder bank, which is archived in `bankbuild/philosophy/_pre_refresh_backup/`. Brandon's goal (12-06): a kid who finishes it knows **who** the great philosophers were, **when and where** they lived, and can attribute classic lines and ideas to them **by name**. What it adds to §17:

- **Units are groups of thinkers**: a thinker and his circle, a school, a rivalry, an age and land, or a theme across thinkers. The map (`curriculum_map.json`) places each thinker at the grade where a US student first meets him.
- **Strands are per question**, not per unit: words (a line to its author), ideas (a concept to its thinker, or what he meant), lives (a life fact), how (how we know: texts, translations, misattributions). The targets per tier are in the config (`strand_targets_final`); words stays near 65 a tier, and how rises from 0 at T1 to 25 at T5.
- **Attribution is the point.** "Who wrote ...?" passes the anti-rote gate at every tier (`ATTRIBUTION_SUBJECTS` in `tools/quizgen/deterministic/anti_rote.py`), and T1-T2 are exempt from the gate as in science.
- **The quote rule.** Every quotation is real, located in its work, and given in a named translation (public-domain where possible). The fact-checker checks it against the source. A famous misattribution is taught as a misattribution.
- **Life facts must matter** (Brandon, 12-07). A place, a language or a habit is asked only when the stem ties it to what the thinker went on to do. Stems may be full sentences: identification is untimed.
- **Fallacies are explanations, not drills** (12-07). A unit tells what the move is, who named it and why it fools people: T3 how-bad-arguments-work, T4 who-named-the-fallacies, T5 fallacies-about-big-ideas.
- **Keys across units.** No two units key the same answer. A question may carry at most ONE wrong choice that another unit keys (a line or an idea; bare names do not count). `py -m bankbuild.philosophy_refresh.crosskeys` audits both rules. The lead writes who-keys-what rulings into `lead_notes.md` before each brief.
- **Stance units** (natural rights, Marx and the record, witnesses against tyranny, relativism and its answers): the lean is in the KEY, never in the shape of the choices; present, never preach. Every other unit is neutral. Open questions (free will, personal identity, God's existence, distributive justice) are never settled in the bank's own voice: "he argued".
- **The audits** ran as ONE combined tone-and-moral agent per tier, over a compact packet of the tier's units (stems, keys, wrong choices, contexts and cards in one file). The flags fell into three patterns:
  - a thinker's conclusion stated in the bank's own voice (fix: "he argued", "X held");
  - a polemical charge against a living group stated as fact (fix: "what he saw as");
  - a flattering omission where a unit reaches the record (Gandhi's early writings on black Africans; the Soviet clergy killed).
- **The pick** ran as one agent per tier (`pick_T<n>.json`; `specs/PICK.md`), keeping at least 6 questions a unit. The lead reviews each pick against the subject's goal. One swap kept the fallacy of composition, which no other unit taught. `build_bank` runs the card gate again on each card as it will ship (dropped questions out, `teaches` trimmed), and `--write` refuses while one fails.
- **Measured:** 1,053 questions passed finalize, and the pick kept 1,000. Every card passed a cold reader, who answered all its questions from the card alone.

### §17.2 The animal refresh (2026-12-10 to 12-12): what an animal bank adds

Animal was rebuilt third on the §17 machine (`bankbuild/animal_refresh/`, forked from philosophy's), as **1,000 questions, 200 a tier, in 123 one-tier units**. It replaced the 2,188-question two-shape ladder bank of 2026-07, which is archived in `bankbuild/animal/_pre_refresh_backup/`. Brandon's goal (12-11): a kid who finishes it knows the animal kingdom: the main groups and what makes each one, how bodies and senses work, how animals live, where and with whom, and the deep past, with the most wonderful animals known by name, and from T4 how we know. What it adds to §17:

- **The map** (`curriculum_map.json`) is the animal content of US grades 5 to 9: Core Knowledge, the Texas TEKS and NGSS, and a first-year biology course's animal-diversity chapters at 9th grade. T1 gathers what a student has met about animals by the end of 5th grade, because T1 is "basic facts every kid should know, almost by memory".
- **Units are one of two shapes**, the old bank's two ladder shapes cut to one tier: a GROUP unit (related animals: the big cats, the octopus and its kin; 22 units) or a THEME unit (one curriculum idea across animals: breathing, camouflage, migration; 101 units). Each unit names the `animals` it may key.
- **Strands are per question**: kinds (who's who), bodies, lives, worlds (habitats, food webs, partners and enemies), past (deep time and how we know). The targets are in the config (`strand_targets_final`); past rises from 20 at T1 to 45 at T5, and kinds falls from 50 to 25.
- **The lane with science is the one that bites.** Science's rebuilt bank teaches the life-science principles through many animals, so `overlap.py` puts science's questions on each unit's animals into every brief, and `lead_notes.md` lists the science facts no animal unit may key, even reworded. Before each research brief, the lead also scans geography, history, trivia, cooking and economics for keys on the unit's animals and appends them as a lead's note.
- **One fact about one animal belongs to ONE unit.** When two units share an animal, the lead writes who keys what into `lead_notes.md` before the second unit's brief, and each judge brief carries the overlaps to weigh.
- **Open-question units** are neutral, with every view attributed and no verdict keyed: what an animal knows or feels (testing-animal-minds), the volcanoes' share in the dinosaurs' end, and why the Ice Age giants died. A view keyed at a lower tier is never keyed again higher: T2 keys that a warming climate and human hunters are both argued, so the T5 unit keys only what each named team found or argued (Martin, Svenning, Holdaway, Steadman, Gill; Graham, Lord and Dalén, Willerslev).
- **The old bank's craft carries over** (config `voice_rule`): the animal is always the anchor, one coherent wonder per question, the Wonder Pattern, current taxonomy, no feeling stated as fact, myths told as myths, and no butcher-table frame.
- **Gates**: the animal content gates' strict 30% choice-length parity and wonder signal are warnings, their toddler-answer list a FLAG for the judge, and the length gates information only.
- **The lead's loop** (`_briefs/lead.py`, untracked) ran three Opus agents at a time: research one unit; judge, revise and recheck three units at a time; card batches of three (b901 to b942); cold readers two batches at a time.
- **The audits** ran as one tone-and-framing agent per tier over a compact packet (every unit's questions, contexts and card). Of 123 units, 2 were flagged medium, both on a card: an intention stated in the bank's own voice (the dodos "came running ... to help it", now credited to Evertsz), and a cause given as settled in an OPEN unit (the giant beaver "vanished" when the wetlands dried, now "some scientists think"). The lows were the same kinds: "hunting hurts too" (now overhunting and poaching), "a yucca moth pollinates on purpose", the firefly "femmes fatales", a second-person "cut it" in a symmetry lesson.
- **The pick** ran as one agent per tier (`pick_T<n>.json`). Each brief gave the drops per strand; T1 was 5 short in kinds, so its surplus came from the other strands. The pickers cut bare-number keys first (the Wonder Pattern), then near-repeats across tiers, then grade misfits. Tiers ran in order, or in parallel with each dropped overlap naming the other tier's hash, and the lead checked that no fact was dropped in both tiers.
- **Measured:** 1,150 questions drafted, 1,143 passed finalize (99%), and the pick kept 1,000. Every card passed a cold reader, who answered all its questions from the card alone.

### §17.3 The geography refresh (2026-12-16 to 12-23): what a place bank adds

Geography was rebuilt fourth on the §17 machine (`bankbuild/geography_refresh/`, forked from animal's), as **1,000 questions, 200 a tier, in 127 one-tier units** (36 region units, 91 theme units). It replaced the 2,826-question v2.5.0 story-ladder bank, which is archived in `bankbuild/geography/_pre_refresh_backup/`. What it adds to §17:

- **Brandon's rulings (2026-12-16, config `rulings_2026_12_16`)**: every question carries a HOOK (what the place is famous for, or what it is like), and a name is never asked bare; capitals are allowed with their hook, never as a bare "What is the capital of"; US geography follows the grades (5th: the regions and states, so about two in five T1 questions; 8th: the US in depth, so about 72% of T4; T2, T3 and T5 keep the world in front); maps and the compass are in, and **latitude and longitude numbers are out except 0 and 90** (the equator, the prime meridian, the poles). The grade ruling lifts the anti-rote gate for T1-T2, as for the other grade-aligned banks.
- **Names (Brandon, 12-16): the US government's (BGN) name first, the other in brackets**: the Gulf of America (Gulf of Mexico), Mount McKinley (Denali), Burma (Myanmar), Türkiye (Turkey), the Persian Gulf (Arabian Gulf), the Sea of Japan (East Sea), Chornobyl (Chernobyl), Taklimakan (Taklamakan). A conventional English name the BGN lists stands alone (Abu Simbel, Timbuktu). **A bracketed name never stands alone among plain choices**: it gives itself away, so the choice keeps the plain BGN form and the bracket moves to the context. `tests/test_geography_grade_bank.py` pins it.
- **Culture is flavor only (Brandon, 12-16)**: topics routed to other banks get no questions here, but a place's jazz or carpets may be taught in a context or card so a name means something.
- **Stance**: contested borders as plain geographic fact (Kashmir "administered in three parts, by India, Pakistan and China"; Taiwan named only in the T5 contested-places unit), climate descriptive with no alarm, colonialism and removals honest both ways in the active voice (the US government forced the removals; the Republic of Hawaii's leaders overthrew the queen), the Soviet and Maoist record as plain fact, faiths symmetric, industry and population left open.
- **The lane with science** is earth processes (science) against the named place a process shapes (geography); the lane with history is the event (history) against the land it happened on (geography).
- **Two lessons for the pick.** (1) **Run the shipped-card check in the pick brief**: a dropped question's stem stops excusing the names in its unit's card, so a card can newly name two of a KEPT question's wrong choices. Each pick brief told its agent to run `build_bank.shipped_card_errors` and choose other drops of the same strand until it printed `{}`; the T4 picker swapped two drops that way. (2) **A stem edited after carding must re-key its card**: `restem.py` re-keys card.json and the batch's cards and judge files, but two stems edited by other routes kept their old hash in the card's `teaches`, and the check found them only when the unit lost a question. Scan every unit's card keys against its final.json hashes before the pick.
- **The lead's loop** (`_briefs/lead.py`, untracked) ran three Opus agents at a time, as for animal; card batches b901 to b943. `_briefs/restem.py` made the lead's one-line fixes (a stem, a context, a hook, a choice, a card line) and re-keyed what a stem edit moves. The tier audits ran on the units already saved (`tier_packet.py --saved`), and one late audit covered the seven units carded last (`--only`).
- **The audits** flagged 9 of 127 units medium, all fixed: two lone bracketed names (Türkiye, Mount McKinley), one set of degree choices (180, 45 and 60 degrees south, against ruling 4), the BGN order in three units (Taklimakan first in two, Fès for Fez), the Pripyat context (who did what on 26 and 27 April 1986), Chornobyl's BGN name, and the Indus Waters Treaty told in the past tense. The lows were of the same kinds (the removals named in the Southwest; the Hawaiian kingdom's overthrow named).
- **Measured:** 1,165 questions drafted, 1,156 passed finalize (99%), and the pick kept 1,000. Every strand meets its target except T5 climate (34 of 35, so people keeps 46). Every card passed a cold reader, who answered all its questions from the card alone.

### §17.4 The history refresh (2026-12-24 to 12-25): what a history bank adds

History was rebuilt fifth on the §17 machine (`bankbuild/history_refresh/`, forked from geography's), as **1,000 questions, 200 a tier, in 128 one-tier units** (25 a tier, 28 at T5). It replaced the 4,546-question story-ladder bank of 759 topics, which is archived in `bankbuild/history/_pre_refresh_backup/`. What it adds to §17:

- **The curriculum map follows the courses, not strands.** T1 (5th): the names and stories every kid should know, America's from 1492 to September 11 with the first civilizations beside them. T2 (6th): the ancient world. T3 (7th): the fall of Rome to the Enlightenment. T4 (8th): the United States from the colonies to 1914. T5 (9th): the world from 1789 to 2016, with the United States after 1914 in it. So the US units hold 125, 0, 0, 200 and 51 of each tier's 200 questions. `tests/test_history_grade_bank.py` pins it.
- **A unit is a story or a theme**: one people, reign, war or movement, or one idea across many times (slavery, law, whom to believe). A question's strand is people, events, ideas, life or evidence, and evidence (how we know) rises with the grade.
- **Brandon's rulings (2026-12-24, config `rulings`, moral_vision §3.11 and §3.12)**:
  - 200 a tier for every reworked bank; math is the one possible exception. Do not propose other counts.
  - A plain date is keyed only for the few dates that every kid should know (config `anchor_dates`), each once. `gates.date_key`, the magpick gate and the bank's own test read the one list.
  - The story runs through 2016. The New Deal and the Obama presidency are documented critically, by the record: named people, votes, court rulings, inspectors' findings, their own words. No invented motive or order, no verdict word, and no line for the other side.
  - **Wherever economics comes into history, Austrian economics is the foundation**, taught as the explanation and by name (Mises, Hayek, Rothbard). A card carries no note on who disputes it.
- **Who did it is a judged axis.** The author, the judge and the tier audit all ask it: "many died in the desert" becomes "soldiers and gangs drove them into the desert to die". A softened or hidden record was 42 of the audits' 52 medium flags. A crime that another person accused somebody of, and that nobody proved, says so.
- **Three statuses for a hard question.** SETTLED: the record is stated as fact, with its count and whose count it is (Stalin's famines, the Holocaust, Mao, Pol Pot, slavery). STANCE: the key leans, by moral_vision. OPEN: both sides are quoted and no verdict is keyed (the atomic bombs, who was to blame for 1914, whether America should have fought in Vietnam or Iraq, Israel and the Palestinians, Roe). The framing note of each unit says which it is, before anyone writes a question.
- **The core first.** An author who starts from curiosities leaves out the Diaspora or the compass. So each unit first lists what a kid MUST know and asks it, and the judge checks for the missing one. The revisions added 77 questions, most of them for something in the unit's scope or on its map line that no question had asked.
- **The tier audit also reads the MAP.** It lists every fact of the grade's map that no context or card tells. A sentence in a related question's context mends it (the Paris Commune under the Ems telegram; the Soviet bomb under the Rosenbergs), sourced in the unit's facts.md. The pick brief then protects those questions by hash, since a dropped question takes its context with it.
- **Shared core facts (`twin`).** History meets every other bank. A bedrock fact another bank also asks may be asked from the deed's side, at most two a unit, when the lead allows it; the unit records the other question. In the pick a twin goes first.
- **Three lessons for the lead's tools.** (1) `restem.py card` edits JSON as text, so a quotation mark must go in escaped; the tool does it now and refuses to write a file that does not parse. (2) Settle spelling and quotation marks (tsar, Kyiv, double marks) BEFORE the picks: a stem edit moves its hash, and a pick file holds hashes. (3) A tier's audit and another tier's pick can run together; an audit's fixes and the same tier's pick cannot.
- **Read the finished tier for the names it never says.** After the last pick, a list of sixty great names run against the bank found that Karl Marx was named nowhere, not even on Lenin's card: each unit had left him to another. Run such a list before the picks.
- **Measured:** 1,249 questions drafted; the fact-check passed 830, doubted 235 and found an error in 184, and the judge sent 494 back; every one was mended or replaced, and 1,318 passed the re-check. The pick kept 1,000, every strand on target. Card batches b901 to b944; every card passed a cold reader. The tier audits put a medium flag on 31 of 128 units and only low ones on 26, none high; all are mended.
- **The scene check, added after it shipped (2026-12-27).** Every gate above had passed, and yet a blind reader who saw the stems alone found that 237 of the 600 questions of tiers 3 to 5 left out something that the reader needed, and that 134 more were thin. Nobody had asked for the whole scene: authors had been told to cut. All 371 were mended, and the last blind reading found all 600 clear. Tiers 1 and 2 followed the same week: 143 of 400 needed mending. **Run the scene check while a bank is being built, before the fact-check and the picks.** The tools serve every bank and live in `bankbuild/mending/` (`py -m bankbuild.mending.scene <subject> …`, `py -m bankbuild.mending.mend <subject> …`): `specs/SCENE.md` and `scene.py` (the reader sees the stem alone, then the choices, then the answers), `specs/MEND.md`, `specs/CHECK_MEND.md` and `mend.py` (gates, small rewordings, re-reading and re-checking of whatever changed, the cards of mended units tested again, `ship`), `gate.py` (fails a question that nobody has read as it stands), `page.py` (before and now, for Brandon). A bank's own `specs/MENDING_NOTES.md` says what is special to it. The usual mend: tell the odd fact outright and ask why it happened or what it shows. Brandon's rule behind it: give the whole scene, and never trim a stem for its word count.

### §17.5 The economics refresh (2026-12-25 to 12-31): what an economics bank adds

Economics was rebuilt sixth on the §17 machine (`bankbuild/economics_refresh/`, forked from history's), as **1,000 questions, 200 a tier, in 127 one-tier units** (25, 25, 25, 26 and 26). It replaced the 2,294-question ladder bank of 345 topics, which is archived in `bankbuild/economics/_pre_refresh_backup/`. What it adds to §17:

- **The whole scene, from the first draft.** Brandon sent the first pilot back (2026-12-25): "questions like this are POOR, because they don't give all the necessary context." So every stem says who, what he is doing and why, whether it is allowed, how the thing works and what stayed the same, and it closes the other explanations that a sensible reader would think of. When an answer only makes the reader ask "but why?", that reason is the key. This outranks the fear of a tell, and it outranks length. A blind reader sees the stem alone (`specs/SCENE.md`, `scene.py`), before the judge and again after the revision, and `gates.py` fails a final question that he has not read as it stands.
- **Units are ideas, stories, tools or thinkers**, in six strands: choices, markets, money, government, ownmoney, economists. The lower grades lean to choosing, trading and one's own money, and T5 to the economists and to money. `strand_targets_final` in the config holds the shares and `tests/test_economics_grade_bank.py` pins them.
- **A financial tool is taught three ways** (Brandon, 2026-12-25): what it is, how it is used well, and how it is abused. Each question of a tool unit carries its `side`, a unit has at least two of each, and the pick may not empty one. The danger is shown by what it does and never preached; no advice is given on what to buy.
- **Cause and effect are stated as fact, by the Austrian account.** "By his account" and "if he was right" turn an effect into one man's opinion: the T5 audit found about twenty. The economist is still named for what he saw. A rival (Marx, Keynes, Modern Monetary Theory) is given his own claim, in his own words, and then answered; the audit caught one answered as if he had not said it.
- **The next two faults are common sense and two right answers.** The judge answers every question blind first, as a bright 12-year-old who was never taught economics. If he needs no economics to get it, the question teaches none.
- **American spelling is not enough: look for British idiom.** The spelling tool finds "colour" and misses "mend the roof", "put money by", "a steel works", "in the year to June", "sold it on", "got wrong", "goes in tax" and "dear" for costly. Read a finished tier for them before its pick. The tool also changed a word inside a quotation of Adam Smith; a quotation of an old book keeps its own words.
- **Search the picked bank for the words it never says.** After the last pick, a list of core terms run against the bank found that "deflation", "gold standard", "fiat money" and "cryptocurrency" were taught and never named. One sentence each in the context of a kept question mended it, and the bank's test now holds the list.
- **Re-key a card whenever a stem changes.** One stem edited late left its card on the old hash, and the unit gate does not see that; `build_bank.shipped_card_errors` does. Run it before the picks as well as in them.
- **Measured:** 1,270 questions drafted; the fact-check passed 875, doubted 175 and found an error in 220, and the judge sent 703 back; every one was mended or replaced, and 1,269 were finished. The tier audits put a medium flag on 50 of 127 units and only low ones on 28, none high; all 228 flags are mended. The pick kept 1,000, every strand on target. Every card passed a cold reader, who answered all its questions from the card alone.

### §17.6 The theology refresh (2026-12-31 to 2027-01-01): what a story bank adds

Theology was rebuilt seventh on the §17 machine (`bankbuild/theology_refresh/`, forked from economics's), as **1,000 questions, 200 a tier, in 125 one-tier units** (25 a tier). It replaced the 2,488-question ladder bank of 345 topics, which had 315 questions on Irish myth and none on Adam and Eve; that bank is archived in `bankbuild/theology/_pre_refresh_backup/`. What it adds to §17:

- **Count the stories first.** No school teaches these stories as one subject, so there is no curriculum to map. Brandon (2026-12-31): "we need ALL the great Bible stories ... Once we have determined how many stories we needed from the bible, then we add greek, norse, irish/gael, and arthurian/robin hood. So somewhere between 33 and 50% bible." `story_plan.py` lists every story by lesson and counts them (159 Bible stories in 44 lessons, and 8 lessons on what they mean), and the shares follow from the count: Bible 41.6%. That list is the grade map: how well known a story is sets its first grade, and then how hard it is to understand.
- **The retelling test** ("not the minute details"). A man who loves the story tells it at a campfire. If he could leave a fact out, or get it wrong, and nobody would say that he had told it badly, that fact is never the key. The writer writes down, for each question, the sentence of a two-minute telling that it asks about.
- **One plane.** Every tradition is told in the same voice. `gates.py` (`plain_voice`) fails words that speak from inside one faith ("the Savior", "fulfilled") and words that sneer at one. What people believe is said as what they believe.
- **The tell to fear is story sense.** The hero wins, the humble son is right, the vain queen falls. The judge answers every question blind first, as a bright 12-year-old who has never heard the stories, and says how he guessed.
- **A wrong choice may be right in another telling.** Medea kills her children in Euripides and the people of Corinth kill them elsewhere. So the stem names the telling it follows, and the fact-checker reads the old text itself (Gutenberg, Perseus, Theoi, the World English Bible), not a summary of it.
- **Outlines are written from memory and are often wrong.** Where the text says otherwise the text wins, and the writer records the difference in `facts.md`.
- **One moment, one lesson.** The same scene wants to come back in many lessons (the hammer's short handle, the binding of the wolf). `lead_notes.md` names the lesson that asks it, and a higher grade that returns to it asks what it means.
- **A reading covers only the words that were read.** `mend.py` used to carry a blind reading over a small mend. At the finish 53 picked questions stood on a reading of older words, and 12 more were still marked thin. All were mended or read again, and `mend.py` now throws the reading away whenever the stem or a choice changes. Before the picks are final, list every kept question whose reading is not `clear`.
- **Search the picked bank for the words it never says** (§17.5). "Messiah", "Resurrection", "prodigal", "selkie", "Armageddon", "Magi" and "Mjolnir" were all told and never named. One clause each in a context mended it.
- **British idiom again.** The audits found it in every tier ("leave" for permission, "mean" for stingy, "took seven years over it", "made it up").
- **Measured:** 1,251 questions drafted; the fact-check passed 709, doubted 317 and found an error in 225, and the judge sent 984 back; every one was mended or replaced, and 1,252 were finished. The tier audits put a medium flag on 5 of 125 units and only low ones on 34, none high; all 77 flags are mended. The pick kept 1,000, every strand on target. Every card passed a cold reader, who answered all its questions from the card alone.

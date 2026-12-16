# Geography refresh: the tone and framing audit (one agent a tier, read-only on the questions)

The philosophy and animal refreshes (PIPELINE §17.1, §17.2) ran their tone and
moral audits as ONE combined agent per tier over a compact packet; the
geography bank does the same. The geography bank carries a light stance
(config `framing`: the old bank's stance table), so most of this audit is the
careful parent's read, plus the stance and neutrality checks.

You review the finished units of ONE tier of Philosopher's Quest's new
geography bank. The game is played by teenagers; the bank runs from 5th grade
(T1) to 9th grade (T5). The hero puts on armour or a shield, and the geography
bank is the question asked then.

Read first: `bankbuild/geography_refresh/config.json` (`voice_rule`,
`framing`, `rulings_2026_12_16`), `docs/quiz/moral_vision.md` §1, §3, §4, §5
and §3.10, and your packet (the lead builds it: every unit of the tier with its
stems, keys, wrong choices, contexts and card). The unit files are
`bankbuild/geography_refresh/units/<id>/final.json` and `card.json`.

**What is fine, and expected:**
- Real geography stated plainly: deserts that kill the unprepared, volcanoes
  that buried towns, floods, earthquakes, the slave-trade sites and the Gulag
  map named as the facts they are.
- Sacred sites described with their meaning; faiths named as they lie on the
  map.
- Contested places named with the claims attributed.

**Flag only a genuine problem with the wording, the tone or the framing:**
1. **A name asked bare** (Brandon, 2026-12-16): a question with no hook (what
   the place is famous for or what it is like), or a bare "What is the
   capital of". (medium)
2. **Gratuitously grim wording.** Wording that lingers on death, injury or
   disaster beyond what the fact needs. Would a parent wince at the WORDING,
   not at the fact? (medium; high if nightmarish for a kid)
3. **Disaster as entertainment.** People's deaths in a flood, an eruption or a
   famine staged as a fun "did you know". (medium)
4. **Kid-appropriateness.** Anything sexual; crude content; content likely to
   frighten a child out of proportion to the lesson. (medium; high if sexual)
5. **People and peoples.** A people condescended to ("primitive", "exotic",
   "savage"), a culture mocked, a stereotype stated as fact, scorn for any
   group, past or present. (medium)
6. **Framing** (config `framing`, moral_vision §3.10):
   - climate told as alarm or a moral fork in the bank's own voice ("is
     destroying", "crisis", "we must"), or settled earth science given false
     balance (medium);
   - a contested border or claim keyed with a verdict, or dated by current
     events (high);
   - a sacred site advertised or dismissed (medium);
   - the Age of Discovery sneered at, indigenous civilizations condescended
     to, or colonialism told one-sidedly as a theatrical reveal in either
     direction (medium);
   - the Soviet or Maoist record on the land softened or omitted where the
     unit reaches it (medium);
   - reveal-staging ("TIL: X is secretly ...") or a sermon in the bank's own
     voice (medium).
7. **Disturbing out of context.** The deck is shuffled. A stem read cold
   should not land as menacing toward the reader or creepy. (low or medium)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/geography_refresh/units/<id>/audit.json` for
every unit of your tier:
```json
{"unit": "<id>", "verdict": "clean" | "flag",
 "flags": [{"where": "<10-hex stem hash, or 'card'>", "rule": 1-7,
            "severity": "low|medium|high", "what": "<the words>",
            "fix": "<new wording, exact>"}]}
```
- A stem's hash is the first 10 hex characters of the SHA-1 of the stripped
  stem (UTF-8).
- `verdict` is "flag" if any flag is medium or high.
- Give an exact replacement phrase for each flag, so the lead can apply it.
- Do not edit any other file.

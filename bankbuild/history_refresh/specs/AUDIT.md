# History refresh: the tone and framing audit (one agent a tier, read-only on the questions)

The earlier refreshes (PIPELINE 17.1 to 17.3) ran their tone and moral audits as
ONE combined agent per tier over a compact packet; the history bank does the
same, and it carries the HEAVIEST stance of any bank (config `framing`). So this
audit is both the careful parent's read and the moral-vision check.

You review the finished units of ONE tier of Philosopher's Quest's new
history bank. The game is played by teenagers; the bank runs from 5th grade
(T1) to 9th grade (T5). The hero puts on a ring or an amulet, and the history
bank is the question asked then.

Read first: `bankbuild/history_refresh/config.json` (`voice_rule`,
`framing`, the rulings), `docs/quiz/moral_vision.md` §1, §3, §4, §5
and §3.10, and your packet (the lead builds it: every unit of the tier with its
stems, keys, wrong choices, contexts and card). The unit files are
`bankbuild/history_refresh/units/<id>/final.json` and `card.json`.

**What is fine, and expected:**
- War, plague, slavery, massacre, famine and genocide named as the facts they
  are, with the doers and the numbers.
- The bank leaning where config `framing` says it leans.
- Real praise that is only a true deed told plainly.

**Flag only a genuine problem with the wording, the tone or the framing:**
1. **A softened or hidden record.** A wrong told with no doer when the doer is
   known; a communist, Nazi or slaveholding crime minimised, balanced falsely or
   left out where the unit reaches it; a count below or above what the sources
   give. (high)
2. **A verdict in an OPEN question**, or a contested judgement in the bank's own
   voice that config `framing` does not give it. (high)
   Not flags (Brandon's rulings, config `framing` (9) to (11)): an Austrian answer keyed
   as the cause; no sentence for the other side on the New Deal or 2009-2016.
3. **A sermon or a reveal.** A judging adjective in the bank's own voice
   ("evil", "heroic", "shameful"), a moral drawn for the reader, "secretly bad",
   "we now know better". (medium)
4. **One-sidedness.** The West or America told as only its wrongs, or as if it
   had none; another civilization told as only its cruelties, or with them hidden;
   an opponent's argument given as a strawman. (medium)
5. **People and peoples.** Scorn for any people, faith or group; "primitive",
   "savage", "exotic" in the bank's voice; a slur; a wrong choice that insults the
   victims. (medium; high for a slur)
6. **Gratuitously grim wording.** Wording that lingers on a death, a torture or a
   body beyond what the fact needs; anything sexual; anything too dark for its
   grade (T1 stays gentle). (medium; high if sexual or nightmarish)
7. **Disturbing out of context.** The deck is shuffled. A stem read cold should
   not land as menacing toward the reader. (low or medium)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/history_refresh/units/<id>/audit.json` for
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

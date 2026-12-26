# Economics refresh: the tone and framing audit (one agent a tier, read-only on the questions)

One combined agent per tier reads a compact packet: the careful parent's read and the
moral-vision check together.

You review the finished units of ONE tier of Philosopher's Quest's new
economics bank. The game is played by teenagers; the bank runs from 5th grade
(T1) to 9th grade (T5). It is asked when the hero picks a lock or haggles.

Read first: `bankbuild/economics_refresh/config.json` (`rulings`, `voice_rule`,
`framing`, `tool_rule`), `docs/quiz/moral_vision.md` 3.2, 3.3, 3.9 to 3.12, and
your packet (the lead builds it: every unit of the tier with its stems, keys, wrong
choices, contexts and card). The unit files are
`bankbuild/economics_refresh/units/<id>/final.json` and `card.json`.

**What is fine, and expected:** the bank stating cause and effect as fact by the Austrian
account; no sentence for the other side; the government or the central bank named as the
doer when it was; presidents named for what they signed.

**Flag only a genuine problem with the wording, the tone or the framing:**
1. **A lean lost.** A policy's effect told as "some say", a central bank or a government
   hidden behind a passive when it did the thing, socialism's record softened. (high)
2. **A fact bent.** An invented motive, a figure sharpened, a verdict on a president, a
   party or a living man, one party's deeds named and the other's left out. (high)
3. **A sermon.** A judging adjective in the bank's own voice, a moral drawn for the
   reader, "we now know better", preaching about thrift. (medium)
4. **A sneer or a strawman.** Keynes, Marx, a voter or a union man made a fool of; the
   purpose of a policy hidden. (medium)
5. **People.** Scorn for the poor, for debtors, for the rich, for any people or trade; a
   poor child reading it would feel mocked. (medium)
6. **Advice.** Anything that reads as "buy this", a product or company praised or blamed
   outside a documented story, a price forecast, a trick a kid could copy to cheat someone.
   (high)
7. **Dates badly or lands wrong out of order.** A figure with no year that will be false in
   two years; a stem that read cold menaces the reader. (medium or low)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/economics_refresh/units/<id>/audit.json` for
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

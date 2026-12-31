# Theology refresh: the tone and framing audit (one agent a tier, read-only on the questions)

One combined agent per tier reads a compact packet: the careful parent's read and the
moral-vision check together.

You review the finished units of ONE tier of Philosopher's Quest's new
theology bank. The game is played by teenagers; the bank runs from 5th grade
(T1) to 9th grade (T5). It is asked when the hero prays.

Read first: `bankbuild/theology_refresh/config.json` (`rulings`, `detail_rule`, `voice_rule`,
`framing`), `docs/quiz/moral_vision.md` 3.4 and its rules on religion, and your packet (the lead
builds it: every unit of the tier with its stems, keys, wrong choices, contexts and card). The unit files are
`bankbuild/theology_refresh/units/<id>/final.json` and `card.json`.

**What is fine, and expected:** stories told with full seriousness and no word on whether they happened; God,
gods, angels and giants acting as the tale says; dark things told plainly; what a faith teaches told as what it
teaches; the Bible holding the largest share.

**Flag only a genuine problem with the wording, the tone or the framing:**
1. **Off the plane.** One tradition told as fact and another as fancy; "the Lord", "the Savior", a prophecy
   "fulfilled"; a sneer at believers, at the Greeks or at the Norse. (high)
2. **A people blamed.** "The Jews" as a people made guilty of the death of Jesus; any people or faith painted as
   wicked. (high)
3. **A sermon.** A moral drawn for the reader in the bank's own voice, a judging adjective. (medium)
4. **A reading given as the only one** where Jews and Christians, or readers of a play, differ. (medium)
5. **Too dark.** Gore, or a bodily or sexual detail that a careful parent of a 12-year-old would not read
   aloud; or a dark thing so hidden that the story makes no sense. (medium or high)
6. **A minute detail** as the key. (high)
7. **Lands wrong out of order.** A stem that read cold menaces the reader or mocks what he holds holy.
   (medium or low)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/theology_refresh/units/<id>/audit.json` for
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

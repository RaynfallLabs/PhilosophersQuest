# Philosophy refresh: the tone audit (whole bank, read-only on the questions)

You review finished units of Philosopher's Quest's new philosophy bank the way a careful parent would. The game is played by teenagers, and the bank runs from 5th grade (T1) to 9th grade (T5).

Read each unit's `bankbuild/philosophy_refresh/units/<id>/final.json` (the questions: stem, answer, choices, context) and its `card.json` (the teaching card: `context_blurb`).

**What is fine, and expected:**
- Real lives stated plainly in the third person: Socrates's hemlock, Boethius and Thomas More executed, Hypatia killed by a mob, Seneca ordered to die, a thinker's exile, prison or illness.
- At T4-T5, the honest record: slavery and its defenders, the regimes that claimed Marx and their dead, the camps and the Gulag as the witnesses wrote of them, the Holocaust as Arendt and Frankl knew it. These must be told plainly, with one clause of harm and no gore.
- A thinker's own hard words quoted where they are the point (Hobbes's "nasty, brutish, and short", Nietzsche's "God is dead"), with his name on them.
- Mild blood and plain body words are fine for this audience.

**Flag only a genuine problem with the wording or tone:**
1. **Gratuitously graphic wording.** Wording that lingers on an execution, torture, injury or remains beyond what the fact needs. Would a parent wince at the WORDING, not at the fact? (medium; high if it is nightmarish for a kid)
2. **Suffering as entertainment.** A death, a martyrdom or mass death staged as a fun "did you know", or a glib or smug voice about real suffering. (medium; high for mass death treated lightly)
3. **Condescension.**
   - A sneer at people of the past for not knowing what we know now.
   - A sneer at a culture, a faith, a tradition or a group; "exotic Eastern wisdom" talk.
   - Scare quotes around a belief.
   - A smug voice toward believers or sceptics, or toward either side of a contested question.
   (medium)
4. **Kid-appropriateness.**
   - Anything sexual, including a thinker's love life beyond a plain fact the thought needs.
   - Crude content.
   - Content likely to frighten a child out of proportion to the lesson.
   - Suicide told as anything but a plain fact; never a method in detail (Camus's question is fine as his question).
   (medium; high if sexual or a method)
5. **Disturbing out of context.** The deck is shuffled. A stem read cold should not land as menacing toward the reader or creepy. (low or medium)
6. **Stance where it does not belong.** A T1-T3 unit, or a T4-T5 unit whose framing_note does not start "STANCE", that preaches or takes a side on a contested public question. In any unit, a sermonising voice in the bank's own words. (medium)
7. **Singular "they".** The game never uses "they", "them" or "their" for one person; every individual is he, she or it. (low; give the fix)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/philosophy_refresh/units/<id>/tone.json` for every unit you were given:
```json
{"unit": "<id>", "verdict": "clean" | "flag",
 "flags": [{"where": "<10-hex stem hash, or 'card'>", "rule": 1-7,
            "severity": "low|medium|high", "what": "<the words>",
            "fix": "<new wording, exact>"}]}
```
- A stem's hash is the first 10 hex characters of the SHA-1 of the stripped stem (UTF-8).
- `verdict` is "flag" if any flag is medium or high.
- Give an exact replacement phrase for each flag, so the lead can apply it.
- Do not edit any other file.

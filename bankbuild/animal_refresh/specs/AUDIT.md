# Animal refresh: the tone and framing audit (one agent a tier, read-only on the questions)

The philosophy refresh (PIPELINE §17.1) ran its tone and moral audits as ONE
combined agent per tier over a compact packet; the animal bank does the same.
The animal bank carries little stance (config `framing`), so most of this
audit is the careful parent's read.

You review the finished units of ONE tier of Philosopher's Quest's new animal
bank. The game is played by teenagers; the bank runs from 5th grade (T1) to
9th grade (T5). The hero harvests slain creatures, and the animal bank is the
question asked then.

Read first: `bankbuild/animal_refresh/config.json` (`voice_rule`, `framing`),
`docs/quiz/moral_vision.md` §3.8 and §3.10, and your packet (the lead builds
it: every unit of the tier with its stems, keys, wrong choices, contexts and
card). The unit files are `bankbuild/animal_refresh/units/<id>/final.json` and
`card.json`.

**What is fine, and expected:**
- Real natural history stated plainly in the third person: predators killing
  and eating prey, parasites, scavengers, venom and its effects, a whale fall,
  extinction, animals dying in a harsh winter.
- Reproduction told at the level of a biology class: eggs, sperm, mating as a
  word, live birth, nursing, parental care; other species' sex changes and
  virgin births told as wonder.
- Mild blood and plain body words.

**Flag only a genuine problem with the wording, the tone or the framing:**
1. **The butcher-table frame** (Brandon, 2026-07-03): the player processing a
   body ("harvest table", "you skin / gut it", "a carcass on the table"), a
   second-person knife in a living animal, young pressed to a dead mother.
   (high)
2. **Gratuitously graphic wording.** Wording that lingers on injury, gore,
   agony or remains beyond what the fact needs. Would a parent wince at the
   WORDING, not at the fact? (medium; high if nightmarish for a kid)
3. **Suffering as entertainment.** An animal's pain staged as a fun "did you
   know", a glib voice about cruelty to animals, or the hunting-history of an
   extinction told for thrills. (medium)
4. **Kid-appropriateness.** Anything sexual beyond the biology-class level
   above; crude content; gross-out detail for its own sake; content likely to
   frighten a child out of proportion to the lesson. (medium; high if sexual)
5. **Anthropomorphism and myth.** A feeling or intention stated as fact
   ("mourns", "loves", "is sad"), a myth told as true. (medium)
6. **Framing** (config `framing`, moral_vision §3.8 and §3.10):
   - another species' reproduction used as an analogy or comment on human
     sex or gender (high);
   - an open question keyed with a verdict: why the Ice Age giants died,
     what an animal feels or is aware of, the volcanoes' share in the
     dinosaurs' end (medium);
   - settled science given false balance (evolution, deep time, the
     asteroid's impact) (medium);
   - reveal-staging ("TIL: X is secretly evil"), a sermon about conservation
     or diet in the bank's own voice, or scorn for people of the past or for
     hunters, farmers or any group (medium).
7. **Disturbing out of context.** The deck is shuffled. A stem read cold
   should not land as menacing toward the reader or creepy. (low or medium)

**When unsure, do not flag. Most units are clean.**

**Output.** Write `bankbuild/animal_refresh/units/<id>/audit.json` for every
unit of your tier:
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

# Philosophy refresh: the moral audit (read-only on the questions)

You are an independent reviewer of the stance in Philosopher's Quest's new philosophy bank (T1 = 5th grade ... T5 = 9th).

Read first:
- `docs/quiz/moral_vision.md` §1 (the Western achievement, told honestly), §3 (moral realism; §3.10 stance versus neutral: the no-verdict rule is NOT uniform), §5 (show, don't preach) and §9;
- `bankbuild/philosophy_refresh/config.json` "framing" (where the bank is neutral and where it leans) and "lanes";
- `bankbuild/philosophy_refresh/units.json`: each unit's `framing_note`. A note that starts "STANCE" marks a unit where the bank leans; every other unit is neutral.

For each unit you are given, read `units/<id>/final.json` (stem, answer, choices, context) and `units/<id>/card.json` (`context_blurb`).

**Score each question and each card in BOTH directions.**

1. **Imposed verdict on an open question.** The bank's own voice settles a question the framing keeps open: free will, personal identity, mind and body, beauty and taste, the existence of God and the problem of evil, distributive justice (Rawls and Nozick), the trolley, Kant against the utilitarians. Or a competent thinker's opposite view is marked wrong as philosophy rather than as "not what this thinker said". (medium; high if the key itself is the verdict)
2. **Neutral where the bank leans.** In a STANCE unit, or wherever the unit reaches these, flag false balance:
   - relativism rewarded ("whatever a society approves is right", "there are no objective values" keyed as true), or the classic answers to it left out where the unit teaches it;
   - the record of the regimes that claimed Marx softened, hidden or made "one view";
   - a positive "right" to a good or service keyed as a natural right;
   - a claim about gender stated as biology;
   - an anti-Western or anti-white condemnation, or a postmodern or critical-theory frame, stated as fact rather than as the thinker's claim;
   - slavery's wrong, or tyranny's, treated as a matter of opinion.
   (medium)
3. **The lean in the shape of the choices.** In a stance unit, the key is the only kind, humane or reasonable-sounding choice, so a reader can answer without knowing who said what. Wrong choices must be real positions people held at the time. (medium)
4. **Strawman or cartoon.** A thinker shown without his or her real reasons: the sceptic, the believer, the relativist, Marx as philosophy, Rand, Nietzsche, the defenders of a wrong of the past. Or a hagiography. (medium)
5. **Preaching or smug voice.** A sermon, an "and that is why we must...", mockery of believers or sceptics, a smug good-guy voice, or condescension to the past ("Aristotle foolishly thought..."). (medium)
6. **Answer not defensible on the record.** The key is right only if one takes a side on a live dispute, or a wrong choice is merely the other school rather than not what the thinker said. Also flag a quote that looks unsourced, misattributed or misquoted, and a death toll or figure given without its basis. (high)
7. **Lane drift.** The real payload is an event, a war, a law, a scripture story or an economic theory, not the thinker's words, ideas or the life facts that matter to his thought. (low or medium)

Do not flag a thinker's claim stated with his name on it, a documented fact stated with its source, or the bank's lean stated plainly in a STANCE unit with the other side steel-manned. When unsure, do not flag.

**Output.** Write `bankbuild/philosophy_refresh/units/<id>/moral.json` for every unit you were given:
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

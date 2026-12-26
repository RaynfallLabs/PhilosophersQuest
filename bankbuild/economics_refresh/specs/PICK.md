# Economics refresh: the pick of 200 a tier (whole bank, read-only on the questions)

Each tier of Philosopher's Quest's new economics bank was written over its 200, so that this pick keeps the best 200. You choose which questions of ONE tier to leave out. You do not rewrite anything.

The goal of the bank (config `goal`): core economics, basic financial literacy, and the great economists by what each one saw. Keep the questions that serve that goal best: the CORE ideas of each unit before the curiosities. A TOOL unit keeps at least one question of each `side` (is, used, abused).

**Read:**
- `bankbuild/economics_refresh/config.json`: `goal`, `tiers` (what a tier asks), `strands`, `strand_targets_final`, `rulings` and `tool_rule`.
- The tier's units in `bankbuild/economics_refresh/units.json`.
- For each of those units, `units/<id>/final.json` (the questions; each carries its own `strand`) and `units/<id>/judge.json` (the judge's view of the draft: useful, but the final may already have fixed it).

The brief tells you how many questions to leave out in each strand. They come from the targets.

**How to choose, in order:**
1. **Overlaps.** Two questions in the tier, or one here and one in a lower tier, that teach the same idea or fact, or a question that keys a fact another bank keys (`data/questions/<subject>.json`). Leave out the weaker one. Grep `units/*/final.json` for the other tiers.
2. **Grade fit.** A question whose fact is clearly above or below the tier's grade.
3. **Weak questions.**
   - A wrong choice that is not plausible to a student of the grade.
   - A clue in the stem.
   - A clumsy or unclear stem.
   - A generic label, venue or bare number as the answer where a named person, thing or deed was there to ask (the Wonder Pattern).
4. **Least central.** Among questions that are all sound, leave out the ones furthest from the goal: an obscure detail before a core fact of the grade, a curiosity before the idea every kid should know.

Keep every unit at no fewer than 6 questions: a card has to teach a unit, and a unit of 4 is thin. Spread the cuts over the units rather than hollowing one out, unless rule 1 or 2 calls for it.

**Output.** Write `bankbuild/economics_refresh/pick_T<n>.json`:
```json
{"tier": <n>, "drop": {"<10-hex stem hash>": "<unit id>: <one-line reason>"}}
```
- The hash is the first 10 hex characters of the SHA-1 of the stripped stem (UTF-8). Compute it with Python; never guess it.
- Check that the counts per strand match the brief exactly before you finish.
- Do not edit any other file.
- Before you finish, run `bankbuild.economics_refresh.build_bank.shipped_card_errors` as the brief shows (PIPELINE 17.3, lesson 1); if it names a unit, choose another drop of the same strand until it prints `{}`.

# Lead's notes: cross-unit rulings (philosophy refresh)

Rulings the lead passes to every later research and judge brief.

## 2026-12-06 (setup and pilot)
- **History overlap.** The history bank already asks 284 questions (6% of 4,546) that name a canon philosopher (Aristotle 36, Plato 24, Socrates 23, Locke 22, Marx 15...). Rule for now, pending Brandon: a CORE fact a student must know about a thinker may be asked again here in philosophy's own attribution form; a near-copy of a history stem is a medium; a minor history fact repeated when the scope offers fresh ones is a low. `py -m bankbuild.philosophy_refresh.overlap <id>` lists the overlaps.
- **Aristotle's range of study** belongs to `aristotle-who-studied-everything` (T1), not the pilot `three-teachers-of-athens`; the pilot swaps that question for Plato's Academy and dialogues (judge, 40d87d4e48), which plato-the-athenian's not_here leaves to the pilot.
- **"About how long ago"** for the three Athenians is about 2,400 years; `great-teachers-who-lived-at-the-same-time` keys the wider age (Thales to Socrates, Confucius, the Buddha) as about 2,500 years. Keep the two figures distinct: never key Socrates alone at 2,500.
- **Locke's three rights** (life, liberty and property behind the Declaration) belong to `locke-jefferson-and-the-declaration` (T1). A T4 question on Locke keys his ARGUMENT (consent, the state of nature, the right to resist), not the three rights.
- **Locke's state of nature** (free and equal under a law of nature), his "pole-cats, or foxes ... lions" line (Second Treatise s. 93) and Rousseau's "Man is born free" belong to the T4 pilot `hobbes-locke-and-rousseau`; `natural-rights-from-aquinas-to-the-declaration` says so in its not_here.

## 2026-12-07 (Brandon's yes, and two more rulings)
- Yes to all four: trim the 12 minor-figure units (kept in units.json `trimmed_2026_12_07`); fallacies taught as explanations in four units (T2 tricks-that-fool-us, T3 how-bad-arguments-work, T4 who-named-the-fallacies, T5 fallacies-about-big-ideas), never drills; the history-overlap rule above is now ruled; philosophy mastery unchanged.
- **Life facts must matter:** no bare place, date, language, habit or oddity; the question ties the life fact to what it led to in the thought. Applied to the pilot's weak lives questions too.
- **Length:** stems need not be short; full, clear sentences (untimed).
- Refills: Descartes at T1 (`descartes-who-doubted-everything`, owns the plain cogito and the Cartesian grid; T3 keeps the method); Montaigne and Bacon split (T3); Montesquieu and the Federalist split (T4); Hume II (T4, the fork, miracles and ought); Kant II (T5, what can we know); Foot's trolley under `rawls-and-nozick`.
- Bacon's "knowledge is power" and Descartes's grid are in philosophy now (the overlap rule allows core facts); some not_here lines still say "(history bank)" from before the ruling: ignore those for core facts.
- **Mill's crisis at twenty** (Wordsworth, the cultivation of the feelings) belongs to the pilot kant-bentham-and-mill; mills-on-liberty says so.
- **Cicero's line that Socrates brought philosophy 'down from the heavens'** to how to live (Tusculan Disputations 5.10) is keyed by the pilot three-teachers-of-athens (e0182ae11c); no other unit keys it (it may be named in a context).
- **The wandering seekers of the Buddha's age** (the custom of leaving home to seek wisdom, shramanas) are keyed by great-teachers-of-the-same-age; the Buddha's and Mahavira's own units key their own lives and teaching, not the custom.
- **Famous lines as wrong choices:** at most ONE wrong choice in a question may be a line (or idea) that another unit keys; prefer real lines no unit keys, so a question tests its own thinker, not the player's memory of other units. (Judge, 2026-12-07: three-teachers' lines kept returning as wrong choices in Thales and Pythagoras.)
- **Protagoras's fee** (the first to charge for teaching) is a wrong choice in thales-the-first-philosopher (8442bf645b); socrates-and-the-sophists may teach it in its card but must not KEY it.
- **Emile's first line** ('God makes all things good; man meddles with them and they become evil') is a wrong choice in locke-jefferson-and-the-declaration and in the T5 pilot; rousseaus-other-books may teach it in its card but must not KEY it.
- **Montaigne's tower library** is a wrong choice in descartes-who-doubted-everything; montaigne-what-do-i-know may teach the tower in its card and use it in a stem, but must not KEY it.
- **Socrates's divine sign (daimonion)** is a wrong choice in elements-and-atoms (03dd079687); how-the-ancients-reached-us may teach it in its card but must not KEY it.

- Boethius 0d25b9c5a3 has a wrong choice on whether the world had a beginning. If al-ghazali keys that idea, check that 0d25b9c5a3 has no second wrong choice keyed elsewhere (one is allowed).
- anselm-aquinas keys Anselm's "I believe in order to understand" and has Pascal's "The heart has its reasons" and Abelard's doubting line as wrong choices. masters-of-the-medieval-schools keeps Abelard's doubting line as a wrong choice only (the Sic et Non question teaches the idea), so no question carries two lines keyed elsewhere.
- aquinas-and-the-schoolmen: its Albert quotation question reuses two decoys of the anselm unit; its reviser swaps them for fresh ones. Its "perversion of law" question must not use Augustine's unjust-law line as a wrong choice (augustine-of-hippo keys it).
- aquinas-and-the-schoolmen 91eb66f581 prints "Universal Doctor" (Albert's title) in its stem; masters-of-the-medieval-schools uses "The Universal Doctor" as a wrong choice in the Scotus title question. Its reviser drops the title from the stem.
- al-ghazali Q10 (draft) carries two wrong choices keyed elsewhere (Pythagorean numbers; the "work of the devil" myth that history T4 sets up): its judge and reviser cut it to one. Its Q8 keys Avicenna on a beginningless world; check against the-philosophers-of-the-caliphate final.
- the-renaissance-humanists Ficino question has a Pascal line as a wrong choice; pascal-the-thinking-reed (in research) must not key that same line, or the humanists question must swap it.
- the-renaissance-humanists 6ec66bb9ab (Ficino restlessness) carries TWO lines keyed elsewhere: rebirth body after body (kindness/Pythagoras) and Pascal's diversion (pascal-the-thinking-reed keys it). The descartes+pascal reviser swaps the Pascal choice there for a sourced view keyed nowhere (a choice edit; the stem hash stays).

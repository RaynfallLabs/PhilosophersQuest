# Lead's notes during the build

Cross-unit rulings to pass into later briefs, so two units never key the same
fact, and no unit keys a fact another bank already keys. These override any
older not_here line in units.json.

## Brandon, 2026-12-31
"We need ALL the great Bible stories, and not the minute details from those stories. Once we have
determined how many stories we needed from the bible, then we add greek, norse, irish/gael, and
arthurian/robin hood. So somewhere between 33 and 50% bible." The count: 159 stories in 44 lessons, and 8
more lessons on what they mean and where they live on: 52 of 125 lessons, 41.6 in 100.

## The pilot
Five units, one a grade, written and checked 2026-12-31. He read the page and two whole lessons in chat, and
answered "Build the rest" (2026-12-31). His silence on the four small questions is taken as yes to what was
recommended: the angry brother (David, question 4) stays, and marks the OUTER EDGE of what is not a minute
detail; the saints keep three lessons; the seven other old legends stay; the Bible stories left out stay out
(Enoch, Abigail, Joash, Elisha's oil jar, the centurion's servant, Ananias and Sapphira, Paul's towns one by one).

## The full build (from 2026-12-31): how to read an outline
- The outlines in units.json were written by the lead from memory. **Where the text of the story says otherwise, the
  text wins**: write the difference in facts.md, and ask what the text tells.
- THE CORE has more in it than ten questions can hold. Ask every item that would be missed in a two-minute telling;
  where two items are one turn of the story, one question may carry both; what is left over goes into a context
  or the card. Say in facts.md which items have no question, and why.
- A clause in brackets in the outline is the likely answer, for the writer and the checkers. It is never copied into a stem.
- **One moment, one lesson.** When two lessons touch the same moment (the hammer's short handle; the binding of the wolf;
  who weeps for Baldr), the lesson whose scope names it asks it. A higher grade that comes back to it asks what it MEANS
  or sets it beside another, and tells the scene again in the stem.
- **What other banks key** (never key it here; it may stand in a stem): history: the wolf that fed Romulus; Pilate's and
  Constantine's and Judah Maccabee's names; Cyrus freeing the exiles; the ten tribes breaking away; the menorah; Paul as
  the writer of the oldest letters; what Nicaea quarreled over; Homer's blindness; the wooden walls; the horned helmets;
  Tyndale's burned Bibles; Francis's friars owning nothing. Philosophy: 'know thyself'; Solon and Croesus; Camus's
  Sisyphus; Kierkegaard's Abraham; Augustine and Aquinas; Confucius's Golden Rule. Trivia: Mjolnir, Thor, Loki, Pegasus
  and the Sphinx as bare names; the pale horse's rider; Tolkien's characters; Caxton. Cooking: matzah and the Exodus.
  Grammar: dramatic irony in Oedipus. Economics: the widow's coins as shares; Croesus's coins.

## Rulings as the units come in
- `athena-apollo-and-the-other-gods`, the two gods of war: Athena taking Ares's spear in Iliad 15 is too small a scene to
  carry the point (the retelling test). Ask the contrast itself: what each of them wanted from a war, and why cities asked
  her for help and not him. The scene in which Ares, wounded, complains to Zeus is already another question of the unit:
  keep the two apart (that one asks what Zeus thought of him).

- `king-midas-and-icarus`, the question on why Minos locked up Daedalus: its stem must not say that the king's daughter had
  fallen in love with Theseus, for that is a key of `theseus-and-the-minotaur`. Say "Daedalus had told the hero Theseus
  the way out of it" or the like.
- `loki-the-trickster`: do not call Bifrost "the rainbow bridge" (that the bridge is the rainbow is a key of
  `odin-and-the-nine-worlds`); say "the bridge to Asgard". That the giants are the gods' enemies may be said wherever a story needs it.

- `joseph-and-his-brothers`: Reuben was away when Joseph was sold (Genesis 37:29), so say "his brothers sold him", never
  "his ten brothers sold him".
- `jacob-and-esau`: Genesis has no veil at the wedding; the later readers put it there. Do not tell it as part of the story.
- `samson-and-delilah`: the judge's swap is allowed: the hair growing back (8cea09faf1) is told in the stem of the last
  prayer, and the gates of Gaza take its place. Then the gates go out of the stem of 28f369aae4.
- Priam's kind words to Helen on the wall (Iliad 3) are a key of `how-the-trojan-war-began`: `hector-and-priam` must not key them again.
- `wise-king-solomon`: the ark question may keep its trivia twin (the trivia question is about a film and asks the name).
- `odysseus-comes-home`: no stem may say that he came home with none of his ships or men; that is the key of 8d25715517 in `odysseus-and-the-monsters`.
- `antigone`: `persephone-and-the-land-of-the-dead` keys that the unburied could not cross to the other dead. Antigone may say so in a stem, and
  asks instead what the king's law and the sister each owed the dead.
- `ragnarok`: `idunns-apples` keys Freyr's sword (what he gave away, and that it fought by itself); do not key it again.
- `the-cattle-raid-of-cooley`: `cu-chulainn-the-hound-of-ulster` (6th grade) keys what Macha's curse did to the men of Ulster, and the bargain of one man at a time
  at the river crossing. The 9th-grade unit may tell both in its stems, and asks for the next thing (what the bargain cost him). The 6th-grade stem tells why she cursed them too, so do not key that either.
- `fate-and-courage`: `the-wolf-fenrir` (6th grade) keys why the gods did not kill the wolf (they would not stain their holy places). Tell it there in a stem
  if it is needed, and ask what the gods' choice says about fate.
- `the-death-of-baldr` (7th grade): `the-wolf-fenrir` (6th) tells in a stem that no enemy might be killed on holy ground, and keys it as the reason the wolf
  was spared. Baldr may still ask why nobody struck the killer down there and then, but the key must be the next thing (what the gods did in their grief, or
  who was sent to Hel), unless the two read as plainly different questions.

- `the-stories-in-paint-and-stone` (T4): what the friends did when Jesus said that one of them would betray him ("Is it I?") is keyed in
  `the-last-supper-and-the-garden`. The painting question must key the picture (which moment Leonardo chose, or how he marks Judas), and not the friends' question.
- `ragnarok`: `the-death-of-baldr` now keys that Loki had Baldr's blind brother throw the mistletoe. The stem on what becomes of Hodr (9507d41dbd) may not tell it:
  "killed by his own brother Hodr, who had not meant to do it". Odin's whisper to his dead son belongs to `odin-hangs-on-the-tree`.
- `the-quest-for-the-holy-grail` 5ecde9b420 (what Galahad asked for): read as a parent of a 12-year-old would, "that he might die now" is too bare for a young man who has
  everything. Key it as the tellers mean it: that he might leave this world now and be with God. The stem may say that he had nothing left to wish for on earth.
- (Nothing waits for a blind reading by hand: the Grail 9b4058475f and the bronze snake b1df486ba1 were both read and are clear.)
- `beowulf` holds eleven questions, since Unferth's jeer is a scene that every good teller has (ab97b13537).

- `the-house-of-agamemnon` (T5): `pride-before-a-fall` (T4) tells why Agamemnon would not walk on the purple cloth, and keys his prayer that
  no god be jealous. Here ask why Clytemnestra wanted him to walk on it, and do not key his fear again.
- `what-the-norse-gods-left-us` (T4): `the-gods-in-rome-and-in-the-sky` keys the belief behind matching one people's gods with another's
  ("they were the same gods"). Tell the matching of Tiw with Mars and Woden with Mercury, and ask the next thing.
- `baptism-communion-and-the-creed` (T5): `holy-days` keys that Jesus rose on a Sunday and each Sunday is kept as a feast; do not key it again.
- `the-gods-under-the-hills` (T4): Brigid is left to this lesson; `francis-of-assisi-and-the-monks` does not tell her.
- `words-from-greek-myth`: a question on the rule of Procrustes is spare in its `facts.md` (not gated), to bring in if one of the ten fails.
- `pride-before-a-fall`: two spares in its `facts.md` (Babel; the ring of Polycrates), not gated; the amber question is its lightest.
- **Norse lessons (snorri-and-the-eddas, fate-and-courage, two-ends-of-the-world), ruling on the judge:** every replacement is taken: Snorri's death for 42d70aad80, the books coming home in 1971 for f7d739e4f3, Byrhtwold for 0d4fe658b6, the signs and the fig tree for 4e1d8b19ba. In fate-and-courage the crossing at Maldon (ec123f42db) makes way for Gunnar's bowstring and Hallgerda's hair; the crossing is told in the card.
- **the-ring-wagner-and-tolkien, ruling before the judge:** the two lightest make way. b782e4fee8 (the dying man's courtesy) for the two queens at the church door, the best-known scene of the German poem, if a question can be made that no Norse lesson has keyed (the quarrel in the river of the Norse tale must be looked up in the finals first). 09b085f797 (the last riddle), whose key two other lessons tell, for spare 3, Tolkien and the German publisher, with the fact-checker's two repairs. Spare 2 (the priest and the boat) is the next in line.
- **the-cattle-raid-of-cooley, ruling before the judge:** d76739d270 (the false beard) is the lightest. If the scene can be told with good sense, it makes way for the best one left out: after the lost battle Cu Chulainn comes upon Medb helpless behind her army, and spares her (he will not strike from behind), and sees her people safely home. The key of 5f44ed6147 is corrected to "does not believe all of it". The bull is sent off as the army flees, not before the battle.
- **who-was-king-arthur, ruling before the judge:** two scenes should come in: the boy, the tower that would not stand and the two dragons under it (History of the Britons 40-42; Geoffrey makes the boy Merlin), which shows how one book builds on another and which no lesson has; and spare 3 (the golden hair) or spare 1 (the sword that Richard gave away), whichever makes the better question. The two that make way are the judge's to choose, from 5b9ff9e6a3, 74886af6c6 and 9bf38b5212; but one question must still carry what an honest historian can say of whether there was an Arthur.
- **the-ring-wagner-and-tolkien, after the judge:** all the full rewrites are taken, with these points. The two queens: the king's answer is the key, as the judge has it. 405bb47539 stays with its new choices; the priest and the boat is not brought in. 7aa2ffbb25 stands before d7c0676e90. "Dwarves" everywhere, as in the Norse lessons.
- **the-cattle-raid-of-cooley, after the judge:** all the full rewrites are taken. In the place of d993fe1f06 the spear comes in, and the lament stays in its context. 59c7bd9aa0 asks what the drunken man said. Order: 51868f0c87, 05ace4ebc9, the spear, 8ae80009e1, the beaten queen, c93c9a7cad.
- **selkies-banshees-and-the-gaels-of-scotland, after the judge:** all the full rewrites are taken. fd62612ba3 uses the tale from Iceland, and the Orkney parting is told in its context. 47fcd8a779 stays as the judge mends it.
- **dantes-journey, ruling before the judge:** spare 1 (the ancestor's advice, "let them scratch where it itches") comes in for 36c50b89cc (Statius's lamp), with the fact-checker's repairs; the dark wood then has to be told in another stem. The poem is called the Divine Comedy in at least three stems, and the openings must differ: who Dante was is told in a different way each time. Ugolino is left out on purpose (his children starve with him). Spare 2 (the crown) is next in line.
- **miltons-satan, ruling before the judge:** spare 1 (the toad at Eve's ear) comes in for 9b46345b10 (the false order), and the cause of it all, that another was raised above him and nobody had wronged him, is then told in the stem of 75088f114b. Spare 2 (the tyrant's plea) comes in for whichever of 4c25cd7e2e, 07032cd819 and 2451f8eb60 the judge finds the lightest; but why Adam eats must still be told somewhere. "The mind is its own place" should stand in one stem. The clause on who Milton was has to be told in a different way in each stem. No stem may let a reader think that Genesis calls the snake Satan.
- **faust, ruling before the judge:** spare 1 (the spades, Graben and Grab) and spare 2 (the two half verses) both come in, with the fact-checker's repairs. They take the places of 9a041de0ad (who made the world) and of 5284396c83 or bf7f9cf0bc, whichever the judge finds the lighter. What Faustus does with all his power (grapes in winter, a horse made of hay) is told in one stem. Spare 1's context must not give away the bet. Order: the bet, what the devil is good for, the prison, the spades, Gretchen in Heaven. The second sentences must not all be built alike.
- **don-quixote-and-the-end-of-knights, ruling before the judge:** spare 1 (the farm girl) comes in for 78cfe178c3 (Aeneas and Ulysses), and that the first book about them was in print by then is told in the stem of 205d7e1926. Spare 4 (the lie that came back) comes in if the judge finds another that is lighter than it. The windmills are told and not asked, on purpose, for everybody knows them. The inn where he is made a knight out of a book of accounts for straw and barley should be told in one stem. 205d7e1926: the choice on the worth of the cane goes, since Sancho all but says it. Who he is has to be told in a different way each time.
- **the-hero-with-many-faces, ruling before the judge:** spare 1 (Izanagi, the one who looks back, and the thousand a day) comes in for 4f9e27f4f1 (Canobie Dick), as the fact-checker advises: the one who looks back is the best-known likeness of all and has no question, and there are two questions on sleepers under a hill. The Japanese tale is then cut short in the explanation of eb870e39c1. 66694fd993 (Sargon) is mended and stays, unless spare 2 (the three small ones) makes a clearly better question. Izanagi and Izanami are called gods, as they are in Japan to this day.
- **who-was-king-arthur, dantes-journey, miltons-satan, ruling after the judge:** the judge's three replacements that differ from the earlier rulings are all taken: the dragons ask how the fight ended, the golden hair leads into the cross of lead, and the toad asks what hurt Satan most. King Arthur keeps the comb (f5c72295f5); the hill called Camelot stays in reserve. Dante: e6ed0bf2e0 asks why Virgil turned pale; the crown (spare 2) stays in reserve. Milton: spare 4 (the blind poet and the light) stays in reserve; 2451f8eb60 asks for the garden inside. That a scene is not in the Bible has to be told in every Milton question, but not in the same brackets each time: in the stem where a reader could take it for Genesis (the snake, the garden), in the explanation or in a clause of another shape where nobody could (the council in Hell, the homecoming).
- **faust, don-quixote-and-the-end-of-knights, the-hero-with-many-faces, ruling after the judge:** the judge's choices all stand. Faust: the half verses in for who made the world, the spades in for what the devil is good for (the German words in the explanation only); the mended 5284396c83 in reserve. Don Quixote: the farm girl in for Aeneas and Ulysses, the lie that came back in for the basin; the mended basin and Sancho's giving up in reserve. The Hero: Izanagi in for Canobie Dick, the three small ones in for Sargon; Moses and Sargon in reserve, and their baskets in the explanation of d8519e72ec.

## For the pick (which of the ten to leave out)
- `how-the-trojan-war-began`: the question on Menelaus asking for Helen back (now 900258b95d) is the one to leave out: its stem tells why Helen was not hers to give.
- `wise-king-solomon`: David has Solomon crowned (now f1623ea9ec) is the one to leave out.
- `saint-nicholas-saint-george-and-saint-christopher`: leave out the patron-of-travelers question (the heavy-child stem
  gives its key away) and one of the two on Martin's cloak (the dream's stem gives the first one's key away).
- `baby-moses-and-the-burning-bush`: the stem of e2f576285e gives away the key of cfdb20ed54 (the basket): leave one of the two out.
- `thor-and-his-hammer`: the lame goat and "what did Thor do to the farmer" tell each other: leave one of the two out.
- `the-sword-in-the-stone`: ebc71a6062 and cc5094415d (draft hashes) tell each other: leave ebc71a6062 out.
- `abraham-and-sarah`: the laugh is keyed twice (Sarah laughs at the tent door; what the name Isaac means): leave the first one out.
- `cain-abel-and-the-tower-of-babel`: two questions on the mixed-up language (what God did; what the story explains): keep both only if neither tells the other.
- `loki-the-trickster`: two stems tell the key of ea94b7ffa5: leave that one out, or the two that tell it.
- the Jacob unit: other stems there hint at 51b93b2eb2; look at them together.
- `the-wolf-fenrir`: 12d780d737 (who fed him) is the lightest, and a blind reader found it thin twice.
- `cu-chulainn-the-hound-of-ulster`: fd64790eb3 and 1a82103752 both stand at the stone; if one must go, keep one of them.
- `gawain-and-the-green-knight`: one stem helps with another question, so look at the pairs again once it is final.
- `merlin-morgan-and-the-kitchen-boy`: aaeffc1994 (the false Excalibur) was thin to three readers, since Malory himself tells only that Morgan kept the case. Drop it first if one must go.
- `saul-jonathan-and-david`: the stem of 07d5bb85f3 (Saul and Jonathan dead) hints at the key of e6221ee20a (Endor). Keep both only if nothing better is lost.
- `deborah-gideon-and-the-judges`: f7baa19482 (the honor will go to a woman) and 8ca25dad1d (Jael) help each other; the two on Jephthah's vow
  (98b3953482, 8e82bc250b) tell one scene, so keep one.
- `king-david-and-his-sins`: the question on Uriah at the palace door leans on the one on what David hoped for; if one must go, drop the latter. The four
  Absalom stems hint at Nathan's warning.
- `queen-esther`: what was done for Mordecai (nothing) is the lightest.
- `by-the-rivers-of-babylon`: Jeremiah's burned scroll (07f33f6fde) is the lightest; the question on the wall hints at the one on what Nehemiah asked for.
- `people-who-met-jesus`: Nicodemus (673f2d4457) is the lightest; the needle's eye (its stem) hints at the rich young man (33803b1838).
- `after-easter`: Peter's "nine o'clock in the morning" (now 78c6759768) is the lightest; doubting Thomas as a saying leans on the two Thomas scenes.
- `the-first-christians`: the widows' food (1afec9f26d) is the lightest.
- `the-road-to-damascus`: the crowd in Ephesus that did not know why it had come is the lightest (a joke, and a small thing in the story).
- `the-death-of-baldr`: the launching of the ship (was a8fe151e9f) is the lightest. `aeneas-romulus-and-remus`: the promise to the runaways (764c91a7e5) is the lightest.
- `the-martyrs`, `orpheus-echo-and-narcissus`, `arachne-atalanta-and-bellerophon`: no clear weakest; the two Pygmalion questions may not both be needed.
- `odin-hangs-on-the-tree` 5382f9284a (the tree's name) out first; the-children-of-lir has nine questions (12da305ac9 dropped); the-kingdom-splits-in-two 194785ad1d (the army sent home) is swapped for how Kings judges a king; the-quest-for-the-holy-grail 484ea239c6 or its mended form lightest, and do not put 895c7f55db beside ff3c3890cc.
- `psalms-proverbs-and-a-time-for-everything`: do not put 961cc84c48 (a time for everything; the key says that people cannot see God's whole plan) beside fb7614e697, which it helps. `forty-years-in-the-desert`: four keys are "what did he (or they) do next", so the lightest of those goes first. `angels-and-demons`: the cherubim on the curtain (a82758bc34) and the word "angel" (c2518bafba) are the lightest.
- `the-gods-under-the-hills`: eleven questions. Brigid is now the story of the sword and the king (dcf9dc5dcc), so she is no longer the lightest: leave out
  Bres (3b78b4d4cd) first. Keep Nera and Jack.
- `outlaws-and-kings`: f6795742ea names Eric Hobsbawm as the historian; two questions on old rolls (54efb1cd6a, 0f7f8be1fc), so leave out one of the two if the lesson must shrink.
- `roland-el-cid-and-william-tell`: Roland has four; f79d732416 (Einhard) or 8a3c9f356a (Ganelon's trial) goes first.

- The parables lesson has two questions on the poor man and the rich man (004a9d636c, 7ed653e0c1): leave out one. The sayings lesson: the extra mile (3d6f3dddca) is the weakest.
- `words-from-greek-myth`: Nemesis (4b11a3f44e) and `pride-before-a-fall` both touch "too proud, and paying for it": keep them apart.
- `what-the-norse-gods-left-us`: eleven questions; washing day (f143084b60) is the lightest. The Delphi lesson has three questions from one book of Plutarch's (c48f581490, 8d9cbb07c8, 043026baa3).
- `what-the-garden-story-asks`: eleven questions. `job`: 9d72f95469 and then cfb1497ba2 are the lightest; 9d72f95469 and 5a5d678426 both tell the Accuser's charge. `law-and-mercy`: keep the three stems on the woman apart.
- `the-trial-and-the-cross`: keep fa5e8b03ee (Barabbas) and 36a9ff97e3 (the changed charge) apart. `how-the-bible-was-made`: 189aba78df (the storm in two Gospels) rests on how readers hear two lines, and goes first.
- `the-trial-and-the-cross` 98205c2eb5 (the unbroken bones) was read blind as it now stands: clear. `how-the-bible-was-made` ff84a7f086 (the ivy) is still thin after three mends, and its reader calls the word a small thing beside the shouting in church: LEAVE IT OUT of the eight.
- `hector-and-priam` 3c4c6feaae (Hector runs): read blind after its last mend, and clear.
- `antigone` (Haemon in the cave, was dfbc8f70d0): thin at its last reading, since the prophet's words promised more than the answer gave. They are in the explanation now, and the stem says that Haemon was the king's son. STILL TO BE READ BLIND: put the unit on the next reading sheet.
- `who-told-the-myths`: 8f8573a54a (the Muses give Hesiod his voice) helps 110c4a1f32 (the blind singer). If the order can be set, the singer comes first.
- `the-house-of-agamemnon` 0f35e4f385 (whom she asked about on the purple cloth): the blind reader calls it a detail. The first to leave out of the ten.
- `fate-and-courage`: the old retainer's speech at Maldon must have a question (facts.md, spare 1, with the choice 'To kill the man who had killed his lord' changed). Two Gunnars (8134d1bd90 and a8833dd8c4) are not to stand side by side.
- `two-ends-of-the-world` dea64d272a (the fig tree) was read blind after its last mend, and was clear.
- `antigone` 992ada3c20 (Haemon) read blind again and clear.
- `fate-and-courage`: three questions on Maldon and Njal's Saga each side; the two questions on Gunnar of Iceland (fbb3d5caf2 first, then ecee1dfa67) in that order if the order can be set.
- Mended after their last blind reading, and STILL TO BE READ BLIND on the next sheet: `the-ring-wagner-and-tolkien` 72021b3c4e (how Hagen got him away from his men) and `the-cattle-raid-of-cooley` 5b097dd36e (the milk); 093ec18f35 (the beaten queen) was read and clear.

## Small wording to set right when the bank is built
- `the-wonders-of-jesus` fd9f23e56a: "the other way round" is British; "the other way around". Look for "way round" in the whole bank.
- "any more" where it means "no longer" is British: "anymore". Known: `the-good-samaritan-and-the-prodigal-son` 25b9878665 (the key), `cain-abel-and-the-tower-of-babel`
  (one question, one context), `thor-among-the-giants` (one question). Search the whole bank; "any more men" and the like stay two words.
- `the-quest-for-the-holy-grail` 895c7f55db quotes the letters on the seat in single marks; double marks, as everywhere else.

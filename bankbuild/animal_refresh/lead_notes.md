# Lead's notes during the build

Cross-unit rulings to pass into later briefs, so two units never key the same
fact, and no unit keys a fact the science bank already keys. These override
any older not_here line in units.json.

- **Clever Hans belongs to science** (T4 `testing-a-claim` asks four questions
  on him and Oskar Pfungst). No animal unit asks about Clever Hans.
- **Science's animal facts are off limits** (2026-12-10, from
  `data/questions/science.json`): sea-turtle hatchlings heading for the sea, a
  spider born knowing its web, blue tits opening milk-bottle caps, a dog's
  tricks by reward (T1 born-knowing-or-learned); blubber for icy seas, a
  seed-cracking beak, grinding teeth for grass, a camouflaged desert lizard
  (T1 adaptations-built-for-a-place); vultures and beetles as scavengers,
  earthworms enriching soil (T1 decomposers); bees and flowers as mutualism,
  a tick as a parasite, the lynx and snowshoe hare cycle (T2
  predators-partners-and-parasites); the lungfish as the true fish among
  'fish'-named animals, Linnaeus's two-part names (T3 classifying-living-things);
  peppered moths, Darwin's pigeons, wolves into dogs (T3 selection); Bates's
  butterflies, kingsnake mimicry, Antarctic antifreeze fish, rock pocket mice,
  guppies' spots (T4 three-kinds-of-adaptation); Tiktaalik, Archaeopteryx and
  feathered dinosaurs, Pakicetus's ear bones, whales' hip bones (T4
  clues-to-common-ancestry); Paine's sea stars, Yellowstone's wolves and elk,
  sea otters and urchins, cane toads, zebra mussels, DDT and peregrine
  eggshells (T4 when-a-food-web-breaks); elephant seals' bottleneck (T5
  how-evolution-works). An animal unit may NAME these animals; it may not key
  these facts.

## The map moved two pilots (2026-12-10)

- **how-animals-breathe is T3 (7th grade)**, not T2: the map places comparative
  breathing at G7.B1 (TEKS 7.13B). Its questions were written for 6th grade;
  the reviser pitches them at 7th (apply and explain) and keeps the judge's
  grade notes in mind. The T2 pilot is now **arthropods** (G6.K4, G6.B2).
- **seeing-with-sound stays T4** on a new map line, G8.B7 (the experiments
  that found the senses). The senses themselves are G6.B1: a T2 senses unit
  may key "bats find prey by echoes" plainly; the T4 unit keys the
  experiments and the mechanism, never the bare fact.

## Keyed at T2 by arthropods (2026-12-10)

- The horseshoe crab's kinship to spiders and scorpions, and beetles as the
  biggest group of insects, are keyed at T2 (arthropods). The T4 units on the
  family tree (G8.K2) and on how many kinds of animal there are (G8.K4) keep
  them in their cards as background and key something else.

## Pronouns for animals (2026-12-10)

- A named animal of known sex is he or she (Tony the terrier is he, Happy the
  elephant is she, Alex the parrot is he). An unnamed animal is "it", or he
  or she when its sex is part of the fact (the emperor penguin father, the
  Photuris female). Never singular "they" (the game's rule).

## Brandon's answers at the pilot stop (2026-12-11: "Yes, all four")

1. **The goal** in config.json is approved as written.
2. **Curriculum first, wonders inside it.** No "wonders" unit per tier: the
   famous strange animals sit in the unit whose idea they show (the axolotl in
   regrowing, the mantis shrimp in eyes). Every unit still leads with its most
   memorable animals (the Wonder Pattern).
3. **How we know stays heavy at T4-T5**: the `past` strand keeps 35 at T4 and
   45 at T5 (experiment and discovery stories; long stems are fine, harvest is
   untimed). Keep each stem as short as the story allows.
4. **Science's animal facts stay off limits** (the list above): an animal
   unit may name Tiktaalik, Archaeopteryx and the rest, and teach them in its
   card, but never keys the fact the science bank keys, not even in new words.

## Keyed in the T1 build (2026-12-11)

- **A tadpole's back legs sprout first** is keyed in `animal-detectives`
  (the aquarium watch). T1 `metamorphosis` keeps it as background and keys
  other stages.
- **Status words go stale.** The IUCN moved the green sea turtle to Least
  Concern in October 2025; no question or card calls sea turtles in general
  endangered. Wild tigers number about 5,700 (2025) and are rising. Key a
  status only with the year it was given, or as "rare" in plain words.
- **"Made of the same stuff as your fingernails" (keratin) is keyed once at
  T1**: in `body-coverings` (the pangolin's scales). `apes-rodents-and-hoofed-animals`
  keys a hoof as a nail round a toe tip. No other T1 unit keys keratin (the
  rhino's horn, a bird's beak) as its answer; name it in a context at most.
- **Myths the sources still repeat (fact-checkers caught these):** a sea star's
  tube feet grip with glue, not suction ("Echinoderms don't suck", Hennebert
  et al. 2012); an octopus bores a shell with tiny teeth on its salivary
  papilla and softening saliva, not with its beak; a camel's hump is fat, but
  "holds no water at all" overstates it; a caribou's winter food is MOSTLY
  lichens (about 70%), not almost entirely. Grokipedia still gives the old
  sea star and octopus claims: check a second source.
- winter-ways (T1) keys no hibernator by name as an answer: the little brown bat's cave, the chipmunk's waking to eat and the bear cubs born in the den are keyed; the groundhog sleeps on its fat only in a stem. rhythms-of-day-and-year's not_here was corrected on 2026-12-11 so T3 may key the groundhog (woodchuck).
- animal-builders (T2) keys where a honeybee worker's wax comes from (glands under her abdomen) in place of the six-sided cell, which the judge ruled too easy for grade 6. insect-societies' not_here was updated on 2026-12-11 to match.
- clues-besides-bones (T2) keys Borealopelta's colouring (darker back, paler belly) as hiding from hunting dinosaurs, and its context names countershading. T4 colour-as-shield-and-signal keys countershading in living animals, never Borealopelta (its not_here updated 2026-12-11).
- booms-and-busts (T2): the judge wanted a question keyed on a bust (what ends a boom); the reviser kept the bust only in the locust context. Left as is: the pick can weigh it.
- The history bank already keys Mary Anning's plesiosaur (its long neck) and Cuvier's charge that it was a fake; the overlap file missed them. fossil-hunters-and-their-mistakes (T2) asks no question about that plesiosaur; no later unit may either.
- sponges-jellyfish-and-corals (T2) keys the comb jelly's sticky cells for catching food. T3 body-plans-and-keys must key a different comb jelly feature (or none), never the sticky cells.
- Velvet worm appears twice with different keys: T2 worms keys its nearest kin (insects and spiders); T3 body-plans-and-keys keys its unjointed legs. Allowed; no third unit may key the velvet worm.
- T3 animal-societies keys Mike's kerosene cans (Gombe chimp) as a display to win top rank. T4 animal-tool-users must not key Mike or the cans.
- T3 body-plans-and-keys keys the sea potato (a burrowing heart urchin with two mirror halves). No later unit may key it.
- Loon and penguin: T3 freshwater-worlds keys the loon's long run across open water to take off (heavy bones only in its context); T3 built-for-flight keys the penguin's solid bones. Both stand; no unit keys the loon's bones.
- Hovering belongs to T3 built-for-flight (three other units' not_here send it there). Its revision should key hovering, e.g. a hummingbird's wings sweeping in a figure-eight so both strokes give lift, by reworking the hummingbird question or replacing its weakest one. Keep the cannot-walk fact in a context.
- History/geography banks: geography keys Chicxulub ending the dinosaurs (T3), the asteroid size (T4) and the Deccan Traps by name (T5). T3 how-the-dinosaurs-ended and T5 the-five-mass-extinctions must not key them.
- Keys in the live history and geography banks, found by the lead's 2026-12-12 scan; never key them here (a stem or context may mention them):
  - history: the White Sands giant ground sloth rearing up against hunters (T3); the Columbian mammoth butchered with eight spear points among its ribs (T5); the Clovis point's long flute (T4); Darwin's finches' beaks fitting their foods (T3) and Gould finding them one related group (T5); Darwin calling the marine iguanas 'imps of darkness' (T3); Cuvier mistaking the argonaut's arm for a parasitic worm (T3); that a Galápagos tortoise's shell shape tells which island it came from (T2, Lawson's boast; T4 island-animals may still key WHY a saddle-backed shell suits a dry island, reaching high plants); Mary Anning's finds (T2-T5).
  - geography: Wallace's Line (T1) and Wallacea (T4); Lyuba, the baby mammoth kept by frozen ground (T1); Chicxulub, the asteroid's size and the Deccan Traps (T3-T5).
  - T5 why-the-ice-age-giants-died: key Martin's overkill argument, the pattern of timing, the climate case and the evidence, not the three history facts above.
- Coral mass spawning: geography T3 keys that the Great Barrier Reef corals release eggs and sperm in a mass spawning, with the full-moon timing in its stem. T3 how-animals-reproduce must not key the moon timing or the mass spawning itself. Re-key Harrison's 1981 corals on another sourced fact (for example why the colonies spawn all at once, or what the floating bundles do), or replace the question.
- Eels (corrected 2026-12-12): the whole eel story is taken. History T4 and geography T4 key Aristotle's belief that eels grew from the mud; geography T5 keys Johannes Schmidt finding the tiniest larvae in the Sargasso; geography T4 keys American eels spawning there too. T3 old-beliefs-about-animals keys NO eel question (the belief, the larvae or the place); eels may appear in a context only.
- overlap.py now also searches geography, history and theology STEMS for a unit's animals (from 2026-12-12), since those banks often state an animal fact in a stem and key its neighbour.
- how-animals-reproduce coral question (Heyward and Babcock 1984): the re-check failed its stem, which said all four corals send up bundles (Goniastrea favulus does not). The lead rewrote the stem ("each of which makes both eggs and sperm") and recorded the lead's pass in recheck.json under the new hash, beffd6969e; key and choices unchanged.
- Cooking keys tamed animals' wild ancestors: the aurochs as the beast behind cattle (T1), the mouflon as sheep's wild ancestor (T2), and the wild boar tamed into the pig twice, in the Near East and in China (T3). T3 tamed-animals-and-their-wild-ancestors must not key those three; key the red junglefowl, the African wildcat, Przewalski's horse, the guanaco and vicuña, the silk moth and Belyaev's foxes instead. The aurochs may still key the last one's death in 1627, if sourced, but never "cattle come from the aurochs".
- Cooking keys rennet from a calf's fourth stomach, honeycomb tripe and haggis in a sheep's stomach: no animal question keys those.
- Silk moth's lost flight is keyed in T3 tamed-animals-and-their-wild-ancestors; T5 inborn-behaviour must not key it.
- Cooking keys the polar bear's vitamin-A liver (T4, T5) and krill as salmon's pink (T3); geography T5 keys the Sundarbans tiger in mangroves; science T4 keys orcas eating Aleutian sea otters. None of these is keyed here.
- Cooking T4 keys the bluefin tuna's warm red muscle and the dense net of blood vessels that traps its heat. No animal unit keys the tuna's heat-trapping net: T4 surviving-extremes and T5 keeping-steady teach countercurrent exchange through another animal (a duck's or a wading bird's legs, a dolphin's flippers, a leatherback), never the tuna.
- Cross-bank scan 2026-12-12 (whales, names, past):
  - History T2 keys Aristotle's reason whales and dolphins are no fish (they breathe air and bear live young). whales-and-dolphins keys how they live and their two groups, never "why they are mammals, not fish".
  - History T5 keys Aristotle on the male octopus mating with one special arm; history T3 keys Cuvier's argonaut arm. No unit keys the octopus's mating arm.
  - Science T4 keys Neil Shubin choosing rock about 375 million years old, laid down as fish moved onto land (Tiktaalik). T4 from-water-to-land and T3 which-animals-lived-when never key how or where Shubin's team looked; Tiktaalik's own body (neck, wrist bones, fins) stays open.
  - Geography T3 keys Roy Chapman Andrews finding a nest of dinosaur eggs in the Gobi in 1923. T4 dinosaurs-into-birds may key Oviraptor brooding (Norell's later find), never Andrews's nest.
  - History T4 keys Jefferson hoping mammoths still roamed the unexplored West (against Buffon). T5 why-the-ice-age-giants-died never keys that.
- Cross-bank scan of the T4 and T5 scopes (2026-12-12), more keys never to key here:
  - Geography T4 keys the Fighting Dinosaurs (1971, Gobi): the Velociraptor's claw hooked into the Protoceratops's throat. T4 dinosaurs-into-birds and T5 the-vertebrate-story never key that find.
  - History T3 keys that horses had lived in the Americas and died out there before Columbus brought them back. T4 whales-and-horses-from-fossils keys the horse's line (Eohippus's toes and size, the teeth for grass), never that horses died out in the Americas.
  - History T2 keys Aesop's crow dropping pebbles into the pitcher. T5 testing-animal-minds may tell the rook and crow water-tube tests, but keys what they chose (bigger stones, sinking over floating, water over sand), never "dropped stones in".
  - Geography T4 keys the Vasa coming up about 98 percent whole after 333 years in the Baltic (shipworms in its stem). T5 partners-inside never keys shipworms and the Baltic.
- Saltwater crocodiles riding surface currents across open sea (Campbell 2010) was dropped from T3 top-predators; T4 great-journeys may key it.
- Tiger camera traps: T3 top-predators keys that a tiger's left and right flanks are striped differently (so one tiger could be counted twice). T5 field-science must not key the tiger's two flanks.
- Economics keys the red-cockaded woodpecker (T2, Lueck and Michael 2003), "shoot, shovel and shut up" (T1) and the Endangered Species Act's perverse incentives (T4). T5 back-from-the-edge and why-animals-go-extinct never key them. History T1 keys Leonardo's note to "describe the tongue of the woodpecker"; a woodpecker-tongue question must not key Leonardo.
- Science T3 keys Kettlewell's peppered moths (bark-matching moths survived; Majerus's retest held). T4 colour-as-shield-and-signal and T4 genes-and-surroundings never key the peppered moth.
- T4 colour-as-shield-and-signal keys the viceroy tasting as bad as the monarch (Ritland and Brower 1991), the hoverfly waving its legs like wasp antennae, and the mimic octopus posing as a sea snake. T5 mimics-and-mind-control must not key those three; it keeps the formal names and other mimics.
- Velociraptor's quill-knob arm (Turner 2007) was renamed Pterolestes fenex in December 2026 (Napoli's team). No unit cites the quill knobs as proof; T1 dinosaurs' key (feathered, turkey-sized) stands, since its feathers are inferred from close relatives (its context and card cite no quill knobs). T4 dinosaurs-into-birds keys collarbones fused into a wishbone (Heilmann); T5 the-flying-body asks what the wishbone does, not that.
- Trivia keys the Loch Ness surgeon's photograph (name, the gynaecologist, Wetherell, the Woolworth's toy submarine), Nessie, Bigfoot, the Yeti and Champ. No animal unit keys them; T4 fakes may key Gemmell's 2018 loch DNA survey.
- Narwhal: T3 whales-and-dolphins keys the narwhal's tusk as a canine tooth grown out through the lip. T4 fakes-and-doubted-animals may key that sold 'unicorn horns' were narwhal tusks, but must not key that the tusk is a tooth.
- Locusts and flamingos: T2 booms-and-busts keys locust swarms set off by rain and the 1988 Atlantic crossing; cooking T4 keys the locusts' protein target; T2 mouths-and-feeding keys the flamingo's upside-down sieving. T4 genes-and-surroundings may key the crowded locust's change and the flamingo's pink from its food.
- Wildebeest bones at the Mara crossing (Subalusky 2017: drowned wildebeest's bones grow a microbial film that fish feed on): the judge moved it out of T4 great-journeys. T4 keystones-and-engineers may key it. Great-journeys keys no wildebeest question.
- Fig wasps: cooking T4 keys the fig's scent only its wasp can trace, and the female's wings torn off in the ostiole. T4 partners-shaped-together must key another fig-wasp fact.
- Squid and octopus closed blood systems: T5 body-systems-across-phyla keys open vs closed circulation (cephalopods closed). T5 larger-invertebrate-phyla must key something else about molluscs.
- Amnion: T5 chordates-and-vertebrates keys the amniote egg's fluid-filled sac (the amnion). T5 the-vertebrate-story must key a different membrane job (the shell's pores, the allantois for waste, the chorion for gas exchange).
- inborn-behaviour fact-check fixes for its revise: harvester ants 'before her sisters carry her out' (Wilson 1958: they licked and moved the bodies first); waxwing context names the common berry view and adds Dale 2023 (most irruptions follow big northern rowan crops); woodlouse 'very active in dry air' (unsourced 'nearly all kept on the move'); drop 'for hours' at the lamp.
- Coelacanth kinship: T5 chordates-and-vertebrates keys the coelacanth (lobe-fin) as nearer kin to land vertebrates (the house mouse) than to ray-finned fish. T5 the-vertebrate-story must key the ORDER the groups arose, not this kinship.
- keeping-steady fact-check fix for its revise: swordfish eyes and brain 'can run up to 10 to 15 °C warmer than the sea' (Fritsches 2005), not always.
- Mole-rats: T5 kin-and-cooperation's stem says naked and Damaraland mole-rats live as one breeding pair with helpers (it keys the Damaraland pair being unrelated). T5 why-animals-live-in-groups must not key 'one breeding pair with helpers' for mole-rats.
- kinds-of-learning fact-check fix for its revise: attribute the superstition explanation to Skinner (Staddon and Simmelhag 1971 disputed it), in context and grade_note.
- mimics-and-mind-control fact-check fix: Toxoplasma 'can reproduce sexually only inside a cat (or another of the cat family)'; it multiplies in rats too. Style: the jewel-wasp choices say 'It stung' where the stem says 'she'.
- partners-inside fact-check fix: upside-down jellyfish (56aad5306d): name Cassiopea xamachana and Hofmann's 1996 tests in the stem (a Red Sea kind can do it without algae above 25 °C, Rahat and Adar 1980). Context: 'in their tests none turned into a young jellyfish'. Use 'turn into young jellyfish', not 'bud off'.
- the-animal-phyla: the comb-jelly / sponge-first question may overlap simpler-invertebrate-phyla. The judge should check once both are drafted. Sea star nearer to people than the octopus is: contested (Kapli 2021), context only.
- the-animal-phyla fact-check fix: sea-star larva context, 'the five-part body comes only after the larva settles' (not 'late in life'). Optional: name Andreas Hejnol beside Martín-Durán in the Priapulus stem.
- simpler-invertebrate-phyla fact-check: hydra (bb2e38a74a): the 700 ns figure is the capsule's first burst only; the thread takes milliseconds to turn inside out, so fix the stem and context. Bdelloids (ad33d2ca8b): soften 'daughters are copies' (rare hidden sex argued, 2020 and 2022). For the judge: 11705ee486 keys algae as the coral's main food; geography T2 keys algae giving coral its colour. The facts differ but the answer organism is the same.
- the-five-mass-extinctions keys sharks and ray-finned fish spreading after the Late Devonian; the-vertebrate-story must not key that.
- the-five-mass-extinctions fact-check fixes for its revise round: f89597e8e8 context, only wholly planktonic young vanished (those that drifted then settled fared best); 7ac291ef77, ray-finned about 96 in 100 (not 99), and drop 'in the next 15 million years'.
- the-first-animals: the Marrella question (fa7886c5f5) failed recheck (it is the Burgess Shale's second-commonest arthropod, after Liangshanella, not the commonest fossil). Finalize dropped it, so the unit has 9 questions.
- the-flying-body fact-check: duck one-way flow (4717bd2be7) context is wrong ('only on the breath out'). The front air sacs also draw air through the lungs on the breath in; take the rewrite in factcheck.json. Bretz is first author of the 1971 paper. Tinamous also live in Central America.
- why-animals-live-in-groups fact-check: 9/9 ok. Optional: starling context 'usually kept a flock whole'.
- why-animals-go-extinct fact-check fixes: bison 'about a thousand' (Hornaday 1,091); Steller's sea cow context to add Estes, Burdin and Doak 2016 (the otter and kelp loss probably doomed it too); melomys 'nowhere else known' (it may live in PNG); Saban and Wiens 'may'.

### Mending the whole bank so that every stem gives the whole scene (2026-12-27 and 28)
- WHY: the blind scene check of the shipped banks. Brandon: "I need you to do all the banks, all tiers, and merge as you complete each bank."
- FIRST BLIND READING of all 1,000: 348 clear, 652 not (by tier: 56, 123, 121, 176, 176). All 652 were mended by hand in 43 groups, none
  kept. 378 of them have a new right answer or a reworded one.
- THE COMMON FAULT here was an odd fact asked for cold ("What do its calls do?") when the way the thing works was missing. The common mend
  tells the odd fact and asks for its cause, or tells the experiment and asks what it showed.
- LAST BLIND READING: 1,000 clear, no thin one, no gap (rounds r1 to r11).
- FACT CHECKS (k1 to k11): every mended question has a passing check of its present text. 1,004 verdicts, 96 fails, all put right. The
  commonest: a sentence too sweeping; one herd or one place told of the whole kind; a cause that no source gives; a study since overturned;
  a wrong choice that is true as well. Those five now stand in `bankbuild/mending/specs/MEND.md` for every bank.
- OUR OWN REPAIRS failed too: about one in fifteen of the repaired ones failed the next check (army ants "build no nest", a lone female
  bonobo "can beat a male"). So a repair is always checked again, however small.
- CARDS: 119 cards read by a reader who knew only the card (batches 950 to 953): 967 of 967 questions answered. Three cards had lost a taught
  line when they were trimmed for length; `bankbuild/mending/gate.py` now fails a card whose `teaches` line is not in it word for word.
- LENGTH: the mean stem of a mended question went from 48 words to 94. Harvesting is not timed.
- SPELLING AND QUOTATION MARKS: American, double outside (`bankbuild.mending.spelling`, `bankbuild.mending.quotes`), titles too.
- SEEN ONLY AS ABSTRACTS OR SUMMARIES, so worth another look if a kid questions them: Chatterton and Speyer 1989 (trilobites), Kammerer
  2023 (rubidgeines), Lips 2006 (frogs), Igielman 2026 (clawed tracks), Browns 1986 (swallow bugs), Bertram on ostriches.

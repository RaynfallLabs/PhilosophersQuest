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

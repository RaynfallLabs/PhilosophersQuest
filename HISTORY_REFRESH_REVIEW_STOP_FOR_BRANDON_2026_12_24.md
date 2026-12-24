# HISTORY REFRESH: STOP FOR BRANDON (map, unit list and 5-unit pilot), 2026-12-24

**ANSWERED by Brandon on 2026-12-24.** His rulings are in `bankbuild/history_refresh/config.json` and `lead_notes.md`; the approved unit list is `bankbuild/history_refresh/unit_list.md`. The page below is as he read it.

## What I understood

The ask, from the session that started this one: rebuild the history bank grade-aligned, the way science (v3.7.0), philosophy (v3.8.0), animal (v3.9.0) and geography (v3.10.0) were rebuilt. History is the question asked when the hero puts on a ring, an amulet or another accessory. Tier = school grade (T1 5th ... T5 9th). One-tier units come from a grade-by-grade curriculum map, and every unit has a teaching card from which a cold reader can answer every question. The task was to draft the map, the unit list and a small pilot, then stop and ask you. **The full build has not begun.**

**How the grades fall** (what US schools teach when):

| Tier | Grade | History |
|---|---|---|
| T1 | 5th | The survey of American history, plus the world basics every kid has met by then (Egypt, Greece, Rome, knights, explorers) |
| T2 | 6th | The ancient world, to about AD 500 |
| T3 | 7th | The Middle Ages to the Enlightenment |
| T4 | 8th | The United States in depth, from the colonies to about 1914 |
| T5 | 9th | The modern world from about 1750, with the United States after 1914 in it |

**The goal, as I drafted it (correct it if it is not yours):** a kid who finishes the bank knows the human story in order: the great people and what each one did, the events that made our world and what caused them, about when they happened, and how we know. The American story is told most fully: what free people built here, what they got wrong, and who set it right. And he knows what tyranny cost in the twentieth century, by name and by number.

**The voice, carried over from your rulings:**
- A named person did it, in the active voice.
- The bank leans where `moral_vision.md` leans: slavery and Jim Crow, the cause of the Civil War, the American founding as a real achievement by flawed men, communism's and Nazism's dead with the men who ordered it named, the Cold War as freedom against tyranny, and American wrongs told as plainly as the achievements.
- Every civilization is told as a full one, with its cruelties stated as plainly as Europe's.
- Religions are told as their followers know them.
- No sermon, no gore, no singular "they". A stem's word count is only a warning.

## What is built

**The curriculum map: 226 topics.** Sources: the Texas standards (K-3, 5, 8, US History, World History), California's (5-8 and 10), the Core Knowledge Sequence, the national C3 framework, and Massachusetts as a check.

| Grade | Topics | About the United States |
|---|---|---|
| 5th | 44 | 29 |
| 6th | 35 | 0 |
| 7th | 39 | 0 |
| 8th | 46 | 46 |
| 9th | 62 | 14 |

**The unit list, at two sizes** (below, tier by tier): 125 units for 1,000 questions, or 156 units for 1,250.

**What the old bank looks like beside it:**
- It is a world-history bank: about 14% of its 4,546 questions are about the United States.
- About 10% are about art, music and literature (Don Quixote, Van Gogh's ear, the Mona Lisa).
- About 550 questions belong to the science and philosophy banks (Newton, Darwin, Socrates, Stoicism), which now teach them.
- Its first rungs are not 5th-grade facts: John Locke's silver tube, El Cid's horse, the "War of the Rats".

## The pilot: five units, one a tier, through every step

| Tier | Unit | Why I chose it |
|---|---|---|
| T1 | The American Revolution | The core of 5th grade; carries the date 1776 and the shared fact about Jefferson |
| T2 | The Roman Republic | The ancient world; carries the date 44 BC |
| T3 | The Renaissance | Tests what "art as history" looks like |
| T4 | The Road to the Civil War | Tests the stance: slavery as the cause, in the seceding states' own words |
| T5 | Stalin's Soviet Union | Tests the stance: the dead counted, the men named |

55 questions, 11 a unit. All 55 pass the gates, and none was dropped.

- **The judges** sent back 19 of the first 54 questions: 1 high fault and 21 medium. Most were stems that gave themselves away. The high one keyed the closing date of a Copenhagen hotel, which no 9th grader is taught; the question now asks what Stalin's show trials rested on (confessions), and the hotel is in the stem.
- **The fact-checkers** confirmed every answer and found 9 errors and 6 doubtful points in stems and contexts. All are fixed. Examples:
  - The British soldiers of April 1775 set out from Boston by boat; they did not march out of it.
  - John Brown led 18 men into Harpers Ferry, not 21; three stayed behind.
  - Michelangelo first came to Rome in 1496, not for the pope's tomb.
- **The re-checkers** passed all 36 rewritten or new questions. I applied their three small precision notes afterwards.
- **The cold reader** answered all 55 questions from the cards alone.
- **The tone and moral-vision audit** cleared three units and sent back two. All its fixes are in. The two that mattered most:
  - The Stalin card opened with "millions of its people died". It now says that his orders killed them, and that his police shot the sixteen men of the 1936 trial.
  - The quotation from Alexander Stephens, the Confederate vice president, stopped just before he named slavery. It now runs on to "his natural and normal condition".

One gap in the tools: the test suite bans a bare year as an answer. If you allow dates, that test must learn your list when the bank ships. I have already taught the build's own gate.

## Your decisions (my recommendation first)

### 1. How big?
The map holds far more than the other subjects' maps did, and most of the overflow is in 9th grade: 62 topics, from the French Revolution to 11 September.

- **Recommended: 1,250 questions, with the extra 250 where the map is fullest.** T1 225, T2 200, T3 225, T4 250, T5 350. The tiers do not have to be equal. One effect to know: a tier is mastered only when every question in it is answered right in one run, so T5 would take longer to master than in the other rebuilt banks (350 against 200; the old bank's T5 has 778).
- **1,000, 200 a tier like the others.** It works for 5th to 8th grade by pairing topics (Ming China shares a unit with Tang and Song). At 9th it squeezes 62 topics into 25 units: the whole of the Second World War in Europe gets eight questions, Mao shares eight with Pol Pot, Korea gets two or three, and the home front, Japanese American internment, Watergate and Reagan's America are left out.
- **About 1,400.** 174 units, so nearly every topic gets its own. It costs about 40% more than 1,000, and the last 150 questions go mostly to smaller topics.

### 2. How much is about the United States?
- **Recommended: let the grades decide.** About two thirds of T1, none of T2 or T3, all of T4, about a quarter of T5. That is about 38% of the bank (it was 14%).
- The other choice: spread American history more evenly, for instance half of T4. That would break "tier = grade", because 8th grade is US history nearly everywhere.

### 3. May a question ask for a plain date?
- **Recommended: yes, for 22 dates only, each asked once.** The stem tells the event, and the four choices are far apart, so knowing the age is enough.
  - T1: 1492, 1607, 1620, 1776, 1787, 1861-1865, 7 December 1941, 1969
  - T2: 44 BC, AD 476
  - T3: 1066, 1215, 1453, 1517
  - T4: 1803, 1863
  - T5: 1789, 1914, 1917, 1939, 1945, 1989
- Everywhere else, time is asked as order: which came first, or what was happening at the same time.
- The other choices: no dates at all, or a longer list. Strike or add any you like.
- The pilot has two, so you can judge them: 1776 and 44 BC.

### 4. What happens to literature, art, music and film?
- **Recommended: keep a work only when it is history,** meaning it shows its age or it changed something. The Sistine ceiling stays (a pope ordered it), and so does Uncle Tom's Cabin (it helped bring on a war). Don Quixote's plot, Van Gogh's ear and Star Wars filmed at Tikal go. Star Wars fits trivia, where it can be moved later.
- The other choice: one arts unit a tier (Homer, Shakespeare, Beethoven, the Impressionists), about 40 questions, taken from the events.

### 5. Who owns what, where history meets the other banks?
- **Philosophy, science, geography:** they keep what they already teach (what a thinker argued, how a thing was discovered, where it lies). History asks what people did and what came of it.
- **Economics holds about 200 history questions** (Stalin's famine and terror, Mao, the Khmer Rouge, Weimar, the Berlin Wall). **Recommended: history takes the record of what happened, and economics, when you rebuild it, keeps why it failed.** Until then a few facts will be asked in both.
- **Shared bedrock facts.** Philosophy already asks who wrote the Declaration. **Recommended: history may ask such a fact too, at most two a unit,** and each one is listed. The game holds back a repeated fact only inside one subject, so a run could ask it once in philosophy and once in history. I would leave that as it is: it is rare, and hearing it twice does a kid no harm.
- **Theology:** history tells how a faith began and spread, as its followers tell it. Theology keeps beliefs, scriptures and rites.

### 6. Where do 1877-1914 and the last decades go?
- **Recommended: the Gilded Age, immigration, Jim Crow, the Progressives and 1898 at 8th grade** (California teaches most of this in 8th grade; Texas leaves it to high school), and **everything after 1914 at 9th**.
- **Recommended: the story stops at 11 September 2001.** Nothing later, and no sitting politician.

### 7. Where should the bank give no verdict?
`moral_vision.md` does not settle these. **Recommended: give each side's case by name, and never make either one the right answer.**
- Whether the atomic bombs were needed to end the war.
- Whether empire did more harm or good on balance (its massacres and its railways are both stated as facts).
- Who was most to blame for 1914.
- The Arab-Israeli wars.
- Whether the New Deal shortened the Depression.

Already settled by your earlier rulings, so not asked again: tier = school grade; word count only a warning; every unit has a teaching card; no singular "they"; BC and AD; the stances listed at the top.

If you answer these, the next step is the full build.

## Cost and time

Measured on the pilot: about 0.85M tokens and 26 agent-minutes a unit.

| | 1,000 questions | 1,250 questions | about 1,400 |
|---|---|---|---|
| Units left to build | 120 | 151 | 169 |
| Agent tokens | about 100M | about 130M | about 145M |
| Running time at three agents | about 17 hours | about 22 hours | about 24 hours |

Add a few hours to any of them for the full scopes, the audits by tier, the pick, the swap into the game and the serial test run. All agents are Opus, three at most, with no API spend. The pilot and the map took about 4.7M.


# The unit list

A draft: titles, map lines and contents only. Full scopes, and which old questions feed each unit, are written after Brandon answers. *(leans)* = the bank takes the side the record supports; *(no verdict)* = the views are given and none is keyed.


### T1: 5th grade

**In the bank at either size (25 units, 200 questions):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | Reading the Past |  | G5.1 | timelines, BC and AD, centuries, a letter or a diary against a story told later, what an artifact is |
| 2 | Pharaohs and Pyramids |  | G5.3, G5.2 | the Nile, pharaohs, pyramids, mummies, hieroglyphs, Tutankhamun, Cleopatra; next door, the first writing and Hammurabi's laws |
| 3 | The Ancient Greeks |  | G5.5 | Athens and its vote, Sparta, Marathon, the Olympics, Alexander |
| 4 | The Ancient Romans |  | G5.6 | legions, roads, the Colosseum, gladiators, Augustus, Pompeii, Latin's gifts (Caesar's death stays at T2) |
| 5 | China and the Silk Road |  | G5.11, G5.4 | the Great Wall, the clay army, silk, paper and gunpowder, Marco Polo, Genghis Khan, Zheng He |
| 6 | Vikings, Knights and Castles |  | G5.7, G5.8, G5.9 | longships, Leif Erikson, squires and knights, castles, monks' books, the Crusades named, the plague |
| 7 | The Maya, the Aztec and the Inca *(leans)* |  | G5.12 | pyramids and calendars, the city on a lake, Inca roads and rope bridges, Cortés and Pizarro |
| 8 | Explorers of the Wide World |  | G5.16, G5.15 | da Gama, Magellan's ship, Prince Henry, Drake and the Armada; the age of Leonardo and Gutenberg |
| 9 | The First Americans | US | G5.13 | the land bridge, Mesa Verde, Cahokia, the Iroquois league, the peoples of the Plains and the Northwest |
| 10 | Columbus and the Spanish *(leans)* | US | G5.17, G5.18 | 1492, the three ships, Ferdinand and Isabella, what he thought he had found, what followed for the Taíno; Ponce de León, de Soto, Hudson, Champlain |
| 11 | Jamestown and Plymouth | US | G5.19, G5.20 | 1607 and 1620, Roanoke's lost colony, John Smith, Pocahontas, the Mayflower Compact, Squanto, the 1621 feast |
| 12 | Life in the Thirteen Colonies *(leans)* | US | G5.21, G5.22 | William Penn, Roger Williams, apprentices, town meetings, tobacco; 1619 and the slave ships |
| 13 | The American Revolution | US | G5.23, G5.24, G5.25 | **pilot, written in full below** |
| 14 | The Constitution and the Bill of Rights | US | G5.26 | 1787, We the People, three branches, the First Amendment, Madison |
| 15 | The Famous Founders | US | G5.27, G5.29 | Washington's two terms, Franklin, John and Abigail Adams, Jefferson; the burning of the White House and the national anthem |
| 16 | The Way West | US | G5.28, G5.30 | Louisiana, Lewis and Clark and Sacagawea, Daniel Boone, the Alamo, the Oregon Trail, the Gold Rush, the Pony Express |
| 17 | Native Nations and the Moving Frontier *(leans)* | US | G5.31, G5.35 | Sequoyah's writing, the Trail of Tears, Tecumseh, Sitting Bull, Chief Joseph; cowboys and the Golden Spike |
| 18 | Harriet Tubman and the Fight Against Slavery *(leans)* | US | G5.32 | the Underground Railroad, Tubman, Frederick Douglass, Sojourner Truth, the cotton gin |
| 19 | Abraham Lincoln and the Civil War *(leans)* | US | G5.33, G5.34 | 1861-1865, the log cabin, Lee and Grant, Emancipation, Gettysburg, Ford's Theatre, Juneteenth |
| 20 | Inventors Who Changed Daily Life | US | G5.38 | Morse, Bell, Edison, the Wright brothers, Ford, George Washington Carver |
| 21 | People Who Changed Things for Others | US | G5.36 | Susan B. Anthony and the vote, Clara Barton, Jane Addams, Helen Keller, Dorothea Dix |
| 22 | America in Two World Wars *(leans)* | US | G5.40 | 7 December 1941, why Veterans Day is 11 November, Hitler, D-Day, Anne Frank, Rosie, the Navajo code talkers |
| 23 | Rosa Parks, Dr. King and Civil Rights *(leans)* | US | G5.41 | Jackie Robinson, Ruby Bridges, Montgomery, the March on Washington, the laws of 1964 and 1965 |
| 24 | To the Moon and After *(leans)* | US | G5.42, G5.44 | Sputnik, Glenn, Kennedy's promise, 1969, the Wall comes down, 11 September 2001 |
| 25 | Symbols, Songs and Holidays | US | G5.43 | the flag, the Liberty Bell, the Statue of Liberty, Memorial Day, Mount Rushmore, Thanksgiving's date |

**Added at 1,250 (3 more units, 225 questions in the tier):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | The First Cities |  | G5.2, G5.4 | Ur, cuneiform, the wheel, Hammurabi, the Indus cities, Ashoka (at 1,000: a few questions inside the Egypt unit) |
| 2 | Coming to America | US | G5.37 | the Irish famine, Ellis Island and Angel Island, Chinese railroad crews (at 1,000: waits for T4) |
| 3 | Hard Times and the Roosevelts | US | G5.39 | Teddy's bear and his parks, the crash of 1929, bread lines, fireside chats, Eleanor, Amelia Earhart (at 1,000: waits for T5) |

**Only at about 1,400:** The Golden Kingdoms of Africa; Samurai and Shoguns; The Vikings.

### T2: 6th grade

**In the bank at either size (25 units, 200 questions):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | Finding the Ancient World |  | G6.1 | digging by layers, the Rosetta Stone, Troy, Tutankhamun's tomb, Pompeii under ash, legends against finds |
| 2 | From Hunters to Farmers |  | G6.2, G6.3 | hand axes and fire, cave painters, Ötzi, the first crops and herds, Jericho and Çatalhöyük |
| 3 | Sumer and the First Cities |  | G6.4 | Uruk and Ur, ziggurats, cuneiform, the wheel, Sargon's empire |
| 4 | Babylon and Assyria |  | G6.5 | Hammurabi's laws in depth, the Assyrian war machine, Ashurbanipal's library, Nebuchadnezzar |
| 5 | The Pyramid Builders |  | G6.7 | the double crown, Djoser and Imhotep, Khufu, who really built them, the Sphinx |
| 6 | Life Along the Nile |  | G6.8 | scribes, farmers, mummies and why, hieroglyphs, women's rights at law, doctors |
| 7 | Egypt's Empire |  | G6.9 | Hatshepsut, Thutmose III, Akhenaten's one god, Ramesses and the first peace treaty we can read |
| 8 | Kush and Aksum |  | G6.10 | King Piye conquers Egypt, Meroë's iron, Queen Amanirenas and Augustus's buried head, Ezana |
| 9 | Ancient Israel *(leans)* |  | G6.11, G6.12 | one God, David and Solomon, the exile in Babylon, Cyrus's decree, the Maccabees, Masada, the scattering |
| 10 | The Persian Empire |  | G6.13 | Cyrus, Darius, the Royal Road, satraps, tolerance as policy |
| 11 | Ancient India |  | G6.14, G6.15 | Harappa's drains, the Vedic age, the Buddha's life, Ashoka after Kalinga |
| 12 | China's First Dynasties |  | G6.17 | oracle bones, bronze, the Mandate of Heaven, the Warring States |
| 13 | The First Emperor *(leans)* |  | G6.18 | Qin Shi Huang: one script, the wall, the clay army, burned books |
| 14 | The Han and the Silk Road |  | G6.19, G6.20 | Wudi, Sima Qian, the examinations, paper, Zhang Qian, silk in Rome |
| 15 | Minoans, Mycenaeans and Troy |  | G6.21 | Knossos, bull-leapers, Mycenae's gold mask, the Trojan War in legend and in the ground, Greece's lost writing |
| 16 | How Athens Came to Govern Itself *(leans)* |  | G6.22 | Draco, Solon, Cleisthenes, juries, ostracism, who had no vote |
| 17 | Sparta *(leans)* |  | G6.23 | the agoge, two kings, the helots, Spartan women |
| 18 | The Persian Wars |  | G6.24 | Marathon, Thermopylae, Themistocles and the wooden walls, Salamis, Plataea |
| 19 | Athens from Glory to Defeat |  | G6.25, G6.26 | Pericles, the Parthenon's money, the plague, Sicily, the trial of the generals, Sparta's victory |
| 20 | Alexander the Great |  | G6.27 | Philip, Bucephalus, Gaugamela, the march to India, Alexandria, the kingdoms after him |
| 21 | The Roman Republic *(leans)* |  | G6.28, G6.29, G6.30 | **pilot, written in full below** |
| 22 | Augustus and the Roman Peace |  | G6.31 | Actium and Cleopatra, the first emperor, Nero, Trajan, Hadrian's Wall, Marcus Aurelius as a ruler |
| 23 | How the Romans Lived and Built *(leans)* |  | G6.32 | roads, aqueducts, concrete, the Colosseum, Pompeii's last day, slaves and freedmen, law |
| 24 | Rome and the First Christians *(leans)* |  | G6.33 | Pilate, Paul's journeys, Nero's blame, the martyrs, Constantine, Theodosius |
| 25 | The Fall of Rome *(no verdict)* |  | G6.34 | Diocletian, Constantinople, Alaric, Attila, AD 476, why Rome fell (the views, no verdict) |

**Added at 1,250:** nothing; this tier stays at 200.

**Only at about 1,400:** The First Farmers; The Phoenicians; Ashoka and the Guptas; The Silk Road; The Peloponnesian War; The First Civilizations of the Americas.

### T3: 7th grade

**In the bank at either size (25 units, 200 questions):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | Whom to Believe |  | G7.1 | chronicles and who paid for them, the Bayeux Tapestry, the Domesday Book, a forged gift exposed |
| 2 | Byzantium |  | G7.2 | Justinian and Theodora, Hagia Sophia, the law code, Greek fire, the split of 1054 |
| 3 | The Rise of Islam *(leans)* |  | G7.3 | Muhammad's life as Muslims tell it, the Hijra, the caliphs, the conquests, Karbala |
| 4 | Baghdad and Córdoba *(leans)* |  | G7.4, G7.5 | the House of Wisdom, Harun al-Rashid, the Mongols in 1258, Muslim Spain, 1492 in Granada |
| 5 | The Empires of West Africa |  | G7.6 | Ghana's gold tax, Sundiata, Mansa Musa, Timbuktu, Askia, Morocco's guns |
| 6 | China from Tang to Ming |  | G7.8, G7.10 | Wu Zetian, the examinations, paper money, foot-binding, the Forbidden City, Zheng He |
| 7 | The Mongols *(leans)* |  | G7.9 | Temujin, the horse archers, Baghdad, Kublai Khan, the divine wind, the safe roads |
| 8 | Samurai and Shoguns |  | G7.11, G7.12 | Prince Shotoku, Lady Murasaki, Yoritomo, the three unifiers, the closed country; Korea's King Sejong |
| 9 | The Gunpowder Empires |  | G7.14, G7.13 | 1453, Mehmed's ships over land, janissaries, Suleiman, Babur, Akbar, the Taj Mahal |
| 10 | Europe after Rome |  | G7.15 | Clovis, Benedict's monks, Charles Martel, Charlemagne, the Vikings, Alfred |
| 11 | Lords, Serfs and Townspeople |  | G7.16, G7.22 | fiefs, the manor, knighthood, guilds, town air makes free, the Hanse |
| 12 | The Church and the Kings *(leans)* |  | G7.17 | Canossa, Becket, Francis, the cathedrals, the universities, heresy trials |
| 13 | The Crusades *(leans)* |  | G7.18 | Clermont, the Rhineland murders, 1099, Saladin and Richard, 1204, both sides' courage and killing |
| 14 | England Learns to Bind Its Kings *(leans)* |  | G7.19 | 1066, juries, 1215, Simon de Montfort, the first parliaments |
| 15 | Plague and the Hundred Years' War *(leans)* |  | G7.20, G7.21 | Caffa, the dead by the third, the Jews blamed, the peasants' rising, Crécy, Joan of Arc |
| 16 | The Aztec and the Inca *(leans)* |  | G7.25, G7.26 | Tenochtitlan, floating gardens, tribute and sacrifice, Pachacuti, knotted cords, the road runners |
| 17 | The Renaissance |  | G7.27, G7.28 | **pilot, written in full below** |
| 18 | The Reformation and the Wars of Religion *(leans)* |  | G7.29, G7.30 | 1517, Worms, the vernacular Bible, Calvin, Loyola, Trent, St. Bartholomew's Day, the peace of 1648 |
| 19 | Tudor England |  | G7.31 | Henry VIII's break, Thomas More, Mary, Elizabeth, the Armada, Shakespeare's London |
| 20 | The Voyages |  | G7.32 | Dias, Columbus's sums, da Gama, Tordesillas, Magellan and Elcano |
| 21 | The Conquest of the Americas *(leans)* |  | G7.33, G7.34 | Cortés, Malintzin, Tlaxcala, Pizarro's ransom, smallpox, Las Casas, the great exchange |
| 22 | The Atlantic Slave Trade *(leans)* |  | G7.35 | told whole: who captured, sold, carried, bought and resisted, with the count |
| 23 | New Science, New Ideas *(leans)* |  | G7.36, G7.39 | Copernicus's last book, Galileo on trial, the Royal Society, the Encyclopedia, coffeehouses and salons (the deeds: the science and the arguments belong to those banks) |
| 24 | King against Parliament *(leans)* |  | G7.37 | the Gunpowder Plot, Charles I on the scaffold, Cromwell, the plague and the fire, 1688 |
| 25 | The Absolute Kings *(leans)* |  | G7.38, G7.23 | Louis XIV and Versailles, Peter the Great, Frederick, Maria Theresa, Catherine, Ivan before them |

**Added at 1,250 (3 more units, 225 questions in the tier):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | The Hundred Years' War and Joan of Arc |  | G7.21 | its own unit; at 1,000 it shares one with the plague |
| 2 | The Wars of Religion *(no verdict)* |  | G7.30 | its own unit; at 1,000 it shares one with Luther |
| 3 | The Maya |  | G7.24 | Tikal, the glyphs and who cracked them, the empty cities (at 1,000: T1 only) |

**Only at about 1,400:** Ming China; The Swahili Coast and Great Zimbabwe; Mughal India.

### T4: 8th grade

**In the bank at either size (25 units, 200 questions):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | Reading the Founding Papers *(leans)* | US | G8.1, G8.11 | the Declaration line by line, what Congress cut, a newspaper's slant, photographs, tales made up later (the cherry tree) |
| 2 | The Colonies Learn to Govern Themselves *(leans)* | US | G8.2, G8.3, G8.4, G8.5 | the House of Burgesses, Winthrop, Penn, Oglethorpe, Zenger's trial, Salem |
| 3 | Slavery in the Colonies *(leans)* | US | G8.7 | the laws of 1662 and 1705, Stono, Phillis Wheatley, the first abolition in the North |
| 4 | From Protest to Rebellion | US | G8.8, G8.9 | the French and Indian War's bill, boycotts, the Massacre and John Adams's defense, Common Sense |
| 5 | How the Revolution Was Won | US | G8.12, G8.10 | Bunker Hill, Knox's cannon, Saratoga, von Steuben, Arnold, the Black soldiers, Treaty of Paris |
| 6 | The Constitutional Convention *(leans)* | US | G8.13, G8.14 | Shays, the shut windows, the Great Compromise, three-fifths, who would not sign |
| 7 | The Bill of Rights and How It Works *(leans)* | US | G8.15, G8.16 | ratification, checks and balances in real events, the ten amendments |
| 8 | Washington, Hamilton and the New Government | US | G8.17 | the cabinet, the bank and the debt, the Whiskey Rebellion, two terms |
| 9 | Adams, Jefferson and John Marshall | US | G8.18, G8.19 | 1800, 1803, the Sedition Act, Marbury, Louisiana, Lewis and Clark |
| 10 | The War of 1812 and Andrew Jackson | US | G8.20, G8.21 | impressment, Tecumseh, New Orleans, the Monroe Doctrine, nullification, the bank war |
| 11 | The Trail of Tears *(leans)* | US | G8.22 | the Cherokee republic, Worcester v. Georgia, Ross and Ridge, the march, the Seminoles |
| 12 | Factories, Canals and Railroads *(leans)* | US | G8.23, G8.24 | Slater, the Lowell girls, the Erie Canal, Morse, the Irish and the Germans and those who feared them |
| 13 | Reformers and Seneca Falls | US | G8.25, G8.26 | Finney, temperance, Horace Mann, Dorothea Dix, the Declaration of Sentiments |
| 14 | Slavery and the Abolitionists *(leans)* | US | G8.28, G8.29 | King Cotton, the trade in families, Nat Turner, Garrison, Douglass, Tubman, the Grimkés |
| 15 | Texas, Mexico and the Trails West *(leans)* | US | G8.30, G8.31 | Austin, the Alamo, Polk, the Donner Party, the Mormons, 1849, what became of California's peoples |
| 16 | The Road to the Civil War *(leans)* | US | G8.32 | **pilot, written in full below** |
| 17 | The Civil War to Gettysburg | US | G8.33 | Bull Run, the ironclads, Antietam, Lee and Jackson, Vicksburg, Gettysburg |
| 18 | Emancipation to Appomattox *(leans)* | US | G8.34, G8.35 | 1863, the 54th Massachusetts, Sherman, the 13th Amendment, Appomattox, Booth |
| 19 | Reconstruction *(leans)* | US | G8.36 | the Freedmen's Bureau, three amendments, Hiram Revels, the Klan and Grant's answer, 1877 |
| 20 | Jim Crow and Those Who Fought It *(leans)* | US | G8.37 | Plessy, poll taxes, Ida B. Wells, Washington and Du Bois, the NAACP |
| 21 | The Last Frontier *(leans)* | US | G8.38, G8.39 | the railroad race, homesteads, cattle drives, Sand Creek, Little Bighorn, Chief Joseph, Wounded Knee |
| 22 | Tycoons and Workers *(no verdict)* | US | G8.40, G8.42 | Carnegie, Rockefeller, Boss Tweed, Homestead, Haymarket, child labor's photographs |
| 23 | Ellis Island and the New City *(leans)* | US | G8.41, G8.43 | steerage, tenements, Riis, Jane Addams, Edison's lights, the Exclusion Act |
| 24 | The Progressives and the Farmers' Revolt *(leans)* | US | G8.44, G8.45 | the Populists, Tarbell, Sinclair, Roosevelt's trusts and forests, Wilson |
| 25 | America Overseas *(leans)* | US | G8.46 | Hawaii's queen, the Maine, the Philippines' war, the Panama Canal |

**Added at 1,250 (6 more units, 250 questions in the tier):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | New England and the Puritans *(leans)* | US | G8.3, G8.6 | its own unit, with the Great Awakening; at 1,000 it is two or three questions |
| 2 | People of the Revolution | US | G8.10 | Attucks, Mercy Warren, Peter Salem, Haym Salomon, the Oneida, the loyalists; at 1,000 two or three questions |
| 3 | Andrew Jackson's America | US | G8.21 | its own unit; at 1,000 it shares one with 1812 |
| 4 | The Irish, the Germans and the Know-Nothings *(leans)* | US | G8.24 | its own unit; at 1,000 two questions |
| 5 | Railroads, Ranches and Farms | US | G8.38, G8.44 | its own unit; at 1,000 it shares one with the Plains wars |
| 6 | The Workers and Their Unions *(no verdict)* | US | G8.42 | its own unit; at 1,000 it shares one with the tycoons |

### T5: 9th grade

**In the bank at either size (25 units, 200 questions):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | How We Know the Recent Past *(leans)* |  | G9.1 | archives opened after 1991, orders with signatures, counting the dead, testimony, denial and how it fails |
| 2 | The French Revolution *(leans)* |  | G9.2, G9.3, G9.4 | 1789, the three Estates, the Bastille, the Terror, Napoleon |
| 3 | Haiti and Latin America Go Free *(leans)* |  | G9.6, G9.7 | Toussaint, Dessalines, Hidalgo, Bolívar, San Martín |
| 4 | The Industrial Revolution |  | G9.8, G9.9 | why Britain, Watt, the mills, Stephenson, the children's inquiry of 1842 |
| 5 | Ending the Slave Trade *(leans)* |  | G9.10 | Somerset, Clarkson's box, Wilberforce, Equiano, the navy's patrol, Brazil in 1888 |
| 6 | The Road to 1914 *(no verdict)* |  | G9.16, G9.11, G9.5 | 1914, Italy and Germany made, Bismarck, the alliances, Sarajevo (who was most to blame: the views, no verdict) |
| 7 | The Scramble for Africa *(leans)* |  | G9.15 | the Berlin Conference, Leopold's Congo and those who exposed it, Isandlwana, Adwa |
| 8 | China, Japan and the West *(leans)* |  | G9.13, G9.14 | Commissioner Lin, the Taiping, the Boxers, Perry, Meiji, Tsushima |
| 9 | India from the Company to Freedom *(no verdict)* |  | G9.12, G9.44 | Clive, 1857, Amritsar, the Salt March, Partition |
| 10 | The First World War |  | G9.17, G9.18 | trenches, Verdun, the Somme, Gallipoli, the Zimmermann telegram, the armistice, influenza |
| 11 | The Peace That Failed *(leans)* |  | G9.20, G9.19 | the Armenian genocide, the Fourteen Points, Versailles, the League, the new map |
| 12 | Lenin and the Russian Revolution *(leans)* |  | G9.21, G9.22 | 1917, Rasputin, the sealed train, the Cheka, the Tsar's children, Kronstadt |
| 13 | Stalin's Soviet Union *(leans)* |  | G9.23 | **pilot, written in full below** |
| 14 | Boom, Crash and New Deal *(no verdict)* | US | G9.24, G9.26, G9.25 | Prohibition, Lindbergh, Harlem, 1929, the Dust Bowl, Roosevelt and his critics |
| 15 | Mussolini and Hitler Take Power *(leans)* |  | G9.28, G9.27 | the march on Rome, 1923, the Reichstag fire, the Enabling Act, Nuremberg, Kristallnacht, Franco |
| 16 | The War against Hitler *(leans)* |  | G9.30, G9.31, G9.32, G9.33 | 1939, Munich, the pact, Dunkirk, the Blitz, Stalingrad, D-Day, Berlin |
| 17 | The War against Japan *(no verdict)* | US | G9.34, G9.29, G9.38 | Nanjing, Bataan, Midway, Iwo Jima, 1945, Hiroshima (needed or not: the views, no verdict) |
| 18 | The Holocaust *(leans)* |  | G9.35, G9.36 | six million, by whom and how it was ordered; Wannsee, the Warsaw rising, the rescuers, Nuremberg |
| 19 | The Iron Curtain *(leans)* |  | G9.39, G9.40, G9.42 | Fulton, the Marshall Plan, the airlift, Korea, Hungary, the Berlin Wall goes up |
| 20 | Cuba, Vietnam and the Bomb *(leans)* |  | G9.43, G9.52 | Castro, thirteen days in October, the men who did not fire, Tonkin, Tet, Saigon's fall |
| 21 | Mao and Pol Pot *(leans)* |  | G9.41, G9.54, G9.59 | the Great Leap's famine, the Red Guards, Year Zero, Tiananmen |
| 22 | Africa after Empire *(leans)* |  | G9.45, G9.46, G9.60 | Nkrumah, Kenya, Mandela and de Klerk, Rwanda |
| 23 | Israel, Iran and the Middle East *(no verdict)* |  | G9.47, G9.48 | Balfour, 1948, 1967, Sadat in Jerusalem, Mosaddegh, Khomeini, the Gulf War |
| 24 | The Civil Rights Movement *(leans)* | US | G9.50, G9.51 | Truman's order, Brown, Emmett Till, Birmingham, Selma, the acts of 1964 and 1965 |
| 25 | The Year the Wall Fell *(leans)* |  | G9.57, G9.58 | 1989, John Paul II, Walesa, Reagan, Havel, Gorbachev, Yeltsin on the tank |

**Added at 1,250 (19 more units, 350 questions in the tier):**

| # | Unit | US | Map lines | What it holds |
|---|---|---|---|---|
| 1 | The Terror and Napoleon *(leans)* |  | G9.3, G9.4 | split from the French Revolution |
| 2 | Life in the Factory Age *(no verdict)* |  | G9.9 | split from the Industrial Revolution |
| 3 | Italy and Germany Made |  | G9.11, G9.5 | split from the road to 1914 |
| 4 | Japan Remakes Itself |  | G9.14 | split from China |
| 5 | The Armenian Genocide and the End of the Ottomans *(leans)* |  | G9.19 | split from the peace |
| 6 | Lenin's State *(leans)* |  | G9.22 | split from the Revolution: the Red Terror and the first camps |
| 7 | The Great Migration and Harlem *(leans)* | US | G9.25 | at 1,000: one or two questions |
| 8 | Mussolini, Franco and Spain *(leans)* |  | G9.27 | split from Hitler |
| 9 | Japan's War in Asia *(leans)* |  | G9.29 | Manchuria, Nanjing, Unit 731: split from the Pacific war |
| 10 | Stalingrad and the War in the East *(leans)* |  | G9.32 | split from the war against Hitler |
| 11 | Rescuers, Resisters and Nuremberg *(leans)* |  | G9.36 | split from the Holocaust |
| 12 | America's Home Front *(leans)* | US | G9.37 | war work, the internment of Japanese Americans, the Tuskegee airmen, the code talkers (at 1,000: left out) |
| 13 | The Atomic Bomb *(no verdict)* | US | G9.38 | split from the Pacific war |
| 14 | Korea, North and South *(leans)* |  | G9.42 | split from the iron curtain |
| 15 | Vietnam *(leans)* | US | G9.52 | split from Cuba |
| 16 | Cambodia under the Khmer Rouge *(leans)* |  | G9.54 | split from Mao |
| 17 | Birmingham to Selma *(leans)* | US | G9.51 | split from the civil rights movement |
| 18 | America from Kennedy to Reagan *(no verdict)* | US | G9.53, G9.49, G9.56 | Dallas, the Great Society, Watergate, Reagan (at 1,000: left out) |
| 19 | The Road to September 11 *(leans)* | US | G9.62 | Afghanistan, al-Qaeda, the day (at 1,000: T1 only) |

**Only at about 1,400:** Latin America in the Twentieth Century; America in the First World War; Behind the Iron Curtain; Apartheid; Rwanda and Srebrenica; How the World Was Wired Together.


# The pilot, in full


## Pilot T1 (5th grade): The American Revolution

Shape: story. Names: George Washington, King George III, Paul Revere, Thomas Jefferson, Benjamin Franklin, Lexington, Concord, Boston Tea Party, Declaration of Independence, Delaware River, Trenton, Valley Forge, Yorktown, Cornwallis, Lafayette, Betsy Ross, Continental Army, redcoats, Stamp Act. Curriculum map: **G5.23** The quarrel with Britain: the French and Indian War, where young George Washington first fought, left Britain with land and debt; Parliament in London taxed the colonists on stamps, paint, paper and tea though they had no member there ('No taxation without representation'); the Sons of Liberty and Samuel Adams; boycotts, with the Daughters of Liberty spinning their own cloth; redcoats in Boston and the Boston Massacre of 1770, where Crispus Attucks died; Patrick Henry's 'Give me liberty, or give me death!'; **G5.24** The American Revolution: the Boston Tea Party (December 1773); Paul Revere and the riders of 18 April 1775; the first shots at Lexington and Concord; George Washington at the head of the Continental Army; his crossing of the icy Delaware on Christmas night 1776 to surprise the Hessians at Trenton; the hungry winter at Valley Forge; help from France, from Lafayette and von Steuben; Deborah Sampson, who fought dressed as a man; Benedict Arnold the traitor; and Lord Cornwallis's surrender at Yorktown in 1781; **G5.25** The Declaration of Independence and the Fourth of July: the Second Continental Congress in Philadelphia, Thomas Jefferson as its writer with Franklin and John Adams helping, 'all men are created equal' and 'life, liberty and the pursuit of happiness', the list of the king's wrongs, John Hancock's huge signature, and the Liberty Bell. Congress adopted it on July 4, 1776, the nation's birthday; most signed in August. The words promised more than the country then gave: slaves and women were left out.

Written 11; judge: {'ok': 8, 'revise': 3}; fact-check: {'ok': 9, 'error': 2}; revised 6, added 0, dropped 0; **11 kept** (final).

**1.** Colonists climbed aboard three ships in Boston Harbor one December night in 1773 and dumped more than 300 chests of tea into the water. They had been angry with Parliament in London since the Stamp Act of 1765, and by then the quarrel had its own rallying cry. What was the cry?

- Don't tread on me
- Victory or death
- Give me liberty, or give me death
- **No taxation without representation** (answer)

*After the answer:* The Stamp Act taxed newspapers and legal papers, and the cheap tea carried a tax too. The colonists elected no one to Parliament, so they said it had no right to tax them. That night is now called the Boston Tea Party, and the other three sayings came later, in 1775 and 1776.

**2.** Two friends rowed a Boston silversmith across the Charles River on the night of April 18, 1775. He borrowed a horse on the far side and gave the alarm at almost every house along the road: British soldiers were marching. William Dawes carried the same warning by another road. Who was the silversmith?

- **Paul Revere** (answer)
- Samuel Adams
- Patrick Henry
- Ethan Allen

*After the answer:* Paul Revere reached Lexington about midnight and warned Samuel Adams and John Hancock. He called the soldiers "the Regulars"; the famous shout "The British are coming!" is a later legend. A British patrol caught him before he could reach Concord.

**3.** About 700 British soldiers set out from Boston in the dark in April 1775 to seize guns and powder that the colonists had stored. Local men with muskets stood in their way, and the first shots of the Revolutionary War were fired. The fighting began in one town and spread to a second that same morning. Which two towns were they?

- **Lexington and Concord** (answer)
- Salem and Plymouth
- Worcester and Springfield
- Trenton and Princeton

*After the answer:* The soldiers crossed the Charles River in boats and marched through the night. The first shots rang out at Lexington about five in the morning, and no one knows which side fired first; then colonists fought the soldiers at Concord's North Bridge. Trenton and Princeton were battles later in the war.

**4.** The Continental Congress needed one man to lead its new army in June 1775. The man it chose stood up and said, "I do not think myself equal to the Command I am honored with." He led that army for the next eight years, until the war was won. Who was he?

- Benjamin Franklin
- John Hancock
- **George Washington** (answer)
- Thomas Jefferson

*After the answer:* George Washington of Virginia took command of the Continental Army in 1775 and led it until 1783. He turned down a salary and asked only for his expenses. Hancock, Jefferson and Franklin served the new country in other ways, not at the head of its army.

**5.** Congress asked five of its members to explain to the world why the colonies were breaking away from Britain. The five picked one man among them to do the writing, and he had a draft ready within seventeen days. Congress made changes and approved it as the Declaration of Independence. Who wrote that draft?

- Benjamin Franklin
- **Thomas Jefferson** (answer)
- John Hancock
- John Adams

*After the answer:* Thomas Jefferson of Virginia wrote the draft. Benjamin Franklin and John Adams were on the same committee and suggested changes. John Hancock, the president of Congress, is remembered for his big signature, not for the writing.

**6.** The Continental Congress met in Philadelphia on the fourth of July and approved the Declaration of Independence, which said the thirteen colonies were now free states. Americans still watch fireworks on that day every summer. In which year did Congress approve it?

- 1620
- 1492
- 1861
- **1776** (answer)

*After the answer:* Congress approved the Declaration on July 4, 1776, and most of its members signed it about a month later, on August 2. Columbus sailed in 1492, the Mayflower came in 1620, and the Civil War began in 1861.

**7.** The Declaration of Independence gives a long list of complaints, and one after another begins with the words "He has." One says, "He has plundered our seas, ravaged our Coasts, burnt our towns, and destroyed the lives of our people." Who was "He"?

- General Cornwallis
- **King George III** (answer)
- King Louis XVI
- General Howe

*After the answer:* The colonists were breaking away from their own king, George III of Great Britain, so they blamed him for one wrong after another. Howe and Cornwallis were generals in his army. Louis XVI was the king of France, who took the American side.

**8.** The British had driven George Washington's army out of New York and chased it through New Jersey by the second winter of the war. On the morning after Christmas the Americans surprised the Hessians, German soldiers hired by Britain, in the town of Trenton and captured about 900 of them. What had Washington's men done in the night to get there?

- Climbed a snowy pass in the Appalachians
- **Crossed the icy Delaware River in boats** (answer)
- Marched over the frozen Hudson River
- Marched through snow from Valley Forge

*After the answer:* About 2,400 men crossed the Delaware on Christmas night in 1776, among chunks of floating ice, in sleet and hail. They then marched about nine miles to Trenton and won the victory the tired army badly needed.

**9.** George Washington's soldiers built log huts for themselves and lived in them through the winter of 1777 to 1778. Meat ran out for days at a time, close to 3,000 men lacked the clothes to do their duty, and sickness killed nearly 2,000. What was this winter camp called?

- Saratoga
- Bunker Hill
- **Valley Forge** (answer)
- Morristown

*After the answer:* The army camped at Valley Forge, Pennsylvania, from December 1777 to June 1778 while the British held Philadelphia, about 18 miles away. Sickness killed far more men there than the cold did. Morristown, in New Jersey, was a winter camp in other years.

**10.** Lord Cornwallis and his British army were trapped at Yorktown, Virginia, in the fall of 1781. George Washington's army closed in by land beside thousands of soldiers from a friendly country, and that country's warships blocked the way out by sea. Cornwallis gave up, and the last big land battle of the war was over. Which country sent those soldiers and ships?

- The Netherlands
- Russia
- **France** (answer)
- Spain

*After the answer:* Congress had sent Benjamin Franklin to Paris to ask for help, and France joined the war as America's ally in 1778. Spain was fighting Britain by 1781 too, but it had no soldiers or ships at Yorktown.

**11.** Betsy Ross sewed flags in Philadelphia during the Revolution. A famous story says that George Washington came to her shop and asked her to make the first American flag. Who first told that story to the public?

- Washington himself, in a wartime letter
- A newspaper writer, soon after the war
- A schoolbook writer, fifty years later
- **Her grandson, almost a century later** (answer)

*After the answer:* William Canby told his grandmother's story in a talk in 1870, almost a century after the Revolution. No paper from Washington's time backs it up, so historians call it a legend. Records do show that Pennsylvania's navy paid her for flags in 1777.

**What the judge and the fact-check changed:**

- Judge low (clarity): the closer leaned on the choices and the Stamp Act was never explained. The closer now asks for the cry itself; the context says what the Stamp Act taxed (F4).
- Fact-check error: they left Boston by boat, not on the march ('set out from Boston'). Judge medium (tell): the dead pair Saratoga and Yorktown is now Worcester and Springfield, two Massachusetts towns (Worcester held colonists' ammunition); context trimmed to match.
- Judge low (clarity, fact): 'the other four' came before the one man was set apart, and Congress did not name the paper so much as approve it. Both reworded; same key, same twin.
- Judge medium (core): the Delaware is now named in the key, and every choice names a real place. Judge low (voice): the stem says the British drove the army out.
- Fact-check error: bigger sea battles came later (the Saintes, 1782), so it now says 'the last big land battle' (F24). Judge low: 'The Netherlands' capitalised.
- Judge medium (tell): the key was the only teller who was not there, and the longest choice. Now four tellers, each with a time, two early and two late, close in length, the key the shortest. Judge low: 'very first' cut.

**The teaching card** (725 words; the player opens it with C):

> About 250 years ago, Britain ruled thirteen colonies on the east coast of North America. A colony is a place ruled by a country far away. The people of these colonies, the colonists, had a British king and lived under British laws. Then they quarreled with Britain, fought it for eight years and won. That war, the American Revolution, made the United States.
>
> The quarrel was about taxes. Parliament, the lawmakers in London, passed the Stamp Act in 1765. It taxed the colonists' newspapers and legal papers. But the colonists elected no one to Parliament, so they said that no one there spoke for them, or represented them. They said Parliament had no right to tax them, and by 1773 their cry was "No taxation without representation." Tea was taxed too. That December a crowd in Boston boarded the tea ships and threw all the tea overboard. We call that night the Boston Tea Party.
>
> The war began in April 1775. British soldiers left Boston at night to take the colonists' store of guns and powder. Paul Revere, a silversmith (someone who makes things out of silver), got across the river ahead of them and rode through the dark, warning people that the soldiers were coming. William Dawes rode too, on a different road. A later legend has Revere shouting, "The British are coming!" What he really said was that the Regulars, the king's soldiers, were coming out. The first shots of the war rang out at Lexington about five in the morning, and no one knows which side fired first. Then the soldiers marched on to Concord, and the colonists fought them there at the North Bridge.
>
> The colonies had sent men to a meeting in Philadelphia called the Continental Congress. In June 1775 Congress picked George Washington of Virginia to be the general of its army. He told Congress that he did not feel good enough for the job, and he would not take any pay. He stayed with the army until the war ended in 1783.
>
> By the summer of 1776 Congress was ready to break away from Britain. It asked a group of five men to write down the reasons. The others in the group wanted Thomas Jefferson of Virginia to do the writing, so the first draft of the Declaration of Independence is his. Congress changed some parts. Then, on July 4, 1776, Congress approved the Declaration, and that is why Americans celebrate the Fourth of July. The Declaration lists wrong after wrong, and most of the lines start with "He has." "He" is King George III, the colonists' own king, whom they were leaving.
>
> At first the war went badly. The British beat Washington in New York and chased his tired army across New Jersey. On Christmas night in 1776, Washington took about 2,400 men over the Delaware River in boats, through sleet, hail and chunks of floating ice. Then they marched nine miles to the town of Trenton. There they surprised the Hessians, German soldiers who were paid to fight for Britain, and took about 900 prisoners. The army badly needed that win.
>
> A year after Trenton, the army spent a hard winter at Valley Forge, Pennsylvania, while the British held Philadelphia, about 18 miles away. The men lived in log huts they built themselves, and they ran short of meat and clothes. Sickness took almost 2,000 lives, many more than the cold did.
>
> Congress sent Benjamin Franklin to Paris to ask for help, and in 1778 France joined the war on America's side. At Yorktown, Virginia, in 1781, soldiers from France fought next to Washington's men, and French warships kept the British from getting away by sea. Spain was at war with Britain too, but it had no soldiers or ships at Yorktown. The British general there, Lord Cornwallis, surrendered his whole army. No big land battle came after that.
>
> One famous story from the war is a legend, a story that no one can prove. Betsy Ross really did sew flags in Philadelphia, and records show that Pennsylvania's navy paid her for some in 1777. But no paper from that time says that Washington asked her for the first American flag. Her grandson, William Canby, was the first to tell people that story, in a talk he gave in 1870, almost a century after the Revolution.


## Pilot T2 (6th grade): The Roman Republic

Shape: story. Names: Romulus, Remus, Tarquin, consul, Senate, tribune, patricians, plebeians, Twelve Tables, Cincinnatus, Hannibal, Scipio, Carthage, Punic Wars, Spartacus, Julius Caesar, Pompey, Rubicon, Ides of March, Brutus. Curriculum map: **G6.28** The Roman Republic's founding and government: the legend of Romulus and Remus; the last king, Tarquin the Proud, driven out about 509 BC; two consuls with one-year terms, each able to say veto ('I forbid'); the Senate; plebeians who walked out until they won tribunes; the Twelve Tables, laws posted for all to read; Cincinnatus, who took total power, won, and went back to his plow in about two weeks; and how Rome bound Italy to it with roads and citizenship. What the American founders borrowed; **G6.29** Rome against Carthage, the three Punic Wars: a city of farmers that taught itself to fight at sea; Hannibal, who led an army and elephants over the Alps in 218 BC and destroyed a far larger Roman army at Cannae; Fabius, who won by delay; Scipio, who took the war to Africa and won at Zama in 202 BC; and the Third War, when the Romans burned Carthage and sold its people in 146 BC, the same year they sacked Corinth. Conquest filled Italy with slaves and ruined small farmers; **G6.30** How the Republic died: the Gracchus brothers, killed for giving land to the poor; Marius's paid soldiers and Sulla's lists of men to be killed; Spartacus and the slave revolt of 73-71 BC; Pompey, Crassus and Julius Caesar; Caesar's conquest of Gaul; the Rubicon, 49 BC; dictator for life; his murder by Brutus, Cassius and other senators on the Ides of March, 44 BC; then Octavian against Antony and Cleopatra, and Actium, 31 BC.

Written 11; judge: {'ok': 9, 'revise': 2}; fact-check: {'ok': 9, 'error': 1, 'uncertain': 1}; revised 5, added 0, dropped 0; **11 kept** (final).

**1.** The Romans told a legend about how their city began. A king had the baby twins Romulus and Remus thrown into the river Tiber, but the water left them on the bank, crying. An animal came and fed them her milk until a shepherd found them. What kind of animal was she?

- A bear
- A goat
- **A wolf** (answer)
- A deer

*After the answer:* In the legend the she-wolf saved the twins, and Romulus grew up to found Rome and give it his name. The Romans wrote the story down centuries later. Archaeologists have found the remains of simple huts from the 700s BC on one of Rome's hills, but nothing that proves Romulus was real.

**2.** The Romans drove out Tarquin the Proud, their last king, about 509 BC, and swore that no man would ever be king of Rome again. Somebody still had to lead the army and run the city. Who did that in the new republic?

- Three consuls, elected for one year
- **Two consuls, elected for one year** (answer)
- Two consuls, elected for five years
- Three consuls, elected for five years

*After the answer:* Two consuls shared the king's old power, and each could stop the other. After a year both had to step down, so no man held the power for long. The Romans even named each year after its two consuls.

**3.** About 300 men sat in Rome's Senate. They advised the consuls, watched over the city's treasury and dealt with foreign kings. How long did a senator usually keep his seat?

- For one year
- For ten years
- Until he turned sixty
- **For life** (answer)

*After the answer:* Senators served for life, unless they were thrown out for bad conduct. Consuls came and went, but the same senators stayed on to guide Rome. The city's old motto names the Senate first: the Senate and the People of Rome.

**4.** Rome's patricians, the noble families, once held all the high offices, and a common man, a plebeian, could be locked up for his debts. The plebeians won officers of their own, called tribunes, about 494 BC. How did they make the patricians agree, as the Roman historian Livy tells it?

- **They left Rome and camped on a hill** (answer)
- They burned down the Senate's hall
- They held the consuls' sons hostage
- They paid the nobles a yearly tax

*After the answer:* Rome could not fill its army without the plebeians, so the patricians had to bargain. A tribune could stop an unfair act by a consul or the Senate. The word for that is still used: veto, Latin for 'I forbid.'

**5.** Rome's laws were once unwritten, and only patrician priests could say what they were. The plebeians demanded laws that everyone could read. About 450 BC the Romans engraved their first written laws on bronze and set them up in the Forum. What were they called?

- The Laws of Solon
- **The Twelve Tables** (answer)
- The Edict of Milan
- The Code of Justinian

*After the answer:* With the Twelve Tables on public view, every citizen could see the rules a judge was meant to follow. Solon wrote laws for Athens. The Edict of Milan and the Code of Justinian came from Roman emperors many centuries later.

**6.** Livy, a Roman historian, told how the Senate's messengers found a man at work on his small farm. An enemy had trapped one of Rome's armies, they said, and he was now dictator, with full power for six months. He won in about two weeks, gave the power back and went home. Who was the farmer?

- Cato the Elder
- Scipio Africanus
- Fabius Maximus
- **Cincinnatus** (answer)

*After the answer:* Livy set the story of Cincinnatus in 458 BC, more than 400 years before he wrote it down, and historians doubt some of its details. Romans held Cincinnatus up as the model of duty. Americans compared George Washington to him when Washington gave up his army and went home to his farm.

**7.** One of Rome's enemies set out from Spain with a great army and 37 elephants. He led them over the high passes of the Alps, losing thousands of men on the way, and came down into Italy, where he beat one Roman army after another. Who was he?

- **Hannibal** (answer)
- Pyrrhus
- Hamilcar
- Alexander the Great

*After the answer:* Hannibal of Carthage crossed the Alps in 218 BC and stayed in Italy for about 15 years, but he never took Rome. The Roman general Scipio took the war to Africa, Carthage called Hannibal home, and Scipio beat him at Zama in 202 BC. Pyrrhus also brought elephants against Rome, but he came by sea.

**8.** Cato the Elder, a Roman senator, is said to have ended his speeches with the same demand, whatever the subject: one rival city must be destroyed. Rome had already fought two wars against it. A third ended in 146 BC, when a Roman army tore the city down and sold its people as slaves. Which city was it?

- Athens
- Syracuse
- **Carthage** (answer)
- Alexandria

*After the answer:* Carthage, in North Africa, was the city of Hannibal. Its three wars with Rome, called the Punic Wars, stretched from 264 to 146 BC. The tale that the Romans sowed its fields with salt is in no ancient writer.

**9.** About seventy men broke out of a school for gladiators at Capua in 73 BC, armed with choppers and spits from a kitchen. Tens of thousands of slaves joined them, and in two years they defeated several Roman armies. Who was their leader?

- Crassus
- Pompey
- **Spartacus** (answer)
- Vercingetorix

*After the answer:* Slaves, many of them captured in Rome's wars, worked its fields and mines, and Romans made some of them, like Spartacus, fight as gladiators. The general Crassus beat Spartacus in 71 BC and crucified about 6,000 captured rebels along the road to Rome. Vercingetorix led the Gauls against Julius Caesar about twenty years later.

**10.** Julius Caesar had conquered Gaul when the Senate ordered him to give up his army. A small river marked the edge of Italy, and Roman law barred a general from bringing soldiers across it. Caesar marched over it in January of 49 BC, and civil war began. Which river did he cross?

- The Tiber
- **The Rubicon** (answer)
- The Rhine
- The Po

*After the answer:* Caesar crossed the Rubicon with a single legion, about 5,000 men, and went on to beat his rival Pompey and the Senate's armies. 'To cross the Rubicon' still means to take a step that cannot be taken back.

**11.** Brutus and Cassius led about sixty senators in a plot against Julius Caesar, who had just been made dictator for life. They stabbed him to death at a meeting of the Senate on March 15, the day the Romans called the Ides of March. In what year did they kill him?

- 753 BC
- 509 BC
- **44 BC** (answer)
- AD 476

*After the answer:* The killers feared that Caesar meant to be king, and they thought his death would save the Republic. It brought more civil wars instead, and Caesar's heir Augustus became Rome's first emperor. By tradition Rome was founded in 753 BC and drove out its kings in 509 BC, and the last emperor in the West fell in AD 476.

**What the judge and the fact-check changed:**

- Judge medium (tell): the key sat where the choices overlapped. Each feature now appears twice (two or three men, one year or five). Three, not the judge's one: 'no man would ever be king' would rule out a single ruler. Stem unchanged, so the hash is the same.
- Judge low (tell): 'until the year ended' and 'until the next election' were the same thing. Four distinct terms now, and the context no longer gives the consuls' term away. Stem unchanged, so the hash is the same.
- Judge medium (fact): the stem told Livy's story as plain fact. It is now Livy's in the stem, and the context says historians doubt some details (F16).
- Fact-check error in the context: Scipio landed near Utica and never attacked Carthage itself; now 'took the war to Africa'. Stem and choices unchanged, so the hash is the same.
- Fact-check uncertain: Plutarch says 'some cookhouse', not the school's own, so 'a kitchen'. Judge low (voice): the phrase shared with the Hannibal stem is reworded.

**The teaching card** (745 words; the player opens it with C):

> Rome began as a village of huts on a hill in Italy and grew into a great power. For nearly five hundred years, starting about 2,500 years ago, it was a republic: a state with no king, where citizens choose their leaders. The United States is a republic too, and its words 'senate' and 'veto' come from Rome.
>
> The Romans said their city began with twin brothers, Romulus and Remus. In this legend a king ordered the babies drowned, but the river Tiber washed them ashore alive. A she-wolf, a mother wolf, heard the twins crying and fed them with her milk, and a shepherd took them home. Romulus grew up to found Rome and gave it his name. Romans wrote this down centuries later. Archaeologists have dug up traces of huts from the 700s BC, but nothing that proves Romulus was real.
>
> By tradition the Romans drove out the last of their kings, Tarquin the Proud, about 509 BC. In place of a king they elected two consuls, who led the army and the government together for one year. Each consul could stop the other, and after a year both had to step down, so no man held the power for long. Beside them was the Senate, about 300 men who gave the consuls advice and looked after Rome's money. A senator served for life, unless he was thrown out for bad conduct, so the same men guided Rome while the consuls came and went.
>
> The high offices belonged to the patricians, the nobles by birth; the common people were plebeians. About 494 BC, says the Roman historian Livy, the plebeians walked out of Rome all together, made a camp on a hill and refused to serve in the army. Rome could not fight without them, so the patricians had to bargain. After that the plebeians had tribunes, officers who could stop an unfair act with a veto, Latin for 'I forbid'.
>
> The plebeians also wanted laws they could read, because only patrician priests knew what the unwritten laws were. About 450 BC Rome's first written laws, the Twelve Tables, went up in the Forum, the city's main square, on bronze tablets. Now every citizen could see the rules a judge had to follow.
>
> Livy also tells of Cincinnatus, a farmer whom the Senate called from his field in 458 BC to rescue a trapped army. It made him dictator, a man who held full power, but only for six months. Cincinnatus beat the enemy in some two weeks, handed the power back and returned to his farm. Historians doubt some details, but Romans held him up as a model of duty.
>
> Rome fought three wars with Carthage, a city in North Africa, between 264 and 146 BC. In the second war Hannibal, a general from Carthage, marched from Spain and brought his soldiers and elephants across the Alps into Italy. He won battle after battle and stayed about 15 years, but he never took Rome. Carthage called him home to fight the Roman general Scipio, who beat him in 202 BC. Still the senator Cato, people said, ended every speech by calling for Carthage's end. In 146 BC the Romans destroyed Carthage, pulling down its buildings and selling its people into slavery.
>
> Romans made slaves of many war captives. They worked in fields and mines, and some had to fight in shows as gladiators. In 73 BC a gladiator named Spartacus led a breakout from his school at Capua, and slaves joined him by the tens of thousands. His army beat the Romans several times. The general Crassus defeated him in 71 BC and put about 6,000 captured rebels to death on crosses.
>
> After Julius Caesar conquered Gaul, the Senate told him to hand over his army. By law no general could lead soldiers into Italy past a small northern river, the Rubicon. In January 49 BC Caesar led about 5,000 men across the Rubicon anyway, and that started a civil war, Romans against Romans. 'To cross the Rubicon' still means to take a step that cannot be taken back.
>
> Caesar won and was made dictator for life. Brutus, Cassius and other senators feared he meant to be king. They stabbed Caesar to death on the Ides of March, March 15, in 44 BC, some 465 years after Rome drove out its last king. They hoped to save the Republic, but more civil wars came, and Caesar's heir Augustus became Rome's first emperor.


## Pilot T3 (7th grade): The Renaissance

Shape: story. Names: Renaissance, Florence, Medici, Cosimo de Medici, Lorenzo de Medici, Brunelleschi, Leonardo da Vinci, Michelangelo, Raphael, Pope Julius II, Sistine Chapel, Gutenberg, printing press, Petrarch, humanism, Savonarola, Venice, Isabella d'Este, Mona Lisa. Curriculum map: **G7.27** The Renaissance in Italy: a rebirth of Greek and Roman learning, and why there (rich trading cities, Rome's ruins, Greek scholars and books from Constantinople); Petrarch hunting lost manuscripts; Florence and the Medici, bankers who ruled without a crown and paid for art; Brunelleschi's dome; Leonardo, Michelangelo and Raphael; Pope Julius II; Isabella d'Este; Savonarola's bonfire of the vanities in 1497; and what an artist's rise from craftsman to star shows about the age; **G7.28** Printing and the Northern Renaissance: Gutenberg's metal type and his Bible of about 1455; millions of books within fifty years; Bibles in people's own languages (Tyndale's English one, for which he was strangled and burned in 1536); Dürer, who sold prints; Erasmus's laughter; Caxton; Shakespeare and the Globe; Cervantes; what cheap books did to priests, kings and spelling.

Written 10; judge: {'ok': 5, 'revise': 5}; fact-check: {'uncertain': 3, 'error': 2, 'ok': 5}; revised 9, added 1, dropped 0; **11 kept** (final).

**1.** Giorgio Vasari, an Italian painter and writer, looked back in 1550 on Italian art since about 1300 and called what he saw a rinascita, a 'rebirth'. The French word for that, Renaissance, became the name of the whole age. Whose art and learning did Italians of that age believe had been born again?

- The Arabs and Persians
- **The Greeks and Romans** (answer)
- The Franks and Lombards
- The Egyptians and Babylonians

*After the answer:* Italians of the 1300s, 1400s and 1500s studied Roman ruins, collected ancient statues and read Greek and Roman books, and set out to equal them. Vasari used his word only of art. A French historian, Jules Michelet, made Renaissance popular as a name for the age in 1855.

**2.** The city of Florence brought a scholar named Manuel Chrysoloras from Constantinople in 1397 to teach a language. Hardly anyone in the cities of northern Italy had been able to read it for hundreds of years, and one of his pupils gave up the study of law to learn it. Which language was it?

- Latin
- Hebrew
- **Greek** (answer)
- Arabic

*After the answer:* Chrysoloras taught Greek, and his pupils could now read Homer and Plato in the words those men wrote. More teachers and books came west after the Ottoman Turks took Constantinople in 1453. Latin had never been lost: it was the language of the Church.

**3.** The Renaissance was well under way in Florence by the early 1400s. In Germany, France and England it took hold only about a hundred years later. Historians give several reasons why it began in Italy. Which of these is one of them?

- A strong king had united its cities into one realm
- **Its cities had grown rich on trade and banking** (answer)
- The Black Death had hardly touched its cities
- Its cities had lived at peace for a hundred years

*After the answer:* Rich men in Florence and Venice could pay for churches, statues and books. Italy had no single king: its cities were rivals, often at war. The Black Death killed about half the people of Florence. The Roman ruins standing all around were another reason.

**4.** Florence called itself a republic, and the men of its government were chosen by drawing names from leather bags. But one family of bankers controlled which names went in. From 1434 they ran the city for sixty years without a crown, and they paid for churches, statues and a library. Which family was it?

- The Pazzi
- **The Medici** (answer)
- The Sforza
- The Borgia

*After the answer:* Cosimo de' Medici, his son Piero and his grandson Lorenzo led Florence in turn. A person who pays for an artist's or a scholar's work is called a patron, and the Medici were among the greatest. The Pazzi, rival bankers, tried to murder Lorenzo in the cathedral in 1478 and failed.

**5.** Florence's cathedral stood for decades without its dome, because no one alive had built one so wide. A man trained as a goldsmith won the job. He finished it with no wooden frame beneath to hold it up, and it is still the largest brick dome in the world. Who was he?

- Michelangelo
- Donato Bramante
- Donatello
- **Filippo Brunelleschi** (answer)

*After the answer:* Brunelleschi finished the dome in 1436, and it told Florence that its own age could match the builders of ancient Rome. The writer Leon Battista Alberti said it could cover all the people of Tuscany with its shadow. Bramante and Michelangelo worked on Saint Peter's in Rome in the next century.

**6.** Leonardo da Vinci wanted to work for Ludovico Sforza, the ruler of Milan. The draft of his letter, from about 1482, sets out in ten numbered points what he could do. What do most of the ten points offer?

- Portraits and pictures of saints
- Flying machines and gliders
- **Weapons and machines of war** (answer)
- Palaces, gardens and fountains

*After the answer:* Leonardo offered light bridges, covered chariots and new kinds of cannon, and named painting only after all his machines of war. Italy's cities were often at war, and Milan was fighting Venice in those years. The man who painted the Mona Lisa worked for Ludovico as an engineer as well as an artist.

**7.** Pope Julius II ordered Michelangelo in 1508 to paint the ceiling of the Sistine Chapel. Michelangelo tried with all his power to get out of it, wrote a man who knew him. When the pope paid him an advance that May, he wrote down his name and his trade. What trade did he give?

- Painter
- Architect
- **Sculptor** (answer)
- Goldsmith

*After the answer:* 'I, Michelangelo, sculptor, have received' 500 ducats, he wrote. He said that painting was not his art, and Julius had called him to Rome in 1505 to carve the pope's own tomb. Julius would not take no for an answer, and Michelangelo painted for four years, standing with his head bent back.

**8.** Johannes Gutenberg printed his Bible at Mainz in Germany about 1455, and by 1500 presses had worked in more than 250 towns of Europe. Pope Leo X declared in 1515 that printing had been perfected 'with God's assistance'. In the same decree he gave an order about it. What did he order?

- Priests to teach the poor of each parish to read
- **Bishops to approve each book before it was printed** (answer)
- Printers to print no book in any language but Latin
- Monks to go back to copying holy books by hand

*After the answer:* Presses had turned out millions of books, and Leo wrote that some of them attacked the faith or the good name of important people. A printer who disobeyed could see his books burned in public and pay a fine of 100 ducats. The archbishop of Mainz, Gutenberg's own city, had ordered a check in 1485 on books put into German.

**9.** Petrarch hunted for books by ancient Romans that the world had lost, and at Verona in 1345 he found a collection of Cicero's letters. They showed him a Cicero who quarreled with his friends and changed sides, and it upset him. What did he do about it?

- Burned the letters he had found
- Gave up reading Cicero's books
- **Wrote a scolding letter to Cicero** (answer)
- Left the worst letters out of his copy

*After the answer:* Cicero had been dead for nearly 1,400 years. Petrarch ended his letter 'Farewell forever, my Cicero', and he wrote to Livy, Virgil and Homer too. The scholars who followed him, called humanists, read the ancients as living teachers. Monks had copied most of the Roman books they found.

**10.** The friar Girolamo Savonarola warned Florence that God would punish it. The city drove out its ruling family in 1494, and then it listened to him. In February 1497 hundreds of boys went from door to door gathering things for a huge bonfire in the main square. What did they collect?

- **Mirrors, wigs and playing cards** (answer)
- Letters and orders from the pope
- Ledgers, contracts and lists of debts
- Robes and banners of the old rulers

*After the answer:* Savonarola called such things vanities, and fine dresses, books and paintings burned with them. The fire is remembered as the bonfire of the vanities. The pope cast him out of the Church that May, and in 1498 the government of Florence hanged him and burned his body in the same square.

**11.** No one alive in the year 1100 thought that he lived in the Middle Ages. Writers of that time called their own age modern. It was scholars of Renaissance Italy, in the 1400s, who first set those centuries apart as a middle age. What did they think it lay between?

- The birth of Christ and the end of the world
- The reign of Charlemagne and the Black Death
- **The fall of Rome and a new age in Italy** (answer)
- The birth of Christ and a new age in Italy

*After the answer:* The scholars admired ancient Rome and believed that its greatness was coming back, so everything between became 'the middle'. The name carried their opinion with it. Historians still use it, for about AD 500 to 1500, but most of them no longer call those centuries dark.

**What the judge and the fact-check changed:**

- Vasari used 'rinascita' of art alone and was a painter as well as a writer; the stem said it of all that had happened in Italy. The corrected stem has to say 'art', which only the old key repeated, so the question now asks WHOSE art and learning, and the four choices are four pairs of peoples. The context no longer says that Italy was rich on trade: the added question keys that.
- Fact-check error: 'northern Italy' was put in Bruni's mouth, and his words are 'no one in all Italy'. The judge found three unknown names in the stem. Only Chrysoloras stays; the rarity of Greek is told in the bank's own voice for the northern cities, where it is true; the '700 years' that weakened Arabic is gone.
- 'By 1436' ruled out Michelangelo and Bramante, who were not yet born. The year moved to the context.
- The context said that painting came at the very end of the letter; one more offer, a bronze horse, follows it. The stiff opening of the stem was reworded as the judge asked.
- The key repeated the stem's 'paint' and keyed an excuse. It now keys what a 7th grader should carry away, that Michelangelo saw himself as a sculptor, from his own record of the pope's advance. Fact-check error fixed: he had not 'first' come to Rome for the tomb; Julius called him back in 1505.
- 'Let even a poor man own books' was the obvious reply and is the 5th-grade fact of G5.15. By the lead's ruling the question now keys an effect no one could guess: the pope's order that every book be approved before it was printed.
- The stem's 'Latin books' ruled out two choices, and the monks belong to europe-after-rome (lead's ruling). It now keys what Petrarch did with the same find: he wrote to the dead Cicero.
- The stem named the Medici and gave 1494, which answered the Medici question; swords do not burn; the context hid who hanged Savonarola.
- 'Their own day' was not exact for Bruni, who ended the middle age when Italy's cities revived; 'a new age in Italy' is true of Bruni and Biondo both. The context said that historians no longer call those centuries dark; most do not. The stem is unchanged, so the hash is too.

**The teaching card** (743 words; the player opens it with C):

> The Renaissance was an age of new art and learning that began in Italy's cities in the 1300s and lasted into the 1500s. We call it by the French word for 'rebirth' because Italians then thought that the art and learning of the ancient Greeks and Romans were coming back to life. Some of the world's most famous paintings come from this age, and so do Europe's printing presses.
>
> The story starts with a hunt for books. A scholar named Petrarch searched the libraries of monasteries and cathedrals for lost Roman works. In 1345, at Verona, he found letters by Cicero, a Roman writer dead for nearly fourteen centuries. They showed Cicero fighting with friends and switching sides. Petrarch was so let down that he wrote Cicero a letter to scold him, as if the dead man could read it. The scholars who followed him, called humanists, also read the ancients as living teachers.
>
> They gave us the name 'Middle Ages' too. The humanists believed that Rome's greatness was coming back, so to them the centuries between the fall of Rome and the new age in Italy were the middle. People who lived in those centuries had called their time modern.
>
> Why did the Renaissance start in Italy, about a century before England, France or Germany? Historians give several causes. One is money: Italian cities such as Florence and Venice had grown rich on trade and banking, so people there could pay for churches, statues and books. Another is the Roman ruins all around them. A third is help from the east. Scholars in northern Italy knew Latin, the language of the Church, but almost none knew Greek. In 1397 Manuel Chrysoloras came from Constantinople to teach Greek in Florence, and his pupils could now read Homer and Plato in the words those men wrote.
>
> Florence was a republic, a state with no king. Its leaders were picked by chance, their names pulled out of bags. But the Medici, a family with the largest bank in Europe, made sure that their friends' names came out, and so they ran Florence from 1434 to 1494 with no crown. They were great patrons, people who pay for the work of artists and scholars.
>
> In those years Florence got its dome. The cathedral needed one about 144 feet across, and for decades no builder knew how to make it. Filippo Brunelleschi, who had trained as a goldsmith, raised the dome between 1420 and 1436 without a wooden frame under it. No brick dome is larger, even now. It showed Florence that its own age could match the builders of ancient Rome.
>
> Italy's cities were rivals and often at war, so their rulers wanted engineers. About 1482, while Milan was fighting Venice, Leonardo da Vinci wrote to Milan's ruler, Ludovico Sforza, to ask for work. A draft survives. Most of the ten points in Leonardo's letter offer weapons and machines of war, such as light bridges, covered chariots and new kinds of cannon. The painter of the Mona Lisa brought up painting only after these.
>
> In 1494 Florence drove the Medici out and began to listen to Girolamo Savonarola, a friar (a man who gives his life to the Church). He preached that God was punishing the city for its sins. In 1497 boys knocked on every door to collect what he called vanities, such as mirrors, wigs and playing cards, and his followers burned them in the main square. We call that fire the bonfire of the vanities. A year later Florence hanged Savonarola in the same square.
>
> In Rome, Pope Julius II had hired Michelangelo in 1505 to carve his tomb. Three years later Julius told him to paint the Sistine Chapel's ceiling. Michelangelo tried to refuse, saying that painting was not his art, but Julius insisted. When Michelangelo was paid the first money for the ceiling, he signed for it as 'Michelangelo, sculptor', because he saw himself as a carver of statues. He painted for four years, standing with his head bent back.
>
> Meanwhile books were multiplying. Johannes Gutenberg printed a Bible in the German city of Mainz about 1455, and by 1500 Europe's presses had made millions of books. Pope Leo X praised printing as a skill perfected with God's help, but he complained that some books attacked the faith or the good name of important people. So in 1515 Leo ordered that no book be printed until a bishop had approved it.


## Pilot T4 (8th grade): The Road to the Civil War

Shape: story. Names: Missouri Compromise, Henry Clay, Compromise of 1850, Fugitive Slave Act, Harriet Beecher Stowe, Uncle Tom's Cabin, Stephen Douglas, Kansas-Nebraska Act, Bleeding Kansas, Charles Sumner, Preston Brooks, Dred Scott, Roger Taney, John Brown, Harpers Ferry, Abraham Lincoln, South Carolina, Jefferson Davis, Alexander Stephens, Fort Sumter, Republican Party. Curriculum map: **G8.32** The road to the Civil War: the Missouri Compromise (1820); the Wilmot Proviso; the Compromise of 1850 and its Fugitive Slave Act; Uncle Tom's Cabin; the Kansas-Nebraska Act (1854), 'Bleeding Kansas' and the caning of Senator Charles Sumner; the new Republican Party; Dred Scott (1857), in which Chief Justice Roger Taney said Black people had no rights a white man must respect; the Lincoln-Douglas debates; John Brown at Harpers Ferry (1859); Lincoln's election; and secession, with Mississippi's and South Carolina's declarations and Alexander Stephens's 'Cornerstone' speech naming slavery as the reason; Fort Sumter, 12 April 1861.

Written 11; judge: {'revise': 3, 'ok': 8}; fact-check: {'ok': 7, 'error': 4}; revised 8, added 0, dropped 0; **11 kept** (final).

**1.** Missouri asked to join the Union as a slave state, and Congress quarreled over it for more than a year. Eleven states were free and eleven allowed slavery, so each side held half the Senate. Henry Clay, the Speaker of the House, helped push a bargain through in 1820. Missouri could keep slavery, slavery was barred from the western lands north of a line, and one free state came in to keep the Senate even. Which state was it?

- Vermont
- Michigan
- **Maine** (answer)
- Wisconsin

*After the answer:* Maine had been part of Massachusetts, and Congress made it a state in the bargain called the Missouri Compromise, which held for 34 years. Thomas Jefferson wrote that the quarrel had frightened him "like a fire bell in the night." California came in as a free state in a later bargain, the Compromise of 1850.

**2.** Congress passed five laws in September 1850 to calm the quarrel over the lands won from Mexico. California came in as a free state, and slaveholders got a new Fugitive Slave Act. It commanded "all good citizens" to help catch people who had escaped from slavery, and a federal commissioner decided each case. How did the law set the commissioner's fee?

- A share of the price the person would bring
- **Twice as much for sending the person back** (answer)
- The same sum, whichever way he ruled
- By the day, for as long as the case ran

*After the answer:* The commissioner was paid $10 for sending a person back and $5 for letting a person go; the reason given was the extra paperwork. He sat without a jury, and the accused person could not testify. In 1854, while the government held Anthony Burns in Boston to send him back to slavery, the merchant Amos Lawrence wrote that he and his friends had "waked up stark mad Abolitionists."

**3.** A Maryland court sent Samuel Green, a free Black minister, to prison for ten years in 1857 because the sheriff had found one book in his house. Americans had bought about 300,000 copies of it in its first year. It turned many Northerners against slavery, and a bookseller in Alabama was driven out of town for selling it. Which book was it?

- Twelve Years a Slave
- **Uncle Tom's Cabin** (answer)
- David Walker's Appeal
- Narrative of the Life of Frederick Douglass

*After the answer:* Harriet Beecher Stowe wrote Uncle Tom's Cabin in answer to the Fugitive Slave Act, and it came out as a book in 1852. Maryland's governor pardoned Green in 1862, on condition that he leave the state. Frederick Douglass's and Solomon Northup's own accounts of slavery sold about 30,000 copies each.

**4.** Crowds across the North burned figures of Senator Stephen Douglas in 1854. He could travel from Boston to Chicago, he said, by the light of his own effigy. His Kansas-Nebraska Act had wiped out the Missouri Compromise line and let settlers vote slavery in, on land that had been closed to it for 34 years. Northern Whigs and Democrats who hated the new law left their old parties and built a new one. Which party was it?

- The Free Soil Party
- The Know-Nothing Party
- The Constitutional Union Party
- **The Republican Party** (answer)

*After the answer:* Letting the settlers decide was called "popular sovereignty." Opponents of his act took the name Republican at meetings in Wisconsin and Michigan in 1854, the old Whig Party broke apart, and six years later the new party won the White House. The Free Soil Party had been founded in 1848, and most of its members joined the Republicans.

**5.** Armed men from Missouri crossed into Kansas by the thousand in 1855 to vote for slavery there, and settlers on both sides took up guns. Senator Charles Sumner of Massachusetts blamed the slaveholders in a two-day speech in May 1856 and mocked Andrew Butler, a senator from South Carolina who was away. Two days later Butler's kinsman, Congressman Preston Brooks, came up to Sumner's desk in the Senate. What did Brooks do?

- Challenged him to a duel with pistols
- **Beat him unconscious with a cane** (answer)
- Fired two shots at him and missed
- Dragged him out into the street

*After the answer:* Sumner needed more than three years before he could take up his full work in the Senate again, and Massachusetts kept his seat for him. Brooks's voters in South Carolina sent him back to Congress, and admirers mailed him new canes, one inscribed "Hit him again." Newspapers soon called the fighting in the West "Bleeding Kansas."

**6.** An army doctor had held Dred Scott for years in the free state of Illinois and in the free Wisconsin Territory, and Scott sued for his freedom. Chief Justice Roger Taney read out the Supreme Court's decision in March 1857. A Black man descended from slaves, he said, could not be a citizen, so Scott had no right to sue. Then Taney went further. Congress had claimed a power in 1820, he said, that the Constitution never gave it. What was it?

- To let a new state join as a free state
- To keep slave ships out of American ports
- **To ban slavery from the territories** (answer)
- To set the borders of a new territory

*After the answer:* The ruling meant that slaveholders could take enslaved people into any western territory, and that the Missouri Compromise's ban had never been lawful. It struck at the main aim of the new Republican Party. Taney hoped to end the quarrel over slavery, and he made it worse.

**7.** John Brown led 18 men, Black and white, into Harpers Ferry, Virginia, one night in October 1859 and seized the United States armory there. Marines under Colonel Robert E. Lee broke in and captured him less than two days later, and Virginia hanged him that December. What had Brown planned to do after taking the town?

- **Arm enslaved people and fight on from the mountains** (answer)
- Carry guns west to the free-state men in Kansas
- March on Richmond and overthrow the governor
- Burn the armory so the South could not use it

*After the answer:* Brown had ordered 950 pikes for the people he hoped would join him, but few did. In Kansas in 1856 his men had killed five proslavery settlers. Ralph Waldo Emerson said he would "make the gallows as glorious as the cross," while the Richmond Enquirer wrote that the raid had "advanced the cause of Disunion, more than any other event."

**8.** Abraham Lincoln won the presidency in November 1860, though no ballots were handed out for him in ten Southern states. His party had promised to keep slavery out of the western territories. Seven slave states had left the Union by the time he gave his first speech as president in March 1861. What did Lincoln say in it about slavery in the states where it already existed?

- He would end it by an act of Congress
- He would put it to a vote in each state
- **He would leave it just as it was** (answer)
- He would pay owners to free their slaves

*After the answer:* "I have no purpose, directly or indirectly, to interfere with the institution of slavery in the States where it exists," Lincoln said, and he added that he had no lawful right to do so. His party's platform had said that each state controlled slavery inside its own borders. Letting the settlers of a territory vote on it was Stephen Douglas's plan, which Lincoln's party had rejected.

**9.** South Carolina's convention voted to leave the Union on December 20, 1860, and published its reasons four days later. It accused more than a dozen Northern states, by name, of breaking the Constitution's bargain with laws they had passed themselves. What did South Carolina say those state laws did?

- Put a tariff on goods the South bought
- **Kept escaped slaves from being sent back** (answer)
- Kept the South's cotton out of their mills
- Sent state soldiers to fight in Kansas

*After the answer:* South Carolina was objecting to states that used their own laws against a federal one, the Fugitive Slave Act. Its declaration blamed "an increasing hostility on the part of the non-slaveholding States to the institution of slavery" and never mentioned a tariff. Mississippi wrote in January 1861: "Our position is thoroughly identified with the institution of slavery."

**10.** Alexander Stephens, vice president of the new Confederacy, spoke at Savannah, Georgia, in March 1861, and a local newspaper printed the speech. After the South had lost the war, he wrote a long book arguing that the fight had been over how much power the national government should hold. Historians set the speech beside the book. What had he told the crowd was the Confederacy's "corner-stone"?

- That the nation's Founders had approved of slavery
- That slavery must spread to every western territory
- **That Black people were not equal to white people** (answer)
- That cotton made the South too strong to conquer

*After the answer:* Stephens said the new government's "corner-stone rests upon the great truth that the negro is not equal to the white man," and that slavery was "his natural and normal condition." The Founders had thought slavery wrong, he said, because they assumed "the equality of races," and he called that an error. After the war he said the reporter's notes had been "very imperfect."

**11.** Major Robert Anderson held Fort Sumter, in the harbor of Charleston, South Carolina, with about 85 men when Abraham Lincoln became president in March 1861. Confederate guns ringed the fort, and Anderson could hold out for only about six weeks more. The army's top general and most of the cabinet advised Lincoln that month to give it up. What did he decide to do?

- **Send food only, and tell the governor it was coming** (answer)
- Slip two thousand soldiers into the fort by night
- Order his warships to fire on the guns at Charleston
- Offer to sell the fort to South Carolina for a fair price

*After the answer:* Jefferson Davis, the Confederate president, ordered his general to take the fort before the food ships arrived, and the war began when the general's guns opened fire on April 12, 1861. Anderson surrendered after 34 hours. Lincoln called for 75,000 volunteers, and four more slave states joined the Confederacy.

**What the judge and the fact-check changed:**

- Judge medium (tell): the key could be reasoned out as a manhunt. The citizens' duty is now in the stem and the key is the commissioner's fee (F7, F45), in words so that no choice stands out by its numbers. Fact-check error in the context: Lawrence wrote before Burns was marched to the ship, so the line now says 'while the government held Anthony Burns' (F9).
- Fact-check error in the context: Sumner came back now and then before he resumed full-time work in 1859 (F46). Stem and choices unchanged, so the hash is the same.
- Fact-check error in the stem: his band numbered 21, but he left three behind and led 18 into the town (F47). Judge low (framing): the context now says that his men had killed five settlers in Kansas (F19); the Lincoln quotation made room for it.
- Judge medium: the key all but repeated the Dred Scott key (slavery kept out of the territories). That half is now in the stem, and the key is Lincoln's pledge about the states that had slavery (F30, F48), fixed to his inaugural speech so that his later offers to pay owners cannot make a wrong choice right.
- Fact-check error in the context: the same convention's second paper did complain of import duties, so the line now speaks only of the declaration (F49). Stem and choices unchanged, so the hash is the same. The re-checker counted fourteen states, New Jersey named later in the text.
- Judge low (core): popular sovereignty was missing. The stem now says the act let settlers vote slavery in, and the context names the idea (F14). Key and choices unchanged. The phrase was Lewis Cass's before it was Douglas's.
- Judge low (tell): the secession choice matched the book in the stem and dropped out. It is now a claim about the Founders that the speech itself contradicts (F50), and the context says so. Stem unchanged, so the hash is the same. The audit: Context. The quotation stops just before Stephens names slavery, so the unit's best witness that the war came over slavery no longer says so. His sentence goes on: 'that slavery subordination to the superior race is his natural and normal condition' (en.wikipedia.org/wiki/Cornerstone_Speech).
- Judge medium (tell): California and Kansas were ruled out by date and by the unit's own stems. Now Vermont and Wisconsin, both free northern states with other dates (F44). Stem unchanged, so the hash is the same. American spelling.

**The teaching card** (750 words; the player opens it with C):

> In the early 1800s the United States was half slave and half free. In a slave state the law let one person own another; in a free state it did not. As the country grew westward, each new land raised the same question: would slavery be allowed there? Forty years of quarreling over it ended in the Civil War, and the men who left the Union wrote down why.
>
> In 1819 there were eleven states of each kind, so North and South had equal votes in the Senate. Then Missouri applied to join. Henry Clay helped push a deal through Congress, the Missouri Compromise of 1820. Missouri came in as a slave state, and Maine, until then a part of Massachusetts, came in as a free one, so the Senate stayed balanced. Above a line drawn across the West, slavery was banned.
>
> New lands won from Mexico started the quarrel again. The Compromise of 1850 gave the North a free California and gave slaveholders a new Fugitive Slave Act (a fugitive is someone who runs away). A federal official, the commissioner, heard each case without a jury, and the accused person could not testify. The law paid the commissioner ten dollars if he sent the person back to slavery and only five if he let the person go. The reason given was extra paperwork.
>
> Harriet Beecher Stowe answered that law with a novel, Uncle Tom's Cabin, which sold some 300,000 copies in the United States within a year and set many Northern readers against slavery. A Maryland court gave the free Black minister Samuel Green ten years in prison for having it in his home.
>
> In 1854 Senator Stephen Douglas got Congress to pass the Kansas-Nebraska Act. It threw out the line of 1820 and left slavery in those territories (lands not yet states) to a vote of the settlers, an idea called popular sovereignty. Angry Northerners, many from the Whig Party, which broke apart, founded the Republican Party that year to stop slavery from spreading west.
>
> In Kansas, the voting led to killing. Thousands of armed Missourians crossed over to vote for slavery, settlers took up arms, and newspapers wrote of "Bleeding Kansas." In May 1856 Senator Charles Sumner blamed the slaveholders in a speech and mocked a South Carolina senator. Two days later that senator's kinsman, Congressman Preston Brooks, walked up to Sumner's desk and beat him unconscious with a cane. Brooks's voters sent him back to Congress.
>
> Dred Scott, whom an army doctor once held in slavery on free soil, sued for his freedom. In 1857 Chief Justice Roger Taney ruled that Scott could not even bring a case, because no Black descendant of slaves could be a citizen. Taney also said that Congress had no power to ban slavery from any territory, so the line of 1820 had never been lawful. Taney hoped to end the quarrel but made it worse.
>
> In 1859 John Brown, whose men had killed five proslavery settlers in Kansas, seized a government armory, a weapons factory, at Harpers Ferry, Virginia. Brown planned to arm enslaved people, with 950 pikes he had ordered for them, and to carry on the fight from the mountains. Few came. Marines captured Brown, and Virginia hanged him.
>
> Abraham Lincoln, a Republican, won the election of 1860, and South Carolina seceded, or left the Union, that December. South Carolina's declaration accused Northern states of passing laws that kept people who had escaped slavery from being returned to their owners. It never mentioned a tariff, a tax on imports. Six more states followed, and together they formed the Confederacy. When Lincoln took office in March 1861, he said that he would not interfere with slavery in the states that already had it, and that he had no lawful right to.
>
> That same month Alexander Stephens, the Confederate vice president, told a crowd that the new government's "corner-stone" was the belief that Black people were not the equals of white people and belonged in slavery. After the South lost the war, he wrote that it had been about the national government's power.
>
> Fort Sumter, in Charleston's harbor, was in Union hands but running out of food, and most of Lincoln's advisers said to give it up. Lincoln chose to send in food only, and he let South Carolina's governor know that it was coming. Jefferson Davis, the Confederate president, ordered his general to take the fort first. Confederate guns opened fire on April 12, 1861, and the war began.


## Pilot T5 (9th grade): Stalin's Soviet Union

Shape: story. Names: Joseph Stalin, Lenin, Trotsky, Politburo, collectivization, kulaks, five-year plan, Holodomor, Ukraine, Gareth Jones, Walter Duranty, Great Terror, Yezhov, NKVD, show trials, Order No. 00447, Gulag, Kolyma, White Sea Canal, Aleksandr Solzhenitsyn, Khrushchev, Anna Akhmatova. Curriculum map: **G9.23** Stalin's Soviet Union: how he beat his rivals; the Five-Year Plans; farms taken and 'kulaks' deported; the Holodomor of 1932-33, when Stalin, Molotov and Kaganovich took Ukraine's grain, blacklisted its villages and closed its borders, and about 3.5 to 5 million Ukrainians starved, with the famine in Kazakhstan beside it; Gareth Jones, who reported it, and Walter Duranty, who denied it; the Great Purge of 1937-38, with more than 680,000 people shot by the police's own records, on quotas that Yezhov wrote and Stalin signed; the Gulag, which held about 18 million people over the years; the show trials; and the cult of the leader.

Written 11; judge: {'revise': 6, 'ok': 5}; fact-check: {'ok': 9, 'uncertain': 2}; revised 7, added 0, dropped 0; **11 kept** (final).

**1.** Leon Trotsky and Lenin were the two most prominent leaders of the Soviet state in April 1922, when the Communist Party made Joseph Stalin its general secretary. After Lenin died in 1924 Stalin beat his rivals one by one, and early in 1929 he threw Trotsky out of the country. What did his post let him do?

- Command the Red Army
- Edit the party's newspaper, Pravda
- **Decide who got the party's jobs** (answer)
- Direct Communist parties abroad

*After the answer:* Local bosses owed their places to Stalin, so they backed him against his rivals. Lenin had meant the post for office work, and his last notes asked the party to remove Stalin from it, but its leaders did not publish them. Trotsky had run the army, Bukharin edited Pravda, and Zinoviev led the Communist International.

**2.** Factory directors at a conference in Moscow heard Joseph Stalin speak in February 1931. His first five-year plan demanded more steel, coal and machines each year, while food and basic goods ran short. People sometimes asked, he said, whether the targets could be eased. He told them no, and gave a lesson from old Russia's history as his reason. What was the lesson?

- **Countries that fall behind get beaten** (answer)
- Rulers who give way get overthrown
- Workers who win one demand make another
- Countries that borrow abroad get taken over

*After the answer:* Stalin said the Soviet Union was fifty or a hundred years behind the advanced countries and had ten years to catch up: 'Either we do it, or we shall go under.' His government made the villages pay for it, taking their grain to feed the cities and to sell abroad for foreign machines.

**3.** Joseph Stalin's officials told the villages in the winter of 1929 to 1930 that each family's land, tools and animals now belonged to a collective farm. The police deported many who refused, calling them kulaks, or rich peasants. What did many families do with their cows, pigs and sheep before they joined?

- Hid them in the forests
- Drove them into Poland
- Sold them to the army
- **Slaughtered them** (answer)

*After the answer:* In one farming region peasants killed a quarter of the cattle and more than half of the sheep and pigs in three months. More animals died of neglect on the new farms, and by 1933 the country had little more than half the cattle it had owned in 1928. Stalin's police deported about 1.8 million people as kulaks in 1930 and 1931.

**4.** Vyacheslav Molotov and Lazar Kaganovich set out in the autumn of 1932, on Joseph Stalin's orders, to force more grain out of Ukraine and the lands beside it. Brigades searched homes and carried off food, and officials cut off all trade with villages that fell short. Most scholars' counts of the dead in Ukraine run from about 3 to 5 million. What do Ukrainians call this famine?

- The Yezhovshchina
- **The Holodomor** (answer)
- The Asharshylyk
- The Medz Yeghern

*After the answer:* The name joins the Ukrainian words for hunger and for plague or death, and one team of demographers counted 3.9 million deaths. Ukraine, the United States and more than thirty other countries have recognized the famine as a genocide, and Raphael Lemkin, who coined that word, counted it as part of one. Stalin's government also took the animals of the Kazakhs, a herding people, and forced them onto collective farms; more than a million of them died in the famine that followed, which they call the Asharshylyk.

**5.** Joseph Stalin and Vyacheslav Molotov signed a secret order on January 22, 1933, while Ukraine starved. Enemies of Soviet power and Polish agents, they claimed, were behind something that thousands of hungry villagers had begun to do. What did they order the police to stop?

- Peasants gleaning grain from the state's fields
- Peasants killing the collective farms' animals
- **Peasants leaving Ukraine to look for bread** (answer)
- Peasants telling foreign reporters of the famine

*After the answer:* By March the police reported that they had stopped more than 219,000 people and sent them back or arrested them. The order quotes the villagers' own reason, 'for bread', and calls it a cover for a plot. Stalin's decree of August 1932 had already set prison or death for taking grain from the collective fields.

**6.** Gareth Jones, a Welsh reporter, walked through starving villages in Ukraine in March 1933 and told the world what he had seen. Walter Duranty of The New York Times, winner of a Pulitzer Prize, answered in print that there was 'no actual starvation'. Yet in private Duranty told a British diplomat how many people in the Soviet Union might have died for lack of food, and he never printed the number. What was it?

- As many as 100,000
- As many as 1 million
- **As many as 10 million** (answer)
- As many as 30 million

*After the answer:* Duranty said it to William Strang of the British embassy in Moscow, but he never told his readers that he had given it. The figure was for the whole Soviet Union and is higher than most historians' counts. Other foreign reporters in Moscow had joined him in disowning Jones.

**7.** Nikolai Yezhov, head of Stalin's secret police (NKVD), signed Order No. 00447 in July 1937. Former kulaks, criminals and 'other anti-Soviet elements' were to be shot or sent to labor camps, and boards of three men would judge them in secret. What did the order tell each region before the arrests began?

- What proof was needed before a man was shot
- Which people by name were to be shot or jailed
- Which crimes meant death and which meant jail
- **How many people to shoot and how many to jail** (answer)

*After the answer:* Yezhov told Moscow and its region to shoot 5,000 people and send 30,000 to the camps. Local police chiefs asked for higher numbers, and Stalin and the Politburo approved them; the police's own files count 681,692 people shot in 1937 and 1938. Stalin had Yezhov himself shot in 1940, and censors painted him out of a photograph that showed the two side by side.

**8.** Grigory Zinoviev, Lev Kamenev and fourteen others stood trial in Moscow in August 1936, accused of plotting with the exiled Leon Trotsky to murder Stalin. The court heard that one of them had met Trotsky's son at the Hotel Bristol in Copenhagen in 1932. A Danish newspaper soon reported that the hotel had closed in 1917, but Stalin's police had already shot all sixteen men. The prosecutors' case had rested almost wholly on one kind of proof. What was it?

- Photographs of their secret meetings
- Records of their telephone calls
- **The accused men's own confessions** (answer)
- Testimony from their household servants

*After the answer:* The secret police got the confessions in Stalin's show trials by keeping prisoners awake, beating them and threatening their families. Eduard Holtzman, one of the sixteen, had told the court the story of the hotel. An inquiry led by the American philosopher John Dewey studied the evidence and called the trials frame-ups.

**9.** Captain Aleksandr Solzhenitsyn, decorated for his service with the artillery, was fighting the Germans in East Prussia when Soviet counter-intelligence officers arrested him in February 1945. Stalin's secret police sentenced him in his absence to eight years in the Gulag, their labor camps. What had he done?

- Refused an order to shell a German town
- Helped German prisoners to escape
- **Criticized Stalin in letters to a friend** (answer)
- Passed maps of the front to the British

*After the answer:* Solzhenitsyn had called Stalin 'the boss' in the letters to hide whom he meant. Historians count from the archives about 18 million people who passed through the camps and labor colonies between 1930 and 1953, and about 1.5 to 1.8 million who died there; some argue for more, because the camps freed dying prisoners. Most of the 18 million were not political prisoners, but under Stalin's laws a person could be sent there for taking grain from a collective field. Solzhenitsyn later gathered the stories of more than 200 prisoners in The Gulag Archipelago.

**10.** Anna Akhmatova, a poet, waited for seventeen months in the lines outside Leningrad's prisons for news of her son, whom Stalin's police had arrested. A woman in the line asked, 'Can you describe this?', and Akhmatova said that she could. Her poem Requiem was far too dangerous to publish under Stalin. How did she make sure that it would survive?

- **Friends learned it by heart** (answer)
- Friends buried it in a garden
- Friends sewed it into coats
- Friends printed it in code

*After the answer:* Akhmatova would hand a friend a few lines on a scrap of paper, wait while she memorized them, and then burn the scrap over an ashtray. No more than a dozen women carried the poem in their heads. It was first printed in Munich in 1963, and in the Soviet Union only in 1987.

**11.** Delegates to the Communist Party's congress in Moscow were called to a closed session in February 1956, three years after Stalin's death. For about four hours a man who had served Stalin accused him of having loyal Communists tortured and shot, and of letting himself be worshipped as a superman. Who gave this secret speech?

- Leonid Brezhnev
- Georgy Malenkov
- Vyacheslav Molotov
- **Nikita Khrushchev** (answer)

*After the answer:* Khrushchev left things out. He said nothing of the famine, or of his own part in the Terror: as Moscow's party chief in 1937 he had reported 41,305 'kulak and criminal elements' in the city and its region. The New York Times printed the speech within months, but the Soviet press waited until 1989.

**What the judge and the fact-check changed:**

- Judge medium (tell): 'routine office work' and 'grander' posts ruled out two wrong choices. The clause is cut from the stem and moved to the context; Trotsky's standing in 1922 is sourced (F39). Key and choices unchanged.
- Judge medium (tell): only the key was a reason not to ease the targets. Every wrong choice is one now, and none of them is in the speech (F40). The stem no longer opens with 'Joseph Stalin'.
- Judge medium (tell): 'in private, and never print' gave the key away, since only one choice contradicted his printed line. The stem now states the contradiction and the key is the number he gave (F21, F43). Fact-check uncertain: 'his readers never learned' is now 'he never told his readers'.
- Judge high (grade): the key was the closing date of a hotel. By the lead's ruling the hotel is now in the stem and the key is that the show trials rested on confessions (F26, F29). 'Nearly all confessed' is out of the stem, and none of the wrong choices is in the indictment, the prosecutor's speech or the verdict (F44).
- Judge low (doer): the stem now says who arrested her son, and the woman's question is quoted from the Kunitz and Hayward translation (F45), so 'she' has one reading. Key and choices unchanged.
- Judge medium (tell): two choices were plain English phrases. All four are now a people's own word for a catastrophe, one of them the Kazakh name for their famine of the same years (F41). Judge low (doer): officials cut off the trade. The context's count of countries and Lemkin's view follow the fact-check (F42). The audit: Context. 'Lost to famine' reads as bad luck. Forced settlement and the seizure of herds caused it (grokipedia.com/page/Kazakh_famine_of_1930%E2%80%931933).
- Judge medium (framing) and fact-check uncertain: 'ordinary or petty crimes' softened the record. The context now says what Stalin's laws counted as a crime (F18, F31). Stem and choices unchanged, so the hash is the same. The audit: Context. The fact sheet (F31) says some scholars argue for more; the context leaves that out, so the count reads as settled at the low end (en.wikipedia.org/wiki/Gulag: Alexopoulos, Nakonechnyi). The audit: Stem (its hash will change). The NKVD's Special Council sentenced him in his absence on 7 July 1945 (en.wikipedia.org/wiki/Aleksandr_Solzhenitsyn).

**The teaching card** (750 words; the player opens it with C):

> Joseph Stalin ruled the Soviet Union, the Communist state that replaced old Russia, from the late 1920s until he died in 1953. He set out to make it an industrial power in ten years. His orders killed millions of its people, by hunger, in camps and by shooting, and witnesses kept the record.
>
> The Communist Party made Stalin its general secretary in 1922. Lenin, who led the state, meant the post for office work. But the general secretary decided who got jobs in the party, and local bosses who owed their places to Stalin backed him against his rivals. Lenin's last notes asked the party to remove him, but its leaders did not publish them. Lenin died in 1924, and by 1929 Stalin had driven his chief rival, Leon Trotsky, out of the country.
>
> Stalin's first five-year plan set high targets for steel, coal and machines, and he would not ease them when food ran short. In 1931 he told factory directors that old Russia had been beaten again and again for being backward, and that any country that falls behind gets beaten. The villages paid: his government took their grain to feed the cities and to sell abroad for machines.
>
> From late 1929 his officials forced peasants (small farmers) into collective farms, which took over each family's fields, tools and animals. Rather than hand over their animals, many families slaughtered them; in one region a quarter of the cattle died in three months. The police called those who refused kulaks, or rich peasants, and deported about 1.8 million people under that name.
>
> In late 1932 Stalin sent Vyacheslav Molotov and Lazar Kaganovich to take still more grain from Ukraine. Brigades carried food out of people's homes, and officials cut off trade with villages that gave too little. Most scholars count 3 to 5 million dead there. Ukrainians call this famine the Holodomor, from their words for hunger and for plague or death. Ukraine, the United States and over thirty other countries have recognized it as a genocide, the crime of trying to destroy a people. In January 1933 Stalin and Molotov secretly ordered the police to stop starving peasants from leaving Ukraine to look for bread. By March the police had stopped more than 219,000.
>
> The Welsh reporter Gareth Jones walked through the villages that month and told the world about the famine. The New York Times's man in Moscow, Walter Duranty, denied it in print. Yet Duranty privately told a British diplomat that hunger might have killed as many as 10 million people across the Soviet Union, more than most historians count. His readers never saw it.
>
> In August 1936 Stalin put sixteen men on trial in Moscow, among them the old party leaders Zinoviev and Kamenev, accused of plotting to murder him. It was a show trial, staged for the public. The case rested almost wholly on the confessions of the accused, which the secret police got in such trials by keeping prisoners awake, beating them and threatening their families. One man told of a meeting in 1932 at a hotel that had closed in 1917. Stalin's police shot all sixteen.
>
> The Great Terror, Stalin's mass arrests and shootings, soon reached far beyond the party. In July 1937 the police chief, Nikolai Yezhov, signed an order that gave each region its numbers in advance: how many people to shoot and how many to send to the camps. Local chiefs asked for more, and Stalin approved. The police's own files count 681,692 people shot in two years.
>
> The camps were called the Gulag. Some 18 million people passed through camps and labor colonies between 1930 and 1953, and at least 1.5 million died. Aleksandr Solzhenitsyn, an artillery captain at the front, got eight years in 1945 because he had criticized Stalin in letters to a friend. He later gathered the stories of over 200 prisoners in The Gulag Archipelago.
>
> The poet Anna Akhmatova, whose son Stalin's police had arrested, wrote of the wait outside the prisons in a poem, Requiem. Requiem was too dangerous to keep on paper, so about a dozen of Akhmatova's friends learned it by heart, and she burned the scraps they had read.
>
> In 1956 Nikita Khrushchev told a closed meeting of the party's congress that Stalin had ordered the torture and killing of loyal Communists and had built a cult around himself. This "secret speech" left out the famine and his own part in the Terror. Soviet newspapers first printed it in 1989.


"""Writes draft.json for sigurd-and-the-dragon (the writer's own scratch script)."""
import json
import pathlib

U = 'sigurd-and-the-dragon'
Q = []


def q(stem, answer, wrong, pos, context, facts, note):
    choices = list(wrong)
    choices.insert(pos, answer)
    assert len(set(choices)) == 4
    Q.append({'tier': 3, 'topic': U, 'strand': 'norse', 'question': stem, 'answer': answer, 'choices': choices,
              'context': context, 'facts': facts, 'grade_note': note})


# 1 the curse
q("Loki, who lived among the Norse gods, once killed an otter with a stone. But it was really a man's son, who could take an otter's "
  "shape. Among the Norse a death could be paid for. The father seized Loki and the two gods who were with him, and would let them go only "
  "for a heap of gold. So they sent Loki for it. He caught a dwarf named Andvari, and made him give up all the gold he had. The dwarf "
  "begged to keep one ring, because with it he could make more. Loki said that he would not be left with a penny, and took the ring too. In "
  "Snorri's book of the old tales, what did the dwarf say about the ring then?",
  "It would be the ruin of everyone who owned it",
  ["It would make no more gold for anyone but him", "It would find its own way back to him one day",
   "It would never come off the hand that wore it"], 1,
  "That suited him well enough, Loki said, and he would pass the word on to whoever got the ring. The father took it with the rest of "
  "the gold, and before long he was killed for it in his own family.",
  ["F1", "F2", "F3", "F4"],
  "The cursed ring starts the whole tale, and many a ring in later stories comes from it.")

# 2 how a man became a dragon
q("Fafnir was born a man, says the Saga of the Volsungs, an old Norse book. He was the biggest and grimmest of three brothers. One "
  "of the three was killed, and their father was paid for the death with a great heap of gold. Fafnir murdered his father and took it. "
  "His other brother, Regin, was left with nothing. By the time the hero Sigurd heard of Fafnir, he was a dragon, lying out on a "
  "heath. How does the saga say that he had turned into one?",
  "He grew so evil, sharing the gold with nobody, that he became one",
  ["The god Odin punished him for the murder, and drove him out in that shape",
   "His father cursed him as he was dying, and he woke up the next day as one",
   "He ate a dragon's heart, so that no thief could ever take the gold from him"], 2,
  "The saga tells of no spell and no angry god. \"So evil he grew,\" says Regin, who went away and worked as a smith for a king. "
  "Snorri, who tells the tale too, says that Fafnir turned himself into a serpent and lay down on the gold.",
  ["F5", "F6", "F7"],
  "The best-known dragon of the North was a man first; a 7th grader can see what the gold did to him.")

# 3 the sword
q("Young Sigurd was going to fight a dragon, and he needed a good enough sword. In the Norse Saga of the Volsungs, Regin, the smith who "
  "had brought him up, made him one. Sigurd struck it on the anvil, the iron block on which a smith hammers, and the sword broke. Regin "
  "made another, and that broke too. Sigurd's father, King Sigmund, had been a great warrior, and had fallen in battle before Sigurd was "
  "born. Sigurd and his mother lived at the court of another king. What did Sigurd do now?",
  "He asked his mother for the pieces of his father's broken sword",
  ["He asked his mother to get him the sword that the king himself wore",
   "He opened his father's grave, and took the sword that lay in it",
   "He called on the god Odin, who came and gave him a sword of his own"], 0,
  "Odin had given Sigmund that sword, and Odin himself broke it in Sigmund's last battle. The dying king told his wife to keep the "
  "pieces for their son. Regin forged them into one blade, named Gram. Sigurd struck the anvil with it, and this time it was the anvil "
  "that split, right down to its base.",
  ["F8", "F9", "F10", "F11"],
  "The sword forged again from its pieces is one of the great scenes of the tale, and later writers took it up.")

# 4 the pits
q("The dragon Fafnir always crawled down the same path when he went to drink, in the Norse Saga of the Volsungs. The smith Regin wanted "
  "him dead, and told young Sigurd how to do it. He should dig a pit in the path, sit in it, and stab the dragon from below as it passed "
  "over him. Then Regin hurried off, for he was afraid. As Sigurd was digging, an old man with a long beard came by and asked what he was "
  "doing. That was bad advice, the old man said. Sigurd should dig several pits, and sit in just one of them. What were the others for?",
  "The dragon's blood would run off into them, and away from him",
  ["The dragon would not know in which of them he was hiding", "The dragon would sink into them, and could not turn on him",
   "He could move from one to the next, and strike many times"], 3,
  "Sigurd had asked Regin what would happen when the blood came down on him, and Regin had only said that he was afraid of everything. "
  "The old man vanished when he had spoken. The saga does not name him here, but Odin, the chief of the gods, had come to Sigurd as just "
  "such an old man before.",
  ["F12", "F13", "F14"],
  "The pit is how the most famous dragon of the North was killed, and the second adviser shows what the first had left out.")

# 5 the dying dragon
q("Sigurd had stabbed the dragon Fafnir, in the Norse Saga of the Volsungs, and the two of them talked while the dragon lay dying. "
  "Fafnir, who breathed poison, had once been a man, and the smith Regin was his brother. The gold that he guarded had been their "
  "father's, and Regin had never been given any of it. It was Regin who had brought Sigurd up, made him a sword and sent him here, and then "
  "gone off to hide. Fafnir said that his own death was Regin's work, but that one thing gladdened his heart. What was it?",
  "Regin would bring about Sigurd's death as well",
  ["Regin would be called a coward for it forever", "Sigurd had breathed his poison, and was near death too",
   "Regin would never find out where the gold lay"], 2,
  "Fafnir told Sigurd to get on his horse and ride away as fast as he could. Sigurd answered that he would have the gold first, for every "
  "brave man wants wealth until the day he dies. He was warned about Regin a second time soon afterward, and then he struck first.",
  ["F15", "F16", "F17"],
  "The dying dragon is the first to tell the hero what the man who raised him is planning.")

# 6 the blood
q("The hero Sigurd had killed a dragon, in the Norse Saga of the Volsungs. Regin, the smith who had brought him up, wanted to eat the "
  "dragon's heart, and did not say why. He asked Sigurd to roast it for him. Sigurd held it over the fire on a stick, and in the bushes "
  "beside him there was a great chattering. When the juice bubbled out, he touched the heart to feel if it was done, and then put his "
  "finger in his mouth. The dragon's blood was on it. What happened when he tasted it?",
  "He could understand what the birds were saying",
  ["He could hear the dead dragon speaking to him", "He could change his shape whenever he wanted",
   "He could see the place where the gold was hidden"], 0,
  "They were talking about him. He ought to eat the heart himself, said one, and be the wisest of men. Regin meant to betray him, said "
  "another. Sigurd drew his sword and cut off Regin's head. Then he ate some of the heart, and rode off to find the dragon's gold.",
  ["F18", "F19", "F20"],
  "The taste of the dragon's blood is one of the best-known moments of the tale, and it saves the hero's life.")

# 7 the oath
q("Sigurd, who had killed a dragon, saw a light on a mountain like a great fire, burning right up to the sky. In the Norse Saga of the "
  "Volsungs, he found someone asleep there in full armor, and it was a woman. She was Brynhild, a shield maiden, who went to war as men "
  "did. Two kings had fought each other, and Odin, the chief of the gods, had promised one of them the victory. Brynhild killed that one, "
  "and the saga does not say why. So Odin put her to sleep with a thorn. She would never win another battle, he told her, and she would "
  "have to marry. She answered him with an oath. What did she swear?",
  "She would never marry a man who knew what fear was",
  ["She would never love the man who was chosen for her", "She would never marry a king, or the son of a king",
   "She would never marry a man who prayed to Odin"], 1,
  "Sigurd had cut her armor open with his sword and woken her. She would choose him, she said, out of all the men in the world, and they "
  "swore to marry each other. In an older poem it is Odin himself who orders that only a man without fear can wake her.",
  ["F21", "F22", "F23", "F24"],
  "Brynhild's oath explains why only one man was right for her, and why being tricked was past forgiving.")

# 8 he remembers
q("Sigurd and the shield maiden Brynhild had sworn to marry each other, in the Norse Saga of the Volsungs. Then a queen who wanted him for "
  "her own daughter gave him a magic drink, and he forgot Brynhild. He married the daughter, and he and her brother Gunnar swore to be "
  "brothers to each other. Gunnar wanted to marry Brynhild, who had sworn to take the man who rode through the fire around her hall. No horse would "
  "carry Gunnar in. So Sigurd, made by magic to look like Gunnar, did it for him, and Brynhild married Gunnar. As the wedding feast ended, "
  "Sigurd remembered everything he had promised her. What did he do?",
  "He kept it to himself, and left things as they were",
  ["He told Gunnar the truth, and asked him to let her go", "He went to Brynhild, and told her about the magic drink",
   "He asked the queen for another drink, to forget again"], 2,
  "The saga does not say why the drink lost its power. Long afterward, when Brynhild had learned the truth, he told her that he had been "
  "sorry she was not his wife, and had put the trouble away from him. It was too late to tell her that, she said.",
  ["F25", "F26", "F27", "F28", "F29"],
  "Two oaths pull one man here, and his silence brings on the ruin: the kind of choice a 7th grader can weigh.")

# 9 the ring at the river
q("Brynhild had sworn to marry only the man who rode through the fire around her hall. In the Norse Saga of the Volsungs, she believed "
  "that her husband Gunnar had done it. It was really Sigurd, made by magic to look like Gunnar. One day she went to bathe in the river "
  "with Sigurd's wife, Gudrun. She waded out farther, for she would not be Gudrun's equal even there. Her own husband had ridden through "
  "the fire, she said, and Sigurd was only a king's servant. Gudrun was furious, and told her who had really come to her through the fire. "
  "What proved that it was true?",
  "Gudrun had on a ring that Brynhild had given to the rider",
  ["Gudrun knew the words that Brynhild had said to the rider", "Gudrun had the cloak that the fire had burned on the rider",
   "Gudrun called Sigurd, and he took on Gunnar's shape again"], 3,
  "Brynhild knew the ring, and she turned as pale as a dead woman and did not speak a word all evening. It was the ring that Loki "
  "had once taken from a dwarf, and Sigurd had found it with the dragon's gold. Snorri tells it a little differently: there the ring is on "
  "Brynhild's own finger.",
  ["F30", "F31", "F32"],
  "The quarrel at the river is the turn of the whole tale: a boast brings the truth out.")

# 10 the end
q("Brynhild, a shield maiden, and the hero Sigurd had sworn to marry each other. But in the Norse Saga of the Volsungs, a magic drink made "
  "him forget her, and he went to her in the shape of his friend Gunnar and won her for him. When she found out, she told Gunnar that he "
  "would lose her unless Sigurd died. Gunnar had sworn to be a brother to Sigurd, so he sent a younger brother, who had sworn nothing, and "
  "Sigurd was killed in his bed. His wife cried out, and Brynhild heard it and laughed aloud. But her face had turned pale, and Gunnar saw "
  "that she was not glad. What became of Brynhild?",
  "She took her own life, and was burned beside Sigurd, as she had asked",
  ["She left Gunnar, and lived beside Sigurd's grave for the rest of her days",
   "She went home to her brother, and came back with an army against Gunnar",
   "She put on her armor again, and went to war until somebody killed her"], 1,
  "First she told Gunnar that Sigurd had always kept faith with him, and had laid a drawn sword between himself and her. Gunnar and his "
  "brother got the gold, and it brought them to their deaths in turn. They had sunk it in the Rhine, Snorri says, and nobody has ever found it.",
  ["F33", "F34", "F35", "F36", "F37"],
  "The end shows what the trick and the silence cost, and that she had loved the man whose death she asked for.")

out = pathlib.Path(__file__).with_name('draft.json')
out.write_text(json.dumps({'unit': U, 'questions': Q}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
for x in Q:
    n = len(x['question']) + sum(map(len, x['choices']))
    print(n, len(x['question'].split()), [len(c) for c in x['choices']], x['choices'].index(x['answer']))

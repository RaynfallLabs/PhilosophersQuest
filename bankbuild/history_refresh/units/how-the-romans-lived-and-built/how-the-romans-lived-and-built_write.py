import json, pathlib
U='how-the-romans-lived-and-built'
Q=[]
def q(strand, stem, ans, choices, ctx, facts, note):
    assert ans in choices and len(set(choices))==4, stem
    Q.append({"tier":2,"topic":U,"strand":strand,"question":stem,"answer":ans,"choices":choices,"context":ctx,"facts":facts,"grade_note":note})
q("life",
 "Roman builders mixed lime, broken stone and a special powder to make a concrete that set hard even under the sea. King Herod had shiploads of the powder brought all the way from Italy to build a harbor at Caesarea, in what is now Israel, about 20 BC. What was the powder?",
 "Ash from a volcano",
 ["Dust from white marble","Ash from a volcano","Ash from burned oak logs","Salt from dried seawater"],
 "The ash came from the country around Mount Vesuvius, on the Bay of Naples. Vitruvius, a Roman builder, wrote that this powder gave \"astonishing results.\" With concrete the Romans could build harbors, thick walls and wide domes faster than they could carve them out of stone.",
 ["F1","F2","F3"],
 "Concrete is the first thing a 6th-grade unit names among Rome's gifts to builders (California 6.7.8).")
q("life",
 "The emperor Hadrian's builders finished a great round hall about 1,900 years ago and covered it with a dome of concrete. No other dome in the world made of concrete with no steel inside is as wide. A round hole at the top, open to the sky, lets in the sun and the rain. What is the building called?",
 "The Pantheon",
 ["The Colosseum","The Parthenon","Hagia Sophia","The Pantheon"],
 "The dome of the Pantheon, in Rome, is about 142 feet across, and drains in the floor carry off the rain. A pope made the building a church in AD 609, and it is one still. The Parthenon, with almost the same name, is a much older temple in Athens and has no dome.",
 ["F4","F5","F6"],
 "The Pantheon and its dome are in every 6th-grade chapter on Roman building; Pantheon for Parthenon is the usual mix-up.")
q("life",
 "Eleven aqueducts brought water to the city of Rome from springs and rivers in the country. The longest channel ran for more than 50 miles, and the water flowed gently downhill the whole way. Where did most of the channels run?",
 "Under the ground",
 ["On top of tall arches","Beside the paved roads","Under the ground","Along the river Tiber"],
 "The channels ran for nearly 500 miles in all, and only about 30 of those miles stood above the ground. A buried channel kept the water clean and was hard for an enemy to cut. The tall arches that people remember carried the water across valleys.",
 ["F7","F8"],
 "Grade 6 goes one step past what an aqueduct is (T1) to how it worked.")
q("ideas",
 "Appius Claudius, a high official of Rome, began one of its first great roads in 312 BC. The Appian Way ran south for about 120 miles, over hills and through marshes, as straight as the builders could make it. What did Rome first need the road for?",
 "To send its soldiers to a war",
 ["To bring marble to its builders","To send its soldiers to a war","To take travelers to a temple","To carry its letters to Greece"],
 "Rome was at war with the Samnites, a people of the mountains to the south, and an army and its supplies could move fast on a good road. Traders and travelers soon used it too. In time the Romans laid more than 50,000 miles of road paved with stone.",
 ["F9","F10","F11"],
 "Roads built first for the army are the standard 6th-grade 'why' about Roman roads, and the Appian Way is the road the texts name.")
q("life",
 "Roman builders raised an aqueduct 93 feet high at Segovia, in Spain, about 1,900 years ago. They stacked up more than 20,000 blocks of granite and used no mortar, the paste that holds bricks together. It still stands, and it carried water until 1973. What holds the stones up?",
 "The stones in its arches press on each other",
 ["Iron pins join each stone to the next one","Melted lead was poured between the stones","Wooden beams run through the middle of it","The stones in its arches press on each other"],
 "The stones of an arch are cut like wedges and lean on each other in a curve, so the weight above only squeezes them tighter. The wedge at the very top is called the keystone. Other peoples knew the arch before, but the Romans were the first to use it nearly everywhere. The Colosseum's outer wall did have iron clamps, about 300 tons of them.",
 ["F12","F13","F14"],
 "The arch is the first building idea a 6th grader learns from Rome; this asks how it works, not its name.")
q("life",
 "Most people in the city of Rome did not own a house. They rented rooms in apartment houses, many of them four, five or six floors high, with shops along the street. Which rooms usually cost the least?",
 "The ones at the top",
 ["The ones behind the shops","The ones at the top","The ones on the middle floors","The ones around the courtyard"],
 "Tenants at the top had the smallest rooms and the most stairs, and most of them had to carry up their water from a fountain. They were also in the most danger in a fire. Juvenal, a Roman poet, wrote that when a fire began at the bottom of the stairs, the man under the roof tiles was the last to burn.",
 ["F15","F16","F17"],
 "Apartment houses and how the poor lived are standard 6th-grade daily life in Rome.")
q("evidence",
 "Roman owners locked iron collars around the necks of some of their slaves, and about 45 of the collars survive. One of them, made about 1,600 years ago, is in a museum in Rome. It still has a bronze tag with words cut into it. What does the tag tell anyone who reads it?",
 "The wearer has run away and must be held",
 ["The wearer is for sale, and at what price","The wearer has bought freedom from a master","The wearer has run away and must be held","The wearer is a thief and must be watched"],
 "The tag says, \"I have run away; hold me. When you have brought me back to my master Zoninus, you will receive a gold coin.\" Historians guess that at least one person in ten in the empire was a slave, and two or three in ten in Italy. Most had been captured in war or born to a slave mother.",
 ["F18","F19"],
 "Slavery is core to 6th-grade Rome; the collar is evidence a student can read for himself.")
q("ideas",
 "King Philip V of Macedon wrote to a Greek city about 215 BC and told it to learn from the Romans. He pointed to what they did with a slave whose master set him free. What did the Romans do with such a man?",
 "They made him a citizen",
 ["They trained him as a soldier","They gave him a small farm","They sent him to his homeland","They made him a citizen"],
 "A slave who was freed by the proper law became a Roman citizen. He could vote, though he could not hold high office, and children born to him afterward had all the rights of citizens. In Athens a freed slave stayed an outsider, and hardly any ever became citizens.",
 ["F20","F21","F22"],
 "Citizens, slaves and freedmen are the classes a 6th grader learns; that a freed slave became a citizen set Rome apart.")
q("ideas",
 "Roman judges sometimes had a man in front of them whom people suspected of a crime. The emperor Trajan wrote that no one should be found guilty on suspicion alone. One thing, he said, was better than punishing an innocent man. What was it?",
 "Letting a guilty man go unpunished",
 ["Making the man swear before the gods","Sending the man away from the city","Letting a guilty man go unpunished","Holding the man until he confessed"],
 "Another Roman rule said that the accuser had to prove the charge. Lawyers studied these rules for centuries, and our own rule, \"innocent until proven guilty,\" has roots in them. Rome did not give everyone a fair trial: its judges could have slaves tortured to make them talk.",
 ["F23","F24"],
 "California 6.7.8 asks for the legacy of Roman law; 'innocent until proven guilty' is the piece 6th-grade texts name.")
q("ideas",
 "The emperor Caracalla made nearly every free person in the empire a Roman citizen in AD 212. He said that he did it to thank the gods. Cassius Dio, a senator of the time who thought him a bad emperor, wrote that the honor was only for show. What did Dio say that Caracalla really wanted?",
 "More money from taxes",
 ["More soldiers for his army","More money from taxes","More builders for his baths","More friends in the Senate"],
 "Dio explained that citizens paid some taxes that foreigners did not. Before that year a foreigner could earn citizenship by serving twenty-five years in the army's helper troops. Whatever Caracalla's reason was, free people from Britain to Syria could now call themselves Romans.",
 ["F26","F27","F28","F29"],
 "Citizenship spreading to the whole empire is 6th-grade content on Roman law and government (TEKS, California 6.7.3).")
q("people",
 "Pliny the Younger was seventeen when Mount Vesuvius erupted in AD 79. His uncle, who commanded the Roman fleet in the bay, was setting out for a closer look and asked him to come along. Pliny said no, and he lived to write the only eyewitness account that we have. Why did he stay behind, as he told it?",
 "He had homework to do",
 ["He was afraid of the sea","He was sick with a fever","He had homework to do","He had ships to guard"],
 "His uncle, Pliny the Elder, had given him the work himself. Then a call for help came, and the uncle took his warships toward the mountain to save people. He died on the shore. About twenty-five years later Pliny told the story in two letters to the historian Tacitus.",
 ["F30","F31"],
 "Pliny's letter is the source every 6th-grade lesson on Pompeii uses.")
p=pathlib.Path(__file__).with_name('draft.json')
p.write_text(json.dumps({"unit":U,"questions":Q},ensure_ascii=False,indent=1),encoding='utf-8')
for x in Q: print(len(x['question'])+sum(map(len,x['choices'])), len(x['question'].split()), x['choices'].index(x['answer']), x['answer'])

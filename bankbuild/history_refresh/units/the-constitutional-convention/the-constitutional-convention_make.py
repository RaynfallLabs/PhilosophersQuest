import json,os
T="the-constitutional-convention"
def q(strand,stem,key,wrong,ctx,facts,note,pos):
    ch=list(wrong); ch.insert(pos,key)
    assert len(ch)==4 and len(set(ch))==4
    return {"tier":4,"topic":T,"strand":strand,"question":stem,"answer":key,"choices":ch,"context":ctx,"facts":facts,"grade_note":note}
Q=[
q("events","The Articles of Confederation, the country's first plan of government, let Congress ask the states for money but not tax anyone. Congress wanted a small tax on imports, and in 1782 Rhode Island alone voted no. One no was enough to kill it. The next June about 400 men surrounded the building in Philadelphia where Congress was meeting, and Congress fled to New Jersey. Who were they?",
  "Soldiers of the country's own army",["Farmers who had lost their land for debt","Loyalists who had lost their homes","Sailors with no work since the war"],
  "They had not been paid. Congress had asked the states for about 10 million dollars and got about 1.5 million, and Pennsylvania's leaders would not call out the militia to protect it.",
  ["F1","F2","F4"],"Grade 8 US history teaches the weaknesses of the Articles of Confederation: no power to tax, and every state had to agree to a change.",1),
q("ideas","The Northwest Ordinance, passed by Congress in July 1787, let new states north of the Ohio River join the Union as equals of the old ones, and it banned slavery there. Every southern state that was present voted for it. William Grayson of Virginia told a friend why the southern members had agreed to the ban. What did he say they wanted to prevent?",
  "Tobacco and indigo being grown there",["Virginia's planters moving away to live there","A slave uprising far from any army","The price of slaves rising in Virginia"],
  "Southern planters sold those crops and wanted no rivals across the river; Grayson also spoke of \"other political reasons\" and did not name them. The ordinance let owners take back people who escaped there. Ohio, Indiana, Illinois, Michigan and Wisconsin all became free states.",
  ["F5","F6","F7","F8","F9"],"The Northwest Ordinance, its promise of equal new states and its ban on slavery, is a grade 8 standard.",2),
q("events","A few dozen rich men had bought up a great part of the war debt of Massachusetts. The state's lawmakers laid a heavy tax in 1786, largely to pay the war's debts, and a third of it was due in gold or silver, which few farmers had. The state seized the cattle and land of men who could not pay. That August farmers who had fought in the war began the rising called Shays's Rebellion. What did they do first?",
  "They stopped the judges from holding court",["They took the guns in the Springfield arsenal","They marched on the statehouse in Boston","They held back the food that Boston needed"],
  "A closed court could not take a man's farm. Congress had no money for soldiers, so rich merchants paid for an army, and it broke the rising early in 1787. The voters then put out the governor, and the new lawmakers cut the tax.",
  ["F10","F11","F12","F13","F15","F16"],"Shays's Rebellion, its causes and its part in the call for a new plan of government, is a grade 8 standard.",0),
q("life","Rhode Island's lawmakers tried to help men in debt in 1786. They printed paper money and ordered everyone to take it at its full face value, though it was soon worth far less. Half the shops in Providence and Newport shut their doors. A historian of the state wrote that some men hardly dared to walk down the street. Whom were they afraid to meet?",
  "Men who owed them money",["Men who had lent them money","Men who had come to tax their gold","Men who wanted to buy their land"],
  "A man who owed a real debt could now pay it in bad paper, and a lender who refused could lose the whole debt. By 1789 it took 15 pounds in paper to match one in coin. The people who had lent or saved money bore the loss, and the lawmakers gave up the rule.",
  ["F18","F19","F20"],"Grade 8 teaches the money troubles of the 1780s, the states' paper money and the quarrel of debtors and creditors.",3),
q("evidence","Guards stood at the doors of the Constitutional Convention in the summer of 1787, and the windows stayed shut in the heat. The delegates had agreed to tell no one outside what was said. James Madison sat near the front and wrote down the debates day by day. When were his notes printed for people to read?",
  "When every delegate was dead",["When the states voted on the plan","When Madison became president","When George Washington died"],
  "The notes were printed in 1840. Madison would not publish them while he lived, and when he died in 1836 he was the last of the 55 delegates. Most of what is known about who said what in that room comes from them.",
  ["F22","F23","F24"],"Grade 8 students read from Madison's notes, the main source for the Convention, and learn that its debates were secret.",1),
q("people","Large states such as Virginia wanted seats in Congress shared out by population. Small states such as Delaware wanted one vote for each state. Roger Sherman of Connecticut had an answer, the Great Compromise: one house for each side. Before it passed, Gunning Bedford of Delaware warned the large states what the small ones would do if the Union broke up over it. What was his warning?",
  "They would find a foreign ally",["They would form a country of their own","They would stop paying the war debt","They would shut their ports to the rest"],
  "A foreign ally, he said, would \"take them by the hand and do them justice.\" Another delegate scolded him for it. The Great Compromise passed on July 16, 1787, by five states to four.",
  ["F25","F26","F27"],"The Great Compromise and what large and small states wanted is a core grade 8 standard.",2),
q("ideas","The delegates had to settle how slaves would be counted when seats in the House of Representatives were shared out by population. Their bargain, the Three-Fifths Compromise, counted three of every five. Pierce Butler of South Carolina, who owned a great many slaves, had asked for something different. What did he want?",
  "Every slave counted the same as a free person",["No slave counted, since none could vote","Slaves counted for taxes but not for seats","Each state left to count its slaves as it chose"],
  "Butler wanted more seats for South Carolina, not votes for slaves. Gouverneur Morris of Pennsylvania took the other side: \"Are they men? Then make them Citizens and let them vote.\" The bargain gave the slave states 47 seats in 1793, where a count of free people would have given them 33.",
  ["F28","F29","F30","F31","F32"],"The Three-Fifths Compromise, and which side wanted which count, is a core grade 8 standard.",3),
q("ideas","John Rutledge of South Carolina told the Convention that his state, North Carolina and Georgia would not join the new Union if Congress could stop the slave trade from Africa. The Convention gave way, and Congress could not ban the trade for twenty years. The far southern states had struck a bargain: they gave up a rule that would have made laws on shipping hard to pass. Whose delegates had made that bargain with them?",
  "Those of Massachusetts and Connecticut",["Those of Pennsylvania and New Jersey","Those of Virginia and Delaware","Those of New York and Rhode Island"],
  "New Hampshire voted with them for the twenty years. New Jersey, Pennsylvania, Delaware and Virginia voted no, and James Madison warned that the delay would bring \"all the mischief\" of the trade. The Constitution never uses the word \"slave\", and Frederick Douglass later pointed to that when he used it against slavery.",
  ["F33","F34","F35","F36"],"Grade 8 teaches the Convention's compromise on trade and the slave trade.",0),
q("ideas","The delegates argued for weeks over how to choose a president. James Madison said in July 1787 that the people at large were the fittest to do it, but he saw \"one difficulty\" of \"a serious nature.\" Choosing electors would get around it, he said, and in September the Convention settled on the Electoral College. What was the difficulty that he named?",
  "Slaves could not vote, so the South would have less say",["Voters would know too little about men from other states","A few clever men would lead the voters astray","New western states would soon outvote the old ones"],
  "Each state got as many electors as it had members of Congress, so three-fifths of a state's slaves added to its votes for president. Other delegates gave other reasons: Roger Sherman and George Mason thought that voters would know too little to choose well.",
  ["F37","F38","F39","F40"],"The Electoral College and why the delegates chose it is a grade 8 standard.",2),
q("people","George Mason of Virginia told the Convention that he would sooner chop off his right hand than sign the Constitution as it stood. In the last week he asked for a bill of rights, which he said could be written in a few hours. Elbridge Gerry of Massachusetts asked for a committee to write it. How did the states vote?",
  "Every state that voted said no",["It lost by the vote of one state","The states split evenly, so it failed","It passed, but too late to be written"],
  "Ten states voted, and all ten said no; Roger Sherman said that the states' own lists of rights were enough. Mason, Gerry and Edmund Randolph stayed to the last day and would not sign. The rest of the men in the room did, after four months of argument, and the country still lives under the plan they wrote.",
  ["F41","F42","F43"],"Grade 8 teaches why George Mason would not sign and how the missing bill of rights became the great objection.",1),
]
json.dump({"unit":T,"questions":Q},open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"draft.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
for i,x in enumerate(Q,1): print(i,len(x["question"])+sum(map(len,x["choices"])),len(x["question"].split()),[len(c) for c in x["choices"]],x["choices"].index(x["answer"]))

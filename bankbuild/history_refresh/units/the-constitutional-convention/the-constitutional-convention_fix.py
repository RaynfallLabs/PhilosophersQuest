import io
def sub(fn,pairs):
    s=io.open(fn,encoding='utf-8').read()
    for a,b in pairs:
        assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
    io.open(fn,'w',encoding='utf-8',newline='\n').write(s)
sub('the-constitutional-convention_make.py',[
("They had fought the war and had not been paid. Congress","They had not been paid. Congress"),
("They took the guns from the state's arsenal","They took the guns in the Springfield arsenal"),
("By 1789 it took 15 paper dollars to match one in coin.","By 1789 it took 15 pounds in paper to match one in coin."),
(" James Madison wrote down the debates day by day, and in later years Americans quarreled over what the delegates had meant. When were his notes printed at last?"," James Madison sat near the front and wrote down the debates day by day. When were his notes printed for people to read?"),
("by five states to four, so one vote the other way might have ended the meeting.","by five states to four."),
("Gouverneur Morris of Pennsylvania answered,","Gouverneur Morris of Pennsylvania took the other side:"),
("Each state left to count slaves as it chose","Each state left to count its slaves as it chose"),
("Voters would know too little about men from far away","Voters would know too little about men from other states"),
("All three New England states there voted for the twenty years.","New Hampshire voted with them for the twenty years."),
])
sub('facts.md',[
("https://avalon.law.yale.edu/18th_century/debates_825.asp\nF35","https://avalon.law.yale.edu/18th_century/debates_825.asp ; https://en.wikipedia.org/wiki/Robert_Yates_(politician) (search: Yates and Lansing left in July, and Hamilton alone could not cast the state's vote)\nF35"),
("and in 1860 he pointed to that silence.","and in 1860 he pointed out that the words were nowhere in it."),
("detail/frederick-douglass-the-constitution-is-it-pro-slavery-or-anti-slavery-1860 (search)","detail/frederick-douglass-the-constitution-is-it-pro-slavery-or-anti-slavery-1860"),
("They had petitioned first, and what they shut was the courts (F10 to F13).","Their towns had sent petition after petition, and the legislature went home in 1786 without taking them up; then they shut the courts (F10 to F13; https://en.wikipedia.org/wiki/Shays%27s_Rebellion)."),
("free black people were counted in full (F30).","the count took in \"the whole Number of free Persons\", black or white (F30; https://www.archives.gov/founding-docs/constitution-transcript)."),
])
s=io.open('facts.md',encoding='utf-8').read()
s=s.replace("\n## Myths and mix-ups","""F45. The draft of the Constitution began "We the People of the States of New-Hampshire, Massachusetts" and went on down the list. Gouverneur Morris, who wrote the final wording for the Committee of Style, made it "We the People of the United States". The reason usually given is that nine states were enough to start the new government and no one knew which would agree; that is the historians' reading, not Morris's own words. https://www.nps.gov/inde/learn/historyculture/the-committee-of-style-and-arrangement.htm (search) ; https://www.law.cornell.edu/constitution-conan/preamble/historical-background-of-the-preamble (search)
F46. William Pierce, a delegate from Georgia, told how a member dropped his copy of the secret plan. Washington scolded the room, threw the paper on the table for its owner to take, and walked out; no one ever owned to it. https://www.consource.org/document/william-pierce-anecdote/20130122083251/ (search) ; https://historynet.com/how-the-us-constitution-formed-america/ (search)

## Myths and mix-ups""",1)
s+="""
## Self-check
(a) What a bright 12-year-old who knows no history would guess from the stem alone, the key covered. (b) Wrong
choices that the stem's own words rule out. (c) What the key has that no wrong choice has.

| Q | Key | (a) The guess | (b) Ruled out | (c) The key alone has |
|---|---|---|---|---|
| 1 the Articles | Soldiers of the country's own army | Farmers or merchants angry about taxes. A sharp child may go from "no money" to unpaid soldiers, which is the lesson | None | Nothing: four groups of people with a grievance |
| 2 the Northwest Ordinance | Tobacco and indigo being grown there | Planters moving away, or a slave uprising | None | Nothing by kind: four things to prevent, two about trade and prices. It alone names a crop |
| 3 Shays's Rebellion | They stopped the judges from holding court | March on Boston, or take the guns | None | Nothing: two about guns or marching, two that stop something |
| 4 Rhode Island's paper | Men who owed them money | Men who had lent them money, which is why people hide | None | Nothing: four kinds of men. It and the obvious guess are a pair, on purpose |
| 5 Madison's notes | When every delegate was dead | When the states voted, or Madison's presidency. The secrecy may lead a sharp child to a death | None | Nothing: two choices are deaths, two are public events |
| 6 the Great Compromise | They would find a foreign ally | A country of their own | None | Nothing: four threats |
| 7 three-fifths | Every slave counted the same as a free person | No slave counted, from a slave owner | None ("something different" shuts out only three-fifths) | Nothing: four ways to count. It reads as the kind choice, and that is the trap |
| 8 the slave trade | Those of Massachusetts and Connecticut | New York and Rhode Island, for their harbors | None by the stem's words | Nothing: four pairs of states |
| 9 the Electoral College | Slaves could not vote, so the South would have less say | Voters would know too little | None | It alone names slaves; the stem does not |
| 10 George Mason | Every state that voted said no | Lost by one vote | None | Nothing: three of the four are defeats |

Each wrong choice was then put into the stem as if it were true, and the rest still makes sense. In Q1 any of the
four crowds could drive Congress out of a town that would not guard it. In Q5 notes printed for the vote of the
states, or by a President Madison, would fit the stem as well. In Q6 a union that broke up over votes fits all four
threats. In Q8 any northern or middle state might have wanted laws on shipping.

Changed because of this check:
- Q1 first asked what Congress did when the soldiers came (fled: with no money and no guards, nothing else is left). That is in the stem, and the crowd is the key. Their lack of pay is in the context only.
- Q2 first asked why "for a reason of business", which pointed at a crop.
- Q3's stem first said that the courts took the farms, which gave the key away. It now says that the state did.
- Q4 first called the frightened men "lenders", which left one choice that fitted.
- Q5 first asked when the notes were printed "at last", which said late, and had no rival death. Washington's is that rival.
- Q7's first stem said "something else" after naming the wish to count no slave, which killed a wrong choice.
- Q8's stem had Madison of Virginia protesting, which ruled out Virginia. That is in the context.
- Q9 leaves out "voters would favor a man of their own state" and "small states would never win", which Madison did name six days later (F38).
- Q7 and Q9 had the longest key; a wrong choice in each is now longer.

## Reserve questions (sourced as marked; not in draft.json)
- R1 (evidence, F44). The best of the reserve, and worth an eleventh place. "Elizabeth Powel of Philadelphia is said to have asked Benjamin Franklin what the Convention had made, a republic or a monarchy. 'A republic,' he replied, 'if you can keep it.' When she was old she could not remember it. Where does the story come from?" Key: "The journal of another delegate". Wrong: "Madison's notes of the debates", "Franklin's own story of his life", "A newspaper of September 1787". Context: James McHenry of Maryland wrote it down at the time and named the lady. Powel wrote in 1814 that she could not deny it. Franklin's story of his life stops long before 1787. (Check that last point, and that no newspaper of 1787 printed it.)
- R2 (events, F15). "Congress had no money to send soldiers against the farmers of Shays's Rebellion, and Massachusetts had little to spare. Benjamin Lincoln led about 3,000 men against them all the same. Who paid for his army?" Key: "More than a hundred rich merchants". Wrong: "The bankers of Amsterdam", "The towns that the farmers came from", "George Washington, from his own purse". If this is used, take the merchants out of Q3's context.
- R3 (people, F45). "The draft of the Constitution began with a list of the states, from New Hampshire down to Georgia. Gouverneur Morris cut the list and wrote 'the United States' in its place. What reason do historians give?" Key: "No one knew which states would agree to it". Wrong: "The states quarreled over whose name came first", "The list took up too much of the page", "New states in the West were about to join". Read only in search extracts; open a page before using it.
- R4 (people, F46). "A delegate dropped his copy of the secret plan, and it was handed to George Washington. He scolded the room, threw the paper on the table and told its owner to take it. Who claimed it?" Key: "No one". Read only in search extracts.
"""
io.open('facts.md','w',encoding='utf-8',newline='\n').write(s)

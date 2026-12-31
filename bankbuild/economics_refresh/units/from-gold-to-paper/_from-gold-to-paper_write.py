import json, os
U='from-gold-to-paper'
def q(stem, ans, choices, ctx, facts, note, twin=None):
    assert ans in choices and len(choices)==4 and len(set(choices))==4
    d={"tier":5,"topic":U,"strand":"money","question":stem,"answer":ans,"choices":choices,"context":ctx,"facts":facts,"grade_note":note}
    if twin: d["twin"]=twin
    n=len(stem)+sum(map(len,choices))
    print(n, len(stem.split()), stem[:50])
    assert n<=1200
    return d
Q=[]
Q.append(q(
"A $10 note that the United States government printed in 1900 was a promise. Whoever held it could bring it to the Treasury and have ten dollars in gold coin for it. The government had about $350 million of these notes out, and a law that President William McKinley signed that March set aside $150 million in gold to pay for them. Suppose that the government then wants a great fleet of warships and does not want to ask people for more taxes. It prints $500 million in new notes, just like the old ones, and the shipyards take them gladly. As the notes are spent, prices in America begin to climb, but a gold coin buys as much as ever in Britain or France. Next year the government means to pay for a second fleet, and then a third, in the same way. What will it have to do first, if the plan is not to break down?",
"Stop giving gold for its notes",
["Order shops to keep their prices down","Stop giving gold for its notes","Make the new notes easy to tell from the old","Order shops to take its notes at their full worth"],
"With prices climbing at home, a note is worth more as gold than as a note, so people bring in their notes, and $150 million cannot pay them all. While anyone may ask for gold, a government that prints too much soon has to stop. In 1892 and 1893, when the Treasury was putting out new notes each month to pay for silver, people brought back enough of them to take away $49 million in gold in about 14 months, and Congress ended the law.",
["F1","F2","F3","F4","F5"],
"The gold standard as a limit on the maker of money: grade 9 money and government (G9.6, Texas economics)."))
Q.append(q(
"Germany's central bank stopped giving gold for its paper money on July 31, 1914, the day before the country went to war. France and others did the same within days. The bank had not run out: it had been piling up gold for two years. But now it could print far more notes than its gold would cover, and the government used many of them to pay for the war. By the end of 1918 there was about five times as much money in Germany as before. Ludwig von Mises, an economist in Vienna, looked back in 1919. \"Not one cannon, not one grenade more\" had come of the printing press, he wrote. Cannons are made of steel and work, and Germany had only so much of either. The government could have paid for the same cannons with higher taxes. What did the notes do for it, by his account, that taxes would not have done?",
"They hid from people how much the war was taking from them",
["They left people with as much to eat and wear as before","They hid from people how much the war was taking from them","They put off the cost of the war until after it was over","They made the rich and the poor pay an equal share of the war"],
"The steel, the food and the work were used up during the war, whoever paid and however he paid. A tax shows each man his part of the cost. New notes take it by way of higher prices, and many people even thought that they were growing richer. Without the notes, Mises wrote, \"war-weariness would set in much earlier.\"",
["F6","F7","F8","F9","F10","F11"],
"1914 as the first great break with gold, and what printing does that a tax does not: grade 9 (G9.6)."))
Q.append(q(
"Frightened people were taking gold out of the banks early in 1933. President Franklin Roosevelt wanted it back, and in April he ordered Americans to hand in their gold by May 1. Each person could keep about $100 worth. For the rest he was paid in paper dollars, $20.67 for each ounce, which had been the price for about a hundred years. The banks passed the gold on. The next January Roosevelt signed a law that made all of it the property of the government, and a day later he set the price at $35. He hoped that this would raise other prices, which had fallen far. The government now had a gain of about $2.8 billion on its gold, and the Treasury kept it. Suppose that he had done things the other way round, first the new price and then the order. Who would have come out better than he or she did?",
"The people who handed in gold, who would have had more dollars for it",
["The government, which would have had its gain a year sooner","The people who handed in gold, who would have had more dollars for it","The banks, which would have passed on gold that was worth more","Nobody, since the same gold would have gone to the same place"],
"x",["F12"],"x"))
Q.pop()
json.dump({},open(os.devnull,'w'))

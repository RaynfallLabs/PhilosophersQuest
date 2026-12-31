import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
U = 'the-inflation-of-the-1970s'
Q = []
def q(stem, key, wrongs, pos, context, facts, note):
    assert len(wrongs) == 3 and key not in wrongs and len(set(wrongs)) == 3
    ch = list(wrongs); ch.insert(pos, key)
    n = len(stem) + sum(map(len, ch))
    assert n <= 1200, (n, key)
    print(n, key)
    Q.append({'tier': 5, 'topic': U, 'strand': 'money', 'question': stem, 'answer': key,
              'choices': ch, 'context': context, 'facts': facts, 'grade_note': note})

q("A tape machine was running in President Richard Nixon's office in March 1971 when he talked with Arthur Burns. Burns was the head of the Federal Reserve, America's central bank, which makes the country's money. A president may press him, but by law he does not take orders. When more money is made, banks lend more, people buy more, and shops and factories hire. Prices climb too, but most of that climb comes a year or two later. Nixon wanted to give the economy a push \"late summer and fall this year in order to affect next year,\" and he noted that there was a long lag. The next year, in November 1972, he was up for election. Suppose that money worked the other way round, with the higher prices first and the new jobs two years later. What would a president in his place have had reason to ask of Burns?",
  "To make little new money until the election was over",
  ["To make the same push, since the jobs would come in the end",
   "To make a bigger push, so that jobs came before the election",
   "To suit himself, since voters would notice nothing in time"], 1,
  "The order of things is what made the push worth asking for: the jobs come before the vote and the prices after it. Burns had warned in February 1971 of \"awful problems in 1972 and beyond\" if the banks were flooded with money, but that fall he made loans cheaper, and the country's money grew by about 13 percent in 1971 and again in 1972. On Election Day fewer people were out of work than a year before, and prices were climbing by less than 4 percent a year. They climbed by almost 9 percent in 1973 and by 12 in 1974.",
  ['F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7'],
  "How a central bank's new money works, and why its timing tempts a president, is grade 9 (G9.5, G9.6; CEE 16, 20).")

q("President Richard Nixon froze prices, wages and rents all over America on August 15, 1971. For ninety days nobody might raise them, and after that the government went on limiting how fast they could go up. A poll found that nearly three people in four liked the freeze. The same night Nixon cut the dollar's last tie to gold. So nothing but its own judgment now held back the Federal Reserve, the central bank that makes the country's money. At the end of 1972 Americans had about 28 percent more dollars than two years before, though the country was turning out only about 9 percent more goods and services. Yet prices had gone up by less than 4 percent in each of those years. Most of the limits ended in April 1974. What were such limits like?",
  "Holding down the needle of a speedometer while the car gains speed",
  ["Lifting a foot from the gas pedal so that the car slows down",
   "Stepping on the brake so hard that the car slides off the road",
   "Watching the needle of the speedometer climb and doing nothing"], 2,
  "The needle only shows the speed, and holding it down does not slow the car. The law could hold down the prices, but not the number of dollars waiting to be spent, and prices climbed by 12 percent in the course of 1974. Nixon had said in private in February 1971 that such controls \"in peacetime on a broad basis will not work,\" though he saw \"strong support\" for them.",
  ['F5', 'F6', 'F8', 'F9', 'F10', 'F11', 'F12'],
  "Price controls treat the sign and leave the cause: grade 9 inflation (G9.6), a step past the grade 7 shortage.")

q("Farmers in America killed about a million baby chicks in the early summer of 1973, many of them by drowning, because raising them would only lose money. The corn and soybeans that chickens eat had gone up steeply. In Mississippi it cost a farmer about 49 cents a pound to raise a chicken, and he was paid 40. President Richard Nixon had frozen prices again that June, for up to 60 days, to spare families at the grocery store. Stores and the wholesalers who sold to them could charge no more than they had in the first days of June. But Nixon left crops and animals on the farm free, since he feared that farmers would otherwise raise less. So the law let a farmer ask 49 cents for his chickens, or more. Why did nobody pay it?",
  "Those who bought from him could get no more when they sold",
  ["Shoppers would have bought some cheaper kind of meat instead",
   "Farmers were not allowed to take more than the frozen price",
   "Grain dealers would have raised the price of feed yet again"], 0,
  "The freeze reached the farm without naming it. A wholesaler who had to sell a chicken at the June price could not pay the farmer more for it, while the price of feed went on climbing. Time magazine warned that food might run short. A price cannot be held in one place alone, since each is tied to those before and after it.",
  ['F13', 'F14', 'F15', 'F16'],
  "How a controlled price works its way back to a seller whom the law left free: an application for grade 9 (G9.6, CEE 8).")

q("Prices had climbed by 12 percent in a year when President Gerald Ford spoke to Congress in October 1974. He called inflation, the climb in prices as a whole, public enemy number one. The law would force nobody, but that month he asked every American to help: to waste less, to hunt for bargains, to plant a garden and to save. He wore a button that said WIN, for \"Whip Inflation Now,\" and people wrote to the White House by the tens of thousands, most of them to ask for one. Meanwhile the country's money went on growing. Suppose that every family did as he asked. The Ruiz family eats less beef and puts the $30 a month that it saves into the bank, and so do all the others. What does that do to the climb in prices as a whole?",
  "Little, since the banks lend the $30 to others, who spend it",
  ["It slows the climb, since the $30 is no longer being spent",
   "It slows the climb, since stores must sell beef for less",
   "Little, since most families would soon grow tired of saving"], 3,
  "Beef may get cheaper, but the dollars go to something else: a bank earns nothing on money that it does not lend. A button could change who spent the dollars and on what, but not how many there were. There is good in saving, and a garden does add food. But prices as a whole climb when money grows faster than goods, and only the Federal Reserve, which makes the money, could change that. The program was given up in March 1975.",
  ['F17', 'F18', 'F19', 'F20', 'F6'],
  "Saving is not money destroyed; one price is not all prices: two grade 9 ideas in one case (G9.6, CEE 10, 19).")

q("Arthur Okun, an economist, had advised President Johnson in the 1960s. Many economists of those years believed that a country had to choose. If prices climbed faster, fewer people would be out of work, and if prices climbed more slowly, more people would be. In the 1970s prices raced while many people were out of work, and this was called stagflation. Okun took the yearly climb in prices and the share of workers without a job, both in percent, and added them into one number. On Election Day in 1976 it stood at 12.8, and Jimmy Carter held it up as a mark against President Ford. By the fall of 1980 it was over 20, and Ronald Reagan held it up as a mark against President Carter. People came to call it the misery index. What would those economists of the 1960s have expected such a sum to do over the years?",
  "Stay much the same, since one part would fall as the other rose",
  ["Climb in good years, since prices go up when people have work",
   "Climb year after year, since prices seldom come down again",
   "Drop in good years, since fewer people are then out of work"], 2,
  "For a time it did just that. In 1962 the climb in prices was about 1 percent and 5.5 percent of workers had no job. In 1966 it was 3 percent and 3.8 percent, so the sum had hardly moved. In 1980 it was 13.5 percent and 7.1. A sum that leaps like that means that the one trouble was not the price of being spared the other: a country could have both.",
  ['F21', 'F22', 'F23', 'F24', 'F6'],
  "Stagflation against the old trade-off, reasoned out from a number the players' grandparents heard on the news (CEE 19).")

q("Al makes kitchen tables in Ohio in 1979. Prices have climbed faster each year since 1976, and everybody counts on another climb. Al's workers ask for 10 percent more pay, since they think that food and rent will go up by that much. The sawmill asks 10 percent more for its wood, for the same reason. So Al signs with them both, and he puts up the price of a table by 10 percent. Every other table maker does it too, and so does nearly every business in the country. The Federal Reserve, the central bank, can make the extra dollars that such prices call for, and in the years before it has made them. Suppose that this year it makes none, so that families taken together have no more to spend than last year. What does Al find?",
  "He sells fewer tables, and he has to let a worker go",
  ["He sells as many tables as ever, since his rivals ask the same",
   "He sells as many tables as ever, since his buyers got raises too",
   "He goes back to the old price, and he is no worse off for it"], 0,
  "The same dollars at higher prices buy fewer things, so fewer hands are needed. Al cannot just go back, for he has promised the higher pay. To spare his worker, the Federal Reserve could make the dollars after all, but then everybody would have been right to count on the climb, and would do it again next year. As long as people expect higher prices, said Paul Volcker, the head of the Federal Reserve, in January 1980, the expectation \"tends to become a self-fulfilling prophecy.\"",
  ['F6', 'F25', 'F26', 'F27'],
  "How expected inflation keeps itself going, and why ending it costs jobs, is the grade 9 core of this story (G9.6, CEE 19).")

q("Oil from abroad cost America's refiners about $4 a barrel in 1973 and $12.50 in 1974. Arab countries had stopped selling to the United States because it helped Israel in a war. Prices as a whole climbed by 12 percent in the course of 1974, and many people said that oil was what drove prices up all through the 1970s. The Arab countries began to sell again that spring. Oil stayed costly, but from 1974 to 1978 its price went up by only about a sixth, half as fast as prices as a whole. And by 1976 the firms that burned oil had had two years to add what it cost them to the prices of their own goods. Suppose that oil alone had been driving prices up. What should prices as a whole have done from 1976 to 1978?",
  "Stopped climbing, at a level higher than that of 1973",
  ["Gone on climbing as before, since oil was still costly",
   "Climbed faster, as costly oil reached more and more goods",
   "Come back down to about the level where they were in 1973"], 1,
  "A thing that grows costly once lifts prices once. It cannot lift them again each year while it stands almost still. Yet prices climbed by about 5 percent in 1976, 7 percent in 1977 and 9 percent in 1978, faster every year. Over those three years the country's money grew by about 10 percent a year.",
  ['F5', 'F6', 'F28', 'F29'],
  "A one-time jump in one price against a lasting climb in all of them, the idea that separates grade 9 from grade 8 (G9.6).")

q("President Jimmy Carter put Paul Volcker at the head of the Federal Reserve, America's central bank, in August 1979. Prices had climbed by about 12 percent in a year, and Volcker meant to stop it. A board of seven votes on the rate of interest that the Federal Reserve asks when it lends to banks. When the rate goes up, loans cost more, fewer are made, and less new money comes into being. On September 18 the board raised it to 11 percent, and that ought to have cooled prices. But the vote was four to three, and it was made public. As soon as people heard of it, buyers bid the prices of gold and silver up sharply. They buy gold when they expect money to lose its worth. What had the count of the votes told them?",
  "The board would not raise the rate much further",
  ["The board had raised the rate much too far",
   "Costlier loans would push prices up still faster",
   "Banks would soon find other places to borrow"], 3,
  "Newspapers took the split to mean that the Federal Reserve was near the end of what it would do, and people went on counting on higher prices. Small steps, Volcker wrote later, had been \"too little, too late to influence expectations.\" On October 6 he called a meeting on a Saturday, and every member voted to hold back the money itself and let interest rates go where they would. The rate that banks ask one another was near 14 percent by the end of the year, and it later came near 20.",
  ['F25', 'F30', 'F31', 'F32', 'F33', 'F34'],
  "Why a gentle cure failed: people act on what they expect a central bank to do next (G9.5, G9.6).")

q("Dean borrowed money in 1980 to buy more land for his farm in Iowa. He is to pay the bank the same number of dollars each year for twenty years, at a rate of interest that will never change. The rate is high, because the bank expects prices to climb by about 10 percent a year. Dean expects that too, and he counts on his corn to go up along with everything else, as it did in the 1970s. But Paul Volcker, the head of the Federal Reserve, the country's central bank, holds back the making of new money. By 1983 prices, corn among them, climb by less than 4 percent a year. Dean still makes every payment on time. How have he and the bank come out, compared with what each expected when they signed?",
  "Dean has done worse, and the bank has done better",
  ["Dean has done better, and the bank has done worse",
   "Both have done better, since steady prices help everyone",
   "Both have done as they expected, since the payments are the same"], 1,
  "Each corn crop brings Dean fewer dollars than he counted on, but he owes just as many. The dollars that the bank gets buy more than it counted on. A fast climb in prices had favored those who owed money, and its end turned on them. Farm land in Iowa, which many had bought with borrowed money, lost about 65 percent of its price from 1981 to 1987. Many farmers could not pay, and then their banks lost too.",
  ['F6', 'F35', 'F36', 'F37', 'F38'],
  "Who gains and who loses when inflation differs from what was expected (CEE 19, grade 12 benchmark), turned about: its end has losers.")

q("Home builders put stamps on pieces of lumber and mailed them to Paul Volcker, the head of the Federal Reserve, America's central bank. A loan to buy a house cost more than 17 percent a year in January 1982, and few families could pay that. Many builders were out of work. They wanted Volcker to ease up and make more new money. That month he told 3,000 of them that he would not. \"The pain we have suffered would have been for naught,\" he said. President Ronald Reagan said that he had confidence in what the Federal Reserve was doing. When more money is made, banks have more to lend, and a loan for a few months gets cheaper. But most families borrow for thirty years to buy a house. More money, Volcker held, would not make such long loans cheap. Why would a man who lends for thirty years not take less?",
  "He would expect the dollars paid back to him to buy much less",
  ["He would expect far more families to come and ask for loans",
   "He would have fewer dollars than before that he could lend",
   "He would fear that more families would fail to pay him back"], 2,
  "Lenders had learned. From 1971 to 1979 the country's money more than doubled, and such a loan did not grow cheaper: it went from about 7 percent a year to 11. Volcker kept on, though in late 1982 more than one worker in ten had no job. Prices had climbed by 12 percent in the course of 1980. In 1983 they climbed by less than 4, and by the end of 1986 a loan for a house cost about 9 percent. Reagan did not call him off in the slump, though by Volcker's account the president's chief of staff told him in 1984 that Reagan was ordering him not to raise rates before the election.",
  ['F5', 'F6', 'F7', 'F39', 'F40', 'F41', 'F42', 'F43', 'F44'],
  "Against the first guess that more money means cheaper loans: expected inflation is part of a long rate of interest (G9.5, G9.6).")

json.dump({'unit': U, 'questions': Q}, open(os.path.join(HERE, 'draft.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

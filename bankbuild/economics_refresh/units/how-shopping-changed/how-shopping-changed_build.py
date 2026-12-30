import json,os
here=os.path.dirname(os.path.abspath(__file__))
Q=[]
def q(stem,key,choices,ctx,facts,note):
    assert key in choices and len(set(choices))==4
    Q.append(dict(tier=4,topic="how-shopping-changed",strand="markets",question=stem,answer=key,choices=choices,context=ctx,facts=facts,grade_note=note))

q("In the early 1900s a farmer could mail an order to Sears or Montgomery Ward, two firms in Chicago, and a train brought him his stove, often for far less than the store in his own town asked. Storekeepers and small-town newspapers fought back. Keep your money at home, they said, and the town will grow: the storekeeper pays taxes here and gives to the poor, and the firm in Chicago does neither. Say that the town lives by growing wheat, and that nearly all of it goes by train to be eaten in cities far away. Now say that every town and city in America follows the same rule and buys only from its own people. What happens to this town?",
"It has less to spend, since its wheat has lost most of its buyers",
["It has more to spend, since none of its money goes to Chicago now",
 "It has as much as before, since the same dollars go around in it",
 "It has less to spend, since its wheat has lost most of its buyers",
 "It has more to spend, since its own people are paid to make stoves"],
"The dollars that the farmer mailed to Chicago had come from strangers in the first place, who bought his wheat. The storekeeper did lose by the catalog, and some towns burned heaps of catalogs in the square. The farmer had his stove, and what he saved on it was his to spend on something else.",
["F1","F2","F3","F6","F7","F8"],
"Who lost by the catalog, and the first of the cries of ruin: the slogan is tested by letting everyone follow it, which an 8th grader can do from trade.")

q("In the early 1900s many Black families in the South grew cotton on another man's land and had little cash until the crop was sold. They bought food and cloth on credit at a country store, often the only one they could use, and often the landowner's own. Its prices were high, and the storekeeper made them wait until every white customer had been served. Then the Sears catalog began to come in the mail. Sears was in Chicago. It sold to anyone who sent in an order, some of it on credit, at prices printed for all to see. Say that one of these families reads the catalog and goes on buying at the store. What has the catalog changed for that family all the same?",
"The storekeeper can now lose its trade, so he has a reason to treat it better",
["The storekeeper can now lose its trade, so he has a reason to treat it better",
 "Nothing, since a catalog helps a family when it sends in an order, not before",
 "The storekeeper must now sell it the same goods as Sears, at the same prices",
 "The family now knows what the store's white customers have been paying there"],
"A storekeeper can keep people waiting at no cost to himself while they have nowhere else to go. Sears wanted their money, as he did, but it could not see who they were, and it told buyers how to hand an order straight to the mailman. Some storekeepers burned the catalogs in the street.",
["F9","F10","F11","F12","F13"],
"What the catalog saved the buyer (the core): a second place to buy changes how the first one treats him, even before he uses it.")

q("In an American grocery of 1915 the goods stood behind a counter. A shopper gave her list to a clerk, and he fetched each thing for her. When business was slow the clerks sat idle, and the grocer paid them all the same. In 1916 Clarence Saunders opened a new kind of store in Memphis, Tennessee, and called it Piggly Wiggly. His shoppers took a basket, walked along the shelves, picked for themselves and paid a cashier on the way out. He needed fewer clerks, and he asked less than other grocers did for the same goods. They laughed at him. He was making the customers do the clerk's work, they said, and he had more than 1,200 stores within seven years. What sort of business today strikes the same bargain with its customers?",
"One that sells a desk in a flat box for less, to be put together at home",
["One that sells yesterday's bread for half of what it asked when it was fresh",
 "One that sells a desk in a flat box for less, to be put together at home",
 "One that brings a hot supper to the door for a few dollars more",
 "One that sells the second pair of shoes for less to whoever buys a first"],
"Saunders's shoppers were paid for the clerk's work: they kept part of his wages, in lower prices. Whoever builds his own desk is paid in the same way. Shoppers who picked for themselves also saw more goods and bought more, which made up for what thieves took.",
["F14","F15","F16","F17","F18"],
"Self-service (the core): the student carries the bargain, work done by the buyer for a lower price, to a case of his own time.")

q("In 1929 the A&P was a chain of nearly 16,000 grocery stores. It bought food straight from the makers, in huge orders, and paid them less for a can than a small grocer had to pay. Its own prices were about 10 to 15 percent below a small grocer's. In the 1940s government lawyers took the firm to court, to protect the small stores. A maker wants a certain profit in all, they said, so when he takes less from the A&P he must ask more of everyone else. Then the people who shop at small stores are paying for the A&P's low prices. The judge found the A&P guilty. What had the lawyers taken for granted that was not true?",
"That a can sold to the A&P costs its maker as much to sell as any other",
["That a maker will not go on selling his cans for less than they cost him",
 "That a grocer who pays more for a can will ask his shoppers more for it",
 "That the A&P could get a can for less than a small grocer had to pay",
 "That a can sold to the A&P costs its maker as much to sell as any other"],
"One order for a mountain of cans, and one bill sent to one office, is far less work than thousands of small ones. Makers told the court so, and the judge paid it no heed. The A&P was still the largest store chain in the world in 1962, but it did not keep up with newer rivals, and it went bankrupt in 2010.",
["F19","F20","F21","F22","F23","F24"],
"The chain that bought in bulk and passed it on (the core), as a chain of reasoning with one bad link; economies of scale at grade 8.")

q("Sylvan Goldman owned grocery stores in Oklahoma City, where shoppers carried a basket on one arm. When it grew heavy they stopped buying. In 1937 he set out a cart on wheels that held two baskets, free for anyone to use, and a girl at the door offered one to each shopper. Hardly anyone took it. A man asked whether Goldman thought that he could not carry a little basket. Women said that they had pushed enough baby carriages. So Goldman hired people to walk about his stores all day with carts, filling them as if they were shopping. Within weeks the carts were in use in all of his stores. Whom did he most need to hire, to win over the men?",
"Young men, who plainly had no need of a cart",
["Old men, who plainly had a hard time with a basket",
 "Women, who would show how easily a cart is pushed",
 "Young men, who plainly had no need of a cart",
 "His own clerks, who could explain what a cart was for"],
"Nobody doubted that the cart worked. A man would not be seen with one while it looked like a help for the weak, so an old man or a woman behind a cart would only have proved him right. Goldman hired what one account calls \"manly bachelors\" among others, and the carts later made him very rich.",
["F25","F26","F27","F28","F29"],
"A better tool still has to be wanted: the student reads what the shoppers said and finds who would answer it.")

q("An old cash register added up the prices that a clerk typed in, and that was all it knew. To learn which goods had sold, someone had to count what was left on the shelves. A bar code tells the register what each thing is, so a computer can keep a list of everything that is sold. In 2004 a hurricane was nearing Florida. Walmart had its computers look up what had sold in its stores just before another one struck, a few weeks earlier. Flashlights had, as anyone would guess. So had strawberry Pop-Tarts, at about seven times the usual rate, and trucks full of them set out for Florida. Walmart could have asked its shoppers instead what they would want before a storm. What can such a list show that their answers might not?",
"What people really do buy, which may not be what they would have said",
["Why people want a thing, which they often cannot put into words",
 "What people really do buy, which may not be what they would have said",
 "Who needs a thing the most, which the others might not admit",
 "What people will want next, which nobody has yet put on sale"],
"The list shows what was bought and when. It cannot show the reason, or the need, or a thing that was never for sale. The first thing ever sold by its bar code was a pack of gum, in a supermarket in Troy, Ohio, in June 1974, and before that a store's owner often had to guess what was moving.",
["F30","F31","F32","F33","F34"],
"The bar code told the owner what was on his shelves (the core): the student works out what a record of sales can and cannot tell.")

q("By 1962 a new kind of store sold clothes, tools, toys and nearly everything else but food at low prices under one roof. The big chains built theirs in large towns. A place with fewer than 50,000 people in and around it, they reckoned, could not keep one busy. That year Sam Walton opened his first Walmart in Rogers, Arkansas, a town of about 6,000. He built more in towns like it, and they did well, since shoppers left the older shops for his low prices. The other chains could have come to the same towns, and for years they mostly stayed away. Once Walton was there, how did the small size of such a town help to keep them out?",
"It had enough buyers for one such store, but not for two",
["It had enough buyers for one such store, but not for two",
 "It had people who would buy from a man they knew, and not from strangers",
 "It had enough workers for one such store, but not for two",
 "It had land so cheap that he could sell for less than they could"],
"What kept the others from coming first kept them from coming second. In a large town a rival could hope to take half of the trade and live on it, and in a small one half was too little. Walton's rule was that a store earns more by selling many things at a small profit than a few at a large one.",
["F35","F36","F37","F38","F39"],
"Sam Walton's small towns (stories): the size of a market sets how many large stores can live in it.")

q("When a Walmart opened in a small Iowa town, shoppers drove to it from miles around. Kenneth Stone, an economist at Iowa State University, followed the sales of 34 such towns, year by year. He also followed towns of the same size that had no Walmart, and he allowed for rising prices and for towns that grew or shrank. Walmart sold clothes for less than the small shops did, but it was no place to go for dinner. He looked at the restaurants in the towns that had a Walmart, and at the clothing stores in the towns that had none. After five years, how had each kind done?",
"The restaurants sold more, and the clothing stores sold less",
["The restaurants sold less, and the clothing stores sold more",
 "The restaurants and the clothing stores both sold more",
 "The restaurants and the clothing stores both sold less",
 "The restaurants sold more, and the clothing stores sold less"],
"People who came a long way for the low prices also stopped to eat. They had come from towns like the ones without a Walmart, where clothing stores sold about 13 percent less than before. Clothing stores beside a Walmart lost about 18 percent, so a town was not safe because the new store was somewhere else.",
["F40","F41","F42","F43"],
"Who lost by it (the core), and who gained: follow the shopper's car, not the town line. Both halves can be wrong.")

q("Jeff Bezos opened a bookstore on the internet in 1995. He had thought of 20 kinds of goods to sell, and he chose books because there were more different ones than of anything else. The largest bookstores had room for about 150,000, and his website listed more than a million. He kept few of them himself. When an order came in, he bought the book from its publisher or a wholesaler, and mailed it. Say that one book, about the lamps in old lighthouses, sells one copy a year. A bookstore in a mall keeps a copy on its shelf, in case that one reader comes in. What does this cost the store that listing the book does not cost the website?",
"The sales of another book that could have stood in its place",
["The price that the publisher asks for the copy that is sold",
 "The mailing of the book to the one reader who wants it",
 "The sales of another book that could have stood in its place",
 "The profit on all the copies that nobody ever asks for"],
"A shelf that holds one book cannot hold another, so a store keeps what sells fast. A list has no such limit. In a study of the year 2000, economists found that readers gained at least seven times as much from the books they could now find as they did from lower prices.",
["F44","F45","F46","F47","F48"],
"The website had no shelves at all (the core): the cost of a shelf is what else it could have held, which is opportunity cost at grade 8.")

q("In 2000 Blockbuster rented films from thousands of stores. A customer who brought one back late paid a fee for each extra day. The company set the fee itself, and customers grumbled about it. Late fees came to about $800 million that year, about a sixth of all the money it took in. Netflix was a small firm, still losing money, that sent films by mail. Its customers paid by the month and kept a film as long as they liked, with no late fees. Its founders offered to sell it to Blockbuster for $50 million, and Blockbuster said no. Within three years Netflix had a million customers. Blockbuster could have dropped its late fees too. What made that so much harder for the larger and richer firm?",
"It would have had to do without money that it was counting on",
["It would have had to pay back the late fees it had already taken",
 "It would have had to do without money that it was counting on",
 "It would have had to close its stores and send its films by mail",
 "It would have had to get leave from the firms that made the films"],
"Netflix had no late fees to lose. A firm that lives by the old way must give something up to follow the new one, and so the giant is often slow. Blockbuster dropped most of its late fees in 2005, and it went bankrupt in 2010. Sears, the giant of an earlier day, had stopped its big catalog in 1993, two years before Amazon opened.",
["F49","F50","F51","F52","F53"],
"Each winner was later beaten in turn (the core): what a firm earns by the old way is what it costs to change.")

json.dump({"unit":"how-shopping-changed","questions":Q},open(os.path.join(here,"draft.json"),"w",encoding="utf-8"),ensure_ascii=False,indent=1)
for i,x in enumerate(Q,1):
    n=len(x["question"])+sum(map(len,x["choices"]))
    print(i,n,len(x["question"].split()),"key",x["choices"].index(x["answer"]),[len(c) for c in x["choices"]],len(x["context"]))

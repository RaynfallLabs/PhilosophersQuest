# Running a Pizza Shop: fact sheet (T3, 7th grade, G7.4)

Pages were read on 2026-12-28 with WebFetch or WebSearch. "Search only" marks a page seen through the search tool's report and not opened (the site refused or was down).

## Facts

**Fixed and variable costs** (Gina's shop, its street and its numbers are made up and claim no source)
- F1. Fixed costs "remain constant in total amount regardless of changes in production volume"; variable costs "vary proportionally with activity." https://grokipedia.com/page/Fixed_cost
- F2. Fixed costs are owed even when nothing is made: "rent for factory space, which must be paid even if production halts." Same page. Rent, insurance and loan payments are the usual fixed costs of a pizza shop, and food and hourly labor the variable ones; cheese is singled out because its price moves. https://www.pmq.com/fixed-and-variable-costs/ (PMQ, a pizza trade magazine)
- F3. "Fixed costs are not permanently fixed; they will change over time," but they are fixed "in relation to the quantity of production for the relevant period." https://en.wikipedia.org/wiki/Fixed_cost

**Breaking even**
- F4. The break-even point is where "total revenues precisely equal total costs, resulting in zero profit or loss." https://grokipedia.com/page/Fixed_cost . "The point at which total cost and total revenue are equal." https://en.wikipedia.org/wiki/Break-even_point . PMQ: "the level of sales revenue that equals the total of the variable and fixed costs" (F2's page).
- F5. The number to sell is the fixed costs shared out by what each sale leaves over its own variable cost, so it falls when a fixed cost, or the variable cost of each one, falls, and it does not depend on how many buyers there are. (Follows from F4.) Checked for Gina in Python: rent and loan $3,200; $12 less $4 leaves $8; 3,200 / 8 = 400. With a box 10 cents cheaper, 3,200 / 8.10 = 395. An ad for $80 makes it 3,280 / 8 = 410.
- F6. "The lower the break-even point, the higher the profit and the less the operating risk." PMQ page, F2.
- F7. "Any sales made past the breakeven point can be considered profit" (after their own variable cost). https://en.wikipedia.org/wiki/Break-even_point
- F8. Gina's June and July, checked in Python: 500 x 8 - 3,200 = 800; 600 x 8 - 3,200 = 1,600; 800 / 500 = 1.60. So 100 more pizzas bring $800 more, and not $160.

**When to open and when to shut**
- F9. In the short run a business should stay open if its sales cover its variable costs, because "the firm must still pay fixed costs" when it is shut. It should close when the price falls below the average variable cost. https://en.wikipedia.org/wiki/Shutdown_(economics) ; https://grokipedia.com/page/Shutdown_(economics) ; "a firm should cease operations if the market price falls below the average variable cost" (F1's page)
- F10. For a restaurant's slow day: "Fixed costs don't disappear by closing. They get spread across remaining days." The day's sales less its variable costs is what "contributes to rent, insurance, and other fixed expenses." https://kitchennmbrs.app/en/knowledge-base/labor-cost-pl-break-even/how-do-i-use-my-pl-to-decide-if-i-should-close-an-extra-day . A chef on a fixed contract makes closing save less (same page), so the stem says that the helper's work is counted for that day.
- F11. Gina's Monday: what is left after food and helper is $100 - $60 = $40, so closing would lose $40 a week.
- F12. A rise in a fixed cost does not change whether an hour is worth opening for; a rise in a variable cost can. (Follows from F9.) In the long run a rent that sales can never cover is a reason to leave the shop (F9's pages), so the stem says that she has decided to stay.

**Two shops on one street**
- F13. Follows from F4: 600 buyers shared by two shops is about 300 each, under the 400 that each needs. 300 x 8 - 3,200 = -800 for each.
- F14. Starbucks said on July 1, 2008 that it would close about 600 American coffee shops that were not earning a profit; about 70 percent of them had been opened since the start of its 2006 business year. https://www.sec.gov/Archives/edgar/data/0000829224/000095013408012236/v41893exv99w1.htm . NPR: most were near other Starbucks shops (search only: https://www.npr.org/2008/07/02/92126521/starbucks-store-closures-to-affect-12-000-workers). A real case for the card; it is not in a question, since the nearness was not read on an opened page.

**Size**
- F15. Economies of scale are "the cost reductions that producers experience as output expands"; one reason is that fixed costs are spread over more goods. https://grokipedia.com/page/Economies_of_scale . "Operating crew size for ships, airplanes, trains, etc., does not increase in direct proportion to capacity." https://en.wikipedia.org/wiki/Economies_of_scale
- F16. "Most freight trains in the U.S. currently have a conductor and engineer on board," and trains "get longer and longer." https://www.freightwaves.com/news/railroad-executives-want-to-eliminate-conductors-and-exhausted-rail-workers-are-terrified . Crews went "from five to three to two people." https://www.aar.org/issue/crew-size
- F17. A cheaper input or a higher price is not an economy of scale; twice the shop at twice the cost has none. (Follows from the definition in F15.) Too big has its own costs: managers are stretched and orders get garbled (diseconomies of scale, same Grokipedia page).

**The A380, 2000 to 2021**
- F18. The biggest passenger plane: two decks, about 525 seats in Airbus's usual three-class plan. It entered service on October 25, 2007, and the last was delivered on December 16, 2021; 251 went to airlines. https://en.wikipedia.org/wiki/Airbus_A380 ; https://grokipedia.com/page/Airbus_A380
- F19. "Airbus boasted it would sell 700-750 A380s"; "Loved by passengers, feared by accountants"; "each unsold seat potentially burns a hole in airline finances because of the fuel needed to keep the huge double-decker structure aloft"; "the risk of failing to sell so many seats is just too high." (Reuters, February 2019) https://finance.yahoo.com/news/airbus-a380-european-dream-white-elephant-062846234--sector.html
- F20. "When the giant flew with only 70 percent of its seats occupied, it cost almost the same to operate as a full flight did." (Air & Space magazine, "Farewell to a Giant"; search only) https://www.smithsonianmag.com/airspacemag/farewell-giant-180978705/
- F21. Airbus aimed at a cost for each seat 15 percent below the Boeing 747-400. One estimate of 2015 for each seat and hour: A380 $50, 747-400 $90, the smaller 777-300ER $44. Wikipedia page, F18. So the A380's seats were cheaper than an OLDER plane's, and not than the newest twins'. The question's airline is made up and flies an older plane; its "fifth less" is the story's own figure. 525 x 0.8 = 420 against 300, so with 300 passengers the A380 costs it more (checked).

**Tom Monaghan**
- F22. Tom Monaghan and his brother Jim took over DomiNick's, a pizza shop in Ypsilanti, Michigan, near a college, in December 1960, with about $900 borrowed. Within eight months Jim, who kept his mail route, gave up his half for the Volkswagen Beetle they used for deliveries. https://en.wikipedia.org/wiki/Domino%27s ; https://www.encyclopedia.com/social-sciences-and-law/economics-business-and-labor/businesses-and-occupations/dominos-pizza-inc ; https://grokipedia.com/page/Tom_Monaghan . Not asked: the unit's question is on the menu.
- F23. His own account (Fortune Small Business, September 2003): one Sunday, the busiest night, since the dorms served no meals, he had "only half our help." Someone said, "Why don't you just cut out the six-inch pizzas?" "We had five sizes, but most of our business was the six-inch. It took just as long to make as the big one and just as much time to deliver but cost less." "We made 50% more money that night than we ever had." "The next night I cut out the nine-inch pizza, and all the bills caught up." https://money.cnn.com/magazines/fsb/fsb_archive/2003/09/01/350799/ (search only; the page answered with an error on four tries). The story is told, with the same words about the time to make and deliver, on a page that was opened: https://www.mashed.com/1602900/first-dominos-experience-history/ . (Encyclopedia.com says that he cut sandwiches on another night when he was short of help, so sandwiches are not among the wrong choices.)
- F24. "From its founding until the early 1990s" Domino's sold one style of crust in two sizes, 12 and 16 inches, with eleven toppings, and Coca-Cola as the only soft drink. Wikipedia, F22. So the largest pizza, the toppings and the cola were kept.

**A truck against a restaurant** (Luis and Ana are made up)
- F25. A food truck's fixed costs (truck payment, insurance, a rented kitchen) run to about $1,300 to $4,000 a month in one guide, and they stay about the same whatever it sells. (search only) https://dojobusiness.com/blogs/news/food-truck-break-even-time
- F26. With low fixed costs a business breaks even on fewer sales; with a low cost for each one it keeps more of every sale past that point. (Follows from F5 and F7; PMQ, F6.)
- F27. Checked in Python with sample figures: a taco sells for $4; Luis pays $1,000 a month and $2 a taco, Ana $5,000 and $1. At 400 tacos: Luis -$200, Ana -$3,800. At 6,000: Luis $11,000, Ana $13,000. They are level at 4,000. The order holds for any figures of the kind that the stem gives, if the slow year is slow enough and the busy one busy enough.

**Not asked**
- F28. Herb Peterson, who had a McDonald's in Santa Barbara, wanted a way "to open his restaurant before noon," and in 1971 he made the Egg McMuffin. Breakfast went to the whole country by 1977. https://www.foxnews.com/food-drink/why-mcdonalds-didnt-want-egg-mcmuffin-on-its-menu ; https://grokipedia.com/page/McMuffin . A case for the card: a building paid for all day and used for half of it.
- F29. Chrysler had to sell 2.3 million cars and trucks in 1980 to break even, and about 1.1 or 1.2 million a few years later, after Lee Iacocca had closed 16 of 52 plants. In 1983 it sold 1.3 million and earned a profit. https://time.com/archive/6857241/iacoccas-tightrope-act/ ; https://ateupwithmotor.com/editorials-commentary/chrysler-bailout-part-2/ . A real case of a lower break-even point, for the card.

## Mistakes a 7th grader makes
- A fixed cost is one that never changes.
- To break even sooner in pizzas, find more buyers.
- Each pizza earns the same slice of the profit, so profit moves in step with sales.
- A day that does not cover its share of the rent loses money, so closing saves it.
- Any bill that goes up is a reason to close early.
- Half of the customers means half of the profit.
- Any growth, or any saving, is an economy of scale.
- A low cost for each seat is a low cost for each passenger.
- The thing that sells most is the thing that earns most; the thing to drop is the one that costs most or sells for least.
- The business with the smaller bills (or the cheaper goods) does better in good years and bad.

## Self-check
(0) what the stem leaves open, and rival explanations; (a) a bright 12-year-old's guess with the key covered; (b) wrong choices read into the stem; (c) what only the key has; (d) the mistake behind each wrong choice, and why it is false here.

| # | (0) | (a) | (b) | (c) | (d) |
|---|---|---|---|---|---|
| 1 Fixed cost | Why owe rent when shut? "Still owed the landlord $2,000". Was the shut month the landlord's fault? "She broke her leg". Could a helper have opened? "She runs it alone" | Yes, a fixed cost stays the same | None is contradicted; "stays the same over the years" even seems to fit January and February | Nothing: "pizza" and "cheese" stand in a wrong choice too | Over the years: takes "fixed" at its word; the stem calls the rent fixed because it was the same in a month of 900 pizzas and a month of none. Cheese goes up as well: mixes a change in price with a change in number. Landlord sets it: Gina does not set the price of cheese either, and that is variable |
| 2 Break even | What is breaking even? "Neither a profit nor a loss". Could she ask more? "That will not change". Is anyone paid by the hour? "By herself" | More families, or the ad | None: each one is something that would help a shop | It is about a cost, and so is the ad; two choices are on buyers and two on how she works or buys | Families: more buyers bring her to 400 sooner, but the number stays 400. Ad: a new cost pushes it above 400. Half the time: nobody is paid by the hour, so a pizza costs the same |
| 3 Cousin | Did she cut the price? "At the same price". Did bills rise? "With the same bills" | Yes, $160 | "Gains less": against nothing in words; the cousin's $1.60 has the cheese taken off already | "Far"; the rent and the loan stand in a second choice | Yes: takes an average for what the next pizza brings; the stem's own $12 and $4 leave $8. Less: counts the cheese twice. Nothing: thinks that the rent must be paid anew before each gain |
| 4 Monday | Would they come on another day? "Few". Is the rent less if shut? "The same rent ... open or not". Is the helper paid if shut? "Hired by the day" | $60 better off | "$60 better off" is weakened by "open or not", which is the point of the question | Only it says "worse"; "rent" and "Monday" stand in others | $60: takes a share of the rent for money saved. More than $60: takes off the helper's pay twice. Just as she was: thinks that a day which misses its share pays nothing; it paid $40 |
| 5 Two letters | Will she move out? "Decided to stay". Can she pass it on? "Lost too many buyers". Does the hour pay now? "A little more than" | Both | Neither: against "a little more" only for one who sees how thin the margin is | Nothing: the landlord's has the same shape | Landlord's: shares the rent over the hours, but it is owed if she shuts. Both: true that both cost her, but only one is saved by closing. Neither: counts the buyers and not the cost |
| 6 Two shops | Is Rob's worse? "Just as good". Would more shops bring more buyers? "Would not make them buy more". Can they raise prices? "Neither can ask more" | Each earns half | None in words; "breaks even" needs 400 and each has about 300 | Nothing: two choices speak of loss | Half: thinks that profit goes with customers. Breaks even: takes the profit as shared out to nothing. Only Rob loses: thinks that the first shop keeps an edge; costs, prices and buyers are the same |
| 7 Scale | Does the new oven cost more? "Even with the price of the oven counted in". Is it full? "Busy enough to keep it full" | The railroad or the second shop | None | "Twice as long" is matched by "a second shop" | Second shop: growth with no saving. Dairy: a saving that does not come from size. Shoemaker: a better price, not a lower cost |
| 8 A380 | Did people dislike it? "Passengers loved it". Could cheap fares fill it? "Would not bring many more". Does an empty seat save fuel? "As much to fly with few people on it as with many" | Yes, it costs less a seat | "Cut its fares": lower fares are said to bring few, so nobody would cut them | "Empty"; "seats" stands in two others | One seat each: forgets the seats that nobody takes. Shares its costs: true of seats, not of passengers. Fares: thinks that cost sets the price |
| 9 Monaghan | Why was he short? "Only half of his help". Why was the small one bad? "As long to make ... but it sold for less". Did it work? "50 percent more" | The largest, or the cola | None is contradicted; the cola "brought in the least" sounds like "sold for less" | "Inch"; "largest pizza" is a second pizza | Largest: looks at the cheese, but it brings in the most for the same work. Toppings: looks at what goes on the pizza and not at the work; he kept them (F24). Cola: sells for little, but takes hardly any work |
| 10 Truck | Is one better? "Like both just as well and pay the same price". Can Luis make enough? "Both sell a great many" | Luis in both, or Ana in both | None: the pairings are all open until both costs are weighed | Nothing: each half stands in another choice | Ana slow, Luis busy: turns it round. Luis in both: sees the monthly bills only. Ana in both: sees the cost of a taco only |

Rewritten after the first draft: 2 (it asked what Gina had left out, and the stem had just told it), 5 (the key repeated "stays open"), 8 (the key repeated "empty") and 9 (the key said "next smallest").
Hardest: 2 and 3. Easiest: 9, for a reader who follows the reason that the stem gives.
Single source: Monaghan's Sunday (F23), which rests on his own telling; the A380 at 70 percent (F20), softened to "about as much" and backed by Reuters (F19).


## Added at the revision (2026-12-28)
- F30. American rail contracts give a crew a small extra sum by the number of cars, so "paid the same for a long train as for a short one" is false; the crew is still two. https://www.utu953.org/northwest-agreement-index/road-agreements/northwest-road-schedule/rule_1-2/ (the fact-checker's reading). The context now says only that two people are enough for either train.
- F31. Monaghan's Sunday in his own words: "We never got busy, and yet we made 50% more money that night than we ever had"; "The next night I cut out the nine-inch pizza, and all the bills caught up." https://www.fiveforks.com/jeb/2005/06/tom_monaghan_fo/ (opened; a partial copy of the Fortune Small Business account in F23). Sales "rose 50 percent that night", which is why the stem says "took in". https://www.perlego.com/book/1388419/the-dominos-story-how-the-innovative-pizza-giant-used-technology-to-deliver-a-customer-experience-revolution-pdf (opened). So no question may say that there were more orders than the shop could fill, or that more people came.
- Mistakes behind the new wrong choices. Monaghan: a saving (cheese, pay) is taken for money taken in; fewer sizes must please more people (the shop was never rushed). Gina's rent: "fixed" is taken to mean "never changes"; who sets a price is taken for what makes a cost fixed.

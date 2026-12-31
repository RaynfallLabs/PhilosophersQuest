# What the Numbers Measure: fact sheet (T5, 9th grade, G9.1, STANCE light)

Pages were opened on 2026-12-30 with WebFetch unless marked "search only" (seen through the search tool's report). Refused or missing that day: the NBER, the OECD, Mises.org, Cato, the BEA's PDF files, the Irish parliament's site. FRED is the St. Louis Fed's data site; its figures are those it shows today. Sums were checked in Python.

## Facts

**What the count takes in**
- F1. Gross domestic product is "the monetary value of all final goods and services produced within a country's borders over a specific time period." https://grokipedia.com/page/Gross_domestic_product . The IMF: "the monetary value of final goods and services produced in a country in a given period of time." https://www.imf.org/en/Publications/fandd/issues/Series/Back-to-Basics/gross-domestic-product-GDP
- F2. "Sales of used goods and sales from inventories of goods produced in prior years are excluded," but "the services of dealers, agents, and brokers in implementing these transactions are included." https://www.econlib.org/library/Enc/NationalIncomeAccounts.html . Used goods "were produced in a previous year and are part of that year's GDP." https://courses.lumenlearning.com/wm-macroeconomics/chapter/what-is-gross-domestic-product/
- F3. "Buying bonds or stocks is a swapping of deeds," not spending on products. https://en.wikipedia.org/wiki/Gross_domestic_product . Transfers are left out because "they do not represent production" (the Lumen page in F2, of government payments; a family gift is a transfer in the same sense). GDP also leaves out "transfers of existing assets" (Grokipedia, F1).

**Work at home**
- F4. Arthur Pigou, The Economics of Welfare, Part I, chapter III: "if a man marries his housekeeper or his cook, the national dividend is diminished." The services of women count "when they are rendered in exchange for wages" and not "when they are rendered by mothers and wives gratuitously to their own families." https://www.econlib.org/library/NPDBooks/Pigou/pgEW.html?chapter_num=5 (the fourth edition). First published in 1920; Pigou was English, 1877 to 1959. https://en.wikipedia.org/wiki/Arthur_Cecil_Pigou . I did not see the 1920 edition's own page, so the stem says "about a hundred years ago."
- F5. The Bureau of Economic Analysis, 1965 to 2017: "the average annual growth rate of nominal GDP was 6.5 percent"; with household production "this growth rate drops to 6.3 percent." Both are in the dollars of each year (nominal). Household production would add 37 percent in 1965 and 23 percent in 2017 (checked: 1,019.7 / 742.3 and 24,001.5 / 19,485.4 billion dollars). https://apps.bea.gov/scb/2019/06-june/0619-household-production.htm . The bureau's home count also takes in what families' own machines do, so the stem does not say that the unpaid work is the one difference.
- F6. Women aged 16 and over who had a job or were looking: 39.4 percent in June 1965, 57.0 percent in June 2017. https://fred.stlouisfed.org/data/LNS11300002.txt . Women's housework fell from 40 hours a week in 1965 to 26 in 2010 "as more and more women took jobs outside the home" (search only: https://www.bea.gov/index.php/news/blog/2012-06-11/what-value-household-work).
- F7. When such work moves to the market, "the change in the value of production is overstated." Econlib page in F2.

**A loss is not taken off**
- F8. Harvey and Irma, 2017: the bureau estimated "property losses of $121 billion in the private sector" and "another $10 billion in the government sectors"; these "do not directly affect GDP." https://trumpwhitehouse.archives.gov/articles/effects-hurricanes-harvey-irma-employment-industrial-production-real-gdp-growth-q3 . The bureau's own note: $121.0 billion and $10.4 billion of fixed assets (search only: https://www.bea.gov/system/files/2018-02/tech3q17_adv.pdf); 121.0 + 10.4 = 131.4.
- F9. House building "surged 11.6 percent at an annual rate in the fourth quarter" of 2017, "reflecting reconstruction efforts after the hurricanes in the third quarter," and added 0.4 of a point to growth. https://home.treasury.gov/news/press-releases/sm0269
- F10. GDP measures current output, so the loss of things made earlier does not lower it directly; the loss is entered in the bureau's fixed assets accounts, under "other changes in volume of assets." https://bea.gov/help/faq/1013 . Luis is made up.

**Counted at cost**
- F11. "Because government expenditures are neither voluntarily elicited nor priced in the market," the services are "valued at cost, which is primarily the cost of labor." Such services, "because not subject to a market test, will typically be worth less than they cost." Econlib page in F2. Grokipedia (F1): they are "imputed at cost rather than sale price." The bureau's handbook, chapter 9, gives the same rule, with public education and law enforcement as cases (search only: https://www.bea.gov/resources/methodologies/nipa-handbook/pdf/chapter-09.pdf).
- F12. Spending for each pupil enrolled in public schools, in dollars of 2012-13: $5,650 in 1970-71 and $12,608 in 2010-11, 2.23 times as much (checked). https://nces.ed.gov/programs/digest/d13/tables/dt13_236.55.asp
- F13. Average reading score of 17-year-olds in the long-term test: 285 in 1971, 287 in 2012. https://nces.ed.gov/programs/digest/d13/tables/dt13_221.85.asp . "Not significantly different." https://nces.ed.gov/nationsreportcard/pubs/main2012/2013456.aspx
- F14. The same report: 17-year-olds did not show the gains that 9- and 13-year-olds did.

**Argentina's prices**
- F15. President Nestor Kirchner "replaced the head of the INDEC's consumer price index (CPI) unit with a political ally in January 2007," and "Government data has come in below private estimates ever since" (Reuters). https://stabroeknews.com/2011/03/10/news/regional/argentina-economists-fight-data-crackdown . Private economists and provincial offices showed inflation "two to three times higher." https://en.wikipedia.org/wiki/National_Institute_of_Statistics_and_Census_of_Argentina
- F16. For 2012: the government 10.8 percent https://www.diariodecuyo.com.ar/noticias/segun-el-indec-la-inflacion-del-2012-fue-del-108-714092.html ; the average of nine private agencies, read out by opposition members of Congress, 25.6 percent. https://en.mercopress.com/2013/01/15/argentina-s-inflation-in-2012-climbed-to-25.6-according-to-private-agencies
- F17. "Fines on economists who dare to release their own inflation estimates"; the lawmakers gave out the figure so that the firms would not be punished. https://en.mercopress.com/2011/11/12/argentine-official-october-inflation-0.6-the-congressional-index-1.6 ; https://en.mercopress.com/2011/10/13/argentine-congress-inflation-in-august-reached-1.89-double-the-official-index
- F18. Ariel Coremberg: output grew 15.9 percent from 2007 to 2012, against 30 in the official count. The false price count explains 28 percent of the gap, and other changes of method the rest, so the context says "one of the reasons." https://chequeado.com/el-explicador/tasas-chinas-con-menos-brillo-mitos-secretos-y-sorpresas-sobre-el-crecimiento-del-pbi/
- F19. Nominal GDP uses the prices of the day and can rise from inflation alone; real GDP takes the rise in prices out. Grokipedia and the IMF (F1). Not asked: the low count also cut what the government paid on bonds tied to prices (Wikipedia page in F15).

**Ireland's jump**
- F20. The statistics office put growth for 2015 at 26.3 percent on July 12, 2016. https://en.wikipedia.org/wiki/Leprechaun_economics . For each person: 23.5 percent, as the World Bank now has it. https://api.worldbank.org/v2/country/IRL/indicator/NY.GDP.PCAP.KD.ZG?date=2014:2016&format=json
- F21. Jobs were growing by 2 to 3 percent a year (Patrick Honohan, once head of the central bank); families' spending rose 4.5 percent in 2015. Pharmaceutical and technology firms moved rights to inventions to Ireland. https://www.irishtimes.com/business/economy/analysis-crazy-growth-figures-bear-scant-relationship-to-reality-1.2719106
- F22. Apple moved its rights from Jersey to Ireland early in 2015, about $300 billion. Wikipedia page in F20. The tax on companies was 12.5 percent. https://speri-blog.sites.sheffield.ac.uk/blog/2016/ireland-and-gdp . A parliamentary answer laid the jump to "a small number of large multinational firms" (search only: https://www.oireachtas.ie/en/debates/question/2016-07-21/148/)
- F23. "The benefits accrue to foreign investors." https://www.rte.ie/news/analysis-and-comment/2017/0204/850115-leprechaun-economics
- F24. The central bank took up modified gross national income, which leaves such effects out, in February 2017. Wikipedia page in F20; RTE page in F23.

**The basket**
- F25. In the year to May 2020: all items up 0.1 percent, food at home up 4.8, gasoline down 33.8, plane fares down 28.8. https://www.bls.gov/news.release/archives/cpi_06102020.htm
- F26. The weights for 2020 "were based on consumer spending habits in 2017-18." https://www.stlouisfed.org/on-the-economy/2021/february/covid19-affecting-inflation
- F27. "The pandemic led households to purchase less gasoline and fewer airline fares." https://www.bls.gov/opub/mlr/2022/article/the-impact-of-changing-consumer-expenditure-patterns-at-the-onset-of-the-covid-19-pandemic-on-measures-of-consumer-inflation.htm . Gasoline used in April 2020 was about 37 percent below the April before (search only: https://www.eia.gov/todayinenergy/detail.php?id=46141).
- F28. Alberto Cavallo built weights from card payments and put them on the official prices: 1.02 percent in the year to May 2020, against 0.13 in the official count. https://aiinstitute.hbs.edu/?p=23300 . Spending had moved toward food and away from travel (same page). Later in 2020 the gap closed and for a time ran the other way (search only, a World Bank slide), so nothing is said of other months.

**The unemployment rate**
- F29. Share of people aged 16 and over with a job: 58.5 percent in October 2009, 58.7 in December 2013; lowest between them 58.2, highest 58.8. https://fred.stlouisfed.org/data/EMRATIO.txt
- F30. Unemployment rate: 10.0 percent in October 2009, 6.7 in December 2013. https://fred.stlouisfed.org/data/UNRATE.txt . Share with a job or looking: 65.0 and 62.9 percent. https://fred.stlouisfed.org/data/CIVPART.txt
- F31. About 60,000 households; the unemployed have no job and "have actively looked for work in the prior 4 weeks"; part-time work counts as a job; the count does not come from claims for aid. https://www.bls.gov/cps/cps_htgm.htm
- F32. Of the fall in the share at work or looking since 2007, the president's economists laid about half to retirement and 0.5 of a point to people who had lost heart. https://www.kcur.org/2014-07-21/latest-wrinkle-in-the-jobs-debate-blame-the-boomers
- F33. April 2010: 290,000 more jobs on employers' books, the most since March 2006, and a rate that rose to 9.9 percent, "driven largely by a surge in the labor force." https://obamawhitehouse.archives.gov/blog/2010/05/07/employment-situation-april . From 9.7; those who had come back to look rose by 195,000. https://www.bls.gov/news.release/archives/empsit_05072010.htm

**Inflation and prices**
- F34. Consumer Price Index: 65.7 in July 1978, 73.1 in July 1979, 82.7 in July 1980, 97.5 in July 1982, 99.9 in July 1983. So 13.1 percent in the year to July 1980, 2.5 in the year to July 1983, and $100 of 1978 is $152 of 1983; back to $100 is a fall of 34 percent (checked). https://fred.stlouisfed.org/data/CPIAUCNS.txt . Frank is made up.
- F35. 219.964 in July 2008 and 215.351 in July 2009: a fall of 2.1 percent (checked). Same page.

**Kuznets's warning**
- F36. National Income, 1929-1932, sent to the Senate in January 1934; Simon Kuznets planned the study and wrote the text. Chapter I, section 4: "And no income measurement undertakes to estimate the reverse side of income, that is, the intensity and unpleasantness of effort going into the earning of income. The welfare of a nation can, therefore, scarcely be inferred from a measurement of national income as defined above." https://fraser.stlouisfed.org/title/national-income-1929-1932-971/fulltext
- F37. Hours a year for each American worker: 3,096 in 1870, 1,795.6 in 2017, a fall of 1,300 (checked). https://ourworldindata.org/grapher/annual-working-hours-per-worker.csv?csvType=filtered&country=~USA&time=1870..2017 (Huberman and Minns; Penn World Table)
- F38. Output for each person, rise in prices taken out: $4,803 in 1870 and $54,152 in 2017, 11.3 times as much (checked). https://ourworldindata.org/grapher/gdp-per-capita-maddison-project-database.csv?tab=table&time=1870..2017&country=~USA&csvType=filtered (Maddison Project)
- F39. GDP does not show "changes in leisure time." IMF page in F1.
- F40. Kuznets was born on April 30, 1901 in Pinsk, came to America in 1922 (so at 20 or 21), and won the Nobel prize in economics for 1971. https://grokipedia.com/page/Simon_Kuznets

Left out: American output in 1943 (T4 `no-free-lunch` keys it); "the first American figures" for Kuznets's count (others had made estimates before him).

## Mistakes a 9th grader makes
- Any large sum that changes hands adds to GDP (1).
- A rise in the total means that people did that much more work (2).
- GDP is what a nation owns, or what it has put by, or what it owes (3).
- What a thing costs is what it is worth (4).
- A false figure changes nothing but itself; or, the figure is the thing (5).
- Output for each person is what each person gets, sooner or later (6).
- People buy more of what is cheap, whatever else has changed; a price index tells what families spend (7).
- A lower unemployment rate means that more people have work; the rate counts those who draw aid (8).
- When inflation reaches zero, prices go back to what they were (9).
- A big gain must be overstated (10).

## Self-check

| # | (0) left open by the stem alone | (a) a bright 12-year-old's guess | (b) each wrong choice against the stem | (c) what only the key has | (d) the mistake, and why it is false here |
|---|---|---|---|---|---|
| 1 Haircut | Was it hidden or illegal? Closed: "legal, and nobody hid any of it" | The truck | Truck: "three-year-old" sits badly with "newly made", which is the test. Shares, gift: nothing | The smallest sum; each choice names its own purchase | Truck: takes any big sale for output (counted when built). Shares: thinks that the company gets the money; her cousin did. Gift: thinks that all spending counts; nothing was made |
| 2 Second count | Who counted, and what was added? Told. Inflation? "in the dollars of the day" | Women earned less | Prices: "in the dollars of the day" contradicts it. More work at home: nothing says so, and it would speed the second count. Pay: nothing | Nothing: "work at home" stands in two | Prices: mixes this with real output. More at home: gets the direction wrong. Pay: the same pay is in both counts |
| 3 Luis | Insurance? Debt? Did he have work? All told | What he earned | Saved: "spent all that he had put away". Owed: "borrowed nothing". Owned: his house was ruined, and a count of it would have to take the house off | Nothing: four of a kind | Owned: takes output for wealth. Saved: takes it for profit. Owed: takes it for the national debt |
| 4 Schools | Why was more spent? Not needed; prices are taken out | Worth far more than anyone could pay | Cost is the best sign: twice the cost and the same score strain it, by reasoning. Others: nothing; every child knows that public school is free | "No" at the start | Cost is worth: then the loaf would be counted by cost too. Beyond price: a feeling, and no reason to pick the cost. Low price: a public school asks none |
| 5 Argentina | Why fined, why Congress? Told. How is output counted? Told | Left as it was | None is contradicted; "led the country to make more" is about goods and not about a count | Nothing: "more" and "seem" each stand in another choice | Less: gets the subtraction backward. As it was: forgets that the price count is used in the other. Made more: takes the figure for the thing |
| 6 Ireland | Were there more people? More jobs? Told | It takes some years | Taxes: "the tax on profits was low". Saved and years: nothing | "in other lands" | Years: thinks that the income will come; it was never theirs. Saved: thinks that it did come. Taxes: thinks of the state first |
| 7 Basket | Did he use other prices? "kept the bureau's prices and changed only the shares" | Far more of the cheap things | More in all: a dearer total is not a dearer basket, and only the shares changed. Same things: then the shares would not have changed. More of the cheap: his basket would have gone up less | Nothing: it has a mirror | More of the cheap: the law of demand with the pandemic left out. More in all: takes a price index for a bill. Same things: thinks that the prices made the difference |
| 8 Rate | Do odd jobs count? "any paid work counts as one" | Part-time work | Part-time: the share with a job would have climbed. Aid: the rule given has no aid in it. Far more looking: the rate would have gone up | Nothing: it has a mirror | Part-time: thinks that a small job is not counted. Aid: the common belief that the rate counts claims. More looking: thinks that looking is finding, but no larger share had jobs |
| 9 Basket at $100 | What is inflation? Told | To zero | None is contradicted: each is a level that the figure could reach | "below" stands in another choice too | Zero: a rate for a price. Pay: whether he can pay it is not what it costs. 2.5 percent: thinks that slow climbing undoes fast climbing |
| 10 Kuznets | What did he mean? His words are given | Too large, since machines did it | More tiring: nothing in the stem says so, and it would make the gain look too large. Others: nothing | "free time", the other side of the hours in the stem: the step asked for | Tiring: the wrong way round. Machines: a coat is a coat, whoever made it. Less pay: the pay is in the eleven times already |

Weakest was 3, where a reader could match "pushed it up" with the busy roofer; the stem now says only what was counted and what was not taken off, so he has to work out which of Luis's numbers does the same. Next weakest: 8, where the rule that the stem must give (looked for work in the last four weeks) points toward the key. Two keys (5 and 10) say which way a figure misleads; no others do.
Single source: Coremberg's figures (F18) and Cavallo's May figure (F28).

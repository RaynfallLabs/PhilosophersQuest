---
version: 1
date: 2026-05-14
subject: economics
in_game_action: lockpicking (threshold mode)
style_verdict: AUSTRIAN + BITCOIN — sound money over fiat, voluntary exchange over central planning
status: SUPERSEDED 2026-12-31 — replaced by the grade-aligned bank (bankbuild/economics_refresh/, PIPELINE.md §17.5); this design is history
---

# Subject: Economics

> **SUPERSEDED (2026-12-31).** The 2,294-question ladder bank of 345 topics that this page describes is retired. The live bank is grade-aligned: tier = school grade (T1 5th ... T5 9th), 1,000 questions, 200 a tier, in 127 one-tier units (ideas, stories, financial tools and economists). It is still Austrian throughout, stated as fact, and Bitcoin has three units. The live design is `bankbuild/economics_refresh/` (README.md, config.json, specs/) and PIPELINE.md §17.5. The old bank and cards are archived in `bankbuild/economics/_pre_refresh_backup/`.

The economics bank is **substantively Austrian** in its intellectual frame and treats **Bitcoin (not crypto) as a great human achievement** of monetary engineering. The bank carries forward the anti-authoritarian thread from the other banks: Mises and Hayek showed that central planning fails for the same fundamental reason the Holodomor and Great Leap Forward happened — central planners cannot replicate the dispersed price-signal information that voluntary exchange generates. Bitcoin solves the same political-economic problem in a different way: it removes the central-issuance trust requirement entirely.

In-game, the player answers economics questions when lockpicking (threshold mode) — the rogue's analytic skill.

## 1. Timing budget

| Stat | Value |
|---|---|
| `SUBJECT_TIMER` | **Untimed** (purged 2026-10-03; only `math` is timed) |
| Total timer at WIS 10 | N/A |
| Total timer at WIS 25 | **91s** |

Most generous timer in the game (tied with theology). Economics questions carry dense conceptual content + Austrian-school technical vocabulary that needs room to read.

## 2. Per-tier char budgets (answer-outlier 1.6× rule applies)

| Tier | Hard cap | Voice |
|---|---:|---|
| T1 | ≤ 280 | Crisp moment + named figure or concept + the wonder |
| T2 | ≤ 480 | One scene + named figure + the action / argument |
| T3 | ≤ 680 | Scene + stakes + the economic mechanism or moment |
| T4 | ≤ 900 | Setup + tension + named details + payoff |
| T5 | ≤ 1100 | Deep argument + history + the intellectual move + consequence |

## 3. Stance — what makes THIS bank different

The bank takes **substantive positions** on contested economic questions. Same standard the science bank applied to climate/COVID, the history bank applied to communism, the geography bank applied to colonialism: present what's true and what's false, don't perform false-equivalence balance on questions where the evidence is clear.

### Top-line stance commitments

| Topic | Stance |
|---|---|
| Austrian school | THE CORRECT SCHOOL — Menger's subjective value, Mises's calculation problem, Hayek's knowledge problem, Austrian Business Cycle Theory all VINDICATED by the historical record |
| Free markets + voluntary exchange | CELEBRATED as positive-sum, information-coordinating, wealth-generating |
| Central planning | FAILED — fails for the same reason at any scale (Mises 1920); explains 20th-century communist atrocities (cross-link to history bank) |
| Federal Reserve | CRITICAL CONCERN — 1913 founding by Jekyll Island insiders, Great Depression mistake (per Friedman + Schwartz), 1971 Nixon shock, 2008 GFC + bailouts, ZIRP era distortions, post-2020 inflation as monetary failure |
| Fiat money | NAMED HONESTLY — debasement is a tax on savers, Cantillon effect rewards proximity to issuance, currency dies historically without exception |
| Keynesianism | PRESENTED + REFUTED — animal spirits framing, aggregate-demand fixation, Phillips-curve failures, stimulus failures of 2008/2020, fiscal-multiplier estimates collapsing on inspection |
| MMT | PRESENTED + REFUTED — Kelton's *Deficit Myth* (2020) as the most influential modern statement; the inflation 2021-23 falsified MMT's central claims about monetary capacity |
| Bitcoin | GREAT HUMAN ACHIEVEMENT — covered in depth (its own pillar); honest engineering + economic + philosophical content; the cypherpunk lineage celebrated |
| Other crypto | CAUTIONARY FOILS — Ethereum's centralized launch + DAO hard fork 2016 + governance fragility; altcoin pre-mines as scams; FTX/SBF fraud; Terra/Luna collapse; exchange custody risk (Mt. Gox, Celsius, BlockFi); covered honestly as what they are, not as "all crypto same as Bitcoin" |
| Sound money (gold + Bitcoin) | TREATED AS SUBSTANTIVE — gold standard's track record honestly framed; Bitcoin as digital sound money |
| Inflation | NAMED AS WEALTH TRANSFER — from savers + wage earners to debtors + asset holders + governments + banks; not a "natural" or "good-up-to-2%" phenomenon |
| Modern monetary politics | HONEST — fiscal dominance, regulatory capture, revolving door between Fed + Treasury + Wall Street |
| Public choice theory | CELEBRATED — Buchanan + Tullock; politicians + bureaucrats are self-interested, not benevolent |
| Spontaneous order + emergent coordination | CELEBRATED — Hayek's central insight, applied widely (markets, language, common law) |

### What the bank does NOT do

- **No "balanced" presentation of Keynesianism vs Austrian as equally valid schools.** They are not. The bank presents Keynesianism + MMT honestly (the actual arguments, the actual figures, the actual evolution) AND honestly says where the historical record falsifies them.
- **No treating the Federal Reserve as a neutral technocratic body.** Cover its history honestly: Jekyll Island, the dual mandate's contradictions, the revolving door, the political-economic incentives, the actual track record.
- **No "crypto = Bitcoin" sloppy framing.** Bitcoin is a specific engineering + monetary achievement. Most "crypto" is pre-mined, centrally controlled, governance-fragile, or outright fraud. The bank distinguishes.

## 3.5 Practical financial literacy + entrepreneurship — IN SCOPE

The Pillar 5 "Practical Economics" pillar covers the **terms kids will actually encounter** as workers, taxpayers, savers, investors, and entrepreneurs — but **always through the Bastiat Pattern lens** (every question reveals an unseen cost, an incentive, a knowledge problem, or a cycle). No dry definitional content.

| Topic | Covered with Bastiat lens |
|---|---|
| Personal banking + paycheck | FICA's "employer half" as unseen tax (tax wedge concept); the gross-to-net gap; why your first $400 paycheck shows $337 deposited |
| Taxes | Tax brackets as marginal-not-average (the seen-vs-unseen pay raise); Roth vs Traditional IRA as time-preference recognition; capital gains long-vs-short as incentive to hold; W-2 vs 1099 as employee-vs-contractor structural difference |
| Investing | John Bogle 1975 Vanguard launch + the active-manager mockery + 40-year vindication = Hayek knowledge problem applied to investing; Buffett's "snowball" + compound interest + age-10 paper-route start; index fund vs active management; SPIVA data on after-fees performance; the rule of 72 |
| Retirement | 401(k) match as free money + the unseen vesting cliff; Roth vs Traditional as bet on future vs current marginal rate; the time-value-of-money case for starting at 18 instead of 28 |
| Business structure | LLC vs sole prop vs S-corp vs C-corp as INCENTIVE recognition — each is a different tradeoff between simplicity / liability / tax; why most US small businesses are LLCs; the S-corp salary trick as government creating arbitrage opportunities |
| Entrepreneurship metrics | CAC / LTV / churn / unit economics / burn rate / runway / gross margin — all framed as recognition skills (how do you know if a business is real or burning capital?) |
| Funding rounds | Series A/B/C as dilution arc + cap-table education; SAFE notes; preferred vs common; vesting + cliffs; convertible notes; why VCs need home runs (the power-law return distribution) |
| Accounting | Cash flow vs profit (the Bastiat distinction at the company level); income statement vs balance sheet; depreciation as government-permitted timing trick; accounts receivable as unseen cash-flow risk |
| Insurance | Premium / deductible / out-of-pocket maximum as risk-pool tradeoff; term-life vs whole-life as honest-product-vs-financial-product distinction; how moral hazard makes insurance markets fragile |
| Real-world fraud as recognition | Madoff Ponzi (how to spot one — "consistent returns regardless of market conditions" is the tell); Enron + Andersen 2001 (accounting fraud as story-in-stem); Theranos as VC due-diligence failure |
| Wealth-building celebrations | Buffett's "20-punch-card" investing method; Bogle's revolution; Munger's "Poor Charlie's Almanack"; Jim Simons's Renaissance + the rare exception that proves the rule |

**Voice rule for this content:** every question still leads with a NAMED FIGURE or NAMED MOMENT or DRAMATIC SCENARIO. No "What is the definition of X?" stems. Every answer is the recognition skill.

## 4. Voice rules

### Same wonder voice as geography + history + theology

PERSON / MOMENT / ARGUMENT → STORY → WONDER. Lead with a named figure, specific moment, or concrete example. Show the stakes. Pay off the question.

### Story-led, never definition-led

- Bad: *"What is comparative advantage?"*  (also banned by anti-rote regex)
- Good: *"In 1817, the English political economist David Ricardo published a thought experiment about Portugal and England producing wine and cloth. Even if Portugal could produce both more efficiently in absolute terms, Ricardo showed that both countries would gain by specializing. What principle did he establish?"* → **Comparative advantage**

### Bitcoin technical questions stay grounded

For Bitcoin, technical questions should ground concepts in real specifics — actual block heights, actual transaction examples, actual events. Don't write abstract crypto theory; write the SHA-256 hash function, the difficulty adjustment every 2016 blocks (~2 weeks), the 21M cap reached around 2140, the halvings every 210,000 blocks. Make it tangible.

### Austrian figures as people, not just names

- Mises lecturing at NYU on an unpaid visiting position from 1945 to 1969 (Rothbard attended)
- Hayek and Keynes debating publicly at the LSE in 1931
- Rothbard's Monday-night living room seminars in NYC
- Sowell's intellectual journey from Marxist to Chicago to free-market institutional economist

### Active voice, story rhythm

- "In 1920, Mises published the calculation problem paper..."
- "On Halloween 2008, Satoshi Nakamoto posted a nine-page paper..."
- "On August 15, 1971, Nixon went on television and closed the gold window..."

### Real names, real dates, real specifics — verified

Every name, date, event, and claim must be true. Bitcoin specifics especially — the user knows this material; bad facts will be caught.

## 5. Quality gates

| Gate | Configuration |
|---|---|
| schema | required |
| length_parity | answer-outlier rule (1.6× multiplier) |
| length_budget | per-tier cap (280 / 480 / 680 / 900 / 1100) |
| anti_rote | NOT exempted — bans `^What (is\|does) ['"]`, `^What is the capital of`, `^Which (city\|country\|...)`, `^In what year did`, `^Who (wrote\|invented\|founded\|...)`, `^How many ... (are there\|exist)`, `^Define` |
| duplicate | 0.85 similarity threshold |

## 6. Distractor design

- **Austrian doctrine**: distractors are real adjacent positions from rival schools (Keynesian, Chicago/monetarist, Marxist, mainstream neoclassical, mainstream MMT). E.g., for a question on the calculation problem, distractors include the labor theory of value, Marshallian partial equilibrium, Walrasian general equilibrium attempt, monetarist quantity theory.
- **Bitcoin technical**: distractors are real adjacent crypto concepts that are wrong for THIS question. For "what is proof-of-work," distractors include proof-of-stake (Ethereum's post-Merge), proof-of-authority (Layer 2 chains), proof-of-history (Solana).
- **Central banking history**: distractors are real adjacent events or real figures (e.g., Aldrich plan vs Glass-Owen, second-bank-of-US president distractors).
- **Hyperinflation cases**: distractors are other real hyperinflation cases (so the player learns there have been many).

## 7. Anti-patterns

- **"Both Keynesian and Austrian have merits" false equivalence** — fail; the bank takes a position
- **Treating the Fed as benign technocracy** — fail
- **Inflation framed as "natural"** — fail
- **Bitcoin lumped with "crypto" as one category** — fail; Bitcoin is distinct
- **Crypto scams ignored** — fail; the bank names FTX, Terra/Luna, exchange collapses
- **MMT not refuted, just described** — fail
- **Modern political-econ figures in current 2024+ controversies** — out of scope (settled events through ~2010 + crypto/Bitcoin through ~2024 since that's the only way to teach the technology)
- **Sanitizing communist economic atrocities** — fail (cross-link to history bank)
- **Pronoun antecedents over 8 words apart**

## 8. What success looks like

- A T1 makes a kid hear "Hayek" and learn about the knowledge problem
- A T2 makes them hear "Genesis block" and learn about Jan 3 2009 + the Times headline
- A T3 makes them hear "Cantillon effect" and understand how new money proximity matters
- A T4 makes them hear "Jekyll Island 1910" and understand the Fed's origins
- A T5 makes them hear "Mises's calculation problem 1920" and understand WHY central planning fails — not just THAT it fails
- **Kids leave understanding that the Austrian school is correct, that the Federal Reserve and fiat money are at the root of much modern economic dysfunction, that Bitcoin is a serious engineering and monetary achievement that solves a real problem central planners have created, and that voluntary exchange + sound money + decentralized coordination produce flourishing while their opposites produce ruin.**

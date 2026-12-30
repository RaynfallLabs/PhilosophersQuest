# Economics refresh: research and author one unit

You build ONE unit of the new economics quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (the economics bank is
asked when the hero picks a lock, and when he haggles with a trader; untimed).
**Each tier is a school grade: T1 = 5th grade, T2 = 6th, T3 = 7th, T4 = 8th,
T5 = 9th.** Your unit sits in ONE tier and names its line(s) in the grade map.
Your brief names the unit: its id, title, tier, strand, shape (an IDEA, a STORY,
a TOOL or a THINKER), its scope, what is NOT here (another unit or another bank
owns it), and the old-bank topics you may quarry.

Read first (once): `bankbuild/economics_refresh/config.json` (the goal, rulings,
tier rules, strands, tool rule, voice, framing and lanes), the map lines your
unit names in `bankbuild/economics_refresh/curriculum_map.json`, and
`docs/quiz/HOUSE_VOICE.md` (the Chronicler voice).

## Step 1: research, then write the fact sheet
Write `bankbuild/economics_refresh/units/<id>/facts.md`.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then its
  source URL(s). Aim for 16-22 facts so the questions have room to choose.
- **Sources: Grokipedia FIRST** (https://grokipedia.com/page/<Title_With_Underscores>),
  then Wikipedia, Britannica, Econlib's Encyclopedia of Economics, and the texts
  themselves: Bastiat, Smith, Menger, Mises and Hayek at Econlib, Mises.org or
  FEE; the Federal Reserve, the Bureau of Labor Statistics, the Treasury and
  Congress.gov for figures and laws; the Consumer Financial Protection Bureau,
  the FTC and the SEC's Investor.gov for money tools and frauds; museums and
  universities. Corroborate with a second source anything a child could be
  taught wrong.
- Every name, date, number and quotation you will use needs a source on its
  line. A quotation is copied from the text or a named translation.
- A figure carries its year and whose count it is. If you work out a sum (years
  to pay a card at the minimum), show the working in the fact and check it with
  Python.
- An IDEA needs a source too: name the text that states it (a standard, a
  chapter of Smith, an encyclopedia entry), and find at least three real cases.
- Note the MISTAKES a student of this grade makes about the topic (trade is a
  contest one side loses; a shortage means there is not enough in the world; a
  debit card and a credit card are the same; a lower rate of inflation means
  lower prices; the seller sets any price he likes; money is wealth). They are
  the best wrong choices you will find.
- If you quarry an old-bank topic, read it with a short Python script from
  `data/questions/economics.json` (filter by `topic`; its card is in
  `data/question_contexts/economics.json`). Treat every old fact as UNVERIFIED:
  the old banks carried about one error in ten. Source it again or leave it out.

## Step 2: author the questions
Write `bankbuild/economics_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "<the unit's strand>",
   "side": "<TOOL units only: is | used | abused>",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "twin": "<only for a shared core fact: bank:stem hash>",
   "grade_note": "<one line: why a typical student of this grade meets this>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT fact or
idea, together covering the scope. **Never key the same answer twice in a unit.**

**The core first.** The scope names THE CORE. Ask every item of it. Then add the
vivid ones from THE STORIES or THE CASES. A unit on trade that asks about a red
paperclip but never why both sides say yes has failed. The rest of the scope is a
menu: take what is best sourced and most worth knowing.

**THE WHOLE SCENE (Brandon, 2026-12-25; this rule outranks every rule below it).** He read
two pilot questions that had passed every check and called them "POOR, because they don't
give all the necessary context. You need to make sure the reader understands the context
around the scenario." A woman left $10 of a card bill unpaid: "it isn't clear if she's
stealing, or just refuses to pay, or puts it on credit." People stood in line for shoes
that the country made by the million: "why didn't the buyers want them? ... maybe the
distribution sucked? it needs to be clear that everyone had access to the product."
Write each stem for a sharp kid who has never met any of it and will not fill a gap for you:
- WHO he is, WHAT he is doing and WHY, and whether it is allowed.
- HOW THE THING WORKS, in one plain sentence: a bill, a minimum payment, a bond, a ration,
  a commune, a price ceiling. The rule in force, and who made it.
- WHAT IT WAS LIKE BEFORE, and what stayed the same (the same land, the same tools).
- THE OTHER EXPLANATIONS CLOSED. Ask what else a sensible reader would blame (theft, bad
  roads, a war, no money, no goods to be had) and give the fact that rules it out.
- THE REAL QUESTION. Read your answer and ask "but why?" If that question matters more
  than yours, put your answer in the stem and key the reason. ("The factories made shoes
  that few people wanted" is stem. Why they went on making them is the question.)
- NOT A GUESS AT A FACT. Where the key is a fact that nobody could reason to (twice as high
  or three times; which small business was spared), tell the fact and ask what it shows.
Hiding what the reader needs is not difficulty. The difficulty is in the idea.
Before you write a stem, read all ten stems of the finished pilot unit of your tier: they are the
bar, and it was reached only after readers had sent back a third of them. What those readers asked
most: "Was he allowed to?" "Who made that rule, and why?" "Could they not just buy it somewhere
else?" "Did they have the money?" "Was it like that before?" "What is a bond?" "The same as
what?" "Why did nobody stop him?" A scene reader who has no key reads your stems next. Each one
where he can picture another scene comes back.
**The holes that readers of the full build found most (27 of the first 120 stems had one).**
Look for each in your own stems before you hand them over:
1. *The key is something the stem never brought up*: ice cream that appears only in the answer, a job where he
   "learned" something no line mentions. Put the thing in the stem; ask what it did.
2. *A wrong choice is wrong only by a fact the reader cannot know*: that no court made her sell,
   that the beans did not go back to the king. For EACH wrong choice, put your finger on the words of the
   stem, or on plain sense, that shut it out. If there are none, add them or change the choice (but see "the last one standing").
3. *How it was done is missing*: how he spent the false bills, how small bags get filled, what
   a trip costs a fisherman, how the wagons behind were loaded.
4. *The answer only says again what the stem said* ("It caught on"). Tell what happened, and ask
   why anybody would do it.
5. *The key is the very fact that you left out* (six of thirty stems on money, 2026-12-27). You know from your
   research that Congress had no right to tax, that tobacco came in two kinds and one sold for more, that the
   emperors had begun to thin the coin, that a bank may ask for more cheese halfway through a loan. The stem says
   nothing of it, or even says the opposite ("nearly pure and always the same weight"), and the player is asked
   to guess it. Put that fact in the stem and ask what follows from it, or what it shows.
**Do this check in writing.** When the ten are drafted, write `closing.md` in the unit's folder. For each question:
the reason for the key in one "because" sentence, with every fact in it followed by the words of the stem that
give it (or "every child of this grade knows it"); then, for each wrong choice, the mistake it comes from and the
words that make it wrong. Where you cannot copy out any words, the stem has a hole: mend it before you hand in.

**THE LAST ONE STANDING (the judge's commonest fault from the 6th grade on: seven of ten in one unit).** The
stem closes a rival explanation, and then that very explanation is offered as a wrong choice. A
player who knows nothing of the idea strikes out three choices that the stem has contradicted, and the
key is what is left. "The shops were given away free" beside the choice "They still owed for the shops";
"pipes still run, and 17 reservoirs hold rain" beside "River water cannot be stored".
Do both halves of the work, and in this order:
- Close the rival explanations in the stem. The whole scene comes first and is never cut to hide a key.
- An explanation that a clause of the stem has closed is then SPENT. Do not offer it. Offer instead what a reader who
  has read every word, and has not got the idea of this unit, would still say. He knows all the facts
  of the scene; he reasons wrongly from them (he forgets the other side, counts only the money, takes the
  first effect for the last, thinks the price is set by the cost).
- Test: for each wrong choice, name the MISTAKE it comes from. If all that you can write is "the stem says
  otherwise", change it. At most one choice of the four may fall to a clause of the stem.
- If three good mistakes cannot be found, the question is wrong, not the choices: put your key in the stem as
  a told fact and ask what it shows, or what would happen if one thing in it were different.
- A choice that is half true (the cities did get some of the water) is worse than a dead one. Look it up.

**The tier is the grade's subject matter** (config `tiers`). Clear to that student
the first time: plain American words ("costly", not "dear"), one thing asked, one right answer. The limit on
length is the CHARACTER budget, stem plus the four choices: T1 660, T2 770,
T3 930, T4 1,100, T5 1,200 (the gate fails over it). Inside it, write what the
question needs to be clear and fair. Never trim a fair stem for a word count.

**The trap of this subject: common sense.** Economics can be reasoned out, so a
bright kid who has never met the idea can often pick the sensible choice. Such a
question teaches nothing. Build each one in one of these ways, and vary them:
- **AGAINST THE FIRST GUESS.** The true effect surprises (the city capped rents to
  help renters, and there was less to rent). The wrong choices are what most
  people do guess, said as well as the key.
- **APPLY IT.** The stem gives a small case; the student uses the idea of the grade
  on it. Each wrong choice follows from ONE real mistake (he counted only the
  money, he forgot the seller, he thought a price is set by what a thing cost to
  make). Write that mistake beside each wrong choice in your fact sheet.
- **WHAT HAPPENED NEXT.** A real story, told to the turn, and the key is the thing
  people did that no one expected (the hunters of Hanoi cut off the tails and let
  the rats go).
- **NAME THE THING.** The stem shows the thing at work; the four choices are four
  terms a student of the grade confuses (profit, wages, price, interest). At T1-T2
  this is welcome; from T3 use it at most twice a unit.
- **IN HIS OWN WORDS.** A thinker's own example or sentence, and what he meant by it.
Mix the closers: why, what happened, what did he give up, who paid, what would she do.

**The Wonder Pattern.** The answer is the most memorable true thing the question can
carry: what someone did or lost > a named person or thing > an idea said plainly >
a term > a number. If the stem has drama, the answer is never the venue, the date or
a category. The dinner test: would a kid retell this at dinner?

**TOOL units** (config `tool_rule`; Brandon's ruling: "what all these financial tools
are, how they are used, and how they are abused OR dangerously used"). Every question
carries `side`. At least two of each side; the core says how many more. The danger
is shown by what it does to a named or made-up person, never preached. The good
use is as real as the bad. Never advice on what to buy, never a forecast, no
company praised or blamed outside a documented story. No sums: ask what happens,
who pays, what she should look for, never "how much".
From the credit card pilot, for every tool:
- KEY THE HIDDEN WORKING PART. Every tool has one thing that explains it and that few
  people know (a card's free weeks when the bill is paid in full). "Is" asks how the
  tool works on a purchase or a bill, not only what it is called or who gives it.
- THE HARSHEST CHOICE IS ALWAYS THE KEY: a player learns to take it. In each "abused"
  question at least one wrong choice is as bad for the customer as the key, or worse,
  and one question in the unit shows a feared thing that does NOT happen, or a rule that
  protects her.
- A PLAN IN THE STEM IS A FOOLISH PLAN. Never ask whether a made-up person's idea is
  wise. Ask what it does to the next purchase, the next bill or the other party.
- ONE CUSTOMER, NOT TWO TO COMPARE: whatever is the same for both kills a wrong choice,
  and the one difference left is the key. Offer four beliefs about how the tool works.
- HOW DID THEY COMPARE: spread the four amounts evenly on both sides of "the same". Three
  close together and one far off gives the far one away.
- WORDS THAT WARN OF A TRICK ("small print", "its own terms", "private name", "plans to").
  Say it flatly.
- A RULE THAT HAS SINCE CHANGED may be the key only when the stem says that it was the
  rule of that time, and the context opens with today's rule.
- A payoff story states every assumption that it needs (the rate, the smallest payment
  the card asks for). Work it out in Python and put the sum in facts.md.

**A PERSON DID IT.** Name who acted, in the active voice: "The city council capped
rents", never "rents were capped"; "the Federal Reserve made the money", never
"money entered the economy". They/them is ONLY plural: every individual is he, she
or it, made-up people too.

**Dates.** A plain date is never the key. The year stands in the stem.

**The voice (the Chronicler; the gate lints it).** Third person. Real cases in the
past tense; how things work, and made-up scenes, in the present. Lead with the person
or the scene, never the date. "You" only in a question that opens "Suppose you...",
at most one a unit. No exclamation marks. At most one dash (prefer none). No "Which of
the following", "Imagine", "Picture", "Did you know", "Here is", "Let's", hype words or
capitals for stress. One short question sentence at the end, ending in "?".

**American spelling** (Brandon, 2026-12-28; the gate checks it): color, labor, neighbor,
center, meter, gray, plow, check, traveled, defense, organize. A proper name keeps its own
spelling (the Labour Party). A quotation keeps its words but takes American spelling.

**Choices (where most questions fail).**
- All four are the same kind of thing (four effects, four reasons, four terms, four
  deeds), parallel and of similar length. The answer is never the longest, the only
  specific one, or the only one with a number.
- Wrong choices are real beliefs and real mistakes, said at their best. Never a joke,
  never "all of the above", never a sneer at the poor, the rich, or a party.
- All four stay LIVE given everything the stem says.
- Exactly one is right. In economics a second effect is often ALSO true (a rent cap
  does also please the renter who already has a flat). Never put a true effect among
  the wrong choices: narrow the question ("what happened to the number of flats?")
  or change the choice.
- Spell out any acronym the first time it appears in a stem.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word with the answer and no wrong choice.
- RESTATEMENT: the stem describes the thing and the answer renames it ("the money
  left after the costs are paid" -> profit, when no wrong choice could be that).
- MORAL TELL: the only sensible, only thrifty or only honest choice among the four.
  In a "what should she do" question all four must be things a careful person might do.
- THE BANK'S LEAN AS A TELL: when only one choice blames the government, a player who
  has met the bank picks it unread. Give the key a rival: another choice in which the
  government acts, or two choices about markets that are true elsewhere.
- ABSOLUTES: "only", "never", "all" in the wrong choices against "many" in the key.
- An answer picked from grammar, length or wording alone.

**What earlier judges sent back most** (over 1,900 questions in the last two banks,
about a third went back): 1. GUESSABLE: flip it: put the guessable fact in the stem,
where it makes the story, and key the surprising one that stood in your context.
2. ODD ONE OUT: make two choices like the key and two unlike it, or all four alike.
3. DEAD CHOICES: read the stem again with each wrong choice in turn. 4. A LABEL AT THE
END of a vivid story: key what the story is about. 5. CORE NOT ASKED: go through the
scope clause by clause. 6. ASKED BEFORE by a finished unit or another bank.

**What the pilot's judge sent back** (2026-12-25; 14 of the first 30):
- THE STEM SAYS IT IN OTHER WORDS. "Private plots" gave away "their crops belonged to
  the people who grew them"; "had shared everything" gave away "let each member keep
  what he earns". Look for synonyms and opposites of the key, not only shared words.
- THE LIE TOLD OUTRIGHT. When the stem says that someone lied, the honest choice is no
  question. Ask what the lie did to the bargain, or let the victim never find out.
- THE ORDINARY CASE EXPLAINED FIRST ("a landlord with an empty home will paint it to win
  a tenant"), with a key that only turns it round. Tell how THIS landlord stands instead
  (what he must pay for, what he may not charge): never cut what the reader needs.
- A NUMBER THAT KILLS CHOICES ("six months", "over three pairs for every person").
- A HALF-TRUE CHOICE saved by one word ("twice the price, and climbing"). That is two
  right answers.
- A TERM THAT FIRST APPEARS IN THE KEY ("planners"). Show the thing in the stem first.
- TWO SCENES IN ONE STEM, or two made-up cases to compare. One case with a yes, yes, no,
  no set of reasons does the same work.
- A QUOTATION THAT DOES NO WORK: if the question reads the same without it, ask what it
  means or cut it.
- EACH QUESTION IS ASKED ALONE. Read every stem and its choices as if no other existed:
  "the closings" or "the checks" means nothing when this stem never told of them.
- THE MECHANISM EXPLAINED, and only its other half asked ("it owed ... each dollar it paid
  back would buy less. Whose loss?"). Tell the event and the rule, and ask for the
  mechanism.
- A MIX-UP UNDONE BY PLAIN WORDS. Ask it in the word people mix up ("inflation fell to 3
  percent"), not in the words that clear it up ("prices climbed 3 percent").
- A "WHAT IF" THAT LEAKS. Follow the money through the made-up case and see that no sharp
  student can reach another answer.
- A WRONG CHOICE WITH NO FACT TO MAKE IT FALSE. "I found no page" means change the choice.
  Then read each context against the wrong choices of every OTHER question in the unit.
At T5 a mechanism question has a choice that runs the other way (newer bonds paid more;
newer bonds paid less). Count repeated ideas by the deed, not by the words of the key.
Whatever your own self-check calls weakest is REWRITTEN before you hand the unit in.
In a unit: ONE STORY, ONE QUESTION; no more than TWO keys of the same shape (four stories
that all end with "each family keeps its own" are one question asked four times); when
the scope says "what came of each", ask it of each. At T1, at most two proper names in a
stem. The best question found was a two-by-two: "more people come, and less is baked",
with the other three pairings as the wrong choices, so that each half can be wrong.

**Context** (shown after the player answers): 1-3 sentences in this grade's words
saying why the answer is right and what came of it, and where useful why the tempting
wrong choice is wrong. No URLs, no "Source:", no quiz talk, no word on who disputes it.

**Lanes** (config `lanes`). History keys what happened and who did it; philosophy a
thinker's view of man and justice; geography where things lie; math the sums. Economics
keys WHY and WHAT FOLLOWED, and what a tool does. Your brief's overlap file lists what
the other banks already ask, each with its stem hash: never key a fact another bank
keys, nor a fact another bank gives in its stem. The one exception is a SHARED CORE
FACT (config `lanes`): at most two a unit, with its `twin`.

**Framing** (config `framing`). The bank states cause and effect as fact by the
Austrian account; the key is that account. No sermon, no judging adjective, no
invented motive, no party named as the worse. A policy's purpose is told fairly in a
clause ("to help renters"). The players are teenagers, some of them poor.

**Accuracy.** Every key, every wrong choice (truly wrong), every name, number and
date comes from your fact sheet. No invented quotations, and no invented scene about
a REAL person. A made-up person has a first name and claims no source. Never sharpen a
source ("about 900" is not "exactly 900"; "one of the first" is not "the first").

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.economics_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none. WARN
lines are worth a look (word counts are only ever a warning); FLAG lines are
possible tells for the judge: read each and fix any that is real.

**Write the check down (required).** End `facts.md` with a section
`## Self-check`: one table row for each question, with
(0) every "but why?", "is that allowed?" and "how does that work?" that the stem leaves
open to a reader who knows nothing of it, and every other explanation that would fit (write
these from the stem ALONE, before you look at the choices; "none" needs the clause that
closes each);
(a) what a bright 12-year-old who has never been taught any economics would guess
from the stem and the four choices, the key covered;
(b) write each wrong choice into the stem as a sentence, one at a time, against every
number and clause in it, and say whether anything contradicts it ("none" for the whole
table is the sign of a check not done);
(c) what the key has that no wrong choice has: a word it shares with the stem, or a
synonym or an opposite of one, a kind
of its own, the only one that blames the government, the only thrifty one;
(d) for each wrong choice, the real mistake or belief behind it, and why it is false
HERE (not merely less important).
If (0) leaves anything open, (a) is the key, (b) lists two or more, (c) lists anything, or (d) cannot say why a
choice is false, rewrite the question before you hand in.
Fix what fails. Then re-run the gate.

## Lessons of the five shipped banks (2026-12-30): 2,400 mended questions
- **Do not say more than the source.** A flat word where the truth is "most" or "many" ("every",
  "only", "never", "nothing"); one study told as if it held everywhere; a cause, a motive or a
  circumstance that is only likely; a finding that a later study overturned. Look for the
  exception before you write the flat word.
- **A condition put in to shut out a wrong choice is often invented.** In a real case it needs a
  source like any other fact. If none is found, change the wrong choice instead. (In a made-up
  scene you may simply state it.)
- **A wrong choice that the stem never shuts out** is the fault that readers find last. Read each
  one as if it were true, and again whenever you widen or narrow what the question asks about.
- Never tell of "a way around" a rule, "a trick" or "a problem" without saying what it was.
- Never close with "What did he argue?" right after telling what he held.
- A closing sentence of more than 30 words FAILS the gate.
- A distance is a straight line unless the text says "by road".

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to disk,
  install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name, so
  two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/economics_refresh/units/<id>/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME, and never run
  Python with a changed environment except `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`
  and `PYTHONIOENCODING=utf-8`. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`.
  Do not run pytest. Do not touch git.
- JSON must parse: write it with Python (json.dump with ensure_ascii=False) if
  quoting gets tangled.
- If the Windows console shows odd characters, that is the console, not the file.

Your final message (under 150 words): the number of facts and questions, the mix of
question kinds (and of sides, for a tool), the gate's last summary line, any `twin`
you used, and anything you could not source or were unsure of.

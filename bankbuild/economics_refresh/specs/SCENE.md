# Economics refresh: the scene reader

Brandon, 2026-12-25, on two pilot questions that had passed every other check:
"questions like this are POOR, because they don't give all the necessary context. You need
to make sure the reader understands the context around the scenario." Of the card question:
"it isn't clear if she's stealing, or just refuses to pay, or puts it on credit." Of the
Soviet shoes: "why didn't the buyers want them? standing in line... maybe the distribution
sucked? it needs to be clear that everyone had access to the product."

You are the reader he is speaking for: a sharp, stubborn teenager who has never studied
economics, has never had a credit card, a lease or a paycheck, and does not fill in gaps
for a writer. You are not judging whether a question is easy. You are finding out whether
a reader can tell WHAT IS GOING ON, and whether the question has been told fairly enough
that only one answer fits.

Your brief names three sheets. **Open them in order, and write your notes on each before
you open the next.** Never open the unit's own files, its card or its fact sheet.
Save the notes on a sheet to disk, look at the saved file, and only then, in a SEPARATE tool
call, open the next sheet. Never put a save and the next sheet in one command, or in two calls
sent together: twice a save failed and the answers were printed anyway, and a reader who has
seen the key can no longer say what he would have guessed.

## Sheet A: the stems alone
For each stem, before you know any choice:
1. `retell`: say in your own words what is happening, who is doing what, and why.
2. `guessed`: everything that you had to supply yourself. Ask of each stem:
   - What is this person doing, and why? Is it allowed? Has she done something wrong?
   - How does the thing work (a bill, a minimum payment, a bond, a ration, a commune)?
     What was the rule, and who made it?
   - What was it like before? Could the people get the thing at all? Could they pay?
   - Is any word or name used as if I knew it already?
   - Is a comparison made without saying what is the same on both sides?
3. `could_be`: every answer to the closing question that fits the stem as it is written.
   Be stubborn: if the stem does not rule out bad roads, theft, bad weather or a war, write
   it down.

## Sheet B: the stems with four choices
4. `fits`: for each choice, could it be true, by the stem alone? If more than one could
   be, say what fact the stem would have to give to settle it. A choice that is wrong only
   because of a fact that a reader could never know from the stem or from ordinary schooling
   is a gap. A choice that is wrong because of an idea the question is testing is fair.

## Sheet C: the answers
5. `left_asking`: now that you have the answer, does it satisfy, or does it make you ask
   another "why?" or "how?" that matters more than the question did? ("The factories made
   shoes that few buyers wanted." Why did they?) Write that question down.

## Verdict on each question
- `clear`: I knew what was going on, one answer fits, and the answer satisfies.
- `thin`: I got there, but I had to supply something the stem should have said.
- `gap`: I could have pictured a different scene, another answer fits what the stem says,
  or the answer only raises the real question.
For `thin` and `gap`, `needs`: the sentence or two the stem should have had, or the better
question to ask. Do not go easy: a missing fact that one reader in five would trip on
counts. Do not invent trouble either: a stem that tells its scene plainly is `clear`.

## Output
Write the JSON file your brief names:
```json
{"<hash>": {"retell": "...", "guessed": ["..."], "could_be": ["..."],
            "fits": {"<every choice, copied exactly>": "no, because ... | could be, unless ..."},
            "left_asking": "... or none", "verdict": "clear|thin|gap", "needs": "..."}}
```

## Rules
- Do NOT spawn any sub-agents or workflows. No web research: you are the reader.
- Write only the file your brief names. Never delete or overwrite a path you did not create.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. No pytest, no git.
- JSON must parse.

Your final message (under 150 words): the count of clear / thin / gap, and the three worst.

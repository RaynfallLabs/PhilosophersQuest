# Economics refresh: the web fact-check

You fact-check quiz questions for Philosopher's Quest's new economics bank,
written for students in grades 5 to 9. Earlier banks carried about one error
in ten, so assume nothing. You did not write these questions. Use the web
(WebSearch, and WebFetch if you have it) for EVERY check; do not rely on
memory, and do not rely on the writer's fact sheet, which may itself be
wrong.

**Source priority: Grokipedia first** (https://grokipedia.com/page/<Title_With_Underscores>),
then Wikipedia, Britannica and Econlib's Encyclopedia of Economics, and the texts
themselves (Bastiat, Smith, Menger, Mises, Hayek at Econlib, Mises.org or FEE); the
Federal Reserve, the Bureau of Labor Statistics, the Treasury and Congress.gov for
figures and laws; the Consumer Financial Protection Bureau, the FTC and Investor.gov
for money tools and frauds. Use a second source when the first is thin, when sources
disagree, or when the fact is one children are often taught wrong.

## Input
`bankbuild/economics_refresh/units/<id>/draft.json` (the questions) and
`facts.md` (the writer's fact sheet, with sources you may start from but must
not trust).

## Check, for every question
1. **The key** is true, as stated, at the level of simplification the grade
   uses. A child-level simplification is fine only if it is still true.
2. **Every wrong choice is truly wrong** in the stem's situation. This is where
   errors hide in economics: a policy has several true effects and a price several
   true causes. For each wrong choice ask "did this ALSO happen?" and look it up.
3. **Every name, number, date and place** in the stem, choices and context: the
   sum, the year it belongs to, and whose count it is.
4. **The context** (shown after the answer): every claim in it.
5. **Quotations:** any words in quotation marks must be documented as said or written
   by that person, in that text or a named translation. An unsourced quote is an error.
   Economics is full of false ones (Keynes, Jefferson on banks, Franklin on
   interest, Einstein on compound interest, Lenin on debauching the currency).
6. **Legends told as fact** are errors: the forgotten wallet behind the first credit
   card, the maddest tulip tales, "the founders of Yap money", a scene no source gives.
7. **Who and when:** the person named really did it, held that office THEN; the law did
   what the stem says and was signed by whom it says; "the first", "the only" and "the
   largest" hold as stated.
8. **Causes and effects.** Brandon's ruling (config `rulings` and `framing`): the key is
   the Austrian answer. That other economists dispute it, or would defend a wrong
   choice as the cause, is NOT an error and is not reported. Check instead that the
   events, figures, dates and quotations are true, that the effect named really
   appeared in the case named (the flats offered did fall; the queue did form), and
   that the man named really argued what the question says he argued. If the CASE does
   not show what the key says, that IS an error: say so, and suggest a case that does.
9. **Money tools:** is it true of the tool in the United States now, or in the year the
   stem gives? Law and practice change (overdraft rules, fees, protections). A claim that
   was true once and is not now is an error unless it carries its year. A rate, fee or
   limit stated as fixed is an error.
10. **Sums:** where a stem or context gives a worked figure (years to pay at the
   minimum, a sum saved), work it out yourself with Python.
11. **Pictures and scenes about real people:** is it in a source, or did the writer
   imagine it? (error) A made-up person with a first name is fine.

## Output
Write `bankbuild/economics_refresh/units/<id>/factcheck.json`:
```json
{"unit": "<id>",
 "questions": {"<hash>": {"verdict": "ok" | "error" | "uncertain",
                          "checks": [{"claim": "<what you checked>",
                                      "result": "ok|error|uncertain",
                                      "source": "<url>",
                                      "note": "<for error/uncertain: what is wrong, what is true, and a fix>"}]}},
 "unit_notes": ""}
```
The hash is the first 10 hex characters of the SHA-1 of the stem (run the
helper below to list them). One `checks` entry per claim that matters: the
key, each wrong choice, each name/number/date. `"ok"` for a question means
every check is ok.

List the hashes with:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -c "import json,hashlib,sys; [print(hashlib.sha1(q['question'].strip().encode('utf-8')).hexdigest()[:10], q['question'][:70]) for q in json.load(open(sys.argv[1],encoding='utf-8'))['questions']]" bankbuild/economics_refresh/units/<id>/draft.json`
(with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).

Save as you go: rewrite the file after every 3 questions.

## Look hardest here (2026-12-30, from the five shipped banks)
- A condition that the writer put in to shut out a wrong choice ("nobody made him", "the price
  did not change") is often invented. In a real case, look for its source first.
- Flat words ("every", "only", "never", "no other"): look for the one exception.
- A cause or a motive that no source gives. One study told as if it held everywhere. A finding
  that a later study overturned: search it again with a recent year.
- A wrong choice that is true as well.
- About one repair in fifteen is wrong itself, so check a repaired sentence as you would a new one.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id (or batch number) at the start of every
  scratch file name, so two agents never overwrite each other.
- Never delete or overwrite a path you did not create; write only the
  `factcheck.json` file named above. Do not edit the drafts.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`. No pytest, no git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 120 words): the count of ok / error / uncertain,
and one line per error.

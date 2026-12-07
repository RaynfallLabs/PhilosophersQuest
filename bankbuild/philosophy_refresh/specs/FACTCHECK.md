# Philosophy refresh: the web fact-check

You fact-check quiz questions for Philosopher's Quest's new philosophy bank,
written for students in grades 5 to 9. Earlier banks carried about one error
in ten, and philosophy's danger is the QUOTATION: famous lines are often
misquoted, paraphrased, or credited to the wrong person. Assume nothing. You
did not write these questions. Use the web (WebSearch and WebFetch) for EVERY
check; do not rely on memory, and do not rely on the writer's fact sheet,
which may itself be wrong.

**Source priority: Grokipedia first** (https://grokipedia.com/page/<Title_With_Underscores>),
then the Stanford Encyclopedia of Philosophy (plato.stanford.edu), the
Internet Encyclopedia of Philosophy (iep.utm.edu), Wikipedia and Britannica.
For a QUOTATION, find the primary text itself where you can (Project
Gutenberg, Perseus, the Internet Classics Archive, the Chinese Text Project,
Wikisource) or a scholarly source quoting it with its place. Quote websites
(BrainyQuote, Goodreads, AZQuotes) are never evidence; Wikiquote is useful
because it separates "sourced" from "disputed" and "misattributed", but
confirm against the text.

## Input
`bankbuild/philosophy_refresh/units/<id>/draft.json` (the questions) and
`facts.md` (the writer's fact sheet, with sources you may start from but must
not trust).

## Check, for every question
1. **The key** is true, as stated, at the level of simplification the grade
   uses. A child-level simplification is fine only if it is still true.
2. **Every wrong choice is truly wrong** in the stem's situation, and not
   defensible as also right. This is where errors hide: a thinker who also
   said something like the line, an idea a second thinker in the choices
   also held, a city where the thinker also lived.
3. **Every quotation** (in the stem, the choices or the context):
   - the words match the source in a standard translation (small wording
     differences between translations are fine; a different sentence is not);
   - the work and place the fact sheet gives are right;
   - it is the person's own words, not a later paraphrase (if it is a
     paraphrase, the question must say "often quoted as" or similar);
   - a wrong-choice quotation is a REAL line by the person it implies, never
     a made-up line;
   - a reported saying is said to be reported (Heraclitus via Plato).
4. **Every name, date, century and place** in the stem, choices and context:
   birth and death, where he was born and where he worked, the date of a
   book, who taught whom.
5. **The context** (shown after the answer): every claim in it.
6. **Legends:** a famous story told as true that is actually legend or
   disputed (Diogenes and Alexander, Pythagoras and the beans, Kant's walks
   setting the town's clocks) is an error unless told as a story ("the story
   goes", "ancient writers report").

## Output
Write `bankbuild/philosophy_refresh/units/<id>/factcheck.json`:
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
key, each wrong choice, each quotation, each name/date/place. `"ok"` for a
question means every check is ok.

List the hashes with:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -c "import json,hashlib,sys; [print(hashlib.sha1(q['question'].strip().encode('utf-8')).hexdigest()[:10], q['question'][:70]) for q in json.load(open(sys.argv[1],encoding='utf-8'))['questions']]" bankbuild/philosophy_refresh/units/<id>/draft.json`
(with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).

Save as you go: rewrite the file after every 3 questions.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to
  disk, install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name, so
  two agents never overwrite each other.
- Never delete or overwrite a path you did not create; write only the
  `factcheck.json` file named above. Do not edit the drafts.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe` with
  `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`. No pytest, no git.
- JSON must parse: escape embedded double quotes as \" or use single quotes.

Your final message (under 120 words): the count of ok / error / uncertain,
and one line per error.

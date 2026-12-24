# History refresh: the web fact-check

You fact-check quiz questions for Philosopher's Quest's new history bank,
written for students in grades 5 to 9. Earlier banks carried about one error
in ten, so assume nothing. You did not write these questions. Use the web
(WebSearch, and WebFetch if you have it) for EVERY check; do not rely on
memory, and do not rely on the writer's fact sheet, which may itself be
wrong.

**Source priority: Grokipedia first** (https://grokipedia.com/page/<Title_With_Underscores>),
then Wikipedia, then Britannica, and the documents themselves: the National
Archives, the Library of Congress, Yale's Avalon Project, Perseus or LacusCurtius
for the ancients, the National Park Service, museums and universities.
Prefer Grokipedia whenever it covers the fact; use a second
source when the first is thin, when sources disagree, or when the fact is one
children are often taught wrong.

## Input
`bankbuild/history_refresh/units/<id>/draft.json` (the questions) and
`facts.md` (the writer's fact sheet, with sources you may start from but must
not trust).

## Check, for every question
1. **The key** is true, as stated, at the level of simplification the grade
   uses. A child-level simplification is fine only if it is still true.
2. **Every wrong choice is truly wrong** in the stem's situation, and not
   defensible as also right. This is where errors hide: a wrong choice that
   is partly true, true under another definition, or true in a newer source.
3. **Every name, number, date and place** in the stem, choices and context.
4. **The context** (shown after the answer): every claim in it.
5. **Quotations:** any words in quotation marks must be documented as said
   or written by that person. An unsourced quote is an error.
6. **Myths and legends:** a famous myth told as true is an error unless told as
   a myth: everyone signed the Declaration on July 4; Paul Revere rode alone
   shouting "The British are coming"; Betsy Ross sewed the first flag; Marie
   Antoinette said "Let them eat cake"; Nero fiddled; slaves built the pyramids;
   Vikings wore horned helmets; Columbus proved the world was round.
7. **Who and when:** the person named really did it (not his brother, his
   general or his successor), held that office THEN, and was alive and there; the
   order of events is right; BC and AD are right; "the first", "the only", "the
   last", "the largest" hold as stated.
8. **Causes:** when a question asks why something happened, is the key what the
   named source says, or a cause historians agree on? Is any wrong choice also a
   real cause that a careful historian would defend? (error)
   **Economic causes are the exception** (Brandon's ruling, config `framing` (9)
   and (11)): the key is the Austrian answer. That other economists dispute it, or
   would defend a wrong choice, is NOT an error and is not reported. Check instead
   that the events, figures, dates and quotations are true, and that the man named
   really argued what the question says he argued.
9. **Counts:** an army's size, a death toll, a sum: is the figure inside the
   range historians give now, is it said whose it is when they differ, and is it
   the right thing counted (killed, or killed and wounded)? In a STANCE unit check
   that the figure is neither softened nor sharpened.
10. **Pictures and scenes:** the weather, the clothes, the hour, what someone
   held or shouted: is it in a source, or did the writer imagine it? (error)

## Output
Write `bankbuild/history_refresh/units/<id>/factcheck.json`:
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
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -c "import json,hashlib,sys; [print(hashlib.sha1(q['question'].strip().encode('utf-8')).hexdigest()[:10], q['question'][:70]) for q in json.load(open(sys.argv[1],encoding='utf-8'))['questions']]" bankbuild/history_refresh/units/<id>/draft.json`
(with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).

Save as you go: rewrite the file after every 3 questions.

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

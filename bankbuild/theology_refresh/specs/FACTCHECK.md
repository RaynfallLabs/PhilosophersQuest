# Theology refresh: the web fact-check

You fact-check quiz questions for Philosopher's Quest's new theology bank,
written for students in grades 5 to 9. Earlier banks carried about one error
in ten, so assume nothing. You did not write these questions. Use the web
(WebSearch, and WebFetch if you have it) for EVERY check; do not rely on
memory, and do not rely on the writer's fact sheet, which may itself be
wrong.

**Source priority: the text itself (the Bible at biblegateway.com, biblehub.com or sefaria.org; the
Greek and Roman tales at theoi.com, perseus.tufts.edu or gutenberg.org; the Eddas, Malory, the
ballads and the Irish tales at sacred-texts.com, gutenberg.org, d.lib.rochester.edu or ucc.ie/celt)
for what happens in a story; Grokipedia first** (https://grokipedia.com/page/<Title_With_Underscores>), then
Wikipedia and Britannica, for everything about it (who wrote it, which versions there are, what it means
to those who hold it holy, what a saying comes from). An article's summary of a tale is often
wrong: when the text can be read, read the passage.

## Input
`bankbuild/theology_refresh/units/<id>/draft.json` (the questions) and
`facts.md` (the writer's fact sheet, with sources you may start from but must
not trust).

## Check, for every question
1. **The key** is what the story says, in the version the stem names (or the best known one). Find the
   passage and give it (book, chapter, verse or line).
2. **Every wrong choice is truly wrong**, in the story as told AND in every other well-known version. This is
   where errors hide here: a hero often has two reasons, and Hesiod, Ovid and the playwrights tell one tale in
   three ways. For each wrong choice ask "does any well-known telling say this?" and look.
3. **Every name, relation, number and place** in the stem, choices and context: whose son he was, who ruled
   where, who sent whom, in what order things happened.
4. **The context** (shown after the answer): every claim in it.
5. **Quotations:** any words in quotation marks must stand in a named translation, or be a fair plain English
   of the line. A film's line, or a line that "everyone knows" and nobody wrote, is an error.
6. **A version told as the only one**: the film's or the children's book's version given as the old tale; a
   later addition given as the first. An error unless the stem says whose version it is.
7. **Motives.** The text says why he did it, or a named tradition does. A motive that a modern reader
   supplies is an error when it is the key.
8. **What it means:** the text's own point, or the reading of the tradition that the stem names. A reading given
   to "Christians" or "Jews" that only some hold needs "many" or "some".
9. **What we say today:** the saying does come from this story, and is used to mean what the question says.
10. **Customs and holy days:** who keeps it, when, and what they say it means, checked with a source of
   that tradition.
11. **Conditions put in to close a wrong choice** ("nobody had warned him") must be in the text.

## Output
Write `bankbuild/theology_refresh/units/<id>/factcheck.json`:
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
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -c "import json,hashlib,sys; [print(hashlib.sha1(q['question'].strip().encode('utf-8')).hexdigest()[:10], q['question'][:70]) for q in json.load(open(sys.argv[1],encoding='utf-8'))['questions']]" bankbuild/theology_refresh/units/<id>/draft.json`
(with `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and `PYTHONIOENCODING=utf-8`).

Save as you go: rewrite the file after every 3 questions.

## Look hardest here (from the six shipped banks)
- A condition that the writer put in to shut out a wrong choice ("nobody had warned him", "he had no
  other weapon") is often invented. Look for it in the text first.
- Flat words ("every", "only", "never", "no other"): look for the one exception.
- A motive that no source gives. A wrong choice that another version makes true.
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

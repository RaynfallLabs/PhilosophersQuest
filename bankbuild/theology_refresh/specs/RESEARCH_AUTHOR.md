# Theology refresh: research and author one unit

You build ONE unit of the new theology quiz bank for Philosopher's Quest, a
Pygame roguelike where every action is a quiz question (the theology bank is
asked when the hero prays: the first question is 5th grade, and each right
answer brings a harder one; untimed). **Each tier is a school grade: T1 = 5th
grade, T2 = 6th, T3 = 7th, T4 = 8th, T5 = 9th.** Your unit sits in ONE tier.
Your brief names it: its id, title, tier, strand (Bible, saints, Greek, Norse,
Irish, legend), shape (a STORY, a MEANING, a LEGACY or a TELLER), its scope,
what is NOT here, and the old-bank topics you may quarry.

Read first (once): `bankbuild/theology_refresh/config.json` (the goal, rulings,
detail rule, tiers, voice, framing and lanes) and `docs/quiz/HOUSE_VOICE.md`
(the Chronicler voice).

## THE GREAT STORY, NOT THE MINUTE DETAIL (Brandon, 2026-12-31; the first law of this bank)
"We need ALL the great Bible stories, and not the minute details from those stories."
He says it of the Bible; it holds for every tradition. The old bank asked for the name of
the valley where David fought, the number of cheeses he carried, and the Greek name of the
Samaritan's coin, and never asked why a boy went out when an army would not.
- **The retelling test.** A man who loves this story tells it well at a campfire. If he could
  leave the fact out, or get it wrong, and nobody would say that he had told it badly, it is a
  minute detail and is NEVER the key. It may stand in the stem as color.
- **What the key may be:** what someone did at the turn of the story; why he did it; what he
  wanted, feared or had got wrong; what it cost and what came of it; what the story teaches;
  what we say or do today because of it; at T1 and T2 a name that every educated person knows.
- **Wrong choices are never told apart by a detail either.** "He cut off the giant's head with
  the giant's own sword" beside "with his own sword" is a detail question in disguise.
- **When the lesson has only one or two stories,** do not go down into it for your tenth
  question. Go round it: what each person in it wanted; what the others said to him; what he was
  offered and refused; what he did afterward; what the story is told to show; where it lives on.
- For each question write in `facts.md` one line: "In the retelling: <the sentence of the story that this
  asks about>". If the sentence would not be in a two-minute telling, change the question.

## Step 1: research, then write the fact sheet
Write `bankbuild/theology_refresh/units/<id>/facts.md`.
- **Read the story itself first**, whole, in a good translation, before any article on it.
  Begin the sheet with the story in 150 to 300 of your own words, turn by turn.
- Number every fact: `F1`, `F2`, ... One fact per line, in plain words, then where it stands in the
  text (book, chapter and verse or line) and the URL. Aim for 16-22 facts.
- **Sources: the text itself, and Grokipedia FIRST for everything about it**
  (https://grokipedia.com/page/<Title_With_Underscores>), then Wikipedia and Britannica. Texts
  free to all: the Bible at biblegateway.com, biblehub.com or sefaria.org; Homer, Hesiod, Ovid,
  Apollodorus and the playwrights at theoi.com, perseus.tufts.edu or gutenberg.org; the Eddas at
  sacred-texts.com, voluspa.org or gutenberg.org; Malory and the ballads of Robin Hood at
  gutenberg.org, sacred-texts.com or d.lib.rochester.edu; the Irish tales at ucc.ie/celt or
  sacred-texts.com; the Golden Legend at sourcebooks.fordham.edu.
- **VERSIONS.** Most of these tales come down in several forms, and the film is another. Note each
  place where a well-known version differs (who sent the Sphinx; box or jar; whether Arthur's
  sword in the stone is Excalibur). Tell the best known version. If another version would make your
  key wrong or a wrong choice right, say in the stem whose version it is, or ask something else.
- A quotation is copied from a named translation that is free to use (the King James Version or the World
  English Bible, Butler's or Murray's Homer, Brodeur's or Anderson's Edda), kept short, and is
  worth its place. Better a plain retelling than a line a 5th grader cannot read.
- What a story MEANS needs a source too: the text's own words, or a named tradition ("Christians
  read it as", "Jewish teachers read it as"), or a standard reference work.
- Note the MISTAKES a student of this grade makes about the story (what the film changed; which
  hero did what; the moral that everyone supposes it has). They are the best wrong choices.
- If you quarry an old-bank topic, read it with a short Python script from
  `data/questions/theology.json` (filter by `topic`; its card is in
  `data/question_contexts/theology.json`). Treat every old fact as UNVERIFIED, and most of its
  questions as minute details.

## Step 2: author the questions
Write `bankbuild/theology_refresh/units/<id>/draft.json`:
```json
{"unit": "<id>",
 "questions": [
  {"tier": 1, "topic": "<id>", "strand": "<the unit's strand>",
   "question": "<the stem>",
   "answer": "<the keyed choice, copied exactly>",
   "choices": ["<four choices, the answer among them>", "...", "...", "..."],
   "context": "<1-3 sentences shown after the answer>",
   "facts": ["F3"],
   "twin": "<only for a shared core fact: bank:stem hash>",
   "grade_note": "<one line: why a student of this grade should know this>"}
 ]}
```
Write the number of questions your brief asks for, each on a DIFFERENT turn, reason or
meaning, together covering the scope. **Never key the same answer twice in a unit.**

**The core first.** The scope names THE CORE. Ask every item of it. A unit on David that
asks about his harp and never how he beat the giant has failed.

**THE WHOLE SCENE (Brandon, 2026-12-25; this rule outranks every rule below it).** He read
two questions of an earlier pilot that had passed every check and called them "POOR, because they
don't give all the necessary context. You need to make sure the reader understands the context
around the scenario." Write each stem for a sharp kid who has never been inside a church or a
synagogue and has never opened a book of myths, and who will not fill a gap for you:
- WHO these people are and what they are to each other. A prophet, a Philistine, a Samaritan, a
  giant of the Norse tales, a vestal, a squire: say what he is in half a clause.
- WHAT EACH ONE KNOWS, and what he does not. Most turns hang on it (Oedipus did not know that
  he had been a foundling; the giants did not know that the bride was Thor).
- THE CUSTOM OR THE LAW that makes the deed matter: what a first son was owed, why nobody would eat
  with a tax collector, what a host owed a guest, what an oath bound a man to.
- WHAT THE MAGIC THING DOES, and what it cannot do.
- WHAT HAS HAPPENED SO FAR, in order, and what each one wanted.
- THE OTHER EXPLANATIONS CLOSED. Ask what else a sensible reader would think (he was a coward; he had
  been bribed; the god had forbidden it) and give the fact of the story that rules it out.
- THE REAL QUESTION. Read your answer and ask "but why?" If that question matters more
  than yours, put your answer in the stem and key the reason.
- NOT A GUESS AT A FACT. Where the key is a fact that nobody could reason to from the scene, and that
  is not famous, tell the fact and ask what it shows or what came of it.
Hiding what the reader needs is not difficulty. The difficulty is in the story.
A scene reader who has no key reads your stems next. Each one where he can picture another scene
comes back. **The holes such readers find most:**
1. *The key is something the stem never brought up.* Put the thing in the stem; ask what it did.
2. *A wrong choice is wrong only by a fact the reader cannot know.* For EACH wrong choice, put
   your finger on the words of the stem, or on plain sense, that shut it out. If there are none, add
   them or change the choice (but see "the last one standing").
3. *How it was done is missing*: how the giant tricked him, how the thread was used.
4. *The answer only says again what the stem said.*
5. *The key is the very fact that you left out.*
**Do this check in writing.** When the questions are drafted, write `closing.md` in the unit's folder. For
each question: the reason for the key in one "because" sentence, with every fact in it followed by
the words of the stem that give it (or "every child of this grade knows it"); then, for each wrong
choice, the mistake it comes from and the words that make it wrong. Where you cannot copy out any
words, the stem has a hole: mend it before you hand in.

**THE LAST ONE STANDING (the judges' commonest fault).** The stem closes a rival explanation, and then
that very explanation is offered as a wrong choice, so the key is what is left.
- Close the rival explanations in the stem. The whole scene comes first and is never cut to hide a key.
- An explanation that a clause of the stem has closed is then SPENT. Do not offer it. Offer what a
  reader who has read every word, and does not know the story or has missed its point, would still say.
- Test: for each wrong choice, name the MISTAKE it comes from. If all that you can write is "the stem
  says otherwise", change it. At most one choice of the four may fall to a clause of the stem.
- If three good mistakes cannot be found, the question is wrong, not the choices.

**The tier is the grade** (config `tiers`). Clear to that student the first time: plain American
words, one thing asked, one right answer. The limit on length is the CHARACTER budget, stem plus the
four choices: T1 660, T2 770, T3 930, T4 1,100, T5 1,200 (the gate fails over it). Inside it, write
what the question needs to be clear and fair. Never trim a fair stem for a word count.

**The trap of this subject: STORY SENSE.** Everyone knows how tales go: the hero wins, the youngest
is right, the greedy man is sorry, the kind choice is the lesson. If the key is simply the noblest, the
kindest, the cleverest or the most wonderful of the four, a kid who never heard the story picks it.
Build each question in one of these ways, and vary them:
- **THE TURN.** Tell it up to the turn; ask what he did. The wrong choices are what heroes in other
  tales did here, or what anybody would expect, each as bold as the key. The true turn is often stranger.
- **THE REASON.** The deed is in the stem; ask why. The wrong choices are other reasons that such a man
  might well have had.
- **THE SLIP.** What had she overlooked, what did he not know, where did the plan fail?
- **WHAT CAME OF IT.** What did it cost him, who paid, what changed?
- **THE POINT.** What does the story teach, or what did he mean by telling it? The three wrong choices are
  readings that a thoughtful person gives, each of them something a teacher might say.
- **THE NAME** (T1 and T2; at most three a unit): who was he, what was it called, with four names a
  reader mixes up.
- **WHERE IT LIVES ON** (one or two a unit; more in a LEGACY unit): what people mean by "a David and
  Goliath fight"; put the saying to work on a case, and make the wrong choices other sayings' meanings.
- **SIDE BY SIDE** (T4 and T5): two stories told in a few lines each; what do they share, or where do
  they part?

**A PERSON DID IT.** Name who acted, in the active voice. They/them is ONLY plural: every individual is
he, she or it, gods and monsters too.

**Dates.** A plain date is never the key.

**ONE PLANE (config `framing`; the gate checks some of it).** The same voice for every tradition. Say whose
story it is in one light clause ("In the Bible,", "The Greeks told", "In the Norse tales"). Never "myth" for
one and "history" for another, never "supposedly". "God" for the God of the Bible, "the god Apollo" for the rest.
"Jesus", never "the Lord", "the Savior" or bare "Christ". Nothing is "fulfilled". What a story means to
those who hold it holy is said as theirs: "Christians say", "Jews keep the day to remember". The death of
Jesus is told as the Gospels tell it, and never laid on a people. Dark things are told plainly and without gore.

**The voice (the Chronicler; the gate lints it).** Third person, the story in the past tense, a meaning or a
custom in the present. Lead with the person or the scene, never the date. No exclamation marks. At most
one dash (prefer none). No "Which of the following", "Imagine", "Picture", "Did you know", "Here is", hype words
or capitals for stress. One short question sentence at the end, ending in "?", of 30 words at most.

**American spelling** (the gate checks it): color, neighbor, gray, plow, traveled, armor. A proper name keeps
its own spelling. A quotation keeps its words but takes American spelling.

**Choices (where most questions fail).**
- All four are the same kind of thing (four deeds, four reasons, four readings, four names), parallel and
  of similar length. The answer is never the longest, the only specific one, or the only kind one.
- Wrong choices are real mistakes about the story, or what another tale does. Never a joke, never "all of
  the above", never a sneer at a faith.
- All four stay LIVE given everything the stem says.
- Exactly one is right. In a story a second reason is often ALSO true (David trusted God, and he had also
  beaten a lion). Narrow the question, or change the choice.

**The tells (the gate and a hostile judge both look for them).**
- The stem prints the answer, or shares a word with the answer and no wrong choice. Synonyms and opposites count.
- RESTATEMENT: the stem describes the deed and the answer renames it.
- MORAL TELL: the only humble, brave, merciful or faithful choice among the four. Give the key rivals that are
  just as good: three other virtues, three other mercies.
- WONDER TELL: the only miracle among three plain things, or the only plain thing among three miracles.
- FAITH TELL: the only choice that names God. A player learns to take it. In a Bible unit, have God in two or three
  of the choices, or in none.
- ABSOLUTES in the wrong choices against "many" in the key.
- A HALF-TRUE CHOICE saved by one word: that is two right answers.
- EACH QUESTION IS ASKED ALONE. Read every stem as if no other existed.

In a unit: no more than TWO keys of the same shape. At T1, at most three proper names in a stem. Whatever your own
self-check calls weakest is REWRITTEN before you hand the unit in.

**Context** (shown after the player answers): 1-3 sentences in this grade's words saying what happened next, why the
answer is right, or why the tempting wrong choice is wrong. The place for a good detail. No URLs, no
"Source:", no quiz talk, no sermon.

**Lanes** (config `lanes`). Your brief's overlap file lists what the other banks already ask, each with its stem
hash: never key a fact another bank keys, nor a fact another bank gives in its stem. The one exception is a
SHARED CORE FACT: at most two a unit, with its `twin`.

**Accuracy.** Every key, every wrong choice (truly wrong, in every well-known version), every name and quotation
comes from your fact sheet. No invented scene, no invented motive: if the text does not say why he did it, do not
key a why. "Many readers say" is not "the story says".

## Step 3: gate and self-check
From the repo root run:
`C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe -m bankbuild.theology_refresh.gates <id>`
(with the environment variables `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and
`PYTHONIOENCODING=utf-8`). Fix every FAIL and re-run until there are none. WARN
lines are worth a look (word counts are only ever a warning); FLAG lines are
possible tells for the judge: read each and fix any that is real.

**Write the check down (required).** End `facts.md` with a section
`## Self-check`: one table row for each question, with
(0) every "who is he?", "why did he not just ...?" and "how does that work?" that the stem leaves
open to a reader who knows none of these stories, and every other explanation that would fit (write
these from the stem ALONE, before you look at the choices; "none" needs the clause that closes each);
(a) what a bright 12-year-old who has never heard the story would guess from the stem and the four
choices, the key covered, and why (story sense?);
(b) write each wrong choice into the stem as a sentence, one at a time, against every clause in it, and
say whether anything contradicts it ("none" for the whole table is the sign of a check not done);
(c) what the key has that no wrong choice has: a word it shares with the stem, or a synonym or an
opposite of one, a kind of its own, the only kind, brave or miraculous one, the only one with God in it;
(d) for each wrong choice, the real mistake behind it, and why it is false in every well-known version;
(e) the retelling test: the sentence of a two-minute telling that this question asks about.
If (0) leaves anything open, (a) is the key by story sense, (b) lists two or more, (c) lists anything, (d) cannot
say why a choice is false, or (e) has no sentence, rewrite the question before you hand in.
Fix what fails. Then re-run the gate.

## Lessons of this bank's own pilot (2026-12-31)
The judge sent back 42 of the first 50 drafts, and the blind reader could not follow 19. Four causes:
- **The stem names the answer.** "Everyone who lives long enough to meet her" is old age; "a holy thing, laid
  on her as part of the wedding" is a blessing. Read the stem alone: if its words spell the key, move that fact to the
  context, or tell the fact and ask the next thing (why he waited, how he got it back).
- **The fact that makes the key right comes only in the context.** The player reads that too late. The person,
  the place or the belief that the answer hangs on stands in the stem (where Oedipus killed the old man; that
  Gareth had a brother at the king's side; that people thought God helped the side in the right).
- **Wrong choices with nothing behind them in the scene.** Each one takes up something the stem tells, and is what a
  thoughtful reader might really say. Then something in the stem or the tale settles it.
- **Every stem opening alike.** Say whose story it is once, lightly, and vary where the clause stands.

## Lessons of the first twelve lessons of the full build (2026-12-31)
The judge still sent back three drafts in four, and nearly all for two faults that pull against each other. Test every
question for BOTH before you hand in.
- **The stem builds the key, so nobody needs the story** (the commonest). Herod "had not been born a king" and hears of one
  "born King": of course he fears for his throne. A prayer about the men who are killing him: of course he asks God to
  forgive them. The remedy is always the same: TELL that half in the stem, and ask the next great thing. (He asked God to
  forgive them, and gave a reason: what reason? Herod asked the priests where the promised king was to be born: where?)
- **The key comes from nowhere** (the blind reader's commonest). Why did people hate Hades? "No prayer ever moved him", but
  the stem never showed anyone praying to him. Why take off his sandals? The stem never said that people bared their feet to
  show respect. Why did it matter that the one who came back was a foreigner? The stem never said how the two peoples
  felt. Under each key, write the ONE clause of the stem that points toward it without saying it. Where there is
  none, put in the custom, the motive or the nature of the person that the deed hangs on.
- **Three rivals from the scene.** Each wrong choice must be a thing that THIS person, in THIS scene, might have done or
  meant. If a kid can cross out two of them from the stem alone, change those two.
- **One question must not answer another.** Both can come up in the same game: the stem of one may not tell the key of
  another in the unit.
- **The key stops one step short.** The gods all laughed at the tied wolf "except the one whose hand was in his mouth": every
  reader now wants to know if he bit it off. Tell the laugh, and ask the hand. If the answer only raises the real
  question, key the real question.
- **Which object, which god, which animal** is a small detail unless the stem says why it had to be that one. (Hermes gave
  Odysseus "something": an herb, a ring, a cup? It changes nothing.) Hook it to a reason, or tell it and ask what came of it.
- **A spent rival.** When a clause of the stem rules out each wrong choice in turn, the key is what is left, and nobody
  needs the story. Change the choice, and take the clause out again.
- **Do not ask "who was he?" when the stem holds nothing that tells one name from the next.** Who taught Cu Chulainn was asked three ways, and blind
  readers could only guess. Tell the name in the stem, and ask what happened or why.
- **When the old book gives no reason, say so in the stem.** "Why did Lot hang back?" and "Why did Jael kill a man at peace with her house?" are the first
  things that a reader asks. Genesis and Judges do not tell. A stem that says "the Bible does not say why" closes the question; a stem that is silent leaves
  the reader hunting for a reason among the choices.
- **Never carry a person through two sentences and then drop that person.** If the man with Saul's crown stands in the stem, the question is about him, or he goes.
- **For a Bible story, look for each wrong choice in the later Jewish and Christian tellings too** (the Greek Esther, Josephus, the Talmud and the Midrash,
  Rashi, the old commentaries). Haman's charge that the Jews paid no taxes, and Nathan's story as a reminder of David's poor days, were both offered as
  wrong, and both are old and honored readings.
- **A wrong choice must not be true in another scene of the same book.** In the lessons on Jesus, half of the wrong choices were things that he says or does
  elsewhere in the Gospels (he washes feet, he turns water into wine, he asks God to forgive his killers). A child who knows the book would pick them, and be
  right about the book. Search the whole book for each wrong choice before you use it.
- **When the better-known half of a scene is easy to guess from the scene itself, tell it, and ask what happened next.** The stem that tells half and then asks
  for that same half is the commonest fault in the Bible lessons: the ruined city, the perfume for a burial, the teacher who washes feet. Tell why he washed
  them, and ask what Peter said then.
- **Choices that answer the same question in the same shape.** If the scene is a charge, all four are charges; if it is a fear, four fears; if it is a small
  sound after great ones, four small things. The one of its own kind is the key, and everyone sees it.
- **When a key names a motive, the stem must show that motive at work.** Gareth wanted to find out who would be his friend, and the stem spoke only of
  those who laughed at him, so four motives fitted. One clause on the two knights who were kind to him decides it.

## Lessons of the six shipped banks
- **Do not say more than the source.** A flat word where the text says less ("every", "only", "never"); a
  motive that the text does not give; a later version told as the first.
- **A condition put in to shut out a wrong choice is often invented.** In a told story it must be in the
  text. If it is not, change the wrong choice instead.
- **A wrong choice that the stem never shuts out** is the fault that readers find last. Read each one as if
  it were true.
- Never tell of "a trick" or "a problem" without saying what it was.
- Never close with "What did he argue?" right after telling what he held.

## Rules
- Do NOT spawn any sub-agents or workflows; do all the work in this agent.
- Read the web with WebSearch and WebFetch only: do not download files to disk,
  install packages, or run code on downloaded content.
- Scratch files: put your unit id at the start of every scratch file name, so
  two agents never overwrite each other.
- Never delete or overwrite a path you did not create. Write only inside
  `bankbuild/theology_refresh/units/<id>/`.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME, and never run
  Python with a changed environment except `PYTHON_MANAGER_AUTOMATIC_INSTALL=false`
  and `PYTHONIOENCODING=utf-8`. Python is
  `C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe`.
  Do not run pytest. Do not touch git.
- JSON must parse: write it with Python (json.dump with ensure_ascii=False) if
  quoting gets tangled.
- If the Windows console shows odd characters, that is the console, not the file.

Your final message (under 150 words): the number of facts and questions, the mix of
question kinds, the gate's last summary line, any `twin` you used, and anything you
could not source or were unsure of.

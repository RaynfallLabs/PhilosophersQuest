"""Scratch builder for paleys-watch-and-the-problem-of-evil/draft.json (made by the research author)."""
import json
import pathlib

UID = "paleys-watch-and-the-problem-of-evil"
HERE = pathlib.Path(__file__).resolve().parent


def q(strand, question, answer, choices, context, facts, grade_note):
    assert answer in choices, answer
    assert len(choices) == 4 and len(set(choices)) == 4, choices
    return {
        "tier": 4,
        "topic": UID,
        "strand": strand,
        "question": question,
        "answer": answer,
        "choices": choices,
        "context": context,
        "facts": facts,
        "grade_note": grade_note,
    }


QS = [
    q(
        "words",
        "'In crossing a heath, suppose I pitched my foot against a stone, and were asked how the stone came to be there; "
        "I might possibly answer, that, for any thing I knew to the contrary, it had lain there for ever.' One writer opened "
        "a book with these words, then supposed that he had found a watch upon the ground instead. Who wrote it?",
        "William Paley",
        ["William Paley", "Isaac Newton", "Thomas Paine", "David Hume"],
        "William Paley, an English clergyman, opened Natural Theology (1802) with it: a stone might have lain there forever, "
        "but a watch's parts are 'framed and put together for a purpose', so it must have had a maker, and living things show "
        "the same marks of design. Newton had argued for an intelligent maker of the solar system in the Principia (1713), "
        "and Paine called creation 'the Bible of the deist'.",
        ["F9", "F10", "F1", "F37"],
        "8th-grade readers meet the argument from design through Paley's watch on the heath; knowing who wrote it is the first step.",
    ),
    q(
        "ideas",
        "'The world plainly resembles more an animal or a vegetable, than it does a watch or a knitting-loom,' says Philo, "
        "the doubter in David Hume's Dialogues Concerning Natural Religion. What did Philo conclude about the world's cause?",
        "It more likely resembles the birth and growth of living things than a planning mind",
        [
            "It more likely resembles the birth and growth of living things than a planning mind",
            "Even a thing that can breed its own kind still needs a designer behind it",
            "A divine craftsman made it as one living creature, with a soul and a mind",
            "No god or man made it; it always was, and is, an ever-living fire",
        ],
        "In Part VII Philo argues that 'the cause of the former is generation or vegetation': the world's order more likely "
        "came the way plants and animals come from seeds and parents than from a mind's plan. Paley later answered that a "
        "watch able to make copies of itself would only raise our wonder at its maker, and Plato's Timaeus had pictured the "
        "world as one living creature shaped by a divine craftsman.",
        ["F16", "F11", "F32", "F33"],
        "An 8th-grader can follow an argument by analogy and see how Philo turns the watch comparison around.",
    ),
    q(
        "ideas",
        "William Paley wrote at length about the human eye in his book Natural Theology. What did he argue about it?",
        "It was made for seeing as surely as a telescope was made to help sight",
        [
            "It was made for seeing as surely as a telescope was made to help sight",
            "It could have been built up by many small steps, each useful to its owner",
            "It was not made for seeing; seeing began only because there were eyes",
            "It was given so that people could watch the heavens and learn number",
        ],
        "'There is precisely the same proof that the eye was made for vision, as there is that the telescope was made for "
        "assisting it,' Paley wrote in chapter 3. Charles Darwin, who had studied Paley at Cambridge, answered in On the "
        "Origin of Species (1859) that natural selection could have built the eye through many small steps, each "
        "useful to its owner; the Roman poet Lucretius had denied long before that eyes were made for seeing at all.",
        ["F12", "F35", "F34", "F32"],
        "8th-grade science and history both meet the eye as the classic case in the design debate.",
    ),
    q(
        "lives",
        "David Hume's name as an unbeliever stirred opposition when he sought a chair of philosophy at Edinburgh in 1745, "
        "and he did not get it. In the 1750s he began a book in which three speakers argue over what reason can tell of God. "
        "What did he do with it?",
        "Held it back, and made sure it would be printed after his death",
        [
            "Held it back, and made sure it would be printed after his death",
            "Had it printed in Amsterdam under a false city's name",
            "Had it printed under the name of a man who had died",
            "Passed it off as a translation from some foreign doctor",
        ],
        "Friends warned that the Dialogues Concerning Natural Religion would bring trouble, so Hume kept revising them for "
        "about 25 years without publishing, and as he was dying he arranged for his nephew to see them printed; they came "
        "out three years after his death with no author's name. The false city was the trick used for Spinoza's Theological-Political Treatise, the "
        "dead man's name d'Holbach's, and the foreign doctor Voltaire's for Candide.",
        ["F3", "F4", "F39"],
        "Ties a fact of Hume's life to what it led to, as 8th-grade history does with the dangers of free thought in his age.",
    ),
    q(
        "lives",
        "David Hume's Dialogues Concerning Natural Religion and William Paley's Natural Theology are often taught side by "
        "side, one book arguing for design and the other doubting it. Which came first?",
        "Hume's; Paley had read it and named it in his own book",
        [
            "Hume's; Paley had read it and named it in his own book",
            "Paley's; Hume wrote his Dialogues to answer it",
            "Hume's; but Paley never saw it and named no critic",
            "Paley's; but Hume died before he could finish a reply",
        ],
        "Hume's Dialogues were printed in 1779; Paley's book came 23 years later and, in chapter 26, took issue with "
        "'Mr. Hume' and his dialogues over whether idleness is simply bad. So Paley wrote with Philo's "
        "doubts before him, though he answered them mostly by gathering example after example of design rather than point "
        "by point.",
        ["F4", "F14", "F40"],
        "Putting two famous books in the right order, and seeing who could answer whom, is the kind of timeline 8th-grade history asks for.",
    ),
    q(
        "words",
        "One philosopher of the 1700s had a speaker in his book suggest that the world, for all anyone knows, 'was only the "
        "first rude essay of some infant deity, who afterwards abandoned it, ashamed of his lame performance.' Who wrote it?",
        "David Hume",
        ["David Hume", "Voltaire", "Denis Diderot", "Jean-Jacques Rousseau"],
        "Philo says it in Part V of Hume's Dialogues: judged like a human work, the world might be the work of many gods, of "
        "a beginner, or of an old god in his dotage, so design alone cannot prove one perfect God. Yet in Part XII the same "
        "Philo grants that 'the cause or causes of order in the universe probably bear some remote analogy to human "
        "intelligence'.",
        ["F17", "F18", "F5", "F38"],
        "8th-graders can recognize the doubter's most memorable image and tie it to its author.",
    ),
    q(
        "how",
        "A god who could stop evil but will not is not good, and one who would but cannot is not mighty: David Hume's Philo "
        "calls this one of 'Epicurus's old questions', and it is still often credited to Epicurus. "
        "On what does that link to Epicurus rest?",
        "A Christian writer who set the argument down as Epicurus's, in order to answer it",
        [
            "A Christian writer who set the argument down as Epicurus's, in order to answer it",
            "A letter of Epicurus's own, copied into Diogenes Laertius's Lives of the philosophers",
            "A follower's summary of Epicurus's teaching, carved on a wall in Asia Minor",
            "A charred scroll of Epicurus's, found in a library buried by Vesuvius",
        ],
        "Lactantius, a Christian teacher of Latin rhetoric, gave the argument as Epicurus's about 313 in On the Anger of God, "
        "chapter 13, and replied that God allows evils because knowing them teaches wisdom. No surviving writing of Epicurus "
        "contains it, some scholars think it came from a sceptic such as Carneades, and the oldest version that survives "
        "is in the sceptic Sextus Empiricus, not in Epicurus.",
        ["F20", "F22", "F23", "F25"],
        "8th-grade history asks how we know what an ancient writer said; this is a case where the trail runs through one later source.",
    ),
    q(
        "ideas",
        "A famous puzzle about how gods who are good and mighty can allow evil is often credited to Epicurus. "
        "What did Epicurus himself teach about the gods?",
        "They live in untroubled bliss and take no part in the world's affairs",
        [
            "They live in untroubled bliss and take no part in the world's affairs",
            "A clever man made them up to frighten people out of secret wrongdoing",
            "They care for small things as well as great, and see that justice is done",
            "They were first the sun, rivers, bread and wine, things useful to life",
        ],
        "Epicurus wrote 'there are gods', but held that a blessed being 'has no trouble himself and brings no trouble upon any "
        "other being', so the gods neither punish nor reward. The made-up gods come from the Sisyphus play credited to "
        "Critias, the caring gods from Plato's Laws, and the useful things from Prodicus of Ceos.",
        ["F24", "F36"],
        "Sets the real Epicurus against the puzzle credited to him, a distinction an 8th-grader can hold.",
    ),
    q(
        "words",
        "William Paley, Lactantius, Alexander Pope and Augustine of Hippo each wrote a line about evil in a world made by "
        "a good God. Which line did Paley write?",
        "Teeth are contrived to eat, not to ache.",
        [
            "Teeth are contrived to eat, not to ache.",
            "All partial evil, universal good.",
            "We have greater need of wisdom on account of evils.",
            "For what is that which we call evil but the absence of good?",
        ],
        "Paley wrote it in Natural Theology, chapter 26: evil exists, but 'is never, that we can perceive, the object of "
        "contrivance'; and the harm people do one another he traced to free will, since 'if you deprive man of his free "
        "agency, you subvert his nature.' Pope's line is from An Essay on Man (1733), Lactantius's from On the Anger of God, "
        "and Augustine's from his Enchiridion.",
        ["F13", "F30", "F22", "F31"],
        "Paley's teeth line is the most quotable short form of his answer to evil, and easy for an 8th-grader to remember.",
    ),
    q(
        "ideas",
        "John Hick, an English philosopher of the 1900s, built an answer to the problem of evil on the teaching of Irenaeus, "
        "a bishop of the second century, and took a phrase for it from a letter by the poet John Keats. What was that answer?",
        "Hardship gives people the chance to grow into good and loving persons",
        [
            "Hardship gives people the chance to grow into good and loving persons",
            "Evil is no thing in itself, only the lack of a good that ought to be there",
            "Evil is the work of a second power, at war with the good God",
            "The evils of this life are set right in other places and a life to come",
        ],
        "In 1819 Keats wrote to his brother that the world is not 'a vale of tears' but 'The vale of Soul-making'; Hick took "
        "the phrase for Evil and the God of Love (1966), holding with Irenaeus that people were made unfinished and grow "
        "through trouble, since courage needs danger and kindness needs someone who suffers. The lack of good is "
        "Augustine's answer, which Hick set his own against, the second power Mani's, and the life to come Demea's in "
        "Hume's Dialogues.",
        ["F26", "F8", "F31", "F29", "F21"],
        "Soul-making is one of the two classic answers to the problem of evil, beside free will, and fits an 8th-grade reader.",
    ),
]

doc = {"unit": UID, "questions": QS}
(HERE / "draft.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(QS), "questions written")

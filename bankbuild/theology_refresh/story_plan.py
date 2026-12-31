"""The theology bank's stories and lessons, in one place. Brandon, 2026-12-31: "we need ALL the great Bible stories, and
not the minute details"; count them first, then add Greek, Norse, Irish/Gael, and Arthur and Robin Hood; the Bible 33 to 50%.

  python -m bankbuild.theology_refresh.story_plan          counts, by part and grade
  python -m bankbuild.theology_refresh.story_plan list     every lesson with its stories

A lesson keeps 8 questions. A story gets as many as it has great things to ask: what happened, why, what it means, what we
say today because of it. Never a small detail. `*` marks a story told before that comes back for its meaning.
"""
from __future__ import annotations

import sys
from collections import Counter

PARTS = {'bible': 'Bible', 'saints': 'Saints', 'greek': 'Greek and Roman', 'norse': 'Norse', 'irish': 'Irish and Gaelic',
         'legend': 'Arthur, Robin Hood and other legends'}
KEEP = 8

LESSONS: list[tuple[int, str, str, list[str]]] = [
    # ---------------------------------------------------------------- 5th grade
    (1, 'bible', 'In the Beginning', ['God makes the world', 'Adam and Eve in the garden']),
    (1, 'bible', "Noah's Ark", ['Noah and the flood', 'The rainbow']),
    (1, 'bible', 'Baby Moses and the Burning Bush', ['Moses in the basket', 'The burning bush']),
    (1, 'bible', 'Let My People Go', ['The ten plagues', 'The first Passover', 'The parting of the Red Sea']),
    (1, 'bible', 'David and Goliath', ['David the shepherd is chosen', 'David and Goliath']),
    (1, 'bible', "Daniel in the Lions' Den", ["Daniel in the lions' den", 'The fiery furnace']),
    (1, 'bible', 'Jonah and the Great Fish', ['Jonah and the great fish', 'Nineveh is spared']),
    (1, 'bible', 'The First Christmas', ['Gabriel and Mary', 'The birth in Bethlehem and the shepherds', 'The wise men, Herod and the flight to Egypt']),
    (1, 'bible', 'The Wonders of Jesus', ['Water into wine', 'Feeding the five thousand', 'Calming the storm and walking on the water', 'Healing the blind, the lame and the lepers', "Jairus's daughter", 'Lazarus is raised']),
    (1, 'bible', 'The First Easter', ['Palm Sunday', 'The crucifixion', 'The empty tomb']),
    (1, 'saints', 'Saint Nicholas, Saint George and Saint Christopher', ['Nicholas and the gold in the night', 'George and the dragon', 'Christopher and the child', 'Martin divides his cloak']),
    (1, 'greek', 'Zeus and His Family', ['Zeus, Hera, Poseidon and Hades', 'How Zeus beat the Titans']),
    (1, 'greek', 'Athena, Apollo and the Other Gods', ['Athena', 'Apollo and Artemis', 'Hermes, Ares, Aphrodite, Hephaestus', 'Athens chooses the olive']),
    (1, 'greek', 'Prometheus and Pandora', ['Prometheus steals fire', "Pandora's box"]),
    (1, 'greek', 'The Labors of Hercules', ['Why Hercules had to serve', 'The lion, the Hydra, the stables, Atlas and Cerberus']),
    (1, 'greek', 'Perseus and Medusa', ['Perseus and Medusa', 'Andromeda and the sea monster', 'Pegasus']),
    (1, 'greek', 'King Midas and Icarus', ['The golden touch', 'Daedalus and Icarus']),
    (1, 'greek', 'Theseus and the Minotaur', ['The maze and the thread', 'The black sail']),
    (1, 'norse', 'Odin and the Nine Worlds', ['The world tree and its worlds', 'Odin gives an eye for wisdom', "Odin's ravens"]),
    (1, 'norse', 'Thor and His Hammer', ['Thor, god of thunder', 'How the hammer was made', "Thor's goats"]),
    (1, 'norse', 'Loki the Trickster', ["Sif's golden hair", 'The wall of Asgard and the eight-legged horse', "Loki's children"]),
    (1, 'irish', 'Finn, the Giants and Saint Patrick', ['Finn and the salmon of wisdom', "The Giant's Causeway", 'Patrick, the slave who came back']),
    (1, 'legend', 'The Sword in the Stone', ['The sword in the stone', 'Merlin', 'Excalibur and the Lady of the Lake']),
    (1, 'legend', 'The Knights of the Round Table', ['The Round Table', 'What a knight swore']),
    (1, 'legend', 'Robin Hood', ['Robin Hood of Sherwood', 'The Sheriff of Nottingham', 'The golden arrow']),
    # ---------------------------------------------------------------- 6th grade
    (2, 'bible', 'Cain, Abel and the Tower of Babel', ['Cain and Abel', 'The Tower of Babel']),
    (2, 'bible', 'Abraham and Sarah', ['Abraham leaves home', 'The promise, and Sarah laughs', 'Hagar and Ishmael', 'Rebekah at the well']),
    (2, 'bible', 'Jacob and Esau', ['The birthright and the blessing', "Jacob's ladder", 'Jacob, Leah and Rachel', 'Jacob wrestles, and the brothers meet']),
    (2, 'bible', 'Joseph and His Brothers', ['The coat and the pit', "Pharaoh's dreams", 'Joseph forgives his brothers']),
    (2, 'bible', 'The Ten Commandments', ['Manna in the desert', 'The Ten Commandments', 'The golden calf']),
    (2, 'bible', 'The Walls of Jericho', ['Rahab hides the spies', 'The walls of Jericho', 'The sun stands still']),
    (2, 'bible', 'Samson and Delilah', ['Samson and the lion', 'Samson and Delilah', 'The pillars']),
    (2, 'bible', 'Ruth and Samuel', ['Ruth and Naomi', 'Hannah and the boy Samuel', 'The ark is captured']),
    (2, 'bible', 'Wise King Solomon', ['Solomon asks for wisdom', 'The two mothers', 'The Temple', 'The Queen of Sheba']),
    (2, 'bible', 'Jesus Begins', ['Jesus at twelve in the Temple', 'John baptizes Jesus', 'The three temptations', 'The fishermen called', 'Herod, the dance and the death of John']),
    (2, 'bible', 'The Good Samaritan and the Prodigal Son', ['The Good Samaritan', 'The Prodigal Son', 'The lost sheep']),
    (2, 'greek', 'How the Trojan War Began', ['The golden apple', 'The judgment of Paris', 'Helen and the thousand ships']),
    (2, 'greek', 'The Rage of Achilles', ['Achilles and his heel', 'The quarrel with Agamemnon', 'Patroclus and Hector']),
    (2, 'greek', 'The Trojan Horse', ['The wooden horse', 'Cassandra and Laocoön, not believed']),
    (2, 'greek', 'Odysseus and the Monsters', ['The Cyclops', 'Circe', 'The Sirens', 'Scylla and Charybdis']),
    (2, 'greek', 'Odysseus Comes Home', ['Penelope and her loom', 'The old dog', 'The great bow']),
    (2, 'greek', 'Persephone and the Land of the Dead', ['Persephone and the seasons', 'Charon, Cerberus and the Styx']),
    (2, 'greek', 'Jason and the Golden Fleece', ['The Argo', 'Medea helps Jason', 'What Medea did next']),
    (2, 'norse', 'Thor Among the Giants', ['Utgard-Loki and his three tests', "Thor dresses as a bride", 'Thor fishes for the serpent']),
    (2, 'norse', 'The Wolf Fenrir', ['The ribbon that held the wolf', "Tyr's hand"]),
    (2, 'norse', "Idunn's Apples", ["Idunn's apples are stolen", 'Skadi chooses a husband by his feet', 'Freyja and Freyr']),
    (2, 'irish', 'Cu Chulainn, the Hound of Ulster', ['How he got his name', 'He holds the ford alone', 'He dies standing']),
    (2, 'legend', 'Gawain and the Green Knight', ['The beheading game', 'The green sash']),
    (2, 'legend', "Robin Hood's Merry Men", ['Little John on the bridge', 'Friar Tuck', 'Maid Marian', 'King Richard in disguise']),
    (2, 'legend', "Merlin, Morgan and the Kitchen Boy", ['Morgan le Fay', 'Merlin is trapped', 'Gareth the kitchen boy']),
    # ---------------------------------------------------------------- 7th grade
    (3, 'bible', "Lot's Wife and Abraham's Hardest Test", ["Sodom and Lot's wife", 'The binding of Isaac']),
    (3, 'bible', 'Deborah, Gideon and the Judges', ['Deborah and Jael', "Gideon's three hundred", "Jephthah's vow"]),
    (3, 'bible', 'Saul, Jonathan and David', ['Israel asks for a king', "Saul's jealousy", 'David and Jonathan', 'David spares Saul', 'Saul and the woman of Endor']),
    (3, 'bible', 'King David and His Sins', ['David and Bathsheba', "Nathan's story of the lamb", 'Absalom']),
    (3, 'bible', 'Elijah and Elisha', ['Elijah and the ravens', 'The contest on Mount Carmel', 'The still small voice', "Naboth's vineyard", 'The chariot of fire', 'Naaman washes in the Jordan']),
    (3, 'bible', 'Queen Esther', ['Esther becomes queen and hides who she is', 'Haman and his gallows', 'Esther saves her people']),
    (3, 'bible', 'By the Rivers of Babylon', ['Jeremiah and the fall of Jerusalem', "The king's dream of the statue", 'The writing on the wall', 'Nehemiah rebuilds the wall']),
    (3, 'bible', 'People Who Met Jesus', ['The woman at the well', 'Zacchaeus in the tree', 'Mary and Martha', 'The man through the roof', 'The Transfiguration on the mountain', 'The rich young man', "The widow's two coins", 'Jesus and the children']),
    (3, 'bible', 'The Last Supper and the Garden', ['The money changers driven out', 'The woman with the perfume', 'The Last Supper', 'He washes their feet', 'The garden and the kiss of Judas', "Peter's denial"]),
    (3, 'bible', 'After Easter', ['The walk to Emmaus', 'Doubting Thomas', 'Peter is asked three times', 'Jesus rises to heaven', 'Pentecost']),
    (3, 'bible', 'The First Christians', ['Stephen is stoned', 'Philip and the Ethiopian', 'Peter and Cornelius', 'Peter freed from prison']),
    (3, 'bible', 'The Road to Damascus', ['Paul on the Damascus road', 'The jail at Philippi', 'Paul in Athens', 'The riot at Ephesus', 'The shipwreck']),
    (3, 'saints', 'The Martyrs', ['Polycarp', 'Perpetua and Felicity', 'Lawrence', 'Sebastian', 'Peter crucified upside down', 'Thomas Becket']),
    (3, 'greek', 'Orpheus, Echo and Narcissus', ['Orpheus and Eurydice', 'Echo and Narcissus', 'Pygmalion']),
    (3, 'greek', 'Arachne, Atalanta and Bellerophon', ['Arachne the weaver', 'Atalanta and the golden apples', 'Bellerophon flies too high', 'Niobe']),
    (3, 'greek', 'Sisyphus and the Punished', ['Sisyphus and his stone', 'Tantalus', 'Ixion and the leaking jars']),
    (3, 'greek', 'Aeneas, Romulus and Remus', ['Aeneas carries his father', 'Dido', 'Romulus and Remus']),
    (3, 'norse', 'The Death of Baldr', ['Baldr and the mistletoe', 'The one who would not weep', 'Loki is bound']),
    (3, 'norse', 'Ragnarok', ['The three winters', 'The last battle', 'The world comes back green']),
    (3, 'norse', 'Sigurd and the Dragon', ['The cursed ring', 'Sigurd kills Fafnir', 'Brynhild in the ring of fire']),
    (3, 'norse', 'Odin Hangs on the Tree', ['Odin wins the runes', 'The mead of poetry', 'Odin the wanderer']),
    (3, 'irish', 'The Children of Lir and the Land of Youth', ['The children of Lir', 'Oisin in the Land of Youth']),
    (3, 'legend', 'Lancelot, Guinevere and the Fall of Camelot', ['Lancelot and Guinevere', 'Mordred and Camlann', 'The sword goes back to the lake']),
    (3, 'legend', 'The Quest for the Holy Grail', ['What the Grail was', 'Perceval does not ask', 'Galahad']),
    (3, 'legend', 'Beowulf', ['Beowulf and Grendel', "Grendel's mother", 'The dragon and Wiglaf']),
    # ---------------------------------------------------------------- 8th grade
    (4, 'bible', 'Forty Years in the Desert', ['The twelve spies', 'Water from the rock', "Balaam's donkey", 'Moses sees the promised land']),
    (4, 'bible', 'The Kingdom Splits in Two', ['Rehoboam and the heavy yoke', 'Jezebel and Jehu', 'Hezekiah and the Assyrian army', 'Josiah and the lost book']),
    (4, 'bible', 'The Prophets', ["Isaiah's swords and plowshares", 'Amos and Micah on justice', "Ezekiel's dry bones", 'What a prophet was']),
    (4, 'bible', 'Psalms, Proverbs and a Time for Everything', ['The Lord is my shepherd', 'The proverbs', 'A time for everything']),
    (4, 'bible', 'The Maccabees, Judith and Tobit', ['Judah Maccabee and the first Hanukkah', 'Judith', 'Tobit and the angel']),
    (4, 'bible', 'The Sermon on the Mount', ['The Beatitudes', 'The Golden Rule', 'Turn the other cheek', 'The Lord\'s Prayer', 'The house on the rock']),
    (4, 'bible', 'What the Parables Mean', ['The sower', 'The talents', 'The workers in the vineyard', 'The servant who would not forgive', 'The Pharisee and the tax collector', 'The rich man and the beggar', 'The sheep and the goats']),
    (4, 'bible', 'Angels and Demons', ['Michael, Gabriel and Raphael', 'The fall of Lucifer', 'The demons and the pigs']),
    (4, 'bible', 'Sayings from the Bible', ['Forbidden fruit', "My brother's keeper", 'The scapegoat', 'The writing on the wall*', 'A house divided', 'Cast the first stone*']),
    (4, 'bible', 'The Stories in Paint and Stone', ["Michelangelo's Adam and David", "Leonardo's Last Supper", "How painters show who is who", 'Stained glass for people who could not read']),
    (4, 'bible', 'Holy Days', ['Passover', 'Yom Kippur and Purim', 'Christmas and Epiphany', 'Lent, Good Friday and Easter', 'Pentecost*']),
    (4, 'saints', 'Francis of Assisi and the Monks', ['Francis gives back his clothes', 'The wolf of Gubbio', 'The first manger scene', 'Anthony in the desert', 'Boniface fells the oak']),
    (4, 'greek', 'Words from Greek Myth', ["Achilles' heel*", "Pandora's box*", 'Herculean, narcissist, tantalize, odyssey, mentor']),
    (4, 'greek', 'The Gods in Rome and in the Sky', ['The Roman names', 'The planets', 'Janus, Juno and the months', 'The stars and their stories']),
    (4, 'greek', 'Pride Before a Fall', ['Phaethon drives the sun', 'Icarus, Arachne and Niobe*', 'What the Greeks meant by pride']),
    (4, 'greek', 'The Flood and the Ages of Man', ['Deucalion and Pyrrha', 'The ages of gold, silver, bronze and iron', 'Baucis and Philemon']),
    (4, 'greek', 'The Oracle at Delphi', ['Apollo and the python', "The oracle's riddling answers", 'Croesus']),
    (4, 'norse', 'Valhalla and the Valkyries', ['Valhalla', 'The Valkyries', 'Hel', 'How the Vikings buried their dead']),
    (4, 'norse', 'What the Norse Gods Left Us', ['The days of the week', 'Runes', "Thor's hammer beside the cross"]),
    (4, 'norse', 'The Wisdom of Odin', ['How a guest and a host should act', 'What outlives a man', 'The Norns']),
    (4, 'irish', 'Deirdre and Diarmuid', ['Deirdre of the Sorrows', 'Diarmuid and Grainne']),
    (4, 'irish', 'The Gods Under the Hills', ['The people of Danu', 'Lugh and Balor of the evil eye', 'The fairy mounds and Halloween']),
    (4, 'legend', 'Roland, El Cid and William Tell', ['Roland and his horn', 'Ganelon the traitor', 'El Cid', 'William Tell and the apple']),
    (4, 'legend', 'Tristan and Iseult', ['The love potion', 'The black and white sails']),
    (4, 'legend', 'Outlaws and Kings', ['Why the poor sang of Robin Hood', 'How Robin Hood died', 'Was there a Robin Hood?']),
    # ---------------------------------------------------------------- 9th grade
    (5, 'bible', 'What the Garden Story Asks', ['Knowing good from evil*', 'Why they hid*', 'What was lost, in Jewish and Christian readings']),
    (5, 'bible', 'Job', ["Job's losses", "The friends' answer", 'The voice from the whirlwind']),
    (5, 'bible', 'Law and Mercy', ['The woman and the first stone', 'The Sabbath was made for man', 'Render to Caesar']),
    (5, 'bible', 'The Trial and the Cross', ['Pilate and his question', 'Barabbas', 'The two thieves', 'What Christians say it means']),
    (5, 'bible', 'The Book of Revelation', ['The four horsemen', 'The dragon and the beast', 'The new Jerusalem']),
    (5, 'bible', 'How the Bible Was Made', ['The Hebrew Bible and the two Testaments', 'Four Gospels', 'Jerome, Tyndale and the King James Bible']),
    (5, 'bible', 'Baptism, Communion and the Creed', ['Baptism, and being born again', 'Communion', 'The Trinity, and the quarrel at Nicaea', 'The sabbath and the synagogue']),
    (5, 'bible', "Paul's Letters", ['Love is patient', 'Neither Jew nor Greek, slave nor free', 'The good that I would, I do not']),
    (5, 'greek', 'Hector and Priam', ['Hector says goodbye', 'Priam kneels to Achilles', 'What Homer thought of war']),
    (5, 'greek', 'Oedipus', ['The riddle of the Sphinx', 'The prophecy', 'What Oedipus could not see']),
    (5, 'greek', 'Antigone', ['The burial', "The king's law and the gods' law"]),
    (5, 'greek', 'The House of Agamemnon', ['Iphigenia', 'Clytemnestra', 'Orestes, from revenge to law']),
    (5, 'greek', 'Who Told the Myths?', ['Homer', 'Hesiod', 'The playwrights', 'Ovid']),
    (5, 'norse', 'Snorri and the Eddas', ['How a Christian saved the old gods', 'The Seeress speaks', 'What was lost']),
    (5, 'norse', 'Fate and Courage', ['Fighting a battle you will lose', 'Why the gods bound the wolf*', 'Oaths and their price']),
    (5, 'norse', 'Two Ends of the World', ['Ragnarok beside Revelation*']),
    (5, 'norse', 'The Ring, Wagner and Tolkien', ['The Volsungs', "Wagner's Ring", "Tolkien's dwarves and his ring"]),
    (5, 'irish', 'The Cattle Raid of Cooley', ['Medb and the pillow talk', 'Cu Chulainn kills his friend', 'The monks who wrote it down']),
    (5, 'irish', 'Selkies, Banshees and the Gaels of Scotland', ['The seal wife', 'The banshee', "Ossian, the poem that fooled Europe"]),
    (5, 'legend', 'Who Was King Arthur?', ['Geoffrey of Monmouth', 'Chrétien adds Lancelot and the Grail', 'Malory in prison', 'Was there an Arthur?']),
    (5, 'legend', "Dante's Journey", ['The dark wood and the gate', 'The circles of Hell', 'Purgatory and Beatrice']),
    (5, 'legend', "Milton's Satan", ['Better to reign in Hell', 'Satan tempts Eve', 'Is he the hero?']),
    (5, 'legend', 'Faust', ['The bargain', "Marlowe's Faustus", "Goethe's Faust is saved"]),
    (5, 'legend', 'Don Quixote and the End of Knights', ['The windmills', 'Chivalry, true and foolish']),
    (5, 'legend', 'The Hero with Many Faces', ['The hidden child who becomes king', 'The hero goes down among the dead', 'The king who will come back']),
]


def main() -> None:
    n = Counter((t, p) for t, p, _, _ in LESSONS); per = Counter(p for _, p, _, _ in LESSONS)
    for t in range(1, 6):
        print(t, {p: n[(t, p)] for p in PARTS}, sum(n[(t, p)] for p in PARTS))
    for p, name in PARTS.items():
        st = [s for _, q, _, ss in LESSONS if q == p for s in ss]
        print(f'{name:40}{per[p]:4} lessons {per[p]*KEEP:5} questions {per[p]*KEEP/10:5.1f}%  {sum(not s.endswith("*") for s in st)} stories or topics, {sum(s.endswith("*") for s in st)} come back')
    print('lessons', len(LESSONS), 'questions', len(LESSONS) * KEEP)
    titles = [t for _, _, t, _ in LESSONS]; assert len(set(titles)) == len(titles)
    if 'list' in sys.argv:
        for t in range(1, 6):
            for p in PARTS:
                for g, q, title, ss in LESSONS:
                    if (g, q) == (t, p): print(f'  {t} {p:7} {title}: ' + '; '.join(ss))


if __name__ == '__main__':
    main()

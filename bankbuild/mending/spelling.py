"""One spelling for a whole bank, British or American. A mechanical change like the quotation marks (`quotes`), so it
needs no new reading or check: the verdicts and the card's sentences move with the question.

  spelling <subject> <british|american> show  [unit ...]   print every change, the doubtful ones first; changes nothing
  spelling <subject> <british|american> apply [unit ...]   write final.json, card.json, scene.json and mended.json

Brandon chose American for every bank (2026-12-28: "use american spelling"). A name keeps its own spelling (Sydney Harbour, Pearl Harbor): a word
with a capital in the middle of a sentence is left alone and listed. A word that means two things in one of the spellings
(a light meter, a story of a house, a program, to practice) is changed only towards American.
Run it when no mender has a packet out: a stem that changes takes a new hash.
"""
from __future__ import annotations

import re
import sys

from bankbuild.mending import quotes

OUR = ('arm behavi col endeav fav flav harb hon hum lab neighb od rum sav tum vap val vig '
       'parl cand clam ferv splend succ ranc demean enam ard arb').split()
PAIRS = [(rf'({r})our(?!ous\b)', rf'({r})or(?=(?:s|ed|ing|ful|less|ite|ites|able|ably|al|er|ers|hood|hoods|y|ies|ly)?\b)', 'our', 'or') for r in OUR]
WORDS = """metre meter|litre liter|centre center|centred centered|centrepiece centerpiece|fibre fiber|theatre theater|amphitheatre amphitheater
sabre saber|lustre luster|ochre ocher|grey gray|greyer grayer|greyish grayish|greyest grayest
travelled traveled|travelling traveling|traveller traveler|labelled labeled|labelling labeling|relabelled relabeled|levelled leveled|levelling leveling
modelled modeled|modelling modeling|remodelled remodeled|signalled signaled|signalling signaling|spiralled spiraled|spiralling spiraling
tunnelled tunneled|tunnelling tunneling|funnelled funneled|funnelling funneling|fuelled fueled|fuelling fueling|equalled equaled|rivalled rivaled
pedalled pedaled|pedalling pedaling|cancelled canceled|cancelling canceling|swivelled swiveled|swivelling swiveling|shrivelled shriveled
marvelled marveled|quarrelled quarreled|quarrelling quarreling|jeweller jeweler|jewellery jewelry|woollen woolen|woolled wooled
defence defense|licence license|offence offense|sceptical skeptical|sceptic skeptic|scepticism skepticism|mould mold|moulded molded|mouldy moldy|moult molt|moulted molted|moulting molting
plough plow|ploughed plowed|ploughing plowing|aluminium aluminum|caesium cesium|haemoglobin hemoglobin|haemophilia hemophilia|anaemia anemia|anaesthetic anesthetic
anaesthetised anesthetized|anaesthetist anesthetist|oestrogen estrogen|diarrhoea diarrhea|caecum cecum|aestivate estivate|aestivating estivating|aestivation estivation|aeroplane airplane
analyse analyze|analysed analyzed|analysing analyzing|paralyse paralyze|paralysed paralyzed|catalogue catalog|programme program|storey story|tyre tire|practise practice|practised practiced|practising practicing"""
ISE = ('organ recogn real special fertil steril neutral crystall recrystall magnet memor general random public pressur vernal photosynthes plagiar colon '
       'emphas summar special unspecial unfertil apolog civil util minim maxim standard symbol visual philosoph bapt hypnot oxid ion polymer '
       'local central mobil capital industrial national modern urban immun penal critic harmon pasteur dramat hospital vapor anglic caramel tender sanit latin popular scandal tantal optim christian '
       'sensit subsid appet vandal personal deodor stabil terror idol fictional digit weapon euthan monopol homogen caution').split()
# only towards American (Brandon's choice for every bank, 2026-12-28: "use american spelling")
AMERICAN = """enquirer inquirer|enquire inquire|enquiry inquiry|enquiries inquiries|fulfil fulfill|skilful skillful|wilful willful|whilst while|encyclopaedia encyclopedia
sulphur sulfur|sulphide sulfide|sulphate sulfate|sulphuric sulfuric|judgement judgment|counsellor counselor|counselling counseling|gramme gram|kilogramme kilogram
smoulder smolder|smouldering smoldering|smouldered smoldered|spelt spelled|ageing aging|towards toward|moustache mustache|artefact artifact|foetus fetus|maths math
cosy cozy|manoeuvre maneuver|pyjama pajama|kerb curb|cheque check|tonne metric ton|sceptre scepter|spectre specter|calibre caliber|sombre somber|meagre meager
jewelled jeweled|panelled paneled|panelling paneling|chiselled chiseled|channelled channeled|unravelled unraveled|dishevelled disheveled|totalled totaled|dialled dialed
tranquillity tranquility|enrol enroll|instalment installment|aeon eon|palaeontologist paleontologist|palaeontology paleontology|oesophagus esophagus|faeces feces
leukaemia leukemia|mediaeval medieval|yoghurt yogurt|pretence pretense|snowplough snowplow|parlour parlor|glycaemic glycemic|haemorrhage hemorrhage
saviour savior|armoury armory|marvellous marvelous|councillor councilor|revelling reveling|revelled reveled|shovelled shoveled|petalled petaled|sandalled sandaled
duelling dueling|duelled dueled|unravelling unraveling|rivalling rivaling|marvelling marveling|barrelled barreled|relabelling relabeling|shrivelling shriveling|labeller labeler
chiselling chiseling|goitre goiter|mitre miter|hypoglycaemia hypoglycemia|palaeolithic paleolithic|haemocyanin hemocyanin|phytohaemagglutinin phytohemagglutinin
speciality specialty|specialities specialties|amongst among|hydrolyse hydrolyze|hydrolysed hydrolyzed|analogue analog|draughty drafty|unfavourable unfavorable"""
TWO = {'meter', 'story', 'program', 'tire', 'practice', 'practiced', 'practicing', 'catalog'}  # never turned into British


PHRASES = [(re.compile(r'\bper cent\b'), 'percent'),  # a tonne is a metric ton, but not in "a three-tonne plant-eater" or "by the tonne"
           (re.compile(r'(?:(?<=\w-)|(?<=by the ))tonne(s?)\b'), r'ton\1')]


def table(to: str) -> list[tuple[re.Pattern, str]]:
    out = []
    british = to == 'british'
    for b_pat, a_pat, b, a in PAIRS:
        out.append((re.compile(r'\b(\w*?)' + (a_pat if british else b_pat), re.I), rf'\g<1>\g<2>{b if british else a}'))
    for pair in re.split(r'[|\n]', WORDS):
        b, a = pair.split()
        old, new = (a, b) if british else (b, a)
        if british and old in TWO:
            old = r'(?:kilo|centi|milli|micro|nano|deci|hecto)?meter' if old == 'meter' else None
        if old is None:
            continue
        pre = r'(?:kilo|centi|milli|micro|nano|deci|hecto|pico)?' if b in ('metre', 'litre') else ''
        end = 'ies' if new.endswith('y') and b == 'storey' else None
        plural = r'(s?)' if end is None and b != 'storey' else r'()'
        stem = a if british else b
        out.append((re.compile(rf'\b({pre}){stem}{plural}\b', re.I), rf'\g<1>{new}\g<2>'))
        if b == 'storey' and not british:
            out.append((re.compile(r'\b()storeys()\b', re.I), r'\g<1>stories\g<2>'))
    for pair in () if british else re.split(r'[|\n]', AMERICAN):
        b, a = pair.split(' ', 1)
        out.append((re.compile(rf'\b(){b}(s?)\b', re.I), rf'\g<1>{a}\g<2>'))
    for s in ISE:
        z, x = ('z', 's') if british else ('s', 'z')
        out.append((re.compile(rf'\b((?:un|re|de|non|over|im)?{s}[iy]){z}(?=(?:e|ed|es|er|ers|ing|ation|ations)\b)', re.I), rf'\g<1>{x}'))
    return out


KEEP = {'': r'Tyre\b|Theatre Square|Sulphur City', 'history': r'Grey\b|Coloured\b'}  # names, even as the first word of a sentence


# names put into English from another language: an American book spells these its own way
TRANSLATED = [('Last Judgement', 'Last Judgment'), ('Day of Judgement', 'Day of Judgment'), ('Judgement Day', 'Judgment Day'),
              ('Legion of Honour', 'Legion of Honor'), ('Gotha Programme', 'Gotha Program'),
              ('Encyclopaedia of the Philosophical', 'Encyclopedia of the Philosophical')]


def speller(to: str, subject: str = ''):
    rows = table(to)
    names = re.compile('|'.join(KEEP[k] for k in {'', subject} if k in KEEP))
    known: dict[str, str] = {}

    def word(w: str) -> str:
        """The new spelling of one lower-case word (looked up once, then remembered: a bank has 300,000 words)."""
        if w not in known:
            new = w
            for pat, to_what in rows:
                new = pat.sub(to_what, new)
            known[w] = new
        return known[w]

    def restyle(text: str) -> tuple[str, bool]:
        doubt = False
        if to == 'american':
            for b, a in TRANSLATED:
                text = text.replace(b, a)
            for pat, a in PHRASES:
                text = pat.sub(a, text)

        def one(m: re.Match) -> str:
            nonlocal doubt
            old = m.group(0)
            new = word(old.lower())
            if new == old.lower():
                return old
            if old.islower():
                return new
            if names.match(m.string, m.start()):
                return old
            before = m.string[max(0, m.start() - 40):m.start()]
            first = not re.search(r'[\w,;:)\]"\'’-]\s*$', before) or re.search(r'[.?!]["\'”]?\s+"?$', before)
            if (not first and m.start()) or not old[1:].islower():
                doubt = True  # a name, or a word in capitals: for a person to decide
                return old
            return new[0].upper() + new[1:]
        return re.sub(r'[^\W\d_]+', one, text), doubt
    return restyle


def main(argv: list[str]) -> None:
    subject, to, *rest = argv
    if to not in ('british', 'american'):
        raise SystemExit('british or american?')
    def shown(a: str, z: str) -> list[str]:
        pairs = zip(a.split(), z.split())
        return [f'{x} > {y}' for x, y in pairs if x != y] or [w for w in re.findall(r"[\w']+", a) if speller(to, subject)(w.lower())[0] != w.lower()]
    quotes.main([subject, *rest], restyle=speller(to, subject), shown=shown)


if __name__ == '__main__':
    main(sys.argv[1:])

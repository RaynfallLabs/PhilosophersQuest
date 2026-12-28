"""One spelling for a whole bank, British or American. A mechanical change like the quotation marks (`quotes`), so it
needs no new reading or check: the verdicts and the card's sentences move with the question.

  spelling <subject> <british|american> show  [unit ...]   print every change, the doubtful ones first; changes nothing
  spelling <subject> <british|american> apply [unit ...]   write final.json, card.json, scene.json and mended.json

Which of the two is Brandon's choice, for whole banks. A name keeps its own spelling (Sydney Harbour, Pearl Harbor): a word
with a capital in the middle of a sentence is left alone and listed. A word that means two things in one of the spellings
(a light meter, a story of a house, a program, to practice) is changed only towards American.
Run it when no mender has a packet out: a stem that changes takes a new hash.
"""
from __future__ import annotations

import re
import sys

from bankbuild.mending import quotes

OUR = ('arm behavi col endeav fav flav harb hon hum lab neighb od rum sav tum vap val vig').split()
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
       'emphas summar special unspecial unfertil apolog civil util minim maxim standard symbol visual').split()
TWO = {'meter', 'story', 'program', 'tire', 'practice', 'practiced', 'practicing', 'catalog'}  # never turned into British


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
    for s in ISE:
        z, x = ('z', 's') if british else ('s', 'z')
        out.append((re.compile(rf'\b({s}[iy]){z}(?=(?:e|ed|es|er|ers|ing|ation|ations)\b)', re.I), rf'\g<1>{x}'))
    return out


def speller(to: str):
    rows = table(to)

    def restyle(text: str) -> tuple[str, bool]:
        doubt = False
        for pat, new in rows:
            def one(m: re.Match) -> str:
                nonlocal doubt
                old, out = m.group(0), m.expand(new)
                first = not re.search(r'[\w,;:)\]"\'’-]\s*$', text[:m.start()]) or re.search(r'[.?!]["\'”]?\s+"?$', text[:m.start()])
                if old[0].isupper():
                    if not first and m.start():
                        doubt = True
                        return old
                    return out[0].upper() + out[1:]
                return out
            text = pat.sub(one, text)
        return text, doubt
    return restyle


def main(argv: list[str]) -> None:
    subject, to, *rest = argv
    if to not in ('british', 'american'):
        raise SystemExit('british or american?')
    def shown(a: str, z: str) -> list[str]:
        pairs = zip(a.split(), z.split())
        return [f'{x} > {y}' for x, y in pairs if x != y] or [w for w in re.findall(r"[\w']+", a) if speller(to)(w.lower())[0] != w.lower()]
    quotes.main([subject, *rest], restyle=speller(to), shown=shown)


if __name__ == '__main__':
    main(sys.argv[1:])

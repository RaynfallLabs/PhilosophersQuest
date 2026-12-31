"""The theology refresh's mechanical gates (forked from the economics refresh,
2026-12-31). No model runs here.

    py -m bankbuild.theology_refresh.gates                 # gate every unit
    py -m bankbuild.theology_refresh.gates david-and-goliath   # one unit's findings
    py -m bankbuild.theology_refresh.gates --kind draft u1  # gate the drafts, not finals

The question gates are the repo's own: `bankbuild.cards.stage.check` run over
the NEW bank (every live theology question deleted, every unit's questions
added), so the refresh is held to exactly what the suite and later card
batches hold every bank to:
  - the Chronicler voice lint (bankbuild/voice/lint.py);
  - the tell gate: the stem prints its own answer, or shares a two-word run
    with the answer and no wrong choice;
  - choice parity (longest choice at most 3.5x the shortest) and the answer
    outlier (the answer much longer or shorter than every wrong choice);
  - numbers as answers (a bare year, ratio or percent keyed to a
    "how much / what year" stem);
  - acronyms taught before tested;
  - no singular "they";
  - duplicates across the whole new bank;
  - the theology content gates (tools/quizgen/gates/theology.py).
Some of stage's checks are information only, a warning or a flag here:
  - the content gate's forcing_constraint (a minimum stem length) and the voice
    lint's word bands are information only: subject matter and clarity are the
    tier test (Brandon, 2026-11-25), and a word count is only ever a warning
    (2026-12-23). The CHARACTER budget (stem plus four choices: T1 660, T2 770,
    T3 930, T4 1,100, T5 1,200) still FAILS: it is what fits the screen;
  - no_verdict_on_contested is a FLAG for the judge: a STANCE unit leans by
    ruling (moral_vision 3.10), an OPEN one never does;
  - anti_rote at T1-T2: plain basics are allowed there (ruling 11-16); until
    the ship sweep adds theology to anti_rote.GRADE_ALIGNED_LOW_TIERS, this
    file treats a T1-T2 anti_rote hit as information.
This file adds two gates of its own:
  - a plain DATE is never the key in this bank (config `rulings`, DATES);
  - PLAIN VOICE: no words that speak from inside one faith or sneer at another
    ("our Lord", "the Savior", "fulfilled the prophecy", "primitive", "pagan
    superstition"): every tradition is told on the same plane (config `framing`).
A `root_echo` FLAG marks a stem word that only the key shares, matched by its root.
`bankbuild/tellgate.py` adds its telegraph patterns as FLAGS for the
adversarial judge to confirm or clear (PIPELINE section 6), never as failures.

The refresh's own structure gates:
  - every unit names at least one line of the curriculum map, and every line
    it names is in its own grade (T1 = 5th ... T5 = 9th);
  - every question sits in its unit's tier, carries the unit id as topic and
    one of the six strands;
  - no unit keys the same answer twice;
  - unit titles are Title Case.
Findings go to units/<id>/gates.json: {hash: {fail, warn, info, flag}}.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys

from bankbuild.cards.common import QDIR, stem_hash
from bankbuild.theology_refresh.common import (STRANDS, SUBJECT, TIER_GRADE, UNITS_DIR, load_units, read_json, map_lines,
                                                 unit_questions, write_json)

LINE_RE = re.compile(r'^\s+(FAIL|warn) ([0-9a-f]{10}) \(([^,]*), T(\d)\): (.*)$')
INFO_ALWAYS = ('voice: short(', 'voice: long(', 'voice: too_long(',
               'voice: closer_long(',          # closer_too_long FAILS: tests/test_house_voice.py does too
               'forcing_constraint:')
INFO_LOW_TIERS = ('anti_rote:',)
WARN_ALWAYS = ('no_smug_voice:',)
# A lean is a fault in an OPEN unit and the point of a STANCE one: the judge rules.
FLAG_ALWAYS = ('no_verdict_on_contested:',)
# A bare date as the key: '1492', 'July 4, 1776', '44 BC', 'the 1860s', 'the 12th century'.
DATE_KEY = re.compile(r"^(?:[Ii]n |[Oo]n |[Aa]bout |[Aa]round |[Ff]rom )?(?:(?:[Tt]he )?(?:early |late |mid-)?\d{1,2}(?:st|nd|rd|th) century|"
                      r"(?:[Tt]he )?\d{3,4}s|(?:[A-Z][a-z]+ \d{1,2},? |\d{1,2} [A-Z][a-z]+ |[A-Z][a-z]+ )?(?:AD )?\d{2,4})"
                      r"(?:(?: to |-)\d{2,4})?(?: (?:BC|AD))?$")


def date_key(q: dict) -> str | None:
    """The message when the key is a bare date (never allowed in this bank)."""
    a = str(q.get('answer', '')).strip()
    return f'date_key: a plain date ("{a}") is the key' if DATE_KEY.match(a) else None


_STOP = frozenset('that this with from they them their then than what when where which while have having been were will would could should does each every some more most much many into onto over under after before about because other others again still also just only very same such here there these those your yours made make makes'.split())


def _roots(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]{4,}", text.lower()):
        if w in _STOP:
            continue
        for end in ('ings', 'ing', 'ers', 'er', 'ies', 'ed', 'es', 's', 'e', 'y'):
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[:-len(end)]
                break
        out.add(w)
    return out


def root_echo(q: dict) -> str | None:
    """A word of the stem, matched by its root, that the key has and no wrong choice has
    (the pilot's judge: 'a home to rent' and 'the highest rents')."""
    key = _roots(str(q.get('answer', '')))
    wrong = set().union(*(_roots(str(c)) for c in q.get('choices', []) if c != q.get('answer')))
    hit = sorted((key - wrong) & _roots(str(q.get('question', ''))))
    return f"root_echo: only the key shares with the stem the word root(s): {', '.join(hit)}" if hit else None


# Brandon, May 2026: every tradition on the same plane, no preaching and no sneering. Words inside quotation
# marks are left out: a man in a story may say them.
INSIDE = re.compile(r"\b(?:[Oo]ur Lord|[Tt]he Lord\b(?!'s (?:Prayer|Supper)| of the Rings)|[Tt]he Savior|our Savior|the risen Christ|[Tt]he true God|the one true God|fulfill\w* (?:the |a |an |\w+'s )?prophec\w+"
                    r"|(?:Old|New) Testament God|[Bb]lessed (?:Virgin|Mother)|[Hh]oly [Ww]rit|God's [Ww]ord)\b")
SNEER = re.compile(r"\b(?:primitive|superstiti\w+|heathens?|pagan (?:nonsense|error)|ignorant(?:ly)? believ\w+|used to think|didn't know any better|(?:just|only|merely) (?:a |an )?(?:myth|fairy tale|legend)s?|silly (?:god|story|myth)s?|so-called gods?|false gods?)\b", re.I)


def plain_voice(q: dict) -> str | None:
    text = ' '.join([str(q.get('question', '')), str(q.get('context', '')), *map(str, q.get('choices') or [])])
    text = re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', ' ', text)
    hit = INSIDE.search(text) or SNEER.search(text)
    return f'plain_voice: "{hit.group(0)}" speaks from inside one faith, or sneers at one' if hit else None


def selfcheck_problems(uid: str) -> list[str]:
    """The writer's self-check table: when column (b), the wrong choices that the stem
    rules out, says "none" in every row, the check was not done (pilot, 2026-12-25)."""
    d = UNITS_DIR / uid
    if (d / 'final.json').exists() or not (d / 'facts.md').exists():
        return []
    col, cells = None, []
    for line in (d / 'facts.md').read_text(encoding='utf-8').splitlines():
        row = [c.strip() for c in line.strip().strip('|').split('|')] if line.lstrip().startswith('|') else None
        if row is None:
            col = None if cells == [] else col
            continue
        if col is None:
            col = next((i for i, c in enumerate(row) if '(b)' in c), None)
            continue
        if len(row) > col and not set(row[col]) <= set('-: '):
            cells.append(row[col].lower())
    if len(cells) >= 5 and all(c.startswith('none') for c in cells):
        return ['the self-check says "none" in column (b) of every row: write each wrong choice into the stem and test it']
    return []


SMALL_WORDS = frozenset('a an the and or nor but of in on at to for by with from as vs via into von'.split())


def scene_problems(uid: str, qs: list[dict]) -> list[str]:
    """Brandon, 2026-12-25: a stem must give the whole scene. A final unit fails while a stem
    has not been read by the scene reader (specs/SCENE.md) as it now stands, choices and all,
    or was read and found a gap."""
    from bankbuild.theology_refresh.scene import unread
    if not (UNITS_DIR / uid / 'final.json').exists():
        return []
    seen = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
    out = []
    for q in qs:
        h = stem_hash(q['question'])
        why = unread(q, seen)
        if why:
            out.append(f'{h}: {why}')
        elif seen[h]['verdict'] == 'gap':
            out.append(f"{h}: the scene reader found a gap: {seen[h].get('needs')}")
    return out


def title_problems(title: str) -> list[str]:
    # The "s" of "1970s" is not a word of its own.
    ws = re.findall(r"(?<!\d)[A-Za-z][\w'-]*", title or '')
    if not ws:
        return ['no title']
    # A word that already carries a capital inside it (pH, mRNA) is written
    # the way its own field writes it.
    bad = [w for i, w in enumerate(ws)
           if w[0].islower() and not any(c.isupper() for c in w)
           and (i == 0 or w.lower() not in SMALL_WORDS)]
    return [f'title not Title Case: {", ".join(bad)}'] if bad else []


# Brandon, 2026-12-28: "use american spelling". Lower case only, so a proper name
# (the Labour Party, the Barter Theatre) keeps its own spelling.
BRITISH = re.compile(
    r"\b(\w*(?:col|fav|hon|lab|neighb|harb|flav|rum|vap|arm|parl|hum|behavi|endeav|od|splend|sav)our\w*"
    r"|centres?|theatres?|\w*metres?|litres?|fibres?|calibre|sombre|meagre|grey\w*|cheques?|plough\w*"
    r"|tyres?|kerbs?|storeys?|programmes?|jewellery|jewellers?|(?:travel|cancel|label|model|quarrel|fuel|level)l(?:ed|ing|ers?)"
    r"|defence|offence|licence|pretence|practis(?:e|ed|es|ing)|sceptic\w*|aluminium|mould\w*|gaols?|whilst|amongst"
    r"|learnt|spelt|judgement|skilful\w*|instalments?|woollen"
    r"|(?:real|organ|recogn|special|civil|critic|econom|apolog|author|memor|minim|maxim|modern|national|util|emphas|mobil|stabil|legal|penal)is(?:e|ed|es|ing)"
    r"|\w+isations?|analys(?:e|ed|ing))\b")


def spelling_problems(q: dict) -> list[str]:
    text = ' '.join([str(q.get('question', '')), str(q.get('context', '')), *map(str, q.get('choices') or [])])
    return sorted(set(BRITISH.findall(text)))


def unit_problems(u: dict, lines: dict[str, dict], qs: list[dict]) -> list[str]:
    errs = []
    tier = u.get('tier')
    if tier not in TIER_GRADE:
        return [f'unit tier {tier!r} is not 1-5']
    named = u.get('map_lines') or []
    if not named:
        errs.append('names no line of the curriculum map')
    for lid in named:
        line = lines.get(lid)
        if line is None:
            errs.append(f'map line {lid} is not in curriculum_map.json')
        elif line['grade'] != TIER_GRADE[tier]:
            errs.append(f'map line {lid} is grade {line["grade"]}, but T{tier} is grade {TIER_GRADE[tier]}')
    errs += title_problems(u.get('title', ''))
    for q in qs:
        h = stem_hash(q.get('question', ''))
        if q.get('tier') != tier:
            errs.append(f'{h}: tier {q.get("tier")} in a T{tier} unit')
        if q.get('topic') != u['id']:
            errs.append(f'{h}: topic {q.get("topic")!r} is not the unit id')
        if q.get('strand') not in STRANDS:
            errs.append(f'{h}: strand {q.get("strand")!r} is not one of {", ".join(STRANDS)}')
        british = spelling_problems(q)
        if british:
            errs.append(f'{h}: British spelling: {", ".join(british)}')
    errs += selfcheck_problems(u['id'])
    errs += scene_problems(u['id'], qs)
    answers = [str(q.get('answer', '')).strip().lower() for q in qs]
    for a in sorted({a for a in answers if answers.count(a) > 1}):
        errs.append(f'two questions key the same answer: "{a}"')
    return errs


def run(kind_pref: tuple[str, ...] = ('final', 'draft'), write: set[str] | None = None) -> dict:
    """Gate every unit's questions together. Returns {unit_id: report}.

    Every unit's questions go into the bank (duplicates are checked across
    all of them), but gates.json is written only for the units in `write`
    (all of them when it is None), so agents gating their own units at the
    same time never rewrite each other's reports. A unit whose file does not
    parse (an author mid-write) is left out and reported, never a crash."""
    from bankbuild.cards.stage import check
    from bankbuild.tellgate import gate as tell_gate

    units = load_units()
    lines = map_lines()
    bank: list[dict] = []
    per_unit: dict[str, list[dict]] = {}
    which: dict[str, str] = {}
    broken: dict[str, str] = {}
    for u in units:
        try:
            kind, qs = unit_questions(u['id'], kind_pref)
        except (ValueError, KeyError, TypeError) as e:
            kind, qs = '', []
            broken[u['id']] = f'{type(e).__name__}: {e}'
        which[u['id']] = kind
        per_unit[u['id']] = qs
        bank += [dict(q) for q in qs]
    live = json.loads((QDIR / f'{SUBJECT}.json').read_text(encoding='utf-8'))
    changes = {'delete': sorted({stem_hash(q['question']) for q in live}), 'add': bank}

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        check(SUBJECT, [changes])
    found: dict[str, dict[str, list[str]]] = {}
    loose: list[str] = []
    for raw in buf.getvalue().splitlines():
        m = LINE_RE.match(raw)
        if not m:
            if raw.strip().startswith('FAIL'):
                loose.append(raw.strip())
            continue
        level, h, _topic, tier, msg = m.groups()
        slot = 'fail' if level == 'FAIL' else 'warn'
        if msg.startswith(INFO_ALWAYS) or (msg.startswith(INFO_LOW_TIERS) and int(tier) <= 2):
            slot = 'info'
        elif msg.startswith(FLAG_ALWAYS):
            slot = 'flag'
        elif msg.startswith(WARN_ALWAYS):
            slot = 'warn'
        found.setdefault(h, {'fail': [], 'warn': [], 'info': [], 'flag': []})[slot].append(msg)

    reports = {}
    for u in units:
        qs = per_unit[u['id']]
        if u['id'] in broken:
            reports[u['id']] = {'kind': 'unparsed', 'unit': [f'its file does not parse: {broken[u["id"]]}'],
                                'questions': {}, 'n_fail': 1}
            continue
        rep = {'kind': which[u['id']], 'unit': unit_problems(u, lines, qs), 'questions': {}}
        for q in qs:
            h = stem_hash(q['question'])
            r = found.get(h, {'fail': [], 'warn': [], 'info': [], 'flag': []})
            r = {k: list(v) for k, v in r.items()}
            echo = root_echo(q)
            if echo:
                r['flag'].append(echo)
            for hit in filter(None, (date_key(q), plain_voice(q))):
                r['fail'].append(hit)
            r['flag'] += [f"tell:{f['pattern']}: {f['detail']}" for f in tell_gate(q)]
            rep['questions'][h] = r
        rep['n_fail'] = len(rep['unit']) + sum(len(r['fail']) for r in rep['questions'].values())
        reports[u['id']] = rep
        if qs and (write is None or u['id'] in write):
            write_json(UNITS_DIR / u['id'] / 'gates.json', rep)
    if loose:
        reports['_loose'] = loose
    return reports


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    pref = ('final', 'draft')
    if '--kind' in args:
        i = args.index('--kind')
        pref = (args[i + 1],)
        args = args[:i] + args[i + 2:]
    reports = run(pref, set(args) if args else None)
    for line in reports.pop('_loose', []):
        print('BANK', line)
    show = args or [u for u, r in reports.items() if r['kind']]
    total = 0
    for uid in show:
        r = reports.get(uid)
        if not r:
            print(f'{uid}: no such unit in units.json')
            continue
        if not r['kind']:
            print(f'{uid}: no questions yet')
            continue
        total += r['n_fail']
        print(f'{uid} ({r["kind"]}): {len(r["questions"])} questions, {r["n_fail"]} failures')
        for e in r['unit']:
            print('  UNIT', e)
        for h, f in r['questions'].items():
            for slot in ('fail', 'warn', 'flag', 'info'):
                for msg in f[slot]:
                    print(f'  {slot.upper():4} {h}: {msg}')
    print(f'TOTAL failures in the units shown: {total}')
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()

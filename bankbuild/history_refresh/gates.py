"""The history refresh's mechanical gates (forked from the geography refresh,
2026-12-24). No model runs here.

    py -m bankbuild.history_refresh.gates                 # gate every unit
    py -m bankbuild.history_refresh.gates the-american-revolution   # one unit's findings
    py -m bankbuild.history_refresh.gates --kind draft u1  # gate the drafts, not finals

The question gates are the repo's own: `bankbuild.cards.stage.check` run over
the NEW bank (every live history question deleted, every unit's questions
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
  - the history content gates (tools/quizgen/gates/history.py).
Some of stage's checks are information only, a warning or a flag here:
  - the content gate's forcing_constraint (a minimum stem length) and the voice
    lint's word bands are information only: subject matter and clarity are the
    tier test (Brandon, 2026-11-25), and a word count is only ever a warning
    (2026-12-23). The CHARACTER budget (stem plus four choices: T1 500, T2 620,
    T3 770, T4 900, T5 1,100) still FAILS: it is what fits the screen;
  - history_named_anchor (every stem names a person, a date or a moment) is a
    warning: a 5th-grade question on the three branches of government or a
    castle's moat needs no named person;
  - no_verdict_on_contested is a FLAG for the judge: a STANCE unit leans by
    ruling (moral_vision 3.10), an OPEN one never does;
  - wonder_in_stem_check is a warning;
  - anti_rote at T1-T2: plain basics are allowed there (ruling 11-16); until
    the ship sweep adds history to anti_rote.GRADE_ALIGNED_LOW_TIERS, this
    file treats a T1-T2 anti_rote hit as information.
This file adds one gate of its own: a plain DATE as the key is allowed only for
an event on config.json's `anchor_dates` list (Brandon's ruling,
2026-12-24); any other bare year, decade or century keyed is a FAIL at T1-T5 unless
the question is an ORDER question (its strand is `evidence`), which is a FLAG.
`bankbuild/tellgate.py` adds its telegraph patterns as FLAGS for the
adversarial judge to confirm or clear (PIPELINE section 6), never as failures.

The refresh's own structure gates:
  - every unit names at least one line of the curriculum map, and every line
    it names is in its own grade (T1 = 5th ... T5 = 9th);
  - every question sits in its unit's tier, carries the unit id as topic and
    a strand (people, events, ideas, life or evidence);
  - no unit keys the same answer twice;
  - unit titles are Title Case;
  - every shipping question of tiers 3 to 5 has been read by a blind scene reader as it now
    stands, stem and choices, and has no gap (specs/SCENE.md; Brandon, 2026-12-25 and 12-27).
Findings go to units/<id>/gates.json: {hash: {fail, warn, info, flag}}.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys

from bankbuild.cards.common import QDIR, stem_hash
from bankbuild.history_refresh.common import (STRANDS, SUBJECT, TIER_GRADE, UNITS_DIR, load_units, read_json,
                                                 map_lines, unit_questions, write_json)

LINE_RE = re.compile(r'^\s+(FAIL|warn) ([0-9a-f]{10}) \(([^,]*), T(\d)\): (.*)$')
INFO_ALWAYS = ('voice: short(', 'voice: long(', 'voice: too_long(',
               'voice: closer_long(', 'voice: closer_too_long(',
               'forcing_constraint:')
INFO_LOW_TIERS = ('anti_rote:',)
WARN_ALWAYS = ('history_named_anchor:', 'wonder_in_stem_check:')
# A lean is a fault in an OPEN unit and the point of a STANCE one: the judge rules.
FLAG_ALWAYS = ('no_verdict_on_contested:',)
# A bare date as the key: '1492', 'July 4, 1776', '44 BC', 'the 1860s', 'the 12th century'.
DATE_KEY = re.compile(r"^(?:[Ii]n |[Oo]n |[Aa]bout |[Aa]round |[Ff]rom )?(?:(?:[Tt]he )?(?:early |late |mid-)?\d{1,2}(?:st|nd|rd|th) century|"
                      r"(?:[Tt]he )?\d{3,4}s|(?:[A-Z][a-z]+ \d{1,2},? |\d{1,2} [A-Z][a-z]+ |[A-Z][a-z]+ )?(?:AD )?\d{2,4})"
                      r"(?:(?: to |-)\d{2,4})?(?: (?:BC|AD))?$")


def _years(text: str) -> set[str]:
    """The years in a date, the day of the month left out ('September 11, 2001' -> 2001)."""
    return set(re.findall(r'\b\d{2,4}\b', re.sub(r'\b[A-Z][a-z]+ \d{1,2}, ', '', text)))


def anchor_years() -> set[str]:
    """Every year named in config.json's anchor_dates."""
    from bankbuild.history_refresh.common import HERE, read_json
    cfg = read_json(HERE / 'config.json', {}) or {}
    rows = [r for k, v in (cfg.get('anchor_dates') or {}).items() if k != 'note' for r in v]
    return {y for r in rows for y in _years(r)}


def date_key(q: dict, anchors: set[str]) -> tuple[str, str] | None:
    """(slot, message) when the key is a bare date the rule does not allow."""
    a = str(q.get('answer', '')).strip()
    if not DATE_KEY.match(a):
        return None
    if _years(a) & anchors:
        return ('flag', f'date_key: "{a}" is an anchor date (keyed once in the whole bank; choices far apart)')
    if q.get('strand') == 'evidence':
        return ('flag', f'date_key: "{a}" is a date but not an anchor; fine only as an order or age question')
    return ('fail', f'date_key: a plain date ("{a}") that is not on the anchor_dates list')


SMALL_WORDS = frozenset('a an the and or nor but of in on at to for by with from as vs via into'.split())


def title_problems(title: str) -> list[str]:
    ws = re.findall(r"[A-Za-z][\w'-]*", title or '')
    if not ws:
        return ['no title']
    # A word that already carries a capital inside it (pH, mRNA) is written
    # the way its own field writes it.
    bad = [w for i, w in enumerate(ws)
           if w[0].islower() and not any(c.isupper() for c in w)
           and (i == 0 or w.lower() not in SMALL_WORDS)]
    return [f'title not Title Case: {", ".join(bad)}'] if bad else []


def scene_problems(u: dict, qs: list[dict]) -> list[str]:
    """Brandon, 2026-12-25: a stem must give the whole scene. A final question of tiers 3 to 5 fails
    while no scene reader has read it as it now stands, choices and all, or while he found a gap."""
    from bankbuild.history_refresh.build_bank import drops
    from bankbuild.history_refresh.mend import print_of
    from bankbuild.history_refresh.scene import READ_TIERS, unread
    if u.get('tier') not in READ_TIERS or not (UNITS_DIR / u['id'] / 'final.json').exists():
        return []
    seen, drop, out = read_json(UNITS_DIR / u['id'] / 'scene.json', {}) or {}, drops(), []
    log = read_json(UNITS_DIR / u['id'] / 'mended.json', {}) or {}
    for q in qs:
        h = stem_hash(q['question'])
        why = None if h in drop else unread(q, seen)
        if why:
            out.append(f'SCENE {h}: {why}')
        elif h not in drop and seen[h]['verdict'] == 'gap':
            out.append(f"SCENE {h}: the scene reader found a gap: {seen[h].get('needs')}")
        check = log.get(h, {}).get('check') or {}
        if h not in drop and log.get(h, {}).get('steps') and (check.get('of'), check.get('verdict')) != (print_of(q), 'pass'):
            out.append(f'SCENE {h}: mended, and no checker has passed it as it now stands (specs/CHECK_MEND.md)')
    return out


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
    answers = [str(q.get('answer', '')).strip().lower() for q in qs]
    for a in sorted({a for a in answers if answers.count(a) > 1}):
        errs.append(f'two questions key the same answer: "{a}"')
    errs += scene_problems(u, qs)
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
    anchors = anchor_years()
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
            hit = date_key(q, anchors)
            if hit:
                r[hit[0]].append(hit[1])
                if 'is an anchor date' in hit[1]:
                    # The magnitude-pick gate bans a bare year on a "which year" stem;
                    # an anchor date is the one exception (tests/test_magpick_wonder_pattern.py
                    # must learn the same list when the bank ships).
                    r['flag'] += [m for m in r['fail'] if m.startswith('a bare number answers')]
                    r['fail'] = [m for m in r['fail'] if not m.startswith('a bare number answers')]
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

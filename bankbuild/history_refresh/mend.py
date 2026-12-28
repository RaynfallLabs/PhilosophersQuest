"""Mend the questions that a scene reader could not follow (specs/MEND.md, 2026-12-27).

  mend plan  <round> [per]       write packets and briefs for every unit with a question to mend
  mend try   <round> <unit> ...  run every gate on a mender's file; changes nothing
  mend apply <round> <unit> ...  the same, then write final.json, card.json and mended.json
  mend polish <round> <file>     the lead's own small rewordings, [[hash, old words, new words, why], ...], as a round
  mend checks <round> [size]     packets and briefs for the checkers (specs/CHECK_MEND.md)
  mend take   <round> <next>     put their verdicts in mended.json; what failed goes to <next>_findings.json

A question to mend is one whose reading as it now stands is `gap` or `thin`, or that a checker failed
(`_briefs/mend/<round>_findings.json`, {hash: "what is wrong"}). A thin one that a mender has kept, with
his reason, is not asked again. `mended.json` in each unit keeps the question as it shipped in v3.11.0,
the reader's first verdict, and why each change was made.
"""
from __future__ import annotations

import hashlib
import json
import sys

from bankbuild.cards.common import stem_hash
from bankbuild.cards.extract import packet as card_packet
from bankbuild.cards.gate import check_card
from bankbuild.history_refresh import gates
from bankbuild.history_refresh.build_bank import drops
from bankbuild.history_refresh.common import HERE, ROOT, SUBJECT, UNITS_DIR, read_json, unit_by_id, unit_questions, write_json
from bankbuild.history_refresh.scene import shipping, unread

WORK = HERE / '_briefs' / 'mend'
PARTS = ('question', 'answer', 'choices', 'context')


def print_of(q: dict) -> str:
    """A fingerprint of everything the player sees, so that a check never covers a later change."""
    return hashlib.sha1(json.dumps([q[k] for k in PARTS], ensure_ascii=False).encode()).hexdigest()[:12]


def path(rnd: str, uid: str, kind: str):
    return WORK / f'{rnd}_{uid}_{kind}.json'


def to_mend(rnd: str) -> dict[str, list[dict]]:
    found = read_json(WORK / f'{rnd}_findings.json', {}) or {}
    out: dict[str, list[dict]] = {}
    for uid, q in shipping():
        h = stem_hash(q['question'])
        seen = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
        v = seen.get(h) if not unread(q, seen) else None
        kept = (read_json(UNITS_DIR / uid / 'mended.json', {}) or {}).get(h, {}).get('kept')
        if h in found or (v and v['verdict'] == 'gap') or (v and v['verdict'] == 'thin' and not kept):
            out.setdefault(uid, []).append({'hash': h, **{k: q[k] for k in ('tier', 'strand', *PARTS, 'facts') if k in q},
                                            'reader': v, 'findings': found.get(h)})
    return out


def plan(rnd: str, per: int = 16) -> None:
    todo, notes = to_mend(rnd), (HERE / 'lead_notes.md').relative_to(ROOT).as_posix()
    WORK.mkdir(parents=True, exist_ok=True)
    drop, groups, group, n = drops(), [], [], 0
    for uid, qs in todo.items():
        u, card = unit_by_id(uid), read_json(UNITS_DIR / uid / 'card.json')
        mine = {q['hash'] for q in qs}
        for q in qs:
            q['card_sentence'] = card['teaches'].get(q['hash'])
        write_json(path(rnd, uid, 'in'), {
            'unit': uid, 'title': u['title'], 'tier': u['tier'], 'grade': u['tier'] + 4, 'framing_note': u.get('framing_note', ''),
            'mend': qs, 'card': card['context_blurb'],
            'siblings': [{'question': q['question'], 'answer': q['answer']} for q in unit_questions(uid, ('final',))[1]
                         if stem_hash(q['question']) not in mine | set(drop)]})
        if group and n + len(qs) > per:
            groups.append(group)
            group, n = [], 0
        group.append((uid, len(qs)))
        n += len(qs)
    groups += [group] if group else []
    rel = WORK.relative_to(ROOT).as_posix()
    for i, g in enumerate(groups, 1):
        name = f'{rnd}_g{i:02d}'
        (WORK / f'{name}_brief.md').write_text('\n'.join([
            f'# Brief: mender {name}', '', 'Read `bankbuild/history_refresh/specs/MEND.md` and follow it exactly.', '',
            f'Round: `{rnd}`. Your units, each with its packet, its fact sheet and the file you write:', '',
            *(f'- **{uid}** ({k} to look at): `{rel}/{rnd}_{uid}_in.json`, '
              f'`bankbuild/history_refresh/units/{uid}/facts.md`, `{rel}/{rnd}_{uid}_out.json`' for uid, k in g), '',
            f'`{notes}` holds rulings on which unit keys what: search it for your units\' ids.', '',
            f"Check command: `py -m bankbuild.history_refresh.mend try {rnd} {' '.join(uid for uid, _ in g)}`", '']), encoding='utf-8')
        print(name, ' '.join(f'{uid}({k})' for uid, k in g))
    print(f'{sum(map(len, todo.values()))} questions in {len(todo)} units, {len(groups)} briefs')


def build(rnd: str, uid: str) -> tuple[list[dict], dict, dict, list[str]]:
    """(the unit's questions, its card, the mender's file, what is wrong with that file)."""
    given, out = read_json(path(rnd, uid, 'in')), read_json(path(rnd, uid, 'out'))
    final, card = read_json(UNITS_DIR / uid / 'final.json'), read_json(UNITS_DIR / uid / 'card.json')
    if out is None:
        return [], {}, {}, [f'{path(rnd, uid, "out").name} is not written yet']
    mended, kept, bad = out.get('mended') or {}, out.get('kept') or {}, []
    asked = {q['hash'] for q in given['mend']}
    for h in asked ^ (set(mended) | set(kept)):
        bad.append(f'{h}: ' + ('neither mended nor kept' if h in asked else 'was not in the packet'))
    bad += [f'{h}: both mended and kept' for h in set(mended) & set(kept)]
    qs, moved = [], {}
    for q in final['questions']:
        h = stem_hash(q['question'])
        m = mended.get(h)
        if m:
            lacks = [k for k in (*PARTS, 'why') if not m.get(k)]
            if lacks:
                bad.append(f'{h}: lacks {", ".join(lacks)}')
                m = {**{k: q[k] for k in PARTS}, **m}
            if len({str(c).strip() for c in m['choices']}) != 4 or m['answer'] not in m['choices']:
                bad.append(f'{h}: needs four different choices, the answer copied exactly from among them')
            if not m['question'].rstrip().endswith('?'):
                bad.append(f'{h}: the stem does not end in a question')
            q = {**q, **{k: m[k] for k in (*PARTS, 'facts', 'strand') if k in m}}
            moved[h] = stem_hash(q['question'])
        qs.append(q)
    new = out.get('card') or {}
    says = {**card['teaches'], **(new.get('teaches') or {})}
    card = {**card, 'context_blurb': new.get('context_blurb') or card['context_blurb'],
            'teaches': {moved.get(h, h): s for h, s in says.items()}}
    card['words'] = len(card['context_blurb'].split())
    drop = drops()
    ships = [q for q in qs if stem_hash(q['question']) not in drop]
    live = {stem_hash(q['question']) for q in ships}
    bad += ['CARD ' + e for e in check_card(card_packet(SUBJECT, uid, ships, None),
                                            {**card, 'teaches': {h: s for h, s in card['teaches'].items() if h in live}})]
    return qs, card, out, bad


def check(rnd: str, uids: list[str]) -> dict[str, tuple]:
    """Every gate over the whole bank with these units' new questions in it. Prints; returns what passed."""
    built = {uid: build(rnd, uid) for uid in uids}
    real = gates.unit_questions
    gates.unit_questions = lambda uid, pref=('final', 'draft'): ('final', built[uid][0]) if uid in built and built[uid][0] else real(uid, pref)
    try:
        reports = gates.run(('final', 'draft'), write=set())
    finally:
        gates.unit_questions = real
    ok = {}
    for uid, (qs, card, out, bad) in built.items():
        rep = reports[uid]
        # a new stem has no reading yet: that is the next reader's work, not a fault of the mend
        bad = bad + [e for e in rep['unit'] if not e.startswith('SCENE ')]
        fresh = {stem_hash(m['question']) for m in (out.get('mended') or {}).values() if m.get('question')}
        flags = []
        for h, r in rep['questions'].items():
            bad += [f'{h}: {m}' for m in r['fail']]
            if h in fresh:
                flags += [f'{h}: {m}' for m in r['flag'] + r['warn']]
        print(f"{uid}: {len(out.get('mended') or {})} mended, {len(out.get('kept') or {})} kept, {len(bad)} failures")
        for tag, ms in (('FAIL', bad), ('FLAG', flags)):
            print(*(f'  {tag} {m}' for m in ms), sep='\n', end='\n' if ms else '')
        if not bad:
            ok[uid] = (qs, card, out)
    return ok


def apply(rnd: str, uids: list[str]) -> None:
    for uid, (qs, card, out) in check(rnd, uids).items():
        d = UNITS_DIR / uid
        final, log, seen = read_json(d / 'final.json'), read_json(d / 'mended.json', {}) or {}, read_json(d / 'scene.json', {}) or {}
        old = {stem_hash(q['question']): q for q in final['questions']}
        for h, m in (out.get('mended') or {}).items():
            was = log.pop(h, None) or {'first': {k: old[h][k] for k in PARTS}, 'first_hash': h, 'steps': [],
                                       'first_reading': {k: seen.get(h, {}).get(k) for k in ('verdict', 'needs')}}
            was.pop('kept', None)
            was['steps'].append({'round': rnd, 'from': h, 'was': {k: old[h][k] for k in PARTS}, 'why': m['why']})
            log[stem_hash(m['question'])] = was
            seen.pop(h, None)
        for h, why in (out.get('kept') or {}).items():
            log.setdefault(h, {'first_hash': h, 'steps': []})['kept'] = why
            if seen.get(h, {}).get('verdict') == 'gap':      # a disputed gap goes to a second blind reader
                log[h]['disputed'] = seen.pop(h)
        final['questions'] = qs
        write_json(d / 'final.json', final)
        write_json(d / 'card.json', card)
        write_json(d / 'mended.json', log)
        write_json(d / 'scene.json', {h: v for h, v in seen.items() if h in {stem_hash(q['question']) for q in qs}})
        print(f'  {uid}: written')


def polish(rnd: str, src: str) -> None:
    """Turn the lead's rewordings into packets and files like a mender's, then `try` them. For a card, the
    hash is `card:<unit>`, and the unit must have a question in the file too."""
    todo: dict[str, list] = {}
    for h, *rest in read_json(ROOT / src):
        todo.setdefault(h, []).append(rest)
    units: dict[str, dict] = {}
    for uid, q in shipping():
        h = stem_hash(q['question'])
        if h not in todo:
            continue
        new, whys = {k: q[k] for k in PARTS}, []
        for old, words, why in todo.pop(h):
            text = json.dumps(new, ensure_ascii=False)
            a, b = (json.dumps(x, ensure_ascii=False)[1:-1] for x in (old, words))
            if not text.count(a) or (text.count(a) > 1 and old != new['answer']):
                sys.exit(f'{h}: found {text.count(a)} times, not once: {old}')
            new = json.loads(text.replace(a, b))
            whys.append(why)
        units.setdefault(uid, {})[h] = {**new, 'why': '; '.join(dict.fromkeys(whys))}
    for key in todo:
        if key.startswith('card:'):  # a card may change with no question of its unit
            units.setdefault(key[5:], {})
    for uid, mended in units.items():
        write_json(path(rnd, uid, 'in'), {'unit': uid, 'mend': [{'hash': h} for h in mended]})
        out = {'unit': uid, 'mended': mended, 'kept': {}}
        card = read_json(UNITS_DIR / uid / 'card.json')
        for old, words, _ in todo.pop(f'card:{uid}', []):
            if card['context_blurb'].count(old) != 1:
                sys.exit(f'the card of {uid} does not hold this once: {old}')
            card['context_blurb'] = card['context_blurb'].replace(old, words)
            card['teaches'] = {h: t.replace(old, words) for h, t in card['teaches'].items()}
            out['card'] = {k: card[k] for k in ('context_blurb', 'teaches')}
        write_json(path(rnd, uid, 'out'), out)
    if todo:
        sys.exit(f'no such question: {sorted(todo)}')
    print('units:', ' '.join(units))
    check(rnd, list(units))


def checks(rnd: str, size: int = 28) -> None:
    """Every mended question whose check does not cover it as it now stands, by unit."""
    drop, units = drops(), {}
    for uid, q in shipping():
        h = stem_hash(q['question'])
        m = (read_json(UNITS_DIR / uid / 'mended.json', {}) or {}).get(h) or {}
        if m.get('steps') and m.get('check', {}).get('of') != print_of(q):
            units.setdefault(uid, []).append({'hash': h, 'tier': q['tier'], 'was': m['steps'][-1]['was'],
                                              'now': {k: q[k] for k in PARTS}, 'why': m['steps'][-1]['why']})
    groups, group, n = [], [], 0
    for uid, qs in units.items():
        u, teaches = unit_by_id(uid), read_json(UNITS_DIR / uid / 'card.json')['teaches']
        mine = {q['hash'] for q in qs}
        for q in qs:
            q['card_sentence'] = teaches.get(q['hash'])
        if group and n + len(qs) > size:
            groups.append(group)
            group, n = [], 0
        n += len(qs)
        group.append({'unit': uid, 'title': u['title'], 'framing_note': u.get('framing_note', ''),
                      'facts': f'bankbuild/history_refresh/units/{uid}/facts.md', 'questions': qs,
                      'siblings': [f"{q['question'].split('. ')[-1]} -> {q['answer']}" for q in unit_questions(uid, ('final',))[1]
                                   if stem_hash(q['question']) not in mine | set(drop)]})
    groups += [group] if group else []
    rel = WORK.relative_to(ROOT).as_posix()
    for i, g in enumerate(groups, 1):
        name = f'{rnd}_c{i:02d}'
        write_json(WORK / f'{name}_in.json', g)
        k = sum(len(x['questions']) for x in g)
        (WORK / f'{name}_brief.md').write_text(
            f'# Brief: checker {name} ({k} questions)\n\nRead `bankbuild/history_refresh/specs/CHECK_MEND.md` and follow it '
            f'exactly.\n\nYour packet: `{rel}/{name}_in.json`\n\nYou write: `{rel}/{name}_out.json`\n', encoding='utf-8')
        print(name, k, ' '.join(x['unit'] for x in g))
    print(sum(map(len, units.values())), 'questions to check')


def take(rnd: str, nxt: str) -> None:
    fails, n = read_json(WORK / f'{nxt}_findings.json', {}) or {}, 0
    for p in sorted(WORK.glob(f'{rnd}_c??_out.json')):
        said = read_json(p)
        for x in read_json(p.with_name(p.name.replace('_out', '_in'))):
            f = UNITS_DIR / x['unit'] / 'mended.json'
            log = read_json(f)
            for q in x['questions']:
                v = said.get(q['hash'])
                if not v or v.get('verdict') not in ('pass', 'fail'):
                    print(f"{p.name}: {q['hash']} has no verdict")
                    continue
                n += 1
                if q['hash'] in log:
                    log[q['hash']]['check'] = {'of': print_of(q['now']), 'round': rnd, **v}
                if v['verdict'] == 'fail':
                    fails[q['hash']] = v['why']
            write_json(f, log)
    write_json(WORK / f'{nxt}_findings.json', fails)
    print(f'{n} verdicts, {len(fails)} failed: {nxt}_findings.json')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    cmd, r, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    if cmd in ('plan', 'checks'):
        {'plan': plan, 'checks': checks}[cmd](r, *(int(x) for x in rest))
    elif cmd in ('take', 'polish'):
        {'take': take, 'polish': polish}[cmd](r, rest[0])
    else:
        {'try': check, 'apply': apply}[cmd](r, rest)

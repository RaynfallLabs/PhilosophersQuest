"""Build the live geography bank from the finished units (plan section 4, step 5).

    py -m bankbuild.geography_refresh.build_bank            # counts only (dry run)
    py -m bankbuild.geography_refresh.build_bank --write    # archive the old bank, write the new one

Reads every unit that has a saved `card.json`, keeps its final questions
minus the ones listed in `pick.json` and `pick_T<n>.json` ({"drop": {"<hash>": "<why>"}},
specs/PICK.md), and writes
  data/questions/geography.json          [{tier, question, answer, choices, context, topic}]
  data/question_contexts/geography.json  {topic: {title, context_blurb, teaches}}
`teaches` keeps only the kept questions' sentences. The old bank and cards are
copied once to bankbuild/geography/_pre_refresh_backup/ and never deleted.
Before it writes, the card gate runs again on each card as it will ship (its
packet's questions minus the dropped ones, `teaches` trimmed): a dropped
question can stop excusing a name the card says, so the card would name two
of a kept question's wrong choices. `--write` refuses while one fails.
The geography strands are per question (places, land, climate, people, maps), so the
counts are by each question's own strand.
"""
from __future__ import annotations

import json
import shutil
import sys
from collections import Counter

from bankbuild.cards.common import stem_hash
from bankbuild.geography_refresh.common import HERE, ROOT, STRANDS, UNITS_DIR, load_units, read_json

QUESTIONS = ROOT / 'data' / 'questions' / 'geography.json'
CONTEXTS = ROOT / 'data' / 'question_contexts' / 'geography.json'
BACKUP = ROOT / 'bankbuild' / 'geography' / '_pre_refresh_backup'
PICK = HERE / 'pick.json'
FIELDS = ('tier', 'question', 'answer', 'choices', 'context', 'topic')


def drops() -> dict[str, str]:
    drop = dict((read_json(PICK, {}) or {}).get('drop', {}))
    for f in sorted(HERE.glob('pick_T*.json')):      # the per-tier picks (specs/PICK.md)
        drop.update((read_json(f, {}) or {}).get('drop', {}))
    return drop


def shipped_card_errors(contexts: dict) -> dict[str, list[str]]:
    """The card gate on each card that lost a question to the pick, with only
    the kept questions (packets in _cards/geography/, where the build left them)."""
    from bankbuild.cards.gate import check_card
    drop = drops()
    latest = {}          # a unit carded twice (a pilot, then again) keeps its last packet
    for pin in sorted((ROOT / '_cards' / 'geography').glob('b*_in.json')):
        if pin.name.endswith('_judge_in.json'):
            continue
        for t in (read_json(pin, {}) or {}).get('topics', []):
            latest[t['topic']] = t
    out = {}
    for uid, t in latest.items():
        if uid not in contexts or not any(q['hash'] in drop for q in t['questions']):
            continue
        pkt = dict(t, questions=[q for q in t['questions'] if q['hash'] not in drop])
        errs = check_card(pkt, contexts[uid])
        if errs:
            out[uid] = errs
    return out


def assemble() -> tuple[list[dict], dict, Counter, list[str]]:
    drop = drops()
    questions, contexts, counts, missing = [], {}, Counter(), []
    for u in load_units():
        uid = u['id']
        card = read_json(UNITS_DIR / uid / 'card.json')
        final = read_json(UNITS_DIR / uid / 'final.json')
        if not card or not final:
            missing.append(uid)
            continue
        kept = []
        for q in final['questions']:
            h = stem_hash(q['question'])
            if h in drop:
                continue
            row = {k: q[k] for k in FIELDS if k in q}
            row['tier'] = int(u['tier'])
            row['topic'] = uid
            kept.append((h, row))
            counts[(int(u['tier']), q.get('strand', '?'))] += 1
        questions.extend(r for _, r in kept)
        hashes = {h for h, _ in kept}
        contexts[uid] = {
            'title': u['title'],
            'context_blurb': card['context_blurb'],
            'teaches': {h: s for h, s in (card.get('teaches') or {}).items() if h in hashes},
        }
    return questions, contexts, counts, missing


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    questions, contexts, counts, missing = assemble()
    tiers = Counter(q['tier'] for q in questions)
    for t in sorted(tiers):
        row = {s: counts[(t, s)] for s in STRANDS}
        print(f'T{t}: {tiers[t]:4}  ' + '  '.join(f'{s} {n}' for s, n in row.items()))
    print(f'total {len(questions)} questions in {len(contexts)} units; {len(missing)} units not finished')
    if missing:
        print('  not finished: ' + ', '.join(missing))
    if '--write' not in sys.argv:
        return
    if missing:
        raise SystemExit('refusing to write: some units are not finished')
    bad = shipped_card_errors(contexts)
    for uid, errs in bad.items():
        print(f'card fails once trimmed: {uid}: ' + '; '.join(errs))
    if bad:
        raise SystemExit('refusing to write: a card fails the gate with only its kept questions')
    BACKUP.mkdir(parents=True, exist_ok=True)
    for src, name in ((QUESTIONS, 'geography_questions.json'), (CONTEXTS, 'geography_contexts.json')):
        dst = BACKUP / name
        if not dst.exists():
            shutil.copy2(src, dst)
    QUESTIONS.write_text(json.dumps(questions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    CONTEXTS.write_text(json.dumps(contexts, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {QUESTIONS.relative_to(ROOT)} and {CONTEXTS.relative_to(ROOT)}; old bank kept in {BACKUP.relative_to(ROOT)}')


if __name__ == '__main__':
    main()

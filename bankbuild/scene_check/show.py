"""Print a bank's questions whole beside the reader's verdict: show.py <bank> [clear|thin|gap ...]"""
import json
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
bank, want = sys.argv[1], sys.argv[2:] or ['gap', 'thin', 'clear']
qs = json.loads((H / 'sample.json').read_text(encoding='utf-8'))[bank]
a, b, v = (json.loads((H / f'{bank}_{n}.json').read_text(encoding='utf-8')) for n in ('notes_A', 'notes_B', 'verdicts'))
for w in want:
    for q in qs:
        h = q['hash']
        if v[h]['verdict'] != w:
            continue
        print(f"\n[{w.upper()}] {h} T{q['tier']} {q['topic']}\n{q['question']}")
        print('  ' + ' | '.join(('*' if c == q['answer'] else '') + c for c in q['choices']))
        if w != 'clear':
            print('  guessed:', a[h]['guessed'], '\n  could be:', a[h]['could_be'])
            print('  fits:', {k: x for k, x in b[h]['fits'].items() if k != q['answer']})
            print('  asking:', v[h]['left_asking'], '\n  needs:', v[h]['needs'], '\n  context:', q['context'])

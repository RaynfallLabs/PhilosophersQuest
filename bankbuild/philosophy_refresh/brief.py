"""Write an agent's brief to a file, so the lead's prompt is two lines.

    py -m bankbuild.philosophy_refresh.brief research <id>
    py -m bankbuild.philosophy_refresh.brief judge <id,id,...>
    py -m bankbuild.philosophy_refresh.brief factcheck <id>
    py -m bankbuild.philosophy_refresh.brief revise <id,id,...>
    py -m bankbuild.philosophy_refresh.brief recheck <id,id,...>
    py -m bankbuild.philosophy_refresh.brief card <batch>
    py -m bankbuild.philosophy_refresh.brief reader <batch,batch,...>

Prints the brief's path (in `_briefs/`, untracked). Each brief names the
spec, the units, their neighbours (other units on the same thinkers, with
their keyed answers once they have questions), what the other banks already
ask (`overlap.py`), the lead's notes, and the hard rules.
"""
from __future__ import annotations

import contextlib
import io
import sys

from bankbuild.philosophy_refresh.common import HERE, ROOT, load_units, unit_questions

BRIEFS = HERE / '_briefs'
PILOT = {1: 'three-teachers-of-athens', 2: 'the-stoics-what-is-up-to-us', 3: 'machiavelli-more-and-erasmus',
         4: 'hobbes-locke-and-rousseau', 5: 'kant-bentham-and-mill'}
PY = 'C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe'
RULES = f"""## Hard rules
- Do NOT spawn sub-agents or workflows; do all the work in this agent.
- Never delete or overwrite a path you did not create; write only the files your step's spec names.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Do not run pytest. Do not touch git.
- Python is `{PY}` with the environment variables PYTHON_MANAGER_AUTOMATIC_INSTALL=false and
  PYTHONIOENCODING=utf-8 (use it wherever a spec says `py` or `python`).
- Read the web with WebSearch and WebFetch only: no downloads to disk, no installs. If WebSearch is
  unavailable or its allowance runs out, keep going with WebFetch on direct URLs: Grokipedia
  https://grokipedia.com/page/<Title_With_Underscores>, the Stanford Encyclopedia
  https://plato.stanford.edu/entries/<name>/, the IEP https://iep.utm.edu/<name>/, Wikipedia
  https://en.wikipedia.org/wiki/<Title>, Perseus, Project Gutenberg and Wikisource. Never key a fact
  you could not source; say so in your final message.
- They/them is only plural: every individual is he, she or it, in everything you write.
"""
STANCE = """## This is a STANCE unit (config `framing`, moral_vision 3.10)
Present, never preach. Attribute every claim to the person who made it. Steel-man the view the bank
does not hold before the question answers it; never strawman, never sneer. One answer defensible on the
record. Where the bank LEANS (moral realism, the record of communist regimes, negative rights), the key
follows the lean, and a question that goes neutral there has failed. Read the unit's framing note.
The lean is in the KEY, never in the shape of the choices: the key must not be the only kind, humane or
reasonable-sounding choice. Wrong choices are real positions people held at the time (other defenders who
argued it differently or for other reasons, a middle way, a rival's real case), so a reader has to know who
said what. (Learned on the-valladolid-debate, 2026-12-08: the judge sent back every question for this.)
"""
FALLACIES = """## This is a FALLACY unit (Brandon, 2026-12-07)
"Definitely include the common fallacies; how they work. Not a logic DRILL, just an explanation."
Every question EXPLAINS a fallacy: what the move does, why it fails (the real distinction it blurs),
where its name comes from, or who named it. A short everyday or historical illustration is fine; a long
scenario to diagnose is the old drill and is not; a current political or culture-war example never.
The unit has no thinker of its own, so tag questions `ideas` or `how`; it needs no `lives` question.
"""
LIVES = """## Life facts must matter (Brandon, 2026-12-07)
No bare place, date, language, habit or oddity. A life fact is asked together with what it led to or
explains in the thinker's thought or work, and that link is in the question itself. The pilot units'
`lives` questions were written before this ruling: copy their sourcing, not those questions.
"""


def _pattern(name: str):
    from bankbuild.philosophy_refresh.overlap import pattern
    return pattern(name)


def neighbours(u: dict, units: list[dict]) -> list[str]:
    out = []
    names = u.get('thinkers') or []
    fallacy = (u.get('framing_note') or '').startswith('FALLACIES')
    for o in units:
        if o['id'] == u['id']:
            continue
        shared = [n for n in names for m in (o.get('thinkers') or []) if _pattern(n).search(m) or n == m]
        same_kind = fallacy and (o.get('framing_note') or '').startswith('FALLACIES')
        if not shared and not same_kind:
            continue
        _kind, qs = unit_questions(o['id'])
        keys = '; '.join(q['answer'][:50] for q in qs) if qs else 'no questions yet (read its scope and not_here)'
        why = ', '.join(sorted(set(shared))) if shared else 'another fallacy unit'
        out.append(f"- `{o['id']}` (T{o['tier']}; {why}): {keys}")
    return out


def overlap_file(ids: list[str]) -> str:
    from bankbuild.philosophy_refresh import overlap
    buf = io.StringIO()
    argv = sys.argv
    try:
        sys.argv = ['overlap', *ids]
        with contextlib.redirect_stdout(buf):
            overlap.main()
    finally:
        sys.argv = argv
    p = BRIEFS / f'overlap_{ids[0]}.txt'
    p.write_text(buf.getvalue(), encoding='utf-8')
    return p.relative_to(ROOT).as_posix()


def unit_block(u: dict, units: list[dict]) -> list[str]:
    out = [f"### `{u['id']}`: {u['title']} (T{u['tier']}, {u['grade']}th grade, target {u['target_q']} questions)",
           f"Map lines: {', '.join(u.get('map_lines') or [])} (in `bankbuild/philosophy_refresh/curriculum_map.json`).",
           "Its full entry (scope, not_here, lane note, framing note, quarry) is in `bankbuild/philosophy_refresh/units.json`."]
    nb = neighbours(u, units)
    if nb:
        out.append('Units on the same ground (no question may ask a fact one of these owns; a higher tier goes a grade deeper):')
        out += nb
    fn = u.get('framing_note') or ''
    if fn.startswith('STANCE'):
        out.append(STANCE)
    elif fn.startswith('FALLACIES'):
        out.append(FALLACIES)
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    step, arg = sys.argv[1], sys.argv[2]
    BRIEFS.mkdir(exist_ok=True)
    units = load_units()
    by_id = {u['id']: u for u in units}
    lines = [f'# Brief: {step} {arg}', '',
             f'The repo root (your working directory for every command and path) is `{ROOT}`.', '']
    if step in ('research', 'judge', 'factcheck', 'revise', 'recheck'):
        ids = arg.split(',')
        missing = [i for i in ids if i not in by_id]
        if missing:
            raise SystemExit(f'no such units: {missing}')
        spec = {'research': 'RESEARCH_AUTHOR', 'judge': 'JUDGE', 'factcheck': 'FACTCHECK',
                'revise': 'REVISE', 'recheck': 'RECHECK'}[step]
        what = {'research': 'You research and author ONE unit of the rebuilt philosophy quiz bank.',
                'judge': 'You are the adversarial judge for these units of the rebuilt philosophy quiz bank.',
                'factcheck': ('You fact-check ONE unit of the rebuilt philosophy quiz bank.' if len(ids) == 1 else "You fact-check these units of the rebuilt philosophy quiz bank, one after the other, writing each unit's factcheck.json before you start the next."),
                'revise': 'You do the ONE revision round for these units of the rebuilt philosophy quiz bank.',
                'recheck': 'You are the fresh, hostile re-checker for these units of the rebuilt philosophy quiz bank.'}[step]
        lines += [what, '',
                  f'Follow `bankbuild/philosophy_refresh/specs/{spec}.md` exactly: read it first, then the files it names, '
                  'and `bankbuild/philosophy_refresh/lead_notes.md` (the lead\'s cross-unit rulings, which override any older '
                  'not_here line).', '']
        if step == 'research':
            u = by_id[ids[0]]
            lines.append(f"The bar to meet for sourcing and craft: the finished pilot unit of your tier, "
                         f"`bankbuild/philosophy_refresh/units/{PILOT[u['tier']]}/` (final.json, facts.md).")
            lines.append('')
        lines.append(LIVES)
        lines.append('## Your units')
        for i in ids:
            lines += unit_block(by_id[i], units)
            lines.append('')
        if step in ('research', 'judge', 'revise'):
            lines.append(f'What the history, economics and theology banks already ask about these thinkers: '
                         f'`{overlap_file(ids)}`. A CORE fact a student must know may be asked again here in '
                         "philosophy's own attribution form; a near-copy of a history stem may not; otherwise prefer "
                         'facts the other banks do not ask (ruled by Brandon, 2026-12-07).')
            lines.append('')
        if step == 'judge':
            lines.append('Write one `judge.json` per unit. Judge strictly: a unit passes only with 0 high and 0 medium.')
        if step == 'recheck':
            lines.append('Anything you fail is dropped from the bank, so be fair and exact: fail a question only for a '
                         'real remaining problem, and say exactly what it is.')
        if step in ('revise',):
            lines.append('Gate the finals with `py -m bankbuild.philosophy_refresh.gates --kind final '
                         + ' '.join(ids) + '` as the spec says.')
    elif step == 'card':
        b = int(arg)
        lines += ['You write the teaching cards for one batch of the rebuilt philosophy quiz bank.', '',
                  'Follow `bankbuild/philosophy_refresh/specs/CARD.md` exactly; it sits on top of '
                  '`bankbuild/cards/AUTHOR_SPEC.md` (read both whole first).', '',
                  f'Your batch is {b}: `_cards/philosophy/b{b:03d}_in.json` holds the topics with their final '
                  'questions; each unit\'s fact sheet is `bankbuild/philosophy_refresh/units/<topic>/facts.md`. Write '
                  f'`_cards/philosophy/b{b:03d}_cards.json` and pass `py -m bankbuild.cards.gate philosophy {b}`.', '',
                  'Finished cards under these rules, as models: `_cards/philosophy/b901_cards.json` (T5), '
                  '`b902_cards.json` (T1-T3) and `b903_cards.json` (T4). The earlier writers\' lessons: the quotation '
                  'rule works with fragments of at most 5 words plus paraphrase; split a long famous phrase into two '
                  'short fragments joined by your own words; a paraphrase can rebuild a 6-word run of a stem, so check; '
                  'the length cap bites, so write tight. Introduce every keyed thinker with his age and his place, and '
                  'say what his life had to do with his thought.', '',
                  f'Scratch files only in `_cards/philosophy/work_b{b:03d}/`.']
    elif step == 'reader':
        bs = [int(x) for x in arg.split(',')]
        lines += ['You are the hostile cold reader for teaching cards of the rebuilt philosophy quiz bank.', '',
                  'Follow `bankbuild/cards/JUDGE_SPEC.md` exactly (read it first). Your subject is `philosophy` and '
                  'your batches are ' + ', '.join(str(b) for b in bs) + ': for each, read '
                  '`_cards/philosophy/bNNN_judge_in.json`, write `_cards/philosophy/bNNN_judge.json`, then run '
                  '`py -m bankbuild.cards.judge score philosophy NNN`. You know NOTHING about philosophy except what '
                  'each card says: use no outside knowledge, even when you are sure of the answer.', '',
                  'Your final message: the score commands\' output.']
    else:
        raise SystemExit(__doc__)
    lines += ['', RULES, '', 'Your final message is as your spec says (keep it under 150 words).']
    name = f"{step}_{arg.replace(',', '+')}.md"
    if len(name) > 150:
        import hashlib
        name = f"{step}_{arg.split(',')[0]}+{len(arg.split(','))-1}more_{hashlib.sha1(arg.encode()).hexdigest()[:6]}.md"
    p = BRIEFS / name
    p.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(p.relative_to(ROOT).as_posix())


if __name__ == '__main__':
    main()

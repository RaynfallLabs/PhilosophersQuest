"""Write an agent's brief to a file, so the lead's prompt is two lines.

    py -m bankbuild.economics_refresh.brief research <id>
    py -m bankbuild.economics_refresh.brief judge <id,id,...>
    py -m bankbuild.economics_refresh.brief factcheck <id>
    py -m bankbuild.economics_refresh.brief revise <id,id,...>
    py -m bankbuild.economics_refresh.brief recheck <id,id,...>
    py -m bankbuild.economics_refresh.brief repair <id,id,...>
    py -m bankbuild.economics_refresh.brief card <batch>
    py -m bankbuild.economics_refresh.brief reader <batch,batch,...>

Prints the brief's path (in `_briefs/`, untracked). Each brief names the
spec, the units, their neighbours (other units on the same names, with
their keyed answers once they have questions), what the other banks already
ask about the unit's names (`overlap.py`; history and philosophy above all), the lead's
notes, and the hard rules.
"""
from __future__ import annotations

import contextlib
import io
import sys

from bankbuild.economics_refresh.common import HERE, ROOT, load_units, map_lines, unit_questions

BRIEFS = HERE / '_briefs'
PILOT: dict[int, str] = {1: 'why-people-trade', 2: 'socialism-and-communism', 3: 'when-the-price-is-held-down',
                         4: 'the-credit-card', 5: 'the-inflation-of-2020-to-2023'}   # tier -> a finished pilot unit of that tier
PY = 'C:/Users/brand/AppData/Local/Python/pythoncore-3.14-64/python.exe'
RULES = f"""## Hard rules
- Do NOT spawn sub-agents or workflows; do all the work in this agent.
- Never delete or overwrite a path you did not create; write only the files your step's spec names.
- Never override LOCALAPPDATA, APPDATA, USERPROFILE or HOME. Do not run pytest. Do not touch git.
- Python is `{PY}` with the environment variables PYTHON_MANAGER_AUTOMATIC_INSTALL=false and
  PYTHONIOENCODING=utf-8 (use it wherever a spec says `py` or `python`).
- Read the web with WebSearch and WebFetch only: no downloads to disk, no installs. If WebSearch is
  unavailable or its allowance runs out, keep going with WebFetch on direct URLs: Grokipedia
  https://grokipedia.com/page/<Title_With_Underscores>, Wikipedia https://en.wikipedia.org/wiki/<Title>,
  Britannica, Econlib (its Encyclopedia of Economics), Mises.org's library and FEE for the economists' own texts,
  the Federal Reserve, the Bureau of Labor Statistics and Congress.gov for figures and laws, the Consumer
  Financial Protection Bureau and the FTC for money tools, museum and university pages. Never
  key a fact you could not source; say so in your final message.
- They/them is only plural: every individual is he, she or it, in everything you write.
"""
OPEN = """## This unit reaches an OPEN question (config `framing`)
The bank keys no answer to it. State the facts plainly and key what someone decided, did or argued, never who
was right. Read the unit's framing note.
"""

STANCE = """## This unit carries a STANCE (config `framing`)
The bank states cause and effect as fact, by the Austrian account, and that is the KEY (a rent cap makes a
shortage). No sentence says who disputes it. Name who did what, in the active voice, in the same plain words
for every party and president. The purpose of a policy is told fairly, in a clause. Every wrong choice is a
belief people really hold or a real mix-up, never a sneer. No judging adjective in the bank's own voice, no
sermon, no invented motive. Read the unit's framing note for what it says plainly.
"""

TOOL = """## This unit teaches a FINANCIAL TOOL (config `tool_rule`; Brandon's ruling)
Tag every question with `side`: "is" (what it is and how it works), "used" (how a careful person uses it and
what it is good for) or "abused" (how it hurts the careless, or how someone cheats with it): at least two of
each, or the gate fails the unit. Show the danger by what it does. Recommend no bank, app, fund, coin or
company; name one only in a documented story. A figure that changes (a rate, a fee, a limit) carries its year
and is never the key. No sums.
"""

def neighbours(u: dict, units: list[dict], hide: tuple[str, ...] = ()) -> list[str]:
    from bankbuild.economics_refresh.overlap import pattern
    out = []
    names = u.get('names') or []
    for o in units:
        if o['id'] == u['id'] or o['id'] in hide:      # a judge never sees the keys of the units it judges
            continue
        shared = sorted({n for n in names for m in (o.get('names') or [])
                         if pattern(n).search(m) or n.lower() == m.lower()})
        if not shared:
            continue
        _kind, qs = unit_questions(o['id'])
        keys = '; '.join(q['answer'][:50] for q in qs) if qs else f'no questions yet; it will hold: {o['scope'][:220]}...'
        out.append(f"- `{o['id']}` (T{o['tier']}; {', '.join(shared[:6])}): {keys}")
    return out


def blind_sheet(uid: str) -> str:
    """The judge's first look: stems and choices in a mixed order, no keys."""
    import random
    from bankbuild.cards.common import stem_hash
    _kind, qs = unit_questions(uid, ('draft',))
    out = [f'# Blind sheet: {uid}', '']
    for q in qs:
        h = stem_hash(q['question'])
        ch = list(q['choices'])
        random.Random(h).shuffle(ch)
        out += [f'## {h}', q['question'], *(f'- {c}' for c in ch), '']
    p = BRIEFS / f'blind_{uid}.txt'
    p.write_text('\n'.join(out), encoding='utf-8')
    return p.relative_to(ROOT).as_posix()


def overlap_file(ids: list[str]) -> str:
    from bankbuild.economics_refresh import overlap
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


def unit_block(u: dict, units: list[dict], hide: tuple[str, ...] = ()) -> list[str]:
    lines = map_lines()
    out = [f"### `{u['id']}`: {u['title']} (T{u['tier']}, {u['grade']}th grade, {u.get('shape', '')} unit, strand {u.get('strand', '')}, "
           f"target {u['target_q']} questions)",
           'Its entry in units.json is copied here whole (that file is long: do not open it).',
           '- **Map lines:** ' + ' '.join(f"{i}: {lines[i]['text']}" for i in u.get('map_lines') or [] if i in lines),
           f"- **Scope:** {u['scope']}",
           f"- **Not here:** {u.get('not_here') or 'nothing named'}",
           f"- **Framing note:** {u.get('framing_note') or 'none'}",
           f"- **Lane note:** {u.get('lane_note') or 'none'}",
           f"- **Names:** {', '.join(u.get('names') or [])}",
           f"- **Old-bank topics to quarry (every fact unverified):** {', '.join(u.get('quarry') or []) or 'none'}"]
    nb = neighbours(u, units, hide)
    if nb:
        out.append('Units on the same names (no question may key a fact one of these owns; a higher tier goes a '
                   'grade deeper):')
        out += nb
    fn = u.get('framing_note') or ''
    if fn.startswith(('OPEN', 'CONTESTED')):
        out.append(OPEN)
    if fn.startswith('STANCE'):
        out.append(STANCE)
    if u.get('shape') == 'tool':
        out.append(TOOL)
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
        what = {'research': 'You research and author ONE unit of the rebuilt economics quiz bank.',
                'judge': 'You are the adversarial judge for these units of the rebuilt economics quiz bank.',
                'factcheck': ('You fact-check ONE unit of the rebuilt economics quiz bank.' if len(ids) == 1 else
                              "You fact-check these units of the rebuilt economics quiz bank, one after the other, "
                              "writing each unit's factcheck.json before you start the next."),
                'revise': 'You do the ONE revision round for these units of the rebuilt economics quiz bank.',
                'recheck': 'You are the fresh, hostile re-checker for these units of the rebuilt economics quiz bank.'}[step]
        if step == 'judge':
            lines += [what, '',
                      f'Follow `bankbuild/economics_refresh/specs/{spec}.md` exactly: read it first. Then answer the BLIND '
                      'SHEETS named below, and write down every pick, before you open any other file. Only after that '
                      'read the files the spec names and `bankbuild/economics_refresh/lead_notes.md` (the lead\'s '
                      'cross-unit rulings, which override any older not_here line; it gives some keys away).', '']
        else:
            lines += [what, '',
                      f'Follow `bankbuild/economics_refresh/specs/{spec}.md` exactly: read it first, then the files it names, '
                      'and `bankbuild/economics_refresh/lead_notes.md` (the lead\'s cross-unit rulings, which override any '
                      'older not_here line).', '']
        if step == 'research':
            u = by_id[ids[0]]
            pilot = PILOT.get(u['tier'])
            if pilot and pilot != u['id'] and (HERE / 'units' / pilot / 'final.json').exists():
                lines.append(f"The bar to meet for sourcing and craft: the finished pilot unit of your tier, "
                             f"`bankbuild/economics_refresh/units/{pilot}/` (final.json, facts.md).")
                lines.append('')
        lines.append('## Your units')
        for i in ids:
            lines += unit_block(by_id[i], units, tuple(ids) if step == 'judge' else ())
            if step == 'judge':
                lines.append(f'BLIND SHEET (read it before draft.json, as the spec says): `{blind_sheet(i)}`')
            lines.append('')
        if step in ('research', 'judge', 'revise'):
            lines.append(f'What the other banks already ask about these names: `{overlap_file(ids)}` (each line carries '
                         'the bank, tier, topic and stem hash). Never key a fact another bank keys, nor a fact another '
                         'bank gives in its stem. The one exception is a SHARED CORE FACT (config `lanes`): a bedrock '
                         'fact a kid\'s economics would have a hole without, asked from '
                         'the side of the why, with `"twin": "<bank>:<stem hash>"` on the question. At most two a '
                         'unit; the lead decides.')
            lines.append('')
        if step == 'judge':
            lines.append('Write one `judge.json` per unit. Judge strictly: a unit passes only with 0 high and 0 medium.')
        if step == 'recheck':
            lines.append('Anything you fail is dropped from the bank, so be fair and exact: fail a question only for a '
                         'real remaining problem, and say exactly what it is.')
        if step == 'revise':
            lines.append('Gate the finals with `py -m bankbuild.economics_refresh.gates --kind final '
                         + ' '.join(ids) + '` as the spec says.')
    elif step == 'repair':
        from bankbuild.cards.common import stem_hash
        from bankbuild.economics_refresh.common import UNITS_DIR, read_json
        lines += ['You repair the questions of the rebuilt economics quiz bank whose stems a reader could not follow.', '',
                  'Follow `bankbuild/economics_refresh/specs/REPAIR.md` exactly: read it first, then the files it names.', '',
                  '## Your questions']
        for uid in arg.split(','):
            u = by_id[uid]
            seen = read_json(UNITS_DIR / uid / 'scene.json', {}) or {}
            lines += ['', f"### `{uid}`: {u['title']} (T{u['tier']}, {u['grade']}th grade)"]
            for q in unit_questions(uid, ('final',))[1]:
                h = stem_hash(q['question'])
                v = seen.get(h) or {}
                if v.get('verdict') not in ('gap', 'thin'):
                    continue
                lines += ['', f"**{h}: {v['verdict'].upper()}**", q['question'], *(f'- {c}' for c in q['choices']),
                          f"KEY: {q['answer']}", f"CONTEXT: {q['context']}",
                          f"The reader had to guess: {v.get('guessed')}", f"It could also be: {v.get('could_be')}",
                          f"He was left asking: {v.get('left_asking')}", f"He needs: {v.get('needs')}"]
    elif step == 'card':
        b = int(arg)
        lines += ['You write the teaching cards for one batch of the rebuilt economics quiz bank.', '',
                  'Follow `bankbuild/economics_refresh/specs/CARD.md` exactly; it sits on top of '
                  '`bankbuild/cards/AUTHOR_SPEC.md` (read both whole first).', '',
                  f'Your batch is {b}: `_cards/economics/b{b:03d}_in.json` holds the topics with their final '
                  'questions; each unit\'s fact sheet is `bankbuild/economics_refresh/units/<topic>/facts.md`. Write '
                  f'`_cards/economics/b{b:03d}_cards.json` and pass `py -m bankbuild.cards.gate economics {b}`.', '',
                  'Finished cards from the earlier refreshes, as models of the one-tier lesson: '
                  'the `card.json` of any unit in `bankbuild/history_refresh/units/` or '
                  '`bankbuild/philosophy_refresh/units/`. The earlier '
                  'writers\' lessons: a paraphrase can rebuild a 6-word run of a stem, so check; the length cap '
                  'bites, so write tight; never name two of one question\'s wrong choices.', '',
                  f'Scratch files only in `_cards/economics/work_b{b:03d}/`.']
    elif step == 'reader':
        bs = [int(x) for x in arg.split(',')]
        lines += ['You are the hostile cold reader for teaching cards of the rebuilt economics quiz bank.', '',
                  'Follow `bankbuild/cards/JUDGE_SPEC.md` exactly (read it first). Your subject is `economics` and '
                  'your batches are ' + ', '.join(str(b) for b in bs) + ': for each, read '
                  '`_cards/economics/bNNN_judge_in.json`, write `_cards/economics/bNNN_judge.json`, then run '
                  '`py -m bankbuild.cards.judge score economics NNN`. You know NOTHING about economics except what '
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

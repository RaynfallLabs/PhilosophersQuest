"""Write an agent's brief to a file, so the lead's prompt is two lines.

    py -m bankbuild.history_refresh.brief research <id>
    py -m bankbuild.history_refresh.brief judge <id,id,...>
    py -m bankbuild.history_refresh.brief factcheck <id>
    py -m bankbuild.history_refresh.brief revise <id,id,...>
    py -m bankbuild.history_refresh.brief recheck <id,id,...>
    py -m bankbuild.history_refresh.brief card <batch>
    py -m bankbuild.history_refresh.brief reader <batch,batch,...>

Prints the brief's path (in `_briefs/`, untracked). Each brief names the
spec, the units, their neighbours (other units on the same names, with
their keyed answers once they have questions), what the other banks already
ask about the unit's names (`overlap.py`; philosophy above all), the lead's
notes, and the hard rules.
"""
from __future__ import annotations

import contextlib
import io
import sys

from bankbuild.history_refresh.common import HERE, ROOT, load_units, unit_questions

BRIEFS = HERE / '_briefs'
PILOT: dict[int, str] = {1: 'the-american-revolution', 2: 'the-roman-republic', 3: 'the-renaissance',
                         4: 'the-road-to-the-civil-war', 5: 'stalins-soviet-union'}   # tier -> a finished pilot unit of that tier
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
  Britannica, the National Archives, the Library of Congress, Yale's Avalon Project (documents), the National
  Park Service, museum and university pages. Never
  key a fact you could not source; say so in your final message.
- They/them is only plural: every individual is he, she or it, in everything you write.
"""
OPEN = """## This unit reaches an OPEN question (config `framing`, moral_vision 3.10)
The bank is NEUTRAL here. The facts are stated plainly and every judgement is attributed to the people who
made it ("Truman said the bombs saved lives; Admiral Leahy said they were not needed"). Key what someone
argued, decided or did, never who was right. Read the unit's framing note.
"""

STANCE = """## This unit carries a STANCE (config `framing`, moral_vision 3 and 3.10)
The lean is in the KEY and in what the unit chooses to teach, never in the shape of the choices or a
sermon. State the record plainly in the third person and the active voice, naming who gave the order and
who carried it out; give a count as a range with whose count it is when historians differ; attribute a
defender's argument to the man who made it, at its strongest. Every wrong choice is a real claim or a real
mix-up, never a sneer and never an insult to the victims. Banned in the bank's own voice: "shameful",
"heroic", "evil", "glorious", "tragically", "sadly" and their kin: the deed carries the judgement. Read the
unit's framing note for the lean it carries.
"""

def neighbours(u: dict, units: list[dict]) -> list[str]:
    from bankbuild.history_refresh.overlap import pattern
    out = []
    names = u.get('names') or []
    for o in units:
        if o['id'] == u['id']:
            continue
        shared = sorted({n for n in names for m in (o.get('names') or [])
                         if pattern(n).search(m) or n.lower() == m.lower()})
        if not shared:
            continue
        _kind, qs = unit_questions(o['id'])
        keys = '; '.join(q['answer'][:50] for q in qs) if qs else 'no questions yet (read its scope and not_here)'
        out.append(f"- `{o['id']}` (T{o['tier']}; {', '.join(shared[:6])}): {keys}")
    return out


def overlap_file(ids: list[str]) -> str:
    from bankbuild.history_refresh import overlap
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
    out = [f"### `{u['id']}`: {u['title']} (T{u['tier']}, {u['grade']}th grade, {u.get('shape', '')} unit, "
           f"target {u['target_q']} questions)",
           (f"Map lines: {', '.join(u['map_lines'])} (in `bankbuild/history_refresh/curriculum_map.json`)."
            if u.get('map_lines') else
            "Map lines: none yet."),
           "Its full entry (names, scope, not_here, lane note, framing note, quarry) is in "
           "`bankbuild/history_refresh/units.json`."]
    nb = neighbours(u, units)
    if nb:
        out.append('Units on the same names (no question may key a fact one of these owns; a higher tier goes a '
                   'grade deeper):')
        out += nb
    fn = u.get('framing_note') or ''
    if fn.startswith(('OPEN', 'CONTESTED')):
        out.append(OPEN)
    if fn.startswith('STANCE'):
        out.append(STANCE)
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
        what = {'research': 'You research and author ONE unit of the rebuilt history quiz bank.',
                'judge': 'You are the adversarial judge for these units of the rebuilt history quiz bank.',
                'factcheck': ('You fact-check ONE unit of the rebuilt history quiz bank.' if len(ids) == 1 else
                              "You fact-check these units of the rebuilt history quiz bank, one after the other, "
                              "writing each unit's factcheck.json before you start the next."),
                'revise': 'You do the ONE revision round for these units of the rebuilt history quiz bank.',
                'recheck': 'You are the fresh, hostile re-checker for these units of the rebuilt history quiz bank.'}[step]
        lines += [what, '',
                  f'Follow `bankbuild/history_refresh/specs/{spec}.md` exactly: read it first, then the files it names, '
                  'and `bankbuild/history_refresh/lead_notes.md` (the lead\'s cross-unit rulings, which override any '
                  'older not_here line).', '']
        if step == 'research':
            u = by_id[ids[0]]
            pilot = PILOT.get(u['tier'])
            if pilot and pilot != u['id'] and (HERE / 'units' / pilot / 'final.json').exists():
                lines.append(f"The bar to meet for sourcing and craft: the finished pilot unit of your tier, "
                             f"`bankbuild/history_refresh/units/{pilot}/` (final.json, facts.md).")
                lines.append('')
        lines.append('## Your units')
        for i in ids:
            lines += unit_block(by_id[i], units)
            lines.append('')
        if step in ('research', 'judge', 'revise'):
            lines.append(f'What the other banks already ask about these names: `{overlap_file(ids)}` (each line carries '
                         'the bank, tier, topic and stem hash). Never key a fact another bank keys, nor a fact another '
                         'bank gives in its stem. The one exception is a SHARED CORE FACT (config `lanes`): a bedrock '
                         'fact a kid\'s history would have a hole without (Jefferson wrote the Declaration), asked from '
                         'the side of the deed, with `"twin": "<bank>:<stem hash>"` on the question. At most two a '
                         'unit; the lead decides.')
            lines.append('')
        if step == 'judge':
            lines.append('Write one `judge.json` per unit. Judge strictly: a unit passes only with 0 high and 0 medium.')
        if step == 'recheck':
            lines.append('Anything you fail is dropped from the bank, so be fair and exact: fail a question only for a '
                         'real remaining problem, and say exactly what it is.')
        if step == 'revise':
            lines.append('Gate the finals with `py -m bankbuild.history_refresh.gates --kind final '
                         + ' '.join(ids) + '` as the spec says.')
    elif step == 'card':
        b = int(arg)
        lines += ['You write the teaching cards for one batch of the rebuilt history quiz bank.', '',
                  'Follow `bankbuild/history_refresh/specs/CARD.md` exactly; it sits on top of '
                  '`bankbuild/cards/AUTHOR_SPEC.md` (read both whole first).', '',
                  f'Your batch is {b}: `_cards/history/b{b:03d}_in.json` holds the topics with their final '
                  'questions; each unit\'s fact sheet is `bankbuild/history_refresh/units/<topic>/facts.md`. Write '
                  f'`_cards/history/b{b:03d}_cards.json` and pass `py -m bankbuild.cards.gate history {b}`.', '',
                  'Finished cards from the earlier refreshes, as models of the one-tier lesson: '
                  'the `card.json` of any unit in `bankbuild/geography_refresh/units/` or '
                  '`bankbuild/philosophy_refresh/units/`. The earlier '
                  'writers\' lessons: a paraphrase can rebuild a 6-word run of a stem, so check; the length cap '
                  'bites, so write tight; never name two of one question\'s wrong choices.', '',
                  f'Scratch files only in `_cards/history/work_b{b:03d}/`.']
    elif step == 'reader':
        bs = [int(x) for x in arg.split(',')]
        lines += ['You are the hostile cold reader for teaching cards of the rebuilt history quiz bank.', '',
                  'Follow `bankbuild/cards/JUDGE_SPEC.md` exactly (read it first). Your subject is `history` and '
                  'your batches are ' + ', '.join(str(b) for b in bs) + ': for each, read '
                  '`_cards/history/bNNN_judge_in.json`, write `_cards/history/bNNN_judge.json`, then run '
                  '`py -m bankbuild.cards.judge score history NNN`. You know NOTHING about history except what '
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

"""Encounter schema: loader normalisation and the runtime rules every
encounter screen shares (DEEDS_KARMA_DESIGN.md section 4).

Pure module. ``normalise`` is called by both loaders (``npc_encounters`` and
``flavor_encounters``, which loads ``data/flavor_encounters.json``). Its defaults leave existing
content behaving exactly as before: every new field is absent, meaning off.

One option is one outcome. An option without ``quiz`` is its own outcome
object; an option with ``quiz`` has ``pass`` and ``fail`` outcome objects.

An option's ``cost`` is a price the hero knowingly pays: it is quoted in the
label and checked against the purse before the choice. What an outcome takes
from the hero (a purse cut, a trap's toll) is its ``loss``: never quoted,
never checked, taken when the outcome lands. A scene with more than one
``truths`` reads the same in every truth; its branches differ by
``by_truth``. An outcome's ``fight`` begins as its ``fight_start`` says.

The full validator (karma rules P5-P12, stakes table, references, lint)
lives in ``tools/encounters/validate.py``.
"""
from __future__ import annotations

import deeds

ROLES = ('anchor', 'story')
STAKES = ('light', 'medium', 'high')
QUIZ_MODES = ('threshold', 'chain', 'escalator_threshold', 'escalator_chain')
MAX_VISIBLE = 4

# Anchor blocks (npc_encounters._BLOCKS): block -> (first floor, last floor).
_BLOCK_FLOORS = {1: (3, 9), 2: (11, 19), 3: (21, 29), 4: (31, 39), 5: (41, 49),
                 6: (51, 59), 7: (61, 69), 8: (71, 79), 9: (81, 89), 10: (91, 98)}


def normalise(enc: dict, *, source: str) -> dict:
    """Apply the schema defaults to one encounter, in place, and return it.

    ``source`` is ``'npc'`` (data/npc_encounters.json: the block anchors) or
    ``'flavor'`` (the flavor list). Only absent keys are filled.
    """
    if source not in ('npc', 'flavor'):
        raise ValueError(f'unknown encounter source: {source!r}')
    role = enc.setdefault('role', 'anchor' if source == 'npc' else 'story')
    enc.setdefault('stakes', 'medium' if role == 'anchor' else 'light')
    if 'band' not in enc:
        if 'min_level' in enc and 'max_level' in enc:
            enc['band'] = [int(enc['min_level']), int(enc['max_level'])]
        elif enc.get('block') in _BLOCK_FLOORS:
            enc['band'] = list(_BLOCK_FLOORS[enc['block']])
    if enc.get('chain_after'):
        # The old link ("place me whenever my opener is in the run, whatever
        # the hero chose there") is gone: the opener's outcome schedules the
        # follow-up instead. Old content still loads, as a follow-up nothing
        # rolls; the validator reports it as an error.
        import warnings
        warnings.warn(f"{enc.get('tag')}: 'chain_after' is retired; schedule it from "
                      "the opener's outcome", stacklevel=2)
        enc['callback_only'] = True
    return enc


def normalise_all(encs, *, source: str):
    for e in encs:
        normalise(e, source=source)
    return encs


# ---------------------------------------------------------------- options

def is_quiz(opt: dict) -> bool:
    return isinstance(opt.get('quiz'), dict)


def has_naive_sibling(enc: dict, opt: dict | None = None) -> bool:
    """Does the encounter offer a blind-help option (``naive: true``) other
    than ``opt``? Judgment only counts where the careless road was open."""
    return any(o.get('naive') and o is not opt for o in enc.get('options') or ())


def visible_options(enc: dict, ctx: dict, used=()) -> list:
    """The options shown, as ``[(raw_index, option), ...]`` in data order.

    An option whose ``requires`` fails, or whose ``forbids`` holds, is not
    shown (never greyed out). Within a ``hidden_group`` only the first
    passing option is shown. Options already used in a ``then: "options"``
    encounter are gone. At most four are shown.
    """
    used = set(used or ())
    groups_taken = set()
    out = []
    for i, opt in enumerate(enc.get('options') or ()):
        if i in used:
            continue
        if opt.get('requires') and not deeds.check(opt['requires'], ctx):
            continue
        if opt.get('forbids') and deeds.check(opt['forbids'], ctx):
            continue
        grp = opt.get('hidden_group')
        if grp is not None:
            if grp in groups_taken:
                continue
            groups_taken.add(grp)
        out.append((i, opt))
        if len(out) >= MAX_VISIBLE:
            break
    return out


def encounter_allowed(enc: dict, ctx: dict) -> bool:
    """May this encounter spawn now (its own ``requires`` / ``forbids``)?"""
    if enc.get('requires') and not deeds.check(enc['requires'], ctx):
        return False
    if enc.get('forbids') and deeds.check(enc['forbids'], ctx):
        return False
    return True


def resolve_text(enc: dict, ctx: dict) -> str:
    """The scene text: the first ``text_variants`` entry whose ``when``
    holds, else ``text``."""
    for v in enc.get('text_variants') or ():
        if deeds.check(v.get('when'), ctx):
            return v.get('text', enc.get('text', ''))
    return enc.get('text', '')


def resolve_outcome(o: dict, ctx: dict) -> str:
    for v in o.get('outcome_variants') or ():
        if deeds.check(v.get('when'), ctx):
            return v.get('outcome', o.get('outcome', ''))
    return o.get('outcome', '')


def resolve_chronicle(o: dict, ctx: dict):
    """The journal line for an outcome: the first matching
    ``outcome_variants`` entry that carries its own ``chronicle`` (I wore it
    / I carried it), else the outcome's own."""
    for v in o.get('outcome_variants') or ():
        if deeds.check(v.get('when'), ctx):
            return v.get('chronicle', o.get('chronicle'))
    return o.get('chronicle')


def quiz_passed(spec: dict, result) -> bool:
    """Threshold modes pass on ``result.success``; chain modes pass when the
    chain reached ``pass_at`` (default: the engine's own success)."""
    mode = spec.get('mode', 'threshold')
    if mode in ('chain', 'escalator_chain') and spec.get('pass_at') is not None:
        return int(getattr(result, 'score', 0) or 0) >= int(spec['pass_at'])
    return bool(getattr(result, 'success', False))


def option_branches(opt: dict) -> list:
    """The outcome objects an option can lead to: itself, or pass and fail.
    A branch that reads differently by the scene's truth (``by_truth``) is
    followed by each truth's reading, a ``TruthVariant`` whose ``source`` is
    the branch it was made from."""
    if is_quiz(opt):
        out = [b for b in (opt.get('pass'), opt.get('fail')) if isinstance(b, dict)]
        # A fail that reads by how many rounds were won (senet): each is an
        # outcome too.
        out += [b for _k, b in sorted((opt.get('fail_by_correct') or {}).items())
                if isinstance(b, dict)]
    else:
        out = [opt]
    return out + [v for b in out for v in truth_variants(b)]


# ---------------------------------------------------------------- truths
#
# A lure need not always be a lie (Brandon, 2026-11-27: "Path needs some real
# review and work"). An encounter may hold more than one truth: the crying
# girl's father is really hurt, or the men with clubs are waiting. The truth
# is rolled once a run from the Road's seed and the encounter's tag, so it
# holds across a save and a reload and when the hero walks away and comes
# back. The scene and the menu read the same in every truth; only what
# happens differs, and looking harder (the quiz) is how the hero tells.

class TruthVariant(dict):
    """One branch as it reads in one truth: the branch with that truth's
    ``by_truth`` overrides laid over it. ``source`` is the branch it was made
    from, ``truth`` the truth's name."""
    __slots__ = ('source', 'truth')


def truths_of(enc) -> dict:
    """An encounter's truths as ``{name: weight}``, weights positive ints.
    Empty for an encounter with one truth (every encounter but a lure)."""
    raw = (enc or {}).get('truths') if isinstance(enc, dict) else None
    if not isinstance(raw, dict):
        return {}
    out = {}
    for name, w in raw.items():
        try:
            w = int(w)
        except (TypeError, ValueError):
            continue
        if isinstance(name, str) and name and w > 0:
            out[name] = w
    return out


def roll_truth(enc, seed) -> str | None:
    """Which truth holds for this encounter in this run: a weighted draw on a
    private generator keyed by the run's seed and the encounter's tag. Never
    touches the shared ``random`` stream; the same seed and tag always give
    the same truth. None for an encounter with one truth."""
    weights = truths_of(enc)
    if not weights:
        return None
    import random
    import zlib
    key = f"truth:{(enc or {}).get('tag', '')}".encode('utf-8')
    rng = random.Random((int(seed or 0) ^ zlib.crc32(key)) & 0xFFFFFFFFFFFFFFFF)
    names = sorted(weights)
    r = rng.random() * sum(weights.values())
    for name in names:
        r -= weights[name]
        if r < 0:
            return name
    return names[-1]


def resolve_truth(branch, truth):
    """The branch as it reads in ``truth``: its ``by_truth[truth]`` keys laid
    over the rest (a key set to null is taken away). A branch with no reading
    for that truth, or no truth at all, is returned as it is."""
    if not isinstance(branch, dict):
        return branch
    over = (branch.get('by_truth') or {}).get(truth) if truth else None
    if not isinstance(over, dict):
        return branch
    out = TruthVariant({k: v for k, v in branch.items() if k != 'by_truth'})
    for k, v in over.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    out.source = branch
    out.truth = truth
    return out


def truth_variants(branch) -> list:
    """Every truth's own reading of ``branch`` (those its ``by_truth`` names)."""
    if not isinstance(branch, dict) or not isinstance(branch.get('by_truth'), dict):
        return []
    return [resolve_truth(branch, t) for t in sorted(branch['by_truth'])
            if isinstance(branch['by_truth'].get(t), dict)]


def source_branch(b):
    """The branch a truth's reading was made from (the branch itself when it
    is not a reading)."""
    return getattr(b, 'source', None) or b


# ---------------------------------------------------------------- fights
#
# How an outcome's fight begins (Brandon, 2026-11-27: seeing through the
# crying girl's trap set three bandits on him who all struck before he could
# move). The story says who has the jump on whom, and the fight starts so:
#   ambush   - they are on the hero and strike first (the nearest tiles; the
#              turn the scene closes on is theirs);
#   standoff - they are in sight a few steps off and square up: no free blow
#              either way, the hero moves first;
#   caught   - the hero has the jump on them: a few steps off and unready,
#              they lose the turn the scene closes on and the hero's first
#              action too.
FIGHT_STARTS = ('ambush', 'standoff', 'caught')
DEFAULT_FIGHT_START = 'standoff'
# Chebyshev distance from the hero each start places its foes at (best
# first; the nearest free reachable tile outside it when none is free).
FIGHT_START_RANGE = {'ambush': (1, 99), 'standoff': (3, 5), 'caught': (2, 3)}
# Hero actions the foes wait out before their first turn: the scene's close
# counts as one.
FIGHT_START_HOLD = {'ambush': 0, 'standoff': 1, 'caught': 2}


def fight_start(o) -> str:
    """An outcome's ``fight_start``, or the default (a standoff)."""
    s = (o or {}).get('fight_start') if isinstance(o, dict) else None
    return s if s in FIGHT_STARTS else DEFAULT_FIGHT_START


MAX_FIGHT_COUNT = 8      # one entry's count; a crowd bigger than this is a level


def fight_entries(spec) -> list:
    """An outcome's ``fight`` as ``[(monster_id, count), ...]``.

    Accepts a monster id string, ``{"monster_id": id, "count": n}`` (count
    defaults to 1) or a list of either, so a group fight is data:
    ``[{"monster_id": "neferkaptah_risen"}, {"monster_id": "mummy", "count": 6}]``.
    Malformed entries are skipped (the validator reports them)."""
    items = spec if isinstance(spec, list) else [spec]
    out = []
    for e in items:
        if isinstance(e, str) and e:
            out.append((e, 1))
        elif isinstance(e, dict) and isinstance(e.get('monster_id'), str) and e['monster_id']:
            try:
                n = int(e.get('count', 1))
            except (TypeError, ValueError):
                n = 1
            out.append((e['monster_id'], max(1, min(MAX_FIGHT_COUNT, n))))
    return out


_FATES = ('lost', 'spared', 'saved')


def _line_holds(line: dict, person, ctx: dict) -> bool:
    if 'status' in line:
        want = line['status'] if isinstance(line['status'], (list, tuple)) else [line['status']]
        if person is None or person.get('status') not in want:
            return False
    if 'deserving' in line:
        if person is None or person.get('deserving') is not line['deserving']:
            return False
    if line.get('when') is not None:
        return deeds.check(line['when'], ctx)
    return person is not None


def _line_is_fate(line: dict) -> bool:
    st = line.get('status')
    sts = st if isinstance(st, (list, tuple)) else [st]
    if any(s in _FATES for s in sts if s):
        return True
    when = line.get('when') or {}
    pats = list(when.get('deeds_any') or ()) + list(when.get('deeds_all') or ())
    return any(str(p).split('.', 1)[0] in _FATES for p in pats)


def people_lines(table: dict, ctx: dict, max_lines=None) -> list:
    """The lines told about the people the hero met (The Gate, C18): for
    each person, the first line of ``table['lines']`` that holds; fates
    (lost, spared, saved) first, then the most recent; at most ``max``.
    Pure: reads ``ctx['reg']`` (deeds['people'] and the log) and nothing
    else, and changes nothing."""
    reg = ctx.get('reg') or deeds.new_register()
    people = reg.get('people') or {}
    order = {pid: i for i, pid in enumerate(people)}
    last_seq = {}
    for d in reg.get('log', ()):
        parts = str(d.get('id', '')).split('.')
        if len(parts) >= 2:
            last_seq[parts[1]] = max(last_seq.get(parts[1], 0), int(d.get('seq') or 0))
    chosen = {}
    for line in (table or {}).get('lines') or ():
        pid = line.get('person')
        if not pid or pid in chosen or not line.get('line'):
            continue
        if _line_holds(line, people.get(pid), ctx):
            chosen[pid] = line
    def recency(pid):
        return (last_seq.get(pid, 0), order.get(pid, -1))
    ranked = sorted(chosen, key=lambda pid: (0 if _line_is_fate(chosen[pid]) else 1,
                                              tuple(-x for x in recency(pid))))
    n = int(max_lines if max_lines is not None else (table or {}).get('max', 6))
    return [chosen[pid]['line'] for pid in ranked[:max(0, n)]]


def max_karma(opt: dict) -> int:
    """An option's karma, as the max over its pass and fail branches (P10)."""
    vals = [int(b.get('karma', 0) or 0) for b in option_branches(opt)]
    return max(vals) if vals else 0

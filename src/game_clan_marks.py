"""ClanMarksMixin: the Game's side of Clan Marks (src/clan_marks.py).

* ``_clan_marks_turn``: each turn, the traps a family made that the hero's
  Hunter tier of it shows are found as they come into sight, with the
  ability's line the first time on a floor (goblinkin's Trap-Wise and each
  family's equivalent: the `clan_traps` part, data/monster_families.json).
* ``_clan_observe_lines``: what Observe (O) adds on a found trap (what it is
  and does, and who set it) and on one of the clan's signs (at Recognise,
  whose it is; at Forewarned, where its traps lie), with a Journal note the
  first time a family's mark is read.
* ``_clan_mark_bump``: walking into the war camp's gong lifts it down.
* ``_clan_trap_source``: a clan's trap meets the hero's ward against its
  family (status_effects._family_ward).
* ``_qa_clan_marks``: the Titivillus QA key Shift+X.
"""
from __future__ import annotations

import clan_marks


class ClanMarksMixin:

    # ------------------------------------------------------------------
    # The Hunter tier: their traps found as they come into sight
    # ------------------------------------------------------------------
    def _clan_marks_turn(self) -> None:
        dungeon = getattr(self, 'dungeon', None)
        if dungeon is None or not getattr(dungeon, 'traps', None):
            return
        found = clan_marks.reveal_in_sight(self.player, dungeon, getattr(self, 'visible', None))
        if not found:
            return
        told = self.__dict__.setdefault('_clan_traps_told', set())
        from paths import a_or_an
        for pos, trap, fam in found:
            key = (self.dungeon_level, fam)
            if key not in told:
                told.add(key)
                line = clan_marks.family(fam).get('hunter_line', '')
                if line:
                    self.add_message(line, 'success')
            where = self._compass_word(pos[0] - self.player.x, pos[1] - self.player.y)
            self.add_message(f"You see {a_or_an(clan_marks.trap_label(trap))} to the {where}."
                             if where != 'at your feet' else
                             f"You see {a_or_an(clan_marks.trap_label(trap))} at your feet.", 'warning')

    # ------------------------------------------------------------------
    # Observe (O)
    # ------------------------------------------------------------------
    def _clan_observe_lines(self, x: int, y: int) -> list:
        """The lines Observe adds at (x, y): a found trap, a clan's sign."""
        out = []
        trap = (getattr(self.dungeon, 'traps', None) or {}).get((x, y))
        if trap and trap.get('revealed'):
            out += clan_marks.observe_trap_lines(self.player, trap)
        mark = clan_marks.observe_mark_lines(self.player, self.dungeon, x, y)
        if mark:
            out += mark
            fam = clan_marks.mark_at(self.dungeon, x, y)
            note = clan_marks.family(fam).get('journal', '')
            if note:
                self._chron('discovery', note, once=f'clan_mark_{fam}')
        return out

    # ------------------------------------------------------------------
    # The war camp's gong
    # ------------------------------------------------------------------
    def _clan_mark_bump(self, x: int, y: int) -> bool:
        """The hero walks into the camp's gong: he lifts it down (a turn), so
        no goblin can beat it. True when the bump was the gong's."""
        g = clan_marks.gong_rules()
        import decor
        if decor.fixture_at(self.dungeon, x, y) != g.get('fixture', 'alarm_gong'):
            return False
        if clan_marks.gong_hangs(self.dungeon, (x, y)) and not self._gate('work'):
            return True                 # held, asleep, frozen: the hands cannot (action_gate.py)
        if clan_marks.silence_gong(self.dungeon, (x, y)):
            self.add_message(g.get('silence', ''), 'success')
            self._advance_turn()
        else:
            self.add_message(g.get('rung', '') or decor.look_line(self.dungeon, x, y), 'info')
        return True

    # ------------------------------------------------------------------
    # A clan's trap meets the hero's ward against its family
    # ------------------------------------------------------------------
    @staticmethod
    def _clan_trap_source(trap: dict, pos=(0, 0)):
        return clan_marks.maker(trap, pos)

    # ------------------------------------------------------------------
    # QA: Shift+X
    # ------------------------------------------------------------------
    def _qa_clan_marks(self) -> None:
        """Titivillus QA build only (Shift+X): this floor built afresh and
        held by the next family that has marks (those that can hold a floor
        this deep first), the hero at its up stair, the whole map shown and
        the clan's marks listed. Shift+F then raises the hero's tier in a
        family (Hunter, tier 4, shows its traps)."""
        if not getattr(self.player, 'qa_tools', False):
            return
        from boss_levels import BOSS_LEVELS, is_side_floor
        level = self.dungeon_level
        if level in BOSS_LEVELS or is_side_floor(level):
            self.add_message("[QA] A gate floor or a side floor has no clan: try an ordinary floor.",
                             'info')
            return
        order = self._qa_clan_order(level)
        last = self.__dict__.get('_qa_clan_last')
        fam = order[(order.index(last) + 1) % len(order)] if last in order else order[0]
        self._qa_clan_last = fam
        lm = self.level_mgr
        lm._qa_force_clan = fam
        lm._qa_rebuild = level
        self._change_level(level, enter_from_top=True, via='warp')
        d = self.dungeon
        for y in range(d.height):
            for x in range(d.width):
                d.explored.add((x, y))
        spec = clan_marks.family(fam)
        traps = clan_marks.clan_traps(d, fam)
        signs = sum(1 for f in (d.__dict__.get('clan_marks') or {}).values() if f == fam)
        rooms = [rt for rt in (d.__dict__.get('special_rooms') or {}).values()]
        import family_lore
        self.add_message(f"[QA] {family_lore.family_name(fam)} hold this floor: "
                         f"{spec.get('seat_name', 'a seat')}, {signs} signs, {len(traps)} traps "
                         f"({', '.join(clan_marks.trap_label(t) for t in traps.values())}); "
                         f"rooms {rooms or 'none'}. Shift+X again for the next family.", 'info')

    @staticmethod
    def _qa_clan_order(level: int) -> list:
        """Every family with marks, the ones that can hold a floor this deep
        first (hazards.pick_clan's own test: enough kinds in the pool)."""
        import collections
        import decor
        from dungeon import _build_spawn_pool
        cfg = decor.config().get('clans') or {}
        counts = collections.Counter(v.get('family') for v in _build_spawn_pool(level).values()
                                     if not v.get('is_boss') and not v.get('is_mini_boss'))
        fams = sorted(clan_marks.families())
        here = [f for f in fams if counts.get(f, 0) >= int(cfg.get('min_kinds', 4))]
        return here + [f for f in fams if f not in here]

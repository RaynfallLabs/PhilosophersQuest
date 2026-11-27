"""Game's combat-orchestration handlers, extracted from main.py (Phase 8).

This module defines :class:`CombatMixin`, which the real ``Game`` class
inherits alongside :class:`game_render.RenderMixin`,
:class:`game_menus.MenuMixin`, :class:`game_input.InputMixin`,
:class:`game_magic.MagicMixin`, and :class:`game_encounters.EncountersMixin`.
The mixin owns:

  * Combat openers and resolvers: ``_start_combat`` (math chain melee),
    ``_fire_ranged`` (math chain ranged), and the helper
    ``_nearest_visible_monster``.
  * Targeting cursor openers and confirms: ``_open_targeting`` (ranged),
    ``_open_melee_targeting`` (melee reach), ``_open_throw_targeting``
    (potion/weapon throw), and the confirm shims
    ``_confirm_ranged_target``, ``_confirm_melee_target``,
    ``_confirm_throw_target``, ``_confirm_wand_target``,
    ``_confirm_power_target``, ``_confirm_observe``.  The confirm shims
    delegate into MagicMixin (wand zap quiz, targeted spell quiz, AI
    powers like Stuffie fire breath) -- MRO handles cross-mixin calls.
  * Throw mechanics (a flask thrown for its damage goes to
    ``game_arsenal._throw_flask``): ``_throw_weapon``, ``_throw_soul_sphere``,
    ``_throw_unusual_sphere``, ``_apply_thrown_potion``, plus the helpers
    ``_find_first_monster_in_path`` (Bresenham line trace),
    ``_get_weapon_throw_damage``, ``_get_weapon_break_chance``,
    ``_get_throw_range``, and the ``_is_throwable_weapon`` staticmethod.
    Throw-only class constants ``_THROWABLE_CLASSES``,
    ``_THROW_BREAK_CHANCE``, ``_THROW_BREAK_LEGENDARY``,
    ``_THROW_DEBUFF_MAP``, and ``_THROW_BUFF_MAP`` move with the methods
    that consume them.  ``_throw_crosses_tile`` is the staticmethod alias
    for the throw_crosses_tile helper used by ``_throw_weapon`` for the
    Odin altar reforge check.
  * Pit mechanics: ``_dig_pit`` (shovel weapon) and ``_player_fall_in_pit``.
  * On-kill side effects: ``_on_monster_killed`` (the single point that
    handles boss popups, seal tracking, treasure drops, and corpse
    spawning), plus ``_drop_treasure``, ``_make_corpse``, and the random
    drop helper ``_spawn_treasure_item``.
  * Monster and pet turn loops: ``_do_monster_turns``, ``_do_pet_turns``
    (each ~250 lines; moved verbatim).

The corresponding draw code (``_draw_*_targeting``, ``_draw_combat_hud``,
``_draw_death_screen``, ``_draw_victory_screen``) lives in RenderMixin,
and the keyboard dispatcher (``_target_input``) lives in InputMixin.
Class-level constant ``_THROW_TABS`` stays on Game because MenuMixin
and RenderMixin read it directly through ``self.``.

``_BOSS_STORY_KEYS`` (consumed by ``_on_monster_killed``) stays on Game
because the dictionary is co-located with story-popup code that lives in
main.py.  Bound-method lookup goes through ``self.`` so MRO finds it.
"""
from __future__ import annotations
from naming import quantity
from monster import the_name, pronouns, a_name

import false_stairs
import random

import pygame  # noqa: F401  -- kept for parity with sibling mixins; no direct use

import floor_curve
import sound_system as _snd
from combat import player_attack
from game_helpers import throw_crosses_tile
from game_states import (
    STATE_PLAYER, STATE_QUIZ,
    STATE_TARGET, STATE_DEAD,
)
from geom import monster_at_tile, is_at_tile
import unseen
import theft
import holds            # Held Fast (AI-3)
import lore_powers      # who is at peace (slice M)
import habits          # They Learn Your Tricks (AI-2)
import tactical_mind    # the Tactical Mind (AI-2)
from items import Artifact, Weapon, worn_statuses
from pet_system import Pet, pet_damage_type, random_species as random_pet_species


# Chance an attack passes through a displaced image. It was 0.30, and a
# permanent one is available from a quirk and a mystery: nearly a third of
# every attack in the game, for the whole run.
DISPLACEMENT_MISS = 0.15

# A monster under one of these cannot swing this turn: it does not swipe at
# pets or escorts (_monster_swipes) and does not call Shep's rescue.
_HELD_FOE_EFFECTS = ('sleeping', 'paralyzed', 'stunned', 'frozen', 'feared', 'charmed')


def _monster_level(m) -> int:
    """A monster's own level: where monsters.json places it (1 to 100)."""
    lvl = getattr(m, 'peak_floor', None) or getattr(m, 'min_level', 1) or 1
    return max(1, min(100, int(lvl)))


def _is_bystander(m) -> bool:
    """A friend standing among the monsters: an encounter NPC, the unicorn,
    an allied angel. Monster.take_damage leaves them unhurt; area blows
    (cleave, ricochet, Joyeuse, the Boots of Thor) also pass them by, so
    they print no damage they did not take."""
    from monster import is_bystander
    return is_bystander(m)


# A riposte's share of the weapon's base damage: the shortsword's, and the
# Samosek's when it swings of itself.
RIPOSTE_SHARE = 0.85

# Shares of the creature's own health (floor_curve.wound).
PIT_FALL_SHARE = 0.10         # a monster that blunders into a pit
SHIELD_LASH_SHARE = 0.10      # fire / cold shield, each time it is struck
DOOM_SHARE = 0.60              # Armor of Ragnarok: of each nearby monster's health (a named foe's a tenth of it)
DOOM_STAGGER = 3               # turns the survivors of that blast lie stunned


class CombatMixin:
    """Combat orchestration, targeting cursors, throw mechanics, monster/pet turns.

    Class-level constants for the throw system live here so they stay
    co-located with the throw helpers.  ``_THROW_TABS`` stays on Game
    because MenuMixin / RenderMixin read it directly.
    """

    # ------------------------------------------------------------------
    # Throw mechanics: class constants
    # ------------------------------------------------------------------

    _throw_crosses_tile = staticmethod(throw_crosses_tile)

    # Weapon classes that can be thrown, with throw damage multiplier.
    # Chain combat v2: trimmed to dagger + spear only, both at 1.0x. Other
    # classes were not designed for throwing and the mechanic was more novelty
    # than tactical option. The full former table lived here previously —
    # see git history if resurrecting an old class as throwable.
    _THROWABLE_CLASSES = {
        'dagger': 1.0,   # designed for throwing
        'spear':  1.0,   # javelin
    }

    # Break chance by material (higher = more fragile when thrown)
    _THROW_BREAK_CHANCE = {
        'bone':           0.50,
        'iron':           0.35,
        'steel':          0.25,
        'hardened_gold':  0.20,
        'diamond':        0.10,
        'adamantine':     0.05,
    }
    _THROW_BREAK_LEGENDARY = 0.05  # named/legendary weapons

    # Map potion effect names to monster status effect names (debuffs)
    _THROW_DEBUFF_MAP = {
        'poison':        'poisoned',
        'paralysis':     'paralyzed',
        'confusion':     'confused',
        'blindness':     'blinded',
        'sleep':         'sleeping',
        'weakness':      'weakened',
        'slow':          'slowed',
        'sickness':      'diseased',
        'fumbling':      'fumbling',
        'fear':          'feared',
        'hallucination': 'hallucinating',
    }

    # Map potion effect names to monster buff status effects
    _THROW_BUFF_MAP = {
        'haste':         'hasted',
        'invisibility':  'invisible',
        'regeneration':  'regenerating',
        'levitation':    'levitating',
        'fire_resist':   'fire_resist',
        'cold_resist':   'cold_resist',
        'shock_resist':  'shock_resist',
    }
    # The buffs above that a monster actually acts on (a levitating monster
    # floats over a dug pit). The rest change nothing for a monster.
    _THROW_BUFFS_MONSTERS_USE = frozenset({'levitating'})

    # ------------------------------------------------------------------
    # Targeting -- melee reach (Observe-like cursor for melee attacks)
    # ------------------------------------------------------------------

    def _reach_line_clear(self, tx, ty) -> bool:
        """True if a melee strike can reach (tx, ty): always for the adjacent
        ring, and past it only along a clear line (no wall, closed door or
        diagonal squeeze between two walls)."""
        px, py = self.player.x, self.player.y
        if max(abs(tx - px), abs(ty - py)) <= 1:
            return True
        from combat import _line_of_sight
        return _line_of_sight(px, py, tx, ty, self.dungeon)

    def _open_melee_targeting(self):
        """Press 'a' to enter melee targeting mode — attack adjacent tiles (or further with reach weapons)."""
        weapon = self.player.weapon
        reach = weapon.reach if weapon else 1

        px, py = self.player.x, self.player.y

        # Build candidate list: alive monsters within melee reach. Past the
        # adjacent ring a reach weapon needs a clear line and a seen target
        # (C05: spears struck through solid walls at unseen monsters).
        _vis = getattr(self, 'visible', None) or set()
        candidates = [
            m for m in self.monsters
            if m.alive
            and abs(m.x - px) <= reach and abs(m.y - py) <= reach
            and not (m.x == px and m.y == py)
            and (max(abs(m.x - px), abs(m.y - py)) <= 1
                 or ((m.x, m.y) in _vis and self._reach_line_clear(m.x, m.y)))
        ]
        candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))

        self._target_candidates = candidates
        candidates = self._target_candidates     # what the list really offers: the cursor opens there
        self._target_idx = 0
        self._melee_targeting = True
        self._melee_reach = reach

        if candidates:
            m = candidates[0]
            self.target_cursor_x = m.x
            self.target_cursor_y = m.y
        else:
            # Default cursor one tile to the right (or clamp)
            self.target_cursor_x = min(px + 1, self.dungeon.width - 1)
            self.target_cursor_y = py

        self.state = STATE_TARGET
        weapon_name = self._bare_name(weapon) if weapon else "fists"
        if candidates:
            self.add_message(
                f"Melee targeting with {weapon_name} -- arrow keys to aim, TAB to cycle, ENTER to strike, ESC to cancel.",
                'info'
            )
        else:
            self.add_message(
                f"Melee targeting with {weapon_name} -- arrow keys to aim, ENTER to strike, ESC to cancel.",
                'info'
            )

    # ------------------------------------------------------------------
    # Throw mechanics: helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_throwable_weapon(weapon) -> bool:
        """Can this weapon be thrown? Must be 1h, throwable class, and not a ranged weapon."""
        if weapon.requires_ammo:
            return False
        if weapon.two_handed:
            return False
        if weapon.weight > 5.0:
            return False
        # `throwable: true` in the data opts a single weapon in regardless of
        # class. The Broken Blade of Gram needs it: the Odin reforge secret is
        # "throw it over the altar", and a sword could never be thrown.
        if getattr(weapon, 'throwable', False):
            return True
        return weapon.weapon_class in CombatMixin._THROWABLE_CLASSES

    def _get_weapon_throw_damage(self, weapon) -> int:
        """Calculate throw damage: base_damage * class_mult * STR_factor."""
        mult = self._THROWABLE_CLASSES.get(weapon.weapon_class, 0.5)
        str_factor = 1.0 + max(0, self.player.STR - 10) * 0.03
        return max(1, int(weapon.base_damage * mult * str_factor))

    def _get_weapon_break_chance(self, weapon) -> float:
        """Return probability [0-1] that this weapon breaks on throw."""
        if weapon.weapon_class == 'net':
            return 0.0  # nets are designed to be thrown and recovered
        from items import is_random_loot
        if not is_random_loot(weapon):
            # Quest pieces (the Broken Blade of Gram) do not break: a throw
            # that missed Odin's altar had a 35% chance to end the Fafnir
            # quest for the run.
            return 0.0
        material = weapon.material.lower()
        base = self._THROW_BREAK_CHANCE.get(material, self._THROW_BREAK_LEGENDARY)
        return base

    def _get_throw_range(self, weapon=None) -> int:
        """Chain combat v2: throw range = base + (STR - 10) // 2, per weapon.
        Dagger base 3 (cap 7). Spear base 4 (cap 8). Falls back to dagger
        curve for any other throwable (in case a unique flags itself
        throwable outside the standard classes)."""
        if weapon is None:
            weapon = self.player.weapon
        wc = getattr(weapon, 'weapon_class', '') if weapon else ''
        str_bonus = max(0, (self.player.STR - 10) // 2)
        if wc == 'spear':
            return max(4, min(8, 4 + str_bonus))
        # dagger + any legacy throwable
        return max(3, min(7, 3 + str_bonus))

    def _open_throw_targeting(self, potion):
        """Enter targeting mode for throwing an item (potion, weapon, artifact).
        The arg name is legacy — the item is generic. Weapon items get their
        class-specific throw range; potions/artifacts use the dagger-tier
        fallback via `_get_throw_range(None)`. A potion that may not be
        thrown (the Draught of Mimir's Well) is refused here too."""
        from items import can_be_thrown
        if not can_be_thrown(potion):
            self.add_message(f"You will not throw the {self._bare_name(potion)}: "
                             "it is a fortune to drink, not to break.", 'warning')
            self.state = STATE_PLAYER
            return
        self._throw_targeting = True
        self._melee_targeting = False
        self._throw_potion = potion
        _thrower = potion if hasattr(potion, 'weapon_class') else None
        self._throw_reach = self._get_throw_range(_thrower)

        px, py = self.player.x, self.player.y
        reach = self._throw_reach

        # Build candidate list: visible alive monsters within throw range
        from combat import _line_of_sight
        candidates = [
            m for m in self.monsters
            if m.alive and (m.x, m.y) in self.visible
            and max(abs(m.x - px), abs(m.y - py)) <= reach
            and _line_of_sight(px, py, m.x, m.y, self.dungeon)
        ]
        candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))

        self._target_candidates = candidates
        candidates = self._target_candidates     # what the list really offers: the cursor opens there
        self._target_idx = 0

        if candidates:
            m = candidates[0]
            self.target_cursor_x = m.x
            self.target_cursor_y = m.y
        else:
            self.target_cursor_x = px
            self.target_cursor_y = py

        self.state = STATE_TARGET
        display = self._display_name(potion)
        self.add_message(
            f"Throw {display} (range {reach}) -- arrows to aim, TAB to cycle, ENTER to throw, ESC to cancel.",
            'info'
        )

    def _confirm_throw_target(self):
        """Throw the selected item at cursor position."""
        item = self._throw_potion
        self._throw_targeting = False
        self._throw_potion = None
        self.state = STATE_PLAYER

        px, py = self.player.x, self.player.y
        tx, ty = self._clamp_throw_target(px, py, self.target_cursor_x, self.target_cursor_y)

        hit_monster = self._find_first_monster_in_path(px, py, tx, ty)

        from pet_system import is_soul_sphere
        import coatings as _coatings
        # (A Soul Sphere is no blow: a companion comes out of it.)
        if not (isinstance(item, Artifact)
                and (item.id == 'unusual_soul_sphere' or is_soul_sphere(item))):
            why = holds.aim_refused(self.player, hit_monster, self.monsters)
            if why:                          # swallowed: nothing spent, no turn
                self.add_message(why, 'warning')
                return
        if not self._gate('throw', target=hit_monster, item=item):
            return
        if isinstance(item, Artifact) and item.id == 'unusual_soul_sphere':
            self._throw_unusual_sphere(item, hit_monster, tx, ty)
        elif isinstance(item, Artifact) and is_soul_sphere(item):
            self._throw_soul_sphere(item, hit_monster, tx, ty)
        elif isinstance(item, Weapon):
            self._throw_weapon(item, hit_monster, tx, ty)
        elif _coatings.throw_spec(item) is not None:
            # A flask thrown for its damage: oil, holy water, acid and their
            # kin (coatings.py; game_arsenal._throw_flask).
            self._throw_flask(item, hit_monster, tx, ty)
        else:
            # Potion throw
            self.player.remove_from_inventory(item)
            item.identified = True
            self.player.known_item_ids.add(item.id)
            display = item.name
            _esc = None if hit_monster else self._escort_at(tx, ty)
            if hit_monster:
                self._apply_thrown_potion(item, hit_monster, display)
            elif _esc is not None:
                # An escort never heals on its own; a thrown healing potion
                # still reaches them (half their own health, LORE NOT FLOOR).
                if 'heal' in str(getattr(item, 'effect', '') or '').lower():
                    _gain = min(_esc.max_hp - _esc.hp, max(1, _esc.max_hp // 2))
                    _esc.hp += _gain
                    self.add_message(f"The {display} splashes over {_esc.name}. (+{_gain} HP)", 'success')
                else:
                    self.add_message(f"The {display} splashes over {_esc.name}. Nothing happens.", 'info')
            else:
                self.add_message(
                    f"The {display} shatters on the ground. Nothing happens.", 'info'
                )

        # Cadmus's stone: something thrown into the middle of the Sown Men
        # makes the one it hits round on the man beside him.
        _q = int(getattr(hit_monster, 'quarrels_when_struck_by_thrown', 0) or 0) if hit_monster else 0
        if _q and hit_monster.alive:
            hit_monster.add_effect('confused', _q)
            if (hit_monster.x, hit_monster.y) in self.visible:
                self.add_message(f"{the_name(hit_monster)} spins round, blaming the one beside "
                                 f"{pronouns(hit_monster)[1]}!", 'success')

        self._advance_turn()

    def _clamp_throw_target(self, px: int, py: int, tx: int, ty: int) -> tuple:
        """Where a throw aimed at (tx, ty) can come down: the last tile of
        its flight that is within throwing range and open floor. A throw
        aimed into rock, or past a wall, or further than the hero can throw,
        stops at the last open tile before it (PET-11). With no open tile
        before it the thing lands at the hero's feet."""
        from combat import get_line_tiles
        reach = int(getattr(self, '_throw_reach', 0) or 0)
        land = (px, py)
        for lx, ly in get_line_tiles(px, py, tx, ty):
            if reach and max(abs(lx - px), abs(ly - py)) > reach:
                break
            if not self.dungeon.is_walkable(lx, ly):
                break
            land = (lx, ly)
        return land

    def _throw_weapon(self, weapon, monster, tx: int, ty: int):
        """Throw a weapon at a target. Deals damage, may break."""
        import random as _rng
        self._make_noise('shot')

        # --- Odin's Altar secret: throw Broken Gram over the altar ---
        odin_pos = getattr(self.dungeon, 'odin_altar_pos', None)
        if odin_pos:
            ax, ay = odin_pos
            px, py = self.player.x, self.player.y
            # Check if the thrown path crosses over the altar:
            # player on one side, target on the other side (altar between them)
            if weapon.id == 'broken_gram':
                crosses_altar = self._throw_crosses_tile(px, py, tx, ty, ax, ay)
                if crosses_altar:
                    self.player.remove_from_inventory(weapon)
                    self._activate_odin_shrine(weapon, reforge=True)
                    # No _advance_turn() here: the caller advances the turn
                    # after every throw, so this one made it cost two.
                    return
            elif self._throw_crosses_tile(px, py, tx, ty, ax, ay):
                self.add_message(
                    "Thunder mutters a long way off, and stops. "
                    "The altar wanted something else.", 'info')

        display = self._bare_name(weapon)          # as the hero knows it
        self.player.remove_from_inventory(weapon)
        dmg = self._get_weapon_throw_damage(weapon)
        break_chance = self._get_weapon_break_chance(weapon)

        if monster:
            _who = the_name(monster, lower=True)      # before the blow springs a lurker
            self._ring_veil_slips()                  # a thrown weapon is a strike
            # A thrown weapon counts for the family techniques that favour
            # it (Falconer's Eye: src/family_edges.py damage_mult).
            try:
                import family_edges
                _fe = family_edges.damage_mult(self.player, monster, 1, weapon,
                                               thrown=True, consume=True)
                if _fe != 1.0:
                    dmg = max(1, int(round(dmg * _fe)))
            except ImportError:
                pass
            # A thrown weapon meets the creature as a blow does: its form and
            # its substance (combat.weapon_type_multiplier, a coating
            # included), so a silver dagger thrown at a werewolf counts as
            # silver. The weakness or resistance it met is said at the end of
            # the action, as a blow's is (affinity.py).
            import affinity as _affinity
            from combat import affinity_word, weapon_type_multiplier
            _f, _s = weapon_type_multiplier(weapon, monster)
            _tm = _affinity.capped(_f * _s)
            if _tm != 1.0:
                dmg = max(1, int(round(dmg * _tm)))
            _tk = _affinity.kind_of(_tm)
            if _tk:
                _affinity.note(monster, _tk, affinity_word(weapon, monster, _tk))
            actual = monster.take_damage(dmg)
            # A thrown weapon of fire or acid does what any fire or acid hit
            # does (a troll's wound stays open, a beast that fears fire runs).
            from combat import elemental_blow_after
            elemental_blow_after(monster, weapon, actual)
            # A coating on it is spent as a blow's would be (coatings.py).
            import coatings as _coatings
            _coatings.after_blow(self.player, monster, weapon, actual)
            self.add_message(
                f"You hurl the {display} at {_who}! ({actual} damage)", 'success'
            )
            if monster.is_dead():
                # A thrown weapon kills from afar: the Seeker's Steady Aim and
                # the Valkyrie count it (it used to count as neither).
                self._on_monster_killed(monster, ranged=True)
            land_x, land_y = monster.x, monster.y
        else:
            self.add_message(
                f"The {display} clatters to the ground.", 'info'
            )
            # the last tile of its flight that can be stood on: aimed at a
            # wall it landed inside the wall and was gone (the Broken Blade of
            # Gram, which the Fafnir quest needs, among them)
            from combat import get_line_tiles
            land_x, land_y = self.player.x, self.player.y
            for _lx, _ly in get_line_tiles(self.player.x, self.player.y, tx, ty):
                if not self.dungeon.is_walkable(_lx, _ly):
                    break
                land_x, land_y = _lx, _ly

        # Break check
        if _rng.random() < break_chance:
            self.add_message(f"The {display} shatters on impact!", 'warning')
            # Gone for good: the back and the kits let go of it (loadouts.py).
            # Unbroken, it lies where it fell and they keep it.
            self._sets_let_go(weapon)
        else:
            # Weapon survives -- drop it on the ground
            weapon.x = land_x
            weapon.y = land_y
            self.ground_items.append(weapon)

    def _throw_soul_sphere(self, sphere, hit_monster, tx: int, ty: int):
        """Throw one of the six Soul Spheres: a companion comes out where it
        lands. A bound sphere gives back the companion it holds, exactly as
        it was; any other hatches what its sphere holds, at its sphere's
        level (pet_system.hatch_level: 1, 25 or 55). Never the floor's."""
        self.player.remove_from_inventory(sphere)

        # Landing tile: if a monster was hit, land one tile before; else target tile
        if hit_monster:
            # Land at the monster's tile (pet spawns there, monster is not displaced)
            land_x, land_y = hit_monster.x, hit_monster.y
        else:
            land_x, land_y = tx, ty

        # Find a walkable tile near the landing spot for the pet
        spawn_x, spawn_y = land_x, land_y
        if not self.dungeon.is_walkable(spawn_x, spawn_y) or \
           monster_at_tile(self.monsters, spawn_x, spawn_y) is not None or \
           (spawn_x == self.player.x and spawn_y == self.player.y) or \
           (spawn_x, spawn_y) in self._occupants(hero=False):
            # Try adjacent tiles
            found = False
            for dx in range(-1, 2):
                for dy in range(-1, 2):
                    nx, ny = land_x + dx, land_y + dy
                    if not self.dungeon.is_walkable(nx, ny):
                        continue
                    if nx == self.player.x and ny == self.player.y:
                        continue
                    if monster_at_tile(self.monsters, nx, ny) is not None:
                        continue
                    if (nx, ny) in self._occupants(hero=False):
                        continue
                    spawn_x, spawn_y = nx, ny
                    found = True
                    break
                if found:
                    break
            if not found:
                # No room for anything to come out. A bound sphere holds a
                # companion already met (Shep, a nicknamed cat) and must never
                # be lost (PET-01); an unopened one (a Master Sphere bought
                # for a fortune) is not wasted either. It comes down whole on
                # the open tile it reached, to be picked up and thrown again
                # somewhere with room.
                if self.dungeon.is_walkable(land_x, land_y):
                    sphere.x, sphere.y = land_x, land_y
                else:
                    sphere.x, sphere.y = self.player.x, self.player.y
                self.ground_items.append(sphere)
                bound = getattr(sphere, 'bound_pet', None)
                who = bound.name if bound is not None else 'anything'
                self.add_message(
                    f"The sphere bounces and rolls to a stop, unbroken: there is no room "
                    f"for {who} to come out.", 'warning')
                return

        # Bound sphere: spawn the previously-recalled pet with state intact.
        bound = getattr(sphere, 'bound_pet', None)
        if bound is not None:
            from pet_system import is_companion
            bound.alive = True
            if is_companion(bound):
                self._companions_to_stasis()     # one companion at a time
            bound.x, bound.y = spawn_x, spawn_y
            self.pets.append(bound)
            self.add_message(
                f"{bound.name} bursts from the sphere — welcome back!", 'success')
            _snd.play('player_healed')
            return

        from pet_system import hatch_level, roll_sphere_species
        species = roll_sphere_species(sphere, self._family_cats_present())
        # Throwing one teaches what it was, as a thrown potion does.
        try:
            self.player.known_item_ids.add(sphere.id)
        except AttributeError:
            pass
        self._hatch_sphere_pet(species, spawn_x, spawn_y,
                               level=hatch_level(sphere), sphere_id=sphere.id)

    def _family_cats_present(self) -> set:
        """The rare family companions (the cats and Shep) met this run."""
        from pet_system import family_pets_present
        return family_pets_present(self.player, self.pets,
                                   getattr(self.player, 'inventory', None))

    def _hatch_sphere_pet(self, species: str, spawn_x: int, spawn_y: int,
                          level: int = 1, sphere_id: str | None = None):
        """A new companion out of a sphere, at the level its sphere gives
        (LORE NOT FLOOR: nothing here reads the dungeon floor), then the
        naming popup. A Greater sphere's Shep comes out as Shep the
        Farmhound, with Sic 'Em! already learned."""
        from pet_system import FAMILY_PETS, hatch_message
        pet = Pet(species, spawn_x, spawn_y, level=level)
        pet.hatch_sphere = sphere_id          # the pet card's "Hatched From"
        self._companions_to_stasis()          # one companion at a time
        self.pets.append(pet)
        self._seeker_event('pet_hatched', pet=species, line=species)
        if pet.stage > 0:
            # A Greater or Master sphere hatches it past its first form.
            self._seeker_event('pet_evolved', pet=species, line=species, stage=pet.stage + 1)
        if species in FAMILY_PETS:
            self._seeker_event('rare_pet', pet=species)
            met = getattr(self.player, 'family_cats_met', None)
            if not isinstance(met, set):
                met = set()
                self.player.family_cats_met = met
            met.add(species)
        self.add_message(hatch_message(pet), 'success')
        _snd.play('player_healed')
        # Open the naming popup so the player can give this companion a nickname.
        self._naming_pet = pet
        self._pet_name_input_buffer = pet.species_name   # default: species name
        # A companion with a story of its own (Shep) brings its own words
        # for the naming popup, the log and the Journal.
        story = pet.species.get('naming_story')
        self._naming_story = dict(story) if story else None
        from game_states import STATE_PET_NAME_INPUT
        self.state = STATE_PET_NAME_INPUT

    def _bound_sphere_for(self, pet):
        """A Bound Soul Sphere holding ``pet`` exactly as it is (level, XP,
        nickname, kills, command): throwing it brings the same pet back. None
        if the sphere cannot be made. Used by Recall and by the one-companion
        swap."""
        from items import make_item_by_id, grant_identified
        sphere = make_item_by_id('artifact', 'soul_sphere')
        if sphere is None:
            return None
        sphere.name = f"Bound Soul Sphere ({pet.name})"
        sphere.color = (80, 200, 255)
        grant_identified(self, sphere)
        sphere.lore = (f"A Soul Sphere humming with the bound spirit of "
                       f"{pet.name}. Hurl it to summon it back to your side.")
        sphere.bound_pet = pet
        return sphere

    def _companions_to_stasis(self) -> int:
        """One companion at a time (Brandon, 2026-11-06). Before a new one
        joins (a thrown sphere, new or bound; the Emberpup; Waddlekind; the
        Summon Guardian and Gate spells), the companion at the hero's side
        goes back into a Bound Soul Sphere in the pack, from any distance,
        as it is: in the sphere it gains nothing and needs nothing until it
        is thrown again. Helpers that come and go (Dad, a sketch, a kill's
        ally, Fenrir, the Army of Darkness) and the unicorn stay
        (pet_system.is_companion). A save from before the rule may have
        several companions out: all of them go. Returns how many went."""
        from pet_system import is_companion
        went = 0
        if any(getattr(p, 'ridden', False) for p in self.pets if is_companion(p)) \
                and hasattr(self, '_riding_set_down'):
            self._riding_set_down('stored')      # off her saddle first (game_riding.py)
        for pet in [p for p in self.pets if is_companion(p)]:
            sphere = self._bound_sphere_for(pet)
            if sphere is None:
                continue
            try:
                self.pets.remove(pet)
            except ValueError:
                continue
            went += 1
            if self.player.add_to_inventory(sphere):
                self.add_message(
                    f"{pet.name} returns to {pet.pronouns()[2]} sphere to rest. Only one companion "
                    f"walks at your side at a time.", 'info')
            else:
                # Never lost: a pack over its limit sets the sphere down.
                sphere.x, sphere.y = self.player.x, self.player.y
                self.ground_items.append(sphere)
                self.add_message(
                    f"{pet.name} returns to {pet.pronouns()[2]} sphere. Your pack is too full "
                    f"for the sphere, so it rests at your feet.", 'info')
        return went

    def _throw_unusual_sphere(self, sphere, hit_monster, tx: int, ty: int):
        """Throw the Unusual Soul Sphere: Dad comes, and his song, "The
        Greatest Trainer of All Time", plays; he stays until it ends
        (songs.py; game_songs sees him off). Not on a boss floor, and not
        while another song plays: the sphere stays in the pack."""
        from boss_levels import BOSS_LEVELS
        import songs as _songs
        if self.dungeon_level in BOSS_LEVELS:
            self.add_message(
                "The sphere pulses warmly in your hand, then fades. "
                "You hear Dad's voice: \"I believe in you. This one's yours.\"", 'info')
            return  # sphere NOT consumed — player keeps it
        if _songs.active(self.player) is not None:
            self.add_message(_songs.wait_line(self.player), 'warning')
            return  # one song at a time: the sphere is kept
        self.player.remove_from_inventory(sphere)

        land_x, land_y = (hit_monster.x, hit_monster.y) if hit_monster else (tx, ty)

        # Find a walkable spawn tile near landing
        spawn_x, spawn_y = land_x, land_y
        placed = False
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                nx, ny = land_x + dx, land_y + dy
                if (self.dungeon.is_walkable(nx, ny)
                        and (nx, ny) != (self.player.x, self.player.y)
                        and not monster_at_tile(self.monsters, nx, ny) is not None
                        and (nx, ny) not in self._occupants(hero=False)):
                    spawn_x, spawn_y = nx, ny
                    placed = True
                    break
            if placed:
                break
        if not placed:
            self.add_message(
                "The sphere shatters in a flash of silver light, but there is no room!", 'warning')
            return

        from pet_system import DadPet, roll_rare_sphere_pet
        rare = roll_rare_sphere_pet(self._family_cats_present())   # Shep 1%, each cat 5%
        if rare:
            self._hatch_sphere_pet(rare, spawn_x, spawn_y, level=1,
                                   sphere_id='unusual_soul_sphere')
            return
        dad = DadPet(spawn_x, spawn_y, duration=5)
        # His song plays, and he stays exactly as long as it does.
        dad.song_id = _songs.song_for_companion('dad')
        self.pets.append(dad)
        lines = _songs.begin(self.player, dad.song_id) if dad.song_id else []
        for line in lines or ["Dad is here! Everything will be fine now!"]:
            self.add_message(line, 'success')
        self._seeker_event('dad_summoned')

    def _find_first_monster_in_path(self, x0, y0, x1, y1):
        """Walk Bresenham line from (x0,y0) to (x1,y1). Return first alive monster hit, or None.
        Prevents corner-cutting through diagonal wall gaps."""
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x1 > x0 else -1
        sy = 1 if y1 > y0 else -1
        err = dx - dy
        cx, cy = x0, y0
        while True:
            if cx == x1 and cy == y1:
                break
            e2 = 2 * err
            step_x = e2 > -dy
            step_y = e2 < dx
            # Diagonal step: block if both corners are walls
            if step_x and step_y:
                if (not self.dungeon.is_walkable(cx + sx, cy)
                        and not self.dungeon.is_walkable(cx, cy + sy)):
                    return None  # blocked by corner
            if step_x:
                err -= dy
                cx += sx
            if step_y:
                err += dx
                cy += sy
            if (cx, cy) != (x1, y1):
                # Check for monster at this tile
                for m in self.monsters:
                    if m.alive and is_at_tile(m, cx, cy):
                        return m
                # Check for wall (projectile stops)
                if not self.dungeon.is_walkable(cx, cy):
                    return None
        # Check target tile for monster
        for m in self.monsters:
            if m.alive and is_at_tile(m, x1, y1):
                return m
        return None

    def _apply_thrown_potion(self, potion, monster, display: str):
        """Apply a thrown potion's effect to a monster."""
        if not monster.alive:
            self.add_message(f"The {display} shatters harmlessly.", 'info')
            return
        from status_effects import _RESIST_BLOCKS
        from dice import roll as roll_dice
        effect = potion.effect
        duration = potion.duration if potion.duration > 0 else 10

        # --- Debuff effects ---
        debuff = self._THROW_DEBUFF_MAP.get(effect)
        if debuff:
            # Check resistance via status effects
            for resist, blocked in _RESIST_BLOCKS.items():
                if debuff in blocked and monster.has_effect(resist):
                    self.add_message(
                        f"The {display} splashes {the_name(monster, lower=True)}, but "
                        f"{pronouns(monster)[0]} resists!", 'warning'
                    )
                    return
            # A creature that resists magic is not muddled or frightened by
            # a flask's charm. (Poison is no longer refused for resisting it:
            # what cannot be poisoned at all says so below, status_immune,
            # and the ticks of one that resists poison are cut, typed in
            # Monster.tick_effects.)
            mon_resists = getattr(monster, 'resistances', [])
            if 'magic' in mon_resists and debuff in ('confused', 'hallucinating', 'feared'):
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)}, but "
                    f"{pronouns(monster)[0]} seems immune!", 'warning'
                )
                return
            # Its nature first (status_immune: "The golem does not know
            # fear."), then what it falls to easily (status_weak: half again
            # as long): Game._inflict.
            got, why = self._inflict(monster, debuff, duration, roll=False)
            _he = pronouns(monster)[0].capitalize()
            if not got:
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)}. "
                    + (why or f"{_he} shakes it off."), 'warning')
                return
            label = debuff.replace('_', ' ').title()
            self.add_message(
                f"The {display} splashes {the_name(monster, lower=True)}! {_he} is {label}!"
                + (f" {why}" if why else ''), 'success'
            )
            return

        # --- Buff effects (heals/buffs the monster -- bad idea!) ---
        buff = self._THROW_BUFF_MAP.get(effect)
        if buff and buff not in self._THROW_BUFFS_MONSTERS_USE:
            # Nothing a monster does reads haste, invisibility, regenerating
            # or the resist statuses: "It looks Hasted!" was untrue.
            self.add_message(
                f"The {display} splashes {the_name(monster, lower=True)} but has no effect.", 'info'
            )
            return
        if buff:
            monster.add_effect(buff, duration)
            label = buff.replace('_', ' ').title()
            self.add_message(
                f"The {display} splashes {the_name(monster, lower=True)}. "
                f"{pronouns(monster)[0].capitalize()} looks {label}!", 'danger'
            )
            return

        # --- Healing effects (restore monster HP) ---
        if effect in ('heal', 'extra_heal', 'full_heal'):
            if hasattr(monster, 'can_heal') and not monster.can_heal():
                healed = 0                      # C10: its wound will not close
            elif effect == 'full_heal':
                healed = monster.max_hp - monster.hp
                monster.hp = monster.max_hp
            else:
                amt = roll_dice(potion.power) if potion.power else 10
                if effect == 'extra_heal':
                    amt += 10
                healed = min(amt, monster.max_hp - monster.hp)
                monster.hp = min(monster.max_hp, monster.hp + amt)
            _he = pronouns(monster)[0].capitalize()
            if healed > 0:
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)}. {_he} heals {healed} HP!",
                    'danger'
                )
            else:
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)}. {_he} looks unaffected.",
                    'info'
                )
            return

        # --- Teleport (relocate monster randomly) ---
        if effect == 'teleport':
            import random as _rng
            walkable = [
                (x, y)
                for y in range(self.dungeon.height)
                for x in range(self.dungeon.width)
                if self.dungeon.is_walkable(x, y)
                and not monster_at_tile(self.monsters, x, y) is not None
                and (x, y) not in self._occupants(hero=False)
                and (x, y) != (self.player.x, self.player.y)
            ]
            if walkable:
                nx, ny = _rng.choice(walkable)
                monster.x, monster.y = nx, ny
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)} -- "
                    f"{pronouns(monster)[0]} vanishes!", 'success'
                )
            else:
                self.add_message(
                    f"The {display} splashes {the_name(monster, lower=True)} but nothing happens.", 'info'
                )
            return

        # --- Stat drain (damage the monster instead) ---
        if effect in ('drain_str', 'drain_con', 'drain_int', 'drain_wis'):
            dmg = max(1, monster.max_hp // 20)
            actual = monster.take_damage(dmg)
            self.add_message(
                f"The {display} saps {the_name(monster, lower=True)}'s vitality! ({actual} damage)", 'success'
            )
            return

        # --- Everything else: no meaningful effect on monsters ---
        self.add_message(
            f"The {display} splashes {the_name(monster, lower=True)} but has no effect.", 'info'
        )

    # ------------------------------------------------------------------
    # Combat utilities
    # ------------------------------------------------------------------

    @staticmethod
    def _confused_name(m) -> str:
        """'The confused giant rat', or the hidden name ('Something unseen')
        for a creature the hero cannot see."""
        name = the_name(m)
        if name.startswith('The ') and name[4:] == m.name:
            return f"The confused {m.name}"
        return name

    def _nearest_visible_monster(self):
        """Return the closest alive monster the hero can aim at, or None (an
        invisible or hidden one is not offered: src/unseen.py; nor one only
        sensed through a wall: Game._can_aim_at; nor, to a swallowed hero,
        one outside the gut: holds.strikable). The wands that fly at the
        nearest foe aim here."""
        px, py = self.player.x, self.player.y
        best, best_dist = None, float('inf')
        _aim = getattr(self, '_can_aim_at', None) or self._sees_monster
        for m in holds.strikable(self.player, self.monsters):
            if _aim(m):
                d = abs(m.x - px) + abs(m.y - py)
                if d < best_dist:
                    best, best_dist = m, d
        return best

    # ------------------------------------------------------------------
    # On-kill side effects
    # ------------------------------------------------------------------

    def _answer_a_killing_blow(self):
        """Every ward against death, tried in order, when the player has been
        brought to 0 health by anything from outside: a monster, a spell, a
        trap, poison, a curse. (Not hunger: Player.is_dead does not call this
        for starvation.)

        These lived inside the monster-attack loop, so they answered a
        monster's blow and nothing else: poison, a trap or a chest's needle
        killed straight through the Amulet of Life Saving, the Jade Cicada and
        Joan's breastplate, each of which says it stops a killing blow.

        None answers for a run that has ended (_on_game_over)."""
        if self.player.hp > 0 or self.__dict__.get('_run_over'):
            return
        # Jade Cicada: death save (once per floor).
        # death_save_bonus (chain-equip) adds to the d20 roll determining
        # whether non-Cicada death-saves succeed — and `life_save_resets_per_floor`
        # refreshes the `life_save` status effect each floor.
        if self.player.hp <= 0 and not getattr(self, '_death_save_used', False):
            for _acc in self.player.equipped_accessories:
                if getattr(_acc, 'death_save', False):
                    self.player.hp = 1
                    self._death_save_used = True
                    self.add_message("The jade cicada cracks — but holds! You cling to life!", 'success')
                    _snd.play('player_healed')
                    break

        # Chain-equip passive: reassembly (Tyet of Isis T5) — once per run,
        # restore to full HP + 10 turns regen on lethal damage.
        if self.player.hp <= 0:
            try:
                from chain_passives import consume_run_passive
                if consume_run_passive(self.player, 'reassembly'):
                    self.player.hp = self.player.max_hp
                    self.player._reassembly_regen_remaining = 10
                    self.add_message(
                        "The Tyet of Isis reassembles you from death!", 'success')
            except ImportError:
                pass

        # Breastplate of Joan (maid_does_not_fall): per-floor death save —
        # first lethal hit each floor heals back to 1 HP. Joan fought
        # wounded at Orléans, Patay, Reims; "could not protect against
        # what God willed" but kept her standing through three campaigns.
        if self.player.hp <= 0:
            try:
                from armor_procs import consume_floor_charge
                if consume_floor_charge(self.player, 'maid_does_not_fall'):
                    self.player.hp = 1
                    self.add_message(
                        "BY COMMAND OF GOD — the Maid does not fall! You stand at 1 HP.",
                        'success')
                    _snd.play('player_healed')
            except ImportError:
                pass

        # Chain-equip passive: second_beheading_returns (Green Knight's Plate).
        # On death, revive at full HP next floor; armor is broken.
        if self.player.hp <= 0:
            try:
                from chain_passives import (
                    consume_run_passive, find_passive_item,
                )
                if consume_run_passive(self.player, 'second_beheading_returns'):
                    self.player.hp = self.player.max_hp
                    self.add_message(
                        "GREEN KNIGHT'S OATH: your second beheading returns!", 'success')
                    # Break the armor: clear its chain bonuses
                    _src = find_passive_item(self.player, 'second_beheading_returns')
                    if _src is not None and _src in self.player.armor_slots:
                        idx = self.player.armor_slots.index(_src)
                        self.player.armor_slots[idx] = None
                        self.player.shed_worn_grants(_src)
            except ImportError:
                pass

        # Chain-equip passive: doom_of_the_gods (Armor of Ragnarok T5).
        # On player death, fire a massive AoE blast — last stand against everyone.
        if self.player.hp <= 0:
            try:
                from chain_passives import (
                    consume_run_passive, find_passive_item,
                )
                _src = find_passive_item(self.player, 'doom_of_the_gods')
                if _src is not None and consume_run_passive(self.player, 'doom_of_the_gods'):
                    # The world burns and one walks out of it. Each foe
                    # near loses a share of ITS OWN health (a named foe
                    # a tenth of that); the wearer is left at 1; the
                    # armor is spent. It used to blast for the wearer's
                    # max health, a sixth of a deep monster's, announce
                    # them "annihilated", and leave the wearer dead.
                    from floor_curve import wound
                    px, py = self.player.x, self.player.y
                    _hits = _kills = 0
                    for mm in list(holds.strikable(self.player, self.monsters)):
                        if not mm.alive or abs(mm.x - px) + abs(mm.y - py) > 6:
                            continue
                        _named = bool(getattr(mm, 'is_boss', False)
                                      or 'legendary' in (getattr(mm, 'tags', None) or ()))
                        mm.take_damage(wound(DOOM_SHARE, mm.max_hp, named=_named))
                        _hits += 1
                        if not mm.alive:
                            _kills += 1
                            self._on_monster_killed(mm)
                        else:
                            # Whatever lives through it is thrown down
                            # for DOOM_STAGGER turns: without this the
                            # next foe in the same turn finished the
                            # wearer and the armor bought nothing.
                            mm.status_effects['paralyzed'] = max(
                                int(mm.status_effects.get('paralyzed', 0) or 0), DOOM_STAGGER)
                    self.player.hp = 1
                    if _hits:
                        self.add_message(
                            f"DOOM OF THE GODS! Your armor erupts: {_hits} "
                            f"{'foe is' if _hits == 1 else 'foes are'} burned, {_kills} destroyed, the rest thrown down. "
                            "You stand in the ash with 1 health.", 'success')
                    else:
                        self.add_message(
                            "DOOM OF THE GODS! Your armor erupts and is gone. "
                            "You stand in the ash with 1 health.", 'success')
                    if _src in self.player.armor_slots:
                        idx = self.player.armor_slots.index(_src)
                        self.player.armor_slots[idx] = None
                    self.player.shed_worn_grants(_src)
            except ImportError:
                pass

        # Chain-equip passive: psychopomp_step (Winged Sandals of Hermes T5).
        # On death, ascend one floor with 1 HP. Once per run.
        if self.player.hp <= 0 and self.dungeon_level > 1:
            try:
                from chain_passives import consume_run_passive
                if consume_run_passive(self.player, 'psychopomp_step'):
                    self.player.hp = 1
                    self.add_message(
                        "WINGED SANDALS OF HERMES: a psychopomp's step pulls you back!", 'success')
                    from boss_levels import is_side_floor as _side
                    if _side(self.dungeon_level):
                        # One floor up from the Cow Level (999) was floor
                        # 998: back to the floor its way in stood on instead.
                        self._leave_side_floor()
                    else:
                        self._change_level(self.dungeon_level - 1, enter_from_top=False, via='warp')
            except ImportError:
                pass

        # Ankh of Isis: resurrect on death (consumes the item).
        if self.player.hp <= 0:
            for _acc in self.player.equipped_accessories:
                if getattr(_acc, 'resurrect_on_death', False):
                    # C07: what the Ankh lent comes off with it, as a plain
                    # unequip does (its +2 CON stayed for ever), before the
                    # new health is measured against the true max.
                    try:
                        from chain_equip import is_chain_equip, revert_tier_bonuses
                        if is_chain_equip(_acc) and int(getattr(_acc, 'achieved_tier', 0) or 0) > 0:
                            revert_tier_bonuses(self.player, _acc)
                    except ImportError:
                        pass
                    _fx = getattr(_acc, 'effects', None) or {}
                    # Clear the slot that held the Ankh, then take off what it
                    # lent (Player.accessory_off: AC, and its stats by the
                    # strongest-counts rule)
                    if self.player.amulet_slot is _acc:
                        self.player.amulet_slot = None
                    else:
                        for _i, _r in enumerate(self.player.accessory_slots):
                            if _r is _acc:
                                self.player.accessory_slots[_i] = None
                                break
                    self.player.accessory_off(_acc)
                    self.player.hp = max(1, self.player.max_hp // 2)
                    for _st in worn_statuses(_fx):
                        self._remove_status_if_no_other_grants(_st)
                    self.add_message(
                        "The Ankh of Isis shatters! Isis breathes life back into you!",
                        'success')
                    self._chron('loss', "Died, and Isis pulled me back. The ankh is dust.")
                    _snd.play('player_healed')
                    break

        # Life Save: if the blow was fatal, survive at 1 HP (burns the amulet)
        if self.player.hp <= 0 and self.player.has_effect('life_save'):
            self.player.hp = 1
            del self.player.status_effects['life_save']
            # An Amulet of Life Saving leaves a share of the health bar by its
            # tier (rings.py); every other ward leaves 1.
            import rings as _rings
            _amu = getattr(self.player, 'amulet_slot', None)
            _share = _rings.life_saving_share(_amu) if _amu is not None else 0.0
            # The thing that gave it is spent with it. It was not, so
            # taking Excalibur or the amulet off and putting it back
            # on bought another life every time.
            _src = None
            for _it in ([self.player.weapon, getattr(self.player, 'ranged_weapon', None),
                         self.player.shield, getattr(self.player, 'amulet_slot', None),
                         getattr(self.player, 'belt_slot', None)]
                        + list(self.player.armor_slots) + list(self.player.accessory_slots)):
                if _it is None:
                    continue
                if getattr(_it, 'on_equip_status', '') == 'life_save':
                    _it.on_equip_status = ''
                    _src = _src or _it
                _fx = getattr(_it, 'effects', None)
                if isinstance(_fx, dict) and _fx.get('status') == 'life_save':
                    _it.effects = {k: v for k, v in _fx.items() if k != 'status'}
                    _src = _src or _it
                # A chain item's tier bonus (the Tyet of Isis) gave it: spent
                # at this depth, so attuning again gives no other life
                # (chain_equip.life_save_spent; a tier that renews it every
                # floor gives it back on a deeper one).
                if 'life_save' in (getattr(_it, '_chain_statuses', None) or ()):
                    _src = _src or _it
                # Whichever field gave it, a chain item that spent its life is
                # marked: at tier 1 the Tyet's life is its base effect, and a
                # re-attune at a higher tier gave a fresh one.
                if _src is _it:
                    try:
                        from chain_equip import is_chain_equip as _ice
                        if _ice(_it):
                            _it._life_save_spent_at = int(
                                getattr(self.player, 'deepest_floor_reached', 0) or 0)
                    except ImportError:
                        pass
                # One death spends one ward: the loop went on and spent every
                # worn source of life_save on the same blow.
                if _src is not None:
                    break
            # A second worn source still holds a life for the next blow.
            if _src is not None and self.player._still_granted('life_save', None):
                self.player.status_effects['life_save'] = -1
            if _src is not None and _src is _amu and _share > 0:
                self.player.hp = max(1, int(self.player.max_hp * _share))
            self.add_message(
                f"{'The ' + _src.name if _src is not None else 'A ward'} blazes -- death averted! "
                "Its life-saving magic is spent.", 'success'
            )
            _snd.play('player_healed')

    def _on_monster_killed(self, monster, *, chain_score: int = 0, ranged: bool = False,
                           unarmed: bool = False, hp_pct_before: float | None = None):
        """Central handler for ALL monster kills: treasure, corpse, boss popup, seal tracking,
        plus the canonical quirk on_kill hook.

        Combat callers pass chain_score/ranged/unarmed/hp_pct_before. Spell, wand, AOE, and
        trap kill paths use defaults (chain_score=0, ranged=False) and still fire the hook
        for kill-count quirks like Caesar, Kali, Boudicca, Leonidas, Battle Trance, etc.
        """
        # One death, one handling. A monster that died inside its own attack
        # with a fire shield up was handled twice: two corpses, two kills,
        # and for a boss two drops and two gifts.
        if getattr(monster, '_kill_handled', False):
            return
        # An invisible creature shows what it was as it falls: the kill and
        # its corpse are named.
        if getattr(monster, '_unseen', False):
            monster._unseen = False
        # What the killing blow set off (its techniques, the weakness it met)
        # is said before the death, its loot and its popup.
        self._say_action_lines()
        # The Black Knight is never killed: a killing blow is one more limb
        # (black_knight.BlackKnight), and at the end he is a torso calling it
        # a draw. A path that set him dead and came here finds him alive.
        if getattr(monster, 'is_black_knight', False):
            return
        _snd.play('boss_kill' if (getattr(monster, 'is_boss', False)
                                  or 'legendary' in (getattr(monster, 'tags', None) or ())
                                  or (getattr(monster, 'treasure', None) or {}).get('boss_scroll_id'))
                  else 'kill')
        self.level_mgr.monsters_killed += 1
        self._effects_killed(monster)      # what it ate comes back; its hold ends (game_effects.py)
        # Marker read by _process_collateral_kills so a monster handled here
        # is not processed a second time by the post-attack sweep.
        monster._kill_handled = True
        # Curtana's spare is announced by the melee on_complete (the spared
        # monster is alive, so this handler is never reached for it). The
        # flag used to be consumed HERE, which meant it sat armed until the
        # next real kill and swallowed that kill's loot and corpse instead.
        self.player._spared_this_attack = False
        # A banished creature (the Banishment spell) was sent to its own
        # plane, not killed: it is not "slain", leaves no body (below) and
        # takes its gold and goods home with it. It still counts as beaten:
        # the kill count, achievements and kill quirks below (Brandon,
        # 2026-11-06: "credit, no loot"). A thief's takings were given back
        # when it was banished.
        _banished = bool(getattr(monster, '_banished', False))
        # A Stray Kid danced down is not "slain": he crumbles (below).
        if not _banished and not getattr(monster, '_danced_down', False):
            self.add_message(f"{the_name(monster)} is slain!", 'success')
        # A war-band answers the fall of one of its own (src/war_bands.py),
        # once he has fallen: "With the hobgoblin down, the scouts scatter!"
        # came before "The Hobgoblin is slain!" (bug bash 3.5.1 E).
        self._band_member_died(monster)
        # Its own side saw it fall (AI-1: game_behaviour.py).
        self._ai_on_kill(monster)
        # A holder's death frees the hero; its unused kit falls (AI-3).
        self._ways_on_kill(monster, banished=_banished)
        if not _banished:
            self._drop_treasure(monster)
        # A thief gives back everything it stole (src/theft.py).
        for _tmsg in theft.give_back(self, monster):
            self.add_message(_tmsg, 'loot')
        self._lore_powers_killed(monster)      # the Vetala's spirit finds another body (slice M)
        # A Stray Kid crumbles to nothing (a round of the dance-off won:
        # game_stray_kids._sk_fall); the last leaves the photo.
        self._stray_kids_member_died(monster)

        # Cadmus / Vel of Murugan / Shamshir (engine wave 4):
        # summon_after_kill_with_tag — combat side set _pending_summon
        # with details; we spawn a temp ally Pet here.
        _ps = getattr(self.player, '_pending_summon', None)
        if _ps:
            self.player._pending_summon = None
            try:
                # (Pet and random_pet_species come from the module imports. A
                # local `from pet_system import ... random_pet_species` named a
                # function that does not exist; the except below swallowed the
                # ImportError and no kill-summon ally ever appeared.)
                _spawn_x, _spawn_y = _ps.get('spawn_at', (self.player.x, self.player.y))
                # Adjacent fallback if spawn tile occupied
                if (_spawn_x, _spawn_y) in self._occupants(hero=False) \
                        or not self.dungeon.is_walkable(_spawn_x, _spawn_y):
                    for _dx in (-1, 0, 1):
                        for _dy in (-1, 0, 1):
                            if _dx == 0 and _dy == 0:
                                continue
                            _nx, _ny = _spawn_x + _dx, _spawn_y + _dy
                            if (self.dungeon.is_walkable(_nx, _ny)
                                    and (_nx, _ny) not in self._occupants(hero=False)):
                                _spawn_x, _spawn_y = _nx, _ny
                                break
                _species = random_pet_species()
                _ally = Pet(_species, _spawn_x, _spawn_y)
                # It springs from the slain creature and is as strong as that
                # creature was (its own level, from monsters.json).
                _ally.level = _monster_level(monster)
                _ally._refresh_stats()
                # Temp pet: scale max_hp + flag duration.
                _max_pct = float(_ps.get('max_hp_pct', 0.5) or 0.5)
                _ally.max_hp = max(5, int(_ally.max_hp * _max_pct))
                _ally.hp = _ally.max_hp
                _ally._temp_duration = int(_ps.get('duration_turns', 5) or 5)
                self.pets.append(_ally)
                self.add_message(
                    f"From the slain {monster.name} {self._a_or_an(_ally.name)} springs forth — bound to your side!",
                    'success')
            except Exception:
                pass

        # Zireael (engine wave 3): extra_action_after_kill — Ciri's speed.
        # On kill, apply 1-turn haste so the player effectively gets a free
        # action. Capped at once per combat turn via _zireael_used_this_turn
        # which the turn-advance code clears.
        _w_zir = self.player.weapon
        if (_w_zir and getattr(_w_zir, 'extra_action_after_kill', False)
                and not getattr(self.player, '_zireael_used_this_turn', False)):
            self.player.add_effect('hasted', 1)
            self.player._zireael_used_this_turn = True

        # Pharaoh's Crook / Cain's Club / Oathkeeper (engine wave 3):
        # equipped_ally_aura_buff_str — pets within 5 tiles get +N STR.
        # Apply on every kill to refresh. Reverses naturally when pet
        # exits the radius or weapon is unequipped (re-checked here).
        for _slot in (self.player.weapon, getattr(self.player, 'ranged_weapon', None)):
            _bonus = int(getattr(_slot, 'equipped_ally_aura_buff_str', 0) or 0) if _slot else 0
            if _bonus > 0:
                _px, _py = self.player.x, self.player.y
                for _pet in self.pets:
                    if (getattr(_pet, 'alive', False)
                            and abs(_pet.x - _px) <= 5 and abs(_pet.y - _py) <= 5):
                        # Idempotent — only apply once per pet per equip
                        if not getattr(_pet, '_aura_str_applied_by', None):
                            cur_str = int(getattr(_pet, 'STR', 0) or 0)
                            if cur_str > 0:
                                _pet.STR = cur_str + _bonus
                                _pet._aura_str_applied_by = id(_slot)
        # The Seeker's achievements (game_seeker.py): what fell, and how.
        self._seeker_event('kill', monster=monster.kind, ranged=bool(ranged),
                           unarmed=bool(unarmed), boss=bool(getattr(monster, 'is_boss', False)),
                           legendary='legendary' in (getattr(monster, 'tags', None) or ()),
                           family=getattr(monster, 'family', None),
                           coat=monster.__dict__.get('_killed_coated'),
                           flask=monster.__dict__.get('_killed_by_flask'))
        if getattr(monster, 'is_boss', False):
            import boons as _boons
            if _boons.solved_quest(self.player, monster.kind):
                self._seeker_event('story_way', monster=monster.kind)
        # Quirk on_kill hook — single canonical call site
        qs = getattr(self, 'quirk_system', None)
        if qs:
            if hp_pct_before is None:
                hp_pct_before = self.player.hp / max(1, self.player.max_hp)
            qs.on_kill(
                monster_kind=monster.kind,
                chain_score=chain_score,
                ranged=ranged,
                unarmed=unarmed,
                hp_pct_before=hp_pct_before,
                is_feared=self.player.has_effect('feared'),
                flask=bool(monster.__dict__.get('_killed_by_flask')),
            )
        # Boss narrative popup
        story_key = self._BOSS_STORY_KEYS.get(monster.kind)
        if story_key and self.player.is_dead():
            story_key = None          # a pet finished it after the player fell
        if story_key:
            # Queued: it opens once the kill has been seen (game_popups.PopupMixin).
            self._show_story_popup(story_key, STATE_PLAYER, queued=True)
            _BOSS_CHRONICLE = {
                'asterion_minotaur': "Killed the Minotaur, Asterion. The Labyrinth is quiet.",
                'medusa_gorgon': "Killed Medusa without once looking straight at her.",
                'fafnir_dragon': "Killed Fafnir the dragon. His scales were like iron.",
                'fenrir_wolf': "Fenrir is down, bound or dead. Not sure which.",
                'abaddon_destroyer': "Destroyed Abaddon. The Pit is sealed.",
            }
            self._chron('boss', _BOSS_CHRONICLE.get(monster.kind, f"Killed {monster.name}. It is done."),
                        once=f'boss:{monster.kind}')
        # The Green Knight dead keeps no appointment at his chapel (C24).
        self._green_knight_slain(monster)
        # Old Nickel dead: his deed, and the Bloomleaf Cloak where he fell
        # if no drop set it down (emberpup_encounter.BloomleafMixin).
        self._cloak_wearer_slain(monster)
        if hasattr(self, '_bococho_monster_died'):
            self._bococho_monster_died(monster)  # Gilt Varro: his birds run (bococho_encounter.py)
        # Mini-bosses and legends: their death is an event in the run's story.
        # (Only the five gate bosses were ever recorded.)
        if (getattr(monster, 'is_mini_boss', False) and not story_key
                and not getattr(monster, 'is_seal_demon', False)):
            self._chron(
                'boss',
                getattr(monster, 'kill_chronicle', '')
                or f"{the_name(monster)} is dead, and I am left standing.",
                once=f'boss:{monster.kind}')
            # A named pair (Stheno and Euryale, MON-10): each has her own line
            # above, and the pair's line is written only when the second falls.
            _partner = getattr(monster, 'kill_pair', '')
            if _partner and getattr(monster, 'kill_pair_chronicle', ''):
                import chronicle as _chronicle
                if _chronicle.logged(self, f'boss:{_partner}'):
                    self._chron('boss', monster.kill_pair_chronicle,
                                once='boss_pair:' + '+'.join(sorted((monster.kind, _partner))))
        # A gate boss leaves three gifts; the player takes one (boons.py).
        # Only noted here: main.update opens the choice once the kill, its
        # messages and the story popup are finished.
        import boons
        if (boons.offer_for(monster.kind) and not self.player.is_dead()
                and not boons.already_taken(self.player, monster.kind)):
            self.player.pending_boon = monster.kind
        # A guardian whose death unbars the stair (the Labyrinth).
        if getattr(self.dungeon, 'stairs_guardian', None) == monster.kind:
            self.add_message(
                getattr(self.dungeon, 'stairs_guardian_open_line', '')
                or "The way down stands open.", 'success')
            # And the bar across it breaks, where it can be seen (decor.py).
            import decor as _decor
            _decor.open_barrier(self.dungeon)
        # Fafnir drops a unique blood potion with a hint about the throw-over reforge
        if monster.kind == 'fafnir_dragon':
            self._spawn_fafnir_blood(monster.x, monster.y)
        # Abaddon guards the Philosopher's Stone; it falls where he does.
        if monster.kind == 'abaddon_destroyer':
            self._drop_philosophers_stone(monster.x, monster.y)
            # Every trait point still held for a deeper floor comes in now.
            for _stat, _n in self.player.pay_quirk_stats_owed(everything=True):
                self.add_message(
                    f"A trait you earned comes into its own: {_stat} +{_n}.", 'success')
        # Seal demon: track broken seal
        if getattr(monster, 'is_seal_demon', False):
            seal_id = 'seal_of_' + monster.kind.replace('seal_demon_', '')
            self.seals_broken.add(seal_id)
            count = len(self.seals_broken)
            self._seeker_event('seals_broken', count=count)
            _ORD = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh']
            _SEAL_WORDS = ['one', 'two', 'three', 'four', 'five', 'six', 'seven']
            _short = monster.name.split(',')[0]
            self.add_message(
                f"{_short} falls. The {_ORD[min(count, 7) - 1]} of seven seals is broken.",
                'success')
            self._chron('boss', f"Killed {monster.name}. Seals broken: {_SEAL_WORDS[min(count, 7) - 1]} of the seven.",
                        once=f'seal:{seal_id}')
            if count == 7:
                self.add_message(
                    "ALL SEVEN SEALS ARE BROKEN. The way to the Pit stands open.", 'danger')
                self._chron('boss', "All seven seals broken. What lay below is free. Must face it.")
        # A creature that by lore leaves no body (a vampire staked to ash, a
        # golem whose letter is erased: family_edges.after_blow) leaves no
        # corpse; its loot dropped above (Brandon, 3.3.3).
        if not _banished and not getattr(monster, '_no_corpse', False):
            self.ground_items.append(self._make_corpse(monster))

    def _announce_scale_hit(self, monster, damage: int):
        """Tell the player what the scales did to that blow."""
        if getattr(self.player, '_ward_blocked', False) and damage > 0:
            self.player._ward_blocked = False
            if not getattr(monster, '_ward_hint_shown', False):
                monster._ward_hint_shown = True
                self.add_message(
                    f"Your blow sinks into the dark around {the_name(monster, lower=True)} "
                    f"and half of it is lost there.", 'warning')
        if getattr(monster, '_recovered_note', False):
            monster._recovered_note = False
            if monster.alive:
                self.add_message(
                    f"{the_name(monster)} has had time to mend. Wounds you gave have closed.",
                    'warning')
        if not getattr(monster, 'dragon_scales', 0) or damage <= 0:
            return
        # The blow went past the scales (blade flow, a chain bypass, the
        # Missing Scale: combat.strike_damage): nothing skated off them.
        if getattr(self.player, '_scales_skipped', False):
            self.player._scales_skipped = False
            self.player._belly_strike = False
            return
        if getattr(self.player, '_belly_strike', False):
            self.add_message(
                f"From the pit you strike up under the scales, into "
                f"{the_name(monster, lower=True)}'s soft belly.", 'success')
        elif not getattr(self.player.weapon, 'ignore_resistances', False):
            if not getattr(monster, '_scale_hint_shown', False):
                monster._scale_hint_shown = True
                self.add_message(
                    f"Your blow skates off {the_name(monster, lower=True)}'s scales. "
                    f"Only a little of it gets through.", 'warning')
        self.player._belly_strike = False

    # The Destroyer's swarms (not the cult's soldiers, who are only men).
    _LOCUST_KINDS = frozenset({'abyssal_locust', 'locust_swarmlord'})

    def _locust_calmed(self, m) -> bool:
        """A locust leaves the wearer of the Locust Charm alone until it is
        struck (``_struck``, set by Monster.take_damage)."""
        if m.kind not in self._LOCUST_KINDS and 'locust' not in (m.tags or ()):
            return False
        if getattr(m, '_struck', False):
            return False
        p = self.player
        if not (hasattr(p, 'amulet_slot') and hasattr(p, 'accessory_slots')):
            return False
        return any(getattr(a, 'calms_locusts', False) for a in p.equipped_accessories)

    def _green_girdle_spares(self, monster) -> bool:
        """The Green Girdle (Gawain's, from Lady Bertilak): the Green Knight's
        return blow, the one he strikes after his head is back on, cannot
        kill its wearer. Called when such a blow has just brought the hero
        to 0: the hero is left at 1, and told why.

        It turns ONE blow, as the story says, then it is spent on this knight
        (`_girdle_spent`, saved with him; bug bash 5 INT-04: it used to turn
        every killing blow he struck, so he could never kill its wearer)."""
        if getattr(monster, 'kind', '') != 'green_knight' or not getattr(monster, '_has_revived', False):
            return False
        if monster.__dict__.get('_girdle_spent', False):
            return False
        p = self.player
        worn = list(getattr(p, 'armor_slots', None) or ()) + [getattr(p, 'belt_slot', None)]
        if not any(getattr(w, 'id', '') == 'green_girdle' for w in worn if w is not None):
            return False
        if p.hp > 0:
            return False
        p.hp = 1
        monster.__dict__['_girdle_spent'] = True
        import deeds
        reg = self._deeds_reg()
        if deeds.has(reg, 'told.green_chapel_left') or deeds.has(reg, 'told.green_chapel_fought'):
            # He waited at his chapel and the hero would not kneel (C24).
            line = ('The axe stops a hair from your neck, and the Green Knight laughs. '
                    '"You would not kneel at my chapel," he says, "and you lacked a little '
                    'loyalty. But only a little, and for love of your life."')
        else:
            line = ('The axe stops a hair from your neck, and the Green Knight laughs. '
                    '"You lacked a little loyalty," he says. "But only a little, and for '
                    'love of your life."')
        self.add_message(line, 'warning')
        # He has had his return blow and named the girdle: the Green Chapel
        # (C24) has nothing left to ask, so it never comes after this.
        deeds.note(self, 'flag.green_girdle_turned', source='engine:green_girdle', unique=True)
        # once=: the Journal remembers it was written, across a reload.
        self._chron(
            'deed',
            "The green girdle turned the Green Knight's axe from my neck.",
            once='green_girdle')
        return True

    # The Green Chapel (C24, ENCOUNTER_STORIES_DRAFT Part J11): the Knight's
    # appointment with a hero who took the Green Girdle and lied to his host.
    # The scene is data (flv_green_chapel); these hooks keep the Green Knight
    # himself, the planned mini-boss, in step with it.
    GREEN_CHAPEL_TAG = 'flv_green_chapel'

    def _green_knight_slain(self, monster):
        """The Green Knight's head came off and stayed off: deed
        ``slew.green_knight``. A dead knight keeps no appointment, so the
        Green Chapel never comes after this."""
        if getattr(monster, 'kind', '') != 'green_knight':
            return
        import deeds
        deeds.note(self, 'slew.green_knight', source='engine:green_knight', unique=True)

    def _green_knight_retires(self):
        """The Green Knight has had his blow at his chapel (the hero knelt) or
        been told the truth before he swung: the bargain is paid, and he never
        comes again this run as a mini-boss. Called after an outcome's deeds
        are recorded."""
        import deeds
        reg = self._deeds_reg()
        if not (deeds.has(reg, 'told.green_chapel_blow')
                or deeds.has(reg, 'told.owned_up_to_green_knight')):
            return
        lm = getattr(self, 'level_mgr', None)
        placed = getattr(lm, '_placed_mini_bosses', None)
        if isinstance(placed, set):
            placed.add('green_knight')

    def _green_knight_keeps_his_chapel(self):
        """The Green Chapel was just placed on this floor. If the floor was
        also rolled for the Green Knight as a mini-boss (his peak is floor
        74, the chapel's band 67-73, and a carried callback can slip), he is
        at his chapel instead: the wandering copy goes before it is ever
        seen (the level manager has already counted him placed, so he is
        not rolled again). On any other floor nothing changes here: kneeling
        or owning up retires him (_green_knight_retires), and walking away
        leaves him free to come for his blow later."""
        self.monsters[:] = [
            m for m in self.monsters
            if not (getattr(m, 'kind', '') == 'green_knight'
                    and getattr(m, 'is_mini_boss', False)
                    and not getattr(m, '_flavor_encounter_tag', None)
                    and not getattr(m, '_npc_encounter_tag', None))]

    def _death_gives_back_a_breath(self, hp_before: int) -> bool:
        """Death's Chessboard (H07): a hero who beat Death at chess for their
        own life holds the deed ``flag.deaths_lost_turn``. Once, on the ascent,
        the blow from Death's pursuit that would have killed them misses: the
        hero's health is put back as it was before the blow. The deed
        ``flag.deaths_lost_turn_spent`` records that the breath is used."""
        import deeds
        reg = self._deeds_reg()
        if not deeds.has(reg, 'flag.deaths_lost_turn') or deeds.has(reg, 'flag.deaths_lost_turn_spent'):
            return False
        deeds.note(self, 'flag.deaths_lost_turn_spent', source='engine:death_pursuit', unique=True)
        self.player.hp = max(1, int(hp_before))
        self.add_message(
            "The scythe comes down through the place where you were a breath ago. "
            "Death looks at the blade, and then at you, and nods. One breath, as promised.",
            'warning')
        self._chron(
            'deed',
            "Death missed on purpose: the one breath promised me at the chessboard.")
        return True

    def _announce_revive(self, monster):
        """The Green Knight's beheading game: say so when a foe that should
        have died stands back up. take_damage set `_just_revived` and nothing
        ever read it, so his health bar simply refilled in silence."""
        if not getattr(monster, '_just_revived', False):
            return
        monster._just_revived = False
        line = getattr(monster, 'revive_message', '') or (
            f"{the_name(monster)} should be dead, and is getting up.")
        self.add_message(line, 'danger')
        self._chron('notice',
                    f"Struck {the_name(monster, lower=True)} down and {pronouns(monster)[0]} rose again.",
                    once=f'revive:{monster.kind}')

    def _drop_philosophers_stone(self, x: int, y: int):
        """Place the Stone at (x, y) unless one already exists in this run
        (a save made on floor 100 before this change has one on the floor)."""
        def _is_stone(it):
            return getattr(it, 'id', '') == 'philosophers_stone'
        if any(_is_stone(i) for i in self.ground_items) \
                or any(_is_stone(i) for i in self.player.inventory):
            return
        from level_manager import spawn_stone_at
        stone = spawn_stone_at(x, y)
        if stone is None:
            return
        self.ground_items.append(stone)
        self.add_message(
            "Where the Destroyer stood, something small and warm lies on the "
            "scorched stone.", 'loot')

    def _open_boon_menu(self) -> bool:
        """Show a fallen gate boss's three gifts. Returns True if it opened."""
        import boons
        from game_states import STATE_BOON_MENU
        kind = getattr(self.player, 'pending_boon', None)
        if not kind or self.state != STATE_PLAYER or self.player.is_dead():
            return False
        if boons.already_taken(self.player, kind) or not boons.offer_for(kind):
            self.player.pending_boon = None
            return False
        self._boon_kind = kind
        self.state = STATE_BOON_MENU
        _snd.play('boon')
        return True

    def _boon_pick(self, index: int):
        import boons
        kind = getattr(self, '_boon_kind', None) or getattr(self.player, 'pending_boon', None)
        got = boons.take(self.player, kind, index) if kind else None
        if got is None:
            return
        gift, amount = got
        self.player.pending_boon = None
        self._boon_kind = None
        self.state = STATE_PLAYER
        self.add_message(gift['text'], 'success')
        self.add_message(
            f"You take {gift['name']}: {boons.STAT_NAMES.get(gift['stat'], gift['stat'])} "
            f"+{amount}, for good.", 'success')
        from chronicle import in_sentence
        self._chron('discovery', f"Took {in_sentence(gift['name'])}. Left the other two gifts.")

    def _drop_treasure(self, monster):
        """Drop gold and possibly an item when a monster dies."""
        import random as _rng
        treasure = getattr(monster, 'treasure', {})
        gold_range = treasure.get('gold', [0, 0])
        gold = _rng.randint(int(gold_range[0]), max(int(gold_range[0]), int(gold_range[1])))
        if gold > 0:
            from items import add_gold_to_tile
            add_gold_to_tile(self.ground_items, gold, monster.x, monster.y)
            self.add_message(
                f"{the_name(monster)} drops {gold:,} gold coins.", 'loot'
            )
        item_chance = treasure.get('item_chance', 0.0)
        # A demon bound by the Seventy-Two Seals (the Robes of Solomon, tier
        # 5) always leaves an item: the mark was set and nothing read it.
        if monster.__dict__.get('_seal_marked'):
            item_chance = 1.0
        if _rng.random() < item_chance:
            item_tier = int(treasure.get('item_tier', 1))
            self._spawn_treasure_item(monster.x, monster.y, item_tier)

        # Gems, jewellery, plate (treasure.py): a dragon's hoard, a vampire's
        # old money, a thief's takings. ``treasure_chance`` and the kinds are
        # written by lore into monsters.json (tools/balance/gold_by_lore.py);
        # what drops is weighted to the floor like any loot.
        t_chance = float(treasure.get('treasure_chance', 0) or 0)
        if t_chance > 0 and _rng.random() < t_chance:
            import treasure as _tr
            piece = _tr.roll(self.dungeon_level, _rng, treasure.get('treasure_kinds'),
                             monster.x, monster.y)
            if piece is not None:
                self.ground_items.append(piece)
                self.add_message(f"{the_name(monster)} drops {self._a_or_an(self._display_name(piece))}.",
                                 'loot')

        # Archer ammo drop: monsters with bows/crossbows in their attack
        # profile carry their own ammo. Per-profile chance + count_range
        # tuned in data/monsters.json under treasure.ammo_drop.
        ammo_drop = treasure.get('ammo_drop')
        if ammo_drop and _rng.random() < float(ammo_drop.get('chance', 0.65)):
            cmin, cmax = ammo_drop.get('count_range', [3, 8])
            count = _rng.randint(int(cmin), int(cmax))
            self._spawn_archer_ammo(monster.x, monster.y,
                                    ammo_drop['ammo_id'], count)

        # Boss reward scroll
        boss_scroll_id = treasure.get('boss_scroll_id')
        if boss_scroll_id:
            self._spawn_boss_scroll(monster.x, monster.y, boss_scroll_id)

        # Unique mini-boss drop
        unique_drop_id = treasure.get('unique_drop_id')
        if unique_drop_id:
            self._spawn_unique_item(monster.x, monster.y, unique_drop_id)

    def _spawn_archer_ammo(self, x: int, y: int, ammo_id: str, count: int):
        """Drop a stack of `count` ammo items at (x, y). Used by archer
        monsters whose treasure profile names an ammo_id."""
        from items import load_items, copy_at
        try:
            ammos = load_items('ammo')
            template = next((a for a in ammos if a.id == ammo_id), None)
            if template:
                stack = copy_at(template, x, y)
                stack.count = count
                self.ground_items.append(stack)
        except Exception:
            pass

    def _make_corpse(self, monster):
        """Create a Corpse for a monster, auto-identifying it if the type is already known."""
        from items import Corpse
        c = Corpse(
            monster.name, monster.kind, monster.x, monster.y,
            harvest_tier=monster.harvest_tier,
            harvest_threshold=monster.harvest_threshold,
            ingredient_id=monster.ingredient_id,
            lore=getattr(monster, 'lore', ''),
            monster_def={
                'hp': monster.max_hp,
                'thac0': monster.thac0,
                'attacks': monster.attacks,
                'resistances': monster.resistances,
                'weaknesses': monster.weaknesses,
                'speed': monster.speed,
                # tags drive weapons and materials on the corpse page (the
                # family is the separate `family` field, copied below).
                'tags': list(getattr(monster, 'tags', []) or []),
                # peak_floor drives the identify-question tier (depth-first).
                'peak_floor': int(getattr(monster, 'peak_floor', 0) or 0),
            },
        )
        # Its monster family travels with the body (src/family_lore.py).
        c.family = getattr(monster, 'family', None)
        # A type the hero studied himself is known forever: its corpses
        # spawn pre-identified (one-question identify, True Name model). A
        # kind the Book of Thoth only opened the page of still asks, so its
        # study can still count for its family (items.corpse_is_known; a
        # kind with no family keeps the old page-opened rule).
        from items import corpse_is_known
        if corpse_is_known(self.player, c):
            c.id_level = 5
        return c

    def _spawn_treasure_item(self, x: int, y: int, tier: int):
        """Place a random COMMON item of up to `tier` at (x,y).

        Uniques are explicitly excluded — they come from `unique_drop_id`
        (mini-boss fixed drops) and rare chest rolls, not from regular
        monster treasure. Weapon/armor/shield commons are template-
        instantiated; the JSON files only hold uniques.
        """
        import random as _rng
        from items import (load_items, copy_at, is_random_loot,
                            pick_random_weapon_for_floor,
                            pick_random_armor_for_floor,
                            pick_random_shield_for_floor)
        # Loot is at least as deep as the floor it drops on. The old rule was
        # tier * 5 alone and tiers stop at 5, so everything past floor 25
        # (Anansi on floor 92 included) dropped floor-25 gear.
        _here = int(getattr(self, 'dungeon_level', 1) or 1)
        if not 1 <= _here <= 100:      # a side floor (the Cow Level is numbered 999)
            _here = max(1, min(100, int(self._side_floor_return_level() or 1)))
        # ...and only a little deeper (items.loot_floor): `tier * 5` on its
        # own put floor-5 and floor-10 gear in floor-1 drops.
        from items import loot_floor
        effective_floor = max(_here, min(tier * 5, loot_floor(_here, tier * 5)))

        # 50% weapon/armor/shield (template+material common) by the loot
        # split (45 / 45 / 10, gear.pick_gear_class), 50% magic item pool
        roll = _rng.random()
        if roll < 0.50:
            from items import pick_random_gear_for_floor
            gear = pick_random_gear_for_floor(effective_floor, _rng)
        else:
            gear = None
            candidates = []
            for cls_name in ('accessory', 'wand', 'scroll', 'potion', 'ammo', 'light'):
                try:
                    for item in load_items(cls_name):
                        if getattr(item, 'is_unique', False):
                            continue
                        if not is_random_loot(item):     # scripted rewards
                            continue
                        if item.min_level <= effective_floor:
                            candidates.append(item)
                except Exception:
                    pass
            if candidates:
                # The class by a written share (container_system.
                # DROP_MAGIC_SHARE: it went by how many kinds a class has,
                # which made a third of these rings), then the kind by its
                # own floor spawn weight (a flat choice made a harmful potion
                # as likely as a healing one).
                from container_system import DROP_MAGIC_SHARE, pick_by_class_share
                gear = pick_by_class_share(candidates, DROP_MAGIC_SHARE, effective_floor, _rng)

        if gear is not None:
            chosen = copy_at(gear, x, y) if hasattr(gear, 'id') else gear
            chosen.x, chosen.y = x, y
            from dungeon import dress_spawn
            dress_spawn(chosen, effective_floor, _rng, buc=False)   # charges and counts only
            self.ground_items.append(chosen)
            self.add_message(f"It drops {self._a_or_an(self._display_name(chosen))}!", 'loot')

    # ------------------------------------------------------------------
    # Ranged targeting
    # ------------------------------------------------------------------

    def _open_targeting(self):
        """Enter targeting mode for ranged attacks (f key)."""
        weapon = self.player.ranged_weapon
        if not weapon or not weapon.requires_ammo:
            self.add_message("You have no ranged weapon equipped.", 'warning')
            return

        # Check ammo (skip for infinite ammo weapons like Sling of David)
        ammo_type = weapon.requires_ammo
        if not getattr(weapon, 'infinite_ammo', False):
            ammo_items = [i for i in self.player.inventory
                          if getattr(i, 'ammo_type', None) == ammo_type]
            if not ammo_items:
                self.add_message(
                    f"You have no {ammo_type}s! Cannot fire the {self._bare_name(weapon)}.", 'warning'
                )
                return

        # Build candidate list: alive monsters within weapon reach + ammo.
        # The list itself holds only creatures the hero SEES (the
        # _target_candidates setter, 2026-11-27: it had offered creatures
        # behind walls and to a blinded hero). A shot needs no line of sight
        # (2026-05-30): the cursor may still go to any tile in reach and the
        # arrow flies into the dark until it hits the first thing in its path.
        px, py = self.player.x, self.player.y
        from combat import can_ranged_attack
        candidates = [
            m for m in self.monsters
            if m.alive and can_ranged_attack(self.player, m, self.dungeon)
        ]
        candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))

        self._target_candidates = candidates
        candidates = self._target_candidates     # what the list really offers: the cursor opens there
        self._target_idx = 0
        self._melee_targeting = False

        if candidates:
            m = candidates[0]
            self.target_cursor_x = m.x
            self.target_cursor_y = m.y
        else:
            # No valid targets -- cursor starts on player
            self.target_cursor_x = px
            self.target_cursor_y = py

        self.state = STATE_TARGET
        if candidates:
            self.add_message(
                f"Targeting with the {self._bare_name(weapon)} -- arrow keys to move, TAB to cycle, ENTER to fire, ESC to cancel.",
                'info'
            )
        else:
            self.add_message(
                f"No targets in range for the {self._bare_name(weapon)}. Move cursor with arrow keys, ENTER to fire, ESC to cancel.",
                'info'
            )

    def _confirm_wand_target(self):
        """Confirm wand target, then start the science quiz."""
        from combat import _line_of_sight
        cx, cy = self.target_cursor_x, self.target_cursor_y
        self._wand_targeting = False
        wand = self._pending_wand
        self._pending_wand = None

        target = monster_at_tile(self.monsters, cx, cy)
        if not target or (cx, cy) not in self.visible:
            self.add_message("No valid target.", 'warning')
            self.state = STATE_PLAYER
            return

        # Line of sight check
        if not _line_of_sight(self.player.x, self.player.y, cx, cy, self.dungeon):
            self.add_message("No clear line of sight!", 'warning')
            self.state = STATE_PLAYER
            return

        why = holds.aim_refused(self.player, target, self.monsters)
        if why:                              # swallowed: no charge spent, no turn
            self.add_message(why, 'warning')
            self.state = STATE_PLAYER
            return

        # Store target for the quiz callback
        if not self._gate('wand', target=target):
            return
        self._wand_target_monster = target
        display = self._display_name(wand)
        self.quiz_title = f"INVOKING {display.upper()}  --  SCIENCE"
        self.state = STATE_QUIZ
        _was_identified = getattr(wand, 'identified', False) or wand.id in self.player.known_item_ids

        def on_complete(result):
            self.state = STATE_PLAYER
            wand.identified = True
            self.player.known_item_ids.add(wand.id)
            self._seeker_event('wand_zapped', wand=wand.id)
            _qs_wand = getattr(self, 'quirk_system', None)
            if _qs_wand:
                _qs_wand.on_wand_zapped(wand.id, was_identified=_was_identified)

            # v2.11.0: charge consumed REGARDLESS of success. Fail = wasted zap.
            wand.charges -= 1

            if not result.success:
                self.add_message(
                    "The wand fizzes and fails to fire -- the charge is wasted.",
                    'warning')
                if wand.charges <= 0:
                    self.add_message(
                        "The wand crumbles to dust -- it is spent.", 'warning')
                    self.player.remove_from_inventory(wand)
                self._advance_turn()
                return

            # Cursed misfire (3% on TOP of the fail-consumes-charge rule)
            import random as _rng_wand
            if getattr(wand, 'buc', 'uncursed') == 'cursed' and _rng_wand.random() < 0.03:
                self.add_message(
                    "The cursed wand misfires, and the charge is wasted.",
                    'warning')
                if wand.charges <= 0:
                    self.add_message(
                        "The wand crumbles to dust -- it is spent.", 'warning')
                    self.player.remove_from_inventory(wand)
                self._advance_turn()
                return

            self._wand_chain = 0
            # A wand fired at a foe is a strike: a ring's veil slips.
            self._ring_veil_slips()
            # Override auto-target with stored target
            self._wand_override_target = self._wand_target_monster
            self._mm_acting(self._apply_wand_effect, wand)
            self._wand_override_target = None
            if wand.charges <= 0:
                self.add_message("The wand crumbles to dust -- it is spent.", 'warning')
                self.player.remove_from_inventory(wand)
            else:
                self.add_message(f"({quantity(wand.charges, 'charge')} remain)", 'info')
            self._advance_turn()

        # v2.11.0: All wands use threshold=1 at the wand's authoritative tier.
        # Power is baked into wand.power per tier; no more chain-mode wands.
        self.quiz_engine.start_quiz(
            mode='threshold', subject='science',
            tier=getattr(wand, 'tier', wand.quiz_tier),
            callback=on_complete, threshold=1,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('science'),
            base_seconds=self.player.get_quiz_timer('science'),
        )

    def _confirm_power_target(self):
        """Confirm targeted power (e.g. Fire Breath)."""
        from combat import _line_of_sight
        cx, cy = self.target_cursor_x, self.target_cursor_y
        pid = getattr(self, '_pending_power', None)
        self._power_targeting = False
        self._pending_power = None
        if (pid or '').startswith('spell_') and (getattr(self, '_pending_spell', None) or {}).get('needs_tile'):
            self._confirm_tile_spell(cx, cy)      # a spell aimed at a tile (game_wards.py)
            return

        target = monster_at_tile(self.monsters, cx, cy)
        if not target or (cx, cy) not in self.visible:
            self.add_message("No valid target.", 'warning')
            self._refund_pending_spell()
            self.state = STATE_PLAYER
            return
        if not _line_of_sight(self.player.x, self.player.y, cx, cy, self.dungeon):
            self.add_message("No clear line of sight!", 'warning')
            self._refund_pending_spell()
            self.state = STATE_PLAYER
            return
        why = holds.aim_refused(self.player, target, self.monsters)
        if why:
            self.add_message(why, 'warning')
            self._refund_pending_spell()
            self.state = STATE_PLAYER
            return

        if pid and pid.startswith('spell_'):
            # A spell with a reach (spells.SPELL_REACH) lands only that far:
            # a touch on a foe beside you, a sign close by.
            _sp = getattr(self, '_pending_spell', None)
            if _sp and not self._spell_in_reach(_sp, target):
                self.add_message(self._out_of_reach_line(_sp), 'warning')
                self._refund_pending_spell()
                self.state = STATE_PLAYER
                return
        if not self._gate('cast' if str(pid or '').startswith('spell_') else 'power', target=target):
            self._refund_pending_spell()
            return
        if pid and pid.startswith('spell_'):
            # Targeted spell: start the quiz with this target
            spell = getattr(self, '_pending_spell', None)
            spell_id = getattr(self, '_pending_spell_id', None)
            self._pending_spell = None
            self._pending_spell_id = None
            self._pending_spell_paid = None
            self._pending_spell_free = False
            if spell:
                self._start_spell_quiz(spell, spell_id, target)
            return  # quiz handles state + advance_turn

        # (The Dreamspun Sketchbook's Manifest aimed here once, at a creature
        # in view. It draws from a menu now, a studied kind or one in view:
        # game_manifest.py.)
        if pid == 'stuffie_fire_breath':
            # Store cone target for quiz callback
            self._stuffie_cone_target = (cx, cy)
            self.add_message(
                "The Charmander Stuffie glows warm... focus your fire!", 'info')
            self.quiz_title = "FIRE BREATH  --  AI"
            self.state = STATE_QUIZ
            pl = self.player

            def _on_fire_breath(result):
                chain = result.score
                if chain == 0:
                    self.add_message(
                        "The Stuffie flickers and dims. The fire fizzles out.", 'warning')
                    self.state = STATE_PLAYER
                    self._advance_turn()
                    return
                from dice import roll as _fb_roll
                from combat import get_cone_tiles
                # Damage scales with chain: base 3d6, +1d6 per chain level
                dice = f'{2 + chain}d6'
                # A share of each target's own health (floor_curve.power_share).
                _share = floor_curve.power_share(_fb_roll(dice)) * self._int_share_factor()
                tcx, tcy = self._stuffie_cone_target
                px, py = pl.x, pl.y
                cone = get_cone_tiles(px, py, tcx, tcy, max_range=6)
                hits = 0
                kills = 0
                for m in list(self.monsters):
                    if m.alive and (m.x, m.y) in cone and self._in_hero_reach(m):
                        # Fire: a creature's fire resistance counts (it was
                        # taken as a plain blow, so a fire elemental burned).
                        m.take_damage(floor_curve.wound(_share, m.max_hp, m._is_named_foe()),
                                      'fire')
                        hits += 1
                        if not m.alive:
                            self._on_monster_killed(m)
                            kills += 1
                self.add_message(
                    "The Charmander Stuffie glows white-hot! "
                    f"You breathe a cone of fire! (chain {chain})", 'success')
                if hits:
                    self.add_message(
                        f"{quantity(hits, 'creature')} engulfed: the fire takes {round(100 * _share)}% "
                        f"of each one's health! ({kills} slain)", 'combat')
                else:
                    self.add_message("The flames find no target.", 'info')
                pl.power_cooldowns['stuffie_fire_breath'] = 500
                self.state = STATE_PLAYER
                self._advance_turn()

            self.quiz_engine.start_quiz(
                mode='escalator_chain',
                subject='ai',
                tier=1,
                callback=_on_fire_breath,
                max_chain=5,
                wisdom=pl.WIS,
                timer_modifier=pl.get_quiz_timer_modifier(),
                extra_seconds=pl.get_quiz_extra_seconds('ai'),
                base_seconds=pl.get_quiz_timer('ai'),
            )
            return  # quiz handles state + advance_turn

        self.state = STATE_PLAYER
        self._advance_turn()

    def _confirm_observe(self):
        """Describe whatever is at the cursor position. Free action."""
        from dungeon import (STAIRS_UP, STAIRS_DOWN, ALTAR, FOUNTAIN, GRAVE,
                             THRONE, WATER, LAVA, ICE)
        cx, cy = self.target_cursor_x, self.target_cursor_y

        # Check if the tile is visible
        if (cx, cy) not in self.visible:
            self.add_message("You can't see that location.", 'info')
            self.state = STATE_PLAYER
            self._observe_targeting = False
            return

        found = False

        # Monster at cursor: only one the hero can see. A mimic still in its
        # disguise looks like the thing it imitates; an invisible creature
        # looks like nothing at all, unless he has felt it there.
        _hidden = monster_at_tile(self.monsters, cx, cy)
        monster = self._seen_monster_at(cx, cy)
        if _hidden is not None and monster is None:
            _disg = unseen.disguise(_hidden)
            if _disg:
                if _disg.get('tile'):
                    # Posing as part of the map: the same line the real
                    # feature gets, or Look tells the two apart (MON-08).
                    _feat = {'stairs_down': "Stairs leading down.",
                             'stairs_up': "Stairs leading up."}.get(_disg['tile'])
                    self.add_message(_feat or f"You see {self._a_or_an(_disg.get('name') or 'chest')}.",
                                     'info')
                else:
                    self.add_message(f"You see {self._a_or_an(_disg.get('name') or 'chest')} on the ground.",
                                     'info')
                # The same sharp-eyed check a mimic chest gets (below).
                if random.random() < min(0.85, 0.15 + self.player.PER * 0.04):
                    self.add_message("Something seems off... you could swear it just moved.",
                                     'warning')
                found = True
            elif getattr(_hidden, '_felt_at', None) == (cx, cy) and unseen.unseen(_hidden, self.player):
                self.add_message("You see nothing there, but you felt something.", 'info')
                found = True
        if monster:
            hp_pct = monster.hp / max(1, monster.max_hp)
            condition = (
                "uninjured" if hp_pct >= 1.0 else
                "lightly wounded" if hp_pct >= 0.7 else
                "wounded" if hp_pct >= 0.4 else
                "badly wounded" if hp_pct >= 0.15 else
                "near death"
            )
            # An identified kind (studied, opened, or its family at tier 1
            # or more) is named with its family; an unknown one is not.
            _known = self._family_has_page(getattr(monster, 'kind', None))
            _fam = ''
            if _known:
                import family_lore
                _fid = family_lore.family_of(monster)
                _fam = f" {family_lore.short_name(_fid)}." if _fid else ''
            # "You see a Skeleton", "an Orc Scout", but "Arachne": the
            # article is the kind's, a named foe has none (round 3).
            self.add_message(
                f"You see {a_name(monster)} ({condition}).{_fam}", 'info'
            )
            # A creature with a line of its own (the Stray Kids: stray_kids.py).
            if getattr(monster, 'observe_line', ''):
                self.add_message(monster.observe_line, 'info')
            # Its state (asleep, unaware, searching, hunting) is plain to
            # see; how it hunts and how to beat it are known only once the
            # kind itself is known (family_lore.knowledge).
            import family_lore as _fl
            import senses as _senses
            _level = _fl.knowledge(self.player, getattr(monster, 'kind', None))
            if not getattr(monster, 'is_allied', False) and not getattr(
                    monster, '_npc_encounter_tag', None) and not getattr(
                    monster, '_flavor_encounter_tag', None):
                self.add_message(_senses.status_line(monster), 'info')
                if getattr(monster, 'sight_sign', ''):
                    self.add_message(_senses._fill(monster, monster.sight_sign), 'info')
                if _level >= _fl.KNOWN and _senses.senses_line(monster):
                    self.add_message(_senses.senses_line(monster), 'info')
                # What it can do, told as far as the hero knows it: the sign
                # alone, then what it does, then what to do (src/tells.py).
                import tells as _tells
                for _tl in _tells.lines(monster, _level):
                    self.add_message(_tl, 'warning')
                # What it is made of, once the kind is known (tells.lore_lines:
                # what hurts it, what it resists and shrugs off, its nature).
                if _level >= _fl.KNOWN:
                    for _ll in _tells.lore_lines(monster):
                        self.add_message(_ll, 'info')
                if getattr(monster, '_band', None):
                    import war_bands as _wb
                    _bd = _wb.data()['bands'].get(getattr(monster, '_band_id', ''), {})
                    _role = getattr(monster, '_band_role', '')
                    if _bd.get('name') and _role:
                        self.add_message(_wb.observe_line(_bd, _role, _level >= _fl.KNOWN, monster),
                                         'info')
            if (not _known and getattr(monster, 'family', None)
                    and not getattr(monster, 'is_allied', False)
                    and not getattr(monster, '_npc_encounter_tag', None)
                    and not getattr(monster, '_flavor_encounter_tag', None)):
                self.add_message("You don't know this creature yet. Study its corpse.", 'info')
            elif (_known and _level < _fl.KNOWN and getattr(monster, 'family', None)
                    and not getattr(monster, 'is_allied', False)
                    and not getattr(monster, '_npc_encounter_tag', None)
                    and not getattr(monster, '_flavor_encounter_tag', None)):
                self.add_message("You know its kind, but not how to beat it. Study its corpse.", 'info')
            found = True
        # A creature the hero can see AND has identified (studied, opened by
        # the Book of Thoth, or its family at tier 1 or more: ruling 1)
        # opens its Bestiary page; an unknown one keeps the plain look. An
        # invisible creature he cannot see, or a mimic still in disguise, is
        # never ``monster`` here (unseen.py), so its page is never opened.
        page_kind = None
        if (monster is not None and getattr(monster, 'kind', None) in self._bestiary_known_kinds()
                and self._family_has_page(monster.kind)):
            page_kind = monster.kind

        # Items at cursor
        from items import Container
        from mystery_system import MysteryAltar, MerchantNPC
        items_here = [i for i in self.ground_items if i.x == cx and i.y == cy]
        for item in items_here[:5]:
            dname = self._display_name(item)
            if isinstance(item, (MysteryAltar, MerchantNPC)):
                # A place, not a thing on the floor (as _notify_ground has it).
                self.add_message(f"You see {dname} here.", 'info')
            else:
                # "You see A Rough Amber Pelt on the ground." (bug bash 3.5.1 E)
                self.add_message(f"You see {self._a_or_an(dname)} on the ground.", 'info')
            # Mimic detection via Observe — PER check
            if isinstance(item, Container) and getattr(item, 'is_mimic', False):
                import random as _prng
                per_chance = min(0.85, 0.15 + self.player.PER * 0.04)
                if _prng.random() < per_chance:
                    _OBSERVE_HINTS = [
                        "Something seems off… is that a tooth?",
                        "It glistens with what looks like saliva.",
                        "You could swear it just moved.",
                        "The hinges look oddly organic.",
                        "You notice a faint, predatory smell.",
                    ]
                    self.add_message(_prng.choice(_OBSERVE_HINTS), 'warning')
            found = True
        if len(items_here) > 5:
            self.add_message(f"...and {len(items_here) - 5} more items.", 'info')

        # Player's own tile
        if cx == self.player.x and cy == self.player.y and not found:
            if not items_here:
                self.add_message("You see yourself standing here.", 'info')
            found = True

        # A fixture (src/decor.py): what it is, in a line.
        import decor as _decor
        _fx_line = _decor.look_line(self.dungeon, cx, cy)
        if _fx_line:
            self.add_message(_fx_line, 'info')
            found = True
        # A trap he has found, and one of a clan's signs: what it is and
        # does, and as far as he knows the family, whose it is (Clan Marks,
        # game_clan_marks.py).
        for _cl in self._clan_observe_lines(cx, cy):
            self.add_message(_cl, 'info')
            found = True

        # Tile features
        tile = self.dungeon.tiles[cy][cx]
        _TILE_DESC = {
            STAIRS_UP:   "Stairs leading up.",
            STAIRS_DOWN: "Stairs leading down.",
            ALTAR:       "A sacred altar.",
            FOUNTAIN:    "A shimmering fountain.",
            GRAVE:       "A weathered gravestone.",
            THRONE:      "An ancient throne.",
            WATER:       "A pool of water.",
            LAVA:        "A pool of molten lava.",
            ICE:         "An icy floor.",
        }
        desc = _TILE_DESC.get(tile)
        if desc:
            self.add_message(desc, 'info')
            found = True

        if not found:
            self.add_message("You see nothing of interest.", 'info')

        # Return to player state — no turn cost
        self.state = STATE_PLAYER
        self._observe_targeting = False
        if page_kind is not None:
            self._open_bestiary_page(page_kind)    # Esc returns to play

    def _confirm_ranged_target(self):
        """Confirm a ranged shot at the cursor position.

        Per user 2026-05-30: the projectile flies along a Bresenham path from
        the player to the cursor. WHAT it hits depends on what's in the way —
        not on what the player can see.

          * First obstacle is a monster -> fire on that monster (full quiz).
          * First obstacle is a wall -> ammo is consumed, shot is wasted.
          * Path clear AND no monster at cursor -> ammo is consumed, shot
            vanishes into the darkness (the player aimed at empty space).
          * Path clear AND monster AT cursor -> fire on that monster.

        Result: a ranger with high PER (sight) can shoot down corridors with
        confidence; a ranger guessing into the dark spends ammo on hope.
        """
        self.state = STATE_PLAYER
        px, py = self.player.x, self.player.y
        cx, cy = self.target_cursor_x, self.target_cursor_y

        # Bail if cursor is on the player tile (degenerate aim)
        if (cx, cy) == (px, py):
            self.add_message("You cannot fire at yourself.", 'warning')
            return

        # Bail if no ranged weapon equipped
        weapon = self.player.ranged_weapon
        if not weapon or not weapon.requires_ammo:
            self.add_message("You have no ranged weapon equipped.", 'warning')
            return

        # Range check (matches _open_targeting / can_ranged_attack)
        reach = weapon.reach + max(0, self.player.PER - 10) // 3
        if max(abs(cx - px), abs(cy - py)) > reach:
            self.add_message("That tile is out of range.", 'warning')
            return

        # Trace projectile path. _find_first_monster_in_path returns the first
        # alive monster hit, or None if the path is blocked by wall or clear.
        # We need to distinguish wall-blocked vs clear-path, so do a parallel
        # trace here.
        first_monster, blocked_by_wall = self._trace_projectile_obstacle(px, py, cx, cy)

        if not self._gate('shoot', target=first_monster):
            return
        if first_monster is not None:
            # Real shot — let _fire_ranged handle ammo + quiz
            self._fire_ranged(first_monster)
            return

        # Either wall-blocked or clear-no-target: consume ammo, message, advance turn.
        self._consume_ranged_ammo_for_miss(blocked_by_wall, cx, cy)

    def _trace_projectile_obstacle(self, x0, y0, x1, y1):
        """Bresenham trace from (x0,y0) to (x1,y1). Returns
        (monster_or_None, blocked_by_wall_bool). blocked_by_wall is True only
        if the path hit a wall BEFORE reaching the target tile."""
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x1 > x0 else -1
        sy = 1 if y1 > y0 else -1
        err = dx - dy
        cx, cy = x0, y0
        while True:
            if cx == x1 and cy == y1:
                break
            e2 = 2 * err
            step_x = e2 > -dy
            step_y = e2 < dx
            if step_x and step_y:
                if (not self.dungeon.is_walkable(cx + sx, cy)
                        and not self.dungeon.is_walkable(cx, cy + sy)):
                    return None, True  # corner blocked
            if step_x:
                err -= dy
                cx += sx
            if step_y:
                err += dx
                cy += sy
            if (cx, cy) != (x1, y1):
                for m in self.monsters:
                    if m.alive and is_at_tile(m, cx, cy):
                        return m, False
                if not self.dungeon.is_walkable(cx, cy):
                    return None, True
        # Reached target tile cleanly — check for monster on the target tile
        for m in self.monsters:
            if m.alive and is_at_tile(m, x1, y1):
                return m, False
        # Target tile itself unwalkable counts as wall hit
        if not self.dungeon.is_walkable(x1, y1):
            return None, True
        return None, False

    def _consume_ranged_ammo_for_miss(self, blocked_by_wall: bool, cx: int, cy: int):
        """Ammo cost + message for a ranged shot that didn't hit a monster.
        Either struck a wall or flew into empty space. Advances the turn."""
        weapon = self.player.ranged_weapon
        # Decrement ammo (skip for infinite-ammo weapons like Sling of David)
        if not getattr(weapon, 'infinite_ammo', False):
            ammo_type = weapon.requires_ammo
            ammo_item = min((i for i in self.player.inventory if getattr(i, 'ammo_type', None) == ammo_type),
                key=lambda i: (float(getattr(i, 'damage_bonus', 0) or 0), getattr(i, 'name', '')), default=None)
            if ammo_item is not None:
                if getattr(ammo_item, 'count', 1) > 1:
                    ammo_item.count -= 1
                else:
                    self.player.inventory.remove(ammo_item)
        if blocked_by_wall:
            self.add_message(
                f"Your {weapon.requires_ammo} strikes a wall and clatters to the floor.",
                'warning')
        else:
            self.add_message(
                f"Your {weapon.requires_ammo} flies into the darkness — no target.",
                'warning')
        self._advance_turn()

    def _confirm_melee_target(self):
        """Confirm a melee strike at the cursor position."""
        cx, cy = self.target_cursor_x, self.target_cursor_y
        self.state = STATE_PLAYER

        # 1. Monster at cursor -- melee combat
        target = monster_at_tile(self.monsters, cx, cy)
        if target:
            # C05: a reach weapon cannot strike through a wall or door.
            if not self._reach_line_clear(cx, cy):
                self.add_message("Something is in the way -- you cannot reach that far.",
                                 'warning')
                return
            self._start_combat(target)
            return
        if holds.swallowed(self.player):     # nor a chest, an altar or the floor, from in there
            self.add_message(holds.inside_line(self.player, self.monsters), 'warning')
            return

        if not self._gate('strike'):
            return
        # 2. Mystery altar at cursor
        from mystery_system import MysteryAltar
        altar = next(
            (item for item in self.ground_items
             if isinstance(item, MysteryAltar) and not item.activated
             and item.x == cx and item.y == cy),
            None
        )
        if altar is not None:
            self._start_mystery(altar)
            return

        # 3. Container at cursor -- mimic check / bash
        from items import Container
        from container_system import _spawn_mimic
        container = next(
            (item for item in self.ground_items
             if isinstance(item, Container) and not item.opened
             and item.x == cx and item.y == cy),
            None
        )
        if container is not None:
            if container.is_mimic:
                # Bash hits the mimic — player gets a free 10% HP strike
                mimic = _spawn_mimic(container, self.monsters, self.dungeon_level,
                                     dungeon=self.dungeon, avoid=(self.player.x, self.player.y))
                self.ground_items.remove(container)
                mname = mimic.name if mimic else 'mimic'
                bash_dmg = max(1, int(mimic.max_hp * 0.10))
                mimic.hp -= bash_dmg
                self.add_message(
                    f"You bash the {container.name} -- it shrieks! It's {self._a_or_an(mname)}!", 'danger'
                )
                self.add_message(
                    f"Your blow connects before it can react! ({bash_dmg} damage)", 'success'
                )
                _snd.play('monster_hit')
            else:
                # Bashing a real chest damages fragile contents
                self.add_message(
                    f"You bash the {container.name}. You hear something shatter inside.", 'warning'
                )
                container.bash_damaged = True
            self._advance_turn()
            return

        # 4. Dig pit -- shovel equipped, targeting walkable floor with no pit
        weapon = self.player.weapon
        if weapon and getattr(weapon, 'can_dig', False):
            tile = self.dungeon.tiles[cy][cx]
            from dungeon import FLOOR
            _pits = getattr(self.dungeon, 'pits', set())
            if tile == FLOOR and (cx, cy) not in _pits:
                self._dig_pit(cx, cy)
                return
            elif (cx, cy) in _pits:
                self.add_message("There's already a pit there.", 'info')
                return

        # 5. Empty tile -- swing at air (costs a turn; may reveal invisible monsters)
        self.add_message("You swing at the empty space!", 'info')
        self._advance_turn()

    # ------------------------------------------------------------------
    # Pit mechanics
    # ------------------------------------------------------------------

    def _dig_pit(self, x: int, y: int):
        """Dig a pit at (x, y). Costs 30 SP and 3 turns."""
        sp_cost = 30
        if self.player.sp < sp_cost:
            self.add_message("You're too exhausted to dig! (need 30 SP)", 'warning')
            return
        self.player.sp -= sp_cost
        if not hasattr(self.dungeon, 'pits'):
            self.dungeon.pits = set()
        self.dungeon.pits.add((x, y))
        self.add_message(
            "You dig a pit in the floor, deep enough to crouch in.", 'success')
        _snd.play('trap')
        if not getattr(self, '_chronicle_first_pit', False):
            self._chronicle_first_pit = True
            self._chron('milestone', "Dug a pit in the floor, for whatever walks over it.",
                        once='first_pit')
        # Costs 3 turns (advancing turn 3 times — monsters get 3 actions)
        for _ in range(3):
            self._advance_turn()
            if self.state == STATE_DEAD:
                return

    def _player_fall_in_pit(self, x: int, y: int):
        """Player walks onto a pit and falls in. Applies in_pit effect."""
        if self.player.has_effect('levitating'):
            self.add_message("You float over a pit.", 'info')
            return
        if self.player.has_effect('in_pit'):
            return  # already in a pit
        from dice import roll as _dice_roll
        dmg = floor_curve.hazard(_dice_roll('1d4'), self.player.max_hp)
        actual = self.player.take_damage(dmg, 'physical')
        # -1 = until the player climbs out (the move handler clears it). A
        # duration of 1 expired on the same turn's status tick, before any
        # monster acted, so the pit never protected or helped anyone.
        self.player.add_effect('in_pit', -1)
        self.add_message(f"You drop into the pit and crouch below the rim. ({actual} damage)", 'danger')
        if (x, y) == getattr(self.dungeon, 'old_pit', None) \
                and not getattr(self.dungeon, '_old_pit_seen', False):
            self.dungeon._old_pit_seen = True
            self.add_message(
                "This hole is old, its rim scorched black, and the stone beside it is scored as though by the point of a sword.", 'info')

    # ------------------------------------------------------------------
    # Ranged attack resolution
    # ------------------------------------------------------------------

    def _spend_attack_reroll(self):
        """Spend the quiz reroll an attack just used (melee and ranged alike).

        Tablet of Destinies: mark the reroll used this floor. Chain-equip
        passive one_thousand_and_one consumes its per-floor charge instead.
        """
        if not getattr(self.quiz_engine, 'reroll_was_used', False):
            return
        if self._has_tablet_of_destinies() and not getattr(self, '_quiz_reroll_used', False):
            self._quiz_reroll_used = True
            self.add_message("The Tablet of Destinies cracks — fate rewritten!", 'info')
        else:
            try:
                from chain_passives import consume_passive_charge
                if consume_passive_charge(self.player, 'one_thousand_and_one'):
                    self.add_message(
                        "Scheherazade whispers another tale -- one more chance.",
                        'info')
            except ImportError:
                pass

    def _fire_ranged(self, monster):
        """Consume one ammo and launch the math chain quiz for a ranged shot."""
        why = holds.aim_refused(self.player, monster, self.monsters)
        if why:                              # swallowed: nothing spent, no turn
            self.add_message(why, 'warning')
            return
        self._make_noise('shot')
        habits.hero_shot(self, monster)      # They Learn Your Tricks (src/habits.py)
        # Health as the shot is loosed, for the traits that count kills made
        # while badly hurt. Only a melee attack recorded it, so an archer's
        # kills were judged on their health at their last sword swing.
        self._combat_hp_pct_before = self.player.hp / max(1, self.player.max_hp)
        weapon = self.player.ranged_weapon
        ammo_type = weapon.requires_ammo
        ammo_item = None

        # Chain combat v2: crossbow reload turn. After firing, the player is
        # locked out for one turn while cranking the string back. Bow / sling
        # have no reload cost.
        if getattr(weapon, 'weapon_class', '') == 'crossbow':
            if self.player.status_effects.get('reloading', 0) > 0:
                self.add_message(
                    "Still cranking the crossbow string -- one more turn to reload.",
                    'warning'
                )
                return

        # Consume one ammo item (skip for infinite ammo weapons)
        if not getattr(weapon, 'infinite_ammo', False):
            ammo_item = min((i for i in self.player.inventory if getattr(i, 'ammo_type', None) == ammo_type),
                key=lambda i: (float(getattr(i, 'damage_bonus', 0) or 0), getattr(i, 'name', '')), default=None)
            if not ammo_item:
                self.add_message(f"Out of {ammo_type}s!", 'warning')
                return

            # Decrement stack or remove
            if getattr(ammo_item, 'count', 1) > 1:
                ammo_item.count -= 1
            else:
                self.player.inventory.remove(ammo_item)

        self.state = STATE_QUIZ
        self.combat_target = monster
        # Short fixed title: the combat strip already names the target and
        # the weapon, so repeating them here only overflowed the header.
        self.quiz_title = "RANGED ATTACK  --  MATH"
        self._combat_is_ranged = True
        self._combat_ammo = ammo_item      # for the Strike Now preview

        def on_complete(damage: int, killed: bool, chain: int, stunned: bool = False,
                        knocked: bool = False, crit: bool = False, **kwargs):
            self.state = STATE_PLAYER
            self.combat_target = None
            # A lurker the shot sprang is told before the shot that names it
            # (never one the shot killed: _say_springs).
            self._say_springs()
            self._fire_strike_finisher(monster, chain, damage, killed)
            # C01: a shot spends the Tablet / Scheherazade reroll exactly as
            # a melee swing does (it never did, so archers rerolled every shot).
            self._spend_attack_reroll()
            if chain == 0:
                self.add_message(
                    f"Your shot flies wide -- you miss {the_name(monster, lower=True)}!", 'warning'
                )
                self._after_strike_line(monster, damage)
            else:
                # A shot's stun and knockback are told and done as a blow's
                # are: the Sling of David's knockback was resolved, then
                # dropped here, so a shot never pushed anything back.
                _riders = f" {the_name(monster)} is stunned!" if stunned and not killed else ''
                _riders += self._knock_back(monster, knocked, killed)
                self.add_message(
                    f"Chain x{chain}! Your {weapon.requires_ammo} strikes {the_name(monster, lower=True)} "
                    f"for {damage} damage!{_riders}",
                    'success'
                )
                self._after_strike_line(monster, damage)
                if killed:
                    self._on_monster_killed(
                        monster,
                        chain_score=chain,
                        ranged=True,
                        hp_pct_before=getattr(self, '_combat_hp_pct_before', 1.0),
                    )
            # Chain combat v2: after firing the crossbow, spin up the reload
            # cooldown. Value 2 → ticks to 1 at end-of-turn (blocks next fire),
            # then to 0 the turn after (fire again). Chain-15 crossbow special
            # sets `_crossbow_skip_reloads` to 3, letting the next 3 shots
            # skip the reload lockout ("Skip next 3 reloads" per the design).
            if getattr(weapon, 'weapon_class', '') == 'crossbow':
                skip = int(getattr(self.player, '_crossbow_skip_reloads', 0) or 0)
                if skip > 0:
                    self.player._crossbow_skip_reloads = skip - 1
                else:
                    self.player.status_effects['reloading'] = 2
            self._process_collateral_kills(monster, _alive_before, chain)
            self._advance_turn()

        # Tablet of Destinies: allow quiz reroll if not used this floor.
        # Chain-equip passive one_thousand_and_one (Ring of Scheherazade T5) also grants reroll.
        try:
            from chain_passives import is_charge_available
            _scheh_reroll = is_charge_available(self.player, 'one_thousand_and_one')
        except ImportError:
            _scheh_reroll = False
        self.quiz_engine._reroll_flag = (
            (self._has_tablet_of_destinies() and not getattr(self, '_quiz_reroll_used', False))
            or _scheh_reroll
        )
        # Engine wave 3: side-channel refs for combat-side mechanics. Ranged
        # path mirrors the melee path so flags like Kusanagi surrounded and
        # Oathkeeper adjacent-pet work on bow shots too.
        self.player._combat_monsters_ref = holds.strikable(self.player, self.monsters)
        self.player._combat_pets_ref = self.pets
        self.player._combat_game_ref = self
        _alive_before = {id(m) for m in self.monsters if m.alive}
        # ranged=True explicitly: slings pass ammo=None (infinite ammo), and
        # player_attack used to infer "ranged" from ammo alone, so a sling
        # shot was resolved with the MELEE weapon's stats.
        self._ring_veil_slips()
        player_attack(self.player, monster, self.quiz_engine, on_complete,
                      ammo=ammo_item, ranged=True)

    def _knock_back(self, monster, knocked: bool, killed: bool) -> str:
        """A blow or a shot that knocks back (the weapon's `knockback`,
        combat's ``knocked``) pushes a living target a tile away from the
        hero, if there is room. Returns the line's ending, or ''."""
        if not knocked or killed or not getattr(monster, 'alive', False):
            return ''
        from combat import apply_knockback
        _was = (monster.x, monster.y)
        apply_knockback(self.player, monster, self.dungeon, self.monsters,
                        occupied=self._occupants())
        if (monster.x, monster.y) != _was:
            return f" {the_name(monster)} is knocked back!"
        return ''

    def _refund_pending_spell(self) -> bool:
        """Give back what a targeted spell that was never cast had cost.

        _invoke_spell deducts MP before entering STATE_TARGET. ESC refunds it
        (game_input), as do an invalid target and quitting while aiming.
        Exactly what was paid comes back: a free cast (robe charge) paid no
        MP, so it gets the floor's free charge back instead of MP it never
        spent. Returns True if a pending spell was cancelled.
        """
        spell = getattr(self, '_pending_spell', None)
        if spell is None:
            return False
        paid = getattr(self, '_pending_spell_paid', None)
        if paid is None:
            try:
                paid = int(spell.get('mp_cost', 0))
            except (AttributeError, TypeError, ValueError):
                paid = 0
        if paid > 0:
            self.player.mp = min(self.player.max_mp, self.player.mp + paid)
        if getattr(self, '_pending_spell_free', False):
            from chain_passives import refund_passive_charge
            refund_passive_charge(self.player, 'free_cast_once_per_floor')
        self._pending_spell = None
        self._pending_spell_id = None
        self._pending_spell_paid = None
        self._pending_spell_free = False
        return True

    def _process_collateral_kills(self, primary, alive_before: set,
                                  chain: int = 0) -> None:
        """Run kill handling for monsters OTHER than the target that died
        during a player attack: chain-special AoE (glaive, axes, spear,
        halberd, ...) and unique splashes (Mjolnir, Zulfiqar, Gandiva).

        Those call take_damage() on bystanders deep inside combat.py and
        nothing reported the deaths, so they gave no message, loot, corpse,
        kill count, seal or boss story. ``alive_before`` is the set of
        id()s alive when the quiz started, which keeps long-dead monsters
        (they are never removed from self.monsters) out of the sweep.
        """
        for m in list(self.monsters):
            if (m is not primary and not m.alive and id(m) in alive_before
                    and not getattr(m, '_kill_handled', False)):
                self._on_monster_killed(m, chain_score=chain)

    def _fire_strike_finisher(self, monster, chain: int, damage: int,
                              killed: bool) -> None:
        """Kick off the end-of-attack flourish (effects/strike_finisher.py).
        Purely visual and non-blocking; never allowed to break combat."""
        # The attack's chain (melee, ranged or bare hands alike): the
        # Seeker's chain ladder counts the long ones (data/achievements.json).
        self._seeker_event('attack_chain', chain=int(chain or 0))
        rt = getattr(self, 'effects_runtime', None)
        if rt is None:
            return
        try:
            rank_name, rank_color = self._chain_rank(chain)
        except Exception:
            rank_name, rank_color = '', (230, 230, 230)
        rt.fire('strike_finisher', {
            'chain': chain,
            'damage': damage,
            'killed': killed,
            'rank_name': rank_name,
            'rank_color': rank_color,
            'target_name': getattr(monster, 'name', ''),
        })

    # ------------------------------------------------------------------
    # Melee combat
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Senses: what the monsters hear (src/senses.py)
    # ------------------------------------------------------------------

    def _make_noise(self, kind: str, x: int = None, y: int = None) -> None:
        """The hero made a noise of ``kind`` (data/senses.json noise) at
        (x, y), his own tile by default. A loud one is remembered with how far
        it carries, so a monster that wanders onto the floor within earshot
        can follow the sound of a fight (main._maybe_wander_spawn)."""
        import senses as _senses
        if x is None or y is None:
            x, y = self.player.x, self.player.y
        _senses.emit(self.dungeon, x, y, kind)
        if kind != 'step' and self.dungeon is not None:
            self.dungeon._last_loud = (int(x), int(y), int(self.turn_count),
                                       int(_senses.noise_radius(kind)))

    def _senses_guilty(self) -> bool:
        """The Furies find the guilty: a hero whose karma has gone below
        nothing carries a wrong they can smell out (data/senses.json guilt)."""
        try:
            return int(getattr(self, 'karma', 0) or 0) < 0
        except (TypeError, ValueError):
            return False

    def _senses_begin_turn(self) -> None:
        """Footsteps, then every noise of this turn reaches the monsters that
        can hear it; a sleeper may wake."""
        import senses as _senses
        pos = (self.player.x, self.player.y)
        moved = (self.__dict__.get('_senses_last_floor') == self.dungeon_level
                 and tuple(self.__dict__.get('_senses_last_pos') or pos) != pos)
        self._senses_last_pos = pos
        self._senses_last_floor = self.dungeon_level
        if moved:
            r = _senses.step_radius(self.player)
            if r:
                _senses.emit(self.dungeon, pos[0], pos[1], 'step', r)
        # A rest (the wait key) this turn: a stalker darts in on it
        # (Monster._stalker_turn, Old Nickel).
        _senses.begin_turn(moved=moved, guilty=self._senses_guilty(),
                           floor=self.dungeon_level,
                           rested=_senses.rested_on(self.player, self.turn_count))
        # The Tactical Mind's turn, and the pets it may look at (AI-2).
        tactical_mind.begin_turn(self)
        woken = _senses.resolve_noises(self.dungeon, self.monsters, self.player)
        seen = [m for m in woken if self._sees_monster(m)]
        if len(seen) == 1:
            from monster import the_name
            self.add_message(f"{the_name(seen[0])} wakes up!", 'warning')
        elif seen:
            self.add_message("Things around you are waking up!", 'warning')

    # ------------------------------------------------------------------
    # War-bands and tells (src/war_bands.py, src/tells.py)
    # ------------------------------------------------------------------

    def _band_member_died(self, monster) -> None:
        import war_bands
        if not getattr(monster, '_band', None) or getattr(monster, '_band_answered', False):
            return
        monster._band_answered = True
        # A rout band's followers each test their nerve (src/war_bands.py
        # leader_falls); the biggest guard may take up the lead.
        out = war_bands.on_death(self.monsters, monster, self.player)
        members = war_bands.members_of(self.monsters, monster._band)
        if out.get('line') and any(self._sees_monster(m) for m in members + [monster]):
            self.add_message(out['line'], 'warning' if out.get('successor') is not None else 'success')
        for m in out.get('fall') or ():
            if m.alive:
                m.hp = 0
                m.alive = False
                m._band_answered = True
                self._on_monster_killed(m)

    def _band_great_blow(self, monster, chain: int, damage=None) -> None:
        import war_bands
        line = war_bands.on_great_blow(self.monsters, monster, chain, damage, self.dungeon)
        if line:
            self.add_message(line, 'success')

    def _announce_band(self) -> None:
        """A floor's war-band, on arrival: heard, or named in full when the
        hero knows the leader's family."""
        import war_bands
        band = getattr(self.dungeon, 'band', None)
        if not isinstance(band, dict) or band.get('said'):
            return
        band['said'] = True
        leader = war_bands.leader_of(self.monsters, band.get('uid', ''))
        if leader is None or not leader.alive:
            return
        # Wax in his ears (counters.py): the band's horn or its drums go
        # unheard (the earplugs' price).
        import counters as _counters
        if _counters.deafened(self.player):
            return
        # The band named, with its make-up, only for a hero who knows the
        # leader's kind itself, or its family's Lore (family_lore.knowledge).
        import family_lore
        knows = family_lore.knowledge(self.player, band.get('leader_kind')) >= family_lore.KNOWN
        line = war_bands.arrival_line(band, knows)
        if line:
            self.add_message(line, 'warning')

    def _qa_alive_sampler(self) -> None:
        """Titivillus QA build only (Shift+A): what Dungeon Alive put on this
        floor, listed, with the whole map shown; pressed again on a floor
        with no war-band, it sets one down (src/war_bands.py) and names it."""
        if not getattr(self.player, 'qa_tools', False):
            return
        import collections
        import decor
        import hazards
        import war_bands
        d = self.dungeon
        if getattr(self, '_qa_alive_floor', None) == self.dungeon_level and not getattr(d, 'band', None):
            old = war_bands.data()['chance']
            war_bands.data()['chance'] = 1.0
            try:
                got = war_bands.place_band(d, self.monsters, self.dungeon_level)
            finally:
                war_bands.data()['chance'] = old
            self.add_message(f"[QA] A war-band of {len(got)} set down." if got
                             else "[QA] No band fits this floor.", 'info')
            return
        self._qa_alive_floor = self.dungeon_level
        for y in range(d.height):
            for x in range(d.width):
                d.explored.add((x, y))
        dom = decor.domain_for(self.dungeon_level) or {}
        fx = collections.Counter((d.__dict__.get('fixtures') or {}).values())
        hz = {k: v for k, v in fx.items() if hazards.hazard_def(k)}
        lore = [decor.fixture_at(d, *p) for p in (d.__dict__.get('lore_fixtures') or {})]
        band = getattr(d, 'band', None) or {}
        self.add_message(f"[QA] {dom.get('name', 'no domain')} (theme {d.theme}); "
                         f"clan {getattr(d, 'clan', None)}; band {band.get('id')}.", 'info')
        self.add_message(f"[QA] {sum(fx.values())} fixtures; hazards {dict(hz)}; "
                         f"lore {lore}.", 'info')

    def _maybe_tell(self, m) -> None:
        """The first time in a run the hero sees a kind, ONE line of its
        worst tell, as far as he knows the kind (family_lore.knowledge,
        tells.log_line): the sign of one he does not know; the cue (the
        creature named and what it can do, in a few words) once he knows
        its family or the kind. A cue, not a soliloquy (Brandon 2026-11-22):
        the tell in full and what to do are Observe's (O). Once he knows the
        kind itself, what it is made of (tells.lore_lines: its weaknesses,
        what it resists and shrugs off, what its nature refuses and falls to
        easily), tell or no tell. Said again the first time he sees it after
        he has come to know it better, but never the same line twice."""
        import family_lore
        import tells
        # (A friend, an encounter's person, and the Stray Kids' band, who are
        # performers: the stage's 'tell' says what the dance-off is.)
        if getattr(m, 'is_allied', False) or getattr(m, '_npc_encounter_tag', None) \
                or getattr(m, '_flavor_encounter_tag', None):
            return
        kind = getattr(m, 'kind', '')
        if not kind:
            return
        # One still hidden (an invisible one, a lurker that has not sprung, a
        # mimic in its disguise) is named "something" by the game: nothing is
        # told of it until it is seen for what it is (Brandon 2026-11-16:
        # "You know what something is made of. Huh?").
        from monster import the_name as _the_name
        if _the_name(m).lower().startswith('something') or (
                not getattr(m, '_aware', False)
                and getattr(m, 'ai_pattern', '') in ('ambush', 'mimic')):
            return
        state = self.__dict__.setdefault('_dungeon_alive', {'domains_seen': []})
        told = state.setdefault('told_level', {})
        # A save from before the two versions kept only the kinds told.
        was = told.get(kind, family_lore.UNKNOWN if kind in (state.get('told') or ()) else -1)
        level = family_lore.knowledge(self.player, kind)
        if level <= was:
            return
        told[kind] = level
        # What the eye sees of it (a monster's `sight_sign`: Old Nickel's
        # leaf cloak), said the first time whatever the hero knows of it.
        if was < family_lore.UNKNOWN and getattr(m, 'sight_sign', ''):
            import senses as _senses
            self.add_message(_senses._fill(m, m.sight_sign), 'warning')
        keys = tells.abilities(m)
        if keys:
            text = tells.log_line(m, keys[0], level)
            # The cue is one line at KIN and at KNOWN: a hero who comes to
            # know the kind better is told only what it is made of.
            if was < family_lore.UNKNOWN or text != tells.log_line(m, keys[0], was):
                self.add_message(text, 'warning')
        if level >= family_lore.KNOWN:
            # One line, naming the creature itself (tells.lore_line): no lead
            # line before it and no line per kind of damage.
            for line in tells.lore_lines(m):
                self.add_message(line, 'info')

    def _scorch_line(self, x0: int, y0: int, x1: int, y1: int) -> None:
        """Scorch marks along a dragon's breath (decor fixtures, floor layer)."""
        import decor as _decor
        from dungeon import FLOOR
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x1 > x0 else -1
        sy = 1 if y1 > y0 else -1
        err = dx - dy
        cx, cy = x0, y0
        while (cx, cy) != (x1, y1):
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                cx += sx
            if e2 < dx:
                err += dx
                cy += sy
            if (self.dungeon.in_bounds(cx, cy) and self.dungeon.tiles[cy][cx] == FLOOR
                    and _decor.fixture_at(self.dungeon, cx, cy) is None):
                _decor.place(self.dungeon, (cx, cy), 'scorch_mark')

    def _scavenge_prep(self, m) -> None:
        """An idle scavenger (ghouls, vermin, oozes: data/senses.json
        'scavengers') smells a corpse in reach and goes to eat it, so a
        harvest is a race (C3)."""
        import senses as _senses
        if (not m.alive or getattr(m, 'is_allied', False) or m.__dict__.get('_tracking')
                or m.__dict__.get('_goal') is not None or m.has_effect('sleeping')
                or not _senses.is_scavenger(m)):
            if m.__dict__.get('_tracking'):
                m._scavenge = None          # a hunt comes before a meal
            return
        from items import Corpse
        corpses = [i for i in self.ground_items if isinstance(i, Corpse)]
        if not corpses:
            m._scavenge = None
            return
        m._scavenge = _senses.scavenge_target(m, corpses)

    def _scavenge_after(self, m) -> None:
        feast = m.__dict__.get('_scavenge')
        if not feast or not m.alive or (m.x, m.y) != tuple(feast):
            return
        import senses as _senses
        from items import Corpse
        s = _senses.data().get('scavengers') or {}
        body = next((i for i in self.ground_items
                     if isinstance(i, Corpse) and (i.x, i.y) == (m.x, m.y)), None)
        if body is None:
            m._scavenge = None
            return
        m._eaten = int(m.__dict__.get('_eaten', 0) or 0) + 1
        seen = self._sees_monster(m)
        if m._eaten == 1 and seen:
            self.add_message(f"{the_name(m)} is feeding on the {self._display_name(body)}.", 'warning')
        if m._eaten >= int(s.get('eat_turns', 3)):
            self.ground_items.remove(body)
            m._eaten = 0
            m._scavenge = None
            heal = max(1, int(m.max_hp * float(s.get('heal_share', 0.25))))
            if m.can_heal():
                m.hp = min(m.max_hp, m.hp + heal)
            if seen:
                self.add_message(f"{the_name(m)} has eaten the whole corpse.", 'warning')

    def _tick_wall_cracks(self) -> None:
        cracks = self.dungeon.__dict__.get('wall_cracks')
        if not cracks:
            return
        for pos in list(cracks):
            cracks[pos] -= 1
            if cracks[pos] <= 0:
                del cracks[pos]

    def _pack_turn_after(self, m) -> None:
        """What a pack hunter's turn left for the hero to see or hear
        (src/packs.py): the pack's line (one he can see said as it is; a
        hound's bay heard when it is out of sight), and a kobold's snare or
        caltrops shown when he saw it laid."""
        line = m.__dict__.pop('_pack_line', None)
        laid = m.__dict__.pop('_laid_at', None)
        seen = self._sees_monster(m)
        if line:
            text = line[0] if seen else (line[1] if len(line) > 1 else '')
            if text:
                self.add_message(text, 'warning')
        if laid is not None:
            trap = self.dungeon.traps.get(tuple(laid))
            if trap is not None and (seen or tuple(laid) in self.visible):
                trap['revealed'] = True

    def _say_sense_lines(self, m) -> None:
        """A lore sense said once a floor (it has your scent; it felt your
        steps), and the line when one the hero can see gives up the search.
        The sense line never names a creature he cannot see, and explains the
        sense only for a kind he knows (data/senses.json 'lines')."""
        import family_lore
        import senses as _senses
        m.__dict__.pop('_sense_message', '')          # a save from before the versions
        how = m.__dict__.pop('_sense_how', '')
        if how:
            if not self._sees_monster(m):
                version = 'unseen'
            elif family_lore.knowledge(self.player, getattr(m, 'kind', '')) >= family_lore.KNOWN:
                version = 'known'
            else:
                version = 'seen'
            text = _senses.sense_line(how, version)
            if text and version == 'unseen':
                # Two unseen kinds that find him the same way on one turn
                # said "Somewhere close, something sniffs the air, and
                # stops." twice in a row (bug bash 3.5.1 E): it names
                # nothing, so once a turn is all it can say.
                turn = getattr(self, 'turn_count', 0)
                said = self.__dict__.get('_unseen_sense_said')
                if not said or said[0] != turn:
                    said = self._unseen_sense_said = (turn, set())
                if text in said[1]:
                    text = ''
                said[1].add(text)
            if text:
                self.add_message(_senses._fill(m, text), 'warning')
        lost = m.__dict__.pop('_lost_line', '')
        if lost and self._sees_monster(m):
            self.add_message(_senses._fill(m, lost), 'info')

    def _start_combat(self, monster):
        why = holds.aim_refused(self.player, monster, self.monsters)
        if why:                              # swallowed: nothing spent, no turn
            self.add_message(why, 'warning')
            return
        if not self._gate('strike', target=monster):
            return
        # Whom this blow can reach, as it is begun: only the gut, for a
        # swallowed hero, even if the blow then cuts him out of it.
        _within = holds.strikable(self.player, self.monsters)
        if self.player.has_effect('feared') and not self._fear_cornered(monster):
            # (Nor does a sweep's edge find what he dares not strike.)
            import effect_rules
            _within = [m for m in _within
                       if m is monster or not effect_rules.spares(self.player, m, melee=True)]
        # A blow struck carries a long way (src/senses.py).
        self._make_noise('melee')
        habits.hero_melee(self, monster)     # They Learn Your Tricks (src/habits.py)
        self.state = STATE_QUIZ
        self.combat_target = monster
        # Short fixed title: the combat strip already names the target and
        # the weapon, so repeating them here only overflowed the header.
        self.quiz_title = "MELEE ATTACK  --  MATH"
        self._combat_is_ranged = False
        self._combat_ammo = None
        if monster.kind == 'abaddon_destroyer' and not getattr(self, '_chronicle_abaddon_start', False):
            self._chronicle_abaddon_start = True
            self._chron('boss', "Abaddon the Destroyer is here. Must fight him now.")
        qs = getattr(self, 'quirk_system', None)
        if qs:
            qs.on_combat_started()
        self._combat_hp_pct_before = self.player.hp / max(1, self.player.max_hp)

        # Joyeuse (engine wave 3): combat_start_aoe_confuse_chance. Each
        # melee combat start, chance to dazzle nearby enemies for 1 turn.
        # Lore: "Charlemagne's sword changed colour thirty times a day ...
        # It dazzles before it cuts." A flash has to be seen: only foes the
        # hero can see (not through walls, not the invisible), and only those
        # with a mind to confuse; it reached every one within 3 tiles, and
        # its line told of foes the hero could not see. Confused 2: monster
        # statuses tick down before monsters move (_advance_turn), so the 1
        # it had was gone before anyone acted (the mace's "stun for 1 turn"
        # is 2 for the same reason). Named as the player sees the sword: the
        # line used to give an unknown blade's true name.
        _w_dazzle = self.player.weapon
        _dz_ch = float(getattr(_w_dazzle, 'combat_start_aoe_confuse_chance', 0.0) or 0.0) if _w_dazzle else 0.0
        if _dz_ch > 0 and random.random() < _dz_ch:
            _px, _py = self.player.x, self.player.y
            _dazzled = 0
            for _m in _within:
                if (_m.alive and abs(_m.x - _px) <= 3 and abs(_m.y - _py) <= 3
                        and not (_m.x == _px and _m.y == _py)
                        and not _is_bystander(_m)
                        and self._sees_monster(_m)
                        and not _m.resists_control('confused')):
                    _m.add_effect('confused', 2)
                    _dazzled += 1
            if _dazzled:
                self.add_message(
                    f"Your {self._bare_name(_w_dazzle)} flashes — nearby foes reel in confusion!",
                    'success')

        # Floating eye: paralyzing gaze on melee attack (the eye's signature
        # mechanic). Honor sleep_resist and blindness like monster.attack does.
        if monster.kind == 'floating_eye':
            if not self.player.has_effect('sleep_resist') and \
                    not self.player.has_effect('blinded'):
                cur = self.player.status_effects.get('paralyzed', 0)
                self.player.status_effects['paralyzed'] = max(cur, 3)
                self.add_message("The floating eye's gaze paralyzes you!", 'danger')
            else:
                self.add_message(
                    "Your gaze meets the floating eye's, but nothing happens.", 'info')

        def on_complete(damage: int, killed: bool, chain: int, stunned: bool = False,
                        knocked: bool = False, crit: bool = False, **kwargs):
            self.state = STATE_PLAYER
            self.combat_target = None
            # A lurker the blow sprang is told before the blow that names
            # it (never one the blow killed: _say_springs).
            self._say_springs()
            self._fire_strike_finisher(monster, chain, damage, killed)
            # Curtana: the blow would have killed, but the Sword of Mercy
            # left the foe alive at 1 HP.
            if getattr(self.player, '_spared_this_attack', False):
                self.player._spared_this_attack = False
                self.add_message(
                    f"You spare {the_name(monster, lower=True)} — Curtana's mercy. (+1 max HP)",
                    'success')
            self._spend_attack_reroll()
            # A great blow on a war-band's leader shakes his followers
            # (src/war_bands.py): the maths decides the fight's nerve too.
            if chain and not killed and monster.alive:
                self._band_great_blow(monster, chain, damage)
            if chain == 0:
                self.add_message(
                    f"You swing wildly at {the_name(monster, lower=True)} and miss!", 'warning'
                )
                self._after_strike_line(monster, damage)
            elif (chain >= 1 and monster.kind == 'fenrir_wolf' and monster.alive
                  and any(getattr(i, 'id', '') == 'vidars_sandal'
                          for i in self.player.inventory)):
                # Vidar's Sandal instant kill!
                monster.hp = 0
                monster.alive = False
                self._fire_strike_finisher(monster, chain, damage, True)
                _snd.play('monster_hit')
                self.add_message(
                    "You plant Vidar's shoe on the wolf's lower jaw and take "
                    "the upper in your hands.", 'combat')
                self.add_message(
                    "It is not your strength that does it. The wolf comes "
                    "apart as it was foretold.", 'success')
                self._on_monster_killed(
                    monster,
                    chain_score=chain,
                    hp_pct_before=getattr(self, '_combat_hp_pct_before', 1.0),
                )
                self._advance_turn()
                return
            else:
                if damage > 0:
                    _snd.play('monster_hit')
                # Stormbringer: betrays_at_low_hp. At HP <= 15%, a successful
                # hit has 25% chance to ALSO drain the nearest adjacent ally
                # (pet) for half the damage dealt to the monster. Per audit
                # 2026-05-30 — the JSON flag was inert. Lore: Elric's blade
                # eats from whatever's nearest when its bearer is dying.
                if (chain > 0 and damage > 0 and self.player.weapon
                        and getattr(self.player.weapon, 'betrays_at_low_hp', False)
                        and self.player.hp <= self.player.max_hp * 0.15):
                    if random.random() < 0.25:
                        _px, _py = self.player.x, self.player.y
                        _vic = next(
                            (p for p in self.pets
                             if p.alive
                             and abs(p.x - _px) <= 1 and abs(p.y - _py) <= 1),
                            None
                        )
                        if _vic:
                            _dr = max(1, damage // 2)
                            _vic.take_damage(_dr)
                            self.add_message(
                                f"Stormbringer twists in your hand — it drinks from {_vic.name} ({_dr} dmg)!",
                                'danger')
                            if not _vic.alive:
                                self.add_message(
                                    f"{_vic.name} crumples — the runesword has fed.",
                                    'danger')
                # Chain combat v2 (v2.14.0): crit retired. Chain IS the crit —
                # the message just calls out the chain rung and the damage.
                msg = f"Chain x{chain}! You strike {the_name(monster, lower=True)} for {damage} damage!"
                if chain >= 5:
                    _snd.play('strike_big')
                if stunned:
                    msg += f" {the_name(monster)} is stunned!"
                # (Never a creature with no blood: Monster.can_bleed.)
                if monster.status_effects.get('bleeding', 0) > 0 and getattr(monster, 'can_bleed', lambda: True)():
                    msg += f" {the_name(monster)} is bleeding!"
                msg += self._knock_back(monster, knocked, killed)
                if kwargs.get('poisoned'):
                    msg += f" {the_name(monster)} is poisoned!"
                if kwargs.get('burned'):
                    msg += f" {the_name(monster)} is burning!"
                if kwargs.get('confused'):
                    msg += f" {the_name(monster)} is confused!"
                if kwargs.get('petrified'):
                    msg += f" {the_name(monster)} is turning to stone!"
                if kwargs.get('healed'):
                    msg += " You absorb life energy!"
                self.add_message(msg, 'success')
                _rebound = self.player.__dict__.pop('_rebound', 0)
                if _rebound:
                    self.add_message(f"The blow comes back on you, as the Green Chapel's bargain "
                                     f"says it must: -{_rebound} HP.", 'warning')
                self._after_strike_line(monster, damage)
                if killed:
                    self._on_monster_killed(
                        monster,
                        chain_score=chain,
                        unarmed=(self.player.weapon is None),
                        hp_pct_before=getattr(self, '_combat_hp_pct_before', 1.0),
                    )
                    # Heavy-class cleave: hits all adjacent live monsters when
                    # a MAX-CHAIN kill lands (greatsword cleave_at_max /
                    # great_axe cleave_at_max_plus_bleed). Damage = half of the
                    # killing blow. The chain-max gate lives in combat.py.
                    cleave_dmg = kwargs.get('cleave_dmg', 0)
                    if cleave_dmg:
                        _w = self.player.weapon
                        _bleed = _w and getattr(_w, 'class_mechanic', '') == 'cleave_at_max_plus_bleed'
                        _cleaved = 0
                        for _m in _within:
                            if _m.alive and _m is not monster \
                                    and abs(_m.x - monster.x) <= 1 \
                                    and abs(_m.y - monster.y) <= 1 \
                                    and not _is_bystander(_m):
                                _actual = _m.take_damage(cleave_dmg)
                                _cleaved += 1
                                if _bleed and _actual > 0:
                                    _m.add_effect('bleeding', 3)
                                if not _m.alive:
                                    self._on_monster_killed(_m, chain_score=chain)
                        if _cleaved:
                            self.add_message(
                                "Your swing carries through — adjacent foes are cleaved!", 'success')
                    # Sling free_stones ricochet: bounce hit to an adjacent monster
                    ricochet_dmg = kwargs.get('ricochet_dmg', 0)
                    if ricochet_dmg:
                        for _m in _within:
                            if _m.alive and _m is not monster \
                                    and abs(_m.x - monster.x) <= 1 \
                                    and abs(_m.y - monster.y) <= 1 \
                                    and not _is_bystander(_m):
                                _m.take_damage(ricochet_dmg)
                                self.add_message(
                                    f"The stone ricochets into {the_name(_m, lower=True)}!", 'success')
                                if not _m.alive:
                                    self._on_monster_killed(_m, chain_score=chain)
                                break
                    # Amenonuhoko: slow adjacent monsters on kill
                    w = self.player.weapon
                    if w and getattr(w, 'aoe_slow_on_kill', False):
                        for m in _within:
                            if m.alive and abs(m.x - monster.x) <= 1 and abs(m.y - monster.y) <= 1:
                                m.add_effect('slowed', 3)
                        self.add_message("A wave of primordial stillness ripples outward.", 'info')
            self._process_collateral_kills(monster, _alive_before, chain)
            self._advance_turn()

        # Tablet of Destinies: allow quiz reroll if not used this floor.
        # Chain-equip passive one_thousand_and_one also grants reroll.
        try:
            from chain_passives import is_charge_available
            _scheh_reroll = is_charge_available(self.player, 'one_thousand_and_one')
        except ImportError:
            _scheh_reroll = False
        self.quiz_engine._reroll_flag = (
            (self._has_tablet_of_destinies() and not getattr(self, '_quiz_reroll_used', False))
            or _scheh_reroll
        )
        # Engine wave 3: side-channel refs for combat-side weapon mechanics
        # that need access to game state (Kusanagi surrounded check,
        # Oathkeeper adjacent-pet check, Penitent kill-tally karma adjust).
        # Set fresh per attack so they reflect current game state.
        self.player._combat_monsters_ref = _within
        self.player._combat_pets_ref = self.pets
        self.player._combat_game_ref = self
        _alive_before = {id(m) for m in self.monsters if m.alive}
        self._ring_veil_slips()
        player_attack(self.player, monster, self.quiz_engine, on_complete)

    def _ring_veil_slips(self):
        """The hero strikes (a blow, a shot, a spell or a wand at a foe, a
        thrown weapon): a Ring of Invisibility's veil slips (rings.py). The
        veil is down at once, but its line waits for the strike's own line
        (_say_veil_slip): it was said before the attack quiz had opened."""
        import rings
        line = rings.on_strike(self.player)
        # The Invisibility spell breaks on a strike (its desc); Greater
        # Invisibility does not (it clears the mark: game_magic).
        _until = self.player.__dict__.pop('_spell_veil_until', None)
        if (_until is not None and int(self.turn_count) <= int(_until)
                and self.player.status_effects.get('invisible', 0) > 0):
            del self.player.status_effects['invisible']
            line = line or 'Your invisibility breaks as you strike.'
        if line:
            self.__dict__['_veil_slip_line'] = line
        import wards                                   # a strike ends sanctuary
        _sanct = wards.hostile_act(self.player)
        if _sanct:
            self.add_message(_sanct, 'info')

    def _say_veil_slip(self):
        """The veil's line, once the strike has been told."""
        line = self.__dict__.pop('_veil_slip_line', None)
        if line:
            self.add_message(line, 'info')

    def _after_strike_line(self, monster, damage: int):
        """What follows a blow's or a shot's own line, in this order: the
        veil slipping, a foe getting back up, the scales or the ward that ate
        some of it, and a foe that yields (each used to be said before the
        blow, or, for Yield!'s purse, from inside the quiz callback)."""
        self._say_veil_slip()
        self._announce_revive(monster)
        self._announce_scale_hit(monster, damage)
        self._family_yield(monster)

    def _say_action_lines(self):
        """What the action set off, said now: the veil, the family techniques
        it used and the weakness or resistance it met. `_on_monster_killed`
        calls this first, so a kill's "X is slain!" (and its loot, corpse and
        popup) comes after them; "It's super effective!" used to follow the
        gold the skeleton dropped (3.3.3 lore audit)."""
        self._say_veil_slip()
        self._family_drain()
        self._say_affinity_lines()
        self._lore_powers_say()                # (slice M)

    def _say_affinity_lines(self):
        """The weakness and resistance lines for the hits noted since the
        last time (affinity.py), said as far as the hero knows each creature
        struck (family_lore.knowledge): felt only, felt with the family's
        habit, or the cause named."""
        import affinity as _affinity
        import family_lore as _fl
        player = getattr(self, 'player', None)
        for _line, _kind in _affinity.say(_affinity.drain(),
                                          level_of=lambda m: _fl.knowledge(player, m)):
            self.add_message(_line, 'success' if _affinity.is_good_news(_kind) else 'warning')

    # ------------------------------------------------------------------
    # Monster turns
    # ------------------------------------------------------------------

    def _hero_fell(self) -> bool:
        """The run has ended in this turn (a blast, a blow, a vent): no one
        else acts on it."""
        return bool(self.state == STATE_DEAD
                    or (self.__dict__.get('_run_over') and self.player.hp <= 0))

    def _self_swing(self, m) -> None:
        """The Samosek fights of itself (ruling C9, 2026-11-22): a blow taken
        from a foe beside the hero has its `counter_attack_chance` of being
        answered by the sword alone, for a riposte's share of its base
        damage. A copy from an old save reads today's data."""
        p = self.player
        w = p.weapon
        if w is None or p.hp <= 0:
            return
        chance = float(getattr(w, 'counter_attack_chance', 0) or 0)
        if chance <= 0:
            import wards as _wards
            chance = float(_wards.item_def('weapon', getattr(w, 'id', '')).get(
                'counter_attack_chance', 0) or 0)
        if chance <= 0 or not m._adjacent_to(p) or random.random() >= chance:
            return
        import combat as _combat
        m._incoming_forms = _combat.blow_forms_of(w)
        done = m.take_damage(max(1, int((w.base_damage or 4) * RIPOSTE_SHARE)))
        self.add_message(f"Your {self._bare_name(w)} swings of itself and strikes "
                         f"{the_name(m, lower=True)} for {done}!", 'success')
        if not m.alive:
            self._on_monster_killed(m)

    def _do_monster_turns(self):
        # Time stop: monsters are frozen this turn. Death is not: he is not
        # in time. (The return used to come first, so a scroll of time stop
        # was 25 free turns of the chase.)
        _time_stopped = self.player.has_effect('time_stopped')
        if _time_stopped and not (self.death_pursues and self.death_monster is not None):
            return
        # C06: a blow can move the player to another floor mid-loop (the
        # Winged Sandals' psychopomp step). The old floor's monsters then
        # stop: they used to keep acting on the new map, from their old
        # coordinates, and could finish the hero the Sandals had just saved.
        _floor_at_start = self.dungeon_level
        # What the monsters can hear this turn (src/senses.py).
        self._senses_begin_turn()
        # An Old Nickel saved before he was a stalker becomes one; a pup who
        # walked after the hero in an old save goes back to a room.
        self._old_nickel_refresh()
        self._emberpup_refresh()
        # Asterion's cracks fade (slice 6).
        self._tick_wall_cracks()
        # The fire vents breathe (game_hazards.py).
        _hz = getattr(self, '_hazards_tick', None)
        if _hz:
            _hz()
            if self.state == STATE_DEAD:
                return
        if self._ways_world_turn():        # a hold lets go; the auras (AI-3)
            return

        # Death acts first -- not part of self.monsters to avoid save/load issues
        if self.death_pursues and self.death_monster is not None:
            dm = self.death_monster
            all_m = self.monsters + [dm]
            _pet_occ_d = self._occupants(hero=False)      # pets and escorts
            if not self._death_steps_onto_the_floor():
                did_attack = False         # still climbing the stair
            elif (dm.x, dm.y) == (self.player.x, self.player.y):
                # Standing on his tile was total immunity: "adjacent" did not
                # include the same square, so he neither struck nor moved.
                did_attack = True
            else:
                did_attack = dm.take_turn(self.player, self.dungeon, all_m,
                                          extra_occupied=_pet_occ_d)
            if did_attack:
                _hp_before_death = self.player.hp
                dmg, msg = dm.attack(self.player)
                self._blows_on_hero = int(self.__dict__.get('_blows_on_hero', 0) or 0) + 1
                self._last_striker = dm
                if self.player.hp <= 0 and self._death_gives_back_a_breath(_hp_before_death):
                    msg = None
                if msg:
                    self.add_message(msg, 'danger')
                if self.player.is_dead():
                    self.defeat_reason = 'died'
                    self._killed_by = 'death'         # the Seeker's The Scythe
                    self._on_game_over()
                    self.state = STATE_DEAD
                    self.add_message("You have died! Press Esc to return to the title.", 'danger')
                    return

        # (While time is stopped, ordinary monsters stand still: see the
        # loop below. Named foes do not.)
        if self.dungeon_level != _floor_at_start:
            return

        # --- Ariadne's Thread: neutralize wall-phasing monsters ---
        has_thread = any(getattr(i, 'id', '') == 'ariadnes_thread'
                         for i in self.player.inventory)
        if not has_thread:
            # The random-loot belt of the same name counts when worn.
            has_thread = getattr(getattr(self.player, 'belt_slot', None), 'id', '') == 'ariadnes_thread'
        for m in self.monsters:
            # Asterion only: the Thread used to slow and re-pattern the two
            # phasing vampires as well, permanently.
            if getattr(m, 'can_phase_walls', False) and m.kind == 'asterion_minotaur':
                if has_thread:
                    m.can_phase_walls = False
                    m.speed = min(m.speed, 6)  # slowed by the Thread's power
                    if m.ai_pattern == 'hit_and_run':
                        m.ai_pattern = 'aggressive'  # can't hide anymore

        for m in self.monsters:
            if self._hero_fell():
                return                     # a death this turn set off killed him (a burst)
            if self.dungeon_level != _floor_at_start:
                break
            if not m.alive:
                continue
            # Time stop holds ordinary monsters only. Bosses, mini-bosses and
            # seal demons keep acting: a time-stop scroll used to be up to
            # 25 free turns on Abaddon, about three times his whole HP.
            if _time_stopped and not m._is_named_foe():
                continue
            # Allied monsters (angels): handle separately
            if getattr(m, 'is_allied', False):
                m.take_turn(self.player, self.dungeon, self.monsters,
                            extra_occupied=self._occupants(hero=False))
                _ann = getattr(m, '_annihilate_target', None)
                if _ann and _ann.alive:
                    _ann.alive = False
                    _ann.hp = 0
                    m.alive = False
                    m.hp = 0
                    if (m.x, m.y) in self.visible or (_ann.x, _ann.y) in self.visible:
                        self.add_message(
                            "An angel meets a locust in a blaze of holy fire! Both are consumed!",
                            'success')
                continue
            # Track monsters the player has seen (for encyclopedia bestiary)
            _seen_at_start = self._sees_monster(m)
            # Whether he saw it as its turn began: the Tactical Mind's line for
            # a choice he watched it make stands though its move takes it out
            # of his sight (tactical_mind.hero_sees reads this, his real field
            # of view, not a guess at it).
            m._hero_saw = (self.turn_count, _seen_at_start)
            if _seen_at_start:
                self.player.known_monster_ids.add(m.kind)
                # A dangerous creature shows what it can do (src/tells.py).
                self._maybe_tell(m)
            # "Something unseen" in its messages while the hero cannot see it.
            if getattr(m, 'invisible', False) or m.__dict__.get('_dark_hidden'):
                m._unseen = unseen.unseen(m, self.player)
            # A scene's foes squaring up, or caught unready (an encounter's
            # fight_start, EncountersMixin._spawn_outcome_fight): no turn
            # until the hero has had his.
            if m.__dict__.get('_encounter_held_until', -1) >= self.turn_count:
                continue
            # The Locust cult's charm: the swarms take the wearer for one of
            # their own and leave them alone until struck.
            if self._locust_calmed(m):
                continue
            _pet_occ = self._occupants(hero=False)        # pets and escorts
            _was_in_pit = m.has_effect('stuck_in_pit')
            _pos_before = (m.x, m.y)
            _posing = false_stairs.poses_as_stairs(m)
            self._scavenge_prep(m)
            self._lore_powers_before(m)        # gifts, gold, the Blue Men's verse (slice M)
            did_attack = m.take_turn(self.player, self.dungeon, self.monsters,
                                     extra_occupied=_pet_occ)
            if did_attack and self._ways_shield(m):
                did_attack = False             # he is inside another: out of its reach (AI-3)
            self._scavenge_after(m)
            # It drew its opener up this turn (monster.OPENER_WIND_UP): the
            # tell the hero can answer before it lands.
            _wu = m.__dict__.pop('_wind_up_message', '')
            if _wu and self._sees_monster(m):
                self.add_message(_wu, 'warning')
            # Its pack's line (src/packs.py): they hold the mouth, go round,
            # charge; a hound bays (heard even unseen); a kobold's trap laid
            # where the hero could see it is shown.
            self._pack_turn_after(m)
            self._lore_powers_after(m)         # the Roc's carry-off, the lore powers' lines (slice M)
            # What its behaviour left to be seen or heard (game_behaviour.py).
            self._ai_turn_after(m)
            self._ways_turn_after(m)           # a potion seen drunk, a bargain offered (AI-3)
            if did_attack:
                # A blow on the hero carries (src/senses.py).
                self._make_noise('struck')
                # Fafnir's breath scorches the stone along its line, so the
                # next one can be read (data/boss_floors.json, slice 6).
                if (m.kind == 'fafnir_dragon' and not m._adjacent_to(self.player)):
                    self._scorch_line(m.x, m.y, self.player.x, self.player.y)
            self._say_sense_lines(m)
            if m.__dict__.pop('_lp_call', False):
                self._lore_powers_parley_tick(m)     # noticing him was calling to him
            # Old Nickel's lines for what the hero did and what his own turn
            # did (old_nickel.py, data/old_nickel.json).
            if getattr(m, 'ai_pattern', '') == 'stalker_coward':
                self._old_nickel_turn(m, _pos_before, did_attack)
            # Asterion walking through a wall leaves it cracked and dusty for
            # a few turns: where he went can be read (slice 6).
            if (getattr(m, 'can_phase_walls', False) and m.alive
                    and (m.x, m.y) in getattr(self.dungeon, 'phasing_walls', ())):
                cracks = self.dungeon.__dict__.setdefault('wall_cracks', {})
                cracks[(m.x, m.y)] = 6
            if _posing and getattr(m, '_aware', False):
                # A Hellmouth that sprang on its own turn (no blow, so no
                # spring note): the Seeker's That Was Not a Stair.
                self._seeker_event('hellmouth')
            # Rewired traps (player chained AI to >=3 on a trap) trigger when a
            # monster steps onto them. Only fires if the monster moved AND the
            # new tile holds a trap flagged safe_for_player.
            if m.alive and (m.x, m.y) != _pos_before:
                # A monster walks into the domain's hazards like anyone.
                _hzm = getattr(self, '_hazard_step_monster', None)
                if _hzm:
                    _hzm(m)
            if m.alive and (m.x, m.y) != _pos_before:
                _new_tile_trap = self.dungeon.traps.get((m.x, m.y))
                if _new_tile_trap and _new_tile_trap.get('safe_for_player'):
                    self._fire_trap_on_monster(m, _new_tile_trap, (m.x, m.y))
            # Confused friendly fire message
            _cf_hit = getattr(m, '_confused_hit', None)
            if _cf_hit:
                victim, dmg = _cf_hit
                m._confused_hit = None
                if (m.x, m.y) in self.visible or (victim.x, victim.y) in self.visible:
                    self.add_message(
                        f"{self._confused_name(m)} attacks {the_name(victim, lower=True)} for {dmg} damage!", 'combat')
                if not victim.alive:
                    self._on_monster_killed(victim)
            # Abaddon locust swarm spawning
            if getattr(m, '_wants_locust_spawn', False) and m.kind == 'abaddon_destroyer':
                m._wants_locust_spawn = False
                self._spawn_abaddon_locusts(m)
            # Summoner AI: spawn a configured minion when flagged
            if getattr(m, '_wants_summon', False):
                m._wants_summon = False
                self._spawn_summoner_minion(m)
            # Healer AI: announce heals that occurred this turn
            # (This turn's mending only: one done out of sight is not told
            # later, on a turn it mends no one. A caster's book mends too,
            # and nothing else cleared it: caster_ai._fire.)
            heal_target = getattr(m, '_heal_target', None)
            if heal_target is not None:
                amt = getattr(m, '_heal_amount', 0)
                if (m.x, m.y) in self.visible:
                    self.add_message(
                        f"{the_name(m)} chants and heals {the_name(heal_target, lower=True)} for {amt} HP!",
                        'info')
                m._heal_target = None
                m._heal_amount = 0
            # HP-threshold phase-change announcement (boss enrage)
            enrage_msg = getattr(m, '_enrage_message', '')
            if enrage_msg and not m.__dict__.get('_phase_dressed'):
                # The room turns with its keeper (data/boss_floors.json phase).
                m._phase_dressed = True
                import decor as _decor
                _decor.boss_phase(self.dungeon, m)
            if enrage_msg and (m.x, m.y) in self.visible:
                self.add_message(enrage_msg, 'danger')
                m._enrage_message = ''
            # Fenrir's rage: at three stacks a brazier gutters out.
            if (m.kind == 'fenrir_wolf' and getattr(m, 'rage_stacks', 0) >= 3
                    and not m.__dict__.get('_phase_dressed')):
                m._phase_dressed = True
                import decor as _decor
                _decor.boss_phase(self.dungeon, m)
            # Fenrir rage escalation message
            rage_msg = getattr(m, '_rage_message', '')
            m._rage_message = ''        # said once, not every turn he is held
            if rage_msg and (m.x, m.y) in self.visible:
                self.add_message(rage_msg, 'danger')
            # Check if monster moved onto a dug pit
            if (not _was_in_pit and not m.has_effect('stuck_in_pit')
                    and not m.has_effect('levitating')
                    # A creature bigger than the hole steps over it (a dragon
                    # stuck in a man-sized pit was possible before).
                    and tuple(getattr(m, 'footprint', (1, 1))) == (1, 1)
                    and (m.x, m.y) != _pos_before
                    and (m.x, m.y) in getattr(self.dungeon, 'pits', set())):
                from dice import roll as _pit_roll
                _pit_roll('1d4')          # (keeps the random stream as it was)
                pit_dmg = floor_curve.wound(PIT_FALL_SHARE, m.max_hp, m._is_named_foe())
                m.hp -= pit_dmg
                m._unhurt_turns = 0
                if m.hp <= 0:
                    m.alive = False
                m.status_effects['stuck_in_pit'] = random.randint(3, 4)
                if (m.x, m.y) in self.visible:
                    self.add_message(f"{the_name(m)} falls into a pit!", 'info')
                if not m.alive:
                    self._on_monster_killed(m)
                continue  # can't attack this turn — just fell
            if self._hero_fell():
                return                     # its own turn set the death off: it has no blow
            if did_attack:
                # Its blow this turn was at the hero, from beside him or from
                # afar: a pet beside it is only clipped (_monster_swipes).
                m._struck_hero_turn = getattr(self, 'turn_count', 0)
                # Displacement: a share of the blows land where you are not:
                # the spell's DISPLACEMENT_MISS while its status lasts, or the
                # worn cloak's ladder (enchantments.displacement), the larger.
                import enchantments as _enchantments
                _disp = max(DISPLACEMENT_MISS if self.player.has_effect('displacement') else 0.0,
                            _enchantments.displacement(self.player))
                if _disp > 0 and not holds.is_holder(m, self.player) and random.random() < _disp:
                    self.add_message(f"{the_name(m)}'s attack passes through your displaced image!", 'info')
                    continue

                _effects_before = set(self.player.status_effects.keys())
                if getattr(m, 'slips_on_ice', False):
                    from dungeon import ICE as _ICE
                    m._on_ice = self.dungeon.tiles[m.y][m.x] == _ICE
                m._last_attack_type = None      # set by the monster only when a blow lands
                _hp_before_blow = self.player.hp
                # The blow is reported to the traits below, once, after the
                # wards (Player.take_damage reports every other hurt).
                self.player._trait_hooks_held = True
                try:
                    dmg, msg = m.attack(self.player)
                finally:
                    self.player._trait_hooks_held = False
                # A blow landed: it stops anything the hero was busy with
                # (putting on armour, game_dressing.py: "Keep dressing?").
                if getattr(m, '_last_attack_type', None) is not None or dmg:
                    self._blows_on_hero = int(self.__dict__.get('_blows_on_hero', 0) or 0) + 1
                    self._last_striker = m
                if (getattr(m, '_unseen', False) is True
                        and max(abs(m.x - self.player.x), abs(m.y - self.player.y)) > 1):
                    # Unseen and not beside you: the only clue is where it came from.
                    msg += (" It came from the "
                            f"{self._compass_word(m.x - self.player.x, m.y - self.player.y)}.")
                if msg:                              # (a ward said its line once: wards.py)
                    self.add_message(msg, 'danger')
                # The Roc's carry-off, set by this blow: he is set down now,
                # in the same turn (game_lore_powers.py, slice M).
                self._lore_powers_lift(m)
                if getattr(m, 'ai_pattern', '') == 'stalker_coward':
                    self._old_nickel_blow(m, dmg)        # his line after his blow
                if self.player.hp <= 0:
                    self._green_girdle_spares(m)
                # A thief's blow landed: it takes the gold or the item now
                # (src/theft.py), and runs with it.
                _steal = getattr(m, '_wants_steal', None)
                if _steal:
                    m._wants_steal = None
                    _tmsg = theft.steal(self, m, _steal)
                    if _tmsg:
                        self.add_message(_tmsg, 'danger')
                # Perseus's trait counts every gaze or effect thrown back at its
                # sender. Only the reflection aura's second chance (below) was
                # counted: the Aegis turning Medusa's gaze, the thing the trait
                # is named for, never was.
                if getattr(self.player, '_reflected_back', False):
                    self.player._reflected_back = False
                    _qs_pers = getattr(self, 'quirk_system', None)
                    if _qs_pers:
                        _qs_pers.on_status_reflected()
                _fury = m.fury_line() if m.alive else ''
                if _fury:
                    self.add_message(_fury, 'warning')
                # Reflect / thorns damage can kill the attacker inside
                # attack(); that death used to go unprocessed.
                if not m.alive and not getattr(m, '_kill_handled', False):
                    self._on_monster_killed(m)
                    if self._hero_fell():
                        return             # its burst killed him: nothing mends the dead

                # Anansi web cloak (story_thread): the first crit per floor that
                # would deal >25% of max-HP is reduced to 1 damage. Threshold is
                # a stand-in for "crit" since monsters don't tag their hits as crits.
                try:
                    from armor_procs import consume_floor_charge
                    if dmg > 0 and self.player.max_hp > 0 and \
                            dmg / max(1, self.player.max_hp) >= 0.25:
                        if consume_floor_charge(self.player, 'story_thread'):
                            # Reverse the damage spike by healing back to pre-hit HP - 1.
                            self.player.hp = max(self.player.hp,
                                                 min(self.player.max_hp, max(1, _hp_before_blow - 1)))
                            self.add_message(
                                "The thread of a thousand stories catches the blow — only a scratch!",
                                'success')
                            dmg = 1
                except ImportError:
                    pass

                # Arachne silk cloak (webbed_strike): on melee hit, attacker is
                # slowed for 3 turns.
                if dmg > 0:
                    try:
                        from armor_procs import player_has_armor_proc
                        if player_has_armor_proc(self.player, 'webbed_strike'):
                            from monster import _RANGED_WORDS as _RW
                            atks = getattr(m, 'attacks', []) or []
                            _is_melee = atks and not atks[0].get('ranged') and not any(
                                w in (atks[0].get('name', '') or '').lower()
                                for w in _RW)
                            if _is_melee and hasattr(m, 'add_effect'):
                                m.add_effect('slowed', 3)
                                self.add_message(
                                    f"Arachne's silk drags {the_name(m, lower=True)} — slowed!", 'info')
                    except ImportError:
                        pass

                # Sandals of Theseus (their_own_methods): on melee hit, % chance
                # to mirror one of the player's currently active statuses back
                # at the attacker. Probability stored on the field.
                if dmg > 0:
                    try:
                        from armor_procs import proc_value
                        chance = float(proc_value(self.player, 'their_own_methods') or 0.0)
                        if chance > 0 and random.random() < chance:
                            from status_effects import DEBUFFS as _DEBUFFS
                            # Not the crossbow cooldown or the pit the
                            # player stands in: neither is a tactic.
                            _candidates = [eff for eff in self.player.status_effects.keys()
                                          if eff in _DEBUFFS
                                          and eff not in ('reloading', 'in_pit')]
                            if _candidates and hasattr(m, 'add_effect'):
                                from status_effects import reflected
                                _eff, _eff_turns = reflected(random.choice(_candidates), 5)
                                m.add_effect(_eff, _eff_turns)
                                self.add_message(
                                    f"Theseus's sandals turn {the_name(m, lower=True)}'s tactic against "
                                    f"{pronouns(m)[1]} — {_eff.replace('_', ' ')}!",
                                    'info')
                    except ImportError:
                        pass

                # Carapace of the Hydra (caustic_blood): when the wearer takes
                # poison damage, the attacker also gets poisoned. Reflects the
                # "immune to its own venom" lore. Keyed on the bite landing, not on
                # damage getting through: the carapace's own poison resistance
                # turns a small bite to 0, and then nothing was answered.
                if getattr(m, '_last_attack_type', None) == 'poison':
                    try:
                        from armor_procs import proc_value
                        _refl_chance = float(proc_value(self.player, 'caustic_blood') or 0.0)
                        if _refl_chance > 0 and getattr(m, '_last_attack_type', None) == 'poison':
                            if random.random() < _refl_chance and hasattr(m, 'add_effect'):
                                m.add_effect('poisoned', 4)
                                self.add_message(
                                    f"The Hydra carapace bleeds caustic ichor — {the_name(m, lower=True)} is poisoned!",
                                    'combat')
                    except ImportError:
                        pass

                # Lorica Hamata of Caesar (et_tu_charge): the first attacker each
                # combat is marked; player will deal +50% damage to that monster
                # (consumed in combat.player_attack via _et_tu_target).
                if dmg > 0:
                    try:
                        from armor_procs import player_has_armor_proc
                        # The mark is the monster itself, and moves on when it dies.
                        _marked = getattr(self.player, '_et_tu_target', None)
                        if player_has_armor_proc(self.player, 'et_tu_charge') and \
                                (_marked is None or not getattr(_marked, 'alive', True)):
                            self.player._et_tu_target = m
                            self.add_message(
                                f"\"Et tu, {m.name if not getattr(m, '_unseen', False) else 'unseen thing'}?\" — Caesar's lorica marks the first betrayer.",
                                'info')
                    except ImportError:
                        pass

                # Piercing collateral: damage monsters in the projectile path
                _collateral = getattr(m, '_piercing_collateral', [])
                if _collateral and dmg > 0:
                    _coll_frac = random.uniform(0.75, 0.90)
                    _coll_dmg = max(1, int(dmg * _coll_frac))
                    for _cv in _collateral:
                        if not _cv.alive:
                            continue
                        _cv.hp -= _coll_dmg
                        _cv._unhurt_turns = 0
                        if (m.x, m.y) in self.visible or (_cv.x, _cv.y) in self.visible:
                            self.add_message(
                                f"{the_name(m)}'s attack tears through {the_name(_cv, lower=True)} for {_coll_dmg} collateral damage!",
                                'combat')
                        if _cv.hp <= 0:
                            _cv.alive = False
                            self._on_monster_killed(_cv)
                    m._piercing_collateral = []

                # SP drain (locusts, famine demon)
                _sp_drain = getattr(m, 'sp_drain', 0)
                if _sp_drain > 0 and dmg > 0:
                    self.player.sp = max(0, self.player.sp - _sp_drain)
                    self.add_message(
                        f"{the_name(m)}'s attack drains your stamina! (-{_sp_drain} SP)", 'danger')

                # Fire shield: reflect melee damage back. Fire and cold,
                # through Monster.take_damage: the striker's resistance or
                # immunity counts (a fire elemental is not burned by the
                # fire shield) and Death takes none. Both were taken off the
                # health bar by hand.
                if self.player.has_effect('fire_shield') and dmg > 0 and m.alive:
                    reflect_dmg = m.take_damage(floor_curve.wound(
                        SHIELD_LASH_SHARE, m.max_hp, m._is_named_foe()), 'fire')
                    if reflect_dmg > 0:
                        self.add_message(f"Flames lash back at {the_name(m, lower=True)} for {reflect_dmg}!", 'danger')
                    if not m.alive:
                        self._on_monster_killed(m)
                # Cold shield: reflect melee damage back
                if self.player.has_effect('cold_shield') and dmg > 0 and m.alive:
                    reflect_dmg = m.take_damage(floor_curve.wound(
                        SHIELD_LASH_SHARE, m.max_hp, m._is_named_foe()), 'cold')
                    if reflect_dmg > 0:
                        self.add_message(f"Ice shatters back at {the_name(m, lower=True)} for {reflect_dmg}!", 'danger')
                    if not m.alive:
                        self._on_monster_killed(m)

                # Shortsword riposte: free counter at 0.85× weapon base damage
                # (set by combat.player_attack class_mech 'quick_riposte' at max chain)
                if self.player.has_effect('riposte_armed') and dmg > 0 and m.alive:
                    _w = self.player.weapon
                    if _w and getattr(_w, 'class_mechanic', '') == 'quick_riposte':
                        _rip = max(1, int((_w.base_damage or 4) * RIPOSTE_SHARE))
                        _rip_actual = m.take_damage(_rip)
                        self.add_message(
                            f"You riposte {the_name(m, lower=True)} for {_rip_actual}!", 'success')
                        # Consume one charge
                        self.player.status_effects['riposte_armed'] = max(
                            0, self.player.status_effects.get('riposte_armed', 0) - 1)
                        if not m.alive:
                            self._on_monster_killed(m)
                if dmg > 0 and m.alive:
                    self._self_swing(m)

                if self._hero_fell():
                    return                 # a burst his flames, his riposte or its shot set off
                # Tarnhelm: auto-invisibility when HP drops below 30%
                if dmg > 0 and not getattr(self, '_tarnhelm_used', False):
                    if self.player.hp > 0 and self.player.hp / max(1, self.player.max_hp) < 0.30:
                        for _arm_slot in self.player.armor_slots:
                            if _arm_slot and getattr(_arm_slot, 'invisibility_power', False):
                                # Spent only when the veil takes (a worn
                                # permanent Invisible refuses it).
                                if not self.player.add_effect(
                                        'invisible', _arm_slot.invisibility_duration):
                                    break
                                self._tarnhelm_used = True
                                self.add_message("The Tarnhelm shimmers — you vanish from sight!", 'success')
                                break

                # Green Chapel Axe: heal when hit
                _wpn = self.player.weapon
                if _wpn and getattr(_wpn, 'on_hit_regen', 0) > 0 and dmg > 0:
                    _regen_amt = _wpn.on_hit_regen
                    _before_mend = self.player.hp
                    self.player.hp = min(self.player.max_hp, self.player.hp + _regen_amt)
                    if self.player.hp > _before_mend:
                        self.add_message("The green axe mends your wounds. "
                                         f"(+{self.player.hp - _before_mend} HP)", 'info')

                # Svalinn: reflect fire damage back at attacker
                _shld = self.player.shield
                # A share of the attacker's own roll, not of what got through:
                # Svalinn lets no fire through at all, so it reflected nothing.
                # (And it read a field no monster has, so it never fired.)
                if _shld and getattr(_shld, 'fire_reflect', 0) > 0 \
                        and getattr(m, '_last_attack_type', None) == 'fire' and m.alive:
                    _roll = int(getattr(m, '_last_attack_roll', 0) or 0)
                    if _roll > 0:
                        # Fire, through Monster.take_damage: its fire
                        # resistance or immunity counts (a fire drake shrugs
                        # its own flame off), and Death and an encounter's
                        # bystander take none. It was taken off the health bar
                        # by hand.
                        _fire_ref = m.take_damage(max(1, int(_roll * _shld.fire_reflect)), 'fire')
                        if _fire_ref > 0:
                            self.add_message(f"The {_shld.name} throws flame back at {the_name(m, lower=True)} for {_fire_ref}!", 'combat')
                        if not m.alive:
                            self._on_monster_killed(m)

                # Babr-e Bayan: absorb first hit per floor.
                # Also handles chain-equip passive `first_hit_absorb` (Armor of Ragnarok).
                if dmg > 0 and not getattr(self, '_first_hit_used', False):
                    _absorbed = False
                    for _arm_slot in self.player.armor_slots:
                        if _arm_slot and getattr(_arm_slot, 'first_hit_absorb', False):
                            # back to what it was, not "plus the blow": health
                            # stops at 0, so undoing a 50-point blow on a
                            # 5-health wearer healed them to 50
                            self.player.hp = max(self.player.hp, min(self.player.max_hp, _hp_before_blow))
                            self._first_hit_used = True
                            self.add_message("The tiger-skin absorbs the blow completely!", 'success')
                            _absorbed = True
                            break
                    if not _absorbed:
                        try:
                            from chain_passives import player_has_passive
                            if player_has_passive(self.player, 'first_hit_absorb'):
                                # C02: back to what it was, as the tiger-skin
                                # above; "+ dmg" healed a lethal blow to full.
                                self.player.hp = max(self.player.hp, min(self.player.max_hp, _hp_before_blow))
                                self._first_hit_used = True
                                self.add_message(
                                    "Your armor turns aside the first blow!", 'success')
                        except ImportError:
                            pass

                if self._hero_fell():
                    return
                # Every ward against death (see _answer_a_killing_blow).
                self._answer_a_killing_blow()

                # Reflecting: negate 50% of newly applied status effects
                _new_effects = set(self.player.status_effects.keys()) - _effects_before
                if self.player.has_effect('reflecting') and _new_effects:
                    from status_effects import DEBUFFS as _REFL_DEBUFFS
                    for _new_eff in list(_new_effects):
                        # C08: only the blow's debuffs. The diff also holds
                        # what the player's own gear switched on (life_save,
                        # berserk, the Elder Blood escape signal).
                        if _new_eff not in _REFL_DEBUFFS:
                            continue
                        if random.random() < 0.50:
                            del self.player.status_effects[_new_eff]
                            self.add_message(f"Your reflection aura deflects the {_new_eff.replace('_', ' ')}!", 'info')
                            _new_effects.discard(_new_eff)
                            _qs_refl = getattr(self, 'quirk_system', None)
                            if _qs_refl:
                                _qs_refl.on_status_reflected()

                # Spell Turning: reflect 100% of newly applied debuffs back at attacker
                if self.player.has_effect('spell_turning') and _new_effects:
                    from status_effects import DEBUFFS as _DEBUFFS
                    for _new_eff in list(_new_effects):
                        if _new_eff in _DEBUFFS:
                            del self.player.status_effects[_new_eff]
                            from status_effects import reflected
                            m.add_effect(*reflected(_new_eff, 8))
                            self.add_message(
                                f"Your spell turning reflects the {_new_eff.replace('_', ' ')} "
                                f"back at {the_name(m, lower=True)}!", 'info'
                            )

                if dmg > 0:
                    _snd.play('player_hit')
                _qs_dmg = getattr(self, 'quirk_system', None)
                if _qs_dmg and self.player:
                    if dmg > 0:
                        _qs_dmg.on_take_damage(dmg, dmg / max(1, self.player.max_hp))
                    # Notify quirk system of newly applied status effects (after reflection)
                    for _new_eff in set(self.player.status_effects.keys()) - _effects_before:
                        _qs_dmg.on_status_applied(_new_eff, m.kind)
                if self.player.is_dead():
                    self.defeat_reason = 'died'
                    self._killed_by = getattr(m, 'kind', None)   # what struck the last blow
                    self._on_game_over()
                    self.state = STATE_DEAD
                    self.add_message("You have died! Press Esc to return to the title.", 'danger')
                    return

    # ------------------------------------------------------------------
    # Pet turns
    # ------------------------------------------------------------------

    def _begin_pet_special_targeting(self, pet, special: dict):
        """Open targeting for a player-triggered pet special.

        The cursor starts on the pet's current tile. Confirm with ENTER/SPACE/F/S.
        Targeting envelope is enforced at resolution time, not movement time
        (cursor can roam, but invalid confirms produce a warning).

        Specials with `targeting: 'self'`, `'visible_all'` or
        `'hero_adjacent'` (Shep's Sic 'Em All!) have no tile to pick:
        they resolve instantly here, no cursor.
        """
        from game_states import STATE_TARGET, STATE_PLAYER
        if not self._gate('pet'):
            return
        if special.get('rhythm') and special.get('effect') == 'dance_of_the_dark':
            # The Mooble's Dance of the Dark is danced: the rhythm screen
            # opens, and how well it goes sets its power (game_mooble_dance).
            self._mooble_special_dance(pet, special)
            return
        if special.get('targeting') in ('self', 'visible_all', 'hero_adjacent'):
            # No-target specials: resolve immediately at pet's tile and
            # spend the turn.
            self._resolve_pet_special(pet, special, pet.x, pet.y)
            pet.use_special(special['id'])
            self.state = STATE_PLAYER
            self._advance_turn()
            return
        self._pending_pet_special = special
        self._pending_pet_special_pet = pet
        self._pet_special_targeting = True
        # Clear other targeting flags
        self._throw_targeting = False
        self._observe_targeting = False
        self._wand_targeting = False
        self._melee_targeting = False
        self._power_targeting = False
        # Start cursor on the pet, then snap to nearest visible enemy within
        # the special's range to make the common case one-keystroke.
        self.target_cursor_x = pet.x
        self.target_cursor_y = pet.y
        self._target_candidates = []
        self._target_idx = 0
        rng = int(special.get('range', 5))
        for m in self.monsters:
            if not self._sees_monster(m):
                continue
            if max(abs(m.x - pet.x), abs(m.y - pet.y)) <= rng:
                self._target_candidates.append(m)
        if self._target_candidates:
            # Sort by distance from pet
            self._target_candidates.sort(
                key=lambda m: max(abs(m.x - pet.x), abs(m.y - pet.y)))
            self.target_cursor_x = self._target_candidates[0].x
            self.target_cursor_y = self._target_candidates[0].y
        self.state = STATE_TARGET
        _ = STATE_PLAYER  # silence unused-import linter; STATE_TARGET is the active one

    def _confirm_pet_special_target(self):
        """Resolve a pet special at the cursor position. Validates range."""
        from game_states import STATE_PLAYER
        pet = self._pending_pet_special_pet
        special = self._pending_pet_special
        # Clear targeting state regardless of outcome
        self._pet_special_targeting = False
        self._pending_pet_special = None
        self._pending_pet_special_pet = None
        if pet is None or special is None or not pet.alive:
            self.state = STATE_PLAYER
            return
        tx, ty = self.target_cursor_x, self.target_cursor_y
        rng = int(special.get('range', 5))
        # Targeting is centered on the PET, not the player.
        if max(abs(tx - pet.x), abs(ty - pet.y)) > rng:
            self.add_message(
                f"{pet.name} cannot reach that distance with {special['name']}.",
                'warning')
            self.state = STATE_PLAYER
            return
        # A leap (Sic 'Em!, Pounce, Seraph Dive) goes where the hero points:
        # a tile he can see, with no rock between the pet and it (PET-10).
        if special.get('leap'):
            from combat import _line_of_sight
            if ((tx, ty) not in self.visible
                    or not _line_of_sight(pet.x, pet.y, tx, ty, self.dungeon)):
                self.add_message(f"{pet.name} has no clear way to that spot.", 'warning')
                self.state = STATE_PLAYER
                return
        if not self._gate('pet'):
            return
        self._resolve_pet_special(pet, special, tx, ty)
        pet.use_special(special['id'])
        self.state = STATE_PLAYER
        self._advance_turn()

    def _resolve_pet_special(self, pet, special: dict, tx: int, ty: int):
        """Apply a pet special's effects (damage + status) per targeting mode."""
        import random as _rng
        targeting = special.get('targeting', 'single')
        base_dmg = pet.base_damage          # real numbers: data/pet_growth.json
        dmg_mult = float(special.get('damage_mult', 1.5))
        status = special.get('status')
        status_chance = float(special.get('status_chance', 0.0))
        status_duration = int(special.get('status_duration', 3))

        # ── No-target specials (Duck of Doom: Detect Monsters) ──
        if targeting == 'self':
            effect = special.get('effect')
            dur = int(special.get('effect_duration', 0))
            if effect == 'player_telepathy' and dur > 0:
                self.player.add_effect('telepathy', dur)
                self.add_message(
                    f"{pet.name}'s mind opens — every creature on the "
                    f"floor floods into your awareness ({quantity(dur, 'turn')}).",
                    'success')
            elif effect == 'dance_of_the_dark':
                # The Mooble's dance: foes near him stand staring
                # (mooble_encounter.MoobleMixin).
                self._mooble_dance_of_the_dark(pet, special)
            return

        # ── Sometimes Goose: hit every alive monster in FOV ──
        if targeting == 'visible_all':
            flavor = special.get('flavor_message')
            if flavor:
                self.add_message(flavor, 'success')
            else:
                self.add_message(
                    f"{pet.name} unleashes {special['name']}!", 'success')
            hit_count = 0
            for m in self.monsters:
                if not m.alive:
                    continue
                # What the hero's eyes see in a clear line, never a creature
                # only sensed through a wall (Game._can_aim_at; a wave takes
                # an invisible one standing in it).
                if not self._can_aim_at(m, conceal=False):
                    continue
                dmg = max(1, int(base_dmg * dmg_mult * self._rally_mult(pet)))
                pre_max = m.max_hp
                m.take_damage(dmg, pet_damage_type(special.get('damage_type')
                                                   or pet.species.get('damage_type')))
                if (m.alive and status and _rng.random() < status_chance
                        and not (status == 'bleeding' and not getattr(m, 'can_bleed', lambda: True)())):
                    # Through hold: what its nature refuses never takes
                    # (a fire elemental does not burn), a named foe's hold
                    # is capped, and the longer of the two lasts.
                    m.hold(status, status_duration)
                if not m.alive:
                    for k_msg in pet.gain_xp_from_kill(pre_max, _monster_level(m)):
                        self.add_message(k_msg, 'success')
                    self._on_monster_killed(m)
                hit_count += 1
            if hit_count == 0:
                self.add_message(
                    f"The {special['name']} dissipates harmlessly.", 'info')
            return

        dtype = special.get('damage_type') or pet.species.get('damage_type')
        knock = int(special.get('knockback', 0) or 0)

        def _apply_to(m):
            self._pet_hit(pet, m, dmg_mult, status, status_chance, status_duration,
                          damage_type=dtype, knockback=knock)

        def _say(key):
            text = special.get(key)
            if text:
                self.add_message(text.replace('{pet}', pet.name)
                                 .replace('{call}', getattr(pet, 'call_name', pet.name)),
                                 'success')
            return bool(text)

        # ── Shep's Sic 'Em All!: to the hero's side, then every foe there ──
        if targeting == 'hero_adjacent':
            foes = self._foes_beside_hero()
            if not foes:
                self._dash_pet_to_hero(pet)
                if not _say('miss_message'):
                    self.add_message(f"The {special['name']} finds nothing to hit.", 'info')
                return
            if not _say('flavor_message'):
                self.add_message(f"{pet.name} unleashes {special['name']}!", 'success')
            self._dash_pet_to_hero(pet, foes[0])
            for m in foes:
                _apply_to(m)
            return

        # Draw foes in first (Sherlock's Midnight Aria: everything within
        # earshot comes over to make it stop), so the blast then catches them.
        pull = int(special.get('pull_radius', 0) or 0)
        if pull:
            self._pull_foes_to_pet(pet, pull)

        affected = []
        if targeting == 'single':
            for m in self.monsters:
                # a leap goes for what the hero pointed at: a creature he
                # cannot see is not his target (PET-10; the miss line then
                # tells him nothing about the tile)
                if (special.get('leap') and hasattr(self, '_sees_monster')
                        and not self._sees_monster(m)):
                    continue
                if m.alive and is_at_tile(m, tx, ty):
                    affected.append(m)
                    break
        elif targeting == 'aoe':
            radius = int(special.get('aoe_radius', 1))
            for m in self.monsters:
                if m.alive and max(abs(m.x - tx), abs(m.y - ty)) <= radius:
                    affected.append(m)
        elif targeting == 'cone':
            # Cone from pet toward (tx, ty), max range = special's range.
            from combat import get_cone_tiles
            cone = get_cone_tiles(pet.x, pet.y, tx, ty,
                                  max_range=int(special.get('range', 3)))
            for m in self.monsters:
                if m.alive and (m.x, m.y) in cone:
                    affected.append(m)
        elif targeting == 'line':
            from combat import get_line_tiles
            line = get_line_tiles(pet.x, pet.y, tx, ty)
            # (get_line_tiles already leaves the pet's own tile out; dropping
            # one more meant the wave never touched the creature beside it)
            for (lx, ly) in line:
                for m in self.monsters:
                    if m.alive and is_at_tile(m, lx, ly) and m not in affected:
                        affected.append(m)

        # (a special with its own miss line says only that when it hits nothing)
        if affected or not special.get('miss_message'):
            if not _say('flavor_message'):
                self.add_message(
                    f"{pet.name} unleashes {special['name']}!", 'success')
        # A leaping special (Irene's Pounce and Seraph Dive) carries the pet
        # to the target: she lands on the free tile beside it nearest to her.
        if special.get('leap'):
            self._leap_pet_to(pet, tx, ty)
        if special.get('knockback'):
            # the farthest first, so the ones in front have room to go back
            affected.sort(key=lambda m: -max(abs(m.x - pet.x), abs(m.y - pet.y)))
        for m in affected:
            _apply_to(m)
        if not affected and not _say('miss_message'):
            self.add_message(
                f"The {special['name']} dissipates harmlessly.", 'info')
        heal_share = float(special.get('self_heal', 0) or 0)
        if heal_share > 0 and pet.alive and pet.hp < pet.max_hp:
            healed = min(pet.max_hp - pet.hp, max(1, int(pet.max_hp * heal_share)))
            pet.hp += healed
            self.add_message(f"{pet.name} naps it off. (+{healed} HP)", 'success')

    def _pet_tile_free(self, x: int, y: int, pet=None) -> bool:
        return (self.dungeon.is_walkable(x, y)
                and (x, y) != (self.player.x, self.player.y)
                and monster_at_tile(self.monsters, x, y) is None
                and not any(p.alive and p is not pet and p.x == x and p.y == y
                            for p in list(self.pets) + self._escorts_here()))

    def _leap_pet_to(self, pet, tx: int, ty: int):
        """Move the pet onto the free tile beside (tx, ty) nearest to it (or
        onto (tx, ty) itself when that is free). Stays put if none is free."""
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                nx, ny = tx + dx, ty + dy
                if (nx, ny) == (pet.x, pet.y) or self._pet_tile_free(nx, ny, pet):
                    d = max(abs(nx - pet.x), abs(ny - pet.y))
                    if best is None or d < best[0]:
                        best = (d, nx, ny)
        if best:
            pet.x, pet.y = best[1], best[2]

    def _pull_foes_to_pet(self, pet, radius: int):
        """Every visible one-tile foe within `radius` of the pet is drawn to a
        free tile beside it. Bosses and multi-tile monsters hold their ground."""
        spots = [(pet.x + dx, pet.y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                 if (dx or dy)]
        foes = [m for m in self.monsters
                if m.alive and not getattr(m, 'is_allied', False)
                and not getattr(m, 'is_boss', False)
                and tuple(getattr(m, 'footprint', (1, 1))) == (1, 1)
                and self._can_aim_at(m, conceal=False)
                and 1 < max(abs(m.x - pet.x), abs(m.y - pet.y)) <= radius]
        foes.sort(key=lambda m: max(abs(m.x - pet.x), abs(m.y - pet.y)))
        for m in foes:
            free = [s for s in spots if self._pet_tile_free(*s, pet)]
            if not free:
                break
            m.x, m.y = min(free, key=lambda s: max(abs(s[0] - m.x), abs(s[1] - m.y)))
            self._spring_lurker(m)       # dragged out of its disguise (PET-04)

    def _rally_mult(self, pet) -> float:
        """What a standard in the hero's off hand lends a pet or an ally who
        can see it (Joan of Arc's Standard: at Orleans her men watched it, and
        when it touched the wall they went over): its ``rally_damage_mult``
        while the hero sees that companion, else 1. A shield, no off hand,
        or one pickled before the field lends nothing."""
        sh = getattr(getattr(self, 'player', None), 'shield', None)
        try:
            m = float(getattr(sh, 'rally_damage_mult', 0) or 0)
        except (TypeError, ValueError):
            return 1.0
        if m <= 1.0 or pet is None or not getattr(pet, 'alive', False):
            return 1.0
        if (getattr(pet, 'x', None), getattr(pet, 'y', None)) not in (getattr(self, 'visible', None) or ()):
            return 1.0
        return m

    def _pet_hit(self, pet, m, mult: float, status=None, chance: float = 0.0,
                 duration: int = 0, *, damage_type=None, knockback: int = 0) -> int:
        """One special-strength blow from a pet: its bite times `mult` of its
        `damage_type` (the special's: fire, cold, holy... meet resistances
        and weaknesses, a bite can split what a bite splits), a push of
        `knockback` tiles away from the pet, then the status at `chance`,
        kill experience and the kill itself. Returns the damage dealt.
        A standard the pet can see lends its rally (_rally_mult)."""
        import random as _rng
        if not m.alive:
            return 0
        pre_max = m.max_hp
        mult = mult * self._rally_mult(pet)
        dealt = m.take_damage(max(1, int(pet.base_damage * mult)),
                              pet_damage_type(damage_type or pet.species.get('damage_type')))
        if m.alive and dealt and knockback:
            self._pet_knockback(pet, m, knockback)
        if (m.alive and status and _rng.random() < chance
                and not (status == 'bleeding' and not getattr(m, 'can_bleed', lambda: True)())):
            # Through hold (see the cone special above).
            m.hold(status, duration)
        if not m.alive:
            for k_msg in pet.gain_xp_from_kill(pre_max, _monster_level(m)):
                self.add_message(k_msg, 'success')
            self._on_monster_killed(m)
        return dealt or 0

    def _pet_knockback(self, pet, m, tiles: int = 1) -> None:
        """Push `m` straight away from the pet, a tile at a time, while the
        next tile is open floor with nobody on it. Bosses, big creatures and
        things that do not move (the sessile, mimics, the Black Knight on
        his bridge) hold their ground."""
        if (getattr(m, 'is_boss', False) or getattr(m, 'stationary', False)
                or getattr(m, 'ai_pattern', '') in ('sessile', 'mimic')
                or tuple(getattr(m, 'footprint', (1, 1)) or (1, 1)) != (1, 1)):
            return
        sx = (m.x > pet.x) - (m.x < pet.x)
        sy = (m.y > pet.y) - (m.y < pet.y)
        if not (sx or sy):
            return
        for _ in range(max(0, int(tiles))):
            nx, ny = m.x + sx, m.y + sy
            if not self._pet_tile_free(nx, ny, pet) or (nx, ny) == (pet.x, pet.y):
                return
            m.x, m.y = nx, ny

    def _foes_beside_hero(self, *, threats_only: bool = False) -> list:
        """Every living foe touching the hero, the toughest first. Friends,
        the unicorn and the people of the encounters are not foes. With
        `threats_only`, a foe that cannot swing at him this turn (asleep,
        held, frozen, feared, charmed: the ones that do not swipe at pets
        either) is not counted (PET-07: Shep's rescue is for a fight), nor
        one at peace: a rescue unbidden breaks none."""
        from geom import chebyshev_distance
        px, py = self.player.x, self.player.y
        foes = [m for m in self.monsters
                if m.alive and not getattr(m, 'is_allied', False)
                and not getattr(m, '_npc_encounter_tag', None)
                and not getattr(m, '_flavor_encounter_tag', None)
                and not getattr(m, '_is_unicorn', False)
                and chebyshev_distance(px, py, m) <= 1
                and not (threats_only and (lore_powers.at_peace(m)
                                           or any(m.has_effect(e) for e in _HELD_FOE_EFFECTS)))]
        foes.sort(key=lambda m: -m.hp)
        return foes

    def _dash_pet_to_hero(self, pet, foe=None) -> None:
        """Carry the pet to the hero's side from wherever it is on the floor,
        onto the free tile beside the hero that also touches `foe` when there
        is one. A pet already there stays put; with no free tile beside the
        hero it leaps in beside the foe instead."""
        from geom import chebyshev_distance
        px, py = self.player.x, self.player.y

        def touches_foe(x, y):
            return foe is None or chebyshev_distance(x, y, foe) <= 1

        if max(abs(pet.x - px), abs(pet.y - py)) <= 1 and touches_foe(pet.x, pet.y):
            return
        spots = [(px + dx, py + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                 if (dx or dy) and self._pet_tile_free(px + dx, py + dy, pet)]
        if spots:
            pet.x, pet.y = min(spots, key=lambda s: (
                not touches_foe(*s), max(abs(s[0] - pet.x), abs(s[1] - pet.y))))
        elif foe is not None:
            self._leap_pet_to(pet, foe.x, foe.y)

    def _shep_rescue(self):
        """He Always Comes: when the hero has fallen to a quarter of his
        health with a foe beside him, Shep streaks in from anywhere on the
        floor and takes the toughest one down (Shep the Legend: all of them,
        then stands guard). Once a floor, reached for the first time.
        Returns the pet that came, which has spent its turn, or None."""
        p = self.player
        if p.is_dead() or p.max_hp <= 0:
            return None
        deepest = int(getattr(p, 'deepest_floor_reached', 1) or 1)
        for pet in self.pets:
            rescue = pet.species.get('rescue') if pet.alive else None
            if not rescue or not pet.rescue_ready(deepest):
                continue
            if p.hp > p.max_hp * float(rescue.get('hp_share', 0.25)):
                return None
            foes = self._foes_beside_hero(threats_only=True)
            if not foes:
                return None
            far = ((pet.x, pet.y) not in self.visible
                   or max(abs(pet.x - p.x), abs(pet.y - p.y)) > 3)
            msg = rescue['far_message'] if far else rescue['near_message']
            self.add_message(msg.replace('{pet}', pet.name), 'success')
            self._dash_pet_to_hero(pet, foes[0])
            pet.spend_rescue(deepest)
            every = pet.stage >= int(rescue.get('all_foes_stage', 99))
            if every and len(foes) > 1:
                self.add_message(rescue['all_message'].replace('{pet}', pet.name), 'success')
            for m in (foes if every else foes[:1]):
                dmg = self._pet_hit(pet, m, float(rescue.get('damage_mult', 1.5)),
                                    rescue.get('status'), float(rescue.get('status_chance', 0)),
                                    int(rescue.get('status_duration', 0)))
                self.add_message(rescue['hit_message'].replace('{pet}', pet.name)
                                 .replace('{foe}', the_name(m, lower=True)).replace('{dmg}', str(dmg)), 'combat')
            turns = int(rescue.get('shield_turns', 0) or 0)
            if every and turns > 0:
                p.add_effect('shielded', turns)
                self.add_message(rescue['guard_message'].replace('{pet}', pet.name)
                                 .replace('{turns}', str(turns)), 'success')
            _snd.play('player_healed')
            self._chron(
                'loss',
                f"Down and surrounded, until {pet.name} came to my rescue.", once='rescue')
            return pet
        return None

    def _do_pet_turns(self):
        """Process pet AI, XP, regen, cooldowns, and monster attacks on pets."""
        if not self.pets:
            return

        # Compute quiz accuracy for pet damage scaling
        total_q = self.correct_answers + self.wrong_answers
        quiz_acc = self.correct_answers / max(1, total_q)

        # Shep's rescue comes first: the monsters have just had their turn,
        # so a hero they have knocked to a quarter of his health is saved
        # before they swing again. The rescue is that pet's turn.
        rescuer = self._shep_rescue()

        for pet in self.pets:
            if self._hero_fell():
                return
            if not pet.alive:
                continue

            # Pet AI turn
            # (escorts are bodies too: a pet never steps onto one, PET-05)
            # (the Bococho under her rider takes no turn of her own: game_riding.py)
            # It fights beside the hero, by what he can see (pet_tactics.py).
            result = (None if pet is rescuer or getattr(pet, 'ridden', False) else
                      pet.take_turn(self.player, self.dungeon, self.monsters,
                                    list(self.pets) + self._escorts_here(), self.ground_items,
                                    visible=getattr(self, 'visible', None), quiz_acc=quiz_acc))
            if result:
                action = result[0] if isinstance(result, tuple) else None
                # Unicorn pet returns ('unicorn_actions', [...]) instead of combat
                if action == 'unicorn_actions':
                    for msg in result[1]:
                        if msg[0] == 'heal':
                            self.add_message(f"The unicorn's horn glows softly — you heal {msg[1]} HP.", 'success')
                        elif msg[0] == 'cleanse':
                            self.add_message(f"The unicorn purifies you — {msg[1]} removed!", 'success')
                        elif msg[0] == 'trap':
                            self.add_message("The unicorn stamps nervously — trap sensed nearby!", 'warning')
                    continue
                target = result[1] if len(result) > 1 else None
                if action == 'attack' and target.alive:
                    dmg = pet.get_attack_damage(quiz_acc)
                    # A standard in sight rallies it (Joan of Arc's: _rally_mult).
                    _rally = self._rally_mult(pet)
                    if _rally > 1.0:
                        dmg = max(1, int(round(dmg * _rally)))
                    pre_max = target.max_hp
                    # Named as the hero sees it, before the bite springs a
                    # lurker (bug bash 5 MON-04, PET-03, INT-05).
                    _foe = the_name(target, lower=True)
                    # A drawing bites as its subject's first attack does
                    # (SketchedPet.bite_type: Manifest), so a weakness or a
                    # resistance of what it bites applies; every other pet's
                    # plain bite is physical, as before (and so is a sketch
                    # pickled before its bite had a type).
                    # One who answered a horn strikes as his own first
                    # attack does (horns.CalledAlly: monsters.json).
                    _btype = (getattr(pet, 'bite_type', 'physical') or 'physical'
                              if getattr(pet, 'is_sketch', False) or getattr(pet, 'is_called', False)
                              else 'physical')
                    actual = target.take_damage(dmg, _btype)
                    # Bitten, it turns on the pet for a while (_monster_swipes).
                    target._pet_aggro = (id(pet), getattr(self, 'turn_count', 0))
                    if getattr(pet, 'is_dad', False):
                        self.add_message(
                            f"Dad punched {_foe} in the face for {actual} damage!",
                            'success')
                    else:
                        self.add_message(
                            f"{pet.name} attacks {_foe}! ({actual} damage)", 'combat')
                    if not target.alive:
                        for k_msg in pet.gain_xp_from_kill(pre_max, _monster_level(target)):
                            self.add_message(k_msg, 'success')
                        self._on_monster_killed(target)

            # Passive XP (slow trickle, every 3rd turn) + regen + cooldown
            for msg in pet.gain_xp_passive():
                self.add_message(msg, 'success')
            # Trainer's Cap: pet_regen_bonus from head armor
            _prb = 0
            _head = self.player.armor_slots[0] if self.player.armor_slots else None
            if _head:
                _prb = getattr(_head, 'pet_regen_bonus', 0)
            pet.tick_regen(bonus=_prb)
            pet.tick_cooldown()
            # A support companion's mana while near (the Mooble's Bobble Glow).
            if hasattr(pet, 'mana_gift'):
                self._mooble_gift_said(pet, pet.mana_gift(self.player))

            # Temporary pet duration ticks
            if getattr(pet, 'is_dad', False) and pet.alive and getattr(pet, 'song_id', None):
                # His song decides (game_songs._song_frame sees him off when it
                # ends); a song that is no longer playing takes him with it.
                _now = songs_active_id(self.player)
                if _now != pet.song_id:
                    pet.alive = False
                    self.add_message(
                        "Dad smiles at you and fades away. He believes in you!", 'success')
            elif getattr(pet, 'is_dad', False) and pet.alive:
                if pet.tick_duration():
                    self.add_message(
                        "Dad smiles at you and fades away. He believes in you!", 'success')
            elif getattr(pet, 'is_sketch', False) and pet.alive:
                if pet.tick_duration():
                    self.add_message(
                        f"The Sketched {pet.monster_name} shimmers, fades, and dissolves "
                        f"back into the pages of the sketchbook.", 'info')
            elif getattr(pet, 'is_called', False) and pet.alive:
                # One who answered a horn: his stay (game_horns.py).
                if pet.tick_duration():
                    self._horn_ally_leaves(pet)

        if self._hero_fell():
            return
        # Monsters attack adjacent pets (each monster can swipe at one pet per turn)
        self._monster_swipes(self.pets)
        # A pet the blows have left badly hurt cries for help.
        self._pet_cries()

    def _pet_cries(self):
        """A companion whose health has fallen to its nature's share, with a
        foe near it, cries for help: one line a bout of danger
        (pet_tactics.cry_step, data/pet_tactics.json 'cry'), in its own voice.
        Out of the hero's sight it says where the cry came from; too far off,
        or with wax in his ears, it is not heard."""
        import counters as _counters
        import pet_tactics as _pt
        from geom import chebyshev_distance
        from pet_system import can_swing, pet_foe
        cry = _pt.rules().get('cry') or {}
        reach = int(_pt.rules().get('danger_reach', 2) or 2)
        px, py = self.player.x, self.player.y
        visible = getattr(self, 'visible', None) or ()
        for pet in self.pets:
            if not getattr(pet, 'alive', False) or getattr(pet, 'is_unicorn', False):
                continue
            nat = _pt.nature(pet)
            danger = any(pet_foe(m) and can_swing(m) and chebyshev_distance(pet.x, pet.y, m) <= reach
                         for m in self.monsters)
            share = pet.hp / max(1, pet.max_hp)
            said, bout, calm = _pt.cry_step(pet.__dict__.get('_cry_bout', False),
                                            pet.__dict__.get('_cry_calm', 0), share, danger, nat)
            pet._cry_bout, pet._cry_calm = bout, calm
            if not said:
                continue
            seen = (pet.x, pet.y) in visible
            if not seen and (_counters.deafened(self.player)
                             or max(abs(pet.x - px), abs(pet.y - py)) > int(cry.get('hear_range', 30))):
                continue
            # By the name the hero calls it: "Ember", "Shep", else its own.
            from pet_system import has_own_name
            name = getattr(pet, 'nickname', '') or pet.name
            if not getattr(pet, 'nickname', '') and has_own_name(getattr(pet, 'species', None) or {}):
                name = pet.call_name
            self.add_message(_pt.cry_line(
                name, _pt.voice(pet), pet.pronouns()[0], seen=seen,
                place=_pt.place_word(self._in_a_room(pet.x, pet.y)),
                direction='' if seen else self._compass_word(pet.x - px, pet.y - py)), 'warning')

    def _in_a_room(self, x: int, y: int) -> bool:
        """(x, y) lies inside one of the floor's rooms (not a corridor)."""
        for r in getattr(self.dungeon, 'rooms', None) or ():
            try:
                if r.x < x < r.x + r.width - 1 and r.y < y < r.y + r.height - 1:
                    return True
            except (AttributeError, TypeError):
                continue
        return False

    def _monster_swipes(self, targets, *, escorts: bool = False):
        """Each monster beside one of ``targets`` swipes at it once, for half
        its first attack's dice. Pets take this from _do_pet_turns; escorts
        (escort_system) take it in their own pass, so they are attacked even
        when the hero has no pet (DEEDS_KARMA_DESIGN 6.2). An escort's armour
        class is a to-hit roll against the monster's THAC0; a pet is always
        hit. Returns the targets slain this pass, with their killers."""
        slain = []
        # One swipe per monster per turn, shared by the pet pass and the
        # escort pass: a monster beside a pet and an escort picks one (PET-06).
        _turn = getattr(self, 'turn_count', 0)
        _done = getattr(self, '_swiped_this_turn', None)
        if not _done or _done[0] != _turn:
            _done = self._swiped_this_turn = (_turn, set())
        swiped = _done[1]
        # C13: while time is stopped, ordinary monsters are held here too (as
        # in _do_monster_turns); named foes are not.
        _ts_pets = self.player.has_effect('time_stopped')
        for m in self.monsters:
            if not m.alive or id(m) in swiped:
                continue
            if _ts_pets and not m._is_named_foe():
                continue
            # A sleeping or held monster, a friend, or something with no
            # attack does not bite: the Lost Girl could kill a pet.
            if (not getattr(m, 'attacks', None) or getattr(m, 'is_allied', False)
                    or getattr(m, '_npc_encounter_tag', None)
                    or getattr(m, '_flavor_encounter_tag', None)
                    or getattr(m, '_is_unicorn', False)
                    # one that yielded strikes no one again (src/morale.py)
                    or m.__dict__.get('_yielded')
                    # nor one fed, answered or waiting for an answer, nor one
                    # stopped for gold (src/lore_powers.py)
                    or lore_powers.holds_fire(m) or lore_powers.gathering(m)
                    # one wrapped round the hero has no blow to spare (holds.py)
                    or m.__dict__.get('_holding')
                    # the stalking coward (Old Nickel) strikes no pet until
                    # he has been in a fight
                    or (getattr(m, 'ai_pattern', '') == 'stalker_coward'
                        and not getattr(m, '_provoked', False))
                    or any(m.has_effect(e) for e in ('sleeping', 'paralyzed', 'stunned', 'frozen',
                                                     'feared', 'charmed'))):
                continue
            # A creature that chose a hurt pet (the Tactical Mind's focus)
            # strikes that one first, with its whole blow.
            _focus = tactical_mind.focus_of(m) if not escorts else None
            for pet in sorted(targets, key=lambda p: id(p) != _focus):
                if not pet.alive:
                    continue
                # Unicorn pet design contract: enemies do not target her in melee
                # (AoE/traps can still hit, but adjacent monsters ignore her).
                if getattr(pet, 'is_unicorn', False):
                    continue
                if max(abs(m.x - pet.x), abs(m.y - pet.y)) <= 1:
                    swiped.add(id(m))
                    # A lurker that bites gives itself away (bug bash 5
                    # PET-04: any blow, either way, springs it).
                    if m.spring():
                        self._say_springs()
                    _killer = the_name(m, lower=True)
                    if escorts:
                        to_hit = int(getattr(m, 'thac0', 20)) - int(getattr(pet, 'ac', 0) or 0)
                        if random.randint(1, 20) < to_hit:
                            break         # a miss is still this monster's swipe
                    # A monster beside the hero has struck him this turn, and
                    # only swipes at the pet for half its first attack; so
                    # does one that shot or cast at him from afar this turn
                    # (a slinger beside a pet had its sling at the hero AND a
                    # whole blow at the pet: play-test 2026-11-22, "he just
                    # seems to soak damage"). One that has not struck him,
                    # or that the pet has just bitten, gives the pet a real
                    # blow: a whole attack of its own (playtest 2026-10-24:
                    # "do monsters target pets at all?").
                    from dice import roll as _dice_roll
                    _aggro = getattr(m, '_pet_aggro', None)
                    full = (not escorts and (
                        not (m._adjacent_to(self.player)
                             or m.__dict__.get('_struck_hero_turn') == _turn)
                        or _focus == id(pet)
                        or (_aggro and _aggro[0] == id(pet) and _turn - _aggro[1] <= 2)))
                    if full:
                        _atk = random.choice(m.attacks)
                        pet_dmg = max(1, _dice_roll(_atk['damage']))
                    else:
                        _atk = m.attacks[0] if m.attacks else {}
                        pet_dmg = max(1, _dice_roll(m.attacks[0]['damage']) // 2) if m.attacks else 1
                    # A pet's line weakness (pet_system.harm_taken): cold on
                    # a fire lizard, but not on the Emberpup in his leaf cloak.
                    _pet_weak = False
                    if not escorts:
                        from pet_system import harm_taken as _harm_taken
                        pet_dmg, _pet_weak = _harm_taken(pet, pet_dmg, (_atk or {}).get('type'))
                    # Leggings of Enkidu (wild_friend): pets take less damage
                    # — "the wild man stands beside his friend." Mathematically
                    # equivalent to a max-HP buff without touching the curve.
                    try:
                        from armor_procs import proc_value
                        _wf = float(proc_value(self.player, 'wild_friend') or 0.0)
                        if _wf > 0 and not escorts:
                            pet_dmg = max(1, int(pet_dmg * (1.0 - _wf)))
                    except ImportError:
                        pass
                    pet.take_damage(pet_dmg)
                    _seen = (pet.x, pet.y) in getattr(self, 'visible', ())
                    # What the hero sees strike it: a foe in the dark beside a
                    # pet in his light is "something" (2026-11-22).
                    _by = striker_name(self, m)
                    _killer = striker_name(self, m, lower=True)
                    if escorts and pet.alive and _seen:
                        self.add_message(f"{_by} strikes {pet.name}. ({pet_dmg} damage)", 'danger')
                    elif pet.alive and _seen:
                        # A pet's wounds were silent, so pets looked untouchable.
                        self.add_message(f"{_by} {'hits' if full else 'clips'} "
                                         f"{pet.name}. ({pet_dmg} damage)"
                                         + (" The cold bites deep." if _pet_weak else ''), 'warning')
                    if not pet.alive:
                        slain.append((pet, m))
                        if escorts:
                            pass          # the escort's own ending says it
                        elif getattr(pet, 'is_sketch', False):
                            self.add_message(
                                f"The Sketched {pet.monster_name} shatters into "
                                f"fragments of ink and vanishes!", 'danger')
                        else:
                            self.add_message(f"{pet.name} has been slain by {_killer}!", 'danger')
                    break  # one pet swipe per monster per turn
        return slain


def striker_name(game, m, lower: bool = False) -> str:
    """A creature as the hero sees it strike: by its name in his sight,
    "something unseen" when invisible (the_name), "something" when it
    stands in the dark (2026-11-22)."""
    name = the_name(m, lower=lower)
    if name.lower().startswith('something'):
        return name
    sees = getattr(game, '_sees_monster', None)
    if sees is not None:
        seen = sees(m)
    else:
        seen = (m.x, m.y) in (getattr(game, 'visible', None) or ())
    if seen:
        return name
    return 'something' if lower else 'Something'


def songs_active_id(player):
    """The id of the song playing for the hero (songs.py), or None."""
    import songs
    st = songs.active(player)
    return st['id'] if st else None

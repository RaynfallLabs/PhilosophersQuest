"""Game's magic-related action handlers, extracted from main.py (Phase 7).

This module defines :class:`MagicMixin`, which the real ``Game`` class
inherits alongside :class:`game_render.RenderMixin`,
:class:`game_menus.MenuMixin`, :class:`game_input.InputMixin`, and
:class:`game_encounters.EncountersMixin`.  The mixin owns:

  * Spell casting (learned spells via MP, science threshold=1 quiz):
    ``_invoke_spell``, ``_start_spell_quiz``, ``_spell_damage``, and the
    large dispatcher ``_apply_spell_effect``.
  * Scroll reading (grammar threshold quiz): ``_read_scroll`` and the
    large dispatcher ``_apply_scroll_effect``.
  * Spellbook learning, including the Necronomicon's stateful multi-question
    flow: ``_learn_from_spellbook``, ``_necronomicon_quiz``,
    ``_necro_ask_next``, ``_necro_answer``, ``_necro_update``,
    ``_necro_complete``, plus the side-effect spawns
    ``_spawn_necronomicon_undead``, ``_spawn_npc_deadite``, and
    ``_summon_undead_pets`` used by Army-of-Darkness.
  * Wand zapping (science threshold quiz): ``_invoke_wand``,
    ``_apply_wand_effect``, plus damage/duration scaling helpers
    ``_wand_tier_damage`` and ``_wand_tier_duration``.  ``_boss_resist_cc``
    is also magic-only and moves here.
  * Identification (philosophy threshold quiz): ``_identify_item``,
    ``_auto_identify_all`` (Philosopher's Stone), ``_propagate_identification``.
  * Recall Lore (trivia escalator-chain quiz): ``_start_recall_lore`` and
    ``_resolve_recall_lore``.

The corresponding render code (``_draw_spell_menu``, ``_draw_scroll_menu``,
``_draw_wand_menu``, ``_draw_identify_menu``) lives in RenderMixin, menu
input handlers (``_open_spell_menu``/``_spell_menu_input`` etc.) live in
MenuMixin, and the Necronomicon answer keypress is dispatched from
InputMixin.  MRO resolves all cross-mixin ``self._foo()`` calls.

``_int_scaled_damage`` stays on ``Game`` itself because it is also called
outside magic methods (Stuffie fire breath in main.py and elder_scream
power in MenuMixin); leaving it on Game keeps the dependency arrow
pointing the same direction as the other helpers.  Class-level constant
``_SCROLL_TABS`` stays on Game because MenuMixin and RenderMixin read it
directly.
"""
from __future__ import annotations
from naming import quantity, turns_span
from status_effects import turns_now
from monster import the_name, pronouns, kind_of_corpse

import random
from typing import TYPE_CHECKING

import pygame

import grave_rot
import sound_system as _snd
from floor_curve import mend as _mend, wound as _wound

# Shares of the target's own health (floor_curve.wound), not floor multipliers.
MORTAR_BLAST_SHARE = 0.25     # Baba Yaga's mortar, everything in sight
DEATH_WORD_BASE = 0.25        # Power Word Kill slays what is at or below this share of
DEATH_WORD_PER_INT = 0.01     # its health, plus this per point of Intelligence,
DEATH_WORD_CAP = 0.60         # up to this
DEATH_WORD_STAGGER = 0.30     # what a named foe loses instead (a tenth of it lands)
EARTH_SHARE = (0.12, 0.20, 0.30, 0.42, 0.55)    # scroll of earth, by tier

# What a summoning calls up is decided by the spell, not by where it is cast.
SUMMON_GUARDIAN_LEVEL = 45    # Summon Guardian (a tier-3 spell)
GATE_ALLY_LEVEL = 85          # Gate (tier 5)
DEADITE_LEVEL = 30            # each thrall of the Army of Darkness


def _monster_defn(kind: str) -> dict:
    """A monster's definition from data/monsters.json, with its id."""
    import json
    from paths import data_path
    with open(data_path('data', 'monsters.json'), encoding='utf-8') as f:
        return {**json.load(f)[kind], 'id': kind}

# Least a healing wand, spell or scroll restores, as a share of max HP (the
# written dice still apply when they are more). By spell tier / scroll tier.
WAND_HEAL_SHARE = 0.15
WAND_EXTRA_HEAL_SHARE = 0.30
SPELL_HEAL_SHARE = {1: 0.10, 2: 0.18, 3: 0.30, 4: 0.45, 5: 0.45}
SCROLL_HEAL_SHARE = (0.12, 0.18, 0.25, 0.32, 0.40)
from game_helpers import wand_tier_duration
from game_states import (
    STATE_PLAYER, STATE_QUIZ,
    STATE_TARGET, STATE_LORE,
    STATE_HINT, STATE_IDENTIFY_MENU,
)
from items import Container
from quiz_engine import QuizMode, QuizState
from spells import LEARNABLE_SPELLS
from geom import monster_at_tile
from game_wards import MagicWardsMixin

if TYPE_CHECKING:
    from items import Scroll, Spellbook, Wand


# Chain combat v2 (2026-09-07): after monster HP was rebased upward and weapon
# chain damage went polynomial, the old flat spell/wand output felt like an
# afterthought. Per-tier multipliers here bring magic back into line with a
# chain-5-ish weapon hit at the same tier. Bigger boost on low tiers (where the
# gap was worst); modest boost on T5 (where 10d10 was already respectable).
# (History: this table was once shared by spells and wands with +10% per point
# of INT on top. Spells use MAGIC_TIER_MULT, wands WAND_TIER_MULT, below.)
# 2026-10-05: ordinary monster HP was re-sized x2 (floor 1) to x9 (floor 100)
# when weapons gained a damage step per tier (since 2026-11-12 the weapon curve,
# tools/balance/weapon_curve.py, carries it). Magic follows by tier, or a
# deep wand would tickle: the old figures x 2 / 3.5 / 5.5 / 7.5 / 8.5.
# 2026-10-06 (REBALANCE_MASTER_PLAN.md, decision D2): one cast for one
# science question, with no clock, was landing 0.9 to 1.6 weapon attacks
# (floor_curve.one_attack) from a plain character and up to 2.4 from an
# Intelligence build; wands up to 3. D2 held every cast under a weapon
# attack. Spells were 6.0 / 8.75 / 11.0 / 13.0 / 12.75, shared by wands.
# 2026-11-12: the weapon curve (tools/balance/weapon_curve.py) grew one
# attack x1.5 to x1.8 from floor 40 down and each tier followed it: spells
# 2.6 / 4.9 / 5.8 / 7.9 / 10.5 became 2.6 / 5.15 / 8.6 / 12.8 / 15.7, wands
# 1.9 / 3.7 / 5.6 / 6.8 / 8.0 became the table below.
# 2026-11-13 (winning-build plan 3.6, Brandon's decision 5): magic is a
# STYLE, not a replacement for maths. Maths stays the backbone: every cast
# is still one science question (wrong is a fizzle), the mana bar holds a
# few casts, metal body armour taxes them (Player.spell_mp_cost) and a
# caster still finishes the fight with a weapon. Magic is the toolkit that
# exploits elements and controls the fight: the best single-target spell of
# each tier lands about ONE weapon chain on a floor typical of its tier for
# an ordinary character (about 1.25 for an Intelligence build), so the right
# element on a x2 weakness is a two-chain blow. Tiers 1, 2, 3 and 5 are set
# by their best bolt (Spark, Lightning Bolt, Smite, Disintegrate); tier 4
# has none, so it rose by the ruling's 1 / 0.7 and its area spells keep
# their place under a chain. A tier's spells move together, so the order
# inside each family holds; the touch spells' dice were trimmed so they keep
# only a small edge for laying hands on. Wands did not move: a charge is
# still about 0.85 (tools/balance/magic_audit.py prints it all, and
# tests/test_magic_role.py holds the bands).
MAGIC_TIER_MULT = {1: 4.35, 2: 7.5, 3: 14.0, 4: 18.3, 5: 27.2}
WAND_TIER_MULT = {1: 1.9, 2: 3.45, 3: 8.2, 4: 11.2, 5: 11.7}

# What Intelligence does for magic: more casts (max MP is 10 + INT, and a
# deeper quiet to meditate in: floor_curve.meditation_share), and effects
# that last longer (and a wider Light). It never lengthens how far
# an aimed spell goes (spells.SPELL_REACH). It adds a little to damage
# and healing, never the +10% a point it used to (INT 36 was x4.6).
INT_DAMAGE_PER_POINT = 0.015
INT_DAMAGE_CAP = 1.4
INT_REACH_PER_POINT = 0.03
INT_REACH_CAP = 1.75


def int_damage_factor(intelligence: int) -> float:
    """Multiplier on spell and wand dice from Intelligence (2.0 at INT 10,
    which is what the old `1 + INT * 0.1` gave there; 2.8 at most)."""
    step = 1.0 + (int(intelligence) - 10) * INT_DAMAGE_PER_POINT
    return 2.0 * max(0.7, min(INT_DAMAGE_CAP, step))


def int_reach(intelligence: int) -> float:
    """Multiplier on how long a spell's effect lasts and how far it reaches
    (1.0 at INT 10, +3% a point, x1.75 at most; named foes keep their own
    cap on control, monster.NAMED_FOE_CONTROL_CAP)."""
    return max(0.85, min(INT_REACH_CAP, 1.0 + (int(intelligence) - 10) * INT_REACH_PER_POINT))
# Healing spells keep the earlier figures: the player's hit points did not
# grow with the monsters'.
HEAL_TIER_MULT = {1: 3.0, 2: 2.5, 3: 2.0, 4: 1.75, 5: 1.5}


def _is_named_def(defn: dict) -> bool:
    """A monster definition that polymorph must never produce: bosses,
    mini-bosses, seal demons and anything placed by script. Eight legends
    (Tiamat, Asmodeus, Surtur...) could be made by a wand, each with a
    trophy corpse, a reward scroll and thousands in gold."""
    return bool(defn.get('is_boss') or defn.get('is_mini_boss')
                or defn.get('is_seal_demon')
                or float(defn.get('peak_weight', 1) or 0) <= 0)


def _polymorph_swap(game, target, new_m) -> str:
    """Put the new body `new_m` in `target`'s place and return the message.

    The one rule for both polymorph paths (the wand and the spell; bug bash 5
    MON-02): the new shape saw the magic, so it is aware (it never hides or
    poses as a chest or a stair), and a thief keeps its haul, so the hero can
    still win it back."""
    from unseen import unseen as _hidden
    old = the_name(target)
    new_m._aware = True
    new_m.stolen_gold = int(getattr(target, 'stolen_gold', 0) or 0)
    new_m.stolen_items = list(target.__dict__.get('stolen_items') or ())
    target.stolen_gold = 0
    target.__dict__['stolen_items'] = []
    # And who it is: what it ate of his mind is still in it (mind_theft.py).
    _tok = target.__dict__.pop('_effect_token', None)
    if _tok:
        new_m.__dict__['_effect_token'] = _tok
    idx = game.monsters.index(target)
    game.monsters[idx] = new_m
    falls = getattr(game, '_ai_summons_fall', None)
    if callable(falls):
        falls(target)           # an Overseer no more: its workers fall still
    if _hidden(new_m, game.player):
        new_m._unseen = True
        return f"{old} warps and vanishes from sight!"
    return f"{old} warps into {game._a_or_an(new_m.name)}!"


def _hero_sees(game, m) -> bool:
    """Can the hero see `m`? (Game._sees_monster; a bare test stand-in that
    lacks it counts every creature in sight.)"""
    sees = getattr(game, '_sees_monster', None)
    if sees is None:
        return bool(getattr(m, 'alive', False)) and (m.x, m.y) in (getattr(game, 'visible', None) or ())
    return sees(m)


def _spring_at(game, m) -> bool:
    """A wand or a spell reaches `m`: a lurker springs (Game._spring_lurker)."""
    spring = getattr(game, '_spring_lurker', None)
    if spring is not None:
        return spring(m)
    fn = getattr(m, 'spring', None)
    return bool(fn and fn())


def _turned_tail(fled: int, struck: int, all_flee: str) -> str:
    """The end of a Turn Undead line: `all_flee` when every undead struck
    turned and ran, how many did when only some did (what cannot be
    frightened stands: status_immune), else a plain stop."""
    if struck and fled >= struck:
        return all_flee
    if fled:
        return f", and {fled} of them flee{'s' if fled == 1 else ''}!"
    return "!"


def _is_big_foe(m) -> bool:
    """Bosses, mini-bosses, seal demons, and anything with more than twice
    the HP an ordinary monster of its floor has, shrug off instant-kill and
    banish effects.

    The size test used to be a flat `max_hp > 500`. After monster HP was
    scaled to depth that made EVERY ordinary monster past floor 70 a "big
    foe", so the tier-5 charm, fear, polymorph and death wands and the
    extinction scrolls did nothing on the floors they are found on. And the
    named test used to be `is_boss` alone, which left the early mini-bosses
    open to one death ray."""
    if (getattr(m, 'is_boss', False) or getattr(m, 'is_mini_boss', False)
            or getattr(m, 'is_seal_demon', False)):
        return True
    # The cow, the unicorn and encounter NPCs stand among the monsters. No
    # kill-everything effect may take them: one scroll could end a quest.
    if (getattr(m, '_npc_encounter_tag', None) or getattr(m, '_flavor_encounter_tag', None)
            or getattr(m, '_is_unicorn', False)):
        return True
    # The Black Knight: no polymorph, charm or fear moves him off his bridge,
    # and an instant kill is a heavy blow, which takes one limb (his own rule).
    if getattr(m, 'is_black_knight', False):
        return True
    from floor_curve import target_hp
    floor = int(getattr(m, 'peak_floor', 0) or getattr(m, 'min_level', 1) or 1)
    return m.max_hp > max(60, 2.0 * target_hp(floor))


def _resists_polymorph(m) -> bool:
    """Polymorph's test: the big foes, and the Stray Kids' zombie band. A
    member turned into some ordinary creature left the band for good, and
    the last one standing turned so left the stage "cleared" with no photo,
    which only the last member's death drops (bug bash WB-C06)."""
    import stray_kids
    return _is_big_foe(m) or stray_kids.is_zombie(m)


def _is_undead(m) -> bool:
    """Turn Undead's test: the monster's 'undead' tag (the same tag
    Monster.resists_control and the Helm of Darkness read). It used to look
    for words in the monster's id: the wand missed 53 tagged undead (the
    jiangshi, the specter, the nosferatu...) and both the wand and the spell
    turned a bone golem, a death dog and a death beetle. Every member of the
    three undead families carries the tag except the ker, a Greek death
    spirit tagged an outsider, which the words never matched either."""
    return 'undead' in (getattr(m, 'tags', None) or ())


def _big_foe_bite(m, fraction: float, level: int) -> int:
    """Damage for an effect that takes a FRACTION of a monster's max HP.

    Against an ordinary monster the fraction stands. Against a big foe it is
    capped at about one strong weapon hit for the floor: death ray used to
    take half of any boss's HP per charge (2,140 from Abaddon; two charges
    killed him from full), disintegrate a third, the annihilation spell a
    quarter of every boss in sight.
    """
    raw = max(1, int(m.max_hp * fraction))
    if not _is_big_foe(m):
        return raw
    from floor_curve import target_hp
    level = max(1, min(100, int(level or 1)))
    return max(1, min(raw, int(0.5 * target_hp(level))))


def _the_less(name: str) -> str:
    """A name without its own leading article, for a sentence that supplies
    one ("It is the The Seamless Tunic")."""
    for art in ('a ', 'an ', 'the '):
        if name.lower().startswith(art):
            return name[len(art):]
    return name


class MagicMixin(MagicWardsMixin):
    """Spell, scroll, spellbook, wand, identification, and recall-lore actions.

    Class-level state (``_NECRONOMICON_QUESTIONS``,
    and the staticmethod alias ``_wand_tier_duration``) lives on the mixin
    so it stays co-located with the methods that consume it.
    """

    # ------------------------------------------------------------------
    # Recall Lore (trivia escalator chain quiz)
    # ------------------------------------------------------------------

    def _start_recall_lore(self):
        """Begin a Recall Lore session -- escalator chain trivia quiz. Cooldown-gated.

        Recall Lore looks at nothing around the hero and is about no creature
        (Brandon, 2026-11-14): the chain decides only how deep the random hint
        that comes back is (data/hints.json, tiers 1 to 5). Learning a kind is
        the corpse study's work, and the Wand of Probing's."""
        if self.player.recall_lore_cooldown > 0:
            self.add_message(
                f"Your mind needs rest before recalling more lore. "
                f"({quantity(self.player.recall_lore_cooldown, 'turn')} remain)", 'warning'
            )
            return
        if not self._gate('work'):
            return
        self.add_message("You close your eyes and search your memory...", 'info')
        self.quiz_title = "RECALL LORE  --  TRIVIA"
        self.state = STATE_QUIZ

        def on_complete(result):
            chain = result.score
            self._resolve_recall_lore(chain)
            self.state = STATE_HINT
            _qs_lore = getattr(self, 'quirk_system', None)
            if _qs_lore:
                _qs_lore.on_recall_lore()
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='escalator_chain',
            subject='trivia',
            tier=1,
            callback=on_complete,
            max_chain=5,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('trivia'),
            base_seconds=self.player.get_quiz_timer('trivia'),
        )

    def _resolve_recall_lore(self, chain: int):
        """A random hint of the chain's tier (data/hints.json), shown on the
        Recall Lore card and kept in the Lore Hints journal. Set cooldown."""
        import json as _json
        import random as _rng

        # Cooldown: longer for better knowledge (takes time to absorb)
        if chain == 0:
            self.player.recall_lore_cooldown = 40
            self.add_message("Your thoughts scatter. Nothing surfaces.", 'warning')
            self._lore_hint_text = None
            return

        self.player.recall_lore_cooldown = 50 + chain * 15   # 65 .. 125 turns
        if getattr(self.player, 'quirk_progress', {}).get('norns_active'):
            self.player.recall_lore_cooldown = max(5, self.player.recall_lore_cooldown // 2)

        from paths import data_path
        hints_path = data_path('data', 'hints.json')
        try:
            with open(hints_path, encoding='utf-8') as f:
                all_hints = _json.load(f)
        except Exception:
            self.add_message("A lore scroll crumbles in your memory.", 'warning')
            self._lore_hint_text = None
            return

        tier_key = str(min(chain, 5))
        pool = all_hints.get(tier_key, [])
        if not pool:
            self.add_message("Nothing comes to mind.", 'info')
            self._lore_hint_text = None
            return

        hint = _rng.choice(pool)
        self._lore_hint_text = hint
        self._lore_hint_chain = chain
        # Save to lore hints journal (avoid duplicates)
        if hint not in self._recalled_hints:
            self._recalled_hints.append(hint)

    # ------------------------------------------------------------------
    # Wand menu  (u key -- science quiz)
    # ------------------------------------------------------------------

    def _invoke_wand(self, wand: 'Wand'):
        # An empty wand only crumbles, and a lamp that already burns keeps
        # its charge: neither is a zap to fumble.
        _tool = wand.id in ('philosophers_wrench', 'flux_capacitor')
        _held = bool(wand.effect == 'light' and self.player.status_effects.get('light', 0) == -1
                     and (getattr(wand, 'identified', False) or wand.id in self.player.known_item_ids))
        if not self._gate('wand' if _tool or wand.charges > 0 else 'work', item=wand,
                          possible=lambda: _tool or not _held):
            return
        # Philosopher's Wrench: no quiz -- it's a tool, not magic
        if wand.id == 'philosophers_wrench':
            wand.identified = True
            self.player.known_item_ids.add(wand.id)
            self._use_philosophers_wrench()
            self._advance_turn()
            return

        # Flux Capacitor: no quiz -- it's a gift from the universe
        if wand.id == 'flux_capacitor':
            wand.charges -= 1
            self.player.add_effect('time_stopped', 10)
            self.add_message("The Flux Capacitor ignites! Time freezes around you -- 10 turns!", 'success')
            if wand.charges <= 0:
                self.add_message("The Flux Capacitor burns out in a shower of sparks.", 'warning')
                self.player.remove_from_inventory(wand)
            self._advance_turn()
            return

        if wand.charges <= 0:
            self.add_message("The wand is empty -- it crumbles to dust.", 'warning')
            self.player.remove_from_inventory(wand)
            self._advance_turn()
            return

        if (wand.effect == 'light' and self.player.status_effects.get('light', 0) == -1
                and (getattr(wand, 'identified', False) or wand.id in self.player.known_item_ids)):
            # A story's lamp burns: a known wand of light keeps its charge.
            # (One not known is zapped all the same: that is how it is learnt.)
            import lights
            self.add_message(lights.line('spell_held'), 'info')
            self.state = STATE_PLAYER
            return

        # Combat wands: open targeting cursor first (like ranged weapons)
        _TARGETED_EFFECTS = {
            'sleep_monster', 'slow_monster', 'confuse_monster', 'paralyze_monster',
            'blind_monster', 'stoning', 'fire_bolt', 'cold_bolt', 'lightning_bolt',
            'acid_spray', 'magic_missile', 'striking', 'death_ray', 'cancellation',
            'polymorph_monster', 'fear_monster', 'charm_monster', 'poison_monster',
            'disease_monster', 'curse_monster', 'teleport_monster', 'drain_life',
            'disintegrate', 'weaken_monster', 'drain_magic', 'dispel_magic',
            'unstring_monster',
        }
        if wand.effect in _TARGETED_EFFECTS:
            self._pending_wand = wand
            self._wand_targeting = True
            self._melee_targeting = False
            self._throw_targeting = False
            self._observe_targeting = False
            px, py = self.player.x, self.player.y
            import holds                  # (aim at anything: the gate says why not)
            candidates = [
                m for m in holds.strikable(self.player, self.monsters, spare=False)
                if m.alive and (m.x, m.y) in self.visible
            ]
            candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))
            self._target_candidates = candidates
            candidates = self._target_candidates     # what the list really offers: the cursor opens there
            self._target_idx = 0
            if candidates:
                self.target_cursor_x = candidates[0].x
                self.target_cursor_y = candidates[0].y
            else:
                self.target_cursor_x = px
                self.target_cursor_y = py
            self.state = STATE_TARGET
            self.add_message(
                "Aim wand -- arrow keys to target, TAB to cycle, ENTER to fire, ESC to cancel.",
                'info'
            )
            return

        display = self._bare_name(wand)
        self.quiz_title = f"INVOKING {display.upper()}  --  SCIENCE"
        self.state = STATE_QUIZ
        _was_identified_before = getattr(wand, 'identified', False) or \
            wand.id in self.player.known_item_ids

        def on_complete(result):
            self.state = STATE_PLAYER
            wand.identified = True
            self.player.known_item_ids.add(wand.id)
            self._seeker_event('wand_zapped', wand=wand.id)
            _qs_wand = getattr(self, 'quirk_system', None)
            if _qs_wand:
                _qs_wand.on_wand_zapped(wand.id, was_identified=_was_identified_before)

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

            # Cursed misfire (3% chance on TOP of the fail-consumes-charge rule)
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
            self._mm_acting(self._apply_wand_effect, wand)     # (a hostile act ends sanctuary)
            if wand.charges <= 0:
                self.add_message("The wand crumbles to dust -- it is spent.", 'warning')
                self.player.remove_from_inventory(wand)
            else:
                self.add_message(
                    f"({wand.charges}/{wand.max_charges} charges remain)", 'info'
                )
            self._advance_turn()

        # v2.11.0: All wands use threshold=1 (single science question at the
        # wand's authoritative tier). Power is baked into the wand's tier.
        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='science',
            tier=getattr(wand, 'tier', wand.quiz_tier),
            callback=on_complete,
            threshold=1,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('science'),
            base_seconds=self.player.get_quiz_timer('science'),
        )

    def _boss_resist_cc(self, target, duration: int) -> tuple:
        """Boss CC resistance: 50% chance to resist; if it lands, half duration.
        Returns (adjusted_duration, resisted_bool)."""
        import random as _rng
        is_boss = _is_big_foe(target)
        if not is_boss:
            return duration, False
        if _rng.random() < 0.50:
            return 0, True
        return max(1, duration // 2), False

    def _inflict(self, target, effect: str, duration: int, *, roll: bool = True) -> tuple:
        """Put a status on a monster the way every wand, spell and thrown
        flask does: its nature first, then a big foe's resist roll, then
        Monster.add_effect. Returns (turns, why):

        * turns > 0: it took hold, for that many turns; `why` is the line for
          a creature that falls to it easily (status_weak), else '';
        * turns 0 with a `why`: its nature refuses it, and `why` says so
          ("The golem does not know fear.": affinity.status_line), so a
          wand never says "It is Feared!" of a thing that cannot be;
        * turns 0 and no `why`: a big foe threw it off (the caller says its
          own "shrugs off" line).

        A creature weak to the effect gets no resist roll, and add_effect
        makes it last half again as long; a named foe's hold is still capped
        (data/affinity_rules.json, Monster.add_effect)."""
        import affinity as _aff
        if target.resists_control(effect):
            # Why it refused is said only to a hero who knows the creature
            # or its family; to one who does not, it is felt only.
            player = getattr(self, 'player', None)
            level = _aff.KNOWN
            if player is not None:
                import family_lore
                level = family_lore.knowledge(player, target)
            return 0, _aff.status_line('immune', effect, target, level=level)
        weak = effect in (getattr(target, 'status_weak', None) or ())
        if roll and not weak:
            duration, resisted = self._boss_resist_cc(target, duration)
            if resisted:
                return 0, ''
        got = target.add_effect(effect, duration)
        if not got:
            return 0, ''
        import lore_powers as _lp_wound
        _lp_wound.wronged(target, effect)       # a wound laid ends a peace, as a blow does
        return got, (_aff.status_line('weak', effect, target) if weak else '')

    def _say_inflicted(self, target, got: int, why: str, landed: str, shrugged: str) -> None:
        """The line for one _inflict: `landed` (formatted with {dur}) when it
        took hold, the refusal when the creature's nature turned it away,
        else `shrugged`."""
        if got:
            self.add_message(landed.format(dur=got) + (f" {why}" if why else ''), 'success')
        else:
            self.add_message(why or shrugged, 'warning')

    _wand_tier_duration = staticmethod(wand_tier_duration)

    def _teleport_monster_landings(self, target, tiles: list) -> list:
        """Where a teleported monster may land. A creature the run needs (a
        seal keeper, the trader, an encounter NPC) lands only where the hero
        can walk to: about one zap in a hundred left a keeper in a cut-off
        pocket and its stair sealed for good."""
        if not self._needed_to_finish(target):
            return tiles
        reach = self._reachable_tiles(self.player.x, self.player.y)
        return [t for t in tiles if t in reach] or tiles

    def _say_enchant_full(self, target, cap: int) -> None:
        """The piece is at its material's cap (gear.enchant_cap_for): say so,
        and why (its material's enchant_note). The number only when its
        plus is known, or the line would identify it."""
        import gear as _g
        _tn = self._bare_name(target)
        _n = f" (+{cap} at most)" if self._enchant_shown(target) else ""
        self.add_message(f"Your {_tn} shudders but can hold no more enchantment{_n}.", 'info')
        note = _g.enchant_note_for(target)
        if note:
            self.add_message(note, 'info')

    def _wand_effect_duration(self, wand, default_base: int) -> int:
        """v2.11.0: prefer the wand's authored duration in wand.power (plain
        integer string, e.g. "5" / "30"), else fall back to the legacy
        tier-scaled default. Keeps back-compat with any existing wand whose
        power is a dice string or empty."""
        pw = getattr(wand, 'power', '') or ''
        if pw and 'd' not in pw:
            try:
                return max(1, int(pw))
            except (TypeError, ValueError):
                pass
        return self._wand_tier_duration(default_base, getattr(wand, 'quiz_tier', 1))

    def _wand_tier_damage(self, base_dmg: int, tier: int) -> int:
        """Wand damage: dice x the wand tier's multiplier x the (small)
        Intelligence factor. See WAND_TIER_MULT and int_damage_factor."""
        tier_mult = WAND_TIER_MULT.get(int(tier), 1.5)
        return max(1, int(base_dmg * tier_mult * int_damage_factor(self.player.INT)))

    def _apply_wand_effect(self, wand: 'Wand'):
        _snd.play('zap')
        import random as _rng
        from dice import roll
        effect = wand.effect
        if self._mm_wand(wand):              # the MONSTERS AND MAGIC wands (game_wards.py)
            return

        # -- CHARACTER EFFECTS ------------------------------------------------
        if effect == 'heal':
            amount = _mend(roll(wand.power) if wand.power else 8,
                           self.player.max_hp, WAND_HEAL_SHARE)
            got = self.player.restore_hp(amount)
            self.add_message(grave_rot.told(self.player, got, "The wand heals you for {n} HP!"),
                             'success')

        elif effect == 'extra_heal':
            amount = _mend((roll(wand.power) if wand.power else 20) + 10,
                           self.player.max_hp, WAND_EXTRA_HEAL_SHARE)
            got = self.player.restore_hp(amount)
            self.add_message(grave_rot.told(
                self.player, got, "Intense healing washes over you -- {n} HP restored!"), 'success')

        elif effect == 'restore_body':
            # Through disease like any heal (ruling D5, 2026-11-22).
            self.player.restore_hp(self.player.max_hp - self.player.hp)
            self.player.sp = self.player.max_sp
            self.player.mp = self.player.max_mp
            whole = "Your body is fully restored!"
            said = grave_rot.whole(self.player, whole)
            if said != whole:
                said = f"SP and MP restored. {said}"
            self.add_message(said, 'success')

        elif effect == 'haste_self':
            dur = self._wand_tier_duration(12, wand.quiz_tier)
            self.player.add_effect('hasted', dur)
            dur = turns_now(self.player, 'hasted', dur)
            self.add_message(f"You feel supernaturally swift! ({quantity(dur, 'turn')})", 'success')

        elif effect == 'invisibility_self':
            dur = self._wand_tier_duration(15, wand.quiz_tier)
            self.player.add_effect('invisible', dur)
            dur = turns_now(self.player, 'invisible', dur)
            self.add_message(f"You fade from sight! ({quantity(dur, 'turn')})", 'success')

        elif effect == 'levitation_self':
            dur = self._wand_tier_duration(12, wand.quiz_tier)
            self.player.add_effect('levitating', dur)
            dur = turns_now(self.player, 'levitating', dur)
            self.add_message(f"You rise gently off the ground! ({quantity(dur, 'turn')})", 'success')

        elif effect == 'teleport_self':
            self._teleport_player()

        # -- WORLD EFFECTS ----------------------------------------------------
        elif effect == 'digging':
            px, py = self.player.x, self.player.y
            opened = 0
            from dungeon import DOOR, SECRET_DOOR, WALL, FLOOR
            for dx, dy in [(0,-1),(0,1),(-1,0),(1,0),(-1,-1),(-1,1),(1,-1),(1,1)]:
                nx, ny = px + dx, py + dy
                if self.dungeon.in_bounds(nx, ny):
                    t = self.dungeon.tiles[ny][nx]
                    if t in (DOOR, SECRET_DOOR, WALL):
                        self.dungeon.tiles[ny][nx] = FLOOR
                        opened += 1
            self._refresh_fov()
            self.add_message(
                f"The wand blasts open {opened} wall{'s' if opened != 1 else ''} around you!" if opened
                else "The wand hums -- nothing to dig here.", 'success' if opened else 'info'
            )

        elif effect == 'light':
            # 2026-11-19: the light stays about the hero, as the Light
            # spell's does, for the wand's power in turns (lights.wand_turns:
            # a candle 60, a torch 120). The Lantern of Diogenes is still
            # looking for an honest man: in its light the unseen are seen
            # for as long (`light_reveals`).
            import lights
            _turns, _reveals = lights.wand_light(wand)
            if self.player.status_effects.get('light', 0) == -1:
                self.add_message(lights.line('spell_held'), 'info')
            else:
                self.player.add_effect('light', _turns, cap=lights.wand_cap())
                turns = int(self.player.status_effects.get('light', 0) or 0)
                self.add_message(lights.line('wand', sight=lights.status_glow(self.player)[0], turns=turns),
                                 'success')
                if _reveals:
                    self.player.add_effect('see_invisible', turns, cap=lights.wand_cap())
                    self._sync_unseen()
                    self.add_message(lights.line('wand_reveals'), 'info')
            self._refresh_fov()

        elif effect == 'sunlight':
            # v2.11.0 T4 wand_of_sunlight: reveal WHOLE floor + expose hidden
            # (invisible) monsters for a stretch. Explored-map for everything;
            # visible set gets every monster tile so you can see + target them.
            for y in range(self.dungeon.height):
                for x in range(self.dungeon.width):
                    self.dungeon.explored.add((x, y))
            revealed = 0
            for m in self.monsters:
                if m.alive:
                    self.visible.add((m.x, m.y))
                    # Strip invisibility if it was hiding this monster.
                    if m.status_effects.pop('invisible', None) is not None:
                        revealed += 1
                    elif getattr(m, 'invisible', False) and getattr(m, '_unseen', False):
                        revealed += 1      # invisible by nature: shown below
            # The light lingers in the hero's eyes: creatures invisible by
            # nature (src/unseen.py) can be seen for a stretch.
            self.player.add_effect('see_invisible',
                                   self._wand_tier_duration(20, wand.quiz_tier))
            self._sync_unseen()
            self.add_message(
                f"Blinding sunlight floods the floor! "
                f"({revealed} hidden creature{'s' if revealed != 1 else ''} revealed)",
                'success')

        elif effect == 'secret_door_detection':
            # v2.11.0 T2: reveal SECRET_DOOR tiles within sight radius.
            from dungeon import SECRET_DOOR, DOOR
            px, py = self.player.x, self.player.y
            radius = max(4, int(getattr(self.player, 'get_sight_radius', lambda: 8)()))
            found = 0
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if dx*dx + dy*dy > radius*radius:
                        continue
                    nx, ny = px + dx, py + dy
                    if not self.dungeon.in_bounds(nx, ny):
                        continue
                    if self.dungeon.tiles[ny][nx] == SECRET_DOOR:
                        self.dungeon.tiles[ny][nx] = DOOR
                        self.dungeon.explored.add((nx, ny))
                        found += 1
            self._refresh_fov()
            self.add_message(
                f"Hidden passages shimmer into view! ({found} secret door{'s' if found != 1 else ''} revealed)"
                if found else "The wand hums but finds no hidden passages nearby.",
                'success' if found else 'info')

        elif effect == 'opening':
            # v2.11.0 T2: open every DOOR + every locked chest in sight (each
            # chest opens where it stands, as a picked lock would; call 11).
            from dungeon import DOOR, FLOOR
            opened = 0
            unlocked = 0
            for (x, y) in list(self.visible):
                if not self.dungeon.in_bounds(x, y):
                    continue
                if self.dungeon.tiles[y][x] == DOOR:
                    self.dungeon.tiles[y][x] = FLOOR
                    opened += 1
            for item in list(self.ground_items):
                if isinstance(item, Container) and getattr(item, 'locked', True) \
                        and not item.opened and (item.x, item.y) in self.visible:
                    self._open_unlocked_chest(item)
                    unlocked += 1
            self._refresh_fov()
            self.add_message(
                f"Click! {opened} door{'s swing' if opened != 1 else ' swings'} open"
                f" and {unlocked} chest{'s unlock' if unlocked != 1 else ' unlocks'}.",
                'success' if (opened or unlocked) else 'info')

        elif effect == 'probing':
            # Its health and everything it is made of: weaknesses,
            # resistances, what it shrugs off, refuses and falls to easily
            # (src/enemy_lore.py). Probing is a deliberate tool: it reads all
            # of it, whatever the hero knows. And it teaches the kind exactly
            # as a corpse study does (Brandon, 2026-11-14): KNOWN from now on,
            # and one more kind toward its family's tiers, with the same news
            # (FamilyMixin._learn_kind). A kind already studied, or one with
            # no family, teaches nothing more (family_lore.counts_as_study).
            target = getattr(self, '_wand_override_target', None) or self._nearest_visible_monster()
            if target is None:
                self.add_message("The wand hums but finds no target to probe.", 'info')
            else:
                _spring_at(self, target)
                import enemy_lore
                import family_lore
                lines = enemy_lore.probe_lines(target)
                self.add_message(lines[0], 'success')
                for _pl in lines[1:]:
                    self.add_message(_pl, 'info')
                kind = getattr(target, 'kind', '') or ''
                if family_lore.counts_as_study(self.player, kind):
                    self.add_message(enemy_lore.probe_learn_line(target), 'loot')
                    self._learn_kind(kind)

        elif effect == 'create_monster':
            import json
            from monster import Monster
            from paths import data_path
            mp = data_path('data', 'monsters.json')
            try:
                with open(mp, encoding='utf-8') as f:
                    all_defs = json.load(f)
                eligible = {k: v for k, v in all_defs.items()
                            if v.get('min_level', 1) <= self.dungeon_level and v.get('frequency', 1) > 0}
                if eligible:
                    kind = _rng.choice(list(eligible.keys()))
                    defn = {**eligible[kind], 'id': kind}
                    floors = [
                        (x, y) for y in range(self.dungeon.height)
                        for x in range(self.dungeon.width)
                        if self.dungeon.is_walkable(x, y)
                        and abs(x - self.player.x) <= 6 and abs(y - self.player.y) <= 6
                        and not monster_at_tile(self.monsters, x, y) is not None
                        and (x, y) != (self.player.x, self.player.y)
                    ]
                    if floors:
                        mx, my = _rng.choice(floors)
                        self.monsters.append(Monster(defn, mx, my))
                        self.add_message(f"{self._a_or_an(defn['name']).capitalize()} materialises from the ether!", 'danger')
                    else:
                        self.add_message("The wand sputters -- no room for a monster nearby.", 'info')
            except Exception:
                self.add_message("The wand misfires!", 'warning')

        # -- STATUS EFFECTS ON TARGET -----------------------------------------
        elif effect in ('sleep_monster', 'slow_monster', 'confuse_monster',
                        'paralyze_monster', 'blind_monster', 'stoning',
                        'fire_bolt', 'cold_bolt', 'lightning_bolt',
                        'acid_spray', 'magic_missile', 'striking',
                        'death_ray', 'cancellation', 'polymorph_monster',
                        'fear_monster', 'charm_monster', 'poison_monster',
                        'disease_monster', 'curse_monster', 'teleport_monster',
                        'drain_life', 'disintegrate', 'weaken_monster',
                        'drain_magic', 'dispel_magic'):
            target = getattr(self, '_wand_override_target', None) or self._nearest_visible_monster()
            if target is None:
                self.add_message("The wand hums but finds no target.", 'info')
                return
            # A wand hand-aimed at a lurker springs it (bug bash 5 MON-05).
            _spring_at(self, target)

            if effect == 'sleep_monster':
                got, why = self._inflict(target, 'sleeping', self._wand_effect_duration(wand, 8))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} slumps into a deep sleep! ({{dur}} turns)",
                                    f"{the_name(target)} shrugs off the sleep!")

            elif effect == 'slow_monster':
                got, why = self._inflict(target, 'slowed', self._wand_effect_duration(wand, 8))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} slows to a crawl! ({{dur}} turns)",
                                    f"{the_name(target)} shrugs off the slowing magic!")

            elif effect == 'confuse_monster':
                got, why = self._inflict(target, 'confused', self._wand_effect_duration(wand, 10))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} staggers in confusion! ({{dur}} turns)",
                                    f"{the_name(target)} shrugs off the confusion!")

            elif effect == 'paralyze_monster':
                got, why = self._inflict(target, 'paralyzed', self._wand_effect_duration(wand, 6))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is locked in place! ({{dur}} turns)",
                                    f"{the_name(target)} resists the paralysis!")

            elif effect == 'blind_monster':
                got, why = self._inflict(target, 'blinded', self._wand_effect_duration(wand, 8))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} claws at {pronouns(target)[2]} eyes, blinded! ({{dur}} turns)",
                                    f"{the_name(target)} shrugs off the blindness!")

            elif effect == 'stoning':
                is_boss = _is_big_foe(target)
                if is_boss:
                    self.add_message(f"{the_name(target)} is far too powerful to petrify!", 'warning')
                else:
                    dur = self._wand_tier_duration(5, wand.quiz_tier)
                    got, why = self._inflict(target, 'petrifying', dur, roll=False)
                    if got:
                        self.add_message(f"{the_name(target)} begins to turn to stone! ({quantity(got, 'turn')})", 'success')
                    else:
                        self.add_message(why or f"{the_name(target)} does not turn to stone.", 'warning')

            elif effect == 'cancellation':
                # Strip BUFFS only — don't save the monster from player-applied
                # DoTs (poison/bleed/burn/petrify etc. are the player's investment).
                from status_effects import BUFFS as _BUFFS
                for _e in list(target.status_effects):
                    if _e in _BUFFS:
                        target.status_effects.pop(_e, None)
                self.add_message(
                    f"{the_name(target)}'s abilities and effects are cancelled!", 'success'
                )

            elif effect == 'fire_bolt':
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else 6, wand.quiz_tier)
                actual = target.take_damage(dmg, 'fire')
                self.add_message(
                    f"A bolt of fire strikes {the_name(target, lower=True)} for {actual} damage!", 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'cold_bolt':
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else 4, wand.quiz_tier)
                actual = target.take_damage(dmg, 'cold')
                dur, _why = (self._inflict(target, 'slowed', self._wand_tier_duration(4, wand.quiz_tier))
                             if target.alive else (0, ''))
                self.add_message(
                    f"A bolt of cold strikes {the_name(target, lower=True)} for {actual} damage"
                    + (f" and slows {pronouns(target)[1]}! ({quantity(dur, 'turn')})" if dur else "!"), 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'lightning_bolt':
                from combat import get_line_tiles
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else 10, wand.quiz_tier)
                px, py = self.player.x, self.player.y
                line = get_line_tiles(px, py, target.x, target.y)
                line_set = set(line)
                line_hits = [m for m in self.monsters
                             if m.alive and (m.x, m.y) in line_set and self._in_hero_reach(m)]
                seen_hits = [m for m in line_hits if _hero_sees(self, m)]
                for lm in line_hits:
                    actual = lm.take_damage(dmg, 'lightning')
                    if actual > 0 and lm.alive:
                        self._inflict(lm, 'stunned', 3)
                    if not lm.alive:
                        self._on_monster_killed(lm)
                if len(seen_hits) > 1:
                    self.add_message(
                        f"Lightning arcs through {quantity(len(seen_hits), 'creature')} for {dmg} damage each!", 'success')
                elif seen_hits:
                    self.add_message(
                        f"Lightning strikes {the_name(seen_hits[0], lower=True)} for {dmg} damage!", 'success')
                elif line_hits:
                    self.add_message("The lightning crackles into something you cannot see!", 'success')
                else:
                    self.add_message("The lightning dissipates harmlessly.", 'info')

            elif effect == 'acid_spray':
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else 4, wand.quiz_tier)
                actual = target.take_damage(dmg, 'acid')
                dur, _why = (self._inflict(target, 'diseased', self._wand_tier_duration(6, wand.quiz_tier))
                             if target.alive else (0, ''))
                self.add_message(
                    f"Acid dissolves {the_name(target, lower=True)} for {actual} damage"
                    + (f" -- diseased for {quantity(dur, 'turn')}!" if dur else "!"), 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'magic_missile':
                # v2.15.0 audit fix: previously bypassed MAGIC_TIER_MULT via a
                # bespoke INT+base compute, leaving T5 wand_of_force_cataclysm
                # ~56 dmg vs ~198 for other T5 wands. Now runs the same
                # `_wand_tier_damage` path all other wand effects use so the
                # per-tier scaling actually lands.
                base = roll(wand.power) if wand.power else 4
                dmg = self._wand_tier_damage(base, wand.quiz_tier)
                # C11: through take_damage (unresisted, as before), so an
                # encounter NPC is spared, the Green Knight's pact holds and
                # a sleeper wakes. The direct write skipped all three.
                dmg = target.take_damage(dmg)
                self.add_message(
                    f"A magic missile unerringly strikes {the_name(target, lower=True)} "
                    f"for {dmg} damage!", 'success')
                self._announce_revive(target)
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'striking':
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else 10, wand.quiz_tier)
                actual = target.take_damage(dmg)
                self.add_message(
                    f"The wand slams into {the_name(target, lower=True)} for {actual} physical damage!", 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'death_ray':
                # 85% chance instant kill; a half bite otherwise. Bosses immune to instant kill.
                is_boss = _is_big_foe(target)
                if not is_boss and _rng.random() < 0.85:      # the death ray is the surer of the two
                    target.hp = 0
                    target.alive = False
                    self.add_message(f"{the_name(target)} is slain instantly by the death ray!", 'success')
                    self._on_monster_killed(target)
                else:
                    dmg = _big_foe_bite(target, 0.5, self.dungeon_level)
                    actual = target.take_damage(dmg)
                    if is_boss:
                        self.add_message(
                            f"The death ray strikes {the_name(target, lower=True)} for {actual} damage! "
                            f"The creature is too powerful for an instant kill.", 'success')
                    else:
                        self.add_message(
                            f"The death ray grazes {the_name(target, lower=True)} for {actual} damage!", 'success')
                    if not target.alive:
                        self._on_monster_killed(target)

            elif effect == 'polymorph_monster':
                is_boss = _resists_polymorph(target)
                if is_boss:
                    self.add_message(f"{the_name(target)} resists the transformation!", 'warning')
                else:
                    import json
                    from monster import Monster
                    from paths import data_path
                    mp = data_path('data', 'monsters.json')
                    try:
                        with open(mp, encoding='utf-8') as f:
                            all_defs = json.load(f)
                        eligible = [k for k, v in all_defs.items()
                                    if v.get('min_level', 1) <= self.dungeon_level
                                    and k != target.kind and v.get('frequency', 1) > 0
                                    and not _is_named_def(v)]
                        if eligible:
                            kind = _rng.choice(eligible)
                            defn = {**all_defs[kind], 'id': kind}
                            new_m = Monster(defn, target.x, target.y)
                            self.add_message(_polymorph_swap(self, target, new_m), 'success')
                        else:
                            self.add_message("The polymorph wand finds no suitable form.", 'info')
                    except Exception:
                        self.add_message("The wand misfires!", 'warning')

            elif effect == 'fear_monster':
                # v2.11.0 T5 wand_of_panic_wave: 20-turn fear on EVERY visible
                # non-boss monster (not just the primary target).
                _is_panic_wave = (getattr(wand, 'id', '') == 'wand_of_panic_wave')
                is_boss = _is_big_foe(target)
                dur = self._wand_effect_duration(wand, 8)
                # The 'feared' status is the flight (Monster.take_turn, every
                # AI pattern). These used to set ai_pattern 'cowardly' too,
                # which never wore off: the creature fled for good.
                if _is_panic_wave:
                    hit = 0
                    laid = []
                    for m in self.monsters:
                        if not m.alive or not self._in_hero_reach(m):
                            continue
                        if (_is_big_foe(m) or getattr(m, 'fearless', False)
                                or m.resists_control('feared')):
                            continue
                        got = self._inflict(m, 'feared', dur, roll=False)[0]
                        if got and _hero_sees(self, m):
                            hit += 1
                            laid.append(got)
                    self.add_message(
                        f"A wave of panic sweeps the floor! ({quantity(hit, 'creature')} {'flees' if hit == 1 else 'flee'} for {turns_span(laid, dur)})",
                        'success')
                elif is_boss:
                    self.add_message(f"{the_name(target)} resists the fear!", 'warning')
                else:
                    # The galla know no fear (MON-06): Monster.resists_control
                    # refuses it, and _inflict says why only to a hero who
                    # knows them.
                    got, why = self._inflict(target, 'feared', dur, roll=False)
                    self._say_inflicted(target, got, why,
                                        f"{the_name(target)} turns and flees in terror! ({{dur}} turns)",
                                        f"{the_name(target)} stands {pronouns(target)[2]} ground.")

            elif effect == 'charm_monster':
                is_boss = _is_big_foe(target)
                if is_boss:
                    self.add_message(f"{the_name(target)} is far too willful to charm!", 'warning')
                else:
                    # The 'charmed' status is the peace: it will not strike
                    # the hero, and it wanders (Monster.take_turn). This used
                    # to set ai_pattern 'sessile' as well, for good: a sessile
                    # creature skips the charm check, so it still struck from
                    # beside the hero, and it stayed rooted when the charm ended.
                    # The undead feel no affection, and the mindless have no
                    # heart to win (Monster.resists_control, status_immune).
                    got, why = self._inflict(target, 'charmed', self._wand_effect_duration(wand, 20), roll=False)
                    self._say_inflicted(target, got, why,
                                        f"{the_name(target)} gazes at you with adoration. ({{dur}} turns)",
                                        f"{the_name(target)} has no heart for the charm to win.")

            elif effect == 'poison_monster':
                # Poison resistance counts twice over: a creature that cannot
                # be poisoned at all says so, and the ticks of one that
                # resists or shrugs off poison are cut (Monster.tick_effects
                # types them; they were untyped and ignored resistance).
                got, why = self._inflict(target, 'poisoned', self._wand_effect_duration(wand, 12))
                # Why the poison bites only a little is said only to a hero
                # who knows the kind (winning-build plan 3.1): to one who does
                # not, the smaller wounds are all there is to see.
                import family_lore as _fl_poison
                if (got and _fl_poison.knowledge(self.player, target) >= _fl_poison.KNOWN
                        and 'poison' in (list(getattr(target, 'resistances', None) or [])
                                         + list(getattr(target, 'shrugs_off', None) or []))):
                    why = ((why + ' ' if why else '') + f"{pronouns(target)[0].capitalize()} resists the "
                           "venom: the poison bites only a little.")
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} writhes as poison courses through "
                                    f"{pronouns(target)[1]}! ({{dur}} turns)",
                                    f"{the_name(target)} shrugs off the poison!")

            elif effect == 'disease_monster':
                got, why = self._inflict(target, 'diseased', self._wand_effect_duration(wand, 15))
                if not got:
                    self.add_message(why or f"{the_name(target)} shrugs off the disease!", 'warning')
                else:
                    actual = target.take_damage(_big_foe_bite(target, 0.2, self.dungeon_level))
                    self.add_message(f"{the_name(target)} is wracked by disease! ({actual} dmg, {quantity(got, 'turn')})"
                                     + (f" {why}" if why else ''), 'success')
                    if not target.alive:
                        self._on_monster_killed(target)

            elif effect == 'curse_monster':
                sdur = self._wand_tier_duration(8, wand.quiz_tier)
                dur, why = self._inflict(target, 'cursed', self._wand_effect_duration(wand, 20))
                if not dur:
                    self.add_message(why or f"{the_name(target)} shrugs off the curse!", 'warning')
                else:
                    sdur = max(1, sdur // 2) if (_is_big_foe(target)) else sdur
                    sdur = self._inflict(target, 'slowed', sdur, roll=False)[0]
                    self.add_message(f"Dark energy envelops {the_name(target, lower=True)}! Cursed ({dur}t)"
                                     + (f" and slowed ({sdur}t)." if sdur else "."), 'success')

            elif effect == 'teleport_monster' and getattr(target, 'stationary', False):
                # The Black Knight never leaves his bridge (MON-09).
                self.add_message(f"{the_name(target)} stands his ground; the magic slides off him.",
                                 'warning')
            elif effect == 'teleport_monster':
                open_tiles = [(x, y)
                              for y in range(len(self.dungeon.tiles))
                              for x in range(len(self.dungeon.tiles[y]))
                              if self.dungeon.is_walkable(x, y)
                              and not monster_at_tile(self.monsters, x, y) is not None
                              and (x, y) not in self._occupants(hero=False)
                              and (x, y) != (self.player.x, self.player.y)]
                open_tiles = self._teleport_monster_landings(target, open_tiles)
                if open_tiles:
                    tx, ty = _rng.choice(open_tiles)
                    target.x, target.y = tx, ty
                    self.add_message(f"{the_name(target)} vanishes in a flash of light!", 'success')

            elif effect == 'drain_life':
                from dice import roll
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else _rng.randint(3, 10), wand.quiz_tier)
                # A drain: what has no life to give (the undead's "Resists:
                # Drain") gives less (3.5.1 audit: it was untyped, so the
                # Bestiary's line was never true).
                actual = target.take_damage(dmg, 'drain')
                # Not through restore_hp, by design: a drain wand's draw is
                # one of Grave Rot's exceptions (docs/systems/monsters.md).
                heal = min(actual, self.player.max_hp - self.player.hp)
                self.player.hp += heal
                self.add_message(
                    f"You drain {actual} life from {the_name(target, lower=True)}! (+{heal} HP)", 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

            elif effect == 'disintegrate':
                # 70% instant kill. Bosses immune to instant kill, take max_hp/3 instead.
                is_boss = _is_big_foe(target)
                if not is_boss and _rng.random() < 0.70:
                    target.hp = 0
                    target.alive = False
                    self.add_message(f"{the_name(target)} is disintegrated!", 'success')
                    self._on_monster_killed(target)
                else:
                    actual = target.take_damage(_big_foe_bite(target, 1 / 3, self.dungeon_level))
                    if is_boss:
                        self.add_message(
                            f"{the_name(target)} resists disintegration but takes {actual} damage!", 'success')
                    else:
                        self.add_message(
                            f"{the_name(target)} is partially disintegrated! ({actual} dmg)", 'success')
                    if not target.alive:
                        self._on_monster_killed(target)

            elif effect == 'weaken_monster':
                got, why = self._inflict(target, 'weakened', self._wand_effect_duration(wand, 15))
                self._say_inflicted(target, got, why,
                                    (f"{the_name(target)} looks visibly weaker! ({{dur}} turns)" if target.attacks
                                     else f"{the_name(target)} seems diminished. ({{dur}} turns)"),
                                    f"{the_name(target)} shrugs off the weakening magic!")

            elif effect == 'drain_magic':
                from status_effects import BUFFS as _BUFFS
                for _e in list(target.status_effects):
                    if _e in _BUFFS:
                        target.status_effects.pop(_e, None)
                self.add_message(f"{the_name(target)}'s magical effects are drained away!", 'success')

            elif effect == 'dispel_magic':
                from status_effects import BUFFS as _BUFFS
                for _e in list(target.status_effects):
                    if _e in _BUFFS:
                        target.status_effects.pop(_e, None)
                self.add_message(f"All enchantments on {the_name(target, lower=True)} are dispelled!", 'success')

        # ---- Effects that don't require a target OR handle mass effects ----
        if effect == 'boost_str':
            old = self.player.STR
            self.player.apply_stat_bonus('STR', 1)
            self.add_message(f"You feel powerful! STR: {old} -> {self.player.STR}", 'success')

        elif effect == 'boost_con':
            old = self.player.CON
            self.player.apply_stat_bonus('CON', 1)
            self.add_message(f"You feel hardy! CON: {old} -> {self.player.CON}", 'success')

        elif effect == 'boost_int':
            old = self.player.INT
            self.player.apply_stat_bonus('INT', 1)
            self.add_message(f"Your mind sharpens! INT: {old} -> {self.player.INT}", 'success')

        elif effect == 'shield_self':
            dur = self._wand_tier_duration(15, wand.quiz_tier)
            self.player.add_effect('shielded', dur)
            dur = turns_now(self.player, 'shielded', dur)
            self.add_message(f"A shimmering barrier surrounds you! ({quantity(dur, 'turn')})", 'success')

        elif effect == 'fire_shield':
            dur = self._wand_tier_duration(15, wand.quiz_tier)
            self.player.add_effect('fire_shield', dur)
            dur = turns_now(self.player, 'fire_shield', dur)
            self.add_message(f"Flames swirl around you! Fire protection for {quantity(dur, 'turn')}.", 'success')

        elif effect == 'cold_shield':
            dur = self._wand_tier_duration(15, wand.quiz_tier)
            self.player.add_effect('cold_shield', dur)
            dur = turns_now(self.player, 'cold_shield', dur)
            self.add_message(f"Frost encases you! Cold protection for {quantity(dur, 'turn')}.", 'success')

        elif effect == 'regeneration_self':
            dur = self._wand_tier_duration(30, wand.quiz_tier)
            self.player.add_effect('regenerating', dur)
            dur = turns_now(self.player, 'regenerating', dur)
            self.add_message(f"You feel your wounds slowly closing. ({quantity(dur, 'turn')})", 'success')

        elif effect == 'reflect_self':
            dur = self._wand_tier_duration(20, wand.quiz_tier)
            self.player.add_effect('reflecting', dur)
            dur = turns_now(self.player, 'reflecting', dur)
            self.add_message(f"A reflective aura surrounds you! ({quantity(dur, 'turn')})", 'success')

        elif effect == 'phase_self':
            dur = self._wand_tier_duration(15, wand.quiz_tier)
            self.player.add_effect('phasing', dur)
            dur = turns_now(self.player, 'phasing', dur)
            self.add_message(f"You feel briefly incorporeal -- walls seem thin. ({quantity(dur, 'turn')})", 'success')

        elif effect == 'detect_monsters':
            for m in self.monsters:
                if m.alive:
                    self.visible.add((m.x, m.y))
            self.add_message("You sense the presence of all nearby creatures!", 'success')

        elif effect == 'detect_treasure':
            self._treasure_sight("A golden shimmer reveals hidden treasures!")

        elif effect == 'mapping':
            for y in range(self.dungeon.height):
                for x in range(self.dungeon.width):
                    self.dungeon.explored.add((x, y))
            self.add_message("The wand maps the entire dungeon level into your mind!", 'success')

        elif effect == 'clairvoyance':
            for y in range(len(self.dungeon.tiles)):
                for x in range(len(self.dungeon.tiles[y])):
                    self.dungeon.explored.add((x, y))
            self.add_message("Your mind expands -- you perceive the entire level!", 'success')

        elif effect == 'identify_item':
            unknown = [i for i in self.player.inventory if self._needs_identify(i)]
            if unknown:
                item = unknown[0]
                self._full_identify(item)
                self.add_message(f"The wand identifies: {item.name}!", 'success')
            else:
                self.add_message("Everything you carry is already known.", 'info')

        elif effect == 'enchant_weapon':
            from items import effective_enchant_cap
            w = self.player.weapon or self.player.ranged_weapon
            if w:
                cap = effective_enchant_cap(self.player, 'weapon', w)
                if w.enchant_bonus < cap:
                    w.enchant_bonus += 1
                    self.add_message(f"Your {self._bare_name(w)} glows!"
                                     + (f" Enchantment {w.enchant_bonus:+d}." if self._enchant_shown(w) else ""),
                                     'success')
                else:
                    self.add_message(f"Your {self._bare_name(w)} shudders but can hold no more enchantment.", 'info')
            else:
                self.add_message("You wield no weapon to enchant.", 'warning')

        elif effect == 'earthquake':
            visible_monsters = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            n_seen = sum(1 for m in visible_monsters if _hero_sees(self, m))
            total_dmg = 0
            for m in visible_monsters:
                dmg = self._wand_tier_damage(_rng.randint(5, 20), wand.quiz_tier)
                actual = m.take_damage(dmg)
                total_dmg += actual
                if not m.alive:
                    self._on_monster_killed(m)
            self.add_message(f"The earth shakes! {quantity(n_seen, 'creature')} {'is' if n_seen == 1 else 'are'} battered. ({total_dmg} total dmg)", 'success')

        elif effect == 'explosion':
            from dice import roll
            visible_monsters = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            n_seen = sum(1 for m in visible_monsters if _hero_sees(self, m))
            for m in visible_monsters:
                dmg = self._wand_tier_damage(roll(wand.power) if wand.power else _rng.randint(8, 24), wand.quiz_tier)
                actual = m.take_damage(dmg)
                if not m.alive:
                    self._on_monster_killed(m)
            self.add_message(f"A massive explosion engulfs the area! ({quantity(n_seen, 'creature')} hit)", 'success')

        elif effect == 'mass_confuse':
            dur = self._wand_tier_duration(12, wand.quiz_tier)
            visible_monsters = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            # Counted as they take hold: the mindless are not muddled (status_immune).
            laid = [got for m in visible_monsters
                    if (got := m.add_effect('confused', dur)) and _hero_sees(self, m)]
            n_seen = len(laid)
            self.add_message(f"A wave of confusion washes over {quantity(n_seen, 'creature')}! ({turns_span(laid, dur)})", 'success')

        elif effect == 'mass_sleep':
            dur = self._wand_tier_duration(10, wand.quiz_tier)
            visible_monsters = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            # Counted as they take hold: the dead and the made do not sleep.
            laid = [got for m in visible_monsters
                    if (got := m.add_effect('sleeping', dur)) and _hero_sees(self, m)]
            n_seen = len(laid)
            self.add_message(f"All visible creatures slump into slumber! ({n_seen} affected, {turns_span(laid, dur)})", 'success')

        elif effect == 'mass_slow':
            dur = self._wand_tier_duration(10, wand.quiz_tier)
            visible_monsters = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            laid = [got for m in visible_monsters
                    if (got := m.add_effect('slowed', dur)) and _hero_sees(self, m)]
            n_seen = len(laid)
            self.add_message(f"{quantity(n_seen, 'creature')} {'is' if n_seen == 1 else 'are'} slowed! ({turns_span(laid, dur)})", 'success')

        elif effect == 'time_stop':
            dur = self._wand_tier_duration(5, wand.quiz_tier)
            self.player.add_effect('time_stopped', dur)
            dur = turns_now(self.player, 'time_stopped', dur)
            self.add_message(f"Time freezes! You have {quantity(dur, 'turn')} of free movement.", 'success')

        elif effect == 'wish':
            self.add_message("The wand glows brilliantly... but you cannot yet speak your wish.", 'info')

        elif effect == 'iron_mortar':
            # Baba Yaga's Iron Mortar: the effect is never the same twice
            _chaos = _rng.choice([
                ('heal',       lambda: self.add_message(grave_rot.told(
                    self.player, self.player.restore_hp(25),
                    "Chaotic healing washes over you! (+{n} HP)"), 'success')),
                ('teleport',   lambda: (self._teleport_player(),
                                        self.add_message("The mortar warps you across the level!", 'warning'))),
                ('haste',      lambda: (self.player.add_effect('hasted', 10),
                                        self.add_message("Baba Yaga's magic hastens your step!", 'success'))),
                ('confusion',  lambda: (self.player.add_effect('confused', 8),
                                        self.add_message("The mortar's chaos clouds your mind!", 'danger'))),
                ('mass_sleep', lambda: (
                    [m.add_effect('sleeping', 12) for m in self.monsters if m.alive and self._in_hero_reach(m)],
                    self.add_message("The mortar grinds out a sleep-fog over the room!", 'success'))),
                ('regen',      lambda: (self.player.add_effect('regenerating', 20),
                                        self.add_message("Ground-up hero bones restore your vitality!", 'success'))),
                ('blast',      lambda: [
                    (m.take_damage(_wound(MORTAR_BLAST_SHARE, m.max_hp, _is_big_foe(m))),
                     self._on_monster_killed(m) if not m.alive else None)
                    for m in list(self.monsters) if m.alive and self._in_hero_reach(m)
                ] and self.add_message("Chaotic energy blasts all visible enemies!", 'success')),
            ])
            _chaos[1]()
            self.add_message("Baba Yaga's Iron Mortar churns with unpredictable magic!", 'warning')

        # -- Tier 5 wand effects -------------------------------------------
        elif effect == 'nova':
            from dice import roll as _roll
            import effect_rules
            all_monsters = [m for m in self.monsters
                            if m.alive and not effect_rules.spares(self.player, m)]
            if not all_monsters:
                self.add_message("The wand fires but no creatures are present!", 'info')
            else:
                total = 0
                for m in all_monsters:
                    dmg = self._wand_tier_damage(_roll(wand.power) if wand.power else _rng.randint(15, 30), wand.quiz_tier)
                    actual = m.take_damage(dmg)
                    total += actual
                    if not m.alive:
                        self._on_monster_killed(m)
                self.add_message(
                    f"A nova of stellar fire engulfs the entire level! "
                    f"({quantity(len(all_monsters), 'creature')} hit, {total} total damage)", 'success'
                )

        elif effect == 'life_transfer':
            target = self._nearest_visible_monster()
            if not target:
                self.add_message("No visible target for life transfer.", 'warning')
            else:
                drain = max(1, target.hp // 2)
                actual = target.take_damage(drain)
                got = self.player.restore_hp(actual)
                self.add_message(
                    f"Life force drains from {the_name(target, lower=True)}! "
                    f"({actual} drained, +{got} HP to you)", 'success'
                )
                if not target.alive:
                    self._on_monster_killed(target)

        elif effect == 'abjuration':
            target = self._nearest_visible_monster()
            # v2.15+ audit sync: strip BUFFS only from the target — mirrors
            # `cancellation` / `dispel_magic` / `drain_magic`. The previous
            # `clear()` also wiped player-applied DoTs (poison, bleed, burn,
            # petrify), which are the player's investment.
            cleared_monster = 0
            if target:
                from status_effects import BUFFS as _BUFFS
                _monster_buffs = [e for e in list(target.status_effects) if e in _BUFFS]
                for _e in _monster_buffs:
                    target.status_effects.pop(_e, None)
                cleared_monster = len(_monster_buffs)
            # Purge player debuffs
            from status_effects import DEBUFFS
            cleared_player = [e for e in list(self.player.status_effects) if e in DEBUFFS]
            for e in cleared_player:
                del self.player.status_effects[e]
            if target and cleared_monster:
                self.add_message(
                    f"Abjuration strips {quantity(cleared_monster, 'effect')} from {the_name(target, lower=True)}!", 'success'
                )
            if cleared_player:
                self.add_message(
                    f"Your afflictions dissolve: {', '.join(cleared_player)}.", 'success'
                )
            if not target and not cleared_player:
                self.add_message("Nothing to abjure.", 'info')

        elif effect == 'knock':
            # Open nearest locked container within 5 tiles
            px, py = self.player.x, self.player.y
            best, best_d = None, 999
            for item in self.ground_items:
                if isinstance(item, Container) and getattr(item, 'locked', True) \
                        and not item.opened:
                    d = abs(item.x - px) + abs(item.y - py)
                    if d <= 5 and d < best_d:
                        best, best_d = item, d
            if best:
                self.add_message(f"Click! The {self._bare_name(best)} unlocks!", 'success')
                self._open_unlocked_chest(best)
            else:
                self.add_message("The wand hums but finds nothing locked nearby.", 'info')

        elif effect == 'turn_undead':
            from dice import roll as _roll_tu
            base_dmg = self._wand_tier_damage(_roll_tu(wand.power) if wand.power else 8, wand.quiz_tier)
            undead = [m for m in self.monsters if m.alive and self._in_hero_reach(m)
                      and _is_undead(m)]
            if undead:
                fled = 0
                for m in undead:
                    actual = m.take_damage(base_dmg, 'holy')
                    # What cannot be frightened does not run (status_immune).
                    if m.add_effect('feared', self._wand_tier_duration(8, wand.quiz_tier)) and m.alive:
                        fled += 1
                    if not m.alive:
                        self._on_monster_killed(m)
                self.add_message(
                    f"Holy light blazes! {len(undead)} undead take {base_dmg} holy damage"
                    + _turned_tail(fled, len(undead), " and flee!"), 'success')
            else:
                # Minor effect on non-undead: flash of light
                self.add_message("Holy light flares but no undead are present.", 'info')

        elif effect == 'wonder':
            _WONDER_EFFECTS = [
                ('heal', lambda: self.add_message(grave_rot.told(
                    self.player, self.player.restore_hp(15),
                    "The wand heals you for {n} HP!"), 'success')),
                ('haste', lambda: (self.player.add_effect('hasted', 8),
                    self.add_message("The wand makes you supernaturally fast!", 'success'))),
                ('confuse', lambda: (
                    [m.add_effect('confused', 8) for m in self.monsters
                     if m.alive and self._in_hero_reach(m)],
                    self.add_message("A wave of confusion erupts!", 'success'))),
                ('fireball', lambda: self._wonder_fireball(wand, _rng)),
                ('teleport', lambda: (self._teleport_player(),
                    self.add_message("The wand teleports you randomly!", 'warning'))),
                ('shield', lambda: (self.player.add_effect('shielded', 10),
                    self.add_message("A protective barrier appears!", 'success'))),
                ('sleep', lambda: (
                    [m.add_effect('sleeping', 8) for m in self.monsters
                     if m.alive and self._in_hero_reach(m)],
                    self.add_message("A wave of slumber washes out!", 'success'))),
                ('invisible', lambda: (self.player.add_effect('invisible', 10),
                    self.add_message("You vanish from sight!", 'success'))),
                ('lightning', lambda: (
                    (lambda t: (t.take_damage(self._wand_tier_damage(_rng.randint(10, 25), wand.quiz_tier), 'lightning'),
                     self.add_message(f"Lightning zaps {the_name(t, lower=True)}!", 'success'),
                     None if t.alive else self._on_monster_killed(t))
                    )(self._nearest_visible_monster()) if self._nearest_visible_monster() else
                    self.add_message("Lightning crackles harmlessly.", 'info'))),
                ('regen', lambda: (self.player.add_effect('regenerating', 15),
                    self.add_message("Your wounds begin to close on their own!", 'success'))),
            ]
            _, fn = _rng.choice(_WONDER_EFFECTS)
            fn()
            self.add_message("The wand of wonder crackles with chaotic energy!", 'warning')

    def _wonder_fireball(self, wand, rng) -> None:
        """The Wand of Wonder's burst of flame on every foe in reach. What it
        kills goes through the kill (loot, the kill's credit): it was left
        dead with neither (found writing its card, 2026-11-22)."""
        self.add_message("A burst of flame erupts from the wand!", 'success')
        for m in [m for m in self.monsters if m.alive and self._in_hero_reach(m)]:
            m.take_damage(self._wand_tier_damage(rng.randint(8, 20), wand.quiz_tier), 'fire')
            if not m.alive:
                self._on_monster_killed(m)

    # ------------------------------------------------------------------
    # Spell menu  (m key -- learned spells, cast with one-Q science quiz)
    # ------------------------------------------------------------------

    def _spell_in_reach(self, spell, m) -> bool:
        """Is ``m`` within the spell's reach (any tile of a big one)? A
        spell without a reach goes as far as the hero sees."""
        from spells import spell_reach
        from geom import chebyshev_distance
        reach = spell_reach(spell)
        if reach is None:
            return True
        return chebyshev_distance(self.player.x, self.player.y, m) <= reach

    @staticmethod
    def _out_of_reach_line(spell) -> str:
        from spells import spell_reach, REACH_TOUCH
        reach = spell_reach(spell)
        name = spell.get('name', 'The spell')
        if reach is not None and reach <= REACH_TOUCH:
            return f"{name} needs a foe beside you: you must lay hands on it."
        return f"Nothing is close enough for {name}: it reaches {quantity(reach, 'tile')}."

    def _can_cast(self, spell: dict) -> bool:
        """The MP (or the floor's free cast) and, aimed, someone to aim at."""
        from chain_passives import is_charge_available
        p = self.player
        if (p.mp < p.spell_mp_cost(spell['mp_cost'])
                and not is_charge_available(p, 'free_cast_once_per_floor')):
            return False
        if spell.get('needs_target') and not spell.get('needs_tile'):
            import holds
            return any(m.alive and self._sees_monster(m) and self._spell_in_reach(spell, m)
                       for m in holds.strikable(p, self.monsters, spare=False))
        return True

    def _in_hero_reach(self, m) -> bool:
        """A creature a wand, a scroll or a spell's wave can catch: on a tile
        the hero's own eyes see, in a clear line from him (Game._can_aim_at
        without concealment: a wave takes an invisible thing standing in it).
        A creature only sensed through a wall (the Crown of Brahma, tremor
        sense, Detect Monsters) is not in reach: until 2026-11-27 a sensed
        tile counted as seen, and every wand wave struck through stone.
        Swallowed, only the creature round him: nothing outside its gut is in
        his reach, as nothing outside reaches him (holds.shields, AI-3)."""
        aim = getattr(self, '_can_aim_at', None)
        if aim is not None:
            if not aim(m, conceal=False):
                return False
        elif (m.x, m.y) not in self.visible:
            return False
        import effect_rules
        import holds
        return not holds.shields(self.player, m) and not effect_rules.spares(self.player, m)

    def _in_spell_sight(self, m) -> bool:
        """An area spell's victim: alive, on a tile the hero sees, and in a
        clear line from him (any tile of a big one). Sight alone was not
        enough: the Crown of Brahma, tremor sense and Huginn and Muninn show
        tiles through walls, and every area spell struck through them."""
        if not m.alive:
            return False
        import holds
        if holds.shields(self.player, m):
            return False             # swallowed, he reaches only the gut round him (AI-3)
        import effect_rules
        if effect_rules.spares(self.player, m):
            return False             # his charmer: no wave of his takes it
        from combat import _line_of_sight
        from geom import occupied_tiles
        px, py = self.player.x, self.player.y
        # His eyes' own view (Game._eye_view), not what his senses add.
        _ev = getattr(self, '_eye_view', None)
        visible = _ev() if _ev is not None else self.visible
        visible = visible if visible is not None else ()
        return any((tx, ty) in visible and _line_of_sight(px, py, tx, ty, self.dungeon)
                   for tx, ty in occupied_tiles(m))

    def _invoke_spell(self, spell_id: str):
        spell = LEARNABLE_SPELLS.get(spell_id)
        if not spell:
            return
        # A Ring of Wizardry cuts the cost by its tier (rings.py); metal body
        # armour taxes it (x1.5 medium, x2 heavy; mithril and the like cast
        # freely: gear.casting_mult, winning-build plan 3.3). The spell menu
        # shows the same number.
        if spell.get('effect') == 'light' and self.player.status_effects.get('light', 0) == -1:
            # A story's lamp burns: the spell could add nothing, so it costs nothing.
            import lights
            self.add_message(lights.line('spell_held'), 'info')
            self.state = STATE_PLAYER
            return
        if not self._gate('cast', possible=lambda: self._can_cast(spell)):
            return
        mp_cost = self.player.spell_mp_cost(spell['mp_cost'])
        from chain_passives import consume_passive_charge, find_passive_item, refund_passive_charge
        _free_cast = consume_passive_charge(self.player, 'free_cast_once_per_floor')
        if _free_cast:
            mp_cost = 0
            _fc_src = find_passive_item(self.player, 'free_cast_once_per_floor')
            self.add_message(
                f"The {getattr(_fc_src, 'name', 'robe')} drinks the spell's cost!", 'success')
        if self.player.mp < mp_cost:
            self.add_message(
                f"Not enough MP to cast {spell['name']}! "
                f"(need {mp_cost}, have {self.player.mp})", 'warning')
            self.state = STATE_PLAYER
            return

        # The spell menu opens on this one next time (spell_groups.py).
        self.player.last_spell_cast = spell_id

        # A spell aimed at a tile (Shrink the Earth: game_wards.py)
        if spell.get('needs_tile'):
            self._begin_tile_spell(spell, spell_id, mp_cost, _free_cast)
            return

        # For targeted spells, enter targeting mode
        if spell.get('needs_target'):
            self._pending_spell = spell
            self._pending_spell_id = spell_id
            px, py = self.player.x, self.player.y
            # Only what the hero can see (never an invisible or disguised
            # thing: its tile would show where it stands) and only what the
            # spell reaches (spells.SPELL_REACH: a touch, a short sign).
            import holds                  # swallowed, he can aim only at the gut round him
            seen = [m for m in holds.strikable(self.player, self.monsters, spare=False)
                    if m.alive and self._sees_monster(m)]
            candidates = [m for m in seen if self._spell_in_reach(spell, m)]
            candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))
            if not candidates:
                if seen:
                    self.add_message(self._out_of_reach_line(spell), 'warning')
                else:
                    self.add_message("No visible target for this spell.", 'warning')
                if _free_cast:      # nothing was cast: the floor's free spell is still owed
                    refund_passive_charge(self.player, 'free_cast_once_per_floor')
                self.state = STATE_PLAYER
                return
            self.player.mp -= mp_cost
            # What this aim actually cost, so a cancel gives back exactly that:
            # a free cast paid no MP and gets its free charge back instead.
            self._pending_spell_paid = mp_cost
            self._pending_spell_free = bool(_free_cast)
            self._power_targeting = True
            self._pending_power = f'spell_{spell_id}'
            self._target_candidates = candidates
            self._target_idx = 0
            self.target_cursor_x = candidates[0].x
            self.target_cursor_y = candidates[0].y
            self.state = STATE_TARGET
            self.add_message(
                f"Casting {spell['name']}... select target! Arrows to aim, ENTER to cast.",
                'info')
            return

        # Non-targeted spells: go straight to quiz
        self.player.mp -= mp_cost
        self._start_spell_quiz(spell, spell_id, target=None)

    def _staff_spell_ease(self) -> int:
        """How many tiers easier the weapon in the hero's hand makes a spell's
        science question (``spell_tier_ease``: the Staff of Emrys). 0 for any
        other weapon, none, or one pickled before the field."""
        w = getattr(getattr(self, 'player', None), 'weapon', None)
        try:
            return max(0, int(getattr(w, 'spell_tier_ease', 0) or 0))
        except (TypeError, ValueError):
            return 0

    def _start_spell_quiz(self, spell, spell_id, target):
        """v2.12.0 spellcast: ONE science threshold=1 quiz at the spell's tier.
        MP was already deducted in _invoke_spell (before this call) so it is
        consumed regardless of success -- fail = fizzle, success = effect fires
        at the spell's fixed magnitude (from spell.power dice string). The old
        escalator-chain casting was retired -- tier now drives BOTH the science
        quiz difficulty AND the effect magnitude (baked into spell.power at
        author-time). Parallels the v2.10.0 scroll + v2.11.0 wand contracts.
        """
        if target is not None and hasattr(self, '_ring_veil_slips'):
            self._ring_veil_slips()          # a spell at a foe is a strike
        self.state = STATE_QUIZ
        self.quiz_title = f"CAST {spell['name'].upper()}  --  SCIENCE"

        def on_complete(result):
            self.state = STATE_PLAYER
            if not result.success:
                # MP was already deducted before the quiz started. Fizzle
                # burns the MP as the cost of the failed attempt.
                self.add_message(
                    f"The {spell['name']} fizzles -- MP wasted.", 'warning')
                self._advance_turn()
                return
            _snd.play('spell_cast')
            self._apply_spell_effect(spell, target)
            # Chain-equip passive: double_cast_at_peak_tier (Robe of the Magus
            # T5). v2.12.0: no chain, so this now fires on every SUCCESSFUL
            # cast at the spell's peak tier (T5).
            # (Never at a foe the first casting killed: "Holy fire smites the
            # Goblin for 2067 damage!" was said of a corpse.)
            if (int(spell.get('tier', spell.get('quiz_tier', 1))) >= 5
                    and (target is None or getattr(target, 'alive', False))):
                from chain_passives import player_has_passive
                if player_has_passive(self.player, 'double_cast_at_peak_tier'):
                    self.add_message(
                        "The Robe of the Magus weaves the spell a second time!",
                        'success')
                    self._apply_spell_effect(spell, target)
            self._seeker_event('spell_cast', spell=spell_id)
            _qs_spell = getattr(self, 'quirk_system', None)
            if _qs_spell:
                hp_pct = self.player.hp / max(1, self.player.max_hp)
                _qs_spell.on_spell_cast(hp_pct)
            self._advance_turn()

        # v2.12.0: threshold=1 at the spell's authoritative tier.
        # spellbook_chain_bonus (Ring of Scheherazade T4+) now REDUCES cast
        # tier by N -- parallels how grammar_chain_cap_bonus reduces the
        # scroll-read tier in v2.10.0 and wand.tier is authoritative for
        # v2.11.0. A T4 spell cast at effective T3 is easier science.
        _effective_tier = int(spell.get('tier', spell.get('quiz_tier', 1)))
        try:
            from chain_passives import get_spellbook_chain_bonus
            _effective_tier = max(1, _effective_tier - get_spellbook_chain_bonus(self.player))
        except ImportError:
            pass
        # A staff that eases the art (the Staff of Emrys: Merlin moved the
        # Giants' Dance by art where strength failed): the question is that
        # much easier; the spell's power is still its own tier's.
        _effective_tier = max(1, _effective_tier - self._staff_spell_ease())

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='science',
            tier=_effective_tier,
            callback=on_complete,
            threshold=1,
            total_qs=1,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('science'),
            base_seconds=self.player.get_quiz_timer('science'),
        )

    def _spell_damage(self, base_dmg: int, chain: int = 5, healing: bool = False) -> int:
        """Chain combat v2 (2026-09-07): scale by INT + chain-equip passives +
        per-tier multiplier (see _MAGIC_TIER_MULT). The `chain` arg is retained
        for back-compat but is a no-op (spells retired chain scaling in
        v2.12.0). The active spell's tier is read from `self._active_spell_tier`
        which `_apply_spell_effect` sets at the top of every cast.
        """
        from chain_passives import apply_spell_damage_passives
        tier = int(getattr(self, '_active_spell_tier', 5) or 5)
        tier_mult = (HEAL_TIER_MULT if healing else MAGIC_TIER_MULT).get(tier, 1.5)
        dmg, c, a = apply_spell_damage_passives(
            self.player, base_dmg * tier_mult * int_damage_factor(self.player.INT),
            destructive=not healing)
        self._last_spell_crit, self._last_spell_anti_being = c, a
        return max(1, int(dmg))

    def _apply_spell_effect(self, spell: dict, target=None):
        """Cast a learned spell (_cast_spell_effect). The Heart of Ahriman's
        double waits for "your next destructive spell": a damage spell works
        out its damage before it knows whether anything is in reach, so an
        area spell into an empty room spent the charge on nothing. If the
        cast hurt no creature, the charge is given back."""
        charged = bool(getattr(self.player, '_anti_being_charged', False))
        before = [(m, m.hp) for m in self.monsters if m.alive] if charged else ()
        self._last_spell_anti_being = False
        self._mm_acting(self._cast_spell_effect, spell, target)  # (a hostile act ends sanctuary)
        if (charged and not getattr(self.player, '_anti_being_charged', False)
                and getattr(self, '_last_spell_anti_being', False)
                and not any((not m.alive) or m.hp < hp for m, hp in before)):
            self.player._anti_being_charged = True
            self._last_spell_anti_being = False

    def _cast_spell_effect(self, spell: dict, target=None):
        """v2.12.0: apply a learned spell's effect at its FIXED per-tier
        magnitude. spell.power is authoritative for damage/heal dice; durations,
        radii and reach are the base figure times int_reach(INT). Called with the
        target monster already resolved (or None for self/AOE spells).
        """
        effect = spell['effect']
        power  = spell.get('power', '')
        # Words of power are heard (src/senses.py).
        _noise = getattr(self, '_make_noise', None)
        if _noise:
            _noise('spell')

        # v2.12.0: chain retired; `chain` stays as a constant for the handler
        # bodies that still take it. `chain_scale` is now Intelligence's reach.
        chain = 5
        # Intelligence lengthens and widens what a spell does (decision D2).
        chain_scale = int_reach(self.player.INT)

        # Chain combat v2: publish the active spell's tier so _spell_damage can
        # read the per-tier multiplier. Default 5 keeps callers that go through
        # this handler safe if a legacy spell ever ships without `tier`.
        self._active_spell_tier = int(spell.get('tier', 5) or 5)

        # The MONSTERS AND MAGIC spells (game_wards.py).
        if self._mm_cast(spell, target, chain_scale):
            return

        # Handle the two spell-specific effects not in wand system
        if effect == 'displacement_self':
            dur = max(5, int(20 * chain_scale))
            self.player.add_effect('displacement', dur)
            dur = turns_now(self.player, 'displacement', dur)
            self.add_message(f"Your image displaces! ({quantity(dur, 'turn')})", 'success')
            return

        if effect == 'mass_ice':
            from dice import roll
            base_dmg = roll(power) if power else 10
            scaled   = self._spell_damage(base_dmg, chain)
            hit = 0
            for m in list(self.monsters):
                if self._in_spell_sight(m):
                    hit += 1 if _hero_sees(self, m) else 0
                    m.take_damage(scaled, 'cold')
                    if not m.alive:
                        self._on_monster_killed(m)
            self.add_message(
                # Breath of Boreas shares this handler: each is named as itself.
                f"{spell.get('name', 'Ice Storm')}! {quantity(hit, 'monster')} "
                f"{'takes' if hit == 1 else 'take'} {scaled} cold dmg",
                'success')
            return

        if effect == 'mass_fire':
            from dice import roll
            base_dmg = roll(power) if power else 10
            scaled   = self._spell_damage(base_dmg, chain)
            hit = 0
            for m in list(self.monsters):
                if self._in_spell_sight(m):
                    hit += 1 if _hero_sees(self, m) else 0
                    actual = m.take_damage(scaled, 'fire')
                    if not m.alive:
                        self._on_monster_killed(m)
            self.add_message(
                f"Fireball! {quantity(hit, 'monster')} {'takes' if hit == 1 else 'take'} {scaled} fire dmg",
                'success')
            return

        if effect == 'knock_spell':
            # Find nearest locked container within 3 tiles
            px, py = self.player.x, self.player.y
            best, best_d = None, 999
            for item in self.ground_items:
                if isinstance(item, Container) and getattr(item, 'locked', True) \
                        and not item.opened:
                    d = abs(item.x - px) + abs(item.y - py)
                    if d <= 3 and d < best_d:
                        best, best_d = item, d
            if best:
                self.add_message(
                    f"Click! The {self._bare_name(best)} unlocks magically!", 'success')
                self._open_unlocked_chest(best)
            else:
                self.add_message("No locked containers nearby to open.", 'info')
            return

        if effect == 'detect_monsters_spell':
            dur = max(5, int(20 * chain_scale))
            self.player.add_effect('clairvoyant', dur)
            dur = turns_now(self.player, 'clairvoyant', dur)
            count = sum(1 for m in self.monsters if m.alive)
            self.add_message(
                f"Your senses expand -- {quantity(count, 'creature')} revealed for {quantity(dur, 'turn')}!", 'success')
            return

        if effect == 'teleport_away_spell':
            # Target nearest visible monster, or self-teleport if none
            # Bosses CAN be teleported — they stay aggro'd and come back
            target_m = self._nearest_visible_monster()
            if target_m and getattr(target_m, 'stationary', False):
                # The Black Knight never leaves his bridge (MON-09).
                self.add_message(f"{the_name(target_m)} stands his ground; the magic slides off him.",
                                 'warning')
            elif target_m:
                _spring_at(self, target_m)
                _bodies = self._occupants()
                floors = [(x, y) for y in range(self.dungeon.height)
                          for x in range(self.dungeon.width)
                          if self.dungeon.is_walkable(x, y)
                          and (x, y) not in _bodies          # hero, pets, escorts (INT-11)
                          and not monster_at_tile(self.monsters, x, y) is not None]
                floors = self._teleport_monster_landings(target_m, floors)
                if floors:
                    nx, ny = random.choice(floors)
                    target_m.x, target_m.y = nx, ny
                    self.add_message(
                        f"{the_name(target_m)} vanishes in a flash of light!", 'success')
                else:
                    self.add_message("The spell fizzles -- no safe destination found.", 'warning')
            else:
                # No visible monsters — teleport self
                self._teleport_player()
                self.add_message("You teleport to a new location!", 'success')
            return

        # Scale extra_heal duration/amount
        if effect == 'extra_heal':
            from dice import roll
            base = roll(power) if power else 8
            _tier = int(getattr(self, '_active_spell_tier', 1) or 1)
            healed = _mend(self._spell_damage(base, chain, healing=True),
                           self.player.max_hp, SPELL_HEAL_SHARE.get(_tier, 0.45))
            got = self.player.restore_hp(healed)
            self.add_message(grave_rot.told(self.player, got, "You are healed for {n} HP!"), 'success')
            return

        # Army of Darkness: summon undead pet horde
        if effect == 'summon_undead_horde':
            count = 5            # five, as the spell says, whatever the caster's mind
            self._summon_undead_pets(count)
            self.add_message(
                f"The dead rise to serve you! {count} undead minions summoned!",
                'success')
            return

        # Cleanse: remove one negative status effect
        if effect == 'cleanse_self':
            from status_effects import EFFECT_INFO, ailments_on
            active = ailments_on(self.player)
            if active:
                removed = active[0]
                self.player.status_effects.pop(removed, None)
                _label = EFFECT_INFO.get(removed, (removed.replace('_', ' ').title(),))[0]
                self.add_message(f"Cleansed! {_label} removed.", 'success')
            else:
                self.add_message("You have no ailments to cleanse.", 'info')
            return

        # Empower: next melee attack deals 3x damage
        if effect == 'empower_next':
            self.player.status_effects['empowered'] = -1    # until the next strike (combat pops it)
            self.add_message("Arcane power surges through your weapon! Next attack deals 3x damage!", 'success')
            return

        # Summon Guardian: temporary pet ally
        if effect == 'summon_guardian':
            from pet_system import Pet, random_species
            px, py = self.player.x, self.player.y
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    nx, ny = px + dx, py + dy
                    if (nx, ny) in self._occupants():      # hero, pets, escorts (PET-05)
                        continue
                    if not self.dungeon.is_walkable(nx, ny):
                        continue
                    if monster_at_tile(self.monsters, nx, ny) is not None:
                        continue
                    species = random_species()
                    pet = Pet(species, nx, ny)
                    pet.level = SUMMON_GUARDIAN_LEVEL
                    pet._refresh_stats()
                    self._companions_to_stasis()     # one companion at a time
                    self.pets.append(pet)
                    self.add_message(
                        f"{self._a_or_an(pet.name).capitalize()} materializes to guard you!", 'success')
                    return
            self.add_message("No room to summon a guardian.", 'warning')
            return

        # Meteor: massive AoE fire damage
        if effect == 'meteor':
            from dice import roll as _roll_m
            base_dmg = _roll_m(power) if power else 20
            scaled = self._spell_damage(base_dmg, chain)
            visible_monsters = [m for m in self.monsters if self._in_spell_sight(m)]
            kills = 0
            for m in visible_monsters:
                actual = m.take_damage(scaled, 'fire')
                if not m.alive:
                    self._on_monster_killed(m)
                    kills += 1
            self.add_message(
                f"A meteor crashes down! {quantity(len(visible_monsters), 'creature')} "
                f"{'takes' if len(visible_monsters) == 1 else 'take'} {scaled} fire damage! "
                f"({kills} slain)", 'success')
            return

        # Time Freeze: freeze all monsters
        if effect == 'time_freeze':
            dur = max(3, int(5 * chain_scale))
            count = 0
            _named = 0
            laid = []
            import holds                  # the whole floor, but never past a gut round him
            for m in holds.strikable(self.player, self.monsters):
                # Counted as they are held: a swarm cannot be held still
                # (status_immune), and a named foe still steadying shakes it off.
                if m.alive and (got := m.add_effect('paralyzed', dur)):
                    count += 1
                    laid.append(got)
                    _named += 1 if m._is_named_foe() else 0
            self.add_message(
                f"TIME FREEZES! {quantity(count, 'creature')} locked in place for {turns_span(laid, dur)}!", 'success')
            if _named:
                from monster import NAMED_FOE_CONTROL_CAP as _cap
                self.add_message(
                    f"The greatest of them will not be held so long: {quantity(_cap, 'turn')} at most.", 'warning')
            return

        # Light spell (2026-11-19): a light that stays about the hero for
        # turns from Intelligence (lights.spell_turns, data/lights.json), not
        # a spot of map lit once (nobody cast that). Its sight is the light
        # status's; lights do not add up, so a hero with a brighter lantern
        # gains nothing more by it. A second cast adds to what is left.
        if effect == 'light':
            import lights
            if self.player.status_effects.get('light', 0) == -1:
                self.add_message(lights.line('spell_held'), 'info')
                return
            self.player.add_effect('light', lights.spell_turns(self.player.INT),
                                   cap=lights.spell_cap())
            turns = int(self.player.status_effects.get('light', 0) or 0)
            self._refresh_fov()
            self.add_message(lights.line('spell', sight=lights.status_glow(self.player)[0], turns=turns),
                             'success')
            return

        # --- 2026 SPELL EXPANSION: new self/AOE handlers --------------------

        # Cone of Cold — AOE cold damage to all visible monsters within 5 tiles
        if effect == 'cone_of_cold':
            from dice import roll as _roll_co
            base_dmg = _roll_co(power) if power else 14
            scaled = self._spell_damage(base_dmg, chain)
            px, py = self.player.x, self.player.y
            hit = 0
            for m in list(self.monsters):
                if not m.alive: continue
                if not self._in_spell_sight(m): continue
                if max(abs(m.x - px), abs(m.y - py)) > 5: continue
                hit += 1 if _hero_sees(self, m) else 0
                m.take_damage(scaled, 'cold')
                # Apply frozen briefly
                dur = max(2, int(4 * chain_scale))
                m.add_effect('frozen', dur)
                if not m.alive:
                    self._on_monster_killed(m)
            self.add_message(
                f"A cone of cold blasts outward! {quantity(hit, 'creature')} {'takes' if hit == 1 else 'take'} "
                f"{scaled} cold dmg + frozen!", 'success')
            return

        # Mass Polymorph — polymorph every visible monster
        if effect == 'mass_polymorph':
            count = 0
            for m in list(self.monsters):
                if not m.alive: continue
                if not self._in_spell_sight(m): continue
                # Bosses and named foes are immune, and so is the Stray Kids
                # band, as to the wand and the spell (bug bash WB-C06, WB-D06).
                if _resists_polymorph(m): continue
                # Crude polymorph: weaken HP + AC + speed to a "small animal"
                m.max_hp = max(1, m.max_hp // 4)
                m.hp = min(m.hp, m.max_hp)
                m.thac0 = min(20, m.thac0 + 8)
                m.speed = min(m.speed, 6)
                count += 1
            self.add_message(
                f"Mass Polymorph! {quantity(count, 'creature')} "
                f"{'becomes a small animal' if count == 1 else 'become small animals'}!", 'success')
            return

        # Meteor Swarm — multiple meteors, each hitting all visible
        if effect == 'meteor_swarm':
            from dice import roll as _roll_ms
            shots = max(2, chain)   # chain 1 = 2 meteors, chain 5 = 5 meteors
            base_dmg = _roll_ms(power) if power else 18
            # One cast's damage, shared between its meteors.
            scaled_per = max(1, self._spell_damage(base_dmg, chain) // shots)
            total = 0
            for _ in range(shots):
                hit = 0
                for m in list(self.monsters):
                    if not m.alive: continue
                    if not self._in_spell_sight(m): continue
                    m.take_damage(scaled_per, 'fire')
                    if not m.alive:
                        self._on_monster_killed(m)
                    hit += 1
                total += hit
            self.add_message(
                f"Meteor Swarm! {quantity(shots, 'meteor')} {'falls' if shots == 1 else 'fall'} — "
                f"{quantity(total, 'hit')}, {scaled_per} fire dmg each!", 'success')
            return

        # Storm of Vengeance — chain lightning to ALL visible monsters
        if effect == 'storm_of_vengeance':
            from dice import roll as _roll_sv
            base_dmg = _roll_sv(power) if power else 20
            scaled = self._spell_damage(base_dmg, chain)
            hit = 0
            for m in list(self.monsters):
                if not m.alive: continue
                if not self._in_spell_sight(m): continue
                hit += 1 if _hero_sees(self, m) else 0
                m.take_damage(scaled, 'lightning')
                # Stun chance from the thunder
                if random.random() < 0.40:
                    m.add_effect('stunned', max(2, int(4 * chain_scale)))
                if not m.alive:
                    self._on_monster_killed(m)
            self.add_message(
                f"Storm of Vengeance breaks overhead! {quantity(hit, 'creature')} {'takes' if hit == 1 else 'take'} "
                f"{scaled} lightning + stun!", 'success')
            return

        # Gate — summon a higher-tier guardian pet (boosted vs summon_guardian)
        if effect == 'gate':
            from pet_system import Pet, random_species
            px, py = self.player.x, self.player.y
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    nx, ny = px + dx, py + dy
                    if (nx, ny) in self._occupants(): continue   # hero, pets, escorts
                    if not self.dungeon.is_walkable(nx, ny): continue
                    if monster_at_tile(self.monsters, nx, ny) is not None: continue
                    species = random_species()
                    pet = Pet(species, nx, ny)
                    pet.level = GATE_ALLY_LEVEL
                    pet._refresh_stats()
                    pet.hp = pet.max_hp
                    self._companions_to_stasis()     # one companion at a time
                    self.pets.append(pet)
                    self.add_message(
                        f"A gate opens! {self._a_or_an(pet.name).capitalize()} (lv {pet.level}) "
                        f"steps through to serve you!", 'success')
                    return
            self.add_message("The gate flickers — no room nearby to manifest.", 'warning')
            return

        # --- Mapping (T2) / Greater Mapping (T4): reveal the entire floor ---
        # v2.12.0: T2 reveals layout only; T4 also grants clairvoyant
        # (creatures + items visible for 20 turns).
        if effect == 'mapping':
            for y in range(self.dungeon.height):
                for x in range(self.dungeon.width):
                    self.dungeon.explored.add((x, y))
            _stier = int(spell.get('tier', spell.get('quiz_tier', 2)))
            if _stier >= 4:
                self.player.add_effect('clairvoyant', 20)
                self.add_message(
                    "The full floor blooms in your mind -- layout, foes, and treasure!",
                    'success')
            else:
                self.add_message(
                    "The full layout of this floor floods your mind!", 'success')
            return

        # --- Turn Undead: holy damage + fear to visible undead ---
        if effect == 'turn_undead':
            from dice import roll as _roll_tu
            base_dmg = _roll_tu(power) if power else 8
            scaled = self._spell_damage(base_dmg, chain)
            undead = [
                m for m in self.monsters
                if self._in_spell_sight(m) and _is_undead(m)
            ]
            if undead:
                # Its own length (spells.py 'duration': Cockcrow 4).
                fear_dur = max(3, int(int(spell.get('duration', 8)) * chain_scale))
                fled = 0
                for m in undead:
                    m.take_damage(scaled, 'holy')
                    # What cannot be frightened does not run (status_immune).
                    if m.add_effect('feared', fear_dur) and m.alive:
                        fled += 1
                    if not m.alive:
                        self._on_monster_killed(m)
                self.add_message(
                    f"Holy light blazes! {len(undead)} undead take {scaled} holy damage"
                    + _turned_tail(fled, len(undead), " and flee in terror!"), 'success')
            else:
                self.add_message(
                    "Holy light flares but no undead are present.", 'info')
            return

        # --- Annihilation: kill all non-boss monsters in sight below HP threshold ---
        # v2.15+ audit sync: chain scaling retired. Fossil expression
        # `0.10 + chain * 0.05` pinned at chain=5 (0.35) since that's what has
        # been shipping. Hardcode the intended 35% HP threshold.
        if effect == 'annihilate':
            threshold_pct = 0.35
            visible_monsters = [
                m for m in self.monsters
                if self._in_spell_sight(m)
            ]
            slain, struck = 0, 0
            for m in visible_monsters:
                is_boss = _is_big_foe(m)
                if is_boss:
                    # Bosses take heavy fixed damage but are never instakilled
                    actual = m.take_damage(_big_foe_bite(m, 0.25, self.dungeon_level))
                    if actual > 0:
                        struck += 1
                    if not m.alive:
                        self._on_monster_killed(m)
                elif m.hp <= m.max_hp * threshold_pct:
                    m.hp = 0
                    m.alive = False
                    self._on_monster_killed(m)
                    slain += 1
                else:
                    # Above threshold: take a large bite (max_hp // 3)
                    actual = m.take_damage(max(10, m.max_hp // 3))
                    if actual > 0:
                        struck += 1
                    if not m.alive:
                        self._on_monster_killed(m)
                        slain += 1
            self.add_message(
                f"ANNIHILATION! {slain} weakened creatures vaporized, "
                f"{struck - slain if struck > slain else 0} more crippled. "
                f"(threshold {int(threshold_pct*100)}%)", 'success')
            return

        # --- Mass Sleep / Mass Paralyze: lock all visible monsters ---
        # `mass_sleep_spell` (T3), `deep_slumber` (T5) and `mass_paralyze_spell`
        # (T5) share this effect; the spell's family decides which it is.
        if effect == 'mass_sleep':
            # Two different things (they were one: Deep Slumber and Mass
            # Paralyze were the same spell under two names). The sleep
            # family puts the room to sleep for a long time, and a blow wakes
            # the one it lands on: for slipping past, or taking them one at a
            # time. The paralyze family holds them through blows, briefly.
            _stier = int(spell.get('tier', spell.get('quiz_tier', 2)))
            if spell.get('spell_family') == 'paralyze':
                status_name, dur = 'paralyzed', 8
            else:
                status_name, dur = 'sleeping', (20 if _stier >= 4 else 10)
            dur = max(2, int(dur * chain_scale))          # Intelligence: reach
            visible_monsters = [
                m for m in self.monsters
                if self._in_spell_sight(m)
            ]
            affected = 0
            laid = []
            for m in visible_monsters:
                got = self._inflict(m, status_name, dur)[0]
                if got and _hero_sees(self, m):
                    affected += 1
                    laid.append(got)
            self.add_message(
                f"{spell['name']}! {affected}/{sum(1 for m in visible_monsters if _hero_sees(self, m))} creatures "
                f"{status_name} for {turns_span(laid, dur)}!", 'success')
            return

        # --- Mass Slow / Mass Fear / Mass Confuse: AOE status spells ---
        # v2.12.0: added handlers for the new mass-status spells introduced
        # in the family split (mass_slow_spell T3, terror_spell T5,
        # madness_spell T5). All target every visible non-boss with a bounded
        # duration. Bosses save via _boss_resist_cc.
        _MASS_STATUS = {
            'mass_slow':    ('slowed',   8),
            'mass_fear':    ('feared',   10),
            'mass_confuse': ('confused', 12),
        }
        if effect in _MASS_STATUS:
            status_name, base_dur = _MASS_STATUS[effect]
            base_dur = max(2, int(base_dur * chain_scale))     # Intelligence: reach
            visible_monsters = [
                m for m in self.monsters
                if self._in_spell_sight(m)
            ]
            affected = 0
            laid = []
            for m in visible_monsters:
                got = self._inflict(m, status_name, base_dur)[0]
                if got and _hero_sees(self, m):
                    affected += 1
                    laid.append(got)
            self.add_message(
                f"{spell['name']}! {affected}/{sum(1 for m in visible_monsters if _hero_sees(self, m))} creatures "
                f"{status_name} for {turns_span(laid, base_dur)}!", 'success')
            return

        # --- Detect Magic / Identify / Omnisight: reveal magical item BUC ---
        # v2.12.0: three-tier family. T1 detect_magic reveals FLOOR items in
        # sight. T3 identify_spell also reveals PACK items. T5 omnisight
        # reveals everything (ruling C15, 2026-11-22): every item on the whole
        # floor, in the pack and worn (all slots, the belt too).
        if effect == 'identify_item':
            from items import Wand, Scroll, Spellbook, Corpse, buc_known_to
            _stier = int(spell.get('tier', spell.get('quiz_tier', 1)))
            _all = _stier >= 5
            revealed = 0
            for it in self.ground_items:
                if _all:
                    if (not isinstance(it, Corpse) and hasattr(it, 'buc_known')
                            and not buc_known_to(it, self.player)):
                        it.buc_known = True
                        revealed += 1
                elif (it.x, it.y) in self.visible and isinstance(it, (Wand, Scroll, Spellbook)):
                    if hasattr(it, 'buc_known'):
                        it.buc_known = True
                    revealed += 1
            inv_reveals = 0
            if _stier >= 3:
                for it in self.player.inventory:
                    if ((isinstance(it, (Wand, Scroll, Spellbook))
                         or (_all and not isinstance(it, Corpse)))
                            and hasattr(it, 'buc_known')
                            and not buc_known_to(it, self.player)):
                        it.buc_known = True
                        inv_reveals += 1
            eq_reveals = 0
            if _stier >= 5:
                equipped = []
                if self.player.weapon:
                    equipped.append(self.player.weapon)
                if self.player.ranged_weapon:
                    equipped.append(self.player.ranged_weapon)
                equipped.extend(s for s in self.player.armor_slots if s)
                if self.player.shield:
                    equipped.append(self.player.shield)
                equipped.extend(s for s in getattr(self.player, 'accessory_slots', []) if s)
                am = getattr(self.player, 'amulet_slot', None)
                if am:
                    equipped.append(am)
                belt = getattr(self.player, 'belt_slot', None)
                if belt:
                    equipped.append(belt)
                for it in equipped:
                    if hasattr(it, 'buc_known') and not buc_known_to(it, self.player):
                        it.buc_known = True
                        eq_reveals += 1
            bits = []
            if revealed:
                bits.append(f"{revealed} on the floor")
            if inv_reveals:
                bits.append(f"{inv_reveals} in your pack")
            if eq_reveals:
                bits.append(f"{eq_reveals} equipped")
            if bits:
                self.add_message(
                    "Magical auras shimmer! " + ", ".join(bits) + " revealed.", 'success')
            else:
                self.add_message("No magical auras detected nearby.", 'info')
            return

        # --- Wish: bounded grab-bag of high-value boons ---
        # Not infinite wish (that would break the curve). One of:
        #   * full restore (HP+SP+MP)
        #   * +1 to a random primary stat
        #   * permanent buff (regenerating 50, life_save, etc.)
        if effect == 'wish':
            outcomes = [
                ('full_restore', 'You feel utterly whole -- HP, SP, and MP restored to full!'),
                ('stat_bonus',   None),  # message generated dynamically
                ('strong_buff',  None),  # message generated dynamically
            ]
            kind, _msg = random.choice(outcomes)
            if kind == 'stat_bonus' and self.player.fortune_stat_room() <= 0:
                kind = 'strong_buff'      # the run's allowance of lucky points is spent
            if kind == 'full_restore':
                # Through disease like any heal (ruling D5, 2026-11-22).
                self.player.restore_hp(self.player.max_hp - self.player.hp)
                self.player.sp = self.player.max_sp
                self.player.mp = self.player.max_mp
                whole = ("WISH GRANTED! You feel utterly whole -- "
                         "HP, SP, and MP restored!")
                said = grave_rot.whole(self.player, whole)
                if said != whole:
                    said = f"WISH GRANTED! SP and MP restored. {said}"
                self.add_message(said, 'success')
            elif kind == 'stat_bonus':
                stat = random.choice(['STR', 'CON', 'DEX', 'INT', 'WIS', 'PER'])
                old = getattr(self.player, stat)
                self.player.gain_fortune_stat(stat, 1)
                self.add_message(
                    f"WISH GRANTED! {stat}: {old} -> {getattr(self.player, stat)} "
                    f"", 'success')
            else:  # strong_buff
                buff, dur, label = random.choice([
                    ('regenerating', 50, 'Regenerating'),
                    ('life_save',    50, 'Life Save'),
                    ('shielded',     30, 'Shielded'),
                    ('hasted',       20, 'Hasted'),
                    ('reflecting',   25, 'Reflecting'),
                ])
                self.player.add_effect(buff, dur)
                dur = turns_now(self.player, buff, dur)
                self.add_message(
                    f"WISH GRANTED! {label} for {quantity(dur, 'turn')}!", 'success')
            return

        # Scale status durations for self-buff spells
        _SELF_BUFF_DURATIONS = {
            'shield_self':       ('shielded',    12),
            'haste_self':        ('hasted',      10),
            'invisibility_self': ('invisible',   15),
            'reflect_self':      ('reflecting',  15),
            # 2026 spell expansion — self buffs that re-use existing statuses
            'stoneskin_self':    ('shielded',    25),    # longer shielded; "skin of stone"
            'counterspell_self': ('magic_resist', 12),   # anti-spell shield
            'foresight_self':    ('clairvoyant', 30),    # long detect-all
            'resurrection_self': ('life_save',   50),    # one-shot revive
            'greater_invis_self': ('invisible',  25),    # longer invis
            # Missing-handler audit: phase_door + levitate were falling through.
            'phase_self':        ('phasing',     15),    # walk through walls
            'levitation_self':   ('levitating',  12),    # float over floor traps
            # v2.15+ audit sync: T3 Magic Shield needs its own duration
            # (T1 mage_armor_spell = 12; T3 magic_shield_spell = 20). And
            # T5 Greater Haste needs to be meaningfully longer than T2 Haste
            # (10) — T5 = 20 turns.
            'magic_shield_self': ('shielded',    20),
            'greater_haste_self': ('hasted',     20),
        }
        if effect in _SELF_BUFF_DURATIONS:
            eff_name, base_dur = _SELF_BUFF_DURATIONS[effect]
            from status_effects import MAX_EFFECT_DURATION as _MAXD
            dur = min(_MAXD, max(2, int(base_dur * chain_scale)))
            self.player.add_effect(eff_name, dur)
            dur = turns_now(self.player, eff_name, dur)     # what is applied is what is said
            if effect == 'invisibility_self':
                # "Vanish from sight for 15 turns; breaks on attack": a strike
                # while it runs ends it (_ring_veil_slips). It never did, so
                # Greater Invisibility ("attacking does NOT break it") was
                # only the longer of two equal spells.
                self.player._spell_veil_until = int(self.turn_count) + int(dur)
            elif effect == 'greater_invis_self':
                self.player.__dict__.pop('_spell_veil_until', None)
            # MK-10: the status's display name, not its raw id ("magic_resist")
            from status_effects import EFFECT_INFO as _EI
            _shown = (_EI.get(eff_name) or (eff_name.replace('_', ' ').title(),))[0]
            self.add_message(
                f"{spell['name']} -- {_shown} for {quantity(dur, 'turn')}!", 'success')
            return

        # v2.15.0 fix: teleport_self (blink_spell, elder_blink) had its handler
        # nested inside the `if target is not None:` block, but both spells set
        # `needs_target=False` — MP deducted, quiz ran, nothing happened.
        # Handle here at the top level so both variants fire.
        if effect == 'teleport_self':
            self._teleport_player()
            self.add_message(
                f"{spell['name']} -- space bends around you!", 'success')
            return

        # Targeted spells -- handle directly so we use the pre-found target
        if target is not None:
            from dice import roll as _roll
            # A spell cast at a lurker hand-aimed through its disguise
            # springs it (bug bash 5 MON-05).
            _spring_at(self, target)
            if effect == 'magic_missile':
                # v2.12.0: missile COUNT is tier-graded (T1 1 / T2 3 / T3 5 /
                # T4 7 / T5 not used -- annihilation replaces it). Each
                # missile rolls spell.power (1d4/2d4/3d4/4d6 per tier). INT
                # adds a gentle flat per-missile bonus.
                # v2.15+ audit sync: route per-missile damage through
                # _spell_damage so MAGIC_TIER_MULT applies (previously the
                # missile handler bypassed tier scaling entirely).
                _tier = int(spell.get('tier', spell.get('quiz_tier', 1)))
                _MISSILE_COUNT = {1: 1, 2: 3, 3: 5, 4: 7, 5: 9}
                missiles = _MISSILE_COUNT.get(_tier, 1)
                total_dmg = 0
                # One cast's damage, shared between its missiles: each used
                # to carry the whole of it, so seven missiles were seven
                # spells (2.2 weapon attacks from Force Storm). Each missile
                # still rolls spell.power, but the cast is reckoned once, so
                # its passives (a spell crit, the Heart of Ahriman's charge)
                # are the whole volley's: the first missile used to spend the
                # Heart's charge alone. sum/missiles**2 is the old per-missile
                # share, f(roll)/missiles, averaged over the volley.
                _rolls = [(_roll(power) if power else 4) for _ in range(missiles)]
                per_missile = max(1, self._spell_damage(sum(_rolls), chain) // (missiles * missiles))
                for _ in range(missiles):
                    if not target.alive:
                        break
                    total_dmg += target.take_damage(per_missile)     # C11
                self.add_message(
                    f"{missiles} magic missile{'s' if missiles > 1 else ''} "
                    f"strike{'s' if missiles == 1 else ''} {the_name(target, lower=True)} "
                    f"for {total_dmg} total damage!", 'success')
                self._announce_revive(target)
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'fire_bolt':
                base_dmg = _roll(power) if power else 8
                scaled = self._spell_damage(base_dmg, chain)
                actual = target.take_damage(scaled, 'fire')
                self.add_message(
                    f"A bolt of fire strikes {the_name(target, lower=True)} for {actual} damage!", 'success')
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'lightning_bolt':
                from combat import get_line_tiles
                base_dmg = _roll(power) if power else 10
                scaled = self._spell_damage(base_dmg, chain)
                px, py = self.player.x, self.player.y
                line = get_line_tiles(px, py, target.x, target.y)
                line_set = set(line)
                line_hits = [m for m in self.monsters
                             if m.alive and (m.x, m.y) in line_set and self._in_hero_reach(m)]
                seen_hits = [m for m in line_hits if _hero_sees(self, m)]
                stun_dur = max(1, int(3 * chain_scale))
                for lm in line_hits:
                    actual = lm.take_damage(scaled, 'lightning')
                    if actual > 0 and lm.alive:
                        self._inflict(lm, 'stunned', stun_dur)
                    if not lm.alive:
                        self._on_monster_killed(lm)
                if len(seen_hits) > 1:
                    self.add_message(
                        f"Lightning arcs through {quantity(len(seen_hits), 'creature')} for {scaled} damage!", 'success')
                elif seen_hits:
                    self.add_message(
                        f"Lightning strikes {the_name(seen_hits[0], lower=True)} for {scaled} damage!", 'success')
                elif line_hits:
                    self.add_message("The lightning crackles into something you cannot see!", 'success')
                else:
                    self.add_message("The lightning dissipates harmlessly.", 'info')
            elif effect == 'sleep_monster':
                got, why = self._inflict(target, 'sleeping', max(2, int(6 * chain_scale)))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} falls asleep for {{dur}} turns!",
                                    f"{the_name(target)} shrugs off the sleep!")
            elif effect == 'confuse_monster':
                # Axii holds longer than Confusion (spells.py 'duration').
                got, why = self._inflict(target, 'confused',
                                         max(2, int(int(spell.get('duration', 10)) * chain_scale)))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is confused for {{dur}} turns!",
                                    f"{the_name(target)} shrugs off the confusion!")
            elif effect == 'paralyze_monster':
                # Its own length (spells.py 'duration': Elf-Shot 3, Paralyze 12).
                got, why = self._inflict(target, 'paralyzed',
                                         max(2, int(int(spell.get('duration', 8)) * chain_scale)))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is paralyzed for {{dur}} turns!",
                                    f"{the_name(target)} resists the paralysis!")
            elif effect == 'aard_blast':
                base_dmg = _roll(power) if power else 10
                scaled = self._spell_damage(base_dmg, chain)
                actual = target.take_damage(scaled)
                stun = (self._inflict(target, 'stunned', max(1, int(3 * chain_scale)))[0]
                        if target.alive else 0)
                self.add_message(
                    f"Aard! A telekinetic blast strikes {the_name(target, lower=True)} for {actual} damage"
                    + (f" and stuns {pronouns(target)[1]}!" if stun else "!") + "", 'success')
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'slow_monster':
                # Yrden's own length (spells.py 'duration'): a close-range
                # sign holds longer than a spell cast from across the room.
                got, why = self._inflict(target, 'slowed',
                                         max(2, int(int(spell.get('duration', 8)) * chain_scale)))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is slowed for {{dur}} turns!",
                                    f"{the_name(target)} shrugs off the slowing magic!")
            elif effect == 'teleport_self':
                self._teleport_player()
                self.add_message("The Elder Blood bends space around you!", 'success')
            elif effect == 'smite':
                base_dmg = _roll(power) if power else 20
                scaled = self._spell_damage(base_dmg, chain)
                # holy -- bypasses resistances (physical = no multiplier);
                # through take_damage for the NPC / revive / wake rules (C11)
                scaled = target.take_damage(scaled)
                self.add_message(
                    f"Holy fire smites {the_name(target, lower=True)} for {scaled} damage!", 'success')
                self._announce_revive(target)
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'slow_monster_spell':
                got, why = self._inflict(target, 'slowed', max(4, int(10 * chain_scale)))
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is slowed for {{dur}} turns!",
                                    f"{the_name(target)} shrugs off the slowing magic!")
            elif effect == 'acid_arrow':
                base_dmg = _roll(power) if power else 8
                scaled = self._spell_damage(base_dmg, chain)
                actual = target.take_damage(scaled, 'acid')
                dot_dur = (self._inflict(target, 'poisoned', max(2, int(5 * chain_scale)))[0]
                           if target.alive else 0)
                self.add_message(
                    # Every acid spell shares this handler: each is named as itself.
                    f"{spell.get('name', 'Acid Arrow')} strikes {the_name(target, lower=True)} "
                    f"for {actual} damage!"
                    + (f" Acid burns for {quantity(dot_dur, 'turn')}!" if dot_dur
                       else (f" {pronouns(target)[0].capitalize()} resists the acid burn!"
                             if target.alive else ""))
                    + "", 'success')
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'drain_life_spell':
                base_dmg = _roll(power) if power else 10
                scaled = self._spell_damage(base_dmg, chain)
                actual = target.take_damage(scaled, 'drain')     # a drain (see the wand's)
                healed = self.player.restore_hp(actual)
                self.add_message(
                    f"You drain {actual} life from {the_name(target, lower=True)} and heal {healed} HP!", 'success')
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'fear_monster_spell':
                is_boss = _is_big_foe(target)
                if is_boss:
                    self.add_message(f"{the_name(target)} is too powerful to frighten!", 'warning')
                else:
                    # The status is the flight; no ai_pattern change (it never
                    # wore off, so the creature fled for good). The mindless
                    # and the galla know no fear (Monster.resists_control,
                    # status_immune), said only to a hero who knows them.
                    got, why = self._inflict(target, 'feared', max(3, int(10 * chain_scale)), roll=False)
                    self._say_inflicted(target, got, why,
                                        f"{the_name(target)} turns and flees in terror for {{dur}} turns!",
                                        f"{the_name(target)} stands {pronouns(target)[2]} ground.")
            elif effect == 'polymorph_spell':
                is_boss = _resists_polymorph(target)
                if is_boss:
                    self.add_message(f"{the_name(target)} resists the polymorph!", 'warning')
                else:
                    import json as _pjson
                    from monster import Monster as _PMon
                    from paths import data_path as _pdp
                    try:
                        with open(_pdp('data', 'monsters.json'), encoding='utf-8') as _pf:
                            _all_defs = _pjson.load(_pf)
                        # High chain biases toward weaker result
                        max_ml = max(1, target.min_level + 10 - chain * 3)
                        eligible = [k for k, v in _all_defs.items()
                                    if v.get('min_level', 1) <= max_ml
                                    and k != target.kind and v.get('frequency', 1) > 0
                                    and not _is_named_def(v)]
                        if not eligible:
                            eligible = [k for k, v in _all_defs.items()
                                        if k != target.kind and v.get('frequency', 1) > 0
                                        and not _is_named_def(v)]
                        kind = random.choice(eligible)
                        defn = {**_all_defs[kind], 'id': kind}
                        new_m = _PMon(defn, target.x, target.y)
                        self.add_message(_polymorph_swap(self, target, new_m), 'success')
                    except Exception:
                        self.add_message("The polymorph spell fizzles!", 'warning')
            elif effect == 'disintegrate_spell':
                # v2.12.0: T5 spell. Fixed 50% instakill vs non-bosses;
                # bosses get spell.power (10d8) damage instead.
                is_boss = _is_big_foe(target)
                kill_chance = 0.50
                if not is_boss and random.random() < kill_chance:
                    target.hp = 0
                    target.alive = False
                    self.add_message(
                        f"{the_name(target)} is disintegrated!", 'success')
                    self._on_monster_killed(target)
                else:
                    base_dmg = _roll(power) if power else 20
                    scaled = self._spell_damage(base_dmg, chain)
                    actual = target.take_damage(scaled)
                    if is_boss:
                        self.add_message(
                            f"{the_name(target)} resists disintegration but takes {actual} damage!",
                            'success')
                    else:
                        self.add_message(
                            f"{the_name(target)} partially resists! {actual} damage!",
                            'warning')
                    if not target.alive:
                        self._on_monster_killed(target)
            # --- 2026 SPELL EXPANSION: new targeted handlers --------------
            elif effect == 'frost_touch':
                base_dmg = _roll(power) if power else 4
                scaled = self._spell_damage(base_dmg, chain)
                actual = target.take_damage(scaled, 'cold')
                # Slow chance from the frost
                if random.random() < 0.50:
                    dur = max(2, int(5 * chain_scale))
                    dur, _resisted = self._boss_resist_cc(target, dur)
                    if not _resisted and dur > 0:
                        target.add_effect('slowed', dur)
                self.add_message(
                    # Cold Bolt shares this handler: each is named as itself.
                    f"{spell.get('name', 'Frost Touch')} chills {the_name(target, lower=True)} "
                    f"for {actual} cold dmg!", 'success')
                if not target.alive:
                    self._on_monster_killed(target)
            elif effect == 'chain_lightning_jump':
                # v2.12.0: Chain Lightning is a T4 spell. Arc count is fixed
                # per tier (3 extra jumps = 4 targets total). Each successive
                # arc deals 0.75x the previous arc's damage.
                base_dmg = _roll(power) if power else 12
                scaled = self._spell_damage(base_dmg, chain)
                hit_targets = [target]
                target.take_damage(scaled, 'lightning')
                if not target.alive:
                    self._on_monster_killed(target)
                _max_arcs = 3
                import holds
                remaining = [m for m in holds.strikable(self.player, self.monsters)
                             if m.alive and m not in hit_targets
                             and any(abs(m.x - h.x) + abs(m.y - h.y) <= 3
                                     for h in hit_targets)]
                remaining.sort(key=lambda m: abs(m.x - target.x) + abs(m.y - target.y))
                arc_dmg = scaled
                for _jm in remaining[:_max_arcs]:
                    arc_dmg = max(1, int(arc_dmg * 0.75))
                    _jm.take_damage(arc_dmg, 'lightning')
                    if not _jm.alive:
                        self._on_monster_killed(_jm)
                    hit_targets.append(_jm)
                self.add_message(
                    f"Forked Lightning arcs through {len(hit_targets)} targets!", 'success')
            elif effect == 'banishment':
                # Returns summoned/extraplanar entities — fey, demon, celestial, elemental
                tags = set(getattr(target, 'tags', []))
                BANISHABLE = {'fey', 'demon', 'celestial', 'elemental'}
                is_boss = _is_big_foe(target)
                if (tags & BANISHABLE) and not is_boss:
                    target.alive = False
                    target.hp = 0
                    # Sent away, not killed: _on_monster_killed (which the
                    # next turn's reaper runs for it) leaves no corpse or
                    # loot and does not call it slain; the kill count, kill
                    # quirks and the Seeker's kill still count (Brandon,
                    # 2026-11-06: "credit, no loot").
                    target._banished = True
                    # A banished thief drops the hero's things here and
                    # now: it does not take them to its home plane (CODE-03).
                    import theft as _theft
                    for _tmsg in _theft.give_back(self, target):
                        self.add_message(_tmsg, 'success')
                    self.add_message(
                        f"{the_name(target)} is banished back to {pronouns(target)[2]} home plane!",
                        'success')
                elif is_boss:
                    self.add_message(
                        f"{the_name(target)} is too anchored to this plane to banish.", 'warning')
                else:
                    # Non-extraplanar: brief paralyze as a consolation, if
                    # its nature allows it (a swarm cannot be held still).
                    dur = max(2, int(4 * chain_scale))
                    got, why = self._inflict(target, 'paralyzed', dur, roll=False)
                    if got:
                        self.add_message(
                            f"{the_name(target)} is a creature of this world — frozen in dread for {quantity(got, 'turn')} instead.", 'warning')
                    else:
                        self.add_message(
                            f"{the_name(target)} is a creature of this world, and stays."
                            + (f" {why}" if why else ''), 'warning')
            elif effect == 'power_word_kill':
                # Instakill if target HP at or below threshold; threshold scales
                # with player INT. Bosses immune.
                # v2.15+ audit sync: chain retired. Fossil expression
                # `INT * chain * 4` pinned at chain=5 (INT * 20).
                is_boss = _is_big_foe(target)
                # The word kills what is already this far gone: a share of the
                # target's own health, wider for a sharper mind.
                threshold = int(target.max_hp * min(
                    DEATH_WORD_CAP, DEATH_WORD_BASE + DEATH_WORD_PER_INT * self.player.INT))
                if not is_boss and target.hp <= threshold:
                    target.alive = False
                    target.hp = 0
                    self.add_message(
                        f"POWER WORD: KILL! {the_name(target)} drops dead. (threshold {threshold} HP)", 'success')
                    self._on_monster_killed(target)
                elif is_boss:
                    self.add_message(
                        f"{the_name(target)} resists the death-word but staggers!", 'warning')
                    # v2.15+ audit sync: chain retired -> `INT * chain` pinned at INT * 5.
                    target.take_damage(_wound(DEATH_WORD_STAGGER, target.max_hp, True))
                else:
                    self.add_message(
                        f"{the_name(target)} ({target.hp} HP) is too strong for the death-word "
                        f"(threshold {threshold}).", 'warning')
            elif effect == 'imprisonment':
                # Very long paralyze — effectively removes target from combat.
                # Through _inflict, so the line says what really holds: a big
                # foe's roll (half as long when it lands), what its nature
                # refuses (a swarm cannot be held still) and a named foe's
                # cap of a turn or two.
                dur = min(60, max(15, int(60 * chain_scale)))     # monster.MAX_EFFECT_DURATION
                got, why = self._inflict(target, 'paralyzed', dur)
                self._say_inflicted(target, got, why,
                                    f"{the_name(target)} is sealed in arcane stone for {{dur}} turns!",
                                    f"{the_name(target)} resists imprisonment!")
            elif effect == 'dispel_magic':
                # Strip ALL buffs from target. Player-applied DoTs (poison, bleed,
                # petrifying, burning) survive — those are the player's investment.
                from status_effects import BUFFS as _BUFFS
                stripped = 0
                for _e in list(target.status_effects):
                    if _e in _BUFFS:
                        target.status_effects.pop(_e, None)
                        stripped += 1
                if stripped:
                    self.add_message(
                        f"{quantity(stripped, 'enchantment')} on {the_name(target, lower=True)} "
                        f"{'is' if stripped == 1 else 'are'} dispelled!",
                        'success')
                else:
                    self.add_message(
                        f"{the_name(target)} has no magical buffs to dispel.", 'info')
            else:
                # Fallback: generic targeted damage
                from dice import roll as _r
                # Any targeted effect without a handler of its own is a plain
                # bolt: the same dice, tier and Intelligence rule as the rest.
                scaled = self._spell_damage(_r(power) if power else 6)
                actual = target.take_damage(scaled)
                self.add_message(f"The {effect.replace('_', ' ')} hits {the_name(target, lower=True)} for {actual} dmg!", 'success')
                if not target.alive:
                    self._on_monster_killed(target)

    # ------------------------------------------------------------------
    # Scroll reading  (s key -- grammar quiz; see ``Game._SCROLL_TABS``)
    # ------------------------------------------------------------------

    def _read_scroll(self, scroll: 'Scroll'):
        """v2.10.0 scroll-read: ONE grammar question at scroll.tier (regular
        scrolls) or THREE (unique artifact scrolls, quiz_threshold=3). Right
        = full effect at that tier. Wrong = scroll crumbles (unless
        single_copy or scroll_save_on_fail preserves it). The old
        escalator_chain scaling was retired -- tier now drives BOTH the
        quiz difficulty and the effect magnitude via _apply_scroll_effect's
        _tstep. This keeps high-freq scrolls as flow (one question, binary
        outcome, tier-scaled magnitude), consistent with the identify /
        harvest / cook philosophy.
        """
        if not self._gate('read', item=scroll):
            return
        display = self._bare_name(scroll)
        self.quiz_title = f"READING {display.upper()}  --  GRAMMAR"
        self.state = STATE_QUIZ
        _was_identified_before = getattr(scroll, 'identified', False) or \
            scroll.id in self.player.known_item_ids

        def on_complete(result):
            self.state = STATE_PLAYER
            result_success = bool(result.success)

            if not result_success:
                # Chain-equip passive: scroll_save_on_fail (Ring of Scheherazade).
                # On quiz fail, the scroll survives but is not identified.
                try:
                    from chain_passives import player_has_passive
                    _saved = player_has_passive(self.player, 'scroll_save_on_fail')
                except ImportError:
                    _saved = False
                # Quest scrolls (single-copy) survive a bad read AND keep their
                # mystery — the scroll's purpose is too heavy to be uncovered
                # by a half-read. Each one gets its own lore-flavored refusal.
                if getattr(scroll, 'single_copy', False) or _saved:
                    if scroll.id == 'scroll_lake_of_fire':
                        self.add_message(
                            "The words swim across the page. They are not for this hour, "
                            "not for this place. The scroll's heat fades back to stillness.",
                            'warning')
                    elif scroll.id == 'scroll_deaths_bane':
                        self.add_message(
                            "The names of Death grow heavy on the page. Steady your breath. "
                            "Try again when the words will hold.", 'warning')
                    elif _saved:
                        self.add_message(
                            "The Ring of Scheherazade steadies the page -- the scroll survives, unread.",
                            'warning')
                    else:
                        self.add_message(
                            "The page resists you. Its time is not now.", 'warning')
                    self._advance_turn()
                    return
                scroll.identified = True
                self.player.known_item_ids.add(scroll.id)
                self.player.remove_from_inventory(scroll)
                self.add_message(
                    "You stumble over the words -- the scroll crumbles unread.", 'warning'
                )
                self._advance_turn()
                return

            scroll.identified = True
            self.player.known_item_ids.add(scroll.id)
            self.player.remove_from_inventory(scroll)
            self.add_message(f"You read the {display}!", 'success')
            self._seeker_event('scroll_read', scroll=scroll.id)
            _qs_scroll = getattr(self, 'quirk_system', None)
            if _qs_scroll:
                _qs_scroll.on_scroll_read(scroll.id, was_identified=_was_identified_before)
            self._mm_acting(self._apply_scroll_effect, scroll)   # (a hostile act ends sanctuary)
            self._lore_powers_scroll_read()   # the Jiangshi's talisman (slice M)
            # If the scroll effect parked us in a picker state, don't burn
            # a turn here — the picker callback (or ESC) will advance. (A
            # monster family tier popup from Omnisight's corpse study is
            # queued, game_popups.PopupMixin: the read stays in play and costs its
            # turn.)
            if self.state == STATE_PLAYER:
                self._advance_turn()

        # v2.10.0: grammar_chain_cap_bonus (Ring of Scheherazade) now lowers
        # the READ TIER, not the threshold (which is normally 1 anyway).
        # A T3 scroll read at effective T2 is easier AND scales the effect
        # down accordingly via _apply_scroll_effect's _tstep -- see
        # chain_passives.py for the accessor.
        _effective_tier = int(getattr(scroll, 'tier', scroll.quiz_tier))
        try:
            from chain_passives import get_grammar_chain_cap_bonus
            _effective_tier = max(1, _effective_tier - get_grammar_chain_cap_bonus(self.player))
        except ImportError:
            pass

        _threshold = int(scroll.quiz_threshold)
        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='grammar',
            tier=_effective_tier,
            callback=on_complete,
            threshold=_threshold,
            total_qs=_threshold,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('grammar'),
            base_seconds=self.player.get_quiz_timer('grammar'),
        )

    @staticmethod
    def _reward_scroll_achievement(scroll_id: str) -> str:
        """The achievement a reward scroll's template names ('' if none)."""
        from items import load_items
        try:
            t = next((s for s in load_items('scroll') if s.id == scroll_id), None)
        except Exception:
            t = None
        if t is not None:
            return getattr(t, 'achievement', '') or ''
        return 'lake_of_fire' if scroll_id == 'scroll_deaths_bane' else ''

    @staticmethod
    def _scroll_num(scroll, key: str, default=None):
        """One of a scroll kind's own numbers (data/items/scroll.json: today's
        entry by id, so an old save's scroll reads today's data), by the
        copy's blessing (wards.field_of). Its card reads the same field
        (item_words), so the two cannot drift."""
        import wards
        return wards.field_of(wards.item_def('scroll', str(getattr(scroll, 'id', '') or '')),
                              key, getattr(scroll, 'buc', 'uncursed'), default)

    def _apply_scroll_effect(self, scroll: 'Scroll'):
        """v2.10.0: no chain arg. `_tstep` is derived from scroll.tier
        (0..4 for T1..T5) and drives the same 5-element ladders per effect
        that the old escalator_chain path used -- but now the tier is a
        FIXED property of the scroll (locked at spawn) rather than a
        variable chain length that the reader accumulated.

        2026-11-22: where a ladder was a number by tier (mapping, identify,
        light, confusion, sleep, haste, stopped time, protection, the
        enchantments), each kind keeps its own number in its data entry and
        the handler reads it there (``_scroll_num``), as its card does; the
        ladders still by `_tstep` are a heal's least share and the earth's
        (module constants the card reads), and the scopes of remove curse,
        teleport, charging, annihilation, great power and genocide.
        """
        from dice import roll
        effect = scroll.effect
        _scroll_buc = getattr(scroll, 'buc', 'uncursed')
        # Tier-step helper (v2.10.0). scroll.tier is 1..5 -> _tstep 0..4.
        # Same ladder indices as the old chain-based _tstep, so all the
        # existing 5-element magnitude tables below still work.
        _tstep = min(max(0, int(getattr(scroll, 'tier', scroll.quiz_tier)) - 1), 4)

        if self._mm_scroll(scroll):         # the MONSTERS AND MAGIC scrolls (game_wards.py)
            return

        if effect == 'heal':
            base = roll(scroll.power) if scroll.power else 10
            amount = _mend(max(1, int(base)), self.player.max_hp,
                           SCROLL_HEAL_SHARE[_tstep])
            if _scroll_buc == 'blessed':
                amount = amount * 2
            elif _scroll_buc == 'cursed':
                amount = max(1, amount // 2)
            got = self.player.restore_hp(amount)
            self.add_message(grave_rot.told(
                self.player, got, "Healing light washes over you -- {n} HP restored!"), 'success')

        elif effect == 'summon_stray_kids':
            # The Autographed Stray Kids Photo, spent: the band, alive, puts
            # on a short show round the hero (game_stray_kids.py).
            self._stray_kids_summon()

        elif effect == 'boss_reward':
            # The code is the Seeker's own for this boss's achievement (one
            # system for every code, seeker_codes.py). A scroll from an old
            # save has no `achievement`: its template in scroll.json does.
            aid = getattr(scroll, 'achievement', '') or self._reward_scroll_achievement(scroll.id)
            code = self._seeker_code(aid) if aid else None
            if code:
                self.add_message(f"[REWARD CODE: {code}]", 'loot')
                self.add_message("Show this code to Dad in real life for a reward!", 'success')
                self.add_message("You can re-read this scroll at any time to see the code again.", 'info')
            else:
                self.add_message("The seal names a reward, but no Seeker has claimed it. "
                                 "Choose your Seeker on the title screen (F4) to earn "
                                 "reward codes.", 'info')
            # Put the scroll back in inventory so the player can re-read it
            self.player.inventory.append(scroll)
            return  # skip the remove that the caller does

        elif effect == 'mapping':
            # The kind's own reach (data/items/scroll.json map_radius, 0 for
            # the whole floor; 2026-11-22: tier 1 mapped 6 tiles, a twentieth
            # of a floor, now 35, about half of one, and the whole floor from
            # Cartography on), and what the deeper charts also find
            # (map_finds): the doors hidden in the rock, the snares in the floor.
            radius = int(self._scroll_num(scroll, 'map_radius', 0) or 0)
            finds = set(self._scroll_num(scroll, 'map_finds', ()) or ())
            px, py = self.player.x, self.player.y
            if radius <= 0:
                for y in range(self.dungeon.height):
                    for x in range(self.dungeon.width):
                        self.dungeon.explored.add((x, y))
                self.add_message("The whole floor's layout floods your mind!", 'success')
            else:
                for y in range(max(0, py - radius), min(self.dungeon.height, py + radius + 1)):
                    for x in range(max(0, px - radius), min(self.dungeon.width, px + radius + 1)):
                        if abs(x - px) + abs(y - py) <= radius:
                            self.dungeon.explored.add((x, y))
                self.add_message(
                    f"A map blooms in your mind: every passage within {quantity(radius, 'tile')} of you.",
                    'success')
            if 'secret_doors' in finds:
                from dungeon import SECRET_DOOR, DOOR
                doors = 0
                for y in range(self.dungeon.height):
                    for x in range(self.dungeon.width):
                        if self.dungeon.tiles[y][x] == SECRET_DOOR:
                            self.dungeon.tiles[y][x] = DOOR
                            doors += 1
                if doors:
                    self._refresh_fov()
                    self.add_message(f"{quantity(doors, 'hidden door')} "
                                     f"{'shows itself' if doors == 1 else 'show themselves'} "
                                     f"on your map.", 'success')
            if 'traps' in finds:
                snares = 0
                for trap in (getattr(self.dungeon, 'traps', None) or {}).values():
                    if isinstance(trap, dict) and not trap.get('revealed'):
                        trap['revealed'] = True
                        snares += 1
                if snares:
                    self.add_message(f"{quantity(snares, 'trap')} on this floor "
                                     f"{'is' if snares == 1 else 'are'} marked on your map.", 'success')

        elif effect == 'identify':
            if _scroll_buc == 'cursed':
                # Per user 2026-05-29 (D3): cursed scroll-of-identify is
                # AMNESIA — the kid forgets one item they had already
                # studied. Drops id_level to 0 and forgets the type.
                self._scroll_identify_amnesia()
            else:
                # How far the kind reaches (data/items/scroll.json
                # identify_reach; a blessed copy one rung further: its
                # identify_reach_blessed). 2026-11-22, Brandon: "identifies
                # all items in inventory, maybe?" It named one thing, then the
                # first 2, the first 3. Now: 'sort', the thing chosen and every
                # unknown thing of its sort carried (the picker); 'pack',
                # everything carried and at his feet; 'sight', and every thing
                # lying in view; 'floor', and every thing lying on this floor.
                # identify_lore (Omnisight): every carried corpse's kind is
                # studied too. Identifying by question stays the everyday
                # road: a scroll is one find, and only answers master a
                # philosophy tier (philosophy_mastery.py).
                reach = str(self._scroll_num(scroll, 'identify_reach', 'sort') or 'sort')
                if reach == 'sort':
                    self._open_scroll_identify_picker(reach='sort')
                else:
                    self._scroll_identify_mass(reach=reach)
                if self._scroll_num(scroll, 'identify_lore', False):
                    self._omnisight_corpse_reveal()

        elif effect == 'enchant_weapon':
            from items import effective_enchant_cap
            # The kind's own plus (data delta, delta_blessed: Sharpen +1 or +2
            # blessed ... Legendary Edge +3 or +4) and whether it reaches the
            # bow as well (both_weapons, from Enchant Weapon on). A curse
            # takes 1 off.
            delta = -1 if _scroll_buc == 'cursed' else int(self._scroll_num(scroll, 'delta', 1) or 1)
            multi = bool(self._scroll_num(scroll, 'both_weapons', False))
            targets = []
            if self.player.weapon:
                targets.append(self.player.weapon)
            if multi and self.player.ranged_weapon and self.player.ranged_weapon not in targets:
                targets.append(self.player.ranged_weapon)
            if not targets and self.player.ranged_weapon:
                targets = [self.player.ranged_weapon]
            if targets:
                for w in targets:
                    cap = effective_enchant_cap(self.player, 'weapon', w)    # its own cap, not the hand's
                    eff_delta = delta
                    # Chrysaor (engine wave 3): weapon_immune_to_enchant_loss
                    # blocks NEGATIVE enchant changes.
                    if eff_delta < 0 and getattr(w, 'weapon_immune_to_enchant_loss', False):
                        eff_delta = 0
                        self.add_message(
                            f"The {self._bare_name(w)} shrugs off the unenchantment — it does not tarnish.",
                            'info')
                    old_val = w.enchant_bonus
                    w.enchant_bonus = max(-3, min(cap, w.enchant_bonus + eff_delta))
                    actual = w.enchant_bonus - old_val
                    # Named as known, and the number only once the weapon
                    # is identified (it told an unknown blade's enchantment).
                    _wn = self._bare_name(w)
                    _num = self._enchant_shown(w)
                    if actual > 0:
                        self.add_message(
                            f"Your {_wn} glows -- enchant {w.enchant_bonus:+d}!" if _num
                            else f"Your {_wn} glows!",
                            'success'
                        )
                    elif actual < 0:
                        self.add_message(
                            f"Your {_wn} dims -- enchant {w.enchant_bonus:+d}!" if _num
                            else f"Your {_wn} dims!",
                            'warning'
                        )
                    else:
                        self.add_message(
                            f"Your {_wn} shudders but can hold no more enchantment.",
                            'info'
                        )
            else:
                self.add_message("You have no weapon to enchant.", 'info')

        elif effect == 'remove_curse':
            if _scroll_buc == 'cursed':
                self.add_message("The scroll's power fizzles. Nothing happens.", 'warning')
            else:
                from status_effects import DEBUFFS
                # Chain ladder (Path A): scope of uncurse grows by chain tier.
                #   T1: 1 equipped item (pick first cursed equipment)
                #   T2: ALL equipped items
                #   T3: ALL equipped + status debuffs
                #   T4: ALL equipped + status debuffs + uncurse inventory items
                #   T5: T4 + bless one equipped item (uncursed → blessed) for free
                _scope = _tstep  # 0..4
                # A hex is a curse on what he wears: every uncursing lifts it.
                if self.player.status_effects.pop('hexed', None):
                    self.add_message("The hex lifts from what you wear.", 'success')
                # Status debuffs cleared at T3+ (was unconditional)
                removed = []
                if _scope >= 2 or _scroll_buc == 'blessed':
                    removed = [e for e in list(self.player.status_effects) if e in DEBUFFS]
                    for e in removed:
                        del self.player.status_effects[e]
                cursed_items = []
                blessed_extra = None
                # Equipped item set
                equipped = []
                if self.player.weapon:
                    equipped.append(self.player.weapon)
                if self.player.ranged_weapon:
                    equipped.append(self.player.ranged_weapon)
                equipped.extend(s for s in self.player.armor_slots if s)
                if self.player.shield:
                    equipped.append(self.player.shield)
                equipped.extend(s for s in getattr(self.player, 'accessory_slots', []) if s)
                # (a cursed belt cannot be taken off, and no scroll reached it)
                for _worn in (getattr(self.player, 'amulet_slot', None), getattr(self.player, 'belt_slot', None)):
                    if _worn is not None and _worn not in equipped:
                        equipped.append(_worn)
                # Inventory: only at T4+ or blessed
                inv_pool = []
                if _scope >= 3 or _scroll_buc == 'blessed':
                    inv_pool = list(self.player.inventory)
                    amulet = getattr(self.player, 'amulet_slot', None)
                    if amulet:
                        inv_pool.append(amulet)
                # T1: only first cursed equipped item; T2+: all equipped + inv_pool
                if _scope == 0 and _scroll_buc != 'blessed':
                    first = next((eq for eq in equipped if getattr(eq, 'buc', 'uncursed') == 'cursed'), None)
                    pool = [first] if first else []
                else:
                    pool = equipped + inv_pool
                for eq in pool:
                    if eq is None:
                        continue
                    # (The Duck of Doom's curse lifts too, 2026-11-16: it is
                    # the one way to take it off before it hatches.)
                    if getattr(eq, 'buc', 'uncursed') == 'cursed':
                        eq.buc = 'uncursed'
                        eq.buc_known = True
                        cursed_items.append(self._bare_name(eq))
                # T5: also bless one uncursed equipped item
                if _scope >= 4 and equipped:
                    import altar as _altar
                    candidate = next((eq for eq in equipped
                                      if getattr(eq, 'buc', 'uncursed') == 'uncursed'
                                      and _altar.blessing_helps(eq, self.player)), None)
                    if candidate:
                        candidate.buc = 'blessed'
                        candidate.buc_known = True
                        blessed_extra = self._bare_name(candidate)
                if removed or cursed_items or blessed_extra:
                    parts = []
                    if removed:
                        parts.append(f"status effects: {', '.join(removed)}")
                    if cursed_items:
                        parts.append(f"cursed items: {', '.join(cursed_items)}")
                    if parts:
                        self.add_message(f"A cleansing light removes {' and '.join(parts)}.", 'success')
                    if blessed_extra:
                        self.add_message(f"Your {blessed_extra} gleams — now blessed!", 'success')
                else:
                    self.add_message("You feel purified (no curses to remove).", 'info')

        elif effect == 'confuse_monsters':
            # The kind's own turns (data control_turns: Bewilderment 5, it
            # was 3, Confusion 10, Madness 25), on everything in sight.
            duration = int(self._scroll_num(scroll, 'control_turns', 5) or 5)
            count = 0
            seen = 0
            laid = []
            for m in self.monsters:
                if m.alive and self._in_hero_reach(m):
                    seen += 1
                    # Counted as they take hold: the mindless are not muddled
                    # (status_immune, Monster.add_effect).
                    if (got := m.add_effect('confused', duration)):
                        count += 1
                        laid.append(got)
            if count:
                self.add_message(
                    f"{quantity(count, 'monster')} {'reels' if count == 1 else 'reel'} in confusion for "
                    f"{turns_span(laid, duration)}!", 'success')
            elif seen:
                self.add_message("A wave of confusion washes out, but nothing in sight is muddled.",
                                 'warning')
            else:
                self.add_message("No monsters are in sight to confuse.", 'info')

        # -- Tier 3 scroll effects ------------------------------------------
        elif effect == 'sleep_monsters':
            # The kind's own turns (data control_turns: Drowsing 6, Sleep 10,
            # Deep Slumber 25), on everything in sight.
            duration = int(self._scroll_num(scroll, 'control_turns', 6) or 6)
            targets = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            # Counted as they fall asleep: the dead and the made never sleep
            # (status_immune, Monster.add_effect).
            laid = [got for m in targets if (got := m.add_effect('sleeping', duration))]
            slept = len(laid)
            if slept:
                self.add_message(
                    f"A wave of slumber washes out -- {quantity(slept, 'creature')} "
                    f"{'falls' if slept == 1 else 'fall'} asleep for {turns_span(laid, duration)}!",
                    'success')
            elif targets:
                self.add_message("A wave of slumber washes out, but nothing in sight falls asleep.",
                                 'warning')
            else:
                self.add_message("No creatures are in sight to affect.", 'info')

        elif effect == 'haste_self':
            # The kind's own turns, its power (data: Quickness 10, Haste 15,
            # Alacrity 37; they were a power of 15 times a tier's share).
            duration = max(1, int(self._scroll_num(scroll, 'power', '') or scroll.power or 15))
            self.player.add_effect('hasted', duration)
            duration = turns_now(self.player, 'hasted', duration)
            self.add_message(f"Energy surges through you -- hasted for {quantity(duration, 'turn')}!", 'success')

        elif effect == 'enchant_armor':
            from items import ARMOR_SLOTS, set_ench_level
            import gear as _gear
            # Body armour and the shield first: they carry the plus (AC). A
            # minor piece gives no AC (bug bash 3.3.2): the scroll raises its
            # enchantment a level instead (gear.py, up to level 10).
            equipped = [(s, ARMOR_SLOTS[i]) for i, s in enumerate(self.player.armor_slots)
                        if s is not None]
            equipped.sort(key=lambda p: 0 if p[1] in _gear.CORE_SLOTS else 2)
            # (a standard or a light in the off hand is not armour: it takes no plus)
            if self.player.shield is not None and _gear.is_core(self.player.shield):
                equipped.insert(1 if equipped and equipped[0][1] in _gear.CORE_SLOTS else 0,
                                (self.player.shield, 'shield'))
            # The kind's own plus (data delta, delta_blessed) and how many
            # pieces it reaches (pieces: Bracing 1 ... Legendary Ward every
            # one). A curse takes 1 off.
            delta = -1 if _scroll_buc == 'cursed' else int(self._scroll_num(scroll, 'delta', 1) or 1)
            if equipped:
                slot_count = int(self._scroll_num(scroll, 'pieces', 1) or 1)
                hits = equipped[:slot_count]
                for target, slot_name in hits:
                    if slot_name not in _gear.CORE_SLOTS and slot_name != 'shield':
                        _tn = self._bare_name(target)
                        old_lv = int(getattr(target, 'ench_level', 0) or 0)
                        new_lv = set_ench_level(target, old_lv + delta)
                        if new_lv > old_lv:
                            self.add_message(f"Your {_tn} shines: its enchantment grows.", 'success')
                        elif new_lv < old_lv:
                            self.add_message(f"Your {_tn} tarnishes: its enchantment fades.", 'warning')
                        else:
                            self.add_message(
                                f"Your {_tn} shudders but can hold no more enchantment.", 'info')
                        continue
                    # Its material's own cap (gear.enchant_cap_for, by lore).
                    cap = _gear.enchant_cap_for(target)
                    old_val = getattr(target, 'enchant_bonus', 0)
                    # (A curse takes its point off whatever the cap; a blessing
                    # never pulls an old save's higher plus down to it.)
                    target.enchant_bonus = max(-3, old_val + delta) if delta < 0                         else max(old_val, min(cap, old_val + delta))
                    actual = target.enchant_bonus - old_val
                    _tn = self._bare_name(target)
                    _te = (f" -- enchant {target.enchant_bonus:+d}"
                           if self._enchant_shown(target) else "")
                    if actual > 0:
                        self.add_message(f"Your {_tn} shines{_te}!", 'success')
                        if target.enchant_bonus >= cap and delta > actual:
                            self._say_enchant_full(target, cap)
                    elif actual < 0:
                        self.add_message(f"Your {_tn} tarnishes{_te}!", 'warning')
                    else:
                        self._say_enchant_full(target, cap)
            else:
                self.add_message("You wear no armor to enchant.", 'info')

        elif effect == 'enchant_item':
            from items import ARMOR_SLOTS, effective_enchant_cap, set_ench_level
            candidates = []
            if self.player.weapon:
                candidates.append((self.player.weapon, 'weapon'))
            if self.player.ranged_weapon:
                candidates.append((self.player.ranged_weapon, 'weapon'))
            for i, s in enumerate(self.player.armor_slots):
                if s:
                    candidates.append((s, ARMOR_SLOTS[i]))
            import gear as _gear_ei
            if self.player.shield and _gear_ei.is_core(self.player.shield):
                candidates.append((self.player.shield, 'shield'))   # (a standard or a light takes no plus)
            for s in getattr(self.player, 'accessory_slots', []):
                if s:
                    candidates.append((s, 'accessory'))
            # The kind's own plus (data delta, delta_blessed) and how many
            # things it reaches (count: Enchantment 3, Greater 5, Grand all).
            # A curse takes 1 off.
            delta = -1 if _scroll_buc == 'cursed' else int(self._scroll_num(scroll, 'delta', 1) or 1)
            n = int(self._scroll_num(scroll, 'count', 1) or 1)
            if candidates:
                for target, slot_key in candidates[:n]:
                    if slot_key == 'accessory' or (slot_key not in ('weapon', 'shield')
                                                   and slot_key not in _gear_ei.CORE_SLOTS):
                        # A lesser piece, a ring or an amulet is a kind at an
                        # enchantment level (gear.py, rings.py): it takes a
                        # level, as Enchant Armour gives a lesser piece. A plus
                        # did nothing on them (found writing its card, 2026-11-22).
                        _tn = self._bare_name(target)
                        old_lv = int(getattr(target, 'ench_level', 0) or 0)
                        new_lv = set_ench_level(target, old_lv + delta)
                        if new_lv > old_lv:
                            self.add_message(f"A golden light infuses your {_tn}: its enchantment grows.", 'success')
                        elif new_lv < old_lv:
                            self.add_message(f"A dark energy corrupts your {_tn}: its enchantment fades.", 'warning')
                        else:
                            self.add_message(f"Your {_tn} shudders but can hold no more enchantment.", 'info')
                        continue
                    cap = effective_enchant_cap(self.player, slot_key, target)
                    old_val = getattr(target, 'enchant_bonus', 0)
                    # (as Enchant Armour: a curse takes its point off whatever the
                    # cap; a blessing never pulls a higher plus down to the cap)
                    target.enchant_bonus = max(-3, old_val + delta) if delta < 0                         else max(old_val, min(cap, old_val + delta))
                    actual = target.enchant_bonus - old_val
                    _tn = self._bare_name(target)
                    _te = (f" -- enchant {target.enchant_bonus:+d}"
                           if self._enchant_shown(target) else "")
                    if actual > 0:
                        self.add_message(f"A golden light infuses your {_tn}{_te}!", 'success')
                    elif actual < 0:
                        self.add_message(f"A dark energy corrupts your {_tn}{_te}!", 'warning')
                    else:
                        self.add_message(
                            f"Your {_tn} shudders but can hold no more enchantment.",
                            'info'
                        )
            else:
                self.add_message("You have no equipped items to enchant.", 'info')

        # -- Tier 4 scroll effects ------------------------------------------
        elif effect == 'teleport_self':
            # Chain ladder (Path A):
            #   T1-T2: random walkable tile (legacy _teleport_player).
            #   T3-T4: random tile but biased toward explored tiles only.
            #   T5: teleport directly to the downstairs.
            from dungeon import STAIRS_DOWN
            import random as _rng
            from geom import monster_at_tile
            if _tstep >= 4:
                target = None
                for y in range(self.dungeon.height):
                    for x in range(self.dungeon.width):
                        if self.dungeon.tiles[y][x] == STAIRS_DOWN:
                            target = (x, y); break
                    if target: break
                if target:
                    # A body on the stair (a monster, a pet, an escort): the
                    # reader lands on the nearest free tile he can walk to
                    # from it, by _teleport_player's rule. He used to be set
                    # down inside the monster standing there.
                    from geom import all_occupied_tiles
                    _busy = all_occupied_tiles(self.monsters) | self._occupants(hero=False)
                    if target in _busy:
                        _sx, _sy = target
                        _free = [t for t in self._reachable_tiles(_sx, _sy)
                                 if t not in _busy and self.dungeon.is_walkable(*t)]
                        target = min(_free, key=lambda t: (
                            max(abs(t[0] - _sx), abs(t[1] - _sy)),
                            abs(t[0] - _sx) + abs(t[1] - _sy), t)) if _free else None
                if target:
                    self.player.x, self.player.y = target
                    self._hero_left_tile()
                    self._refresh_fov()
                    self.add_message("Space folds — you step directly to the stairs down!", 'success')
                    _qs_tp = getattr(self, 'quirk_system', None)
                    if _qs_tp:
                        _qs_tp.on_teleport()
                else:
                    self._teleport_player()
            elif _tstep >= 2:
                explored = self.dungeon.explored
                # explored may be a set or 2D list depending on version; handle both
                def _is_explored(x, y):
                    if isinstance(explored, set):
                        return (x, y) in explored
                    try:
                        return bool(explored[y][x])
                    except Exception:
                        return False
                floors = [
                    (x, y)
                    for y in range(self.dungeon.height)
                    for x in range(self.dungeon.width)
                    if self.dungeon.is_walkable(x, y)
                    and _is_explored(x, y)
                    and monster_at_tile(self.monsters, x, y) is None
                    and (x, y) not in self._occupants(hero=False)
                ]
                if floors:
                    self.player.x, self.player.y = _rng.choice(floors)
                    self._hero_left_tile()
                    self._refresh_fov()
                    self.add_message("You step through a remembered place.", 'success')
                    _qs_tp = getattr(self, 'quirk_system', None)
                    if _qs_tp:
                        _qs_tp.on_teleport()
                else:
                    self._teleport_player()
            else:
                self._teleport_player()

        elif effect == 'charging':
            from items import Wand
            wands = [i for i in self.player.inventory if isinstance(i, Wand)]
            # Chain ladder (Path A):
            #   T1: 1 wand (most-depleted) gets +1 charge.
            #   T2: 2 wands +1.
            #   T3: ALL wands +1 charge (legacy behavior).
            #   T4: ALL wands +2 charges.
            #   T5: ALL wands maxed.
            if not wands:
                self.add_message("You carry no wands to charge.", 'info')
            else:
                if _tstep >= 4:
                    for w in wands:
                        w.charges = w.max_charges
                    self.add_message(
                        f"Lightning courses through your pack — {quantity(len(wands), 'wand')} "
                        f"{'crackles' if len(wands) == 1 else 'crackle'} at maximum charges!",
                        'success')
                elif _tstep == 3:
                    for w in wands:
                        w.charges = min(w.max_charges, w.charges + 2)
                    self.add_message(
                        f"Magical energy floods {quantity(len(wands), 'wand')} -- each gained 2 charges!",
                        'success')
                elif _tstep == 2:
                    for w in wands:
                        w.charges = min(w.max_charges, w.charges + 1)
                    self.add_message(
                        f"Magical energy crackles into {quantity(len(wands), 'wand')} -- each recharged by 1!",
                        'success')
                else:
                    # T1/T2: 1 or 2 wands (most-depleted first)
                    n = 1 if _tstep == 0 else 2
                    targets = sorted(wands, key=lambda w: w.charges / max(1, w.max_charges))[:n]
                    for w in targets:
                        w.charges = min(w.max_charges, w.charges + 1)
                    self.add_message(
                        f"Magical energy crackles into {len(targets)} wand(s).", 'success')

        elif effect == 'identify_all':
            # Under the one-question identify model there are no depth
            # rungs left to ladder — any successful read of the mass
            # scroll fully identifies the whole pack + tile.
            self._scroll_identify_mass()

        # -- Tier 5 scroll effects ------------------------------------------
        elif effect == 'annihilate':
            # v2.10.0: bosses / seal-demons / huge monsters (>500 max HP)
            # are IMMUNE -- same guard as genocide. Ladder by scroll tier:
            #   T3 (smiting): 4 weakest eligible.
            #   T4 (annihilation): half of eligible.
            #   T5 (extinction): every eligible visible non-boss.
            visible = [m for m in self.monsters
                       if m.alive and self._in_hero_reach(m)
                       and not getattr(m, 'is_boss', False)
                       and not getattr(m, 'is_seal_demon', False)
                       and not _is_big_foe(m)]
            # Immune bosses/huge monsters get an explicit flavor message so
            # the player understands why the scroll didn't kill them.
            immune_present = any(
                m.alive and self._in_hero_reach(m)
                and (getattr(m, 'is_boss', False)
                     or getattr(m, 'is_seal_demon', False)
                     or _is_big_foe(m))
                for m in self.monsters)
            if not visible:
                if immune_present:
                    self.add_message(
                        "The scroll's white light finds nothing it can unmake -- "
                        "the mightiest here shrug it off.",
                        'warning')
                else:
                    self.add_message("No creatures are visible to annihilate.", 'info')
            else:
                if _tstep >= 4:
                    victims = visible
                elif _tstep == 3:
                    victims = sorted(visible, key=lambda m: m.max_hp)[:max(1, len(visible) // 2)]
                else:
                    # T3 (smiting): 4 weakest.
                    victims = sorted(visible, key=lambda m: m.max_hp)[:4]
                for m in victims:
                    m.hp = 0
                    m.alive = False
                    self._on_monster_killed(m)
                self.add_message(
                    f"A blinding flash of white energy obliterates {quantity(len(victims), 'creature')}!", 'success'
                )
                if immune_present:
                    self.add_message(
                        "The mightiest foes shrug off the light -- untouched.",
                        'info')

        elif effect == 'time_stop_scroll':
            # The kind's own turns, its power (data: Slow Time 4, Time Stop 6,
            # Timeless 10; they were a power of 4 times a tier's share).
            duration = max(1, int(self._scroll_num(scroll, 'power', '') or scroll.power or 4))
            self.player.add_effect('time_stopped', duration)
            duration = turns_now(self.player, 'time_stopped', duration)
            self.add_message(f"Time itself halts -- {quantity(duration, 'turn')} of absolute stillness!", 'success')

        elif effect == 'great_power':
            # Chain ladder (Path A): chain controls how many stats are
            # elevated (lowest stats picked first so it's never wasted).
            # One stat, two at tier 5. (It was 1/2/3/5/6: about fifteen of
            # these turn up in a run, which was sixty permanent stat points
            # outside every cap the cooking system keeps.)
            stat_count = [1, 1, 1, 1, 2][_tstep]
            all_stats = ['STR', 'CON', 'DEX', 'INT', 'WIS', 'PER']
            current = {s: getattr(self.player, s) for s in all_stats}
            # Sort by current value asc, ties broken by canonical order
            ordered = sorted(all_stats, key=lambda s: (current[s], all_stats.index(s)))
            chosen = [stat for stat in ordered[:stat_count]
                      if self.player.gain_fortune_stat(stat, 1)]
            if not chosen:
                self.add_message(
                    "The words blaze and fade. You have already been given all "
                    "that fortune will give; the rest you must earn.", 'warning')
            elif len(chosen) >= 6:
                self.add_message("Every faculty within you is elevated! All stats permanently +1!", 'success')
            else:
                self.add_message(
                    f"You feel your weakest faculties surge — {', '.join(chosen)} +1!", 'success')

        elif effect == 'earth':
            from dice import roll as _roll_e
            # (The dice are still rolled, as they always were, and read by
            # nothing: a multiplier ladder on them was dropped long ago.)
            if scroll.power:
                _roll_e(scroll.power)
            # The earth takes a share of each creature's own health, by the
            # scroll's tier (EARTH_SHARE), a little more for a sharp mind.
            _earth_share = EARTH_SHARE[_tstep] * self._int_share_factor()
            victims = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            for m in victims:
                m.take_damage(_wound(_earth_share, m.max_hp, _is_big_foe(m)))
                if not m.alive:
                    self._on_monster_killed(m)
            if victims:
                self.add_message(
                    f"Boulders crash from the ceiling! {quantity(len(victims), 'creature')} "
                    f"{'loses' if len(victims) == 1 else 'lose'} {round(100 * _earth_share)}% of "
                    f"{pronouns(victims[0])[2] if len(victims) == 1 else 'their'} health!", 'success')
            else:
                self.add_message("Rocks tumble from above, but nothing is in the way.", 'info')

        elif effect == 'protection':
            _buc = getattr(scroll, 'buc', 'uncursed')
            # The kind's own turns (data shield_turns: Ward 10 ... Absolute
            # Ward 80, cursed 60). (A bonus ladder, 1 to 10, was worked out
            # here and read by nothing: the ward is the Shielded status.)
            dur = int(self._scroll_num(scroll, 'shield_turns', 10) or 10)
            # The turns written, past the 60 that stop a potion stacking
            # (Absolute Ward's 80). A cursed rite keeps that limit.
            self.player.add_effect('shielded', dur, cap=None if _buc == 'cursed' else dur)
            dur = turns_now(self.player, 'shielded', dur)       # the status cap, and what was left
            # (It printed "+{bonus} AC", up to +10; the ward is the Shielded
            # status, whatever the scroll's tier: 2 points of armor, and
            # blows halved, as Player.take_damage does.)
            self.add_message(
                f"A protective ward envelops you: 2 points of armor, and blows do half their harm, "
                f"for {quantity(dur, 'turn')}.", 'success')
            self._protection_also(scroll)      # what its own rite also keeps off (game_wards.py)

        elif effect == 'enchant_accessory':
            _buc = getattr(scroll, 'buc', 'uncursed')
            # The kind's own strengthening (data delta, delta_blessed: Enchant
            # Ring 1 or 2 blessed ... Master Trinketry 3 or 4) and how many it
            # reaches (count). A curse weakens them by 1.
            bonus = -1 if _buc == 'cursed' else int(self._scroll_num(scroll, 'delta', 0) or 0)
            # Every ring and amulet worn, as the scrolls promise: the rings
            # first, so the lesser scrolls keep their targets. A belt is neither.
            accs = [s for s in getattr(self.player, 'accessory_slots', []) if s is not None]
            _amulet = getattr(self.player, 'amulet_slot', None)
            if _amulet is not None:
                accs.append(_amulet)
            n = int(self._scroll_num(scroll, 'count', 1) or 1)
            if accs:
                touched = 0
                import rings as _rings
                for acc in accs[:n]:
                    fx = acc.effects
                    if _rings.kind_of(acc) and bonus:
                        # A common ring is a kind at a level (rings.py): the
                        # scroll moves its level, and everything follows.
                        _old_lv = int(getattr(acc, 'ench_level', 0) or 0)
                        _rings.relevel(acc, _old_lv + bonus)
                        _moved = acc.ench_level - _old_lv
                        _an = self._bare_name(acc)
                        if _moved:
                            self.player.sync_worn_stats()
                            self.add_message(
                                f"The {_an} {'glows' if _moved > 0 else 'dims'}! "
                                f"{abs(_moved)} level{'s' if abs(_moved) != 1 else ''} "
                                f"{'stronger' if _moved > 0 else 'weaker'}.",
                                'success' if _moved > 0 else 'warning')
                            touched += 1
                        else:
                            self.add_message(f"The {_an} shimmers briefly but nothing happens.", 'info')
                    elif 'amount' in fx and bonus:
                        _old = fx['amount']
                        fx['amount'] = max(0, _old + bonus)
                        # What the ring lends changes now, not when it next
                        # goes on: the six stats by the strongest-counts rule
                        # (Player.sync_worn_stats). Left alone, taking the
                        # ring off later removed the NEW amount.
                        if fx.get('stat') and fx['amount'] != _old:
                            self.player.sync_worn_stats()
                        _an = self._bare_name(acc)
                        if int(getattr(acc, 'id_level', 0) or 0) >= 5 or self._item_is_known(acc):
                            self.add_message(
                                f"The {_an} glows! Bonus {'increased' if bonus > 0 else 'decreased'} "
                                f"by {abs(fx['amount'] - _old)}!", 'success' if bonus > 0 else 'warning')
                        else:
                            self.add_message(
                                f"The {_an} {'glows' if bonus > 0 else 'dims'}!",
                                'success' if bonus > 0 else 'warning')
                        touched += 1
                    else:
                        self.add_message(f"The {self._bare_name(acc)} shimmers briefly but nothing happens.", 'info')
                if touched == 0:
                    pass  # messages already emitted
            else:
                self.add_message("You have no accessory equipped to enchant.", 'warning')

        elif effect == 'genocide':
            # Chain ladder (Path A): chain raises (a) fraction of the kind
            # actually erased, and (b) whether multiple kinds are hit.
            # T1: 25% of most-common kind. T2: 50%. T3: 100% of one kind
            # (old behavior). T4: 100% of top 2 kinds. T5: 100% of all
            # eligible kinds.
            visible = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            if not visible:
                self.add_message("No creatures are visible to target.", 'info')
            else:
                from collections import Counter
                kind_counts = Counter(
                    m.kind for m in visible
                    if not getattr(m, 'is_boss', False)
                    and not _is_big_foe(m)
                    and not getattr(m, 'is_seal_demon', False)
                )
                if not kind_counts:
                    self.add_message("The scroll finds no suitable targets among these creatures.", 'warning')
                else:
                    if _tstep >= 4:
                        target_kinds = list(kind_counts.keys())
                    elif _tstep == 3:
                        target_kinds = [k for k, _ in kind_counts.most_common(2)]
                    else:
                        target_kinds = [kind_counts.most_common(1)[0][0]]
                    fraction = [0.25, 0.5, 1.0, 1.0, 1.0][_tstep]
                    killed = 0
                    killed_names = []
                    import holds          # the whole floor, but never past a gut round him
                    for kind in target_kinds:
                        kind_members = [m for m in holds.strikable(self.player, self.monsters)
                                        if m.alive and m.kind == kind
                                        and not getattr(m, 'is_boss', False)
                                        and not _is_big_foe(m)
                                        and not getattr(m, 'is_seal_demon', False)]
                        if not kind_members:
                            continue
                        n_kill = max(1, int(len(kind_members) * fraction))
                        # Kill the weakest first so the fractional cull is sensible
                        for m in sorted(kind_members, key=lambda mm: mm.max_hp)[:n_kill]:
                            m.hp = 0
                            m.alive = False
                            self._on_monster_killed(m)
                            killed += 1
                        kind_name = next((m.name for m in self.monsters if m.kind == kind), kind)
                        killed_names.append(kind_name)
                    if killed:
                        self.add_message(
                            f"A wave of annihilation sweeps the level -- {killed} {', '.join(killed_names)} erased from existence!",
                            'success')
                    else:
                        self.add_message("The scroll's power finds nothing it can erase.", 'warning')

        elif effect == 'full_light':
            # The scrolls of Light, Illumination and Revelation (2026-11-22,
            # Brandon: "make it create a light that follows you for some
            # significant number of turns"). They mapped half or all of the
            # floor and made no light at all; mapping is the mapping
            # scrolls' work. Now each lays the light status that goes with
            # the hero, the Light spell's own, for its kind's light_turns at
            # its light_sight (data/items/scroll.json; lights.kindle): spent
            # once, it burns hundreds of turns where the spell burns one
            # hundred, brighter by tier, and only the brightest light counts.
            # Revelation lends Lynceus's eyes besides: the invisible seen for
            # as long as its light (light_reveals), and for clairvoyant_turns
            # the floor round him shows through stone. Cursed, its words call
            # the dark (light_shy.snuff 'dark').
            import lights
            if _scroll_buc == 'cursed':
                import light_shy
                put_out = light_shy.snuff(self.player, 'dark')
                self.add_message(f"{lights.line('scroll_cursed')} {put_out}" if put_out
                                 else lights.line('scroll_cursed_none'), 'warning')
            else:
                turns = int(self._scroll_num(scroll, 'light_turns', 0)
                            or lights.rules()['spell']['base_turns'])
                sight = int(self._scroll_num(scroll, 'light_sight', 0) or lights.status_sight())
                lights.kindle(self.player, turns, sight)
                _shown = int(self.player.status_effects.get('light', 0) or 0)
                self.add_message(lights.line(
                    'scroll', read_line=self._scroll_num(scroll, 'read_line', '') or
                    lights.line('scroll_read'),
                    sight=lights.status_glow(self.player)[0],
                    turns=_shown if _shown > 0 else turns), 'success')
                if self._scroll_num(scroll, 'light_reveals', False):
                    self.player.add_effect('see_invisible', turns, cap=turns)
                    self._sync_unseen()
                    self.add_message(lights.line('scroll_reveals'), 'info')
                far = int(self._scroll_num(scroll, 'clairvoyant_turns', 0) or 0)
                if far:
                    self.player.add_effect('clairvoyant', far, cap=far)
                    self.add_message(lights.line(
                        'scroll_far', turns=turns_now(self.player, 'clairvoyant', far)), 'info')
            self._refresh_fov()

        elif effect == 'dead_sea_map':
            # v2.10.0 Dead Sea Scroll: reveals the LAYOUT of every floor of
            # the 100-floor dungeon (walls, corridors, rooms, stairs, doors)
            # as a permanent memory. Does NOT light tiles (fog-of-war stays),
            # does NOT reveal monsters, does NOT identify items. Floors the
            # player has never visited are GENERATED HERE so the layout can
            # be marked -- level_manager caches the result, so a later trip
            # to those floors uses the same map.
            revealed_current = 0
            revealed_new = 0
            # First: mark every explored tile on the CURRENT floor.
            for y in range(self.dungeon.height):
                for x in range(self.dungeon.width):
                    if (x, y) not in self.dungeon.explored:
                        self.dungeon.explored.add((x, y))
                        revealed_current += 1
            # Every other floor is revealed when the player arrives on it
            # (main._change_level reads this flag). The old loop looked for
            # `self.level_manager`, which does not exist, so it never ran; and
            # generating all hundred floors here would have marked every one
            # visited, claimed every unique and skipped every first-arrival
            # event.
            self.player.knows_all_maps = True
            self.add_message(
                "The scroll crumbles as you read it, but the shape of the whole "
                "dungeon rises in your memory -- corridors, rooms, stairs, and "
                "doors from surface to root, all preserved.",
                'success')

        elif effect == 'lake_of_fire':
            # The inscription is always revealed
            self.add_message(
                '"Then Death and Hades were thrown into the lake of fire."', 'info'
            )
            # Keep the scroll in inventory -- it may need to be read again
            self.player.inventory.append(scroll)

            # Check if the Abyss conditions are met
            shimmer = next(
                (g for g in self.ground_items if g.id == 'abyssal_shimmer' and g.activated),
                None
            )
            complete_on_shimmer = shimmer and any(
                g.id == 'complete_tablet_of_second_death'
                and g.x == shimmer.x and g.y == shimmer.y
                for g in self.ground_items
            )
            death_on_shimmer = (
                self.death_pursues
                and self.death_monster is not None
                and shimmer is not None
                and self.death_monster.x == shimmer.x
                and self.death_monster.y == shimmer.y
            )
            if shimmer and complete_on_shimmer and death_on_shimmer:
                self._trigger_abyss(shimmer)

    # ------------------------------------------------------------------
    # Identify menu  (i key -- philosophy quiz)
    # ------------------------------------------------------------------

    def _identify_item(self, item, backlash: bool = True):
        """ONE philosophy question at the item's id_tier. Right = the item
        is FULLY identified (name, BUC, enchant, stats, lore). Wrong = the
        Shard's backlash stuns the kid. No partial levels, no resume math,
        no mastery — see items.item_id_tier for where the tier comes from.

        ``backlash=False``: a scribe sits at the hero's elbow (the bookseller's
        paid service, game_traders.py). The question is the same; a wrong
        answer costs only the fee, no stun.
        """
        if not self._gate('work'):
            return
        display = self._bare_name(item)
        # Chain-equip passive: identify_one_per_floor_free (Cloak of Odin
        # T2+). Skip the quiz entirely and grant a full identify, 1/floor.
        try:
            from chain_passives import consume_passive_charge
            if self._needs_identify(item) and \
                    consume_passive_charge(self.player, 'identify_one_per_floor_free'):
                self._full_identify(item)
                self.add_message(
                    f"Odin's wisdom illuminates the {_the_less(item.name)}!", 'success')
                if item.lore:
                    self._lore_subject = item
                    self.state = STATE_LORE
                self._advance_turn()
                return

        except ImportError:
            pass

        # The item's id tier, lowered by a Ring of Pythia or Torque of Lugh
        # (identify_tier_reduction, min tier 1). Philosophy tier mastery
        # reads the same number (philosophy_mastery.identify_tier).
        import philosophy_mastery
        tier = philosophy_mastery.identify_tier(item, self.player)
        self.quiz_title = f"IDENTIFYING {display.upper()}  --  PHILOSOPHY"
        self.state = STATE_QUIZ

        def on_complete(result):
            self.state = STATE_PLAYER
            if getattr(result, 'success', False):
                self._full_identify(item)
                _buc = getattr(item, 'buc', 'uncursed')
                aura = {'blessed': "a holy radiance", 'cursed': "a dark aura",
                        'uncursed': "no clinging aura"}.get(_buc, "an unclear aura")
                self.add_message(
                    f"It is the {_the_less(item.name)}. You sense {aura}.", 'success')
                # The whole story arrives at once — push the lore screen.
                # Lore IS the celebration here (full-panel reveal of
                # the identified item). The orb flourish from Phase 3
                # was firing simultaneously, which just competed with
                # the lore popup; removed 2026-10-04 after playtest.
                # The identify_orb handler stays registered for future
                # non-lore effects; just not wired to identify success.
                if item.lore:
                    self._lore_subject = item
                    self.state = STATE_LORE
            else:
                self.add_message(
                    f"You ponder the {display} but its nature eludes you.",
                    'warning')
                if not backlash:
                    self.add_message(
                        "The scribe catches your elbow before the Shard can bite. "
                        "No backlash, this time.", 'info')
                else:
                    # Backlash from the Shard: a wrong answer stuns the kid.
                    # Standard status rules apply. Successor to the old
                    # zero-chain confusion backlash — a blind attempt must
                    # carry a cost (per user 2026-05-29).
                    from status_effects import apply_penalty
                    # +1: this turn's own tick. (add_effect capped this at 3.)
                    apply_penalty(self.player, 'stunned', 10 + 1)
                    self.add_message(
                        "The Shard turns cold in your palm. Backlash floods "
                        "your mind — you are Stunned (10 turns).",
                        'danger')
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='philosophy',
            tier=tier,
            callback=on_complete,
            threshold=1,
            total_qs=1,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus(),
            base_seconds=self.player.get_quiz_timer('philosophy'),
        )

    # ------------------------------------------------------------------
    # Philosophy tier mastery (Brandon 2026-10-24; data/philosophy_mastery.json)
    # ------------------------------------------------------------------

    def _philosophy_mastery_check(self) -> None:
        """Award the tier trait for every philosophy tier this run has
        mastered (every question answered right) and not yet rewarded, then
        name what the hero carries of that tier. Called on the answer that
        masters a tier, and every turn as a safety net (a tier can also be
        found mastered when a deck is drawn)."""
        qe = getattr(self, 'quiz_engine', None)
        qs = getattr(self, 'quirk_system', None)
        if qe is None or qs is None:
            return
        import philosophy_mastery as pm
        for t in pm.tiers():
            tier = int(t['tier'])
            if (not qs.is_unlocked(t['id']) and qe.is_mastered(pm.SUBJECT, tier)
                    and qs.on_philosophy_tier_mastered(tier)):
                self._seeker_event('philosophy_tier', tier=tier)
                named = self._mastery_identify_carried()
                if not named:
                    self.add_message(f"From now on, things of tier {tier} will name "
                                     "themselves as you pick them up.", 'info')

    def _qa_philosophy_tier(self) -> None:
        """Shift+M with the QA build: every question of the lowest philosophy
        tier not yet mastered is answered right but one, so the next
        identify at that tier earns the tier's trait."""
        import philosophy_mastery as pm
        qe = self.quiz_engine
        for t in pm.tiers():
            tier = int(t['tier'])
            if qe.is_mastered(pm.SUBJECT, tier):
                continue
            stems = sorted(qe._tier_stems(pm.SUBJECT, tier))
            qe._retired[(pm.SUBJECT, tier)] = set(stems[:-1])
            self.add_message(f"[QA] Philosophy tier {tier} ({t['name']}): one question "
                             f"left. Identify a tier-{tier} item to finish it.", 'info')
            return
        self.add_message("[QA] Every philosophy tier is mastered.", 'info')

    def _mastery_identify_carried(self, only=None) -> list:
        """Fully identify each carried item (or just ``only``) whose identify
        question is of a philosophy tier the hero has mastered this run, and
        say so. Returns the items named. Identifying one copy names its kind,
        so a second copy is not named twice."""
        import philosophy_mastery as pm
        p = self.player
        if not pm.mastered_tiers(p):
            return []
        pool = [only] if only is not None else pm.carried(p)
        named = []
        for item in pool:
            if self._needs_identify(item) and pm.covers(item, p):
                self._full_identify(item)
                named.append(item)
        if len(named) == 1:
            self.add_message(f"Your study names it at a glance: it is the "
                             f"{_the_less(named[0].name)}.", 'success')
        elif named:
            names = [f"the {_the_less(i.name)}" for i in named]
            if len(names) > 4:
                names = names[:4] + [f"{len(named) - 4} more"]
            listed = ", ".join(names[:-1]) + " and " + names[-1]
            self.add_message(f"Your study names what you carry: {listed}.", 'success')
        return named

    def _needs_identify(self, item) -> bool:
        """Is there anything left to learn about this copy? False for a corpse
        (its own lore path), a thing with nothing to identify, a copy already
        identified, and every copy of a kind the hero knows: one
        identification knows every copy, blessing and enchantment included
        (Brandon 2026-10-18; items.is_fully_known). The identify menu, the
        Kit's I action, scrolls, wands and every other identify path offer
        only what this says."""
        from items import Corpse, is_fully_known
        if item is None or isinstance(item, Corpse) or not hasattr(item, 'id_level'):
            return False
        if str(getattr(item, 'item_class', '')) == 'treasure':
            return False                   # known by sight (treasure.py)
        return not is_fully_known(item, self.player)

    def _full_identify(self, item) -> None:
        """Set every knowledge flag for one identified instance.

        The copy becomes fully known (BUC + enchant + stats + lore) and its
        KIND joins the known set, so every other copy, wherever it lies and
        whenever it turns up, is fully identified too (items.is_fully_known).
        Fires the career hook once per instance crossing into full ID.
        """
        # Already known (this copy, or its kind): no new identification, so
        # no career tick (the Philosopher's Stone names every pickup).
        from items import is_fully_known
        was_full = is_fully_known(item, self.player)
        item.id_level = 5
        if hasattr(item, 'buc_known'):
            item.buc_known = True
        self._propagate_identification(item.id, seed_item=item)
        if not was_full:
            self._seeker_event('identify', item=item.id)
            _qs_id = getattr(self, 'quirk_system', None)
            if _qs_id:
                _qs_id.on_item_identified(item.id)
            self._on_full_identify(item)
            # Every identification used to write a line; only the first
            # truly old thing is a story beat (section 7.7, once).
            if getattr(item, 'is_unique', False):
                self._chron('milestone',
                            f"Named my first truly old thing, the {_the_less(item.name)}.", once='first_unique_identified')

    def _on_full_identify(self, item) -> None:
        """Hook called once per item when it crosses into full-ID state.

        Increments the philosopher career counter and fires any threshold rewards.
        """
        self.player.total_identifies += 1
        self._check_philosopher_thresholds()

    # ------------------------------------------------------------------
    # Scroll of Identify rework (D2 + D3, 2026-05-29)
    # ------------------------------------------------------------------

    def _open_scroll_identify_picker(self, bless: bool = False, reach: str = 'sort') -> None:
        """Open the identify menu in 'scroll-reveals-directly' mode.

        The player picks one item from their inventory / ground tile; on
        select, the chosen item is fully identified with no philosophy
        quiz, and with ``reach`` 'sort' (the Scroll of Identify) every other
        unknown thing of its sort he carries or stands on too
        (``_identify_sort``). Triggered after a successful Scroll of
        Identify read.
        """
        self._scroll_identify_reach = reach
        # Build the same target list `_open_identify_menu` uses, so the
        # menu UI is shared.
        from items import Corpse
        _needs_identify = self._needs_identify
        inv_items = [i for i in self.player.inventory if _needs_identify(i)]
        ground_items = [
            i for i in self.ground_items
            if i.x == self.player.x and i.y == self.player.y
               and not isinstance(i, Corpse)
               and _needs_identify(i)
        ]
        self.identify_menu_items = (
            [(i, False, False) for i in inv_items]
            + [(i, True,  False) for i in ground_items]
        )
        if not self.identify_menu_items:
            self.add_message(
                "The scroll's revelation finds nothing to reveal — every item is already known.",
                'info')
            return
        # Flag the picker so _identify_menu_input reveals directly
        # instead of starting the philosophy quiz.
        self._scroll_identify_pending = True
        self.state = STATE_IDENTIFY_MENU
        self.add_message(
            "The scroll trembles in your hand — choose a thing: it, and every unknown thing "
            "of its sort you carry, will be named." if reach == 'sort' else
            "The scroll trembles in your hand — choose the item to be revealed.",
            'info')

    @staticmethod
    def _identify_sort(item) -> str:
        """The sort a Scroll of Identify names together: the item's class
        (every potion, every scroll, every wand, every ring and amulet...)."""
        return str(getattr(item, 'item_class', '') or type(item).__name__.lower())

    def _scroll_full_identify(self, item) -> None:
        """Bypass the philosophy quiz: fully identify `item`. Called when
        the identify menu was entered via a Scroll of Identify (see
        _scroll_identify_pending). With the picker's reach 'sort' (the
        Scroll of Identify), every other unknown thing of the item's sort
        that he carries or stands on is named with it.
        """
        reach = getattr(self, '_scroll_identify_reach', '') or ''
        self._scroll_identify_reach = ''
        self._full_identify(item)
        self.add_message(
            f"Truth crashes through you — it is the {_the_less(item.name)}!",
            'success')
        if reach == 'sort':
            sort = self._identify_sort(item)
            more = [it for it in self._identify_reach_pool('pack')
                    if it is not item and self._identify_sort(it) == sort
                    and self._needs_identify(it)]
            named = []
            for it in more:
                if self._needs_identify(it):        # (a copy of a kind just named is known)
                    self._full_identify(it)
                    named.append(it)
            if named:
                self.add_message(
                    f"Its touch names the rest of that sort you carry: "
                    f"{self._named_list(named)}.", 'success')
        if item.lore:
            self._lore_subject = item
            self.state = STATE_LORE

    @staticmethod
    def _named_list(named: list) -> str:
        """'the A, the B and the C' (four at most, then 'N more')."""
        names = [f"the {_the_less(i.name)}" for i in named]
        if len(names) > 4:
            names = names[:4] + [f"{len(named) - 4} more"]
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

    def _identify_reach_pool(self, reach: str = 'pack') -> list:
        """What a Scroll of Identify reaches: everything he carries (the pack,
        and what he wears and wields) and what lies at his feet ('pack'); and
        every thing lying in his sight ('sight') or anywhere on this floor
        ('floor'). Never a corpse (its own lore path) nor a chest, a trader
        or a fixture (only loot lying loose)."""
        import philosophy_mastery as pm
        from items import Container, Corpse, Item
        px, py = self.player.x, self.player.y
        pool = pm.carried(self.player) + [
            g for g in self.ground_items if g.x == px and g.y == py]
        if reach in ('sight', 'floor'):
            seen = getattr(self, 'visible', None) or set()
            pool += [g for g in self.ground_items
                     if isinstance(g, Item) and not isinstance(g, Container)
                     and (reach == 'floor' or (g.x, g.y) in seen)]
        out = []
        for it in pool:
            if not isinstance(it, Corpse) and all(it is not o for o in out):
                out.append(it)
        return out

    def _scroll_identify_mass(self, limit: int | None = None, reach: str = 'pack') -> None:
        """A Scroll of Identify that needs no picker: fully identify every
        unknown thing it reaches (``_identify_reach_pool``: 'pack', 'sight'
        or 'floor'), or the first ``limit`` of them when one is given.
        """
        count = 0
        for it in self._identify_reach_pool(reach):
            if self._needs_identify(it):
                self._full_identify(it)
                count += 1
                if limit is not None and count >= limit:
                    break
        where = {'sight': "your pack and everything in sight",
                 'floor': "your pack and the whole floor"}.get(reach, "your pack")
        if count:
            self.add_message(
                f"Revelation washes over {where}: "
                f"{count} item{'s' if count != 1 else ''} named!",
                'success')
        else:
            self.add_message("The scroll's revelation finds nothing left to reveal.", 'info')

    def _omnisight_corpse_reveal(self) -> None:
        """Scroll of Omnisight (identify_lore): also opens the lore of every
        carried corpse's kind the hero has not studied: its species joins
        lore_known_monster_ids (its Bestiary page) and counts as STUDIED (a
        study of its kind for its monster family: family_lore), every
        carried corpse of it is identified, and a line says so. (It was the
        first such corpse only.) Silent no-op if the kid carries no corpses.
        """
        from items import Corpse
        lore_known = getattr(self.player, 'lore_known_monster_ids', None)
        if lore_known is None:
            return
        studied = getattr(self.player, 'studied_monster_ids', set()) or set()
        done = set()
        for it in list(self.player.inventory):
            if isinstance(it, Corpse):
                sp = getattr(it, 'monster_id', '') or ''
                if not sp or sp in studied or sp in done:
                    continue
                done.add(sp)
                lore_known.add(sp)
                for other in self.player.inventory:
                    if isinstance(other, Corpse) and getattr(other, 'monster_id', '') == sp:
                        other.id_level = 5
                self.add_message(
                    f"Omnisight blooms over {the_name(kind_of_corpse(it), lower=True)}'s corpse -- "
                    f"its whole species opens up in your mind.",
                    'success')
                self._family_study(sp)

    def _forgettable(self, it) -> bool:
        """A thing the hero knows and could forget: a copy fully identified
        (its own identify or its kind known), never a corpse, never treasure
        (known by sight, treasure.py: the teeth must bite something real),
        never the Philosopher's Shard (bricking the ID system is too brutal)."""
        from items import Corpse, is_fully_known
        from naming import proper_name
        if it is None or isinstance(it, Corpse) or not hasattr(it, 'id_level'):
            return False
        if getattr(it, 'item_class', '') == 'treasure':
            return False
        if getattr(it, 'id', '') == 'philosophers_shard':
            return False
        # Only a thing with a look of its own to go back to: bread, raw meat,
        # ammo and lockpicks are known by sight and cannot be "forgotten".
        if proper_name(str(getattr(it, 'unidentified_name', '') or '')) == \
                proper_name(str(getattr(it, 'name', '') or '')):
            return False
        return is_fully_known(it, self.player)

    def _scroll_identify_amnesia(self) -> None:
        """Cursed Scroll of Identify: the kid forgets one kind he had
        identified. Picks a random known thing in the pack and forgets its
        KIND (``_forget_kind``): every copy, here or anywhere, is unknown
        again, blessing included. Per user 2026-05-29 (D3) — the cursed
        scroll has TEETH.
        """
        import random as _rng
        candidates = [it for it in self.player.inventory if self._forgettable(it)]
        if not candidates:
            self.add_message(
                "The scroll's words dissolve into nonsense. You feel a chill.",
                'warning')
            return
        target = _rng.choice(candidates)
        old_name = getattr(target, 'name', 'item')
        self._forget_kind(target)
        self.add_message(
            f"The scroll's words burn cold. The {old_name} — you no longer recognize it.",
            'danger')

    # `_quick_buc_check` was removed 2026-09-24: dead code (never called
    # anywhere in src/) and its threshold=3/total_qs=5 shape assumed the
    # pre-zero-tolerance threshold rule where you could get 2 wrong. Under
    # the current engine the first wrong ends the quiz, so total_qs=5 was
    # unreachable anyway. If a cheap-door BUC-reveal is ever needed, use
    # the same threshold=1 pattern as `_identify_item`.

    # -- Necronomicon custom quiz data -----------------------------------------
    _NECRONOMICON_QUESTIONS = [
        {
            'question': 'What is the first word?',
            'choices': ['Klaatu', 'Kla-tu', 'Clawtoo?'],
            'answer': 'Klaatu',
        },
        {
            'question': 'What is the second word?',
            'choices': ['Barada', 'Barracuda', 'Barba'],
            'answer': 'Barada',
        },
        {
            'question': 'What is the final word?',
            'choices': ['N-cnghnhhnh', 'Nicotine', 'Nada'],
            'answer': 'Nikto',           # hidden 4th option via key "4"
            '_hidden_4': 'Nikto',         # marker for the draw code
        },
    ]

    def _learn_from_spellbook(self, book: 'Spellbook'):
        """v2.12.0 spellbook-read: ONE grammar question at book.tier (regular
        books, quiz_threshold=1) or THREE (unique artifact books like the
        Necronomicon/Sefer Yetzirah, quiz_threshold=3). Right = spell learned.
        Wrong = book DESTROYED unless Ring of Scheherazade (`scroll_save_on_fail`)
        or a `single_copy` book preserves it -- mirrors the v2.10.0 scroll-read
        contract. Spellbooks are one-read even on success (you internalize the
        spell, the physical text is consumed).
        """
        if (getattr(book, 'is_consumable_artifact', False)
                or book.spell_id not in self.player.known_spells) and not self._gate('read', item=book):
            return
        # v2.10.0: artifact spellbooks (Book of Thoth) fire an EFFECT on
        # read, not learn-a-spell (and the Book of Thoth is not consumed:
        # see _read_book_of_thoth). Route through the dedicated
        # handler before the learn-a-spell early-out (which would incorrectly
        # skip the read if the "spell_id" happened to match a known spell).
        if getattr(book, 'is_consumable_artifact', False):
            self._read_book_of_thoth(book)
            return

        spell_id = book.spell_id
        if spell_id in self.player.known_spells:
            self.add_message(f"You already know {book.spell_name}.", 'info')
            return

        # Necronomicon: custom "Say The Words" quiz
        if book.id == 'necronomicon':
            self._necronomicon_quiz(book)
            return

        self.state = STATE_QUIZ
        self.quiz_title = "DECIPHER SPELLBOOK  --  GRAMMAR"

        def on_complete(result):
            self.state = STATE_PLAYER
            result_success = bool(result.success)

            if not result_success:
                # Chain-equip passive: scroll_save_on_fail (Ring of Scheherazade)
                # also saves spellbooks -- same contract as the v2.10.0 scroll
                # read: on quiz fail, the book survives but is not consumed.
                try:
                    from chain_passives import player_has_passive
                    _saved = player_has_passive(self.player, 'scroll_save_on_fail')
                except ImportError:
                    _saved = False
                # single_copy books (any future spawn-once spellbook) also
                # survive a failed read so a one-shot quest doesn't brick.
                if getattr(book, 'single_copy', False) or _saved:
                    if _saved:
                        self.add_message(
                            "The Ring of Scheherazade steadies the page -- the tome survives, unread.",
                            'warning')
                    else:
                        self.add_message(
                            "The words swim across the page. Its time is not now.",
                            'warning')
                    self._advance_turn()
                    return
                book.identified = True
                self.player.known_item_ids.add(book.id)
                self.player.remove_from_inventory(book)
                self.add_message(
                    "The tome resists your reading, its pages crumbling to dust.",
                    'warning')
                self._advance_turn()
                return

            # Success: learn the spell + consume the book.
            mp_cost = book.mp_cost
            self.player.known_spells[spell_id] = mp_cost
            self._seeker_event('spell_learned', spell=spell_id)
            book.identified = True
            self.player.known_item_ids.add(book.id)
            self.player.remove_from_inventory(book)
            self.add_message(
                f"You master the arcane text! {book.spell_name} learned! (costs {mp_cost} MP)",
                'success')
            # The first three spells are worth a line; after that it is study.
            import chronicle as _chr
            if _chr.once_count(self, 'spell:') < 3:
                self._chron('milestone',
                            f"Learned the words of {book.spell_name} by heart.",
                            once=f'spell:{spell_id}')
            self._advance_turn()

        # v2.12.0: spellbook_chain_bonus (Ring of Scheherazade) now LOWERS the
        # read tier (parallels how grammar_chain_cap_bonus was repurposed for
        # scrolls in v2.10.0). A T4 book read at effective T3 is easier AND
        # uses a lower-tier grammar quiz.
        _effective_tier = int(getattr(book, 'tier', book.quiz_tier))
        try:
            from chain_passives import get_spellbook_chain_bonus
            _effective_tier = max(1, _effective_tier - get_spellbook_chain_bonus(self.player))
        except ImportError:
            pass

        # v2.12.0: read threshold is book.quiz_threshold (1 for regular, 3
        # for unique artifacts). BUC no longer shifts threshold (there's only
        # one question at threshold=1 for regular books, so +/-1 wouldn't
        # meaningfully help/hinder).
        _threshold = int(book.quiz_threshold)

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='grammar',
            tier=_effective_tier,
            callback=on_complete,
            threshold=_threshold,
            total_qs=_threshold,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('grammar'),
            base_seconds=self.player.get_quiz_timer('grammar'),
        )

    def _read_book_of_thoth(self, book: 'Spellbook'):
        """The Book of Thoth: T5 grammar. Success = omniscience (identify
        EVERY item in inventory / tile / equipped, reveal lore of every
        corpse species KILLED this run, recharge every wand to max). Failure
        = Setne's curse (3d6 psychic damage, three items in the pack lose
        their known type, 20 turns Stunned).

        Reading does NOT consume the book (DEEDS_KARMA_DESIGN 11.12): its
        power is spent after one read, pass or fail, and the book stays in
        the pack, as "Book of Thoth (Read)", until it is laid on an altar to
        keep the oath sworn to Neferkaptah (setne_tomb.py). A second read
        does nothing. A failed read still owes the return: the oath does not
        care whether you understood the book, only that you opened it.
        """
        if getattr(book, 'spent', False):
            from setne_tomb import data as _setne_data
            self.add_message(_setne_data().get(
                'read_spent_message', "The words remain upon the page, but they will not work their wonder a second time."),
                'info')
            return
        display = self._bare_name(book)
        self.state = STATE_QUIZ
        self.quiz_title = f"READING {display.upper()}  --  GRAMMAR"

        def on_complete(result):
            self.state = STATE_PLAYER
            # The power goes out of it after one reading, whatever the
            # reading was worth. The book itself stays: it is owed back.
            book.identified = True
            self.player.known_item_ids.add(book.id)
            self._thoth_mark_spent(book)
            # What the dead read when they come (ENG-06, CON-02): their
            # "you never even opened it" scene keys on this deed's absence.
            import deeds
            deeds.note(self, 'told.read_thoth', source='book_of_thoth', unique=True)

            if result.success:
                self._book_of_thoth_omniscience()
            else:
                self._book_of_thoth_curse()
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='grammar',
            tier=int(getattr(book, 'quiz_tier', 5)),
            callback=on_complete,
            threshold=int(getattr(book, 'quiz_threshold', 3)),
            total_qs=int(getattr(book, 'quiz_threshold', 3)),
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('grammar'),
            base_seconds=self.player.get_quiz_timer('grammar'),
        )

    def _book_of_thoth_omniscience(self):
        """Success payload: identify all held items, reveal all corpse
        species lore for kills this run, recharge every wand to max.
        """
        from items import Corpse, Wand
        # 1) Identify EVERY unidentified item -- inventory + equipped + tile.
        id_count = 0
        pool = list(self.player.inventory) + [
            g for g in self.ground_items
            if g.x == self.player.x and g.y == self.player.y
        ]
        # Equipped items
        if self.player.weapon:
            pool.append(self.player.weapon)
        if self.player.ranged_weapon:
            pool.append(self.player.ranged_weapon)
        for s in self.player.armor_slots:
            if s:
                pool.append(s)
        if self.player.shield:
            pool.append(self.player.shield)
        for s in getattr(self.player, 'accessory_slots', []):
            if s:
                pool.append(s)
        amulet = getattr(self.player, 'amulet_slot', None)
        if amulet:
            pool.append(amulet)
        seen_ids = set()
        for it in pool:
            if isinstance(it, Corpse):
                continue
            if id(it) in seen_ids:
                continue
            seen_ids.add(id(it))
            if self._needs_identify(it):
                self._full_identify(it)
                id_count += 1
        # 2) Reveal lore for every corpse species KILLED this run. The
        # game tracks all monster kinds encountered in known_monster_ids;
        # for the Thoth reveal we push them all into lore_known_monster_ids,
        # which opens their Bestiary pages. It teaches NO monster family
        # tiers (MONSTER_FAMILIES_DESIGN decision 4): those count only what
        # the hero studied himself (studied_monster_ids), and a kind only
        # opened here can still be studied from its corpse.
        lore_count = 0
        known = getattr(self.player, 'known_monster_ids', set())
        lore_known = getattr(self.player, 'lore_known_monster_ids', None)
        if lore_known is not None:
            for mid in list(known):
                if mid not in lore_known:
                    lore_known.add(mid)
                    lore_count += 1
        # 3) Recharge every wand in inventory to max charges.
        wand_count = 0
        for it in self.player.inventory:
            if isinstance(it, Wand):
                if it.charges < it.max_charges:
                    it.charges = it.max_charges
                    wand_count += 1
        self.add_message(
            "The book opens and every hidden thing you carry names itself in the "
            "same voice.", 'success')
        if id_count:
            self.add_message(
                f"{id_count} item{'s' if id_count != 1 else ''} revealed.",
                'success')
        if lore_count:
            self.add_message(
                f"The lore of {lore_count} species you have slain unfolds in your mind.",
                'success')
        if wand_count:
            self.add_message(
                f"{wand_count} wand{'s' if wand_count != 1 else ''} crackle at maximum charges.",
                'success')
        if not (id_count or lore_count or wand_count):
            self.add_message(
                "The book's revelation finds nothing left to reveal.",
                'info')
        self._chron(
            'discovery', "Read the Book of Thoth, and the world named itself back to me.")

    def _book_of_thoth_curse(self):
        """Failure payload: 3d6 psychic damage, three kinds known from things
        in the pack are forgotten (every copy of each, ``_forget_kind``),
        20 turns Stunned.
        """
        from dice import roll
        import random as _rng
        from floor_curve import hazard
        dmg = hazard(roll('3d6'), self.player.max_hp)
        actual = self.player.take_damage(dmg)
        self.add_message(
            "Setne's curse boils up out of the book -- your mind reels and "
            "the pieces of what you knew scatter like fish in the Nile.",
            'danger')
        self.add_message(
            f"You take {actual} psychic damage.",
            'danger')
        # Three kinds the hero knew, from things in the pack, are forgotten:
        # every copy of each is unknown again (_forget_kind).
        candidates = [it for it in self.player.inventory if self._forgettable(it)]
        _rng.shuffle(candidates)
        forgot_count = 0
        for target in candidates:
            if forgot_count >= 3:
                break
            if not self._forgettable(target):
                continue           # its kind went with an earlier one
            self._forget_kind(target)
            forgot_count += 1
        if forgot_count:
            self.add_message(
                f"{forgot_count} item{'s' if forgot_count != 1 else ''} in your pack "
                f"become strangers to you again.",
                'warning')
        from status_effects import apply_penalty
        apply_penalty(self.player, 'stunned', 20 + 1)
        self.add_message(
            "You are Stunned (20 turns).",
            'danger')
        self._chron(
            'loss', "Misread the Book of Thoth. The dead were displeased.")

    def _necronomicon_quiz(self, book: 'Spellbook'):
        """The Necronomicon: recite The Words (Klaatu Barada Nikto).
        Three threshold questions with a hidden correct answer on Q3.
        Success: learn Army of Darkness. Failure: undead horde spawns."""
        import copy
        qs = [copy.deepcopy(q) for q in self._NECRONOMICON_QUESTIONS]
        # Inject into quiz engine as a custom pool
        qe = self.quiz_engine
        qe.state = QuizState.IDLE
        self.state = STATE_QUIZ
        self.quiz_title = "RECITE THE WORDS  --  NECRONOMICON"
        self._necro_book = book
        self._necro_qs = qs
        self._necro_idx = 0
        self._necro_correct = 0
        self._necro_show_result = False
        self._necro_result_timer = 0.0
        self._necro_last_correct = None
        self._necro_ask_next()

    def _necro_ask_next(self):
        """Load the next Necronomicon question into the quiz engine display."""
        qe = self.quiz_engine
        q = self._necro_qs[self._necro_idx]
        qe.current_question = q
        qe.confused_order = None  # don't shuffle these
        qe.state = QuizState.ASKING
        qe.mode = QuizMode.THRESHOLD
        qe.subject = 'grammar'
        # Grammar is untimed under the current engine contract (2026-05-29+).
        # The Necronomicon flow's pressure comes from the three-in-a-row
        # requirement + the hidden fourth option, not from a clock.
        qe.timed = False
        qe.timer_seconds = 0
        qe.time_remaining = 0.0
        qe.last_answer = ''
        qe.last_correct = False
        qe.correct_count = self._necro_correct
        qe.required = 3
        qe.tier = 1
        self._necro_show_result = False

    def _necro_answer(self, key: int):
        """Handle answer input for the Necronomicon quiz."""
        if self._necro_show_result:
            return  # waiting for result display to clear

        key_map = {
            pygame.K_1: 0, pygame.K_KP1: 0,
            pygame.K_2: 1, pygame.K_KP2: 1,
            pygame.K_3: 2, pygame.K_KP3: 2,
            pygame.K_4: 3, pygame.K_KP4: 3,
        }
        idx = key_map.get(key)
        if idx is None:
            return

        q = self._necro_qs[self._necro_idx]
        choices = q['choices']
        correct_answer = q['answer']

        # Hidden 4th option: "Nikto" on Q3 — only way to get it right
        if idx == 3 and '_hidden_4' in q:
            chosen = q['_hidden_4']
        elif idx < len(choices):
            chosen = choices[idx]
        else:
            return

        is_correct = chosen.strip().lower() == correct_answer.strip().lower()
        if is_correct:
            self._necro_correct += 1
            self.quiz_engine.correct_count = self._necro_correct

        # Show result briefly
        self._necro_last_correct = is_correct
        self._necro_show_result = True
        self._necro_result_timer = 0.6

        # Update quiz engine display for result feedback
        qe = self.quiz_engine
        qe.last_correct = is_correct
        qe.last_answer = chosen
        qe.state = QuizState.RESULT
        qe.result_timer = 0.6

        # If hidden 4th option was picked, add it to visible choices for result display
        if idx == 3 and '_hidden_4' in q:
            q['choices'].append(chosen)

    def _necro_update(self, dt: float):
        """Tick the Necronomicon result display timer."""
        if not self._necro_show_result:
            return
        self._necro_result_timer -= dt
        if self._necro_result_timer <= 0:
            self._necro_show_result = False
            self._necro_idx += 1
            if self._necro_idx >= len(self._necro_qs):
                self._necro_complete()
            else:
                self._necro_ask_next()

    def _necro_complete(self):
        """Resolve the Necronomicon quiz."""
        book = self._necro_book
        self.quiz_engine.state = QuizState.IDLE
        self.quiz_engine.current_question = None
        self.state = STATE_PLAYER

        if self._necro_correct == 3:
            # Perfect: learn Army of Darkness
            spell_id = book.spell_id
            mp_cost = book.mp_cost
            self.player.known_spells[spell_id] = mp_cost
            self._seeker_event('spell_learned', spell=spell_id)
            self._seeker_event('necronomicon', outcome='recited')
            book.identified = True
            self.player.remove_from_inventory(book)
            self.add_message(
                "The words echo through the dungeon. The dead hear you. "
                "Army of Darkness learned!", 'success')
            _snd.play('spell_cast')
        else:
            # Failure: spawn hostile undead
            self.add_message(
                "Hey, I said the words! Maybe not every single little tiny "
                "syllable, but I said them!", 'danger')
            self._spawn_necronomicon_undead()
            self._seeker_event('necronomicon', outcome='failed')
        self._necro_qs = None
        self._advance_turn()

    def _spawn_necronomicon_undead(self):
        """Spawn hostile Deadites when the Necronomicon quiz is failed."""
        import random
        from monster import Monster
        count = random.randint(4, 7)
        px, py = self.player.x, self.player.y
        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        occupied |= self._occupants(hero=False)   # pets and escorts
        # The risen dead are real numbers in monsters.json (LORE, NOT FLOOR:
        # they used to be built from the floor number here).
        defn = _monster_defn('risen_deadite')
        spawned = 0
        for _ in range(count):
            for _attempt in range(20):
                dx = random.randint(-3, 3)
                dy = random.randint(-3, 3)
                nx, ny = px + dx, py + dy
                if (nx, ny) in occupied or (nx, ny) == (px, py):
                    continue
                if not self.dungeon.in_bounds(nx, ny):
                    continue
                if self.dungeon.tiles[ny][nx] not in (1, 4):  # FLOOR or DOOR
                    continue
                if (nx, ny) in self.dungeon.fixture_blocks:
                    continue                  # never on a statue (src/decor.py)
                m = Monster(defn, nx, ny)
                self.monsters.append(m)
                occupied.add((nx, ny))
                spawned += 1
                break
        if spawned:
            self.add_message(
                f"{spawned} Deadites claw their way out of the ground!", 'danger')

    def _spawn_npc_deadite(self):
        """Spawn a single hostile Deadite where the NPC encounter was."""
        from monster import Monster
        npc_m = self._npc_encounter_monster
        if npc_m is None:
            return
        nx, ny = npc_m.x, npc_m.y
        # Fixed numbers from its lore in monsters.json (LORE, NOT FLOOR). It
        # was built here from the floor number: 83-107 health on floors
        # 21-29 against a floor median of 202-432 (bug bash 4, E6).
        m = Monster(_monster_defn('deadite'), nx, ny)
        self.monsters.append(m)
        # Remove the NPC monster so it doesn't remain
        if npc_m in self.monsters:
            self.monsters.remove(npc_m)

    def _summon_undead_pets(self, count: int):
        """Summon friendly undead minions (pets) from Army of Darkness spell."""
        from pet_system import Pet
        px, py = self.player.x, self.player.y
        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        if not hasattr(self, 'pets'):
            self.pets = []
        occupied |= self._occupants()
        import random
        spawned = 0
        for _ in range(count):
            for _attempt in range(20):
                dx = random.randint(-3, 3)
                dy = random.randint(-3, 3)
                nx, ny = px + dx, py + dy
                if (nx, ny) in occupied or (nx, ny) == (px, py):
                    continue
                if not self.dungeon.in_bounds(nx, ny):
                    continue
                if self.dungeon.tiles[ny][nx] not in (1, 4):
                    continue
                if (nx, ny) in self.dungeon.fixture_blocks:
                    continue                  # never on a statue (src/decor.py)
                # Create an undead pet using the existing Pet class
                pet = Pet('fire', nx, ny)  # reuse fire type as base
                pet.species = {
                    'element': 'shadow', 'damage_type': 'drain',
                    'color': (160, 160, 210),
                    'stages': [
                        {'name': 'Deadite', 'symbol': 'z',
                         'msg': 'A shambling deadite claws its way from the earth!'},
                        {'name': 'Deadite', 'symbol': 'z', 'msg': ''},
                        {'name': 'Deadite', 'symbol': 'z', 'msg': ''},
                    ],
                    'special_name': 'Drain Touch',
                    'special_status': 'slowed',
                    'special_status_chance': 0.3,
                }
                pet.level = DEADITE_LEVEL
                pet._refresh_stats()
                pet.hp = pet.max_hp
                pet._summoned_minion = True       # not the one companion (is_companion)
                self.pets.append(pet)
                occupied.add((nx, ny))
                spawned += 1
                break

    def _propagate_identification(self, item_id: str, seed_item=None):
        """Record KIND knowledge for an identified item.

        Every current and future copy of the kind is now fully identified:
        true name, stats, lore, blessing or curse and enchantment (Brandon
        2026-10-18: "once you've identified something, all further instances
        need to be fully identified, including BUC status"). Nothing is
        stamped onto the copies: items.is_fully_known decides it whenever
        the game asks, so a copy in a chest, a trader's stock or a floor not
        yet generated is covered, and forgetting the kind (``_forget_kind``)
        un-knows them all. known_class_ids covers material-variant
        accessories (a ring kind's every level is one type) — see
        items.type_class.

        Identify v3.1 (2026-09-01) additionally learns the item's FORM
        and MATERIAL independently. Once both are in known_forms /
        known_materials, any item matching that form × material combo
        counts as a known kind without a per-id-slug identify.
        """
        from items import type_class, form_id, material_id
        self.player.known_item_ids.add(item_id)
        seed = seed_item
        if seed is None:
            for cand in (list(getattr(self.player, 'inventory', []))
                         + list(getattr(self, 'ground_items', []) or [])):
                if getattr(cand, 'id', None) == item_id:
                    seed = cand
                    break
        if seed is not None:
            cls = type_class(seed)
            if cls:
                self.player.known_class_ids.add(cls)
            fid = form_id(seed)
            if fid:
                if not hasattr(self.player, 'known_forms'):
                    self.player.known_forms = set()
                self.player.known_forms.add(fid)
            mid = material_id(seed)
            if mid:
                if not hasattr(self.player, 'known_materials'):
                    self.player.known_materials = set()
                self.player.known_materials.add(mid)
        _merge = getattr(self, '_merge_newly_known_stacks', None)
        if _merge is not None:
            _merge(force=True)

    def _learn_loot_kinds(self, loot) -> None:
        """Loot that arrived already named (a merchant's strongbox) teaches
        its kind, as any identification does."""
        for it in loot or ():
            if it.__dict__.pop('_learn_kind', False) and getattr(it, 'id', ''):
                self._propagate_identification(it.id, seed_item=it)

    def _kind_knowledge_signature(self) -> tuple:
        p = self.player
        return (len(getattr(p, 'known_item_ids', ()) or ()),
                len(getattr(p, 'known_class_ids', ()) or ()),
                len(getattr(p, 'known_forms', ()) or ()),
                len(getattr(p, 'known_materials', ()) or ()))

    def _merge_newly_known_stacks(self, force: bool = False) -> None:
        """Once a kind is known, copies of it in the pack with the same
        blessing are plainly the same thing: join their stacks (two
        "Potion of Healing" rows become one). Cheap: runs only when the
        known sets have grown (every turn checks; identify paths force it)."""
        p = getattr(self, 'player', None)
        if p is None or not hasattr(p, 'merge_known_stacks'):
            return
        sig = self._kind_knowledge_signature()
        last = getattr(self, '_kind_sig_merged', None)
        self._kind_sig_merged = sig
        if not force and (last is None or sig == last):
            return                 # first look sets the baseline; nothing new learnt
        try:
            p.merge_known_stacks()
        except Exception:
            from game_log import log_error
            log_error("merge_known_stacks failed")

    def _forget_kind(self, item) -> None:
        """The hero forgets what this kind of thing is (a cursed Scroll of
        Identify, the Book of Thoth's curse). The reverse of
        ``_propagate_identification``: the id, its accessory family and its
        form leave the known sets, and every copy the game can reach (worn,
        pack, floor, stored floors, chests and sacks among them, trader
        stock here) loses its own identification, so no copy stays known.
        Its blessing is forgotten too. Treasure and the Philosopher's Shard
        are never chosen by the callers."""
        from items import type_class, form_id
        p = self.player
        iid = getattr(item, 'id', '')
        try:
            cls = type_class(item)
        except Exception:
            cls = None
        fid = form_id(item)
        p.known_item_ids.discard(iid)
        if cls:
            getattr(p, 'known_class_ids', set()).discard(cls)
        if fid:
            getattr(p, 'known_forms', set()).discard(fid)
        pool = self._kind_copies(iid, cls)
        if not any(it is item for it in pool):
            pool.append(item)
        for it in pool:
            if str(getattr(it, 'item_class', '')) == 'treasure':
                continue
            it.id_level = 0
            if hasattr(it, 'buc_known'):
                it.buc_known = False

    def _kind_copies(self, iid: str, cls) -> list:
        """Every copy of one kind the game can reach (``_forget_kind``; a
        mind-eater's meal given back: mind_theft.py)."""
        from items import type_class
        p = self.player

        def same_kind(it) -> bool:
            if getattr(it, 'id', None) == iid:
                return True
            try:
                return bool(cls) and type_class(it) == cls
            except Exception:
                return False

        from main import _all_items_in_save, _stored_floors
        lm = getattr(self, 'level_mgr', None)
        pool = _all_items_in_save(p, {'ground_items': list(getattr(self, 'ground_items', []) or []),
                                      'level_mgr': lm})
        from mystery_system import MerchantNPC
        floors = _stored_floors(lm) if lm else []
        grounds = [list(getattr(self, 'ground_items', []) or [])]
        grounds += [list(f.get('ground_items') or []) for f in floors]
        for ground in grounds:
            for g in ground:
                if isinstance(g, MerchantNPC):
                    pool.extend(getattr(g, 'stock', []) or [])
        # What thieves carry, here and on stored floors (theft.py).
        herds = [list(getattr(self, 'monsters', []) or [])]
        herds += [list(f.get('monsters') or []) for f in floors]
        for herd in herds:
            for m in herd:
                pool.extend(getattr(m, '__dict__', {}).get('stolen_items') or [])
        out, seen = [], set()
        for it in pool:
            if id(it) not in seen and same_kind(it):
                seen.add(id(it))
                out.append(it)
        return out

    def _auto_identify_all(self):
        """Identify every item in inventory and on the ground (Philosopher's Stone).

        Everything goes to full identification — with masteries gone there
        is no chain-5 reveal left to protect behind a cap. Also fills the
        identify v3.1 split-knowledge sets so post-stone pickups continue
        to auto-know.
        """
        from items import type_class, form_id, material_id
        def _stone_id(it):
            if not hasattr(it, 'identified'):
                return
            it.identified = True
            if hasattr(it, 'id_level'):
                it.id_level = 5
            if hasattr(it, 'buc_known'):
                it.buc_known = True

        def _record(it):
            iid = getattr(it, 'id', '')
            if iid:
                self.player.known_item_ids.add(iid)
            try:
                cls = type_class(it)
                if cls:
                    self.player.known_class_ids.add(cls)
                fid = form_id(it)
                if fid:
                    self.player.known_forms.add(fid)
                mid = material_id(it)
                if mid:
                    self.player.known_materials.add(mid)
            except Exception:
                pass

        # Corpses keep their own lore path (items.corpse_is_known), as with
        # the Book of Thoth and the mass Scroll of Identify: the Stone naming
        # a corpse used to mark it studied without the study counting for its
        # monster family, and then it could never be studied at all.
        from items import Corpse
        for item in self.player.inventory:
            if isinstance(item, Corpse):
                continue
            _stone_id(item)
            _record(item)
        for item in self.ground_items:
            if isinstance(item, Corpse):
                continue
            _stone_id(item)
            _record(item)
        # Equipped items too
        for slot_item in self.player.get_equipped_items().values():
            if slot_item:
                _stone_id(slot_item)
                _record(slot_item)

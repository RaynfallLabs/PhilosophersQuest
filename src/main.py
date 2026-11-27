from naming import quantity
import os
import re
from monster import the_name
import random
import sys

# Capture HARD / C-level crashes (pygame/SDL segfaults, Windows access
# violations) that bypass Python's excepthook entirely -- without this a native
# crash leaves NO trace anywhere. faulthandler dumps the C+Python stack of every
# thread to faulthandler.log (next to the save) and to stderr on a fatal signal.
import faulthandler as _faulthandler
try:
    from paths import save_dir as _fh_save_dir
    _fh_path = os.path.join(_fh_save_dir(), 'faulthandler.log')
except Exception:
    _fh_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'faulthandler.log')
try:
    _fh_handle = open(_fh_path, 'a', encoding='utf-8', buffering=1)
    _fh_handle.write('\n==== faulthandler armed ====\n')
    _faulthandler.enable(file=_fh_handle, all_threads=True)
except Exception:
    # Fallback to stderr -- but in a WINDOWED bundle sys.stderr is None and
    # enable() raises RuntimeError, which here (at import, before main()'s crash
    # handler) would silently abort startup. Guard it so arming never crashes.
    try:
        _faulthandler.enable(all_threads=True)
    except Exception:
        pass

import pygame

# FANTASY: get_font is the only fantasy_ui name still consumed by main.py;
# every other UI helper is used exclusively from game_render.RenderMixin.
from fantasy_ui import ScaledFont

from pet_system import Pet, FenrirPet, growl_tag
from quirk_system import QuirkSystem
from container_system import attempt_lockpick
from dungeon import (spawn_monsters, WALL, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR,
                     ALTAR, WATER, LAVA, FOUNTAIN, GRAVE, THRONE, ICE)
from food_system import harvest_corpse, cook_ingredient, cook_compound_recipe
from fov import calculate_fov
from items import Weapon, Armor, Shield, Corpse, Ingredient, Artifact, Container, Lockpick, Accessory, Wand, Scroll, Spellbook, Ammo, Food, Potion, Flask, worn_statuses
from level_manager import LevelManager
from player import Player
import sound_system as _snd
import quiz_sight
from quiz_engine import QuizEngine, QuizState, settle_for as scramble_settle_for
from effects_runtime import build_default_runtime
from renderer import Renderer
from geom import monster_at_tile
import unseen
import splitting
import family_edges
from ui import Sidebar, MessageLog, floor_label
from game_helpers import (
    migrate_buc_item, cycle_tab,
    fix_name_case, a_or_an, lays_loot,
)
from game_states import (
    STATE_PLAYER, STATE_QUIZ, STATE_QUIZ_CONTEXT, STATE_EXIT_QUEST, STATE_ABANDON_QUEST,
    STATE_VICTORY, STATE_DEAD,
    STATE_LORE,
    STATE_ENCYCLOPEDIA,
    STATE_STORY_POPUP, STATE_SHOP,
    STATE_HACK_REALITY, STATE_XYZZY_INPUT,
    STATE_QUIRKS, STATE_CHARACTER_SHEET,
    STATE_STUDY,
    STATE_DROP_QTY_INPUT,
)
from game_states import STATE_MOOBLE_DANCE
from welcome_screen import WelcomeScreen
from study_mode import StudyMode
import layout
from layout import VERSION, FPS
from game_render import RenderMixin
from game_menus import MenuMixin
from game_input import InputMixin
from game_encounters import EncountersMixin
from emberpup_encounter import EmberpupMixin, BloomleafMixin, new_run_state as _emberpup_new_run
from mooble_encounter import MoobleMixin, new_run_state as _mooble_new_run
from game_mooble_dance import MoobleDanceMixin
from black_knight import BlackKnightMixin, new_run_state as _black_knight_new_run
from game_stray_kids import StrayKidsMixin
from stray_kids import new_run_state as _stray_kids_new_run, old_save_state as _stray_kids_old_save
from setne_tomb import SetneMixin, new_run_state as _setne_new_run
from game_magic import MagicMixin
from game_combat import CombatMixin
from game_divine import DivineMixin
from item_actions import ItemActionsMixin
from game_road import RoadMixin
from game_traders import TraderMixin
from game_purse import PurseMixin
from game_families import FamilyMixin
from game_seeker import SeekerMixin
from game_popups import PopupMixin
from game_hazards import HazardsMixin
from game_clan_marks import ClanMarksMixin    # Clan Marks (2026-11-27)
from game_lore_fixtures import LoreFixturesMixin
from game_dressing import DressingMixin
from game_arsenal import ArsenalMixin
from game_lights import LightsMixin
from escort_system import EscortMixin
from bococho_encounter import (BocochoMixin, new_run_state as _bococho_new_run,
                               old_save_state as _bococho_old_save)
from game_race import RaceMixin
from game_riding import RidingMixin
from game_bococho_render import BocochoRenderMixin
from game_songs import SongsMixin
from game_manifest import ManifestMixin
from game_horns import HornsMixin
from game_lore_powers import LorePowersMixin
import lore_powers as lore_powers_mod     # its BLAME hook (game_lore_powers.py)
from game_behaviour import BehaviourMixin
from game_monster_ways import MonsterWaysMixin    # monster behaviour, third wave (AI-3)
from game_effects import EffectsMixin    # the one gate, and the debuffs at work (2026-11-22)
import monster as monster_mod_wards      # its HERO_STRUCK hook (game_wards.py, via MagicMixin)
import habits as habits_mod              # They Learn Your Tricks: his action's line (AI-2)
from spells import LEARNABLE_SPELLS


# ------------------------------------------------------------------
# Module-level helpers
# ------------------------------------------------------------------

def _is_thrown_flask(item) -> bool:
    """A flask thrown for its damage (coatings.throw_spec): the throw menu's
    Flasks tab."""
    import coatings
    return coatings.throw_spec(item) is not None


def _trap_noun(trap_type: str) -> str:
    """A trap's kind as it is said before the word "trap": 'bear_trap' is a
    "bear" trap, not a "bear trap" trap (JNL-11)."""
    name = str(trap_type or '').replace('_', ' ').strip()
    return name[:-5].strip() if name.endswith(' trap') else name


def _trap_label(trap: dict) -> str:
    """What a trap is called in a sentence: its own name for a clan's trap
    ("fairy ring", "snare": src/clan_marks.py), else "<kind> trap"."""
    import clan_marks
    return clan_marks.trap_label(trap)


# Innate saving-throw affinity by build archetype — the gradient-defense identity
# layer (read by Player.save_bonus_for, capped there, so it only biases the odds).
# Stalwart bodies -> CON, strong wills -> WIS, quick scouts -> DEX; frail
# glass-cannon mages deliberately get none (fragility is their cost). Keyed by
# build/player name, like hero passives.
_BUILD_SAVE_AFFINITY: dict[str, dict] = {
    'leonidas of sparta': {'CON': 2}, 'boudicca queen of the iceni': {'CON': 2},
    'achilles son of peleus': {'CON': 2},
    'socrates of athens': {'WIS': 2}, 'saint joan of arc maid of orleans': {'WIS': 2},
    'saint hildegard von bingen': {'WIS': 2}, 'diogenes of sinope': {'WIS': 2},
    'hermes trismegistus': {'DEX': 2}, 'ciri riannon': {'DEX': 2},
    'miyamoto musashi the sword saint': {'DEX': 2}, 'corwin': {'DEX': 2},
}


def _outcome_bonus_category(recipe: dict) -> str:
    """A cooked dish -> its broad kind, for the quirk system's Circe unlock
    (five different kinds): 'permanent' for a legendary feast or a boss
    trophy's dish, else its menu tab (hp, sp, mp, stat, special). See
    kitchen.bonus_category."""
    if not recipe:
        return 'none'
    import kitchen
    return kitchen.bonus_category(recipe)


def _cook_facts(player, recipe: dict) -> dict:
    """What the Seeker's kitchen achievements read off a dish about to be
    cooked (taken BEFORE its ingredients leave the pack): its menu tab,
    whether it is a legendary feast, how many different ingredients it has,
    and how many floors deeper the hero has gone since the longest-carried
    of them was harvested (Ingredient.harvest_floor, stamped by
    Game._harvest; rations and found food carry no stamp)."""
    import kitchen
    from items import Ingredient
    if not recipe:
        return {'tab': None, 'legendary': False, 'parts': 0, 'carried': 0}
    parts = kitchen.parts(recipe)
    deepest = int(getattr(player, 'deepest_floor_reached', 1) or 1)
    carried = 0
    for pid in parts:
        for it in getattr(player, 'inventory', None) or ():
            if isinstance(it, Ingredient) and kitchen.resolve(getattr(it, 'id', '')) == pid:
                hf = getattr(it, 'harvest_floor', None)
                if hf:
                    carried = max(carried, deepest - int(hf))
                break
    return {'tab': kitchen.dish_tab(recipe), 'legendary': kitchen.is_legendary(recipe),
            'parts': len(parts), 'carried': max(0, carried)}


def _new_kind_threshold(player, threshold) -> int:
    """Right answers to put on a kind for the first time (quirk_system.
    new_kind_threshold: one fewer with Proteus' Many Shapes)."""
    from quirk_system import new_kind_threshold
    return new_kind_threshold(player, threshold)


def _kitchen_parts(recipe) -> list:
    """A dish's different ingredients (kitchen.parts), for the cooking quirks."""
    import kitchen
    return kitchen.parts(recipe) if recipe else []


STARVE_SHARE = 0.02
ARC_SHARE = 0.05          # a stray arc of lightning: this share of a creature's health
from floor_curve import (WANDER_HUNTING_CAP, natural_regen, rest_room,    # noqa: E402
                         wander_alive_cap)


def _stored_floors(lm):
    """Each stored floor of a LevelManager, as a dict the load migrations
    understand. They asked for `lm.levels`, which has never existed (floors
    are kept in `_saved` as (dungeon, monsters, items)), so every migration
    skipped every floor but the one the player stood on."""
    out = []
    for val in (getattr(lm, '_saved', None) or {}).values():
        if isinstance(val, dict):
            out.append(val)
        elif isinstance(val, (tuple, list)) and len(val) >= 3:
            out.append({'dungeon': val[0], 'monsters': val[1], 'items': val[2],
                        'ground_items': val[2]})
    return out


def _world_turn(fn):
    """The world's turn (Game._advance_turn) is not what a Kit or character
    sheet action said: the "Result" box (item_actions) captured every message
    until the hero was back on the screen, so a rat's bite or a hunger pang
    in the turn the action spent pushed the action's own line out. Capture
    pauses for the turn and goes on after it while the action is still
    under way (Take & Equip: the pickup's turn, then the equip quiz)."""
    import functools

    @functools.wraps(fn)
    def turn(self, *a, **k):
        was = bool(getattr(self, '_item_feedback_on', False))
        self._item_feedback_on = False
        try:
            return fn(self, *a, **k)
        finally:
            if was and getattr(self, '_item_screen_return', None):
                self._item_feedback_on = True
    return turn


def _all_items_in_save(player, state: dict) -> list:
    """Every item a save holds, once each: the hero's worn slots (belt
    included), the pack, the floor underfoot, every stored floor, and the
    contents of any container among them (nested ones too). The ranged,
    lore and BUC migrations each walked their own partial list and so
    missed stored floors, sacks and the belt slot."""
    out, seen = [], set()

    def add(item):
        if item is None or id(item) in seen:
            return
        seen.add(id(item))
        out.append(item)
        for c in getattr(item, 'contents', None) or []:
            add(c)

    for slot in ('weapon', 'ranged_weapon', 'shield', 'amulet_slot', 'belt_slot'):
        add(getattr(player, slot, None))
    for attr in ('armor_slots', 'accessory_slots', 'inventory'):
        for it in getattr(player, attr, None) or []:
            add(it)
    for it in state.get('ground_items', None) or []:
        add(it)
    lm = state.get('level_mgr')
    if lm:
        for lvl_data in _stored_floors(lm):
            for it in lvl_data.get('ground_items', None) or []:
                add(it)
    return out


RING_FEAR_CHANCE = 0.40        # Helm of Achilles: a monster's chance to flee on first sight
DEEP_SLEEP = 10 ** 6           # a zoo, graveyard or barracks sleeper: until woken or stirred (sleepers.py; the status cap of 60 woke them all on a timer)


class Game(InputMixin, MenuMixin, RenderMixin, MagicMixin, CombatMixin, DivineMixin, EncountersMixin,
           EmberpupMixin, BloomleafMixin, BlackKnightMixin, StrayKidsMixin, ItemActionsMixin, RoadMixin, EscortMixin,
           SetneMixin, TraderMixin, PurseMixin, FamilyMixin, SeekerMixin, PopupMixin,
           HazardsMixin, ClanMarksMixin, LoreFixturesMixin, DressingMixin, ArsenalMixin, LightsMixin,
           MoobleMixin, MoobleDanceMixin,
           BocochoMixin, RaceMixin, RidingMixin, BocochoRenderMixin, SongsMixin,
           ManifestMixin, HornsMixin, BehaviourMixin,
           LorePowersMixin, MonsterWaysMixin, EffectsMixin):
    # FANTASY: Grimoire font set -- larger for readability. Read through the
    # UI scale on every use (SCALE_PLAN.md): a window resize can never leave
    # a font of the old size behind.
    font_sm = ScaledFont('body',    20)
    font_md = ScaledFont('body',    26)
    font_lg = ScaledFont('heading', 32)
    font_xl = ScaledFont('title',   42, bold=True)

    # After a resize the quiz clock is given at most one nominal frame for
    # this many updates: a window drag (Windows blocks the loop while an edge
    # is dragged) or a scale change must never cost the player quiz seconds.
    RESIZE_GRACE_FRAMES = 2
    # And any one frame, however long (a title-bar drag, a stall, a slow
    # disk), advances the quiz clock by at most this much.
    MAX_QUIZ_DT = 0.25

    # The purse. Every rise is booked in ``gold_earned`` (found, rewarded,
    # sold), shown on the ending screen as "Gold Earned" beside the purse
    # still carried (it read "Gold Collected" and showed the purse,
    # ECONOMY_REFACTOR_PROPOSAL S7). The hero's own gold coming back (a pile
    # they dropped, what a thief gave back, a loaded save) is set with
    # _set_gold_quietly and is not counted.
    #
    # Coins weigh (Brandon's D2, 2026-10-18; treasure.py): the count is
    # mirrored onto the Player (``purse_coins``) on every change, so the purse
    # counts toward the carry limit and the load tiers like any item. Raising the
    # purse directly never checks the weight: gold a person or the floor
    # gives goes through _gain_gold, which takes only what fits.
    @property
    def player_gold(self) -> int:
        return self.__dict__.get('_player_gold', 0)

    @player_gold.setter
    def player_gold(self, value) -> None:
        old = self.__dict__.get('_player_gold', 0)
        if value > old:
            self.__dict__['gold_earned'] = self.__dict__.get('gold_earned', 0) + (value - old)
            self._seeker_event('gold', amount=int(value - old))
        self.__dict__['_player_gold'] = value
        self._mirror_purse()

    def _set_gold_quietly(self, value) -> None:
        self.__dict__['_player_gold'] = value
        self._mirror_purse()

    def _mirror_purse(self) -> None:
        p = self.__dict__.get('player')
        if p is not None:
            try:
                p.purse_coins = max(0, int(self.__dict__.get('_player_gold', 0) or 0))
            except (TypeError, ValueError):
                p.purse_coins = 0

    def __init__(self, screen: pygame.Surface,
                 player_name: str = 'Adventurer',
                 secret_build: dict | None = None,
                 new_run: bool = True):
        # new_run=False: a shell for load_state (_restore_saved_game), which
        # opens the Seeker itself; counting it would add a journey per load.
        self.screen        = screen
        # A hero's name is shown as a name ("Achilles Son of Peleus", "Leonardo
        # di Ser Piero da Vinci"), however it was typed; every lookup
        # lowercases it again. Small words and name particles stay lower case.
        if secret_build:
            from naming import hero_name
            player_name = hero_name(player_name, secret_build)
        self.player_name   = player_name
        self.secret_build  = secret_build   # dict of stat overrides, or None
        self._resize_grace = 0

        _snd.init()   # initialise procedural sound synthesis (best-effort)
        try:
            import music as _music
            _music.start()   # still playing (or started, if wanted) under the game
        except Exception:
            pass
        self.quiz_engine        = QuizEngine()
        # Pluggable visual-effects runtime. Chain math-combat aura +
        # the two fullscreen takeovers (Divine Intercession, Unicorn)
        # ride on this. See CHAIN_EFFECTS_PLAN.md Phase 1 and
        # docs/design/effects_runtime.md.
        self.effects_runtime    = build_default_runtime()
        self.msg_log            = MessageLog()
        self.sidebar            = Sidebar(screen, layout.RIGHT_X)
        self.level_mgr          = LevelManager()
        self.state              = STATE_PLAYER
        self.combat_target      = None
        self.quiz_title         = ''
        self.equip_menu_items: list      = []
        self.equip_menu_equipped: list   = []   # (slot_name, item) pairs for unequip section
        self._menu_tab: int              = 0    # current tab index for tabbed menus
        self.wand_menu_items: list       = []
        self.scroll_menu_items: list     = []
        self.spell_menu_items: list      = []   # list of spell_ids known to player
        self._lore_hint_text: str | None = None
        self._lore_hint_chain: int       = 0
        self._lore_subject: str | None   = None
        self.identify_menu_items: list   = []
        # Scroll-of-Identify (D2/D3, 2026-05-29; updated post identify-v3):
        # when set, the next pick in the identify menu jumps straight to
        # id_level 5 (fully identified) instead of starting the philosophy
        # quiz. The old "+ mastery" step is gone -- masteries were removed
        # in the 2026-08-06 identify-v3 redesign (commit 2778305).
        self._scroll_identify_pending: bool = False
        # How far that pick reaches: 'sort' (the Scroll of Identify) names
        # every other unknown thing of the chosen one's sort he carries too.
        self._scroll_identify_reach: str = ''
        # The cook menu (game_menus._open_cook_menu): each tab's rows as
        # kitchen.menu_rows gave them, the tab shown, the tab it opened on
        # and why.
        self._cook_rows: dict            = {}
        self._cook_tab: int              = 0
        self._cook_open: tuple           = ('hp', 'nothing')
        self._menu_sprite_cache: dict    = {}   # (item_id, size) -> Surface|None
        self._examine_tab: int           = 0
        self._eat_tab: int               = 0
        self._scroll_tab: int            = 0
        self._throw_tab: int             = 0
        self.eat_menu_items: list        = []
        self.quaff_menu_items: list      = []
        self.examine_menu_items: list    = []   # identified items for examine menu
        self.encyclopedia_category: str  = ''   # current encyclopedia category
        self.encyclopedia_selection: int = 0    # selected index in list view
        self.encyclopedia_entries: list  = []   # current entry list
        self._encyclopedia_entry: object = None # currently viewed entry detail
        self.player_gold        = 0
        self.gold_earned        = 0
        self.turn_count         = 0
        self.dungeon_level      = 1
        self.death_pursues      = False   # True once player ascends L100 with Stone
        self.death_monster      = None    # DeathMonster instance, persists across floors
        self._secret_victory    = False   # True after _trigger_abyss; drives the Abyss-distinct victory screen
        # Deep-lore item spawn levels (one item per range, chosen at game start)
        import random as _lore_rng
        self._lore_levels = {
            'shimmer':     _lore_rng.randint(1,  20),
            'wrench':      _lore_rng.randint(21, 49),
            'fire_scroll': _lore_rng.randint(50, 79),
            'tablet':      _lore_rng.randint(80, 99),
        }
        self._lore_placed: set = set()   # which have been placed this run
        # One-cosmetic-per-item: per-run appearance map for the collapsed
        # ring/amulet types (one mundane look per functional type this game;
        # mirrors the _lore_levels per-run randomization). Keyed by the item's
        # canonical id (formerly the mastery_class slug pre-identify-v3);
        # value is {'name','color'}.
        self._appearance_map = self._roll_appearance_map()
        # Secret cow level state
        self._cow_poke_count: int = 0        # poke counter for the cow NPC
        self._cow_level_done: bool = False   # True once cow level completed
        self._cow_spawned: bool = False       # True once cow placed this run
        self._cow_return_level: int = 0       # level to return to from cow level
        self._cow_npc = None                  # reference to the cow monster entity
        self._cow_level: int = _lore_rng.randint(30, 39)  # which floor gets the cow
        # The abandoned Emberpup (every run, one floor of 3-8; earned: Dungeon Alive slice 8):
        # {'floor', 'spawned', 'outcome'}, and Old Nickel's floor, who wears
        # the Bloomleaf Cloak the pup needs ('cloak_floor', emberpup_encounter.py),
        # kept off a planned mini-boss's floor. Rolled without drawing on the
        # shared random stream, so seeded floors are the same as before.
        self._emberpup: dict = _emberpup_new_run(
            exclude=getattr(self.level_mgr, '_planned_mini_bosses', None) or ())
        self._emberpup_npc = None             # the creature whose screen is open
        self._emberpup_phase: str = 'story'
        self._naming_story = None             # a non-sphere pet's words for the naming popup
        # The Mooble (every run, one floor of 31-45, in a side cave; his
        # dance is a rhythm game): {'floor', 'spawned', 'outcome', 'seed', ...}
        # (mooble_encounter.py). Off the shared random stream, like the pup.
        self._mooble: dict = _mooble_new_run(
            exclude=getattr(self.level_mgr, '_planned_mini_bosses', None) or ())
        self._mooble_npc = None               # the Mooble whose screen is open
        self._mdance = None                   # his dance screen while it is open (game_mooble_dance.py)
        # The Black Knight (every run, one floor of 15-19), on
        # his bridge: {'floor', 'spawned', 'outcome', 'sword_dropped'}. Rolled
        # off the shared random stream, like the Emberpup.
        self._black_knight: dict = _black_knight_new_run()
        self._bk_speech = None                # his floating line, while it shows
        # The Stray Kids idol (every run, one floor of 8-12) and the Zombie
        # Stage it leads to: {'floor', 'spawned', 'touched', 'return_floor',
        # 'outcome', 'photo_dropped'} (stray_kids.py).
        self._stray_kids: dict = _stray_kids_new_run()
        # Setne's Tomb (one floor of 45-65, every run): {'floor', 'spawned',
        # 'sealed', 'room'}. The Book of Thoth's only source (setne_tomb.py).
        self._setne: dict = _setne_new_run()
        # The Bococho's racing camp (every run, one floor of 51-65) and the
        # race on the Underway Run (bococho_encounter.py, game_race.py).
        self._bococho: dict = _bococho_new_run()
        self._bc_npc = None                   # the creature whose screen is open
        # Dungeon Alive (2026-11-12): run state for the domains and what
        # comes after them. 'domains_seen': the domains already announced.
        self._dungeon_alive: dict = {'domains_seen': []}
        self._npc_after_close: list = []      # 'seal_door' / 'expel_up' after an outcome page
        self._notified_rooms: set = set()  # (cx, cy) of special rooms already notified
        # Drop-item state
        self.drop_menu_items: list = []
        self.drop_gold_input: str  = ''   # digit buffer for gold-drop amount prompt
        self.drop_qty_input: str   = ''   # digit buffer for stack-drop quantity prompt
        self._drop_qty_item        = None # the stacked item awaiting a drop quantity
        # Kit / character-sheet item actions (item_actions.py): the screen
        # to return to after an action, and what the action said.
        self._item_screen_return   = None
        self._item_feedback        = []
        self._item_feedback_on     = False
        # Story popup state (quest intro, boss victory, endings)
        self.popup_data: dict | None = None     # title, lines, accent, code
        self.popup_next_state: str   = STATE_PLAYER
        self.defeat_reason      = 'died'   # 'died' | 'starved' | 'fled'
        self._save_on_quit      = True     # False when player explicitly exits without saving
        self._quit_confirmed    = False    # True only when the player confirms exit; a bare
                                           # QUIT event (window-X / spurious OS event) routes to
                                           # the confirm dialog instead of vanishing the run
        self.correct_answers    = 0        # total correct answers this run
        self.wrong_answers      = 0        # total wrong answers this run
        self.missed_questions: list = []   # [{subject, question, correct, chosen}]
        # Per-subject quiz tracking for the Discoveries panel. Keyed by subject
        # name; each value is a dict with 'correct', 'wrong', and 't{1-5}{c,w}'
        # tier-specific counters (e.g. 't3c' = correct at tier 3).
        self.quiz_stats: dict = {}
        self._score_saved       = False    # True after high score is written
        self.quiz_engine.on_answer = self._on_quiz_answer
        self.quiz_engine.on_complete = self._on_quiz_complete
        # A teaching card read (the Seeker's Curious Mind, game_seeker.py).
        self.quiz_engine.on_card = lambda subject: self._seeker_event('card_opened', subject=subject)
        # A craft enchantment (gloves of the Locksmith...): every Nth quiz on
        # its subject forgives the first wrong answer (enchantments.py).
        self.quiz_engine.craft_hook = self._craft_forgives
        self.quiz_engine.daimonion_hook = self._daimonion_stops
        # Any quiz starting sets a rider down first (game_riding.py).
        self.quiz_engine.start_hook = self._riding_quiz_starts
        # A confused hero's quiz words swim, then settle (quiz_engine.settle_for):
        # read as each question goes up.
        self.quiz_engine.scramble_hook = (
            lambda timed: scramble_settle_for(self.player, timed))
        # Stunned sees double, the blind a pool of light, a hallucinating
        # hero a false answer (quiz_sight.py: display only).
        self.quiz_engine.sight_hook = (
            lambda timed: (quiz_sight.sight_for(self.player), quiz_sight.wait_for(self.player, timed)))
        self.quirk_system = QuirkSystem(self)
        # Key-held movement (arrow key auto-repeat)
        self._move_hold_timer   = 0.0      # countdown until next repeated move
        self._move_hold_delay   = 0.18     # seconds before repeat kicks in
        self._move_hold_first   = True     # True = waiting for initial delay
        # Targeting state (ranged and melee attacks)
        self.target_cursor_x    = 0        # world tile position of targeting cursor
        self.target_cursor_y    = 0
        self._target_candidates: list = [] # visible monsters sorted by distance
        self._target_idx        = 0        # which candidate is selected
        self._melee_targeting   = False    # True when using A-key melee targeting
        self._throw_targeting   = False    # True when throwing a potion
        self._observe_targeting = False    # True when using O-key observe
        self._wand_targeting    = False    # True when aiming a combat wand
        self._pending_wand      = None     # Wand being aimed
        self._pet_special_targeting = False     # True when aiming a pet's special
        self._pending_pet_special = None        # Special-attack dict being aimed
        self._pending_pet_special_pet = None    # Pet that will execute the special
        self._throw_potion      = None     # Potion being thrown
        self._throw_reach       = 0        # Throw range based on STR
        # Map view toggle: 'full' = fit entire dungeon, 'close' = scrolling close-up
        self.zoom_mode          = 'full'
        # Debug overlay (F2)
        self._debug_overlay     = False
        # The Journal (chronicle), Lore Hints, & Discovered Recipes (Encyclopedia tabs)
        self._chronicle: list[dict]      = []   # journal entries (chronicle.py); the Journal tab draws them
        self._recalled_hints: list[str]  = []   # saved Recall Lore results
        self._cooked_recipes: list[str]  = []   # recipe names successfully cooked
        # Pet companion system (Soul Spheres)
        self.pets: list[Pet]    = []       # active pet companions, persist across floors
        # People the hero is walking somewhere (escort_system.py): never pets.
        self.escorts: list      = []
        # Mystery system state
        self._active_mystery_altar = None  # MysteryAltar being interacted with
        # Abaddon quest state
        self.seals_broken: set = set()     # set of seal artifact IDs collected
        self.abaddon_resist_removed_turns: int = 0  # turns Abaddon's ward is burned away (altar holy fire)
        self._abaddon_empowered_applied: bool = False  # the Judgment's +50% given to Abaddon
        self._flux_given: bool = False      # "Nobody calls me chicken!" pays once a run
        self.heavenly_host_active: bool = False      # Scales of Michael activated
        self._l100_altars_used: set = set()          # (x,y) of altars already prayed at on L100
        self._l100_altars_tried: set = set()         # (x,y) prayed at, unanswered, this visit to L100
        # Morality / NPC encounter system
        self.karma: int = 0                # cumulative moral score (-10 to +10); changed only through karma.adjust
        # The deeds register (deeds.py): what the hero has done, oaths, people,
        # and the karma block slots and ledger. Never shown as a list.
        import deeds as _deeds_mod
        self._deeds: dict = _deeds_mod.new_register()
        self._npc_pending_option = None    # (raw index, option) while an encounter quiz runs
        self._npc_visible: list | None = None  # [(raw index, option)] shown on the options page
        self._npc_after: str = 'close'     # an outcome's 'then': 'close' or 'options'
        self._npc_encounter_levels: dict = {}  # {level: encounter_def} for this run
        self._npc_encounter_active = None  # current encounter dict being displayed
        self._npc_encounter_monster = None # monster entity for current NPC
        self._encountered_npcs: set = set() # tags of NPCs already encountered
        self._judgment_text: str = ''      # narrative text for judgment result
        self._npc_encounter_phase: str = 'text'   # 'text', 'options', 'select_item', 'outcome'
        self._npc_selected_option: dict | None = None  # option dict chosen by player
        self._npc_outcome_text: str = ''           # outcome text to display
        self._npc_item_list: list = []             # filtered inventory for item selection
        self._npc_item_scroll: int = 0             # scroll offset for item list
        self._npc_triggered_items: set = set()     # item IDs of trigger items player has picked up
        self.player_title: str = ''                # 'Paladin' etc. from judgment
        # Pre-select NPC encounter levels for this run: the legacy
        # schedulers, only while the Road is off. With road_enabled on,
        # _init_road (below) binds every slot itself; running them anyway
        # drew from the shared random stream for results it threw away
        # (bug bash 5, INT-13).
        import karma as _karma_mod
        self._npc_trigger_items_placed: set = set()  # item IDs already spawned as floor loot
        self._encountered_flavor_npcs: set = set()
        if _karma_mod.rules().get('road_enabled', False):
            self._npc_encounter_levels = {}
            self._npc_trigger_item_levels: dict = {}
            self._flavor_encounter_levels: dict = {}
        else:
            from npc_encounters import select_encounter_levels, get_trigger_item_levels
            self._npc_encounter_levels = select_encounter_levels()
            self._npc_trigger_item_levels = get_trigger_item_levels(self._npc_encounter_levels)
            # Story and flavor encounters (the legacy roll)
            from flavor_encounters import select_flavor_encounters
            self._flavor_encounter_levels = select_flavor_encounters()

        # Duck of Doom: one Duck per run, on a uniform-random floor in
        # {1..10}. Tracked so spawn placement (level_manager) can drop
        # it on first entry to that floor.
        self._duck_of_doom_floor: int = random.randint(1, 10)
        self._duck_of_doom_placed: bool = False

        # The Road (road.py, game_road.py): the run's seed for callbacks and
        # delayed rewards, and, with road_enabled, the encounter slots that
        # replace the two legacy schedulers above. Rolled off the shared
        # stream, like the Emberpup and the Black Knight.
        self._init_road()
        # The run's traders (traders.py): planned from the Road's seed on
        # first use, placed on first arrival (game_traders.py).
        self._traders = None

        self._new_level(1)
        # Per-run trackers for chain-equip passives. Per-floor charges are
        # initialised here so first-floor access doesn't AttributeError.
        from chain_passives import reset_per_floor_charges
        reset_per_floor_charges(self.player)
        self.player._chain_passive_once_per_run = set()
        self.player._gorgoneion_used_this_floor = False
        self.player._chain_move_counter = 0
        self.player._chain_no_move_counter = 0
        self.player._reassembly_regen_remaining = 0
        self.player._dragon_blood_active = False
        self.player._death_omen_target = None
        self.player._anti_being_charged = False
        self._show_story_popup('dungeon_entrance', STATE_PLAYER)
        # The Seeker playing this run (game_seeker.py): counts it, and opens
        # whatever achievements are already owed. A shell for a save being
        # loaded waits: load_state opens the Seeker for the loaded run.
        if new_run:
            self._seeker_init(new_run=True)
            # A ghost on floor 1 (built before the Seeker opened) is told now.
            self._bones_ghost_notice(self.dungeon)

    # ------------------------------------------------------------------
    # Message helper
    # ------------------------------------------------------------------

    # A line in the log that has a sound of its own. Checked in order; the
    # first match plays. (Kills, chains and the clock are played where they
    # happen, not from here.)
    _SOUND_CUES = (
        ('trait unlocked', 'trait'),
        ('death has come for the stone', 'dread'),
        ('increases by', 'stat_up'), ('wisdom +', 'stat_up'), ('comes into its own', 'stat_up'),
        ('has hatched', 'trait'), ('evolves into', 'trait'), ('it has become', 'trait'),
        ('grows stronger', 'pet'),
        ('secret door', 'secret'), ('has become a door', 'secret'), ('hidden passages', 'secret'),
        ('the lock yields', 'chest_open'),
        ('you eat the', 'eat'), ('you prepare', 'cook'), ('you harvest the', 'harvest'),
        ('you drink', 'drink'), ('you quaff', 'drink'),
        ('you read the', 'scroll'), ('you kneel', 'pray'),
        ('its nature is known', 'identify'), ('it is the ', 'identify'), ('illuminates the', 'identify'),
        ('and miss!', 'miss'), ('swing at the empty space', 'miss'),
        ("'s blow.", 'dodge'),
    )

    def add_message(self, text: str, msg_type: str = 'info'):
        self.msg_log.add(text, msg_type)
        # An action started from the Kit / character sheet keeps what it
        # said, so the screen it returns to can show it (item_actions.py).
        if getattr(self, '_item_feedback_on', False):
            self._item_feedback.append((str(text), msg_type))
        try:
            low = str(text).lower()
            for needle, cue in self._SOUND_CUES:
                if needle in low:
                    _snd.play(cue)
                    break
        except Exception:
            pass

    def _chron(self, kind: str, text: str, **kw):
        """Write a line in the hero's journal (DEEDS_KARMA_DESIGN 7.2-7.3):
        a brief note the adventurer leaves for himself (docs/STORY_VOICE.md),
        no game terms, no numbers. ``kind`` sorts
        it into the Journal's tabs; ``once=key`` writes it only the first
        time this run. ``tests/test_chronicle_voice.py`` lints every line."""
        import chronicle
        return chronicle.chron(self, kind, text, **kw)

    def _log_chronicle(self, text: str):
        """The old entry point, kept as a shim (kind 'discovery'). Every call
        site in src/ now writes through ``_chron`` with a kind."""
        return self._chron('discovery', text)

    # ------------------------------------------------------------------
    # Philosopher career arc — milestone rewards for cumulative identifies
    # ------------------------------------------------------------------

    def _check_philosopher_thresholds(self):
        """Fire one-time rewards as total_identifies crosses 25/75/125/200/300.

        Called from _on_full_identify after each successful full identification
        (chain >= 3 on uniques; threshold success on commons; corpse lore-id).
        Quick-BUC peeks do NOT count.
        """
        p = self.player
        claimed = p.philosopher_tier_claimed
        n = p.total_identifies
        if n >= 25 and 25 not in claimed:
            claimed.add(25)
            # One point of INT moves max MP by one point (apply_stat_bonus).
            # It used to rebuild max MP as BASE_MP + INT, throwing away what
            # gear, trophies and meals lent (Robe of the Magus 43 -> 24).
            p.apply_stat_bonus('INT', 1)
            p.mp = min(p.mp + 1, p.max_mp)
            self.add_message("First Insight! Your study sharpens your mind. (+1 INT)", 'success')
            self._chron('milestone', "Twenty-five things named. My head is roomier for it.")
        if n >= 75 and 75 not in claimed:
            claimed.add(75)
            self.add_message(
                "Pattern Recognition! You now grasp lesser items at a glance.", 'success'
            )
            self._chron('milestone', "Named so much that common things now tell me what they are.")
        if n >= 125 and 125 not in claimed:
            claimed.add(125)
            p.PER += 1
            self.add_message(
                "Sharper Eye! The world's small details no longer escape you. (+1 PER)", 'success'
            )
            self._chron('milestone', "Named enough to notice small things: glints, scuffs, odd hinges.")
        if n >= 200 and 200 not in claimed:
            claimed.add(200)
            p.WIS += 1
            self.add_message(
                "Sage's Eye! Your patient study deepens your wisdom. (+1 WIS)", 'success'
            )
            self._chron('milestone', "Two hundred things named. I understand the old philosophers now.")
        if n >= 300 and 300 not in claimed:
            claimed.add(300)
            p.philosophers_mantle = True
            self.add_message(
                "The Philosopher's Mantle settles upon you. Every aura is plain to your eye.", 'success'
            )
            self._chron('milestone', "Wearing the Philosopher's Mantle. All I pick up hints at what it is.")

    # ------------------------------------------------------------------
    # Level setup
    # ------------------------------------------------------------------

    def _new_level(self, level: int):
        """Initial game setup only -- creates fresh player."""
        # A weakness or resistance noted in another run is not this one's
        # (affinity.py keeps one queue for the process).
        import affinity as _affinity
        _affinity.drain()
        self.dungeon_level           = level
        dungeon, monsters, items     = self.level_mgr.generate(level)
        self.dungeon                 = dungeon
        self.monsters                = monsters
        self.ground_items            = items
        self.player                  = Player()
        self._mirror_purse()                    # the purse's weight (treasure.py)
        # The player reaches the game (wards, trait counters) from the first
        # turn: a trap on the first step used to find no game to report to.
        self.player._combat_game_ref = self
        monster_mod_wards.HERO_STRUCK = self._ward_hero_struck   # the wards a blow breaks (game_wards.py)
        lore_powers_mod.BLAME = self._lore_powers_blame          # whose blow breaks a peace (slice M)
        # One-cosmetic-per-item: give the player the appearance-stamp hook so
        # accessories entering the pack from any source adopt this run's looks.
        self.player._appearance_stamp = self.apply_appearance

        # Apply secret build stat overrides (ignore _-prefixed metadata keys)
        b = self.secret_build or {}
        for stat, value in b.items():
            if not stat.startswith('_') and hasattr(self.player, stat):
                setattr(self.player, stat, value)
        if b:
            # Recompute derived stats after overrides (STR->max_sp, CON->max_hp, INT->max_mp)
            self.player.max_hp = self.player.starting_max_hp()
            self.player.hp     = self.player.max_hp
            self.player.max_sp = self.player.BASE_SP + self.player.STR
            self.player.sp     = self.player.max_sp
            self.player.max_mp = self.player.BASE_MP + self.player.INT
            self.player.mp     = self.player.max_mp
        # What each stat was when the run began: an altar's rededication never
        # takes one below it (rededication.py). Before the kit, which lends.
        self.player.stats_at_start = {s: int(getattr(self.player, s)) for s in
                                      ('STR', 'CON', 'DEX', 'INT', 'WIS', 'PER')}

        # Innate save affinity by build archetype (see module-level
        # _BUILD_SAVE_AFFINITY). Also re-applied in load_state for old saves.
        self._apply_save_affinity()

        # Immortality flag
        self.player.immortal = bool(b.get('_immortal', False))
        # QA tools flag (Titivillus debug build): unlocks Shift+I immortal toggle
        # and Shift+W floor warp from the player turn.
        self.player.qa_tools = bool(b.get('_qa_tools', False))
        # Journal: secret build
        if self.secret_build:
            bname = self.secret_build.get('_name', self.player_name)
            self._chron('milestone', f"My name is {bname}. I know things others do not.")

        self.player.x, self.player.y = dungeon.rooms[0].center
        self.renderer                = Renderer(self.screen, layout.VIEWPORT_W, layout.VIEWPORT_H)
        self.renderer.set_view_origin(layout.MAP_X, 0)
        self.renderer.set_dungeon(dungeon.width, dungeon.height, layout.MAP_W, layout.GAME_H)
        self._refresh_fov()

        # The Labyrinth announces itself on floor 1 too (audit G17).
        self._announce_domain(level)
        # Oaths, pending rewards and callbacks, the Road's slot (game_road.py)
        self._road_arrive(level)
        # Spawn trigger items and NPC for moral encounters on L1 (if assigned)
        self._maybe_spawn_trigger_item(level)
        self._maybe_spawn_npc(level)
        self._maybe_spawn_flavor_npc(level)
        self._maybe_spawn_magic_carrot(level)
        self._maybe_spawn_unicorn(level)
        self._maybe_spawn_cloak_wearer(level)       # Old Nickel, if floor 1 is his
        self._maybe_place_duck_of_doom(level)
        # Place deep-lore items targeted to this floor (e.g. abyssal_shimmer
        # when _lore_levels['shimmer'] == 1). Without this, lore items on L1
        # only spawn if the player descends and returns — and a save/reload
        # at that point could double-spawn (the lore-placed guard relies on
        # the set surviving the round trip).
        self._maybe_place_lore_items(dungeon, level)

        # Give the player their Philosopher's Shard and build-specific starting kit
        self._give_starting_kit()
        # The kit can raise a maximum (the Charmander Stuffie's CON, the
        # Dreamspun Sketchbook's INT): every hero starts full.
        self.player.hp = self.player.max_hp
        self.player.mp = self.player.max_mp
        self.player.sp = self.player.max_sp
        # Floor 1 is settled like every other floor: no stacked monsters, and
        # quest pieces within reach (only _change_level used to do this).
        self._settle_monsters()
        # A named unique in the starting kit is this run's only copy.
        from items import claim_unique as _claim_unique
        for _it in list(self.player.inventory) + [
                x for x in (self.player.weapon, getattr(self.player, 'shield', None),
                            getattr(self.player, 'ranged_weapon', None)) if x]:
            _claim_unique(_it)

        # One-cosmetic-per-item: stamp this run's appearance onto the starting
        # floor's accessories (and onto any starting-kit ring/amulet in pack).
        self._stamp_ground_appearances()
        for _it in getattr(self.player, 'inventory', []):
            self.apply_appearance(_it)

        # Greeting
        if b.get('_greeting'):
            self.add_message(b['_greeting'], 'success')
        else:
            self.add_message(f"Welcome, {self.player_name}!", 'success')
        self.add_message("Find the Philosopher's Stone and escape!", 'info')
        # Journal: entering the dungeon
        self._chron('milestone', "Entered the dungeon. Must find the Stone below and get back out.")
        # Floor 1's war-band and atmosphere (its den's snoring, a vault's
        # coins) are said at the start, as every later floor's are on
        # arrival. Only _change_level said them, so floor 1's were first
        # heard on coming back up to it, long after (3.5.1: floor 1 holds a
        # band on more than half its maps).
        self._announce_band()
        self._say_atmosphere()
        # A secret build's head start in monster lore (Geralt's medallion)
        # speaks on the first floor too, like every later arrival.
        self._family_arrival(first_visit=True)

    def _say_atmosphere(self):
        """The floor's atmosphere lines (dungeon.atmosphere_messages): the
        first time only (G4: they used to repeat on every visit, so a
        stair-bounce said the same three lines again)."""
        if self.dungeon.__dict__.get('_atmosphere_said'):
            return
        self.dungeon._atmosphere_said = True
        for atmo_msg in getattr(self.dungeon, 'atmosphere_messages', []):
            self.add_message(atmo_msg, 'info')

    def _bones_ghost_notice(self, dungeon):
        """A dead hero's ghost haunts this floor (bones.py): say so, once.
        Floor 1 is built before the Seeker opens, so __init__ calls this
        again for it afterwards (the ghost name is cleared once told)."""
        ghost_name = getattr(dungeon, 'bones_ghost_name', None)
        if not ghost_name:
            return
        self.add_message(
            f"Someone died here with your errand unfinished. The {ghost_name} has not left.",
            'danger')
        _who = ghost_name.replace('Ghost of ', '', 1)
        # One of this Seeker's own past heroes (the profile keeps their names).
        _s = getattr(self, '_seeker', None)
        import seeker_codes as _sc
        self._seeker_event('ghost_met', own=bool(
            _s and _sc.normalise_name(_who) in _s.profile.members('heroes')))
        self._chron(
            'notice',
            f"{_who} came this far before me. What is left of {_who} will fight me.")
        # Announce once: this used to repeat (and re-chronicle) on every
        # return to the floor, even after the ghost was laid to rest.
        dungeon.bones_ghost_name = None

    def _apply_save_affinity(self):
        """Set the player's innate save affinity from the build name. Idempotent:
        called at game start AND from load_state (which replaces self.player, and
        old saves predate the save_affinity field)."""
        aff = _BUILD_SAVE_AFFINITY.get((getattr(self, 'player_name', '') or '').strip().lower())
        if aff and getattr(self, 'player', None) is not None:
            self.player.save_affinity = dict(aff)

    def load_state(self, state: dict):
        """Restore all game state from a previously saved dict (pickle)."""
        import affinity as _affinity
        _affinity.drain()                      # nothing noted before the load is said after it
        # Nor anything the shell said while it built its throwaway floor 1
        # (_restore_saved_game): a hero loaded on floor 30 read "Welcome,
        # ...! Find the Philosopher's Stone and escape!", that floor's domain
        # line and a war-band "somewhere on this floor" that was never his
        # (bug bash 3.5.1 E). The log is not saved; it starts clean.
        self.msg_log.clear()
        self.player        = state['player']
        self.player._combat_game_ref = self     # dropped on save (Player.__getstate__)
        monster_mod_wards.HERO_STRUCK = self._ward_hero_struck   # the wards a blow breaks (game_wards.py)
        lore_powers_mod.BLAME = self._lore_powers_blame          # whose blow breaks a peace (slice M)
        self.player.__dict__.pop('_lp_carry_off', None)          # (an old save's Roc lift: never fired late)
        # One-cosmetic-per-item: re-attach the appearance-stamp hook (dropped on
        # pickle). _migrate_buc_all (below) handles deleted-id remap + stamping
        # of already-owned/ground items.
        self.player._appearance_stamp = self.apply_appearance
        # Save compat: old saves lack ranged_weapon slot
        if not hasattr(self.player, 'ranged_weapon'):
            self.player.ranged_weapon = None
        if not hasattr(self.player, 'hack_tiers_claimed'):
            self.player.hack_tiers_claimed = set()
        # Compat: fields added after initial release
        if not hasattr(self.player, 'quirk_progress'):
            self.player.quirk_progress = {}
        if not hasattr(self.player, 'unlocked_quirks'):
            self.player.unlocked_quirks = set()
        if not hasattr(self.player, 'quiz_timer_bonuses'):
            self.player.quiz_timer_bonuses = {}
        if not hasattr(self.player, 'power_cooldowns'):
            self.player.power_cooldowns = {}
        if not hasattr(self.player, 'power_uses'):
            self.player.power_uses = {}
        if not hasattr(self.player, 'cooking_hp_gained'):
            self.player.cooking_hp_gained = 0
        if not hasattr(self.player, 'cooking_stat_gained'):
            # Phase 5+ stat-cooking softcap — old saves get a zeroed tracker.
            self.player.cooking_stat_gained = {
                'STR': 0, 'CON': 0, 'DEX': 0, 'INT': 0, 'WIS': 0, 'PER': 0,
            }
        if not hasattr(self.player, 'deepest_floor_reached'):
            # Old save: best estimate is the level_mgr's max_level_reached, falling
            # back to current dungeon_level (it drives the depth caps: feasts' max
            # MP, a rare food's stat gift).
            _max_lvl = getattr(state.get('level_mgr'), 'max_level_reached', None)
            self.player.deepest_floor_reached = _max_lvl or state.get('dungeon_level', 1)
        if not hasattr(self.player, 'chronicle_seen_materials'):
            self.player.chronicle_seen_materials = set()
        if not hasattr(self.player, 'known_spells'):
            self.player.known_spells = {}
        if not hasattr(self.player, 'lockpick_charges'):
            self.player.lockpick_charges = 0
        # Philosopher career arc — new fields in 2026-05-17 identify rebuild
        if not hasattr(self.player, 'total_identifies'):
            self.player.total_identifies = 0
        if not hasattr(self.player, 'philosopher_tier_claimed'):
            self.player.philosopher_tier_claimed = set()
        if not hasattr(self.player, 'philosophers_mantle'):
            self.player.philosophers_mantle = False
        _had_class_ids = hasattr(self.player, 'known_class_ids')
        if not _had_class_ids:
            self.player.known_class_ids = set()
        # Chain-equip tier_bonuses targets: flat damage reduction + HP regen.
        # Added 2026-05-18 with the legendary-uniques chain-equip mechanic.
        if not hasattr(self.player, 'damage_resistances'):
            self.player.damage_resistances = {}
        if not hasattr(self.player, 'regen_bonus'):
            self.player.regen_bonus = 0
        # LevelManager pre-rolls mini-bosses at __init__; old saves predate that.
        # NOTE: check state['level_mgr'] (the one being restored) — not self.level_mgr,
        # which is still the constructor's fresh manager and always has the field.
        _saved_lm = state.get('level_mgr')
        if _saved_lm is not None and not hasattr(_saved_lm, '_planned_mini_bosses'):
            _saved_lm._planned_mini_bosses = _saved_lm._roll_planned_mini_bosses()
        # Phase 3 hero specials — new fields in 2026-05-17 build rebuild
        if not hasattr(self.player, 'hero_passives'):
            self.player.hero_passives = set()
        if not hasattr(self.player, 'hero_specials'):
            self.player.hero_specials = []
        if not hasattr(self.player, 'hero_special_cooldowns'):
            self.player.hero_special_cooldowns = {}
        # The save holds copies of the hero's special dicts: refresh them from
        # hero_specials.py so a later fix to a tier, cooldown or text reaches
        # a run in progress (the cooldowns already running are kept).
        if self.player.hero_specials or self.player.hero_passives:
            try:
                from hero_specials import get_specials_for_build, get_passives_for_build
                _key = (self.player_name or '').lower().strip()
                _acts = get_specials_for_build(_key)
                _pas = get_passives_for_build(_key)
                if _acts or _pas:
                    self.player.hero_specials = list(_acts)
                    self.player.hero_passives = set(_pas)
            except Exception:
                pass
        if not hasattr(self.player, 'qa_tools'):
            self.player.qa_tools = False
        if not hasattr(self.player, '_stand_ac_bonus'):
            self.player._stand_ac_bonus = 0
        if not hasattr(self.player, '_stand_counter_pct'):
            self.player._stand_counter_pct = 0
        if not hasattr(self.player, '_elder_blood_escape_used'):
            self.player._elder_blood_escape_used = False
        # Chain-equip passive tracking (per-floor charges + per-run flags).
        if not hasattr(self.player, '_chain_passive_charges'):
            self.player._chain_passive_charges = {}
        if not hasattr(self.player, '_chain_passive_once_per_run'):
            self.player._chain_passive_once_per_run = set()
        for _attr, _default in (
            ('_gorgoneion_used_this_floor', False),
            ('_chain_move_counter', 0),
            ('_chain_no_move_counter', 0),
            ('_reassembly_regen_remaining', 0),
            ('_dragon_blood_active', False),
            ('_death_omen_target', None),
            ('_anti_being_charged', False),
        ):
            if not hasattr(self.player, _attr):
                setattr(self.player, _attr, _default)
        # ----- Save-bonus system: new attrs + migrations (old saves predate it) -----
        if not hasattr(self.player, '_save_bonus'):
            self.player._save_bonus = {}
        if not hasattr(self.player, 'save_affinity'):
            self.player.save_affinity = {}
        if not hasattr(self.player, '_save_guard'):
            self.player._save_guard = {}
        # Perseus quirk was a debuff-duration-halve flag; it is now a +2 all-saves
        # bonus. Migrate the legacy flag so returning players keep the benefit.
        _qp = getattr(self.player, 'quirk_progress', None)
        if isinstance(_qp, dict) and _qp.get('perseus_active') and not _qp.get('save_bonus_all'):
            _qp['save_bonus_all'] = 2
        # Re-apply innate build save-affinity (load_state just replaced the player;
        # old saves predate the field). Idempotent for current saves.
        self._apply_save_affinity()

        # BUC migration: patch buc/buc_known on all items from old saves
        self._migrate_buc_all(state)
        # Harvest+Cook redesign migration (2026-05-31): old saves have
        # Ingredient objects with pre-redesign ids (orc_meat, dragon_essence,
        # void_essence, etc.) that no longer exist in the new bank. They are
        # dropped (nothing equivalent survives) so the inventory does not
        # hold dead items; ingredients that still exist are refreshed.
        self._migrate_legacy_ingredients(state)
        # One identification knows every copy (2026-10-18): kind knowledge is
        # the known sets themselves, read whenever the game asks
        # (items.is_fully_known), so a loaded copy of a known kind is fully
        # identified with no stamping. Rebuild what an old save lacks.
        self._rebuild_kind_knowledge(state, rebuild_classes=not _had_class_ids)
        self.player_name   = state['player_name']
        self.secret_build  = state.get('secret_build')
        # The build's rule flags (Dad's _joke, _lock_weapon, ...) come from
        # today's SECRET_BUILDS, by name: the copy pickled into an old save
        # kept old rules (an old Dad save still earned boss scrolls). Only a
        # run that started as a build is refreshed; a removed build keeps its
        # saved copy. Starting stats and kit were applied at the start and
        # are not touched.
        if self.secret_build:
            try:
                from welcome_screen import SECRET_BUILDS
                _cur = SECRET_BUILDS.get((self.player_name or '').strip().lower())
                if _cur:
                    self.secret_build = dict(_cur)
                    self._apply_locked_weapon_rule()
            except Exception:
                pass
        # Which run this is (kept in the save; a later save of the same run by
        # another copy of the game is never written over) and, for a save
        # still at its old-mapping path, that path (retired on the next save).
        self._run_id = state.get('_run_id') or f"legacy:{state['player_name']}"
        self._legacy_save_path = state.get('__loaded_from__')
        self.turn_count    = state['turn_count']
        self.dungeon_level = state['dungeon_level']
        self._set_gold_quietly(state['player_gold'])
        self.gold_earned   = state.get('gold_earned', state['player_gold'])
        self.level_mgr     = state['level_mgr']
        # The registry of named items already seen this run belongs to THIS
        # manager. main() builds a throwaway Game before load_state, whose own
        # manager had bound the registry to an empty set: after any load,
        # uniques stopped being once-per-run (one item turned up four times).
        self.level_mgr._bind_uniques()
        self.dungeon       = state['dungeon']
        if not hasattr(self.dungeon, 'pits'):
            self.dungeon.pits = set()
        self.monsters      = state['monsters']
        self.ground_items  = state['ground_items']
        self.correct_answers = state.get('correct_answers', 0)
        self.wrong_answers   = state.get('wrong_answers', 0)
        self.missed_questions = state.get('missed_questions', [])
        self.quiz_stats      = state.get('quiz_stats', {})
        self.pets            = state.get('pets', [])
        self.escorts         = list(state.get('escorts') or [])
        # The Road: a save from before it keeps its legacy encounter dicts
        # for the rest of the run (a disabled Road with a fresh seed).
        import road as _road_mod
        self._road = _road_mod.ensure_state(state.get('_road'))
        import traders as _traders_mod
        self._traders = _traders_mod.ensure_plan(state.get('_traders'))   # None: rolled on first use
        # Abaddon quest state
        self.seals_broken   = state.get('seals_broken', set())
        self.heavenly_host_active = state.get('heavenly_host_active', False)
        self.abaddon_resist_removed_turns = state.get('abaddon_resist_removed_turns', 0)
        self._l100_altars_used = state.get('_l100_altars_used', set())
        self._l100_altars_tried = state.get('_l100_altars_tried', set())
        # Morality system
        self.karma = state.get('karma', 0)
        self._npc_encounter_levels = state.get('_npc_encounter_levels', {})
        self._encountered_npcs = state.get('_encountered_npcs', set())
        self._flavor_encounter_levels = state.get('_flavor_encounter_levels',
                                                   getattr(self, '_flavor_encounter_levels', {}))
        self._encountered_flavor_npcs = state.get('_encountered_flavor_npcs', set())
        if not isinstance(state.get('_road'), dict):
            self._refresh_legacy_encounters()
        self._abaddon_empowered = state.get('_abaddon_empowered', False)
        # None = a save from before the flag existed (decided on arrival).
        self._abaddon_empowered_applied = state.get('_abaddon_empowered_applied', None)
        self._flux_given = state.get('_flux_given', False)
        self._locusts_strengthened = state.get('_locusts_strengthened', False)
        if state.get('_judgment_resolved', False):
            self._judgment_resolved = True
        self._npc_triggered_items = state.get('_npc_triggered_items', set())
        self._npc_trigger_item_levels = state.get('_npc_trigger_item_levels', {})
        self._npc_trigger_items_placed = state.get('_npc_trigger_items_placed', set())
        self.player_title = state.get('player_title', '')
        if state.get('_duck_of_doom_floor') is not None:
            self._duck_of_doom_floor = state['_duck_of_doom_floor']
        self._duck_of_doom_placed = state.get(
            '_duck_of_doom_placed', getattr(self, '_duck_of_doom_placed', False))
        # Ascent / Death Pursuer state
        self.death_pursues = state.get('death_pursues', False)
        self.death_monster = state.get('death_monster', None)
        self._secret_victory = state.get('_secret_victory', False)
        # Deep-lore item spawn tracking
        if '_lore_levels' in state:
            self._lore_levels = state['_lore_levels']
        self._lore_placed = state.get('_lore_placed', set())
        # One-cosmetic-per-item: restore the per-run accessory appearance map.
        # A pre-fix save lacks it -> roll a fresh one so the run still gets
        # consistent per-type looks from here on. (__init__ already rolled one;
        # only overwrite when the save actually carries the field.)
        _amap = state.get('_appearance_map')
        if _amap:
            self._appearance_map = _amap
        elif not getattr(self, '_appearance_map', None):
            self._appearance_map = self._roll_appearance_map()
        # Now that the appearance map + all item collections are restored, heal
        # accessories: remap any deleted variant id to its surviving canonical id
        # (and re-resolve its mechanical def), then stamp the run's look.
        self._migrate_accessory_appearances(state)
        # Recompose composite weapon/armor/shield names + armor AC from current
        # template+material data, so old saves pick up naming fixes ("Hide Hide
        # Armor" -> "Hide Armor") and template rebalances (hide AC 1 -> 2)
        # instead of showing the stale value baked in at instantiation.
        self._migrate_recompose_composite_items(state)
        # ...and the armour ladder (bug bash 3.3.2): enchanted pieces keep
        # their names, named pieces and rings take today's data, worn
        # statuses and stats re-sync (gear_saves.py).
        import gear_saves
        gear_saves.migrate(self.player, _all_items_in_save(self.player, state))
        # Quirk system
        if state.get('quirk_system') is not None:
            self.quirk_system = state['quirk_system']
            self.quirk_system.game = self  # re-bind game reference
        # Secret cow level
        self._cow_poke_count = state.get('_cow_poke_count', 0)
        self._cow_level_done = state.get('_cow_level_done', False)
        self._cow_spawned = state.get('_cow_spawned', False)
        self._cow_level = state.get('_cow_level', 35)
        # Cow return floor — restore so exit portal works post-reload
        self._cow_return_level = state.get('_cow_return_level', 0)
        # Per-floor one-shot charges (Babr-e Bayan, Jade Cicada, Tarnhelm,
        # Tablet of Destinies reroll). Without these the per-floor charge
        # would refresh on every reload — a save-exploit.
        self._first_hit_used   = state.get('_first_hit_used', False)
        self._death_save_used  = state.get('_death_save_used', False)
        self._tarnhelm_used    = state.get('_tarnhelm_used', False)
        self._quiz_reroll_used = state.get('_quiz_reroll_used', False)
        # Journal dedup guards
        self._chronicle_abaddon_start = state.get('_chronicle_abaddon_start', False)
        # Magic carrot + ethereal unicorn one-shot spawn state (added 2026-05-19
        # save-lifecycle audit). Without these, reload re-rolls the spawn
        # target floor; if the new target is on a floor the player hasn't
        # visited yet, a SECOND carrot/unicorn can spawn in the same run.
        if state.get('_magic_carrot_spawned') is not None:
            self._magic_carrot_spawned = state['_magic_carrot_spawned']
        if state.get('_magic_carrot_target_level') is not None:
            self._magic_carrot_target_level = state['_magic_carrot_target_level']
        if state.get('_unicorn_spawned') is not None:
            self._unicorn_spawned = state['_unicorn_spawned']
        if state.get('_unicorn_target_level') is not None:
            self._unicorn_target_level = state['_unicorn_target_level']
        # The abandoned Emberpup: a save from before it existed keeps a run
        # without it (the floors it could wait on may be behind the hero).
        _ep = state.get('_emberpup')
        self._emberpup = dict(_ep) if isinstance(_ep, dict) else {
            'floor': None, 'spawned': False, 'outcome': None}
        self._emberpup_npc = None
        self._naming_story = None
        # The Mooble: a save from before him rolls him a floor still ahead of
        # the hero (none when all of his floors are behind).
        _mo = state.get('_mooble')
        if isinstance(_mo, dict):
            self._mooble = dict(_mo)
        else:
            self._mooble = _mooble_new_run(
                exclude=getattr(self.level_mgr, '_planned_mini_bosses', None) or (),
                above=int(getattr(self.player, 'deepest_floor_reached', 1) or 1))
        self._mooble_npc = None
        self._mdance = None
        # The Black Knight: a save from before him keeps a run without him.
        _bk = state.get('_black_knight')
        self._black_knight = dict(_bk) if isinstance(_bk, dict) else {
            'floor': None, 'spawned': False, 'outcome': None, 'sword_dropped': False}
        self._bk_speech = None
        # The Stray Kids: a save from before them keeps a run without them.
        _sk = state.get('_stray_kids')
        self._stray_kids = dict(_sk) if isinstance(_sk, dict) else _stray_kids_old_save()
        # Setne's Tomb: a save from before it keeps a run without it.
        _st = state.get('_setne')
        self._setne = dict(_st) if isinstance(_st, dict) else {
            'floor': None, 'spawned': False, 'sealed': False, 'room': None}
        # The Bococho: a save from before her keeps a run without her.
        _bcs = state.get('_bococho')
        self._bococho = dict(_bcs) if isinstance(_bcs, dict) else _bococho_old_save()
        self._bc_npc = None
        # Dungeon Alive: a save from before it has seen no domain yet, so the
        # one the hero stands in is announced on his next new floor.
        _da = state.get('_dungeon_alive')
        self._dungeon_alive = dict(_da) if isinstance(_da, dict) else {}
        self._dungeon_alive.setdefault('domains_seen', [])
        self._npc_after_close = []
        # Journal & Lore Hints. An old save holds plain "text (L#)" strings:
        # they become 'legacy' entries that display exactly as before.
        import chronicle as _chronicle_mod
        self._chronicle = _chronicle_mod.migrate(state.get('_chronicle', []))
        # The deeds register; a save from before it is backfilled (who was
        # met, and the karma blocks already spent) by deeds.migrate.
        import deeds as _deeds_mod
        self._deeds = _deeds_mod.migrate(state.get('_deeds'), legacy=state)
        self._recalled_hints = state.get('_recalled_hints', [])
        self._cooked_recipes = state.get('_cooked_recipes', [])
        # Quiz deck state — restore shuffle positions so questions don't repeat on reload
        quiz_deck_state = state.get('quiz_deck_state')
        if quiz_deck_state:
            self.quiz_engine.restore_deck_state(quiz_deck_state)
        # Save compat: weapons created before 2026-05-20 had requires_ammo=None
        # on bow/crossbow/sling templates, so they equipped to the melee slot.
        # Heal in-flight saves: patch the field on every Weapon in player gear,
        # inventory, and ground; relocate any equipped ranged weapon from
        # weapon -> ranged_weapon.
        self._migrate_ranged_weapons()
        # Save compat: common weapons/armor/shields created before 2026-05-20
        # had empty `lore` fields. Recompose from template + material so the
        # examine panel shows lore.
        self._migrate_common_item_lore()
        # Chests can no longer be carried (call 9): one already in the pack
        # of an old save is set down at the hero's feet, unopened.
        self._migrate_carried_containers()
        # Monsters saved before the lore pass take their kind's weaknesses,
        # resistances, shrugs_off and status lists (affinity.py).
        self._migrate_monster_affinities(state)
        # A wand of light's power became its turns (2026-11-19): an old
        # save's still held its radius, and its card showed that as turns.
        self._migrate_light_wands(state)
        # A save on the Zombie Stage from before the dance-off had the band
        # fighting: they go back to their places as performers.
        self._stray_kids_after_load()
        self.renderer.set_view_origin(layout.MAP_X, 0)
        self.renderer.set_dungeon(self.dungeon.width, self.dungeon.height, layout.MAP_W, layout.GAME_H)
        self._refresh_fov()
        # Carrying: worn gear has counted since 2026-10-16, so an old save can
        # load heavier than before (even past the limit). Nothing is taken
        # away: the hero is told at once and can drop or swap gear as usual.
        # _burdened and _load_tier are not trusted from the file; they are
        # worked out afresh (Light, Heavy, Burdened and Overloaded since
        # 2026-11-16, at new lines: a save from before is simply told its
        # load now). The old step counter a save may carry is read by
        # nothing: the load costs speed now (Player.get_speed).
        self.player._burdened = False
        self.player._load_tier = ''
        self._sync_saddlebags()        # her saddlebags, before the load is read (game_riding)
        self._note_burden()
        # This run's achievement counters, then the Seeker (game_seeker.py).
        self._seeker_run = state.get('_seeker_run')
        # The version of the game that wrote this save ('' for one from
        # before 3.5, which kept none): an older one is the Seeker's Rip
        # Van Winkle (game_seeker.SeekerMixin._seeker_init).
        self._saved_version = str(state.get('_game_version') or '')
        self._seeker_init(new_run=False)
        self._show_load_summary_popup()

    def _refresh_legacy_encounters(self):
        """A save from before the Road (v3.1.0 and older) carries its own
        pickled copies of the encounters still ahead. Their karma has no
        kind, so with the karma gate on it moved nothing for the rest of the
        run (SAV-01, INT-01). Each is replaced by today's definition for the
        same tag, priced again; its floor and its trigger item are kept. A
        tag no longer in the data (three v3.1.0 anchors were retired) keeps
        its old dict, with each untyped karma given a kind so it still
        counts: a good choice is a 'stance' (gated, one per block like any
        other), a bad one 'cruelty'."""
        import economy
        from game_road import _encounter_by_tag
        for attr in ('_npc_encounter_levels', '_flavor_encounter_levels'):
            view = getattr(self, attr, None)
            if not isinstance(view, dict):
                continue
            for floor, old in list(view.items()):
                if not isinstance(old, dict) or not old.get('tag'):
                    continue
                _src, cur = _encounter_by_tag(old['tag'])
                if cur is None:
                    for o in old.get('options') or ():
                        for b in (o, o.get('pass'), o.get('fail')):
                            if isinstance(b, dict) and int(b.get('karma', 0) or 0) \
                                    and not b.get('karma_kind'):
                                b['karma_kind'] = 'stance' if int(b['karma']) > 0 else 'cruelty'
                    continue
                try:
                    fresh = economy.price_encounter(cur)
                except Exception:
                    continue
                if fresh is cur:
                    import copy as _copy
                    fresh = _copy.deepcopy(cur)
                if 'trigger_item' in old:
                    fresh['trigger_item'] = old['trigger_item']
                view[floor] = fresh

    def _apply_locked_weapon_rule(self):
        """A build whose starting weapon is part of the hero (_lock_weapon)
        holds it bound. An old save from before the rule kept it loose in the
        pack: bind it if it is wielded, or wield it if the hands are empty.
        Another weapon in hand is left alone."""
        b = self.secret_build or {}
        wid = b.get('_start_weapon')
        if not b.get('_lock_weapon') or not isinstance(wid, str) or self.player is None:
            return
        cur = self.player.weapon
        if cur is not None:
            if getattr(cur, 'id', None) == wid:
                cur.bound_to_wielder = True
            return
        w = next((i for i in self.player.inventory if getattr(i, 'id', None) == wid), None)
        if w is not None:
            self.player.inventory.remove(w)
            w.bound_to_wielder = True
            self.player._apply_equip(w)

    def _migrate_carried_containers(self):
        """Old saves could carry a chest in the pack. Chests are opened in
        place now, so any carried one is put down on the hero's tile (a mimic
        stays a mimic and wakes when opened, as on the floor)."""
        carried = [i for i in list(getattr(self.player, 'inventory', []) or [])
                   if isinstance(i, Container)]
        for chest in carried:
            self.player.inventory.remove(chest)
            chest.x, chest.y = self.player.x, self.player.y
            self.ground_items.append(chest)
            self.add_message(
                f"You set the {self._bare_name(chest)} down at your feet: "
                f"chests are opened where they stand (P).", 'info')
        if carried:
            self.player.refresh_carry_bonuses()

    def _load_looks_valid(self, state: dict) -> bool:
        """Sanity-check that load_state actually restored the run.

        Guards against a silent partial restore: if these are wrong the game
        would look 'fresh' and, once played and quit, overwrite the still-intact
        save on disk. The caller refuses to enter the game loop when this returns
        False, leaving the save recoverable on the next launch.
        """
        return (
            self.player is not None
            and self.dungeon is not None
            and self.dungeon_level == state.get('dungeon_level')
        )

    def _show_load_summary_popup(self):
        """Unmissable confirmation that a save was restored, showing the facts the
        player can verify at a glance. Reuses the STATE_STORY_POPUP chrome like
        _show_quirk_unlock_popup, so a bad restore (Floor 1 / Turn 0 / 0 items) is
        immediately obvious instead of a one-line message that scrolls past."""
        # As the player knows it (S-02), and capitalised like every label.
        weapon_name = (self._display_name(self.player.weapon)
                       if self.player.weapon else 'Unarmed')
        item_count = len(self.player.inventory)
        lines = [
            # one line: the popup joins consecutive lines into a paragraph,
            # which ran "Turn 412 26 items" together
            f'{floor_label(self.dungeon_level)}   |   Turn {self.turn_count}   |   '
            f'{item_count} item{"" if item_count == 1 else "s"}   |   {weapon_name}',
            '',
            'Welcome back, seeker. Your journey continues.',
        ]
        self.popup_data = {
            'title':  'JOURNEY RESTORED',
            'accent': (140, 220, 160),   # green — matches the saved-journey theme
            'lines':  lines,
            'code':   None,
        }
        self.popup_next_state = STATE_PLAYER
        self.state = STATE_STORY_POPUP

    def _migrate_light_wands(self, state: dict) -> int:
        """Every wand of light a save holds reads today's data (lights.
        refresh_wand): carried, lying, in a chest, on a trader's shelf or in
        a thief's hands, on this floor and the stored ones."""
        import lights
        pools = [getattr(self, 'monsters', None) or []]
        lm = state.get('level_mgr') if isinstance(state, dict) else None
        if lm:
            pools += [lvl.get('monsters') or [] for lvl in _stored_floors(lm)]
        found = list(_all_items_in_save(self.player, state))
        for m in (m for pool in pools for m in pool):
            found += getattr(m, 'stolen_items', None) or []
        n = 0
        while found:
            it = found.pop()
            found += getattr(it, 'stock', None) or []
            if getattr(it, 'effect', '') == 'light':
                n += int(lights.refresh_wand(it))
        return n

    def _migrate_monster_affinities(self, state: dict) -> int:
        """Every monster on this floor and every stored one that was saved
        before the lore pass (winning build, slice 2) takes its kind's
        lists from data/monsters.json: affinity.refresh_from_data. One saved
        before the effects pass lays what its kind lays now:
        effect_rules.refresh_monster."""
        import affinity as _affinity
        import effect_rules as _effect_rules
        pools = [getattr(self, 'monsters', None) or []]
        lm = state.get('level_mgr') if isinstance(state, dict) else None
        if lm:
            pools += [lvl.get('monsters') or [] for lvl in _stored_floors(lm)]
        n = 0
        for pool in pools:
            for m in pool:
                n += 1 if _affinity.refresh_from_data(m) else 0
                _effect_rules.refresh_monster(m)
        return n

    def _migrate_ranged_weapons(self):
        """One-shot save migration. Old saves have bows with requires_ammo=None
        because the templates lacked the field at instantiation time. Walk all
        Weapons we can reach and re-derive requires_ammo from weapon_class."""
        from items import Weapon
        AMMO_FOR_CLASS = {'bow': 'arrow', 'crossbow': 'bolt', 'sling': 'stone'}

        def _patch(w):
            if not isinstance(w, Weapon):
                return
            if getattr(w, 'requires_ammo', None):
                return  # already correct
            wcls = getattr(w, 'weapon_class', '') or ''
            ammo = AMMO_FOR_CLASS.get(wcls)
            if ammo:
                w.requires_ammo = ammo
                if wcls == 'sling':
                    w.infinite_ammo = True

        # Walk every item the save holds (stored floors and sacks included)
        for it in _all_items_in_save(self.player, {'ground_items': self.ground_items,
                                                   'level_mgr': self.level_mgr}):
            _patch(it)

    def _migrate_common_item_lore(self):
        """One-shot save migration. Common Weapons/Armor/Shields created
        before the 2026-05-20 lore generation pass have empty .lore fields.
        Recompose lore from the item's stored template + material."""
        from items import (Weapon, Armor, Shield, get_template, get_material,
                            _compose_common_lore, item_noun_for_weapon)
        def _patch(it):
            if not isinstance(it, (Weapon, Armor, Shield)):
                return
            if getattr(it, 'lore', '') or getattr(it, 'is_unique', False):
                return  # already has lore, or it's a unique (don't overwrite)
            material_id = getattr(it, 'material', '')
            iid = getattr(it, 'id', '')
            # Item id format: '{material}_{template}'
            if not material_id or '_' not in iid:
                return
            template_id = iid.split('_', 1)[1] if iid.startswith(material_id) else ''
            if not template_id:
                return
            # Try the right template directory based on item class
            tpl_dir = {Weapon: 'weapons', Armor: 'armor', Shield: 'shields'}.get(type(it))
            if not tpl_dir:
                return
            try:
                tpl = get_template(tpl_dir, template_id)
                # Material can come from weapons or armor pool
                mat = get_material(tpl_dir, material_id) or get_material('armor', material_id) or get_material('weapons', material_id)
                if not tpl or not mat:
                    return
                if isinstance(it, Weapon):
                    noun = item_noun_for_weapon(tpl)
                elif isinstance(it, Armor):
                    noun = 'plate' if 'plate' in template_id else 'piece'
                else:
                    noun = 'face'
                it.lore = _compose_common_lore(tpl, mat, getattr(it, 'name', iid), noun)
            except Exception:
                pass

        for it in _all_items_in_save(self.player, {'ground_items': self.ground_items,
                                                   'level_mgr': self.level_mgr}):
            _patch(it)

        # If a ranged weapon ended up in the melee slot, relocate it
        w = self.player.weapon
        if isinstance(w, Weapon) and getattr(w, 'requires_ammo', None):
            if self.player.ranged_weapon is None:
                self.player.ranged_weapon = w
                self.player.weapon = None
                self.add_message(
                    f"Your {self._bare_name(w)} was a ranged weapon all along -- moved to bow slot.",
                    'info'
                )
            else:
                self.player.inventory.append(w)
                self.player.weapon = None
                self.add_message(
                    f"Your {self._bare_name(w)} is a ranged weapon -- returned to inventory (bow slot occupied).",
                    'info'
                )

    _migrate_buc_item = staticmethod(migrate_buc_item)

    # ------------------------------------------------------------------
    # One-cosmetic-per-item: per-run accessory appearances
    # ------------------------------------------------------------------
    # The cosmetic ring/amulet groups were collapsed in accessory.json to ONE
    # functional definition each, carrying a NEUTRAL fallback look. The real
    # unidentified appearance is dealt here, once per run: each managed type gets
    # exactly one slot-appropriate look from the shared pool (NetHack-style). The
    # map persists in the save so the looks stay stable across reloads.

    def _roll_appearance_map(self, rng=None) -> dict:
        """Deal one appearance per managed (collapsed/renamed) accessory type.

        Returns {mastery_class: {'name': str, 'color': [r,g,b]}}. Deterministic
        for a given `rng` (used by tests). Managed types are the non-unique
        accessories carrying the neutral 'a ring' / 'an amulet' fallback look —
        i.e. exactly the survivors of the collapse. Types with their own bespoke
        unidentified_name (protection rings, resist amulets, uniques, the
        identified-by-default story rings) are skipped and keep their own look.

        If the pool is smaller than the number of managed types of a slot, looks
        are reused round-robin (still deterministic) rather than crashing —
        there is ample headroom (60 ring / 18 amulet looks) so this is a guard.
        """
        import random as _r
        from items import load_items, load_accessory_appearances, type_class
        rng = rng or _r.Random()

        try:
            accs = load_items('accessory')
        except Exception:
            return {}
        try:
            pool = load_accessory_appearances()
        except Exception:
            return {}

        # Collect managed types per slot, keyed by mastery_class (stable id).
        # 'a ring' / 'an amulet' are the neutral fallbacks the migration stamped.
        _NEUTRAL = {'a ring', 'an amulet'}
        managed: dict[str, list] = {'ring': [], 'amulet': []}
        seen: set = set()
        for a in accs:
            if getattr(a, 'is_unique', False):
                continue
            if getattr(a, 'identified', False):
                continue
            uid = (getattr(a, 'unidentified_name', '') or '').strip().lower()
            if uid not in _NEUTRAL:
                continue
            slot = getattr(a, 'slot', None)
            if slot not in managed:
                continue
            cls = type_class(a)
            if cls in seen:
                continue
            seen.add(cls)
            managed[slot].append(cls)

        amap: dict = {}
        for slot, classes in managed.items():
            looks = list(pool.get(slot, []))
            if not looks or not classes:
                continue
            rng.shuffle(looks)
            # Stable order of classes so the deal is deterministic given rng.
            for i, cls in enumerate(sorted(classes)):
                look = looks[i % len(looks)]
                amap[cls] = {'name': look['name'], 'color': list(look['color'])}
        return amap

    def apply_appearance(self, item) -> None:
        """Stamp the run's assigned look onto a managed accessory instance.

        No-op for non-accessories, uniques, and types not in the appearance map
        (which keep their own unidentified_name). Because _display_name only
        shows unidentified_name while the type is unknown, stamping at spawn /
        pickup / load is sufficient and never leaks once identified."""
        from items import Accessory
        amap = getattr(self, '_appearance_map', None)
        if not amap or not isinstance(item, Accessory):
            return
        if getattr(item, 'is_unique', False):
            return
        from items import type_class
        look = amap.get(type_class(item))
        if look:
            item.unidentified_name = look['name']
            try:
                item.color = tuple(look['color'])
            except Exception:
                pass

    def _stamp_ground_appearances(self) -> None:
        """Apply the run appearance map to every accessory currently on the
        floor (and inside open containers at any tile). Called after a floor is
        generated so freshly-spawned rings/amulets adopt this run's looks."""
        for g in getattr(self, 'ground_items', []) or []:
            self.apply_appearance(g)
            for c in getattr(g, 'contents', None) or []:
                self.apply_appearance(c)

    @staticmethod
    def _heal_accessory_id(item) -> None:
        """If `item` is an accessory whose id was deleted by the one-cosmetic
        merge, rewrite it to the surviving canonical id and re-resolve its
        mechanical fields (name/effects/slot/etc.) from the canonical definition.

        Items already IDENTIFIED keep displaying correctly (name resolution
        falls back to item.name, which we refresh here for renamed stat tiers);
        unidentified ones pick up the canonical type + the run's look. No-op for
        non-accessories and for ids that still exist."""
        from items import (Accessory, LEGACY_ACCESSORY_ID_REMAP,
                           get_accessory_def)
        if not isinstance(item, Accessory):
            return
        old_id = getattr(item, 'id', None)
        if old_id not in LEGACY_ACCESSORY_ID_REMAP:
            return
        new_id = LEGACY_ACCESSORY_ID_REMAP[old_id]
        defn = get_accessory_def(new_id)
        if not defn:
            return
        # Rebuild a canonical instance to copy mechanical fields from, preserving
        # the player's per-instance progress (buc, buc_known, id_level, count,
        # enchant, charges). Position is irrelevant here (handled by caller).
        fresh = Accessory({**defn, 'id': new_id, 'item_class': 'accessory'})
        if getattr(fresh, 'kind', ''):
            # A ring folded into a kind (rings.py) keeps the strength it had:
            # the kind at the level of its old tier.
            import gear
            import rings
            rings.relevel(fresh, gear.level_for_tier(int(getattr(item, 'quiz_tier', 1) or 1)))
        # Preserve the player's per-instance progress. NOTE: `identified` is a
        # property backed by id_level (setting it rewrites id_level), so we
        # restore id_level only — never `identified` — to avoid clobbering it.
        preserve = {}
        for attr in ('buc', 'buc_known', 'id_level', 'count', 'charges', 'x', 'y'):
            if attr in item.__dict__:
                preserve[attr] = item.__dict__[attr]
        item.__dict__.update(fresh.__dict__)
        item.__dict__.update(preserve)

    def _migrate_accessory_appearances(self, state: dict):
        """Heal deleted accessory ids + stamp the run's appearance on every
        owned/ground/stored accessory (one-cosmetic-per-item save migration)."""
        heal = self._heal_accessory_id
        stamp = self.apply_appearance

        def fix(item):
            if item is None:
                return
            heal(item)
            stamp(item)
            for c in getattr(item, 'contents', None) or []:
                heal(c)
                stamp(c)

        p = self.player
        for item in getattr(p, 'inventory', []):
            fix(item)
        for slot_item in (getattr(p, 'weapon', None), getattr(p, 'ranged_weapon', None),
                          getattr(p, 'shield', None), getattr(p, 'amulet_slot', None)):
            fix(slot_item)
        for s in getattr(p, 'armor_slots', []) or []:
            fix(s)
        for s in getattr(p, 'accessory_slots', []) or []:
            fix(s)
        for item in state.get('ground_items', []) or []:
            fix(item)
        lm = state.get('level_mgr')
        if lm:
            for lvl_data in _stored_floors(lm):
                for item in lvl_data.get('ground_items', []) or []:
                    fix(item)
        # Carry identified-TYPE knowledge across the collapse: an old save still
        # "knows" the pre-collapse variant ids (e.g. ring_searching_malachite).
        # Remap them to the surviving id so the type stays known to the
        # encyclopedia / auto-id / type-known checks.
        from items import LEGACY_ACCESSORY_ID_REMAP
        kii = getattr(p, 'known_item_ids', None)
        if kii:
            for old, new in LEGACY_ACCESSORY_ID_REMAP.items():
                if old in kii:
                    kii.discard(old)
                    kii.add(new)

    def _migrate_recompose_composite_items(self, state: dict):
        """Recompute name/unidentified_name (+ armor AC) for COMPOSITE items
        from current template+material JSON, so old saves reflect naming fixes
        ('Hide Hide Armor' -> 'Hide Armor') and template rebalances (hide AC
        1 -> 2) instead of the values frozen in at instantiation.

        Composite = id is '<material_id>_<template_id>' with `material` set;
        uniques (own id, no material prefix) are skipped untouched. AC is
        recomputed for ARMOR (deterministic template-base + material, which
        excludes the separate enchant_bonus), and a common weapon takes its
        material's base damage from today's weapon curve (its plus is kept)."""
        from items import (Armor, Shield, Weapon, get_template, get_material,
                           compose_item_name, material_unidentified_name)
        # Hand-authored UNIQUES (ids that are JSON keys, not <material>_<template>
        # composites) must NEVER be recomposed. The startswith() guard below is a
        # heuristic that would corrupt e.g. Bronze Aegis / Cloth of Penelope if a
        # future template id collided -- so also skip any id naming a real unique.
        import json as _rc_json
        from paths import data_path as _rc_dp
        unique_ids = set()
        for _cat in ('weapon', 'armor', 'shield', 'accessory', 'artifact'):
            try:
                with open(_rc_dp('data', 'items', f'{_cat}.json'), encoding='utf-8') as _f:
                    _d = _rc_json.load(_f)
                unique_ids |= set(_d.keys() if isinstance(_d, dict)
                                  else (x.get('id') for x in _d if isinstance(x, dict)))
            except Exception:
                pass

        def recompose(item):
            if item is None:
                return
            mat_id = getattr(item, 'material', None)
            iid = getattr(item, 'id', '') or ''
            if not mat_id or not iid.startswith(f"{mat_id}_") or iid in unique_ids:
                return
            tpl_id = iid[len(mat_id) + 1:]
            if isinstance(item, Shield):
                cat, mat = 'shields', (get_material('armor', mat_id)
                                       or get_material('weapons', mat_id))
            elif isinstance(item, Armor):
                cat, mat = 'armor', get_material('armor', mat_id)
            elif isinstance(item, Weapon):
                cat, mat = 'weapons', get_material('weapons', mat_id)
            else:
                return
            tpl = get_template(cat, tpl_id)
            if not tpl or not mat:
                return
            noun = tpl.get('noun', '')
            item.name = compose_item_name(mat['name'], tpl['name'], noun)
            if cat == 'weapons':
                # The weapon curve of 2026-11-12 (items.weapon_base_damage):
                # an old save's common weapons hit as today's do.
                from items import weapon_base_damage
                item.base_damage = weapon_base_damage(tpl, mat)
            if hasattr(item, 'unidentified_name'):
                # Its disguise as today's data gives it (a save's linen
                # "Rough Cloak" is a "Rough Cloth Cloak" now: one per kind).
                item.unidentified_name = material_unidentified_name(mat, tpl)
            if cat == 'weapons' and getattr(item, 'inlay', None):
                # A smith's silver or cold iron is in its name too: every
                # load recomposed a "Silvered Iron Longsword" back into an
                # "Iron Longsword" (smithing.name_inlay; bug bash WB-D04).
                import smithing as _sm_name
                _sm_name.name_inlay(item)
            if cat in ('armor', 'shields'):
                # Bug bash 3.3.2 (gear.py): AC from the template alone, on body
                # armour and shields; a minor piece gives none. A minor
                # piece's old plus becomes its enchantment level (two levels
                # a point, so nothing is lost), and the tier and threshold
                # follow the level, as for any new piece.
                import gear as _gear
                item.weight_class = _gear.weight_class(tpl)
                core = cat == 'shields' or tpl.get('slot', 'body') in _gear.CORE_SLOTS
                item.ac_bonus = int(tpl.get('base_ac_value', 1)) if core else 0
                if not hasattr(item, 'ench_level'):
                    item.ench_level = 0
                if not core:
                    old_plus = int(getattr(item, 'enchant_bonus', 0) or 0)
                    if old_plus > 0 and not item.ench_level:
                        item.ench_level = min(_gear.MAX_LEVEL, 2 * old_plus)
                    item.enchant_bonus = 0
                item.relevel(int(item.ench_level or 0))
                # What a common piece does to a blow is read live from its
                # template and material (gear.piece_profile:
                # winning-build plan 3.3, slice 4), so an old save's armour
                # turns, conducts and wards exactly as a new one's. Its own
                # dict is cleared (a save from before 3.3.2 carried the old
                # material resistances in it), and the template it is built
                # on is written down.
                if hasattr(item, 'damage_resistances'):
                    item.damage_resistances = {}
                if not getattr(item, 'template_basis', ''):
                    item.template_basis = tpl_id

        def walk(item):
            recompose(item)
            for c in getattr(item, 'contents', None) or []:
                recompose(c)
            # A trader's shelf too: a save's linen cloak in his stock takes
            # its disguise of today ("Rough Cloth Cloak": one per kind).
            for c in getattr(item, 'stock', None) or []:
                recompose(c)

        p = self.player
        for item in getattr(p, 'inventory', []):
            walk(item)
        for slot_item in (getattr(p, 'weapon', None), getattr(p, 'ranged_weapon', None),
                          getattr(p, 'shield', None)):
            walk(slot_item)
        for s in getattr(p, 'armor_slots', []) or []:
            walk(s)
        for item in state.get('ground_items', []) or []:
            walk(item)
        lm = state.get('level_mgr')
        if lm:
            for lvl_data in _stored_floors(lm):
                for item in lvl_data.get('ground_items', []) or []:
                    walk(item)

    def _rebuild_kind_knowledge(self, state: dict, *, rebuild_classes: bool = False):
        """The known-kind state on load, from ``known_item_ids``: the known
        sets are made real sets (a save may hold them as lists or not at
        all), and a save from before accessory families were recorded gets
        the family of every known ring or amulet it holds, as its identify
        would have recorded. Then same-blessing stacks of a known kind join
        up. Nothing is stamped on items: is_fully_known reads the sets."""
        p = self.player
        for attr in ('known_item_ids', 'known_class_ids', 'known_forms', 'known_materials'):
            cur = getattr(p, attr, None)
            if not isinstance(cur, set):
                setattr(p, attr, set(cur or ()))
        if rebuild_classes and p.known_item_ids:
            from items import type_class
            for it in _all_items_in_save(p, state):
                if getattr(it, 'id', None) in p.known_item_ids:
                    try:
                        cls = type_class(it)
                    except Exception:
                        cls = None
                    if cls:
                        p.known_class_ids.add(cls)
        try:
            p.merge_known_stacks()
        except Exception:
            from game_log import log_error
            log_error("merge_known_stacks failed on load")

    def _migrate_buc_all(self, state: dict):
        """Walk every item in inventory, equipment, ground, and stored levels.

        Kind knowledge needs no stamping (items.is_fully_known reads the
        known sets), so this only patches the BUC fields themselves."""
        migrate = self._migrate_buc_item
        # Worn (belt included), pack, ground, stored floors, and sack contents.
        for item in _all_items_in_save(self.player, state):
            migrate(item)

    def _migrate_legacy_ingredients(self, state: dict):
        """Walk every Ingredient item in inventory + ground + stored levels.

        Per the 2026-05-31 harvest+cook redesign, the ingredient bank was
        rebuilt from scratch. Old saves carry Ingredient objects pickled
        with pre-redesign ids (orc_meat, dragon_essence, etc.) that no
        longer exist. Each is dropped (v2.6.5 deleted the Assorted Monster
        Parts it used to become, and nothing equivalent survives) rather than
        left as a dead item that won't cook.

        The kitchen rebuild (2026-11-14) shares one ingredient among close
        kin: an old save's Goblin Shaman part is Goblin Gristle now. Each
        retired id becomes its kept id (data/items/harvest_map.json
        ``aliases``), its name and fields come from today's data, and in the
        pack (and any sack) two stacks that are one ingredient now are
        joined. An id the kitchen does not know at all is still dropped.

        People are not harvested (Brandon, 2026-11-16): a part a person once
        gave (Bandit Trail Ham, Knight's Marching Ham, Elf-Light Acorn) is the
        ordinary food it was in his pack now (harvest_map.json
        ``people_parts``: dried meat, elvish bread), the same count, where
        it lay.
        """
        import kitchen
        from items import Ingredient, make_item_by_id

        valid_ids = set(kitchen.ingredients().keys())

        def _migrate_list(items_list, merge: bool):
            if not items_list:
                return 0
            count = 0
            for i in range(len(items_list) - 1, -1, -1):
                item = items_list[i]
                if not isinstance(item, Ingredient):
                    continue
                food_id = kitchen.person_part_food(getattr(item, 'id', ''))
                if food_id:
                    food = make_item_by_id('food', food_id)
                    if food is not None:
                        food.count = max(1, int(getattr(item, 'count', 1) or 1))
                        food.identified = True
                        food.x, food.y = getattr(item, 'x', 0), getattr(item, 'y', 0)
                        items_list[i] = food
                        continue
                if kitchen.resolve(item.id) not in valid_ids:
                    # Deleted ingredient (assorted/family/legacy) — drop it.
                    items_list.pop(i)
                    count += 1
                else:
                    kitchen.migrate_ingredient(item)
            if merge:
                kitchen.merge_stacks(items_list)
            return count

        total = 0
        inv = getattr(self.player, 'inventory', None)
        total += _migrate_list(inv, merge=True)
        for it in list(inv or []):
            if getattr(it, 'contents', None):
                total += _migrate_list(it.contents, merge=True)
        total += _migrate_list(state.get('ground_items'), merge=False)
        lm = state.get('level_mgr')
        if lm:
            for lvl_data in _stored_floors(lm):
                total += _migrate_list(lvl_data.get('ground_items'), merge=False)
        if total > 0:
            print(f'[Migration] Dropped {total} legacy ingredient(s) that no longer exist')

    def _change_level(self, new_level: int, enter_from_top: bool, via: str = 'stairs'):
        """Transition between levels, preserving the player.

        ``via`` is how the hero left: 'stairs' (the default), 'warp' (a level
        warp or the psychopomp step), 'potion' (gain level), 'trapdoor' or
        'cow' (into or out of the Cow Level) or 'stray_kids' (the Zombie
        Stage). Only a stair carries an escort;
        only a stair descent counts down its floors (escort_system.py)."""
        # A hit noted on the floor being left is not said on the next one.
        import affinity as _affinity
        _affinity.drain()
        # Nor is a Roc's lift ever carried down a stair (slice M: it is set
        # down in the turn of the blow; this is the floor's own guard).
        self.player.__dict__.pop('_lp_carry_off', None)
        # Death comes for the Stone the moment it leaves floor 100, by any
        # route: the stair, a potion of gain level, the Elixir, Hermes'
        # psychopomp step. Only the stair used to set him loose, so a potion
        # drunk on 100 carried the Stone out to a full victory unpursued.
        if (self.dungeon_level == 100 and new_level != 100
                and not getattr(self, 'death_pursues', False)
                and any(isinstance(i, Artifact) and i.id in ('philosophers_stone',
                                                             'complete_tablet_of_second_death')
                        for i in self.player.inventory)):
            self._trigger_death_pursuit()
        # A floor-100 altar takes one prayer a visit: a new visit is a new try.
        self._l100_altars_tried = set()
        _from_level = self.dungeon_level          # (the staircase taken, for Cerberus)
        # Leaving the Emberpup's floor after feeding him is waiting.
        self._emberpup_left(_from_level, new_level)
        # Leaving the Mooble's floor after a dance-off is waiting too.
        self._mooble_left(_from_level, new_level)
        # Off any floor, a rider comes down from the saddle (she follows), and
        # leaving the racing camp's floor is waiting (game_riding, bococho).
        # Down the stairs in the saddle first: the Seeker's Riding Into the Deep.
        if (via == 'stairs' and getattr(self.player, 'riding', False)
                and _from_level < new_level < 900):
            self._seeker_event('rode_down', floor=int(new_level))
        self._riding_level_change(via)
        self._ways_level_change()          # a hold ends with the floor (AI-3)
        self._effects_left_floor()         # so do dread and charm; what was eaten is lost
        self._bococho_left(_from_level, new_level)
        # Notify quirk system before level change (fast-exit check)
        # New depth: a floor deeper than any reached. A side floor (the Cow
        # Level, 999; the Zombie Stage, 997) is a side trip, not depth:
        # counting the farm recharged every once-a-floor ward and charge, and
        # kept them recharged on the way back.
        from boss_levels import is_side_floor as _is_side_floor
        _new_depth = (not _is_side_floor(new_level)
                      and new_level > self.player.deepest_floor_reached)
        qs = getattr(self, 'quirk_system', None)
        if qs:
            # Traits that count floors left quickly, cleanly or without the
            # Shard count only a first descent: ten bounces on one staircase
            # used to earn four of them.
            qs.fresh_descent = _new_depth
            qs.on_stairs_taken_fast()

        # A monster on a floor the player has left is not simulated. Note the
        # turn, so a gate boss can be mended for the time away on return.
        for _m in self.monsters:
            if getattr(_m, 'recovers_when_left', False):
                _m._left_at_turn = self.turn_count
        # The dead are not kept: nothing ever removed a handled corpse-maker
        # from the list (107 entries on one floor after a long stay, all saved).
        self.monsters = [m for m in self.monsters
                         if getattr(m, 'alive', False) or not getattr(m, '_kill_handled', False)]
        # Escorts decide before the old floor is torn down: carried along,
        # arrived (their last stair), suspended (the Cow Level) or lost.
        _esc_carried, _esc_arrived = self._escorts_leaving(self.dungeon_level, new_level, via)
        # A trader's visit ends with the floor (the trade-in), and an order
        # with no stall below to collect it at is paid back (game_traders).
        self._traders_leaving(self.dungeon_level)
        # A Stray Kids show ends when the hero leaves (game_stray_kids).
        self._stray_kids_leaving()
        # Save current level state
        self.level_mgr.save(
            self.dungeon_level, self.dungeon, self.monsters, self.ground_items
        )

        # Curtana's mercy grants up to N max HP "per floor": the counter
        # lives on the weapon and was never reset, making it a lifetime cap.
        for _w in (self.player.weapon, self.player.ranged_weapon,
                   *self.player.inventory):
            if not _new_depth:
                break                    # a floor already walked gives no fresh allowance
            if _w is not None and getattr(_w, '_spare_kill_floor_hp', 0):
                _w._spare_kill_floor_hp = 0

        # Load saved or generate fresh
        saved = self.level_mgr.load(new_level)
        if saved:
            dungeon, monsters, ground_items = saved
            for _m in monsters:
                _left = getattr(_m, '_left_at_turn', None)
                if _left is not None and getattr(_m, 'alive', False):
                    _m.mend_for_absence(self.turn_count - int(_left))
                    _m._left_at_turn = None
        else:
            dungeon, monsters, ground_items = self.level_mgr.generate(new_level)

        self.dungeon      = dungeon
        self.monsters     = monsters
        self.ground_items = ground_items
        # The Dead Sea Scroll: its reader knows the shape of every floor.
        if getattr(self.player, 'knows_all_maps', False):
            for _y in range(dungeon.height):
                for _x in range(dungeon.width):
                    dungeon.explored.add((_x, _y))
        self.dungeon_level = new_level
        # The hero stands on the new floor before anything reads where he is:
        # the floor-entry passives (the Morrigan's ravens, Atalanta's choice)
        # and the encounter spawners used to read the old floor's position.
        self.player.x, self.player.y = self._arrival_tile(dungeon, enter_from_top)
        self._escorts_place(_esc_carried + _esc_arrived)
        # One-cosmetic-per-item: stamp this run's appearance on freshly-spawned
        # (and any unstamped) floor accessories. Idempotent for loaded floors.
        self._stamp_ground_appearances()
        # The arrival is said first, then what the new floor brings (the
        # dungeon's lesson, trophies, procs, omens, the family lines). It was
        # said after a dozen of them: "Wisdom +1... POWER UNLOCKED... You
        # descend to level 3." (3.3.3 play, the lore audit).
        if _is_side_floor(new_level):
            pass        # the opening floor is the announcement, never "level 999"
        elif enter_from_top:
            self.add_message(f"You descend to level {new_level}.", 'info')
        else:
            self.add_message(f"You ascend to level {new_level}.", 'info')
        # Track deepest floor reached for the cooking softcap (rises with descent)
        # A side floor is a side trip, not depth: counting the farm lifted
        # both cooking softcaps to their floor-100 values and stopped the
        # per-descent trophies from ever paying again.
        _was_deepest = self.player.deepest_floor_reached
        # Everything below that is spent "once a floor" is given back only on
        # a floor reached for the first time. Going down and up one stair
        # used to recharge every death ward, absorb, free cast and escape:
        # six lethal blows in a row survived on one charge each.
        _held_charges = None if _new_depth else self._once_a_floor_state()
        if not _is_side_floor(new_level):
            self.player.deepest_floor_reached = max(
                self.player.deepest_floor_reached, new_level
            )
        # The dungeon teaches whoever goes down it: wisdom for new depth.
        if self.player.deepest_floor_reached > _was_deepest:
            _learned = self.player.learn_from_depth(
                _was_deepest, self.player.deepest_floor_reached)
            if _learned > 0:
                self.add_message(
                    f"The dungeon has taught you something. Wisdom +{_learned}. "
                    f"(The combat clock is now {self.player.combat_clock()} seconds.)",
                    'success')
        # Trait points held back by the allowance come in with new depth.
        if self.player.deepest_floor_reached > _was_deepest:
            for _stat, _n in self.player.pay_quirk_stats_owed():
                self.add_message(
                    f"A trait you earned comes into its own: {_stat} +{_n}.", 'success')
        # Fafnir's Heart trophy (2026-05-31): +2 max HP each NEW deepest floor.
        if self.player.deepest_floor_reached > _was_deepest:
            _per_desc = int(getattr(self.player, '_fafnir_per_descent_hp', 0) or 0)
            if _per_desc > 0:
                self.player.max_hp += _per_desc
                self.player.hp = min(self.player.hp + _per_desc, self.player.max_hp)
                self.add_message(
                    f"Fafnir's Heart pulses — your vitality grows. (+{_per_desc} max HP)",
                    'success')
        # Níðhöggr's Scale trophy: +2 max MP each NEW deepest floor.
        if self.player.deepest_floor_reached > _was_deepest:
            _per_desc_mp = int(getattr(self.player, '_nidhogg_per_descent_mp', 0) or 0)
            if _per_desc_mp > 0:
                self.player.max_mp += _per_desc_mp
                self.player.mp = min(self.player.mp + _per_desc_mp, self.player.max_mp)
                self.add_message(
                    f"Níðhöggr's Scale stirs — your mana deepens. (+{_per_desc_mp} max MP)",
                    'success')
        self._notified_rooms = set()   # reset per-floor special room notifications
        # Journal: level milestones and maze entries
        _MILESTONE_FLAVOR = {
            10: "The tunnels turned to a maze here, built to confuse.",
            20: "Heavier air. Heard something large breathing below.",
            30: "Another maze. The walls seem to watch me.",
            40: "Statues here are too lifelike, and none smiling.",
            50: "A third maze. These cannot be natural.",
            60: "Warm stone this deep. Something ancient lives here.",
            70: "A maze again, carved with warnings in dead languages.",
            80: "Claw marks above my reach. Something here strains at a leash.",
            90: "One last maze, and the ground trembles. Near the end now.",
            100: "The deepest place in the world. Must be ready for what waits.",
        }
        if new_level in _MILESTONE_FLAVOR:
            self._chron('milestone', _MILESTONE_FLAVOR[new_level], once=f'depth:{new_level}')
        # Bones ghost notification
        self._bones_ghost_notice(dungeon)
        self.renderer.set_view_origin(layout.MAP_X, 0)
        self.renderer.set_dungeon(dungeon.width, dungeon.height, layout.MAP_W, layout.GAME_H)

        # Spawn trigger items and NPCs for moral encounters (only on first visit)
        if not saved:
            # A mystery already faced this run does not appear again. The
            # floor generator cannot see the run, so about three altars in
            # four were dead: a silent altar and another copy of its key.
            _faced = set(self.player.quirk_progress.get('mysteries_attempted', []))
            if _faced:
                from mystery_system import MysteryAltar, MysteryKeyItem
                ground_items[:] = [
                    g for g in ground_items
                    if not (isinstance(g, (MysteryAltar, MysteryKeyItem))
                            and getattr(g, 'mystery_id', None) in _faced)]
            # Oaths, pending rewards and callbacks, the Road's slot. Never
            # on a side floor: it is a side trip, not depth (game_road.py).
            if not _is_side_floor(new_level):
                self._road_arrive(new_level)
            self._maybe_spawn_trigger_item(new_level)
            self._maybe_spawn_npc(new_level)
            self._maybe_spawn_flavor_npc(new_level)
            self._maybe_spawn_magic_carrot(new_level)
            self._maybe_spawn_unicorn(new_level)
            self._maybe_spawn_cow(new_level)
            self._maybe_spawn_emberpup(new_level)
            self._maybe_spawn_bococho(new_level)
            self._maybe_spawn_cloak_wearer(new_level)   # after the pup: never in his room
            self._maybe_spawn_mooble(new_level)
            self._maybe_spawn_black_knight(new_level)
            self._maybe_spawn_stray_kids_idol(new_level)
            self._maybe_spawn_setne_tomb(new_level)
            self._maybe_place_duck_of_doom(new_level)
        else:
            # Revisit: spawn triggered NPCs if player now has the trigger item
            # (handles the case where player missed the item on first pass)
            self._maybe_spawn_npc(new_level)
            # A save from before Old Nickel meets him on the pup's floor.
            self._maybe_spawn_cloak_wearer(new_level)
            # (and a camp that found no room on the first visit is set up now)
            self._maybe_spawn_bococho(new_level)

        # Reset per-floor artifact states
        self._first_hit_used = False    # Babr-e Bayan
        self._death_save_used = False   # Jade Cicada
        self.player._elder_blood_escape_used = False   # Ciri auto-teleport
        self._quiz_reroll_used = False  # Tablet of Destinies
        self._tarnhelm_used = False     # Tarnhelm
        # Engine wave 3 per-floor resets:
        # Hrunting save: "never failed any man" — one save per floor.
        self.player._hrunting_save_used = False
        # v2.15.1: passive_death_save_bonus per-floor charge reset.
        # A d20+bonus save on death, one per floor while an accessory
        # granting the passive is equipped (Tyet of Isis, etc.).
        self.player._death_save_used_this_floor = False
        # Sharur (engine wave 3): floor_start_reveal_chance — if equipped,
        # roll to reveal a random tile near a stair-down. The start of a
        # floor is its first arrival: each stair bounce used to map more.
        import random as _ew3_rng
        for _slot in (self.player.weapon, getattr(self.player, 'ranged_weapon', None)):
            if not _new_depth:
                break
            _ev_ch = float(getattr(_slot, 'floor_start_reveal_chance', 0.0) or 0.0) if _slot else 0.0
            if _ev_ch > 0 and _ew3_rng.random() < _ev_ch:
                # Find a stair-down tile; reveal a random tile in its 5-tile radius.
                from dungeon import STAIRS_DOWN
                for _y in range(dungeon.height):
                    for _x in range(dungeon.width):
                        if dungeon.tiles[_y][_x] == STAIRS_DOWN:
                            for _ in range(8):
                                _rx = _x + _ew3_rng.randint(-5, 5)
                                _ry = _y + _ew3_rng.randint(-5, 5)
                                if 0 <= _rx < dungeon.width and 0 <= _ry < dungeon.height:
                                    dungeon.explored.add((_rx, _ry))
                            self.add_message(
                                "Sharur whispers — you glimpse a corner of the floor.",
                                'info')
                            break
                    else:
                        continue
                    break
                break
        # Chain-equip per-floor passive charges (free_cast, free_escape,
        # huginn_muninn, demon_command, etc.) reset on every floor change.
        from chain_passives import reset_per_floor_charges
        reset_per_floor_charges(self.player)
        self.player._daimonion_used = 0     # the Ring of Mastery's voice, a floor
        # Harvest+Cook redesign 2026-05-31: per-floor cooking caps reset
        # (+1 stat / +5 HP per floor; trophies bypass).
        # Only on a floor reached for the first time: one step down and back
        # up used to give a second lesson and a second helping of max HP.
        if (hasattr(self.player, 'reset_floor_cook_caps')
                and self.player.deepest_floor_reached > _was_deepest):
            self.player.reset_floor_cook_caps()
        # Engine wave 5 — flat-armor per-floor charges (dodge_first_arrow,
        # gita_focus, maid_does_not_fall, story_thread).
        try:
            from armor_procs import reset_per_floor_charges as _armor_reset
            _armor_reset(self.player)
        except ImportError:
            pass
        # Per-floor markers for armor procs that don't use the charge dict.
        self.player._et_tu_target = None     # Caesar lorica marks fresh per floor
        self.player._riastrad_hits = 0       # Cu Chulainn bracers reset
        self.player._monkey_king_counter = 0  # Wukong cloak dodge timer
        self.player._seven_league_used_this_floor = False  # 7-League boots dash
        self.player._gold_offering_used_this_floor = False  # Gilgamesh bribe
        self.player._eluned_auto_invis_used = False  # Ring of Eluned
        self.player._hypatia_protected_used = False  # Ring of Hypatia
        self.player._fallen_cover_used = False       # the Shield of Ilion
        # Bug-bash fix af6d: amazon_charge must reset between floors so the
        # player doesn't carry a free +50% melee from one floor to the next.
        self.player._amazon_charge_armed = False
        self.player._straight_line_steps = 0
        # Torque of Lugh / Hamsa Hand rotating-subject mechanic was retired
        # 2026-09-24 — the "+3s per floor on the rotating subject" only fired
        # for math (the sole timed subject), so 5/6 floors did nothing.
        # Those two accessories now grant flat save_bonus + attack_chain_cap_bonus.
        # `_rotating_chain_subject` remains None for save-compat.
        self.player._rotating_chain_subject = None
        # Achilles' helm (ringing_intimidation) is rolled when a monster first
        # sees the wearer (_refresh_fov): on arrival nothing is within reach.
        # Effects that last whole floors (a porter, a bright lantern) count
        # down on each new depth, never on a revisit or the Cow Level.
        if _new_depth:
            for _msg, _kind in self.player.tick_floor_effects():
                self.add_message(_msg, _kind)
        # Haramaki of Yoshitsune (descent_haste): on descent, gain hasted for N turns.
        if enter_from_top and _new_depth:      # a descent into new depth
            try:
                from armor_procs import proc_value as _pv_desc
                _dh = int(_pv_desc(self.player, 'descent_haste') or 0)
                if _dh > 0:
                    self.player.add_effect('hasted', _dh)
                    self.add_message(
                        "Tactical descent — Yoshitsune's haramaki blurs your steps!",
                        'success')
            except ImportError:
                pass

        # Trainer's Cap (bond_check): on floor entry, the first pet that can
        # still level gains one.
        # "I choose you" — the bond strengthens with each floor cleared.
        try:
            from armor_procs import player_has_armor_proc as _pap_bc
            # A new floor only: five trips up and down one stair gave five levels.
            if (_pap_bc(self.player, 'bond_check') and getattr(self, 'pets', None)
                    and self.player.deepest_floor_reached > _was_deepest):
                # The first pet that can still grow: Dad, Fenrir, the unicorn
                # and a sketched pet never level, and the cap went to the first
                # pet in the list whatever it was ("grows stronger!", nothing).
                from pet_system import Pet as _BasePet
                _first_pet = next((p for p in self.pets
                                   if getattr(p, 'alive', False)
                                   and getattr(type(p), 'gain_xp', None) is _BasePet.gain_xp
                                   and int(getattr(p, 'level', 100) or 100) < 100), None)
                if _first_pet is not None and hasattr(_first_pet, 'gain_xp'):
                    # Grant a level by feeding enough xp for one level-up.
                    _xpn = _first_pet._xp_to_next() if hasattr(_first_pet, '_xp_to_next') else 100
                    for _msg in _first_pet.gain_xp(_xpn):
                        self.add_message(_msg, 'info')
                    self.add_message(
                        f"Trainer's Cap pulses — {_first_pet.name} grows stronger!",
                        'success')
        except (ImportError, AttributeError):
            pass
        # Per-floor mechanic markers used by named passives (greater Aegis
        # gorgoneion, identify-free, etc.). Cheap to reset every time.
        self.player._gorgoneion_used_this_floor = False
        # Counter for free_move_every_10 (anklet_of_atalanta).
        if not hasattr(self.player, '_chain_move_counter'):
            self.player._chain_move_counter = 0
        # Reassembly buffer used by tyet_of_isis T5.
        self.player._reassembly_regen_remaining = 0
        # Three apples (anklet_of_atalanta) per-floor charge — see consume_passive_charge.
        # Dragon-blood bath (dragon_mail_of_sigurd) is once per floor toggle.
        self.player._dragon_blood_active = False
        # Mark of doom (death_omen_mark): updated lazily by EncountersMixin/turn tick.
        if not hasattr(self.player, '_death_omen_target'):
            self.player._death_omen_target = None
        # Anti-being charged spell (heart_of_ahriman): True if next destructive
        # spell deals 2x damage; consumed on spell cast.
        if not hasattr(self.player, '_anti_being_charged'):
            self.player._anti_being_charged = False
        # No-move tracker for unseen_when_still (Helm of Hades T5).
        self.player._chain_no_move_counter = 0
        # Pacify-on-sight (Ring of Solomon) is marked on each demon itself
        # (_refresh_fov): a set wiped here gave every demon a fresh roll each
        # time the hero came back down the stair.
        # Fear-aura "saved already" tracking (Aegis of Athena, etc.).
        self.player._chain_seen_fear = set()

        # Chain-equip passive: wisdom_at_a_price (Cloak of Odin T4+). On floor
        # entry, exchange 1 max HP for +1 WIS, 1/floor. Auto-fires only when
        # the player has at least 20 max HP to spare (to avoid lethal early-game).
        try:
            from chain_passives import (
                player_has_passive, consume_passive_charge,
            )
            if (player_has_passive(self.player, 'wisdom_at_a_price')
                    and self.player.max_hp >= 20
                    and self.player.deepest_floor_reached > _was_deepest     # a new floor only
                    and consume_passive_charge(self.player, 'wisdom_at_a_price')):
                self.player.max_hp -= 1
                self.player.hp = min(self.player.hp, self.player.max_hp)
                self.player.WIS += 1
                self.add_message(
                    "Odin's price: 1 max HP for 1 WIS. Knowledge is bought.",
                    'success')
        except ImportError:
            pass

        # Chain-equip passive: huginn_muninn (Cloak of Odin T3+). Auto-fire on
        # floor entry: reveal all monsters within 10 tiles for 5 turns. The
        # `_huginn_muninn_remaining` counter ticks down each turn.
        # The arrival effects below (the ravens, Atalanta's choice, the Heart
        # of Ahriman) fire on a floor reached for the first time only: the
        # charge they spend is reset above and only given back afterwards, so
        # every stair crossing fired them again (an endless freeze to flee by).
        try:
            from chain_passives import (
                player_has_passive, consume_passive_charge,
            )
            if player_has_passive(self.player, 'huginn_muninn') and _new_depth:
                if consume_passive_charge(self.player, 'huginn_muninn'):
                    self.player._huginn_muninn_remaining = 5
                    self.add_message(
                        "Huginn and Muninn take flight from your shoulders to scout!",
                        'success')
                else:
                    self.player._huginn_muninn_remaining = 0
            else:
                self.player._huginn_muninn_remaining = 0
        except ImportError:
            self.player._huginn_muninn_remaining = 0

        # Chain-equip passive: raven_scout / raven_scout_extended (Morrigan).
        # Reveal entire dungeon layout (corridors) on floor entry; extended
        # version also reveals monsters in dark rooms.
        try:
            if player_has_passive(self.player, 'raven_scout') or \
                    player_has_passive(self.player, 'raven_scout_extended'):
                # Mark a chunk of tiles around the player as explored.
                for _dy in range(-12, 13):
                    for _dx in range(-12, 13):
                        if _dx * _dx + _dy * _dy > 144:
                            continue
                        _tx = self.player.x + _dx
                        _ty = self.player.y + _dy
                        if 0 <= _tx < self.dungeon.width and 0 <= _ty < self.dungeon.height:
                            self.dungeon.explored.add((_tx, _ty))
                # The extended flight (tier 4 and up) maps the whole floor;
                # it used to do exactly what tier 3 does.
                if player_has_passive(self.player, 'raven_scout_extended'):
                    for _ty in range(self.dungeon.height):
                        for _tx in range(self.dungeon.width):
                            self.dungeon.explored.add((_tx, _ty))
                self.add_message(
                    "The Morrigan's ravens trace the dungeon's bones for you.",
                    'success')
        except (ImportError, NameError):
            pass

        # Chain-equip passive: atalantas_choice (Anklet T5). On floor entry
        # below 30% HP, freeze all visible monsters for 10 turns. 1/floor.
        try:
            from chain_passives import (
                player_has_passive, consume_passive_charge,
            )
            if (player_has_passive(self.player, 'atalantas_choice')
                    and _new_depth
                    and self.player.hp <= self.player.max_hp * 0.30
                    and consume_passive_charge(self.player, 'atalantas_choice')):
                # What the hero sees from the arrival stair (self.visible
                # still holds the floor just left at this point).
                _arrival_fov = calculate_fov(self.dungeon, self.player.x, self.player.y,
                                             self.player.get_sight_radius())
                _held = 0
                for m in self.monsters:
                    if m.alive and (m.x, m.y) in _arrival_fov:
                        _held += 1 if m.add_effect('paralyzed', 10) else 0
                # Said only when something was held: with no one in sight
                # (or only what cannot be held) it told of a pause that froze
                # nothing.
                if _held:
                    self.add_message(
                        "Atalanta's choice! Time itself pauses for you to breathe.",
                        'success')
        except ImportError:
            pass

        # Chain-equip passive: anti_being (Heart of Ahriman T5).
        # On floor entry, queue the next destructive spell for 2x damage.
        try:
            from chain_passives import (
                player_has_passive, consume_passive_charge,
            )
            if player_has_passive(self.player, 'anti_being') and _new_depth and \
                    consume_passive_charge(self.player, 'anti_being'):
                self.player._anti_being_charged = True
                self.add_message(
                    "Heart of Ahriman trembles -- your next destructive spell will rend the unmaking.",
                    'success')
        except ImportError:
            pass

        # Chain-equip passive: life_save_resets_per_floor (Tyet of Isis T2+).
        # Refresh the life_save status effect each floor entry.
        try:
            if (player_has_passive(self.player, 'life_save_resets_per_floor')
                    and _new_depth):         # a new floor, not any stair
                self.player.add_effect('life_save', -1)
        except (ImportError, NameError):
            pass

        # Chain-equip passive: paths_of_the_dead (Helm of Aragorn T5).
        # On floor entry below 50% HP, summon a spectral ally for 30 turns. Once per run.
        try:
            from chain_passives import (
                player_has_passive, consume_run_passive,
            )
            # Arm it; it is spent in _refresh_fov when a monster is in
            # sight. It used to spend the one charge of the run on arrival,
            # whether or not anything was there to charm (11 times in 12).
            self.player._paths_armed = bool(
                player_has_passive(self.player, 'paths_of_the_dead')
                and self.player.hp <= self.player.max_hp * 0.5)
        except (ImportError, NameError):
            pass

        # Chain-equip passive: death_omen_mark (Cloak of the Morrigan T5).
        # Mark the highest-level monster on this floor for +25% damage.
        try:
            if player_has_passive(self.player, 'death_omen_mark') and self.monsters:
                _best = max(
                    (m for m in self.monsters if m.alive
                     and not getattr(m, 'is_allied', False)
                     and not getattr(m, '_npc_encounter_tag', None)
                     and not getattr(m, '_flavor_encounter_tag', None)
                     and getattr(m, 'attacks', None)),
                    key=lambda m: getattr(m, 'min_level', 0),
                    default=None,
                )
                self.player._death_omen_target = _best
                if _best:
                    self.add_message(
                        f"The Morrigan marks the {_best.name} for death.",
                        'warning')
        except (ImportError, NameError):
            pass

        # Abaddon empowered by negative karma: boost HP once, the first time
        # the hero stands on L100 after the verdict. It used to need floor 100
        # to be generated after the judgment, so going down first and kneeling
        # on the way back up dodged it.
        if new_level == 100 and getattr(self, '_abaddon_empowered', False):
            _applied = getattr(self, '_abaddon_empowered_applied', None)
            if _applied is None:          # a save from before this was recorded
                _applied = bool(saved)
            if not _applied:
                for m in self.monsters:
                    if m.kind == 'abaddon_destroyer' and m.alive:
                        bonus = int(m.max_hp * 0.5)
                        m.max_hp += bonus
                        m.hp += bonus
                        self.add_message(
                            "Your sins have given the Destroyer terrible strength!", 'danger')
                        break
            self._abaddon_empowered_applied = True
        # Holy fire that ran out while the hero was off floor 100 never gave
        # the Destroyer his guard back: he stayed stripped for good.
        if new_level == 100 and int(getattr(self, 'abaddon_resist_removed_turns', 0) or 0) <= 0:
            for m in self.monsters:
                if m.kind == 'abaddon_destroyer' and m.alive:
                    self._restore_abaddon_guard(m)

        # Track levels without Philosopher's Shard (Diogenes quirk)
        has_shard = any(getattr(i, 'id', '') == 'philosophers_shard'
                        for i in self.player.inventory)
        # (compared with the depth BEFORE this move: deepest_floor_reached was
        # raised above, so "deeper than the deepest" was never true and the
        # Lantern could not be earned)
        if (not has_shard and self.player.quirk_progress.get('shard_dropped')
                and _new_depth):
            self.player.quirk_progress['levels_without_shard'] = (
                self.player.quirk_progress.get('levels_without_shard', 0) + 1
            )
        elif has_shard:
            # Reset if they picked it back up
            self.player.quirk_progress['shard_dropped'] = False
            self.player.quirk_progress['levels_without_shard'] = 0

        # The Seeker's depth ladder: the deepest floor this hero has reached.
        self._seeker_event('floor_reached',
                           floor=int(getattr(self.player, 'deepest_floor_reached', new_level) or new_level))
        # Notify quirk system of stair use and floor entry
        _qs_stair = getattr(self, 'quirk_system', None)
        if _qs_stair:
            _qs_stair.on_stair_use(new_level, _from_level)
            _qs_stair.on_floor_entered(new_level)
            # Orpheus: slow all monsters on a NEW floor (Brandon, 2026-11-06:
            # one stair up and down re-slowed the floor every time, like the
            # arrival effects gated on _new_depth above).
            if _new_depth and getattr(self.player, 'quirk_progress', {}).get('orpheus_active'):
                for m in self.monsters:
                    if m.alive:
                        m.hold('slowed', 5)      # (what its nature refuses: Monster.hold)

        # Grant HP/SP/MP rest-heal on FIRST visit only. Revisits (e.g.
        # stair-stomping between two floors to grind SP) get nothing —
        # the `saved` variable above is truthy iff this floor was
        # already visited in this run (level_mgr returned cached state).
        self.player.on_level_change(
            ascending=not enter_from_top,
            first_visit=not saved,
        )
        # A night's sleep on a new floor down gives back half the life the
        # dead drained (src/life_drain.py, AI-1).
        if enter_from_top and not saved:
            import life_drain
            _back = life_drain.stairs_rest(self.player)
            if _back:
                self.add_message(life_drain.rules().get('stairs_line', '').format(n=_back), 'success')

        # Place player at the stairs they came through
        _snd.play('level_change')
        # No longer crouched in the last floor's pit.
        self.player.status_effects.pop('in_pit', None)
        # (the hero was set on the stair above, before the arrival passives;
        # the arrival itself was said there too)

        # Pelops Sword: cursed_lineage descent event. 5% chance per
        # DESCENT (enter_from_top=True only — ascending doesn't trigger
        # the Mycenaean curse) to spawn a hostile House of Atreus NPC
        # near the player. Hooked HERE — AFTER player position is set —
        # so the spawn radius search reads correct coordinates. Bug
        # fix 2026-05-30 (audit found previous placement read OLD
        # floor's player position).
        if (enter_from_top and self.player.weapon
                and getattr(self.player.weapon, 'cursed_lineage', False)):
            import random as _ca_rng
            if _ca_rng.random() < 0.05:
                self._spawn_house_of_atreus(new_level)

        # Chandrahasa (engine wave 4): karma_disappear_proc. If the player's
        # karma is negative AND they carry a chandrahasa-class weapon,
        # roll the disappearance chance. The blade returns to Shiva.
        # Searches weapon, ranged_weapon, AND inventory.
        import random as _kd_rng
        _karma = int(getattr(self, 'karma', 0))
        if _karma < 0:
            _slots = []
            if self.player.weapon:
                _slots.append(('weapon', self.player.weapon))
            if getattr(self.player, 'ranged_weapon', None):
                _slots.append(('ranged_weapon', self.player.ranged_weapon))
            for _idx, _inv_item in enumerate(self.player.inventory):
                _slots.append(('inventory', _inv_item, _idx))
            for _entry in list(_slots):
                _slot_kind = _entry[0]
                _item = _entry[1]
                _proc = float(getattr(_item, 'karma_disappear_proc', 0.0) or 0.0)
                if _proc > 0 and _kd_rng.random() < _proc:
                    # Remove this item.
                    if _slot_kind == 'weapon':
                        self.player.weapon = None
                        self.player.shed_weapon_grants(_item)
                    elif _slot_kind == 'ranged_weapon':
                        self.player.ranged_weapon = None
                        self.player.shed_weapon_grants(_item)
                    else:
                        try:
                            self.player.inventory.remove(_item)
                        except ValueError:
                            pass
                    self.add_message(
                        f"The {getattr(_item, 'name', 'blade')} laughs and vanishes — it returns to Shiva.",
                        'warning')
                    self._chron(
                        'loss', "Chandrahasa is gone. The Laughing Moon will not stay with the wicked.")
                    break  # one disappearance per floor change is enough

        # Place deep-lore items on their designated levels (once per run)
        self._maybe_place_lore_items(dungeon, new_level)

        # Whoever answered a horn stays with the floor he was called to
        # (game_horns.py), and goes home now.
        self._horn_allies_left_behind(new_level)

        # Reposition pets near player on floor change (spread to adjacent tiles;
        # never onto an escort, who is already set beside him: PET-05)
        _pet_placed = {(e.x, e.y) for e in self._escorts_here()}
        for pet in self.pets:
            if not pet.alive:
                continue
            placed = False
            for dx in range(0, 3):
                for dy in range(0, 3):
                    for sx, sy in [(dx, dy), (-dx, dy), (dx, -dy), (-dx, -dy)]:
                        nx, ny = self.player.x + sx, self.player.y + sy
                        if (nx, ny) in _pet_placed:
                            continue
                        if (nx, ny) == (self.player.x, self.player.y):
                            continue
                        if dungeon.is_walkable(nx, ny) and \
                           not monster_at_tile(self.monsters, nx, ny) is not None:
                            pet.x, pet.y = nx, ny
                            _pet_placed.add((nx, ny))
                            placed = True
                            break
                    if placed:
                        break
                if placed:
                    break
            if not placed:
                pet.x, pet.y = self.player.x, self.player.y

        # Death always enters from the stairs below when pursuing
        if self.death_pursues and self.death_monster is not None:
            self._maybe_escalate_death()
            self._place_death_on_level(dungeon)
            self.add_message(
                "You hear the scrape of a scythe on the stair below you. He is coming up.",
                'danger')

        # Special room extra spawns (first visit only)
        if not saved:
            for (rcx, rcy), rtype in dungeon.special_rooms.items():
                if rtype == 'beehive':
                    # G3: "Listen for the owners." Its keepers nest here, deep
                    # asleep like a zoo's: hive insects of this floor's pool.
                    import decor as _decor
                    from dungeon import spawn_themed
                    _bk = _decor.room_dressing().get('beehive_keepers') or {}
                    for room in dungeon.rooms:
                        if room.center == (rcx, rcy):
                            _keepers = spawn_themed(room, new_level, dungeon,
                                                    words=_bk.get('words', []),
                                                    families=['vermin'],
                                                    count=tuple(_bk.get('count', [2, 4])),
                                                    existing=monsters)
                            for _bm in _keepers:
                                _bm.status_effects['sleeping'] = DEEP_SLEEP
                            monsters.extend(_keepers)
                            break
                if rtype == 'zoo':
                    for room in dungeon.rooms:
                        if room.center == (rcx, rcy):
                            # [room, room]: spawn_monsters skips rooms[0], so a one-room list
                            # spawned nothing and the zoo was free gold.
                            zoo_extra = spawn_monsters([room, room], new_level, dungeon, min_count=4, max_count=8,
                                                       existing=monsters)
                            for zm in zoo_extra:
                                zm.status_effects['sleeping'] = DEEP_SLEEP
                                zm._keeper_of = (rcx, rcy)       # the hoard's keepers (sleepers.py)
                            if not isinstance(getattr(dungeon, '_keepers_laid', None), dict):
                                dungeon._keepers_laid = {}
                            dungeon._keepers_laid[(rcx, rcy)] = len(zoo_extra)
                            monsters.extend(zoo_extra)
                            break
                elif rtype == 'graveyard':
                    for room in dungeon.rooms:
                        if room.center == (rcx, rcy):
                            grave_extra = spawn_monsters([room, room], new_level, dungeon, min_count=2, max_count=4,
                                                       existing=monsters)
                            for gm in grave_extra:
                                gm.status_effects['sleeping'] = DEEP_SLEEP
                            monsters.extend(grave_extra)
                            break
                elif rtype == 'barracks':
                    for room in dungeon.rooms:
                        if room.center == (rcx, rcy):
                            bar_extra = spawn_monsters([room, room], new_level, dungeon, min_count=3, max_count=5,
                                                       existing=monsters)
                            for bm in bar_extra:
                                bm.status_effects['sleeping'] = DEEP_SLEEP
                            monsters.extend(bar_extra)
                            break

        if _held_charges is not None:
            self._restore_once_a_floor_state(_held_charges)
        self._settle_monsters()
        if not saved:
            # The run's trader comes last of all, after the lore pieces, the
            # zoo and barracks keepers and the settling, so his stall keeps
            # clear of every creature and thing on the floor (a sown warrior
            # and the Scroll of the Lake of Fire were set down on Old Mags'
            # blanket after he had chosen his spot).
            self._maybe_spawn_trader(new_level)
        self._refresh_fov()
        # An escort whose last stair this was says goodbye on the new floor.
        self._escorts_finish(_esc_arrived)

        # The first floor of each domain says where the hero has come
        # (data/domains.json; src/decor.py).
        self._announce_domain(new_level)
        # A war-band on the floor is heard, or named (src/war_bands.py), and
        # the floor's atmosphere (its den's snoring, a vault's coins).
        self._announce_band()
        self._say_atmosphere()
        # Ariadne's Thread shows the way through the Labyrinth: the walk from
        # the stair to Asterion's hall is laid out on the map.
        if new_level == 20 and not getattr(self.dungeon, '_thread_shown', False):
            _has_thread = any(getattr(i, 'id', '') == 'ariadnes_thread'
                              for i in self.player.inventory) or getattr(
                getattr(self.player, 'belt_slot', None), 'id', '') == 'ariadnes_thread'
            if _has_thread:
                from boss_levels import labyrinth_thread_route
                _route = labyrinth_thread_route(self.dungeon)
                if _route:
                    self.dungeon.explored.update(_route)
                    self.dungeon._thread_shown = True
                    # The thread itself, drawn red along the way (slice 6).
                    self.dungeon.thread_route = list(_route)
                    self.add_message(
                        "You tie the Thread to the foot of the stair. It runs out "
                        "ahead of you into the dark, as if it knew the way.", 'success')
                    self._chron(
                        'discovery',
                        "Tied Ariadne's Thread at the Labyrinth door. Follow where it runs.")
        # Omens (a named foe is somewhere on this floor): shown once.
        _omens = getattr(self.dungeon, 'omen_messages', None)
        if _omens:
            for _omen in _omens:
                self.add_message(_omen, 'warning')
            self.dungeon.omen_messages = []
        # A hostile scene (the dead come for the Book of Thoth) does not wait
        # to be bumped into: it finds the hero on arrival.
        self._hostile_encounter_arrives()
        # Monster family knowledge: Forewarned lines for the families here,
        # and (first visit) the lesser creatures that arrive calm.
        self._family_arrival(first_visit=not saved)

    def _give_starting_kit(self):
        """Give the player their starting kit, adjusted for their secret build."""
        from items import load_items, Item
        b = self.secret_build or {}

        # -- Always: Philosopher's Shard ------------------------------------
        # Mark a build-kit starting item as fully-known: id_level=5. Post
        # identify-v3 (2026-08-06, commit 2778305) the intermediate levels
        # 1-4 are dead for new saves -- id_level is binary (0 unknown / 5
        # identified). Build-kit items belong to the player from turn one,
        # so both kind knowledge and this copy's BUC start known.
        def _mark_starting_item_known(it):
            """Build-kit items arrive FULLY identified — the kid owns them,
            so type knowledge + this copy's BUC are both known from turn
            one (one-question identify model: 5 is the only 'known' state)."""
            it.id_level = 5
            it.buc_known = True
            _iid = getattr(it, 'id', None)
            if _iid:
                self.player.known_item_ids.add(_iid)
        shard = Item({
            'id': 'philosophers_shard',
            'name': "Philosopher's Shard",
            'symbol': '*',
            'color': [220, 200, 120],
            'weight': 0.1,
            'item_class': 'shard',
            'min_level': 1,
            'lore': "This tiny fragment of the Philosopher's Stone is warm to the touch and faintly luminous. It answers to the understanding of philosophy, so that whoever bears it may perceive the true nature of unknown items by close examination. The ancient books warn that those who abandon it walk blind through the dungeon, though some say that such blindness teaches a wisdom of its own.",
        })
        _mark_starting_item_known(shard)
        # Plato refuses the Shard (his passive, `plato_no_shard`): he is not handed one.
        if not b.get('_no_shard'):
            self.player.inventory.append(shard)
            self.player.known_item_ids.add('philosophers_shard')

        # -- Weapon: in his hand from the first turn ------------------------
        # (UI-1, Brandon 2026-11-16: the plain hero's first fight was
        # barehanded unless he knew to wield.) A bow or other ammo weapon
        # goes to the ranged slot, where the game fires it from; a melee
        # weapon to the hand. A second melee weapon (Musashi's shortsword)
        # finds the hand full: it goes to the pack, At Your Back, so S draws
        # it. A starting weapon is his own kit, so no quiz either way.
        def _wield_starting_weapon(w):
            p = self.player
            ranged = getattr(w, 'requires_ammo', None) is not None
            if ranged and getattr(p, 'ranged_weapon', None) is None:
                p._apply_equip(w)
            elif not ranged and p.weapon is None:
                p._apply_equip(w)
            else:
                p.inventory.append(w)
                if not ranged and p.readied_weapon is None:
                    p.readied_weapon = w

        # _start_weapon is either a unique's str id ("excalibur") or a
        # (template_id, material_id) tuple for template-instantiated commons.
        no_dagger     = b.get('_no_dagger', False)
        start_weapon  = b.get('_start_weapon', None)
        try:
            from items import instantiate_weapon
            weapons = load_items('weapon')
            if start_weapon:
                if isinstance(start_weapon, tuple):
                    w = instantiate_weapon(start_weapon[0], start_weapon[1])
                else:
                    w = next((x for x in weapons if x.id == start_weapon), None)
                if w:
                    _mark_starting_item_known(w)
                    self.player.known_item_ids.add(w.id)
                    if b.get('_lock_weapon'):
                        # part of the hero: wielded from the start, never removed
                        w.bound_to_wielder = True
                        self.player._apply_equip(w)
                    else:
                        _wield_starting_weapon(w)
            elif not no_dagger:
                # The plain hero's iron shortsword, in his hand.
                sword = instantiate_weapon('shortsword', 'iron')
                if sword:
                    _mark_starting_item_known(sword)
                    self.player.known_item_ids.add(sword.id)
                    _wield_starting_weapon(sword)
        except Exception:
            from game_log import log_error
            log_error('main._give_starting_kit: recovered from an error (weapon)')

        # -- Ammo (rangers) ------------------------------------------------
        start_ammo = b.get('_start_ammo', None)
        if start_ammo:
            try:
                ammo_items = load_items('ammo')
                ammo = next((a for a in ammo_items if a.id == start_ammo), None)
                if ammo:
                    ammo.count = 20
                    self.player.known_item_ids.add(ammo.id)
                    self.player.inventory.append(ammo)
            except Exception:
                pass

        # -- Secondary melee weapon (rangers with bows, Musashi's two) -------
        # A ranger's bow is in its slot, so his shortsword is in his hand;
        # Musashi's hand already holds the longsword, so his shortsword is
        # At Your Back (_wield_starting_weapon above).
        start_melee = b.get('_start_melee', None)
        if start_melee:
            try:
                from items import instantiate_weapon
                if isinstance(start_melee, tuple):
                    melee_w = instantiate_weapon(start_melee[0], start_melee[1])
                else:
                    melee_w = next((x for x in weapons if x.id == start_melee), None)
                if melee_w:
                    _mark_starting_item_known(melee_w)
                    self.player.known_item_ids.add(melee_w.id)
                    if b.get('_lock_melee'):
                        # Auto-equip and lock (can't be removed)
                        melee_w.cursed = True
                        melee_w.bound_to_wielder = True     # a scroll of remove curse does not unbolt it
                        self.player.weapon = melee_w
                    else:
                        _wield_starting_weapon(melee_w)
            except Exception:
                from game_log import log_error
                log_error('main._give_starting_kit: recovered from an error (melee)')

        # -- Wand (mages/wizards) ------------------------------------------
        start_wand = b.get('_start_wand', None)
        if start_wand:
            try:
                wands = load_items('wand')
                wand = next((w for w in wands if w.id == start_wand), None)
                if wand:
                    _mark_starting_item_known(wand)
                    self.player.known_item_ids.add(wand.id)
                    self.player.inventory.append(wand)
            except Exception:
                pass

        # -- Spellbook (mages/wizards) -------------------------------------
        start_book = b.get('_start_book', None)
        if start_book:
            try:
                books = load_items('spellbook')
                book = next((bk for bk in books if bk.id == start_book), None)
                if book:
                    _mark_starting_item_known(book)
                    self.player.known_item_ids.add(book.id)
                    self.player.inventory.append(book)
            except Exception:
                pass

        # -- Shield: on the arm from the first turn -------------------------
        # str id = unique shield, tuple = (template_id, material_id). Only a
        # figure who fought with a shield in his lore has one (Brandon,
        # 2026-11-16: "Geralt no, Leonidas yes"), and it is on his arm, as
        # his weapon is in his hand (his own kit: no quiz). Only a hand
        # already full with a two-hander leaves it in the pack.
        start_shield = b.get('_start_shield', None)
        if start_shield:
            try:
                from items import instantiate_shield
                if isinstance(start_shield, tuple):
                    sh = instantiate_shield(start_shield[0], start_shield[1])
                else:
                    shields = load_items('shield')
                    sh = next((s for s in shields if s.id == start_shield), None)
                if sh:
                    _mark_starting_item_known(sh)
                    self.player.known_item_ids.add(sh.id)
                    if self.player.shield is None and self.player.can_equip_shield():
                        self.player._apply_equip(sh)
                    if self.player.shield is not sh:
                        self.player.inventory.append(sh)
            except Exception:
                from game_log import log_error
                log_error('main._give_starting_kit: recovered from an error (shield)')

        # -- Accessory (rings/amulets) ------------------------------------
        start_acc = b.get('_start_accessory', None)
        if start_acc:
            try:
                accs = load_items('accessory')
                acc = next((a for a in accs if a.id == start_acc), None)
                if acc:
                    _mark_starting_item_known(acc)
                    self.player.known_item_ids.add(acc.id)
                    self.player.inventory.append(acc)
            except Exception:
                pass

        # -- Extra accessories (inventory-only items like Charmander Stuffie) --
        extra_acc_ids = b.get('_start_extra_acc', [])
        if extra_acc_ids:
            try:
                all_accs = load_items('accessory')
                for eid in extra_acc_ids:
                    ea = next((a for a in all_accs if a.id == eid), None)
                    if ea:
                        _mark_starting_item_known(ea)
                        self.player.known_item_ids.add(ea.id)
                        self.player.inventory.append(ea)
            except Exception:
                pass

        # -- Armor (headgear, etc.) -----------------------------------------
        # str id = unique armor, tuple = (template_id, material_id)
        start_armor = b.get('_start_armor', None)
        if start_armor:
            try:
                from items import instantiate_armor
                if isinstance(start_armor, tuple):
                    # (template, material[, enchantment]): an enchanted
                    # piece starts at level 1 (enchantments.py).
                    if len(start_armor) > 2:
                        arm = instantiate_armor(start_armor[0], start_armor[1],
                                                level=1, ench_id=start_armor[2])
                    else:
                        arm = instantiate_armor(start_armor[0], start_armor[1])
                else:
                    armors = load_items('armor')
                    arm = next((a for a in armors if a.id == start_armor), None)
                if arm:
                    _mark_starting_item_known(arm)
                    self.player.known_item_ids.add(arm.id)
                    if b.get('_equip_armor'):
                        from items import ARMOR_SLOTS
                        idx = ARMOR_SLOTS.index(arm.slot) if arm.slot in ARMOR_SLOTS else 0
                        self.player.armor_slots[idx] = arm
                    else:
                        self.player.inventory.append(arm)
            except Exception:
                pass

        # -- Soul Spheres (loaded from artifact.json) -----------------------
        # '_start_soul_spheres': that many plain Soul Spheres (Ash Ketchum's
        # four hatch newborns); '_start_spheres': a list of sphere ids (the
        # QA hero carries one of each of the six).
        sphere_ids = ['soul_sphere'] * int(b.get('_start_soul_spheres', 0) or 0)
        sphere_ids += list(b.get('_start_spheres', ()) or ())
        if sphere_ids:
            from items import make_item_by_id
            for sid in sphere_ids:
                sphere = make_item_by_id('artifact', sid)
                if sphere is None:
                    continue
                _mark_starting_item_known(sphere)
                self.player.known_item_ids.add(sid)
                self.player.inventory.append(sphere)

        # -- Unusual Soul Sphere (family builds only, loaded from JSON) -----
        if b.get('_start_unusual_sphere'):
            from items import make_item_by_id
            usphere = make_item_by_id('artifact', 'unusual_soul_sphere')
            if usphere is not None:
                _mark_starting_item_known(usphere)
                self.player.known_item_ids.add('unusual_soul_sphere')
                self.player.inventory.append(usphere)

        # -- Monster family head start (MONSTER_FAMILIES_DESIGN decision 5):
        # tier 1 or 2 only (Recognise, Forewarned), never a technique, and
        # nothing on screen says so: the surprise is the feature.
        if b.get('_start_family_lore'):
            import family_lore
            family_lore.grant_head_start(self.player, b['_start_family_lore'])

        # -- Pre-learned spells (Witcher Signs, Elder Blood) ----------------
        start_spells = b.get('_start_spells', [])
        for spell_id in start_spells:
            spell = LEARNABLE_SPELLS.get(spell_id)
            if spell:
                self.player.known_spells[spell_id] = spell['mp_cost']

        # -- Starting food (Robyn's caviar and tater tots) --------------------
        for fid in b.get('_start_food', []) or ():
            try:
                from items import make_item_by_id
                f = make_item_by_id('food', fid)
                if f is not None:
                    f.count = 1
                    _mark_starting_item_known(f)
                    self.player.known_item_ids.add(f.id)
                    self.player.add_to_inventory(f)
            except Exception:
                pass

        # -- Extra starting potions ------------------------------------------
        start_potions = b.get('_start_potions', [])
        if start_potions:
            try:
                all_pots = load_items('potion')
                for pid in start_potions:
                    pot = next((p for p in all_pots if p.id == pid), None)
                    if pot:
                        import copy as _copy_pot     # (a bare `import copy` here made `copy`
                        p = _copy_pot.copy(pot)      # local to the whole function: see below)
                        _mark_starting_item_known(p)
                        self.player.known_item_ids.add(p.id)
                        self.player.add_to_inventory(p)
            except Exception:
                pass

        # -- Always: Master Lockpick (permanent, no charges) -------------
        # The lockpick is a fixed inventory item that never gets used up.
        # Eco-quiz success is the gating mechanic, not consumable charges.
        try:
            picks = load_items('lockpick')
            if picks:
                # Explicitly pick the master_lockpick entry (comment above says
                # "Master Lockpick"). Fall back to picks[0] only if the id
                # is missing from data.
                master_src = next(
                    (p for p in picks if getattr(p, 'id', '') == 'master_lockpick'),
                    picks[0])
                import copy as _copy_pick      # (`copy` was never imported here: the
                master = _copy_pick.copy(master_src)   # NameError was swallowed, no lockpick)
                _mark_starting_item_known(master)
                self.player.add_to_inventory(master)
        except Exception:
            from game_log import log_error
            log_error('main._give_starting_kit: recovered from an error')

        # -- Always: bread ration ------------------------------------------
        try:
            foods = load_items('food')
            ration = next((f for f in foods if f.id == 'bread_ration'), None)
            if ration:
                # Through the pack's own rules, so it stacks with a hero's
                # own rations (bug bash 4 MK-11).
                if not self.player.add_to_inventory(ration):
                    self.player.inventory.append(ration)
        except Exception:
            from game_log import log_error
            log_error('main._give_starting_kit: recovered from an error')

        # -- Always: healing potion ----------------------------------------
        try:
            potions = load_items('potion')
            heal_pot = next((p for p in potions if p.id == 'potion_of_healing'), None)
            if heal_pot:
                _mark_starting_item_known(heal_pot)
                heal_pot.buc_known = True
                self.player.known_item_ids.add(heal_pot.id)
                # Stacks with a hero's own Potion of Healing (Geralt showed
                # two separate rows, MK-11).
                if not self.player.add_to_inventory(heal_pot):
                    self.player.inventory.append(heal_pot)
        except Exception:
            from game_log import log_error
            log_error('main._give_starting_kit: recovered from an error')
        self.player.sort_pack()
        # The hero's own kit is Known by Hand (known_by_hand.py): he brought
        # it, and knows how it goes on, so his first turn is not a quiz.
        import known_by_hand as _kbh
        for _it in list(self.player.inventory) + self.player.worn_items():
            if _kbh.asks_quiz(_it):
                _kbh.learn(self.player, _it, 1)

        # -- Hero specials, passives, and journal entry --------------------
        # Pull from src/hero_specials.py based on the secret build's name.
        try:
            from hero_specials import (
                get_specials_for_build, get_passives_for_build,
                get_journal_for_build,
            )
            # The build dict is keyed by lowercased name in SECRET_BUILDS, but
            # _give_starting_kit doesn't have direct access to the key. The
            # player's typed name is the source of truth.
            key = (self.player_name or '').lower().strip()
            actives = get_specials_for_build(key)
            passives = get_passives_for_build(key)
            journal = get_journal_for_build(key)
            if key == 'titivillus' and not getattr(self.player, 'qa_tools', False):
                journal = ''          # the QA build's notes are not for a player who shares the name
            self.player.hero_specials = list(actives)
            self.player.hero_passives = set(passives)
            self.player.hero_special_cooldowns = {}
            if journal:
                self._chron('milestone', journal)
        except Exception:
            from game_log import log_error
            log_error('main._give_starting_kit: recovered from an error')

    # ------------------------------------------------------------------
    # What the hero can see of the monsters (rules in src/unseen.py)
    # ------------------------------------------------------------------

    def _sync_unseen(self):
        """Mark every invisible creature the hero cannot see (one hidden in
        the dark too: src/unseen.py), so its name in any message is
        "something unseen". Runs with every field-of-view refresh and before
        each monster's turn (the hero's senses change)."""
        player = getattr(self, 'player', None)
        for m in getattr(self, 'monsters', None) or ():
            if getattr(m, 'invisible', False) or m.__dict__.get('_dark_hidden'):
                m._unseen = unseen.unseen(m, player)
            elif getattr(m, '_unseen', False):
                m._unseen = False

    def _say_springs(self):
        """Print the reveal line of every lurker a blow has just sprung
        (Monster.spring), when the hero can see where it lies. Never for one
        the blow killed: "A Piercer springs from hiding!" came after "The
        Piercer is slain!" (the kill line names it)."""
        for m in getattr(self, 'monsters', None) or ():
            note = m.__dict__.pop('_spring_note', None)
            if note and (m.x, m.y) in (getattr(self, 'visible', None) or ()):
                if getattr(m, 'alive', False):
                    self.add_message(note, 'danger')
                # A Hellmouth (false_stairs.py) shows it was never a stair.
                d = getattr(m, 'disguise', None)
                if isinstance(d, dict) and d.get('tile') == 'stairs_down':
                    self._seeker_event('hellmouth')

    def _spring_lurker(self, m) -> bool:
        """A wand, a spell or a pull reaches `m`: an unaware lurker springs
        and says so now. Returns True when it was lurking."""
        spring = getattr(m, 'spring', None)
        if spring is None or not spring():
            return False
        self._say_springs()
        return True

    def _sees_monster(self, m) -> bool:
        """The hero can see this monster: alive, its tile in sight, and not an
        un-sprung ambusher, a disguised mimic or an invisible creature."""
        return unseen.seen(m, getattr(self, 'visible', None), self.player)

    def _seen_monster_at(self, x: int, y: int):
        """The monster on (x, y) if the hero can see it there, else None."""
        return unseen.seen_monster_at(self.monsters, x, y, self.player)

    def _eye_view(self):
        """The tiles the hero's own eyes see this turn: the field of view and
        a lit hall (_refresh_fov keeps it as ``in_view``), without what his
        senses add to ``visible`` through walls (the Crown of Brahma, tremor
        sense, the Erlking Mantle, Huginn and Muninn, Detect Monsters). Where
        ``visible`` was set by other hands since (a test, a bare Game), it is
        ``visible`` itself."""
        vis = getattr(self, 'visible', None)
        view = self.__dict__.get('in_view')
        if view is None or self.__dict__.get('_in_view_of') is not vis:
            return vis
        return view

    def _can_aim_at(self, m, *, conceal: bool = True) -> bool:
        """The hero can aim at this creature: unseen.aimable on his own view
        (every aim list, wand, spell, prayer, power and special asks here)."""
        return unseen.aimable(m, self._eye_view(), self.player,
                              getattr(self, 'dungeon', None), conceal=conceal)

    # Target lists (melee, ranged, throw, wand, spell, power, observe) never
    # offer a creature the hero cannot see: whatever builds the list, it is
    # filtered here as it is set. Aiming at the tile by hand still works.
    # "Cannot see" is BOTH out of his eyes' view (behind a wall, beyond the
    # light, the hero blinded, a creature only sensed through stone) and
    # concealed on a tile in view (invisible, a lurker, a disguise):
    # Game._can_aim_at. Until 2026-11-27 only the second was filtered, so F's
    # list (built from every creature in the bow's reach) and its Tab cycled
    # to creatures behind walls and showed a blinded hero where they stood
    # (Brandon's play-test). With no field of view yet (``visible`` None: a
    # bare test Game) only concealment filters, as before.
    @property
    def _target_candidates(self) -> list:
        return self.__dict__.setdefault('_target_candidates_list', [])

    @_target_candidates.setter
    def _target_candidates(self, value):
        player = getattr(self, 'player', None)
        vis = getattr(self, 'visible', None)
        import holds as _holds              # inside a creature, it is all he can reach (AI-3)
        self.__dict__['_target_candidates_list'] = [
            m for m in (value or [])
            if not unseen.concealed(m, player)
            and (vis is None or self._can_aim_at(m))
            and not (player is not None and _holds.shields(player, m))]

    def _feel_something_there(self, m) -> bool:
        """Walking into an invisible creature the hero cannot see: he feels
        something there instead of attacking. True when that used the move
        (the first bump); the next bump on that tile is a real attack."""
        if not unseen.unseen(m, self.player):
            return False
        if getattr(m, '_felt_at', None) == (m.x, m.y):
            return False
        m._felt_at = (m.x, m.y)
        self.add_message("You feel something there! Something unseen stands in your way.",
                         'warning')
        return True

    def _refresh_fov(self):
        _sight = self.player.get_sight_radius()
        if _sight > 1:                        # (never through a blindfold or blindness)
            # An escort's lamp is one of the hero's lights: the brightest
            # counts (lights.light_bonus), so it no longer adds to a torch.
            _sight = self.player.get_sight_radius(extra_light=self._escort_sight_bonus())
        self.visible = calculate_fov(
            self.dungeon, self.player.x, self.player.y, _sight
        )
        # The Zombie Stage is lit: its hall is seen to the far wall.
        self._stray_kids_light_the_stage(_sight)
        # The Underway Run is lit by its lanterns (game_race.py).
        self._underway_light(_sight)
        # What his own eyes see, kept before the senses below add tiles
        # through walls: what he may aim at (Game._eye_view, _can_aim_at).
        self.in_view = set(self.visible)
        self._in_view_of = self.visible
        self._sync_unseen()
        # Chain-equip passive: four_faces_360_fov (Crown of Brahma T4).
        # Add all tiles within radius PER*1.5 (ignoring wall occlusion) to FOV.
        try:
            from chain_passives import player_has_passive
            if player_has_passive(self.player, 'four_faces_360_fov'):
                px, py = self.player.x, self.player.y
                r = max(3, int(self.player.PER * 1.5))
                for _dy in range(-r, r + 1):
                    for _dx in range(-r, r + 1):
                        if _dx * _dx + _dy * _dy > r * r:
                            continue
                        _tx, _ty = px + _dx, py + _dy
                        if 0 <= _tx < self.dungeon.width and 0 <= _ty < self.dungeon.height:
                            self.visible.add((_tx, _ty))
                            self.dungeon.explored.add((_tx, _ty))
        except ImportError:
            pass
        # Erlking Mantle (forest_hearing): reveal monster positions within
        # radius even through walls. The mantle "carries sound and sight."
        # The monster tile becomes visible; the wider area stays dark.
        # Blindfold (tremor_sense): same mechanic but for the wearer who
        # has sight 0 — they "feel" enemies through the floor.
        try:
            from armor_procs import proc_value
            _fh_r = int(proc_value(self.player, 'forest_hearing') or 0)
            _ts_r = int(proc_value(self.player, 'tremor_sense') or 0)
            # Huginn and Muninn (Cloak of Odin): the ravens' five turns aloft.
            _hm_r = 10 if int(getattr(self.player, '_huginn_muninn_remaining', 0) or 0) > 0 else 0
            _sense_r = max(_fh_r, _ts_r, _hm_r)
            if _sense_r > 0:
                _px, _py = self.player.x, self.player.y
                for _mm in self.monsters:
                    if not getattr(_mm, 'alive', False):
                        continue
                    if abs(_mm.x - _px) <= _sense_r and abs(_mm.y - _py) <= _sense_r:
                        self.visible.add((_mm.x, _mm.y))
        except ImportError:
            pass
        # Meleager's Boar-Spear (reveal_tag_on_chain_5_kill): the beasts it
        # marked on a top-of-the-chain kill are shown for their turns, as the
        # senses above show what they reach. The marks were set and nothing
        # read them.
        if int(getattr(self.player, '_revealed_tag_turns_left', 0) or 0) > 0:
            _marked = getattr(self.player, '_revealed_tag_ids', None) or ()
            for _mm in self.monsters:
                if getattr(_mm, 'alive', False) and id(_mm) in _marked:
                    self.visible.add((_mm.x, _mm.y))

        # Palladium: reveal stairs through walls
        _has_palladium = any(getattr(i, 'id', '') == 'palladium' for i in self.player.inventory)
        if _has_palladium:
            from dungeon import STAIRS_UP, STAIRS_DOWN
            for _sy in range(self.dungeon.height):
                for _sx in range(self.dungeon.width):
                    if self.dungeon.tiles[_sy][_sx] in (STAIRS_UP, STAIRS_DOWN):
                        self.dungeon.explored.add((_sx, _sy))
        qs = getattr(self, 'quirk_system', None)
        if qs and self.player:
            total = sum(
                1 for row in self.dungeon.tiles
                for tile in row
                if tile != 0  # non-wall tiles
            )
            # Explored floor only: `explored` also holds every wall tile seen,
            # which made "99% explored" fire at about two thirds.
            _tiles = self.dungeon.tiles
            explored = sum(1 for (ex, ey) in self.dungeon.explored
                           if 0 <= ey < len(_tiles) and 0 <= ex < len(_tiles[ey])
                           and _tiles[ey][ex] != 0)
            if total > 0:
                qs.on_floor_explored(explored / total)
                # Half the floor seen: the treasure line, if it has one (D1).
                _xl = self.dungeon.__dict__.get('explore_line')
                if _xl and explored * 2 >= total:
                    self.dungeon.explore_line = ''
                    self.add_message(_xl, 'success')
                if explored >= total and not getattr(self.dungeon, '_seeker_explored', False):
                    self.dungeon._seeker_explored = True
                    self._seeker_event('floor_explored', floor=int(self.dungeon_level))

        # Chain-equip passive: beautiful_ruin (Necklace of Harmonia T5).
        # On every turn, the strongest visible monster is marked aware + seeks player.
        try:
            from chain_passives import player_has_passive
            if player_has_passive(self.player, 'beautiful_ruin') and self.monsters:
                # The strongest the hero SEES (a lurker unseen in its tile is
                # not in sight), stirred against him as an alarm stirs it
                # (senses.rouse: it knows where he is and comes). It only set
                # _aware, which unmasked a mimic without springing it and
                # sent nothing after him.
                from monster import is_bystander as _bys
                _visible_alive = [m for m in self.monsters
                                  if m.alive and self._sees_monster(m) and not _bys(m)]
                if _visible_alive:
                    import senses as _sn_br
                    _strongest = max(_visible_alive, key=lambda m: m.max_hp)
                    _sn_br.rouse(_strongest, self.player.x, self.player.y)
        except ImportError:
            pass

        # Chain-equip passive: three_oclock (Ring of Gawain T5). A rest
        # raises a surge of Strength above the ring's own (the wait key,
        # Player.rest_strength); it ebbs a point every THREE_OCLOCK_TURNS back
        # to the ring's base, never below. With the ring off the surge ends.
        try:
            from chain_passives import player_has_passive
            if player_has_passive(self.player, 'three_oclock'):
                _ctr = getattr(self.player, '_three_oclock_decay', 0) + 1
                self.player._three_oclock_decay = _ctr
                if _ctr % self.player.THREE_OCLOCK_TURNS == 0 and self.player.ebb_strength():
                    self.add_message(
                        "The 3 o'clock hour wanes. Gawain's strength ebbs until you rest.",
                        'warning')
            else:
                _net = self.player.end_strength_surge()
                if _net < 0:
                    self.add_message("Gawain's borrowed strength leaves you.", 'info')
                elif _net > 0:
                    self.add_message("Your strength comes back to you.", 'info')
        except ImportError:
            pass

        # What he wears works on what his blows reach: all of them, or,
        # swallowed, only what holds him (holds.strikable).
        import holds
        _reached = holds.strikable(self.player, self.monsters)
        # Helm of Achilles (ringing_intimidation): each monster, the first time
        # it comes into sight, has a RING_FEAR_CHANCE of fleeing.
        try:
            from armor_procs import player_has_armor_proc as _pap_ring
            if _pap_ring(self.player, 'ringing_intimidation'):
                _rung = 0
                for _mm in _reached:
                    if (getattr(_mm, 'alive', False) and (_mm.x, _mm.y) in self.visible
                            and not getattr(_mm, '_heard_the_ring', False)):
                        _mm._heard_the_ring = True
                        # Counted only when it takes hold: what cannot be
                        # frightened does not run (Monster.add_effect).
                        if (random.random() < RING_FEAR_CHANCE and hasattr(_mm, 'add_effect')
                                and _mm.add_effect('feared', 4)):
                            _rung += 1
                if _rung:
                    self.add_message(
                        f"Achilles' helm rings out: {_rung} "
                        f"{'foe flinches and runs' if _rung == 1 else 'foes flinch and run'}!", 'info')
        except ImportError:
            pass

        # Helm of Aragorn (paths_of_the_dead): armed on arriving hurt, spent
        # when there is someone to answer the call.
        if getattr(self.player, '_paths_armed', False):
            try:
                from chain_passives import consume_run_passive as _crp, player_has_passive as _php
                # Only a foe that can take the charm: the run's one use went
                # on the strongest in sight, often a named foe, a mindless
                # thing or one of the dead, which refuse it (resists_control).
                from hero_specials import _can_hold as _takes
                _cands = [m for m in _reached
                          if getattr(m, 'alive', False) and self._sees_monster(m)
                          and not getattr(m, 'is_boss', False)
                          and _takes(m, 'charmed')]
                if not _php(self.player, 'paths_of_the_dead'):
                    self.player._paths_armed = False
                elif _cands and _crp(self.player, 'paths_of_the_dead'):
                    self.player._paths_armed = False
                    _ally = max(_cands, key=lambda m: m.max_hp)
                    _ally.add_effect('charmed', 30)
                    # (A charm holds its blow; it does not fight for him.)
                    from monster import pronouns as _prn_pd
                    self.add_message(
                        f"The Paths of the Dead open: {the_name(_ally, lower=True)} "
                        f"lowers {_prn_pd(_ally)[2]} guard.", 'success')
            except ImportError:
                pass

        # Chain-equip passive: fear auras (aura_of_awe, fafnirs_glare, no_man_dares).
        try:
            from chain_passives import apply_fear_auras
            _n_feared = apply_fear_auras(self.player, _reached, self.visible)
            if _n_feared:
                self.add_message(
                    f"The aura of dread breaks {_n_feared} foe(s)!", 'success')
        except ImportError:
            pass

        # Chain-equip passives: demon/undead command (auto-fire on first sight).
        # demon_command_one_per_floor (Robes of Solomon T2+) -> charm 1 demon 20t.
        # seventy_two_seals (Robes of Solomon T5) -> charm 1 demon 50t + loot drops.
        # command_undead (Helm of Aragorn) -> charm 1 undead in sight.
        try:
            from chain_passives import (
                player_has_passive, consume_passive_charge,
            )
            for _tag, _flag, _dur, _msg in (
                # (A charm holds the creature's blow; it does not fight for
                # him: "bound to your will" and "to your service" promised
                # an ally, and the card says "will not attack you".)
                ('demon', 'seventy_two_seals', 50,
                 "By the Seventy-Two Seals, the {name} is bound from striking you."),
                ('demon', 'demon_command_one_per_floor', 20,
                 "Solomon's seal stays the {name}'s hand."),
                ('undead', 'command_undead', 15,
                 "Aragorn's helm overawes the {name}!"),
            ):
                if not player_has_passive(self.player, _flag):
                    continue
                # Find an unclaimed target in FOV with the tag.
                _target = None
                for m in _reached:
                    if not m.alive:
                        continue
                    if (m.x, m.y) not in self.visible:
                        continue
                    if _tag not in set(getattr(m, 'tags', []) or []):
                        continue
                    if m.has_effect('charmed'):
                        continue
                    # A named foe never takes the charm (Monster.resists_control):
                    # the floor's command was spent on him, with "compels the
                    # ... to your service" and nothing done.
                    if m._is_named_foe():
                        continue
                    # Nor one immune to the charm by nature: the charge was
                    # spent with nothing done. (The Helm of Aragorn's undead
                    # are bound by its oath below, not immune.)
                    if _flag != 'command_undead' and m.resists_control('charmed'):
                        continue
                    # The oath binds the Dead, not the mindless: an undead
                    # construct (a bone colossus) takes no charm at all.
                    if _flag == 'command_undead' and (
                            set(getattr(m, 'tags', None) or ()) & m._MINDLESS_TAGS):
                        continue
                    _target = m
                    break
                if _target is None:
                    continue
                if not consume_passive_charge(self.player, _flag):
                    continue
                if _flag == 'command_undead':
                    # Isildur's heir calls the oathbreakers: the undead are
                    # immune to every other charm, so without this the helm
                    # spent its charge, said "overawes" and did nothing.
                    _target._oathbound = True
                _target.add_effect('charmed', _dur)
                self.add_message(_msg.format(name=_target.name), 'success')
                # 72 Seals additionally marks the demon for guaranteed loot drop.
                if _flag == 'seventy_two_seals':
                    _target._seal_marked = True
        except ImportError:
            pass

        # Chain-equip passive: pacify_demon_chance (Solomon's Authority).
        # One roll for each demon the first time the hero sees it; on success
        # it sleeps as a stand-in for pacify. The roll is kept on the demon
        # (_solomon_rolled, saved with it): it used to live in a set emptied
        # on every floor entry and never saved, so a stair trip or a reload
        # rolled every demon again. Named foes (bosses, mini-bosses, seal
        # demons) are never pacified: they were put to sleep for 15 turns.
        try:
            from chain_passives import get_pacify_demon_chance
            _pac_chance = get_pacify_demon_chance(self.player)
            if _pac_chance > 0:
                import random as _rng
                for m in _reached:
                    if not m.alive or getattr(m, '_solomon_rolled', False):
                        continue
                    if (m.x, m.y) not in self.visible:
                        continue
                    if 'demon' not in set(getattr(m, 'tags', []) or []):
                        continue
                    if m._is_named_foe():
                        continue
                    m._solomon_rolled = True
                    # Through Monster.hold: a demon that by nature never
                    # sleeps (status_immune) is not put to sleep, nor told so.
                    if _rng.random() < _pac_chance and not m.resists_control('sleeping'):
                        m.hold('sleeping', 15)
                        self.add_message(
                            f"The Ring of Solomon pacifies {the_name(m, lower=True)}!", 'success')
        except ImportError:
            pass

        # Chain-equip passive: detect_magic (Ring of Solomon). Auto-identify
        # the BUC status of any wand/scroll/spellbook in FOV.
        try:
            from chain_passives import player_has_passive
            from items import Wand, Scroll, Spellbook
            if player_has_passive(self.player, 'detect_magic'):
                for it in self.ground_items:
                    if (it.x, it.y) in self.visible and isinstance(
                            it, (Wand, Scroll, Spellbook)):
                        it.buc_known = True
        except ImportError:
            pass

        # Chain-equip passive: huginn_muninn -- automatically reveal monsters
        # within 10 tiles for the rest of this player turn, 1/floor charge.
        # (Used here via the encyclopedia menu / observe key; this stamp just
        # lets the renderer know to draw scouted monsters.)

        # Dark rooms: restrict visibility to 1 tile radius
        dark_centers = getattr(self.dungeon, 'dark_rooms', set())
        self.player._in_dark_room = False  # default; updated below
        if dark_centers:
            px, py = self.player.x, self.player.y
            in_dark = False
            for room in self.dungeon.rooms:
                cx, cy = room.center
                if (cx, cy) in dark_centers:
                    if (room.x <= px < room.x + room.width and
                            room.y <= py < room.y + room.height):
                        in_dark = True
                        break
            self.player._in_dark_room = in_dark
            if in_dark and not self.player.has_effect('see_invisible'):
                dark_radius = 1 + max(0, (self.player.PER - 10) // 5)
                self.visible = {
                    (vx, vy) for vx, vy in self.visible
                    if abs(vx - px) <= dark_radius and abs(vy - py) <= dark_radius
                }
                # His eyes' own view shrinks with it (Game._eye_view).
                self.in_view = {
                    (vx, vy) for vx, vy in (self.__dict__.get('in_view') or ())
                    if abs(vx - px) <= dark_radius and abs(vy - py) <= dark_radius
                }
                self._in_view_of = self.visible

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def on_resize(self, w: int, h: int):
        """Called after window is resized -- syncs renderer and sidebar.

        ``layout.update`` also sets the UI scale for the new size; if it
        changed, the fonts and the UI art kit are rebuilt right there (the
        scale listeners), never on a later draw. Menu icons of the old size
        are dropped. The quiz clock gets a short grace (RESIZE_GRACE_FRAMES)."""
        layout.update(w, h)
        self._resize_grace = self.RESIZE_GRACE_FRAMES
        icon = self.MENU_ICON_SIZE
        cache = getattr(self, '_menu_sprite_cache', None)
        if cache:
            for k in [k for k in cache if not (isinstance(k, tuple) and k[1] == icon)]:
                del cache[k]
        self.renderer.set_view_origin(layout.MAP_X, 0)
        self.renderer.set_dungeon(
            self.dungeon.width, self.dungeon.height, layout.MAP_W, layout.GAME_H
        )
        self.sidebar.x = layout.RIGHT_X
        self.sidebar.right_x = layout.RIGHT_X

    def _do_move(self, dx: int, dy: int):
        """Attempt a player move/action in direction (dx, dy)."""
        if self.state != STATE_PLAYER:
            return

        p = self.player
        # What stops every action (asleep, paralysed, off his feet) comes
        # before the direction does (game_effects.py: the one gate).
        if (p.has_effect('sleeping') or p.has_effect('paralyzed') or p.has_effect('knocked_down')) \
                and not self._gate('wait'):
            return

        # Held (a coil, a gullet, a drowning grip: src/holds.py, AI-3): a step
        # is a struggle; a step into the holder is a blow on it; swallowed,
        # every step is (no bear trap or binding keeps that way out shut).
        if self._ways_held_move(dx, dy):
            return

        # In a pit: movement = climb out (stay in place, costs a turn)
        # (Feet held, a key at a foe beside the pit is the blow it would be
        # out of one: Immobilized stops the feet only.)
        if p.has_effect('in_pit') and not (
                (p.has_effect('immobilized') or p.has_effect('frozen'))
                and monster_at_tile(self.monsters, p.x + dx, p.y + dy) is not None):
            if not self._gate('climb'):
                return                      # feet held: no climbing either
            del p.status_effects['in_pit']
            self.add_message("You climb out of the pit.", 'info')
            self._tick_sp()
            self._advance_turn()
            return

        # Confused, a key at a foe still strikes it and any other goes
        # astray; charmed, a key at no one walks him to the charmer.
        if p.has_effect('confused') or p.has_effect('charmed'):
            dx, dy = self._gate_bump_dir(dx, dy)
            if not dx and not dy:
                self._advance_turn()        # he stands and gazes
                return

        nx, ny = self.player.x + dx, self.player.y + dy
        _stood = (self.player.x, self.player.y)
        # A bump at someone is an action (a blow asks its own door in
        # _start_combat); anything else is a step.
        if monster_at_tile(self.monsters, nx, ny) is not None:
            if not self._gate('work'):
                return
        elif not self._gate_step(nx, ny):
            return

        # Track player facing direction (used by back_attack_weakness passive).
        if dx != 0 or dy != 0:
            _prev_dx = int(getattr(self.player, '_facing_dx', 0) or 0)
            _prev_dy = int(getattr(self.player, '_facing_dy', 0) or 0)
            self.player._facing_dx = dx
            self.player._facing_dy = dy
            # Reset the no-move counter used by unseen_when_still passive.
            self.player._chain_no_move_counter = 0
            # Hippolyta girdle (amazon_charge): track consecutive straight-line steps.
            # Same direction increments; any turn resets to 0.
            if dx == _prev_dx and dy == _prev_dy:
                self.player._straight_line_steps = int(
                    getattr(self.player, '_straight_line_steps', 0)) + 1
            else:
                self.player._straight_line_steps = 1

        # Chain-equip passive: no_attack_of_opportunity (Sandals of Hermes
        # T3+) re-purposed as "free disengage". Capture which hostiles were
        # adjacent BEFORE the move; after the move lands, any that are no
        # longer adjacent take a -2 penalty on their next attack roll.
        from chain_passives import player_has_passive
        _aoo_active = player_has_passive(self.player, 'no_attack_of_opportunity')
        _aoo_pre_adjacent: list = []
        if _aoo_active:
            px, py = self.player.x, self.player.y
            for _m in self.monsters:
                if not _m.alive or getattr(_m, 'is_allied', False):
                    continue
                if abs(_m.x - px) <= 1 and abs(_m.y - py) <= 1:
                    _aoo_pre_adjacent.append(_m)

        target = monster_at_tile(self.monsters, nx, ny)
        if not self.dungeon.in_bounds(nx, ny):
            return

        tile_at_dest = self.dungeon.tiles[ny][nx]
        if target and self._old_nickel_gives_way(target):
            target = None                    # the false friend stepped out of the way

        if target:
            # Secret cow dialog
            if getattr(target, '_npc_encounter_tag', None) == '_cow_dialog':
                self._start_cow_encounter(target)
                return
            # NPC encounter: open moral choice instead of combat
            if getattr(target, '_npc_encounter_tag', None):
                self._start_npc_encounter(target)
                return
            # The Black Knight's torso: step round him (he never blocks)
            if getattr(target, 'is_black_knight', False) and target.defeated:
                self._black_knight_step_past(target)
                return
            # A Stray Kid in a show: step round him (the show never boxes you in)
            if getattr(target, 'is_sk_star', False):
                self._stray_kids_star_step_past(target)
                return
            # A zombie Stray Kid on his stage: the dance-off, never a fight
            if getattr(target, 'is_sk_zombie', False):
                self._stray_kids_bump(target)
                return
            # The abandoned Emberpup on its rock: its own screen
            if getattr(target, '_is_abandoned_emberpup', False):
                self._start_emberpup_encounter(target)
                return
            # The Mooble in his cave: his own screen
            if getattr(target, '_is_mooble', False):
                self._start_mooble_encounter(target)
                return
            # The racing camp: the young Bococho, Gilt Varro, the birds
            # (bococho_encounter.py; Varro once struck is a foe)
            if self._bococho_bump(target):
                return
            # Unicorn encounter: multi-step interaction
            if getattr(target, '_is_unicorn', False):
                self._handle_unicorn_bump(target)
                self._advance_turn()
                return
            # Story or flavor encounter (light ones never touch karma)
            if getattr(target, '_flavor_encounter_tag', None):
                self._start_flavor_encounter(target)
                return
            # Something invisible: the first bump finds it, the next one strikes.
            if self._feel_something_there(target):
                self._advance_turn()
                return
            self._spring_lurker(target)       # walking into a disguise gives it away
            self._start_combat(target)
        elif tile_at_dest == DOOR:
            # Bump-to-open: open the door and step through in one action
            self.dungeon.open_door(nx, ny)
            self._make_noise('door', nx, ny)
            self.player.x, self.player.y = nx, ny
            if self.player.has_effect('feared'):
                self._fled_a_step(_stood)
            self._apply_aoo_disengage(_aoo_pre_adjacent)
            self._check_floor_trap(nx, ny)
            self._sleepers_stir('step')       # deep sleepers may stir (sleepers.py)
            _qs_move = getattr(self, 'quirk_system', None)
            if _qs_move:
                _qs_move.on_move()
            self._refresh_fov()
            _snd.play('door')
            self.add_message("You open the door.", 'info')
            self._setne_door_opened(nx, ny)
            self._tick_sp()
            if self.state != STATE_DEAD:
                self._notify_stairs(nx, ny)
                self._notify_ground(nx, ny)
                self._advance_turn()
        elif tile_at_dest == SECRET_DOOR:
            # Bump reveals secret door (chance based on PER)
            per_chance = min(0.85, 0.3 + self.player.PER * 0.04)
            if random.random() < per_chance:
                self.dungeon.tiles[ny][nx] = DOOR
                self._refresh_fov()
                self.add_message("You find a secret door!", 'success')
            else:
                self.add_message("You feel something odd about this wall...", 'info')
            self._advance_turn()
        elif (self.dungeon.in_bounds(nx, ny) and (nx, ny) in self.dungeon.fixture_blocks
              and not self.player.has_effect('phasing')):
            # A statue, a bunk, a stalagmite: it stands in the way, and
            # bumping it costs nothing (src/decor.py).
            import decor
            # The Stray Kids idol: what it is, then touch it (game_stray_kids.py).
            if self._stray_kids_idol_bump(nx, ny):
                return
            # The war camp's gong: walking into it lifts it down (Clan Marks).
            if self._clan_mark_bump(nx, ny):
                return
            _hint = self._lore_fixture_hint(nx, ny)
            if _hint:
                self.add_message(_hint, 'info')
                return
            _what = decor.blocking_name(self.dungeon, nx, ny) or 'something'
            self.add_message(f"{_what[:1].upper()}{_what[1:]} stands in your way.", 'info')
            return
        elif (tile_at_dest == WALL and self.dungeon.in_bounds(nx, ny)
              and self._try_phase_step(nx, ny, dx, dy)):
            # Chain-equip passive: phase_step_once_per_floor (Helm of Hades T3+).
            # _try_phase_step moved the player one tile past the wall (or
            # cancelled the move if no opening). Return — turn already handled.
            return
        elif self.dungeon.is_walkable(nx, ny) or (
            self.player.has_effect('phasing') and self.dungeon.in_bounds(nx, ny)
            and self.dungeon.tiles[ny][nx] not in (WATER, LAVA)
        ) or (
            # Levitation carries the player over water and lava.
            self.player.has_effect('levitating') and self.dungeon.in_bounds(nx, ny)
            and self.dungeon.tiles[ny][nx] in (WATER, LAVA)
        ):
            # Walking into your own pet swaps places with it, as in most
            # roguelikes (it used to leave hero and pet on one tile). If the
            # pet could not stand where you are (you are levitating over
            # water or lava, phasing in a wall, or on a dug pit) you stop.
            _ox, _oy = self.player.x, self.player.y
            # (An escort steps aside the same way.)
            _swap_pet = next((p for p in list(self.pets) + self._escorts_here()
                              if p.alive and p.x == nx and p.y == ny), None)
            if _swap_pet is not None:
                if (not self.dungeon.is_walkable(_ox, _oy)
                        or (_ox, _oy) in getattr(self.dungeon, 'pits', set())):
                    self.add_message(f"You stop. {_swap_pet.name} is in your way.", 'info')
                    return
                _swap_pet.x, _swap_pet.y = _ox, _oy
                self.add_message(f"You swap places with {_swap_pet.name}.", 'info')
            self.player.x, self.player.y = nx, ny
            if self.player.has_effect('feared'):
                self._fled_a_step(_stood)
            self._apply_aoo_disengage(_aoo_pre_adjacent)
            # Ice sliding: keep moving in the same direction until hitting non-ice
            if self.dungeon.tiles[ny][nx] == ICE and not self.player.has_effect('levitating'):
                # Check trap on entry tile first
                self._check_floor_trap(nx, ny)
                if self.player.is_dead():
                    return
                slide_count = 0
                while slide_count < 5:  # max 5 tiles slide
                    sx, sy = self.player.x + dx, self.player.y + dy
                    if not self.dungeon.in_bounds(sx, sy):
                        break
                    slide_tile = self.dungeon.tiles[sy][sx]
                    if slide_tile in (WATER, LAVA, WALL, DOOR, SECRET_DOOR):
                        break
                    if (sx, sy) in self.dungeon.fixture_blocks:
                        break                   # a statue stops the slide
                    if monster_at_tile(self.monsters, sx, sy) is not None:
                        break
                    if (sx, sy) in self._occupants(hero=False):
                        break                   # never slide onto your pet
                    self.player.x, self.player.y = sx, sy
                    slide_count += 1
                    # Check traps on each intermediate tile
                    self._check_floor_trap(sx, sy)
                    if self.player.is_dead():
                        return
                    if slide_tile != ICE:
                        break
                if slide_count > 0:
                    self.add_message(f"You slide across the ice! ({quantity(slide_count, 'tile')})", 'warning')
            else:
                self._check_floor_trap(self.player.x, self.player.y)
            # Check for dug pits (separate from traps)
            px, py = self.player.x, self.player.y
            if (px, py) in getattr(self.dungeon, 'pits', set()):
                self._player_fall_in_pit(px, py)
                if self.player.is_dead():
                    # It returned with the player in control at 0 health; a
                    # potion then undid the death.
                    self.add_message("You have died!", 'danger')
                    self.defeat_reason = 'died'
                    self._on_game_over()
                    self.state = STATE_DEAD
                    return
            _qs_walk = getattr(self, 'quirk_system', None)
            if _qs_walk:
                _qs_walk.on_move()
            # Sisyphus boulder challenge tracking
            if self.player.quirk_progress.get('sisyphus_boulder_active'):
                _has_boulder = any(
                    getattr(i, 'mystery_id', None) == 'sisyphus'
                    for i in self.player.inventory
                )
                # Every step carried counts. (Only steps taken over the carry
                # limit used to count: the Boulder weighs 20, so an ordinary
                # hero walked with it and the trial counted nothing.)
                if _has_boulder:
                    self.player.quirk_progress['sisyphus_boulder_tiles'] = (
                        self.player.quirk_progress.get('sisyphus_boulder_tiles', 0) + 1
                    )
                    _sis_tiles = self.player.quirk_progress['sisyphus_boulder_tiles']
                    # Distance comes from the mystery's own config (15); this
                    # used to be a hard-coded 25 that disagreed with it.
                    from mystery_system import MYSTERIES as _MYS
                    _sis_need = int(_MYS['sisyphus']['challenge'].get('tiles', 15))
                    if _sis_tiles >= _sis_need:
                        _boulder = next(
                            (i for i in self.player.inventory
                             if getattr(i, 'mystery_id', None) == 'sisyphus'), None
                        )
                        if _boulder:
                            self.player.inventory.remove(_boulder)
                        from mystery_system import apply_mystery_reward
                        apply_mystery_reward('sisyphus', self.player, self, True)
                        self.player.quirk_progress['sisyphus_boulder_active'] = False
                        # Once per run, like every other mystery (it was the
                        # one that could be repeated on floors 78 to 92).
                        _att = self.player.quirk_progress.setdefault('mysteries_attempted', [])
                        if 'sisyphus' not in _att:
                            _att.append('sisyphus')
                        # Remove the Sisyphus altar from the floor
                        from mystery_system import MysteryAltar
                        sis_altar = next(
                            (i for i in self.ground_items
                             if isinstance(i, MysteryAltar) and i.mystery_id == 'sisyphus'), None
                        )
                        if sis_altar:
                            self.ground_items.remove(sis_altar)
                    elif _sis_tiles % 5 == 0:
                        self.add_message(
                            f"The boulder drags at every step. {_sis_need - _sis_tiles} more.", 'warning'
                        )
                elif not _has_boulder:
                    self.player.quirk_progress['sisyphus_boulder_active'] = False
            self._refresh_fov()
            # In the Bococho's saddle the step runs on a second tile (game_riding.py).
            self._riding_second_step(dx, dy, first_tile_ice=self.dungeon.tiles[ny][nx] == ICE)
            self._tick_sp()
            if self.state != STATE_DEAD:
                self._notify_stairs(self.player.x, self.player.y)
                self._notify_ground(self.player.x, self.player.y)
                # Chain-equip passive: free_move_every_10 (Anklet of Atalanta).
                # Every 10th move is a free action — skip advance_turn entirely.
                _free_move = False
                try:
                    from chain_passives import player_has_passive
                    if player_has_passive(self.player, 'free_move_every_10'):
                        self.player._chain_move_counter = (
                            getattr(self.player, '_chain_move_counter', 0) + 1
                        )
                        if self.player._chain_move_counter >= 10:
                            self.player._chain_move_counter = 0
                            _free_move = True
                            self.add_message(
                                "Atalanta's anklet gives you a free step!", 'success')
                    # three_apples free-move stack (set when player fled this turn).
                    if getattr(self.player, '_three_apples_remaining', 0) > 0:
                        self.player._three_apples_remaining -= 1
                        _free_move = True
                except ImportError:
                    pass
                if not _free_move:
                    self._advance_turn()
                # Haste no longer auto-fires a second _do_move (that doubled
                # the player's keystroke). Speed lives in _advance_turn: the
                # world's clock moves 10/speed of a turn each action
                # (Player.get_speed), so a hasted hero gets two actions to
                # the monsters' one.

    def _try_phase_step(self, wx: int, wy: int, dx: int, dy: int) -> bool:
        """Attempt to step one tile through a wall (chain-equip phase_step passive).

        Returns True if a phase-step was performed (charge consumed, turn spent);
        False if no charge available or there's no walkable tile past the wall.
        """
        try:
            from chain_passives import is_charge_available, consume_passive_charge
        except ImportError:
            return False
        if not is_charge_available(self.player, 'phase_step_once_per_floor'):
            return False
        # The "destination" is one tile past the wall in the same direction.
        tx, ty = wx + dx, wy + dy
        if not self.dungeon.in_bounds(tx, ty):
            return False
        if not self.dungeon.is_walkable(tx, ty):
            return False
        if monster_at_tile(self.monsters, tx, ty) is not None:
            return False
        if not self._gate('step'):
            return True
        consume_passive_charge(self.player, 'phase_step_once_per_floor')
        self.player.x, self.player.y = tx, ty
        self._refresh_fov()
        self._tick_sp()
        self.add_message("You step THROUGH the stone like Hades' helm. The wall does not see you.", 'success')
        self._notify_stairs(tx, ty)
        self._notify_ground(tx, ty)
        self._advance_turn()
        return True

    def _apply_aoo_disengage(self, pre_adjacent: list):
        """Mark monsters that the player just stepped AWAY from for an AOO
        penalty on their next attack. Used by the chain-equip passive
        no_attack_of_opportunity (Sandals of Hermes T3+) — re-purposed as
        'free disengage'."""
        if not pre_adjacent:
            return
        px, py = self.player.x, self.player.y
        for m in pre_adjacent:
            if not m.alive:
                continue
            still_adjacent = abs(m.x - px) <= 1 and abs(m.y - py) <= 1
            if not still_adjacent:
                m._aoo_disengage_pending = True

    def _notify_stairs(self, x: int, y: int):
        tile = self.dungeon.tiles[y][x]
        if tile == STAIRS_DOWN:
            self.add_message("Stairs lead down here  --  press '>' to descend.", 'info')
        elif tile == STAIRS_UP:
            if self.dungeon_level == 1:
                self.add_message("The dungeon exit  --  press '<' to leave.", 'warning')
            else:
                self.add_message("Stairs lead up here  --  press '<' to ascend.", 'info')
        elif tile == ALTAR:
            # A quest altar says what it is, in-world, without saying what to
            # do. (The forge, Vidar's altar, Odin's altar and the Judgment
            # altar all read "A sacred altar stands here".)
            _d = self.dungeon
            _quest_line = None
            if (x, y) == getattr(_d, 'dwarven_forge_pos', None):
                _quest_line = ("Six shallow cups, each of a different shape, are cut into the face of this cold anvil.")
            elif (x, y) == getattr(_d, 'vidar_altar_pos', None):
                _quest_line = ("Upon this altar stands a cobbler's last, far too large for the foot of any man.")
            elif (x, y) == getattr(_d, 'odin_altar_pos', None):
                _quest_line = ("Upon the altar's rim is cut a spear in flight above a row of helmets.")
            elif (x, y) == getattr(_d, 'judgment_altar_pos', None):
                _quest_line = ("A pair of bronze scales hangs over this altar, and one pan is lower than it should be.")
            elif (x, y) == getattr(_d, 'athena_altar_pos', None) \
                    and getattr(_d, 'athena_shrine_door', None):
                _quest_line = ("The altar's face shows three old women passing "
                               "something small from hand to hand.")
            if _quest_line:
                self.add_message(_quest_line, 'info')
            self.add_message("A sacred altar stands here. Press '\\' to make an offering or pray.", 'info')
        elif tile == FOUNTAIN:
            if (x, y) == getattr(self.dungeon, 'ariadne_fountain_pos', None) \
                    and getattr(self.dungeon, 'ariadne_shrine_door', None):
                self.add_message(
                    "A bull's head is carved on the rim of the basin, and its horns have been rubbed bright.", 'info')
            self.add_message("A shimmering fountain bubbles here. Press 'D' to drink.", 'info')
        elif tile == GRAVE:
            self.add_message("A weathered gravestone stands here. Press 'D' to dig.", 'info')
        elif tile == THRONE:
            self.add_message("An ancient throne sits here. Press 'D' to sit upon it.", 'info')

    def _notify_ground(self, x: int, y: int):
        """Print messages about items and notable features at (x, y)."""
        # A lore fixture beside the hero (game_lore_fixtures.py): said once.
        import decor as _decor
        _lf = _decor.lore_fixture_near(self.dungeon, x, y)
        if _lf:
            _told = self.dungeon.__dict__.setdefault('_lore_told', set())
            if _lf[0] not in _told:
                _told.add(_lf[0])
                _hint = self._lore_fixture_hint(*_lf[0])
                if _hint:
                    self.add_message(_hint, 'info')
        # Special room notification (once per room per floor)
        _SPECIAL_ROOM_MSGS = {
            'treasury':    ("Strongboxes line the walls of this chamber, laid up by someone who meant to return for them.", 'success'),
            'library':     ("A library lies even this deep, its shelves of scroll-cases climbing the walls, dry and undisturbed.", 'info'),
            'shrine':      ("A small shrine has been swept clean here and its altar lately used, and you breathe more easily within its walls.", 'info'),
            'monster_den': ("The floor is trampled flat and littered with gnawed bone, for this is where the monsters sleep!", 'danger'),
            # The three rooms of deep sleepers (sleepers.py) warn that
            # their creatures are asleep, and what wakes them.
            'zoo':         ("Gold is heaped along the walls of this chamber, and creatures lie asleep on top of it. Walk softly, for every coin you take may wake them.", 'danger'),
            'graveyard':   ("Rows of graves fill this chamber, each with its marker, though not all of the markers stand straight. Whatever lies here is sleeping, so walk softly, or it will wake.", 'danger'),
            'beehive':     ("Wax and old honey coat the walls of this chamber and its larder is full, so listen for the owners.", 'danger'),
            'barracks':    ("Among bunks, weapon racks and a cold cook-pot a garrison slept, and some of it sleeps still. Walk softly, or they will wake.", 'danger'),
            'swamp':       ("Murky water and marsh gas fill this chamber.", 'warning'),
            'throne_room': ("An ancient authority still hangs about the throne in this chamber.", 'info'),
        }
        for (rcx, rcy), rtype in self.dungeon.special_rooms.items():
            if (rcx, rcy) not in self._notified_rooms:
                # Check if player entered any room that contains this center
                for room in self.dungeon.rooms:
                    rx1 = room.x
                    ry1 = room.y
                    rx2 = room.x + room.width - 1
                    ry2 = room.y + room.height - 1
                    if rx1 <= x <= rx2 and ry1 <= y <= ry2:
                        cx, cy = room.center
                        if (cx, cy) == (rcx, rcy):
                            self._notified_rooms.add((rcx, rcy))
                            msg, style = _SPECIAL_ROOM_MSGS.get(rtype, ("You enter a special room.", 'info'))
                            self.add_message(msg, style)
                            _ROOM_CHRONICLE = {
                                'treasury': "Found a strongroom, never reclaimed by whoever filled it.",
                                'library': "Found an old library with the scrolls still whole.",
                                'graveyard': "Found a graveyard under the earth. Its dead are restless.",
                            }
                            if rtype in _ROOM_CHRONICLE and not getattr(self, f'_chronicle_room_{rtype}', False):
                                setattr(self, f'_chronicle_room_{rtype}', True)
                                self._chron('discovery', _ROOM_CHRONICLE[rtype], once=f'room:{rtype}')
                            break

        here = [item for item in self.ground_items if item.x == x and item.y == y]
        # Abyssal Shimmer: show the inscription when stepped upon
        shimmer = next((i for i in here if i.id == 'abyssal_shimmer'), None)
        if shimmer:
            # The Shimmer is fixed to the floor: finding it is standing on it.
            self._seeker_event('lore_found', item='shimmer')
            if shimmer.activated:
                self.add_message(
                    "The ground roils with abyssal energy -- something is ready.", 'danger'
                )
            else:
                self.add_message("The ground shimmers with ancient power.", 'info')
                self.add_message("\u201cRevelation 20:14\u201d", 'info')
            here = [i for i in here if i is not shimmer]   # don't double-list it
        # Mimic detection: PER check on containers
        from items import Container
        for item in here:
            if isinstance(item, Container) and getattr(item, 'is_mimic', False):
                import random as _prng
                per_chance = min(0.80, 0.10 + self.player.PER * 0.04)
                if _prng.random() < per_chance:
                    _an = self._a_or_an(item.name)
                    _MIMIC_HINTS = [
                        f"You see {_an} here. Something seems off\u2026 is that a tooth?",
                        f"You see {_an} here. It glistens with what looks like saliva.",
                        f"You see {_an} here. Was that\u2026 breathing?",
                        f"You see {_an} here. The hinges look oddly organic.",
                        f"You see {_an} here. You notice a faint, predatory smell.",
                    ]
                    self.add_message(_prng.choice(_MIMIC_HINTS), 'warning')

        # A mystery altar or a trader is a place, not a thing lying on the
        # floor ("You see a The Sphinx lying here."). Stepping onto an altar
        # offers it: the only other way in was the look-cursor, which nothing
        # in the game told the player about.
        from mystery_system import MysteryAltar, MerchantNPC
        _altar = next((i for i in here if isinstance(i, MysteryAltar)), None)
        _trader = next((i for i in here if isinstance(i, MerchantNPC)), None)
        here = [i for i in here if not isinstance(i, (MysteryAltar, MerchantNPC))]
        # Named in the order a pickup takes them: the first named is the next
        # one picked up (items.in_pickup_order).
        from items import in_pickup_order
        here = in_pickup_order(here, self._item_is_known)
        if _trader is not None:
            self.add_message(
                "A trader has spread wares on a blanket here. (Y to trade)", 'info')
        if _altar is not None and self.state == STATE_PLAYER:
            self._start_mystery(_altar)

        if len(here) == 1:
            item = here[0]
            # "You see an A Rough Amber Pelt lying here.", "You see a 5 Gold
            # Coins lying here." (bug bash 3.5.1 E): a_or_an mends both.
            self.add_message(f"You see {self._a_or_an(self._display_name(item))} lying here.", 'info')
            self._show_item_comparison(item)
        elif len(here) == 2:
            self.add_message(
                f"You see {self._a_or_an(self._display_name(here[0]))} and "
                f"{self._a_or_an(self._display_name(here[1]))} lying here.", 'info'
            )
            for h in here:
                self._show_item_comparison(h)
        elif len(here) > 2:
            self.add_message(
                f"You see {quantity(len(here), 'item')} here: "
                + ', '.join(self._display_name(i) for i in here[:3])
                + ('...' if len(here) > 3 else '.'),
                'info'
            )

    # ------------------------------------------------------------------
    # Stair navigation
    # ------------------------------------------------------------------

    def _descend_stairs(self):
        from boss_levels import is_side_floor
        px, py = self.player.x, self.player.y
        if self.dungeon.tiles[py][px] != STAIRS_DOWN:
            self.add_message("There are no stairs leading down here.", 'info')
            return
        if self._ways_held_at_stairs():      # in a coil or a gullet: no stair (AI-3)
            return
        # A side floor's portal (the farm's, the stage door): back to the dungeon
        if is_side_floor(self.dungeon_level):
            if not self._gate('stairs'):
                return
            self._leave_side_floor()
            return
        # A floor may bar its stair while its guardian lives (the Labyrinth).
        _guard = getattr(self.dungeon, 'stairs_guardian', None)
        if _guard and any(m.alive and m.kind == _guard for m in self.monsters):
            self.add_message(
                getattr(self.dungeon, 'stairs_guardian_line', '')
                or "The stair is barred. Its keeper still lives.", 'warning')
            return
        # Seven Seals gate: all 7 must be broken before descending to L100
        if self.dungeon_level == 99 and len(self.seals_broken) < 7:
            remaining = 7 - len(self.seals_broken)
            self.add_message(
                f"The stair to the Pit is shut. {remaining} of the seven seals still "
                f"hold{'s' if remaining == 1 else ''}, and "
                f"{'its keeper' if remaining == 1 else 'their keepers'} still "
                f"live{'s' if remaining == 1 else ''} on the floors above.", 'warning')
            return
        if not self._gate('stairs'):         # (a barred stair costs nothing to find barred)
            return
        try:
            self._change_level(self.dungeon_level + 1, enter_from_top=True, via='stairs')
            self._autosave('descend')      # checkpoint each new floor reached
        except Exception as e:
            self.add_message(f"Error descending: {e}", 'danger')
            import traceback
            traceback.print_exc()

    def _ascend_stairs(self):
        px, py = self.player.x, self.player.y
        if self.dungeon.tiles[py][px] != STAIRS_UP:
            self.add_message("There are no stairs leading up here.", 'info')
            return
        if self._ways_held_at_stairs():      # in a coil or a gullet: no stair (AI-3)
            return
        if not self._gate('stairs'):
            return
        if self.dungeon_level == 1:
            has_stone = any(
                isinstance(i, Artifact) and i.id in ('philosophers_stone',
                                                       'complete_tablet_of_second_death')
                for i in self.player.inventory
            )
            self.state = STATE_EXIT_QUEST if has_stone else STATE_ABANDON_QUEST
        else:
            # (Death is set loose in _change_level, by whatever route the
            # Stone leaves floor 100.)
            try:
                self._change_level(self.dungeon_level - 1, enter_from_top=False, via='stairs')
            except Exception as e:
                self.add_message(f"Error ascending: {e}", 'danger')
                import traceback
                traceback.print_exc()

    @staticmethod
    def _restore_abaddon_guard(abaddon) -> None:
        """Give the Destroyer back the ward holy fire burned away (and his
        resistances, which an old save may have stripped too: the fire no
        longer touches them)."""
        abaddon.resistances = list(getattr(abaddon, 'base_resistances', []))
        abaddon.damage_ward = float(getattr(abaddon, 'base_damage_ward', 0.0) or 0.0)

    def _trigger_death_pursuit(self):
        from monster import DeathMonster
        self.death_pursues  = True
        self.death_monster  = DeathMonster()  # starts at 50% speed
        self.add_message(
            "The dungeon shudders. A bone-cold wind rises from the deep.", 'danger'
        )
        self.add_message(
            "Death has come for the Stone. He does not hurry, and he does not stop.", 'danger'
        )
        self._chron('boss', "Death himself is following me. Must run.")

    def _place_death_on_level(self, dungeon):
        """Death follows up the stair the player has just climbed, a few
        turns behind (floor_curve.DEATH_ARRIVAL_DELAY, shorter as he
        quickens).

        He used to be put on the first walkable tile 6 squares from the
        arrival stair, with no check of what lay between. Measured on real
        maps over 3,960 floors: that tile was on the player's own shortest
        path on 42% of floors, 96% of all his blows landed within twelve
        turns of arriving, and on 3.5% of floors he could not reach the
        player at all. The chase was an ambush on every floor and then
        nothing. Now it is a chase: he is behind you, and what he costs you
        is what you stop for."""
        from floor_curve import death_arrival_delay
        d = self.death_monster
        d._arrival_tile = tuple(dungeon.rooms[-1].center)
        d._arrive_in = death_arrival_delay(getattr(d, '_speed_pct', 50))
        d.x, d.y = -99, -99            # not on the floor yet
        d.alive = True
        d._kill_handled = False

    def _death_steps_onto_the_floor(self) -> bool:
        """Count Death's delay down; put him on the stair when it runs out.
        Returns True once he is on the floor and may act."""
        d = self.death_monster
        left = int(getattr(d, '_arrive_in', 0) or 0)
        if left <= 0:
            return True
        d._arrive_in = left - 1
        if d._arrive_in > 0:
            return False
        tx, ty = getattr(d, '_arrival_tile', None) or self.dungeon.rooms[-1].center
        spots = [(tx, ty)] + [(tx + ax, ty + ay) for ax in (-1, 0, 1) for ay in (-1, 0, 1)
                              if (ax, ay) != (0, 0)]
        taken = {(m.x, m.y) for m in self.monsters if m.alive} | {(self.player.x, self.player.y)}
        for (nx, ny) in spots:
            if (self.dungeon.in_bounds(nx, ny) and self.dungeon.is_walkable(nx, ny)
                    and (nx, ny) not in taken):
                d.x, d.y = nx, ny
                break
        else:
            d.x, d.y = tx, ty
        self.add_message("Death climbs the stair behind you.", 'danger')
        return False                   # arriving is his whole turn

    def _maybe_escalate_death(self):
        """Accelerate Death as player ascends: 50% -> 75% -> 100% -> 125% speed."""
        if not self.death_pursues or self.death_monster is None:
            return
        dm = self.death_monster
        if not hasattr(dm, '_speed_pct'):
            dm._speed_pct = 50
        level = self.dungeon_level
        old_speed = dm._speed_pct

        if level <= 25:
            dm._speed_pct = 125
        elif level <= 50:
            dm._speed_pct = 100
        elif level <= 75:
            dm._speed_pct = 75
        else:
            dm._speed_pct = 50

        # Announce speed changes (only a quickening: going back down past a
        # band edge slows him, and used to print "Death quickens.")
        if dm._speed_pct > old_speed:
            _SPEED_MSGS = {
                75:  ("Death quickens. The scraping is faster now.", 'danger'),
                100: ("Death matches your pace now. Every step you take, it takes one too.", 'danger'),
                125: ("Death is faster than you now. The scythe is close enough to hear it cut the air.", 'danger'),
            }
            _SPEED_CHRONICLE = {
                75: "Death is moving faster. The scythe scrapes closer each step.",
                100: "Death keeps pace now. Cannot outrun him. Must be cleverer.",
                125: "Death is faster than I am, and gaining. Must pray.",
            }
            msg = _SPEED_MSGS.get(dm._speed_pct)
            if msg:
                self.add_message(msg[0], msg[1])
                self._chron('boss', _SPEED_CHRONICLE[dm._speed_pct],
                            once=f'death_speed:{dm._speed_pct}')

    def _use_philosophers_wrench(self):
        """Combine the Philosopher's Stone and the Tablet of Second Death if both are held."""
        from items import Artifact, make_complete_tablet
        stone  = next((i for i in self.player.inventory
                       if isinstance(i, Artifact) and i.id == 'philosophers_stone'), None)
        tablet = next((i for i in self.player.inventory
                       if i.id == 'tablet_of_second_death'), None)
        if stone and tablet:
            self.player.remove_from_inventory(stone)
            self.player.remove_from_inventory(tablet)
            complete = make_complete_tablet(self.player.x, self.player.y)
            complete.x, complete.y = 0, 0   # inventory item -- position doesn't matter
            self.player.inventory.append(complete)
            self.add_message(
                "The Wrench fits perfectly around the Stone.", 'success'
            )
            self.add_message(
                "With a firm turn, the Philosopher's Stone locks into the Tablet.", 'success'
            )
            self.add_message(
                "You hold the Complete Tablet of Second Death.", 'loot'
            )
            self._chron('discovery', "The Wrench joined Stone and Tablet into one. I think I know its use.")
            self._seeker_event('tablet_complete')
        else:
            self.add_message(
                "The wrench socket seems to need something to fit in it.", 'info'
            )

    def _maybe_place_lore_items(self, dungeon, level: int):
        """Spawn each deep-lore item on its designated level (once per run)."""
        from items import (make_abyssal_shimmer, make_philosophers_wrench,
                           make_scroll_lake_of_fire, make_tablet_of_second_death)
        import random as _rng

        lore_map = {
            'shimmer':     (self._lore_levels['shimmer'],     make_abyssal_shimmer),
            'wrench':      (self._lore_levels['wrench'],      make_philosophers_wrench),
            'fire_scroll': (self._lore_levels['fire_scroll'], make_scroll_lake_of_fire),
            'tablet':      (self._lore_levels['tablet'],      make_tablet_of_second_death),
        }
        for key, (target_level, factory) in lore_map.items():
            if level == target_level and key not in self._lore_placed:
                # Near the middle of a room, on plain floor with nothing else
                # on it, as the floor's own loot is laid (dungeon._place_one):
                # not on a stair, an altar or another thing. Any walkable tile
                # near a middle only when no plain one is left.
                held = {(g.x, g.y) for g in self.ground_items}
                near = []
                for room in dungeon.rooms[1:-1] or dungeon.rooms:
                    for dy in range(-1, 2):
                        for dx in range(-1, 2):
                            tx, ty = room.center[0] + dx, room.center[1] + dy
                            if dungeon.in_bounds(tx, ty) and dungeon.is_walkable(tx, ty):
                                near.append((tx, ty))
                candidates = [t for t in near if lays_loot(dungeon, t[0], t[1], held)] or near
                if candidates:
                    tx, ty = _rng.choice(candidates)
                    item = factory(tx, ty)
                    self.ground_items.append(item)
                    self._lore_placed.add(key)

    def _trigger_abyss(self, shimmer):
        """The Abyss opens and reclaims Death. The secret victory condition."""
        from items import make_death_bane_scroll
        self._seeker_event('secret_victory')
        dx, dy = shimmer.x, shimmer.y

        self.add_message("The ancient words echo through the dungeon...", 'danger')
        self.add_message(
            '"Then Death and Hades were thrown into the lake of fire."', 'danger'
        )
        self.add_message(
            "The Shimmer is torn asunder, and an Abyss of black fire opens beneath the feet of Death.", 'danger'
        )
        self.add_message(
            "Death claws at the stone and finds no hold there, and the fire consumes it utterly.", 'danger'
        )
        self.add_message(
            "You have done what no soul has done since the world began, for Death itself is dead.", 'success'
        )
        self.add_message(
            "Carry this code proudly to your father, for you have shown true wisdom and courage.", 'success'
        )
        self.add_message(">> A scroll materializes from the void. <<", 'loot')

        # Destroy Death
        self.death_pursues = False
        self.death_monster = None
        # The Complete Tablet IS the Stone now, and it was dropped on the
        # Shimmer to do this. Put it back in the player's hands: walking out
        # without it used to count as abandoning the quest, with no reminder.
        _tab = next((g for g in self.ground_items
                     if getattr(g, 'id', '') == 'complete_tablet_of_second_death'), None)
        if _tab is not None:
            self.ground_items.remove(_tab)
            self.player.inventory.append(_tab)
            self.add_message(
                "The Tablet lies unharmed at the lip of the Abyss, cold as a "
                "winter well, and you take it up again.", 'loot')
        # Mark this run as the SECRET-victory path so the victory screen
        # renders the Abyss-distinct variant (arcane purple, "DEATH IS DEAD"
        # headline) instead of the standard gold "VICTORY!" screen.
        self._secret_victory = True
        self._chron('boss', "Death destroyed in the lake of fire. Must carry the Tablet out.")

        # Drop the sixth boss reward scroll
        reward = make_death_bane_scroll(dx, dy)
        self.ground_items.append(reward)

        # Remove the Shimmer (the Abyss has closed)
        self.ground_items = [g for g in self.ground_items if g.id != 'abyssal_shimmer']

    def _death_proximity_warning(self):
        """Emit atmospheric messages based on how close Death is."""
        if not self.death_pursues or self.death_monster is None:
            return
        dm = self.death_monster
        if int(getattr(dm, '_arrive_in', 0) or 0) > 0:
            return                     # still on the stair below
        dist = abs(dm.x - self.player.x) + abs(dm.y - self.player.y)
        if (dm.x, dm.y) not in self.visible:
            return
        if dist <= 3:
            self.add_message("Death looms over you -- MOVE!", 'danger')
        elif dist <= 6:
            self.add_message("Death draws near.", 'danger')

    def _spawn_flux_capacitor(self):
        """Drop the Flux Capacitor on the ground at the player's feet."""
        flux = Wand({
            'id': 'flux_capacitor',
            'item_class': 'wand',
            'name': 'Flux Capacitor',
            'symbol': 'Y',
            'color': [255, 200, 50],
            'weight': 1.0,
            'min_level': 9999,
            'charges': 1,
            'charges_min': 1,
            'charges_max': 1,
            'max_charges': 1,
            'quiz_tier': 1,
            'quiz_threshold': 1,
            'effect': 'time_stop',
            'power': '10',
            'unidentified_name': 'Flux Capacitor',
            'lore': "This device is of impossible origin, and its single charge can freeze time itself for 10 turns. Use it wisely, for there are no second chances.",
        })
        from items import grant_identified
        grant_identified(self, flux)
        flux.x = self.player.x
        flux.y = self.player.y
        self.ground_items.append(flux)
        self.add_message("Something takes shape upon the ground at your feet.", 'loot')

    def _do_exit(self):
        has_stone = any(
            isinstance(i, Artifact) and i.id in ('philosophers_stone',
                                                   'complete_tablet_of_second_death')
            for i in self.player.inventory
        )
        if not has_stone:
            # Said before the game-over, which the Seeker's run end reads.
            self.defeat_reason = 'fled'
        # Walking out alive leaves no ghost behind. (This used to write a
        # floor-1 bones file with the hero's whole kit for the next run.)
        self._on_game_over(leave_bones=False, victory=has_stone)
        if has_stone:
            self._chron('milestone', "Out, with the Stone. On to Amber.")
            self._show_story_popup('exit_with_stone', STATE_VICTORY)
        else:
            self.defeat_reason = 'fled'
            self._show_story_popup('exit_without_stone', STATE_DEAD)

    def _on_game_over(self, leave_bones: bool = True, victory: bool = False):
        """Delete save file on any game-ending event (permadeath).
        A character who DIED leaves a bones file so a ghost can haunt a
        future run; one who fled, won, or fell on a side floor (the Cow
        Level, the Zombie Stage) does not.
        The high score is written here too, once, the moment the run ends.
        A run ends once: a second call does nothing."""
        if getattr(self, '_run_over', False):
            return
        from save_system import delete_save
        from bones import save_bones
        from boss_levels import is_side_floor
        # Nothing saves this run again: closing the window from the ending
        # popup (the state is the popup's, not "dead") used to write the save
        # back, so a fled or victorious hero could be resumed.
        self._run_over = True
        _reason = getattr(self, 'defeat_reason', 'died')
        # (Floor 100 never loads bones: a file written there only held one
        # of the three bones slots until newer deaths pushed it out.)
        if leave_bones and _reason in ('died', 'starved') \
                and not is_side_floor(self.dungeon_level) and self.dungeon_level != 100:
            save_bones(self.player_name, self.dungeon_level, _reason,
                       self.player, getattr(self, 'player_gold', 0))
        delete_save(self.player_name)
        self._record_high_score(victory)
        self._seeker_run_end(victory)
        _snd.play('death')

    def _record_high_score(self, victory: bool = False):
        """Write this run to the high-score table, once. It used to be written
        by the death and victory screens' drawing code, so a run that ended
        without that screen being drawn (Save & Exit during a fight's
        question, the window closed on the ending) kept no score."""
        if getattr(self, '_score_saved', False):
            return
        self._score_saved = True
        if (getattr(self, 'secret_build', None) or {}).get('_joke'):
            return                      # a joke build keeps no score
        try:
            from highscore_system import add_score
            score = self._calc_score()
            grade, _col = self._get_grade(score)
            import treasure as _tr
            import family_lore as _fl
            add_score(getattr(self, 'player_name', None) or 'Hero', score, grade,
                      self.level_mgr.max_level_reached,
                      self.level_mgr.monsters_killed,
                      self.turn_count, victory=victory,
                      treasure=_tr.carried_value(self.player),
                      title=((_fl.data().get('loremaster') or {}).get('title', 'Loremaster')
                             if _fl.is_loremaster(self.player) else ''))
        except Exception:
            try:
                from game_log import log_error
                log_error("high score could not be recorded")
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def _calc_score(self) -> int:
        has_stone = any(
            isinstance(i, Artifact) and i.id in ('philosophers_stone',
                                                   'complete_tablet_of_second_death')
            for i in self.player.inventory
        )
        return (
            self.turn_count * 10
            + self.level_mgr.max_level_reached * 1000
            + self.level_mgr.monsters_killed * 100
            + (50000 if has_stone else 0)
            # Killing Death is the hardest thing in the game and scored nothing.
            + (50000 if getattr(self, '_secret_victory', False) else 0)
            # The treasure carried out (or on the body): its true value, a
            # point a gold (treasure.SCORE_PER_GOLD). Coin does not score: it
            # is for spending, and too heavy to hoard (Brandon's D2).
            + self._treasure_score()
        )

    def _treasure_score(self) -> int:
        try:
            import treasure
            return treasure.score_points(self.player)
        except Exception:
            return 0

    def _get_grade(self, score: int) -> tuple[str, tuple]:
        """Return (letter_grade, color) based on final score."""
        if score >= 200_000:
            return 'S',  (255, 230,  80)
        if score >= 100_000:
            return 'A+', (220, 200,  60)
        if score >=  60_000:
            return 'A',  (200, 180,  50)
        if score >=  30_000:
            return 'B+', (140, 220, 140)
        if score >=  15_000:
            return 'B',  (100, 190, 100)
        if score >=   7_000:
            return 'C',  (120, 160, 220)
        if score >=   3_000:
            return 'D',  (180, 140,  80)
        return 'F', (180, 60, 60)

    # ------------------------------------------------------------------
    # Turn bookkeeping
    # ------------------------------------------------------------------

    def _autosave(self, reason: str = ''):
        """Best-effort in-play save so progress survives an ABRUPT termination
        (spurious QUIT, hard-kill, OOM, power loss). Normal play otherwise only
        persisted at a clean exit, so any non-clean close reverted the player to
        wherever they loaded from. Never raises; logs OK/FAILED so a 'didn't
        save' report is diagnosable from ERROR_LOG.txt."""
        self._seeker_flush()          # the Seeker's counters, whatever the run's state
        if getattr(self, 'state', None) in (STATE_DEAD, STATE_VICTORY) \
                or getattr(self, '_run_over', False):
            return
        try:
            from save_system import save_game
            ok = save_game(self)
            if not ok and not getattr(self, '_autosave_warned', False):
                self._autosave_warned = True
                try:
                    self.add_message("The game could not save just now. Keep playing; it will "
                                     "try again. (Details are in the error log.)", 'danger')
                except Exception:
                    pass
            try:
                from game_log import log_info
                log_info(f"autosave[{reason}] {'OK' if ok else 'FAILED'} "
                         f"floor={getattr(self, 'dungeon_level', '?')} "
                         f"turn={getattr(self, 'turn_count', '?')}")
            except Exception:
                pass
        except Exception as e:
            try:
                from game_log import log_error
                log_error(f"autosave[{reason}] raised: {e}")
            except Exception:
                pass

    _ONCE_A_FLOOR_GAME = ('_first_hit_used', '_death_save_used', '_quiz_reroll_used', '_tarnhelm_used')
    _ONCE_A_FLOOR_PLAYER = ('_elder_blood_escape_used', '_hrunting_save_used',
                            '_death_save_used_this_floor', '_seven_league_used_this_floor',
                            '_gold_offering_used_this_floor', '_eluned_auto_invis_used',
                            '_hypatia_protected_used', '_gorgoneion_used_this_floor',
                            '_fallen_cover_used',
                            # the Ring of Mastery's daimonion: its stops a floor
                            '_daimonion_used')

    def _once_a_floor_state(self) -> dict:
        p = self.player
        return {
            'game': {k: getattr(self, k, False) for k in self._ONCE_A_FLOOR_GAME},
            'player': {k: getattr(p, k, False) for k in self._ONCE_A_FLOOR_PLAYER},
            'armor': dict(getattr(p, '_armor_proc_charges', None) or {}),
            'chain': dict(getattr(p, '_chain_passive_charges', None) or {}),
        }

    def _restore_once_a_floor_state(self, held: dict) -> None:
        p = self.player
        for k, v in held['game'].items():
            setattr(self, k, v)
        for k, v in held['player'].items():
            setattr(p, k, v)
        p._armor_proc_charges = dict(held['armor'])
        p._chain_passive_charges = dict(held['chain'])

    def _reachable_tiles(self, sx: int, sy: int, through=()) -> set:
        """Every tile that can be walked to from (sx, sy), going through
        doors (secret ones too: they can be found) and through any tile in
        `through` (a sealed shrine door the quest will open).

        Four ways only, as the hero walks (the arrow keys): the flood used
        to step diagonally, so a quest piece behind a corner, or a teleport
        landing, counted as reachable when no walk led there."""
        from dungeon import DOOR, SECRET_DOOR
        d = self.dungeon
        through = set(through or ())
        seen = {(sx, sy)}
        stack = [(sx, sy)]
        while stack:
            x, y = stack.pop()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) in seen or not d.in_bounds(nx, ny):
                    continue
                if (d.is_walkable(nx, ny) or d.tiles[ny][nx] in (DOOR, SECRET_DOOR)
                        or (nx, ny) in through):
                    seen.add((nx, ny))
                    stack.append((nx, ny))
        return seen

    @staticmethod
    def _arrival_tile(dungeon, enter_from_top: bool) -> tuple:
        """Where the hero stands on arriving: on the stair he came through.

        The first room's centre is the up stair on an ordinary floor, but a
        hand-built boss floor (40, 60, 80) keeps its stair at the hall's
        edge, and the hero arrived two tiles away from it."""
        x, y = dungeon.rooms[0].center if enter_from_top else dungeon.rooms[-1].center
        want = STAIRS_UP if enter_from_top else STAIRS_DOWN
        if dungeon.in_bounds(x, y) and dungeon.tiles[y][x] == want:
            return x, y
        stairs = [(sx, sy) for sy in range(dungeon.height) for sx in range(dungeon.width)
                  if dungeon.tiles[sy][sx] == want]
        if stairs:
            return min(stairs, key=lambda t: abs(t[0] - x) + abs(t[1] - y))
        return x, y

    def _sealed_shrine_doors(self) -> set:
        """The doors of the sealed quest shrines (Ariadne, Athena, Odin) that
        are still shut. They open by quest, so what lies behind them is in
        reach as far as the run is concerned and must stay where it is."""
        from dungeon import WALL
        d = self.dungeon
        out = set()
        for attr in ('ariadne_shrine_door', 'athena_shrine_door', 'odin_shrine_door'):
            pos = getattr(d, attr, None)
            if pos and d.in_bounds(*pos) and d.tiles[pos[1]][pos[0]] == WALL:
                out.add(tuple(pos))
        return out

    # Quest and secret-ending pieces that are not artifacts by class: the
    # Broken Gram (a weapon), the encounter trigger items, the carrot, the
    # duck, and the deep-lore pieces of the secret ending.
    _QUEST_PIECE_IDS = frozenset((
        'broken_gram', 'sigurds_shovel', 'silverlight_pendant', 'oathkeeper_sword', 'lionheart_shield',
        'magic_dungeon_carrot', 'duck_of_doom',
        'abyssal_shimmer', 'philosophers_wrench', 'scroll_lake_of_fire',
        'tablet_of_second_death', 'complete_tablet_of_second_death', 'death_bane',
        # the side-quest pieces a later encounter asks for (trigger items)
        'lions_thorn', 'cuthberts_gospel', 'sealed_dispatch',
        # promises carried from the story encounters (an oath keeps on them)
        'book_of_thoth', 'brennans_sword', 'wats_oil_flask', 'olifant',
        # the horns of legend, each from its own story path (horns.py)
        'robin_hoods_horn', 'arthurs_bugle', 'gjallarhorn',
    ))

    @staticmethod
    def _needed_to_finish(thing) -> bool:
        """A creature or object the run cannot be completed, or a quest
        cannot be done, without reaching."""
        tags = set(getattr(thing, 'tags', None) or ())
        tre = getattr(thing, 'treasure', None) or {}
        kind = str(getattr(thing, 'kind', '') or getattr(thing, 'id', '') or '')
        return bool(
            tags & {'boss', 'legendary'}
            or (isinstance(tre, dict) and (tre.get('boss_scroll_id') or tre.get('unique_drop_id')))
            or kind.startswith(('seal_demon', 'mystery_altar_', 'mystery_key_'))
            or kind == 'merchant_npc'
            or getattr(thing, '_npc_encounter_tag', None) or getattr(thing, '_flavor_encounter_tag', None)
            or getattr(thing, '_is_unicorn', False)
            or getattr(thing, '_is_abandoned_emberpup', False)
            or getattr(thing, '_is_mooble', False)
            or getattr(thing, '_bococho_role', None)
            or getattr(thing, 'is_escort', False)
            or getattr(thing, 'plot_locked', False)
            or getattr(thing, 'id', None) in Game._QUEST_PIECE_IDS
            or getattr(thing, 'item_class', '') in ('artifact', 'merchant')
            or type(thing).__name__ in ('Artifact', 'MysteryAltar', 'MysteryKeyItem', 'MerchantNPC'))

    def _bring_within_reach(self):
        """Nothing the run needs, and no loot, may sit where the player cannot
        walk.

        A pool floods the ring of a room and leaves its middle an island; a
        lava river or a swamp can cut a region off. About one floor in six
        had such a pocket, and a seal keeper stood in one about once in nine
        runs: its stair then stayed sealed for good. Mystery shrines, their
        keys, the trader and quest pieces were stranded the same way."""
        walk = self._reachable_tiles(self.player.x, self.player.y)
        # A sealed quest shrine opens by quest: its prize is not stranded
        # (Ariadne's Thread used to be lifted out of its shrine every run).
        _doors = self._sealed_shrine_doors()
        reach = (self._reachable_tiles(self.player.x, self.player.y, through=_doors)
                 if _doors else walk)
        from geom import all_occupied_tiles, occupied_tiles
        taken = set(all_occupied_tiles(self.monsters))
        from escort_system import occupants as _occupants
        taken |= _occupants(self)             # the hero, pets and escorts
        # A trader's blanket and a shrine are places: nothing is moved onto
        # one (round 3: loot moved within reach lay under Old Mags' stall).
        places = {(g.x, g.y) for g in self.ground_items if getattr(g, 'not_pickable', False)}
        free = [t for t in walk if self.dungeon.is_walkable(*t)
                and t not in taken and t not in places]
        if not free:
            return
        # A thing moved within reach is laid as the floor's own loot is
        # (dungeon._place_one): on plain floor, one thing to a tile, never on
        # a stair, an altar or a fountain that hides it. Any free tile only
        # when no such spot is left in reach.
        held = {(g.x, g.y) for g in self.ground_items}
        spots = [t for t in free if lays_loot(self.dungeon, t[0], t[1], held)]
        import random as _r
        rng = _r.Random(self.dungeon_level * 7919 + len(reach))

        def _take(t):
            for pool in (free, spots):
                if t in pool:
                    pool.remove(t)

        def nearest(x, y, pool=None):
            pool = pool if pool is not None else free
            best = min(pool, key=lambda t: (abs(t[0] - x) + abs(t[1] - y), rng.random()))
            _take(best)
            return best

        def lay(it):
            it.x, it.y = nearest(it.x, it.y, spots or free)

        for m in self.monsters:
            if not (getattr(m, 'alive', False) and self._needed_to_finish(m) and free):
                continue
            fw, fh = tuple(getattr(m, 'footprint', (1, 1)))
            if (fw, fh) == (1, 1):
                if (m.x, m.y) not in reach:
                    m.x, m.y = nearest(m.x, m.y)
                continue
            # A 2x2 legendary in a pocket: the nearest anchor whose whole
            # body fits on free tiles the hero can walk to.
            if any(t in reach for t in occupied_tiles(m)):
                continue
            _free = set(free)
            fits = [t for t in free
                    if all((t[0] + dx, t[1] + dy) in _free
                           for dx in range(fw) for dy in range(fh))]
            if fits:
                ax, ay = min(fits, key=lambda t: (abs(t[0] - m.x) + abs(t[1] - m.y), rng.random()))
                m.x, m.y = ax, ay
                for dx in range(fw):
                    for dy in range(fh):
                        _take((ax + dx, ay + dy))
        for it in self.ground_items:
            if (it.x, it.y) not in reach and self._needed_to_finish(it) and free:
                lay(it)
        # Then the ordinary loot (food, gold, chests, gear): water, lava or a
        # swamp cut it off on 5% of the early floors and about 20% of the deep
        # ones (Brandon, 2026-11-06: "move it within reach"). After the
        # needed things, so those get the nearest tiles.
        for it in self.ground_items:
            if ((it.x, it.y) not in reach and not getattr(it, 'not_pickable', False)
                    and free):
                lay(it)

    def _settle_monsters(self):
        """Move any monster that begins a floor on a tile it cannot have: on
        top of another creature, or on water, lava or rock. The extra packs
        of a den, zoo, graveyard or barracks were placed without sight of the
        monsters already there, and pools are carved after monsters are set
        down (about one floor in twenty had a stacked pair)."""
        from geom import all_occupied_tiles, occupied_tiles
        from escort_system import occupants as _occupants
        taken = _occupants(self)              # the hero, pets and escorts
        for m in self.monsters:
            if not getattr(m, 'alive', False):
                continue
            mine = list(occupied_tiles(m))
            ok = all(self.dungeon.in_bounds(x, y) and self.dungeon.is_walkable(x, y)
                     and (x, y) not in taken for x, y in mine)
            if not ok and tuple(getattr(m, 'footprint', (1, 1))) == (1, 1):
                spot = None
                for r in range(1, 9):
                    ring = [(m.x + dx, m.y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                            if max(abs(dx), abs(dy)) == r]
                    ring = [(x, y) for x, y in ring if self.dungeon.in_bounds(x, y)
                            and self.dungeon.is_walkable(x, y) and (x, y) not in taken]
                    if ring:
                        spot = ring[0]
                        break
                if spot is not None:
                    m.x, m.y = spot
                    mine = [spot]
            elif not ok:
                # A 2x2 body: the nearest anchor where the whole footprint
                # is open floor, clear of every other body (MNK-04: the hero
                # began a floor under a Gashadokuro).
                fw, fh = tuple(getattr(m, 'footprint', (1, 1)))
                others = set(all_occupied_tiles([o for o in self.monsters
                                                 if o is not m and getattr(o, 'alive', False)]))

                def _fits(ax, ay):
                    return all(self.dungeon.in_bounds(ax + i, ay + j)
                               and self.dungeon.is_walkable(ax + i, ay + j)
                               and (ax + i, ay + j) not in taken
                               and (ax + i, ay + j) not in others
                               for i in range(fw) for j in range(fh))
                for r in range(1, 9):
                    ring = [(m.x + dx, m.y + dy) for dy in range(-r, r + 1) for dx in range(-r, r + 1)
                            if max(abs(dx), abs(dy)) == r and _fits(m.x + dx, m.y + dy)]
                    if ring:
                        m.x, m.y = ring[0]
                        mine = list(occupied_tiles(m))
                        break
            taken.update(mine)
        # A false down stair (the Hellmouth) never blocks the way to the real
        # one, and moves or leaves if it would (src/false_stairs.py).
        import false_stairs
        false_stairs.seat(self.dungeon, self.monsters)
        # ... and no loot lies under water or lava (pools are carved after
        # items are set down: about one item every 25 floors). It is laid on
        # the nearest plain floor with nothing on it, as the floor's own loot
        # is (never on a stair, an altar, or a trader's blanket).
        _wet = [_it for _it in self.ground_items
                if self.dungeon.in_bounds(_it.x, _it.y) and not self.dungeon.is_walkable(_it.x, _it.y)
                and not getattr(_it, 'not_pickable', False)]
        if _wet:
            _held = {(g.x, g.y) for g in self.ground_items}
            _lie = [(x, y) for y in range(self.dungeon.height) for x in range(self.dungeon.width)
                    if self.dungeon.is_walkable(x, y)]
            _plain = [t for t in _lie if lays_loot(self.dungeon, t[0], t[1], _held)]
            for _it in _wet:
                _pool = _plain or _lie
                if not _pool:
                    break
                _it.x, _it.y = min(_pool, key=lambda t: abs(t[0] - _it.x) + abs(t[1] - _it.y))
                if (_it.x, _it.y) in _plain:
                    _plain.remove((_it.x, _it.y))
        try:
            self._bring_within_reach()
        except Exception as e:
            # Never silent: a quest piece left out of reach is a lost run.
            try:
                from game_log import log_error
                log_error(f"_bring_within_reach raised: {e!r}")
            except Exception:
                pass

    def _reap_unnoticed_kills(self):
        """Anything that died without its death being handled is handled
        now. Three effects (a thrown drain potion, Power Word Kill's stagger
        on a named foe, the wonder wand's fire burst) killed without telling
        the game: a boss ended that way left no Stone, no broken seal, no
        gift and no stair."""
        for m in list(self.monsters):
            if getattr(m, 'alive', True) or getattr(m, '_kill_handled', False):
                continue
            # A creature that LEFT is not a kill. Encounter NPCs, the unicorn
            # and the Heavenly Host are taken off the floor by clearing
            # `alive` with their health untouched; reaping those printed "The
            # Lost Girl is slain!", dropped her corpse and counted a kill.
            if (getattr(m, 'hp', 0) > 0 or getattr(m, 'is_allied', False)
                    or getattr(m, '_npc_encounter_tag', None)
                    or getattr(m, '_flavor_encounter_tag', None)
                    or getattr(m, '_is_unicorn', False)):
                m._kill_handled = True
                continue
            if True:
                try:
                    self._on_monster_killed(m)
                except Exception:
                    from game_log import log_error
                    log_error(f"main._reap_unnoticed_kills: kill handling for "
                              f"{getattr(m, 'id', m)!r} failed")
                    m._kill_handled = True

    def _fov_follows(self, was: tuple) -> tuple:
        """The view goes with a hero this turn moved, whatever moved him (a
        drag, a pull, a lift): his tile was ``was``. Returns his tile now."""
        at = (self.player.x, self.player.y)
        if at != was:
            self._refresh_fov()
        return at

    def _advance_turn(self):
        self.player._combat_game_ref = self      # so a death check anywhere can reach the wards
        self._say_springs()                # lurkers the action's blows gave away
        self._reap_unnoticed_kills()
        if self.__dict__.get('_run_over') and self.player.hp <= 0:
            self.state = STATE_DEAD          # the action itself ended the run (a burst): no turn follows
            return
        _hero_at = (self.player.x, self.player.y)
        self._say_veil_slip()              # a wand, a spell or a throw slipped the ring's veil
        # A foe a blow made yield that no attack's on_complete has told yet.
        for _m in list(self.monsters or ()):
            if _m.__dict__.get('_yield_pending'):
                self._family_yield(_m)
        # Creatures struck the wrong way split (src/splitting.py): the new
        # bodies are set down here, whatever dealt the blow.
        splitting.spawn_pending(self)
        self._family_drain()               # the hero's family techniques his action used
        self._black_knight_tick()          # what the action did to him: one limb at most
        habits_mod.close_action(self)      # his action's blows and shots (src/habits.py, AI-2)
        self.turn_count += 1
        # Hungry, Weak and Starving follow the belly whatever moved it (a
        # prayer's or a wish's full SP, a famine demon's drain, the stair's
        # rest: src/hunger.py). Only the hunger tick asked before, so a hero
        # a prayer filled stayed Starving, Strength -2, until he walked.
        import hunger as _hunger
        for _ln in _hunger.sync(self.player):
            self.add_message(_ln, 'danger' if self.player.sp <= 0 else 'warning')
        # Slowed, or far enough turned to stone: read now, for a slowing
        # that runs out on this action slowed it all the same.
        import effect_rules as _effect_rules
        _moves_slow = _effect_rules.moves_slow(self.player)
        # A hit that met a weakness or a resistance this action: one line for
        # each, Pokemon style (affinity.py, data/affinity_lines.json).
        self._say_affinity_lines()
        # A coating's rider refused or its last blow spent (coatings.py).
        self._say_arsenal_lines()
        # What the 2026-11-19 kinds' powers did this turn (lore_powers.py).
        self._lore_powers_say()
        # The torch or lantern in the off hand burns a turn (game_lights.py).
        self._light_tick()
        # A Ring of Invisibility's veil settles after its quiet turns (rings.py).
        import rings as _rings
        _veil = _rings.tick(self.player)
        if _veil:
            self.add_message(_veil, 'info')
        # Philosophy tier mastery: the tier traits this run has earned, and
        # anything of a mastered tier that reached the pack by another road
        # (bought, looted, given) is named.
        self._philosophy_mastery_check()
        self._mastery_identify_carried()
        # A kind learnt by use (drunk, read, zapped, thrown) fully identifies
        # every copy: same-blessing stacks of it in the pack join up.
        self._merge_newly_known_stacks()
        if int(getattr(self.player, '_huginn_muninn_remaining', 0) or 0) > 0:
            self.player._huginn_muninn_remaining -= 1
        # Periodic in-play autosave (every 50 turns) so an abrupt close costs at
        # most ~50 turns instead of the whole session. A floor is ~200-400 turns.
        if self.turn_count % 50 == 0:
            self._autosave('turn')
        # Engine wave 3 per-turn resets:
        # Zireael's extra_action_after_kill — one bonus haste per turn,
        # not per kill.
        self.player._zireael_used_this_turn = False
        # Meleager's Boar-Spear: revealed-tag-marker decay.
        _rt = int(getattr(self.player, '_revealed_tag_turns_left', 0) or 0)
        if _rt > 0:
            _rt -= 1
            self.player._revealed_tag_turns_left = _rt
            if _rt == 0:
                self.player._revealed_tag_ids = set()
        # Cadmus / Vel / Shamshir summoned temp pets (engine wave 4): tick
        # their _temp_duration; expire when it reaches zero.
        if getattr(self, 'pets', None):
            for _p in list(self.pets):
                _td = int(getattr(_p, '_temp_duration', -1) or -1)
                if _td > 0:
                    _td -= 1
                    _p._temp_duration = _td
                    if _td == 0 and getattr(_p, 'alive', False):
                        _p.alive = False
                        self.add_message(
                            f"The {_p.name} fades away — its time is spent.",
                            'info')

        # v2.15.1: passive_death_save_bonus roll succeeded on death.
        if getattr(self.player, '_death_save_triggered', False):
            self.player._death_save_triggered = False
            self.add_message(
                "You should have died -- but a distant power pulls you back. "
                "You stagger to your feet, barely alive.", 'success')
            self._chron('loss', "Died, and an unknown power sent me back. Its favour is spent.")

        # Rand's Heart: show dramatic message if death was just prevented
        if getattr(self.player, '_rands_heart_triggered', False):
            self.player._rands_heart_triggered = False
            self.add_message(
                "Rand's Heart BURSTS with blinding protective light!", 'success')
            self.add_message(
                "A lover's promise shields you from death! "
                "Your wounds close, your mind clears, your strength returns!", 'success')
            self.add_message(
                "The silver locket crumbles to dust, its promise fulfilled.", 'info')
            self._chron('loss', "Died, and Rand's Heart pulled me back. The locket is dust. No second chance.")

        qs = getattr(self, 'quirk_system', None)
        if qs and self.player:
            qs.on_turn()
            qs.tick_powers()

        # Decrement prayer cooldown
        if self.player.prayer_cooldown > 0:
            self.player.prayer_cooldown -= 1

        # Decrement recall lore cooldown
        if self.player.recall_lore_cooldown > 0:
            self.player.recall_lore_cooldown -= 1

        # Abaddon holy fire: the turns his ward stays burned away
        if self.abaddon_resist_removed_turns > 0:
            self.abaddon_resist_removed_turns -= 1
            if self.abaddon_resist_removed_turns == 0:
                abaddon = next((m for m in self.monsters
                                if m.alive and m.kind == 'abaddon_destroyer'), None)
                if abaddon:
                    self._restore_abaddon_guard(abaddon)
                    self.add_message(
                        "The holy fire gutters out. The dark closes round the "
                        "Destroyer again.", 'danger')

        # Decrement hack reality cooldown
        if self.player.hack_reality_cooldown > 0:
            self.player.hack_reality_cooldown -= 1

        # Tick hero-special cooldowns
        for sid in list(getattr(self.player, 'hero_special_cooldowns', {})):
            self.player.hero_special_cooldowns[sid] -= 1
            if self.player.hero_special_cooldowns[sid] <= 0:
                del self.player.hero_special_cooldowns[sid]

        # Elder Blood escape: triggered by player.take_damage when HP <25%; teleports.
        if self.player.status_effects.pop('_pending_elder_escape', 0):
            self.add_message(
                "Elder Blood ignites! Space buckles around you...", 'success')
            self._teleport_player()
        # Chain-equip passive: free_escape_once_per_floor — same trigger, distinct slot.
        if self.player.status_effects.pop('_pending_chain_escape', 0):
            self.add_message(
                "Winged Sandals flare! You leap clear of danger!", 'success')
            self._teleport_player()

        # Tick monster status effects (DOT damage, duration expiry)
        for m in self.monsters:
            if m.alive:
                m.tick_effects()
                if not m.alive:
                    # A wound's last tick: what its death sets off is no
                    # blow of the hero's (`_damage_by`; a burst, src/game_behaviour.py).
                    _by = getattr(self, '_damage_by', 'hero')
                    self._damage_by = 'status'
                    try:
                        self._on_monster_killed(m)
                    finally:
                        self._damage_by = _by
                    from monster import pronouns as _prn
                    self.add_message(f"{the_name(m)} succumbs to {_prn(m)[2]} wounds!", 'combat')

        # Duck of Doom: advance the 10,000-turn worn-on-head counter and
        # trigger hatch on completion.
        self._duck_of_doom_tick()

        # Tick all player status effects
        effect_msgs = self.player.tick_effects()
        for text, mtype in effect_msgs:
            if text == '_teleport':
                self._teleport_player()
            elif text == '_petrify_death':
                # A killing blow like any other: the wards against death
                # answer it (Player.is_dead).
                self.player.hp = 0
                if not self.player.is_dead():
                    import effect_rules
                    self.add_message(effect_rules.line('stone_saved'), 'success')
                    continue
                self.defeat_reason = 'died'
                self._on_game_over()
                self.state = STATE_DEAD
                self.add_message("You have turned completely to stone!", 'danger')
            elif text.startswith('_disease_drain:'):
                # Wire the Paracelsus quirk: disease draining stats counts.
                try:
                    _, _drain_stat, _drain_amt = text.split(':')
                    _qs_disease = getattr(self, 'quirk_system', None)
                    if _qs_disease:
                        _qs_disease.on_disease_drain(_drain_stat, int(_drain_amt))
                except (ValueError, AttributeError):
                    pass
            else:
                self.add_message(text, mtype)

        # Status-effect damage (poison, bleeding, strangulation, doomed) can
        # reduce HP to 0 — must trigger death. Previously only _petrify_death
        # was caught here, so a player poisoned to 0 HP kept walking.
        if self.state != STATE_DEAD and self.player.is_dead():
            self.defeat_reason = 'died'
            self._on_game_over()
            self.state = STATE_DEAD
            # Distinguish cause for the death-screen tone
            if self.player.has_effect('poisoned'):
                self.add_message("The poison stops your heart. You collapse.", 'danger')
            elif self.player.has_effect('bleeding'):
                self.add_message("You bleed out. The dungeon is silent.", 'danger')
            elif self.player.has_effect('strangulation'):
                self.add_message("The strangling grip closes — you cannot breathe.", 'danger')
            elif self.player.has_effect('doomed'):
                self.add_message("The doom curse takes its toll. You fall.", 'danger')
            else:
                self.add_message("You have died! Press Esc to return to the title.", 'danger')

        if self.state == STATE_DEAD:
            return

        # Phasing safety net: if phasing expired this tick and the player
        # is standing on a non-walkable tile (wall), bump them to the
        # nearest walkable neighbor so movement isn't soft-locked. Floor
        # tiles always cover this — only triggers on the rare wall-stand.
        if (not self.player.has_effect('phasing')
                and not self.player.has_effect('levitating')     # held over water or lava
                and self.dungeon.in_bounds(self.player.x, self.player.y)
                and not self.dungeon.is_walkable(self.player.x, self.player.y)):
            # The nearest open tile, however far: the search stopped two
            # tiles out, and a player four steps into rock stayed there.
            _px, _py = self.player.x, self.player.y
            _spots = [(x, y) for y in range(self.dungeon.height) for x in range(self.dungeon.width)
                      if self.dungeon.is_walkable(x, y)
                      and monster_at_tile(self.monsters, x, y) is None]
            if _spots:
                self.player.x, self.player.y = min(
                    _spots, key=lambda t: max(abs(t[0] - _px), abs(t[1] - _py)))
                self._hero_left_tile()
                self.add_message(
                    "You feel solid again — the wall pushes you back into open space.",
                    'info')

        # Warning: alert for nearby monsters
        self._do_warning()
        # Shep's Hackles Up: he growls at a new unseen threat near the hero
        self._do_pet_growl()
        # Searching: auto-reveal adjacent tiles
        self._do_searching()
        # Passive PER-based secret door detection
        self._do_passive_search()
        # Passive PER-based trap detection
        self._do_passive_trap_detection()
        # Unicorn NPC state machine tick
        self._tick_unicorn()
        # Passive PER-based ambush detection
        self._do_passive_ambush_detection()
        # Eye of Horus: passive HP regen every N turns.
        for _acc in self.player.equipped_accessories:
            _pr = getattr(_acc, 'passive_regen', 0)
            _pri = getattr(_acc, 'passive_regen_interval', 5)
            if _pr > 0 and self.turn_count % _pri == 0:
                if self.player.hp < self.player.max_hp:
                    self.player.hp = min(self.player.max_hp, self.player.hp + _pr)

        # Charybdis pull-on-hit: when a pulling monster's strike landed
        # this turn (set on player by monster.attack via pull_chance), drag
        # the player 1 tile toward the monster, blocked by walls. Single
        # tile is enough to feel like a grappler proc without softlocking.
        _pull_xy = getattr(self.player, '_pending_pull_toward', None)
        if _pull_xy is not None:
            self.player._pending_pull_toward = None
            try:
                _mx, _my = int(_pull_xy[0]), int(_pull_xy[1])
                dx = 1 if _mx > self.player.x else (-1 if _mx < self.player.x else 0)
                dy = 1 if _my > self.player.y else (-1 if _my < self.player.y else 0)
                _nx, _ny = self.player.x + dx, self.player.y + dy
                if self.dungeon.in_bounds(_nx, _ny) and \
                        self.dungeon.is_walkable(_nx, _ny) and \
                        not any(m.alive and m.x == _nx and m.y == _ny
                                for m in self.monsters):
                    self.player.x, self.player.y = _nx, _ny
                    self._hero_left_tile()
            except (TypeError, ValueError, AttributeError):
                pass
        # A giant's blow threw the hero back (src/shove.py, AI-1).
        self._ai_resolve_shove()

        # Brisingamen (tears_of_freya): a single gold piece drips from the
        # amulet on each tick interval while equipped. Lore: "Freya wore it
        # in battle and her tears became gold." Tiny per-tick value over a
        # peak-floor-65+ item rewards long runs without spiking economy.
        for _acc in self.player.equipped_accessories:
            if getattr(_acc, 'tears_of_freya', False):
                _tg = int(getattr(_acc, 'tears_of_freya_gold', 1) or 1)
                _ti = max(1, int(getattr(_acc, 'tears_of_freya_interval', 1) or 1))
                if _tg > 0 and self.turn_count % _ti == 0:
                    # (This wrote `player.gold`, which does not exist, and
                    # raised an error while the amulet was worn.) The tears
                    # are worth a little more the deeper they fall.
                    # Coins weigh (treasure.py): a tear that will not fit in
                    # the purse is lost in the dust, not left as a trail of
                    # one-coin piles behind a fully laden hero.
                    _tear = min(_tg * max(1, self.dungeon_level // 20), self.player.coin_room())
                    if _tear > 0:
                        self._gain_gold(_tear, quiet=True)
                break  # only first tears_of_freya amulet ticks (no stacking)

        # Coat of Cú Chulainn: berserk trigger at low HP, HP cost while active.
        # STR refund + expiry message are handled by status_effects.tick_all
        # so we don't need to manually re-trigger or refund here.
        _berserk_armor = next(
            (a for a in self.player.armor_slots
             if a and getattr(a, 'berserk_trigger', False)),
            None
        )
        if _berserk_armor:
            if not self.player.has_effect('berserk'):
                _bpct = _berserk_armor.berserk_hp_threshold
                if self.player.hp > 0 and self.player.hp / max(1, self.player.max_hp) <= _bpct:
                    self.player.STR += _berserk_armor.berserk_str_bonus
                    self.player._berserk_str_bonus = _berserk_armor.berserk_str_bonus
                    self.player.add_effect('berserk', _berserk_armor.berserk_duration)
                    self.add_message("The ríastrad takes hold! Your body warps with primal fury!", 'combat')
            else:
                # HP cost per turn while berserk is active
                self.player.hp = max(1, self.player.hp - _berserk_armor.berserk_hp_cost)

        # Seal of Solomon: pacify nearby monsters
        for _acc in self.player.equipped_accessories:
            if getattr(_acc, 'pacify_chance', 0) > 0:
                import holds
                for m in holds.strikable(self.player, self.monsters):
                    if m.alive and abs(m.x - self.player.x) <= 2 and abs(m.y - self.player.y) <= 2:
                        # Two turns (one was ticked off before the monster
                        # ever lost an action, so the ring did nothing), and
                        # never a named foe. Through Monster.hold, as the Lyre
                        # and the Hand of Glory: what by nature cannot be held
                        # (status_immune) is not held. It was written straight
                        # in, and held the golem and the ooze as well.
                        if not m._is_named_foe() and random.random() < _acc.pacify_chance:
                            m.hold('paralyzed', 2)

        # Clairvoyant: reveal tiles within 10-tile radius each turn.
        if self.player.has_effect('clairvoyant'):
            px, py = self.player.x, self.player.y
            radius = 10
            for cy in range(max(0, py - radius), min(self.dungeon.height, py + radius + 1)):
                for cx in range(max(0, px - radius), min(self.dungeon.width, px + radius + 1)):
                    if abs(cx - px) + abs(cy - py) <= radius:
                        self.dungeon.explored.add((cx, cy))

        # ----- Engine wave 5: armor-proc terrain caches (per-turn) -----
        # Used by player.get_ac() for cannae_encirclement / boundary_guardian /
        # guerrilla_terrain / paradise_water. Also drives thors_step + the
        # weave_and_unweave regen-boost flag below.
        try:
            from armor_procs import player_has_armor_proc as _pap_t
            _has_cannae = _pap_t(self.player, 'cannae_encirclement')
            _has_boundary = _pap_t(self.player, 'boundary_guardian')
            _has_guerrilla = _pap_t(self.player, 'guerrilla_terrain')
            _has_water = _pap_t(self.player, 'water_tile_ac_bonus') or \
                _pap_t(self.player, 'water_tile_regen_bonus')
            _has_thors = _pap_t(self.player, 'thors_step')
        except ImportError:
            _has_cannae = _has_boundary = _has_guerrilla = _has_water = _has_thors = False

        if _has_cannae:
            _adj = sum(1 for _mm in self.monsters
                       if getattr(_mm, 'alive', False)
                       and abs(_mm.x - self.player.x) <= 1
                       and abs(_mm.y - self.player.y) <= 1
                       and not (_mm.x == self.player.x and _mm.y == self.player.y))
            self.player._armor_proc_adj_enemies = _adj
        else:
            self.player._armor_proc_adj_enemies = 0

        if _has_guerrilla or _has_boundary:
            # Tile-context detection. Count walkable neighbors at orthogonals.
            _px, _py = self.player.x, self.player.y
            _open_dirs = 0
            for _dx, _dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                _nx, _ny = _px + _dx, _py + _dy
                if self.dungeon.in_bounds(_nx, _ny) and self.dungeon.is_walkable(_nx, _ny):
                    _open_dirs += 1
            # corridor: only 2 orthogonal walkable neighbors in a straight line.
            self.player._armor_proc_in_corridor = (_open_dirs <= 2 and _has_guerrilla)

            # near a door: any tile within 1 step that is a door.
            from dungeon import DOOR, SECRET_DOOR
            _near_door = False
            for _dx in (-1, 0, 1):
                for _dy in (-1, 0, 1):
                    _nx, _ny = _px + _dx, _py + _dy
                    if self.dungeon.in_bounds(_nx, _ny):
                        _t = self.dungeon.tiles[_ny][_nx]
                        if _t == DOOR or _t == SECRET_DOOR:
                            _near_door = True
                            break
                if _near_door:
                    break
            self.player._armor_proc_near_door = _near_door and _has_boundary
        else:
            self.player._armor_proc_in_corridor = False
            self.player._armor_proc_near_door = False

        if _has_water:
            try:
                from dungeon import WATER as _W_TILE
                from dungeon import FOUNTAIN as _F_TILE
                # On or beside water or a fountain. Water cannot be walked on,
                # so "standing on it" never once happened.
                _wet = False
                for _wy in range(self.player.y - 1, self.player.y + 2):
                    for _wx in range(self.player.x - 1, self.player.x + 2):
                        if self.dungeon.in_bounds(_wx, _wy) and \
                                self.dungeon.tiles[_wy][_wx] in (_W_TILE, _F_TILE):
                            _wet = True
                self.player._armor_proc_on_water = _wet
            except (ImportError, IndexError):
                self.player._armor_proc_on_water = False
        else:
            self.player._armor_proc_on_water = False

        # Boots of Thor (thors_step): per-turn chance to deal 1d6 lightning to
        # a random adjacent enemy. "Thor's working kit — the thunder came from
        # the work." Fires on movement turns and on stationary turns alike;
        # being adjacent to an enemy is the natural gate.
        if _has_thors:
            try:
                from armor_procs import proc_value
                _chance = float(proc_value(self.player, 'thors_step') or 0.0)
                if _chance > 0 and random.random() < _chance:
                    from game_combat import _is_bystander
                    import holds
                    import lore_powers
                    _adj_targets = [_mm for _mm in holds.strikable(self.player, self.monsters)
                                    if getattr(_mm, 'alive', False)
                                    and not _is_bystander(_mm)
                                    and not lore_powers.at_peace(_mm)   # (it goes off by itself)
                                    and abs(_mm.x - self.player.x) <= 1
                                    and abs(_mm.y - self.player.y) <= 1
                                    and not (_mm.x == self.player.x and _mm.y == self.player.y)]
                    if _adj_targets:
                        _t = random.choice(_adj_targets)
                        from floor_curve import wound as _wound
                        # A share of the creature's own health.
                        _dmg = _wound(ARC_SHARE, _t.max_hp, _t._is_named_foe())
                        _dmg = _t.take_damage(_dmg, 'lightning')     # what it really took
                        self.add_message(
                            f"Boots of Thor — lightning arcs into the {_t.name} for {_dmg}!",
                            'combat')
                        if not _t.alive:
                            self._on_monster_killed(_t)
            except ImportError:
                pass

        # Paradise water bonus regen — applied when player stands on water.
        if getattr(self.player, '_armor_proc_on_water', False):
            try:
                from armor_procs import proc_value
                _wreg = int(proc_value(self.player, 'water_tile_regen_bonus') or 0)
                if _wreg > 0 and self.player.hp < self.player.max_hp:
                    self.player.hp = min(self.player.max_hp, self.player.hp + _wreg)
            except ImportError:
                pass

        # Cloth of Penelope (weave_and_unweave): when below 25% HP, double the
        # per-turn regen rate. Sets a status_effects flag the HP-regen tick reads.
        try:
            from armor_procs import player_has_armor_proc as _pap_w
            if _pap_w(self.player, 'weave_and_unweave') and \
                    self.player.hp > 0 and self.player.max_hp > 0 and \
                    self.player.hp / self.player.max_hp < 0.25:
                self.player._weave_unweave_active = True
            else:
                self.player._weave_unweave_active = False
        except ImportError:
            self.player._weave_unweave_active = False

        # ----- Engine wave 6: small per-item armor + accessory procs -----
        # Orichalcum breastplate (atlantean_resonance): every N turns, gain 3t shielded.
        try:
            from armor_procs import proc_value as _pv_at
            _ar_period = int(_pv_at(self.player, 'atlantean_resonance') or 0)
            if _ar_period > 0 and self.turn_count % _ar_period == 0:
                self.player.add_effect('shielded', 3)
        except ImportError:
            pass

        # Ring of Hypatia (protected_when_surrounded): once/floor, 3+ adjacent
        # enemies => protected 3 turns.
        if not getattr(self.player, '_hypatia_protected_used', False):
            for _acc in self.player.equipped_accessories:
                if getattr(_acc, 'protected_when_surrounded', False):
                    _adj = sum(1 for _mm in self.monsters
                              if getattr(_mm, 'alive', False)
                              and abs(_mm.x - self.player.x) <= 1
                              and abs(_mm.y - self.player.y) <= 1
                              and not (_mm.x == self.player.x and _mm.y == self.player.y))
                    # (Spent only when the shield takes: see the Ring of Eluned.)
                    if _adj >= 3 and self.player.add_effect('shielded', 3):
                        self.player._hypatia_protected_used = True
                        self.add_message(
                            "Hypatia's ring shields you from the mob — shielded 3 turns!",
                            'success')
                        break

        # Ring of Eluned (auto_invisible_at_low_hp): once/floor, drop below 25% HP -> invisible 10t.
        # The floor's use is spent only when the veil takes: the ring's own
        # Invisible is permanent, so add_effect refused the 10 turns while
        # "Luned's ring veils you" was said and the use was gone.
        if not getattr(self.player, '_eluned_auto_invis_used', False) and \
                self.player.hp > 0 and self.player.max_hp > 0 and \
                self.player.hp / self.player.max_hp < 0.25:
            for _acc in self.player.equipped_accessories:
                if getattr(_acc, 'auto_invisible_at_low_hp', False):
                    if not self.player.add_effect('invisible', 10):
                        break
                    self.player._eluned_auto_invis_used = True
                    self.add_message(
                        "Luned's ring veils you from sight — invisible 10 turns!",
                        'success')
                    break

        # Hippolyta girdle (amazon_charge): track 3+ straight-line steps, set
        # a "next melee +50%" flag. Counter advances in input.py on each move.
        # Here we just expose the flag for combat to read.
        try:
            from armor_procs import player_has_armor_proc as _pap_ac
            if _pap_ac(self.player, 'amazon_charge') and \
                    int(getattr(self.player, '_straight_line_steps', 0)) >= 3:
                self.player._amazon_charge_armed = True
            # _straight_line_steps is reset by input.py whenever the player
            # turns; if they keep marching the counter grows.
        except ImportError:
            pass

        # ----- Rest-site mechanics: standing on altar tiles -----
        # Linothorax phalanx_recovery: extra HP regen rate at rest.
        # Achilles vambraces peace_at_the_forge: MP+SP regen at rest.
        # Mulan cloak disguise_at_camp: once-per-altar-visit full restore.
        try:
            from dungeon import ALTAR
            _on_altar_now = (
                self.dungeon.in_bounds(self.player.x, self.player.y)
                and self.dungeon.tiles[self.player.y][self.player.x] == ALTAR
            )
        except (ImportError, IndexError):
            _on_altar_now = False
        _was_on_altar = bool(getattr(self.player, '_was_on_altar', False))
        self.player._was_on_altar = _on_altar_now

        if _on_altar_now:
            try:
                from armor_procs import proc_value, player_has_armor_proc as _pap_r
                # phalanx_recovery: +N HP regen each turn at altar
                _pr = int(proc_value(self.player, 'phalanx_recovery') or 0)
                if _pr > 0 and self.player.hp < self.player.max_hp:
                    self.player.hp = min(self.player.max_hp, self.player.hp + _pr)
                # peace_at_the_forge: +N MP and SP each turn at altar
                _pf = int(proc_value(self.player, 'peace_at_the_forge') or 0)
                if _pf > 0:
                    if self.player.mp < self.player.max_mp:
                        self.player.mp = min(self.player.max_mp, self.player.mp + _pf)
                    if self.player.sp < self.player.max_sp:
                        self.player.sp = min(self.player.max_sp, self.player.sp + _pf)
                # disguise_at_camp: full restore once per altar visit
                # Once a floor: stepping off and on again was a full heal each time.
                if not _was_on_altar and __import__('armor_procs').consume_floor_charge(
                        self.player, 'disguise_at_camp'):
                    self.player.hp = self.player.max_hp
                    self.player.mp = self.player.max_mp
                    self.player.sp = self.player.max_sp
                    self.add_message(
                        "Mulan's cloak — you return home to yourself, fully restored.",
                        'success')
            except ImportError:
                pass

        # Speed (Player.get_speed, on the scale of a monster's speed: 10 is
        # ordinary; the defence model, 2026-11-16). Each action the hero
        # takes moves the world's clock on by 10/speed of a turn, and the
        # world (monsters, pets, escorts and wanderers) takes a turn for each
        # whole turn the clock passes (defence.world_turns): haste (speed 20)
        # is every other action, a nimble hero at 11 one action in eleven;
        # a hero slowed by armour too heavy for his Strength or by his load
        # (speed 9) gives the world two turns one action in nine. No dice:
        # the same actions always give the same turns. Player-side ticks
        # (cooldowns, status durations, HP regen) happen on every action.
        # (Slowed is this same clock: every action takes two turns, whatever
        # the key. It used to skip every other step, and no other key at all.)
        import defence as _defence
        _speed = float(self.player.get_speed(slow=_moves_slow))
        _n_world, self._world_clock = _defence.world_turns(
            float(self.__dict__.get('_world_clock', 0.0) or 0.0), _speed)
        self._world_waits = _n_world == 0
        _floor0, _state0 = self.dungeon_level, self.state

        for _wt in range(_n_world):
            if _wt:
                # A second turn of the world only while nothing has changed:
                # not once the first has killed the hero, opened a popup or
                # a menu, or moved him to another floor (the turn would be a
                # free one for monsters he never walked among).
                if (self.state != _state0 or self.dungeon_level != _floor0
                        or self.player.is_dead()):
                    break
            _hero_at = self._fov_follows(_hero_at)   # (a pull, a shove, the world's last turn)
            self._family_turn()            # families that flee on sight; hidden things shown
            self._clan_marks_turn()        # a Hunter of a clan sees its traps (game_clan_marks)
            # Whose blows these are, for the Seeker's damage achievements
            # (game_seeker.py): everything outside this block is the hero's.
            self._damage_by = 'monster'
            try:
                self._do_monster_turns()
                if self._hero_fell():
                    break                  # the run is over: no one else acts
                if not self.player.is_dead():
                    self._damage_by = 'pet'
                    self._do_pet_turns()
                    if self._hero_fell():
                        break
                    # Escorts move and are attacked in their own pass, pet or no pet.
                    self._damage_by = 'escort'
                    self._do_escort_turns()
                    # A horn's host on the road (the Olifant: game_horns.py).
                    self._horn_tick()
                    self._damage_by = 'monster'
                    self._maybe_wander_spawn()
            finally:
                self._damage_by = 'hero'
        if _n_world:
            self.player._kindled_glow = 0  # the world has seen this turn's light (lights.kindled)
        self._fov_follows(_hero_at)        # dragged, lifted, rescued: he sees from where he is
        self._say_springs()                # lurkers the pets' and escorts' blows gave away
        if self._hero_fell():
            return                         # nothing mends or moves the dead
        self._death_proximity_warning()
        self._tick_hp_regen()
        self._riding_tick()                # the saddlebags; a blow, a foe, a status sets a rider down
        self._note_burden()
        self._black_knight_tick(end=True)  # his shouts; the next action may take a limb
        self._stray_kids_tick()            # the Stray Kids: the dance, the shouts, a show
        self._bococho_tick()               # the racing camp's pictures
        self._effects_after_world()        # a memory eaten, a dead thing's hold (game_effects.py)
        self._family_drain()               # wards and techniques the monsters' turns set off
        # Hits the world's turn dealt (Boots of Thor, Shep's rescue, a pet's
        # or a trap's typed blow): said now, not after the hero's next action.
        self._say_affinity_lines()
        habits_mod.world_over(self)              # the world's turn is over (src/habits.py)
        # A cornered leprechaun's offer, asked once the world's turn is over
        # (nothing acts while the prompt is open: AI-3, game_monster_ways.py).
        self._ways_after_world()

    # ------------------------------------------------------------------
    # Carrying: Light, Heavy, Burdened, Overloaded (plan: _genart/ui/WEIGHT_PLAN.md;
    # Brandon 2026-11-16, data/gear_rules.json load, src/defence.py)
    # ------------------------------------------------------------------

    def _note_burden(self):
        """Say so when the hero's load changes tier (Light, Heavy, Burdened,
        Overloaded, or free). Checked every turn, so a pickup, a drop, a lost
        point of Strength or an old save that is suddenly heavy are all
        caught on the turn they happen."""
        change = self.player.update_burden()
        if not change:
            return
        was, now = change
        import defence as _defence
        words = self.player.LOAD_WORDS
        # The load's cost as it is for this hero: Marius' Mule keeps his
        # stride (the line must not tell him he is slower when he is not).
        stride = self.player.keeps_stride() and now in ('light', 'heavy', 'burdened')

        if _defence.tier_rank(now) > _defence.tier_rank(was):
            if now == 'light':
                self.add_message(
                    "Your load is Light. You dodge a little less and your steps "
                    "carry further until you lighten it.", 'warning')
            elif now == 'heavy':
                self.add_message(
                    "Your load is Heavy. You dodge half as well"
                    + (", but you keep your stride" if stride else ", you are slower")
                    + " and your steps carry further until you lighten it.", 'warning')
            elif now == 'burdened':
                self.add_message(
                    "You are Burdened. You cannot dodge"
                    + (", but you keep your stride" if stride else " and you are much slower")
                    + " until you lighten your load.", 'warning')
            else:
                self.add_message(
                    "You are Overloaded. You cannot dodge and you move at half speed "
                    "until you lighten your load.", 'danger')
        elif not now:
            self.add_message("Your load is no longer Light." if was == 'light'
                             else ("Your load is no longer Heavy." if was == 'heavy'
                                   else f"You are no longer {words[was]}."), 'success')
        else:
            # Lighter, but not free: "You are no longer Burdened, but your
            # load is still Heavy"; "Your load is no longer Heavy, but it is
            # still Light".
            if was in ('light', 'heavy'):
                self.add_message(f"Your load is no longer {words[was]}, but it is still "
                                 f"{words[now]}.", 'info')
            else:
                still = (f"your load is still {words[now]}" if now in ('light', 'heavy')
                         else f"you are still {words[now]}")
                self.add_message(f"You are no longer {words[was]}, but {still}.", 'info')

    def _give_item(self, item) -> bool:
        """Hand the hero something (a reward, a conjured stack). Into the pack
        when it fits; otherwise it is set down at the hero's feet, never lost.
        Returns True when it went into the pack."""
        if self.player.add_to_inventory(item):
            return True
        item.x, item.y = self.player.x, self.player.y
        self.ground_items.append(item)
        self.add_message(
            f"Too heavy to carry: the {self._display_name(item)} is at your feet "
            f"(your limit is {self.player.get_carry_limit()}).", 'warning')
        return False

    def _maybe_wander_spawn(self):  # caps: WANDER_HUNTING_CAP / wander_alive_cap
        """The floor's clock, one world turn (src/wanderers.py): time to
        explore first, then a trickle of newcomers that quickens the longer
        the hero stays. The floor's own monsters were set down when it was
        made."""
        # Nothing wanders onto a side floor: its number (999, 997) drew from
        # the floor-100 pool. Only the farm's herd, above the alive cap, kept
        # deep wanderers off it until the bovines were thinned out.
        from boss_levels import is_side_floor
        if is_side_floor(self.dungeon_level):
            return
        import wanderers
        say, due = wanderers.advance(self.dungeon, self.dungeon_level, self.turn_count)
        placed = bool(self._place_wanderer()) if due else False
        # "Things will come looking now" is said with the first newcomer that
        # really comes: a floor still as full as it began (the alive cap)
        # takes none, and the line would lie (bug bash 3.5.1 C).
        clock = wanderers.clock(self.dungeon)
        if say == 'stirs':
            clock['stir_owed'] = True
            say = None
        if placed and clock.pop('stir_owed', False):
            say = 'stirs'
        if say:
            text = wanderers.line(say)
            if text:
                self.add_message(text, 'warning')

    def _place_wanderer(self) -> bool:
        """One newcomer comes onto the floor, if the caps allow. True when
        one came."""
        import random as _rng
        # Cap by how many are already HUNTING the player, not by how many
        # are alive. The old cap (4 + level // 6 alive) was below every
        # floor's starting population, so nothing ever wandered in until the
        # floor was nearly cleared, and standing still was always safe.
        # (Hunting means knows where the hero is now: src/senses.py.)
        hunting = sum(1 for m in self.monsters
                      if m.alive and m.__dict__.get('_tracking', False)
                      and not getattr(m, 'is_allied', False)
                      and not getattr(m, '_npc_encounter_tag', None))
        if hunting >= WANDER_HUNTING_CAP:
            return
        if sum(1 for m in self.monsters if m.alive) >= wander_alive_cap(self.dungeon_level):
            return
        # Spawn on an explored but currently non-visible tile, away from player
        px, py = self.player.x, self.player.y
        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        occupied |= self._occupants()
        candidates = [
            (x, y) for (x, y) in self.dungeon.explored
            if self.dungeon.is_walkable(x, y)
            and (x, y) not in self.visible
            and (x, y) not in occupied
            and abs(x - px) + abs(y - py) >= 8
        ]
        # A newcomer comes down (or up) the stairs, as a patrol would, rather
        # than out of the floor (C5): a tile beside a stair the hero cannot
        # see, when there is one.
        from dungeon import STAIRS_UP as _SU, STAIRS_DOWN as _SD
        _stairs = {(sx, sy) for sy in range(self.dungeon.height) for sx in range(self.dungeon.width)
                   if self.dungeon.tiles[sy][sx] in (_SU, _SD)}
        _by_stair = [t for t in candidates
                     if any(max(abs(t[0] - s[0]), abs(t[1] - s[1])) <= 1 for s in _stairs)]
        if _by_stair:
            candidates = _by_stair
        if not candidates:
            return
        x, y = _rng.choice(candidates)
        from dungeon import spawn_monsters
        new_monsters = spawn_monsters(self.dungeon.rooms, self.dungeon_level,
                                      self.dungeon, min_count=1, max_count=1)
        if new_monsters:
            m = new_monsters[0]
            fw, fh = tuple(getattr(m, 'footprint', (1, 1)))
            if (fw, fh) != (1, 1):
                # A big body needs its whole footprint open (MNK-04: half a
                # Gashadokuro landed in a wall and a secret door).
                _cand = set(candidates)
                fits = [t for t in candidates
                        if all((t[0] + i, t[1] + j) in _cand
                               for i in range(fw) for j in range(fh))]
                if not fits:
                    return
                if (x, y) not in fits:
                    x, y = _rng.choice(fits)
            m.x, m.y = x, y
            # A newcomer does not know where the hero is (src/senses.py). It
            # goes to see a recent fight only if the fight's sound reaches
            # where it came in, along open ground as any sound travels;
            # otherwise it roams. (3.5.1: every newcomer was sent to the last
            # fight from anywhere on the floor, though a fight carries five
            # tiles, so on floor 1 nearly all of them came straight at the
            # hero: "they're all coming right at me".)
            loud = self.dungeon.__dict__.get('_last_loud')
            if loud and self.turn_count - int(loud[2]) <= 40:
                import senses as _senses
                from geom import occupied_tiles as _occ
                # (An old save's mark has no reach: a fight's.)
                reach = int(loud[3]) if len(loud) > 3 else _senses.noise_radius('melee')
                heard = _senses.sound_map(self.dungeon, int(loud[0]), int(loud[1]), reach)
                if any(t in heard for t in _occ(m)):
                    m._goal = (int(loud[0]), int(loud[1]))
            m._lead_used = True
            self.monsters.append(m)
            return True
        return False

    def _check_floor_trap(self, x: int, y: int, forced: bool = False):
        """Trigger a floor trap at (x, y) if one exists.

        `forced`: the trap goes off in the hero's hands (a fumbled disarm),
        so there is no floating over it and no sidestep, and a pit opens
        beside him rather than under him."""
        from dice import roll as _dice_roll
        # The domain's hazards first (game_hazards.py): crumbling floors,
        # thin ice, brimstone. A fumbled disarm is not a step.
        if not forced:
            self._hazard_step_hero(x, y)
            if self.state == STATE_DEAD:
                return
        trap = self.dungeon.traps.get((x, y))
        if trap is None:
            return
        # Rewired traps (AI chain >= 3) skip the player — they're armed for monsters.
        if trap.get('safe_for_player'):
            return
        # Levitating players float over traps (reveals them)
        if not forced and self.player.has_effect('levitating'):
            trap['revealed'] = True
            self.add_message("You float safely over a trap!", 'info')
            return
        # PER-based avoidance: chance to notice and sidestep at the last moment
        import random as _rng_trap
        avoid_chance = 0.05 + self.player.PER * 0.02  # PER 10 = 25%, PER 16 = 37%
        if not forced and _rng_trap.random() < avoid_chance:
            trap['revealed'] = True
            self.add_message(
                f"You notice {self._a_or_an(_trap_label(trap))} just in time "
                f"and sidestep it!", 'success')
            return
        # Trap fires -- remove it from the floor
        del self.dungeon.traps[(x, y)]
        self._riding_set_down('trap')      # a rider is thrown (game_riding.py)
        trap_type = trap['type']
        # A trap a clan made meets the hero's ward against that family, as a
        # blow of theirs would (Clan Marks: Antivenom against an adder's
        # nest, Coat Turned Inside Out against a fairy ring).
        _maker = self._clan_trap_source(trap, (x, y))
        _snd.play('trap')
        self.add_message(trap['message'], 'danger')
        dmg_str = str(trap.get('damage', '0'))
        if dmg_str != '0' and dmg_str:
            from floor_curve import hazard as _hazard
            # A share of the player's own health (the dice assumed 60 HP).
            raw = _hazard(_dice_roll(dmg_str), self.player.max_hp)
            actual = self.player.take_damage(raw, trap.get('damage_type', 'physical'))
            if actual:
                self.add_message(f"You take {actual} damage!", 'danger')
        if trap_type == 'pit':
            # Pit trap creates a permanent pit at this location
            if not hasattr(self.dungeon, 'pits'):
                self.dungeon.pits = set()
            self.dungeon.pits.add((x, y))
            if (x, y) == (self.player.x, self.player.y):
                self.player.add_effect('in_pit', -1)
                self.add_message("A pit opens beneath you! You must climb out.", 'danger')
            else:
                self.add_message("The ground gives way beside you and leaves a pit.", 'danger')
        elif trap_type == 'alarm':
            # The alarm's clangour carries round corners, not through stone
            # (src/senses.py; audit G18).
            import senses as _senses
            _senses.rouse_near(self.monsters, x, y, _senses.noise_radius('alarm'), self.dungeon)
            self.add_message("Monsters nearby are alerted!", 'danger')
        elif trap_type == 'acid':
            self.player.add_effect('corroding', 5)
            self.add_message("You feel acid eating at your equipment!", 'danger')
        elif trap_type == 'teleport':
            self._teleport_player()
        elif trap_type == 'fire':
            import gear as _gear
            _flame_ward = _gear.ward_against(self.player, None, 'burning')
            if self.player.has_effect('fire_resist'):
                self.add_message("You resist most of the flames!", 'info')
            elif _flame_ward is not None:
                # Dragonscale will not catch (gear_rules wards, round 3).
                self.add_message(_gear.ward_line(self.player, *_flame_ward), 'success')
            else:
                self.player.add_effect('burning', 3)
        elif trap_type == 'sleep_gas':
            if self.player.has_effect('sleep_resist'):
                self.add_message("You resist the sleeping gas!", 'info')
            else:
                from status_effects import apply_debuff_with_save
                _dc = min(18, 12 + self.dungeon_level // 7)
                _ok, _smsg = apply_debuff_with_save(self.player, 'sleeping', random.randint(3, 8), _dc,
                                                    source=_maker)
                self.add_message(_smsg or "You fall asleep!", 'danger' if _ok else 'success')
        elif trap_type == 'bear_trap':
            from status_effects import apply_debuff_with_save
            _dc = min(18, 12 + self.dungeon_level // 7)
            _ok, _smsg = apply_debuff_with_save(self.player, 'immobilized', random.randint(2, 4), _dc,
                                                source=_maker)
            self.add_message(_smsg or "You're stuck! Struggle to break free!",
                             'danger' if _ok else 'success')
        elif trap_type == 'squeaky_board':
            # Everything the squeal reaches comes to see (src/senses.py).
            import senses as _senses
            _senses.rouse_near(self.monsters, x, y, _senses.noise_radius('squeak'), self.dungeon)
            self.add_message("Every creature on the floor heard that!", 'danger')
        elif trap_type == 'rust':
            # One worn iron or steel piece rusts, unless something he wears
            # keeps rust off (status_effects.rust_worn_gear, the one way
            # anything rusts).
            from status_effects import rust_worn_gear
            got = rust_worn_gear(self.player, None)
            if got:
                self.add_message(*got)
            else:
                self.add_message("The water washes over you harmlessly.", 'info')
        elif trap.get('effect'):
            # A trap that holds or hobbles (a kobold's snare or caltrops,
            # data/packs.json): its effect, through the saving throw.
            from status_effects import apply_debuff_with_save
            _dc = min(18, 12 + self.dungeon_level // 7)
            _lo, _hi = (list(trap.get('effect_turns') or [2, 3]) + [3])[:2]
            _ok, _smsg = apply_debuff_with_save(self.player, str(trap['effect']),
                                                random.randint(int(_lo), int(_hi)), _dc,
                                                source=_maker)
            if _smsg:
                self.add_message(_smsg, 'danger' if _ok else 'success')
        elif trap_type == 'polymorph':
            # Ordinary gear only, into ordinary gear. The pools for weapons,
            # armor and shields hold nothing but named pieces now, so a tin
            # flail became a legend and a wooden shield became the Aegis the
            # Medusa quest is for; everything else "transformed" into itself.
            transformable = [i for i in self.player.inventory
                             if type(i).__name__ in ('Weapon', 'Armor', 'Shield')
                             and not getattr(i, 'is_unique', False)
                             and not getattr(i, 'id', '').startswith('philosopher')]
            if transformable:
                victim = random.choice(transformable)
                old_name = self._bare_name(victim)      # as the hero knows it
                cls_name = type(victim).__name__.lower()
                try:
                    from items import (pick_random_weapon_for_floor, pick_random_armor_for_floor,
                                       pick_random_shield_for_floor)
                    _pick = {'weapon': pick_random_weapon_for_floor, 'armor': pick_random_armor_for_floor,
                             'shield': pick_random_shield_for_floor}[cls_name]
                    pool = [x for x in (_pick(self.dungeon_level, random) for _ in range(6))
                            if x is not None and not getattr(x, 'is_unique', False)
                            and getattr(x, 'id', '') != getattr(victim, 'id', None)]
                    if pool:
                        replacement = random.choice(pool)
                        replacement.x = getattr(victim, 'x', 0)
                        replacement.y = getattr(victim, 'y', 0)
                        idx = self.player.inventory.index(victim)
                        # (The pack only: worn and wielded things are not in
                        # player.inventory. This read `player.equipment`, which
                        # does not exist, and crashed every time.)
                        self.player.inventory[idx] = replacement
                        self.add_message(f"Your {old_name} transforms into "
                                         f"{self._a_or_an(self._bare_name(replacement))}!", 'warning')
                    else:
                        self.add_message("The energy dissipates harmlessly.", 'info')
                except FileNotFoundError:
                    self.add_message("The energy dissipates harmlessly.", 'info')
            else:
                self.add_message("The energy dissipates harmlessly.", 'info')
        self._seeker_event('trap', kind=trap_type)
        qs = getattr(self, 'quirk_system', None)
        if qs and hasattr(qs, 'on_trap_triggered'):
            qs.on_trap_triggered(trap_type)
        if not getattr(self, '_chronicle_first_trap', False):
            self._chronicle_first_trap = True
            self._chron('milestone',
                        f"Stepped on {self._a_or_an(_trap_label(trap))}. It clicked first. Watch the floor.",
                        once='first_trap')
        if self.player.is_dead():
            self.add_message("You have died!", 'danger')
            # The whole game-over path, as every other death takes: this set
            # the state alone, so the save was kept (reload and carry on)
            # and no bones were left.
            self.defeat_reason = 'died'
            self._on_game_over()
            self.state = STATE_DEAD

    def _teleport_player(self):
        import random as _rng
        floors = [
            (x, y)
            for y in range(self.dungeon.height)
            for x in range(self.dungeon.width)
            if self.dungeon.is_walkable(x, y)
            and not monster_at_tile(self.monsters, x, y) is not None
            and (x, y) not in self._occupants(hero=False)
        ]
        # ... and only where the stairs can be walked to from: a two-tile
        # island in a pool was a landing place, and there was no way off it.
        _stair = next(((x, y) for y in range(self.dungeon.height)
                       for x in range(self.dungeon.width)
                       if self.dungeon.tiles[y][x] in (STAIRS_DOWN, STAIRS_UP)), None)
        if _stair is not None:
            _reach = self._reachable_tiles(*_stair)
            floors = [t for t in floors if t in _reach] or floors
        if floors:
            self.player.x, self.player.y = _rng.choice(floors)
            self._hero_left_tile()
            self._refresh_fov()
            self.add_message("You feel disoriented as space warps around you!", 'warning')
            _qs_tp = getattr(self, 'quirk_system', None)
            if _qs_tp:
                _qs_tp.on_teleport()

    def _spawn_at(self, x: int, y: int):
        """Spawn a single level-appropriate monster near (x, y)."""
        new_monsters = spawn_monsters(self.dungeon.rooms, self.dungeon_level,
                                      self.dungeon, min_count=1, max_count=1)
        if new_monsters:
            m = new_monsters[0]
            # Never on the hero (the callers pass his own tile) or a pet.
            _busy = self._occupants()           # the hero, pets and escorts (PET-05)
            for dx2 in range(-2, 3):
                for dy2 in range(-2, 3):
                    nx2, ny2 = x + dx2, y + dy2
                    if self.dungeon.is_walkable(nx2, ny2) and (nx2, ny2) not in _busy and \
                       monster_at_tile(self.monsters, nx2, ny2) is None:
                        m.x, m.y = nx2, ny2
                        self.monsters.append(m)
                        return

    def _spawn_house_of_atreus(self, new_level: int) -> None:
        """Pelops Sword cursed_lineage descent event. Spawn a level-
        appropriate monster near the player and rename it after a doomed
        Mycenaean prince. The curse keeps coming. Per audit 2026-05-30."""
        import random as _ha_rng
        names = ['Atreus', 'Thyestes', 'Aegisthus', 'Agamemnon',
                 'Orestes', 'Pelopia', 'Pleisthenes']
        new_monsters = spawn_monsters(self.dungeon.rooms, new_level,
                                      self.dungeon, min_count=1, max_count=1)
        if not new_monsters:
            return
        m = new_monsters[0]
        # Rename the doomed scion: a person's name ("Agamemnon hits you",
        # not "The Agamemnon hits you")
        m.name = _ha_rng.choice(names)
        m.proper_noun = True
        # It is announced and it hunts: never a lurker posing or hiding.
        m._aware = True
        if m.ai_pattern in ('ambush', 'mimic'):
            m.ai_pattern = 'aggressive'
        # Place near the player (search a 4-tile radius), never on him, a pet
        # or an escort (INT-11)
        px, py = self.player.x, self.player.y
        _busy = self._occupants()
        for dx in range(-4, 5):
            for dy in range(-4, 5):
                if abs(dx) + abs(dy) > 5:
                    continue
                nx, ny = px + dx, py + dy
                if self.dungeon.is_walkable(nx, ny) and (nx, ny) not in _busy and \
                        not any(om.alive and om.x == nx and om.y == ny for om in self.monsters):
                    m.x, m.y = nx, ny
                    self.monsters.append(m)
                    self.add_message(
                        f"A figure from the House of Atreus stalks you: {m.name}.",
                        'warning')
                    self._chron(
                        'notice', f"Pelops's curse has found me. {m.name} hunts me now.")
                    return

    def _do_warning(self):
        """Warn if monsters are within 5 tiles when player has the warning effect.
        The radius is fixed at 5."""
        if not self.player.has_effect('warning'):
            return
        px, py = self.player.x, self.player.y
        radius = 5
        nearby = [
            m for m in self.monsters
            if m.alive and abs(m.x - px) <= radius and abs(m.y - py) <= radius
            and ((m.x, m.y) not in self.visible or unseen.concealed(m, self.player))
        ]
        if nearby:
            self.add_message(
                f"Your danger sense tingles! ({len(nearby)} unseen threat{'s' if len(nearby) > 1 else ''} near)",
                'warning'
            )

    @staticmethod
    def _compass_word(dx: int, dy: int) -> str:
        """'north', 'south-east' ... for a step from the hero (y grows south)."""
        ns = 'north' if dy < 0 else 'south' if dy > 0 else ''
        ew = 'west' if dx < 0 else 'east' if dx > 0 else ''
        # Only name the minor axis when it is at least half the major one.
        if ns and ew:
            if abs(dx) * 2 < abs(dy):
                ew = ''
            elif abs(dy) * 2 < abs(dx):
                ns = ''
        return '-'.join(p for p in (ns, ew) if p) or 'at your feet'

    def _hidden_in_plain_sight(self, m) -> bool:
        """A monster on a tile the hero can see that he still cannot see:
        an ambusher that has not sprung (mimics, piercers, lurkers, cloakers;
        not drawn until aware), a mimic-AI creature still posing as a chest
        or a hoard, or an invisible creature the hero has no way to see.
        Shep's nose does not care what it looks like (src/unseen.py)."""
        return unseen.concealed(m, self.player)

    def _do_pet_growl(self):
        """Shep's Hackles Up: when a hostile the hero cannot see comes within
        his range, Shep lowers his head and growls toward it. Each monster
        sets him off once until it dies, goes well out of his range or the
        floor changes, so a lurking wolf is one growl, not one a turn. He has
        to be near enough to hear it."""
        px, py = self.player.x, self.player.y
        # Wax in his ears (counters.py): he cannot hear his dog growl. Nothing
        # is marked as growled at, so it growls once the wax is out.
        import counters as _counters
        if _counters.deafened(self.player):
            return
        for pet in getattr(self, 'pets', []) or []:
            growl = (getattr(pet, 'species', None) or {}).get('growl')
            if not growl or not getattr(pet, 'alive', False):
                continue
            if max(abs(pet.x - px), abs(pet.y - py)) > int(growl.get('hear_range', 10)):
                continue
            radii = growl.get('radius', (5,))
            radius = int(radii[min(getattr(pet, 'stage', 0), len(radii) - 1)])
            threats = [
                m for m in self.monsters
                if m.alive and not m.is_allied
                and not getattr(m, '_npc_encounter_tag', None)
                and not getattr(m, '_flavor_encounter_tag', None)
                and not getattr(m, '_is_unicorn', False)
                and max(abs(m.x - px), abs(m.y - py)) <= radius
                and ((m.x, m.y) not in self.visible or self._hidden_in_plain_sight(m))
            ]
            # A chest that is really a mimic is still a container on the
            # floor until it is opened: he smells it all the same.
            from items import Container
            threats += [
                it for it in self.ground_items
                if isinstance(it, Container) and getattr(it, 'is_mimic', False)
                and max(abs(it.x - px), abs(it.y - py)) <= radius
            ]
            # He remembers what he has growled at (by a tag that lasts
            # through a save, CODE-13) until it is dead, gone well out of his
            # range (radius + 2, so a creature pacing on the edge is one
            # growl: PET-02) or the floor changes. The hero catching sight
            # of it does not make him forget it.
            seen = getattr(pet, '_growled_at', None)
            if not isinstance(seen, set) or getattr(pet, '_growl_floor', None) != self.dungeon_level:
                seen = set()
            pet._growl_floor = self.dungeon_level
            keep = radius + 2
            near = {growl_tag(m) for m in self.monsters
                    if m.alive and max(abs(m.x - px), abs(m.y - py)) <= keep}
            near |= {growl_tag(it) for it in self.ground_items
                     if getattr(it, 'is_mimic', False)
                     and max(abs(it.x - px), abs(it.y - py)) <= keep}
            fresh = [m for m in threats if growl_tag(m) not in seen]
            pet._growled_at = (seen & near) | {growl_tag(m) for m in threats}
            if not fresh:
                continue
            near = min(fresh, key=lambda m: max(abs(m.x - px), abs(m.y - py)))
            key = 'many_message' if len(threats) > 1 else 'message'
            self.add_message(
                growl[key].format(pet=pet.name,
                                  dir=self._compass_word(near.x - px, near.y - py)),
                'warning')

    def _do_searching(self):
        """Auto-reveal adjacent tiles, secret doors, and traps when player is searching.
        The radius is fixed at 1 (the eight tiles round the hero)."""
        if not self.player.has_effect('searching'):
            return
        px, py = self.player.x, self.player.y
        radius = 1
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = px + dx, py + dy
                if 0 <= nx < self.dungeon.width and 0 <= ny < self.dungeon.height:
                    self.dungeon.explored.add((nx, ny))
                    if self.dungeon.tiles[ny][nx] == SECRET_DOOR:
                        self.dungeon.tiles[ny][nx] = DOOR
                        self._refresh_fov()
                        self.add_message("Searching reveals a secret door!", 'success')
                    # Also reveal hidden traps
                    trap = self.dungeon.traps.get((nx, ny))
                    if trap and not trap.get('revealed'):
                        trap['revealed'] = True
                        self.add_message(
                            f"Searching reveals {self._a_or_an(_trap_label(trap))}!", 'success')
        # Also reveal adjacent ambush monsters (radius same as tile-reveal above)
        for m in self.monsters:
            if (m.alive and m.ai_pattern == 'ambush'
                    and not getattr(m, '_aware', False)
                    and abs(m.x - px) <= radius and abs(m.y - py) <= radius):
                m._aware = True
                if unseen.unseen(m, self.player):
                    # Searching hands find what eyes cannot (src/unseen.py).
                    m._felt_at = (m.x, m.y)
                    self.add_message("Searching, you feel something unseen beside you!", 'warning')
                else:
                    self.add_message(f"Searching reveals a hidden {m.name}!", 'warning')

    def _do_passive_search(self):
        """Passive PER-based detection of adjacent secret doors each turn."""
        import random as _rng
        # Small base chance + PER scaling; much weaker than bump or active Searching
        chance = 0.02 + self.player.PER * 0.008  # PER 10 = 10%, max ~18%
        px, py = self.player.x, self.player.y
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = px + dx, py + dy
                if not self.dungeon.in_bounds(nx, ny):
                    continue
                if self.dungeon.tiles[ny][nx] == SECRET_DOOR:
                    if _rng.random() < chance:
                        self.dungeon.tiles[ny][nx] = DOOR
                        self._refresh_fov()
                        self.add_message("Your keen senses detect a hidden door nearby!", 'success')

    # Disarm difficulty per trap type: (quiz_tier, threshold)
    _TRAP_DISARM = {
        'squeaky_board': (1, 1), 'alarm':     (1, 1),
        'bear_trap':     (1, 2), 'arrow':     (2, 2),
        'rust':          (2, 2), 'sleep_gas': (2, 3),
        'acid':          (3, 3), 'teleport':  (3, 3),
        'pit':           (3, 3), 'fire':      (3, 3),
        'polymorph':     (4, 4),
        # A kobold's handiwork (data/packs.json): cord and scattered iron.
        'snare':         (1, 1), 'caltrop':   (1, 1),
    }

    def _try_disarm_trap(self) -> bool:
        """Try to defuse-or-rewire an adjacent revealed trap via AI escalator-chain quiz.

        AI quiz outcomes by chain depth:
          0 - trap fires on you AND you lose your next turn (panicked fumble)
          1 - trap fires on you (botched but contained — no extra turn loss)
          2 - no change: trap stays put but does not fire. You burned a turn.
          3 - trap removed cleanly
          4 - trap REWIRED: re-armed, only monsters trigger it; you walk over freely
              (a teleport, rust or polymorph trap is taken apart instead: it
              does nothing to a monster)
          5 - same as 4, plus a free random hint (you learned something about the world)
        A trap already rewired is skipped: it is safe for the hero.
        Returns True if a quiz was started (consumed the input), False otherwise.
        """
        px, py = self.player.x, self.player.y
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = px + dx, py + dy
                trap = self.dungeon.traps.get((nx, ny))
                # (a rewired trap is already safe for the hero: P used to
                # "disarm" it again, delete it on a chain of 3, or rewire it
                # once more for another free hint)
                if not trap or not trap.get('revealed') or trap.get('safe_for_player'):
                    continue
                if not self._gate('work'):
                    return True
                trap_name = _trap_label(trap)
                self.quiz_title = f"DISARMING {trap_name.upper()}  --  AI"
                self.state = STATE_QUIZ
                _trap_pos = (nx, ny)

                def _on_disarm(result, pos=_trap_pos, tname=trap_name):
                    self.state = STATE_PLAYER
                    chain = result.score
                    self._resolve_trap_disarm(pos, tname, chain)

                self.quiz_engine.start_quiz(
                    mode='escalator_chain',
                    subject='ai',
                    tier=1,
                    callback=_on_disarm,
                    max_chain=5,
                    wisdom=self.player.WIS,
                    timer_modifier=self.player.get_quiz_timer_modifier(),
                    extra_seconds=self.player.get_quiz_extra_seconds('ai'),
                    base_seconds=self.player.get_quiz_timer('ai'),
                )
                return True
        return False  # no revealed trap nearby

    def _resolve_trap_disarm(self, pos: tuple, tname: str, chain: int):
        """Apply the chain-tiered outcome of an AI disarm attempt.

        Called from _try_disarm_trap.on_complete. See that method's docstring
        for the chain -> outcome ladder.
        """
        px, py = pos
        trap = self.dungeon.traps.get(pos)
        if trap is None:
            self._advance_turn()
            return

        if chain == 0:
            # Catastrophic fumble: trap fires on you and you burn an extra turn.
            self.add_message(
                f"You panic with the {tname}! It snaps as you flinch back.", 'warning')
            self._check_floor_trap(px, py, forced=True)
            self._advance_turn()   # extra turn cost (the fumble)
            self._advance_turn()   # normal turn for the action
            return

        if chain == 1:
            # Botched but contained: trap fires, but no extra turn lost.
            self.add_message(
                f"You fumble the {tname} — it triggers on you.", 'warning')
            self._check_floor_trap(px, py, forced=True)
            self._advance_turn()
            return

        if chain == 2:
            # No change: trap untouched, no trigger, but you burned a turn.
            self.add_message(
                f"You hesitate over the {tname}. It remains armed.", 'warning')
            self._advance_turn()
            return

        if chain == 3:
            # Clean disarm.
            del self.dungeon.traps[pos]
            self.add_message(
                f"You carefully disarm the {tname}.", 'success')
            if not getattr(self, '_chronicle_first_disarm', False):
                self._chronicle_first_disarm = True
                self._chron(
                    'milestone', "Disarmed my first trap.",
                    once='first_disarm')
            self._advance_turn()
            return

        # A teleport, rust or polymorph trap does nothing to a monster (its
        # effect works on the hero and his gear), so it cannot be turned on
        # them: a chain of 4 or 5 takes it apart cleanly instead. (It used to
        # be "rewired", then snapped on a monster and did nothing at all.)
        if trap.get('type') in ('teleport', 'rust', 'polymorph'):
            del self.dungeon.traps[pos]
            self.add_message(
                f"You take the {tname} apart. Its magic would only ever work on you.",
                'success')
            if chain >= 5:
                hint = self._random_hint_for_disarm()
                if hint:
                    self.add_message(
                        "As you finish, the trap's geometry reveals something true:", 'success')
                    self.add_message(f'"{hint}"', 'info')
                    if hasattr(self, '_recalled_hints') and hint not in self._recalled_hints:
                        self._recalled_hints.append(hint)
            self._advance_turn()
            return

        # Chain 4+: REWIRE the trap toward monsters.
        trap['rewired'] = True
        trap['safe_for_player'] = True
        self.add_message(
            f"You rewire the {tname}! It will trigger on the next monster to cross it.",
            'success')
        if not getattr(self, '_chronicle_first_rewire', False):
            self._chronicle_first_rewire = True
            self._chron(
                'milestone',
                f"Rewired {self._a_or_an(tname)} to fire on monsters instead.", once='first_rewire')

        # Chain 5 bonus: pull a random hint from the lore pool.
        if chain >= 5:
            hint = self._random_hint_for_disarm()
            if hint:
                self.add_message(
                    "As you finish, the trap's geometry reveals something true:", 'success')
                self.add_message(f'"{hint}"', 'info')
                if hasattr(self, '_recalled_hints') and hint not in self._recalled_hints:
                    self._recalled_hints.append(hint)
        self._advance_turn()

    def _fire_trap_on_monster(self, monster, trap: dict, pos: tuple) -> None:
        """Fire a rewired trap's effects on a monster. Called when a monster
        steps onto a tile that holds a rewired trap (safe_for_player=True).
        """
        from dice import roll as _dice_roll
        import random as _trng
        trap_type = trap['type']
        _snd.play('trap')
        if pos in self.visible:
            self.add_message(
                f"The rewired {_trap_label(trap)} snaps on {the_name(monster, lower=True)}!",
                'success')

        # Apply damage (some traps have damage 0; those are status-only).
        dmg_str = str(trap.get('damage', '0'))
        if dmg_str and dmg_str != '0':
            from floor_curve import HAZARD_BAR, HAZARD_CAP, wound as _wound
            # A trap takes the same share of whoever is in it: the dice were
            # written against a 60-point health bar (floor_curve.hazard).
            raw = _wound(min(HAZARD_CAP, _dice_roll(dmg_str) / HAZARD_BAR),
                         monster.max_hp, monster._is_named_foe())
            # Typed as the trap is (round 3: a fire trap burns as fire, an
            # acid trap eats as acid): the creature's weakness or
            # resistance counts, as it does for the hero (_check_floor_trap).
            monster.take_damage(raw, trap.get('damage_type', 'physical') or 'physical')

        # Monster-appropriate status applications (skip player-only effects).
        if trap_type == 'pit':
            monster.status_effects['stuck_in_pit'] = max(
                monster.status_effects.get('stuck_in_pit', 0), 3)
        elif trap_type == 'acid':
            monster.status_effects['corroding'] = max(
                monster.status_effects.get('corroding', 0), 5)
        elif trap_type == 'fire':
            # Through hold: what fire cannot set alight never burns
            # (Monster.resists_control), and the longer burn is kept.
            if monster.alive:
                monster.hold('burning', 3)
        elif trap_type == 'sleep_gas':
            monster.add_effect('sleeping', _trng.randint(3, 8))
        elif trap_type == 'bear_trap':
            monster.add_effect('immobilized', _trng.randint(2, 4))
        elif trap.get('effect') and trap_type not in ('pit', 'acid', 'fire', 'sleep_gas'):
            # A kobold's snare or caltrops, turned on its maker's kind.
            _lo, _hi = (list(trap.get('effect_turns') or [2, 3]) + [3])[:2]
            monster.add_effect(str(trap['effect']), _trng.randint(int(_lo), int(_hi)))
        elif trap_type == 'alarm':
            import senses as _senses
            _senses.rouse_near(self.monsters, pos[0], pos[1], _senses.noise_radius('alarm'),
                               self.dungeon)
        elif trap_type == 'squeaky_board':
            import senses as _senses
            _senses.rouse_near(self.monsters, pos[0], pos[1],
                               _senses.noise_radius('squeak'), self.dungeon)
        # rust / polymorph / teleport: skip on monsters (player-item-targeted effects)

        # Trap is consumed after firing.
        if pos in self.dungeon.traps:
            del self.dungeon.traps[pos]
        if not monster.alive:
            self._on_monster_killed(monster)

    def _random_hint_for_disarm(self) -> str:
        """Pull a random hint from data/hints.json for the chain-5 disarm reward
        (any tier; it joins the Lore Hints journal once, as a recalled one does)."""
        import json as _hj
        import random as _hrng
        from paths import data_path
        try:
            with open(data_path('data', 'hints.json'), encoding='utf-8') as f:
                hints = _hj.load(f)
        except Exception:
            return ''
        # hints.json is keyed by tier ('1'..'5'); pick across all tiers
        pool = []
        for tier_hints in hints.values():
            if isinstance(tier_hints, list):
                pool.extend(tier_hints)
        if not pool:
            return ''
        return _hrng.choice(pool)

    def _do_passive_trap_detection(self):
        """Passive PER-based detection of unrevealed traps each turn.

        Scans the 8 adjacent tiles; probability scales with PER."""
        import random as _rng
        chance = 0.03 + self.player.PER * 0.01  # PER 10 = 13%, PER 16 = 19%
        rad = 1
        px, py = self.player.x, self.player.y
        for dy in range(-rad, rad + 1):
            for dx in range(-rad, rad + 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = px + dx, py + dy
                trap = self.dungeon.traps.get((nx, ny))
                if trap and not trap.get('revealed'):
                    if _rng.random() < chance:
                        trap['revealed'] = True
                        self.add_message(
                            f"You spot {self._a_or_an(_trap_label(trap))} nearby!", 'warning')

    def _do_passive_ambush_detection(self):
        """Passive PER-based detection of hidden ambush monsters within sight."""
        import random as _rng
        # Higher chance than traps — you're looking at the room, not the floor
        chance = 0.05 + self.player.PER * 0.015  # PER 10 = 20%, PER 16 = 29%
        px, py = self.player.x, self.player.y
        for m in self.monsters:
            if not m.alive or m.ai_pattern != 'ambush' or getattr(m, '_aware', False):
                continue
            if (m.x, m.y) not in self.visible:
                continue
            if unseen.unseen(m, self.player):
                continue        # no eye spots what cannot be seen (src/unseen.py)
            # A family technique already shows it (Tremor-Sense): it says so
            # this turn (_family_turn); the keen-senses line said it again.
            if family_edges.senses(self.player, m):
                continue
            dist = abs(m.x - px) + abs(m.y - py)
            # A hero who knows this family's ambushers is never caught
            # unawares by one (family_edges no_ambush: Trap-Wise, the
            # Unblinking, the Woodsman's Axe): the check always succeeds,
            # and the line names the technique, not keen senses.
            sure = family_edges.no_ambush_ability(self.player, m)
            if dist <= 5 and (sure is not None or _rng.random() < chance):
                m._aware = True
                if m.__dict__.get('_sensed_told'):
                    continue    # a technique named it already, when it showed it
                if sure is not None:
                    self.add_message(
                        f"{sure.get('name', '')}: you spot {a_or_an(m.name)} lying in wait!",
                        'warning')
                else:
                    self.add_message(
                        f"Your keen senses detect {a_or_an(m.name)} lying in wait!", 'warning')

    # ------------------------------------------------------------------
    # SP starvation
    # ------------------------------------------------------------------

    def _tick_sp(self):
        # Base SP drain: 1 per floor_curve.HUNGER_EVERY moves. The sustained
        # status halves it (twice as many moves a point); a Ring of
        # Sustenance slows it by its tier, a third to three quarters, and a
        # Ring of Regeneration's mending adds its price (rings.py).
        from floor_curve import HUNGER_EVERY as _hunger_every
        self._sp_drain_tick = getattr(self, '_sp_drain_tick', 0) + 1
        drain_interval = _hunger_every * (2 if self.player.has_effect('sustained') else 1)
        import rings as _rings
        drain_interval = _rings.hunger_interval(self.player, drain_interval)
        # Sickly (a fever caught at a plague village's bar): twice as fast,
        # two points a tick (halving the interval made 3 steps one, three
        # times as fast).
        _per_tick = 2 if self.player.has_effect('sickly') else 1
        # The Endless Wanderer quirk: walking drains SP at half the rate.
        # (The quirk set this flag but nothing read it.)
        if self.player.quirk_progress.get('wanderlust_active'):
            drain_interval *= 2
        # Chain-equip passive: hunger_slow (Idunn Apple Charm). Multiplier
        # on the drain interval -- 0.33 adds 33% more ticks between drains.
        try:
            from chain_passives import get_hunger_slow_factor
            hs = get_hunger_slow_factor(self.player)
            if hs > 0:
                drain_interval = max(2, int(round(drain_interval * (1.0 + hs))))
        except ImportError:
            pass
        # A Ring of Regeneration's mending is hungry work: what it mended runs
        # the hunger clock on by what rest would have taken (rings.py), at
        # this same pace, so whatever slows hunger slows its price too.
        _ring_points = _rings.regen_hunger_due(self.player, drain_interval)
        if self._sp_drain_tick % drain_interval != 0 and not _ring_points:
            return
        _points = (int(self._sp_drain_tick % drain_interval == 0) + _ring_points) * _per_tick
        import hunger as _hunger
        if self.player.sp > 0:
            self.player.sp = max(0, self.player.sp - _points)
            # Hungry, Weak, Starving (src/hunger.py): said as he gets hungrier.
            for _ln in _hunger.sync(self.player):
                self.add_message(_ln, 'danger' if self.player.sp <= 0 else 'warning')
        elif self._sp_drain_tick % drain_interval == 0:
            for _ln in _hunger.sync(self.player):        # (a hero already at 0)
                self.add_message(_ln, 'danger')
            from floor_curve import of_health as _of_health
            # 2% of max HP a tick (a flat 1 took 860 steps to starve a deep
            # character, against 60 for a new one).
            dmg = self.player.take_damage(
                _of_health(STARVE_SHARE, 1, self.player.max_hp), 'starvation')
            self.add_message(f"Starving! You take {dmg} damage.", 'danger')
            self.player._no_ward = True          # a ward stops a blow, not hunger
            try:
                _starved = self.player.is_dead()
            finally:
                self.player._no_ward = False
            if _starved:
                self.defeat_reason = 'starved'
                self._on_game_over()
                self.state = STATE_DEAD
                self.add_message("You have starved to death! Press Esc to return to the title.", 'danger')

    # ------------------------------------------------------------------
    # Passive HP regeneration
    # ------------------------------------------------------------------

    def _tick_hp_regen(self):
        """Regen a fiftieth of max HP every 20 turns (faster with high CON),
        only up to floor_curve.REST_MENDS_TO of max HP. Blocked by
        bleeding/poisoned.

        Chain-equip tier_bonuses can set `player.regen_bonus`, which adds extra
        HP per tick (e.g. Cloak of the Morrigan T2+, Helm of Aragorn T3+).

        Reassembly (chain-equip Tyet T5) grants a 10-turn aggressive-regen
        window after a near-death save; ticks down here.
        """
        # Reassembly regen: fast HP regen window after Tyet T5 save.
        if getattr(self.player, '_reassembly_regen_remaining', 0) > 0:
            self.player._reassembly_regen_remaining -= 1
            self.player.restore_hp(max(1, self.player.max_hp // 20))
            return

        room = rest_room(self.player.hp, self.player.max_hp)
        if room <= 0:
            return                    # rest mends only so far (REST_MENDS_TO)
        if self.player.has_effect('bleeding') or self.player.has_effect('poisoned'):
            return
        # A hero Weak or Starving with hunger does not mend (src/hunger.py).
        import hunger as _hunger
        if _hunger.blocks_regen(self.player):
            return
        # A sickness in the wound stops it mending (Grave Rot, AI-1).
        import grave_rot
        if grave_rot.blocks_regen(self.player):
            return
        # CON above 12 shaves 1 turn off the interval per point; floor at 10
        interval = max(10, 20 - max(0, self.player.CON - 12))
        # Cloth of Penelope (weave_and_unweave): under 25% HP, regen ticks
        # arrive twice as often. Set in _advance_turn.
        if getattr(self.player, '_weave_unweave_active', False):
            interval = max(5, interval // 2)
        if self.turn_count % interval == 0:
            # A fiftieth of max HP a tick (at least 1). A flat 1 was a real
            # rest at 30 hit points and nothing at 300, which left one way
            # to recover deep down: wait for mana, cast a healing spell,
            # repeat. Rest now works for everyone and costs food (waiting
            # makes you hungry) and time (things wander in).
            base_regen = (natural_regen(self.player.max_hp)
                          + max(0, getattr(self.player, 'regen_bonus', 0)))
            self.player.restore_hp(min(base_regen, room))

    # ------------------------------------------------------------------
    # Pickup
    # ------------------------------------------------------------------

    def _pickup(self, target=None):
        """Pick up the next item on this tile in pickup order (gold,
        treasure, potions, scrolls, known things then unknown ones lightest
        first, corpses: items.in_pickup_order), or ``target`` when given (the
        Kit's Take & Equip names the exact floor item; same rules)."""
        from items import GoldPile, in_pickup_order
        px, py = self.player.x, self.player.y
        # Skip the Abyssal Shimmer -- it's fixed to the floor
        # Also skip MysteryAltar objects (not_pickable=True)
        item = next(
            (i for i in in_pickup_order(
                [g for g in self.ground_items if g.x == px and g.y == py], self._item_is_known)
             if i.x == px and i.y == py
             and (target is None or i is target)
             and i.id != 'abyssal_shimmer'
             and not getattr(i, 'not_pickable', False)
             # Chests (mimics too) are opened where they stand, never carried
             # (call 9: a carried floor-1 chest paid deep-floor loot, and a
             # mimic in the pack never woke).
             and not isinstance(i, Container)),
            None
        )
        if item is None:
            chest_here = next(
                (i for i in self.ground_items
                 if i.x == px and i.y == py and isinstance(i, Container)
                 and (target is None or i is target)),
                None
            )
            if chest_here is not None:
                self.add_message(
                    f"You cannot carry the {self._bare_name(chest_here)}. "
                    f"Press P to open it where it stands.", 'info')
                return
            # Check if there's a non-pickable item here (altar) and tell the player
            altar_here = next(
                (i for i in self.ground_items
                 if i.x == px and i.y == py and getattr(i, 'not_pickable', False)),
                None
            )
            if altar_here:
                self.add_message(f"The {altar_here.name} cannot be moved.", 'info')
                return
            any_here = any(i for i in self.ground_items if i.x == px and i.y == py)
            if not any_here:
                self.add_message("There is nothing here to pick up.", 'info')
            return
        if not self._gate('pickup'):
            return
        if isinstance(item, GoldPile):
            # Coins weigh a tenth of an ounce each: the hero takes only what
            # he can carry and the rest stays where it lies (game_purse).
            # Draupnir doubles FOUND gold only, once per pile: a pile the
            # player put down doubled each time it was picked up again
            # (100 gold became 102,400 in ten drops).
            if self._pickup_gold(item):
                _snd.play('gold')
                self._advance_turn()
            return
        if isinstance(item, Lockpick) and getattr(item, 'id', '') != 'master_lockpick':
            # Lockpicks are no longer needed — player already has the Master
            # Lockpick from char-creation. Treat floor picks as a small gold
            # find so the item isn't a dead drop if old saves still have it.
            # (Never the Master Lockpick itself: dropped and picked up again,
            # the hero's own kit was sold for scrap and gone.)
            import economy
            _scrap = max(5, economy.share(self.dungeon_level, economy.SCRAP_SHARE))
            self.ground_items.remove(item)
            self.add_message(f"You don't need this — your master kit is sufficient. (+{_scrap} gold scrap value)", 'info')
            self._gain_gold(_scrap)
            self._advance_turn()
            return
        # v2.15.1: seal-of-* artifacts (shatter_on_pickup_with_chronicle).
        # The seals_broken counter is already incremented when the demon dies
        # (game_combat.py:728); this handler just makes the PICKUP moment
        # dramatic. The seal shatters in your hand — no inventory add.
        if getattr(item, 'id', '').startswith('seal_of_'):
            self.ground_items.remove(item)
            _seal_display = getattr(item, 'name', item.id.replace('_', ' ').title())
            self.add_message(
                f"The {_seal_display} shatters in your hand! "
                f"A crack in the world's floor widens.", 'danger')
            self._chron(
                'boss',
                f"The {_seal_display} broke in my hand. The seven seals are a crack nearer open."
            )
            _snd.play('gold')
            self._advance_turn()
            return
        # ── Duck of Doom intercept: cursed headgear that auto-equips ──
        # Per Munchkin lore: "You should know better than to pick up a
        # duck in a dungeon." Pickup bypasses inventory entirely; the
        # duck force-equips to the head slot (kicking even a cursed
        # existing helmet into inventory) and stays welded there until
        # the 10,000-turn quirk transforms it into a pet.
        if getattr(item, 'id', '') == 'duck_of_doom':
            self._duck_of_doom_pickup(item)
            return

        if self.player.add_to_inventory(item):
            self.ground_items.remove(item)
            _snd.play('pickup')
            # Philosopher's Stone grants identify_sight — auto-identify on pickup
            if self.player.has_effect('identify_sight'):
                # Full identification of this copy (id_level 5 + BUC), as
                # the status text promises. It used to stop at 4 ("type
                # known"), so the item still read as not identified.
                if hasattr(item, 'id_level'):
                    self._full_identify(item)
                else:
                    self.player.known_item_ids.add(item.id)
            # Pattern Recognition (75 IDs): lesser COMMON items reveal their
            # KIND at a glance, which fully identifies every copy of it (one
            # identification knows every copy). Uniques keep their full
            # dramatic reveal.
            if 75 in self.player.philosopher_tier_claimed and not getattr(item, 'is_unique', False):
                from items import item_id_tier
                tier_gate = 1 + (self.dungeon_level // 30)
                if (hasattr(item, 'id_level') and item_id_tier(item) <= tier_gate
                        and self._needs_identify(item)):
                    self._propagate_identification(item.id, seed_item=item)
            # Philosopher's Mantle (300 IDs): auto BUC-sense on every pickup, including uniques.
            if self.player.philosophers_mantle and hasattr(item, 'buc_known'):
                item.buc_known = True
            if isinstance(item, Ammo):
                self.add_message(
                    f"You pick up {item.count} {re.sub(r' x[0-9]+$', '', self._display_name(item))}s.", 'loot')
            elif getattr(item, 'item_class', '') == 'treasure':
                import treasure as _tr
                # "Worth thousands of gold (not yet valued)." as a sentence of
                # its own: inside brackets it read "(Worth ... (not yet valued).)".
                self.add_message(f"You pick up the {self._bare_name(item)}. "
                                 f"{_tr.value_text(self.player, item)}.", 'loot')
            else:
                self.add_message(f"You pick up the {self._bare_name(item)}.", 'loot')
            # A piece the back or a kit remembers (dropped, thrown, stolen)
            # is in its place again (loadouts.py).
            self._sets_note_back(item)
            # Philosophy tier mastery: a thing of a tier the hero has mastered
            # this run names itself as it is picked up. A legendary one shows
            # its story, as the identify quiz would.
            if (self._mastery_identify_carried(only=item) and getattr(item, 'is_unique', False)
                    and getattr(item, 'lore', None)):
                self._lore_subject = item
                self.state = STATE_LORE
            # Leather scraps: one plain Journal line the first time, and
            # nothing more. No count, no "ten would make a shoe": what they
            # are for is told only by Recall Lore (winning-build plan 3.7,
            # Brandon 2026-11-13: "theres NO HINT in the item context").
            if getattr(item, 'id', '') == 'leather_scrap':
                self._chron('discovery', "Picked up a heavy scrap of shoe leather. No use to anyone.",
                            once='leather_scrap:first')
            # Journal: notable pickups (quest artifacts)
            _CHRONICLE_ITEMS = {
                'philosophers_stone', 'ariadnes_thread', 'bronze_bull',
                'eye_of_graeae', 'broken_gram', 'gleipnir',
                'vidars_sandal', 'scales_of_michael', 'sword_of_michael',
                'magic_dungeon_carrot',
                'cats_footstep', 'womans_beard', 'mountain_root',
                'fish_breath', 'bird_spittle', 'bear_sinew',
                'tablet_of_second_death', 'philosophers_wrench',
                'complete_tablet_of_second_death', 'scroll_lake_of_fire',
            }
            if getattr(item, 'id', '') in _CHRONICLE_ITEMS:
                _CHRONICLE_FLAVOR = {
                    'philosophers_stone': "Found the Philosopher's Stone. Must get out now.",
                    'ariadnes_thread': "Found a strange golden thread, warm as if alive.",
                    'bronze_bull': "Found an old bronze bull idol, heavy. It seems important.",
                    'eye_of_graeae': "Found a milky white eye, still wet.",
                    'broken_gram': "Found half a legendary sword, broken but still keen.",
                    'gleipnir': "Have Gleipnir, thin as a ribbon. Nothing can break it.",
                    'vidars_sandal': "Have a god's enormous sandal, and it fits me.",
                    'scales_of_michael': "Have the Scales. They bear the weight of my every choice.",
                    'sword_of_michael': "Have a blade of white fire. It knows my name.",
                    'magic_dungeon_carrot': "Found a glowing carrot. Best not eat this one.",
                    'cats_footstep': "Found the sound of a cat's footstep, bottled.",
                    'womans_beard': "Found the beard of a woman. Some mad dwarven purpose in it.",
                    'mountain_root': "Found a root of a mountain, weighing almost nothing.",
                    'fish_breath': "Found a fish's breath in a vial. Keep the stopper in.",
                    'bird_spittle': "Found the spittle of a bird.",
                    'bear_sinew': "Found the sinews of a bear. The dwarves had a use for these too.",
                    'tablet_of_second_death': "Found a slotted stone tablet. It tells of Revelation and a 'second death'.",
                    'philosophers_wrench': "Found an odd tool, not weapon or key. It seems meant to join things.",
                    'complete_tablet_of_second_death': "The Stone fits the Tablet. Its inscription glows gold.",
                    'scroll_lake_of_fire': "Found a worn scroll in red-brown ink, smelling of ash. Cannot read it yet.",
                }
                # (The old "Picked up something interesting" fallback is cut:
                # every quest piece has its own line.)
                if item.id in _CHRONICLE_FLAVOR:
                    self._chron('discovery', _CHRONICLE_FLAVOR[item.id], once=f'pickup:{item.id}')
            self._black_knight_sword_taken(item)      # the Black Knight's sword, now his
            # Material discovery Journal line: first time the player sees each
            # material (cold iron, mithril, etc.), log the discovery line.
            _mat_id = getattr(item, 'material', None)
            if _mat_id and _mat_id not in self.player.chronicle_seen_materials:
                from items import get_material
                _mat_defn = get_material('weapons', _mat_id) or get_material('armor', _mat_id)
                if _mat_defn:
                    _chronicle_line = _mat_defn.get('first_pickup_chronicle')
                    if _chronicle_line:
                        self._chron('discovery', _chronicle_line, once=f'material:{_mat_id}')
                        self.player.chronicle_seen_materials.add(_mat_id)
            if isinstance(item, Artifact) and item.id == 'philosophers_stone':
                self.add_message(
                    "The Philosopher's Stone! Return to the surface to win!", 'loot'
                )
                # The Stone's radiance reveals the true nature of all things
                self.player.add_effect('identify_sight', -1)
                self._auto_identify_all()
                self.add_message(
                    "The Stone's radiance illuminates your mind — all items are revealed!", 'success'
                )
            # Track trigger items for NPC moral encounters
            trigger_levels = getattr(self, '_npc_trigger_item_levels', {})
            if getattr(item, 'id', '') in trigger_levels:
                self._npc_triggered_items.add(item.id)
            # Auto-reveal BUC at dungeon level 30+ with WIS >= 14
            from items import buc_known_to
            if (self.dungeon_level >= 30 and self.player.WIS >= 14
                    and hasattr(item, 'buc') and not buc_known_to(item, self.player)):
                item.buc_known = True
                _buc = item.buc
                if _buc == 'blessed':
                    self.add_message("Your wisdom senses a holy aura.", 'success')
                elif _buc == 'cursed':
                    self.add_message("Your wisdom senses a dark aura.", 'warning')
            self._advance_turn()
        else:
            self.add_message(self.player.too_heavy_message(), 'warning')

    # ------------------------------------------------------------------
    # Duck of Doom — Munchkin reference. One per run, on a uniform-random
    # floor in {1..10}. Looks like an adorable yellow duckie sitting on
    # the floor. Pickup auto-equips it as cursed headgear: it does nothing
    # for the hero and takes up his head (Brandon 2026-11-16: "It's supposed
    # to SUCK"); only lifting its curse takes it off. Worn for 10,000 turns
    # (pet_system.DUCK_OF_DOOM_TURNS_REQUIRED) -> transforms into Waddlekind, a
    # psychic-pet that follows standard pet rules (evolves at L25 and
    # L55 into Drake of the Covenant -> Seraphimallard). Permadeath for
    # the run if the pet dies.
    # ------------------------------------------------------------------

    from pet_system import DUCK_OF_DOOM_TURNS_REQUIRED     # one number (pets.md)

    def _maybe_place_duck_of_doom(self, level: int):
        """Drop the Duck of Doom on its assigned floor (first entry only)."""
        if self._duck_of_doom_placed:
            return
        if level != self._duck_of_doom_floor:
            return
        # Skip if the player is already carrying or wearing one (defensive).
        head = self.player.armor_slots[0] if self.player.armor_slots else None
        if head is not None and getattr(head, 'id', '') == 'duck_of_doom':
            self._duck_of_doom_placed = True
            return
        if any(getattr(i, 'id', '') == 'duck_of_doom' for i in self.player.inventory):
            self._duck_of_doom_placed = True
            return
        # Pick a walkable floor tile away from the player.
        import json as _json
        from paths import data_path
        from items import Armor
        with open(data_path('data', 'items', 'armor.json'), encoding='utf-8') as _f:
            _armor_defs = _json.load(_f)
        _defn = {'id': 'duck_of_doom', **_armor_defs['duck_of_doom']}
        # Find a candidate tile: floor, not on player, not already occupied
        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        occupied |= self._occupants()     # the hero, pets and escorts
        occupied |= {(i.x, i.y) for i in self.ground_items}
        candidates = []
        for room in self.dungeon.rooms:
            for tx, ty in room.inner_tiles():
                if self.dungeon.is_walkable(tx, ty) and (tx, ty) not in occupied:
                    candidates.append((tx, ty))
        if not candidates:
            return  # nowhere to drop — give up silently
        spawn_x, spawn_y = random.choice(candidates)
        duck = Armor(_defn)
        duck.x, duck.y = spawn_x, spawn_y
        self.ground_items.append(duck)
        self._duck_of_doom_placed = True

    def _duck_of_doom_pickup(self, duck):
        """Intercept of normal pickup. The duck force-equips to the head
        slot, kicking the existing head armor (cursed or not) into
        inventory. The Duck is itself cursed, so try_unequip_slot will
        refuse to remove it through normal channels."""
        if not self._gate('swap', worn=self.player.armor_slots[0] is not None):
            return
        # Remove from ground
        if duck in self.ground_items:
            self.ground_items.remove(duck)
        # Force-displace the existing head armor (bypass try_unequip_slot
        # to allow displacing a cursed helmet — the Duck's magic
        # supersedes lesser curses).
        head_idx = 0  # 'head' is armor_slots[0]
        old = self.player.armor_slots[head_idx] if self.player.armor_slots else None
        if old is not None:
            self.player.armor_slots[head_idx] = None
            self.player.shed_worn_grants(old)
            # Try to put old into inventory; if over weight, drop on floor
            if not self.player.add_to_inventory(old):
                old.x, old.y = self.player.x, self.player.y
                self.ground_items.append(old)
                self.add_message(
                    f"The {self._display_name(old)} clatters to the floor.",
                    'warning')
        # Equip the Duck.
        duck.identified = False  # stays unknown until identified
        duck.id_level = max(getattr(duck, 'id_level', 0), 0)
        self.player.armor_slots[head_idx] = duck
        _snd.play('pickup')
        self.add_message(
            "The duckie hops onto your head! It feels… stuck. Heavy. Wrong.",
            'danger')
        self.add_message(
            "(You should know better than to pick up a duck in a dungeon.)",
            'warning')
        self._chron(
            'person', "Picked up a duck. It is on my head and will not come off.")
        # Start the quirk timer fresh.
        if not hasattr(self.player, 'quirk_progress') or self.player.quirk_progress is None:
            self.player.quirk_progress = {}
        self.player.quirk_progress['duck_of_doom_turns'] = 0
        self._seeker_event('duck_worn')
        self._advance_turn()

    def _duck_of_doom_tick(self):
        """Called once per turn from _advance_turn. If the Duck is on
        the head slot, advance the quirk counter; transform at 2026."""
        head = self.player.armor_slots[0] if self.player.armor_slots else None
        if head is None or getattr(head, 'id', '') != 'duck_of_doom':
            return
        if not hasattr(self.player, 'quirk_progress') or self.player.quirk_progress is None:
            self.player.quirk_progress = {}
        n = self.player.quirk_progress.get('duck_of_doom_turns', 0) + 1
        self.player.quirk_progress['duck_of_doom_turns'] = n
        if n >= self.DUCK_OF_DOOM_TURNS_REQUIRED:
            self._duck_of_doom_transform()

    def _duck_of_doom_transform(self):
        """At 10,000 turns, the Duck hatches: remove the item from the
        head slot and spawn a Waddlekind pet at the player's tile."""
        from pet_system import Pet
        self._seeker_event('duck_hatched')
        # Remove the duck from head; no inventory copy — the item is
        # CONSUMED by the transformation.
        head = self.player.armor_slots[0] if self.player.armor_slots else None
        if head is None or getattr(head, 'id', '') != 'duck_of_doom':
            return  # defensive; shouldn't happen
        self.player.armor_slots[0] = None
        # Clear the quirk counter so a second Duck (impossible in
        # normal play, but defensive) starts at 0.
        self.player.quirk_progress.pop('duck_of_doom_turns', None)
        # It hops down onto a free tile beside him, never his own (PET-12).
        _spot = self._escort_tile_near_hero() or (self.player.x, self.player.y)
        pet = Pet('duck_of_doom', *_spot)
        # It rode on his head for all 10,000 turns and learned what any
        # companion at his side would have (LORE NOT FLOOR: a fixed amount
        # from its own story, the same on any floor).
        from pet_system import DUCK_OF_DOOM_HATCH_XP
        pet.gain_xp(DUCK_OF_DOOM_HATCH_XP)
        self._companions_to_stasis()          # one companion at a time
        self.pets.append(pet)
        self.add_message(
            "The duckie's eyes glow. It hops off your head, suddenly weightless.",
            'success')
        self.add_message(
            f"Waddlekind has hatched! ({pet.name})",
            'success')
        self._chron(
            'person', "The duck on my head hatched: a celestial duckling that reads minds.")
        # Award the registered quirk so the unlock ceremony fires and the
        # Quirks menu shows this run's achievement as unlocked. The
        # mechanical "reward" (the pet) has already been spawned above,
        # so apply_fn is a no-op.
        qs = getattr(self, 'quirk_system', None)
        if qs is not None:
            qs._award('duck_of_doom', "The Duck of Doom", lambda pl: None)

    # ------------------------------------------------------------------
    # Lockpicking
    # ------------------------------------------------------------------

    def _find_adjacent_container(self):
        """Return a Container on the player's tile or any adjacent tile, or None."""
        px, py = self.player.x, self.player.y
        for item in self.ground_items:
            if not isinstance(item, Container) or item.opened:
                continue
            if abs(item.x - px) <= 1 and abs(item.y - py) <= 1:
                return item
        return None

    # Cache of chest-trap flavor-message -> trap 'type', built once from
    # data/chest_traps.json. Each trap has a unique 'message', so this is a
    # deterministic reverse lookup.
    _trap_msg_to_type_cache: dict | None = None

    @classmethod
    def _load_trap_msg_index(cls) -> dict:
        if cls._trap_msg_to_type_cache is None:
            try:
                from container_system import _load_trap_pool
                pool = _load_trap_pool()
                idx: dict = {}
                for _tier, traps in pool.items():
                    for t in traps:
                        msg = t.get('message')
                        ttype = t.get('type')
                        if msg and ttype:
                            idx[msg] = ttype
                cls._trap_msg_to_type_cache = idx
            except Exception:
                cls._trap_msg_to_type_cache = {}
        return cls._trap_msg_to_type_cache

    def _lookup_trap_type(self, messages) -> str:
        """Reverse-lookup the fired chest trap's 'type' from the flavor
        message the container system emitted on failure. Returns the trap
        type id (e.g. 'needle', 'blade', 'shock') or 'chest_trap' if the
        message isn't recognized (defensive fallback -- Job's Endurance
        still counts a generic entry, keeping the quirk unlockable even
        if a trap without a matching message ever appears)."""
        idx = self._load_trap_msg_index()
        for text, mtype in messages:
            if mtype != 'danger':
                continue
            hit = idx.get(text)
            if hit:
                return hit
        return 'chest_trap'

    def _lockpick(self):
        container = self._find_adjacent_container()
        if container is None:
            self.add_message("There is no container to pick nearby.", 'info')
            return

        # Mimic springs out on first interaction — surprise attack!
        if not self._gate('work'):
            return
        if container.is_mimic:
            from container_system import _spawn_mimic
            mimic = _spawn_mimic(container, self.monsters, self.dungeon_level,
                                     dungeon=self.dungeon, avoid=(self.player.x, self.player.y))
            self.ground_items.remove(container)
            # Surprise attack: 10-20% of player's max HP
            import random as _rng
            surprise_pct = _rng.uniform(0.10, 0.20)
            surprise_dmg = max(1, int(self.player.max_hp * surprise_pct))
            self.player.hp = max(1, self.player.hp - surprise_dmg)
            mname = mimic.name if mimic else 'mimic'
            self.add_message(
                f"The {container.name} springs to life -- it's {self._a_or_an(mname)}!", 'danger'
            )
            self.add_message(
                f"It strikes before you can react! ({surprise_dmg} damage)", 'danger'
            )
            _snd.play('monster_hit')
            self._advance_turn()
            return

        # Chain-equip passive: solomonic_key (Ring of Solomon T5).
        # 1/floor: bypass any lock in sight, no quiz. Yields chain-3 loot.
        try:
            from chain_passives import consume_passive_charge
            if consume_passive_charge(self.player, 'solomonic_key'):
                cx, cy = container.x, container.y
                from container_system import _handle_success
                _result = {'status': 'pending', 'loot': [], 'gold': 0, 'messages': []}
                def _solom_cb(res):
                    _result.update(res)
                # (A stray fifth argument made this raise TypeError after
                # the floor's charge was already spent.)
                _handle_success(self.player, container, self.dungeon, _solom_cb)
                self.ground_items.remove(container)
                for text, mtype in _result['messages']:
                    self.add_message(text, mtype)
                self._learn_loot_kinds(_result['loot'])
                for loot_item in _result['loot']:
                    loot_item.x, loot_item.y = cx, cy
                    self.ground_items.append(loot_item)
                    self.add_message(f"You find {self._display_name(loot_item)}!", 'loot')
                if _result['gold'] > 0:
                    from items import add_gold_to_tile
                    add_gold_to_tile(self.ground_items, _result['gold'], cx, cy)
                self.add_message(
                    "The Ring of Solomon hums; the lock opens at a touch!", 'success')
                self._advance_turn()
                return
        except ImportError:
            pass

        # Already unlocked (Knock / Wand of Opening): it opens at a touch.
        if not getattr(container, 'locked', True):
            self._open_unlocked_chest(container)
            self._advance_turn()
            return

        # Master Lockpick is permanent; no charge check.
        # Post-2026-05-19: escalator-chain quiz. Chain reached drives loot
        # quality (chain 0 = empty open; chain 5 = master thief, bonus item).
        self.quiz_title = f"PICKING {container.name.upper()}  --  ECONOMICS"
        self.state = STATE_QUIZ

        def on_complete(result: dict):
            self.state = STATE_PLAYER
            for text, mtype in result['messages']:
                self.add_message(text, mtype)

            # v2.6.6: result carries loot on success (non-empty), or [] on
            # failure. Failure ALSO fires a trap keyed to chest tier -- the
            # trap dict + damage messages are already in result['messages'].
            # container_system tags the success case with a 'success' message
            # ("The lock yields!") and the failure case with a 'warning'
            # ("You fumble the lock..."). That message-type flag is the
            # canonical signal -- loot/gold rolls can legitimately be empty
            # on a success (unlucky loot roll) or non-empty on failure never.
            msgs = result.get('messages', [])
            success = any(mtype == 'success' for _, mtype in msgs)
            if result['status'] == 'opened':
                cx, cy = container.x, container.y
                self.ground_items.remove(container)
                _FRAGILE = ('potion', 'scroll')
                self._learn_loot_kinds(result['loot'])
                for loot_item in result['loot']:
                    if getattr(container, 'bash_damaged', False) \
                            and getattr(loot_item, 'item_class', '') in _FRAGILE:
                        self.add_message(
                            f"A shattered {self._display_name(loot_item)} lies in the wreckage.", 'warning'
                        )
                        continue
                    loot_item.x, loot_item.y = cx, cy
                    self.ground_items.append(loot_item)
                    self.add_message(f"You find {self._display_name(loot_item)}!", 'loot')
                if result['gold'] > 0:
                    from items import add_gold_to_tile
                    add_gold_to_tile(self.ground_items, result['gold'], cx, cy)
                if success:
                    self._seeker_event('lockpick')
                _qs_lk = getattr(self, 'quirk_system', None)
                if _qs_lk:
                    if success:
                        _qs_lk.on_lockpick_success()
                    else:
                        _qs_lk.on_lockpick_fail(container.id, self.dungeon_level)
                        # Signal to quirk system that a trap fired. Job's
                        # Endurance wants distinct trap TYPES -- a static
                        # 'chest_fail' would collapse them all into one.
                        # Reverse-lookup the trap from chest_traps.json via
                        # the danger-tagged flavor message the container
                        # system emitted (each trap has a unique message).
                        if hasattr(_qs_lk, 'on_trap_triggered'):
                            trap_type = self._lookup_trap_type(msgs)
                            if trap_type:
                                _qs_lk.on_trap_triggered(trap_type)

            self._advance_turn()

        attempt_lockpick(
            self.player, container,
            self.quiz_engine, self.dungeon, self.monsters,
            on_complete
        )

    def _open_unlocked_chest(self, container) -> None:
        """Knock and the Wand of Opening (call 11): the lock gives way by
        magic, so the chest opens where it stands as a picked lock would
        (the full haul, no trap). A mimic is no chest: the magic wakes it.
        Does not spend the turn; the caller does."""
        container.locked = False
        if container in self.ground_items:
            self.ground_items.remove(container)
        if getattr(container, 'is_mimic', False):
            from container_system import _spawn_mimic
            mimic = _spawn_mimic(container, self.monsters, self.dungeon_level,
                                 dungeon=self.dungeon,
                                 avoid=(self.player.x, self.player.y))
            mname = mimic.name if mimic else 'mimic'
            self.add_message(
                f"The {self._bare_name(container)} springs to life -- it's "
                f"{self._a_or_an(mname)}!", 'danger')
            return
        from container_system import _handle_success
        cx, cy = container.x, container.y
        result = {'loot': [], 'gold': 0, 'messages': []}
        _handle_success(self.player, container, self.dungeon, result.update)
        self.add_message(f"The {self._bare_name(container)} swings open.", 'success')
        self._learn_loot_kinds(result['loot'])
        for loot_item in result['loot']:
            loot_item.x, loot_item.y = cx, cy
            self.ground_items.append(loot_item)
            self.add_message(f"You find {self._display_name(loot_item)}!", 'loot')
        if result['gold'] > 0:
            from items import add_gold_to_tile
            add_gold_to_tile(self.ground_items, result['gold'], cx, cy)
            self.add_message(f"You find {result['gold']:,} gold coins!", 'loot')

    # ------------------------------------------------------------------
    # Harvest
    # ------------------------------------------------------------------

    def _harvest(self):
        px, py = self.player.x, self.player.y
        corpse = next(
            (i for i in self.ground_items
             if isinstance(i, Corpse) and i.x == px and i.y == py),
            None
        )
        if corpse is None:
            self.add_message("There is no corpse here to harvest.", 'info')
            return
        # A person (a brigand, a knight, a cultist, an elf, Gilt Varro) is
        # never harvested (Brandon, 2026-11-16: "that's weird, we're not
        # cannibals"): H searches the body for what he carried instead.
        if not self._gate('work'):
            return
        from food_system import corpse_yield, corpse_is_person
        if corpse_is_person(corpse):
            self._search_corpse(corpse)
            return
        # A being of an encounter with no family (a pilgrim, a trader) has
        # no kin in the kitchen: nothing to harvest, and no question asked or
        # corpse spent on it (it gave Acid Blob Bladder: bug bash 3.5.1 A).
        if corpse_yield(corpse) is None:
            self.add_message(f"There is nothing on the {corpse.name} you would cook.", 'info')
            return
        # Every corpse yields its kin's ingredient (data/items/harvest_map.json:
        # every goblin gives Goblin Gristle); a boss with a trophy gives the
        # trophy. The corpse is used up before the question.
        self.ground_items.remove(corpse)
        # +5s harvest timer bonus if monster has been lore-identified
        _lore_known = getattr(self.player, 'lore_known_monster_ids', set())
        _lore_bonus = 5 if getattr(corpse, 'monster_id', '') in _lore_known else 0
        # Butchered Before (src/butchered.py): a kind identified and
        # harvested right once is harvested now with no question, and the
        # turn passes as for a right answer.
        from food_system import harvest_is_free
        import butchered as _butchered
        free = harvest_is_free(self.player, corpse)
        if free:
            # Said the first free harvest of each kind only (said_once.py).
            _free_line = _butchered.fires_line(corpse, self.player)
            if _free_line:
                self.add_message(_free_line, 'info')
        else:
            self.quiz_title = f"HARVESTING {corpse.name.upper()}  --  ANIMAL"
            self.state = STATE_QUIZ

        def on_complete(ingredients_list, message: str):
            """New 2026-05-31 callback: receives a LIST of fresh Ingredient
            instances (may be empty for T0 ruined harvest). Each is added
            individually; overflow goes to ground."""
            self.state = STATE_PLAYER
            success = bool(ingredients_list)
            self.add_message(message, 'loot' if success else 'warning')
            if success:
                # A free harvest is still a harvest (the Seeker's harvest
                # count), but no question was answered: no quiz_answer event.
                self._seeker_event('harvest', monster=getattr(corpse, 'monster_id', None),
                                   free=free)
            _qs_harv = getattr(self, 'quirk_system', None)
            if _qs_harv:
                _mon_def = getattr(corpse, 'monster_def', {}) or {}
                _attacks = _mon_def.get('attacks', [])
                _applies_poison = any(
                    atk.get('effect') == 'poisoned' for atk in _attacks
                    if isinstance(atk, dict)
                )
                _qs_harv.on_harvest(
                    monster_kind=corpse.monster_id,
                    success=success,
                    monster_applies_poisoned=_applies_poison,
                )
            for ingredient in ingredients_list:
                # Where it was harvested (the deepest floor reached so far):
                # a part saved for a dish many floors down is counted by the
                # Seeker's Worth the Wait (_cook_facts). A stack keeps its
                # oldest stamp (Player.add_to_inventory).
                ingredient.harvest_floor = int(getattr(self.player, 'deepest_floor_reached', 1) or 1)
                if not self.player.add_to_inventory(ingredient):
                    self.ground_items.append(ingredient)
                    ingredient.x, ingredient.y = px, py
                    self.add_message(
                        f"Too heavy: the {ingredient.name} stays on the floor "
                        f"(your limit is {self.player.get_carry_limit()}).", 'warning'
                    )
            self._advance_turn()

        harvest_corpse(self.player, corpse, self.quiz_engine, on_complete,
                       extra_seconds=_lore_bonus)

    def _search_corpse(self, corpse):
        """H on a person's body: take what he carried, like picking it up
        (food_system.search_corpse: a couple of ordinary finds of the floor's
        band). No question; the body is used up and the turn passes. What
        does not fit stays on the floor."""
        from food_system import search_corpse
        px, py = self.player.x, self.player.y
        if corpse in self.ground_items:
            self.ground_items.remove(corpse)
        items, message = search_corpse(self.player, corpse, int(getattr(self, 'dungeon_level', 1) or 1))
        self.add_message(message, 'loot' if items else 'info')
        for item in items:
            if not self.player.add_to_inventory(item):
                item.x, item.y = px, py
                self.ground_items.append(item)
                self.add_message(
                    f"Too heavy: the {self._display_name(item)} stays on the floor "
                    f"(your limit is {self.player.get_carry_limit()}).", 'warning')
        self._advance_turn()

    # ------------------------------------------------------------------
    # Cook menu
    # ------------------------------------------------------------------

    # The cook menu (C) is game_menus._open_cook_menu / _cook_menu_input and
    # game_render._draw_cook_menu: a tab for each main benefit
    # (kitchen.MENU_TABS: HP / SP / MP / Stat / Special), each with what is
    # ready, what is being built toward and the legendary feasts. Every dish,
    # single ones included, is cooked through _cook_compound.

    def _cook_item(self, ingredient):
        # Guard: only consume the ingredient if it has a dish of its own
        # (every kitchen ingredient does; an unknown old id must NOT be
        # silently destroyed by a single cook).
        if not self._gate('work'):
            return
        from food_system import _find_recipe_for_ingredient, _recipe_quiz_tier, RUINED_PREFIX
        _recipe_for_quirk = _find_recipe_for_ingredient(ingredient)
        if _recipe_for_quirk is None:
            self.state = STATE_PLAYER
            self.add_message(
                f"The {ingredient.name} can't be cooked alone -- eat it raw, "
                f"or combine it into a recipe.", 'info')
            return
        self.player.remove_from_inventory(ingredient)
        self.quiz_title = f"COOKING {ingredient.name.upper()}  --  COOKING"
        self.state = STATE_QUIZ

        # The dish's tier (kitchen.dish_tier: its deepest ingredient's band,
        # a tier more for a big dish) is its "quality" for the cooking quirks.
        _outcome_tier = _recipe_quiz_tier(_recipe_for_quirk)
        # (the ingredient has just left the pack: its own stamp is read)
        _facts = _cook_facts(self.player, _recipe_for_quirk)
        _hf = getattr(ingredient, 'harvest_floor', None)
        if _hf:
            _facts['carried'] = max(0, int(getattr(self.player, 'deepest_floor_reached', 1) or 1)
                                    - int(_hf))

        def on_complete(messages: list[str]):
            self.state = STATE_PLAYER
            _ruined = bool(messages) and str(messages[0]).startswith(RUINED_PREFIX)
            for i, msg in enumerate(messages):
                self.add_message(msg, 'warning' if (i == 0 and _ruined) else 'success')
            if not _ruined:
                self._seeker_event('cooked', recipe=_recipe_for_quirk.get('id')
                                   or _recipe_for_quirk.get('name') or ingredient.id, **_facts)
            # Notify quirk system. v2.6.4: quality = outcome tier on success,
            # 0 when ruined. Derive bonus_type from the outcome fields so
            # Circe (5 distinct bonus categories) can actually unlock.
            _qs_cook = getattr(self, 'quirk_system', None)
            if _qs_cook:
                _quality = 0 if _ruined else _outcome_tier
                _bonus_type = _outcome_bonus_category(_recipe_for_quirk) if not _ruined else 'ruined'
                _qs_cook.on_food_eaten(
                    quality=_quality,
                    source_monster=getattr(ingredient, 'source_monster', ''),
                    bonus_type=_bonus_type,
                    ingredient_id=ingredient.id,
                    parts=tuple(_kitchen_parts(_recipe_for_quirk)),
                    rung=(_recipe_for_quirk or {}).get('rung'),
                )
            self._advance_turn()

        # NOTE: no menu reaches _cook_item (the cook menu cooks every dish,
        # single ones included, through _cook_compound). Kept as a safety net
        # with the same quirk wiring.
        cook_ingredient(self.player, ingredient, self.quiz_engine, on_complete)

    def _cook_compound(self, recipe: dict):
        if not self._gate('work'):
            return
        self.quiz_title = f"PREPARING {recipe['name'].upper()}  --  COOKING"
        self.state = STATE_QUIZ

        # The dish's tier is its "quality" for the cooking quirks. Snapshot
        # the first ingredient and the creature it came from for the quirk
        # callback now: cook_compound_recipe takes the ingredients out of
        # the pack before the question.
        from food_system import _recipe_quiz_tier, RUINED_PREFIX
        from items import Ingredient
        import kitchen as _kitchen
        _outcome_tier = _recipe_quiz_tier(recipe)
        _ing_ids = list(recipe.get('ingredients', []))
        # Anchor ingredient = the first listed. source_monster comes from the
        # actual Ingredient in the pack (the creature it was harvested from).
        _anchor_id = _ing_ids[0] if _ing_ids else ''
        _facts = _cook_facts(self.player, recipe)
        _source_monster = ''
        for _it in self.player.inventory:
            if isinstance(_it, Ingredient) and _kitchen.resolve(_it.id) == _anchor_id:
                _source_monster = getattr(_it, 'source_monster', '') or ''
                break

        def on_complete(messages: list[str]):
            self.state = STATE_PLAYER
            _ruined = bool(messages) and str(messages[0]).startswith(RUINED_PREFIX)
            for i, msg in enumerate(messages):
                self.add_message(msg, 'warning' if (i == 0 and _ruined) else 'success')
            # A dish cooked to carry that the pack could not take (parts weigh
            # nothing, so it can outweigh them: kitchen.make_to_carry) is set
            # down at the hero's feet.
            for _food in _kitchen.take_set_down(self.player):
                _food.x, _food.y = self.player.x, self.player.y
                self.ground_items.append(_food)
            if not getattr(self, '_chronicle_first_compound', False):
                self._chronicle_first_compound = True
                self._chron('milestone', f"Cooked my first proper recipe: {recipe['name']}.",
                            once='first_compound')
            # Track discovered recipes: those cooked, not ruined (the list's
            # own word, "successfully cooked", and the Seeker's count;
            # bug bash 3.5.1 A).
            rname = recipe.get('name', '')
            if rname and not _ruined and rname not in self._cooked_recipes:
                self._cooked_recipes.append(rname)
            if not _ruined:
                self._seeker_event('cooked', recipe=recipe.get('id') or rname, **_facts)
            # Notify quirk system (previously unreachable path: Tantalus,
            # Persephone, Circe all hang off on_food_eaten). Quality = outcome
            # tier on success, 0 when ruined. bonus_type derived from the
            # v2.6.4 outcome shape (Circe wants 5 distinct categories).
            # A dish cooked to carry is not eaten here (kitchen.makes): it
            # counts when the food it made is eaten.
            _qs_cook = getattr(self, 'quirk_system', None)
            if _qs_cook and not (_kitchen.makes(recipe) and not _ruined):
                _quality = 0 if _ruined else _outcome_tier
                _bonus_type = _outcome_bonus_category(recipe) if not _ruined else 'ruined'
                _qs_cook.on_food_eaten(
                    quality=_quality,
                    source_monster=_source_monster,
                    bonus_type=_bonus_type,
                    ingredient_id=_anchor_id,
                    parts=tuple(_kitchen.parts(recipe)),
                    rung=_kitchen.rung_of(recipe),
                )
            self._advance_turn()

        cook_compound_recipe(self.player, recipe, self.player.inventory, self.quiz_engine, on_complete)

    # ------------------------------------------------------------------
    # Eat menu  (z key)
    # ------------------------------------------------------------------

    # One combined list: raw ingredients sit WITH the rations instead of on a
    # separate "Raw Ingredients" tab (2026-06-07).
    _EAT_TABS = [
        ('Food', lambda i: isinstance(i, (Food, Ingredient))),
    ]

    # ------------------------------------------------------------------
    # Quaff menu  (Q key)
    # ------------------------------------------------------------------

    _BENEFICIAL_EFFECTS = frozenset({
        'heal', 'extra_heal', 'full_heal', 'restore_sp', 'restore_mp', 'brilliance_mp',
        'cure_poison', 'cure_disease', 'cure_all',
        'haste', 'invisibility', 'regeneration',
        'heroism', 'brilliance', 'levitation', 'see_invisible',
        'restore_str', 'gain_level',
        'fire_resist', 'cold_resist', 'shock_resist',
        # MONSTERS AND MAGIC 2026-11-19 (food_system._WARD_POTIONS)
        'wakeful', 'fearless', 'stoneproof', 'clear_mind', 'antidote', 'fireproof',
        'styx_dipped', 'restoration', 'treasure_sight',
    })

    # Shared a-z key map for all item menus (26 items per page)
    _AZ_KEYS = {
        pygame.K_a: 0,  pygame.K_b: 1,  pygame.K_c: 2,  pygame.K_d: 3,
        pygame.K_e: 4,  pygame.K_f: 5,  pygame.K_g: 6,  pygame.K_h: 7,
        pygame.K_i: 8,  pygame.K_j: 9,  pygame.K_k: 10, pygame.K_l: 11,
        pygame.K_m: 12, pygame.K_n: 13, pygame.K_o: 14, pygame.K_p: 15,
        pygame.K_q: 16, pygame.K_r: 17, pygame.K_s: 18, pygame.K_t: 19,
        pygame.K_u: 20, pygame.K_v: 21, pygame.K_w: 22, pygame.K_x: 23,
        pygame.K_y: 24, pygame.K_z: 25,
    }

    _cycle_tab = staticmethod(cycle_tab)

    # ------------------------------------------------------------------
    # Throw Potion  (T key)  -- helpers/openers/confirms live in CombatMixin.
    # ``_THROW_TABS`` stays here because MenuMixin and RenderMixin read it.
    # ------------------------------------------------------------------

    _THROW_TABS = [
        ('Potions', lambda i: isinstance(i, Potion)),
        # Oil, holy water and acid, thrown for their damage (coatings.py).
        ('Flasks',  lambda i: not isinstance(i, (Potion, Weapon)) and _is_thrown_flask(i)),
        ('Weapons', lambda i: isinstance(i, Weapon)),
        ('Other',   lambda i: not isinstance(i, (Potion, Weapon)) and not _is_thrown_flask(i)),
    ]

    # ------------------------------------------------------------------
    # Tile interactions  (D key -- fountain/grave/throne)
    # ------------------------------------------------------------------

    def _interact_tile(self):
        """Interact with the tile the player is standing on (fountain/grave/throne)."""
        tile = self.dungeon.tiles[self.player.y][self.player.x]
        if tile == FOUNTAIN:
            self._drink_fountain()
        elif tile == GRAVE:
            self._dig_grave()
        elif tile == THRONE:
            self._sit_throne()
        elif self._lore_fixture_offer():
            pass                      # a lore fixture beside you (game_lore_fixtures.py)
        else:
            self.add_message("There's nothing to interact with here.", 'info')

    # ------------------------------------------------------------------
    # Recall Lore
    # ------------------------------------------------------------------

    def _has_tablet_of_destinies(self) -> bool:
        """Check if player is carrying the Tablet of Destinies artifact."""
        return any(getattr(i, 'id', '') == 'tablet_of_destinies' for i in self.player.inventory)

    def _on_quiz_answer(self, is_correct: bool):
        """Fired after every individual quiz answer to tally global stats."""
        qe = self.quiz_engine
        # The Lore Codex lists every topic a quiz has asked from.
        import topic_cards
        topic_cards.note_met(self.player, getattr(qe, 'subject', ''),
                             (qe.current_question or {}).get('topic'))
        if is_correct:
            self.correct_answers += 1
            # In a fight each right answer is a link, and the links climb.
            if getattr(qe, 'subject', '') == 'math' and getattr(qe, 'chain', 0):
                _snd.play_chain(qe.chain)
            else:
                _snd.play('quiz_correct')
            # Subject mastery: a (subject, tier) just cleared this run -- every
            # distinct question at that tier answered correctly. Announce it; the
            # tier now auto-succeeds for the rest of the run.
            jm = getattr(qe, 'just_mastered', None)
            if jm:
                msubj, mtier = jm
                self._seeker_event('subject_cleared', subject=msubj, tier=int(mtier))
                # "AI", not "Ai" (str.title); other subjects are one word.
                name = 'AI' if str(msubj).lower() == 'ai' else str(msubj).title()
                if msubj == 'math':
                    # Combat is never answered for you: the deck comes
                    # round again.
                    self.add_message(
                        f"TIER {mtier} MATH CLEARED -- every sum at this tier "
                        f"answered. They come round again.", 'success')
                elif msubj == 'philosophy':
                    # The tier's trait: +1 WIS, and its items name
                    # themselves from now on (philosophy_mastery.py).
                    self.add_message(
                        f"TIER {mtier} PHILOSOPHY CLEARED -- every question at this "
                        f"tier answered this run.", 'success')
                    self._philosophy_mastery_check()
                else:
                    self.add_message(
                        f"TIER {mtier} {name.upper()} CLEARED -- auto-passes for the "
                        f"rest of this run.", 'success')
                qe.just_mastered = None
        else:
            self.wrong_answers += 1
            _snd.play('quiz_wrong')
            # Store missed question for post-death review
            q = qe.current_question
            if q:
                self.missed_questions.append({
                    'subject': qe.subject,
                    'question': q.get('question', ''),
                    'correct': str(q.get('answer', '')),
                    'chosen': qe.last_answer,
                    'context': q.get('context', ''),
                    # Teaching cards (2026-10-18): the review shows the one
                    # sentence that teaches this fact, and C opens the card.
                    'topic': q.get('topic'),
                    'lesson': qe.lesson_for(q) or '',
                })
        # Per-subject + per-tier stats for the Discoveries panel.
        subj = (qe.subject or 'unknown')
        tier = int(getattr(qe, 'tier', 1) or 1)
        # The Seeker's achievements (game_seeker.py): every answer counts.
        self._seeker_event('quiz_answer', subject=subj, correct=bool(is_correct), tier=tier,
                           chain=int(getattr(qe, 'chain', 0) or 0),
                           mode=getattr(getattr(qe, 'mode', None), 'value', None))
        s = self.quiz_stats.setdefault(subj, {
            'correct': 0, 'wrong': 0,
            't1c': 0, 't1w': 0, 't2c': 0, 't2w': 0,
            't3c': 0, 't3w': 0, 't4c': 0, 't4w': 0,
            't5c': 0, 't5w': 0,
        })
        if is_correct:
            s['correct'] = s.get('correct', 0) + 1
            s[f't{tier}c'] = s.get(f't{tier}c', 0) + 1
        else:
            s['wrong'] = s.get('wrong', 0) + 1
            s[f't{tier}w'] = s.get(f't{tier}w', 0) + 1
        # Quirk notifications
        qe = self.quiz_engine
        qs = getattr(self, 'quirk_system', None)
        if qs and self.player:
            qs.on_quiz_answer(
                subject=qe.subject,
                correct=is_correct,
                chain=qe.chain,
                while_blinded=self.player.has_effect('blinded'),
                while_confused=self.player.has_effect('confused'),
                while_hallucinating=(self.player.has_effect('hallucinating') or
                                     self.player.has_effect('hallucinating_pot')),
                while_feared=self.player.has_effect('feared'),
                wrong_this_session=qe.asked_count - qe.correct_count,
                score_this_session=qe.score,
            )

    def _on_quiz_complete(self, result, mode: str, subject: str,
                          correct_count: int, wrong_count: int):
        """Fired once when a quiz session ends — drives per-session quirks (Apollo, Cassandra)."""
        qs = getattr(self, 'quirk_system', None)
        if not (qs and self.player):
            return
        qs.on_quiz_complete(
            mode=mode,
            subject=subject,
            score=result.score,
            correct_count=correct_count,
            wrong_count=wrong_count,
            success=result.success,
            while_blinded=self.player.has_effect('blinded'),
            while_confused=self.player.has_effect('confused'),
            while_hallucinating=(self.player.has_effect('hallucinating') or
                                 self.player.has_effect('hallucinating_pot')),
        )


    # ------------------------------------------------------------------
    # XYZZY — Hack Reality (hidden feature)
    # ------------------------------------------------------------------

    def _open_xyzzy_input(self):
        """Open the hidden green terminal for entering the magic word."""
        self._xyzzy_text = ''
        self._xyzzy_blink = 0
        self.state = STATE_XYZZY_INPUT

    def _start_hack_reality(self):
        """Begin a Hack Reality session -- escalator chain AI quiz. Cooldown-gated."""
        if self.player.hack_reality_cooldown > 0:
            self.add_message("Reality is still stabilizing...", 'warning')
            self.state = STATE_PLAYER
            return
        if not self._gate('power'):
            return
        self.add_message("You speak the First Word. Reality shudders...", 'info')
        self.quiz_title = "HACK REALITY  --  AI"
        self.state = STATE_QUIZ

        def on_complete(result):
            chain = result.score
            self._resolve_hack_reality(chain)
            self.state = STATE_HACK_REALITY
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='escalator_chain',
            subject='ai',
            tier=1,
            callback=on_complete,
            max_chain=5,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('ai'),
            base_seconds=self.player.get_quiz_timer('ai'),
        )

    def _resolve_hack_reality(self, chain: int):
        """Apply XYZZY hack reality rewards. Tier 1 always granted; tiers 2-5 once only."""
        import random as _rng
        self._seeker_event('xyzzy', chain=int(chain))
        p = self.player

        # Cooldown: long (150-300 turns); longer for better rewards
        if chain == 0:
            p.hack_reality_cooldown = 100
            self.add_message("SEGFAULT. Reality rejects your invocation.", 'warning')
            self._hack_result_lines = [("XYZZY FAILED", (255, 60, 60))]
            self._hack_result_chain = 0
            return

        p.hack_reality_cooldown = 150 + chain * 30   # 180 .. 300 turns
        if not getattr(self, '_chronicle_first_xyzzy', False):
            self._chronicle_first_xyzzy = True
            self._chron('notice', "Spoke XYZZY, an old word of power. Reality flickered and changed.")

        msgs = []
        result_lines = []

        _HACK_LABELS = {
            1: "ECHO",
            2: "RESONANCE",
            3: "CONVERGENCE",
            4: "TRANSCENDENCE",
            5: "SINGULARITY",
        }
        result_lines.append((_HACK_LABELS.get(chain, "XYZZY"), (0, 255, 180)))

        # --- Tier 1 (always): Full HP/SP/MP restore, remove ALL status effects ---
        p.hp = p.max_hp
        p.sp = p.max_sp
        p.mp = p.max_mp
        from status_effects import ailments_on
        _ALL_NEGATIVES = ailments_on(p)
        removed = []
        for neg in _ALL_NEGATIVES:
            if p.status_effects.get(neg, 0) > 0:
                p.status_effects.pop(neg, None)
                removed.append(neg)
        result_lines.append(("Reality rewrites your body: HP/SP/MP fully restored", (100, 255, 160)))
        if removed:
            result_lines.append((f"Purged: {', '.join(removed)}", (180, 255, 180)))
        msgs.append("The First Word restores you completely.")

        # --- Tier 2 (once): Random permanent positive status effect ---
        if chain >= 2 and 2 not in p.hack_tiers_claimed:
            p.hack_tiers_claimed.add(2)
            _POSITIVE_EFFECTS = [
                ('regenerating', 'Regeneration'),
                ('hasted', 'Haste'),
                ('see_invisible', 'See Invisible'),
                ('fire_shield', 'Fire Shield'),
                ('cold_shield', 'Cold Shield'),
                ('reflecting', 'Reflection'),
                ('displacement', 'Displacement'),
                ('drain_resist', 'Drain Resistance'),
            ]
            eff_id, eff_name = _rng.choice(_POSITIVE_EFFECTS)
            p.add_effect(eff_id, -1)  # -1 = permanent
            result_lines.append((f"Permanent effect gained: {eff_name}", (100, 200, 255)))
            msgs.append(f"Reality grants you permanent {eff_name}!")

        # --- Tier 3 (once): Boost ALL stats by 5 ---
        if chain >= 3 and 3 not in p.hack_tiers_claimed:
            p.hack_tiers_claimed.add(3)
            for stat in ('STR', 'CON', 'DEX', 'INT', 'WIS', 'PER'):
                p.apply_stat_bonus(stat, 5)
            result_lines.append(("All stats permanently +5!", (255, 220, 80)))
            msgs.append("Reality rewrites your very essence — all stats +5!")

        # --- Tier 4 (once): Random legendary item ---
        if chain >= 4 and 4 not in p.hack_tiers_claimed:
            p.hack_tiers_claimed.add(4)
            item = self._hack_reality_spawn_legendary()
            if item:
                _hn = self._display_name(item)
                result_lines.append((f"Materialized: {_hn}", (255, 180, 255)))
                msgs.append(f"Reality bends — {_hn} materializes at your feet!")
            else:
                # Fallback: extra +3 to all stats
                for stat in ('STR', 'CON', 'DEX', 'INT', 'WIS', 'PER'):
                    p.apply_stat_bonus(stat, 3)
                result_lines.append(("No legendary found — all stats +3 instead!", (255, 220, 80)))
                msgs.append("Reality overflows — all stats +3!")

        # --- Tier 5 (once): Summon Fenrir wolf pet ---
        if chain >= 5 and 5 not in p.hack_tiers_claimed:
            p.hack_tiers_claimed.add(5)
            fenrir = self._spawn_fenrir_pet()
            if fenrir:
                result_lines.append(("Fenrir, the World-Devourer, answers your call!", (180, 200, 255)))
                msgs.append("A colossal wolf tears through the fabric of reality — Fenrir is yours!")
            else:
                # Fallback if no room
                for stat in ('STR', 'CON', 'DEX', 'INT', 'WIS', 'PER'):
                    p.apply_stat_bonus(stat, 3)
                result_lines.append(("No room for Fenrir — all stats +3 instead!", (255, 220, 80)))
                msgs.append("Fenrir's howl echoes but fades — reality compensates with raw power.")

        # Re-restore to full after stat bonuses may have raised maximums
        p.hp = p.max_hp
        p.sp = p.max_sp
        p.mp = p.max_mp

        for msg in msgs:
            self.add_message(msg, 'success')

        self._hack_result_lines = result_lines
        self._hack_result_chain = chain

    def _hack_reality_spawn_legendary(self):
        """Spawn a random named-legendary item at the player's feet."""
        import random as _rng
        from items import load_items, copy_at
        _MATERIAL_PREFIXES = ('iron_', 'steel_', 'mithril_', 'adamantine_',
                              'dragonbone_', 'bronze_', 'elven_', 'orcish_', 'dwarven_')
        p = self.player
        legendary_pool = []
        for cls_name in ('weapon', 'armor', 'shield', 'accessory', 'wand', 'scroll', 'ammo'):
            try:
                for item in load_items(cls_name):
                    if getattr(item, 'container_loot_tier', '') == 'legendary':
                        if not any(item.id.startswith(pfx) for pfx in _MATERIAL_PREFIXES):
                            legendary_pool.append(item)
            except FileNotFoundError:
                pass
        if not legendary_pool:
            return None
        template = _rng.choice(legendary_pool)
        item = copy_at(template, p.x, p.y)
        self.ground_items.append(item)
        return item

    def _spawn_fenrir_pet(self):
        """Spawn Fenrir wolf pet near the player. Returns the pet or None."""
        px, py = self.player.x, self.player.y
        # Find a free walkable tile near the player
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                nx, ny = px + dx, py + dy
                if nx == px and ny == py:
                    continue
                if not self.dungeon.is_walkable(nx, ny):
                    continue
                if monster_at_tile(self.monsters, nx, ny) is not None:
                    continue
                if (nx, ny) in self._occupants(hero=False):
                    continue
                fenrir = FenrirPet(nx, ny)
                self.pets.append(fenrir)
                return fenrir
        return None


    # ------------------------------------------------------------------
    # Quirks screen
    # ------------------------------------------------------------------

    def _open_quirks_screen(self):
        self._quirks_scroll = 0
        self._quirks_sel = 0
        qs = getattr(self, 'quirk_system', None)
        if qs:
            self._quirks_data = qs.get_all_quirk_info()
        else:
            self._quirks_data = []
        self.state = STATE_QUIRKS

    # ------------------------------------------------------------------
    # Character sheet  (@)
    # ------------------------------------------------------------------

    _CHARSHEET_PACK_FILTERS = ('all', 'gear', 'food', 'lore')

    def _open_character_sheet(self):
        self._charsheet_scroll = 0
        self._charsheet_focus = 'loadout'
        self._charsheet_loadout_idx = 0
        self._charsheet_pack_idx = 0
        self._charsheet_action_idx = 0
        self._charsheet_action_source = 'loadout'
        self._charsheet_pack_scroll = 0
        self._charsheet_pack_filter = 'all'
        self._item_feedback = []
        entries = self._charsheet_loadout_entries()
        for idx, entry in enumerate(entries):
            if entry.get('item') is not None:
                self._charsheet_loadout_idx = idx
                break
        self.state = STATE_CHARACTER_SHEET

    def _charsheet_loadout_entries(self):
        from items import ARMOR_SLOTS
        import gear
        p = self.player
        rows = [
            {'label': 'Weapon', 'slot': 'weapon', 'item': p.weapon},
            # The weapon At Your Back (game_dressing.py): carried in the
            # pack, S swaps it into the hand. Away (dropped, thrown, stolen)
            # it is named "(not carried)" and has no actions (loadouts.py).
            {'label': 'Back', 'slot': 'readied', 'item': p.readied_weapon,
             'away': self._readied_away()},
            {'label': 'Ranged', 'slot': 'ranged_weapon', 'item': p.ranged_weapon},
            # The off hand: its row is named for what is in it (a torch is
            # a Light, Joan's standard a Standard: gear.off_hand_word).
            {'label': gear.off_hand_word(p.shield) if p.shield is not None else 'Shield',
             'slot': 'shield', 'item': p.shield},
        ]
        armor_labels = {
            'head': 'Head', 'body': 'Body', 'arms': 'Arms', 'hands': 'Hands',
            'legs': 'Legs', 'feet': 'Feet', 'cloak': 'Cloak', 'shirt': 'Shirt',
        }
        for idx, slot in enumerate(ARMOR_SLOTS):
            rows.append({
                'label': armor_labels.get(slot, slot.title()),
                'slot': slot,
                'item': p.armor_slots[idx],
            })
        rows.append({'label': 'Amulet', 'slot': 'amulet', 'item': p.amulet_slot})
        rows.append({'label': 'Belt', 'slot': 'belt', 'item': getattr(p, 'belt_slot', None)})
        for idx, item in enumerate(p.accessory_slots):
            rows.append({'label': f'Ring {idx + 1}', 'slot': f'accessory_{idx}', 'item': item})
        return rows

    def _charsheet_current_pack_filter(self) -> str:
        active = getattr(self, '_charsheet_pack_filter', 'all')
        if active not in self._CHARSHEET_PACK_FILTERS:
            active = 'all'
            self._charsheet_pack_filter = active
        return active

    def _charsheet_pack_filter_matches(self, item, active: str) -> bool:
        if active == 'all':
            return True
        if active == 'gear':
            # Coatings and flasks are tools of the fight (coatings.py).
            return isinstance(item, (Weapon, Armor, Shield, Accessory, Ammo, Flask))
        if active == 'food':
            return isinstance(item, (Food, Ingredient, Potion))
        if active == 'lore':
            return isinstance(item, (Corpse, Wand, Scroll, Spellbook, Artifact))
        return True

    def _charsheet_pack_entries(self, *, filtered: bool = True):
        rows = [
            {'letter': letter, 'item': item}
            for letter, item in self.player.get_inventory_display()
        ]
        if not filtered:
            return rows
        active = self._charsheet_current_pack_filter()
        return [
            entry for entry in rows
            if self._charsheet_pack_filter_matches(entry['item'], active)
        ]

    def _charsheet_set_pack_filter(self, active: str) -> None:
        if active not in self._CHARSHEET_PACK_FILTERS:
            return
        if active != self._charsheet_current_pack_filter():
            self._charsheet_pack_idx = 0
            self._charsheet_pack_scroll = 0
        self._charsheet_pack_filter = active
        self._charsheet_focus = 'pack'
        self._charsheet_action_source = 'pack'
        self._charsheet_clamp()

    def _charsheet_cycle_pack_filter(self, delta: int) -> None:
        filters = self._CHARSHEET_PACK_FILTERS
        idx = filters.index(self._charsheet_current_pack_filter())
        self._charsheet_set_pack_filter(filters[(idx + delta) % len(filters)])

    def _charsheet_clamp(self) -> None:
        loadout = self._charsheet_loadout_entries()
        pack = self._charsheet_pack_entries()
        self._charsheet_loadout_idx = max(
            0, min(getattr(self, '_charsheet_loadout_idx', 0), max(0, len(loadout) - 1)))
        self._charsheet_pack_idx = max(
            0, min(getattr(self, '_charsheet_pack_idx', 0), max(0, len(pack) - 1)))
        actions = self._charsheet_actions()
        self._charsheet_action_idx = max(
            0, min(getattr(self, '_charsheet_action_idx', 0), max(0, len(actions) - 1)))

    def _charsheet_selection(self, *, source: str | None = None):
        self._charsheet_clamp_shallow()
        focus = source or getattr(self, '_charsheet_focus', 'loadout')
        if focus == 'actions':
            focus = getattr(self, '_charsheet_action_source', 'loadout')
        if focus == 'pack':
            pack = self._charsheet_pack_entries()
            if not pack:
                return 'pack', None, None
            entry = pack[getattr(self, '_charsheet_pack_idx', 0)]
            return 'pack', entry, entry.get('item')
        loadout = self._charsheet_loadout_entries()
        if not loadout:
            return 'loadout', None, None
        entry = loadout[getattr(self, '_charsheet_loadout_idx', 0)]
        return 'loadout', entry, entry.get('item')

    def _charsheet_clamp_shallow(self) -> None:
        loadout_len = len(self._charsheet_loadout_entries())
        pack_len = len(self._charsheet_pack_entries())
        self._charsheet_loadout_idx = max(
            0, min(getattr(self, '_charsheet_loadout_idx', 0), max(0, loadout_len - 1)))
        self._charsheet_pack_idx = max(
            0, min(getattr(self, '_charsheet_pack_idx', 0), max(0, pack_len - 1)))

    def _charsheet_actions(self):
        """The item actions for the selected loadout / pack item: the same
        set, keys and rules as the Kit (item_actions.py)."""
        source, entry, item = self._charsheet_selection(source=self._charsheet_detail_source())
        if item is None:
            return []
        if source == 'loadout' and (entry or {}).get('slot') == 'readied':
            return self._item_actions(item, 'back')
        return self._item_actions(item, 'equip' if source == 'loadout' else 'pack')

    def _charsheet_focus_actions(self) -> None:
        focus = getattr(self, '_charsheet_focus', 'loadout')
        if focus in ('loadout', 'pack'):
            self._charsheet_action_source = focus
        self._charsheet_focus = 'actions'
        self._charsheet_clamp()

    def _charsheet_detail_source(self) -> str:
        focus = getattr(self, '_charsheet_focus', 'loadout')
        if focus in ('loadout', 'pack'):
            return focus
        return getattr(self, '_charsheet_action_source', 'loadout')

    def _charsheet_activate_action(self, action_id: str | None = None) -> bool:
        """Run an item action on the selected item (Enter on the actions
        column, or its key). The action goes through the map command's own
        path; afterwards the sheet comes back with the item still selected."""
        self._charsheet_clamp()
        if action_id is None:
            actions = self._charsheet_actions()
            if not actions:
                return False
            action_id = actions[getattr(self, '_charsheet_action_idx', 0)]['id']

        source, entry, item = self._charsheet_selection(source=self._charsheet_detail_source())
        if item is None:
            self.add_message("Nothing selected.", 'info')
            return False
        return self._item_action_run(action_id, item, self._charsheet_return_ctx())

    def _charsheet_return_ctx(self) -> dict:
        return {
            'screen': 'charsheet',
            'focus': getattr(self, '_charsheet_focus', 'loadout'),
            'source': self._charsheet_detail_source(),
            'loadout_idx': getattr(self, '_charsheet_loadout_idx', 0),
            'pack_idx': getattr(self, '_charsheet_pack_idx', 0),
            'action_idx': getattr(self, '_charsheet_action_idx', 0),
        }

    def _charsheet_restore(self, ctx: dict) -> None:
        """Back on the sheet after an action. The selected item stays
        selected wherever it went (equipping moves it to the loadout,
        unequipping to the pack); gone (dropped), the cursor keeps its row in
        the panel it was in, clamped to what is left."""
        item = ctx.get('item')
        source = ctx.get('source', 'loadout')
        self._charsheet_loadout_idx = ctx.get('loadout_idx', 0)
        self._charsheet_pack_idx = ctx.get('pack_idx', 0)
        loadout = self._charsheet_loadout_entries()
        lidx = next((i for i, e in enumerate(loadout) if e.get('item') is item), None)
        pack = self._charsheet_pack_entries()
        pidx = next((i for i, e in enumerate(pack) if e.get('item') is item), None)
        if lidx is not None:
            source, self._charsheet_loadout_idx = 'loadout', lidx
        elif pidx is not None:
            source, self._charsheet_pack_idx = 'pack', pidx
        self._charsheet_action_source = source
        self._charsheet_focus = 'actions' if ctx.get('focus') == 'actions' else source
        self._charsheet_action_idx = ctx.get('action_idx', 0)
        self.state = STATE_CHARACTER_SHEET
        self._charsheet_clamp()


    def _get_effect_source(self, effect_id: str) -> str:
        """Try to determine what's causing a status effect."""
        p = self.player
        # Check weapon on_equip_status
        if p.weapon and getattr(p.weapon, 'on_equip_status', '') == effect_id:
            return p.weapon.name
        # Check armor on_equip_status
        for slot in p.armor_slots:
            if slot and getattr(slot, 'on_equip_status', '') == effect_id:
                return slot.name
        # Check shield
        if p.shield and getattr(p.shield, 'on_equip_status', '') == effect_id:
            return p.shield.name
        # Check accessories (ring/amulet effects)
        for acc in p.accessory_slots:
            if acc and hasattr(acc, 'effects'):
                if effect_id in worn_statuses(acc.effects):
                    return acc.name
        if p.amulet_slot and hasattr(p.amulet_slot, 'effects'):
            if effect_id in worn_statuses(p.amulet_slot.effects):
                return p.amulet_slot.name
        # Timed effects are likely from potions/wands/monsters
        dur = p.status_effects.get(effect_id, 0)
        if dur == -1:
            return "permanent"
        return ""

    # ------------------------------------------------------------------
    # Equip menu
    # ------------------------------------------------------------------

    # Equip menu tab definitions: (label, filter_func_or_None)
    _LETTERS = 'abcdefghijklmnopqrstuvwxyz'

    _EQUIP_TABS = [
        ('Weapons',     lambda i: isinstance(i, Weapon)),
        ('Armor',       lambda i: isinstance(i, Armor)),
        # The off hand: a shield, a standard, or a torch or lantern (lights.py).
        ('Off Hand',    lambda i: isinstance(i, Shield)),
        ('Accessories', lambda i: isinstance(i, Accessory)),
        ('Unequip',     None),  # special tab for currently equipped items
    ]

    def _is_worn(self, item) -> bool:
        """Is ``item`` (this very object) on the hero's body now?"""
        return any(w is item for w in self.player.worn_items())

    def _note_worn_curse(self, item) -> None:
        """A cursed item just put on: the curse is felt at once, so it is
        known from now on (it used to stay "unknown" while welded on, and
        the Kit kept offering Unequip / Drop)."""
        if getattr(item, 'cursed', False) and self._is_worn(item):
            if not getattr(item, 'buc_known', False):
                item.buc_known = True
            self.add_message(
                f"It feels wrong... the {self._bare_name(item)} will not come off.",
                'warning')

    def _can_put_on(self, item) -> bool:
        """Nothing of its own refuses ``item`` (_equip_item's checks)."""
        p = self.player

        def off(worn) -> bool:
            return worn is None or worn is item or p.try_unequip_slot(worn)[0]

        if isinstance(item, Weapon):
            if getattr(item, 'two_handed', False) and not off(p.shield):
                return False
            return off(p.ranged_weapon if getattr(item, 'requires_ammo', None) is not None else p.weapon)
        if isinstance(item, Shield):
            return bool(p.can_equip_shield()) and off(p.shield)
        if isinstance(item, Armor):
            from items import ARMOR_SLOTS
            return item.slot not in ARMOR_SLOTS or off(p.armor_slots[ARMOR_SLOTS.index(item.slot)])
        if isinstance(item, Accessory):
            slot = getattr(item, 'slot', '')
            if slot == 'amulet':
                return p.amulet_slot is None
            if slot == 'belt':
                return off(getattr(p, 'belt_slot', None))
            return slot != 'none' and any(s is None for s in p.accessory_slots)
        return True

    def _equip_item(self, item):
        if not self._gate('swap', item=item, worn=self._takes_off_to_wear(item),
                          possible=lambda: self._can_put_on(item)):
            return
        import lights as _lights
        if isinstance(item, Weapon):
            # Check if switching to 2H while shield is cursed
            if getattr(item, 'two_handed', False) and self.player.shield:
                ok, msg = self.player.try_unequip_slot(self.player.shield)
                if not ok:
                    self.add_message(msg, 'warning')
                    return
            # The weapon already in that slot may refuse to come off (cursed,
            # or Stormbringer). _apply_equip bails out silently in that
            # case, so check first: otherwise the new weapon was removed
            # from the pack below without ever being equipped (item loss).
            _is_ranged = getattr(item, 'requires_ammo', None) is not None
            _current = self.player.ranged_weapon if _is_ranged else self.player.weapon
            if _current is not None:
                ok, msg = self.player.try_unequip_slot(_current)
                if not ok:
                    self.add_message(msg, 'warning')
                    return
            dname = self._bare_name(item)        # "the A Dark Curved Blade" otherwise
            shield_before = self.player.shield
            self.player._apply_equip(item)
            self.player.remove_from_inventory(item)
            suffix = " (two-handed)" if getattr(item, 'two_handed', False) else ""
            # A one-hander taken up: the shield a two-hander set aside goes
            # back on the arm in the same turn (game_dressing; Brandon
            # 2026-11-16: a weapon change takes one turn, shield and all).
            sh = None if (_is_ranged or getattr(item, 'two_handed', False)) \
                else self._slung_shield()
            reach = (f" and take up your {self._bare_name(sh)}" if sh is not None else '')
            self.add_message(f"You equip the {dname}{suffix}{reach}.", 'success')
            if sh is not None:
                self._shield_back_on(sh)
            if shield_before is not None and self.player.shield is None:
                self._say_shield_slung(shield_before, item)
            self._note_worn_curse(item)
            _qs_eq = getattr(self, 'quirk_system', None)
            if _qs_eq:
                _qs_eq.on_item_equipped(item.id, 'weapon', 'weapon')
            self._advance_turn()
        elif isinstance(item, Shield) and _lights.is_light(item):
            # A torch, a lantern: taken up in the off hand with no question,
            # as a weapon is (game_lights.py).
            self._equip_light(item)
        elif isinstance(item, Shield):
            if not self.player.can_equip_shield():
                self.add_message(
                    "You cannot use a shield while wielding a two-handed weapon!", 'warning'
                )
                return
            # Check if current shield is cursed
            if self.player.shield:
                ok, msg = self.player.try_unequip_slot(self.player.shield)
                if not ok:
                    self.add_message(msg, 'warning')
                    return
            self._start_armor_quiz(item)
        elif isinstance(item, Armor):
            # Check if current item in that slot is cursed
            from items import ARMOR_SLOTS
            idx = ARMOR_SLOTS.index(item.slot) if item.slot in ARMOR_SLOTS else -1
            if idx >= 0 and self.player.armor_slots[idx]:
                ok, msg = self.player.try_unequip_slot(self.player.armor_slots[idx])
                if not ok:
                    self.add_message(msg, 'warning')
                    return
            self._start_armor_quiz(item)
        elif isinstance(item, Accessory):
            self._equip_accessory(item)

    def _remove_status_if_no_other_grants(self, status: str) -> None:
        """Pop a permanent status from the player only if no OTHER currently-
        equipped item still grants it. Without this guard, unequipping any
        one of N stacked items that grant the same status (e.g. two Rings of
        Warning both granting 'warning') would drop the effect entirely.

        Assumes the just-unequipped item has already been cleared from its
        slot. See bug-bash A2-6. The one check is Player.drop_worn_status:
        this one used to count only rings and amulets, so taking off a Ring
        of Haste stripped the Greaves of Hermes' haste (bug bash 3.3.1).
        """
        self.player.drop_worn_status(status)

    def _unequip_slot(self, slot_name: str, item):
        """Take a worn item off into the pack. Body armour takes half its
        donning time to come off; everything else one turn (game_dressing,
        _dress_start_off and _take_off_now)."""
        if not self._gate('doff', worn=True, possible=lambda: self.player.try_unequip_slot(item)[0]):
            return
        ok, msg = self.player.try_unequip_slot(item)
        if not ok:
            self.add_message(msg, 'warning')
            return
        self._dress_start_off(slot_name, item)

    def _start_armor_quiz(self, item):
        """Put on armour or a shield: the geography threshold quiz the first
        time the hero wears its kind, then no quiz (Known by Hand,
        known_by_hand.py), and the time it takes to put on
        (game_dressing._dress_begin_on). A failed quiz loses that time:
        the turns pass, and the piece stays in the pack
        (game_dressing._equip_failed).

        Legendary uniques with `equip_chain_mode` route to chain-equip instead.
        """
        from chain_equip import is_chain_equip
        import known_by_hand as _kbh
        if is_chain_equip(item):
            self._start_chain_equip_quiz(item, item_type='armor')
            return
        if _kbh.knows(self.player, item):
            self._dress_known(item)
            return
        item_name = self._bare_name(item)
        self.quiz_title = f"EQUIPPING {item_name.upper()}  --  GEOGRAPHY"
        self.state = STATE_QUIZ
        _need = _new_kind_threshold(self.player, item.equip_threshold)

        def on_complete(result):
            self.state = STATE_PLAYER
            if result.success:
                # Its kind is known by hand from now on (_put_on_now learns
                # it as it goes on; a plate stopped half on is learnt too).
                _kbh.learn(self.player, item)
                self._dress_begin_on(item)
                return
            # A failure costs the piece's donning time in lost turns
            # (game_dressing._equip_failed): plate, five.
            self._equip_failed(item, f"You struggle with the {item_name}")

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='geography',
            tier=getattr(item, 'quiz_tier', 1),
            callback=on_complete,
            threshold=_need,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('geography'),
            base_seconds=self.player.get_quiz_timer('geography'),
        )

    # ------------------------------------------------------------------
    # Accessory menu  (r key -- history quiz)
    # ------------------------------------------------------------------

    def _equip_accessory(self, item: 'Accessory'):
        # Check for a free slot (amulets use separate amulet_slot, not ring slots)
        is_amulet = getattr(item, 'slot', '') == 'amulet'
        if is_amulet:
            if self.player.amulet_slot is not None:
                self.add_message("You are already wearing an amulet!", 'warning')
                return
        elif getattr(item, 'slot', '') == 'belt':
            # The belt has its own slot (four rings used to block it). A worn
            # belt that will not come off (cursed) refuses the swap: check
            # before the quiz, or the quiz passed, "You slip on ..." printed,
            # nothing was equipped and the new belt was gone.
            _belt = getattr(self.player, 'belt_slot', None)
            if _belt is not None:
                ok, msg = self.player.try_unequip_slot(_belt)
                if not ok:
                    self.add_message(msg, 'warning')
                    return
        elif getattr(item, 'slot', '') == 'none':
            # carried, not worn: this ran the quiz, said "You slip on ..." and
            # equipped nothing
            self.add_message(f"The {self._bare_name(item)} is carried, not worn. It works from your pack.", 'info')
            return
        elif all(s is not None for s in self.player.accessory_slots):
            self.add_message("All ring slots are full!", 'warning')
            return

        # Legendary uniques with `equip_chain_mode` route to chain-equip
        from chain_equip import is_chain_equip
        import known_by_hand as _kbh
        if is_chain_equip(item):
            self._start_chain_equip_quiz(item, item_type='accessory')
            return
        # A kind the hero has worn goes on with no quiz (known_by_hand.py).
        if _kbh.knows(self.player, item):
            self._dress_known(item)
            return

        item_name = self._bare_name(item)
        self.quiz_title = f"EQUIPPING {item_name.upper()}  --  HISTORY"
        self.state = STATE_QUIZ
        _need = _new_kind_threshold(self.player, item.equip_threshold)

        def on_complete(result):
            self.state = STATE_PLAYER
            if result.success:
                _kbh.learn(self.player, item)
                self._dress_begin_on(item)
                return
            # Its donning time, lost (game_dressing._equip_failed).
            self._equip_failed(item, f"You fumble with the {item_name}")

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='history',
            tier=item.quiz_tier,
            callback=on_complete,
            threshold=_need,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('history'),
            base_seconds=self.player.get_quiz_timer('history'),
        )

    # ------------------------------------------------------------------
    # Chain-equip: legendary uniques with escalator/chain mode equip-quiz
    # ------------------------------------------------------------------

    def _start_chain_equip_quiz(self, item, item_type: str = 'armor', retake: bool = False):
        """Attune to a legendary unique: an escalator-chain or chain quiz,
        whose chain sets the tier (chain_equip.apply_tier_bonuses).

        Known by Hand (known_by_hand.py) remembers the best chain reached on
        it: put back on, it goes on at that tier with no quiz, and the hero
        may take the quiz again to climb (``retake``; the best is kept, so a
        worse chain costs nothing). The first time, a failure leaves it in
        the pack and costs its donning time in lost turns
        (game_dressing._equip_failed). ``item_type`` is kept for callers; the slot is read from
        the item.
        """
        from chain_equip import get_chain_subject, get_chain_mode
        import known_by_hand as _kbh
        import said_once as _said_once
        item_name = self._bare_name(item)
        best = _kbh.best_tier(self.player, item)
        if best > 0 and not retake:
            # Said the first time it goes back on with no quiz (said_once.py).
            if best >= 5:
                if _said_once.first(self.player, 'by_hand', _kbh.kind_key(item)):
                    self.add_message(f"You have worn the {item_name} before, at tier 5/5. "
                                     f"On it goes.", 'info')
                self._dress_begin_on(item, tier=5)
                return

            def _wear(_i=item, _t=best):
                if _said_once.first(self.player, 'by_hand', _kbh.kind_key(_i)):
                    self.add_message(f"You have worn the {item_name} before. On it goes, "
                                     f"at tier {_t}/5.", 'info')
                self._dress_begin_on(_i, tier=_t)

            def _climb(_i=item, _k=item_type):
                self._start_chain_equip_quiz(_i, _k, retake=True)
            self._ask(f"Attune to the {item_name}?",
                      [f"You have worn it at tier {best} of 5. It knows your hand.",
                       "Attune again to climb: the best chain is kept."],
                      [('N', f"Wear It at Tier {best}", "No quiz.", _wear),
                       ('Y', "Attune Again", f"The quiz; a worse chain still leaves tier {best}.",
                        _climb)],
                      on_cancel=None)
            return
        subject = get_chain_subject(item)
        mode = get_chain_mode(item)
        self.quiz_title = f"ATTUNING TO {item_name.upper()}  --  {subject.upper()}"
        self.state = STATE_QUIZ

        def on_complete(result):
            self.state = STATE_PLAYER
            # QuizResult.score is the peak chain reached (.chain doesn't exist).
            # Matches container_system._handle_success which reads the same field.
            chain = int(getattr(result, 'score', 0))
            chain = max(0, min(5, chain))
            # In chain mode you can fail rung 1 (chain=0). In escalator-chain
            # you must pass tier 1 to start the chain (chain >= 1 = success).
            # Taken again to climb, the best chain reached is kept.
            tier = max(chain, best)
            if tier >= 1:
                if best and chain <= best:
                    self.add_message(f"You climb no higher than before: the {item_name} "
                                     f"stays at tier {best}/5.", 'info')
                _kbh.learn(self.player, item, tier)
                self._dress_begin_on(item, tier=tier)
                return
            # Its donning time, lost (game_dressing._equip_failed).
            self._equip_failed(item, f"The {item_name} does not recognize you. "
                                     f"You struggle with it")

        # Engine accepts 'escalator_chain' and 'chain'. JSON uses these names
        # directly; the lenient fallback exists for legacy data only.
        if mode not in ('escalator_chain', 'chain'):
            mode = 'escalator_chain'
        # Escalator-chain ALWAYS starts at T1 (bug bash 2026-06-01 — same
        # pattern as the corpse/chest harvest fix). Legacy quiz_tier on
        # legendary items was a leftover difficulty knob.
        self.quiz_engine.start_quiz(
            mode=mode,
            subject=subject,
            tier=1,
            callback=on_complete,
            max_chain=5,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds(subject),
            base_seconds=self.player.get_quiz_timer(subject),
        )


    def _int_share_factor(self) -> float:
        """What Intelligence adds to a share-of-health effect: 1.0 at INT 10,
        up to 1.4 (game_magic.int_damage_factor, without its doubling)."""
        from game_magic import int_damage_factor
        return int_damage_factor(self.player.INT) / 2.0

    def _int_scaled_damage(self, base_dmg: int) -> int:
        """Scale magic damage by INT (thrown potions, scrolls, hero powers):
        2.0x at INT 10 and a little more per point, 2.8x at most. The same
        rule spells and wands use (game_magic.int_damage_factor)."""
        from game_magic import int_damage_factor
        return max(1, int(base_dmg * int_damage_factor(self.player.INT)))



    def _spawn_unique_item(self, x: int, y: int, item_id: str):
        """Place a named unique item at (x, y), searching all item categories
        (or an enchanted piece made to a spec: items.made_drop)."""
        from items import load_items, copy_at, unique_available, claim_unique, made_drop
        made = made_drop(item_id, x, y)
        if made is not None:
            self.ground_items.append(made)
            self.add_message(">> A remarkable item falls from the defeated foe!", 'loot')
            return
        categories = ('weapon', 'armor', 'shield', 'accessory', 'wand', 'scroll',
                      'artifact', 'potion')
        for cat in categories:
            try:
                items = load_items(cat)
                template = next((i for i in items if i.id == item_id), None)
                if template:
                    # Once a run: the Calydonian Boar's spear already found on
                    # a floor (or dropped by an earlier boar) is not dropped again.
                    if not unique_available(template):
                        return
                    # Nor a named unique the hero already carries or wears:
                    # the Green Knight drawn on at his chapel, by a hero
                    # wearing his own girdle, dropped a second one.
                    if getattr(template, 'is_unique', False) and \
                            item_id in self._deed_ctx()['items']:
                        return
                    item = copy_at(template, x, y)
                    claim_unique(item)
                    if (getattr(item, 'special_properties', None) or {}).get('arrives_known'):
                        # It drops known, like the Magic Dungeon Carrot: the
                        # Bloomleaf Cloak off Old Nickel's back (emberpup_encounter.py).
                        from items import grant_identified
                        grant_identified(self, item)
                    else:
                        item.identified = False
                    self.ground_items.append(item)
                    self.add_message(">> A remarkable item falls from the defeated foe!", 'loot')
                    return
            except Exception:
                pass

    def _spawn_boss_scroll(self, x: int, y: int, scroll_id: str):
        """Place a pre-identified boss reward scroll at (x, y)."""
        if (getattr(self, 'secret_build', None) or {}).get('_joke'):
            return          # a joke build earns no boss scrolls
        from items import load_items, copy_at
        try:
            scrolls = load_items('scroll')
            template = next((s for s in scrolls if s.id == scroll_id), None)
            if template:
                sc = copy_at(template, x, y)
                from items import grant_identified
                grant_identified(self, sc)
                self.ground_items.append(sc)
                self.add_message("[LOOT] The boss drops a REWARD SCROLL!", 'loot')
        except Exception:
            pass

    def _spawn_fafnir_blood(self, x: int, y: int):
        """Drop Fafnir's Blood potion at (x, y) — contains a hint about the secret reforge."""
        from items import load_items, copy_at
        try:
            potions = load_items('potion')
            template = next((p for p in potions if p.id == 'fafnirs_blood'), None)
            if template:
                pot = copy_at(template, x, y)
                from items import grant_identified
                grant_identified(self, pot)
                self.ground_items.append(pot)
                self.add_message("The dragon's blood runs out across the stone, still smoking.", 'loot')
                self._chron('discovery', "Fafnir's blood at my feet. Sigurd tasted it and knew the birds. Depends who listens.")
        except Exception:
            pass

    def _spawn_abaddon_locusts(self, abaddon):
        """Spawn a swarm of locusts near Abaddon. If Heavenly Host is active, spawn matching angels."""
        import json as _json
        from monster import Monster as _Mon
        from paths import data_path as _dp

        try:
            with open(_dp('data', 'monsters.json'), encoding='utf-8') as f:
                _all = _json.load(f)
        except Exception:
            return

        lo, hi = abaddon.locust_count
        # Negative karma: larger swarms
        if getattr(self, '_locusts_strengthened', False):
            lo += 2
            hi += 3
            # "larger and more numerous": the judgment promised both.
            abaddon.locust_cap_bonus = 4
        count = random.randint(lo, hi)

        locust_def = _all.get('abyssal_locust')
        angel_def = _all.get('heavenly_angel')
        if not locust_def:
            return

        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        occupied |= self._occupants()     # the hero, pets and escorts

        # Find walkable tiles near Abaddon for locusts
        def _nearby_tiles(cx, cy, radius=4):
            tiles = []
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    nx, ny = cx + dx, cy + dy
                    if self.dungeon.in_bounds(nx, ny) and self.dungeon.is_walkable(nx, ny):
                        if (nx, ny) not in occupied:
                            tiles.append((nx, ny))
            random.shuffle(tiles)
            return tiles

        locust_tiles = _nearby_tiles(abaddon.x, abaddon.y)
        # The locusts come up out of the smoke (Revelation 9): out of the
        # vents still open on his floor (data/boss_floors.json). Every vent
        # sealed with a prayer is a way out shut; with all of them shut, only
        # half a swarm comes, from round him.
        _vents = [p for p, f in (self.dungeon.__dict__.get('fixtures') or {}).items()
                  if f == 'smoke_vent' and p in (self.dungeon.__dict__.get('lore_fixtures') or {})]
        _open = [p for p in _vents
                 if p not in (self.dungeon.__dict__.get('sealed_vents') or set())]
        if _vents:
            if _open:
                _vt = []
                for _vx, _vy in _open:
                    _vt += _nearby_tiles(_vx, _vy, radius=1)
                random.shuffle(_vt)
                locust_tiles = _vt or locust_tiles
            else:
                count = max(1, count // 2)
        spawned = 0
        for tx, ty in locust_tiles:
            if spawned >= count:
                break
            ld = dict(locust_def)
            ld['id'] = 'abyssal_locust'
            loc = _Mon(ld, tx, ty)
            self.monsters.append(loc)
            occupied.add((tx, ty))
            spawned += 1

        if spawned > 0 and (abaddon.x, abaddon.y) in getattr(self, 'visible', ()):
            self.add_message(
                "Abaddon raises his hand, and locusts pour up out of the Pit.", 'danger')
        elif spawned > 0:
            self.add_message("Somewhere close, wings begin to rattle.", 'danger')

        # Heavenly Host counter-spawn: one angel per locust
        if self.heavenly_host_active and angel_def and spawned > 0:
            px, py = self.player.x, self.player.y
            angel_tiles = _nearby_tiles(px, py, radius=3)
            angel_count = 0
            for tx, ty in angel_tiles:
                if angel_count >= spawned:
                    break
                ad = dict(angel_def)
                ad['id'] = 'heavenly_angel'
                ang = _Mon(ad, tx, ty)
                self.monsters.append(ang)
                occupied.add((tx, ty))
                angel_count += 1
            if angel_count > 0:
                self.add_message(
                    f"{angel_count} angels of the Heavenly Host descend to answer!", 'success')

    def _spawn_summoner_minion(self, summoner):
        """Spawn one minion next to a summoner-AI monster.

        Reads summoner.summon_kind (str id, or list of ids → random pick) and
        places one instance on a walkable tile within 3 tiles. Silent on
        failure (no walkable tile, missing kind, etc.) so the summoner just
        loses the cooldown beat — flavor only. A call with no room is not
        one of the calls it has in it (summoning.unspent)."""
        import json as _json
        import random as _rng
        from monster import Monster as _Mon
        from paths import data_path as _dp

        kinds = summoner.summon_kind
        if not kinds:
            return
        if isinstance(kinds, str):
            kinds = [kinds]
        kind = _rng.choice(kinds)

        try:
            with open(_dp('data', 'monsters.json'), encoding='utf-8') as f:
                _all = _json.load(f)
        except Exception:
            return
        defn = _all.get(kind)
        if not defn:
            return

        from geom import all_occupied_tiles
        occupied = all_occupied_tiles(self.monsters)
        occupied |= self._occupants()     # the hero, pets and escorts
        candidates = []
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = summoner.x + dx, summoner.y + dy
                if not self.dungeon.in_bounds(nx, ny):
                    continue
                if not self.dungeon.is_walkable(nx, ny):
                    continue
                if (nx, ny) in occupied:
                    continue
                candidates.append((nx, ny))
        if not candidates:
            import summoning
            summoning.unspent(summoner)
            return
        sx, sy = _rng.choice(candidates)
        minion_def = dict(defn)
        minion_def['id'] = kind
        minion = _Mon(minion_def, sx, sy)
        # The summoned minion is immediately aware of the player.
        minion._aware = True
        # Mark as summoned so weaken_summoned (Ring of Solomon) can apply.
        minion._is_summoned = True
        # Whose it is: a summoner calls only while fewer than its live cap
        # of its own still stand (src/summoning.py).
        minion._summoned_by = summoner
        self.monsters.append(minion)
        if (summoner.x, summoner.y) in self.visible or (sx, sy) in self.visible:
            self.add_message(
                f"{the_name(summoner)} summons "
                f"{'something unseen' if unseen.unseen(minion, self.player) else self._a_or_an(minion.name)}!",
                'danger')

    # ------------------------------------------------------------------
    # NPC moral encounter system
    # ------------------------------------------------------------------

    def _maybe_spawn_trigger_item(self, level: int):
        """Spawn a triggered encounter item as floor loot if this is its designated level."""
        import random as _rng
        from items import load_items, copy_at
        trigger_levels = getattr(self, '_npc_trigger_item_levels', {})
        placed = getattr(self, '_npc_trigger_items_placed', set())
        # Map trigger item IDs to their JSON category
        _TRIGGER_ITEM_CATEGORIES = {
            'silverlight_pendant': 'accessory',
            'oathkeeper_sword': 'weapon',
            'lionheart_shield': 'shield',
        }
        for item_id, spawn_level in trigger_levels.items():
            if spawn_level != level or item_id in placed:
                continue
            category = _TRIGGER_ITEM_CATEGORIES.get(item_id)
            if not category:
                continue
            # Find the item template
            template = None
            for it in load_items(category):
                if it.id == item_id:
                    template = it
                    break
            if template is None:
                continue
            # Place in a non-start room on a walkable tile
            rooms = self.dungeon.rooms[1:] if len(self.dungeon.rooms) > 1 else self.dungeon.rooms
            for room in _rng.sample(rooms, min(len(rooms), 5)):
                tiles = list(room.inner_tiles())
                _rng.shuffle(tiles)
                for tx, ty in tiles:
                    if self.dungeon.is_walkable(tx, ty):
                        spawned = copy_at(template, tx, ty)
                        self.ground_items.append(spawned)
                        placed.add(item_id)
                        break
                if item_id in placed:
                    break
            if item_id not in placed:
                spot = self._free_spawn_tile(set())
                if spot is not None:
                    self.ground_items.append(copy_at(template, *spot))
                    placed.add(item_id)
        self._npc_trigger_items_placed = placed

    # ------------------------------------------------------------------
    # Secret Cow Level — Moo Moo Farm
    # ------------------------------------------------------------------
    # Cow encounter handlers live in game_encounters.EncountersMixin.
    # These player-facing message tables stay on Game so they're easy to
    # tweak alongside the cow-dialog UI; the mixin reaches them via self..

    _COW_MOO_MESSAGES = [
        "Moo.",
        "The cow stares at you blankly. Moo.",
        "The cow chews its cud thoughtfully. Moo.",
        "Moo. Moo moo.",
        "The cow blinks. Moo.",
        "The cow seems unimpressed. Moo.",
        "The cow flicks its tail. Moo.",
        "Mooooooo.",
        "The cow shifts its weight. Moo.",
        "The cow looks at you expectantly. Moo?",
    ]

    _COW_POKE_MESSAGES = [
        "You poke the cow. Nothing happens. Moo.",
        "You poke the cow again. It moos indignantly.",
        "You poke the cow. It takes a step back. Moo.",
        "You poke the cow. It snorts. Moo.",
        "You poke the cow. It moos louder this time.",
        "You poke the cow firmly. It stamps a hoof. Moo!",
        "You poke the cow. It glares at you. MOO.",
        "You poke the cow. The ground trembles slightly.",
        "You poke the cow. The air crackles with bovine energy.",
    ]

    # ------------------------------------------------------------------
    # Scroll menu  (s key -- grammar quiz)
    # ------------------------------------------------------------------

    _SCROLL_TABS = [
        ('Scrolls',    lambda i: isinstance(i, Scroll)),
        ('Spellbooks', lambda i: isinstance(i, Spellbook)),
    ]


    # ------------------------------------------------------------------
    # Display name helper
    # ------------------------------------------------------------------

    _fix_name_case = staticmethod(fix_name_case)
    _a_or_an = staticmethod(a_or_an)

    def _display_name(self, item) -> str:
        """Return the name to show for an item, including stack count when > 1.

          - this copy identified, or its kind
            known (one identification knows
            every copy, blessing included)        -> "Sword of Michael" (with a
                                                     "Blessed"/"Cursed" prefix)
          - kind unknown                          -> "an ornate golden-hilted blade"

        One path for every place an item is named to the player
        (hud_context.item_display_name): the log, menus, HUD, combat panel,
        shop and Player's own messages all name an item the same way.
        """
        from hud_context import item_display_name
        return item_display_name(self.player, item)

    def _bare_name(self, item) -> str:
        """The display name without a leading article, for a sentence that
        supplies its own ("You equip the ..."). An unidentified piece is named
        "a pair of heavy iron boots", which read "the A Pair of Heavy Iron
        Boots"."""
        from hud_context import item_bare_name
        return item_bare_name(self.player, item)

    def _enchant_shown(self, item) -> bool:
        """May a message print this item's enchantment number? Only once
        this copy is identified or its kind known (items.is_fully_known):
        "Your X glows -- enchant +3!" told an unknown blade's hidden
        enchantment."""
        from items import is_fully_known
        return is_fully_known(item, self.player)

    def _craft_forgives(self, subject: str) -> bool:
        """The quiz engine asks at the start of every quiz: does a worn
        craft enchantment forgive this one's first wrong answer?"""
        import enchantments
        piece = enchantments.craft_ready(self.player, subject)
        if piece is None:
            return False
        self.add_message(f"Your {self._bare_name(piece)} steady you: one wrong answer "
                         "here will be forgiven.", 'success')
        return True

    def _ac_now_note(self, item) -> str:
        """" AC is now N." after a body armour or shield goes on; nothing
        for a piece that gives no AC (gear.is_core)."""
        import gear
        return f" AC is now {self.player.get_ac()}." if gear.is_core(item) else ''

    def _daimonion_stops(self) -> bool:
        """The quiz engine asks on a wrong choice: does a worn ring's
        daimonion (the Philosopher's Ring of Mastery) stop it? Each ring
        stops its `daimonion` choices a floor (given back on a floor reached
        for the first time, as every once-a-floor charge is: a stair up and
        back down gave them all again)."""
        p = self.player
        rings = [a for a in p.equipped_accessories if int(getattr(a, 'daimonion', 0) or 0) > 0]
        if not rings:
            return False
        left = max(int(r.daimonion) for r in rings) - int(getattr(p, '_daimonion_used', 0) or 0)
        if left <= 0:
            return False
        p._daimonion_used = int(getattr(p, '_daimonion_used', 0) or 0) + 1
        left -= 1
        self.add_message(
            "A voice stops you: not that one."
            + (f" ({left} more this floor.)" if left else " (It falls silent for this floor.)"),
            'success')
        return True

    def _show_item_comparison(self, item):
        """Show a brief comparison hint if the ground item is comparable to equipped gear.

        Only what the player knows: no line unless BOTH items are known
        (it compared against the worn item's true stats and printed its true
        name), and an enchantment counts only when both copies are
        identified (otherwise the hidden +N of either leaked into the sum)."""
        if not self._item_is_known(item):
            return  # Can't compare unidentified items
        from items import ARMOR_SLOTS
        if isinstance(item, Weapon):
            # A bow or crossbow is weighed against the ranged weapon carried,
            # a blade against the one in hand (Brandon, 2026-11-07: a bow on
            # the floor was compared with the sword). The same test that
            # decides which hand it goes in (Player.equip: requires_ammo).
            if getattr(item, 'requires_ammo', None) is not None:
                equipped = getattr(self.player, 'ranged_weapon', None)
            else:
                equipped = self.player.weapon
            stat, unit = 'base_damage', 'damage'
        elif isinstance(item, Armor):
            slot = getattr(item, 'slot', 'body')
            equipped = (self.player.armor_slots[ARMOR_SLOTS.index(slot)]
                        if slot in ARMOR_SLOTS else None)
            stat, unit = 'ac_bonus', 'AC'
            import gear as _gear
            if not _gear.is_core(item):
                # A minor piece gives no AC (bug bash 3.3.2): say what each
                # one's enchantment is instead.
                if equipped and equipped is not item and self._item_is_known(equipped):
                    import enchantments as _ench
                    mine = _ench.label(item) or 'no enchantment'
                    theirs = _ench.label(equipped) or 'none'
                    if mine != theirs:
                        self.add_message(f"  ({mine} vs your {self._bare_name(equipped)}: {theirs})",
                                         'info')
                return
        elif isinstance(item, Shield):
            equipped, stat, unit = self.player.shield, 'ac_bonus', 'AC'
        else:
            return
        if not equipped or equipped is item or not self._item_is_known(equipped):
            return
        both = self._enchant_shown(item) and self._enchant_shown(equipped)

        def value(it):
            return getattr(it, stat, 0) + (getattr(it, 'enchant_bonus', 0) if both else 0)

        diff = value(item) - value(equipped)
        if diff:
            self.add_message(f"  ({diff:+d} {unit} vs your {self._bare_name(equipped)})",
                             'success' if diff > 0 else 'warning')

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    # Arrow keys that trigger held-movement (only these four, not vi keys)
    _ARROW_KEYS = {
        pygame.K_UP:    (0, -1),
        pygame.K_DOWN:  (0,  1),
        pygame.K_LEFT:  (-1, 0),
        pygame.K_RIGHT: (1,  0),
    }
    _MOVE_HOLD_INTERVAL = 0.07  # seconds between repeated moves once repeat is active

    def update(self, dt: float):
        # The popups play raised (achievements, traits, family news, a boss's
        # story) open one at a time once play is calm (game_popups.PopupMixin).
        self._seeker_tick()
        self._popup_tick(dt)
        # A dish's song (songs.py): its real-time clock and its audio.
        self._song_frame(dt)
        # The dance screen runs on real time: its beat, every frame (the
        # Mooble's dances and the Stray Kids' dance-off alike).
        if self.state == STATE_MOOBLE_DANCE:
            self._mooble_dance_tick()
        elif (self.state == STATE_PLAYER
              and (self.__dict__.get('_mooble') or {}).get('dancing')):
            self._mooble_after_load()         # saved mid-dance: the phrase again
        # The Stray Kids' dance-off: opened once the announcement's banner is
        # over, or again after a load, at the start of its round.
        if self.state == STATE_PLAYER:
            self._stray_kids_frame()
        # A resize in this frame or the one before: the quiz clock advances
        # one nominal frame at most (RESIZE_GRACE_FRAMES; on_resize arms it).
        quiz_dt = min(dt, self.MAX_QUIZ_DT)
        grace = getattr(self, '_resize_grace', 0)
        if grace > 0:
            self._resize_grace = grace - 1
            quiz_dt = min(dt, 1.0 / FPS)
        # (After the boss's story popup and its achievements: the gifts are
        # the last thing the kill brings.)
        if (self.state == STATE_PLAYER and getattr(self.player, 'pending_boon', None)
                and not self.player.is_dead() and not self._popups_waiting()):
            self._open_boon_menu()
        # A hostile scene (the dead come for the Book of Thoth) waits for no
        # bump: whenever plain play resumes with its figure unmet on this
        # floor (after a load, a popup on arrival), it opens again (ENG-07).
        if self.state == STATE_PLAYER and not self.player.is_dead() \
                and self._hostile_figure_here() is not None:
            self._hostile_encounter_arrives()
        # A save made mid-race loads at the leg not yet run (game_race.py).
        if self.state == STATE_PLAYER and self._bococho_state().get('race'):
            self._race_resume()
        # An action taken from the Kit / character sheet whose flow just
        # ended (quiz, quantity prompt, lore page): back to that screen.
        if getattr(self, '_item_screen_return', None):
            self._item_screen_resume()
        if self.state in (STATE_QUIZ, STATE_QUIZ_CONTEXT):
            if (self.state == STATE_QUIZ and hasattr(self, '_necro_qs')
                    and self._necro_qs is not None):
                self._necro_update(quiz_dt)
            else:
                _left_before = getattr(self.quiz_engine, 'time_remaining', 0) or 0
                # With the context card open the clock only moves when this
                # question's one pause is already spent (call 1, bug bash 4).
                self.quiz_engine.update(quiz_dt)
                if (self.state == STATE_QUIZ_CONTEXT
                        and self.quiz_engine.state != QuizState.ASKING
                        and not getattr(self.quiz_engine, '_result_hold', False)):
                    # Time ran out while reading: close the card so the
                    # result shows. (A card opened from the lesson hold after
                    # a wrong answer stays open: that is the point of it.)
                    self.quiz_engine.resume_timer()
                    self.state = STATE_QUIZ
                # The last three seconds of the clock tick; running out sounds.
                try:
                    _qe = self.quiz_engine
                    _left = getattr(_qe, 'time_remaining', 0) or 0
                    if getattr(_qe, 'timed', False) and _left_before > 0:
                        if _left <= 0:
                            _snd.play('time_up')
                        elif _left <= 3.0 and int(_left) != int(_left_before):
                            _snd.play('tick')
                except Exception:
                    pass
            # (The context modal is opened manually with C; there is no auto-open.)

        # Effects runtime: feed a per-frame snapshot (chain aura reads this
        # to decide pulses + milestone bursts), then advance timers. The
        # runtime runs every frame regardless of state so fullscreen
        # takeovers (fired during on_complete callbacks after the quiz
        # ends) can still animate while the player is back in STATE_PLAYER.
        qe = self.quiz_engine
        snapshot = {
            'subject':          qe.subject,
            'mode':             qe.mode,
            'chain':            qe.chain,
            'asked_count':      qe.asked_count,
            'correct_count':    qe.correct_count,
            'last_correct':     qe.last_correct,
            'quiz_state':       qe.state,
            'has_combat_target': self.combat_target is not None,
            'state':            self.state,
        }
        self.effects_runtime.observe(scope_id=qe.session_id, snapshot=snapshot)
        self.effects_runtime.update(
            dt, paused=getattr(qe, '_timer_paused', False))

        if self.state == STATE_PLAYER:
            pressed = pygame.key.get_pressed()
            held_dir = None
            for k, d in self._ARROW_KEYS.items():
                if pressed[k]:
                    held_dir = d
                    break

            prev = getattr(self, '_prev_held_dir', None)
            if held_dir != prev:
                # Direction changed (or key released/pressed) -- restart delay
                self._move_hold_timer = self._move_hold_delay if held_dir else 0.0
                self._move_hold_first = True
            elif held_dir is not None:
                self._move_hold_timer -= dt
                if self._move_hold_timer <= 0:
                    self._move_hold_timer = self._MOVE_HOLD_INTERVAL
                    self._do_move(*held_dir)
            self._prev_held_dir = held_dir

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Targeting overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Quiz modal
    # ------------------------------------------------------------------

    # Subject accent colours -- match the welcome screen domain ring


    # ------------------------------------------------------------------
    # Equip menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Accessory menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Wand menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Spell menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Scroll menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Identify menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Cook menu overlay
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Confirm exit overlay
    # ------------------------------------------------------------------

    _DROP_MAX_VISIBLE = 16  # max rows visible in drop menu before scrolling


    # ------------------------------------------------------------------
    # Story popup  (narrative events: entrance, boss victories, endings)
    # ------------------------------------------------------------------

    # All narrative content indexed by key
    _STORY_CONTENT = {
        'dungeon_entrance': {
            'title': 'THE PHILOSOPHER\'S QUEST',
            'accent': (80, 120, 200),
            'lines': [
                "Long ago, in an age whose kings are all forgotten, a great city stood upon",
                "the hill above the village of Amber. Nothing is left of it now but broken",
                "walls and a stair that winds beneath them into the dark, and for many",
                "generations the folk of Amber tilled their fields in its shadow and gave",
                "little thought to what might lie below.",
                "",
                "Then there came upon them a plague of sorcery, born of corruption and",
                "forgotten wisdom. It passed from hearth to hearth until there was scarcely a",
                "house without a child lying pale beside the fire, and when every herb and",
                "prayer had failed, the elders called to mind an ancient tale of the",
                "Philosopher's Stone, which rests at the root of the dungeon and holds wisdom",
                "enough to lift any curse.",
                "",
                "Many have gone down to seek it, and none has returned. Yet the need of Amber",
                "is great, and so you have taken up such arms as the village could spare and",
                "have come to the head of the stair, while those who love you keep watch",
                "behind you. Go down with a stout heart and a ready mind, win the Stone, and",
                "bear it home while there is yet time.",
                "",
                "It is said besides that secret codes lie hidden in the deep places, known",
                "only to those who venture far. Should you discover any, carry them to your",
                "father, and he will reward you.",
            ],
            'code': None,
        },
        'boss_asterion': {
            'title': 'ASTERION THE MINOTAUR FALLS',
            'accent': (180, 50, 50),
            'lines': [
                "So fell Asterion, the son of Queen Pasiphae and of the white bull that",
                "Poseidon sent out of the sea, who was neither wholly beast nor wholly man.",
                "In the elder days King Minos shut him within the Labyrinth that Daedalus",
                "built and gave him youths and maidens of Athens for tribute, until Theseus",
                "came among them.",
                "",
                "Ariadne had given that hero a thread, and by it he found his way through the",
                "winding dark to the monster and home again. You have followed the thread of",
                "your own learning to the same end. The first of the great guardians lies",
                "dead, and beyond his hall the road descends into the deeper places of the",
                "earth.",
            ],
            'code': None,
        },
        'boss_medusa': {
            'title': 'MEDUSA THE GORGON FALLS',
            'accent': (50, 160, 80),
            'lines': [
                "So perished Medusa, who in her youth was a priestess and fairer than any",
                "other mortal woman, until the curse of Athena turned her shining hair to",
                "serpents. From that day whoever looked upon her face was changed to stone,",
                "and she dwelt through long years among the likenesses of all who had come to",
                "slay her.",
                "",
                "At last Perseus drew near with his eyes upon the bronze of his shield, and",
                "struck her as he watched her image there, and from her blood sprang winged",
                "Pegasus and his brother Chrysaor. Now those dreadful eyes are closed again,",
                "and the stair that she guarded stands open before you.",
            ],
            'code': None,
        },
        'boss_fafnir': {
            'title': 'FAFNIR THE DRAGON FALLS',
            'accent': (200, 100, 30),
            'lines': [
                "So fell Fafnir, who was born the son of the sorcerer Hreidmar, of the race",
                "of the dwarves. When his father came into the gold of Andvari, upon which a",
                "curse had been laid, Fafnir slew him for the sake of it and bore the hoard",
                "away to Gnita Heath, and there he brooded over it until greed had wrought",
                "him into a dragon.",
                "",
                "In the songs of the North it is told how Sigurd dug a pit in the dragon's",
                "path and lay hidden in it until the great belly passed above him, and then",
                "thrust upward with the sword Gram, for patience and craft may win what",
                "strength alone cannot. The fire of Fafnir is quenched, and the road goes",
                "down into a colder darkness.",
            ],
            'code': None,
        },
        'boss_fenrir': {
            'title': 'FENRIR THE WOLF FALLS',
            'accent': (80, 140, 200),
            'lines': [
                "So fell Fenrir the wolf, the son of Loki, whom the gods of Asgard reared",
                "among them until they grew afraid of his strength. They bound him with",
                "Gleipnir, a ribbon soft as silk which the dwarves had made from six",
                "impossible things: the footfall of a cat, the beard of a woman, the roots of",
                "a mountain, the sinews of a bear, the breath of a fish and the spittle of a",
                "bird.",
                "",
                "It was foretold that at Ragnarok he would burst that bond and swallow Odin,",
                "the father of the gods, but the prophecy shall never now be fulfilled, for",
                "you have accomplished what the Allfather himself could not. The last and",
                "deepest chamber lies below you, and in it the end of your long road.",
            ],
            'code': None,
        },
        'boss_abaddon': {
            'title': 'ABADDON THE DESTROYER FALLS',
            'accent': (130, 60, 200),
            'lines': [
                "So fell Abaddon, whom the Book of Revelation calls the angel of the",
                "bottomless pit. His name in the Hebrew tongue signifies destruction, and it",
                "was written that at the sound of the fifth trumpet he should reign as king",
                "over the locusts that come swarming out of the smoke of the Abyss.",
                "",
                "Now his host is scattered and his throne is empty, for knowledge and courage",
                "have stood against ruin itself and have prevailed. Beyond that throne waits",
                "the Philosopher's Stone, as it has waited through all the ages of the world.",
                "Take it up, and turn your steps toward the long stair and the village that",
                "watches for your coming.",
            ],
            'code': None,
        },
        'exit_with_stone': {
            'title': 'THE QUEST IS COMPLETE',
            'accent': (220, 180, 40),
            'lines': [
                "So it came to pass, when hope had all but failed in Amber, that the watchers",
                "on the hill saw you climb out of the ruins, weary and stained with many",
                "battles, and bearing in your hands the Philosopher's Stone.",
                "",
                "Word ran before you from door to door, and by nightfall the Stone had been",
                "carried to every sickbed in the village. The plague withdrew before it as",
                "mist withdraws before the morning. Children who had long lain silent sat up",
                "and asked for bread, and the elders who had blessed you at your going wept",
                "openly for joy.",
                "",
                "For many years afterward the tale was told beside the fires of Amber: how",
                "you went down among monsters and fallen powers for love of your people, and",
                "overcame them by learning as much as by the sword. They gave you the name of",
                "Philosopher, which is to say a lover of wisdom, and it was held in honour",
                "there as long as the village endured.",
            ],
            'code': None,
            'achievement': 'stone_home',     # its code is the Seeker's (_show_story_popup)
        },
        'exit_without_stone': {
            'title': 'THE DESERTER',
            'accent': (100, 100, 100),
            'lines': [
                "So you came again to the head of the stair with empty hands, and behind you",
                "the Philosopher's Stone lay in the darkness where it had always lain.",
                "",
                "The watchers on the hill ran gladly to meet you, until they drew near enough",
                "to see that you carried nothing. The elders who had pressed their last bread",
                "upon you at your going asked you no questions, but went back slowly to their",
                "houses and to those who lay sick within them.",
                "",
                "The plague did not abate that winter. One after another the hearths of Amber",
                "grew cold, and when spring returned to the valley there were none to plough",
                "the fields. The tale of that village is seldom told now, but wherever it is",
                "remembered, you are named in it the Deserter.",
            ],
            'code': None,
        },
    }

    # Map monster kind -> story key (only for bosses)
    _BOSS_STORY_KEYS = {
        'asterion_minotaur': 'boss_asterion',
        'medusa_gorgon':     'boss_medusa',
        'fafnir_dragon':     'boss_fafnir',
        'fenrir_wolf':       'boss_fenrir',
        'abaddon_destroyer': 'boss_abaddon',
    }

    def _show_story_popup(self, key: str, next_state: str = STATE_PLAYER, *,
                          queued: bool = False):
        """A narrative popup. Game pauses until the player dismisses it.
        `queued`: one that play raised (a boss's story on its death) waits
        its turn with the other popups from play and opens once play is calm
        (game_popups.PopupMixin); the game's own (the opening, the endings) open at
        once."""
        data = self._STORY_CONTENT.get(key)
        if data is None:
            return
        if data.get('achievement'):
            # A reward ending shows the Seeker's own code for it (one system
            # for every code: seeker_codes.py), or none without a Seeker.
            data = dict(data, code=self._seeker_code(data['achievement']))
        if queued:
            self._queue_popup(dict(data), 'story', next_state)
            return
        self.popup_data       = data
        self.popup_next_state = next_state
        self.state            = STATE_STORY_POPUP

    def _show_quirk_unlock_popup(self, name: str, effect: str,
                                  trigger: str, flavor: str):
        """A first-class unlock moment for a newly-earned quirk.

        Reuses STATE_STORY_POPUP's chrome (overlay + dark panel + accent
        title + filigree footer) so it feels like the same genre of
        ceremonial moment as the boss-defeat / quest-completion popups,
        rather than a message-log scroll-by. Per audit
        beauty-quirk-unlock-no-moment.
        """
        lines = [
            f'You have earned a new trait: "{name}".',
            '',
            effect,
        ]
        if trigger:
            lines.append('')
            lines.append(f'Earned by: {trigger}')
        if flavor:
            lines.append('')
            lines.append(f'"{flavor}"')
        popup = {
            'title':  'TRAIT UNLOCKED',
            'accent': (200, 170, 255),   # arcane lavender — matches the quirk theme
            'lines':  lines,
            'code':   None,
        }
        # Never over an open quiz, a menu or an encounter (an answer can earn
        # a trait: the popup opened on top of the combat quiz it was earned
        # in, or over the stranger met on the stair). It waits its turn with
        # the other popups from play and opens once play is calm
        # (game_popups.PopupMixin), each trait on its own.
        self._queue_popup(popup, 'trait')


    # ------------------------------------------------------------------
    # Victory screen
    # ------------------------------------------------------------------


    # ------------------------------------------------------------------
    # Death / defeat screen
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Missed Questions  (; key — in-game missed question review)
    # ------------------------------------------------------------------

    _STUDY_SUBJECTS = [
        'all', 'math', 'geography', 'history', 'animal', 'cooking',
        'science', 'philosophy', 'grammar', 'economics', 'theology', 'ai',
    ]

    def _open_study_journal(self):
        """Open the Missed Questions screen to review them by category."""
        if not self.missed_questions:
            self.add_message("No missed questions to review yet.", 'info')
            return
        self._study_subject_idx = 0  # 0 = 'all'
        self._study_question_idx = 0
        self._study_scroll = 0
        self._study_filtered = list(self.missed_questions)
        self.state = STATE_STUDY

    def _study_filter(self):
        """Return missed questions filtered by the current subject selection."""
        subj = self._STUDY_SUBJECTS[self._study_subject_idx]
        if subj == 'all':
            return list(self.missed_questions)
        return [q for q in self.missed_questions if q['subject'] == subj]

    # ------------------------------------------------------------------
    # Help screen
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Examine corpse  (ONE philosophy question at corpse.id_tier)
    # ------------------------------------------------------------------
    # Post identify-v3 (2026-08-06, commit 2778305): one philosophy Q at
    # the corpse's id_tier. Right = the monster type is fully identified
    # PERMANENTLY (this corpse + every future spawn of the type via
    # studied_monster_ids in game_combat._make_corpse) and counts as one
    # kind studied for its monster family (src/family_lore.py; a known
    # kind never asks again, so only a NEW kind is progress). Wrong = the
    # Shard's backlash stuns the kid for 10 turns.
    # The old 5-tier escalator-chain reveal (with per-tier layers and a
    # family-mastery unlock rung) is gone; id_level 5 is the only "known"
    # state and family-mastery / MONSTER_FAMILY_BLESSINGS were deleted.
    # ------------------------------------------------------------------

    def _start_corpse_identify(self, corpse, after_advance_turn: bool = True):
        """ONE philosophy question at the corpse's id_tier.

        Right = the monster type is fully identified, permanently — this
        corpse, every corpse of the type on the floor, and every future
        spawn (via studied_monster_ids in game_combat._make_corpse) — and it
        is one more kind studied in its monster family (_family_study).
        Wrong = the Shard's backlash stuns the kid.

        Already identified -> skip the quiz and just open the lore screen.
        So is a corpse of a kind the hero has studied, whatever its own
        id_level (one left on a floor before the study, or kept in a sack):
        items.corpse_is_known.
        """
        from items import corpse_is_known
        if corpse_is_known(self.player, corpse):
            corpse.id_level = 5
            self._lore_subject = corpse
            self.state = STATE_LORE
            return
        if not self._gate('work'):
            return
        self.quiz_title = f"STUDYING {corpse.monster_name.upper()} CORPSE  --  PHILOSOPHY"
        self.state = STATE_QUIZ

        def on_complete(result):
            self.state = STATE_PLAYER
            if getattr(result, 'success', False):
                corpse.id_level = 5
                self._on_full_identify(corpse)
                from monster import the_name as _the, a_name as _a, kind_of_corpse as _kind
                self._chron(
                    'milestone',
                    f"Took {_a(_kind(corpse))} apart to learn how it worked.",
                    once='first_corpse_study')
                self._lore_subject = corpse
                self.state = STATE_LORE
                self.add_message(f"You understand {_the(_kind(corpse), lower=True)} now.",
                                 'success')
                # The monster TYPE is now known forever (_learn_kind, the
                # one path a corpse study and the Wand of Probing share): its
                # page opens, every corpse of it is known and future corpses
                # arrive pre-identified (game_combat._make_corpse), and it is
                # one more kind studied in its family: any tier, circle or
                # title it brings is announced now (its popup is queued and
                # opens once the lore page is closed: PopupMixin).
                self._learn_kind(corpse.monster_id)
                # Orb fire from Phase 3 of CHAIN_EFFECTS_PLAN was removed
                # 2026-10-04 after playtest: it animated on top of the
                # lore screen, which is itself the "aha" celebration.
                # The identify_orb handler stays registered for future
                # non-lore effects.
            else:
                from monster import the_name as _the, kind_of_corpse as _kind
                self.add_message(
                    f"You study {_the(_kind(corpse), lower=True)} but its nature eludes you.",
                    'warning'
                )
                # Backlash from the Shard: a wrong answer stuns the kid.
                # Mirrors the item-identify branch in
                # game_magic.py:_identify_item. Per user 2026-05-29 a blind
                # attempt must carry a cost.
                from status_effects import apply_penalty
                apply_penalty(self.player, 'stunned', 10 + 1)   # add_effect capped this at 3
                self.add_message(
                    "The Shard turns cold in your palm. Backlash floods "
                    "your mind — you are Stunned (10 turns).",
                    'danger')
            if after_advance_turn:
                self._advance_turn()

        from items import item_id_tier
        self.quiz_engine.start_quiz(
            mode='threshold',
            subject='philosophy',
            tier=item_id_tier(corpse),
            callback=on_complete,
            threshold=1,
            total_qs=1,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_int_quiz_bonus() +
                          self.player.get_quiz_extra_seconds('philosophy'),
            base_seconds=self.player.get_quiz_timer('philosophy'),
        )

    def _examine_corpse_direct(self, corpse):
        """Called when player selects a corpse from the identify menu."""
        self._start_corpse_identify(corpse, after_advance_turn=True)

    def _examine_corpse(self):
        """Called when player presses the examine key on a corpse on their tile."""
        px, py = self.player.x, self.player.y
        corpse = next(
            (i for i in self.ground_items if i.x == px and i.y == py
             and getattr(i, 'monster_id', None) is not None),
            None
        )
        if corpse is None:
            self.add_message("There is no corpse here to examine.", 'info')
            return
        # A monster type already studied is known forever — mark the corpse
        # identified so _start_corpse_identify goes straight to the lore screen.
        # (Studied by the hero himself: a kind the Book of Thoth only opened
        # the page of can still be studied, for its family.)
        if corpse.monster_id in getattr(self.player, 'studied_monster_ids', set()):
            corpse.id_level = 5
        self._start_corpse_identify(corpse, after_advance_turn=True)

    class _GoldDropEntry:
        """Sentinel shown in the drop menu when player has gold to drop."""
        id = '_gold_drop'
        @property
        def name(self): return "Drop Gold"

    _DROP_TABS = [
        ('All',         None),
        ('Equipment',   lambda i: hasattr(i, 'item_class') and getattr(i, 'item_class', '') in ('weapon','armor','shield','light','accessory','ammo')),
        ('Consumables', lambda i: hasattr(i, 'item_class') and getattr(i, 'item_class', '') in ('potion','flask','scroll','spellbook','wand','food')),
        ('Ingredients', lambda i: hasattr(i, 'item_class') and getattr(i, 'item_class', '') == 'ingredient'),
        ('Other',       lambda i: hasattr(i, 'item_class') and getattr(i, 'item_class', '') not in ('weapon','armor','shield','light','accessory','ammo','potion','flask','scroll','spellbook','wand','food','ingredient')),
    ]

    def _inside_rock(self) -> bool:
        """Is the hero standing inside solid rock (phasing through a wall)?
        Nothing can be set down there: a dropped item or gold pile was left
        in the wall, out of reach once the phasing ended (bug bash 4 MK-04)."""
        from dungeon import WALL, SECRET_DOOR
        px, py = self.player.x, self.player.y
        try:
            # (A statue's tile counts: phasing through one, nothing is set
            # down where no one could reach it: src/decor.py.)
            return (self.dungeon.tiles[py][px] in (WALL, SECRET_DOOR)
                    or (px, py) in self.dungeon.fixture_blocks)
        except (IndexError, AttributeError, TypeError):
            return False

    _ROCK_DROP_MSG = "You are inside solid rock: there is nowhere to set anything down."

    def _do_drop_item(self, item):
        if not self._gate('drop', worn=self._is_worn(item)):
            return
        if self._inside_rock():
            self.add_message(self._ROCK_DROP_MSG, 'warning')
            return
        # Sir Aldric's Cursed Lodestone. Its lore and the knight both say it
        # cannot be put down, but nothing enforced that: accept the burden,
        # drop it next turn, keep the karma. It now stays until it is laid on
        # an altar, where the curse breaks.
        if getattr(item, 'id', '') == 'cursed_lodestone':
            px, py = self.player.x, self.player.y
            if self.dungeon.is_altar(px, py):
                self.player.remove_from_inventory(item)
                self.add_message(
                    "You lay the stone on the altar, and it cracks along its length and is no more than a stone, so that somewhere a knight sleeps easier.", 'success')
                self._chron(
                    'oath', "Carried Sir Aldric's stone to an altar. It broke there.")
                # The oath sworn when the stone was taken is kept here: deed
                # kept.aldric_lodestone and the 'oath' point (taking the
                # stone is a promise and pays nothing; keeping it pays).
                self._keep_oath('aldric_lodestone')
                import deeds as _deeds_mod
                _deeds_mod.close_thread(self._deeds_reg(), 'aldric_candle')
                self._advance_turn()
            else:
                self.add_message(
                    "Your hand will not open when you try to set the stone down, for this is a thing to be laid before God and not left in a corridor.",
                    'warning')
            return
        # The Book of Thoth, laid on an altar while its return is owed:
        # refused unread, kept on time, or kept late (setne_tomb.py).
        if getattr(item, 'id', '') == 'book_of_thoth' and \
                self.dungeon.is_altar(self.player.x, self.player.y):
            if self._thoth_on_altar(item):
                return
        # Cursed EQUIPPED items cannot be dropped — but cursed items in inventory CAN be
        is_equipped = (item is self.player.weapon or item is self.player.ranged_weapon
                       or item is self.player.shield
                       or item in self.player.armor_slots
                       or item in getattr(self.player, 'accessory_slots', []))
        if is_equipped and (getattr(item, 'cursed', False) or getattr(item, 'buc', '') == 'cursed'):
            self.add_message(f"The {self._display_name(item)} is cursed and bound to you! Uncurse it first.", 'warning')
            return
        from items import is_stackable
        count = getattr(item, 'count', 1)
        if count > 1 and is_stackable(item):
            # Stacked item -> ask how many to drop (mirrors the gold prompt).
            self._drop_qty_item = item
            self.drop_qty_input = ''
            self.state = STATE_DROP_QTY_INPUT
            return
        self._finish_drop(item, count)

    def _finish_drop(self, item, qty):
        """Place ``qty`` of a (possibly stacked) item on the ground, then run all
        drop-time side effects (quest altars, BUC altar, chronicle hooks).

        ``drop_stack`` hands back a detached object -- never the one left in
        inventory -- so a later pickup can't self-merge and double the count."""
        dropped = self.player.drop_stack(item, qty)
        if dropped is None:
            return
        item = dropped   # operate on the detached / ground object below
        item.x, item.y = self.player.x, self.player.y
        if isinstance(item, Food):
            item._offered = True     # set down by the hero: a gift a Kappa or a Preta takes (slice M)
        self.ground_items.append(item)
        _dc = getattr(item, 'count', 1)
        if _dc > 1 and isinstance(item, Ammo):     # (arrows and bolts take a plain s)
            self.add_message(
                f"You drop {_dc} {re.sub(r' x[0-9]+$', '', self._display_name(item))}s.", 'info')
        else:
            # Any other stack as the pack names it ("Torch x4"): an s on the
            # end made Torchs and Potion of Healings.
            self.add_message(f"You drop the {self._bare_name(item)}.", 'info')

        # Track shard drop for Diogenes' Lantern quirk
        if getattr(item, 'id', '') == 'philosophers_shard':
            self.player.quirk_progress['shard_dropped'] = True
            self.player.quirk_progress['shard_drop_level'] = self.dungeon_level
            self.player.quirk_progress.setdefault('levels_without_shard', 0)
            self.add_message(
                "You abandon the Shard, and the dungeon's secrets grow darker without it.", 'warning'
            )

        # Check if Complete Tablet was dropped on the Abyssal Shimmer
        if item.id == 'complete_tablet_of_second_death':
            shimmer = next(
                (g for g in self.ground_items
                 if g.id == 'abyssal_shimmer' and g.x == item.x and g.y == item.y),
                None
            )
            if shimmer and not shimmer.activated:
                shimmer.activated = True
                self.add_message(
                    "The Shimmer writhes and twists with a great and violent magic!", 'success'
                )
                self.add_message(
                    "The Complete Tablet resonates with the Abyssal Shimmer.", 'info'
                )
                self._chron('boss', "Dropped the Complete Tablet on the Shimmer. Ground split. Something ancient stirs below.")

        # --- Ariadne quest: drop Bronze Bull at a fountain ---
        if getattr(item, 'id', '') == 'bronze_bull':
            tile = self.dungeon.tiles[self.player.y][self.player.x]
            if tile == FOUNTAIN:
                if getattr(self.dungeon, 'ariadne_shrine_door', None):
                    self._activate_ariadne_shrine(item)
                else:
                    # Right kind of place, wrong one: say so, keep the Bull.
                    self.add_message(
                        "The bull sits in the shallows and nothing answers, for this is not the water that it seeks.", 'info')

        # --- Athena quest: drop Eye of the Graeae at an altar ---
        if getattr(item, 'id', '') == 'eye_of_graeae':
            tile = self.dungeon.tiles[self.player.y][self.player.x]
            if tile == ALTAR:
                if getattr(self.dungeon, 'athena_shrine_door', None):
                    self._activate_athena_shrine(item)
                else:
                    self.add_message(
                        "The eye lies upon the altar and sees nothing, for whoever it was promised to is not listening here.", 'info')

        # --- Odin quest: drop Broken Gram on Odin's Altar ---
        odin_pos = getattr(self.dungeon, 'odin_altar_pos', None)
        if odin_pos and getattr(item, 'id', '') == 'broken_gram':
            px, py = self.player.x, self.player.y
            ax, ay = odin_pos
            tile = self.dungeon.tiles[py][px]
            if tile == ALTAR and (px, py) == (ax, ay):
                self._activate_odin_shrine(item, reforge=False)

        # --- Fenrir quest: drop Gleipnir component at Dwarven Forge ---
        forge_pos = getattr(self.dungeon, 'dwarven_forge_pos', None)
        if forge_pos:
            px, py = self.player.x, self.player.y
            if (px, py) == forge_pos:
                self._check_gleipnir_forge(px, py)

        # --- Vidar secret: drop leather scraps at Vidar's Altar ---
        vidar_pos = getattr(self.dungeon, 'vidar_altar_pos', None)
        if vidar_pos and getattr(item, 'id', '') == 'leather_scrap':
            px, py = self.player.x, self.player.y
            if (px, py) == vidar_pos:
                self._check_vidar_altar(px, py)

        # --- v2.13.0 altar drop-reveal: karma-gated BUC reveal on drop ---
        # Truthful at karma > 0 (cursed items are also consumed), deceptive
        # at karma < 0 (God does not help the wicked), silent at karma == 0.
        # Handled entirely in game_divine._altar_drop_reveal; no quiz.
        tile = self.dungeon.tiles[self.player.y][self.player.x]
        if tile == ALTAR and hasattr(item, 'buc'):
            consumed = self._altar_drop_reveal(item)
            if consumed and item in self.ground_items:
                self.ground_items.remove(item)

        self._advance_turn()

    # ------------------------------------------------------------------

    def _item_is_known(self, item) -> bool:
        """Return True if the item is known: this copy identified, or its kind
        known (player.knows_item_type: per-id, per-class for accessories, and
        identify-v3.1 split form × material). A known kind fully identifies
        every copy (items.is_fully_known)."""
        if not hasattr(item, 'identified'):
            return True  # items without an identified flag are always known
        # Exactly what the NAME reveals (hud_context.item_display_name).
        # ``item.identified`` is True at a stored 4, which scripted grants
        # write without identifying.
        from items import is_fully_known
        return is_fully_known(item, self.player)

    _EXAMINE_TABS = [
        ('Weapons',     lambda i: isinstance(i, Weapon)),
        ('Armor',       lambda i: isinstance(i, (Armor, Shield))),
        ('Accessories', lambda i: isinstance(i, Accessory)),
        ('Scrolls',     lambda i: isinstance(i, (Scroll, Spellbook))),
        ('Wands',       lambda i: isinstance(i, Wand)),
        ('Potions',     lambda i: isinstance(i, Potion)),
        # Coatings and thrown flasks (coatings.py, data/items/flask.json).
        ('Flasks',      lambda i: getattr(i, 'item_class', '') == 'flask'),
        ('Food',        lambda i: isinstance(i, (Food, Ingredient))),
        ('Other',       lambda i: isinstance(i, Ammo) or
                         getattr(i, 'item_class', '') not in
                         ('weapon','armor','shield','accessory','scroll','spellbook',
                          'wand','potion','flask','food','ingredient')),
    ]

    def _get_item_stats_brief(self, item) -> str:
        """Return a brief one-line stats string for examine menu display."""
        from items import Weapon, Armor, Shield, Accessory, Wand, Scroll, Spellbook, Ammo, Food, Ingredient, Lockpick
        if isinstance(item, Weapon):
            dmg = item.base_damage if item.base_damage else (item.damage or '?')
            two_h = ' 2H' if getattr(item, 'two_handed', False) else ''
            return f"{item.weapon_class}{two_h}  {dmg} dmg  tier {item.tier}"
        elif isinstance(item, Armor):
            import gear
            if gear.is_core(item):
                return f"{item.slot}  -{gear.ac_value(item)} AC  tier {item.tier}"
            # A minor piece gives no AC: its enchantment, if it has one.
            import enchantments
            return f"{item.slot}  {enchantments.label(item) or 'plain'}  tier {item.tier}"
        elif isinstance(item, Shield):
            import gear
            if gear.is_light(item):
                return f"light  sight +{getattr(item, 'sight', 0)}  no AC  tier {item.tier}"
            if gear.is_standard(item):
                return f"standard  no AC  tier {item.tier}"
            return f"shield  -{gear.ac_value(item)} AC  tier {item.tier}"
        elif isinstance(item, Accessory):
            fx = item.effects or {}
            if worn_statuses(fx):
                from status_effects import EFFECT_INFO
                names = [(EFFECT_INFO.get(s) or (str(s).replace('_', ' ').title(),))[0]
                         for s in worn_statuses(fx)]
                return f"grants {' and '.join(names)}"
            if 'stat' in fx and 'amount' in fx:
                return f"{fx['stat']} +{fx['amount']}"
            # Equip-time effects empty — fall back to the carry bonus
            # that is the item's actual mechanical point (Charmander
            # Stuffie, Dreamspun Sketchbook). Per user feedback
            # 2026-05-29: examine card was rendering "? +0" for these.
            cb = getattr(item, 'carry_bonus', None) or {}
            if 'stat' in cb and 'amount' in cb:
                return f"{cb['stat']} +{cb['amount']} (carried)"
            # Last resort: a generic class label instead of the
            # broken '? +0'.
            return item.item_class.replace('_', ' ').title()
        elif isinstance(item, (Wand, Scroll, Spellbook)):
            # What it does in a phrase (item_words.py, data/ui/item_effects.json):
            # it said "Effect: Heal  tier 1", a code name and no amount. A
            # wand keeps its charges; a book's phrase carries its MP.
            import item_words
            short = item_words.short_line(item, getattr(self, 'player', None)) or \
                item.item_class.replace('_', ' ').title()
            if isinstance(item, Wand):
                return f"{short}  Charges: {item.charges}/{item.max_charges}"
            return short
        elif isinstance(item, Food):
            return f"+{item.sp_restore} SP  +{item.hp_restore} HP"
        elif isinstance(item, Ingredient):
            # What the part is rich in, and how many dishes call for it.
            import kitchen
            return kitchen.nature_line(item.id)
        elif isinstance(item, Ammo):
            return f"{item.ammo_type}  x{item.count}"
        elif getattr(item, 'item_class', '') == 'treasure':
            import treasure as _tr
            return f"{_tr.kind_label(item)}: {_tr.value_text(self.player, item)}"
        elif getattr(item, 'quiz', None):
            q = item.quiz
            return (f"Asks a question when drunk: +{q.get('amount', 1)} {q.get('stat', 'WIS')} "
                    f"for good, or wasted")
        elif getattr(item, 'item_class', '') == 'potion':
            # (It said only "Potion".)
            import item_words
            return item_words.short_line(item, getattr(self, 'player', None)) or 'Potion'
        elif isinstance(item, Lockpick):
            return "lockpick"
        return item.item_class.replace('_', ' ').title()


    # ------------------------------------------------------------------
    # Merchant shop  (Y key)
    # ------------------------------------------------------------------

    def _open_shop(self):
        """Open the shop of a trader standing beside the hero (game_traders.py:
        Buy, Sell and Services). A trader who has sold everything still buys.
        Haggling is remembered on the goods themselves (it used to reset each
        time the shop opened, so any item could be walked down to 1 gold)."""
        self._trader_open_adjacent()

    @staticmethod
    def _haggle_discount_for_chain(chain: int) -> int:
        """Return the percent discount granted by a haggle chain length.

        10% per chain step (i.e., per escalator tier reached), capped at 50%.
        Chain 0 -> 0%, chain 1 -> 10%, ..., chain 5 -> 50%, chain >5 -> 50%.
        """
        return min(max(0, chain) * 10, 50)

    @staticmethod
    def _apply_haggle_discount(price: int, chain: int) -> int:
        """Return the new price after applying the chain-based haggle discount."""
        discount = Game._haggle_discount_for_chain(chain)
        return max(1, int(price * (100 - discount) / 100))

    def _haggle_item(self, sel: int):
        """Haggle over a shop item via economics escalator chain quiz."""
        m = self._shop_merchant
        item = m.stock[sel]
        iname = self._bare_name(item)            # as the shop shows it
        # As the shop quotes it (with what the hero's deeds did to his prices).
        original_price = self._trader_price(sel)
        _base = m.prices[sel]
        self.add_message(f"You try to haggle over the {iname}...", 'info')
        self.quiz_title = "HAGGLE  --  ECONOMICS"
        self.state = STATE_QUIZ

        def on_complete(result):
            chain = result.score
            if chain == 0:
                self.add_message(
                    f"{getattr(m, 'person', 'The trader')} is unimpressed. Price stays at {original_price:,} gold.",
                    'warning')
            else:
                discount = self._haggle_discount_for_chain(chain)
                m.prices[sel] = self._apply_haggle_discount(_base, chain)
                new_price = self._trader_price(sel)
                self.add_message(
                    f"{getattr(m, 'person', 'The trader')} relents! {iname}: {original_price:,} -> {new_price:,} gold ({discount}% off).",
                    'success')
            haggled = getattr(self, '_shop_haggled', set())
            haggled.add(sel)
            self._shop_haggled = haggled
            try:
                self._shop_merchant.stock[sel]._haggled = True
            except (AttributeError, IndexError):
                pass
            self.state = STATE_SHOP

        self.quiz_engine.start_quiz(
            mode='escalator_chain',
            subject='economics',
            tier=1,
            callback=on_complete,
            max_chain=5,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('economics'),
            base_seconds=self.player.get_quiz_timer('economics'),
        )


    # ------------------------------------------------------------------
    # Encyclopedia  (b key)
    # ------------------------------------------------------------------

    _ENCYCLOPEDIA_CATS = [
        ('a', 'bestiary', 'Bestiary'),
        ('b', 'weapon', 'Armory'),
        ('c', 'armor', 'Armor'),
        ('d', 'accessory', 'Accessories'),
        ('e', 'scroll', 'Scrolls'),
        ('f', 'wand', 'Wands'),
        ('g', 'spellbook', 'Spellbooks'),
        ('h', 'journal', 'Journal'),
        ('i', 'lore_hints', 'Lore Hints'),
        ('j', 'recipes', 'Recipes'),
        ('k', 'treasure', 'Treasure'),
        ('l', 'wonders', 'Wonders'),     # the Soul Spheres and the Draught
        ('m', 'lore_codex', 'Lore Codex'),   # every topic card met (topic_cards.py)
        ('n', 'achievements', 'Achievements'),   # the Seeker's, across every run (seeker_screen.py)
    ]

    def _open_encyclopedia(self):
        """Open the encyclopedia browser."""
        self.encyclopedia_category = ''
        self.encyclopedia_entries = []
        self.encyclopedia_selection = 0
        self._encyclopedia_cat_idx = 0
        self._encyclopedia_article_scroll = 0
        self._encyclopedia_entry = None
        self._encyclopedia_from_observe = False
        self.state = STATE_ENCYCLOPEDIA

    def _wonder_entries(self) -> list:
        """The Wonders pages the hero has earned: a Soul Sphere once its kind
        is known (it is found as a caged sphere of unknown worth; thrown, it
        is known), the Draught of Mimir's Well once held (it is known on
        sight). Each entry carries ``_kind`` ('sphere' / 'draught')."""
        import json
        from paths import data_path
        p = self.player
        known = set(getattr(p, 'known_item_ids', ()) or ())
        seen = set(getattr(p, 'seen_item_ids', ()) or ())
        entries = []
        try:
            with open(data_path('data', 'items', 'artifact.json'), encoding='utf-8') as f:
                arts = json.load(f)
            with open(data_path('data', 'items', 'potion.json'), encoding='utf-8') as f:
                pots = json.load(f)
        except (OSError, ValueError):
            return []
        for iid, d in arts.items():
            if isinstance(d, dict) and isinstance(d.get('sphere'), dict) and iid in known:
                entries.append({'_id': iid, '_kind': 'sphere', **d})
        d = pots.get('draught_of_mimir')
        if isinstance(d, dict) and ('draught_of_mimir' in known or 'draught_of_mimir' in seen):
            entries.append({'_id': 'draught_of_mimir', '_kind': 'draught', **d})
        entries.sort(key=lambda e: e.get('name', e['_id']))
        return entries

    def _bestiary_known_kinds(self) -> set:
        """The monster kinds listed in the Bestiary: every kind the hero has
        seen (known_monster_ids), every kind he has studied or had opened,
        plus any carried corpse studied for lore. Only an IDENTIFIED kind
        gets its full page (_family_has_page, ruling 1 of
        MONSTER_FAMILIES_DESIGN.md); a kind only seen gets a short one."""
        known = set(getattr(self.player, 'known_monster_ids', set()) or ())
        known |= set(getattr(self.player, 'studied_monster_ids', set()) or ())
        known |= set(getattr(self.player, 'lore_known_monster_ids', set()) or ())
        for item in getattr(self.player, 'inventory', []) or []:
            mid = getattr(item, 'monster_id', None) or getattr(item, 'kind', None)
            if mid and getattr(item, 'lore_identified', False):
                known.add(mid)
        return known

    def _open_bestiary_page(self, kind) -> bool:
        """Open the Encyclopedia straight onto ``kind``'s Bestiary page, the
        page B -> Bestiary -> Enter shows (O on a creature the hero knows,
        2026-10-18). Esc returns to play. False, with the state untouched,
        when the kind has no full page: it must be identified (studied,
        opened by the Book of Thoth, or its family at tier 1 or more)."""
        if (not kind or kind not in self._bestiary_known_kinds()
                or not self._family_has_page(kind)):
            return False
        prev_state = self.state
        self._open_encyclopedia()
        self.encyclopedia_category = 'bestiary'
        self._encyclopedia_cat_idx = next(
            (i for i, c in enumerate(self._ENCYCLOPEDIA_CATS) if c[1] == 'bestiary'), 0)
        self._bestiary_view = 'kinds'        # O opens a kind's page, never the Families list
        self._encyclopedia_load_entries('bestiary')
        idx = next((i for i, e in enumerate(self.encyclopedia_entries or [])
                    if e.get('_id') == kind), None)
        if idx is None:
            self.encyclopedia_category = ''
            self.encyclopedia_entries = []
            self.state = prev_state
            return False
        self.encyclopedia_selection = idx
        self._encyclopedia_entry = self.encyclopedia_entries[idx]
        self._encyclopedia_article_scroll = 0
        self._encyclopedia_from_observe = True     # Esc goes back to play
        return True

    def _encyclopedia_load_entries(self, category: str):
        """Load known entries for the given category from JSON data files."""
        import json
        from paths import data_path
        base = data_path('data')

        known_ids = getattr(self.player, 'known_item_ids', set())
        if category == 'treasure':
            # Treasure is known by sight (treasure.py): every kind the hero
            # has held or had valued has a page; its worth shows once valued.
            known_ids = (set(getattr(self.player, 'seen_item_ids', ()) or ())
                         | set(getattr(self.player, 'appraised_treasure', ()) or ()))

        if category == 'wonders':
            self.encyclopedia_entries = self._wonder_entries()
            return
        if category == 'lore_codex':
            # Every topic a quiz has asked from, its card readable here.
            import topic_cards
            self.encyclopedia_entries = topic_cards.codex_entries(self.player)
            return
        if category == 'journal':
            # The Journal draws from the register and the entries directly
            # (game_render._draw_journal); the list stays for old callers.
            from chronicle import entries_of
            self.encyclopedia_entries = [
                {'name': entry.get('text', ''), 'lore': ''} for entry in entries_of(self)
            ]
            self._journal_tab = 0
            self._journal_scroll = 0
            return
        if category == 'lore_hints':
            self.encyclopedia_entries = [
                {'name': hint, 'lore': ''} for hint in self._recalled_hints
            ]
            return
        if category == 'recipes':
            # Show discovered compound recipes with their ingredients
            import json as _rjson
            from paths import data_path as _rdp
            try:
                with open(_rdp('data', 'items', 'recipes.json'), encoding='utf-8') as f:
                    all_recipes = _rjson.load(f)
                entries = []
                # recipes.json is a DICT keyed by recipe id -- iterate its
                # VALUES (iterating it directly yields string keys and .get()
                # raised, which the bare except below silently swallowed, leaving
                # the Recipes tab permanently empty). Matches the bestiary/item
                # branches fixed in the same pass.
                recipe_list = all_recipes.values() if isinstance(all_recipes, dict) else all_recipes
                import kitchen as _kit
                for recipe in recipe_list:
                    rname = recipe.get('name', '')
                    if rname in self._cooked_recipes:
                        ings = ', '.join(_kit.part_name(p) for p in recipe.get('ingredients', []))
                        does = ', '.join(_kit.dish_effects(self.player, recipe))
                        flavor = recipe.get('flavor', '')
                        entries.append({
                            'name': rname,
                            'lore': f"Ingredients: {ings}. {does}. {flavor}".strip(),
                        })
                self.encyclopedia_entries = entries
            except Exception:
                self.encyclopedia_entries = []
            return
        if category == 'bestiary':
            path = os.path.join(base, 'monsters.json')
            try:
                with open(path, encoding='utf-8') as f:
                    all_defs = json.load(f)
            except Exception:
                self.encyclopedia_entries = []
                return
            # Tab switches the Bestiary between its Kinds and its Families
            # (monster family knowledge, src/family_lore.py).
            if getattr(self, '_bestiary_view', 'kinds') == 'families':
                self.encyclopedia_entries = self._bestiary_family_entries()
                return
            # Every kind seen (known_monster_ids), plus carried corpses
            # studied for lore (_bestiary_known_kinds). A kind not yet
            # identified is listed with a short page (`_known`: False).
            known_kinds = self._bestiary_known_kinds()
            entries = []
            for k, v in all_defs.items():
                if k in known_kinds:
                    entries.append({'_id': k, **v, '_known': self._family_has_page(k)})
            # (case-blind: monsters.json spells some names in lower case,
            # which sorted them after every capitalised one)
            entries.sort(key=lambda e: str(e.get('name', e['_id'])).lower())
            self.encyclopedia_entries = entries
        else:
            path = os.path.join(base, 'items', f'{category}.json')
            try:
                with open(path, encoding='utf-8') as f:
                    all_items = json.load(f)
            except Exception:
                self.encyclopedia_entries = []
                return
            entries = []
            if isinstance(all_items, dict):
                # The id is the dict KEY -- the values carry no inner 'id' field,
                # so the old entry.get('id') matched nothing and EVERY item
                # category came up empty. Match on the key and inject it as _id
                # for the renderer (mirrors the bestiary path above).
                for k, v in all_items.items():
                    if k in known_ids:
                        entries.append({'_id': k, **v})
            else:
                for entry in all_items:
                    if entry.get('id', '') in known_ids:
                        entries.append(entry)
            entries.sort(key=lambda e: e.get('name', e.get('_id', e.get('id', ''))))
            self.encyclopedia_entries = entries


    # ------------------------------------------------------------------
    # Debug overlay  (F2 — dev-only, not in help screen)
    # ------------------------------------------------------------------


def _recover_in_loop(game, where):
    """Recover from an error raised inside the game loop so a single broken
    event / update / render frame never takes the whole game down.

    Writes the full traceback to the verbose error log (which survives in the
    windowed bundle, where print() goes nowhere), shows the player a calm
    message, and resets to a playable state. Every step is itself guarded --
    the recovery path must never raise.
    """
    try:
        from game_log import log_error
        log_error(f"recovered from error in {where}")
    except Exception:
        pass
    try:
        import traceback
        traceback.print_exc()    # dev-console convenience; silent in the bundle
    except Exception:
        pass
    try:
        game.add_message("Something glitched, but the game recovered. "
                         "(Details saved to the error log.)", 'danger')
    except Exception:
        pass
    try:
        # A run that has ended stays ended: an error on the death screen used
        # to put a dead hero back in play, and the next save brought them back.
        # A question that was on screen when the frame broke is answered
        # wrong, not forgotten: dropping it left the attack, prayer or
        # identify unresolved and unpunished.
        try:
            from quiz_engine import QuizState as _QS
            _qe = getattr(game, 'quiz_engine', None)
            if (_qe is not None and getattr(_qe, 'callback', None) is not None
                    and _qe.state != _QS.COMPLETE and 'render' not in str(where)):
                _qe._end(success=False)
        except Exception:
            pass
        if (getattr(game, 'state', None) not in (STATE_DEAD, STATE_VICTORY)
                and not getattr(game, '_run_over', False)):
            game.state = STATE_PLAYER
    except Exception:
        pass


def _restore_saved_game(screen, player_name: str, state: dict):
    """Rebuild a Game from a save that unpickled. Returns (game, None), or
    (None, notice) when the restore failed.

    A save that unpickles but will not restore used to be left in place with
    "Please try again": the same failure came back on every attempt, so the
    name was locked forever. It is now moved aside (kept, never deleted) so
    the name is free and the file can still be sent in."""
    game = None
    try:
        # The throwaway Game below builds a real floor 1, which rolled
        # for (and half the time consumed) a floor-1 bones file.
        _had_nb = os.environ.get('PQ_NO_BONES')
        os.environ['PQ_NO_BONES'] = '1'
        try:
            game = Game(screen,
                        player_name=state.get('player_name', player_name),
                        secret_build=state.get('secret_build'), new_run=False)
        finally:
            if _had_nb is None:
                os.environ.pop('PQ_NO_BONES', None)
        game.load_state(state)
        ok = game._load_looks_valid(state)
    except Exception:
        try:
            from game_log import log_error
            log_error(f"load_state failed for {player_name!r}")
        except Exception:
            pass
        ok = False
    if ok:
        return game, None
    # Do NOT enter the game loop: a broken game would overwrite the save on
    # quit. Keep the file, out of the way, and say where it went.
    from save_system import set_aside_save
    _kept = set_aside_save(player_name)
    notice = ("That saved journey could not be restored. It has been kept as "
              f"{os.path.basename(_kept)} and was not overwritten."
              if _kept else
              "That saved journey could not be restored. It was left untouched.")
    return None, notice


# The world's turn pauses the Kit / sheet "Result" capture (_world_turn).
# Wrapped here, not with a decorator line, so _advance_turn's source reads
# as before.
Game._advance_turn = _world_turn(Game._advance_turn)


def main():
    from save_system import save_exists, load_game, save_game

    # Windows DPI awareness BEFORE the display starts (bug bash 4, call 15):
    # the game sees real pixels instead of being bitmap-stretched at 125-150 %.
    import display_setup
    display_setup.enable_dpi_awareness()
    pygame.init()
    _di = pygame.display.Info()
    # The window, frame and all, fits the desktop WORK AREA (not over the
    # taskbar), centred there: 1600x900 when it fits, else as big as fits.
    (_start_w, _start_h), _pos, _room = display_setup.initial_window(
        (layout.WINDOW_W, layout.WINDOW_H), (_di.current_w, _di.current_h))
    if _pos is not None:
        os.environ['SDL_VIDEO_WINDOW_POS'] = f"{_pos[0]},{_pos[1]}"
    layout.update(_start_w, _start_h)
    screen = pygame.display.set_mode((_start_w, _start_h), pygame.RESIZABLE)
    os.environ.pop('SDL_VIDEO_WINDOW_POS', None)
    # 1280x720 is the supported floor; the window is held there unless the
    # work area itself is smaller, where the COMPACT layout (ui_scale below
    # 1.0) takes over. Below about 400x300 every panel would compute a
    # negative size and raise.
    try:
        pygame.display.set_window_minimum_size(min(1280, _room[0]), min(720, _room[1]))
    except Exception:
        pass
    try:
        from game_log import log_info
        log_info(f"display: {display_setup.report(screen.get_size())}")
    except Exception:
        pass
    pygame.display.set_caption("Philosopher's Quest")
    # UI art kit (assets/ui/): loaded ONCE, here, after the window exists
    # and before anything is drawn. Draw calls never load art: a stall in
    # a draw would come off the combat quiz timer. With no art present the
    # kit is empty and every UI helper draws procedurally.
    # load() never raises by contract; the guard is a backstop so a broken
    # assets/ui/ can never stop the game from starting (empty kit instead).
    import ui_theme
    try:
        ui_theme.load()
    except Exception:
        ui_theme.unload()
    clock = pygame.time.Clock()

    global _crash_game_ref

    # One-shot notice shown on the next welcome screen (e.g. after a failed load).
    _load_notice = None
    # Achievements won as a run ended whose popup never opened (a fall: the
    # death screen is no place for them), so the title shows their cards. An
    # ending's own popup opens the queued ones after it (the Stone home).
    _carry_cards: list = []

    # The soundtrack (music.py): from the title screen on, looped; F5 switches it.
    try:
        import music as _music
        _music.start()
    except Exception:
        pass

    while True:
        # The last run is over (or there was none): a crash from here on must
        # not emergency-save it back to life.
        _crash_game_ref = None
        # A dish's song cut short by the run's end: the soundtrack again.
        try:
            _music.end_song()
        except Exception:
            pass
        # ---------- welcome / study screen ----------
        welcome = WelcomeScreen(screen, VERSION, notice=_load_notice)
        _load_notice = None
        if _carry_cards:
            welcome._seeker_won(_carry_cards)
            _carry_cards = []
        player_name, secret_build = welcome.run(clock)

        if player_name == '__STUDY_MODE__':
            study = StudyMode(screen)
            study.run(clock)
            if getattr(study, '_seeker', None) is not None:
                study._seeker.flush()     # Study Mode's answers, for its own achievements
            continue  # return to welcome screen after study mode
        if player_name == '__SEEKER_PROFILE__':
            from seeker_screen import SeekerScreen
            SeekerScreen(screen).run(clock)
            continue  # back to the welcome screen (F4 there)

        # Sync layout to actual window size (may have been resized during welcome)
        _cur_w, _cur_h = screen.get_size()
        layout.update(_cur_w, _cur_h)

        # ---------- load or create game ----------
        # The save is NOT deleted here. It persists on disk as a recovery anchor
        # until the run actually ends: death/victory delete it via _on_game_over,
        # and an explicit "exit without saving" deletes it too. Deleting on load —
        # before load_state was known to have succeeded — is what silently
        # destroyed progress when a restore only partially took.
        # Look the save up by the name the hero is stored under: a secret
        # build typed in lower case ("fianna") is saved as "Fianna", and save
        # files are named case-sensitively. Looking up the raw text missed
        # the save, started a new hero and autosaved over it (v3.2.0).
        from naming import hero_name
        player_name = hero_name(player_name, secret_build)
        state = None
        if save_exists(player_name):
            state = load_game(player_name)
            if not isinstance(state, dict) or not state:
                # There IS a save and it will not read. Keep it, out of the
                # way, and say so: starting a new hero here overwrote it.
                from save_system import set_aside_save
                _kept = set_aside_save(player_name)
                _load_notice = ("That saved journey could not be read. It has been kept as "
                                f"{os.path.basename(_kept)} and was not overwritten."
                                if _kept else
                                "That saved journey could not be read. It was left untouched.")
                continue
        if state:
            game, _load_notice = _restore_saved_game(screen, player_name, state)
            if game is None:
                continue
        else:
            game = Game(screen, player_name=player_name, secret_build=secret_build)

        _crash_game_ref = game

        # ---------- game loop ----------
        # Each frame's three phases (input, update, render) are independently
        # guarded: a crash in any one is logged with a full traceback and the
        # game recovers to a playable state instead of dying. render() was
        # previously UNGUARDED -- a draw error would crash the whole game.
        from game_log import log_session_start
        log_session_start(VERSION, getattr(game, 'player_name', '?'),
                          getattr(game, 'secret_build', None))
        running = True
        while running:
            dt = clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                try:
                    # Only an EXPLICIT `return False` from handle_event quits --
                    # a forgotten/None return must never silently close the game.
                    if game.handle_event(event) is False:
                        # Record EXACTLY why we're exiting. A "the window just
                        # closed" report then resolves to one of: a real window-X
                        # (event=Quit, state=PLAYER/Quiz), the confirm-exit dialog
                        # (event=Quit, state=CONFIRM_EXIT), an ESC in an unlisted
                        # state (event=KeyDown), or a SPURIOUS/external Quit
                        # (event=Quit mid-Quiz with no dialog) -> OS/display event.
                        try:
                            from game_log import log_info
                            _ev = pygame.event.event_name(getattr(event, 'type', 0))
                            log_info(f"GAME EXIT via handle_event->False | event={_ev} | "
                                     f"state={getattr(game, 'state', '?')} | "
                                     f"save_on_quit={getattr(game, '_save_on_quit', '?')}")
                        except Exception:
                            pass
                        running = False
                except Exception:
                    _recover_in_loop(
                        game, f"handle_event (event type {getattr(event, 'type', '?')})")
            # Backstop: if the window's real size differs from the layout
            # (maximise, fullscreen, a display change, any missed event),
            # resize now. Two tuples compared: free.
            try:
                _sz = screen.get_size()
                if _sz != (layout.WINDOW_W, layout.WINDOW_H):
                    game.on_resize(*_sz)
            except Exception:
                _recover_in_loop(game, "resize sync")
            try:
                game.update(dt)
            except Exception:
                _recover_in_loop(game, "update")
            try:
                game.render()
            except Exception:
                _recover_in_loop(game, "render")

        # Save on clean exit if the game is still in progress and player chose to save
        if (game.state not in (STATE_DEAD, STATE_VICTORY) and game._save_on_quit
                and not getattr(game, '_run_over', False)):
            # A question left unanswered is a wrong answer, an unfinished
            # Necronomicon recital fails, and a spell still being aimed is
            # cancelled and refunded. None of these is saved, so quitting in
            # the middle of one lost what the action had already spent (the
            # corpse, the ingredients, the MP) or dodged its cost.
            from save_system import settle_unfinished_actions
            settle_unfinished_actions(game)
            if (game.state not in (STATE_DEAD, STATE_VICTORY)
                    and not getattr(game, '_run_over', False)) and not save_game(game):
                # The on-disk save is no longer deleted on load, so the previous
                # good state remains and the run is still recoverable — but record
                # that this session did not persist.
                print("[Save] quit-save failed; previous save retained on disk")
        # The Seeker's counters are written however the run ended.
        try:
            game._seeker_flush()
        except Exception:
            pass

        # Achievements won as the run ended wait for the title screen. By
        # now each frame has moved them into the popup queue, which opens
        # nothing over the death screen: read them from there too
        # (_seeker_unshown). Reading only _seeker_pending found it empty, so
        # what a fall earned never showed its card.
        try:
            _carry_cards = list(game._seeker_unshown())
        except Exception:
            _carry_cards = list(getattr(game, '_seeker_pending', None) or [])
        # If game ended by death or victory, loop back to welcome screen
        # (unless the window itself was closed: then the game quits)
        if game.state in (STATE_DEAD, STATE_VICTORY) and not getattr(game, '_window_closed', False):
            continue

        # Otherwise player quit mid-game — exit for real
        break

    pygame.quit()
    sys.exit()


_crash_game_ref = None   # set by main() once Game is constructed

if __name__ == "__main__":
    # The release build's self-test (src/selftest.py): write a save and a
    # Seeker profile where a player's would go, read both back, then quit.
    if '--selftest-saves' in sys.argv:
        import selftest
        sys.exit(selftest.run(sys.argv[1:], game_cls=Game, restore=_restore_saved_game))
    import crash_handler as _crash
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        # Log the fatal escape (full traceback) BEFORE building the crash
        # report, so even if report-writing fails the error is in ERROR_LOG.txt.
        try:
            from game_log import log_error
            log_error("FATAL: unhandled exception escaped main()")
        except Exception:
            pass
        path = _crash.write_crash_report(*sys.exc_info(), game=_crash_game_ref)
        print(f"\nCRASH -- report written to:\n  {path}", file=sys.stderr)
        raise

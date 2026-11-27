"""Hero-build specials: one active or passive ability per Secret Build.

DATA + RESOLVERS only. Wiring (V menu integration, passive hooks) lives in
the relevant mixins. All active specials use AI escalator_chain max_chain=5
with chain-tier-graded effects per the design spec.

Boss CC immunity: any special that applies a status effect (charm, fear,
confuse, paralyze, sleep, immobilize) checks `is_boss_or_huge(monster)`
and skips, picks only a foe that can take it (`_can_hold`: not a bystander,
not one whose nature refuses it) and lays it through Monster.hold (`_hold`).
Damage specials work on bosses, a share of their health a tenth as large
(floor_curve.wound, WOUND_NAMED). A cure lifts what a cure lifts
(status_effects.ailments_on).

Passives are stored on `player.hero_passives: set[str]` and checked at
hook sites in combat.py, player.py, game_menus.py, and main.py.
"""
from __future__ import annotations
from naming import quantity
import random
from floor_curve import power_share as _power_share, target_hp as _target_hp, wound as _wound
from pet_system import growth as _pet_growth
from geom import monster_at_tile
from monster import the_name, pronouns


# A hero's healing power restores at least this share of their own health per
# link of the chain (or the written figure, if more): 50 HP was a full heal
# at the top of the dungeon and a twentieth of one at the bottom.
HERO_HEAL_SHARE = 0.06


def is_boss_or_huge(monster) -> bool:
    """Standard boss-immunity check, mirroring game_magic.py.

    "Huge" was a flat `max_hp > 500`. Once monster HP was sized to depth that
    made every ordinary monster past floor 30 huge: the crowd-control specials
    did nothing and the damage ones were halved on the floors they are used
    on. Huge is now 500 HP or twice an ordinary monster of its floor,
    whichever is more.
    """
    if monster is None:
        return False
    if getattr(monster, 'is_boss', False):
        return True
    floor = int(getattr(monster, 'peak_floor', 0) or getattr(monster, 'min_level', 1) or 1)
    return getattr(monster, 'max_hp', 0) > max(500, 2.0 * _target_hp(floor))


def _in_reach(game):
    """The creatures a hero power can act on: all, or, swallowed, only what
    holds him (holds.strikable)."""
    import holds
    return holds.strikable(game.player, game.monsters)


def _aims(game, m) -> bool:
    """The power can be aimed at ``m``: the hero's own eyes see it, in a clear
    line, not hidden (Game._can_aim_at). A bare test stand-in that lacks it
    asks ``_sees_monster``. Until 2026-11-27 the powers asked only whether
    its tile showed, and the Crown of Brahma, tremor sense or Detect Monsters
    showed tiles through walls."""
    aim = getattr(game, '_can_aim_at', None)
    return aim(m) if aim is not None else game._sees_monster(m)


def _clear_line(game, m) -> bool:
    """A burst round the hero reaches ``m``: a clear line from him to some
    tile of it (beside him, always). Not sight: blinded, the flame still
    burns what stands round him; never through a wall."""
    from geom import occupied_tiles
    px, py = game.player.x, game.player.y
    dungeon = getattr(game, 'dungeon', None)
    for tx, ty in occupied_tiles(m):
        if max(abs(tx - px), abs(ty - py)) <= 1 or dungeon is None:
            return True
        from combat import _line_of_sight
        if _line_of_sight(px, py, tx, ty, dungeon):
            return True
    return False


def _is_foe(monster) -> bool:
    """Something a hero power should be spent on: not the cow, an encounter
    NPC, the unicorn, or a creature already charmed to the player's side."""
    return not (getattr(monster, '_npc_encounter_tag', None)
                or getattr(monster, '_flavor_encounter_tag', None)
                or getattr(monster, '_is_unicorn', False)
                or (hasattr(monster, 'has_effect') and monster.has_effect('charmed')))


def _can_hold(monster, effect: str) -> bool:
    """A foe the power may be spent on that can take ``effect``: not the cow,
    an encounter NPC or one already charmed (_is_foe), and not one whose
    nature refuses it (Monster.resists_control: the mindless know no fear,
    the dead take no charm, a named foe is never charmed or frightened)."""
    if not _is_foe(monster):
        return False
    rc = getattr(monster, 'resists_control', None)
    return not (rc is not None and rc(effect))


def _hold(monster, effect: str, turns: int) -> None:
    """Lay ``effect`` through Monster.hold (the longer of old and new, a
    named foe's cap and grace, what its nature refuses). The specials wrote
    the status straight in, so a golem was confused and a zombie charmed."""
    if hasattr(monster, 'hold'):
        monster.hold(effect, int(turns))
    else:
        cur = int(monster.status_effects.get(effect, 0) or 0)
        monster.status_effects[effect] = max(cur, int(turns))


def _ailments(player) -> list:
    """What a hero cure may lift, the most urgent first (the shared rule)."""
    from status_effects import ailments_on
    return ailments_on(player)


def _ailment_name(effect: str) -> str:
    """The status's own name, in lower case ("poisoned" read as a code id)."""
    from status_effects import EFFECT_INFO
    return str((EFFECT_INFO.get(effect) or (effect.replace('_', ' '),))[0]).lower()


def _named_or_huge(monster) -> bool:
    """Who takes a tenth of a share-of-health effect: any named foe (boss,
    mini-boss, seal demon) or anything huge for its floor."""
    return bool(is_boss_or_huge(monster) or getattr(monster, 'is_mini_boss', False)
                or getattr(monster, 'is_seal_demon', False))


# ---------------------------------------------------------------------------
# Active specials — chain-escalator AI quiz with tier-graded effects
# ---------------------------------------------------------------------------
#
# Each entry shape:
#   id            unique power id (matches the V-menu pid dispatch)
#   name          display label
#   desc          short flavor line, shown in menu
#   cooldown      turns until reusable (~250-500 = once-per-floor)
#   effect        resolver key (see HERO_EFFECT_DISPATCH below)
#   boss_immune   True if status-application should skip bosses
#   tier_effects  dict mapping chain depth 0..5 to effect parameters
#                 (effect-specific shape; see resolver functions)

HERO_SPECIALS: dict[str, dict] = {
    # ----- Philosophers -----
    "aristotle of stagira": {
        'id': 'hero_aristotles_catalogue',
        'name': "Aristotle's Catalogue",
        'desc': 'Identify a number of unidentified items in your pack (chain-scaled).',
        'cooldown': 400,
        'effect': 'identify_n',
        'tier_effects': {0: 0, 1: 1, 2: 2, 3: 3, 4: 5, 5: 999},
    },
    "socrates of athens": {
        'id': 'hero_maieutic_question',
        'name': 'Maieutic Question',
        'desc': 'Confuse visible humanoids; bosses untouched.',
        'cooldown': 300,
        'effect': 'confuse_visible',
        'boss_immune': True,
        'tier_effects': {
            0: {'count': 0, 'duration': 0, 'slow_too': False},
            1: {'count': 1, 'duration': 3, 'slow_too': False},
            2: {'count': 1, 'duration': 5, 'slow_too': False},
            3: {'count': 2, 'duration': 5, 'slow_too': False},
            4: {'count': 2, 'duration': 7, 'slow_too': False},
            5: {'count': 3, 'duration': 8, 'slow_too': True},
        },
    },
    "pythagoras of samos": {
        'id': 'hero_harmony_of_spheres',
        'name': 'Harmony of Spheres',
        'desc': 'Heal yourself by Nd6; deep chain cleanses debuffs.',
        'cooldown': 250,
        'effect': 'self_heal',
        'tier_effects': {
            0: {'dice': '0d0', 'cleanse': 0},
            1: {'dice': '1d6', 'cleanse': 0},
            2: {'dice': '2d6', 'cleanse': 0},
            3: {'dice': '3d6', 'cleanse': 0},
            4: {'dice': '4d6', 'cleanse': 1},
            5: {'dice': '5d6', 'cleanse': 2},
        },
    },
    "prometheus the firebearer": {
        'id': 'hero_liver_bound_fire',
        'name': 'Liver-Bound Fire',
        'desc': 'A burst of fire around you. Costs a twelfth of your health, never your life.',
        'cooldown': 350,
        'effect': 'self_aoe_fire',
        'self_cost_hp': 5,
        'tier_effects': {
            0: {'radius': 0, 'dice': '0d0', 'burn_turns': 0},
            1: {'radius': 1, 'dice': '2d6', 'burn_turns': 0},
            2: {'radius': 1, 'dice': '3d6', 'burn_turns': 2},
            3: {'radius': 2, 'dice': '4d6', 'burn_turns': 2},
            4: {'radius': 2, 'dice': '5d6', 'burn_turns': 3},
            5: {'radius': 3, 'dice': '6d6', 'burn_turns': 4},
        },
    },
    # Plato, Nietzsche, Diogenes -> passives (see HERO_PASSIVES)

    # ----- Warriors -----
    # Achilles -> passive
    "leonidas of sparta": {
        'id': 'hero_spartan_stand',
        'name': 'Spartan Stand',
        'desc': 'Self AC buff + counter-strike chance for several turns.',
        'cooldown': 350,
        'effect': 'self_buff_stand',
        'tier_effects': {
            0: {'ac': 0, 'counter_pct': 0, 'duration': 0},
            1: {'ac': 2, 'counter_pct': 0, 'duration': 3},
            2: {'ac': 3, 'counter_pct': 0, 'duration': 5},
            3: {'ac': 3, 'counter_pct': 30, 'duration': 8},
            4: {'ac': 4, 'counter_pct': 50, 'duration': 10},
            5: {'ac': 5, 'counter_pct': 75, 'duration': 12},
        },
    },
    "alexander the great": {
        'id': 'hero_conquer_the_field',
        'name': 'Conquer the Field',
        'desc': 'Fear visible non-boss enemies; deep chain also immobilizes.',
        'cooldown': 400,
        'effect': 'fear_visible',
        'boss_immune': True,
        'tier_effects': {
            0: {'count': 0, 'duration': 0, 'immobilize_turns': 0},
            1: {'count': 1, 'duration': 2, 'immobilize_turns': 0},
            2: {'count': 2, 'duration': 3, 'immobilize_turns': 0},
            3: {'count': 3, 'duration': 4, 'immobilize_turns': 0},
            4: {'count': 99, 'duration': 5, 'immobilize_turns': 0},
            5: {'count': 99, 'duration': 7, 'immobilize_turns': 2},
        },
    },
    "theseus of athens": {
        'id': 'hero_labyrinth_sense',
        'name': 'Labyrinth Sense',
        'desc': 'Reveal traps, then walls, then everything (chain-scaled).',
        'cooldown': 500,
        'effect': 'reveal_floor',
        'tier_effects': {
            0: {'traps_near': False, 'full_map': False, 'all_traps': False,
                'stairs': False, 'items': False},
            1: {'traps_near': True,  'full_map': False, 'all_traps': False,
                'stairs': False, 'items': False},
            2: {'traps_near': True,  'full_map': True,  'all_traps': False,
                'stairs': False, 'items': False},
            3: {'traps_near': True,  'full_map': True,  'all_traps': True,
                'stairs': False, 'items': False},
            4: {'traps_near': True,  'full_map': True,  'all_traps': True,
                'stairs': True,  'items': False},
            5: {'traps_near': True,  'full_map': True,  'all_traps': True,
                'stairs': True,  'items': True},
        },
    },

    # ----- Rogues -----
    "hermes trismegistus": {
        'id': 'hero_hermetic_step',
        'name': 'Hermetic Step',
        'desc': 'Short-range teleport; deep chain extends range + grants haste.',
        'cooldown': 200,
        'effect': 'teleport_self',
        'tier_effects': {
            0: {'range': 0, 'haste': 0},
            1: {'range': 3, 'haste': 0},
            2: {'range': 5, 'haste': 0},
            3: {'range': 7, 'haste': 0},
            4: {'range': 99, 'haste': 0},
            5: {'range': 99, 'haste': 3},
        },
    },
    "odysseus of ithaca": {
        'id': 'hero_cunning_stratagem',
        'name': 'Cunning Stratagem',
        'desc': 'Charm visible non-boss monsters: for a while they will not attack you.',
        'cooldown': 400,
        'effect': 'charm_visible',
        'boss_immune': True,
        'tier_effects': {
            0: {'count': 0, 'duration': 0},
            1: {'count': 1, 'duration': 5},
            2: {'count': 1, 'duration': 10},
            3: {'count': 1, 'duration': 15},
            4: {'count': 2, 'duration': 10},
            5: {'count': 2, 'duration': 20},
        },
    },

    # ----- Mages -----
    "merlin ambrosius": {
        'id': 'hero_stardrop',
        'name': 'Stardrop',
        'desc': ('A falling star strikes the nearest foe in sight for a share of its health '
                 '(a boss or a huge foe takes a tenth as much).'),
        'cooldown': 300,
        'effect': 'damage_single',
        'tier_effects': {
            0: {'dice': '0d0', 'range': 6},
            1: {'dice': '2d6', 'range': 6},
            2: {'dice': '4d6', 'range': 6},
            3: {'dice': '6d6', 'range': 6},
            4: {'dice': '8d6', 'range': 6},
            5: {'dice': '10d6', 'range': 6},
        },
    },

    # ----- Special / IP -----
    "ash williams": [
        {
            'id': 'hero_give_me_some_sugar',
            'name': 'Give Me Some Sugar',
            'desc': "Drain HP from an adjacent monster (must be... persuadable).",
            'cooldown': 300,
            'effect': 'drain_attractive',
            'tier_effects': {
                0: {'hp_drain': 0, 'charm_duration': 0},
                1: {'hp_drain': 5, 'charm_duration': 0},
                2: {'hp_drain': 10, 'charm_duration': 0},
                3: {'hp_drain': 15, 'charm_duration': 0},
                4: {'hp_drain': 25, 'charm_duration': 0},
                5: {'hp_drain': 40, 'charm_duration': 3},
            },
        },
        {
            'id': 'hero_she_bitch_lets_go',
            'name': "Yo, She-Bitch! Let's Go!",
            'desc': "Berserk fury for several turns; chain extends and deepens.",
            'cooldown': 350,
            'effect': 'self_buff_berserk',
            'tier_effects': {
                0: {'duration': 0, 'fear_immune': False, 'crit': False, 'str': 0},
                1: {'duration': 3, 'fear_immune': False, 'crit': False, 'str': 0},
                2: {'duration': 5, 'fear_immune': False, 'crit': False, 'str': 0},
                3: {'duration': 8, 'fear_immune': True, 'crit': False, 'str': 0},
                4: {'duration': 10, 'fear_immune': True, 'crit': True, 'str': 0},
                5: {'duration': 12, 'fear_immune': True, 'crit': True, 'str': 2},
            },
        },
        {
            'id': 'hero_this_is_my_boomstick',
            'name': "This... Is My BOOMSTICK!",
            'desc': "Materialise shotgun shells in your pack.",
            'cooldown': 400,
            'effect': 'gain_ammo',
            'ammo_id': 'shotgun_shell',
            'tier_effects': {
                0: {'count': 0, 'aoe_next': False},
                1: {'count': 5, 'aoe_next': False},
                2: {'count': 10, 'aoe_next': False},
                3: {'count': 15, 'aoe_next': False},
                4: {'count': 20, 'aoe_next': False},
                5: {'count': 30, 'aoe_next': True},
            },
        },
    ],
    "geralt of rivia": None,   # passive only — handled in HERO_PASSIVES
    "ciri riannon": None,
    "ash ketchum": {
        'id': 'hero_i_choose_you',
        'name': 'I Choose You!',
        'desc': 'Heal your most wounded pet (chain-scaled).',
        'cooldown': 250,
        'effect': 'heal_pet',
        'tier_effects': {
            0: {'hp': 0, 'cleanse': False},
            1: {'hp': 10, 'cleanse': False},
            2: {'hp': 20, 'cleanse': False},
            3: {'hp': 35, 'cleanse': False},
            4: {'hp': 50, 'cleanse': False},
            5: {'hp': 99999, 'cleanse': True},
        },
    },
    # Dad: immortal flag, no special. Titivillus: qa_tools, no quiz special.

    # ----- New builds (Phase 3C) -----
    "ada augusta byron lovelace": {
        'id': 'hero_difference_engine',
        'name': 'Difference Engine',
        'desc': "Predict and disrupt: paralyse + slow a calculable foe.",
        'cooldown': 300,
        'effect': 'paralyze_target',
        'boss_immune': True,
        'tier_effects': {
            0: {'paralyze': 0, 'slow_too': 0},
            1: {'paralyze': 2, 'slow_too': 0},
            2: {'paralyze': 3, 'slow_too': 0},
            3: {'paralyze': 4, 'slow_too': 3},
            4: {'paralyze': 5, 'slow_too': 5},
            5: {'paralyze': 6, 'slow_too': 8},
        },
    },
    "leonardo di ser piero da vinci": {
        'id': 'hero_codex_sketch',
        'name': 'Codex Sketch',
        'desc': 'Sketch a mechanical helper to fight at your side (temporary).',
        'cooldown': 400,
        'effect': 'summon_sketch_helper',
        'tier_effects': {
            0: {'duration': 0,  'level': 0,  'damage': '0d0'},
            1: {'duration': 15, 'level': 15, 'damage': '1d8+2'},
            2: {'duration': 20, 'level': 30, 'damage': '1d10+3'},
            3: {'duration': 25, 'level': 45, 'damage': '2d8+4'},
            4: {'duration': 30, 'level': 60, 'damage': '2d10+5'},
            5: {'duration': 40, 'level': 80, 'damage': '3d8+6'},
        },
    },
    "boudicca queen of the iceni": None,   # passive
    "saint joan of arc maid of orleans": {
        'id': 'hero_standard_of_the_maid',
        'name': 'Standard of the Maid',
        'desc': "Rally: heal yourself, and every strike deals +50% damage for a few turns.",
        'cooldown': 350,
        'effect': 'heal_and_crit_buff',
        'tier_effects': {
            0: {'heal': 0, 'crit_turns': 0},
            1: {'heal': 8, 'crit_turns': 1},
            2: {'heal': 15, 'crit_turns': 2},
            3: {'heal': 25, 'crit_turns': 3},
            4: {'heal': 35, 'crit_turns': 4},
            5: {'heal': 50, 'crit_turns': 5},
        },
    },
    "sir arthur conan doyle's sherlock holmes": {
        'id': 'hero_deduction',
        'name': 'Deduction',
        'desc': 'Reveal traps in a radius; a long chain also identifies what lies on the floor.',
        'cooldown': 400,
        'effect': 'reveal_radius',
        'tier_effects': {
            0: {'radius': 0, 'id_items': False},
            1: {'radius': 3, 'id_items': False},
            2: {'radius': 5, 'id_items': False},
            3: {'radius': 7, 'id_items': True},
            4: {'radius': 10, 'id_items': True},
            5: {'radius': 99, 'id_items': True},
        },
    },
    "miyamoto musashi the sword saint": None,   # passive dual-wield bonus
    "saint hildegard von bingen": {
        'id': 'hero_viriditas',
        'name': 'Viriditas',
        'desc': "Greenness: heal yourself and wash away what ails you.",
        'cooldown': 350,
        'effect': 'aoe_heal_self',
        'tier_effects': {
            0: {'self_heal': 0, 'cleanse': 0},
            1: {'self_heal': 5, 'cleanse': 0},
            2: {'self_heal': 12, 'cleanse': 1},
            3: {'self_heal': 20, 'cleanse': 2},
            4: {'self_heal': 30, 'cleanse': 3},
            5: {'self_heal': 50, 'cleanse': 999},
        },
    },
    "nikola tesla": None,   # passive shock counter
}


# ---------------------------------------------------------------------------
# Passive abilities — set on player.hero_passives, checked at hook sites
# ---------------------------------------------------------------------------

HERO_PASSIVES: dict[str, list[str]] = {
    "plato of athens":             ['plato_no_shard'],
    "friedrich nietzsche":         ['will_to_power'],
    "diogenes of sinope":          ['cynic_detachment'],
    "achilles son of peleus":      ['demigod_hide_25'],
    "geralt of rivia":             ['witcher_mutations', 'witcher_resists'],
    "ciri riannon":                ['elder_blood_escape'],
    "boudicca queen of the iceni": ['vengeance_wakes'],
    "miyamoto musashi the sword saint": ['niten_ichi_ryu'],
    "nikola tesla": ['resonant_frequency'],
}


# ---------------------------------------------------------------------------
# Journal entries — written to the Journal on game start (per build)
# ---------------------------------------------------------------------------

HERO_JOURNAL: dict[str, str] = {
    "aristotle of stagira":
        "Aristotle, pupil of Plato. Have my amethyst ring and the Lantern of Diogenes.",
    "socrates of athens":
        "Socrates of Athens, poisoned for impiety. Question each guard until he is confused.",
    "plato of athens":
        "Plato of Athens. Need no Shard to know an item. I see its idea.",
    "friedrich nietzsche":
        "Friedrich Nietzsche. When my blood runs low, my will runs higher.",
    "pythagoras of samos":
        "Pythagoras of Samos. All is number. Have the Quill of Aesop.",
    "prometheus the firebearer":
        "Prometheus, thief of fire. Carry the torch. Each miracle costs my liver.",
    "diogenes of sinope":
        "Diogenes the Cynic. Need nothing. A cursed ring is still a ring.",
    "achilles son of peleus":
        "Achilles, son of Peleus. My hide turns steel, save perhaps at the heel. Lead with spear.",
    "leonidas of sparta":
        "Leonidas of Sparta, alone. Keep to narrow halls, shield up, spear forward.",
    "alexander the great":
        "Alexander, conqueror to the Indus. This dungeon is one more Persia to take.",
    "theseus of athens":
        "Theseus of Athens. Have my Lyre, and know how a maze is walked.",
    "hermes trismegistus":
        "Hermes Trismegistus. My sandals know the stone's forgotten shortcuts.",
    "odysseus of ithaca":
        "Odysseus of Ithaca. Have my bow. Trust guile above the strongest sword.",
    "merlin ambrosius":
        "Merlin, Arthur's teacher. The stars heed me. My staff holds a chip of the stones I moved.",
    "geralt of rivia":
        "Geralt of Rivia, witcher of the Wolf School. Toss a coin to me.",
    "ciri riannon":
        "Cirilla of Cintra, of the Elder Blood. When cornered, step sideways out.",
    "ash williams":
        "Ash, S-Mart housewares. Read the Necronomicon right. Hail to the king, baby.",
    "ash ketchum":
        "Ash Ketchum of Pallet Town, to be the very best. Trainer's Cap helps pets mend.",
    "corwin":
        "Corwin the Ranger. The shortbow was a gift from Dad on my eleventh "
        "birthday. Charmander has been with me since the beginning. "  
	"Together, they make me brave.",
    "cain":
        "Cain the Hunter. My twin's bow is oak; mine is yew, and I say it sings. "
        "I carry the same Stuffie because some traditions are worth keeping.",
    "fianna":
        "Fianna the Wizard, age thirteen. I have a wand, a spellbook, a sketchbook "
        "and a questionable plan. Magic missiles are the basis of a girl's education.",
    "fluffs":
        "Fluffs the Magnificent. Like Fianna, only a little sharper. "
        "The dungeon should bow. (It will not.)",
    "robyn":
        "Robyn. Quiet feet, quick mind, quicker tongue. Sleep arrows for the rude, "
        "Rand's Heart against the worst day, and caviar and tater tots for the table. "
        "We come back. We always come back.",
    "dad":
        "Dad has arrived. Everything will be fine.",
    "titivillus":
        "[QA] Titivillus the Scribe. Shift+I toggles immortality, Shift+W warps to any floor.",
    # New builds
    "ada augusta byron lovelace":
        "Ada Lovelace. Every monster runs a program. I can read it and pause it.",
    "leonardo di ser piero da vinci":
        "Leonardo da Vinci. My codex holds helpers still to be built.",
    "boudicca queen of the iceni":
        "Boudicca of the Iceni, wronged by Rome. When the blade falls I rise sharper.",
    "saint joan of arc maid of orleans":
        "Joan of Domrémy. The Voices sent me. Carry the white banner in faith.",
    "sir arthur conan doyle's sherlock holmes":
        "Sherlock Holmes, of 221B Baker Street. Every trap and monster leaves traces.",
    "miyamoto musashi the sword saint":
        "Miyamoto Musashi. Carry two swords. See the duel before it begins.",
    "saint hildegard von bingen":
        "Hildegard of Bingen. Bring viriditas, God's greening power, down here.",
    "nikola tesla":
        "Nikola Tesla. Whatever touches me is touched back with current.",
}


# ---------------------------------------------------------------------------
# Effect resolvers — invoked when the player triggers an active special.
# Each takes (game, special_dict, tier_data, chain) and applies the effect.
# Bosses (is_boss_or_huge) are skipped by status effects when boss_immune=True.
# ---------------------------------------------------------------------------

# A handler returns NOTHING when the power found nothing to act on (no pet,
# no target in sight, nothing unknown in the pack, nowhere to step): the
# cooldown is then given back (game_menus._activate_hero_special). A failed
# quiz is not "nothing": that cost stands.
NOTHING = 'nothing'


def resolve_active_special(game, special: dict, chain: int) -> bool:
    """Dispatch a successful chain quiz to the right effect handler.
    Returns False when the power had nothing to act on."""
    tier_effects = special.get('tier_effects', {})
    # Clamp chain to 0..5 and pick the tier-effect entry
    chain = max(0, min(5, int(chain)))
    tier = tier_effects.get(chain, tier_effects.get(0))
    if tier is None:
        return True
    eff = special.get('effect', '')
    handler = _DISPATCH.get(eff)
    if handler is None:
        game.add_message(f"({eff} effect not yet implemented)", 'warning')
        return True
    return handler(game, special, tier, chain) is not NOTHING


def _eff_identify_n(game, special, tier, chain):
    """Aristotle's Catalogue. tier is an int = how many items to identify."""
    n = int(tier) if isinstance(tier, int) else int(tier.get('count', 0))
    if n <= 0:
        game.add_message("Your mind is empty; nothing comes into focus.", 'info')
        return
    unknown = [i for i in game.player.inventory if game._needs_identify(i)]
    if not unknown:
        game.add_message("Everything in your pack is already known.", 'info')
        return NOTHING
    random.shuffle(unknown)
    from items import grant_identified
    done = 0
    for it in unknown:
        if done >= n:
            break
        if not game._needs_identify(it):
            continue           # a kind catalogued a moment ago knows this copy too
        grant_identified(game, it)
        game.add_message(f"Catalogued: {it.name}.", 'success')
        done += 1


def _eff_confuse_visible(game, special, tier, chain):
    cnt = int(tier['count'])
    dur = int(tier['duration'])
    if cnt == 0:
        game.add_message("Your question rings hollow.", 'warning')
        return
    targets = [m for m in _in_reach(game) if _aims(game, m)
               and 'humanoid' in getattr(m, 'tags', [])
               and not is_boss_or_huge(m) and _can_hold(m, 'confused')]
    if not targets:
        game.add_message("No one in sight to question.", 'info')
        return NOTHING
    random.shuffle(targets)
    for m in targets[:cnt]:
        _hold(m, 'confused', dur)
        if tier.get('slow_too'):
            _hold(m, 'slowed', dur)
        game.add_message(f"{the_name(m)} questions everything {pronouns(m)[0]} knows.", 'success')


def _eff_self_heal(game, special, tier, chain):
    from dice import roll
    dice = tier.get('dice', '0d0')
    cleanse_n = int(tier.get('cleanse', 0))
    if dice == '0d0':
        game.add_message("The music falters; nothing happens.", 'warning')
        return
    from floor_curve import mend
    heal = mend(roll(dice), game.player.max_hp, HERO_HEAL_SHARE * max(1, int(chain)))
    before = game.player.hp
    game.player.restore_hp(heal) if hasattr(game.player, 'restore_hp') else None
    if not hasattr(game.player, 'restore_hp'):
        game.player.hp = min(game.player.max_hp, game.player.hp + heal)
    import grave_rot
    game.add_message(grave_rot.told(game.player, game.player.hp - before,
                                    "Harmony — you recover {n} HP."), 'success')
    if cleanse_n > 0:
        # What a cure lifts, the most urgent first (status_effects.ailments_on):
        # never a status the gear he wears holds (-1), the crossbow's crank or
        # the pit. It drew at random from every debuff.
        for d in _ailments(game.player)[:cleanse_n]:
            game.player.status_effects.pop(d, None)
            game.add_message(f"  ...{_ailment_name(d)} clears from you.", 'success')


def _eff_self_aoe_fire(game, special, tier, chain):
    from dice import roll
    cost = int(special.get('self_cost_hp', 0))
    if cost > 0:
        from floor_curve import hazard
        cost = hazard(cost, game.player.max_hp)       # a share of the health bar
        cost = max(0, min(cost, game.player.hp - 1))  # the fire never kills its bearer
        game.player.hp -= cost
        game.add_message(f"Your liver burns: -{cost} HP.", 'warning')
    radius = int(tier.get('radius', 0))
    if radius == 0:
        game.add_message("The flame gutters.", 'warning')
        return
    dice = tier.get('dice', '0d0')
    burn = int(tier.get('burn_turns', 0))
    px, py = game.player.x, game.player.y
    hits = 0
    for m in list(_in_reach(game)):
        if not m.alive or not _is_foe(m):
            continue          # (encounter NPCs, the unicorn and allies are not caught)
        # The flame spreads round him, never through a wall (it did).
        if max(abs(m.x - px), abs(m.y - py)) <= radius and _clear_line(game, m):
            # A share of the creature's own health (floor_curve.power_share).
            dmg = _wound(_power_share(roll(dice)), m.max_hp, _named_or_huge(m))
            # Stolen flame is fire (round 3): typed, so a creature weak to
            # it takes more and one that resists it less; and it sets alight
            # only what fire can burn (Monster.hold, resists_control).
            m.take_damage(dmg, 'fire')
            hits += 1
            if m.alive and burn and not is_boss_or_huge(m):
                m.hold('burning', burn)
            if not m.alive:
                game._on_monster_killed(m)
    game.add_message(
        f"Stolen flame erupts! {hits} {'foe' if hits == 1 else 'foes'} caught.",
        'success' if hits else 'info')


def _eff_self_buff_stand(game, special, tier, chain):
    """Leonidas. Apply a stand_ac (custom) effect for `duration` turns.
    Also stores counter_pct on the player's status_effects via a sentinel.
    Re-casting takes the MAX of each value so a weaker cast doesn't reduce
    a stronger active buff."""
    dur = int(tier.get('duration', 0))
    if dur == 0:
        game.add_message("You waver and step back.", 'warning')
        return
    ac_bonus = int(tier.get('ac', 0))
    counter_pct = int(tier.get('counter_pct', 0))
    game.player.status_effects['stand_ac'] = max(
        game.player.status_effects.get('stand_ac', 0), dur)
    # Refresh-only-if-better: never weaken an active buff with a worse cast.
    game.player._stand_ac_bonus = max(
        int(getattr(game.player, '_stand_ac_bonus', 0)), ac_bonus)
    game.player._stand_counter_pct = max(
        int(getattr(game.player, '_stand_counter_pct', 0)), counter_pct)
    game.add_message(
        f"Spartan Stand! AC -{game.player._stand_ac_bonus} and "
        f"{game.player._stand_counter_pct}% counter, {quantity(dur, 'turn')}.",
        'success')


def _eff_fear_visible(game, special, tier, chain):
    cnt = int(tier['count'])
    dur = int(tier['duration'])
    immob = int(tier.get('immobilize_turns', 0))
    if cnt == 0:
        game.add_message("No one cowers.", 'warning')
        return
    targets = [m for m in _in_reach(game) if _aims(game, m)
               and not is_boss_or_huge(m) and _can_hold(m, 'feared')]
    if not targets:
        game.add_message("No one in sight to cower.", 'info')
        return NOTHING
    random.shuffle(targets)
    for m in targets[:cnt]:
        _hold(m, 'feared', dur)
        if immob:
            _hold(m, 'immobilized', immob)
        game.add_message(f"{the_name(m)} breaks before you.", 'success')


def _eff_reveal_floor(game, special, tier, chain):
    revealed = 0
    if tier.get('full_map'):
        # (This called dungeon.is_door and game.explored, neither of which
        # exists, so chains 2-5 raised, were swallowed, and burned the
        # cooldown for nothing.)
        from dungeon import DOOR
        tiles = game.dungeon.tiles
        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                if game.dungeon.is_walkable(x, y) or tiles[y][x] == DOOR:
                    game.dungeon.explored.add((x, y))
                    revealed += 1
    if tier.get('traps_near'):
        for (tx, ty) in list(game.dungeon.traps):
            if max(abs(tx - game.player.x), abs(ty - game.player.y)) <= 8:
                game.dungeon.traps[(tx, ty)]['revealed'] = True
                revealed += 1
    if tier.get('all_traps'):
        for (tx, ty), trap in game.dungeon.traps.items():
            trap['revealed'] = True
    if tier.get('items'):
        # Each unknown thing on the floor is named, and so is its kind
        # (one identification knows every copy). Corpses keep their own lore.
        from items import grant_identified
        for it in list(game.ground_items):
            if game._needs_identify(it):
                grant_identified(game, it)
    if tier.get('stairs'):
        from dungeon import STAIRS_DOWN, STAIRS_UP
        tiles = game.dungeon.tiles
        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                if tiles[y][x] in (STAIRS_DOWN, STAIRS_UP):
                    game.dungeon.explored.add((x, y))
    if not any(tier.get(k) for k in ('traps_near', 'full_map', 'all_traps', 'stairs', 'items')):
        game.add_message("You turn and turn. The labyrinth keeps its secrets.", 'warning')
        return
    game.add_message("The labyrinth opens to you.", 'success')


def _eff_teleport_self(game, special, tier, chain):
    rng = int(tier.get('range', 0))
    haste = int(tier.get('haste', 0))
    if rng <= 0:
        game.add_message("Your step falters; you go nowhere.", 'warning')
        return
    candidates = []
    # pets and escorts are bodies: never land on one (PET-05)
    from escort_system import occupants
    _bodies = occupants(game, hero=False)
    for y in range(game.dungeon.height):
        for x in range(game.dungeon.width):
            if not game.dungeon.is_walkable(x, y):
                continue
            d = max(abs(x - game.player.x), abs(y - game.player.y))
            if d <= rng and (x, y) != (game.player.x, game.player.y):
                if (monster_at_tile(game.monsters, x, y) is None
                        and (x, y) not in _bodies):
                    candidates.append((x, y))
    # Only where the stairs can be walked to, as every other teleport: a
    # long step used to land Hermes on an island with no way off it.
    from dungeon import STAIRS_DOWN, STAIRS_UP
    _d = game.dungeon
    _stair = next(((sx, sy) for sy in range(_d.height) for sx in range(_d.width)
                   if _d.tiles[sy][sx] in (STAIRS_DOWN, STAIRS_UP)), None)
    if _stair is not None and hasattr(game, '_reachable_tiles'):
        _reach = game._reachable_tiles(*_stair)
        candidates = [t for t in candidates if t in _reach] or candidates
    if candidates:
        x, y = random.choice(candidates)
        game.player.x, game.player.y = x, y
        left = getattr(game, '_hero_left_tile', None)
        if left is not None:
            left()
        game._refresh_fov()
        game.add_message("Hermes' step — the dungeon blinks past.", 'success')
        if haste:
            cur = game.player.status_effects.get('hasted', 0)
            game.player.status_effects['hasted'] = max(cur, haste)
        _qs = getattr(game, 'quirk_system', None)
        if _qs:
            _qs.on_teleport()
    else:
        game.add_message("Nowhere to step.", 'warning')
        return NOTHING


def _eff_charm_visible(game, special, tier, chain):
    cnt = int(tier['count'])
    dur = int(tier['duration'])
    if cnt == 0:
        game.add_message("None are persuaded.", 'warning')
        return
    targets = [m for m in _in_reach(game) if _aims(game, m)
               and not is_boss_or_huge(m) and _can_hold(m, 'charmed')]
    if not targets:
        game.add_message("No one in sight to persuade.", 'info')
        return NOTHING
    random.shuffle(targets)
    for m in targets[:cnt]:
        _hold(m, 'charmed', dur)
        # (A charmed creature holds its blow and wanders: it does not fight
        # for him. "turns to your side" promised an ally.)
        game.add_message(f"{the_name(m)} lowers {pronouns(m)[2]} guard.", 'success')


def _eff_damage_single(game, special, tier, chain):
    from dice import roll
    dice = tier.get('dice', '0d0')
    if dice == '0d0':
        game.add_message("The star fizzles.", 'warning')
        return
    # Damage the cursor-target monster if any (player targets via cursor),
    # otherwise nearest visible enemy. For simplicity in v1, pick nearest visible.
    reach = int(tier.get('range', 0) or 0)
    targets = [m for m in _in_reach(game)
               if _aims(game, m) and _is_foe(m)
               and (not reach or max(abs(m.x - game.player.x), abs(m.y - game.player.y)) <= reach)]
    if not targets:
        game.add_message("No target in sight.", 'warning')
        return NOTHING
    targets.sort(key=lambda m: max(abs(m.x - game.player.x), abs(m.y - game.player.y)))
    target = targets[0]
    # A share of the creature's own health (floor_curve.power_share).
    dmg = _wound(_power_share(roll(dice)), target.max_hp, _named_or_huge(target))
    target.take_damage(dmg)
    game.add_message(f"A star falls on {the_name(target, lower=True)} for {dmg} damage.", 'success')
    if not target.alive:
        game._on_monster_killed(target)


def _eff_drain_attractive(game, special, tier, chain):
    """Ash Williams: Give Me Some Sugar. Only works on monsters with
    `female_attractive` tag (nymph, lamia, succubus, dryad, harpy, banshee)."""
    hp_drain = int(tier['hp_drain'])
    charm_dur = int(tier['charm_duration'])
    if hp_drain <= 0:
        game.add_message("She isn't having it.", 'warning')
        return
    px, py = game.player.x, game.player.y
    adj = [m for m in _in_reach(game) if _aims(game, m)
           and max(abs(m.x - px), abs(m.y - py)) <= 1
           and 'female_attractive' in getattr(m, 'tags', [])]
    if not adj:
        game.add_message("No suitably... persuadable... target nearby.", 'info')
        return NOTHING
    target = adj[0]
    # The drain is a share of the target's own health; the heal is the
    # written figure.
    drained = min(_wound(_power_share(hp_drain), target.max_hp, _named_or_huge(target)),
                  target.hp)
    target.take_damage(drained)
    game.player.hp = min(game.player.max_hp, game.player.hp + min(hp_drain, drained))
    game.add_message(
        f"Ash drains {drained} HP from {the_name(target, lower=True)}. \"Groovy.\"", 'success')
    if charm_dur and target.alive and not is_boss_or_huge(target)             and _can_hold(target, 'charmed'):
        _hold(target, 'charmed', charm_dur)
    if not target.alive:
        game._on_monster_killed(target)


def _eff_self_buff_berserk(game, special, tier, chain):
    dur = int(tier['duration'])
    if dur == 0:
        game.add_message("You can't muster the rage.", 'warning')
        return
    cur = game.player.status_effects.get('berserk', 0)
    game.player.status_effects['berserk'] = max(cur, dur)
    if tier.get('fear_immune'):
        cur = game.player.status_effects.get('fear_immune', 0)
        if cur != -1:            # never shorten a permanent immunity (Cu Chulainn)
            game.player.status_effects['fear_immune'] = max(cur, dur)
    if tier.get('crit'):
        cur = game.player.status_effects.get('crit_buff', 0)
        game.player.status_effects['crit_buff'] = max(cur, dur)
    str_bonus = int(tier.get('str', 0))
    if str_bonus > 0 and not getattr(game.player, '_ash_berserk_str_granted', False):
        # A permanent +STR reward for a chain-5 berserk, granted ONCE per
        # run. It used to be re-granted on every cast, so STR grew without
        # limit.
        game.player.apply_stat_bonus('STR', str_bonus)
        game.player._ash_berserk_str_granted = True
    game.add_message(f"Ash roars: \"Le's GO!\" Berserk for {quantity(dur, 'turn')}.", 'success')


def _eff_gain_ammo(game, special, tier, chain):
    cnt = int(tier['count'])
    if cnt == 0:
        game.add_message("Click.", 'warning')
        return
    from items import load_items
    ammo_id = special.get('ammo_id', 'shotgun_shell')
    proto = next((i for i in load_items('ammo') if i.id == ammo_id), None)
    if proto is None:
        game.add_message(f"({ammo_id} not in ammo registry)", 'warning')
        return
    import copy
    stack = copy.copy(proto)
    stack.count = cnt
    game.add_message(f"BOOM. {cnt} {getattr(proto, 'name', 'Shotgun Shell')}s Appear.",
                     'success')
    give = getattr(game, '_give_item', None)
    if give is not None:
        give(stack)                 # at your feet when the pack is too heavy
    else:
        game.player.add_to_inventory(stack)


def _eff_heal_pet(game, special, tier, chain):
    pets = [p for p in getattr(game, 'pets', []) if p.alive]
    if not pets:
        game.add_message("No pet to heal.", 'warning')
        return NOTHING
    # The pet that needs it most (the lowest share of its health; the first
    # in the list on a tie). This took pets[0], so with two companions a
    # full-health first pet took the heal and a dying second one got none.
    pet = min(pets, key=lambda p: p.hp / max(1, p.max_hp))
    hp = int(tier['hp'])
    if hp == 0:
        game.add_message("The cry doesn't reach.", 'warning')
        return
    before = pet.hp
    pet.hp = min(pet.max_hp, pet.hp + hp)
    gained = pet.hp - before
    game.add_message(f"{pet.name} is healed! (+{gained} HP)", 'success')
    if tier.get('cleanse'):
        from status_effects import DEBUFFS
        # Pets do not all carry a status_effects dict.
        pet_fx = getattr(pet, 'status_effects', None) or {}
        debs = [e for e in list(pet_fx) if e in DEBUFFS]
        for d in debs:
            pet_fx.pop(d, None)
        if debs:
            game.add_message(f"  ...all debuffs cleared from {pet.name}.", 'success')


def _eff_paralyze_target(game, special, tier, chain):
    """Ada Lovelace's Difference Engine: paralyse + slow nearest non-boss."""
    par = int(tier['paralyze'])
    slow = int(tier['slow_too'])
    if par == 0:
        game.add_message("The calculation diverges.", 'warning')
        return
    targets = [m for m in _in_reach(game) if _aims(game, m)
               and not is_boss_or_huge(m) and _can_hold(m, 'paralyzed')]
    if not targets:
        game.add_message("No tractable target.", 'warning')
        return NOTHING
    targets.sort(key=lambda m: max(abs(m.x - game.player.x), abs(m.y - game.player.y)))
    target = targets[0]
    _hold(target, 'paralyzed', par)
    if slow:
        _hold(target, 'slowed', slow)
    game.add_message(f"{the_name(target)} freezes in {pronouns(target)[2]} loop.", 'success')


def _eff_summon_sketch_helper(game, special, tier, chain):
    """Leonardo's Codex Sketch: summon a sketched-pet helper (uses pet_system)."""
    dur = int(tier['duration'])
    lvl = int(tier['level'])
    # Chain-scaled damage — T1 1d8+2 → T5 3d8+6 (aligned with pet/spell curves).
    dmg = tier.get('damage', '1d8+2')
    if dur == 0:
        game.add_message("Your sketch is just lines.", 'warning')
        return
    # Use a mock 'monster' shape that SketchedPet can ingest
    class _Helper:
        kind = 'sketched_helper'
        name = "Mechanical Helper"
        symbol = 'h'
        min_level = lvl
        max_hp = int(_pet_growth('health', lvl) / 0.4)     # SketchedPet keeps 40% of it
        attacks = [{'damage': dmg}]
        bite_dice = dmg                                     # bites by the table's dice
    from pet_system import SketchedPet
    # Beside the hero, never on his own tile (MNK-07).
    spot = game._escort_tile_near_hero()
    if spot is None:
        game.add_message("There is no room for the helper to stand. The sketch fades.", 'warning')
        return NOTHING
    pet = SketchedPet(_Helper(), *spot, dur)
    game.pets.append(pet)
    game.add_message(
        f"From the page leaps a Mechanical Helper! ({quantity(dur, 'turn')})", 'success')


def _eff_heal_and_crit_buff(game, special, tier, chain):
    from floor_curve import mend
    if int(chain) <= 0:
        # A failed quiz heals nothing (mend's floor used to give 6% here).
        game.add_message("The Voices are silent.", 'warning')
        return
    heal = mend(int(tier['heal']), game.player.max_hp, HERO_HEAL_SHARE * max(1, int(chain)))
    crit_turns = int(tier['crit_turns'])
    if heal == 0 and crit_turns == 0:
        game.add_message("The Voices are silent.", 'warning')
        return
    got = game.player.restore_hp(heal)        # through disease (ruling D5)
    if crit_turns:
        cur = game.player.status_effects.get('crit_buff', 0)
        game.player.status_effects['crit_buff'] = max(cur, crit_turns)
    strike = f"our next strike deals +50% damage (within {quantity(crit_turns, 'turn')})."
    if got > 0:
        said = f"The Maid's Standard! +{got} HP; y{strike}"
    else:
        import grave_rot
        said = f"The Maid's Standard! {grave_rot.told(game.player, got, '')} Y{strike}"
    game.add_message(said, 'success')


def _eff_reveal_radius(game, special, tier, chain):
    radius = int(tier['radius'])
    id_items = bool(tier.get('id_items'))
    if radius == 0:
        game.add_message("Insufficient data.", 'info')
        return
    px, py = game.player.x, game.player.y
    revealed_traps = 0
    for (tx, ty), trap in list(game.dungeon.traps.items()):
        if max(abs(tx - px), abs(ty - py)) <= radius and not trap.get('revealed'):
            trap['revealed'] = True
            revealed_traps += 1
    if id_items:
        from items import grant_identified
        for it in list(game.ground_items):
            if (max(abs(it.x - px), abs(it.y - py)) <= radius
                    and game._needs_identify(it)):
                grant_identified(game, it)
    game.add_message(
        f"Sherlock deduces. ({revealed_traps} {'trap' if revealed_traps == 1 else 'traps'} "
        f"revealed in radius {radius}).",
        'success')


def _eff_aoe_heal_self(game, special, tier, chain):
    """Hildegard Viriditas: self-heal + cleanse N debuffs."""
    from floor_curve import mend
    if int(chain) <= 0:
        game.add_message("The green light does not bloom.", 'warning')
        return
    heal = mend(int(tier['self_heal']), game.player.max_hp, HERO_HEAL_SHARE * max(1, int(chain)))
    cleanse_n = int(tier['cleanse'])
    if heal == 0 and cleanse_n == 0:
        game.add_message("The green light does not bloom.", 'warning')
        return
    if heal:
        import grave_rot
        got = game.player.restore_hp(heal)    # through disease (ruling D5)
        game.add_message(grave_rot.told(game.player, got, "Viriditas — green life. +{n} HP."),
                         'success')
    if cleanse_n > 0:
        for d in _ailments(game.player)[:cleanse_n]:     # (as Harmony of Spheres)
            game.player.status_effects.pop(d, None)
            game.add_message(f"  ...{_ailment_name(d)} fades.", 'success')


_DISPATCH = {
    'identify_n':       _eff_identify_n,
    'confuse_visible':  _eff_confuse_visible,
    'self_heal':        _eff_self_heal,
    'self_aoe_fire':    _eff_self_aoe_fire,
    'self_buff_stand':  _eff_self_buff_stand,
    'fear_visible':     _eff_fear_visible,
    'reveal_floor':     _eff_reveal_floor,
    'teleport_self':    _eff_teleport_self,
    'charm_visible':    _eff_charm_visible,
    'damage_single':    _eff_damage_single,
    'drain_attractive': _eff_drain_attractive,
    'self_buff_berserk':_eff_self_buff_berserk,
    'gain_ammo':        _eff_gain_ammo,
    'heal_pet':         _eff_heal_pet,
    'paralyze_target':  _eff_paralyze_target,
    'summon_sketch_helper': _eff_summon_sketch_helper,
    'heal_and_crit_buff':   _eff_heal_and_crit_buff,
    'reveal_radius':    _eff_reveal_radius,
    'aoe_heal_self':    _eff_aoe_heal_self,
}


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def get_specials_for_build(build_name: str) -> list[dict]:
    """Return a list of active-special dicts for the build (may be empty).

    Ash Williams has 3; most heroes have 1 or 0. Result is always a list
    for uniform downstream handling.
    """
    sp = HERO_SPECIALS.get(build_name)
    if sp is None:
        return []
    if isinstance(sp, list):
        return [s for s in sp if isinstance(s, dict)]
    return [sp]


def get_passives_for_build(build_name: str) -> list[str]:
    return list(HERO_PASSIVES.get(build_name, []))


def get_journal_for_build(build_name: str) -> str:
    return HERO_JOURNAL.get(build_name, '') or ''

def _load_rule(tier: str, key: str, default):
    """A number of the load tiers (data/gear_rules.json `load`), read once
    when the class is made."""
    try:
        import gear
        return gear.rules()['load'][tier][key]
    except Exception:
        return default


def _defence_rule(key: str, default):
    """A number of the defence model (data/gear_rules.json `defence`), read
    once when the class is made."""
    try:
        import gear
        return gear.rules()['defence'][key]
    except Exception:
        return default


class Player:
    BASE_HP = 20
    BASE_SP = 200
    BASE_MP = 10
    BASE_TIMER = 10      # seconds for quiz timer (legacy default)
    CARRY_BASE = 20      # limit = 20 + 8 x STR: 100 at STR 10, 164 at 18 (WEIGHT_PLAN.md)
    CARRY_PER_STR = 8

    # Per-subject quiz timer tuning: (base_seconds, wis_scale_per_point)
    # Math is the ONLY timed subject (QuizEngine.start_quiz forces
    # timed=False for every other subject). All other entries used to live
    # here when the pre-v2.11 engine timed every subject; removed 2026-10-03.
    # If timing is ever restored for any subject, re-add its row here as
    # `(base_seconds, wis_scale)` so `get_quiz_timer(subject)` has data.
    SUBJECT_TIMER = {
        'math': (0, 1.0),   # combat — flat WIS seconds (chain combat v2)
    }

    def __init__(self):
        # Primary stats
        self.STR = 10
        self.CON = 10
        self.DEX = 10
        self.INT = 10
        self.WIS = 10
        self.PER = 10

        # Resources
        self.max_hp = self.starting_max_hp()
        self.hp = self.max_hp
        self._con_hp_rule = 3          # see __setstate__: saves from the 1-HP rule
        self.max_sp = self.BASE_SP + self.STR
        self.sp = self.max_sp
        self.max_mp = self.BASE_MP + self.INT
        self.mp = self.max_mp

        # Position on the dungeon grid
        self.x = 0
        self.y = 0

        # Equipment slots
        self.weapon = None          # melee weapon
        self.ranged_weapon = None   # ranged weapon (bows, crossbows)
        self.shield = None
        self.armor_slots = [None] * 8     # head, body, arms, hands, legs, feet, cloak, shirt
        self.accessory_slots = [None] * 4  # ring slots
        self._worn_stat_ledger: dict = {}  # stats worn accessories lend now (sync_worn_stats)
        self.amulet_slot = None            # single amulet slot
        self.belt_slot   = None            # single belt slot (Megingjörð, Hippolyta's Girdle, Ariadne's Thread, etc.)
        # The weapon At Your Back (game_dressing.py): a weapon in the pack
        # that S swaps into the hand in one turn. S draws it only while it
        # is in the pack (readied_weapon); dropped, thrown or stolen it is
        # remembered, and picked up again it is at his back once more. Sold
        # or destroyed it is let go (loadouts.py, Brandon 2026-11-14).
        self._readied_weapon = None
        # The shield a two-hander sent to the pack (_apply_equip): drawing a
        # one-handed weapon again puts it back on the arm (game_dressing,
        # Brandon's play-test 2026-11-16). None when there is none to return.
        self._shield_slung = None
        # The light swap (Shift+L, game_lights._swap_light): the kind of
        # light readied, the kind last put away, the shield set aside for a
        # light, and the two-hander changed for the readied one-hander to
        # free a hand (the rule: lights.off_hand_takes, lights.two_hands).
        self._light_kind = ''
        self._light_last = ''
        self._light_aside = None
        self._light_sidearm = None
        # A light lit at no cost in time this turn (lights.kindled): the
        # turn of fuel it owes, and how far it shows him till the world looks.
        self._kindled = None
        self._kindled_glow = 0
        # Press or Guard (stance.py): 'neutral', 'press' or 'guard'. And the
        # earplugs (counters.py): True while the wax is in his ears.
        self.stance: str = 'neutral'
        self.ears_stopped: bool = False
        # Known by Hand (known_by_hand.py): the kinds of gear the hero has
        # put on this run (item ids), which go on again with no quiz, the
        # best chain reached on each chain-equip legend, and the highest tier
        # of each ring and amulet kind put on (a higher one asks its own).
        self.known_by_hand: set[str] = set()
        self.by_hand_tiers: dict[str, int] = {}
        self.by_hand_ring_tiers: dict[str, int] = {}
        # Butchered Before (butchered.py): the monster kinds the hero has
        # harvested right this run. A kind here that is also identified is
        # harvested again with no question.
        self.butchered_kinds: set[str] = set()
        # Three saved kits (loadouts.py): name and pieces by slot.
        from loadouts import default_kits
        self.loadouts: list = default_kits()

        # Inventory (list of item objects)
        self.inventory = []

        # Prayer system
        self.prayer_cooldown: int   = 0   # turns remaining until next prayer
        # Wisdom lent by the `inspired` status (a prayer, later a potion or
        # scroll). Counted by effective_wis() while the status lasts; the
        # real WIS is never touched, so nothing can be left behind.
        self.insight_wis: int       = 0
        self.prayer_boon_count: int = 0   # permanent bonuses received (diminishing returns)
        # v2.13.0: Divine Intercession is once-per-game. True once the player
        # has invoked Shift+\ (whether it succeeded or the smite fell).
        self.divine_intercession_used: bool = False

        # Recall Lore system
        self.recall_lore_cooldown: int = 0  # turns remaining until next lore recall

        # Hack Reality system
        self.hack_reality_cooldown: int = 0  # turns remaining until next hack
        self.hack_reality_count: int = 0     # permanent bonuses received (diminishing returns)
        self.hack_tiers_claimed: set[int] = set()  # XYZZY reward tiers already claimed (2-5 are once-only)

        # Special build flags
        self.immortal: bool = False         # Dad: cannot die
        self.qa_tools: bool = False         # Titivillus: Shift+I immortal toggle, Shift+W floor warp
        # Hero passives — set of strings checked at relevant hook sites in
        # combat.py / player.py / game_menus.py. Populated by the build's
        # entry in hero_specials.HERO_PASSIVES on game start.
        self.hero_passives: set[str] = set()
        # Hero active specials — list of dicts (one per active). Most heroes
        # have 0 or 1; Ash Williams has 3. Cooldowns keyed by special id.
        self.hero_specials: list[dict] = []
        self.hero_special_cooldowns: dict[str, int] = {}
        # Leonidas/Joan stand-AC and crit-buff bookkeeping
        self._stand_ac_bonus: int = 0
        self._stand_counter_pct: int = 0

        # Status effects: effect_id -> turns_remaining (or -1 for permanent)
        self.status_effects: dict[str, int] = {}
        # A dish's song playing (songs.py): {'id', 'left' seconds, 'muted'}.
        self.song_playing: dict | None = None
        # Fractional damage resistances: damage_type -> multiplier (0.0=immune,1.0=normal)
        self.resistances: dict[str, float] = {}
        # Flat damage resistances from chain-equip tier_bonuses + similar.
        # damage_type -> integer (subtracted from incoming damage at damage-calc site).
        self.damage_resistances: dict[str, int] = {}
        # Flat HP-regen bonus per tick (chain-equip / accessory passives).
        self.regen_bonus: int = 0
        # Saving-throw bonuses (the gradient defense; summed + hard-capped in
        # save_bonus_for, never immunity). PERMANENT lanes: equipment grants ->
        # _save_bonus; innate build affinity -> save_affinity. TIMED lane: cooked
        # wards / powers set a save_guard_<cat> status (duration) plus the
        # magnitude in _save_guard. All dicts: {'CON'|'WIS'|'DEX'|'all' -> int}.
        self._save_bonus: dict = {}
        self.save_affinity: dict = {}
        self._save_guard: dict = {}
        # ----- Engine waves 5/6 runtime attrs (seeded so brand-new games +
        # old saves load cleanly; every use-site also defends with getattr).
        self._et_tu_target = None
        self._riastrad_hits = 0
        self._monkey_king_counter = 0
        self._seven_league_used_this_floor = False
        self._gold_offering_used_this_floor = False
        self._eluned_auto_invis_used = False
        self._hypatia_protected_used = False
        self._fallen_cover_used = False      # the Shield of Ilion, once a floor
        self._was_on_altar = False
        self._amazon_charge_armed = False
        self._straight_line_steps = 0
        self._weave_unweave_active = False
        self._dragon_blood_active = False
        self._rotating_chain_subject = None
        # Great Helm of Galahad (purity): per-equip cleanse count. Set by
        # _apply_equip when Galahad goes on; read once by main's equip path
        # to surface a "X cursed items purified" message, then cleared.
        self._galahad_cleansed_count = 0
        # Set by monster.attack when chain_break_on_hit fires. The quiz
        # engine's chain-mode start hook reads + clears this on next attack.
        self._chain_disrupt_pending = False
        # Set by monster.attack when pull_chance fires. Coordinates are
        # (mx, my) of the monster pulling. Consumed by main._advance_turn.
        self._pending_pull_toward = None
        self._armor_proc_adj_enemies = 0
        self._armor_proc_near_door = False
        self._armor_proc_in_corridor = False
        self._armor_proc_on_water = False
        self._armor_proc_charges: dict = {}
        self._armor_proc_run_spent: set = set()
        # Item IDs the player has identified this run
        self.known_item_ids: set[str] = set()
        # Every item kind the hero has held this run (picked up, bought,
        # given): traders lean their stock toward what is still new to him
        # (data/traders.json stock_bias). Ids only; nothing shown.
        self.seen_item_ids: set[str] = set()
        # Treasure kinds a trader has valued (treasure.py): their exact
        # worth is known, as an identified type's name is.
        self.appraised_treasure: set[str] = set()
        # The Lore Codex (src/topic_cards.py): "subject|topic" keys of every
        # topic a quiz has asked from, and of every topic card opened.
        self.topics_met: set[str] = set()
        self.topics_read: set[str] = set()
        # Monster kinds the player has encountered (seen in FOV)
        self.known_monster_ids: set[str] = set()   # monsters seen (encyclopedia)
        # Monster types whose corpse has been identified. One success knows
        # the type forever — fresh kills of a studied monster spawn their
        # corpse pre-identified (game_combat._make_corpse).
        self.lore_known_monster_ids: set[str] = set()
        # Monster family knowledge (src/family_lore.py). The kinds the hero
        # studied HIMSELF (a correct corpse study or a Scroll of Omnisight):
        # the only thing tiers count. The Book of Thoth opens pages
        # (lore_known_monster_ids) but adds nothing here.
        self.studied_monster_ids: set[str] = set()
        # {family id: highest tier announced} plus 'circle:<id>' and
        # 'loremaster' markers: what has been told, so each news line and
        # popup comes once. Tiers themselves are always worked out.
        self.family_tiers_told: dict = {}
        # A secret build's unlabelled head start: {family id: tier 1 or 2}.
        # (Never named family_masteries / family_mastery_blessings: those
        # retired names are deleted by __setstate__.)
        self.family_lore_grants: dict = {}
        self.lockpick_charges: int = 0             # charges from collected lockpicks
        # Spells learned from spellbooks: spell_id -> mp_cost
        self.known_spells: dict[str, int] = {}
        # The spell menu (spell_groups.py): each spell's letter for the run,
        # a-z then A-Z in the order learned, and the spell last cast (the
        # menu opens on it). Old saves get both on first use.
        self.spell_letters: dict[str, str] = {}
        self.last_spell_cast: str | None = None

        # Quirk system
        self.quirk_progress: dict  = {}    # event counters for quirk triggers
        self.unlocked_quirks: set  = set() # set of earned quirk IDs
        self.quiz_timer_bonuses: dict = {} # subject -> extra seconds bonus

        # Active power system (earned via quirks)
        self.power_cooldowns: dict = {}    # power_id -> turns until usable again (0 = ready)
        self.power_uses: dict = {}         # power_id -> uses remaining this run

        # Cooking HP balance: diminishing returns tracking
        self.cooking_hp_gained: int = 0    # total max HP gained from cooking (a tally; no cap since 2026-11-16)
        self.deepest_floor_reached: int = 1  # drives the depth-aware caps (synced from level_mgr)
        # Cooking STAT balance: per-stat lifetime gain from cooking, drives the
        # cooking-stat softcap (mirrors cooking_hp_gained). Without this, an
        # aggressive cook would balloon stats by +200+ over a run.
        self.cooking_stat_gained: dict[str, int] = {
            'STR': 0, 'CON': 0, 'DEX': 0, 'INT': 0, 'WIS': 0, 'PER': 0,
        }
        # The dishes he is hunting for (the cook menu's H, kitchen.hunted):
        # what they still need shows gold under In Sight. No limit. An old
        # save has none (kitchen.hunted sets it).
        self.hunted_dishes: set = set()
        # ----- Harvest+Cook redesign 2026-05-31: per-floor cap -----
        # Rec 2: +1 stat / +5 HP per floor across ALL stats. Trophy recipes
        # bypass this cap (the boss reward feels distinct). Reset by
        # main._change_level when descending to a new floor.
        self._cook_stat_gain_this_floor: int = 0
        self._cook_hp_gain_this_floor: int = 0

        # Material discovery: tracks which materials have triggered their first-pickup Journal line.
        self.chronicle_seen_materials: set = set()

        # Philosopher career arc — counter of full identifies (chain >= 3 for uniques OR threshold success
        # for non-uniques OR corpse lore-id). Quick-BUC peeks do NOT count.
        self.total_identifies: int = 0
        # Career-threshold rewards already claimed (set of integers: 10, 25, 50, 100).
        self.philosopher_tier_claimed: set[int] = set()
        # Passive: at 100 IDs, auto-set buc_known=True on every new pickup.
        self.philosophers_mantle: bool = False
        # Carry bonuses currently applied to stats. Keyed by item_id,
        # value = (stat, amount) tuple of what's been added. See
        # refresh_carry_bonuses() for the apply/remove diff logic. Used
        # for items with a carry_bonus field (Charmander Stuffie,
        # Dreamspun Sketchbook) — bonus applies while the item is in
        # the player's inventory.
        self.active_carry_bonuses: dict[str, tuple] = {}
        # Item-class names the player has identified by their class. Lets
        # us name a ring kind (rings.py) at every level in the player's
        # pack. See items.type_class.
        self.known_class_ids: set[str] = set()

        # Identify v3.1 split-knowledge (2026-09-01): learn FORMS and
        # MATERIALS independently. Once you know "long_sword" and "iron",
        # every future iron long sword auto-shows its true name without
        # a per-id-slug identify event. BUC and enchant still need a
        # per-instance quiz to reveal. See items.form_id / material_id /
        # is_split_type_known + memory [[project-identify-one-question-2026-08-06]].
        self.known_forms: set[str] = set()
        self.known_materials: set[str] = set()

    @property
    def readied_weapon(self):
        """The weapon At Your Back, while it is still in the pack."""
        it = self.__dict__.get('_readied_weapon')
        if it is not None and any(i is it for i in (self.__dict__.get('inventory') or ())):
            return it
        return None

    @readied_weapon.setter
    def readied_weapon(self, item):
        """Ready a melee weapon from the pack (None: nothing at your back)."""
        from items import Weapon
        if item is None or not isinstance(item, Weapon) \
                or getattr(item, 'requires_ammo', None) is not None \
                or not any(i is item for i in (self.__dict__.get('inventory') or ())):
            self.__dict__['_readied_weapon'] = None
            return
        self.__dict__['_readied_weapon'] = item

    @property
    def equipped_accessories(self):
        """Every equipped accessory item: amulet (if any) + belt (if any)
        + all non-empty ring slots. The defensive getattr() lets older
        pickled saves that predate the belt slot still work."""
        items = []
        if self.amulet_slot is not None:
            items.append(self.amulet_slot)
        _belt = getattr(self, 'belt_slot', None)
        if _belt is not None:
            items.append(_belt)
        items.extend(r for r in self.accessory_slots if r is not None)
        return items

    # --- Resources ---

    def damage_after(self, amount: int, damage_type: str = 'physical') -> int:
        """What a blow of ``amount`` and this type would take from him now,
        after every immunity, resistance and share take_damage applies, with
        nothing done (the venom still to come on the health bar: venom.py).
        It used to copy three of take_damage's shares, so a hero in the
        Carapace of the Hydra was told a poison would take 120 that took 42."""
        return self._damage_after(amount, damage_type) or 0

    def take_damage(self, amount: int, damage_type: str = 'physical') -> int:
        """Apply damage after immunity and resistance checks. Returns actual damage."""
        actual = self._damage_after(amount, damage_type)
        if actual is None:
            return 0
        self.hp = max(0, self.hp - actual)
        return self._after_damage(actual)

    def _damage_after(self, amount: int, damage_type: str):
        """take_damage's shares, pure: the damage, or None for a blow that
        never lands at all (immune, invulnerable)."""
        from affinity import PHYSICAL as _PHYSICAL_BLOWS
        from status_effects import DAMAGE_IMMUNITY, SHIELD_IMMUNITY, DAMAGE_HALVED
        # v2.13.0 Divine Intercession: 'invulnerable' status blocks ALL damage
        # for its duration (10 turns from a successful intercession).
        if self.has_effect('invulnerable'):
            return None
        # Full immunity via status effect
        immunity_effect = DAMAGE_IMMUNITY.get(damage_type)
        if immunity_effect and self.has_effect(immunity_effect):
            return None
        # Shield effects also grant elemental immunity
        shield_effect = SHIELD_IMMUNITY.get(damage_type)
        if shield_effect and self.has_effect(shield_effect):
            return None
        # Resistance (as opposed to immunity): half damage, rounded up.
        halving_effect = DAMAGE_HALVED.get(damage_type)
        if halving_effect and self.has_effect(halving_effect) and amount > 0:
            amount = (amount + 1) // 2
        # A completed circle of monster lore that holds against this kind of
        # damage from any source (the Grave Watch's Vigil: family_edges).
        if amount > 1 and damage_type not in ('physical', 'starvation'):
            try:
                import family_edges
                _circ = family_edges.any_damage_mult(self, damage_type)
                if _circ < 1.0:
                    amount = max(1, int(round(amount * _circ)))
            except Exception:
                pass
        # A dish's song (songs.py: Caviar and Tater Tots): while it plays,
        # every blow and spell lands at a share of its weight. Hunger is not
        # a blow.
        if amount > 1 and damage_type != 'starvation':
            import songs as _songs
            _mult = _songs.damage_mult(self)
            if _mult < 1.0:
                amount = max(1, int(round(amount * _mult)))
        # Toughness: a hardy body shrugs off part of every blow.
        if amount > 1 and damage_type != 'starvation':
            amount = max(1, int(round(amount * (1.0 - self.toughness()))))
        # Aiglos (Gil-galad's spear): wielder_fire_immunity blocks fire damage
        # while equipped — "Sauron's flame did nothing" (per audit 2026-05-30,
        # the flag was declared in JSON but had no consumer). Checks both
        # melee weapon and ranged_weapon slots.
        if damage_type == 'fire':
            for _slot in (self.weapon, getattr(self, 'ranged_weapon', None)):
                if _slot and getattr(_slot, 'wielder_fire_immunity', False):
                    return None
        # Engine wave 3: generalized wielder_status_immunity. A weapon can
        # declare a list of damage types it blocks for the wielder. The
        # narrower wielder_fire_immunity flag stays for backward compat;
        # this gives the audit a clean extension point.
        for _slot in (self.weapon, getattr(self, 'ranged_weapon', None)):
            if _slot:
                _imm = getattr(_slot, 'wielder_status_immunity', None) or []
                if damage_type in _imm:
                    return None

        # Chain-equip tier_bonuses (resistance_<type>): each level takes
        # CHAIN_RESIST_STEP off a blow of that type (applied with the other
        # resistances below). It used to subtract one point per level, which
        # is 3% of a hit on the floors these items are found on.
        _chain_resist_levels = int(getattr(self, 'damage_resistances', {}).get(damage_type, 0))

        # 'shielded' status halves physical damage (matches the description
        # at status_effects.py:82 and the Mage Armor / Magic Shield / Stoneskin
        # spell promises). Previously only monsters got the halving (combat.py)
        # — the player side was missing this branch. See bug-bash A7-4.
        # Round UP so a 1-damage hit still does 1.
        # A blow is a blow whatever its form: monster attacks are typed
        # slash, pierce or blunt now (affinity.PHYSICAL), and the shield,
        # the stance and Achilles' hide answer all of them.
        _blow = damage_type in _PHYSICAL_BLOWS
        if _blow and self.has_effect('shielded'):
            amount = (amount + 1) // 2

        # Chain combat v2 (v2.14.0): melee_dmg_reduction — a defensive stance
        # buff from rapier / 1h sword / staff chain specials. -30% incoming
        # physical damage while active. Rapier C20 keeps the same status but
        # for longer (4t) — the 30% figure is intentionally modest so a run of
        # chain-15 sword hits does not stack with shielded into invulnerability.
        if _blow and self.has_effect('melee_dmg_reduction'):
            amount = max(1, int(amount * 0.70))

        # Fractional resistance: status/accessory effects x armor resistances
        resistance = self.resistances.get(damage_type, 1.0)
        resistance *= self.get_armor_resistance(damage_type)
        if _chain_resist_levels > 0:
            resistance *= (1.0 - self.CHAIN_RESIST_STEP) ** min(5, _chain_resist_levels)
        # Charmander Stuffie: 50% fire damage reduction while in inventory
        if damage_type == 'fire' and any(
                getattr(i, 'id', '') == 'charmander_stuffie' for i in self.inventory):
            resistance *= 0.5
        # Hero passive: Achilles' Demigod Hide — -25% physical damage.
        if _blow and 'demigod_hide_25' in self.hero_passives:
            resistance *= 0.75
        # Hero passive: Witcher Mutations — +1 to all elemental resistances
        # (additive 0.1 multiplier reduction for known element types).
        if damage_type in ('fire', 'cold', 'lightning', 'acid', 'poison') and \
                'witcher_resists' in self.hero_passives:
            resistance *= 0.85
        actual = max(0, int(amount * resistance))
        # Resisting is not immunity: a one-point poison or bleed tick was
        # rounded to nothing by any resistance at all.
        if actual == 0 and amount > 0 and resistance > 0:
            actual = 1
        return actual

    def _after_damage(self, actual: int) -> int:
        """What a blow that landed sets off (take_damage, after the hit)."""
        # Hero passive trigger: Ciri's Elder Blood — auto-teleport when HP drops <25%
        # once per floor (gated by the existing _elder_blood_escape_used floor flag).
        if 'elder_blood_escape' in self.hero_passives and \
                self.hp > 0 and self.hp <= self.max_hp * 0.25 and \
                not getattr(self, '_elder_blood_escape_used', False):
            self._elder_blood_escape_used = True
            # Signal via status_effects — main.py's tick will call _teleport_player.
            self.status_effects['_pending_elder_escape'] = 1
        # Chain-equip passive: free_escape_once_per_floor (Winged Sandals).
        # Auto-fires at HP <=25% if equipped + per-floor charge not yet spent.
        if self.hp > 0 and self.hp <= self.max_hp * 0.25:
            try:
                from chain_passives import consume_passive_charge
                if consume_passive_charge(self, 'free_escape_once_per_floor'):
                    self.status_effects['_pending_chain_escape'] = 1
            except ImportError:
                pass
        # Hero passive trigger: Boudicca's Vengeance Wakes — auto-berserk at <50%
        if 'vengeance_wakes' in self.hero_passives and \
                self.hp > 0 and self.hp <= self.max_hp * 0.5 and \
                self.status_effects.get('berserk', 0) <= 0:
            self.status_effects['berserk'] = max(self.status_effects.get('berserk', 0), 8)

        # The Shield of Ilion (fallen_cover_turns): once a floor, the blow
        # that leaves the hero at a quarter of his health or less finds him
        # under it, as Peucestas held the sacred shield from Troy over the
        # fallen Alexander (Arrian 6.10). Shielded for its turns.
        _sh = getattr(self, 'shield', None)
        _cover = int(getattr(_sh, 'fallen_cover_turns', 0) or 0) if _sh is not None else 0
        if (_cover > 0 and actual > 0 and 0 < self.hp <= self.max_hp * 0.25
                and not getattr(self, '_fallen_cover_used', False)
                and self.add_effect('shielded', _cover)):
            self._fallen_cover_used = True
            _g = getattr(self, '_combat_game_ref', None)
            if _g is not None and hasattr(_g, 'add_message'):
                _nm = _g._bare_name(_sh) if hasattr(_g, '_bare_name') else _sh.name
                _g.add_message(f"Badly hurt, you crouch under the {_nm}. You are Shielded.",
                               'success')

        # Excalibur: cast_me_away. At HP <= 25%, the blade ONE-SHOT drains
        # its own enchant by 1 and grants the wielder life_save. One use
        # per run — _cast_me_away_used is a run-wide flag. Per audit
        # 2026-05-30 — the JSON flag was inert. Lore: "the blade keeps
        # Arthur alive once, then dims."
        # Only while no Life Save is held (its card: "of use only once its
        # first is spent"): the blade's own first ward, or an amulet's, used
        # to be refused the second (it is permanent already) while the run's
        # one use and the enchantment point were spent all the same.
        if (self.hp > 0 and self.hp <= self.max_hp * 0.25
                and self.weapon
                and getattr(self.weapon, 'cast_me_away', False)
                and not getattr(self, '_cast_me_away_used', False)
                and not self.has_effect('life_save')
                and self.add_effect('life_save', -1)):
            self._cast_me_away_used = True
            self.weapon.enchant_bonus = max(0, self.weapon.enchant_bonus - 1)

        # Engine wave 3: combat-tracker hooks. (Fail-not's vow reads full
        # health now, combat._vow_holds: its old hurt-this-combat flag was
        # cleared at the start of every attack and never broke the vow.)
        # Skofnung's twelve berserkers wake when HP drops below 50%.
        #    Setting the pending flag here triggers a +chain rung on the
        #    NEXT successful attack. Reset by combat after consuming.
        if actual > 0 and self.hp > 0 and self.hp <= self.max_hp * 0.5 \
                and self.weapon \
                and int(getattr(self.weapon, 'chain_bonus_on_low_hp_window', 0) or 0) > 0:
            self._skofnung_low_hp_pending = True

        # Damage wakes a sleeping player
        if actual > 0 and 'sleeping' in self.status_effects:
            del self.status_effects['sleeping']

        # Every hurt reaches the traits (Eye of the Storm, Temporal Shield,
        # Rasputin, Phoenix Rising, Green Knight, Iron Will): traps, poison
        # and bleed ticks, falls, spells. Only a monster's melee blow used to,
        # and that one is still reported by the combat code, after the wards
        # have had their say, with the attacker's kind.
        if actual > 0:
            _qs = self._trait_hooks()
            if _qs is not None:
                try:
                    _qs.on_take_damage(actual, actual / max(1, self.max_hp))
                except Exception:
                    pass

        return actual

    def _trait_hooks(self):
        """The run's trait tracker, or None outside a game (or while a
        monster's melee blow is being resolved: the combat code reports that
        one itself)."""
        if getattr(self, '_trait_hooks_held', False):
            return None
        _g = getattr(self, '_combat_game_ref', None)
        return getattr(_g, 'quirk_system', None) if _g is not None else None

    def is_dead(self) -> bool:
        if self.immortal and self.hp <= 0:
            self.hp = self.max_hp   # snap back to full health instantly
        if self.hp <= 0 and getattr(getattr(self, '_combat_game_ref', None),
                                    '__dict__', {}).get('_run_over'):
            return True             # the run has ended: no save of any kind answers now
        # The game's wards (life save, the Jade Cicada, Joan's breastplate, the
        # Ankh, the Tyet and the rest) answer a killing blow from any outside
        # source. Hunger is not a blow: the starvation check sets _no_ward.
        if (self.hp <= 0 and not self.immortal and not getattr(self, '_no_ward', False)
                and not getattr(self, '_warding', False)):
            _g = getattr(self, '_combat_game_ref', None)
            if _g is not None and hasattr(_g, '_answer_a_killing_blow'):
                self._warding = True
                try:
                    _g._answer_a_killing_blow()
                except Exception:
                    pass
                finally:
                    self._warding = False
                if self.hp > 0:
                    return False
        # Harvest+Cook redesign trophies (2026-05-31):
        # Asmodeus's Pact-Blood: one-time death save. When the player would
        # die, the contract is consumed instead — full HP restore.
        if self.hp <= 0 and not self.immortal and \
                getattr(self, '_asmodeus_pact', False):
            self._asmodeus_pact = False  # contract is spent
            self.hp = self.max_hp
            self._asmodeus_pact_triggered = True  # flag for message in main
            return False
        # Green Knight's Holly-Bough: revive once per run at 50% HP.
        if self.hp <= 0 and not self.immortal and \
                getattr(self, '_green_knight_revive', False) and \
                not getattr(self, '_green_knight_revive_used', False):
            self._green_knight_revive_used = True
            self.hp = max(1, self.max_hp // 2)
            self._green_knight_triggered = True
            return False
        # v2.15.1: passive_death_save_bonus. On death, roll d20 + accessory
        # death-save bonus vs DC 20. Pass = restore to 1 HP; consumes a
        # per-floor charge (one save per floor per equipped source, and only
        # after every other death-prevention mechanism above has failed).
        # Small effect for T3-T5 accessories (Tyet of Isis bonus 1-2) — reads
        # as "the gods watch over you sometimes" not a get-out-of-jail-free.
        if self.hp <= 0 and not self.immortal \
                and not getattr(self, '_death_save_used_this_floor', False):
            try:
                from chain_passives import get_death_save_bonus
                bonus = get_death_save_bonus(self)
            except ImportError:
                bonus = 0
            if bonus > 0:
                import random as _rng
                roll = _rng.randint(1, 20) + int(bonus)
                if roll >= 20:
                    self._death_save_used_this_floor = True
                    self._death_save_triggered = True  # main.py surfaces the message
                    self.hp = 1
                    return False

        # Rand's Heart: prevent death if equipped as amulet
        if self.hp <= 0 and not self.immortal:
            amulet = self.amulet_slot
            if amulet and getattr(amulet, 'id', '') == 'rands_heart':
                self.hp = self.max_hp
                self.mp = self.max_mp
                self.sp = self.max_sp
                # Clear all debuffs
                from status_effects import DEBUFFS
                for eff in list(self.status_effects.keys()):
                    if eff in DEBUFFS:
                        del self.status_effects[eff]
                # Unequip and consume the amulet. Its Warning goes only if
                # nothing else worn still warns (a Helm of Alertness lost it).
                old_fx = amulet.effects
                self.amulet_slot = None
                self.accessory_off(amulet)
                from items import worn_statuses
                for _st in worn_statuses(old_fx):
                    self.drop_worn_status(_st, amulet)
                # Do NOT add back to inventory — it is consumed
                self._rands_heart_triggered = True  # flag for message in main.py
                return False
        return self.hp <= 0

    def spend_sp(self, amount: int) -> bool:
        if self.sp < amount:
            return False
        self.sp -= amount
        return True

    def restore_sp(self, amount: int):
        self.sp = min(self.max_sp, self.sp + amount)
        import hunger                        # a meal ends Hungry, Weak, Starving
        hunger.sync(self)

    def restore_hp(self, amount: int) -> int:
        """Restore HP up to max. Returns actual HP gained (callers use the
        delta for messages like 'you heal N HP'). Per engine wave 3 (2026-05-30):
        heal_blocked status (Gae Dearg's wound) blocks the restore entirely."""
        if self.has_effect('heal_blocked'):
            return 0
        # Grave Rot (src/grave_rot.py, AI-1): a sick hero heals half.
        import grave_rot
        amount = grave_rot.heal_amount(self, amount)
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    HP_PER_LEVEL = 0   # No auto max HP on stairs (HP comes from cooking)
    STAIR_REST_CAP_DESC = 0    # NO stair-rest HP healing on descent (damage accumulates)
    STAIR_REST_CAP_ASC  = 22   # max HP restored per stair on ascent

    def on_level_change(self, ascending: bool = False, first_visit: bool = True):
        """Called when player uses a staircase. Stair-rest healing only.

        No automatic max HP growth on level change -- max HP grows through
        cooking (see :meth:`try_apply_cook_hp_gain` +
        :meth:`increase_max_hp`), gated by the per-floor cook cap alone
        (Brandon, 2026-11-16: "there should be a per floor limit to hp
        gained, but not a max across several floors... that encourages
        cooking"). There is no quality-tier gate (the retired Q3+ gradient
        is gone); every successful cook but plain fare (cooking_rules.json
        rungs) adds max HP until the floor's share
        is cooked.

        Stair-rest heal scales with max HP; reduced on ascent (Death
        pursuit). Capped to prevent trivialising damage at very high max HP.

        first_visit: True only on the FIRST entry to this floor in the
        run. Revisits (going back and forth between floors via stairs)
        do NOT grant any rest-heal — otherwise a player can stair-stomp
        two adjacent floors to fully recover SP/MP for free, which is
        the exploit reported 2026-05-29.
        """
        if not first_visit:
            return
        if ascending:
            rest_heal = min(self.STAIR_REST_CAP_ASC,
                            max(self.HP_PER_LEVEL, int(self.max_hp * 0.04)))
        else:
            rest_heal = min(self.STAIR_REST_CAP_DESC,
                            max(self.HP_PER_LEVEL, int(self.max_hp * 0.05)))
        self.hp = min(self.hp + rest_heal, self.max_hp)
        self.sp = min(self.max_sp, self.sp + 15)
        mp_restore = max(2, self.INT // 5)
        self.restore_mp(mp_restore)

    # Cooking is the leveling track (CURVE.md principle 9 and section 5). Max
    # HP from meals is held only by the per-floor cap (PER_FLOOR_HP_CAP):
    # Brandon, 2026-11-16, "there should be a per floor limit to hp gained,
    # but not a max across several floors... that encourages cooking". Until
    # then a lifetime cap (cooking_softcap: 4 a floor reached, never less
    # than 20) also stopped it, and the sidebar said "Meals: go deeper for
    # HP" once it was met; it is gone, and an old save's tally
    # (cooking_hp_gained) stops nothing.
    # What any properly cooked meal adds to max HP when its recipe gives no
    # bonus of its own (still under the per-floor cap).
    COOK_BASE_MAX_HP = 2

    # You are what you eat (Brandon, 2026-11-16: "Cooking is basically our
    # experience and leveling system"). A stat dish cooked right teaches its
    # stat one whole point, the floor's one stat lesson (PER_FLOOR_STAT_CAP).
    # It was two lessons a point, which he found hard to follow.
    #
    # How high a dish can raise a stat is set by the dish's TIER (the band of
    # its deepest ingredient, kitchen.dish_tier): data/cooking_rules.json
    # 'stat' cap_by_tier, half for Wisdom. A simple dish of shallow creatures
    # teaches only so far; deeper creatures teach more ("putting caps on how
    # high a given dish can raise a stat makes deep and complex cooking way
    # more important... stops early spamming"). The table keeps the old
    # depth rule's value at the bottom of each band (3 + floor / 4: 8 at
    # floor 20, 13, 18, 23, 28 at floor 100), so its ceiling is the same.
    # An altar's rededication and a rare food's own gift, which are not
    # dishes, go by the band of the deepest floor reached.

    def stat_cap_for_tier(self, stat: str | None, tier: int) -> int:
        """The most food and altars together may raise ``stat`` with a dish
        of ``tier`` (1-5): cooking_rules.json 'stat' cap_by_tier, or
        wis_cap_by_tier for Wisdom (half: the dungeon already teaches a point
        every three floors, and every point of it is a second on the clock)."""
        import kitchen
        rules = kitchen.rules().get('stat', {}) or {}
        key = 'wis_cap_by_tier' if stat == 'WIS' else 'cap_by_tier'
        table = rules.get(key) or ([4, 6, 9, 11, 14] if stat == 'WIS' else [8, 13, 18, 23, 28])
        t = max(1, min(len(table), int(tier or 1)))
        return int(table[t - 1])

    def depth_tier(self) -> int:
        """The band (1-5) of the deepest floor reached: the tier an altar's
        rededication and a rare food's own gift teach by."""
        import kitchen
        floor = max(1, min(100, int(getattr(self, 'deepest_floor_reached', 1) or 1)))
        return kitchen.band_of(floor)

    def feed_cut_stat(self, stat: str, tier: int = 1) -> int:
        """A stat dish of ``tier`` cooked right: the floor's one lesson in
        ``stat``, one whole point. Returns the points gained (1, or 0 when
        it taught nothing: this floor's lesson is used, or ``stat`` has
        learned all a dish of this tier can teach, cut_stat_block)."""
        if self.cut_stat_block(stat, tier) is not None:
            return 0
        self._cook_stat_gain_this_floor = int(
            getattr(self, '_cook_stat_gain_this_floor', 0)) + 1
        return self.apply_cooking_stat_bonus(stat, 1, tier=tier)

    def cut_stat_block(self, stat: str, tier: int | None = None) -> str | None:
        """Why a stat dish of ``tier`` (None: the depth's band) would teach
        nothing now: 'cap' (the stat has learned all food can ever teach
        it), 'tier' (all a dish of this tier can teach: a deeper one can
        teach more), 'floor' (this floor's lesson is used), or None (it
        would teach)."""
        if stat not in self.cooking_stat_gained:
            return 'cap'
        taught = self.food_taught(stat)
        if taught >= self.stat_cap_for_tier(stat, 5):
            return 'cap'
        if taught >= self.cooking_stat_softcap(stat, tier):
            return 'tier'
        if int(getattr(self, '_cook_stat_gain_this_floor', 0)) >= self.PER_FLOOR_STAT_CAP:
            return 'floor'
        return None

    def food_taught(self, stat: str) -> int:
        """How far food has raised ``stat``, with what an altar's
        rededication gave it (rededication.taught): both count against the
        one cap (cooking_stat_softcap). The altar read the kitchen's ledger
        but the kitchen did not read the altar's, so two points rededicated
        first and then cooked to the cap ended two past it (bug bash WB-C01)."""
        import rededication
        return rededication.taught(self, stat)

    def cooking_stat_softcap(self, stat: str | None = None, tier: int | None = None) -> int:
        """How far food and altars may raise ``stat``: the cap of a dish of
        ``tier``, or (``tier`` None) of the band of the deepest floor
        reached, for an altar's rededication and a rare food's own gift.
        Wisdom's is half."""
        if tier is None:
            tier = self.depth_tier()
        return self.stat_cap_for_tier(stat, tier)

    # ----- Harvest+Cook redesign 2026-05-31 -----
    # Hard per-floor caps for cooking stat + HP gains. Both reset on
    # _change_level (main.py). Trophy-flagged recipes bypass.

    PER_FLOOR_STAT_CAP = 1     # +1 stat total across all stats per floor
    PER_FLOOR_HP_CAP   = 5     # +5 max HP per floor

    def try_apply_cook_stat_gain(self, stat: str, amount: int, bypass: bool = False,
                                 tier: int | None = None) -> int:
        """Apply a cooking stat gain under the per-floor cap. Returns the
        amount that actually landed (may be 0 if cap is already used).

        Trophy recipes pass bypass=True to skip the floor cap; the cap of a
        dish of ``tier`` still applies (cooking_stat_softcap). The per-floor
        counter reserves up front based on the clamped request, so a cap
        shrinking the gain doesn't refund the slot.
        """
        if amount <= 0 or stat not in self.cooking_stat_gained:
            return 0
        if not bypass:
            cap = self.PER_FLOOR_STAT_CAP
            remaining = cap - int(getattr(self, '_cook_stat_gain_this_floor', 0))
            if remaining <= 0:
                return 0
            amount = min(amount, remaining)
            self._cook_stat_gain_this_floor = int(
                getattr(self, '_cook_stat_gain_this_floor', 0)) + amount
        applied = self.apply_cooking_stat_bonus(stat, amount, tier=tier)
        return applied

    def try_apply_cook_hp_gain(self, amount: int, bypass: bool = False) -> int:
        """Apply a cooking max-HP gain under the per-floor cap. Returns the
        amount that actually landed.

        A legendary feast's lasting max HP passes bypass=True and skips the
        floor cap. There is no cap across floors (Brandon, 2026-11-16).
        The per-floor counter increments by the clamped amount.
        """
        if amount <= 0:
            return 0
        if not bypass:
            cap = self.PER_FLOOR_HP_CAP
            remaining = cap - int(getattr(self, '_cook_hp_gain_this_floor', 0))
            if remaining <= 0:
                return 0
            amount = min(amount, remaining)
            self._cook_hp_gain_this_floor = int(
                getattr(self, '_cook_hp_gain_this_floor', 0)) + amount
        before = self.max_hp
        self.increase_max_hp(amount, from_cooking=True)
        gained = self.max_hp - before
        return gained

    def reset_floor_cook_caps(self) -> None:
        """Called by main._change_level. Resets per-floor cap counters so
        the next floor of cooking starts fresh."""
        self._cook_stat_gain_this_floor = 0
        self._cook_hp_gain_this_floor = 0
        self._feast_mp_gain_this_floor = 0    # kitchen.feast_mp_room
        self._con_drained_this_floor = 0      # monster.DRAIN_CON_PER_FLOOR

    def apply_cooking_stat_bonus(self, stat: str, amount: int, tier: int | None = None) -> int:
        """Apply a food stat bonus under the stat's cap for a dish of
        ``tier`` (None: the depth's band, for a rare food's own gift).
        Returns the actual amount applied (may be 0).

        Below the cap: the full bonus, up to the room left. At or above it:
        0 (a hard cap: stats are too impactful to allow infinite drift).
        """
        if stat not in self.cooking_stat_gained or amount <= 0:
            return 0
        softcap = self.cooking_stat_softcap(stat, tier)
        gained = self.food_taught(stat)          # an altar's points count too
        if gained >= softcap:
            return 0
        # Diminishing return: scale linearly from full at gained=0 to 0 at cap.
        headroom = softcap - gained
        scaled = min(amount, headroom)
        # Floor at 1 IF the player would have got 1+ ungained — so a +1
        # cook isn't silently nullified mid-cap.
        applied = max(1, scaled) if amount >= 1 and headroom > 0 else 0
        applied = min(applied, headroom)
        self.cooking_stat_gained[stat] += applied
        self.apply_stat_bonus(stat, applied)
        return applied

    def increase_max_hp(self, amount: int, from_cooking: bool = False):
        """Permanently increase max HP. Also heals the amount.

        If from_cooking=True the gain is tallied in ``cooking_hp_gained``.
        Until 2026-11-16 it was also held to a lifetime cooking cap (4 a
        floor reached); Brandon removed it ("a per floor limit to hp gained,
        but not a max across several floors"), so the floor's cap, in
        try_apply_cook_hp_gain, is the only one.
        """
        if from_cooking:
            amount = max(0, int(amount))
            if amount <= 0:
                return
            self.cooking_hp_gained = int(getattr(self, 'cooking_hp_gained', 0) or 0) + amount
        self.max_hp += amount
        self.hp = min(self.hp + amount, self.max_hp)

    # Stat points from luck: a wish, a fountain, a throne, a scroll of great
    # power. Each was written as "+1, no limit", and the wish is a spell that
    # can be cast every floor. Together they get one allowance for the run,
    # growing with depth (4 at the top, 13 at the bottom), so the stat a
    # character ends with is decided by what it cooked and chose, not by how
    # many fountains it drank from.
    FORTUNE_STAT_BASE = 3
    FORTUNE_STAT_FLOORS = 10

    def fortune_stat_room(self) -> int:
        floor = max(1, min(100, int(getattr(self, 'deepest_floor_reached', 1) or 1)))
        cap = self.FORTUNE_STAT_BASE + floor // self.FORTUNE_STAT_FLOORS
        return max(0, cap - int(getattr(self, 'fortune_stat_gained', 0)))

    def gain_fortune_stat(self, stat: str, amount: int = 1) -> int:
        """A permanent stat point from a chance source. Returns the points
        actually gained (0 once the run's allowance is spent)."""
        amount = min(int(amount), self.fortune_stat_room())
        if amount <= 0:
            return 0
        self.fortune_stat_gained = int(getattr(self, 'fortune_stat_gained', 0)) + amount
        self.apply_stat_bonus(stat, amount)
        return amount

    def _quiet_used(self) -> dict:
        used = getattr(self, 'meditated_by_floor', None)
        if not isinstance(used, dict):
            used = self.meditated_by_floor = {}
        return used

    def meditation_left(self, floor: int = 0) -> int:
        """Mana that meditating can still restore on `floor`. Every floor has
        its own quiet, and it is drawn once: leaving and coming back does
        not refill it (it used to, on any staircase), but a floor not yet
        meditated on still has all of its own, on the way down or up. A
        keener mind draws more of it (floor_curve.meditation_share: half of
        max MP, a point more for each point of Intelligence over 10, at most
        80%)."""
        from floor_curve import meditation_allowance
        return max(0, meditation_allowance(self.max_mp, int(getattr(self, 'INT', 10) or 10))
                   - int(self._quiet_used().get(int(floor), 0)))

    def meditate(self, amount: int = 1, floor: int = 0) -> int:
        """Restore mana by meditating, within that floor's allowance.
        Returns the mana actually regained."""
        amount = min(int(amount), self.meditation_left(floor), self.max_mp - self.mp)
        if amount <= 0:
            return 0
        used = self._quiet_used()
        used[int(floor)] = int(used.get(int(floor), 0)) + amount
        self.restore_mp(amount)
        return amount

    def restore_mp(self, amount: int):
        self.mp = min(self.max_mp, self.mp + amount)

    # --- Status effects ---

    def has_effect(self, name: str) -> bool:
        """True if the effect is active (any non-zero value)."""
        return self.status_effects.get(name, 0) != 0

    def __getstate__(self):
        """Exclude the transient Game back-reference from pickling.
        ``_combat_game_ref`` is set on the player during combat (game_combat) so
        combat code can reach the game; it holds the pygame screen, fonts, and
        quiz-engine callbacks -- all unpicklable. Left in, it silently fails every
        save made after a fight (the long-standing 'cannot pickle Surface' save
        loss). It is re-set on the next combat, so dropping it on save is safe."""
        state = self.__dict__.copy()
        state.pop('_combat_game_ref', None)
        state.pop('_lp_carry_off', None)     # a Roc's lift resolves in its own turn (slice M)
        state.pop('_warding', None)
        state.pop('_no_ward', None)
        # Transient bound-method hook set by Game (one-cosmetic-per-item): stamps
        # the run's appearance on accessories entering the pack. Unpicklable;
        # re-set on load. Dropping it on save keeps the player picklable.
        state.pop('_appearance_stamp', None)
        # Combat marks keyed by id(monster). Object ids do not survive a
        # save/load, and a stale id can collide with an unrelated monster
        # after reload (granting its +25% / +50% damage). Drop them.
        # (The death-omen and "Et tu" marks are the monster itself now, saved
        # in the same file, so they are kept: dropping them cost the bonus for
        # the rest of the floor after any load.)
        state.pop('_revealed_tag_ids', None)
        # Family knowledge: a cache of worked-out tiers and the outbox of
        # technique lines (src/family_edges.py). Both rebuild themselves.
        state.pop('_family_tier_cache', None)
        state.pop('_edge_msgs', None)
        for _mark in ('_death_omen_target', '_et_tu_target'):
            if isinstance(state.get(_mark), int):       # an id from an old build
                state.pop(_mark, None)
        return state

    def __setstate__(self, state):
        """Migrate saves across schema bumps.

        Fills in identify v3.1 (2026-09-01) split-knowledge sets on loads
        from pre-2.6.3 saves — old saves have no known_forms or
        known_materials; missing = empty, and each new identify from here
        on will populate them.

        v2.15+ audit sync: also drops attributes belonging to the retired
        mastery systems (identify v3 removed all 3 mastery stores;
        class_masteries.py and family_mastery blessings were removed;
        stuffies became a plain carry_bonus field). Old saves may still
        carry these — pop them so nothing downstream reads them.
        """
        # v2.15+ audit sync: strip retired mastery attrs BEFORE __dict__.update
        # so a stale attr can't reappear.
        for _dead in (
            'class_masteries', 'subject_mastery_xp',
            'stuffies_active', '_active_stuffies',
            'identify_masteries', 'family_mastery_blessings',
            'family_masteries', 'weapon_masteries', 'shield_masteries',
        ):
            state.pop(_dead, None)
        self.__dict__.update(state)
        # Saves from before Constitution was 3 health a point hold a max HP
        # built at 1 a point. Bring it to the one rule, once, so that taking
        # off a Constitution ring does not cost more than putting it on gave.
        # A save written by the few local builds between the two rules (they
        # have per-floor meditation, gifts or trait allowances but no marker)
        # already paid 3 a point for everything but starting Constitution,
        # which cannot be told apart now: leave those as they are.
        _interim = any(k in state for k in ('_meditated_this_floor', 'boons_taken', 'cook_stat_meals',
                                            'fortune_stat_gained', 'quirk_stat_gained'))
        if state.get('_con_hp_rule') != 3 and not _interim:
            try:
                extra = (int(self.CON) - 10) * (self.HP_PER_CON - 1)
                self.max_hp = max(1, int(self.max_hp) + extra)
                if int(self.hp) > 0:
                    self.hp = max(1, min(int(self.hp) + max(0, extra), self.max_hp))
            except Exception:
                pass
        self._con_hp_rule = 3
        # Saves from before the strongest-ring rule (2026-10-26): every worn
        # ring's stat had been added in full. Record that as what is applied,
        # then bring it to the rule (two +2 Strength rings: +4 becomes +2).
        if '_worn_stat_ledger' not in state:
            try:
                applied: dict = {}
                for acc in self.worn_accessories():
                    for stat, amount in self._stat_parts(getattr(acc, 'effects', None) or {}):
                        applied[stat] = applied.get(stat, 0) + amount
                self._worn_stat_ledger = {s: v for s, v in applied.items() if v}
                self.sync_worn_stats()
            except Exception:
                self._worn_stat_ledger = {}
        if not hasattr(self, 'known_forms'):
            self.known_forms = set()
        if not hasattr(self, 'known_materials'):
            self.known_materials = set()
        # Saves from before the grouped spell menu (2026-11-27): letters are
        # given in the order learned on the menu's first opening (the a-z the
        # old menu showed), and no spell has been cast yet.
        if not hasattr(self, 'spell_letters'):
            self.spell_letters = {}
        if not hasattr(self, 'last_spell_cast'):
            self.last_spell_cast = None
        # Saves from before coin weight and treasure (2026-10-18): nothing
        # held yet, nothing valued; the purse mirror is set by the Game.
        if not hasattr(self, 'seen_item_ids'):
            self.seen_item_ids = set(getattr(self, 'known_item_ids', ()) or ())
        if not hasattr(self, 'appraised_treasure'):
            self.appraised_treasure = set()
        # Saves from before the Lore Codex (2026-10-23): nothing met or read.
        self.__dict__.setdefault('topics_met', set())
        self.__dict__.setdefault('topics_read', set())
        # Saves from before Known by Hand, the weapon At Your Back and the
        # saved kits (2026-11-13): what is worn counts as known (the hero
        # has put it on), nothing is readied, the three kits are empty.
        self.__dict__.setdefault('_readied_weapon', None)
        self.__dict__.setdefault('_shield_slung', None)       # 2026-11-16
        self.__dict__.setdefault('_light_kind', '')           # the light swap, 2026-11-22
        self.__dict__.setdefault('_light_aside', None)
        self.__dict__.setdefault('_light_sidearm', None)
        self.__dict__.setdefault('_light_last', '')           # bug bash 3.6.0
        self.__dict__.setdefault('_kindled', None)
        self.__dict__.setdefault('_kindled_glow', 0)
        self.__dict__.setdefault('by_hand_tiers', {})
        # Saves from before the arsenal's tools (slice 5, 2026-11-13): no
        # stance taken, no wax in his ears.
        self.__dict__.setdefault('stance', 'neutral')
        self.__dict__.setdefault('ears_stopped', False)
        if 'known_by_hand' not in state:
            self.known_by_hand = set()
            self.by_hand_ring_tiers = {}
            try:
                import known_by_hand as _kbh
                _kbh.seed_from_worn(self)
            except Exception:
                pass
        elif 'by_hand_ring_tiers' not in state:
            # Saves from before ring kinds were known by tier (2026-11-16):
            # what is worn counts at its own tier, a ring kind known but not
            # worn at its first tier.
            self.by_hand_ring_tiers = {}
            try:
                import known_by_hand as _kbh
                _kbh.migrate_ring_tiers(self)
            except Exception:
                from game_log import log_error
                log_error('Player.__setstate__: ring tiers not migrated')
        # Saves from before Butchered Before (2026-11-17): no kind harvested
        # yet, so the next harvest of each kind asks its question.
        if not isinstance(self.__dict__.get('butchered_kinds'), set):
            self.butchered_kinds = set(self.__dict__.get('butchered_kinds') or ())
        # Saves from before the effects pass (2026-11-22): a curse on the hero
        # did nothing; it is a hex now. A status already running starts its
        # bout when first read (effect_rules.bout).
        _st = self.__dict__.get('status_effects')
        if isinstance(_st, dict) and _st.get('cursed'):
            _st['hexed'] = _st.pop('cursed')
        from loadouts import valid as _kits_valid, default_kits as _default_kits
        if not _kits_valid(self.__dict__.get('loadouts')):
            self.loadouts = _default_kits()
        # Saves from before monster families (2026-10-18): every kind whose
        # corpse was studied counts as studied, and every tier that gives is
        # marked told, so loading brings no flood of popups.
        try:
            import family_lore
            family_lore.migrate_old_save(self)
        except Exception:
            self.__dict__.setdefault('studied_monster_ids',
                                     set(self.__dict__.get('lore_known_monster_ids') or ()))
            self.__dict__.setdefault('family_tiers_told', {})
            self.__dict__.setdefault('family_lore_grants', {})

    def save_bonus_for(self, cat: str) -> int:
        """Total saving-throw bonus for a category ('CON'/'WIS'/'DEX'), read by
        status_effects.apply_debuff_with_save. Sums every source and HARD-CAPS
        the result so saves stay a gradient, never immunity (immunity is the
        resist items' job): +5 total, of which the TIMED lane (cooked wards /
        powers) contributes at most +3. An 'all' bonus applies to every category.
        """
        if cat not in ('CON', 'WIS', 'DEX'):
            return 0

        def _amt(d):
            if not isinstance(d, dict):
                return 0
            return int(d.get(cat, 0) or 0) + int(d.get('all', 0) or 0)

        # --- Permanent lane: equipment, innate build affinity, quirks.
        perm = (_amt(getattr(self, '_save_bonus', None))
                + _amt(getattr(self, 'save_affinity', None))
                + self._gear_save_bonus(cat)
                + self._quirk_save_bonus(cat))

        # --- Timed lane (cooked wards / powers); magnitude counts only while the
        #     companion status is still active. Capped at +3.
        se = self.status_effects
        guard = getattr(self, '_save_guard', None) or {}
        timed = 0
        if se.get(f'save_guard_{cat}', 0):
            timed += int(guard.get(cat, 0) or 0)
        if se.get('save_guard_all', 0):
            timed += int(guard.get('all', 0) or 0)
        timed = min(timed, 3)

        return min(perm + timed, 5)

    def _quirk_save_bonus(self, cat: str) -> int:
        """Save bonuses from converted quirk passives (quirk_progress flags)."""
        qp = getattr(self, 'quirk_progress', None) or {}
        return int(qp.get(f'save_bonus_{cat}', 0) or 0) + int(qp.get('save_bonus_all', 0) or 0)

    def _gear_save_bonus(self, cat: str) -> int:
        """Sum the `save_bonus` field across all equipped gear (scanned live, so
        equipping/unequipping needs no bookkeeping)."""
        total = 0
        slots = [self.weapon, getattr(self, 'ranged_weapon', None), self.shield,
                 self.amulet_slot, getattr(self, 'belt_slot', None)]
        slots.extend(self.armor_slots)
        slots.extend(self.accessory_slots)
        for it in slots:
            sb = getattr(it, 'save_bonus', None) if it is not None else None
            if isinstance(sb, dict) and sb.get('cat') in (cat, 'all'):
                total += int(sb.get('amount', 0) or 0)
        # A chain item's `resistance_fear` (Aegishjalmr, both Aegises, the
        # Helm of Aragorn): fear is not a kind of damage, so the level was
        # read by nothing. It steadies the will instead.
        if cat == 'WIS':
            total += min(2, int((getattr(self, 'damage_resistances', None) or {}).get('fear', 0) or 0))
        return total

    def add_effect(self, name: str, duration: int, cap: int | None = None) -> bool:
        """Apply effect via the status_effects module. Returns True if applied.
        ``cap``: the longest the effect may last, when a source is allowed
        past the usual 60 turns (a cooked meal: data/cooking_rules.json)."""
        from status_effects import apply_effect
        # Hermes quirk: double haste duration
        if name == 'hasted' and duration > 0:
            if getattr(self, 'quirk_progress', {}).get('hermes_active'):
                duration = duration * 2
        # (Perseus quirk formerly halved incoming debuff durations here; it is now
        # a +2 bonus to ALL saving throws, read in apply_debuff_with_save.)
        # Hero passive: Will to Power — immune to fear/charm when below 30% HP.
        if name in ('feared', 'charmed') and 'will_to_power' in self.hero_passives \
                and self.max_hp > 0 and self.hp <= self.max_hp * 0.3:
            return False
        # Hero buff: fear_immune (Ash's berserk chain >= 3) — block fear application.
        # (!= 0, not > 0: Cu Chulainn's quirk stores -1 for "permanent".)
        if name == 'feared' and self.status_effects.get('fear_immune', 0) != 0:
            return False
        # (Fey/aberration family masteries formerly halved charm/confuse durations
        # here; masteries have been removed from the game entirely.)
        was_on = self.has_effect(name)
        applied = apply_effect(self, name, duration, cap=cap)
        # A new status from any source reaches the traits (Medusa's episodes,
        # Darwin): a blinding from a potion, wand or trap used to count for
        # nothing. A monster's melee blow is reported by the combat code.
        if applied and not was_on and self.has_effect(name):
            _qs = self._trait_hooks()
            if _qs is not None:
                try:
                    _qs.on_status_applied(name, None)
                except Exception:
                    pass
        return applied

    def tick_effects(self) -> list:
        """Process one turn for all active effects. Returns list of (msg, type) pairs."""
        from status_effects import tick_all
        return tick_all(self)

    # --- Derived stats ---

    def core_ac(self) -> int:
        """The AC that body armour and the shield give (base, plus, and
        their blessing or curse): what a touch attack ignores (guards.py)."""
        import gear as _gear
        total = 0
        pieces = [s for s in (self.armor_slots or ())
                  if s is not None and getattr(s, 'slot', 'body') in _gear.CORE_SLOTS]
        if self.shield is not None and _gear.is_core(self.shield):
            pieces.append(self.shield)          # (a standard carries no AC)
        for s in pieces:
            total += int(getattr(s, 'ac_bonus', 0) or 0) + int(getattr(s, 'enchant_bonus', 0) or 0)
            b = getattr(s, 'buc', 'uncursed')
            if b == 'blessed':
                total += 1
            elif b == 'cursed' and 'cynic_detachment' not in getattr(self, 'hero_passives', set()):
                total -= 1
        return total

    def get_ac(self) -> int:
        """Armor class -- lower is better (harder for monsters to hit).
        Base 10, reduced by the body armour and the shield (ac_bonus +
        enchant_bonus, blessing or curse) and by magic: invisibility, a
        shielding, a stance, a parry, a named piece's terrain procs.

        Dexterity gives none (the defence model, Brandon 2026-11-16: "AC
        comes from armour, shield and magic ONLY"). It gave up to 6 points
        in light armour, and a nimble hero in studded leather out-armoured
        full plate deep down; Dexterity is now the dodge and the speed
        (dodge_chance, get_speed; src/defence.py)."""
        # AC comes from body armour and the shield (gear.py, bug bash 3.3.2):
        # a helm, gloves, boots, bracers, greaves, cloak or shirt gives none
        # (they guard against kinds of attack instead). Nine slots of AC put
        # a hero past every monster's reach by floor 15.
        import gear as _gear
        armor_bonus = sum(
            getattr(s, 'ac_bonus', 0) + getattr(s, 'enchant_bonus', 0)
            for s in self.armor_slots
            if s is not None and getattr(s, 'slot', 'body') in _gear.CORE_SLOTS
        )
        # (gear.ac_value: base plus plus; none for a standard in the off hand)
        shield_bonus = _gear.ac_value(self.shield) if self.shield else 0
        # BUC of the two armour pieces that carry AC: blessed +1, cursed -1
        # each (a blessed minor piece, ring or amulet works a level higher
        # instead; gear.py, rings.py). No ring or amulet gives AC.
        buc_ac = 0
        for s in ([p for p in self.armor_slots
                   if p is not None and getattr(p, 'slot', 'body') in _gear.CORE_SLOTS]
                  + [self.shield]):
            if s is None or not _gear.is_core(s):
                continue                  # (a standard in the off hand carries no AC)
            _b = getattr(s, 'buc', 'uncursed')
            if _b == 'blessed':
                buc_ac += 1
            elif _b == 'cursed':
                # Diogenes (cynic_detachment): a curse is only somebody's opinion.
                if 'cynic_detachment' not in getattr(self, 'hero_passives', set()):
                    buc_ac -= 1
        # Invisibility: harder to hit -> lowers AC by 2
        invisible_bonus = 2 if self.has_effect('invisible') else 0
        # Shielded status effect (from wand of shielding): -2 AC
        shield_effect   = 2 if self.has_effect('shielded') else 0
        # Leonidas Spartan Stand: +N AC while the stand_ac status holds.
        stand_ac = 0
        if self.status_effects.get('stand_ac', 0) > 0:
            stand_ac = int(getattr(self, '_stand_ac_bonus', 0))
        # Quarterstaff defensive_parry chain-5 effect: +2 AC for 2 turns
        parry_ac = 2 if self.status_effects.get('parry_armed', 0) > 0 else 0
        # ------ Engine wave 5: flat-armor AC procs ------
        # Hannibal cuirass (cannae_encirclement): +2 AC when surrounded by 3+.
        # Boundary guardian (Mars): +1 AC in a room near a door.
        # Wallace brigandine (guerrilla_terrain): +2 AC in 1-tile-wide corridors.
        # Scale of Dilmun (paradise_water): +water_tile_ac_bonus AC on water.
        # The terrain caches (_armor_proc_adj_enemies, _armor_proc_near_door,
        # _armor_proc_in_corridor, _armor_proc_on_water) are refreshed each turn
        # in main._advance_turn so get_ac stays O(1).
        try:
            from armor_procs import player_has_armor_proc as _pap_ac, proc_value as _pv_ac
        except ImportError:
            _pap_ac = None
            _pv_ac = None
        armor_proc_ac = 0
        if _pap_ac is not None:
            if _pap_ac(self, 'cannae_encirclement') and \
                    int(getattr(self, '_armor_proc_adj_enemies', 0)) >= 3:
                armor_proc_ac += 2
            if _pap_ac(self, 'boundary_guardian') and \
                    getattr(self, '_armor_proc_near_door', False):
                armor_proc_ac += 1
            if _pap_ac(self, 'guerrilla_terrain') and \
                    getattr(self, '_armor_proc_in_corridor', False):
                armor_proc_ac += 2
            if getattr(self, '_armor_proc_on_water', False):
                armor_proc_ac += int(_pv_ac(self, 'water_tile_ac_bonus') or 0)
        # Press or Guard, and a two-hander's parry with no shield (stance.py,
        # data/arsenal.json): Guard gives two points, Press gives two up; a
        # greatsword held in both hands turns blows aside. Beside the
        # armour's own rules (gear.py), never from the floor.
        import stance as _stance
        stance_ac = _stance.stance_ac(self)
        two_hand_parry = _stance.parry_ac(self)
        return (10 - armor_bonus - shield_bonus - buc_ac - invisible_bonus - shield_effect
                - stand_ac - parry_ac - armor_proc_ac - stance_ac - two_hand_parry)

    def get_armor_resistance(self, damage_type: str) -> float:
        """What the worn armour and shield do to a blow of this type: a
        named piece's own resistances, a common body armour's template
        forms (mail parts under a point) and material elements (iron
        carries the spark), and a cloak or shirt an armourer lined against
        this element (smithing.py, slice 6). The one place: gear.worn_factor
        (gear.piece_profile holds the lining too, so the Kit's resistance
        column shows it: bug bash WB-A08)."""
        import gear
        return gear.worn_factor(self, damage_type)

    def spell_mp_cost(self, base: int) -> int:
        """What a spell costs this hero: a Ring of Wizardry's cut, then the
        body armour's tax (x1.5 in medium metal, x2 in heavy; mithril and
        the like cast freely: gear.casting_mult)."""
        import gear
        import rings
        return gear.spell_cost(self, rings.spell_cost(self, base))

    def light_sight(self, extra_light: int = 0) -> int:
        """The sight the hero's lights give: the brightest one only
        (lights.light_bonus). Engine wave 3's equipped_light_aura on a
        wielded weapon (the Prometheus Torch) is one of them: a torch held as
        a weapon. ``extra_light``: a lamp carried beside him (an escort's).
        It widens his sight, and in a dark room it is how far his pool of
        light reaches (darkness.py)."""
        import lights
        _aura = max([int(getattr(_slot, 'equipped_light_aura', 0) or 0)
                     for _slot in (self.weapon, getattr(self, 'ranged_weapon', None))
                     if _slot is not None] or [0])
        return lights.light_bonus(self, extra=extra_light, aura=_aura)

    def get_sight_radius(self, extra_light: int = 0) -> int:
        """Sight radius in tiles. Blindfold = 0 (total darkness), blindness = 1.

        Lights do not add up (lights.py, 2026-11-19): the brightest of the
        hero's lights counts, a torch or lantern in the off hand, the
        ``light`` status (the Light spell, a wand of light, a story's
        lamp), a torch held as a weapon (``equipped_light_aura``) and
        ``extra_light``, a lamp carried beside him (an escort's). Dark
        vision, true sight, the Hand of Glory and the Wild Road are senses,
        not lights: they add on top."""
        # Blindfold equipped in head slot: total darkness (can't see anything)
        head = self.armor_slots[0] if self.armor_slots else None
        if head and getattr(head, 'id', '') == 'blindfold':
            return 0
        if self.has_effect('blinded'):
            return 1
        radius = max(3, self.PER // 2)
        if self.has_effect('dark_vision'):
            radius += 4
        if self.has_effect('truesight'):
            radius += 2
        # Hand of Glory (passive_dark_vision): a flat accessory passive that
        # mirrors the dark_vision status. Lore: the corpse-fat candle reveals
        # what hides in deep shadow. +4 radius while worn.
        if hasattr(self, 'amulet_slot') and hasattr(self, 'accessory_slots'):
            for _acc in self.equipped_accessories:
                if getattr(_acc, 'passive_dark_vision', False):
                    radius += 4
                    break
        radius += self.light_sight(extra_light)
        # The Wild Road circle of monster lore (Ranger's Instinct).
        try:
            import family_edges
            radius += family_edges.sight_bonus(self)
        except Exception:
            pass
        return radius

    def get_quiz_timer(self, subject: str = 'math') -> int:
        """Base quiz timer in seconds (before status modifiers).

        Only ``'math'`` is timed in the current engine
        (``QuizEngine.start_quiz`` forces ``timed=False`` for every other
        subject). For ``'math'`` the formula is a flat WIS seconds:
        WIS 10 -> 10s, WIS 20 -> 20s. Floor of 5s prevents an
        unwinnable combat under drain-WIS curses; ``QuizEngine.start_quiz``
        applies the same 5 s floor again AFTER the status multiplier
        (``get_quiz_timer_modifier``), so no status can ever
        take the clock below it.

        Callers for non-math subjects still request this and pass the
        value to ``start_quiz(base_seconds=...)``; the engine discards
        it. Returning a sensible math-shaped value for unknown subjects
        keeps those call sites safe.
        """
        base, wis_scale = self.SUBJECT_TIMER.get(subject, (0, 1.0))
        return max(5, round(base + self.effective_wis() * wis_scale))

    # ----- what a high stat DOES (2026-10 stat design, step one) -----
    # Constitution and Dexterity were close to dead weight: a point of CON
    # was one hit point, and DEX stopped mattering once armor did the work.
    HP_PER_CON = 3
    TOUGHNESS_PER_CON = 0.01      # of all damage, per point of CON above 10
    TOUGHNESS_CAP = 0.40
    # Dexterity's dodge, a point over 10, and its cap: data/gear_rules.json
    # `defence` (src/defence.py reads it; these are the file's numbers for
    # tools and tests). Dexterity gives no AC since 2026-11-16.
    DODGE_PER_DEX = float(_defence_rule('dodge_per_dex', 0.0125))
    DODGE_CAP = float(_defence_rule('dodge_cap', 0.40))
    # Worn armor that says so adds to either, on top of what the stat gives,
    # by at most this much in all.
    GEAR_BONUS_CAP = 0.10
    CHAIN_RESIST_STEP = 0.08      # one level of a chain item's resistance_<type>

    def _still_granted(self, status: str, but_not) -> bool:
        """Does anything else worn (or a trait) still grant this status?"""
        worn = [self.weapon, getattr(self, 'ranged_weapon', None), self.shield,
                getattr(self, 'amulet_slot', None), getattr(self, 'belt_slot', None)]
        worn.extend(self.armor_slots or [])
        worn.extend(getattr(self, 'accessory_slots', None) or [])
        try:
            from chain_equip import grants_chain_status
        except ImportError:
            def grants_chain_status(_p, it, st):
                return st in (getattr(it, '_chain_statuses', None) or ())
        for it in worn:
            if it is None or it is but_not:
                continue
            if getattr(it, 'on_equip_status', '') == status:
                return True
            if grants_chain_status(self, it, status):
                return True
            # A ring's or amulet's worn status. On a weapon `effects.status`
            # is what its blow does to a foe (Wendigo's Fang slows on 35% of
            # hits): counted, it kept a lifted Ring of Slowing's slow for good.
            _fx = getattr(it, 'effects', None) or {}
            from items import worn_statuses
            if status in worn_statuses(_fx) and 'effect_chance' not in _fx                     and it is not getattr(self, 'weapon', None)                     and it is not getattr(self, 'ranged_weapon', None):
                return True
        return status in ((getattr(self, 'quirk_progress', None) or {}).get('quirk_statuses') or ())

    def drop_worn_status(self, status: str, but_not=None) -> None:
        """A status a worn item lent comes off with it, unless something else
        still grants it: another worn item (its on-equip status, its tier
        statuses, its effects), a trait (kept, for good), or a floor effect.
        ``but_not`` is the item leaving, if it is still in its slot.

        Every way gear leaves the body asks this one question. Several paths
        popped the status outright (an attuned item's tier statuses, a weapon
        or amulet pushed out by a swap, Rand's Heart spent, an item handed
        over), and the game-level check counted only rings and amulets:
        Rand's Heart took Warning away from a wearer who had it twice."""
        if not status:
            return
        if status in ((getattr(self, 'quirk_progress', None) or {}).get('quirk_statuses') or ()):
            self.status_effects[status] = -1      # the hero's own, not the item's
            return
        if self._still_granted(status, but_not):
            return
        if status in (self.__dict__.get('floor_effects') or {}):
            return                                # a story reward still running
        self.status_effects.pop(status, None)

    def shed_worn_grants(self, old) -> None:
        """Everything a piece of armor or a shield gave while worn comes off
        with it, whichever way it leaves the body: taken off, pushed out by
        another piece, knocked off by the Duck, or destroyed.

        Each path used to do part of this. A chain item pushed out of its slot
        kept its tier bonuses and they stacked on every re-equip (Crown of
        Brahma: +4 Intelligence a swap); armor taken off by hand kept its
        status for ever (the Blindfold left its wearer blind)."""
        if old is None:
            return
        import lights
        if lights.is_light(old):
            # A torch or a lantern goes out as it leaves the hand: nothing
            # burns in the pack (lights.py).
            old.lit = False
        try:
            from chain_equip import is_chain_equip, revert_tier_bonuses
            if is_chain_equip(old) and int(getattr(old, 'achieved_tier', 0) or 0) > 0:
                revert_tier_bonuses(self, old)
        except ImportError:
            pass
        self.drop_worn_status(getattr(old, 'on_equip_status', ''), old)
        # A stat its enchantment lent (Gauntlets of Ogre Power): resynced
        # once the piece is out of its slot.
        if any(True for _ in self._stat_parts(getattr(old, 'effects', None) or {})):
            self.sync_worn_stats()
        # Mantle of Elijah: the +max MP it lent.
        drop = int(getattr(old, '_prophets_mp_grant', 0) or 0)
        if drop > 0:
            self.max_mp = max(0, self.max_mp - drop)
            self.mp = min(self.mp, self.max_mp)
            old._prophets_mp_grant = 0

    def _worn_bonus(self, attr: str) -> float:
        total = 0.0
        for piece in getattr(self, 'armor_slots', ()) or ():
            if piece is not None:
                total += float(getattr(piece, attr, 0.0) or 0.0)
        return min(self.GEAR_BONUS_CAP, max(0.0, total))

    def starting_max_hp(self) -> int:
        """Health of a fresh character: 30 at Constitution 10, and HP_PER_CON
        for every point above or below it, the same as any later point."""
        return max(1, self.BASE_HP + 10 + (int(self.CON) - 10) * self.HP_PER_CON)

    def toughness(self) -> float:
        """Share of every blow a hardy body ignores (0 at CON 10)."""
        return max(0.0, min(self.TOUGHNESS_CAP,
                            (int(self.CON) - 10) * self.TOUGHNESS_PER_CON)) \
            + self._worn_bonus('toughness_bonus')

    def dodge_chance(self) -> float:
        """Chance to slip a blow that would have landed (0 at DEX 10). Rolled
        after the monster's hit roll, so it also beats a glancing hit.
        Dexterity's share (defence.dex_dodge: a point over 10, capped) and
        worn gear's, then what the body armour and the load leave of it:
        all of it in light armour (or none), half in medium, none in heavy;
        then a little less under a Light load, half under a Heavy one, none
        when Burdened or Overloaded (gear.dodge_share; data/gear_rules.json
        `defence` and `load`)."""
        # Nobody who cannot act can sidestep.
        if any(self.has_effect(e) for e in ('paralyzed', 'sleeping', 'immobilized',
                                            'stunned', 'frozen', 'petrifying', 'knocked_down')):
            return 0.0
        import defence
        base = defence.dex_dodge(self.DEX) + self._worn_bonus('dodge_bonus')
        if base <= 0.0:
            return 0.0
        import gear
        return base * gear.dodge_share(self)

    # ----- wisdom: what the dungeon teaches, and what prayer lends -----

    # One point of wisdom for every DEPTH_WIS_EVERY floors of new depth. The
    # combat clock is wisdom in seconds and the sums get harder with depth;
    # wisdom used to stay at 10 for forty floors, so a deep fight had time
    # for two answers. This is earned by going down, not handed out: it is
    # counted on the deepest floor reached, once.
    DEPTH_WIS_EVERY = 3

    def learn_from_depth(self, was_deepest: int, now_deepest: int) -> int:
        """Grant the wisdom owed for new depth. Returns the points gained."""
        gained = (max(0, int(now_deepest)) // self.DEPTH_WIS_EVERY
                  - max(0, int(was_deepest)) // self.DEPTH_WIS_EVERY)
        if gained > 0:
            self.apply_stat_bonus('WIS', gained)
        return max(0, gained)

    def effective_wis(self) -> int:
        """Wisdom as the clock sees it: the stat, plus what is lent while
        `inspired`. (Saving throws and everything else read the real stat.)"""
        lent = int(getattr(self, 'insight_wis', 0) or 0)
        return self.WIS + (lent if lent and self.has_effect('inspired') else 0)

    def grant_insight(self, amount: int, turns: int) -> None:
        """Lend `amount` wisdom for `turns` turns. A second gift takes the
        larger amount and the longer time; they never add together."""
        if amount <= 0 or turns <= 0:
            return
        active = self.has_effect('inspired')
        self.insight_wis = max(int(amount),
                               int(getattr(self, 'insight_wis', 0) or 0) if active else 0)
        self.status_effects['inspired'] = max(
            int(turns), int(self.status_effects.get('inspired', 0)) if active else 0)

    def combat_clock(self) -> int:
        """Seconds the next maths chain will actually get: Wisdom (and any
        lent by prayer), times a blessing and the debuffs, plus earned
        extra seconds. The same sum quiz_engine.start_quiz does. The sidebar
        used to show bare Wisdom, which hid every debuff."""
        return (round(self.get_quiz_timer('math') * self.get_quiz_timer_modifier())
                + int(self.get_quiz_extra_seconds('math')))

    def plain_clock(self) -> int:
        """The clock with nothing lengthening or shortening it: the base
        timer for the character's own Wisdom, no lent wisdom, no modifier."""
        lent = int(getattr(self, 'insight_wis', 0) or 0) if self.has_effect('inspired') else 0
        return max(1, int(self.get_quiz_timer('math')) - lent)

    def get_quiz_timer_modifier(self) -> float:
        """Multiplier applied to quiz timer based on active effects.
        Floor of 0.40x prevents stacked debuffs from making quizzes
        unsolvable, and the engine never lets the result fall below 5 s
        (``quiz_engine.MIN_TIMED_SECONDS``, applied after this multiplier)."""
        mod = 1.0
        # (No debuff cuts the clock. Brandon, 2026-11-19, of confusion: its
        # words swim, then settle, and that wait is its cost. Since
        # 2026-11-22 Stunned, Blinded and Hallucinating show on the quiz the
        # same way: quiz_engine.settle_for, quiz_sight.py.)
        # (Haste no longer lengthens the clock. Brandon, 2026-11-12: "Wisdom
        # increases timer, not how fast you are." Speed is how often the
        # hero acts against the world: get_speed.)
        if self.has_effect('blessed'):
            mod *= 1.25
        return round(max(0.40, mod), 2)

    def get_speed(self, slow: bool | None = None) -> float:
        """The hero's speed rating, on the scale of a monster's `speed`
        (data/monsters.json: 10 is a creature of ordinary speed). It sets
        how often he acts against how often the world does
        (Game._advance_turn, defence.world_turns): at 20 the monsters act
        every other action, at 11 they miss one action in eleven, at 9 they
        take two turns one action in nine.

        The defence model (Brandon 2026-11-16; src/defence.py,
        data/gear_rules.json `defence`): Dexterity over 10 makes him
        quicker (all of it in light armour, half in medium, none in heavy),
        medium and heavy body armour slower unless his Strength pays the
        armour back, and a Heavy, Burdened or Overloaded load
        slower still (Marius' Mule keeps his stride under all but
        Overloaded). Speed boots add their share (enchantments.quickness)
        and haste doubles it. Slowed, or far enough turned to stone, halves
        it: every action takes two turns, by whatever key (``slow``: given
        by a caller that read it before the statuses ticked). Wisdom sets
        the quiz clock, never this."""
        import defence
        import gear
        try:
            import enchantments
            quick = enchantments.quickness(self)
        except ImportError:
            quick = 0.0
        share = defence.speed_share(self.DEX, self.STR, gear.body_class(self),
                                    self.load_tier(), ignore_load=self.keeps_stride())
        rating = defence.speed_rating(share, quick, self.has_effect('hasted'))
        if slow is None:
            import effect_rules
            slow = effect_rules.moves_slow(self)
        return rating / 2.0 if slow else rating

    def keeps_stride(self) -> bool:
        """Marius' Mule (a trait): a Light, Heavy or Burdened load does not
        slow him (Overloaded still does; the dodge is lost as for anyone)."""
        return bool((getattr(self, 'quirk_progress', None) or {}).get('marius_active'))

    def speed_parts(self) -> dict:
        """What makes up the speed (for tools and tests): Dexterity's share
        as the armour leaves it, the armour's unpaid drag, the load's (each
        a share of 10)."""
        import defence
        import gear
        tier = self.load_tier()
        load = 0.0 if (self.keeps_stride() and tier in ('light', 'heavy', 'burdened')) \
            else defence.load_speed_drag(tier)
        cls = gear.body_class(self)
        return {'dex': defence.armour_speed(self.DEX, cls),
                'armour': defence.armour_drag(cls, self.STR),
                'load': load}

    def get_int_quiz_bonus(self) -> int:
        """Extra quiz seconds for magic subjects (science/grammar/philosophy).

        DEAD under the current engine — magic subjects are all untimed
        (QuizEngine.start_quiz). The method is kept because callers in
        game_combat/game_magic still pass its return value to
        ``start_quiz(extra_seconds=...)``, where the engine discards it.
        Formula preserved for the eventual restoration of per-magic-subject
        timing: +0.5s per INT above 10.
        """
        return max(0, self.INT - 10) // 2

    def get_quiz_extra_seconds(self, subject: str) -> int:
        """Extra quiz seconds from earned quirks and equipment.

        Only ``'math'`` is actually timed in the current engine
        (QuizEngine.start_quiz). For any other subject the engine
        receives this value but discards it. Callers can still request
        it generically; the math path uses it, the rest ignore it.
        """
        base = getattr(self, 'quiz_timer_bonuses', {}).get(subject, 0)
        # Bracers of Swift Strokes (enchantments.py): the combat clock.
        if subject == 'math':
            try:
                import enchantments
                base += enchantments.quiz_seconds(self)
            except ImportError:
                pass
        # Ancile shield: bonus seconds on quiz timers.
        shld = getattr(self, 'shield', None)
        if shld and getattr(shld, 'quiz_timer_bonus', 0) > 0:
            base += shld.quiz_timer_bonus
        # Worn armor that steadies the hand (Wayland's gloves).
        for piece in getattr(self, 'armor_slots', ()) or ():
            if piece is not None:
                base += int(getattr(piece, 'quiz_timer_bonus', 0) or 0)
        # Worn accessories that keep time (the Brass Warden's Cog, the
        # crossroads gentleman's black string).
        if hasattr(self, 'amulet_slot') and hasattr(self, 'accessory_slots'):
            for acc in self.equipped_accessories:
                base += int(getattr(acc, 'quiz_timer_bonus', 0) or 0)
        return base

    def get_identify_tier_reduction(self) -> int:
        """Sum of `identify_tier_reduction` across equipped accessories/amulet.

        Consumed by `_identify_item` to lower the philosophy id_tier by N
        (with a floor of tier 1). Ring of Pythia and Torque of Lugh grant this.
        """
        if not hasattr(self, 'amulet_slot') or not hasattr(self, 'accessory_slots'):
            return 0
        total = 0
        for acc in self.equipped_accessories:
            total += int(getattr(acc, 'identify_tier_reduction', 0) or 0)
        return total

    # ----- carrying (2026-10-16 rebalance; plan: _genart/ui/WEIGHT_PLAN.md) -----
    # DESIGN (confirmed 2026-06-07, numbers re-derived 2026-10-16): carrying is
    # an INTENTIONAL mechanic. Item weights are deliberately realistic (full
    # plate 65 lb, a tower shield 30, a maul 8) and STR is the lever: a
    # high-STR warrior wears the heaviest armour plus a full kit; a low-STR
    # caster cannot. Do NOT compress armour weights to fit the limit; the
    # answer is more STR.
    #
    # Everything counts: what is WORN and what is in the pack. (Worn gear used
    # to weigh nothing, so a hero could carry an armory.) Equipping or taking
    # something off moves its weight between pack and body; the total stays.
    #
    # Weight that bites (Brandon 2026-11-16, data/gear_rules.json `load`,
    # src/defence.py): over LIGHT_SHARE of the limit the load is Light (he
    # dodges a little less and his steps carry a tile further), over
    # HEAVY_SHARE Heavy (half the dodge, slower, louder), over
    # BURDENED_SHARE Burdened (no dodge, much slower, louder still), past
    # the limit itself Overloaded (no dodge, half speed). The limit stays a
    # wall: a pickup that would go past it is refused, so only lost
    # Strength, an old save or the Boulder overloads him. The quiz clocks
    # are untouched; the load's cost is his speed (get_speed), which is how
    # often the monsters act against him. (Until 2026-11-16: Heavy 50%,
    # Burdened 75% with one step in two costing an extra turn and half
    # Dexterity's AC; Burdened 50% and Stressed 75% from 2026-11-13; before
    # that one line, Burdened at 75%.) Strength sets the limit, and
    # Constitution over 10 adds a little (defence.carry_limit).
    LIGHT_SHARE = float(_load_rule('light', 'share', 0.5))
    HEAVY_SHARE = float(_load_rule('heavy', 'share', 0.7))
    BURDENED_SHARE = float(_load_rule('burdened', 'share', 0.9))
    LOAD_TIERS = ('', 'light', 'heavy', 'burdened', 'overloaded')
    LOAD_WORDS = {'light': 'Light', 'heavy': 'Heavy', 'burdened': 'Burdened',
                  'overloaded': 'Overloaded'}

    # The purse (Brandon's D2, 2026-10-18): coins weigh what coins weigh, a
    # tenth of an ounce each (treasure.COINS_PER_LB, 160 to the pound). The
    # gold lives on the Game (Game.player_gold); the Game mirrors the count
    # here so the purse counts toward every weight the hero carries, with
    # Burdened and the limit exactly as for any item. An old save has no
    # mirror until the Game sets it on load (0 before that).
    purse_coins = 0

    def purse_weight(self) -> float:
        from treasure import coin_weight
        return coin_weight(getattr(self, 'purse_coins', 0))

    def coin_room(self) -> int:
        """How many more gold pieces the hero can carry before the limit."""
        from treasure import coins_in
        return coins_in(self.get_carry_limit() - self.get_current_weight())

    # The Bococho's saddlebags (data/bococho.json pet.saddlebags_lb): what she
    # carries while she is out with the hero, kept here by the game every
    # turn (Game._sync_saddlebags). Class defaults: an old save has neither.
    saddlebag_lb = 0
    # In her saddle (game_riding.py): two tiles a step. An old save loads
    # on foot.
    riding = False

    def get_carry_limit(self) -> int:
        """Strength's carry, a little more for Constitution over 10
        (defence.carry_limit), her saddlebags and a porter."""
        import defence
        limit = defence.carry_limit(self.STR, getattr(self, 'CON', 10),
                                    self.CARRY_BASE, self.CARRY_PER_STR)
        # Her saddlebags raise the limit, and so every load line with it
        # (Light, Heavy, Burdened and Overloaded are shares of this limit).
        limit += int(getattr(self, 'saddlebag_lb', 0) or 0)
        if self.has_effect('porter'):
            # Someone else carries part of the load (a bought porter).
            from status_effects import PORTER_CARRY_BONUS
            limit += PORTER_CARRY_BONUS
        return limit

    # ----- effects that last whole floors (story rewards) -----
    def add_floor_effect(self, name: str, floors: int) -> None:
        """Hold ``name`` for ``floors`` new depths (a porter for five floors,
        a brighter lantern for two). An effect the hero already has for good
        (an item's) is left alone and not counted."""
        fe = self.__dict__.setdefault('floor_effects', {})
        if self.status_effects.get(name, 0) == -1 and name not in fe:
            return
        fe[name] = max(int(fe.get(name, 0) or 0), int(floors))
        self.status_effects[name] = -1

    def tick_floor_effects(self) -> list:
        """One new depth reached: count every floor effect down. Returns the
        [(message, kind)] for the ones that ended."""
        fe = self.__dict__.get('floor_effects') or {}
        ended = []
        for name in list(fe):
            fe[name] = int(fe[name]) - 1
            if fe[name] <= 0:
                del fe[name]
                if self.status_effects.get(name) == -1:
                    self.status_effects.pop(name, None)
                from status_effects import _EXPIRE_MSGS
                ended.append(_EXPIRE_MSGS.get(
                    name, (f"{name.replace('_', ' ').title()} wears off.", 'info')))
        return ended

    def rustproof_item(self):
        """The worn item that keeps rust off everything he wears (its
        special_properties has "rustproof_wearer": true), or None."""
        for it in self.worn_items():
            if (getattr(it, 'special_properties', None) or {}).get('rustproof_wearer'):
                return it
        return None

    def is_rustproof(self) -> bool:
        """Nothing he wears can rust while he wears a rust-keeping piece
        (status_effects.rust_worn_gear, the rust trap and the rust
        monster's feelers)."""
        return self.rustproof_item() is not None

    def worn_items(self) -> list:
        """Every item on the body: weapons, shield, armour, rings, amulet, belt."""
        worn = [self.weapon, getattr(self, 'ranged_weapon', None), self.shield,
                getattr(self, 'amulet_slot', None), getattr(self, 'belt_slot', None)]
        worn.extend(getattr(self, 'armor_slots', None) or [])
        worn.extend(getattr(self, 'accessory_slots', None) or [])
        out, seen = [], set()
        for it in worn:
            if it is not None and id(it) not in seen:
                seen.add(id(it))
                out.append(it)
        return out

    @staticmethod
    def _item_weight(item) -> float:
        try:
            return float(getattr(item, 'weight', 0) or 0) * int(getattr(item, 'count', 1) or 1)
        except (TypeError, ValueError):
            return 0.0

    def get_worn_weight(self) -> float:
        return sum(self._item_weight(it) for it in self.worn_items())

    def get_pack_weight(self) -> float:
        worn = {id(it) for it in self.worn_items()}
        return sum(self._item_weight(it) for it in self.inventory if id(it) not in worn)

    def get_current_weight(self) -> float:
        """Everything carried: worn gear, the pack, and the purse."""
        return self.get_worn_weight() + self.get_pack_weight() + self.purse_weight()

    def light_threshold(self) -> float:
        return self.get_carry_limit() * self.LIGHT_SHARE

    def heavy_threshold(self) -> float:
        return self.get_carry_limit() * self.HEAVY_SHARE

    def burden_threshold(self) -> float:
        return self.get_carry_limit() * self.BURDENED_SHARE

    def load_tier(self) -> str:
        """'' (free), 'light' (over half the limit), 'heavy' (over 70%),
        'burdened' (over 90%) or 'overloaded' (past the limit itself):
        defence.load_tier, by the shares in data/gear_rules.json `load`."""
        import defence
        return defence.load_tier(self.get_current_weight(), self.get_carry_limit())

    def is_heavy(self) -> bool:
        """A Heavy load or worse, over 70% of the limit: the first that
        slows him. A sleeper hears a Heavy pack clink (sleepers.py), and a
        Heavy hero breaks the thin ice (the domain hazards' 'heavy pack')."""
        return self.get_current_weight() > self.heavy_threshold()

    def is_burdened(self) -> bool:
        """Burdened or worse: over 90% of the limit (no dodge, much slower)."""
        return self.get_current_weight() > self.burden_threshold()

    def load_dodge_share(self) -> float:
        """The share of the dodge the load leaves: all, three quarters when
        Light, half when Heavy, none when Burdened or Overloaded."""
        import defence
        try:
            return defence.load_dodge_share(self.load_tier())
        except Exception:
            return 1.0

    def is_overloaded(self) -> bool:
        """Past the limit itself (an old save, lost Strength, the Boulder)."""
        return self.get_current_weight() > self.get_carry_limit()

    def can_carry(self, extra: float) -> bool:
        """Would `extra` pounds more still be within the limit?"""
        return self.get_current_weight() + float(extra) <= self.get_carry_limit() + 1e-9

    def too_heavy_message(self) -> str:
        msg = f"Too heavy: that would put you over your limit of {self.get_carry_limit()}."
        coins = int(getattr(self, 'purse_coins', 0) or 0)
        if self.purse_weight() >= 1.0:
            from treasure import weight_text
            msg += f" (Your {coins:,} gold weighs {weight_text(coins)}.)"
        return msg

    def load_lines(self) -> tuple:
        """The shares of the limit where the readout's state changes (the
        limit itself is the last line: hud_context.load_number)."""
        return (self.LIGHT_SHARE, self.HEAVY_SHARE, self.BURDENED_SHARE)

    def carry_line(self) -> str:
        """'Carrying 43 / 100', the readout the sidebar and sheet show."""
        from hud_context import load_number
        lim = self.get_carry_limit()
        return f"Carrying {load_number(self.get_current_weight(), lim, self.load_lines())} / {lim}"

    def update_burden(self) -> tuple | None:
        """Note the load tier now. Returns (was, now) when it just changed,
        else None (the game turns it into a message: Game._note_burden).
        Tiers are those of load_tier; a tier this file does not know (an
        old save's 'stressed') counts as free, so the hero is told afresh.
        (A save from before the four tiers of 2026-11-16 remembers 'heavy'
        or 'burdened' at the old lines: the weight is read again here, so
        it is told what the load is now on its first turn.)"""
        now = self.load_tier()
        was = getattr(self, '_load_tier', None)
        if was is None:
            # An old save (or a fresh hero): it remembered only Burdened.
            was = 'burdened' if getattr(self, '_burdened', False) else ''
        if was not in self.LOAD_TIERS:
            was = ''
        self._load_tier = now
        self._burdened = bool(now)
        if now == was:
            return None
        return (was, now)

    @staticmethod
    def _carries_past_limit(item) -> bool:
        """Items made to be hauled whatever the load: Sisyphus' Boulder, whose
        trial is to carry it, however full the pack."""
        return bool(getattr(item, 'carry_past_limit', False)
                    or getattr(item, 'mystery_id', None) == 'sisyphus')

    # --- Inventory ---

    def knows_item_type(self, item) -> bool:
        """True if the player has already identified this item's TYPE. Once you
        know a 'Potion of Healing', you know EVERY Potion of Healing — the same
        predicate the name-resolver uses (id in known_item_ids, or the type
        class in known_class_ids for material-variant families). Knowing the
        kind fully identifies every copy: name, stats, lore, blessing or curse
        and enchantment (Brandon 2026-10-18; items.is_fully_known).

        Identify v3.1 (2026-09-01) extends this: if you know the item's FORM
        AND MATERIAL independently (from other identifies of the same form or
        material), the type counts as known here too — no per-id-slug event
        required. See items.is_split_type_known.
        """
        if item is None:
            return False
        if getattr(item, 'id', None) in getattr(self, 'known_item_ids', ()):
            return True
        try:
            from items import type_class, is_split_type_known
        except Exception:
            return False
        known_classes = getattr(self, 'known_class_ids', None)
        if known_classes:
            try:
                if type_class(item) in known_classes:
                    return True
            except Exception:
                pass
        return is_split_type_known(self, item)

    def add_to_inventory(self, item) -> bool:
        from items import Container
        if isinstance(item, Container):
            return False    # chests are opened where they stand (call 9)
        if not self.can_carry(self._item_weight(item)) and not self._carries_past_limit(item):
            return False
        # The weapon At Your Back and the kits remember a piece that was
        # dropped, thrown or stolen: back in the pack, it is in its place
        # again by itself (loadouts.py; Brandon 2026-11-14, reversing bug
        # bash WB-A06). A sale lets go of it for good (game_traders).
        # A kind the hero has now held: traders lean their stock away from it.
        if getattr(item, 'id', None):
            seen = self.__dict__.get('seen_item_ids')
            if seen is None:
                seen = self.__dict__['seen_item_ids'] = set()
            seen.add(item.id)
        # One-cosmetic-per-item: stamp the run's appearance onto a managed
        # ring/amulet entering the pack from ANY source (floor pickup, chest,
        # NPC gift, hero special). Floor items are already stamped at spawn, so
        # this is the catch-all for non-floor grants. No-op without the hook
        # (e.g. unit tests that build a Player directly).
        _stamp = getattr(self, '_appearance_stamp', None)
        if _stamp is not None:
            try:
                _stamp(item)
            except Exception:
                pass
        # Stack identical items for stackable types (same id).
        # BUC rule: merge only when the blessing/curse is KNOWN on both copies
        # and the same (call 8). Merging unknowns whose hidden BUC matched
        # (and refusing when it differed) told the player the blessing: a
        # new potion that would not join its stack was not the same BUC.
        # Different underlying BUCs never merge either (bug-bash A7-5: the
        # incoming item's BUC effect was lost inside the stack).
        from items import is_stackable, stacks_with
        if is_stackable(item):
            for existing in self.inventory:
                if existing is item:
                    continue  # never merge a stack into itself (guards stray aliasing)
                if existing.id != item.id:
                    continue
                if not stacks_with(existing, item):
                    continue  # a half-burnt torch is its own row (lights.py)
                if not (_buc_known_to_player(existing, self)
                        and _buc_known_to_player(item, self)):
                    continue  # a blessing not known on both: no merge, no leak
                if getattr(existing, 'buc', 'uncursed') != getattr(item, 'buc', 'uncursed'):
                    continue  # different BUC: keep stacks separate
                existing.count = getattr(existing, 'count', 1) + getattr(item, 'count', 1)
                # What remembered the one that came (a kit's torch) finds the row.
                import loadouts
                loadouts.joined(self, item, existing)
                # A bought stack's resale cap (economy.RESALE_CAP_OF_PAID)
                # survives a merge: the lower price paid holds for the lot.
                # Merging into a found stack dropped it, and the arrows
                # then sold for more than they cost on a deeper floor.
                _paid = [float(p) for p in (getattr(existing, '_bought_for', None),
                                            getattr(item, '_bought_for', None)) if p is not None]
                if _paid:
                    existing._bought_for = min(_paid)
                # A harvested part's stamp (Game._harvest): the stack keeps
                # the oldest, so a part saved since the first floors still
                # counts as carried that far (the Seeker's Worth the Wait).
                _hf = [int(h) for h in (getattr(existing, 'harvest_floor', None),
                                        getattr(item, 'harvest_floor', None)) if h]
                if _hf:
                    existing.harvest_floor = min(_hf)
                return True
        self.inventory.append(item)
        # Keep inventory sorted alphabetically by the name the player SEES
        self.sort_pack()
        # Sync carry bonuses (Charmander Stuffie etc.)
        self.refresh_carry_bonuses()
        return True

    def remove_from_inventory(self, item) -> bool:
        if item in self.inventory:
            if getattr(item, 'count', 1) > 1:
                item.count -= 1
                return True
            self.inventory.remove(item)
            # Sync carry bonuses (bonus removed if the dropped item
            # was a Charmander Stuffie etc.)
            self.refresh_carry_bonuses()
            return True
        return False

    def drop_stack(self, item, qty: int):
        """Detach ``qty`` of a (possibly stacked) item from inventory and return
        the object to place on the ground -- the original when the whole stack
        is dropped, or a fresh split copy when only part of it is. Returns None
        if the item isn't held.

        Splitting is the point: the dropped object must NOT be the same object
        left in inventory. Aliasing one item into both ``inventory`` and
        ``ground_items`` is what let a drop/pickup cycle double a stack's count
        (add_to_inventory found the dropped object as its own existing stack and
        did count += count). See the stackable-drop bug fix."""
        import copy
        if item not in self.inventory:
            return None
        count = getattr(item, 'count', 1)
        qty = max(1, min(int(qty), count))
        if qty >= count:
            self.inventory.remove(item)
            self.refresh_carry_bonuses()
            return item
        # Partial drop: shrink the held stack and hand back a detached copy.
        item.count = count - qty
        dropped = copy.copy(item)
        dropped.count = qty
        return dropped

    # --- Stat bonuses ---

    # Stat points from traits (quirks). There are over a hundred traits; most give a
    # point or two with no limit: the one source of power that grows with
    # hours played rather than with depth (decision D6). They are paid from
    # an allowance that grows as the player descends (4 at the top, 16 at the
    # bottom); what a trait gives beyond today's allowance is OWED, and comes
    # in as the allowance grows. Nothing earned is ever lost.
    QUIRK_STAT_BASE = 4
    QUIRK_STAT_FLOORS = 8

    def quirk_stat_room(self) -> int:
        floor = max(1, min(100, int(getattr(self, 'deepest_floor_reached', 1) or 1)))
        cap = self.QUIRK_STAT_BASE + floor // self.QUIRK_STAT_FLOORS
        return max(0, cap - int(getattr(self, 'quirk_stat_gained', 0)))

    def gain_quirk_stat(self, stat: str, amount: int) -> int:
        """A stat point from a trait. Returns the points that landed now;
        the rest are recorded in quirk_stat_owed."""
        amount = int(amount)
        now = min(amount, self.quirk_stat_room())
        if now > 0:
            self.quirk_stat_gained = int(getattr(self, 'quirk_stat_gained', 0)) + now
            flag, self._quirk_grant = getattr(self, '_quirk_grant', False), False
            try:
                self.apply_stat_bonus(stat, now)
            finally:
                self._quirk_grant = flag
        if amount > now:
            if not isinstance(getattr(self, 'quirk_stat_owed', None), list):
                self.quirk_stat_owed = []
            self.quirk_stat_owed.append([stat, amount - max(0, now)])
        return max(0, now)

    def pay_quirk_stats_owed(self, everything: bool = False) -> list:
        """Pay out owed trait points as far as the allowance now reaches.
        Returns [(stat, points)] paid. Called on reaching a new depth, and
        with `everything` when Abaddon falls: there is no deeper floor for
        the rest to wait for."""
        owed = getattr(self, 'quirk_stat_owed', None) or []
        paid = []
        while owed and (everything or self.quirk_stat_room() > 0):
            stat, amount = owed[0]
            give = int(amount) if everything else min(int(amount), self.quirk_stat_room())
            self.quirk_stat_gained = int(getattr(self, 'quirk_stat_gained', 0)) + give
            self.apply_stat_bonus(stat, give)
            paid.append((stat, give))
            if give >= amount:
                owed.pop(0)
            else:
                owed[0][1] = amount - give
        return paid

    def apply_stat_bonus(self, stat: str, amount: int):
        """Permanently change a stat and update derived maximums."""
        # While a trait's reward is being applied (quirk_system sets the
        # flag), stat points go through the trait allowance.
        if amount > 0 and stat != 'AC' and getattr(self, '_quirk_grant', False):
            self.gain_quirk_stat(stat, amount)
            return
        if stat == 'AC':
            # AC is computed (get_ac), never a stat: no ring, amulet or other
            # grant adds to it this way (bug bash 3.3.2, armour plan 8).
            return
        setattr(self, stat, getattr(self, stat) + amount)
        if stat == 'CON':
            # HP_PER_CON hit points a point, gained or lost. (It was 1, on a
            # health bar that runs to several hundred: the stat did nothing.)
            self.max_hp = max(1, self.max_hp + amount * self.HP_PER_CON)
            self.hp = min(self.hp, self.max_hp)
        elif stat == 'STR':
            self.max_sp += amount
            self.sp = min(self.sp, self.max_sp)        # stamina sat above its maximum after Strength was lost
        elif stat == 'INT':
            self.max_mp += amount
            self.mp = min(self.mp, self.max_mp)

    # ----- the Ring of Gawain's morning strength (tier 5, three_oclock) -----
    # Malory: Gawain's strength "grew every morning from nine until noon,
    # until he fought with the might of three men, and then ebbed away".
    # Tier 5 (Brandon, 2026-11-06, "rested surge"): a rest (the wait key)
    # raises him THREE_OCLOCK_SURGE Strength above the ring's own; it ebbs
    # one point every THREE_OCLOCK_TURNS back to the ring's base and never
    # below it. Taking the ring off ends the surge. (It used to take Strength
    # below base, for good, so tier 5 was weaker than tier 4.)
    THREE_OCLOCK_TURNS = 30
    THREE_OCLOCK_SURGE = 3

    def _strength_untraited(self, amount: int) -> None:
        flag, self._quirk_grant = getattr(self, '_quirk_grant', False), False
        try:
            self.apply_stat_bonus('STR', amount)   # never through a trait's allowance
        finally:
            self._quirk_grant = flag

    def _recover_legacy_ebb(self) -> int:
        """Strength an earlier build of this fix counted as ebbed
        (_three_oclock_lost) comes back. A 3.3.0 save kept no count: the
        Strength its ebb took is not known and stays as it is."""
        lost = int(getattr(self, '_three_oclock_lost', 0) or 0)
        if lost > 0:
            self._three_oclock_lost = 0
            self._strength_untraited(lost)
        return max(0, lost)

    def rest_strength(self) -> int:
        """A rest with the ring at tier 5: the surge fills back up. Returns
        the points gained."""
        back = self._recover_legacy_ebb()
        have = int(getattr(self, '_gawain_surge', 0) or 0)
        give = max(0, self.THREE_OCLOCK_SURGE - have)
        if give:
            self._strength_untraited(give)
            self._gawain_surge = have + give
        return give + back

    def ebb_strength(self) -> bool:
        """One point of the surge ebbs away; never below the ring's base."""
        have = int(getattr(self, '_gawain_surge', 0) or 0)
        if have <= 0:
            return False
        self._strength_untraited(-1)
        self._gawain_surge = have - 1
        return True

    def end_strength_surge(self) -> int:
        """The ring is off (or below tier 5): what is left of the surge goes,
        and an old save's ebbed Strength comes back. Returns the net change."""
        back = self._recover_legacy_ebb()
        have = int(getattr(self, '_gawain_surge', 0) or 0)
        if have > 0:
            self._gawain_surge = 0
            self._strength_untraited(-have)
        return back - max(0, have)

    # ----- what worn rings, amulets and belts lend the six stats -----
    # Only the strongest bonus to each stat counts; every penalty counts.
    # Four Rings of Greater Strength and an Amulet of Strength gave +10
    # Strength by floor 8 and +19 of one stat by floor 60, more than a run of
    # cooking (BALANCE_REVIEW_LOOT_AND_FOOD_2026_10_26, L7a). The stronger
    # piece's virtue drowns the weaker (worn armour's Ogre Power, Dexterity
    # and the Eagle count too). No ring gives AC (bug bash 3.3.2).
    # `_worn_stat_ledger` is what is applied to the stats now;
    # sync_worn_stats moves the stats to what is worn.
    WORN_STATS = ('STR', 'CON', 'DEX', 'INT', 'WIS', 'PER')

    def worn_stat_armour(self) -> list:
        """Worn armour whose effects name a stat (enchantments.py)."""
        out = []
        for a in (getattr(self, 'armor_slots', None) or ()):
            if a is not None and any(True for _ in self._stat_parts(getattr(a, 'effects', None) or {})):
                out.append(a)
        return out

    def wears_flag(self, flag: str) -> bool:
        """Any worn ring, amulet, belt or armour with `flag` set (Elvenkind's
        silent steps are on boots now, the Hand of Glory's on a ring)."""
        import gear
        return gear.wears_flag(self, flag)

    def worn_accessories(self) -> list:
        worn = [a for a in (getattr(self, 'accessory_slots', None) or ()) if a is not None]
        for a in (getattr(self, 'amulet_slot', None), getattr(self, 'belt_slot', None)):
            if a is not None:
                worn.append(a)
        return worn

    @classmethod
    def _stat_parts(cls, fx: dict):
        """(stat, amount) for each of the six stats an effects dict names."""
        for sk, ak in (('stat', 'amount'), ('stat2', 'amount2')):
            stat = fx.get(sk)
            if stat in cls.WORN_STATS:
                yield stat, int(fx.get(ak, 0) or 0)

    def worn_stat_targets(self) -> dict:
        """What worn accessories lend each stat under the strongest-counts rule."""
        best: dict = {}
        target: dict = {}
        # Rings, amulets and belts, and (bug bash 3.3.2) the minor armour
        # whose enchantment lends a stat (Gauntlets of Ogre Power...).
        for acc in self.worn_accessories() + self.worn_stat_armour():
            for stat, amount in self._stat_parts(getattr(acc, 'effects', None) or {}):
                if amount > 0:
                    best[stat] = max(best.get(stat, 0), amount)
                elif amount < 0:
                    target[stat] = target.get(stat, 0) + amount
        for stat, amount in best.items():
            target[stat] = target.get(stat, 0) + amount
        return {s: v for s, v in target.items() if v}

    def worn_stat_gain(self, item, stat: str, worn: bool = True) -> int:
        """What `item` lends `stat` beyond the strongest OTHER worn
        accessory (0 when another is as strong). `worn=False` asks the same
        of an item in the pack, for a comparison. A penalty counts in full."""
        mine = sum(a for s, a in self._stat_parts(getattr(item, 'effects', None) or {}) if s == stat)
        if mine <= 0:
            return mine
        others = [a2 for acc in self.worn_accessories() if acc is not item
                  for s2, a2 in self._stat_parts(getattr(acc, 'effects', None) or {})
                  if s2 == stat and a2 > 0]
        return max(0, mine - max(others, default=0))

    def sync_worn_stats(self) -> dict:
        """Apply the difference between what worn accessories should lend now
        and what they lent before. Call after any ring, amulet or belt goes
        on, comes off or changes. Returns {stat: change} for each stat moved."""
        ledger = getattr(self, '_worn_stat_ledger', None)
        if not isinstance(ledger, dict):
            ledger = {}
        target = self.worn_stat_targets()
        changes = {}
        for stat in set(ledger) | set(target):
            delta = target.get(stat, 0) - ledger.get(stat, 0)
            if delta:
                # Never through a trait's allowance (apply_stat_bonus routes
                # there while a trait's reward is being applied).
                flag, self._quirk_grant = getattr(self, '_quirk_grant', False), False
                try:
                    self.apply_stat_bonus(stat, delta)
                finally:
                    self._quirk_grant = flag
                changes[stat] = delta
        self._worn_stat_ledger = dict(target)
        self._last_worn_stat_change = changes
        return changes

    def accessory_off(self, item) -> dict:
        """What a ring, amulet or belt lent comes off with it. Call AFTER its
        slot is emptied. (Statuses stay with the caller, which knows whether
        anything else still grants them.)"""
        return self.sync_worn_stats()

    def refresh_carry_bonuses(self):
        """Sync carry bonuses with current inventory.

        For each inventory item carrying a `carry_bonus` field
        ({'stat': ..., 'amount': ...}), applies its bonus iff the item is
        currently in inventory, and removes it otherwise. Idempotent —
        diffs against `self.active_carry_bonuses` so calling repeatedly
        has no effect.

        Use case: Charmander Stuffie / Dreamspun Sketchbook — items
        you carry as keepsakes; the bonus applies as long as you
        haven't dropped them.
        """
        # Defensive default for old saves
        if not hasattr(self, 'active_carry_bonuses') or self.active_carry_bonuses is None:
            self.active_carry_bonuses = {}
        # What SHOULD be applied right now
        desired: dict[str, tuple] = {}
        for item in self.inventory:
            cb = getattr(item, 'carry_bonus', None)
            if not isinstance(cb, dict):
                continue
            stat = cb.get('stat')
            amount = int(cb.get('amount', 0))
            item_id = getattr(item, 'id', None)
            if item_id and stat and amount:
                desired[item_id] = (stat, amount)
        # Apply newly-active (in desired but not yet in active)
        for item_id, (stat, amount) in desired.items():
            if item_id in self.active_carry_bonuses:
                continue
            self.apply_stat_bonus(stat, amount)
            self.active_carry_bonuses[item_id] = (stat, amount)
        # Remove newly-inactive (in active but no longer desired)
        for item_id in list(self.active_carry_bonuses.keys()):
            if item_id in desired:
                continue
            stat, amount = self.active_carry_bonuses.pop(item_id)
            self.apply_stat_bonus(stat, -amount)

    # --- Equipment ---

    def get_equipped_items(self) -> dict:
        from items import ARMOR_SLOTS
        slots = {'weapon': self.weapon, 'ranged_weapon': self.ranged_weapon,
                 'shield': self.shield}
        for i, name in enumerate(ARMOR_SLOTS):
            slots[name] = self.armor_slots[i]
        for i, item in enumerate(self.accessory_slots):
            slots[f'ring_{i+1}'] = item
        slots['amulet'] = self.amulet_slot
        slots['belt']   = getattr(self, 'belt_slot', None)
        return slots

    def pack_sort_key(self, item) -> str:
        """Sort key for the pack: the name as shown (no article, no Blessed /
        Cursed prefix). Sorting by the TRUE name put six unknown potions in
        the order of what they really are, which told them apart."""
        from hud_context import hud_item_name, strip_article
        name = strip_article(hud_item_name(self, item)).lower()
        for word in ('blessed ', 'cursed '):
            if name.startswith(word):
                name = strip_article(name[len(word):])
        return name

    def sort_pack(self) -> None:
        self.inventory.sort(key=self.pack_sort_key)

    def merge_known_stacks(self) -> int:
        """Merge pack stacks that are now known to be the same: same id, a
        stackable type, blessing or curse known on both and the same. Run when
        a kind becomes known (one identification knows every copy), so two
        "Potion of Healing" rows become one. Returns how many merged."""
        from items import is_stackable, stacks_with
        merged = 0
        kept: list = []
        for it in list(self.inventory):
            target = None
            if is_stackable(it) and _buc_known_to_player(it, self):
                for k in kept:
                    if (k is not it and getattr(k, 'id', None) == getattr(it, 'id', None)
                            and is_stackable(k) and stacks_with(k, it)
                            and _buc_known_to_player(k, self)
                            and getattr(k, 'buc', 'uncursed') == getattr(it, 'buc', 'uncursed')):
                        target = k
                        break
            if target is None:
                kept.append(it)
                continue
            # Keep the copy that was itself identified (the one an identify
            # screen or the lore page is showing), folding the other into it.
            import loadouts
            if int(getattr(it, 'id_level', 0) or 0) > int(getattr(target, 'id_level', 0) or 0):
                kept[kept.index(target)] = it
                it.count = getattr(it, 'count', 1) + getattr(target, 'count', 1)
                loadouts.joined(self, target, it)
            else:
                target.count = getattr(target, 'count', 1) + getattr(it, 'count', 1)
                loadouts.joined(self, it, target)
            merged += 1
        if merged:
            self.inventory[:] = kept
            self.sort_pack()
        return merged

    def get_inventory_display(self) -> list:
        # Every item (the pack's only limit is weight): it stopped at 26,
        # so the 27th item on was missing from the character sheet. The
        # letter is a row label; a-z then A-Z, blank past 52.
        letters = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
        return [(letters[i] if i < len(letters) else '', item)
                for i, item in enumerate(self.inventory)]

    def can_equip_shield(self) -> bool:
        """Returns False when a two-handed weapon is equipped."""
        return not (self.weapon and getattr(self.weapon, 'two_handed', False))

    def try_unequip_slot(self, slot_item) -> tuple[bool, str]:
        """Attempt to remove an equipped item. Returns (success, message).
        Fails if the item is cursed OR has the selects_wielder flag
        (Stormbringer — the runesword has chosen you)."""
        # Named as the player sees it (an unidentified cursed Duck of Doom is
        # "Adorable Yellow Duckie" here too, not its true name).
        from hud_context import item_bare_name
        # Part of the hero (Dad's fist, Ash's chainsaw): there is nothing to
        # take off, whatever a scroll has done to its curse.
        if slot_item and getattr(slot_item, 'bound_to_wielder', False):
            return False, f"The {item_bare_name(self, slot_item)} is a part of you. It does not come off."
        if slot_item and getattr(slot_item, 'cursed', False):
            # Trying it is how a curse is found: from now on it is known
            # (the Kit stops offering Unequip / Drop for it).
            name = item_bare_name(self, slot_item)
            if hasattr(slot_item, 'buc_known'):
                slot_item.buc_known = True
            return False, f"The {name} is welded to you!"
        # Stormbringer: selects_wielder — refuses to be put down. Per audit
        # 2026-05-30 — JSON flag was inert.
        if slot_item and getattr(slot_item, 'selects_wielder', False):
            return False, f"The {item_bare_name(self, slot_item)} clings to your hand. It will not be put down."
        if slot_item and self.has_effect('hexed'):
            import effect_rules
            return False, effect_rules.line('hexed')
        return True, ""

    # ------------------------------------------------------------------
    # Weapon-passive hooks (engine wave 2026-05-30).
    # Per the unique-weapon audit, several flags expect to apply WHILE the
    # weapon is equipped (vigilance_aware +PER, cursed_lineage stat ledger)
    # or fire ONCE on first equip (prophecy_blade declaration). These
    # helpers wrap the bumps/declarations and are called from _apply_equip
    # below.
    # ------------------------------------------------------------------

    def _apply_weapon_passives(self, weapon) -> None:
        """Fire weapon-equip-side passives when a weapon is put on."""
        if weapon is None:
            return
        # Hofud: vigilance_aware — +2 PER while equipped.
        if getattr(weapon, 'vigilance_aware', False):
            self.PER += 2
        # Pelops Sword: cursed_lineage — -1 STR + 2 max HP on equip.
        # Per descent: handled separately in main._change_level via the
        # weapon-aware House-of-Atreus event hook.
        if getattr(weapon, 'cursed_lineage', False):
            # The point taken is kept on the sword, so taking it off gives
            # back exactly that: at STR 1 nothing was taken, and the old
            # unconditional +1 on unequip was a free point of Strength.
            # Through apply_stat_bonus so stamina follows Strength.
            taken = 1 if self.STR > 1 else 0
            weapon._pelops_str_taken = taken
            if taken:
                self.apply_stat_bonus('STR', -taken)
            self.max_hp += 2
            self.hp = min(self.max_hp, self.hp + 2)
        # Akinakes of Acrisius: prophecy_blade — at first equip declares
        # a random monster tag/class. Stored on the player as a run-wide
        # buff lookup; combat.player_attack reads it for the +50% mult.
        if getattr(weapon, 'prophecy_blade', False) and \
                getattr(self, '_prophecy_target_tag', None) is None:
            import random as _rng
            # Tag pool: the seven recurring monster archetypes Akinakes
            # could have prophesied. Picked once per run, persists across
            # equip/unequip cycles so the player can't reroll by toggling.
            self._prophecy_target_tag = _rng.choice([
                'humanoid', 'undead', 'demon', 'beast',
                'dragon', 'fey', 'aberration',
            ])

    def shed_weapon_grants(self, weapon) -> None:
        """Everything a weapon lent while wielded comes off with it, whichever
        way it leaves the hand (the weapon counterpart of shed_worn_grants):
        its chain-equip tier bonuses, its while-equipped passives and its
        status. Assumes the weapon is already out of its slot. A weapon taken
        by a story or by Chandrahasa's return to Shiva skipped all three."""
        if weapon is None:
            return
        try:
            from chain_equip import is_chain_equip, revert_tier_bonuses
            if is_chain_equip(weapon) and int(getattr(weapon, 'achieved_tier', 0) or 0) > 0:
                revert_tier_bonuses(self, weapon)
        except ImportError:
            pass
        self._remove_weapon_passives(weapon)
        self.drop_worn_status(getattr(weapon, 'on_equip_status', ''), weapon)

    def _remove_weapon_passives(self, weapon) -> None:
        """Reverse weapon-equip-side passives when a weapon is taken off."""
        if weapon is None:
            return
        if getattr(weapon, 'vigilance_aware', False):
            self.PER = max(1, self.PER - 2)
        if getattr(weapon, 'cursed_lineage', False):
            # A sword equipped before 3.3.1 has no record: it took 1.
            taken = int(getattr(weapon, '_pelops_str_taken', 1) or 0)
            weapon._pelops_str_taken = 0
            if taken:
                flag, self._quirk_grant = getattr(self, '_quirk_grant', False), False
                try:
                    self.apply_stat_bonus('STR', taken)
                finally:
                    self._quirk_grant = flag
            self.max_hp = max(1, self.max_hp - 2)
            self.hp = min(self.hp, self.max_hp)
        # Parashu: the kept rhythm (combat._chain_carry_for) is the axe's.
        # Put it down and it is lost.
        if getattr(weapon, 'chain_no_reset_on_tag', None):
            self._chain_carry = 0
        # prophecy_blade declaration is run-permanent — does NOT reverse.

    def _apply_equip(self, item):
        from items import Weapon, Armor, Shield, Accessory, ARMOR_SLOTS
        # Great Helm of Galahad (purity): the Grail-knight's helm cleanses
        # ALL curses on items in contact with the bearer. Three behaviors:
        #   (1) The NEWLY-equipped item: if cursed, it uncurses on equip.
        #   (2) The Galahad helm ITSELF: if cursed when first equipped, it
        #       uncurses (the helm cleanses itself).
        #   (3) When the helm goes ON, every currently-equipped item is
        #       purified — weapon, shield, all armor, amulet, belt, rings.
        # Lore: "Purest of all knights — no shadow can rest on his arms."
        is_galahad = getattr(item, 'purity', False)
        try:
            from armor_procs import player_has_armor_proc
            purity_active = player_has_armor_proc(self, 'purity') or is_galahad
            # (1) + (2): purify the item being equipped.
            if purity_active and getattr(item, 'buc', '') == 'cursed':
                item.buc = 'uncursed'
                item.buc_known = True
                if hasattr(item, 'cursed'):
                    item.cursed = False
            # (3): if Galahad is going on for the first time, purify the
            # whole equipped kit. Idempotent — non-cursed items are left
            # untouched. The helm itself was handled above.
            if is_galahad:
                _all_equipped = []
                if self.weapon is not None:
                    _all_equipped.append(self.weapon)
                if getattr(self, 'ranged_weapon', None) is not None:
                    _all_equipped.append(self.ranged_weapon)
                if self.shield is not None:
                    _all_equipped.append(self.shield)
                for _slot in (self.armor_slots or []):
                    if _slot is not None:
                        _all_equipped.append(_slot)
                if getattr(self, 'amulet_slot', None) is not None:
                    _all_equipped.append(self.amulet_slot)
                if getattr(self, 'belt_slot', None) is not None:
                    _all_equipped.append(self.belt_slot)
                for _slot in (self.accessory_slots or []):
                    if _slot is not None:
                        _all_equipped.append(_slot)
                _cleansed = 0
                for _it in _all_equipped:
                    if getattr(_it, 'buc', '') == 'cursed':
                        _it.buc = 'uncursed'
                        _it.buc_known = True
                        if hasattr(_it, 'cursed'):
                            _it.cursed = False
                        _cleansed += 1
                if _cleansed and hasattr(self, 'add_message'):
                    # Fall through silently — _apply_equip is called from
                    # _equip_accessory / _equip_armor which already prints
                    # the "you equip the Helm of Galahad" line. The cleanse
                    # message is just a status report.
                    pass
                # Stash the count so callers can surface a flavor line.
                self._galahad_cleansed_count = _cleansed
        except ImportError:
            pass
        if isinstance(item, Weapon):
            is_ranged = getattr(item, 'requires_ammo', None) is not None
            if is_ranged:
                # --- Ranged weapon slot ---
                if self.ranged_weapon:
                    ok, msg = self.try_unequip_slot(self.ranged_weapon)
                    if not ok:
                        return
                    self.drop_worn_status(getattr(self.ranged_weapon, 'on_equip_status', ''),
                                          self.ranged_weapon)
                    self._remove_weapon_passives(self.ranged_weapon)
                    self.inventory.append(self.ranged_weapon)
                self.ranged_weapon = item
                new_status = getattr(item, 'on_equip_status', '')
                if new_status:
                    self.add_effect(new_status, -1)
                self._apply_weapon_passives(item)
            else:
                # --- Melee weapon slot ---
                # A shield that will not come off refuses a two-hander before
                # anything moves: the weapon in the hand went to the pack
                # first, and was then in both.
                if getattr(item, 'two_handed', False) and self.shield:
                    ok, msg = self.try_unequip_slot(self.shield)
                    if not ok:
                        return
                if self.weapon:
                    ok, msg = self.try_unequip_slot(self.weapon)
                    if not ok:
                        return  # cursed weapon blocks swap
                    self.drop_worn_status(getattr(self.weapon, 'on_equip_status', ''),
                                          self.weapon)
                    self._remove_weapon_passives(self.weapon)
                    self.inventory.append(self.weapon)
                # Unequip shield if switching to 2H melee. Everything it lent
                # comes off with it (shed_worn_grants), as when it is taken
                # off by hand: an attuned shield kept its tier bonuses and
                # they stacked on every re-attune (Aegis magic resist 2, 4, 6).
                if getattr(item, 'two_handed', False):
                    old_shield, self.shield = self.shield, None
                    if old_shield is not None:
                        self.shed_worn_grants(old_shield)
                        self.inventory.append(old_shield)
                    # Remembered: a one-hander drawn again puts it back on
                    # (game_dressing._shield_back_on; lights.two_hands).
                    import lights
                    lights.two_hands(self, old_shield)
                self.weapon = item
                new_status = getattr(item, 'on_equip_status', '')
                if new_status:
                    self.add_effect(new_status, -1)
                self._apply_weapon_passives(item)
        elif isinstance(item, Armor):
            idx = ARMOR_SLOTS.index(item.slot) if item.slot in ARMOR_SLOTS else 0
            old = self.armor_slots[idx]
            ok, _ = self.try_unequip_slot(old)
            if not ok:
                return
            if old:
                self.armor_slots[idx] = None
                self.shed_worn_grants(old)
                self.inventory.append(old)
            self.armor_slots[idx] = item
            # Grant new armor's on-equip status
            new_status = getattr(item, 'on_equip_status', '')
            if new_status:
                self.add_effect(new_status, -1)
            if any(True for _ in self._stat_parts(getattr(item, 'effects', None) or {})):
                self.sync_worn_stats()
            # Mantle of Elijah (prophets_passing): the "office passes" — +3 max MP
            # while equipped. Lore: the wisdom of the prophet's school carries.
            # Bug-bash fix a97b: guard against double-grant if a prior unequip
            # failed (cursed swap) — only grant when no stale grant is on the item.
            if getattr(item, 'prophets_passing', False) and \
                    int(getattr(item, '_prophets_mp_grant', 0) or 0) == 0:
                _grant = 3
                self.max_mp += _grant
                self.mp = min(self.mp + _grant, self.max_mp)
                item._prophets_mp_grant = _grant
        elif isinstance(item, Shield):
            if not self.can_equip_shield():
                return
            old = self.shield
            ok, _ = self.try_unequip_slot(old)
            if not ok:
                return
            if old:
                self.shield = None
                self.shed_worn_grants(old)
                self.inventory.append(old)
            self.shield = item
            import lights
            lights.off_hand_takes(self, item, old)
            if lights.is_light(item):
                # One light to a hand, whatever road it took: a stack's rest
                # stays in the pack as a row of its own.
                lights.leave_rest(self.inventory, item)
                # Taken up and lit, if it has anything left to burn and its
                # wick is not soaked (light_shy: stowing a doused light and
                # drawing it again does not dry it).
                import light_shy
                item.lit = lights.has_fuel(item) and not light_shy.wet(item)
            new_status = getattr(item, 'on_equip_status', '')
            if new_status:
                self.add_effect(new_status, -1)
        elif isinstance(item, Accessory):
            if getattr(item, 'slot', 'ring') == 'none':
                return  # carry-only items cannot be equipped
            if getattr(item, 'slot', 'ring') == 'amulet':
                # Swap out existing amulet if present
                old = self.amulet_slot
                if old:
                    ok, msg = self.try_unequip_slot(old)
                    if not ok:
                        return
                    self.inventory.append(old)
                    # Reverse old amulet's effects (its stats leave with the
                    # sync below, once the new one is in the slot)
                    old_fx = old.effects
                    from items import worn_statuses
                    for _st in worn_statuses(old_fx):
                        self.drop_worn_status(_st, old)
                self.amulet_slot = item
            elif getattr(item, 'slot', 'ring') == 'belt':
                # Belt slot — single-item, mirrors amulet handling.
                # Used by Megingjörð, Girdle of Hippolyta, Ariadne's
                # Thread, Rope of Izanagi, Anansi's Thread.
                if not hasattr(self, 'belt_slot'):
                    self.belt_slot = None  # backfill for older saves
                old = self.belt_slot
                if old:
                    ok, msg = self.try_unequip_slot(old)
                    if not ok:
                        return
                    self.inventory.append(old)
                    old_fx = old.effects
                    self.belt_slot = None
                    # only if nothing else worn still grants it: swapping one
                    # belt for another took Haste away from a ring's wearer
                    from items import worn_statuses
                    for _st in worn_statuses(old_fx):
                        self.drop_worn_status(_st, old)
                self.belt_slot = item
            else:
                # Find first empty ring slot. If none free, bail out — the
                # game-level _equip_accessory blocks this, but harden here too
                # so direct callers don't silently double-apply effects.
                slot_idx = next(
                    (i for i, s in enumerate(self.accessory_slots) if s is None),
                    None,
                )
                if slot_idx is None:
                    return  # all rings full — refuse silently
                self.accessory_slots[slot_idx] = item
            # Apply the accessory's effect while worn: a status, and the six
            # stats by the strongest-counts rule (sync_worn_stats). No AC.
            fx = item.effects
            from items import worn_statuses
            for _st in worn_statuses(fx):
                self.add_effect(_st, fx.get('duration', -1))
            self.sync_worn_stats()
        # Re-sort inventory after any equipment swap that returned items
        self.sort_pack()


def _buc_known_to_player(item, player=None) -> bool:
    """Is this copy's blessing or curse known? Flagged known (altar, identify,
    a curse shown on equip), the copy fully identified (id level 5), or its
    KIND known to ``player`` (one identification knows every copy, BUC
    included: items.buc_known_to). Items with no blessing to hide (food,
    ingredients, ammo spawn at id level 5) count as known, so they still
    stack."""
    from items import buc_known_to
    return buc_known_to(item, player)

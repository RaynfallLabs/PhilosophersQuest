"""Game's menu-system methods, extracted from main.py.

This module defines :class:`MenuMixin`, which the real ``Game`` class inherits
alongside :class:`game_render.RenderMixin`.  The mixin owns ONLY menu open
logic, per-tab item collection, and key-input dispatch for the various item
menus (equip, eat, quaff, throw, wand, spell, scroll, identify, cook, drop,
examine, power).

Every helper a menu method calls that touches game state or rendering
(``self._display_name()``, ``self._cycle_tab``, ``self._advance_turn()``,
``self._equip_item()``, ``self._AZ_KEYS``, ``self._EQUIP_TABS``, etc.) is
resolved through Python's MRO on the concrete ``Game`` subclass.  Class-level
constants (``_EQUIP_TABS``, ``_AZ_KEYS``, ``_GoldDropEntry``,
``_DROP_MAX_VISIBLE``, ``_BENEFICIAL_EFFECTS``) remain on Game so they can be
co-located with related action code.
"""
from __future__ import annotations
from naming import quantity
from monster import the_name

import pygame

from geom import monster_at_tile
import grave_rot

from food_system import eat_food, eat_raw
from items import (Weapon, Armor, Shield, Corpse, Ingredient, Artifact,
                   Accessory, Wand, Scroll, Spellbook, Food, Potion)
from game_states import (
    STATE_PLAYER, STATE_EQUIP_MENU, STATE_KIT, STATE_DISCOVERIES,
    STATE_WAND_MENU, STATE_SCROLL_MENU, STATE_IDENTIFY_MENU, STATE_COOK_MENU,
    STATE_TARGET, STATE_EAT_MENU, STATE_QUAFF_MENU,
    STATE_SPELL_MENU, STATE_LORE, STATE_EXAMINE,
    STATE_DROP_MENU, STATE_DROP_GOLD_INPUT,
    STATE_POWER_MENU, STATE_THROW_MENU,
    STATE_PET_MENU, STATE_PET_FEED, STATE_PET_HEAL, STATE_PET_SPECIALS,
)


# Helm of Gilgamesh: the kinds of creature that can be paid to stand aside.
BRIBE_TAGS = frozenset({'humanoid', 'goblinoid', 'goblin', 'orc', 'giant', 'bandit', 'cultist',
                        'kobold', 'gnoll', 'troll', 'demon', 'fey', 'dragon', 'caster'})


class MenuMixin:
    # Gleipnir: how far the ribbon can be cast, and the paralysis value a
    # cast applies (3 = held on the turn of the cast and the two after).
    GLEIPNIR_RANGE = 6
    GLEIPNIR_HOLD = 3

    # ------------------------------------------------------------------
    # Cook menu  (C key)
    # ------------------------------------------------------------------

    def _open_cook_menu(self):
        """C: the cook menu (the kitchen rebuild, K2). Five tabs by a dish's
        main benefit (kitchen.MENU_TABS: HP / SP / MP / Stat / Special), each
        with what is ready to cook, what the pack is building toward, and the
        legendary feasts in reach (kitchen.menu_rows). The rows are read once
        here: nothing in the pack changes while the menu is open. It opens on
        the tab for the hero's most urgent need and remembers why
        (kitchen.opening_choice), so the screen can say it."""
        import kitchen
        inv = self.player.inventory
        rows = {t: kitchen.menu_rows(self.player, inv, t) for t in kitchen.MENU_TABS}
        if not any(rows.values()):
            self.add_message(
                "You have nothing to cook yet. Harvest a corpse (H) and keep its meat, or carry two kinds of plain food.",
                'info')
            return
        tab, why = kitchen.opening_choice(self.player, inv)
        self._cook_rows = rows
        self._cook_counts = kitchen.held_counts(inv)
        self._cook_open = (tab, why)
        self._cook_tab = kitchen.MENU_TABS.index(tab)
        self._cook_sel = 0
        self._cook_notice = None
        self._cook_layout_cache = {}
        self.state = STATE_COOK_MENU

    def _cook_tab_slug(self) -> str:
        import kitchen
        return kitchen.MENU_TABS[int(getattr(self, '_cook_tab', 0) or 0) % len(kitchen.MENU_TABS)]

    def _cook_tab_rows(self, tab: str | None = None) -> list:
        """The rows of a cook-menu tab (the open tab by default), exactly as
        kitchen.menu_rows gave them when the menu opened."""
        return list((getattr(self, '_cook_rows', None) or {}).get(tab or self._cook_tab_slug(), []))

    # Up/Down/PageUp/PageDown/Home/End cursor keys, shared by the letter+cursor
    # overflow menus. Letter shortcuts still cover a-z; arrows/Enter can reach
    # everything in long inventories.
    _MENU_CURSOR_KEYS = (pygame.K_UP, pygame.K_DOWN, pygame.K_PAGEUP,
                         pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END)

    def _move_menu_cursor(self, cur: int, key: int, total: int) -> int:
        """Move a menu cursor index, clamped to [0, total-1]."""
        last = max(0, total - 1)
        cur = max(0, min(cur, last))
        if key == pygame.K_DOWN:
            return min(last, cur + 1)
        if key == pygame.K_UP:
            return max(0, cur - 1)
        if key == pygame.K_PAGEDOWN:
            return min(last, cur + 5)
        if key == pygame.K_PAGEUP:
            return max(0, cur - 5)
        if key == pygame.K_HOME:
            return 0
        if key == pygame.K_END:
            return last
        return cur

    def _cook_menu_input(self, key: int):
        """Left / Right (and Tab, Shift+Tab back) change the tab, every tab
        reachable, wrapping round; Up / Down, PgUp / PgDn, Home / End move;
        Enter cooks a dish that is ready (one cooking question, the
        ingredients used up: Game._cook_compound). Enter on a dish not ready
        does no harm: it says what is still needed."""
        import kitchen
        import cook_menu
        n_tabs = len(kitchen.MENU_TABS)
        if key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
            back = key == pygame.K_LEFT
            if key == pygame.K_TAB:
                try:
                    back = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                except pygame.error:
                    back = False
            self._cook_tab = (int(getattr(self, '_cook_tab', 0) or 0) + (-1 if back else 1)) % n_tabs
            self._cook_sel = 0
            self._cook_notice = None
            return
        rows = self._cook_tab_rows()
        if key in self._MENU_CURSOR_KEYS:
            self._cook_sel = self._move_menu_cursor(getattr(self, '_cook_sel', 0), key, len(rows))
            self._cook_notice = None
            return
        if key == pygame.K_h and rows:
            self._cook_toggle_hunt(rows[max(0, min(int(getattr(self, '_cook_sel', 0) or 0),
                                                   len(rows) - 1))])
            return
        if key not in (pygame.K_RETURN, pygame.K_KP_ENTER) or not rows:
            return
        row = rows[max(0, min(int(getattr(self, '_cook_sel', 0) or 0), len(rows) - 1))]
        if kitchen.song_of(row['recipe']) and row['ready']:
            # One song at a time (songs.py): the dish keeps till this one ends.
            import songs
            if songs.active(self.player) is not None:
                self.add_message(songs.wait_line(self.player), 'warning')
                return
        if row['ready'] and kitchen.can_cook(row['recipe'],
                                             kitchen.held_counts(self.player.inventory)):
            self.state = STATE_PLAYER
            self._cook_compound(row['recipe'])
            return
        self._cook_notice = row['id']
        self.add_message(cook_menu.not_ready_line(row), 'info')

    def _cook_toggle_hunt(self, row: dict):
        """H on a dish still missing parts (Building Toward, a feast in
        progress): hunt it, or stop (kitchen.toggle_hunt; no limit). While
        it is hunted, what it still needs shows gold under In Sight: a
        creature whose harvest gives it, a part lying in view."""
        import kitchen
        import cook_menu
        if row['ready']:
            self.add_message(f"{row['name']} is ready to cook: there is nothing to hunt.", 'info')
            return
        on = kitchen.toggle_hunt(self.player, row['id'])
        for tab_rows in (getattr(self, '_cook_rows', None) or {}).values():
            for r in tab_rows:
                if r['id'] == row['id']:
                    r['hunted'] = on
        self._cook_layout_cache = {}            # the row's words changed
        self._cook_notice = None
        self.add_message(cook_menu.hunt_line(row, on), 'info')

    # ------------------------------------------------------------------
    # Eat menu  (z key)
    # ------------------------------------------------------------------

    def _open_eat_menu(self):
        """Collect Food items and Ingredients for eating: the dungeon's food
        first, then the raw ingredients (Brandon, 2026-11-16)."""
        inv = self.player.inventory
        self.eat_menu_items = ([i for i in inv if isinstance(i, Food)]
                               + [i for i in inv if isinstance(i, Ingredient)
                                  and not isinstance(i, Food)])
        if not self.eat_menu_items:
            self.add_message("You have nothing to eat.", 'info')
            return
        self._eat_tab = 0
        self._eat_sel = 0
        for i, (_, filt) in enumerate(self._EAT_TABS):
            if any(filt(item) for item in self.eat_menu_items):
                self._eat_tab = i
                break
        self.state = STATE_EAT_MENU

    def _get_eat_tab_items(self):
        _, filt = self._EAT_TABS[self._eat_tab]
        return [i for i in self.eat_menu_items if filt(i)]

    def _eat_menu_input(self, key: int):
        if key == pygame.K_LEFT:
            self._eat_tab = self._cycle_tab(self._eat_tab, -1, len(self._EAT_TABS),
                lambda t: any(self._EAT_TABS[t][1](i) for i in self.eat_menu_items))
            self._eat_sel = 0          # reset cursor on tab switch (mirror cook)
            return
        if key == pygame.K_RIGHT:
            self._eat_tab = self._cycle_tab(self._eat_tab, 1, len(self._EAT_TABS),
                lambda t: any(self._EAT_TABS[t][1](i) for i in self.eat_menu_items))
            self._eat_sel = 0
            return
        tab_items = self._get_eat_tab_items()
        if key in self._MENU_CURSOR_KEYS:
            self._eat_sel = self._move_menu_cursor(getattr(self, '_eat_sel', 0), key, len(tab_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_eat_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(tab_items):
            return
        item = tab_items[idx]
        self.state = STATE_PLAYER
        # A boss's trophy eaten raw loses its feast: ask first (UI-4).
        if self._ask_before_trophy_goes(
                item, "Eat the {} Raw?", "Eat It Raw", "A raw bite now; its dish is lost.",
                lambda _i=item: self._eat_now(_i),
                lambda: setattr(self, 'state', STATE_EAT_MENU)):
            return
        self._eat_now(item)

    def _ask_before_trophy_goes(self, item, title: str, yes_name: str, yes_text: str,
                                on_yes, on_no) -> bool:
        """A raw boss trophy is about to be eaten, fed to a pet or sold, and
        its feast lost (bug bash 3.5.1 Q2, Brandon 2026-11-16): ask first,
        Keep It on Enter. ``title`` has a {} for the trophy's name. True when
        the prompt opened (the caller stops)."""
        import kitchen
        if not kitchen.is_raw_trophy(item):
            return False
        name = self._bare_name(item)
        self._ask(title.replace('{}', name, 1), kitchen.trophy_warning_lines(item),
                  [('N', "Keep It", "Cook it later, for its feast.", on_no),
                   ('Y', yes_name, yes_text, on_yes)],
                  on_cancel=on_no, esc='keep it')
        return True

    def _eat_now(self, item):
        """Eat ``item`` from the pack (the Z menu's choice), one turn."""
        self.state = STATE_PLAYER
        if not self._gate('eat', item=item):
            return
        self.player.remove_from_inventory(item)
        if isinstance(item, Food):
            messages = eat_food(self.player, item)
            mtype = 'success' if self.player.sp > 0 else 'warning'
            for msg in messages:
                self.add_message(msg, mtype)
        else:
            messages = eat_raw(self.player, item)
            mtype = 'success' if self.player.sp > 0 else 'warning'
            for msg in messages:
                self.add_message(msg, mtype)
        self._advance_turn()

    # ------------------------------------------------------------------
    # Generic paged menu helpers
    # ------------------------------------------------------------------

    def _paged_menu_input(self, key, items) -> int | None:
        """Handle a-z selection within items. Returns index or None."""
        idx = self._AZ_KEYS.get(key)
        if idx is not None and idx < len(items):
            return idx
        return None

    # ------------------------------------------------------------------
    # Quaff menu  (Q key)
    # ------------------------------------------------------------------

    def _open_quaff_menu(self):
        self.quaff_menu_items = [
            i for i in self.player.inventory if isinstance(i, Potion)
        ]
        if not self.quaff_menu_items:
            self.add_message("You have no potions to quaff.", 'info')
            return
        # The picker also serves Shift+C's coatings (game_arsenal): this
        # opening is the drink.
        self._quaff_mode = 'quaff'
        self._quaff_sel = 0
        self.state = STATE_QUAFF_MENU

    def _drink_fafnirs_blood(self):
        """Sigurd tasted the dragon's blood and understood the birds.

        Drinking starts an animal chain (up to five, getting harder). Each
        answer is one more thing the birds manage to tell you; see
        food_system.apply_fafnirs_blood for what each step is worth. A
        chain of nothing is a burned mouth.
        """
        from game_states import STATE_QUIZ
        self.add_message(
            "You drink. It is like swallowing a coal. Overhead, birds begin to speak.",
            'info')
        self.quiz_title = "THE SPEECH OF BIRDS  --  ANIMAL"
        self.state = STATE_QUIZ

        def on_complete(result):
            from food_system import apply_fafnirs_blood
            chain = int(getattr(result, 'score', 0) or 0)
            for msg in apply_fafnirs_blood(self.player, chain):
                self.add_message(msg, 'success' if chain else 'danger')
            if chain >= 5:
                self._chron(
                    'discovery', "Drank dragon's blood. Understood every word the birds said.")
            elif chain >= 2:
                self._chron(
                    'discovery', "Drank dragon's blood. Birds spoke of a broken sword, a one-eyed god's stone, a throw.")
            elif chain == 1:
                self._chron(
                    'discovery', "Drank dragon's blood and it mended me. Could not follow the birds.")
            else:
                self._chron(
                    'discovery', "Drank dragon's blood and burned my mouth for nothing.")
            self.state = STATE_PLAYER
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='escalator_chain',
            subject='animal',
            tier=2,
            callback=on_complete,
            max_chain=5,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds('animal'),
            base_seconds=self.player.get_quiz_timer('animal'),
        )

    def _drink_quiz_draught(self, item):
        """The Draught of Mimir's Well (D8; data/items/potion.json 'quiz').

        Brandon: "No WIS purchase, possible rare shop appearance?" Gold can
        buy the flask, never the wisdom: a permanent stat costs a quiz. One
        question at the draught's tier (philosophy or theology); right, the
        stat rises for good; wrong, the water runs through and is wasted.
        The flask is already out of the pack (drunk either way)."""
        import random as _r
        from game_states import STATE_QUIZ
        q = dict(getattr(item, 'quiz', None) or {})
        subjects = [s for s in (q.get('subjects') or ['philosophy']) if s]
        subject = _r.choice(subjects)
        tier = max(1, min(5, int(q.get('tier', 4) or 4)))
        threshold = max(1, int(q.get('threshold', 1) or 1))
        stat = str(q.get('stat', 'WIS'))
        amount = int(q.get('amount', 1) or 1)
        name = self._bare_name(item)
        self.player.known_item_ids.add(item.id)
        self.add_message(
            f"You drink the {name}. It is cold as a mountain spring, and it waits for you to think.",
            'info')
        self.quiz_title = f"MIMIR'S WELL  --  {subject.upper()}"
        self.state = STATE_QUIZ

        def on_complete(result):
            passed = bool(getattr(result, 'success', False)) or \
                int(getattr(result, 'score', 0) or 0) >= threshold
            if passed:
                self.player.apply_stat_bonus(stat, amount)
                self.add_message(
                    f"The water stays. Something in you deepens, for good. "
                    f"(+{amount} {stat})", 'success')
                self._chron('discovery', "Drank from Mimir's well and understood. It cost a fortune.")
            else:
                self.add_message(
                    "The water runs straight through you and is gone. "
                    "The draught is wasted.", 'danger')
                self._chron('discovery', "Paid a fortune at Mimir's well and could not hold the water.")
            self.state = STATE_PLAYER
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='threshold',
            subject=subject,
            tier=tier,
            callback=on_complete,
            threshold=threshold,
            total_qs=threshold,
            wisdom=self.player.WIS,
            timer_modifier=self.player.get_quiz_timer_modifier(),
            extra_seconds=self.player.get_quiz_extra_seconds(subject),
            base_seconds=self.player.get_quiz_timer(subject),
        )

    def _quaff_menu_input(self, key: int):
        if key in self._MENU_CURSOR_KEYS:
            self._quaff_sel = self._move_menu_cursor(
                getattr(self, '_quaff_sel', 0), key, len(self.quaff_menu_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_quaff_sel', 0)
        else:
            idx = self._paged_menu_input(key, self.quaff_menu_items)
        if idx is None or idx >= len(self.quaff_menu_items):
            return
        if getattr(self, '_quaff_mode', 'quaff') == 'coat':
            # Shift+C: a coating onto the weapon in the hand (game_arsenal).
            self._apply_item(self.quaff_menu_items[idx])
            return
        self.state = STATE_PLAYER
        if not self._gate('drink', item=self.quaff_menu_items[idx]):
            return
        item = self.quaff_menu_items[idx]
        self.player.remove_from_inventory(item)

        # A draught that asks a question before it works (the Draught of
        # Mimir's Well): the quiz decides, the draught is gone either way.
        if getattr(item, 'quiz', None):
            self._drink_quiz_draught(item)
            return

        # Fafnir's Blood asks its own question before it does anything.
        if getattr(item, 'effect', '') == 'fafnirs_blood':
            item.identified = True
            self.player.known_item_ids.add(item.id)
            self._drink_fafnirs_blood()
            return

        from food_system import drink_potion
        item.identified = True
        self.player.known_item_ids.add(item.id)
        messages = drink_potion(self.player, item)
        # Binary-potion blessing may leave a dose behind -> undo the
        # consume. A stack was only decremented (item still in inventory), so
        # bump its count back; a singleton was removed, so re-add the object.
        # (Calling add_to_inventory on a still-held stack would alias it twice.)
        if '_preserve' in messages:
            messages.remove('_preserve')
            if item in self.player.inventory:
                item.count = getattr(item, 'count', 1) + 1
            elif not self.player.add_to_inventory(item):
                # It was in the pack a moment ago: the saved dose goes back
                # whatever the load (it was lost when over the limit).
                self.player.inventory.append(item)
        _qs_pot = getattr(self, 'quirk_system', None)
        if _qs_pot:
            _qs_pot.on_potion_drunk()

        # Handle special signal: gain_level
        if '_gain_level' in messages:
            messages.remove('_gain_level')
            from boss_levels import is_side_floor as _side
            if _side(self.dungeon_level):
                # "One floor up" from the Cow Level (numbered 999) was floor
                # 998, an empty generated dungeon. Leave the side floor instead.
                self._leave_side_floor()
            elif self.dungeon_level > 1:
                self._change_level(self.dungeon_level - 1, enter_from_top=False, via='potion')
                self.add_message("The potion propels you upward!", 'success')
            else:
                self.add_message("The potion shimmers -- but you're already on the first floor.", 'info')
        # Handle teleport signal
        if '_teleport' in messages:
            messages.remove('_teleport')
            self._teleport_player()
            self.add_message("The world lurches -- you're somewhere else!", 'warning')
        # The Fern-Flower Tincture: where the floor's treasure lies (game_wards.py)
        if '_treasure_sight' in messages:
            messages.remove('_treasure_sight')
            self._treasure_sight()

        is_good = item.effect in self._BENEFICIAL_EFFECTS
        for msg in messages:
            self.add_message(msg, 'success' if is_good else 'danger')
        self._advance_turn()

    # ------------------------------------------------------------------
    # Throw menu  (T key)
    # ------------------------------------------------------------------

    def _open_throw_menu(self):
        """Open menu to select a potion, a flask thrown for its damage (oil,
        holy water, acid: coatings.py), a throwable weapon, or one of the Soul
        Spheres (any of the six, bound or not). A potion that may not be
        thrown (the Draught of Mimir's Well: items.can_be_thrown) is not
        offered."""
        from items import can_be_thrown
        import coatings as _coatings
        potions = [i for i in self.player.inventory
                   if isinstance(i, Potion) and can_be_thrown(i)]
        # Flasks thrown for their damage (coatings.py): oil, holy water, acid
        # (and the holy water foraged at an altar).
        flasks = [i for i in self.player.inventory
                  if not isinstance(i, (Potion, Weapon)) and _coatings.throw_spec(i) is not None]
        weapons = [
            i for i in self.player.inventory
            if isinstance(i, Weapon) and self._is_throwable_weapon(i)
            and i is not self.player.weapon and i is not self.player.ranged_weapon
        ]
        from pet_system import is_soul_sphere
        spheres = [i for i in self.player.inventory
                   if isinstance(i, Artifact)
                   and (is_soul_sphere(i) or i.id == 'unusual_soul_sphere')]
        self.throw_menu_items = potions + flasks + weapons + spheres
        if not self.throw_menu_items:
            self.add_message("You have nothing to throw.", 'info')
            return
        self._throw_tab = 0
        self._throw_sel = 0
        for i, (_, filt) in enumerate(self._THROW_TABS):
            if any(filt(item) for item in self.throw_menu_items):
                self._throw_tab = i
                break
        self.state = STATE_THROW_MENU

    def _get_throw_tab_items(self):
        _, filt = self._THROW_TABS[self._throw_tab]
        return [i for i in self.throw_menu_items if filt(i)]

    def _throw_menu_input(self, key: int):
        if key == pygame.K_LEFT:
            self._throw_tab = self._cycle_tab(self._throw_tab, -1, len(self._THROW_TABS),
                lambda t: any(self._THROW_TABS[t][1](i) for i in self.throw_menu_items))
            self._throw_sel = 0
            return
        if key == pygame.K_RIGHT:
            self._throw_tab = self._cycle_tab(self._throw_tab, 1, len(self._THROW_TABS),
                lambda t: any(self._THROW_TABS[t][1](i) for i in self.throw_menu_items))
            self._throw_sel = 0
            return
        tab_items = self._get_throw_tab_items()
        if key in self._MENU_CURSOR_KEYS:
            self._throw_sel = self._move_menu_cursor(
                getattr(self, '_throw_sel', 0), key, len(tab_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_throw_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(tab_items):
            return
        potion = tab_items[idx]
        self.state = STATE_PLAYER
        self._open_throw_targeting(potion)

    # ------------------------------------------------------------------
    # Equip menu  (w/W key -- geography quiz)
    # ------------------------------------------------------------------

    def _open_equip_menu(self):
        from items import ARMOR_SLOTS
        self.equip_menu_items = [
            i for i in self.player.inventory
            if isinstance(i, (Weapon, Armor, Shield, Accessory))
            and getattr(i, 'slot', '') != 'none'  # exclude carry-only items
        ]
        # Collect currently equipped items for the unequip section
        self.equip_menu_equipped = []
        if self.player.weapon:
            self.equip_menu_equipped.append(('weapon', self.player.weapon))
        if self.player.ranged_weapon:
            self.equip_menu_equipped.append(('ranged_weapon', self.player.ranged_weapon))
        if self.player.shield:
            self.equip_menu_equipped.append(('shield', self.player.shield))
        for slot_name, slot_item in zip(ARMOR_SLOTS, self.player.armor_slots):
            if slot_item:
                self.equip_menu_equipped.append((slot_name, slot_item))
        for idx, acc_item in enumerate(self.player.accessory_slots):
            if acc_item is not None:
                self.equip_menu_equipped.append((f'accessory_{idx}', acc_item))
        if self.player.amulet_slot:
            self.equip_menu_equipped.append(('amulet', self.player.amulet_slot))
        if getattr(self.player, 'belt_slot', None):
            self.equip_menu_equipped.append(('belt', self.player.belt_slot))
        if not self.equip_menu_items and not self.equip_menu_equipped:
            self.add_message("Nothing to equip or unequip.", 'info')
            return
        self._menu_tab = 0
        # Auto-select first tab with items
        for i, (_, filt) in enumerate(self._EQUIP_TABS):
            if filt is None:
                if self.equip_menu_equipped:
                    self._menu_tab = i
                    break
            elif any(filt(item) for item in self.equip_menu_items):
                self._menu_tab = i
                break
        self.state = STATE_EQUIP_MENU
        self._equip_sel = 0

    def _get_equip_tab_items(self):
        """Return items for the current equip tab."""
        label, filt = self._EQUIP_TABS[self._menu_tab]
        if filt is None:
            return None  # unequip tab
        return [i for i in self.equip_menu_items if filt(i)]

    def _equip_menu_input(self, key: int):
        # Left/Right: switch tabs
        if key == pygame.K_LEFT:
            def _eq_has(t):
                _, filt = self._EQUIP_TABS[t]
                if filt is None:
                    return bool(self.equip_menu_equipped)
                return any(filt(i) for i in self.equip_menu_items)
            self._menu_tab = self._cycle_tab(self._menu_tab, -1, len(self._EQUIP_TABS), _eq_has)
            self._equip_sel = 0
            return
        if key == pygame.K_RIGHT:
            def _eq_has(t):
                _, filt = self._EQUIP_TABS[t]
                if filt is None:
                    return bool(self.equip_menu_equipped)
                return any(filt(i) for i in self.equip_menu_items)
            self._menu_tab = self._cycle_tab(self._menu_tab, 1, len(self._EQUIP_TABS), _eq_has)
            self._equip_sel = 0
            return

        tab_items = self._get_equip_tab_items()
        display_items = self.equip_menu_equipped if tab_items is None else tab_items
        if key in self._MENU_CURSOR_KEYS:
            self._equip_sel = self._move_menu_cursor(
                getattr(self, '_equip_sel', 0), key, len(display_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_equip_sel', 0)
        else:
            # a-z keys: select from current tab
            idx = self._AZ_KEYS.get(key)
        if idx is None:
            return

        if tab_items is not None:
            if idx < len(tab_items):
                self.state = STATE_PLAYER
                self._equip_item(tab_items[idx])
        else:
            if idx < len(self.equip_menu_equipped):
                self.state = STATE_PLAYER
                slot_name, slot_item = self.equip_menu_equipped[idx]
                self._unequip_slot(slot_name, slot_item)

    # ------------------------------------------------------------------
    # Kit comparison panel  (K key -- compare, then equip / drop in place)
    # ------------------------------------------------------------------
    #
    # The Kit panel shows the player's items + items on the current tile
    # in a tabbed table. It deliberately reveals only what the player has
    # earned: hidden columns show '?' until the relevant id_level is reached
    # (id_level 2 -> BUC, 3 -> stats, 4 -> lore/special). No recommendations.
    # The selected item can be acted on with the keys shared with the
    # character sheet (E equip/unequip, D drop, I identify, X lore); see
    # item_actions.py. Every action uses the map command's own path.

    _KIT_TABS = [
        ('Weapons',     'weapons'),
        ('Armor',       'armor'),
        ('Off Hand',    'shields'),          # a shield, a standard or a light
        ('Accessories', 'accessories'),
        ('Consumables', 'consumables'),
        ('Valuables',   'valuables'),
        ('Spells',      'spells'),
    ]

    def _kit_visible_level(self, item) -> int:
        """Return the highest id_level the player has 'earned' for this item.

          - this copy identified, or its KIND known -> level 5: everything
            visible, blessing and enchantment included (one identification
            knows every copy, Brandon 2026-10-18: items.is_fully_known)
          - otherwise nothing (0).
        Pure helper; no side effects.

        A stored id_level of 1-4 alone is NOT knowledge: ``item.identified =
        True`` (about forty scripted grants) writes 4 without identifying
        the item, and the dossier then showed the aura, effect and lore of
        a thing still named by its appearance. What the player knows is
        what the NAME says (hud_context.item_display_name).
        """
        base = int(getattr(item, 'id_level', 0) or 0)
        if str(getattr(item, 'item_class', '')) == 'corpse':
            return base
        if not hasattr(item, 'id_level'):
            return base
        from items import is_fully_known
        return 5 if is_fully_known(item, getattr(self, 'player', None)) else 0

    def _kit_collect_items(self):
        """Return list of (source_label, item) for everything the panel might show.

        Source labels: 'equip' (currently equipped), 'back' (the weapon At
        Your Back, which is carried in the pack), 'pack' (in inventory),
        'floor' (on the current tile). Currently-equipped items are emitted
        only once (not duplicated as 'pack').
        """
        out: list[tuple[str, object]] = []
        equipped_ids = set()

        def _push_equipped(item):
            if item is None:
                return
            out.append(('equip', item))
            equipped_ids.add(id(item))

        _push_equipped(self.player.weapon)
        _push_equipped(self.player.ranged_weapon)
        _push_equipped(self.player.shield)
        for slot_item in self.player.armor_slots:
            _push_equipped(slot_item)
        for acc in self.player.accessory_slots:
            _push_equipped(acc)
        _push_equipped(self.player.amulet_slot)
        _push_equipped(getattr(self.player, 'belt_slot', None))

        readied = self.player.readied_weapon
        for it in self.player.inventory:
            if id(it) in equipped_ids:
                continue
            out.append(('back' if it is readied else 'pack', it))

        px, py = self.player.x, self.player.y
        for it in getattr(self, 'ground_items', []):
            if getattr(it, 'x', None) == px and getattr(it, 'y', None) == py:
                if id(it) in equipped_ids:
                    continue
                out.append(('floor', it))

        # The weapon At Your Back while it is away (dropped, thrown, stolen):
        # remembered, "(not carried)". On this tile it is a floor row.
        _away = getattr(self, '_readied_away', None)
        gone = _away() if callable(_away) else None
        if gone is not None and all(it is not gone for _s, it in out):
            out.append(('away', gone))

        return out

    def _kit_filter_for_tab(self, all_rows, tab_idx: int):
        """Return rows that belong to the given tab index."""
        from items import (Weapon, Armor, Shield, Accessory,
                           Potion, Flask, Scroll, Spellbook, Food, Ingredient, Corpse)
        slug = self._KIT_TABS[tab_idx][1]
        if slug == 'spells':
            return []  # spells are handled by _kit_collect_spells
        type_for_slug = {
            'weapons':     Weapon,
            'armor':       Armor,
            'shields':     Shield,
            'accessories': Accessory,
            'consumables': (Potion, Flask, Scroll, Spellbook, Food, Ingredient, Corpse),
        }
        if slug == 'valuables':
            # Gems, jewellery, old coins and art: treasure (treasure.py).
            from treasure import is_treasure
            return [(src, it) for src, it in all_rows if is_treasure(it)]
        cls = type_for_slug.get(slug)
        if cls is None:
            return []
        if slug == 'consumables':
            # A Soul Sphere is used up when thrown: it sits with the other
            # things that are spent (any of the six, bound or not).
            from pet_system import is_soul_sphere
            return [(src, it) for src, it in all_rows
                    if isinstance(it, cls) or is_soul_sphere(it)]
        return [(src, it) for src, it in all_rows if isinstance(it, cls)]

    def _kit_collect_spells(self):
        """Return rows for spells the player has learned.

        Each entry: {'spell_id', 'name', 'mp_cost', 'quiz_tier', 'desc'}.
        Pulled from spells.LEARNABLE_SPELLS keyed by player.known_spells (dict
        spell_id -> stored mp_cost which may differ from the base after
        discounts).
        """
        from spells import LEARNABLE_SPELLS
        known = getattr(self.player, 'known_spells', {}) or {}
        # What a cast really charges (Player.spell_mp_cost: a Ring of
        # Wizardry's cut, metal body armour's tax), as the spell menu shows
        # it; the stored base alone said 6 in plate that charged 12.
        _cost = getattr(self.player, 'spell_mp_cost', None)
        out = []
        for sid, stored_mp in known.items():
            sd = LEARNABLE_SPELLS.get(sid, {})
            mp = int(stored_mp) if isinstance(stored_mp, (int, float)) else sd.get('mp_cost', '?')
            if callable(_cost) and isinstance(mp, int):
                mp = int(_cost(mp))
            out.append({
                'spell_id': sid,
                'name':     sd.get('name', sid),
                'mp_cost':  mp,
                'quiz_tier': int(sd.get('quiz_tier', 0)),
                'desc':     sd.get('desc', ''),
            })
        out.sort(key=lambda r: (r['quiz_tier'], r['name']))
        return out

    def _open_kit_panel(self):
        """Open the Kit (compare) panel."""
        self._kit_tab = 0
        self._kit_scroll = 0
        self._kit_sel = 0
        self._item_feedback = []
        self.state = STATE_KIT

    def _kit_selected(self):
        """(source, item) of the selected Kit row, or (None, None) on the
        Spells tab or an empty tab. Rows are in the order the panel draws."""
        slug = self._KIT_TABS[getattr(self, '_kit_tab', 0)][1]
        if slug == 'spells':
            return None, None
        rows = self._kit_rows_for_slug(slug)
        if not rows:
            return None, None
        sel = max(0, min(getattr(self, '_kit_sel', 0), len(rows) - 1))
        return rows[sel]

    def _kit_actions(self):
        """The item actions on offer for the selected Kit row."""
        src, item = self._kit_selected()
        if item is None:
            return []
        return self._item_actions(item, src)

    def _kit_return_ctx(self) -> dict:
        return {'screen': 'kit', 'tab': getattr(self, '_kit_tab', 0),
                'sel': getattr(self, '_kit_sel', 0)}

    def _kit_restore(self, ctx: dict) -> None:
        """Back on the Kit after an action: the same tab, the same item
        selected wherever it now is (pack, worn, floor), else the nearest
        row."""
        self._kit_tab = ctx.get('tab', 0)
        slug = self._KIT_TABS[self._kit_tab][1]
        rows = [] if slug == 'spells' else self._kit_rows_for_slug(slug)
        item = ctx.get('item')
        idx = next((i for i, (_s, it) in enumerate(rows) if it is item), None)
        if idx is None:
            idx = ctx.get('sel', 0)
        self._kit_sel = max(0, min(idx, max(0, len(rows) - 1)))
        self.state = STATE_KIT

    _KIT_ACTION_KEYS = {
        pygame.K_e: 'equip',
        pygame.K_r: 'ready',
        pygame.K_a: 'apply',
        pygame.K_d: 'drop',
        pygame.K_i: 'identify',
        pygame.K_x: 'lore',
    }

    def _kit_input(self, key: int):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        if key in self._KIT_ACTION_KEYS:
            _src, item = self._kit_selected()
            if item is not None:
                self._item_action_run(self._KIT_ACTION_KEYS[key], item,
                                      self._kit_return_ctx())
            return
        # Shift+Up / Shift+Down scroll the Selected Comparison pane (the
        # mouse wheel too: game_input); anything that moves the selection
        # starts the new item's card at its top.
        try:
            _shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        except pygame.error:
            _shift = False
        if _shift and key in (pygame.K_UP, pygame.K_DOWN):
            step = int(getattr(self, '_kit_detail_step', 3))      # three, or what the pane holds
            if key == pygame.K_UP:
                step = -step
            self._kit_detail_scroll = max(0, int(getattr(self, '_kit_detail_scroll', 0) or 0) + step)
            return
        if key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_PAGEUP,
                   pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END):
            self._kit_detail_scroll = 0
        n_tabs = len(self._KIT_TABS)
        if key == pygame.K_LEFT:
            self._kit_tab = (self._kit_tab - 1) % n_tabs
            self._kit_scroll = 0
            self._kit_sel = 0
            return
        if key == pygame.K_RIGHT:
            self._kit_tab = (self._kit_tab + 1) % n_tabs
            self._kit_scroll = 0
            self._kit_sel = 0
            return
        active = getattr(self, '_kit_tab', 0)
        slug = self._KIT_TABS[active][1]
        if slug == 'spells':
            total = len(self._kit_collect_spells())
        else:
            total = len(self._kit_filter_for_tab(
                self._kit_collect_items(), active))
        cur = max(0, min(getattr(self, '_kit_sel', 0), max(0, total - 1)))
        if key == pygame.K_UP:
            self._kit_sel = max(0, cur - 1)
            return
        if key == pygame.K_DOWN:
            self._kit_sel = min(max(0, total - 1), cur + 1)
            return
        if key == pygame.K_PAGEUP:
            self._kit_sel = max(0, cur - 6)
            return
        if key == pygame.K_PAGEDOWN:
            self._kit_sel = min(max(0, total - 1), cur + 6)
            return
        if key == pygame.K_HOME:
            self._kit_sel = 0
            return
        if key == pygame.K_END:
            self._kit_sel = max(0, total - 1)
            return

    # ------------------------------------------------------------------
    # Discoveries panel  (J key -- player-growth record, read-only)
    # ------------------------------------------------------------------
    #
    # Tracks what the player has done, never what's left. No spoilers.
    # Implementation lives below alongside the Kit panel (the Kit also acts
    # on items now; Discoveries stays read-only).

    def _open_discoveries(self):
        self._disc_scroll = 0
        self._disc_sel = 0
        self.state = STATE_DISCOVERIES

    def _discoveries_input(self, key: int):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        sections = self._discoveries_sections() if hasattr(self, '_discoveries_sections') else []
        total = len(sections)
        cur = max(0, min(getattr(self, '_disc_sel', 0), max(0, total - 1)))
        if key == pygame.K_UP:
            self._disc_sel = max(0, cur - 1)
            self._disc_scroll = 0
            return
        if key == pygame.K_DOWN:
            self._disc_sel = min(max(0, total - 1), cur + 1)
            self._disc_scroll = 0
            return
        if key == pygame.K_PAGEUP:
            self._disc_scroll = max(0, self._disc_scroll - 8)
            return
        if key == pygame.K_PAGEDOWN:
            self._disc_scroll += 8
            return
        if key == pygame.K_HOME:
            self._disc_sel = 0
            self._disc_scroll = 0
            return
        if key == pygame.K_END:
            self._disc_sel = max(0, total - 1)
            self._disc_scroll = 0
            return

    # ------------------------------------------------------------------
    # Wand menu  (u key -- science quiz)
    # ------------------------------------------------------------------

    def _open_wand_menu(self):
        self.wand_menu_items = [
            i for i in self.player.inventory if isinstance(i, Wand)
        ]
        if not self.wand_menu_items:
            self.add_message("You have no wands to use.", 'info')
            return
        self._wand_sel = 0
        self.state = STATE_WAND_MENU

    def _wand_menu_input(self, key: int):
        if key in self._MENU_CURSOR_KEYS:
            self._wand_sel = self._move_menu_cursor(
                getattr(self, '_wand_sel', 0), key, len(self.wand_menu_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_wand_sel', 0)
        else:
            idx = self._paged_menu_input(key, self.wand_menu_items)
        if idx is None or idx >= len(self.wand_menu_items):
            return
        self.state = STATE_PLAYER
        self._invoke_wand(self.wand_menu_items[idx])

    # ------------------------------------------------------------------
    # Spell menu  (M key)
    # ------------------------------------------------------------------

    def _open_spell_menu(self):
        """Known spells in groups by what they do (spell_groups.py), each on
        the letter it has kept since it was learned, the cursor on the spell
        last cast (M then Enter casts it again)."""
        if self.player.has_effect('silenced'):
            self.add_message("You are silenced and cannot cast spells!", 'warning')
            return
        if not self.player.known_spells:
            self.add_message("You have not learned any spells.", 'warning')
            return
        import spell_groups
        spell_groups.sync_letters(self.player)
        self.spell_menu_items = spell_groups.ordered(list(self.player.known_spells.keys()))
        last = getattr(self.player, 'last_spell_cast', None)
        self._spell_sel = (self.spell_menu_items.index(last)
                           if last in self.spell_menu_items else 0)
        self.state = STATE_SPELL_MENU

    def _spell_menu_input(self, key: int):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        if key in self._MENU_CURSOR_KEYS:
            self._spell_sel = self._move_menu_cursor(
                getattr(self, '_spell_sel', 0), key, len(self.spell_menu_items))
            return
        if key == pygame.K_TAB:
            # Tab: the first spell of the next group (Shift+Tab: the one before).
            import picker_rows
            import spell_groups
            rows = [{'group': spell_groups.group_of(s)} for s in self.spell_menu_items]
            self._spell_sel = picker_rows.next_group(
                rows, getattr(self, '_spell_sel', 0), -1 if shift else 1)
            return
        idx = None
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_spell_sel', 0)
        else:
            import spell_groups
            letter = spell_groups.letter_for_key(key, shift)
            if letter is not None:
                letters = getattr(self.player, 'spell_letters', None) or {}
                for i, sid in enumerate(self.spell_menu_items):
                    if letters.get(sid) == letter:
                        idx = i
                        break
        if idx is None or idx >= len(self.spell_menu_items):
            return
        self._spell_sel = idx
        self._invoke_spell(self.spell_menu_items[idx])

    # ------------------------------------------------------------------
    # Scroll/Spellbook menu  (r key -- grammar quiz)
    # ------------------------------------------------------------------

    def _open_scroll_menu(self):
        if self.player.has_effect('silenced'):
            self.add_message("You are silenced and cannot read!", 'warning')
            return
        self.scroll_menu_items = [
            i for i in self.player.inventory if isinstance(i, (Scroll, Spellbook))
        ]
        if not self.scroll_menu_items:
            self.add_message("You have no scrolls or spellbooks to read.", 'info')
            return
        self._scroll_tab = 0
        self._scroll_sel = 0
        for i, (_, filt) in enumerate(self._SCROLL_TABS):
            if any(filt(item) for item in self.scroll_menu_items):
                self._scroll_tab = i
                break
        self.state = STATE_SCROLL_MENU

    def _get_scroll_tab_items(self):
        _, filt = self._SCROLL_TABS[self._scroll_tab]
        return [i for i in self.scroll_menu_items if filt(i)]

    def _scroll_menu_input(self, key: int):
        if key == pygame.K_LEFT:
            self._scroll_tab = self._cycle_tab(self._scroll_tab, -1, len(self._SCROLL_TABS),
                lambda t: any(self._SCROLL_TABS[t][1](i) for i in self.scroll_menu_items))
            self._scroll_sel = 0
            return
        if key == pygame.K_RIGHT:
            self._scroll_tab = self._cycle_tab(self._scroll_tab, 1, len(self._SCROLL_TABS),
                lambda t: any(self._SCROLL_TABS[t][1](i) for i in self.scroll_menu_items))
            self._scroll_sel = 0
            return
        tab_items = self._get_scroll_tab_items()
        if key in self._MENU_CURSOR_KEYS:
            self._scroll_sel = self._move_menu_cursor(
                getattr(self, '_scroll_sel', 0), key, len(tab_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_scroll_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(tab_items):
            return
        self.state = STATE_PLAYER
        item = tab_items[idx]
        if isinstance(item, Spellbook):
            self._learn_from_spellbook(item)
        else:
            self._read_scroll(item)

    # ------------------------------------------------------------------
    # Identify menu  (I key -- philosophy quiz)
    # ------------------------------------------------------------------

    def _open_identify_menu(self):
        # Require the Philosopher's Shard in inventory — UNLESS the player has
        # the Plato passive (Form of Ideas — perceives items via their ideal forms).
        plato_pass = 'plato_no_shard' in getattr(self.player, 'hero_passives', set())
        if not plato_pass:
            has_shard = any(
                getattr(i, 'id', '') == 'philosophers_shard'
                for i in self.player.inventory
            )
            if not has_shard:
                self.add_message("You need the Philosopher's Shard to identify items.", 'warning')
                return
        # Listed while there is something left to learn about the copy: a
        # known KIND fully identifies every copy, blessing included, so it
        # is never offered (MagicMixin._needs_identify).
        _needs_identify = self._needs_identify

        inv_items = [i for i in self.player.inventory if _needs_identify(i)]
        # Ground items at player's tile — EXCLUDE corpses so they don't get
        # double-listed (once as ground, once as corpse). Corpses get their
        # own section below.
        ground_items = [
            i for i in self.ground_items
            if i.x == self.player.x and i.y == self.player.y
               and not isinstance(i, Corpse)
               and _needs_identify(i)
        ]
        # Corpses on the current tile that haven't been studied yet.
        # Flatten into ground_entries — no separate "CORPSES" section per
        # 2026-05-20 playtest feedback (felt redundant alongside "ON THE GROUND").
        # A corpse of a kind the hero has studied is known, whatever its own
        # id_level says (items.corpse_is_known: one study knows the kind), so
        # it never asks again.
        from items import corpse_is_known
        corpses = [
            i for i in self.ground_items
            if i.x == self.player.x and i.y == self.player.y
               and isinstance(i, Corpse)
               and not corpse_is_known(self.player, i)
        ]
        # A corpse carried in the pack is studied the same way (it used to
        # be listed nowhere: _needs_identify leaves corpses out).
        carried_corpses = [i for i in self.player.inventory
                           if isinstance(i, Corpse) and not corpse_is_known(self.player, i)]
        # Store as (item, is_ground, is_corpse) tuples.
        # Corpses now flagged is_ground=True so they share the ON THE GROUND
        # section with regular items.
        self.identify_menu_items = (
            [(i, False, False) for i in inv_items]
            + [(i, False, True)  for i in carried_corpses]
            + [(i, True,  False) for i in ground_items]
            + [(i, True,  True)  for i in corpses]
        )
        if not self.identify_menu_items:
            self.add_message("Nothing here to identify or examine.", 'info')
            return
        self._identify_sel = 0
        self.state = STATE_IDENTIFY_MENU

    def _identify_menu_input(self, key: int):
        """Pick an item to identify — go straight to the one-question
        philosophy quiz at the item's id_tier.

        Quick-BUC peeking is now a passive altar drop-reveal
        (v2.13.0 game_divine._altar_drop_reveal), not a quiz.

        SCROLL-OF-IDENTIFY MODE: when `_scroll_identify_pending` is set, the
        menu was opened by a successful Scroll of Identify read; on select,
        the item is fully identified directly (no philosophy quiz).
        ESC in this mode wastes the scroll's revelation.
        """
        # Handle ESC in scroll-pending mode: scroll already consumed, just
        # close and advance the turn.
        if key == pygame.K_ESCAPE and getattr(self, '_scroll_identify_pending', False):
            self._scroll_identify_pending = False
            self.state = STATE_PLAYER
            self.add_message(
                "The scroll's revelation fades, unfocused — you chose nothing.",
                'warning')
            self._advance_turn()
            return
        if key in self._MENU_CURSOR_KEYS:
            self._identify_sel = self._move_menu_cursor(
                getattr(self, '_identify_sel', 0), key, len(self.identify_menu_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_identify_sel', 0)
        else:
            idx = self._paged_menu_input(key, self.identify_menu_items)
        if idx is None or idx >= len(self.identify_menu_items):
            return
        item, is_ground, is_corpse = self.identify_menu_items[idx]
        self.state = STATE_PLAYER
        # Scroll-of-Identify path: bypass the philosophy quiz entirely.
        if getattr(self, '_scroll_identify_pending', False):
            self._scroll_identify_pending = False
            if is_corpse:
                # Corpses use the normal lore path — the scroll doesn't
                # short-circuit corpse identification. Fall through to
                # the regular handler.
                self._examine_corpse_direct(item)
            else:
                self._scroll_full_identify(item)
            self._advance_turn()
            return
        if is_corpse:
            self._examine_corpse_direct(item)
        else:
            self._identify_item(item)

    # ------------------------------------------------------------------
    # Drop menu  (d key)
    # ------------------------------------------------------------------

    def _open_drop_menu(self):
        items = []
        if getattr(self, 'player_gold', 0) > 0:
            items.append(self._GoldDropEntry())
        items += self.player.inventory[:]
        if not items:
            self.add_message("You have nothing to drop.", 'info')
            return
        self.drop_menu_items = items
        self._menu_tab = 0
        self._drop_scroll = 0
        self._drop_sel = 0
        self.state = STATE_DROP_MENU

    def _get_drop_tab_items(self):
        _, filt = self._DROP_TABS[self._menu_tab]
        if filt is None:
            return self.drop_menu_items
        return [i for i in self.drop_menu_items if filt(i)]

    def _drop_menu_input(self, key: int):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        if key == pygame.K_LEFT:
            def _dr_has(t):
                _, filt = self._DROP_TABS[t]
                return bool(self.drop_menu_items) if filt is None else any(filt(i) for i in self.drop_menu_items)
            self._menu_tab = self._cycle_tab(self._menu_tab, -1, len(self._DROP_TABS), _dr_has)
            self._drop_sel = 0
            self._drop_scroll = 0
            return
        if key == pygame.K_RIGHT:
            def _dr_has(t):
                _, filt = self._DROP_TABS[t]
                return bool(self.drop_menu_items) if filt is None else any(filt(i) for i in self.drop_menu_items)
            self._menu_tab = self._cycle_tab(self._menu_tab, 1, len(self._DROP_TABS), _dr_has)
            self._drop_sel = 0
            self._drop_scroll = 0
            return
        tab_items = self._get_drop_tab_items()
        if key in self._MENU_CURSOR_KEYS:
            self._drop_sel = self._move_menu_cursor(
                getattr(self, '_drop_sel', 0), key, len(tab_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_drop_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(tab_items):
            return
        item = tab_items[idx]
        if isinstance(item, self._GoldDropEntry):
            self.drop_gold_input = ''
            self.state = STATE_DROP_GOLD_INPUT
            return
        self.state = STATE_PLAYER
        self._do_drop_item(item)

    # ------------------------------------------------------------------
    # Examine menu  (E key -- inspect identified item)
    # ------------------------------------------------------------------

    def _open_examine_menu(self):
        """Open a list of all identified items in player inventory (and equipment)."""
        qs = getattr(self, 'quirk_system', None)
        if qs:
            qs.on_examine_used()
        items = []
        for item in self.player.inventory:
            if self._item_is_known(item):
                items.append(item)
        if self.player.weapon and self._item_is_known(self.player.weapon):
            if self.player.weapon not in items:
                items.append(self.player.weapon)
        if self.player.ranged_weapon and self._item_is_known(self.player.ranged_weapon):
            if self.player.ranged_weapon not in items:
                items.append(self.player.ranged_weapon)
        if self.player.shield and self._item_is_known(self.player.shield):
            if self.player.shield not in items:
                items.append(self.player.shield)
        for slot_item in self.player.armor_slots:
            if slot_item and self._item_is_known(slot_item):
                if slot_item not in items:
                    items.append(slot_item)
        for acc in self.player.accessory_slots:
            if acc and self._item_is_known(acc):
                if acc not in items:
                    items.append(acc)

        if not items:
            self.add_message("You have no identified items to examine.", 'info')
            return
        self.examine_menu_items = items
        self._examine_tab = 0
        self._examine_sel = 0
        # Auto-select first tab with items
        for i, (_, filt) in enumerate(self._EXAMINE_TABS):
            if any(filt(item) for item in items):
                self._examine_tab = i
                break
        self.state = STATE_EXAMINE

    def _get_examine_tab_items(self):
        _, filt = self._EXAMINE_TABS[self._examine_tab]
        return [i for i in self.examine_menu_items if filt(i)]

    def _examine_menu_input(self, key: int):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        if key == pygame.K_LEFT:
            self._examine_tab = self._cycle_tab(self._examine_tab, -1, len(self._EXAMINE_TABS),
                lambda t: any(self._EXAMINE_TABS[t][1](i) for i in self.examine_menu_items))
            self._examine_sel = 0
            return
        if key == pygame.K_RIGHT:
            self._examine_tab = self._cycle_tab(self._examine_tab, 1, len(self._EXAMINE_TABS),
                lambda t: any(self._EXAMINE_TABS[t][1](i) for i in self.examine_menu_items))
            self._examine_sel = 0
            return
        tab_items = self._get_examine_tab_items()
        if key in self._MENU_CURSOR_KEYS:
            self._examine_sel = self._move_menu_cursor(
                getattr(self, '_examine_sel', 0), key, len(tab_items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_examine_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(tab_items):
            return
        self._lore_subject = tab_items[idx]
        self.state = STATE_LORE

    # ------------------------------------------------------------------
    # Power menu  (V key -- active quirk powers)
    # ------------------------------------------------------------------

    def _open_power_menu(self):
        from quirk_system import _ACTIVE_POWER_DEFS
        pl = self.player
        unlocked = getattr(pl, 'unlocked_quirks', set())
        power_uses = getattr(pl, 'power_uses', {})
        power_cds  = getattr(pl, 'power_cooldowns', {})
        powers = []
        for pid, pdef in _ACTIVE_POWER_DEFS.items():
            if pid not in unlocked:
                continue
            if pdef.get('uses', 0) > 0:
                remaining = power_uses.get(pid, 0)
                if remaining > 0:
                    powers.append((pid, pdef, remaining, 0))
            else:
                cd = power_cds.get(pid, 0)
                powers.append((pid, pdef, 0, cd))

        # Charmander Stuffie grants "Fire Breath" when carried
        if any(getattr(i, 'id', '') == 'charmander_stuffie' for i in pl.inventory):
            _fb_cd = power_cds.get('stuffie_fire_breath', 0)
            _fb_def = {
                'label': 'Fire Breath',
                'desc': 'The Stuffie glows and you breathe a cone of fire at all visible enemies.',
                'cooldown': 500, 'uses': 0,
            }
            powers.append(('stuffie_fire_breath', _fb_def, 0, _fb_cd))

        # Dreamspun Sketchbook grants "Manifest" when carried (its menu and
        # the drawing: game_manifest.py; the rules: sketch_manifest.py, data/manifest.json)
        if any(getattr(i, 'id', '') == 'dreamspun_sketchbook' for i in pl.inventory):
            import sketch_manifest as _manifest
            _sk_id = _manifest.power_id()
            _sk_cd = power_cds.get(_sk_id, 0)
            _sk_def = {
                'label': 'Manifest',
                'desc': 'Draw a creature you have studied, or one in view, as a short-lived ally.',
                'cooldown': _manifest.cooldown(), 'uses': 0,
            }
            powers.append((_sk_id, _sk_def, 0, _sk_cd))

        # Gleipnir grants "Bind Odinkiller" when carried
        if any(getattr(i, 'id', '') == 'gleipnir' for i in pl.inventory):
            _bind_def = {
                'label': 'Bind Odinkiller',
                'desc': ('Cast the ribbon over Fenrir from within 6 tiles: he is held for '
                         'three turns and his rage is gone. Each cast costs 1 permanent stat point.'),
                'cooldown': 0, 'uses': 0,
            }
            powers.append(('bind_odinkiller', _bind_def, 0, 0))

        # Elder Blood powers (Ciri build)
        if (self.secret_build or {}).get('_elder_blood'):
            _ELDER_POWERS = [
                ('elder_blink', {
                    'label': 'Blink',
                    'desc': 'Vanish and reappear somewhere else on the floor. The Elder Blood bends space.',
                    'cooldown': 8, 'uses': 0,
                }),
                ('elder_charge', {
                    'label': 'Charge',
                    'desc': 'Channel Elder Blood — next melee attack deals 3x damage.',
                    'cooldown': 12, 'uses': 0,
                }),
                ('elder_scream', {
                    'label': 'Scream',
                    'desc': 'Unleash the Elder Blood: every enemy in sight loses a share of its health.',
                    'cooldown': 20, 'uses': 0,
                }),
            ]
            for epid, epdef in _ELDER_POWERS:
                cd = power_cds.get(epid, 0)
                powers.append((epid, epdef, 0, cd))

        # Scales of Michael grants "Summon the Heavenly Host"
        if (any(getattr(i, 'id', '') == 'scales_of_michael' for i in pl.inventory)
                and not getattr(self, 'heavenly_host_active', False)):
            _scales_def = {
                'label': 'Summon the Heavenly Host',
                'desc': 'While active, for every locust Abaddon summons, an angel descends to oppose it.',
                'cooldown': 0, 'uses': 1,
            }
            powers.append(('summon_heavenly_host', _scales_def, 1, 0))

        # The horns of legend: each carried horn not yet sounded (horns.py,
        # game_horns.py), once a run
        powers.extend(self._horn_power_rows())
        # The Sceptre of Agamemnon in the hand: Call the Assembly, once a floor
        # (game_wards.py)
        powers.extend(self._sceptre_power_rows())

        # Hero specials (Phase 3B) — actives granted by the secret build,
        # always unlocked from game start. Show alongside quirk powers.
        for sp in getattr(pl, 'hero_specials', []) or []:
            _h_cd = pl.hero_special_cooldowns.get(sp['id'], 0)
            _h_def = {
                'label': sp['name'],
                'desc': sp.get('desc', ''),
                'cooldown': int(sp.get('cooldown', 250)),
                'uses': 0,
            }
            powers.append((sp['id'], _h_def, 0, _h_cd))

        # ----- Engine wave 6: armor-granted activated abilities -----
        # 7-League Boots: once-per-floor 7-tile dash.
        # Bug-bash fix (audit afdf): when spent, DON'T add to the menu at all
        # (rather than show a 0-uses entry that the dispatcher would mis-fire).
        for _arm in pl.armor_slots:
            if _arm and getattr(_arm, 'seven_league_step', False):
                if not getattr(pl, '_seven_league_used_this_floor', False):
                    powers.append(('armor_seven_league_step', {
                        'label': 'Seven-League Step',
                        'desc': 'Stride 7 tiles in your facing direction. Once per floor.',
                        'cooldown': 0,
                        'uses': 1,
                    }, 1, 0))
                break
        # Helm of Gilgamesh: once-per-floor gold bribe to skip a non-boss monster.
        for _arm in pl.armor_slots:
            if _arm and getattr(_arm, 'gold_offering', False):
                if not getattr(pl, '_gold_offering_used_this_floor', False):
                    powers.append(('armor_gold_offering', {
                        'label': 'Gilgamesh\'s Bribe',
                        'desc': 'Toss a purse of gold at a visible non-boss monster. It stands aside for a few turns. Once per floor.',
                        'cooldown': 0,
                        'uses': 1,
                    }, 1, 0))
                break

        # ----- Engine wave 6: charged accessories (Lyre of Orpheus, Hand of Glory) -----
        # Equipped + use_charged: True + charges > 0 → expose in power menu.
        for _acc in pl.equipped_accessories:
            if getattr(_acc, 'use_charged', False) and int(getattr(_acc, 'charges', 0) or 0) > 0:
                _aid = getattr(_acc, 'id', '')
                if _aid == 'lyre_of_orpheus':
                    _label = 'Play the Lyre'
                    _desc = ('Hold one visible enemy spellbound for 10 turns (a named foe for less). '
                             'Consumes 1 charge.')
                elif _aid == 'hand_of_glory':
                    _label = 'Light the Hand of Glory'
                    _turns = int(getattr(_acc, 'paralyze_duration', 4) or 4)     # as _activate_accessory_charge
                    _desc = (f'Paralyze one visible enemy for {_turns} turns (a named foe for less). '
                             'Consumes 1 charge.')
                else:
                    _label = getattr(_acc, 'name', _aid) or _aid
                    _desc = f'Use a charge ({_acc.charges}/{_acc.max_charges} left).'
                powers.append((f'acc_charge_{_aid}', {
                    'label': f'{_label} ({_acc.charges}/{_acc.max_charges})',
                    'desc': _desc,
                    'cooldown': 0,
                    'uses': int(_acc.charges),
                }, int(_acc.charges), 0))

        if not powers:
            self.add_message("No powers unlocked yet. Earn them through play.", 'info')
            return
        self._power_menu_list = powers
        self._power_sel = 0
        self.state = STATE_POWER_MENU

    def _power_menu_input(self, key: int):
        powers = getattr(self, '_power_menu_list', [])
        if key in self._MENU_CURSOR_KEYS:
            self._power_sel = self._move_menu_cursor(
                getattr(self, '_power_sel', 0), key, len(powers))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_power_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(self._power_menu_list):
            return
        self.state = STATE_PLAYER
        pid, pdef, uses_remaining, cooldown = self._power_menu_list[idx]
        if cooldown > 0:
            self.add_message(f"{pdef['label']} is cooling down ({quantity(cooldown, 'turn')}).", 'warning')
            return
        if pdef.get('uses', 0) > 0 and uses_remaining <= 0:
            self.add_message(f"{pdef['label']} has no uses remaining.", 'warning')
            return
        if not self._gate('power'):
            return
        if not self._activate_power(pid):
            self._advance_turn()

    # What Mind Fortress clears (the mind's ailments).
    _MIND_FORTRESS_CLEARS = frozenset({'confused', 'blinded', 'hallucinating', 'hallucinating_pot',
                                       'stunned', 'feared', 'charmed', 'forgetting'})

    def _power_idle_line(self, pid: str) -> str:
        """Why a quirk power would do nothing now, or '' (it would act)."""
        from status_effects import ailments_on
        pl = self.player
        if pid == 'mind_fortress' and not [e for e in ailments_on(pl)
                                           if e in self._MIND_FORTRESS_CLEARS]:
            return "Your mind is already clear."
        if pid == 'reality_anchor' and not ailments_on(pl):
            return "Nothing ails you."
        if pid in ('phoenix_rising', 'life_drain') and pl.hp >= pl.max_hp:
            return "You have no wounds to close."
        if pid in ('metabolic', 'iron_ration') and pl.sp >= pl.max_sp:
            return "Your stamina is already full."
        return ''

    def _activate_power(self, pid: str) -> bool:
        """Activate a power. Returns True if it defers turn advance (e.g. targeting)."""
        from quirk_system import _ACTIVE_POWER_DEFS
        pl = self.player

        # ----- Hero special branch (Phase 3B) -----
        # Hero special ids are prefixed 'hero_'. They open an AI escalator_chain
        # quiz; chain depth feeds tier_effects in hero_specials.resolve_active_special.
        if pid.startswith('hero_'):
            return self._activate_hero_special(pid)

        # ----- The horns of legend (game_horns.py): a HISTORY escalator chain -----
        import horns as _horns
        if _horns.is_horn_power(pid):
            return self._activate_horn(pid)
        if pid == 'sceptre_assembly':
            return self._activate_sceptre()

        # ----- Engine wave 6: armor-granted + accessory-charge branches -----
        if pid == 'armor_seven_league_step':
            return self._activate_seven_league_step()
        if pid == 'armor_gold_offering':
            return self._activate_gold_offering()
        if pid.startswith('acc_charge_'):
            return self._activate_accessory_charge(pid[len('acc_charge_'):])

        pdef = _ACTIVE_POWER_DEFS.get(pid, {})
        label = pdef.get('label', pid)
        # A power that plays a song (songs.py: Math is Cool) waits while
        # another song plays, and its cooldown is not spent.
        import songs as _songs
        _song_id = _songs.song_for_power(pid)
        if _song_id and _songs.active(pl) is not None:
            self.add_message(_songs.wait_line(pl), 'warning')
            return True                       # nothing done: no turn passes
        # A cure with nothing to cure, a heal with no wound, stamina when he
        # is full: the use is kept and no turn passes (as a hero special that
        # finds nothing: "is not spent"). Each spent one of its few uses on
        # "Your mind is already fortress-clear."
        _idle = self._power_idle_line(pid)
        if _idle:
            self.add_message(f"{label}: {_idle} It is not spent.", 'info')
            return True
        # Consume uses or set cooldown
        if pdef.get('uses', 0) > 0:
            pl.power_uses[pid] = max(0, pl.power_uses.get(pid, 1) - 1)
        elif pdef.get('cooldown', 0) > 0:
            pl.power_cooldowns[pid] = pdef['cooldown']

        # --- Effect dispatch ---
        if _song_id:
            for line in _songs.begin(pl, _song_id):
                self.add_message(line, 'success')

        elif pid == 'iron_ration':
            # (It was the same +100 SP as Metabolic, three times as far to walk.)
            pl.restore_sp(pl.max_sp)
            self.add_message(f"{label}: you could march for a week. (Stamina full)", 'success')

        elif pid == 'metabolic':
            pl.restore_sp(100)
            self.add_message(f"{label}: You surge with renewed stamina! (+100 SP)", 'success')

        elif pid == 'time_dilation':
            pl.add_effect('time_stopped', 10)
            self.add_message(f"{label}: Time crystallises around you -- 10 turns of stillness!", 'success')

        elif pid == 'ouroboros':
            pl.add_effect('hasted', 20)
            pl.add_effect('shielded', 20)
            pl.add_effect('regenerating', 20)
            self.add_message(f"{label}: The circle completes -- Haste, Shield, and Regen surge through you!", 'success')

        elif pid == 'eye_storm':
            pl.add_effect('invisible', 10)
            pl.add_effect('blessed', 10)
            self.add_message(f"{label}: You become one with the calm at the eye of the storm.", 'success')

        elif pid == 'ancestral_q':
            pl.add_effect('clairvoyant', 20)
            self.add_message(f"{label}: Ancestral visions flood your mind -- the dungeon unfolds!", 'success')

        elif pid == 'sage_counsel':
            pl.add_effect('blessed', 15)
            self.add_message(f"{label}: A sage's wisdom descends -- math combat quiz timer extended.", 'success')

        elif pid == 'focused_scholar' or pid == 'arcane_surge':
            pl.add_effect('brilliance', 10)
            if pid == 'arcane_surge':
                pl.restore_mp(pl.max_mp)
                self.add_message(f"{label}: Arcane energy floods your mind! (MP fully restored, Brilliance 10t)", 'success')
            else:
                self.add_message(f"{label}: Your mind reaches a razor edge. (Brilliance 10t)", 'success')

        elif pid == 'mind_fortress':
            cleared = []
            mental = self._MIND_FORTRESS_CLEARS
            # What a cure lifts (status_effects.ailments_on): never a status
            # the gear he wears holds on him (-1: the Blindfold's dark).
            from status_effects import ailments_on as _ail_mf
            for eff in [e for e in _ail_mf(pl) if e in mental]:
                pl.status_effects.pop(eff, None)
                cleared.append(eff.replace('_', ' '))
            if cleared:
                self.add_message(f"{label}: Mental walls slam shut -- {', '.join(cleared)} cleared!", 'success')
            else:
                self.add_message(f"{label}: Your mind is already fortress-clear.", 'info')

        elif pid == 'philosophers_stone':
            pl.add_effect('blessed', 10)
            pl.add_effect('brilliance', 10)
            self.add_message(f"{label}: Gold-bright wisdom suffuses your thoughts.", 'success')

        elif pid == 'atlas_burden':
            pl.add_effect('heroism', 20)
            self.add_message(f"{label}: You bear the weight of the world -- Heroism for 20 turns!", 'success')

        elif pid == 'zeus_bolt':
            pl.add_effect('shock_resist', 15)
            pl.add_effect('hasted', 15)
            self.add_message(f"{label}: Lightning courses through you -- Shock Resist + Hasted 15t!", 'success')

        elif pid == 'gorgon_ward':
            pl.add_effect('sleep_resist', 15)
            pl.add_effect('displacement', 15)
            self.add_message(f"{label}: The gorgon's ward wraps around you -- Sleep Resist + Displacement 15t.", 'success')

        elif pid == 'phoenix_rising':
            # (Not through disease: ruling D5 named the specials, the Wish
            # and Restore Body; docs/systems/monsters.md keeps Phoenix
            # Rising's full restore apart.)
            pl.hp = pl.max_hp
            self.add_message(f"{label}: You rise from the ashes -- HP fully restored!", 'success')

        elif pid == 'iron_will':
            pl.add_effect('shielded', 10)
            pl.add_effect('reflecting', 10)
            self.add_message(f"{label}: Iron will takes hold -- Shielded + Reflecting for 10 turns.", 'success')

        elif pid == 'battle_trance':
            pl.add_effect('heroism', 15)
            self.add_message(f"{label}: Battle trance descends -- Heroism for 15 turns!", 'success')

        elif pid == 'second_sight':
            pl.add_effect('telepathy', 15)
            pl.add_effect('clairvoyant', 15)
            self.add_message(f"{label}: The second sight opens -- Telepathy + Clairvoyance for 15 turns.", 'success')

        elif pid == 'shadow_step':
            pl.add_effect('invisible', 5)
            pl.add_effect('phasing', 5)
            self.add_message(f"{label}: You slip between shadows -- Invisible + Phasing for 5 turns.", 'success')

        elif pid == 'death_wish':
            pl.add_effect('heroism', 10)
            pl.add_effect('hasted', 10)
            self.add_message(f"{label}: You embrace the edge -- Heroism + Hasted for 10 turns!", 'success')

        elif pid == 'wandering_star':
            self._teleport_player()
            self.add_message(f"{label}: You vanish and reappear elsewhere!", 'success')

        elif pid == 'mirror_mind':
            pl.add_effect('reflecting', 10)
            pl.add_effect('magic_resist', 10)
            self.add_message(f"{label}: Your mind becomes a mirror -- Reflecting + Magic Resist 10t.", 'success')

        elif pid == 'venom_lore':
            pl.add_effect('poison_resist', 20)
            if pl.has_effect('poisoned'):
                pl.status_effects.pop('poisoned', None)
                self.add_message(f"{label}: Poison cured. Poison Resist for 20 turns.", 'success')
            else:
                self.add_message(f"{label}: Venom knowledge shields you -- Poison Resist for 20 turns.", 'success')

        elif pid == 'war_cry':
            pl.add_effect('hasted', 8)
            self.add_message(f"{label}: A battle cry erupts -- Hasted for 8 turns!", 'success')

        elif pid == 'temporal_shield':
            pl.add_effect('shielded', 25)
            self.add_message(f"{label}: A temporal barrier slows all impacts -- Shielded for 25 turns.", 'success')

        elif pid == 'mystic_eye':
            pl.add_effect('telepathy', 15)
            pl.add_effect('clairvoyant', 15)
            pl.add_effect('warning', 15)
            self.add_message(f"{label}: The mystic eye opens wide -- Telepathy + Clairvoyance + Warning 15t.", 'success')

        elif pid == 'life_drain':
            restored = max(1, pl.max_hp // 4)
            got = pl.restore_hp(restored)
            self.add_message(f"{label}: " + grave_rot.told(
                pl, got, "Vital energy flows back -- +{n} HP!"), 'success')

        elif pid == 'reality_anchor':
            # What a cure lifts (ailments_on): not a worn -1 status, the
            # crossbow's crank or the pit he stands in.
            from status_effects import ailments_on as _ail_ra
            cleared = _ail_ra(pl)
            for e in cleared:
                pl.status_effects.pop(e, None)
            if cleared:
                self.add_message(f"{label}: Reality snaps into place -- all debuffs cleared!", 'success')
            else:
                self.add_message(f"{label}: Nothing to anchor. You are clear.", 'info')

        elif pid == 'runic_armor':
            pl.add_effect('fire_shield', 10)
            pl.add_effect('cold_shield', 10)
            pl.add_effect('shock_resist', 10)
            self.add_message(f"{label}: Runes blaze -- Fire Shield + Cold Shield + Shock Resist 10t!", 'success')

        elif pid == 'astral_form':
            pl.add_effect('levitating', 8)
            pl.add_effect('invisible', 8)
            pl.add_effect('phasing', 8)
            self.add_message(f"{label}: You transcend the physical -- Levitate + Invisible + Phase 8t.", 'success')

        # --- Elder Blood powers (Ciri) ---
        elif pid == 'elder_blink':
            self._teleport_player()
            self.add_message("The Elder Blood bends space — you vanish and reappear!", 'success')
            pl.power_cooldowns['elder_blink'] = 8

        elif pid == 'elder_charge':
            pl.status_effects['empowered'] = -1     # until the next strike (combat pops it)
            self.add_message("Elder Blood surges through your blade — next strike deals 3x damage!", 'success')
            pl.power_cooldowns['elder_charge'] = 12

        elif pid == 'elder_scream':
            from dice import roll as _es_roll
            from floor_curve import power_share as _power_share, wound as _wound
            # The scream takes a share of each creature's own health.
            _share = _power_share(_es_roll('4d8')) * self._int_share_factor()
            visible = [m for m in self.monsters if m.alive and self._in_hero_reach(m)]
            kills = 0
            for m in visible:
                m.take_damage(_wound(_share, m.max_hp, m._is_named_foe()))
                if not m.alive:
                    self._on_monster_killed(m)
                    kills += 1
            from monster import pronouns as _prn
            self.add_message(
                f"The Elder Blood SCREAMS! {quantity(len(visible), 'creature')} "
                f"{'loses' if len(visible) == 1 else 'lose'} "
                f"{round(100 * _share)}% of "
                f"{'their' if len(visible) != 1 else _prn(visible[0])[2]} "
                f"health! ({kills} slain)",
                'success')
            pl.power_cooldowns['elder_scream'] = 20

        elif pid == 'sketch_manifest':
            # The Manifest menu: every kind she has studied and any in view
            # (game_manifest.py). Opening it, or finding nothing to draw,
            # spends no turn; the drawing's quiz does.
            return self._open_manifest_menu()

        elif pid == 'stuffie_fire_breath':
            # Enter targeting mode — damage applied on confirm
            px, py = pl.x, pl.y
            candidates = [
                m for m in self.monsters
                if m.alive and (m.x, m.y) in self.visible
            ]
            candidates.sort(key=lambda m: abs(m.x - px) + abs(m.y - py))
            self._target_candidates = candidates
            candidates = self._target_candidates     # what the list really offers: the cursor opens there
            self._target_idx = 0
            self._power_targeting = True
            self._pending_power = 'stuffie_fire_breath'
            if candidates:
                self.target_cursor_x = candidates[0].x
                self.target_cursor_y = candidates[0].y
            else:
                self.target_cursor_x = px
                self.target_cursor_y = py
            self.state = STATE_TARGET
            self.add_message(
                "The Charmander Stuffie glows warm... aim your fire breath! "
                "Arrow keys to move, TAB to cycle, ENTER to fire, ESC to cancel.",
                'info')
            return True  # defer _advance_turn()

        elif pid == 'bind_odinkiller':
            fenrir = next((m for m in self.monsters
                           if m.alive and m.kind == 'fenrir_wolf'), None)
            if not fenrir:
                self.add_message("The ribbon lies quiet in your hands. The wolf is not here.", 'warning')
                return True               # nothing cast: no turn passes
            # The ribbon has to be thrown: in sight, within GLEIPNIR_RANGE.
            # (There was no check at all: he could be bound from anywhere on
            # the floor, through walls.)
            from combat import _line_of_sight
            import holds
            _dist = max(abs(fenrir.x - pl.x), abs(fenrir.y - pl.y))
            import effect_rules
            if holds.shields(pl, fenrir) or effect_rules.spares(pl, fenrir) or _dist > self.GLEIPNIR_RANGE or not _line_of_sight(
                    pl.x, pl.y, fenrir.x, fenrir.y, self.dungeon):
                self.add_message(
                    "The ribbon will not reach him from here. You need him in "
                    "sight and close.", 'warning')
                return True               # nothing cast: no turn passes
            fenrir.reset_rage()
            # Held this turn and the two after. (A value of 2 was gone after
            # a single turn, so a bind bought one attack for a stat point.)
            fenrir.status_effects['paralyzed'] = max(
                fenrir.status_effects.get('paralyzed', 0), self.GLEIPNIR_HOLD)
            self.add_message(
                "You cast the ribbon. It settles over the wolf as lightly as a "
                "thread of spider silk.", 'info')
            self.add_message(
                "Fenrir throws his whole weight against it, and it tightens. "
                "It has never been broken.", 'success')
            # Tyr paid a hand. The price here is one permanent stat point a
            # cast, in turn: STR, DEX, CON. The count lives on the player so
            # it survives a save (it was a Game attribute and reset on load).
            _stat_cycle = ['STR', 'DEX', 'CON']
            _stat_names = {'STR': 'strength', 'DEX': 'quickness', 'CON': 'vigour'}
            bind_count = int(getattr(pl, '_gleipnir_binds',
                                     getattr(self, '_gleipnir_bind_count', 0)) or 0)
            stat = _stat_cycle[bind_count % 3]
            current = getattr(pl, stat)
            if current > 1:
                pl.apply_stat_bonus(stat, -1)      # the same price any lost point costs
                self.add_message(
                    f"Tyr paid a hand for this. Your price is smaller, and it is "
                    f"still a price: some of your {_stat_names[stat]} goes into "
                    f"the ribbon and does not come back. ({stat} -1)",
                    'danger')
            pl._gleipnir_binds = bind_count + 1
            self._gleipnir_bind_count = bind_count + 1

        elif pid == 'summon_heavenly_host':
            self.heavenly_host_active = True
            self.add_message(
                "You raise the Scales of Michael toward the heavens!", 'info')
            self.add_message(
                "A choir of light answers! The Heavenly Host will counter "
                "the Destroyer's locusts!", 'success')

        else:
            self.add_message(f"Used {label}.", 'info')

        return False  # turn consumed immediately

    # ------------------------------------------------------------------
    # Hero specials (Phase 3B) — chain-AI-quiz triggered effects
    # ------------------------------------------------------------------

    def _activate_hero_special(self, pid: str) -> bool:
        """Open an AI escalator_chain quiz for a hero special; on complete,
        dispatch to the effect resolver in hero_specials.py.

        Returns True (defers turn advance until quiz callback runs).
        """
        pl = self.player
        # Find the special definition by id
        special = None
        for sp in getattr(pl, 'hero_specials', []) or []:
            if sp.get('id') == pid:
                special = sp
                break
        if special is None:
            self.add_message("That power is not bound to you.", 'warning')
            return False
        if pl.hero_special_cooldowns.get(pid, 0) > 0:
            self.add_message(
                f"{special['name']} is cooling down "
                f"({quantity(pl.hero_special_cooldowns[pid], 'turn')}).",
                'warning')
            return False
        # Set cooldown immediately: a failed quiz spends it. Only a power that
        # found nothing to act on gives it back (on_complete below).
        pl.hero_special_cooldowns[pid] = int(special.get('cooldown', 250))
        self.quiz_title = f"{special['name'].upper()}  --  AI"
        from game_states import STATE_QUIZ, STATE_PLAYER
        self.state = STATE_QUIZ

        def on_complete(result, sp=special):
            self.state = STATE_PLAYER
            from hero_specials import resolve_active_special
            try:
                acted = resolve_active_special(self, sp, int(result.score))
            except Exception as e:
                acted = True
                self.add_message(f"(Special error: {e})", 'warning')
            if acted is False:
                # Nothing to act on (no pet, no foe in sight, nothing unknown):
                # the power is not spent. It used to cost the whole cooldown.
                pl.hero_special_cooldowns[pid] = 0
                self.add_message(f"{sp['name']} is not spent: it is ready again.", 'info')
            self._advance_turn()

        self.quiz_engine.start_quiz(
            mode='escalator_chain',
            subject='ai',
            tier=1,
            callback=on_complete,
            max_chain=5,
            wisdom=pl.WIS,
            timer_modifier=pl.get_quiz_timer_modifier(),
            extra_seconds=pl.get_quiz_extra_seconds('ai'),
            base_seconds=pl.get_quiz_timer('ai'),
        )
        return True   # defer turn advance until on_complete

    # ------------------------------------------------------------------
    # Engine wave 6: armor activated abilities + accessory charges
    # ------------------------------------------------------------------

    def _activate_seven_league_step(self) -> bool:
        """Stride 7 tiles in the player's facing direction. Once per floor.

        Stops at the first wall, edge, or monster. Each tile costs 0 turns
        (the boot's lore: "each step covers ground that would take mortals three").
        Returns True (= defer/don't tick turn) on early-exit warnings so a
        misclick doesn't waste a real turn.
        """
        pl = self.player
        if getattr(pl, '_seven_league_used_this_floor', False):
            self.add_message("Seven-League Step is spent for this floor.", 'warning')
            return True  # bug-bash fix afdf: don't burn a turn on a warning
        _tx = pl.x + int(getattr(pl, '_facing_dx', 0) or 0)
        _ty = pl.y + int(getattr(pl, '_facing_dy', 0) or 0)
        if not self._gate('step', possible=lambda: (
                (_tx, _ty) != (pl.x, pl.y) and self.dungeon.in_bounds(_tx, _ty)
                and self.dungeon.is_walkable(_tx, _ty)
                and monster_at_tile(self.monsters, _tx, _ty) is None)):
            return True
        dx = int(getattr(pl, '_facing_dx', 0) or 0)
        dy = int(getattr(pl, '_facing_dy', 0) or 0)
        if dx == 0 and dy == 0:
            self.add_message(
                "Face a direction first (move once), then try Seven-League Step.",
                'warning')
            return True
        steps = 0
        last_x, last_y = pl.x, pl.y
        for _ in range(7):
            nx, ny = last_x + dx, last_y + dy
            if not self.dungeon.in_bounds(nx, ny):
                break
            if not self.dungeon.is_walkable(nx, ny):
                break
            if monster_at_tile(self.monsters, nx, ny) is not None:
                break
            last_x, last_y = nx, ny
            steps += 1
        if steps == 0:
            self.add_message("Seven-League Step blocked — nothing to stride into.",
                             'warning')
            return False
        pl.x, pl.y = last_x, last_y
        self._hero_left_tile()
        pl._seven_league_used_this_floor = True
        self._refresh_fov()
        self.add_message(
            f"You stride {quantity(steps, 'tile')} in a single bound. The boots are quiet now.",
            'success')
        self._notify_stairs(last_x, last_y)
        self._notify_ground(last_x, last_y)
        return False  # don't defer; we already moved

    def _activate_gold_offering(self) -> bool:
        """Pay a share of the floor's gold (economy.BRIBE_SHARE) to make a visible
        non-boss INT-5+ monster stand aside for economy.BRIBE_TURNS turns.

        Lore: Gilgamesh was a king first — the bribe-mechanic captures that.
        Picks the closest qualifying visible monster automatically.
        """
        import random as _r
        pl = self.player
        if getattr(pl, '_gold_offering_used_this_floor', False):
            self.add_message("Gilgamesh's Bribe is spent for this floor.", 'warning')
            return True                   # (nothing paid: no turn passes)
        # Find closest visible, non-boss, INT-5+ monster
        candidates = []
        import holds
        for m in holds.strikable(self.player, self.monsters):
            if not getattr(m, 'alive', False):
                continue
            if getattr(m, 'is_boss', False):
                continue
            # Something that can want gold. This tested an `intelligence`
            # no monster has, so the bribe never worked once.
            _tags = set(getattr(m, 'tags', None) or ())
            if not (_tags & BRIBE_TAGS) or (_tags & {'boss', 'legendary'}):
                continue
            # One he sees, in a clear line: never through a wall (a bare
            # stand-in without Game._can_aim_at asks the tile).
            _aim = getattr(self, '_can_aim_at', None)
            if not (_aim(m) if _aim is not None else (m.x, m.y) in self.visible):
                continue
            # Too proud to be bought: a mini-boss or a seal demon.
            _rc = getattr(m, 'resists_control', None)
            if _rc is not None and _rc('charmed'):
                continue
            d = abs(m.x - pl.x) + abs(m.y - pl.y)
            candidates.append((d, m))
        if not candidates:
            self.add_message(
                "Nothing in sight would take gold: only beasts, the dead, or kings.",
                'warning')
            return True                   # (nothing paid: no turn passes)
        candidates.sort(key=lambda t: t[0])
        target = candidates[0][1]
        import economy
        # (This read `pl.gold`, which does not exist: gold is kept on the
        # game. The bribe raised an error every time it was tried.)
        _purse = int(getattr(self, 'player_gold', 0) or 0)
        # Its price is set once: pressing again re-rolled it until it came
        # up cheap (ECONOMY_REFACTOR_PROPOSAL S9). A monster lives on one
        # floor, so this is once per target per floor.
        cost = target.__dict__.get('_bribe_cost')
        if not cost:
            cost = economy.roll_share(_r, self.dungeon_level, economy.BRIBE_SHARE)
            target.__dict__['_bribe_cost'] = cost
        if _purse < cost:
            self.add_message(
                f"You need {cost:,} gold to bribe {the_name(target, lower=True)}. You have {_purse:,}.",
                'warning')
            return True                   # (nothing paid: no turn passes)
        self.player_gold = _purse - cost
        # Paid to let you pass, not to stand still while you stab it: it
        # stands aside (charmed: no blow at you, it wanders) and the deal is
        # off the moment you strike it (Monster.take_damage). It was
        # paralyzed, three free turns of helpless hits for the price.
        target.status_effects['charmed'] = max(
            target.status_effects.get('charmed', 0), economy.BRIBE_TURNS)
        target.__dict__['_bribed'] = True
        pl._gold_offering_used_this_floor = True
        self.add_message(
            f"You toss {cost:,} gold at {the_name(target, lower=True)}'s feet. "
            f"{the_name(target)} bows and steps aside.",
            'success')
        return False

    def _activate_accessory_charge(self, acc_id: str) -> bool:
        """Consume one charge of an equipped charged accessory."""
        pl = self.player
        # Find the accessory
        acc = None
        for _a in pl.equipped_accessories:
            if getattr(_a, 'id', '') == acc_id and \
                    getattr(_a, 'use_charged', False):
                acc = _a
                break
        if acc is None or int(getattr(acc, 'charges', 0) or 0) <= 0:
            self.add_message("That charge is gone.", 'warning')
            return False
        # Pick a visible target
        import holds
        targets = [m for m in holds.strikable(self.player, self.monsters) if self._sees_monster(m)]
        if not targets:
            self.add_message(
                "Nothing in sight to use the charge on.", 'warning')
            return True               # nothing used: no charge, no turn
        # Closest target wins: the closest that can be held. The hero does
        # not choose it, so the charge went on the nearest even when that
        # one could not take it (a swarm, a golem, the cow) and another
        # beside it could. If none in sight can, nothing is spent.
        from hero_specials import _can_hold
        _hold_as = {'lyre_of_orpheus': 'paralyzed', 'hand_of_glory': 'paralyzed'}.get(
            acc_id, 'sleeping')
        targets.sort(key=lambda t: abs(t.x - pl.x) + abs(t.y - pl.y))
        _able = [t for t in targets if _can_hold(t, _hold_as)]
        if not _able:
            _, _why = self._inflict(targets[0], _hold_as, 1, roll=False)                 if targets[0].resists_control(_hold_as) else (0, '')
            self.add_message((_why or f"Nothing in sight would be held by the {self._bare_name(acc)}.")
                             + " The charge is kept.", 'warning')
            return True
        target = _able[0]
        # Each charge goes through Game._inflict (no resist roll, as before):
        # what the creature's nature refuses (a swarm cannot be held still,
        # the dead never sleep) is not said to take hold, and why is said
        # only to a hero who knows it.
        if acc_id == 'lyre_of_orpheus':
            # Charm: pacified for 10 turns (using paralyzed as charm proxy)
            got, why = self._inflict(target, 'paralyzed', 10, roll=False)
            self.add_message(
                "You play Orpheus's lyre. "
                + (f"{the_name(target)} is enchanted." if got else
                   (why or f"{the_name(target)} does not stop to listen.")),
                'success' if got else 'warning')
        elif acc_id == 'hand_of_glory':
            # Use the JSON-authored paralyze_duration if present (10 turns
            # for Hand of Glory; older defaults to 4). The longer duration
            # reflects the "candle holds them frozen" lore.
            dur = int(getattr(acc, 'paralyze_duration', 4) or 4)
            got, why = self._inflict(target, 'paralyzed', dur, roll=False)
            self.add_message(
                "The candle of the Hand of Glory flares. "
                + (f"{the_name(target)} freezes." if got else
                   (why or f"{the_name(target)} does not freeze.")),
                'success' if got else 'warning')
        else:
            # Generic charge — sleep target 5 turns
            got, why = self._inflict(target, 'sleeping', 5, roll=False)
            self.add_message(
                f"A charge of the {self._bare_name(acc)} flows out. "
                + (f"{the_name(target)} sleeps." if got else
                   (why or f"{the_name(target)} does not sleep.")),
                'info' if got else 'warning')
        acc.charges -= 1
        # Hand of Glory (expended_curse): when the three candle-fingers left
        # are burnt out, the wax-soaked hand fuses to its wearer. Per lore:
        # when the last has gone out the hand will not let go. The item
        # becomes permanently cursed and welded into the slot.
        if int(acc.charges) <= 0 and getattr(acc, 'expended_curse', False) and \
                not getattr(acc, 'cursed', False):
            acc.cursed = True
            acc.buc = 'cursed'
            acc.buc_known = True
            self.add_message(
                f"The {self._bare_name(acc)} burns out — the wax "
                f"fuses to your skin. It will not let go.",
                'danger')
        return False  # advance turn

    # ------------------------------------------------------------------
    # Pet menu  (Shift+P) — roster + actions for each companion
    # ------------------------------------------------------------------

    def _open_pet_menu(self):
        """Open the pet menu showing alive companions and per-pet actions.

        Hides transient pets (Dad, Sketched, those who answered a horn) —
        they expire fast enough that menuing them is just clutter.
        """
        from pet_system import DadPet, SketchedPet
        eligible = [
            p for p in getattr(self, 'pets', [])
            if p.alive and not isinstance(p, (DadPet, SketchedPet))
            and not getattr(p, 'is_called', False)
        ]
        if not eligible:
            self.add_message(
                "No companions to manage. Throw a Soul Sphere to summon one.",
                'info')
            return
        self.pet_menu_items = eligible
        if not hasattr(self, '_pet_menu_selected'):
            self._pet_menu_selected = 0
        if self._pet_menu_selected >= len(eligible):
            self._pet_menu_selected = 0
        self.state = STATE_PET_MENU

    def _pet_menu_selected_pet(self):
        items = getattr(self, 'pet_menu_items', [])
        sel = getattr(self, '_pet_menu_selected', 0)
        if not items:
            return None
        sel = max(0, min(sel, len(items) - 1))
        return items[sel]

    def _pet_menu_input(self, key: int):
        items = getattr(self, 'pet_menu_items', [])
        if not items:
            self.state = STATE_PLAYER
            return
        # a-z: switch selection between pets in the roster
        idx = self._AZ_KEYS.get(key)
        if idx is not None and idx < len(items):
            self._pet_menu_selected = idx
            return
        if key == pygame.K_UP:
            self._pet_menu_selected = max(0, self._pet_menu_selected - 1)
            return
        if key == pygame.K_DOWN:
            self._pet_menu_selected = min(len(items) - 1, self._pet_menu_selected + 1)
            return
        pet = self._pet_menu_selected_pet()
        if pet is None:
            return
        if key == pygame.K_f:
            self._pet_open_feed(pet)
        elif key == pygame.K_p:
            self._pet_action_pet(pet)
        elif key == pygame.K_h:
            self._pet_open_heal(pet)
        elif key == pygame.K_r:
            self._pet_action_recall(pet)
        elif key == pygame.K_c:
            self._pet_action_command_cycle(pet)
        elif key == pygame.K_s:
            self._pet_open_specials(pet)
        elif key == pygame.K_m:
            # The Bococho: into her saddle, or down (game_riding.py).
            import riding
            if riding.is_bococho(pet):
                self._toggle_ride(pet)

    # ----- Pet sub-menus: Feed ---------------------------------------------

    def _pet_open_feed(self, pet):
        from items import Food, Ingredient
        foods = [i for i in self.player.inventory if isinstance(i, (Food, Ingredient))]
        if not foods:
            self.add_message(
                f"You have no food to feed {pet.name}.", 'warning')
            return
        self.pet_feed_items = foods
        self._pet_feed_target = pet
        self._pet_feed_sel = 0
        self.state = STATE_PET_FEED

    def _pet_feed_input(self, key: int):
        items = getattr(self, 'pet_feed_items', [])
        pet = getattr(self, '_pet_feed_target', None)
        if pet is None or not items:
            self.state = STATE_PET_MENU
            return
        if key in self._MENU_CURSOR_KEYS:
            self._pet_feed_sel = self._move_menu_cursor(
                getattr(self, '_pet_feed_sel', 0), key, len(items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_pet_feed_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(items):
            return
        food = items[idx]

        def _feed(_p=pet, _f=food):
            self._apply_pet_feed(_p, _f)
            self.state = STATE_PET_MENU
        # A boss's trophy fed to a pet loses its feast: ask first (UI-4).
        if self._ask_before_trophy_goes(
                food, "Feed the {} to " + str(pet.name) + "?", f"Feed It to {pet.name}",
                "Your pet eats it; its dish is lost.",
                _feed, lambda: setattr(self, 'state', STATE_PET_FEED)):
            return
        _feed()

    def _apply_pet_feed(self, pet, food):
        """Consume one unit of `food` from inventory; restore some pet HP +
        grant XP. XP is scaled by the food's sp_restore value so cooked
        compound recipes are stronger pet-food than raw ingredients."""
        if not self._gate('pet'):
            return
        food_name = getattr(food, 'name', 'food')
        # Heal: 25% of pet max HP per feed (rounded up)
        heal = max(1, int(pet.max_hp * 0.25))
        before_hp = pet.hp
        pet.hp = min(pet.max_hp, pet.hp + heal)
        gained = pet.hp - before_hp
        # XP: half of food's sp_restore, capped 20..80
        sp_val = int(getattr(food, 'sp_restore', 20) or 20)
        xp_grant = max(20, min(80, sp_val // 2))
        msgs = pet.gain_xp(xp_grant)
        # Consume one unit from inventory (handles stacks)
        if getattr(food, 'count', 1) > 1:
            food.count -= 1
        else:
            self.player.remove_from_inventory(food)
        self.add_message(
            f"You feed {pet.name} the {food_name}. (+{gained} HP, +{xp_grant} XP)",
            'success')
        for m in msgs:
            self.add_message(m, 'success')

    # ----- Pet sub-menus: Heal (with player's healing potions) -------------

    def _pet_open_heal(self, pet):
        from items import Potion
        potions = [i for i in self.player.inventory
                   if isinstance(i, Potion)
                   and getattr(i, 'effect', '') in ('heal', 'extra_heal', 'full_heal')
                   and self._item_is_known(i)]
        if not potions:
            self.add_message(
                f"You have no identified healing potions to use on {pet.name}.",
                'warning')
            return
        self.pet_heal_items = potions
        self._pet_heal_target = pet
        self._pet_heal_sel = 0
        self.state = STATE_PET_HEAL

    def _pet_heal_input(self, key: int):
        items = getattr(self, 'pet_heal_items', [])
        pet = getattr(self, '_pet_heal_target', None)
        if pet is None or not items:
            self.state = STATE_PET_MENU
            return
        if key in self._MENU_CURSOR_KEYS:
            self._pet_heal_sel = self._move_menu_cursor(
                getattr(self, '_pet_heal_sel', 0), key, len(items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_pet_heal_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(items):
            return
        potion = items[idx]
        self._apply_pet_heal(pet, potion)
        self.state = STATE_PET_MENU

    def _apply_pet_heal(self, pet, potion):
        if not self._gate('pet'):
            return
        from dice import roll as _roll
        effect = getattr(potion, 'effect', 'heal')
        if effect == 'full_heal':
            heal = pet.max_hp
        elif effect == 'extra_heal':
            heal = _roll(getattr(potion, 'power', '4d8+10') or '4d8+10')
        else:
            heal = _roll(getattr(potion, 'power', '2d8+4') or '2d8+4')
        before = pet.hp
        pet.hp = min(pet.max_hp, pet.hp + int(heal))
        gained = pet.hp - before
        pname = getattr(potion, 'name', 'potion')
        # Consume the potion (stackable)
        if getattr(potion, 'count', 1) > 1:
            potion.count -= 1
        else:
            self.player.remove_from_inventory(potion)
        self.add_message(
            f"You pour the {pname} over {pet.name}. (+{gained} HP)",
            'success')

    # ----- Pet actions: Pet / Recall / Command -----------------------------

    def _pet_action_pet(self, pet):
        """Bond-building interaction. Once per floor per pet."""
        if pet.last_pet_floor == self.dungeon_level:
            self.add_message(
                f"{pet.name} has already had your attention this floor.", 'info')
            return
        if not self._gate('pet'):
            return
        pet.last_pet_floor = self.dungeon_level
        msgs = pet.gain_xp(5)
        self.add_message(
            f"You scratch {pet.name} behind the ears. It chirrs happily. (+5 XP)",
            'success')
        for m in msgs:
            self.add_message(m, 'success')

    def _pet_action_recall(self, pet):
        """Return the pet to a Soul Sphere. Requires player adjacent to the pet.

        The returned sphere is BOUND — throwing it later spawns this same pet
        with all state preserved (level, XP, nickname, kills).
        """
        if not self._gate('pet'):
            return
        if max(abs(pet.x - self.player.x), abs(pet.y - self.player.y)) > 1:
            self.add_message(
                f"You must be adjacent to {pet.name} to recall it.", 'warning')
            return
        # A Soul Sphere named for the pet, cyan, already identified, holding
        # it as it is (CombatMixin._bound_sphere_for, shared with the
        # one-companion swap).
        sphere = self._bound_sphere_for(pet)
        if sphere is None:
            self.add_message(
                "The sphere refuses to form around the bond.", 'warning')
            return
        # The pack can refuse the sphere (over carry capacity). Removing the
        # pet anyway deleted it for good, so stop before touching it.
        if not self.player.add_to_inventory(sphere):
            self.add_message(
                f"Too heavy: {pet.name}'s sphere would put you over your "
                f"limit of {self.player.get_carry_limit()}.",
                'warning')
            return
        # Remove the pet from the active list (a rider first climbs down)
        if getattr(pet, 'ridden', False) and hasattr(self, '_riding_set_down'):
            self._riding_set_down('stored')
        try:
            self.pets.remove(pet)
        except ValueError:
            pass
        if hasattr(self, '_sync_saddlebags'):
            self._sync_saddlebags()
        self.add_message(
            f"{pet.name} dissolves into the sphere — it hums with a familiar warmth.",
            'success')
        # Refresh the menu items
        self.pet_menu_items = [
            p for p in self.pets
            if p.alive and not getattr(p, 'is_dad', False) and not getattr(p, 'is_sketch', False)
            and not getattr(p, 'is_called', False)
        ]
        if not self.pet_menu_items:
            self.state = STATE_PLAYER

    def _pet_action_command_cycle(self, pet):
        """Cycle the pet's AI command: return -> stay -> wander -> return."""
        order = ['return', 'stay', 'wander']
        cur = getattr(pet, 'command', 'return')
        try:
            idx = order.index(cur)
        except ValueError:
            idx = 0
        new_cmd = order[(idx + 1) % len(order)]
        pet.command = new_cmd
        # Its words are with the rest of how it fights (data/pet_tactics.json).
        import pet_tactics
        label = pet_tactics.command_label(new_cmd)
        self.add_message(f"{pet.name}: command set to {label}.", 'info')

    # ----- Pet sub-menus: Specials -----------------------------------------

    def _pet_open_specials(self, pet):
        avail = pet.available_specials()
        if not avail:
            # (Checked first: a grown Bococho has no special until she is a
            # Champion, and S on her card set her rider down "to let her
            # run" before saying she had none.)
            self.add_message(
                f"{pet.name} has no specials yet. Evolve {pet.pronouns()[1]} to unlock them.",
                'info')
            return
        if getattr(pet, 'ridden', False) and hasattr(self, '_riding_set_down'):
            self._riding_set_down('special')     # she runs on her own (game_riding.py)
        self.pet_specials_items = avail
        self._pet_specials_target = pet
        self._pet_specials_sel = 0
        self.state = STATE_PET_SPECIALS

    def _pet_specials_input(self, key: int):
        items = getattr(self, 'pet_specials_items', [])
        pet = getattr(self, '_pet_specials_target', None)
        if pet is None or not items:
            self.state = STATE_PET_MENU
            return
        if key in self._MENU_CURSOR_KEYS:
            self._pet_specials_sel = self._move_menu_cursor(
                getattr(self, '_pet_specials_sel', 0), key, len(items))
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            idx = getattr(self, '_pet_specials_sel', 0)
        else:
            idx = self._AZ_KEYS.get(key)
        if idx is None or idx >= len(items):
            return
        special = items[idx]
        if pet.special_cooldown(special['id']) > 0:
            self.add_message(
                f"{special['name']} is on cooldown "
                f"({quantity(pet.special_cooldown(special['id']), 'turn')}).",
                'warning')
            return
        self._begin_pet_special_targeting(pet, special)

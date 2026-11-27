"""Game's non-menu input-handling methods, extracted from main.py.

This module defines :class:`InputMixin`, which the real ``Game`` class inherits
alongside :class:`game_menus.MenuMixin` and :class:`game_render.RenderMixin`.
The mixin owns the top-level pygame event router (``handle_event``), the main
player-turn input (``_player_input``), targeting cursor input
(``_target_input``), and all per-state modal/popup input handlers (confirm
dialogs, quiz input, drop-gold numeric input, lore/help/judgment/shop/
encyclopedia/study/quirks/character-sheet/cow/npc/mystery/xyzzy screens).

Menu input handlers (``*_menu_input``) live in :class:`game_menus.MenuMixin`,
NOT here. Action-layer methods that input handlers invoke (``self._do_move``,
``self._pickup``, ``self._confirm_wand_target``, etc.) remain on Game and are
resolved through Python's MRO on the concrete ``Game`` subclass. Class-level
constants accessed by these handlers via ``self.`` (``_COW_MOO_MESSAGES``,
``_STUDY_SUBJECTS``, ``_AZ_KEYS``, etc.) remain on Game as well; the two
constants owned exclusively by handlers in this module (``_MOVE_KEYS`` and
``_TARGET_MOVE_KEYS``) are defined here.
"""
from __future__ import annotations

import os
import time

import pygame

import sound_system as _snd
from dungeon import ALTAR, FOUNTAIN, GRAVE, THRONE
from quiz_engine import QuizState
from game_states import STATE_MOOBLE, STATE_MOOBLE_DANCE
from game_states import (
    STATE_PLAYER, STATE_QUIZ, STATE_QUIZ_CONTEXT, STATE_EQUIP_MENU, STATE_KIT, STATE_DISCOVERIES,
    STATE_WAND_MENU, STATE_SCROLL_MENU, STATE_IDENTIFY_MENU, STATE_COOK_MENU,
    STATE_CONFIRM_EXIT, STATE_EXIT_QUEST, STATE_ABANDON_QUEST, STATE_CHICKEN,
    STATE_VICTORY, STATE_DEAD, STATE_REVIEW_MISSED,
    STATE_TARGET, STATE_EAT_MENU, STATE_QUAFF_MENU, STATE_HELP, STATE_LORE,
    STATE_SPELL_MENU, STATE_HINT, STATE_EXAMINE,
    STATE_ENCYCLOPEDIA, STATE_DROP_MENU, STATE_DROP_GOLD_INPUT, STATE_DROP_QTY_INPUT,
    STATE_STORY_POPUP, STATE_MYSTERY_APPROACH, STATE_SHOP, STATE_POWER_MENU,
    STATE_HACK_REALITY, STATE_XYZZY_INPUT, STATE_XYZZY_CONFIRM,
    STATE_THROW_MENU, STATE_QUIRKS, STATE_CHARACTER_SHEET,
    STATE_NPC_ENCOUNTER, STATE_COW_ENCOUNTER, STATE_EMBERPUP, STATE_JUDGMENT, STATE_STUDY,
    STATE_BOCOCHO, STATE_RACE,
    STATE_INTERCESSION_PROMPT, STATE_PET_NAME_INPUT, STATE_PRAYER_MENU,
    STATE_BOON_MENU,
    STATE_PET_MENU, STATE_PET_FEED, STATE_PET_HEAL, STATE_PET_SPECIALS,
    STATE_QA_WARP_INPUT, STATE_MESSAGE_LOG, STATE_TOPIC_CARD,
    STATE_ASK, STATE_LOADOUTS, STATE_MANIFEST_MENU,
)


_MODIFIER_KEYS = frozenset((
    pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
    pygame.K_LALT, pygame.K_RALT, pygame.K_LGUI, pygame.K_RGUI, pygame.K_MODE,
    pygame.K_CAPSLOCK, pygame.K_NUMLOCK, pygame.K_SCROLLLOCK,
))

# The keys that move the Kit's or the character sheet's selection: moving
# off the item the last action was about takes its "Result" note away
# (Brandon 2026-11-16: "no matter what item I'm on, that line says 'It is
# the Duck of Doom. You sense a dark aura.'").
_ITEM_NAV_KEYS = frozenset((
    pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_PAGEUP,
    pygame.K_PAGEDOWN, pygame.K_HOME, pygame.K_END, pygame.K_TAB,
    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
))


def _command_char(event) -> str:
    """The character a key press means as a map command. With Caps Lock on
    the system sends 'E' for a plain e (and, on most systems, 'e' for
    Shift+e); a command's case is the Shift key's alone, so a plain e is
    still the equip menu and Shift+E the Loadouts. Anything that is not a
    letter, or a press without Caps Lock, is the character as sent."""
    uni = str(getattr(event, 'unicode', '') or '')
    try:
        mod = int(getattr(event, 'mod', 0) or 0)
    except (TypeError, ValueError):
        mod = 0
    if len(uni) == 1 and uni.isalpha() and mod & pygame.KMOD_CAPS:
        return uni.upper() if mod & pygame.KMOD_SHIFT else uni.lower()
    return uni


class InputMixin:
    # ------------------------------------------------------------------
    # Top-level event router
    # ------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            # A QUIT can come from the window-X, the confirm-exit dialog (which
            # sets _quit_confirmed before posting it), OR a SPURIOUS OS/display
            # event (monitor sleep, focus loss, RDP, screensaver) that must NOT
            # silently end the run. Only a confirmed quit -- or the death/victory
            # screens -- exits outright; anything else routes to the VISIBLE
            # confirm dialog so a stray QUIT can be cancelled, and is logged so a
            # "the window just closed" report names itself.
            if getattr(self, '_quit_confirmed', False):
                return False
            if (self.state in (STATE_DEAD, STATE_VICTORY, STATE_REVIEW_MISSED)
                    or getattr(self, '_run_over', False)):
                # The window's X closes the game, here as anywhere: main()
                # sends a finished run back to the title only for Esc. A run
                # that is over (the missed-question review, a popup after
                # death) has nothing to save: no "Save & Exit" dialog for a
                # dead hero.
                self._window_closed = True
                return False
            if self.state != STATE_CONFIRM_EXIT:
                try:
                    from game_log import log_info
                    log_info(f"QUIT event received in state={self.state} -> routed to "
                             f"confirm-exit (NOT exiting). If you didn't click the X, "
                             f"this was a spurious OS/display/focus event.")
                except Exception:
                    pass
                # Remember where we were: cancelling the dialog must put the
                # player back in the same state. Dropping to STATE_PLAYER
                # abandoned an in-progress quiz without firing its callback.
                # And when: a timed question's clock does not stop for the
                # dialog (_leave_confirm_exit charges the time it was up).
                self._state_before_exit = self.state
                self._exit_dialog_opened_at = time.monotonic()
                self.state = STATE_CONFIRM_EXIT
            return True
        if event.type in (pygame.WINDOWRESIZED, pygame.WINDOWSIZECHANGED):
            # WINDOWSIZECHANGED fires for every size change (API calls,
            # maximise, fullscreen), usually alongside WINDOWRESIZED: act only
            # on a size the layout does not already have. A drag queues many
            # sizes; each one across a scale step re-cut the art kit (~300
            # ms). Only the size the window has NOW is laid out: a queued
            # older size is skipped (main()'s per-frame check catches up).
            import layout as _layout
            if (event.x, event.y) == (_layout.WINDOW_W, _layout.WINDOW_H):
                return True
            surf = pygame.display.get_surface()
            if surf is not None and surf.get_size() != (event.x, event.y):
                return True
            self.on_resize(event.x, event.y)
            return True
        if event.type == pygame.MOUSEWHEEL and self.state == STATE_KIT:
            # The wheel scrolls the Kit's Selected Comparison pane (Brandon
            # 2026-11-16: "there's no way to scroll on the comparison panel").
            self._kit_detail_scroll = max(
                0, int(getattr(self, '_kit_detail_scroll', 0) or 0)
                - int(getattr(self, '_kit_detail_step', 3)) * int(event.y or 0))
            return True
        if event.type != pygame.KEYDOWN:
            return True

        key = event.key
        # A modifier pressed on its own is not a key press: "any key" story
        # popups closed on a bare Alt (Alt+Tab lost the story) or Shift.
        if key in _MODIFIER_KEYS:
            return True
        # Keypad Enter is Enter everywhere (most screens only knew K_RETURN).
        if key == pygame.K_KP_ENTER:
            key = pygame.K_RETURN

        if key == pygame.K_F11:
            # A display that refuses full screen raises pygame.error; left to
            # the frame's recovery handler it failed the question on screen.
            try:
                pygame.display.toggle_fullscreen()
            except pygame.error:
                self.add_message("Full screen is not available on this display.", 'warning')
                return True
            # Whatever events the toggle does or does not send, lay out for
            # the size the window now really has (FOUNDATION_REVIEW 3.3).
            surf = pygame.display.get_surface()
            if surf is not None:
                self.on_resize(*surf.get_size())
            return True
        if key == pygame.K_F5:
            import music as _music
            # Mid-song (a dish's: game_songs), F5 mutes the song or brings
            # it back; its power keeps its time either way.
            _mon = self._song_f5()
            if _mon is None:
                _mon = _music.toggle()
            self.add_message(f"Music: {'On' if _mon else 'Off'}. (F5 switches it.)", 'info')
            return True
        if key == pygame.K_F10:
            _on = _snd.toggle()
            if _on:
                _snd.play('toggle')
            self.add_message(f"Sound: {'On' if _on else 'Off'}. (F10 switches it.)", 'info')
            return True
        # The debug overlay (raw ids, monster health) is a developer's tool:
        # it was live for every player in every state, quizzes included.
        if key == pygame.K_F2 and os.environ.get('PQ_QA_MODE'):
            self._debug_overlay = not self._debug_overlay
            return True

        if key == pygame.K_ESCAPE:
            # The yes / no prompt and the Loadouts screen read Escape
            # themselves (game_dressing.py): a kit name being typed is
            # cancelled first, and an interrupted dressing stops.
            if self.state == STATE_ASK:
                self._ask_input(key)
                return True
            if self.state == STATE_LOADOUTS:
                self._loadouts_input(key, '')
                return True
            if self.state == STATE_QUIZ:
                if getattr(self, '_necro_qs', None) is not None:
                    # The Necronomicon runs its own mini-quiz without
                    # start_quiz; resolve it through its own path (an
                    # unfinished recital counts as a failure).
                    self._necro_complete()
                elif self.quiz_engine.state == QuizState.ASKING:
                    # Give up on the question being asked: a forfeit, the
                    # same one an exit save settles. Chain quizzes keep the
                    # chain already earned; in a play-all quiz (senet) this
                    # round and every one still to come is lost and pays
                    # its cost. Ending the quiz outright skipped those.
                    self.quiz_engine.forfeit()
                elif self.quiz_engine.state in (QuizState.COMPLETE, QuizState.IDLE):
                    # Safety net: the quiz is over but a callback forgot to
                    # leave STATE_QUIZ. Never trap the player here.
                    self.state = STATE_PLAYER
                # During the result flash ESC does nothing: the answer is
                # already in, and forcing a failure here turned a correct
                # answer into a failed quiz.
                return True
            if self.state == STATE_EMBERPUP:
                # Its own screen decides: back from the food list, or leave.
                self._emberpup_input(key)
                return True
            if self.state == STATE_MOOBLE:
                # His screen decides: leave him be, or close a line.
                self._mooble_input(key)
                return True
            if self.state == STATE_MOOBLE_DANCE:
                # Practice stops; a dance-off is danced through. (Its own
                # keys decide, and nothing after them: the merge of the race
                # dropped this return, so Esc that closed a card back to play
                # fell through to the exit prompt.)
                self._mooble_dance_key(key)
                return True
            if self.state == STATE_BOCOCHO:
                # The racing camp's screen decides (bococho_encounter.py).
                self._bococho_input(key)
                return True
            if self.state == STATE_RACE:
                # Esc between legs asks whether to leave the race (game_race.py).
                self._race_input(key)
                return True
            if self.state == STATE_QUIZ_CONTEXT:
                # Close the context modal (back to the quiz); the dedicated
                # handler below also serves C/RET/SPACE for the same transition.
                self.quiz_engine.resume_timer()
                self.state = STATE_QUIZ
                return True
            if self.state == STATE_TOPIC_CARD:
                # Back to the screen that opened the card (the missed
                # questions, the Lore Codex), not to play.
                self._topic_card_input(key)
                return True
            if self.state == STATE_ENCYCLOPEDIA:
                # Its own screen steps back, as its footer says: article ->
                # list -> categories -> play. (The generic close below shut the
                # whole book from an article that said "ESC: list".) A page
                # opened by O on a creature goes straight back to play.
                self._encyclopedia_input(key)
                return True
            if (self.state == STATE_IDENTIFY_MENU
                    and getattr(self, '_scroll_identify_pending', False)):
                # A read Scroll of Identify: Esc wastes its revelation. The
                # generic close below kept the flag, so the next identify
                # was free.
                self._identify_menu_input(pygame.K_ESCAPE)
                return True
            if self.state in (STATE_EQUIP_MENU, STATE_KIT, STATE_DISCOVERIES,
                              STATE_WAND_MENU, STATE_SCROLL_MENU,
                              STATE_IDENTIFY_MENU, STATE_COOK_MENU,
                              STATE_CONFIRM_EXIT, STATE_TARGET,
                              STATE_EXIT_QUEST, STATE_ABANDON_QUEST, STATE_CHICKEN,
                              STATE_EAT_MENU, STATE_QUAFF_MENU, STATE_THROW_MENU,
                              STATE_HELP, STATE_LORE,
                              STATE_SPELL_MENU, STATE_HINT, STATE_HACK_REALITY,
                              STATE_XYZZY_INPUT, STATE_XYZZY_CONFIRM, STATE_QUIRKS,
                              STATE_COW_ENCOUNTER,
                              STATE_CHARACTER_SHEET,
                              STATE_EXAMINE, STATE_ENCYCLOPEDIA,
                              STATE_DROP_MENU, STATE_DROP_GOLD_INPUT, STATE_DROP_QTY_INPUT,
                              STATE_MYSTERY_APPROACH, STATE_SHOP,
                              STATE_POWER_MENU, STATE_MANIFEST_MENU, STATE_STUDY,
                              STATE_PET_MENU, STATE_MESSAGE_LOG,
                              STATE_INTERCESSION_PROMPT, STATE_PRAYER_MENU,
                              STATE_JUDGMENT):
                if self.state == STATE_MYSTERY_APPROACH:
                    self._active_mystery_altar = None
                if self.state == STATE_TARGET:
                    self._throw_targeting = False
                    self._throw_potion = None
                    self._observe_targeting = False
                    self._wand_targeting = False
                    self._pending_wand = None
                    self._power_targeting = False
                    self._pending_power = None
                    self._pet_special_targeting = False
                    self._pending_pet_special = None
                    self._pending_pet_special_pet = None
                    # Cancelling mid-targeted-spell gives back what the aim
                    # cost: the MP paid, or the free cast if it was free.
                    _pending_spell = getattr(self, '_pending_spell', None)
                    if _pending_spell is not None and self._refund_pending_spell():
                        try:
                            self.add_message(
                                f"You hold the {_pending_spell.get('name', 'spell')} unspoken — your magic returns.",
                                'info')
                        except (AttributeError, TypeError):
                            pass
                if self.state == STATE_CONFIRM_EXIT:
                    self._leave_confirm_exit()
                    return True
                self.state = STATE_PLAYER
                # Leaving a lore page or quantity prompt that a Kit /
                # character-sheet action opened: back to that screen.
                if getattr(self, '_item_screen_return', None):
                    self._item_screen_resume()
                return True
            if self.state == STATE_BOON_MENU:
                # A gate boss's gifts cannot be declined; Escape waits.
                return True
            if self.state == STATE_STORY_POPUP:
                self._close_story_popup()      # the next queued popup, or back to play
                return True
            if self.state == STATE_NPC_ENCOUNTER:
                # Cancel the moral encounter cleanly — the NPC stays on the
                # floor so the player can return later. _close_npc_encounter
                # (with resolved=False) clears all overlay state without
                # consuming the encounter.
                # ...unless the choice has already been made. Cost, reward and
                # karma are applied when the option is picked; Esc on the
                # outcome screen used to close as "unresolved", leaving the
                # NPC in place to be milked again (free karma, +2 INT a loop).
                # The encounter's own handler decides (ENG-07, SAV-04): it
                # refuses Esc in a hostile scene before a choice, and Esc on
                # the item picker goes back to the options. Handling it here
                # used to close the scene whatever its phase.
                if hasattr(self, '_npc_encounter_input'):
                    self._npc_encounter_input(pygame.K_ESCAPE)
                else:
                    self.state = STATE_PLAYER
                return True
            if self.state == STATE_PLAYER:
                self._state_before_exit = STATE_PLAYER
                self.state = STATE_CONFIRM_EXIT
                return True
            if self.state == STATE_REVIEW_MISSED:
                self.state = STATE_DEAD
                return True
            if self.state in (STATE_DEAD, STATE_VICTORY):
                if getattr(self, '_end_story_open', False):
                    self._end_story_open = False      # back to the score page
                    return True
                return False
            if self.state == STATE_PET_NAME_INPUT:
                # ESC on pet-name popup: skip naming, keep default species name.
                self._pet_name_input(key, '')
                return True
            if self.state in (STATE_PET_FEED, STATE_PET_HEAL, STATE_PET_SPECIALS):
                # ESC on a pet sub-menu returns to the main pet menu.
                self.state = STATE_PET_MENU
                return True
            if self.state == STATE_QA_WARP_INPUT:
                self.state = STATE_PLAYER
                self._qa_warp_input = ''
                return True
            return False

        if self.state == STATE_PLAYER:
            # The character the key means as a command: Shift decides a
            # letter's case, never Caps Lock (bug bash WB-A01: with Caps
            # Lock on, e, s, c and p opened the Loadouts, took a stance,
            # opened the coat picker and the pet menu).
            uni = _command_char(event)
            # Asleep or paralysed: the stairs and the character sheet (where
            # gear can be dropped or swapped) are actions too. They skipped
            # the check in _player_input, so a paralysed hero could flee
            # down the stairs. Help (?) only reads, and stays open.
            if (uni in ('>', '<', '@', 'P', 'E', 'S', 'C', 'R', 'O', 'L')
                    and self._helpless_turn(reading=uni == '@')):
                return True
            # Keys checked by unicode to handle shift-modified chars
            if uni == '>':
                self._descend_stairs()
                return True
            if uni == '<':
                self._ascend_stairs()
                return True
            if uni == '?':
                self._help_page = self._help_scroll = 0
                self.state = STATE_HELP
                return True
            if uni == '@':
                self._open_character_sheet()
                return True
            if uni == '|':
                # Shift+\ on layouts that send '|' without K_BACKSLASH.
                self._start_divine_intercession()
                return True
            if uni == 'P':
                # Shift+P opens the pet menu (lowercase p is pickup/disarm).
                self._open_pet_menu()
                return True
            if uni == 'E':
                # Shift+E: the Loadouts, three saved kits (lowercase e is
                # the equip menu; game_dressing.py).
                self._open_loadouts()
                return True
            if uni == 'S':
                # Shift+S: Press or Guard, the next stance, one turn (lowercase
                # s swaps weapons; stance.py, game_arsenal.py).
                self._cycle_stance()
                return True
            if uni == 'C':
                # Shift+C: coat the weapon in your hand from the pack
                # (lowercase c cooks; coatings.py, game_arsenal.py).
                self._open_coat_menu()
                return True
            if uni == 'R':
                # Shift+R: ride the Bococho, or climb down (lowercase r reads;
                # game_riding.py).
                self._toggle_ride()
                return True
            if uni == 'O':
                # Shift+O: put out the light in the Off hand, or light it
                # again, at no cost in time (lowercase o observes;
                # game_lights.py).
                self._toggle_light()
                return True
            if uni == 'L':
                # Shift+L: a light into the off hand, or away and the shield
                # back on, one turn (lowercase l is the message log;
                # game_lights._swap_light).
                self._swap_light()
                return True
            if uni == 'G' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: Gilt Varro's racing camp set up in this
                # room, with two Sunroots; again, two more Sunroots
                # (bococho_encounter.py).
                self._qa_bococho()
                return True
            if uni == 'T' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: every coating and flask, the named
                # counters and a two-hander into the pack (game_arsenal).
                self._qa_arsenal_sampler()
                return True
            if uni == 'I' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: toggle immortality. No quiz, no Journal entry.
                self.player.immortal = not getattr(self.player, 'immortal', False)
                state_str = "ON" if self.player.immortal else "OFF"
                self.add_message(f"[QA] Immortal mode {state_str}.", 'info')
                return True
            if uni == 'W' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: open floor-warp prompt.
                self._qa_warp_input = ''
                self.state = STATE_QA_WARP_INPUT
                return True
            if uni == 'F' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: one monster family tier more (the
                # nearest creature's family, or every family), with its news.
                self._qa_family_tier()
                return True
            if uni == 'M' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the lowest philosophy tier not yet
                # mastered is one question short, so the next identify at
                # that tier earns its trait (philosophy_mastery.py).
                self._qa_philosophy_tier()
                return True
            if uni == 'X' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: this floor built again, held by the
                # next family that has Clan Marks (its seat, signs, traps and
                # stash), the map shown (game_clan_marks._qa_clan_marks).
                self._qa_clan_marks()
                return True
            if uni == 'A' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: Dungeon Alive at a glance on this floor
                # (its domain, clan, band, hazards and lore fixtures, the map
                # shown); a second press sets a war-band down if it has none.
                self._qa_alive_sampler()
                return True
            if uni == 'Q' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: Old Nickel, who wears the Bloomleaf
                # Cloak, set down near the hero; again, the cloak into the
                # pack (emberpup_encounter.BloomleafMixin).
                self._qa_bloomleaf()
                return True
            if uni == '$' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: a heap of gold, one of every treasure
                # and a trader with gems and the draught, to test coin weight.
                self._qa_treasure_sampler()
                return True
            if uni == 'D' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the Mooble in a cave beside this room,
                # a Starnut and a Starnut Tart in the pack; again, another
                # tart and no wait before the next dance (mooble_encounter).
                self._qa_mooble()
                return True
            if uni == 'U' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: an Unusual Soul Sphere in the pack, to
                # throw and meet Dad and his song (game_songs.py).
                self._qa_unusual_sphere()
                return True
            if uni == 'N' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the math streak one right answer short
                # of Math is Cool; once earned, its cooldown ready again
                # (game_songs.py).
                self._qa_math_is_cool()
                return True
            if uni == 'K' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the Stray Kids idol beside the hero;
                # pressed again, the photo in the pack (game_stray_kids.py).
                self._qa_stray_kids()
                return True
            if uni == 'H' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the next path beside the hero (Robin
                # Hood's bridge, the sleepers under the hill, Heimdall,
                # Roland, Merlin's stone); after the last, every horn in the
                # pack, ready (lowercase h harvests; game_horns._qa_horns).
                self._qa_horns()
                return True
            if uni == 'J' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the next lure beside the hero, the
                # Crying Girl first, once in each of its truths
                # (game_encounters._qa_lures; the encounter review).
                self._qa_lures()
                return True
            if uni == 'Y' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the next of the MONSTERS AND MAGIC kinds
                # (2026-11-19) set down beside the hero (game_lore_powers).
                self._qa_mm_kinds()
                return True
            if uni == 'B' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: every MONSTERS AND MAGIC spell learned,
                # two of each new scroll, potion and oil, the two wands and
                # the Sceptre of Agamemnon in the pack, MP full
                # (game_wards._qa_magic_sampler).
                self._qa_magic_sampler()
                return True
            if uni == 'V' and getattr(self.player, 'qa_tools', False):
                # Titivillus QA build: the Dreamspun Sketchbook in the pack,
                # every kind it can draw up to max(10, floor + 5) studied and
                # Manifest ready (lowercase v is the powers menu;
                # game_manifest._qa_manifest).
                self._qa_manifest()
                return True
            self._player_input(key)
        elif self.state == STATE_TARGET:
            self._target_input(key)
        elif self.state == STATE_QUIZ:
            self._quiz_input(key)
        elif self.state == STATE_QUIZ_CONTEXT:
            self._quiz_context_input(key)
        elif self.state == STATE_EQUIP_MENU:
            self._equip_menu_input(key)
        elif self.state == STATE_KIT:
            _was = self._kit_selected()[1] if key in _ITEM_NAV_KEYS else None
            self._kit_input(key)
            self._item_feedback_moved(key, _was, (getattr(self, '_kit_tab', 0),
                                                  self._kit_selected()[1]))
        elif self.state == STATE_DISCOVERIES:
            self._discoveries_input(key)
        elif self.state == STATE_WAND_MENU:
            self._wand_menu_input(key)
        elif self.state == STATE_SCROLL_MENU:
            self._scroll_menu_input(key)
        elif self.state == STATE_SPELL_MENU:
            self._spell_menu_input(key)
        elif self.state == STATE_IDENTIFY_MENU:
            self._identify_menu_input(key)
        elif self.state == STATE_COOK_MENU:
            self._cook_menu_input(key)
        elif self.state == STATE_MANIFEST_MENU:
            self._manifest_input(key)
        elif self.state == STATE_EAT_MENU:
            self._eat_menu_input(key)
        elif self.state == STATE_QUAFF_MENU:
            self._quaff_menu_input(key)
        elif self.state == STATE_THROW_MENU:
            self._throw_menu_input(key)
        elif self.state == STATE_INTERCESSION_PROMPT:
            self._intercession_prompt_input(key)
        elif self.state == STATE_BOON_MENU:
            self._boon_menu_input(key)
        elif self.state == STATE_PRAYER_MENU:
            self._prayer_menu_input(key)
        elif self.state == STATE_HELP:
            self._help_input(key)
        elif self.state == STATE_LORE:
            self._lore_input(key)
        elif self.state == STATE_EXAMINE:
            self._examine_menu_input(key)
        elif self.state == STATE_ENCYCLOPEDIA:
            self._encyclopedia_input(key)
        elif self.state == STATE_HINT:
            self.state = STATE_PLAYER   # any key dismisses hint overlay
        elif self.state == STATE_HACK_REALITY:
            self.state = STATE_PLAYER   # any key dismisses hack reality overlay
        elif self.state == STATE_XYZZY_INPUT:
            self._xyzzy_input(key, event.unicode)
        elif self.state == STATE_PET_NAME_INPUT:
            self._pet_name_input(key, event.unicode)
        elif self.state == STATE_PET_MENU:
            self._pet_menu_input(key)
        elif self.state == STATE_PET_FEED:
            self._pet_feed_input(key)
        elif self.state == STATE_PET_HEAL:
            self._pet_heal_input(key)
        elif self.state == STATE_PET_SPECIALS:
            self._pet_specials_input(key)
        elif self.state == STATE_QA_WARP_INPUT:
            self._qa_warp_input_handler(key, event.unicode)
        elif self.state == STATE_MESSAGE_LOG:
            self._message_log_input(key)
        elif self.state == STATE_XYZZY_CONFIRM:
            self._xyzzy_confirm_input(key)
        elif self.state == STATE_QUIRKS:
            self._quirks_input(key)
        elif self.state == STATE_COW_ENCOUNTER:
            self._cow_encounter_input(key)
        elif self.state == STATE_EMBERPUP:
            self._emberpup_input(key)
        elif self.state == STATE_MOOBLE:
            self._mooble_input(key)
        elif self.state == STATE_MOOBLE_DANCE:
            self._mooble_dance_key(key)
        elif self.state == STATE_BOCOCHO:
            self._bococho_input(key)
        elif self.state == STATE_RACE:
            self._race_input(key)
        elif self.state == STATE_CHARACTER_SHEET:
            _was = self._charsheet_selection()[2] if key in _ITEM_NAV_KEYS else None
            self._character_sheet_input(key)
            if self.state == STATE_CHARACTER_SHEET:
                self._item_feedback_moved(key, _was, (None, self._charsheet_selection()[2]))
        elif self.state == STATE_DROP_MENU:
            self._drop_menu_input(key)
        elif self.state == STATE_DROP_GOLD_INPUT:
            self._drop_gold_input(key, event.unicode)
        elif self.state == STATE_DROP_QTY_INPUT:
            self._drop_qty_input(key, event.unicode)
        elif self.state == STATE_STORY_POPUP:
            if not self._story_scroll_key(key):  # Up / Down, where there is more to read
                self._close_story_popup()        # any other key advances (the next queued popup)
        elif self.state == STATE_CONFIRM_EXIT:
            self._confirm_exit_input(key)
        elif self.state == STATE_EXIT_QUEST:
            self._exit_quest_input(key)
        elif self.state == STATE_ABANDON_QUEST:
            self._abandon_quest_input(key)
        elif self.state == STATE_CHICKEN:
            self._chicken_input(key)
        elif self.state == STATE_MYSTERY_APPROACH:
            self._mystery_approach_input(key, event.unicode)
        elif self.state == STATE_SHOP:
            self._shop_input(key)
        elif self.state == STATE_POWER_MENU:
            self._power_menu_input(key)
        elif self.state == STATE_NPC_ENCOUNTER:
            self._npc_encounter_input(key)
        elif self.state == STATE_JUDGMENT:
            self._judgment_input(key)
        elif self.state == STATE_STUDY:
            self._study_input(key)
        elif self.state in (STATE_DEAD, STATE_VICTORY):
            if self._end_story_input(key):
                pass
            elif (self.state == STATE_DEAD and key == pygame.K_r
                    and self.missed_questions):
                self._review_idx = 0
                self.state = STATE_REVIEW_MISSED
        elif self.state == STATE_TOPIC_CARD:
            self._topic_card_input(key)
        elif self.state == STATE_ASK:
            self._ask_input(key)
        elif self.state == STATE_LOADOUTS:
            self._loadouts_input(key, event.unicode)
        elif self.state == STATE_REVIEW_MISSED:
            if key == pygame.K_c and self.missed_questions:
                idx = max(0, min(getattr(self, '_review_idx', 0), len(self.missed_questions) - 1))
                self._open_missed_card(self.missed_questions[idx], STATE_REVIEW_MISSED)
            elif key == pygame.K_PAGEUP:
                self._review_scroll = max(0, getattr(self, '_review_scroll', 0) - 8)
            elif key == pygame.K_PAGEDOWN:
                self._review_scroll = getattr(self, '_review_scroll', 0) + 8
            elif key in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_SPACE, pygame.K_RETURN):
                self._review_idx = min(self._review_idx + 1, len(self.missed_questions) - 1)
                self._review_scroll = 0
            elif key in (pygame.K_LEFT, pygame.K_UP):
                self._review_idx = max(0, self._review_idx - 1)
                self._review_scroll = 0

        return True

    # ------------------------------------------------------------------
    # Main player-turn input
    # ------------------------------------------------------------------

    _MOVE_KEYS = {
        pygame.K_UP:    (0, -1),
        pygame.K_DOWN:  (0,  1),
        pygame.K_LEFT:  (-1, 0),
        pygame.K_RIGHT: (1,  0),
        # The keypad arrows (Num Lock off sends these too).
        pygame.K_KP8:   (0, -1),
        pygame.K_KP2:   (0,  1),
        pygame.K_KP4:   (-1, 0),
        pygame.K_KP6:   (1,  0),
    }

    # Keys that only show something: off his feet, he may still read them.
    _READING_KEYS = frozenset((
        pygame.K_SLASH, pygame.K_QUESTION, pygame.K_x, pygame.K_b, pygame.K_o, pygame.K_k,
        pygame.K_j, pygame.K_SEMICOLON, pygame.K_l, pygame.K_w, pygame.K_TAB,
    ))

    def _helpless_turn(self, reading: bool = False) -> bool:
        """Asleep or paralysed, no key does anything and the turn passes
        (damage still wakes a sleeper: Player.take_damage); knocked down,
        any key but a reading one stands him up. True when that happened.
        Every other effect is asked where its action is committed
        (game_effects.EffectsMixin._gate)."""
        p = self.player
        if (p.has_effect('sleeping') or p.has_effect('paralyzed')
                or (p.has_effect('knocked_down') and not reading)):
            return not self._gate('wait')
        return False

    def _player_input(self, key: int):

        if self._helpless_turn(reading=key in self._READING_KEYS):
            return

        if key == pygame.K_PERIOD:
            qs = getattr(self, 'quirk_system', None)
            # "Near" means in sight, not anywhere on the floor.
            near = any(self._sees_monster(m) for m in self.monsters)
            if qs:
                qs.on_wait(near_monsters=near)
            # Meditation: restore 1 MP when waiting if no monsters are adjacent
            _adj_monsters = [
                m for m in self.monsters
                if m.alive and abs(m.x - self.player.x) <= 1 and abs(m.y - self.player.y) <= 1
            ]
            if (not _adj_monsters and self.player.mp < self.player.max_mp
                    and self.player.meditation_left(self.dungeon_level) > 0):
                from floor_curve import MEDITATE_PERIOD
                self._meditate_count = getattr(self, '_meditate_count', 0) + 1
                if self._meditate_count >= MEDITATE_PERIOD:
                    self._meditate_count = 0
                    self.player.meditate(1, self.dungeon_level)
                    if self.player.meditation_left(self.dungeon_level) > 0:
                        self.add_message("You meditate. (+1 MP)", 'info')
                    else:
                        self.add_message(
                            "You meditate. (+1 MP) This floor's quiet is spent for "
                            "good. Another floor has its own.", 'warning')
                else:
                    self.add_message("You meditate...", 'info')
            else:
                self.add_message("You wait.", 'info')
            # Chain-equip passive: unseen_when_still (Helm of Hades T5) increments
            # the no-move counter; reset by any subsequent _do_move.
            self.player._chain_no_move_counter = (
                getattr(self.player, '_chain_no_move_counter', 0) + 1)
            self._rest_gawain()     # Ring of Gawain T5: a rest is his morning
            # A rest, for the monsters that prey on one (senses.note_rest: Old
            # Nickel darts in on a resting hero). This turn is the one about
            # to pass.
            import senses as _senses_rest
            _senses_rest.note_rest(self.player, self.turn_count + 1)
            # Waiting makes you hungry like walking does. It cost nothing,
            # so any wound could be slept off for free between fights.
            self._tick_sp()
            import habits as _habits_rest
            _habits_rest.hero_rest(self)     # a rest seen by a clever foe (src/habits.py)
            self._advance_turn()
            return

        if key in (pygame.K_g, pygame.K_COMMA):
            self._pickup()
            return
        if key == pygame.K_e:
            self._open_equip_menu()
            return
        if key == pygame.K_s:
            # S: the weapon in your hand and the one At Your Back change
            # places, in one turn (game_dressing._swap_weapons).
            self._swap_weapons()
            return
        if key == pygame.K_r:
            self._open_scroll_menu()
            return
        if key == pygame.K_z:
            self._open_wand_menu()
            return
        if key == pygame.K_u:
            self._open_eat_menu()
            return
        if key == pygame.K_q:
            self._open_quaff_menu()
            return
        if key == pygame.K_m:
            self._open_spell_menu()
            return
        if key == pygame.K_i:
            self._open_identify_menu()
            return
        if key == pygame.K_h:
            self._harvest()
            return
        if key == pygame.K_c:
            self._open_cook_menu()
            return
        if key == pygame.K_p:
            # A chest beside you (or underfoot) is picked; otherwise P
            # disarms an adjacent revealed trap. (Disarming always won, so
            # a chest beside a trap could not be opened from that side.)
            if self._find_adjacent_container() is None and self._try_disarm_trap():
                return
            self._lockpick()
            return
        if key == pygame.K_a:
            self._open_melee_targeting()
            return
        if key == pygame.K_f:
            self._open_targeting()
            return
        if key == pygame.K_t:
            self._open_throw_menu()
            return
        if key == pygame.K_BACKSLASH:
            # Shift+\ = Divine Intercession (once per run, big-ask theology
            # quiz); plain \ = simple prayer. Some layouts don't fire
            # K_BACKSLASH with SHIFT held, so we ALSO accept the '|' key
            # further down (see the event.unicode branch in handle_event).
            try:
                mods = pygame.key.get_mods()
            except pygame.error:
                mods = 0
            if mods & pygame.KMOD_SHIFT:
                self._start_divine_intercession()
            else:
                self._start_pray()
            return
        if key == pygame.K_n:
            self._start_recall_lore()
            return
        if key == pygame.K_SLASH or key == pygame.K_QUESTION:
            self._help_page = self._help_scroll = 0
            self.state = STATE_HELP
            return
        if key == pygame.K_x:
            self._open_examine_menu()
            return
        if key == pygame.K_b:
            self._open_encyclopedia()
            return
        if key == pygame.K_d:
            tile = self.dungeon.tiles[self.player.y][self.player.x]
            # On a fountain with Bronze Bull: open drop menu so player can offer it
            if tile == FOUNTAIN and any(
                    getattr(i, 'id', '') == 'bronze_bull' for i in self.player.inventory):
                self._open_drop_menu()
            # On an altar with quest items: open drop menu so player can offer
            elif tile == ALTAR and any(
                    getattr(i, 'id', '') in (
                        'eye_of_graeae', 'broken_gram',
                        'cats_footstep', 'womans_beard', 'mountain_root',
                        'fish_breath', 'bird_spittle', 'bear_sinew',
                    )
                    for i in self.player.inventory):
                self._open_drop_menu()
            # The leather scraps are offered on Vidar's altar (floor 79) and
            # nowhere else: no other altar treats them as anything but junk
            # (winning-build plan 3.7: no hint outside Recall Lore).
            elif (tile == ALTAR
                  and (self.player.x, self.player.y) == getattr(self.dungeon, 'vidar_altar_pos', None)
                  and any(getattr(i, 'id', '') == 'leather_scrap' for i in self.player.inventory)):
                self._open_drop_menu()
            elif tile in (FOUNTAIN, GRAVE, THRONE):
                self._interact_tile()
            elif tile != ALTAR and (self._parley_offer() or self._lore_fixture_offer()):
                # Beside a lore fixture (a copyist's desk, a brazen head):
                # its one question (game_lore_fixtures.py).
                pass
            elif tile == ALTAR:
                # D = DROP, even on an altar. v2.13.0: dropping on an altar
                # now triggers a passive BUC reveal (game_divine
                # ._altar_drop_reveal): truthful at karma>0 (cursed items
                # consumed), deceptive at karma<0, silent at karma==0.
                # Prayer (\ / Shift+\) still fires theology quizzes; drop
                # is friction-free.
                self._open_drop_menu()
            else:
                # Adjacent to Odin's Altar with items — allow drop for throw-over
                self._open_drop_menu()
            return
        if key == pygame.K_y:
            self._open_shop()
            return
        if key == pygame.K_v:
            self._open_power_menu()
            return
        if key == pygame.K_BACKQUOTE:
            self._open_xyzzy_input()
            return
        if key == pygame.K_w:
            self._open_quirks_screen()
            return
        if key == pygame.K_o:
            self._start_observe()
            return
        if key == pygame.K_k:
            self._open_kit_panel()
            return
        if key == pygame.K_j:
            self._open_discoveries()
            return
        if key == pygame.K_SEMICOLON:
            self._open_study_journal()
            return
        if key == pygame.K_l:
            self._open_message_log()
            return
        if key == pygame.K_TAB:
            if self.zoom_mode == 'full':
                self.zoom_mode = 'medium'
                self.add_message("Medium view. [Tab] to zoom closer.", 'info')
            elif self.zoom_mode == 'medium':
                self.zoom_mode = 'close'
                self.add_message("Close-up view. [Tab] to zoom out.", 'info')
            else:
                self.zoom_mode = 'full'
                self.add_message("Full map view. [Tab] to zoom in.", 'info')
            return

        if key not in self._MOVE_KEYS:
            return

        self._do_move(*self._MOVE_KEYS[key])

    # ------------------------------------------------------------------
    # Confirm-exit / quest-exit / chicken popups
    # ------------------------------------------------------------------

    def _confirm_exit_input(self, key: int):
        if key in (pygame.K_y, pygame.K_RETURN):
            # Save & exit cleanly -- auto-save runs in main() after the loop.
            # First settle what was in flight (a question left open is a wrong
            # answer). If that answer was the hero's last, the run is over:
            # show the death screen (the score is already recorded) instead
            # of quitting to the desktop with no word of it.
            from save_system import settle_unfinished_actions
            settle_unfinished_actions(self)
            _pl = getattr(self, 'player', None)
            _dead = _pl is not None and _pl.is_dead()
            if _dead or getattr(self, '_run_over', False):
                self._state_before_exit = None
                if _dead and self.state != STATE_DEAD:
                    if not getattr(self, '_run_over', False):
                        self.defeat_reason = 'died'
                        self._on_game_over()
                    self.state = STATE_DEAD
                return
            self._save_on_quit = True
            self._quit_confirmed = True        # this QUIT is deliberate -> actually exit
            import pygame as _pg
            _pg.event.post(_pg.event.Event(_pg.QUIT))
        elif key == pygame.K_n:
            # Exit without saving -- delete any existing save to prevent checkpointing
            self._save_on_quit = False
            self._quit_confirmed = True
            from save_system import delete_save
            delete_save(self.player_name)
            import pygame as _pg
            _pg.event.post(_pg.event.Event(_pg.QUIT))
        elif key in (pygame.K_ESCAPE, pygame.K_c):
            self._leave_confirm_exit()

    def _leave_confirm_exit(self):
        """Cancel the exit dialog and return to whatever was on screen when
        it opened (a quiz, a menu, or plain play)."""
        prior = getattr(self, '_state_before_exit', None)
        self._state_before_exit = None
        self.state = prior if prior and prior != STATE_CONFIRM_EXIT else STATE_PLAYER
        # The quiz clock is ticked only on the quiz screens, so a question
        # left open behind the dialog kept all its seconds: the window's X,
        # then "Keep playing", was a pause as long and as often as wanted.
        # The time the dialog was up is the question's time. (The context
        # card's own once-a-question pause still holds: update() keeps it.)
        opened = getattr(self, '_exit_dialog_opened_at', None)
        self._exit_dialog_opened_at = None
        qe = getattr(self, 'quiz_engine', None)
        if (opened is not None and qe is not None
                and self.state in (STATE_QUIZ, STATE_QUIZ_CONTEXT)
                and qe.state == QuizState.ASKING and getattr(qe, 'timed', False)):
            qe.update(max(0.0, time.monotonic() - opened))

    def _rest_gawain(self):
        """three_oclock (Ring of Gawain T5): a rest (the wait key) is his
        morning. The surge fills back up (Player.rest_strength) and its ebb
        starts over."""
        self.player._three_oclock_decay = 0
        try:
            from chain_passives import player_has_passive
            if not player_has_passive(self.player, 'three_oclock'):
                return
        except ImportError:
            return
        gained = self.player.rest_strength()
        if gained > 0:
            self.add_message(
                f"You rest, and Gawain's strength rises in you like the morning. "
                f"(+{gained} STR)", 'success')

    def _exit_quest_input(self, key: int):
        """Player has the Stone and is at the L1 exit."""
        if key == pygame.K_y:
            self._do_exit()
        elif key in (pygame.K_n, pygame.K_ESCAPE):
            self.state = STATE_PLAYER

    def _abandon_quest_input(self, key: int):
        """Player does NOT have the Stone and is at the L1 exit."""
        if key == pygame.K_y:
            self.state = STATE_CHICKEN
        elif key in (pygame.K_n, pygame.K_ESCAPE):
            self.state = STATE_PLAYER

    def _chicken_input(self, key: int):
        """McFly chicken popup — 1 to flee, 2 to stay and get Flux Capacitor."""
        if key == pygame.K_1:
            # "Yes, I am a coward."
            self.defeat_reason = 'fled'
            self._on_game_over()
            self._show_story_popup('exit_without_stone', STATE_DEAD)
        elif key == pygame.K_2:
            # "Nobody calls me chicken!" The Flux Capacitor comes once a
            # run ("there are no second chances"); after that the choice
            # just turns you back to the dungeon.
            self.state = STATE_PLAYER
            self._seeker_event('flux')
            if not getattr(self, '_flux_given', False):
                self._flux_given = True
                self._spawn_flux_capacitor()
            else:
                self.add_message("You turn your back on the daylight again.", 'info')

    # ------------------------------------------------------------------
    # Mystery altar approach overlay
    # ------------------------------------------------------------------

    def _mystery_approach_input(self, key: int, unicode: str):
        """Handle input while showing the mystery approach overlay."""
        if key in (pygame.K_ESCAPE, pygame.K_n):
            self.state = STATE_PLAYER
            self._active_mystery_altar = None
        elif key in (pygame.K_RETURN, pygame.K_y, pygame.K_SPACE):
            self._begin_mystery_challenge()

    # ------------------------------------------------------------------
    # XYZZY — hidden terminal text input and confirm dialog
    # ------------------------------------------------------------------

    def _xyzzy_input(self, key, unicode_char):
        """Handle typing in the XYZZY terminal."""
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        if key == pygame.K_RETURN:
            word = self._xyzzy_text.strip().lower()
            if word == 'xyzzy':
                self.state = STATE_XYZZY_CONFIRM
                self._xyzzy_confirm_sel = 0  # 0=Yes, 1=No
            elif word == 'plugh':
                # Colossal Cave's other word. Only the cipher in the hints
                # says so (an achievement; nothing else happens).
                self.add_message('A hollow voice says, "Plugh."', 'info')
                self._seeker_event('plugh')
                self.state = STATE_PLAYER
            else:
                self.add_message("Nothing happens.", 'info')
                self.state = STATE_PLAYER
            return
        if key == pygame.K_BACKSPACE:
            self._xyzzy_text = self._xyzzy_text[:-1]
            return
        # Accept printable characters (max 20 chars)
        if unicode_char and len(unicode_char) == 1 and unicode_char.isprintable() and len(self._xyzzy_text) < 20:
            self._xyzzy_text += unicode_char

    def _qa_warp_input_handler(self, key, unicode_char):
        """Titivillus QA tool: type a floor number, ENTER to warp.

        No quiz, no Journal entry — straight debug warp.
        """
        buf = getattr(self, '_qa_warp_input', '')
        if key == pygame.K_RETURN:
            try:
                target = int(buf)
            except ValueError:
                target = 0
            if 1 <= target <= 100:
                self.add_message(f"[QA] Warping to floor {target}...", 'info')
                self._qa_warp_input = ''
                self.state = STATE_PLAYER
                # Floor change preserves saved levels; use _change_level so pets
                # follow, level state saves, etc.
                self._change_level(target, enter_from_top=(target >= self.dungeon_level), via='warp')
            else:
                self.add_message("[QA] Floor must be 1-100.", 'warning')
                self._qa_warp_input = ''
                self.state = STATE_PLAYER
            return
        if key == pygame.K_BACKSPACE:
            self._qa_warp_input = buf[:-1]
            return
        if unicode_char and unicode_char.isdigit() and len(buf) < 3:
            self._qa_warp_input = buf + unicode_char

    def _end_story_input(self, key) -> bool:
        """S on the death or victory screen opens "Your Story" (and S again
        goes back to the score); Up/Down scroll it. True when used."""
        if key == pygame.K_s:
            self._end_story_open = not getattr(self, '_end_story_open', False)
            self._end_story_scroll = 0
            return True
        if not getattr(self, '_end_story_open', False):
            return False
        step = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -6,
                pygame.K_PAGEDOWN: 6}.get(key)
        if step is not None:
            self._end_story_scroll = max(0, int(getattr(self, '_end_story_scroll', 0)) + step)
        return True

    def _pet_name_input(self, key, unicode_char):
        """Handle typing in the pet-naming popup that opens when a Soul Sphere hatches."""
        pet = getattr(self, '_naming_pet', None)
        if pet is None:
            self.state = STATE_PLAYER
            return
        buf = getattr(self, '_pet_name_input_buffer', '')
        # A pet that came some other way than a Soul Sphere (the abandoned
        # Emberpup) brings its own words for the log and the Journal.
        story = getattr(self, '_naming_story', None) or {}
        if key == pygame.K_ESCAPE:
            # Skip naming — pet keeps its species name as default.
            pet.nickname = ''
            if story:
                self.add_message(story['unnamed_message'], 'success')
                self._chron('person', story['unnamed_chronicle'])
            else:
                self._chron(
                    'person',
                    f"A soul sphere hatched. {pet.species_name} emerged. "
                    "I'm not alone anymore."
                )
            self._naming_pet = None
            self._naming_story = None
            self._pet_name_input_buffer = ''
            self.state = STATE_PLAYER
            return
        if key == pygame.K_RETURN:
            name = buf.strip()
            # Empty or default-species name → no nickname (just show species).
            if name and name.lower() != pet.species_name.lower():
                pet.nickname = name
                if story:
                    self.add_message(story['named_message'].format(name=name), 'success')
                    self._chron('person', story['named_chronicle'].format(name=name))
                else:
                    self.add_message(
                        f"You name your new companion {pet.name}!",
                        'success')
                    self._chron(
                        'person',
                        f"A soul sphere hatched. I named the {pet.species_name} '{name}'. "
                        "I'm not alone anymore."
                    )
            else:
                pet.nickname = ''
                if story:
                    self.add_message(story['unnamed_message'], 'success')
                    self._chron('person', story['unnamed_chronicle'])
                else:
                    self._chron(
                        'person',
                        f"A soul sphere hatched. {pet.species_name} emerged. "
                        "I'm not alone anymore."
                    )
            self._naming_pet = None
            self._naming_story = None
            self._pet_name_input_buffer = ''
            self.state = STATE_PLAYER
            return
        if key == pygame.K_BACKSPACE:
            self._pet_name_input_buffer = buf[:-1]
            return
        # Printable characters, capped at 16 chars to keep names readable.
        if unicode_char and len(unicode_char) == 1 and unicode_char.isprintable() and len(buf) < 16:
            self._pet_name_input_buffer = buf + unicode_char

    def _xyzzy_confirm_input(self, key):
        """Handle the Yes/No confirmation dialog."""
        if key == pygame.K_ESCAPE or key == pygame.K_n:
            self.add_message("You step back from the edge of reality.", 'info')
            self.state = STATE_PLAYER
            return
        if key in (pygame.K_LEFT, pygame.K_RIGHT):
            self._xyzzy_confirm_sel = 1 - self._xyzzy_confirm_sel
            return
        if key == pygame.K_y or (key == pygame.K_RETURN and self._xyzzy_confirm_sel == 0):
            self._start_hack_reality()
            return
        if key == pygame.K_RETURN and self._xyzzy_confirm_sel == 1:
            self.add_message("You step back from the edge of reality.", 'info')
            self.state = STATE_PLAYER

    # ------------------------------------------------------------------
    # Quirks screen / character sheet
    # ------------------------------------------------------------------

    def _quirks_input(self, key: int):
        if key in (pygame.K_ESCAPE, pygame.K_w, pygame.K_RETURN, pygame.K_SPACE):
            self.state = STATE_PLAYER
            return
        data = getattr(self, '_quirks_data', []) or []
        if not data:
            return
        cur = max(0, min(getattr(self, '_quirks_sel', 0), len(data) - 1))
        if key == pygame.K_UP:
            self._quirks_sel = max(0, cur - 1)
        elif key == pygame.K_DOWN:
            self._quirks_sel = min(len(data) - 1, cur + 1)
        elif key == pygame.K_PAGEUP:
            self._quirks_sel = max(0, cur - 6)
        elif key == pygame.K_PAGEDOWN:
            self._quirks_sel = min(len(data) - 1, cur + 6)
        elif key == pygame.K_HOME:
            self._quirks_sel = 0
        elif key == pygame.K_END:
            self._quirks_sel = len(data) - 1

    def _character_sheet_input(self, key):
        if key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER
            return
        self._charsheet_clamp()
        focus = getattr(self, '_charsheet_focus', 'loadout')
        order = ['loadout', 'pack', 'actions']

        if key == pygame.K_RETURN or key == pygame.K_KP_ENTER:
            if focus == 'actions':
                self._charsheet_activate_action()
            else:
                self._charsheet_focus_actions()
            return

        filter_keys = {
            pygame.K_1: 'all',
            pygame.K_2: 'gear',
            pygame.K_3: 'food',
            pygame.K_4: 'lore',
        }
        if key in filter_keys:
            self._charsheet_set_pack_filter(filter_keys[key])
            return
        if key == pygame.K_TAB:
            try:
                mods = pygame.key.get_mods()
            except pygame.error:
                mods = 0
            delta = -1 if mods & pygame.KMOD_SHIFT else 1
            self._charsheet_cycle_pack_filter(delta)
            return

        shortcut_actions = {
            pygame.K_e: 'equip',
            pygame.K_r: 'ready',
            pygame.K_a: 'apply',
            pygame.K_u: 'unequip',
            pygame.K_i: 'identify',
            pygame.K_x: 'lore',
            pygame.K_d: 'drop',
        }
        if key in shortcut_actions:
            self._charsheet_activate_action(shortcut_actions[key])
            return

        if key == pygame.K_LEFT:
            if focus == 'actions':
                self._charsheet_focus = getattr(self, '_charsheet_action_source', 'pack')
            else:
                idx = max(0, order.index(focus) - 1) if focus in order else 0
                self._charsheet_focus = order[idx]
            self._charsheet_clamp()
            return
        if key == pygame.K_RIGHT:
            if focus in ('loadout', 'pack'):
                idx = min(len(order) - 1, order.index(focus) + 1)
                if order[idx] == 'actions':
                    self._charsheet_focus_actions()
                else:
                    self._charsheet_focus = order[idx]
            else:
                self._charsheet_focus = 'actions'
            self._charsheet_clamp()
            return

        if key == pygame.K_UP:
            if focus == 'pack':
                self._charsheet_pack_idx = max(0, getattr(self, '_charsheet_pack_idx', 0) - 1)
            elif focus == 'actions':
                self._charsheet_action_idx = max(0, getattr(self, '_charsheet_action_idx', 0) - 1)
            else:
                self._charsheet_loadout_idx = max(0, getattr(self, '_charsheet_loadout_idx', 0) - 1)
        elif key == pygame.K_DOWN:
            if focus == 'pack':
                self._charsheet_pack_idx = getattr(self, '_charsheet_pack_idx', 0) + 1
            elif focus == 'actions':
                self._charsheet_action_idx = getattr(self, '_charsheet_action_idx', 0) + 1
            else:
                self._charsheet_loadout_idx = getattr(self, '_charsheet_loadout_idx', 0) + 1
        elif key == pygame.K_PAGEUP:
            if focus == 'pack':
                self._charsheet_pack_idx = max(0, getattr(self, '_charsheet_pack_idx', 0) - 6)
            elif focus == 'actions':
                self._charsheet_action_idx = 0
            else:
                self._charsheet_loadout_idx = max(0, getattr(self, '_charsheet_loadout_idx', 0) - 6)
        elif key == pygame.K_PAGEDOWN:
            if focus == 'pack':
                self._charsheet_pack_idx = getattr(self, '_charsheet_pack_idx', 0) + 6
            elif focus == 'actions':
                self._charsheet_action_idx = 999
            else:
                self._charsheet_loadout_idx = getattr(self, '_charsheet_loadout_idx', 0) + 6
        elif key == pygame.K_HOME:
            if focus == 'pack':
                self._charsheet_pack_idx = 0
            elif focus == 'actions':
                self._charsheet_action_idx = 0
            else:
                self._charsheet_loadout_idx = 0
        elif key == pygame.K_END:
            if focus == 'pack':
                self._charsheet_pack_idx = 9999
            elif focus == 'actions':
                self._charsheet_action_idx = 9999
            else:
                self._charsheet_loadout_idx = 9999
        self._charsheet_clamp()

    # ------------------------------------------------------------------
    # Cow encounter dialog
    # ------------------------------------------------------------------

    def _cow_encounter_input(self, key: int):
        """Handle input for cow dialog."""
        if self._cow_dialog_phase == 'result':
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE):
                self.state = STATE_PLAYER
            return

        if key == pygame.K_1:
            # Feed the cow (costs an ingredient)
            from items import Ingredient
            ingredient = next(
                (i for i in self.player.inventory if isinstance(i, Ingredient)), None
            )
            # Never a trophy: feeding took the FIRST ingredient in the pack,
            # which could be a boss's heart. Ordinary cuts only.
            ingredient = next(
                (i for i in self.player.inventory if isinstance(i, Ingredient)
                 and getattr(i, 'tier_role', '') != 'trophy'), None)
            if ingredient:
                self.player.remove_from_inventory(ingredient)
                # Feeding calms her: it winds the poke count back by two, so
                # a kind player learns there is something being counted.
                self._cow_poke_count = max(0, getattr(self, '_cow_poke_count', 0) - 2)
                self.add_message(
                    f"You feed the cow your {self._display_name(ingredient)}. "
                    "She chews. Whatever was about to happen is now slightly "
                    "further off.", 'success'
                )
            else:
                self.add_message("You have nothing to feed the cow. Moo.", 'info')
            self._cow_dialog_phase = 'result'
        elif key == pygame.K_2:
            # Walk away
            import random as _rng
            self.add_message(
                _rng.choice(self._COW_MOO_MESSAGES), 'info'
            )
            self.state = STATE_PLAYER
        elif key == pygame.K_3:
            # Poke the cow
            self._cow_poke_count += 1
            if self._cow_poke_count >= 10:
                self._enter_cow_level()
            else:
                import random as _rng
                msg = self._COW_POKE_MESSAGES[
                    min(self._cow_poke_count - 1, len(self._COW_POKE_MESSAGES) - 1)
                ]
                self.add_message(msg, 'info')
                self._cow_dialog_phase = 'result'
        elif key == pygame.K_ESCAPE:
            self.state = STATE_PLAYER

    # ------------------------------------------------------------------
    # NPC encounter (multi-phase)
    # ------------------------------------------------------------------

    def _story_scroll_key(self, key: int) -> bool:
        """Up / Down on a story popup or set-piece page too long to fit
        (game_render._ui_story_page notes one as it draws it): True when the
        key scrolled it. Where all of it fits they do what they always did."""
        held = self.__dict__.get('_story_page')
        if not held:
            return False
        if key in (pygame.K_UP, pygame.K_DOWN):
            held['at'] = max(0, held['at'] + (1 if key == pygame.K_DOWN else -1))
            return True
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
            self._story_page = None             # it turns: the next starts at its top
        return False

    def _npc_encounter_input(self, key: int):
        """Handle input during NPC encounter — multi-phase flow."""
        enc = self._npc_encounter_active
        if enc is None:
            self.state = STATE_PLAYER
            return

        phase = self._npc_encounter_phase
        if phase in ('text', 'outcome') and key in (pygame.K_UP, pygame.K_DOWN):
            # A page too long to fit scrolls (game_render._npc_draw_story
            # holds it inside the page).
            step = 1 if key == pygame.K_DOWN else -1
            self._npc_text_scroll = max(0, getattr(self, '_npc_text_scroll', 0) + step)
            return

        # ── Phase: TEXT (encounter description) ───────────────────
        if phase == 'text':
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self._npc_show_options()
            elif key == pygame.K_ESCAPE and enc.get('hostile') and not self._npc_committed():
                self.add_message("There is no walking away from this.", 'warning')
            elif key == pygame.K_ESCAPE:
                # Before any choice the NPC stays; after a step of a 'then:
                # options' encounter, leaving resolves it.
                self._close_npc_encounter(resolved=self._npc_committed())
            return

        # ── Phase: OPTIONS (choose 1-4 of the visible options) ───
        if phase == 'options':
            if key == pygame.K_ESCAPE and enc.get('hostile') and not self._npc_committed():
                # A hostile scene (the dead come for what is owed) has no
                # walk-away: one of its choices must be made.
                self.add_message("There is no walking away from this.", 'warning')
                return
            if key == pygame.K_ESCAPE:
                # Before any choice the NPC stays; after one (a 'then:
                # options' encounter back at its list) it is resolved.
                self._close_npc_encounter(resolved=self._npc_committed())
                return

            key_to_idx = {
                pygame.K_1: 0, pygame.K_KP1: 0,
                pygame.K_2: 1, pygame.K_KP2: 1,
                pygame.K_3: 2, pygame.K_KP3: 2,
                pygame.K_4: 3, pygame.K_KP4: 3,
            }
            idx = key_to_idx.get(key)
            # Keys map to the VISIBLE options (hidden ones never take a key).
            visible = self._npc_visible_options()
            if idx is None or idx >= len(visible):
                return

            raw_idx, opt = visible[idx]
            cost = opt.get('cost')

            # Check if player can pay the cost
            from npc_encounters import can_pay_cost, get_inventory_filter
            # "Gold" means the whole purse: coin, and treasure at what a
            # trader would give for it (game_purse._purse_wealth).
            can_pay, fail_msg = can_pay_cost(self.player, cost, self._purse_wealth(),
                                             self.dungeon_level)
            # "Return the item" options: can_pay_cost defers this check to the
            # caller, and nobody made it, so the reward was paid even if the
            # item had been dropped or sold. Require it in the pack or worn.
            if can_pay and cost and cost.get('type') == 'triggered_item':
                from game_divine import _iter_equipped
                _want = enc.get('trigger_item', '')
                _held = any(getattr(it, 'id', '') == _want
                            for it in list(self.player.inventory)
                            + list(_iter_equipped(self.player)))
                if not _held:
                    can_pay, fail_msg = False, "You have nothing of the kind to give."
            # Don't take payment for a service that cannot be rendered.
            if can_pay and (opt.get('reward') or {}).get('type') == 'enchant_weapon'                     and self.player.weapon is None:
                can_pay, fail_msg = False, "You have no weapon equipped to enchant."
            # ...nor for a trade with nothing to work on (a smith with no rust
            # to mend).
            _rw = opt.get('reward') or {}
            if can_pay and _rw.get('type') == 'service' and not self._service_targets(_rw.get('service', '')):
                can_pay, fail_msg = False, "There is no work here for that trade."
            if not can_pay:
                self.add_message(fail_msg, 'warning')
                return

            self._npc_selected_option = opt
            self._npc_selected_index = raw_idx

            # If cost requires inventory selection, show item picker
            inv_filter = get_inventory_filter(cost)
            if inv_filter:
                self._npc_item_list = self._get_filtered_inventory(inv_filter)
                if not self._npc_item_list:
                    self.add_message(fail_msg or "You don't have what's needed.", 'warning')
                    self._npc_selected_option = None
                    return
                self._npc_item_scroll = 0
                self._npc_encounter_phase = 'select_item'
                return

            # No item selection needed — apply immediately
            self._apply_npc_choice(opt, selected_item=None)
            return

        # ── Phase: SELECT_ITEM (pick from filtered inventory) ────
        if phase == 'select_item':
            if key == pygame.K_ESCAPE:
                # Go back to options
                self._npc_encounter_phase = 'options'
                self._npc_selected_option = None
                return

            items = self._npc_item_list
            idx = self._AZ_KEYS.get(key)
            # Only the letters on screen (a-i): j-z picked rows out of view.
            if idx is not None and idx < 9:
                actual = idx + self._npc_item_scroll
                if 0 <= actual < len(items):
                    self._apply_npc_choice(self._npc_selected_option,
                                           selected_item=items[actual])
                    return

            # Scroll
            if key == pygame.K_DOWN and self._npc_item_scroll + 9 < len(items):
                self._npc_item_scroll += 1
            elif key == pygame.K_UP and self._npc_item_scroll > 0:
                self._npc_item_scroll -= 1
            return

        # ── Phase: OUTCOME (show result) ─────────────────────────
        if phase == 'outcome':
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self._npc_outcome_continue()
            elif key == pygame.K_ESCAPE:
                self._close_npc_encounter(resolved=True)
            return

    # ------------------------------------------------------------------
    # Judgment overlay
    # ------------------------------------------------------------------

    def _judgment_input(self, key: int):
        """Dismiss the judgment result overlay."""
        if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
            self.state = STATE_PLAYER

    # ------------------------------------------------------------------
    # Divine Intercession Y/N confirm prompt (v2.13.0)
    # ------------------------------------------------------------------

    def _boon_menu_input(self, key: int):
        """1-3 takes that gift. There is no backing out: the choice is the
        reward, and the other two are gone once one is taken."""
        for i, k in enumerate((pygame.K_1, pygame.K_2, pygame.K_3)):
            if key == k or key == getattr(pygame, f'K_KP{i + 1}'):
                self._boon_pick(i)
                return

    def _prayer_menu_input(self, key: int):
        """1-9 = make that prayer; Esc = rise without praying (no cost)."""
        if key == pygame.K_ESCAPE:
            self._prayer_menu_cancel()
            return
        for i, k in enumerate((pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                               pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
                               pygame.K_9)):
            if key == k or key == getattr(pygame, f'K_KP{i + 1}'):
                self._prayer_menu_pick(i)
                return

    def _intercession_prompt_input(self, key: int):
        """Y = launch the Divine Intercession quiz; N/ESC = silent cancel."""
        if key == pygame.K_y:
            self._confirm_divine_intercession(True)
        elif key in (pygame.K_n, pygame.K_ESCAPE):
            self._confirm_divine_intercession(False)

    # ------------------------------------------------------------------
    # Targeting cursor input
    # ------------------------------------------------------------------

    _TARGET_MOVE_KEYS = {
        pygame.K_UP:    (0, -1),
        pygame.K_DOWN:  (0,  1),
        pygame.K_LEFT:  (-1, 0),
        pygame.K_RIGHT: (1,  0),
        pygame.K_KP7:   (-1,-1), pygame.K_KP8: (0,-1), pygame.K_KP9: (1,-1),
        pygame.K_KP4:   (-1, 0), pygame.K_KP6: (1, 0),
        pygame.K_KP1:   (-1, 1), pygame.K_KP2: (0, 1), pygame.K_KP3: (1, 1),
    }

    def _aimed_spell_reach(self):
        """The reach of the spell being aimed now, or None (no spell, or one
        that goes as far as the hero sees)."""
        if not getattr(self, '_power_targeting', False):
            return None
        if not str(getattr(self, '_pending_power', '') or '').startswith('spell_'):
            return None
        from spells import spell_reach
        return spell_reach(getattr(self, '_pending_spell', None))

    def _target_input(self, key: int):
        """Handle key input while in targeting mode (ranged or melee)."""
        # TAB / t -- cycle through valid monster targets
        if key in (pygame.K_TAB, pygame.K_t) and self._target_candidates:
            self._target_idx = (self._target_idx + 1) % len(self._target_candidates)
            m = self._target_candidates[self._target_idx]
            self.target_cursor_x = m.x
            self.target_cursor_y = m.y
            return

        # Arrow / vi keys -- cursor movement
        if key in self._TARGET_MOVE_KEYS:
            dx, dy = self._TARGET_MOVE_KEYS[key]
            nx = self.target_cursor_x + dx
            ny = self.target_cursor_y + dy
            # Clamp to dungeon bounds
            nx = max(0, min(nx, self.dungeon.width - 1))
            ny = max(0, min(ny, self.dungeon.height - 1))
            # Melee targeting: clamp to weapon reach (Chebyshev distance)
            if self._melee_targeting:
                px, py = self.player.x, self.player.y
                reach = getattr(self, '_melee_reach', 1)
                if max(abs(nx - px), abs(ny - py)) > reach:
                    return  # don't move cursor beyond reach
                if nx == px and ny == py:
                    return  # can't target own tile
            # Throw targeting: clamp to throw range
            if self._throw_targeting:
                px, py = self.player.x, self.player.y
                if max(abs(nx - px), abs(ny - py)) > self._throw_reach:
                    return
                if nx == px and ny == py:
                    return
            # Observe targeting: clamp to sight range (own tile allowed)
            if self._observe_targeting:
                px, py = self.player.x, self.player.y
                if max(abs(nx - px), abs(ny - py)) > getattr(self, '_observe_reach', 99):
                    return
            # A spell with a reach (spells.SPELL_REACH: a touch, a sign) aims
            # no further than it goes.
            _sreach = self._aimed_spell_reach()
            if _sreach is not None:
                px, py = self.player.x, self.player.y
                if max(abs(nx - px), abs(ny - py)) > _sreach:
                    return
                # (a creature spell never aims at the hero's own tile; a tile
                # spell's cursor opens on it and crosses it: Enter refuses it)
                if (nx == px and ny == py and not
                        (getattr(self, '_pending_spell', None) or {}).get('needs_tile')):
                    return
            self.target_cursor_x = nx
            self.target_cursor_y = ny
            return

        # ENTER / SPACE / f / a / y -- confirm target
        confirm_keys = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_f)
        if self._melee_targeting:
            confirm_keys = confirm_keys + (pygame.K_a,)
        if self._throw_targeting:
            confirm_keys = confirm_keys + (pygame.K_y,)
        if self._observe_targeting:
            confirm_keys = confirm_keys + (pygame.K_o,)
        if self._wand_targeting:
            confirm_keys = confirm_keys + (pygame.K_z,)
        if getattr(self, '_power_targeting', False):
            confirm_keys = confirm_keys + (pygame.K_v,)
        if getattr(self, '_pet_special_targeting', False):
            confirm_keys = confirm_keys + (pygame.K_s,)
        if key in confirm_keys:
            if getattr(self, '_power_targeting', False):
                self._confirm_power_target()
                return
            if getattr(self, '_pet_special_targeting', False):
                self._confirm_pet_special_target()
                return
            if self._wand_targeting:
                self._confirm_wand_target()
            elif self._observe_targeting:
                self._confirm_observe()
            elif self._throw_targeting:
                self._confirm_throw_target()
            elif self._melee_targeting:
                self._confirm_melee_target()
            else:
                self._confirm_ranged_target()

    # ------------------------------------------------------------------
    # Quiz input
    # ------------------------------------------------------------------

    def _quiz_input(self, key: int):
        # Necronomicon custom quiz intercept
        if hasattr(self, '_necro_qs') and self._necro_qs is not None:
            self._necro_answer(key)
            return

        # After an untimed wrong answer the lesson line holds the result
        # (teaching cards, 2026-10-18): C opens the whole card right there,
        # any other key moves on (after a 1 s minimum).
        if self.quiz_engine.state == QuizState.RESULT and self.quiz_engine._result_hold:
            if key == pygame.K_c and self.quiz_engine.current_context_blurb():
                self._note_card_read()
                self._quiz_context_scroll = 0
                self.state = STATE_QUIZ_CONTEXT
            else:
                self.quiz_engine.release_result_hold()
            return
        if self.quiz_engine.state != QuizState.ASKING:
            return
        q = self.quiz_engine.current_question
        if not q:
            return

        # Chain combat v2: SPACE locks in the current chain and lands the strike
        # immediately. Only meaningful in chain modes (combat math attack); the
        # method self-guards so it's a no-op elsewhere. ESC still fires the
        # full-abort path handled at the top of game_input.
        if key == pygame.K_SPACE:
            if self.quiz_engine.cancel_and_strike():
                return

        # Phase 2 beautification (2026-10-04): scroll keys for the quiz
        # modal's pre-computed layout. When the content shrinks to the
        # smallest font tier and still exceeds the viewport, the question
        # + choice block is rendered scrollable; PgUp/PgDn and [/] bump
        # the offset. Non-scrollable quizzes ignore these (the clamp in
        # `_quiz_layout` keeps the offset at 0).
        if key in (pygame.K_PAGEUP, pygame.K_LEFTBRACKET):
            self.quiz_engine._quiz_scroll_offset = max(
                0, int(getattr(self.quiz_engine, '_quiz_scroll_offset', 0)) - 48)
            return
        if key in (pygame.K_PAGEDOWN, pygame.K_RIGHTBRACKET):
            self.quiz_engine._quiz_scroll_offset = (
                int(getattr(self.quiz_engine, '_quiz_scroll_offset', 0)) + 48)
            return

        # [C] opens the per-topic Context modal (opt-in orientation). Only
        # fires when a blurb exists for this question's (subject, topic);
        # otherwise shows a brief log-message so the key feels responsive.
        if key == pygame.K_c:
            blurb = self.quiz_engine.current_context_blurb()
            if blurb:
                # A timed clock stops once per question; a second open on
                # the same question lets it run (call 1, bug bash 4). The
                # card says which (see _draw_quiz_context_modal).
                self.quiz_engine.pause_timer()
                self._note_card_read()
                self._quiz_context_scroll = 0
                self.state = STATE_QUIZ_CONTEXT
            else:
                self.add_message("No context available for this question.", 'info')
            return

        choices = q.get('choices', [])
        key_map = {
            pygame.K_1: 0, pygame.K_KP1: 0,
            pygame.K_2: 1, pygame.K_KP2: 1,
            pygame.K_3: 2, pygame.K_KP3: 2,
            pygame.K_4: 3, pygame.K_KP4: 3,
        }
        qe = self.quiz_engine
        import quiz_sight
        ph = qe.phantom_slot()
        if ph is not None:
            key_map.update({pygame.K_5: len(choices), pygame.K_KP5: len(choices)})
        idx = key_map.get(key)
        lit = qe.dark_view()
        if lit is not None:
            # Blinded: the arrows move the pool of light, Enter takes the
            # card in it. The number keys answer as ever.
            _arrows = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0),
                       pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
            if key in _arrows:
                skip = int(ph['slot']) if ph is not None and not qe.phantom_shows() else None
                qe.dark_at = quiz_sight.move_light(
                    lit, *_arrows[key], len(choices) + (1 if ph is not None else 0), skip)
                self._quiz_show_lit()
                return
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                idx = lit
        if idx is not None and ph is not None:
            shown = idx
            idx = quiz_sight.real_index(shown, ph)
            if idx is None:
                # The false answer: no answer at all (nothing is checked).
                if qe.phantom_shows():
                    ph['touched'] = True
                    self.add_message(quiz_sight.rules()['nothing_there'], 'warning')
                return
        if idx is not None and idx < len(choices):
            # Map displayed position back to actual choice via confused_order
            if qe.confused_order and len(qe.confused_order) == len(choices):
                actual_idx = qe.confused_order[idx]
            else:
                actual_idx = idx
            self.quiz_engine.answer(choices[actual_idx])

    def _quiz_context_input(self, key: int):
        """Input handler for the opt-in context modal.

        No answer keys accepted here. The first open on a question stops a
        timed clock; a second open on the same question leaves it running
        (main.py's update ticks the quiz in this state too, and drops back
        to STATE_QUIZ if the clock runs out). C or ESC closes the modal and
        returns to STATE_QUIZ via quiz_engine.resume_timer() below.
        """
        if key in (pygame.K_c, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
            self.quiz_engine.resume_timer()
            self.state = STATE_QUIZ
            return

        # Long blurbs overflow the reader pane; same scroll keys as the
        # lore dossier. The draw pass clamps the offset to the real maximum.
        scroll_keys = {
            pygame.K_UP: -1,
            pygame.K_DOWN: 1,
            pygame.K_PAGEUP: -8,
            pygame.K_PAGEDOWN: 8,
            pygame.K_HOME: 'home',
            pygame.K_END: 'end',
        }
        if key in scroll_keys:
            delta = scroll_keys[key]
            if delta == 'home':
                self._quiz_context_scroll = 0
            elif delta == 'end':
                self._quiz_context_scroll = 9999
            else:
                self._quiz_context_scroll = max(
                    0, getattr(self, '_quiz_context_scroll', 0) + delta)
            return

    def _note_card_read(self):
        """The quiz's card was opened: the Lore Codex marks its topic read."""
        import topic_cards
        qe = self.quiz_engine
        topic_cards.note_read(self.player, getattr(qe, 'subject', ''),
                              (qe.current_question or {}).get('topic'))

    # ------------------------------------------------------------------
    # A topic card with no quiz running (2026-10-23): C on a missed
    # question, Enter in the Lore Codex. Esc, C or Enter goes back.
    # ------------------------------------------------------------------

    def _open_topic_card(self, subject: str, topic: str | None, return_state: str) -> bool:
        import topic_cards
        if not topic_cards.card(subject, topic):
            return False
        topic_cards.note_read(self.player, subject, topic)
        self._topic_card = {'subject': subject, 'topic': topic, 'return': return_state}
        self._topic_card_scroll = 0
        self.state = STATE_TOPIC_CARD
        return True

    def _topic_card_input(self, key: int):
        if key in (pygame.K_c, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.state = (getattr(self, '_topic_card', None) or {}).get('return', STATE_PLAYER)
            return
        moves = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_KP8: -1, pygame.K_KP2: 1,
                 pygame.K_PAGEUP: -8, pygame.K_PAGEDOWN: 8}
        if key == pygame.K_HOME:
            self._topic_card_scroll = 0
        elif key == pygame.K_END:
            self._topic_card_scroll = 9999          # clamped on draw
        elif key in moves:
            self._topic_card_scroll = max(0, getattr(self, '_topic_card_scroll', 0) + moves[key])

    def _open_missed_card(self, entry: dict | None, return_state: str):
        """C on a missed question. Entries recorded before the cards
        shipped carry no topic; topic_cards finds it by the stem."""
        import topic_cards
        subject, topic = topic_cards.missed_topic(entry)
        if not self._open_topic_card(subject, topic, return_state):
            self.add_message("No card for this question.", 'info')

    # ------------------------------------------------------------------
    # Missed Questions (; key)
    # ------------------------------------------------------------------

    def _study_input(self, key):
        """Handle input on the Missed Questions screen.
        Left/Right: cycle subject tabs.
        Up/Down: scroll through questions in current category.
        C: the missed question's whole card."""
        if key == pygame.K_c:
            missed = getattr(self, '_study_filtered', []) or []
            if missed:
                idx = max(0, min(getattr(self, '_study_question_idx', 0), len(missed) - 1))
                self._open_missed_card(missed[idx], STATE_STUDY)
            return
        # Left/Right: cycle subject category
        if key == pygame.K_LEFT:
            self._study_subject_idx = (self._study_subject_idx - 1) % len(self._STUDY_SUBJECTS)
            self._study_filtered = self._study_filter()
            self._study_question_idx = 0
            self._study_scroll = 0
        elif key == pygame.K_RIGHT:
            self._study_subject_idx = (self._study_subject_idx + 1) % len(self._STUDY_SUBJECTS)
            self._study_filtered = self._study_filter()
            self._study_question_idx = 0
            self._study_scroll = 0
        # Up/Down: page through questions within category
        elif key in (pygame.K_DOWN, pygame.K_SPACE, pygame.K_RETURN):
            if self._study_filtered:
                self._study_question_idx = min(
                    getattr(self, '_study_question_idx', 0) + 1, len(self._study_filtered) - 1)
                self._study_scroll = 0
        elif key in (pygame.K_UP, pygame.K_BACKSPACE):
            self._study_question_idx = max(0, getattr(self, '_study_question_idx', 0) - 1)
            self._study_scroll = 0
        elif key == pygame.K_PAGEUP:
            self._study_scroll = max(0, getattr(self, '_study_scroll', 0) - 8)
        elif key == pygame.K_PAGEDOWN:
            self._study_scroll = getattr(self, '_study_scroll', 0) + 8

    # ------------------------------------------------------------------
    # Help / lore overlays
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Message history (L)
    # ------------------------------------------------------------------

    def _open_message_log(self):
        """L: the message history, opened at the newest line."""
        self._message_log_scroll = 10 ** 6        # clamped to the end on draw
        self.state = STATE_MESSAGE_LOG

    def _message_log_input(self, key: int):
        if key in (pygame.K_l, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.state = STATE_PLAYER
            return
        page = max(1, getattr(self, '_message_log_page', 8) - 1)
        moves = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_KP8: -1, pygame.K_KP2: 1,
                 pygame.K_PAGEUP: -page, pygame.K_PAGEDOWN: page}
        if key == pygame.K_HOME:
            self._message_log_scroll = 0
        elif key == pygame.K_END:
            self._message_log_scroll = 10 ** 6
        elif key in moves:
            self._message_log_scroll = max(
                0, getattr(self, '_message_log_scroll', 0) + moves[key])

    def _help_input(self, key: int):
        if key in (pygame.K_ESCAPE, pygame.K_SLASH, pygame.K_RETURN, pygame.K_SPACE):
            self.state = STATE_PLAYER
            return
        # The command reference, then the prose pages (How Quizzes Work,
        # Gear and Load: RenderMixin.HELP_PAGES). Tab and Right turn on,
        # Left back; the last page turns round to the first.
        if key in (pygame.K_TAB, pygame.K_LEFT, pygame.K_RIGHT):
            step = -1 if key == pygame.K_LEFT else 1
            self._help_page = (getattr(self, '_help_page', 0) + step) % self.help_page_count()
            self._help_scroll = 0
            return
        moves = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -8, pygame.K_PAGEDOWN: 8,
                 pygame.K_HOME: -10 ** 6, pygame.K_END: 10 ** 6}
        # The prose pages scroll, and the command map where it is a list
        # (a window too small for the map: game_render._draw_help_screen).
        if key in moves and (getattr(self, '_help_page', 0) >= 1
                             or getattr(self, '_help_list', False)):
            self._help_scroll = max(0, getattr(self, '_help_scroll', 0) + moves[key])

    def _lore_input(self, key: int):
        if key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_x):
            self.state = STATE_PLAYER
            self._lore_subject = None
            # Opened from the Kit / character sheet (X): back there.
            if hasattr(self, '_item_screen_resume'):
                self._item_screen_resume()
            return

        subject = getattr(self, '_lore_subject', None)
        if subject is None:
            self.state = STATE_PLAYER
            return

        if key == pygame.K_TAB:
            panes = ['identity', 'mechanics', 'lore']
            focus = getattr(self, '_lore_focus', 'mechanics')
            try:
                mods = pygame.key.get_mods()
            except pygame.error:
                mods = 0
            delta = -1 if mods & pygame.KMOD_SHIFT else 1
            idx = panes.index(focus) if focus in panes else 1
            self._lore_focus = panes[(idx + delta) % len(panes)]
            return

        scroll_keys = {
            pygame.K_UP: -1,
            pygame.K_DOWN: 1,
            pygame.K_PAGEUP: -8,
            pygame.K_PAGEDOWN: 8,
            pygame.K_HOME: 'home',
            pygame.K_END: 'end',
        }
        if key in scroll_keys:
            focus = getattr(self, '_lore_focus', 'mechanics')
            attr = {
                'identity': '_lore_identity_scroll',
                'mechanics': '_lore_mech_scroll',
                'lore': '_lore_text_scroll',
            }.get(focus, '_lore_mech_scroll')
            delta = scroll_keys[key]
            if delta == 'home':
                setattr(self, attr, 0)
            elif delta == 'end':
                setattr(self, attr, 9999)
            else:
                setattr(self, attr, max(0, getattr(self, attr, 0) + delta))
            return

        from items import Weapon, Armor, Shield, Accessory, Corpse

        if key == pygame.K_i:
            if isinstance(subject, Corpse) or not hasattr(subject, 'id_level'):
                self.add_message("There is nothing more to identify here.", 'info')
                return
            if not self._needs_identify(subject):
                self.add_message("You already understand that item completely.", 'info')
                return
            if not self._item_can_identify_now():
                # The I menu's own gate: the Shard (or Plato's passive).
                self.add_message("You need the Philosopher's Shard to identify items.", 'warning')
                return
            self.state = STATE_PLAYER
            self._identify_item(subject)
            return

        if key == pygame.K_e:
            if isinstance(subject, Corpse):
                self.add_message("You cannot equip a corpse.", 'info')
                return
            if not isinstance(subject, (Weapon, Armor, Shield, Accessory)):
                self.add_message("That item cannot be equipped.", 'info')
                return
            slot = None
            if hasattr(self, '_lore_equipped_slot'):
                slot = self._lore_equipped_slot(subject)
            self.state = STATE_PLAYER
            if slot:
                self._unequip_slot(slot, subject)
            elif subject in getattr(self.player, 'inventory', []):
                self._equip_item(subject)
            else:
                self.add_message("That item is not in your pack.", 'info')
            return

    # ------------------------------------------------------------------
    # Drop-gold numeric prompt
    # ------------------------------------------------------------------

    def _drop_gold_input(self, key: int, unicode: str):
        """Handle keystrokes for the gold-amount prompt."""
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            amount = int(self.drop_gold_input) if self.drop_gold_input.isdigit() else 0
            amount = max(0, min(amount, getattr(self, 'player_gold', 0)))
            if amount > 0 and not self._gate('drop'):
                if self.state != STATE_DEAD:
                    self.state = STATE_PLAYER
                return
            if amount > 0 and self._inside_rock():
                self.add_message(self._ROCK_DROP_MSG, 'warning')
            elif amount > 0:
                # The hero's own pile (a gold ring multiplies FOUND gold
                # only); it joins his own pile on this tile, never a find.
                from treasure import weight_text
                self._drop_gold(amount)
                self.add_message(f"You drop {amount:,} gold coins ({weight_text(amount)} lighter).",
                                 'info')
                self._advance_turn()
            else:
                self.add_message("No gold dropped.", 'info')
            # (not over a death that turn just dealt: a poisoned hero who
            # died while dropping gold got one more action and ended twice)
            if self.state != STATE_DEAD:
                self.state = STATE_PLAYER
            return
        if key == pygame.K_BACKSPACE:
            self.drop_gold_input = self.drop_gold_input[:-1]
            return
        if unicode.isdigit() and len(self.drop_gold_input) < 7:
            self.drop_gold_input += unicode

    def _drop_qty_input(self, key: int, unicode: str):
        """Handle keystrokes for the 'how many to drop' prompt (stacked items)."""
        item = getattr(self, '_drop_qty_item', None)
        if item is None:
            self.state = STATE_PLAYER
            return
        have = getattr(item, 'count', 1)
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            # Blank entry drops the whole stack (the shown default).
            qty = min(int(self.drop_qty_input), have) if self.drop_qty_input.isdigit() else have
            self.state = STATE_PLAYER
            self._drop_qty_item = None
            if qty > 0:
                self._finish_drop(item, qty)
            else:
                self.add_message("Nothing dropped.", 'info')
            # A drop from the Kit / character sheet: back there.
            if hasattr(self, '_item_screen_resume'):
                self._item_screen_resume()
            return
        if key == pygame.K_BACKSPACE:
            self.drop_qty_input = self.drop_qty_input[:-1]
            return
        if unicode.isdigit() and len(self.drop_qty_input) < 7:
            self.drop_qty_input += unicode

    # ------------------------------------------------------------------
    # Shop / encyclopedia
    # ------------------------------------------------------------------

    def _shop_input(self, key: int):
        """The shop's keys: game_traders._trader_input (Buy / Sell / Services)."""
        self._trader_input(key)

    def _journal_input(self, key: int) -> bool:
        """The Journal's own keys: Tab / Shift+Tab or 1-4 turn the page,
        Up/Down and PgUp/PgDn scroll it. True when the key was used."""
        tabs = len(getattr(self, 'JOURNAL_TABS', ())) or 4
        cur = int(getattr(self, '_journal_tab', 0) or 0)
        page_keys = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3,
                     pygame.K_KP1: 0, pygame.K_KP2: 1, pygame.K_KP3: 2, pygame.K_KP4: 3}
        if key == pygame.K_TAB:
            back = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
            self._journal_tab = (cur + (-1 if back else 1)) % tabs
            self._journal_scroll = 0
            return True
        if key in page_keys:
            self._journal_tab = min(page_keys[key], tabs - 1)
            self._journal_scroll = 0
            return True
        top = int(getattr(self, '_journal_max_scroll', 0) or 0)
        step = {pygame.K_UP: -1, pygame.K_DOWN: 1, pygame.K_PAGEUP: -8,
                pygame.K_PAGEDOWN: 8}.get(key)
        if step is not None:
            self._journal_scroll = max(0, min(top, int(getattr(self, '_journal_scroll', 0)) + step))
            return True
        return key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)

    def _encyclopedia_input(self, key: int):
        cats = getattr(self, '_ENCYCLOPEDIA_CATS', [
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
            ('l', 'wonders', 'Wonders'),
        ])
        cat_keys = {getattr(pygame, f'K_{key_label}'): slug
                    for key_label, slug, _ in cats}

        def load_achievements():
            # Tab n: the Seeker's achievements, one category at a time
            # (seeker_screen.py; read-only). Their badges are built now, not
            # on a frame.
            import seeker_screen
            from ui_scale import px as _px
            self.encyclopedia_entries = seeker_screen.encyclopedia_entries(
                getattr(self, '_seeker', None), int(getattr(self, '_achievement_cat', 0) or 0))
            self._achievement_rows = None        # the rows' texts are worked out again
            seeker_screen.prebuild_entries(self.encyclopedia_entries,
                                           (_px(48), _px(seeker_screen.DETAIL_BADGE)))

        def open_category(slug: str):
            self.encyclopedia_category = slug
            self.encyclopedia_selection = 0
            self._encyclopedia_entry = None
            self._encyclopedia_article_scroll = 0
            for idx, (_key, cat_slug, _label) in enumerate(cats):
                if cat_slug == slug:
                    self._encyclopedia_cat_idx = idx
                    break
            if slug == 'achievements':
                load_achievements()
            else:
                self._encyclopedia_load_entries(slug)

        if self.encyclopedia_category == '':
            # Category selection screen
            if key == pygame.K_ESCAPE:
                self.state = STATE_PLAYER
                return
            if key == pygame.K_UP:
                self._encyclopedia_cat_idx = max(0, getattr(self, '_encyclopedia_cat_idx', 0) - 1)
                return
            if key == pygame.K_DOWN:
                self._encyclopedia_cat_idx = min(len(cats) - 1,
                                                 getattr(self, '_encyclopedia_cat_idx', 0) + 1)
                return
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                idx = max(0, min(getattr(self, '_encyclopedia_cat_idx', 0),
                                 len(cats) - 1))
                open_category(cats[idx][1])
                return
            if key == pygame.K_TAB:
                # B, Tab: straight to the monster families, as the help
                # screen, the sidebar's "+N more (B, then Tab: Families)"
                # and the family popups say. Tab here did nothing: the
                # families were B, A, Tab.
                self._bestiary_view = 'families'
                open_category('bestiary')
                return
            cat = cat_keys.get(key)
            if cat:
                open_category(cat)
            return

        if self._encyclopedia_entry is not None:
            # Entry detail view
            if key == pygame.K_ESCAPE:
                if getattr(self, '_encyclopedia_from_observe', False):
                    # Opened by O on a creature: back to play.
                    self._encyclopedia_from_observe = False
                    self.state = STATE_PLAYER
                    return
                self._encyclopedia_entry = None
                self._encyclopedia_article_scroll = 0
                return
            if key == pygame.K_PAGEUP:
                self._encyclopedia_article_scroll = max(
                    0, getattr(self, '_encyclopedia_article_scroll', 0) - 8)
                return
            if key == pygame.K_PAGEDOWN:
                self._encyclopedia_article_scroll = getattr(
                    self, '_encyclopedia_article_scroll', 0) + 8
                return
            if key == pygame.K_UP:
                self._encyclopedia_article_scroll = max(
                    0, getattr(self, '_encyclopedia_article_scroll', 0) - 1)
                return
            if key == pygame.K_DOWN:
                self._encyclopedia_article_scroll = getattr(
                    self, '_encyclopedia_article_scroll', 0) + 1
                return
            return

        if self.encyclopedia_category == 'journal' and self._journal_input(key):
            return

        # List view
        if key == pygame.K_ESCAPE:
            self.encyclopedia_category = ''
            self.encyclopedia_entries = []
            self.encyclopedia_selection = 0
            self._encyclopedia_entry = None
            self._encyclopedia_article_scroll = 0
            return
        if key == pygame.K_TAB and self.encyclopedia_category == 'bestiary':
            # The Bestiary's two views: every kind met, or the monster
            # families (src/family_lore.py) with what the hero has learned.
            self._bestiary_view = ('families' if getattr(self, '_bestiary_view', 'kinds') == 'kinds'
                                   else 'kinds')
            self.encyclopedia_selection = 0
            self._encyclopedia_scroll = 0
            self._encyclopedia_article_scroll = 0
            self._encyclopedia_load_entries('bestiary')
            return
        if key == pygame.K_TAB and self.encyclopedia_category == 'achievements':
            # Tab / Shift+Tab: the next / previous achievement category.
            back = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
            self._achievement_cat = int(getattr(self, '_achievement_cat', 0) or 0) + (-1 if back else 1)
            import seeker_screen
            self._achievement_cat %= max(1, len(seeker_screen.categories()))
            self.encyclopedia_selection = 0
            self._encyclopedia_scroll = 0
            self._encyclopedia_article_scroll = 0
            load_achievements()
            return
        if key in cat_keys:
            open_category(cat_keys[key])
            return
        if key == pygame.K_LEFT:
            cur = getattr(self, '_encyclopedia_cat_idx', 0)
            open_category(cats[(cur - 1) % len(cats)][1])
            return
        if key == pygame.K_RIGHT:
            cur = getattr(self, '_encyclopedia_cat_idx', 0)
            open_category(cats[(cur + 1) % len(cats)][1])
            return
        if key == pygame.K_UP:
            self.encyclopedia_selection = max(0, self.encyclopedia_selection - 1)
            self._encyclopedia_article_scroll = 0
            return
        if key == pygame.K_DOWN:
            self.encyclopedia_selection = min(len(self.encyclopedia_entries) - 1,
                                              self.encyclopedia_selection + 1)
            self._encyclopedia_article_scroll = 0
            return
        if key == pygame.K_PAGEUP:
            self._encyclopedia_article_scroll = max(
                0, getattr(self, '_encyclopedia_article_scroll', 0) - 8)
            return
        if key == pygame.K_PAGEDOWN:
            self._encyclopedia_article_scroll = getattr(
                self, '_encyclopedia_article_scroll', 0) + 8
            return
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if 0 <= self.encyclopedia_selection < len(self.encyclopedia_entries):
                self._encyclopedia_entry = self.encyclopedia_entries[self.encyclopedia_selection]
                self._encyclopedia_article_scroll = 0
                if self.encyclopedia_category == 'lore_codex':
                    import topic_cards
                    e = self._encyclopedia_entry
                    topic_cards.note_read(self.player, e.get('_subject', ''), e.get('_topic'))
                    e['_read'] = True
            return

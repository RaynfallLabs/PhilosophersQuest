"""Game.render() and every `_draw_*` overlay, extracted from main.py.

This module defines :class:`RenderMixin`, which the real ``Game`` class
inherits.  The mixin owns ONLY rendering — every helper it calls that touches
game state (``self._calc_score()``, ``self._display_name()``, ``self._cycle_tab``,
``self._EQUIP_TABS``, etc.) is resolved through Python's MRO on the concrete
``Game`` subclass.

Live layout values (``GAME_W``, ``WINDOW_H``, ...) are read off the ``layout``
module so a window resize updates the rendering on the next frame without
re-importing.
"""
from __future__ import annotations

import math

import pygame

import layout
from ui_scale import px as S
from renderer import TILE_SIZE
from geom import any_tile_in_set
import gear
import quiz_sight
import unseen
import ui_theme
import lore_art
from ui import carry_state, carry_color, carry_numbers, floor_label
from fantasy_ui import (FP, KT, get_font, draw_dark_panel,
                         draw_header_bar, draw_divider, draw_shadow_text,
                         draw_glow_text, draw_overlay,
                         draw_rune_circle, draw_filigree_bar, draw_candle_glow,
                         ITEM_COLOR, panel_band, header_rect, readable,
                         draw_key_hints, draw_key_badge, key_hints_height,
                         display_title, kit_on, display_text, fit_text,
                         divider_reach, confused_color)
from items import (Weapon, Armor, Shield, Corpse, Accessory, worn_statuses,
                   Wand, Scroll, Spellbook, Ammo, Food, Potion)
from game_helpers import (
    wrap_text as _gh_wrap_text,
)
from naming import proper_name
from quiz_engine import QuizMode, QuizState
from spells import LEARNABLE_SPELLS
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


def _threshold_line(label: str, n) -> str:
    """Threshold copy shared by kit + lore + bestiary panels.

    Phase 1 beautification (2026-10-03): the "(any wrong = fail)" tail used
    to live here, duplicated across 12+ inspector / card / lore sites. It
    is gone everywhere now -- the quiz-modal subtitle that briefly kept it
    was removed too (2026-10-04 playtest). Callers pass their own label
    ("Equip", "Quiz", "Grammar", ...); the shape is uniform.
    """
    return f"{label}: {n} correct"


def _cap(raw) -> str:
    """'two_handed sword' -> 'Two Handed Sword': capitalise a raw data value
    (material, slot, damage type, aura, ...) for display in a panel."""
    return proper_name(str(raw).replace('_', ' '))


# Bestiary rows told in the warning colour: what hurts it (affinity.bestiary_rows),
# "Hardest Blow" (the weakness and the bane together) among them.
_BESTIARY_WARM = ('weak', 'banes', 'both', 'easily')


def monster_trait_lines(mdef: dict, known: bool = True) -> list:
    """Bestiary lines for the special rules a creature carries in its data
    (thieves, splitters, mimics, the invisible, heart-weighers...).
    ``known``: the hero knows the kind (family_lore.knowledge KNOWN). Below
    that, what its nature refuses waits for its study like its other
    immunities ("Immune To:"), so the galla's fearlessness is not told."""
    if not isinstance(mdef, dict):
        return []
    out = []
    steals = {a.get('steal') for a in (mdef.get('attacks') or []) if a.get('steal')}
    if steals:
        what = 'Gold or an item' if 'any' in steals or len(steals) > 1 else (
            'Gold' if 'gold' in steals else 'An item')
        how = 'then vanishes elsewhere on the floor' if mdef.get('after_theft') == 'teleport' else 'then runs'
        out.append(f"Steals: {what}, {how}. Killing it gives it back.")
    sp = mdef.get('splits')
    if isinstance(sp, dict):
        by = sp.get('by')
        cause = 'a small blow' if by == 'weak_blow' else ' or '.join(_cap(x) for x in (by or []))
        into = sp.get('into')
        out.append(f"Splits when struck by {cause}" + (f", letting out {_cap(into)}" if into else '') + '.')
    disg = mdef.get('disguise')
    if isinstance(disg, dict) and disg.get('name'):
        out.append(f"Poses as: {_cap(disg['name'])}")
    if mdef.get('invisible'):
        out.append("Invisible: unseen without see invisible, true sight, telepathy or clairvoyance.")
    if mdef.get('weighs_heart'):
        out.append("Weighs the heart of whoever it fights, and a heavy heart feeds it.")
    if mdef.get('fearless') and known:
        out.append("Fearless: never flees and cannot be frightened.")
    if mdef.get('quarrelsome'):
        out.append("Quarrelsome: confused, it strikes its own kind.")
    if mdef.get('pack_size'):
        lo, hi = mdef['pack_size'][0], mdef['pack_size'][-1]
        out.append(f"Comes in packs of {lo}" + (f" to {hi}." if hi != lo else '.'))
    # How its pack hunts (src/packs.py, data/packs.json), for a kind he knows:
    # the trick is how to beat it, as its tell's counter is.
    kind = mdef.get('_id') or mdef.get('id')
    if kind and known:
        import packs as _packs
        for tid in _packs.spec(_packs.pack_of(kind)).get('tricks') or ():
            line = _packs.trick(tid).get('bestiary')
            if line:
                out.append(line)
        # How it thinks (the Tactical Mind, src/tactical_mind.py).
        import tactical_mind as _tm
        out.extend(_tm.bestiary_lines(kind))
        # Shot at, a charger rushes (src/under_fire.py); and its nerve, by
        # its kind's lore (src/morale.py).
        import under_fire as _uf
        import morale as _morale
        out.extend(_uf.bestiary_lines(kind))
        nerve = _morale.bestiary_line(kind)
        if nerve and not mdef.get('fearless'):
            out.append(nerve)
    return out



def _quiz_mode_phrase(mode, threshold=None) -> str:
    """Plain-language description of a quiz mode for the player.

    Engine mode names ("escalator_threshold", "escalator_chain") used to
    be title-cased straight onto cards and panels.
    """
    mode = str(mode or '')
    if 'threshold' in mode:
        return f"answer {threshold} in a row" if threshold else "answer in a row"
    if 'chain' in mode:
        return f"chain of {threshold} or more" if threshold else "chain"
    return mode.replace('_', ' ')


def _picker_scroll(selected: int, total: int, visible: int, cols: int) -> int:
    """First entry shown by a quick picker. One column scrolls a row at a
    time, keeping the cursor in view. Two columns turn a whole page: rows
    are laid down the left column then the right, so scrolling by one row
    shuffled every item across the columns and a pack with more than eight
    foods looked as if it stopped at the eighth (Brandon, 2026-10-18). Now
    Down from the last item of a page shows the next eight, "9-16 of 20"."""
    if total <= visible or visible <= 0:
        return 0
    if cols > 1:
        return (max(0, selected) // visible) * visible
    return max(0, min(selected - visible + 1 if selected >= visible else 0,
                      max(0, total - visible)))


def _identify_status_label(id_level: int) -> str:
    """Map an item's visible id level (``_kit_visible_level``: 5 once this
    copy is identified or its kind known, else 0) to a status word. One
    identification knows every copy, blessing and enchantment included
    (2026-10-18), so there is no in-between "type known" state any more."""
    return "Identified" if int(id_level or 0) >= 5 else "Unknown"


class _ScaledPx:
    """Class attribute that reads as ``ui_scale.px(n)``: a length that grows
    with the UI scale (SCALE_PLAN.md). Non-data, so an instance may assign
    a fixed value of its own."""

    __slots__ = ('n',)

    def __init__(self, n: int):
        self.n = n

    def __get__(self, obj, objtype=None) -> int:
        return S(self.n)


def _centre_x(w: int) -> int:
    """Left edge of a ``w``-wide panel centred on the WINDOW (SCALE_PLAN.md 3:
    every modal centres on the window, not on the play area left of the
    right rail)."""
    return (layout.WINDOW_W - w) // 2


def _centre_y(h: int) -> int:
    return (layout.WINDOW_H - h) // 2


def _modal_budget_w() -> int:
    """The width a modal may use: the play area left of the right rail
    (``GAME_W``), as it always was -- except in a COMPACT window (below
    1280x720, bug bash 4 call 15), where the text cannot shrink with the
    window and every modal may use the whole window width (they centre on
    the window and dim both rails anyway)."""
    import ui_scale
    return layout.WINDOW_W if ui_scale.is_compact() else layout.GAME_W


def _kit_option_card(screen, title, options, footer, *, lines=(), border=FP.GOLD,
                     overlay=200, min_w=700, note='', note_color=None):
    """A modal of numbered choices in the Midnight Codex kit, centred on the
    window: plaque title, optional intro ``lines`` (centred), one kit row
    per option (key badge, name, a line of text under it), an optional
    ``note``, and the footer as key hints. Used by the prayer, boon and
    intercession prompts, which used to be hand-drawn "dark parchment"
    boxes. Module-level (needs only the screen) so it draws for any caller.
    ``options``: dicts with ``key``, ``name``, ``text`` and ``name_color``."""
    from fantasy_ui import fit_text
    if overlay:
        draw_overlay(screen, overlay)
    name_f = get_font('body', 19, bold=True)
    text_f = get_font('body', 16)
    line_f = get_font('body', 18)
    key_f = get_font('body', 18, bold=True)
    band = S(16)
    row_pad = S(10)
    key_w = S(34)
    need = [line_f.size(t)[0] + S(48) for t in lines]
    for o in options:
        need.append(max(name_f.size(o['name'])[0], text_f.size(o.get('text', ''))[0])
                    + key_w + S(40) + 2 * row_pad)
    if note:
        need.append(text_f.size(note)[0] + S(48))
    inner_w = max([S(min_w) - 2 * band - S(56)] + need)
    bw = min(inner_w + 2 * band + S(56), layout.WINDOW_W - S(48))
    row_h = name_f.get_height() + text_f.get_height() + S(26)
    lines_h = len(lines) * (line_f.get_height() + S(6)) + (S(10) if lines else 0)
    note_h = text_f.get_height() + S(14) if note else 0
    foot_h = S(8) + key_hints_height() + S(32)
    bh = (2 * band + S(48) + S(16) + lines_h + len(options) * (row_h + S(8))
          + note_h + foot_h)
    bh = min(bh, layout.WINDOW_H - S(48))
    panel = pygame.Rect(_centre_x(bw), _centre_y(bh), bw, bh)
    draw_dark_panel(screen, panel, border_color=border)
    hr = draw_header_bar(screen, (panel.x, panel.y, panel.w, S(48)), text=title,
                         font=get_font('heading', 30), accent=border,
                         frame=(panel, border))
    b = panel_band('panel', panel)
    x0 = panel.x + b + S(28)
    w0 = panel.w - 2 * (b + S(28))
    y = hr.bottom + S(14)
    for t in lines:
        ts = line_f.render(fit_text(t, line_f, w0), True, KT.TEXT_BODY)
        screen.blit(ts, (panel.centerx - ts.get_width() // 2, y))
        y += line_f.get_height() + S(6)
    if lines:
        y += S(10)
    for o in options:
        rect = pygame.Rect(x0, y, w0, row_h)
        ui_theme.draw_piece(screen, 'row', rect, body_color=KT.RAISED)
        kr = pygame.Rect(rect.x + row_pad, rect.centery - S(17), key_w, S(34))
        draw_key_badge(screen, kr, o['key'], key_f)
        tx = kr.right + S(14)
        tw = rect.right - tx - row_pad
        ty = rect.y + S(10)
        ncol = readable(o.get('name_color') or KT.TEXT_HEAD, KT.RAISED)
        screen.blit(name_f.render(fit_text(o['name'], name_f, tw), True, ncol), (tx, ty))
        if o.get('text'):
            screen.blit(text_f.render(fit_text(o['text'], text_f, tw), True, KT.TEXT_BODY),
                        (tx, ty + name_f.get_height() + S(4)))
        y += row_h + S(8)
    if note:
        ns = text_f.render(fit_text(note, text_f, w0), True,
                           readable(note_color or KT.TEXT_SUB, KT.INTERIOR))
        screen.blit(ns, (panel.centerx - ns.get_width() // 2, y + S(4)))
    keys = pygame.Rect(panel.x + b + S(20), panel.bottom - b - S(8) - key_hints_height(),
                       panel.w - 2 * (b + S(20)), key_hints_height())
    draw_divider(screen, panel.x + b + S(28), keys.y - S(16), panel.w - 2 * (b + S(28)))
    draw_key_hints(screen, keys, footer)
    return panel


class RenderMixin:
    def _tribute_plan_line(self, cost: int) -> str:
        """When the coin falls short of an altar's tribute, what treasure it
        would take, said BEFORE the hero accepts, and that the altar gives
        the rest back in coin (game_divine._begin_mystery_challenge; the
        lead's ruling, 2026-10-18). The change is named in gold only when
        every piece taken is a kind a trader has valued: naming it for an
        unvalued gem would tell its worth (treasure.py). '' when the coin
        covers it."""
        if int(getattr(self, 'player_gold', 0) or 0) >= int(cost):
            return ''
        try:
            plan = self._payment_plan(int(cost))
        except Exception:
            return ''
        if not plan or not plan.get('take'):
            return ''
        line = f"Your coin is short: you would pay {self._payment_words(plan)}."
        change = int(plan.get('change', 0) or 0)
        if change > 0:
            import treasure as _tr
            if all(_tr.is_valued(self.player, it) for it, _n in plan['take']):
                line += f" The altar gives back {change:,} gold in change."
            else:
                line += " The altar gives back the rest in coin."
            line += " Coin you cannot carry is left at your feet."
        return line

    def _draw_mystery_approach(self):
        """Draw the mystery encounter overlay."""
        altar = self._active_mystery_altar
        if altar is None:
            self.state = STATE_PLAYER
            return

        from mystery_system import MYSTERIES
        m = MYSTERIES[altar.mystery_id]

        ch = m['challenge']
        body = [m['description'], '']
        ch = m['challenge']
        if ch['mode'] == 'physical':
            body.append((f"Challenge: Carry {m['key_item']['name']} {ch.get('tiles', 15)} steps",
                         FP.GOLD_PALE))
        else:
            body.append(
                (f"Challenge: {ch['subject'].capitalize()} - "
                 f"{_quiz_mode_phrase(ch['mode'], ch.get('threshold'))}",
                 FP.GOLD_PALE)
            )
        if m['key_item']:
            body.append((f"Requires: {m['key_item']['name']}", FP.FADED_TEXT))
        if m.get('gold_cost', 0) > 0:
            # The price as the altar takes it (written_gold): the card said
            # 50 where 300 was taken.
            import economy as _eco
            _tribute = _eco.written_gold(m['gold_cost'])
            body.append((f"Tribute: {_tribute:,} gold", FP.FADED_TEXT))
            _plan = self._tribute_plan_line(_tribute)
            if _plan:
                body.append((_plan, FP.WARNING_TEXT))
        if m.get('stat_cost'):
            cost_desc = ', '.join(f"{s}{v}" for s, v in m['stat_cost'].items())
            body.append((f"Cost: {cost_desc}", FP.WARNING_TEXT))
        if altar.mystery_id == 'cauldron':
            body.append(("Requires: 3 prepared meals in inventory", FP.FADED_TEXT))

        self._ui_message_card(
            # The kit's plaque carries the name alone (the altar's map glyph
            # either side of it read as a stray letter: "W the Sphinx W").
            m['name'].upper() if kit_on() else f"{altar.symbol}  {m['name'].upper()}  {altar.symbol}",
            body,
            options=[
                {'key': 'Y', 'label': 'Accept the challenge', 'color': FP.GOLD_BRIGHT},
                {'key': 'N', 'label': 'Leave the altar untouched', 'color': FP.HINT_TEXT},
            ],
            footer="Enter / Space: accept   |   Esc: leave",
            border_color=altar.color,
            title_color=altar.color,
            max_w=720,
            max_h=460,
        )

    MENU_ICON_SIZE = _ScaledPx(32)

    def _get_menu_sprite(self, item_id: str) -> 'pygame.Surface':
        """Return a MENU_ICON_SIZE sprite for item_id (no glyph -- use
        _draw_menu_icon for fallback).

        Routes through the SAME central resolver as the map
        (renderer._resolve_item_sprite_path) so EVERY fallback -- composite
        material art ("willow_longbow" -> a longbow icon), collapsed ring/amulet,
        ingredient meat-cut, art-less unique -- applies in menus too. These two
        paths used to diverge: the menu path matched only "<id>.png" + corpse, so
        an item with no per-id art showed its icon on the floor but a bare glyph
        in the inventory/equip/cook menus. ONE resolver, no divergence.
        """
        SZ = self.MENU_ICON_SIZE
        key = (item_id, SZ)          # the icon grows with the UI scale
        if key in self._menu_sprite_cache:
            return self._menu_sprite_cache[key]
        from renderer import _resolve_item_sprite_path, fit_sprite
        path = _resolve_item_sprite_path(item_id)
        if path:
            raw = pygame.image.load(path).convert_alpha()
            surf = fit_sprite(raw, SZ, SZ)
        else:
            surf = None
        self._menu_sprite_cache[key] = surf
        return surf

    def _draw_menu_icon(self, item, x: int, y: int):
        """Blit a menu-sized sprite for an item at (x, y), with glyph fallback."""
        sprite = self._get_menu_sprite(item.id)
        SZ = self.MENU_ICON_SIZE
        if sprite is not None:
            self.screen.blit(sprite, (x, y))
        else:
            # Glyph fallback: draw symbol + color on a dark background
            surf = pygame.Surface((SZ, SZ), pygame.SRCALPHA)
            pygame.draw.rect(surf, (30, 25, 40), (0, 0, SZ, SZ), border_radius=4)
            color = tuple(getattr(item, 'color', [200, 200, 200])[:3])
            symbol = getattr(item, 'symbol', '?')
            glyph_font = self.font_md
            glyph_surf = glyph_font.render(symbol, True, color)
            gx = (SZ - glyph_surf.get_width()) // 2
            gy = (SZ - glyph_surf.get_height()) // 2
            surf.blit(glyph_surf, (gx, gy))
            self.screen.blit(surf, (x, y))

    def _draw_xyzzy_input(self):
        """Draw the hidden green terminal input — 'Speak the First Word'."""
        from fantasy_ui import get_font
        draw_overlay(self.screen, 220)

        bw, bh = S(520), S(200)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2

        # Dark terminal background with green border + scanline effect
        pygame.draw.rect(self.screen, (4, 10, 4), (bx, by, bw, bh), border_radius=6)
        pygame.draw.rect(self.screen, (0, 180, 60), (bx, by, bw, bh), 2, border_radius=6)
        pygame.draw.rect(self.screen, (0, 80, 30), (bx+3, by+3, bw-6, bh-6), 1, border_radius=4)

        # Faint scanlines
        for sy in range(by + 6, by + bh - 6, 3):
            pygame.draw.line(self.screen, (0, 20, 0, 40), (bx+4, sy), (bx+bw-4, sy))

        font_title = get_font('heading', 20)
        font_input = get_font('body', 22)
        font_hint  = get_font('body', 16)

        # Title
        title = "Speak the First Word"
        title_surf = font_title.render(title, True, (0, 200, 80))
        self.screen.blit(title_surf, (bx + (bw - title_surf.get_width()) // 2, by + S(24)))

        pygame.draw.line(self.screen, (0, 100, 40),
                         (bx + S(30), by + S(54)), (bx + bw - S(30), by + S(54)))

        # Input field with blinking cursor
        self._xyzzy_blink = (self._xyzzy_blink + 1) % 60
        cursor = '_' if self._xyzzy_blink < 30 else ' '
        display_text = '> ' + self._xyzzy_text + cursor

        input_surf = font_input.render(display_text, True, (0, 255, 120))
        self.screen.blit(input_surf, (bx + S(40), by + S(80)))

        # Bottom hint
        hint_surf = font_hint.render("[Enter] to submit  //  [Esc] to cancel", True, (0, 180, 80))
        self.screen.blit(hint_surf, (bx + (bw - hint_surf.get_width()) // 2, by + bh - S(30)))

    def _draw_xyzzy_confirm(self):
        """Draw the 'WARNING: You are about to hack reality' confirmation."""
        from fantasy_ui import get_font
        draw_overlay(self.screen, 220)

        bw, bh = S(640), S(240)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2

        # Dark terminal background with amber warning border
        pygame.draw.rect(self.screen, (10, 8, 4), (bx, by, bw, bh), border_radius=6)
        pygame.draw.rect(self.screen, (220, 160, 0), (bx, by, bw, bh), 2, border_radius=6)
        pygame.draw.rect(self.screen, (100, 80, 0), (bx+3, by+3, bw-6, bh-6), 1, border_radius=4)

        font_title = get_font('heading', 22)
        font_body  = get_font('body', 18)
        font_btn   = get_font('body', 20)

        # Warning title
        warn_surf = font_title.render("! ! !   W A R N I N G   ! ! !", True, (255, 180, 0))
        self.screen.blit(warn_surf, (bx + (bw - warn_surf.get_width()) // 2, by + S(20)))

        pygame.draw.line(self.screen, (180, 120, 0),
                         (bx + S(20), by + S(52)), (bx + bw - S(20), by + S(52)))

        # Warning text
        lines = [
            "You are about to hack reality.",
            "Are you sure?",
        ]
        y = by + S(66)
        for line in lines:
            surf = font_body.render(line, True, (220, 180, 60))
            self.screen.blit(surf, (bx + (bw - surf.get_width()) // 2, y))
            y += font_body.get_height() + S(6)

        # Yes / No buttons
        sel = getattr(self, '_xyzzy_confirm_sel', 0)
        btn_y = by + bh - S(56)
        for i, label in enumerate(('[ YES ]', '[ NO ]')):
            bx_btn = bx + bw // 2 - S(120) + i * S(160)
            if i == sel:
                color = (0, 255, 120)
                pygame.draw.rect(self.screen, (0, 60, 30),
                                 (bx_btn - S(10), btn_y - S(4), S(100), S(32)), border_radius=4)
            else:
                color = (170, 170, 170)
            surf = font_btn.render(label, True, color)
            self.screen.blit(surf, (bx_btn, btn_y))
        hint = get_font('body', 16).render(
            "Left/Right: choose  //  Enter or Y: yes  //  N or Esc: no",
            True, (220, 160, 0))
        self.screen.blit(hint, (bx + (bw - hint.get_width()) // 2,
                                by + bh - S(24)))

    def _draw_hack_reality_screen(self):
        """Display the Hack Reality result -- green terminal overlay."""
        from fantasy_ui import get_font
        result_lines = getattr(self, '_hack_result_lines', None)
        chain = getattr(self, '_hack_result_chain', 0)
        if result_lines is None:
            self.state = STATE_PLAYER
            return

        draw_overlay(self.screen, 190)

        bw, bh = min(S(760), layout.WINDOW_W - S(80)), S(400)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2

        # Dark terminal background with green border
        pygame.draw.rect(self.screen, (8, 16, 8), (bx, by, bw, bh), border_radius=6)
        pygame.draw.rect(self.screen, (0, 200, 80), (bx, by, bw, bh), 2, border_radius=6)
        pygame.draw.rect(self.screen, (0, 100, 40), (bx+3, by+3, bw-6, bh-6), 1, border_radius=4)

        font_title = get_font('heading', 22)
        font_body  = get_font('body', 18)
        font_small = get_font('body', 16)

        # Title with chain rating
        _CHAIN_LABELS = {
            0: "XYZZY FAILED",
            1: "Echo",
            2: "Resonance",
            3: "Convergence",
            4: "Transcendence",
            5: "SINGULARITY",
        }
        label = _CHAIN_LABELS.get(chain, "XYZZY")
        bar = '#' * chain + '.' * (5 - chain)
        title_color = (0, 255, 120) if chain > 0 else (255, 60, 60)
        title_surf = font_title.render(f"XYZZY  //  {label}", True, title_color)
        self.screen.blit(title_surf, (bx + (bw - title_surf.get_width()) // 2, by + S(14)))

        bar_surf = font_small.render(f"[{bar}]  depth={chain}/5", True, (0, 180, 80))
        self.screen.blit(bar_surf, (bx + (bw - bar_surf.get_width()) // 2, by + S(42)))

        pygame.draw.line(self.screen, (0, 120, 50),
                         (bx + S(20), by + S(62)), (bx + bw - S(20), by + S(62)))

        # Result lines (word-wrapped)
        y = by + S(76)
        for text, color in result_lines:
            wrapped = self._wrap_text("> " + text, font_body, bw - S(50))
            for wl in wrapped:
                surf = font_body.render(wl, True, color)
                self.screen.blit(surf, (bx + S(24), y))
                y += font_body.get_height() + S(4)

        # Close prompt (no cooldown shown — keep it hidden)
        close_surf = font_small.render(
            "[ any key ] to close",
            True, (0, 200, 80)
        )
        self.screen.blit(close_surf, (bx + (bw - close_surf.get_width()) // 2, by + bh - S(24)))

    def _draw_quirks_screen(self):
        """Draw the quirks progress browser as a list plus detail pane."""
        data = getattr(self, '_quirks_data', [])
        unlocked_count = sum(1 for _, _, _, unlocked, _, _ in data if unlocked)
        panel = self._ui_modal_panel(
            f"QUIRKS PROGRESS - {unlocked_count}/{len(data)} UNLOCKED",
            border_color=FP.ARCANE_BRIGHT,
            max_w=1380,
            max_h=740,
        )
        body = self._ui_modal_body(panel)
        gutter = S(14)
        list_w = min(S(560), max(S(420), int(body.w * 0.42)))
        list_rect = pygame.Rect(body.x, body.y, list_w, body.h)
        detail_rect = pygame.Rect(list_rect.right + gutter, body.y,
                                  body.w - list_w - gutter, body.h)
        list_body = self._ui_subpanel(list_rect, "Progress List",
                                      border_color=FP.ARCANE_BRIGHT)
        detail_body = self._ui_subpanel(detail_rect, "Selected Quirk",
                                        border_color=FP.ARCANE_BRIGHT)

        if not data:
            self._ui_wrap_text("No quirk progress has been recorded yet.",
                               self.font_md, FP.FADED_TEXT, detail_body)
            self._ui_footer(panel, "ESC: close")
            return

        sel = max(0, min(getattr(self, '_quirks_sel', 0), len(data) - 1))
        self._quirks_sel = sel
        # A row is the quirk's name and its status, at 17 / 16 px (they were
        # 13 px with an 11 px effect line under them). The reward is in the
        # detail pane, in full.
        name_f = get_font('body', 17, bold=True)
        tag_f = get_font('body', 16, bold=True)
        row_h = max(S(44), name_f.get_height() + S(22))
        visible = max(1, list_body.h // row_h)
        scroll = getattr(self, '_quirks_scroll', 0)
        if sel < scroll:
            scroll = sel
        if sel >= scroll + visible:
            scroll = sel - visible + 1
        scroll = max(0, min(scroll, max(0, len(data) - visible)))
        self._quirks_scroll = scroll

        # The philosophy tier traits count questions: "112/147", not a
        # percentage, so the player sees how many are left.
        qsys = getattr(self, 'quirk_system', None)

        def _count(qid):
            return qsys.progress_count(qid) if qsys is not None else None

        def _label(qid, pct):
            count = _count(qid)
            return f"{count[0]}/{count[1]}" if count else f"{int(pct * 100)}%"

        # One column for the counts, as wide as the widest in the whole list
        # (not just the rows on screen, so it does not move as the list
        # scrolls): every bar ends at the same x and the counts sit right-
        # aligned in it. Each bar used to end where its own count began, so
        # "45%", "3/10" and "112/147" set three different bars.
        label_w = max([tag_f.size("100%")[0]]
                      + [tag_f.size(_label(q, pc))[0]
                         for q, _n, pc, unl, _e, _t in data if not unl])

        y = list_body.y
        for idx, (row_qid, name, pct, unlocked, effect, _) in enumerate(
                data[scroll:scroll + visible], start=scroll):
            rect = pygame.Rect(list_body.x, y, list_body.w - S(12), row_h - S(7))
            selected = idx == sel
            self._ui_row(rect, selected,
                        fill=(35, 43, 82) if selected else FP.MIDNIGHT,
                        border=FP.ARCANE_BRIGHT if selected else FP.ARCANE_DIM, radius=6)
            bg = KT.SELECTED if selected else KT.RAISED
            name_col = readable(FP.GOLD_BRIGHT if unlocked else FP.BODY_TEXT, bg)
            ty = rect.centery - name_f.get_height() // 2
            if unlocked:
                tag = tag_f.render("Unlocked", True, readable(FP.SUCCESS_TEXT, bg))
                self.screen.blit(tag, (rect.right - S(12) - tag.get_width(),
                                       rect.centery - tag.get_height() // 2))
                room = rect.w - S(36) - tag.get_width()
            else:
                pct_s = tag_f.render(_label(row_qid, pct), True, readable(FP.FADED_TEXT, bg))
                self.screen.blit(pct_s, (rect.right - S(12) - pct_s.get_width(),
                                         rect.centery - pct_s.get_height() // 2))
                bar = pygame.Rect(rect.right - S(24) - label_w - S(100),
                                  rect.centery - S(5), S(100), S(10))
                room = bar.x - rect.x - S(22)
                if name_f.size(name)[0] > room and get_font('body', 16, bold=True).size(name)[0] > room:
                    # A narrow list (compact window): the name keeps its
                    # room and the bar goes; the percentage still shows.
                    room = rect.w - S(36) - pct_s.get_width()
                else:
                    self._ui_progress_bar(bar, pct, color=FP.ARCANE_BRIGHT)
            nf, text = self._fit_line(name, room, (17, 16))
            self._ui_blit_text(text, nf, name_col, rect.x + S(10), ty)
            y += row_h

        if len(data) > visible:
            self._ui_scrollbar(list_body, scroll, len(data), visible,
                               color=FP.ARCANE_BRIGHT)

        qid, name, pct, unlocked, effect, trigger = data[sel]
        count = _count(qid)
        if count and not unlocked:
            done, need = count
            progress = f"Progress: {done} of {need} ({need - done} to go)"
        elif count:
            progress = f"Progress: {count[1]} of {count[1]} answered"
        else:
            progress = f"Progress: {int(pct * 100)}%"
        detail_lines = [
            (name, FP.GOLD_PALE, get_font('heading', 23)),
            (progress, FP.CYAN_ACCENT, self.font_sm),
        ]
        from quirk_text import quirk_description, quirk_hint
        if unlocked:
            detail_lines.append(("Unlocked", FP.SUCCESS_TEXT, self.font_sm))
            if effect:
                detail_lines += [
                    ("Reward", FP.GOLD_BRIGHT, self.font_sm),
                    (effect, FP.BODY_TEXT, self.font_sm),
                ]
            desc = quirk_description(qid)
            if desc:
                detail_lines += [
                    ("What it does", FP.GOLD_BRIGHT, self.font_sm),
                    (desc, FP.BODY_TEXT, self.font_sm),
                ]
            if trigger:
                detail_lines += [
                    ("How it unlocked", FP.GOLD_BRIGHT, self.font_sm),
                    (trigger, FP.FADED_TEXT, self.font_sm),
                ]
            from quirk_system import _QUIRK_FLAVOR
            quote = _QUIRK_FLAVOR.get(qid, '')
            if quote:
                detail_lines += [
                    ('', FP.FADED_TEXT, self.font_sm),
                    (f'"{quote}"', FP.PARCHMENT_LIGHT, self.font_sm),
                ]
        else:
            detail_lines.append(("Locked", FP.FADED_TEXT, self.font_sm))
            hint = quirk_hint(qid)
            if hint:
                # A nudge in the voice of the figure it is named for; the
                # exact condition and the reward stay hidden until earned.
                detail_lines += [
                    ("A hint", FP.GOLD_BRIGHT, self.font_sm),
                    (hint, FP.PARCHMENT_LIGHT, self.font_sm),
                ]
            detail_lines.append(
                ("The reward stays hidden until this quirk unlocks.",
                 FP.FADED_TEXT, self.font_sm))
        render_lines = []
        for text, color, fnt in detail_lines:
            for line in self._ui_text_lines(text, fnt, detail_body.w - S(12)):
                render_lines.append((line, color, fnt))
        self._ui_draw_scroll_lines(render_lines, self.font_sm, FP.BODY_TEXT,
                                   detail_body,
                                   getattr(self, '_quirks_detail_scroll', 0),
                                   line_gap=5)
        self._ui_footer(panel, "Up/Down: select   PgUp/PgDn: jump   ESC/W: close")

    def _draw_character_pack_sheet(self):
        try:
            from chain_equip import get_chain_subject
        except Exception:
            get_chain_subject = lambda item: getattr(item, 'equip_chain_subject', '') or 'geography'

        self._charsheet_clamp()
        p = self.player
        screen = self.screen
        draw_overlay(screen, 190)
        # The Midnight Codex kit: the sheet is one framed panel with an inset
        # plaque, kit sub-panels, rows, key badges and a key-hint footer
        # inside it (it used to draw its hint over the dimmed message log).
        kit = kit_on()

        font_title = get_font('heading', 25)
        font_head = get_font('body', 15, bold=True)
        # The kit's sheet keeps DESIGN_RULES 3's 16 px floor everywhere (the
        # slot labels were 11 px, the item names 12 px).
        font_body = get_font('body', 16 if kit else 13)
        font_bold = get_font('body', 16 if kit else 13, bold=True)
        font_small = get_font('body', 16 if kit else 11)
        font_tiny = get_font('body', 16 if kit else 10)
        leather = (82, 24, 22)

        def text(value, font, color, x, y):
            surf = font.render(str(value), True, color)
            screen.blit(surf, (x, y))
            return surf.get_rect(topleft=(x, y))

        def wrapped(value, font, color, rect, line_h=None, max_lines=None):
            line_h = S(line_h) if line_h else max(S(13), font.get_height() - S(1))
            lines = self._wrap_text(str(value), font, rect.w)
            if max_lines is not None:
                lines = lines[:max_lines]
            y = rect.y
            for line in lines:
                if y + line_h > rect.bottom:
                    break
                text(line, font, color, rect.x, y)
                y += line_h
            return y

        def panel(rect, title, accent=FP.GOLD):
            if kit:
                head = pygame.Rect(rect.x + 1, rect.y + 1, rect.w - 2, S(30))
                ui_theme.draw_piece(screen, 'subpanel', rect, body_color=KT.RAISED)
                ui_theme.draw_piece(screen, 'subpanel_header', head, accent=accent)
                hf = get_font('heading', 17, bold=True)
                ts = hf.render(display_title(title.upper()), True, KT.TEXT_HEAD)
                screen.blit(ts, (head.centerx - ts.get_width() // 2,
                                 head.y + (head.h - S(2) - ts.get_height()) // 2))
                return pygame.Rect(rect.x + S(12), head.bottom + S(10), rect.w - 2 * S(12),
                                   rect.bottom - head.bottom - S(18))
            pygame.draw.rect(screen, FP.MIDNIGHT, rect, border_radius=8)
            pygame.draw.rect(screen, accent, rect, 2, border_radius=8)
            pygame.draw.rect(screen, FP.MIDNIGHT_MID, rect.inflate(-S(8), -S(8)), 1, border_radius=5)
            header = pygame.Rect(rect.x + S(10), rect.y + S(8), rect.w - 2 * S(10), S(30))
            pygame.draw.rect(screen, FP.MIDNIGHT, header, border_radius=5)
            pygame.draw.line(screen, accent, (header.x + S(8), header.bottom - S(2)),
                             (header.right - S(8), header.bottom - S(2)), 1)
            title_s = font_head.render(title.upper(), True, FP.GOLD_BRIGHT)
            screen.blit(title_s, (header.centerx - title_s.get_width() // 2,
                                  header.centery - title_s.get_height() // 2))
            return pygame.Rect(rect.x + S(14), header.bottom + S(10), rect.w - 2 * S(14),
                               rect.h - (header.bottom - rect.y) - S(20))

        def row_rect(rect, selected=False, focus=False):
            if kit:
                if selected and focus:
                    ui_theme.draw_piece(screen, 'row_selected', rect, body_color=KT.SELECTED)
                else:
                    ui_theme.draw_piece(screen, 'row', rect, body_color=KT.RAISED)
                    if selected:
                        pygame.draw.rect(screen, KT.GOLD, rect, 1)
                return
            fill = FP.MIDNIGHT_MID if selected else FP.MIDNIGHT
            pygame.draw.rect(screen, fill, rect, border_radius=5)
            pygame.draw.rect(screen, FP.GOLD_BRIGHT if selected and focus else
                             FP.GOLD_DARK if selected else FP.ARCANE_DIM,
                             rect, 1, border_radius=5)

        def chip(rect, label, color, fg=FP.BODY_TEXT):
            if kit and color == leather:
                draw_key_badge(screen, rect, str(label), font_bold)
                return
            pygame.draw.rect(screen, color, rect, border_radius=5)
            label_s = font_bold.render(str(label), True, fg)
            screen.blit(label_s, (rect.centerx - label_s.get_width() // 2,
                                  rect.centery - label_s.get_height() // 2))

        def bar(x, y, w, label, value, max_value, color):
            text(label, font_bold, FP.BODY_TEXT, x, y)
            track = pygame.Rect(x + S(36), y + S(6), max(S(20), w - S(102)), S(9))
            ratio = max(0.0, min(1.0, value / max(1, max_value)))
            if kit:
                # The widest of the three values is kept clear (a fixed 94 px
                # let "210/210" run over the panel edge on a wide sheet), the
                # same for HP, MP and SP: each bar sized to its own value
                # ended at its own x ("210/210" against "15/15").
                val_w = max(font_body.size(f"{v}/{m}")[0] for v, m in (
                    (p.hp, p.max_hp), (p.mp, p.max_mp), (p.sp, p.max_sp),
                    (value, max_value))) + S(8)
                track = pygame.Rect(x + S(36), y + S(3),
                                    max(S(20), min(w - S(102), w - S(36) - val_w)), S(14))
                ui_theme.draw_piece(screen, 'bar_track', track)
                inner = track.inflate(-S(4), -S(4))
                if ratio:
                    screen.fill(color, (inner.x, inner.y, int(inner.w * ratio), inner.h))
                ui_theme.draw_piece(screen, 'bar_frame', track, body=False)
                text(f"{value}/{max_value}", font_body, FP.BODY_TEXT, track.right + S(8), y)
                return y + S(25)
            pygame.draw.rect(screen, FP.MIDNIGHT, track, border_radius=4)
            if ratio:
                pygame.draw.rect(screen, color,
                                 (track.x, track.y, int(track.w * ratio), track.h),
                                 border_radius=4)
            text(f"{value}/{max_value}", font_body, FP.BODY_TEXT, track.right + S(8), y - S(1))
            return y + S(25)

        def item_color(item):
            return FP.SLOT_EMPTY if item is None else ITEM_COLOR.get(getattr(item, 'item_class', ''), FP.BODY_TEXT)

        def display_item(item):
            return self._display_name(item) if item is not None else "(empty)"

        def preview_name(item, max_w, selected=False):
            if item is None:
                return "(empty)"
            name = display_item(item)
            if len(self._wrap_text(name, font_small, max_w)) <= 2:
                return name
            if selected:
                return name
            slot = getattr(item, 'slot', '') or getattr(item, 'item_class', 'item')
            if getattr(item, 'equip_chain_mode', ''):
                return f"Chain {slot}"
            if getattr(item, 'is_unique', False):
                return f"Unique {slot}"
            return f"{slot.title()} equipped"

        def bonus_label(key, value):
            if key == 'ac_bonus':
                return f"AC +{value}"
            if key.startswith('resistance_'):
                return f"{key[len('resistance_'):].replace('_', ' ').title()} resist +{value}"
            if key.startswith('stat_bonus_'):
                return f"{key[len('stat_bonus_'):]} {int(value):+d}"
            if key == 'regen_bonus':
                return f"Regen +{value}"
            if key.startswith('status_'):
                return f"{key[len('status_'):].replace('_', ' ').title()} status"
            if key.startswith('passive_'):
                return key[len('passive_'):].replace('_', ' ').title()
            return f"{key.replace('_', ' ').title()}: {value}"

        def tier_lines(item, tier, max_parts=2):
            bonuses = getattr(item, 'tier_bonuses', {}) or {}
            row = bonuses.get(str(tier), bonuses.get(tier, {})) or {}
            labels = [bonus_label(k, v) for k, v in row.items()]
            if len(labels) > max_parts:
                labels = labels[:max_parts] + [f"+{len(row) - max_parts} more"]
            return labels

        def ability_lines(item):
            if item is None:
                return []
            try:
                visible = self._kit_visible_level(item)
            except Exception:
                visible = int(getattr(item, 'id_level', 5))
            # The arsenal's lines (a coating, "Parry +2", a counter) are seen,
            # not identified: shown either way.
            arsenal = self._arsenal_card_lines(item)
            if visible < 3:
                return arsenal + ["Special properties unrevealed. Identify the item to learn more."]
            lines = list(arsenal)
            mode = getattr(item, 'equip_chain_mode', '')
            if mode and getattr(item, 'tier_bonuses', None):
                achieved = int(getattr(item, 'achieved_tier', 0) or 0)
                if achieved:
                    active = ', '.join(tier_lines(item, achieved, 3))
                    if active:
                        lines.append(f"T{achieved} active: {active}")
                lines.append(f"Attunes by {str(get_chain_subject(item)).title()} {_quiz_mode_phrase(mode)}")
            if isinstance(item, Weapon):
                spec = self._kit_weapon_special(item, visible)
                if spec and spec != '-':
                    lines.append(spec)
            if getattr(item, 'damage_resistances', None):
                bits = ', '.join(f"{k.title()} x{v}" for k, v in item.damage_resistances.items())
                lines.append(f"Resists {bits}")
            if not isinstance(item, Weapon):
                # What a named piece of armor does, in its own words, and the
                # plain worn bonuses. These used to be told nowhere: the card
                # of the Gauntlets of Mars said "No revealed special abilities".
                # A piece whose enchantment is its slot's guard says the
                # whole guard once (guards.guard_text: its make and its
                # enchantment together), never two shares that disagree.
                import enchantments as _ench_k
                import guards as _guards_k
                import rings as _rings_k
                _sg = _ench_k.is_slot_guard(item)
                _raw_el = getattr(item, 'ench_line', '')
                # Said as this copy works (a known curse or blessing moves
                # an enchantment's or a kind ring's level).
                _bk = self._copy_buc_known(item)
                _el = _ench_k.working_line(item, _bk)
                _spc = getattr(item, 'special', '') or ''
                _spc = _el if (_spc and _spc == _raw_el) else _rings_k.card_text(item, _bk)
                if _spc and not (_sg and _spc == _el):
                    lines.append(_spc)
                if _sg:
                    lines.append(_guards_k.guard_text(item))
                # A named piece's enchantment (its card text is its own).
                elif _el and _el != _spc:
                    lines.append(_el)
                if getattr(item, 'dodge_bonus', 0):
                    lines.append(f"Dodge +{item.dodge_bonus:.0%}")
                if getattr(item, 'toughness_bonus', 0):
                    lines.append(f"Toughness +{item.toughness_bonus:.0%}")
                if getattr(item, 'quiz_timer_bonus', 0):
                    lines.append(f"Combat Clock +{int(item.quiz_timer_bonus)}s")
                if getattr(item, 'spell_reflect', 0):
                    lines.append(f"Turns Back {item.spell_reflect:.0%} Of Spells And Fire")
                if getattr(item, 'fire_reflect', 0):
                    lines.append(f"Throws Back {item.fire_reflect:.0%} Of Every Fire Attack")
                if getattr(item, 'chain_bonus', 0):
                    lines.append(f"Every Chain That Lands Counts {int(item.chain_bonus)} Longer")
            fx = getattr(item, 'effects', None) or {}
            # (A stat an enchantment or a ring kind lends is in its line.)
            _said = bool(getattr(item, 'ench_id', '') or getattr(item, 'kind', ''))
            if fx:
                if 'stat' in fx and not _said:
                    lines.append(f"{fx['stat']} {int(fx.get('amount', 0)):+d}")
                if 'stat2' in fx:
                    lines.append(f"{fx['stat2']} {int(fx.get('amount2', 0)):+d}")
                if worn_statuses(fx):
                    lines.append("Grants " + " and ".join(
                        str(s).replace('_', ' ').title() for s in worn_statuses(fx)))
            cb = getattr(item, 'carry_bonus', None) or {}
            if cb.get('stat') and cb.get('amount'):
                lines.append(f"{cb['stat']} +{cb['amount']} while carried")
            return lines or ["No revealed special abilities."]

        focus = getattr(self, '_charsheet_focus', 'loadout')
        detail_source = self._charsheet_detail_source()
        _src, detail_entry, detail_item = self._charsheet_selection(source=detail_source)
        actions = self._charsheet_actions()

        # A full-height sheet, at most px(1600) wide, centred on the window
        # (SCALE_PLAN.md 3): uncapped, the item card would stretch to
        # ~1700 px on a 3440 px window. At 1280x720 it is the whole window,
        # exactly as before.
        sheet_w = min(layout.WINDOW_W, S(1600))
        sheet_x = (layout.WINDOW_W - sheet_w) // 2
        narrow = sheet_w < S(1500)
        margin = S(22) if narrow else S(34)
        header_h = S(74)
        gap = S(14)
        # The selected item's actions, by key (the same keys as the Kit);
        # only those possible right now are listed.
        footer = "   ".join(
            ["Arrows: move", "1-4/Tab: filter", "Enter: actions"]
            + [f"{k}: {lab}" for k, lab in self._item_action_hints(actions)]
            + ["ESC: close"])
        if kit:
            gap = S(10)
            outer = pygame.Rect(sheet_x + S(8), S(8), sheet_w - S(16), layout.WINDOW_H - S(16))
            draw_dark_panel(screen, outer, border_color=FP.GOLD)
            b = panel_band('panel', outer)
            header = draw_header_bar(screen, (outer.x, outer.y, outer.w, S(52)),
                                     text="Character / Pack", font=get_font('heading', 28),
                                     frame=(outer, FP.GOLD))
            info_f = get_font('body', 16)
            info = info_f.render(f"{getattr(self, 'player_name', 'Adventurer')}   "
                                 f"{floor_label(self.dungeon_level)}   Turn {self.turn_count}",
                                 True, KT.TEXT_DIM)
            iy = header.y + (header.h - S(4) - info.get_height()) // 2
            screen.blit(info, (header.x + S(40), iy))
            _cwt, _clim, _cstate = carry_state(p)
            _ccol = carry_color(_cstate)
            _hf = get_font('body', 16, bold=True)
            from treasure import weight_text as _gwt
            gd = _hf.render(f"Gold {self.player_gold:,} ({_gwt(self.player_gold)})", True, FP.GOLD_BRIGHT)
            # Right of the centred title: the load and the purse with its
            # weight. On a narrow window the load's word ("Heavy") gives way (the
            # Effects list always shows it), so nothing runs under the title.
            _title_w = get_font('heading', 28).size("Character / Pack")[0]
            _room = header.right - S(40) - gd.get_width() - S(24) - (header.centerx + _title_w // 2 + S(16))
            _load = f"Carrying {carry_numbers(p)}"
            if _cstate and _hf.size(f"{_load}   {_cstate}")[0] <= _room:
                _load += f"   {_cstate}"
            wt = _hf.render(_load, True, _ccol)
            screen.blit(gd, (header.right - S(40) - gd.get_width(), iy))
            screen.blit(wt, (header.right - S(40) - gd.get_width() - S(24) - wt.get_width(), iy))
            margin = b + S(10)
            sheet_x, sheet_w = outer.x, outer.w
            top = header.bottom + S(10)
            kh = key_hints_height()
            keys = pygame.Rect(outer.x + b + S(20), outer.bottom - b - S(6) - kh,
                               outer.w - 2 * (b + S(20)), kh)
            bottom = keys.y - S(26)
            draw_divider(screen, outer.x + b + S(28), keys.y - S(13), outer.w - 2 * (b + S(28)))
            draw_key_hints(screen, keys, footer)
        else:
            header = pygame.Rect(sheet_x + margin, margin, sheet_w - margin * 2, header_h)
            pygame.draw.rect(screen, FP.MIDNIGHT, header, border_radius=8)
            pygame.draw.rect(screen, FP.GOLD, header, 2, border_radius=8)
            text("CHARACTER / PACK", font_title, FP.GOLD_BRIGHT, header.x + S(18), header.y + S(12))
            text(f"{getattr(self, 'player_name', 'Adventurer')}   {floor_label(self.dungeon_level)}   Turn {self.turn_count}",
                 font_body, FP.FADED_TEXT, header.x + S(20), header.y + S(44))
            _cwt, _clim, _cstate = carry_state(p)
            _ctext = f"Carrying {carry_numbers(p)}" + (f"  {_cstate}" if _cstate else "")
            text(_ctext, font_bold, carry_color(_cstate),
                 min(header.right - S(198), header.right - S(18) - font_bold.size(_ctext)[0]),
                 header.y + S(15))
            from treasure import weight_text as _gwt
            text(f"Gold {self.player_gold:,} ({_gwt(self.player_gold)})", font_bold, FP.GOLD_BRIGHT,
                 header.right - S(198), header.y + S(40))
            top = header.bottom + S(14)
            footer_h = font_small.get_height()
            bottom = layout.WINDOW_H - margin - footer_h - S(6)
        content_h = bottom - top
        left_w = S(252) if narrow else S(286)
        loadout_w = S(322) if narrow else S(392)
        pack_w = S(318) if narrow else S(382)
        detail_w = sheet_w - margin * 2 - left_w - loadout_w - pack_w - gap * 3
        if detail_w < S(300):
            pack_w = max(S(284), pack_w - (S(310) - detail_w))
            detail_w = sheet_w - margin * 2 - left_w - loadout_w - pack_w - gap * 3

        profile_rect = pygame.Rect(sheet_x + margin, top, left_w, content_h)
        loadout_rect = pygame.Rect(profile_rect.right + gap, top, loadout_w, content_h)
        pack_rect = pygame.Rect(loadout_rect.right + gap, top, pack_w, content_h)
        detail_rect = pygame.Rect(pack_rect.right + gap, top, detail_w, content_h)
        if layout.WINDOW_H > layout.WINDOW_W * 1.2:
            # PORTRAIT (bug bash 4, call 19): four full-height columns left
            # each one a narrow strip with most of it empty. Two rows of two:
            # Character and Loadout over Pack and the Item Card.
            inner_w = sheet_w - margin * 2
            col_w = (inner_w - gap) // 2
            # As tall as the loadout list needs (one row per slot), at most half.
            _lh = get_font('body', 16).get_height()
            _need = (S(30) + S(28) + len(self._charsheet_loadout_entries())
                     * (_lh + S(8) + S(3)))
            top_h = min((content_h - gap) // 2, _need)
            low_y = top + top_h + gap
            low_h = bottom - low_y
            x0 = sheet_x + margin
            profile_rect = pygame.Rect(x0, top, col_w, top_h)
            loadout_rect = pygame.Rect(x0 + col_w + gap, top, inner_w - col_w - gap, top_h)
            pack_rect = pygame.Rect(x0, low_y, col_w, low_h)
            detail_rect = pygame.Rect(x0 + col_w + gap, low_y, inner_w - col_w - gap, low_h)

        if kit:
            self._charsheet_kit_panels(
                p, panel, row_rect, chip, bar, text, wrapped, item_color, display_item,
                ability_lines, tier_lines, leather, focus, detail_item, actions,
                profile_rect, loadout_rect, pack_rect, detail_rect)
        else:
            self._charsheet_plain_panels(
                p, panel, row_rect, chip, bar, text, wrapped, item_color, display_item,
                preview_name, ability_lines, tier_lines, leather, focus, detail_item,
                actions, profile_rect, loadout_rect, pack_rect, detail_rect,
                font_body, font_bold, font_small, font_tiny, kit)

        if not kit:
            hint = font_small.render(footer, True, FP.HINT_TEXT)
            screen.blit(hint, (header.centerx - hint.get_width() // 2,
                               layout.WINDOW_H - margin - hint.get_height()))

    def _monster_lore_rows(self) -> list:
        """The @ sheet's Monster Lore entries, as (head, detail) pairs: the
        Loremaster title and completed circles first, then each family the
        hero knows, highest tier first ("Restless Dead" over "Lore:
        Grave-Salt"). The caller draws as many as fit, then "+N more"."""
        import family_lore
        p = self.player
        rows = []
        if family_lore.is_loremaster(p):
            rows.append(("Loremaster", ''))
        for cid in family_lore.complete_circles(p):
            c = family_lore.circles().get(cid) or {}
            rows.append((c.get('name', ''), (c.get('boon') or {}).get('name', '')))
        for short, tier_name, names in family_lore.lore_rows(p):
            rows.append((short, f"{tier_name}: {', '.join(names)}" if names else tier_name))
        return rows

    def _draw_monster_lore(self, text, body, y, font, head_font, lh, reserve) -> int:
        """Draw the Monster Lore block from `y` and return the new y. Each
        entry is its head (a family and its tier) and, when it has
        techniques, a faded detail, both WRAPPED to the panel (never cut
        short); entries stop while `reserve` px are still free below, and
        the rest are counted in "+N more"."""
        from text_layout import wrap_lines
        text("Monster Lore", head_font, FP.GOLD_BRIGHT, body.x, y)
        y += lh
        limit = body.bottom - reserve
        rows = self._monster_lore_rows()
        if not rows:
            hint = wrap_lines("None yet. Study corpses to learn their families.", body.w, font)
            if y + lh * len(hint) > limit:
                hint = ["None yet."]
            for line in hint:
                text(line, font, FP.FADED_TEXT, body.x, y)
                y += lh
            return y
        indent = S(12)
        shown = 0
        compact = False
        for head, detail in rows:
            more_line = lh if shown < len(rows) - 1 else 0
            lines = None
            if not compact:
                lines = [(ln, FP.BODY_TEXT, 0) for ln in wrap_lines(head, body.w, font)]
                if detail:
                    lines += [(ln, FP.FADED_TEXT, indent)
                              for ln in wrap_lines(detail, body.w - indent, font)]
                if y + lh * len(lines) + more_line > limit:
                    # Short of room (a 1280x720 window with effects active
                    # showed only "+4 more" over empty panel): the rest go
                    # by name alone, their techniques left to B, Tab.
                    compact, lines = True, None
            if lines is None:
                lines = [(ln, FP.BODY_TEXT, 0) for ln in wrap_lines(head, body.w, font)]
                if y + lh * len(lines) + more_line > limit:
                    break
            for ln, col, dx in lines:
                text(ln, font, col, body.x + dx, y)
                y += lh
            shown += 1
        if shown < len(rows):
            more = f"+{len(rows) - shown} more (B, then Tab: Families)"
            if font.size(more)[0] > body.w:
                more = f"+{len(rows) - shown} more"
            text(more, font, FP.FADED_TEXT, body.x, y)
            y += lh
        return y

    def _charsheet_kit_panels(self, p, panel, row_rect, chip, bar, text, wrapped,
                              item_color, display_item, ability_lines, tier_lines,
                              leather, focus, detail_item, actions,
                              profile_rect, loadout_rect, pack_rect, detail_rect):
        """The character sheet's four panels in the Midnight Codex kit.

        VISUAL_REVIEW (2026-10-16): every line is 16 px or more (slot labels
        were 11 px); the loadout is one labelled list, so a long item name
        wraps instead of being cut; the Kit Summary card that repeated the
        header's weight, the AC and the pack count is gone (its Flat DR moved
        to the stats); effects are one full chip each; Resistances says
        "None" rather than standing empty; the pack's art sits clear of the
        names; the Item Card names the item's kind once and reads its lore.
        """
        from status_effects import EFFECT_INFO
        screen = self.screen
        f16 = get_font('body', 16)
        f16b = get_font('body', 16, bold=True)
        lh = f16.get_height()

        # -- Character ---------------------------------------------------
        body = panel(profile_rect, "Character", FP.GOLD)
        y = body.y
        y = bar(body.x, y, body.w, "HP", p.hp, p.max_hp, FP.DANGER_TEXT)
        y = bar(body.x, y, body.w, "MP", p.mp, p.max_mp, FP.MP_BLUE)
        y = bar(body.x, y, body.w, "SP", p.sp, p.max_sp, FP.SP_GREEN)
        y += S(8)
        cell_gap = S(8)
        cell_w = (body.w - cell_gap) // 2
        cell_h = lh + S(8)

        def cell_at(r, label, value, col):
            row_rect(r)
            ls = f16.render(label, True, readable(FP.FADED_TEXT, KT.RAISED))
            screen.blit(ls, (r.x + S(7), r.centery - ls.get_height() // 2))
            vs = f16b.render(str(value), True, readable(col, KT.RAISED))
            screen.blit(vs, (r.right - S(8) - vs.get_width(), r.centery - vs.get_height() // 2))

        def cell(idx, y0, label, value, col):
            cell_at(pygame.Rect(body.x + (idx % 2) * (cell_w + cell_gap),
                                y0 + (idx // 2) * (cell_h + S(4)), cell_w, cell_h),
                    label, value, col)

        def flow(entries, y0) -> int:
            """Two cells to a row; one whose label and value would not both
            fit half a row (a speed like 15.6 beside "Speed" at a small
            window ran into its label) takes the whole row, after the ones
            that pair up. Returns the rows used."""
            def wide_of(e):
                return f16.size(e[0])[0] + f16b.size(str(e[1]))[0] + S(7) + S(8) + S(6) > cell_w
            entries = ([e for e in entries if not wide_of(e)]
                       + [e for e in entries if wide_of(e)])
            slot = 0
            for label, value, col in entries:
                wide = wide_of((label, value, col))
                if wide and slot % 2:
                    slot += 1
                r = pygame.Rect(body.x + (slot % 2) * (cell_w + cell_gap),
                                y0 + (slot // 2) * (cell_h + S(4)),
                                2 * cell_w + cell_gap if wide else cell_w, cell_h)
                cell_at(r, label, value, col)
                slot += 2 if wide else 1
            return (slot + 1) // 2

        stats = [("STR", p.STR), ("CON", p.CON), ("DEX", p.DEX),
                 ("INT", p.INT), ("WIS", p.WIS), ("PER", p.PER)]
        for idx, (name, value) in enumerate(stats):
            col = FP.GOLD_BRIGHT if value >= 13 else FP.DANGER_TEXT_LIGHT if value < 10 else FP.BODY_TEXT
            cell(idx, y, name, value, col)
        y += 3 * (cell_h + S(4)) + S(6)
        metrics = [
            ("AC", str(p.get_ac()), FP.SUCCESS_TEXT if p.get_ac() <= 5 else FP.GOLD_BRIGHT),
            ("Sight", str(p.get_sight_radius()), FP.BODY_TEXT),
            ("Clock", f"{p.combat_clock()}s", FP.GOLD_BRIGHT),
            ("Spells", str(len(getattr(p, 'known_spells', {}))), FP.MP_BLUE_TEXT),
            # What Dexterity and Constitution are doing for you right now
            # (Dexterity gives no AC: the dodge, and the speed below).
            ("Dodge", f"{round(100 * p.dodge_chance())}%", FP.BODY_TEXT),
            ("Tough", f"{round(100 * p.toughness())}%", FP.BODY_TEXT),
        ]
        # Speed, on the monsters' scale (10 is ordinary), always: Dexterity
        # makes it more, armour too heavy for Strength and the load less
        # (the defence model, 2026-11-16). Gold over 10, red under it.
        _spd = p.get_speed()
        metrics.append(("Speed", f"{round(_spd, 1):g}", FP.GOLD_BRIGHT if _spd > 10
                        else FP.DANGER_TEXT_LIGHT if _spd < 10 else FP.BODY_TEXT))
        dr = getattr(p, 'damage_resistances', {}) or {}
        for k, v in dr.items():
            metrics.append((f"{_cap(k)} DR", str(v), FP.MP_BLUE_TEXT))
        y += flow(metrics, y) * (cell_h + S(4)) + S(8)

        text("Effects", f16b, FP.GOLD_BRIGHT, body.x, y)
        y += lh + S(4)
        active = []
        _cstate = carry_state(p)[2]
        if _cstate:          # the load first: it is why the steps are slow
            active.append((_cstate, carry_color(_cstate)))
        import songs as _songs
        if _songs.effect_label(p):   # a dish's song, its time left (songs.py)
            active.append((_songs.effect_label(p), FP.GOLD_BRIGHT))
        for eid, dur in getattr(p, 'status_effects', {}).items():
            if dur == 0:
                continue
            info = EFFECT_INFO.get(eid)
            name, col = (info[0], info[1]) if info else (_cap(eid), FP.BODY_TEXT)
            active.append((f"{name} {dur}" if self._effect_count(eid, dur) else name, col))
        chip_h = lh + S(6)
        # Room kept for Monster Lore: its heading, one entry (up to three
        # wrapped lines) and "+N more"; just the heading and "None yet" when
        # the hero knows no family.
        lore_h = (5 if self._monster_lore_rows() else 3) * (lh + S(4)) + S(6)
        room = max(0, (body.bottom - y - 2 * (lh + S(4)) - lh - lore_h) // (chip_h + S(4)))
        shown = active[:max(1, room)] if active else []
        for label, col in shown:
            r = pygame.Rect(body.x, y, body.w, chip_h)
            row_rect(r)
            pygame.draw.rect(screen, col, (r.x, r.y, S(3), r.h))
            ls = f16b.render(label, True, readable(col, KT.RAISED))
            screen.blit(ls, (r.x + S(10), r.centery - ls.get_height() // 2))
            y += chip_h + S(4)
        if not active:
            text("None", f16, FP.FADED_TEXT, body.x, y)
            y += lh + S(4)
        elif len(active) > len(shown):
            text(f"+{len(active) - len(shown)} more", f16, FP.FADED_TEXT, body.x, y)
            y += lh + S(4)
        y += S(6)
        # Monster Lore: the families the hero knows and the techniques they
        # give him (src/family_lore.py lore_rows), with "+N more".
        _res_n = max(1, len(getattr(p, 'resistances', {}) or {}))
        y = self._draw_monster_lore(text, body, y, f16, f16b, lh + S(4),
                                    reserve=(1 + _res_n) * (lh + S(4)) + S(6))
        y += S(6)
        text("Resistances", f16b, FP.GOLD_BRIGHT, body.x, y)
        y += lh + S(4)
        res = list(getattr(p, 'resistances', {}).items())
        if not res and y + lh <= body.bottom:
            text("None", f16, FP.FADED_TEXT, body.x, y)
        for dtype, mult in res:
            if y + lh > body.bottom:
                break                 # a short window: never draw past the panel
            col = FP.SUCCESS_TEXT if mult < 1 else FP.DANGER_TEXT_LIGHT
            text(_cap(dtype), f16, FP.BODY_TEXT, body.x, y)
            ms = f16b.render(f"x{mult:.2f}", True, readable(col, KT.RAISED))
            screen.blit(ms, (body.right - ms.get_width(), y))
            y += lh + S(3)

        # -- Loadout: one labelled list ----------------------------------
        body = panel(loadout_rect, "Loadout", FP.CYAN_ACCENT)
        loadout = self._charsheet_loadout_entries()
        label_w = max(f16.size(e['label'])[0] for e in loadout) + S(14)
        name_w = body.w - label_w - S(16)
        rows = []
        for entry in loadout:
            item = entry.get('item')
            lines = self._wrap_text(self._loadout_entry_text(entry) or display_item(item),
                                    f16, name_w) or ['']
            rows.append((entry, item, lines))
        one = lh + S(8)
        total = sum(one + (len(ls) - 1) * lh for _e, _i, ls in rows) + S(3) * len(rows)
        if total > body.h:
            rows = [(e, i, ls[:1]) for e, i, ls in rows]
        y = body.y
        sel_idx = getattr(self, '_charsheet_loadout_idx', 0)
        for idx, (entry, item, lines) in enumerate(rows):
            h = one + (len(lines) - 1) * lh
            if y + h > body.bottom:
                break
            r = pygame.Rect(body.x, y, body.w, h)
            selected = idx == sel_idx
            row_rect(r, selected=selected, focus=(focus == 'loadout'))
            bg = KT.SELECTED if selected and focus == 'loadout' else KT.RAISED
            text(entry['label'], f16, readable(FP.FADED_TEXT, bg), r.x + S(8), r.y + S(4))
            ty = r.y + S(4)
            for ln in lines:
                if len(lines) == 1 and f16.size(ln)[0] > name_w:
                    ln = fit_text(ln, f16, name_w)
                text(ln, f16, readable(item_color(item), bg), r.x + S(8) + label_w, ty)
                ty += lh
            y += h + S(3)

        # -- Pack ----------------------------------------------------------
        body = panel(pack_rect, "Pack", FP.GOLD)
        active_filter = self._charsheet_current_pack_filter()
        tab_labels = [
            ("1 All", "all", FP.GOLD),
            ("2 Gear", "gear", FP.CYAN_ACCENT),
            ("3 Food", "food", FP.SUCCESS_TEXT),
            ("4 Lore", "lore", FP.MP_BLUE_TEXT),
        ]
        tab_w = (body.w - S(18)) // 4
        _tf = get_font('body', 16, bold=True)
        if any(_tf.size(lab)[0] > tab_w - S(10) for lab, _k, _c in tab_labels):
            # A narrow pack (compact window): the words alone; the footer's
            # "1-4/Tab Filter" still names the keys.
            tab_labels = [(lab.split(' ', 1)[1], k, c) for lab, k, c in tab_labels]
        y = body.y
        for idx, (label, key, col) in enumerate(tab_labels):
            r = pygame.Rect(body.x + idx * (tab_w + S(6)), y, tab_w, S(28))
            self._ui_chip(r, label, active=(key == active_filter), color=col)
        y += S(36)
        pack = self._charsheet_pack_entries()
        pack_total = len(self._charsheet_pack_entries(filtered=False))
        count_y = y
        text(self._charsheet_count_label(active_filter, len(pack), pack_total), f16b,
             FP.SUCCESS_TEXT, body.x, count_y)
        y += lh + S(8)
        isz = self.MENU_ICON_SIZE
        key_w = S(26)
        text_x = S(7) + key_w + S(8) + isz + S(8) + S(12)
        # Clear of the row's right border by the row padding (``sm`` + 4):
        # "Wt 0.25" used to touch it (VISUAL_REVIEW_2 minor 5).
        name_w = body.w - text_x - S(12)
        metas = []
        for entry in pack:
            item = entry['item']
            try:
                idl = self._kit_visible_level(item)
            except Exception:
                idl = 0
            _kind = str(getattr(item, 'slot', None) or getattr(item, 'item_class', 'item'))
            parts = [_cap(_kind), f"Wt {getattr(item, 'weight', 0):g}"]
            # Known by Hand (no quiz to put it on) or the weapon At Your
            # Back: second, so a narrow pack still shows it.
            _mark = ('Readied' if self._readied_mark(item)
                     else self._known_by_hand_mark(item))
            if _mark:
                parts.insert(1, _mark)
            if hasattr(item, 'id_level') and idl < 5:
                parts.append(_identify_status_label(idl).split(' (')[0])
            meta = "   ".join(parts)
            if f16.size(meta)[0] > name_w:
                meta = "  ".join(parts)
            if f16.size(meta)[0] > name_w and len(parts) > 2:
                meta = "  ".join(parts[:2])      # the Item Card says the rest
            if f16.size(meta)[0] > name_w:
                meta = parts[0]                  # a narrow pack: the kind; the card has the weight
            metas.append((self._wrap_text(display_item(item), f16b, name_w) or [''], meta))
        two = any(len(n) > 1 for n, _m in metas)
        # Text block + 8 px above and below it inside the row, + the 6 px
        # gap between rows: a wrapped name no longer pushes its sub-line
        # onto the row border (VISUAL_REVIEW_2 minor 5).
        pack_row_h = (2 if two else 1) * lh + lh + 2 * S(8) + S(6)
        visible_rows = max(1, (body.bottom - y) // pack_row_h)
        pack_idx = getattr(self, '_charsheet_pack_idx', 0)
        scroll = getattr(self, '_charsheet_pack_scroll', 0)
        if pack_idx < scroll:
            scroll = pack_idx
        if pack_idx >= scroll + visible_rows:
            scroll = pack_idx - visible_rows + 1
        scroll = max(0, min(scroll, max(0, len(pack) - visible_rows)))
        self._charsheet_pack_scroll = scroll
        if len(pack) > visible_rows:
            range_label = f"{scroll + 1}-{min(scroll + visible_rows, len(pack))} of {len(pack)}"
            range_s = f16.render(range_label, True, readable(FP.HINT_TEXT, KT.RAISED))
            screen.blit(range_s, (body.right - range_s.get_width(), count_y))
        if not pack:
            wrapped("No items in this filter.", f16, FP.FADED_TEXT,
                    pygame.Rect(body.x, y + S(8), body.w, S(50)), line_h=20)
        for idx, entry in enumerate(pack[scroll:scroll + visible_rows], start=scroll):
            r = pygame.Rect(body.x, y, body.w, pack_row_h - S(6))
            selected = idx == pack_idx
            row_rect(r, selected=selected, focus=(focus == 'pack'))
            bg = KT.SELECTED if selected and focus == 'pack' else KT.RAISED
            chip(pygame.Rect(r.x + S(7), r.centery - S(13), key_w, S(26)), entry['letter'], leather)
            item = entry['item']
            well = pygame.Rect(r.x + S(7) + key_w + S(8), r.centery - isz // 2 - S(4),
                               isz + S(8), isz + S(8))
            self._ui_well(well)
            self._draw_menu_icon(item, well.x + S(4), well.y + S(4))
            names, meta = metas[idx]
            # name line(s) and the meta line, centred together in the row
            ty = r.y + (r.h - (len(names[:2]) + 1) * lh) // 2
            for ln in names[:2]:
                text(ln, f16b, readable(item_color(item), bg), r.x + text_x, ty)
                ty += lh
            text(meta, f16, readable(FP.FADED_TEXT, bg), r.x + text_x, ty + S(1))
            y += pack_row_h

        # -- Item card -------------------------------------------------------
        body = panel(detail_rect, "Item Card", FP.GOLD)
        y = body.y
        if detail_item is None:
            wrapped("Select an equipped item or pack item to inspect it.",
                    f16, FP.FADED_TEXT, pygame.Rect(body.x, y, body.w, S(80)), line_h=20)
            return
        well = pygame.Rect(body.x, y, isz + S(8), isz + S(8))
        self._ui_well(well)
        self._draw_menu_icon(detail_item, well.x + S(4), well.y + S(4))
        title_x = well.right + S(14)
        title_font = get_font('heading', 20 if body.w >= S(330) else 18)
        for line in self._wrap_text(display_item(detail_item), title_font, body.right - title_x)[:3]:
            text(line, title_font, FP.GOLD_BRIGHT, title_x, y)
            y += title_font.get_height()
        cls = str(getattr(detail_item, 'item_class', 'item') or 'item')
        slot = str(getattr(detail_item, 'slot', '') or '')
        kind = _cap(cls) if not slot or slot == cls else f"{_cap(cls)}, {_cap(slot)}"
        text(kind, f16, FP.FADED_TEXT, title_x, y + S(2))
        y = max(y + lh + S(12), well.bottom + S(12))

        if actions:
            btn_h = lh + S(10)
            btn_w = (body.w - S(6)) // 2
            for idx, action in enumerate(actions):
                r = pygame.Rect(body.x + (idx % 2) * (btn_w + S(6)),
                                y + (idx // 2) * (btn_h + S(6)), btn_w, btn_h)
                selected = focus == 'actions' and idx == getattr(self, '_charsheet_action_idx', 0)
                row_rect(r, selected=selected, focus=(focus == 'actions'))
                bg = KT.SELECTED if selected and focus == 'actions' else KT.RAISED
                enabled = action.get('enabled', True)
                off = readable(FP.FADED_TEXT, bg)
                kr = pygame.Rect(r.x + S(5), r.centery - S(12), S(24), S(24))
                draw_key_badge(screen, kr, action['key'], f16b,
                               color=None if enabled else off)
                text(action['label'], f16, readable(KT.TEXT_BODY, bg) if enabled else off,
                     kr.right + S(8), r.centery - lh // 2)
            y += ((len(actions) + 1) // 2) * (btn_h + S(6)) + S(8)
            y = self._draw_item_action_reasons(body.x, y, body.w, actions, KT.RAISED)
        y = self._draw_item_feedback(body.x, y, body.w, body.bottom, KT.RAISED)

        try:
            visible = self._kit_visible_level(detail_item)
        except Exception:
            visible = int(getattr(detail_item, 'id_level', 5))
        meta_rows = [
            ("Weight", f"{getattr(detail_item, 'weight', 0):g}"),
            ("Identity", _identify_status_label(visible) if hasattr(detail_item, 'id_level') else "-"),
        ]
        if hasattr(detail_item, 'buc'):
            meta_rows.append(("Blessing", _cap(getattr(detail_item, 'buc', 'uncursed'))
                              if self._copy_buc_known(detail_item) else "Unknown"))
        if visible >= 3:
            meta_rows += self._kit_armour_rows(detail_item)
            if isinstance(detail_item, Weapon):
                meta_rows.append(("Damage", self._kit_damage_str(detail_item)))
            if getattr(detail_item, 'equip_chain_mode', ''):
                meta_rows.append(("Attune", _quiz_mode_phrase(
                    getattr(detail_item, 'equip_chain_mode', '')).capitalize()))
            res = getattr(detail_item, 'damage_resistances', None) or {}
            if res:
                meta_rows.append(("Resists", ", ".join(f"{_cap(k)} x{v}" for k, v in res.items())))
            # A common body armour's forms and elements, and any body
            # armour's weight class (gear.protection_line, weight_line).
            import gear as _ap_c
            _pl = _ap_c.protection_line(detail_item)
            if _pl:
                meta_rows.append(("Protects", _pl))
            _wl = _ap_c.weight_line(detail_item)
            if _wl:
                meta_rows.append(("Wear", _wl))
        lab_w = max(f16.size(lbl)[0] for lbl, _v in meta_rows) + S(14)
        for label, value in meta_rows:
            vlines = self._wrap_text(str(value), f16b, body.w - lab_w - S(8)) or ['']
            if y + lh * len(vlines) > body.bottom:
                break
            text(label, f16, FP.FADED_TEXT, body.x, y)
            for vl in vlines:
                text(vl, f16b, FP.BODY_TEXT, body.x + lab_w, y)
                y += lh + S(2)
        y += S(8)

        def section(title, lines, color=FP.BODY_TEXT):
            nonlocal y
            if not lines or y + 2 * lh > body.bottom:
                return
            text(title, f16b, FP.GOLD_BRIGHT, body.x, y)
            y += lh + S(4)
            for line in lines:
                for seg in self._wrap_text(line, f16, body.w):
                    if y + lh > body.bottom:
                        return
                    text(seg, f16, color, body.x, y)
                    y += lh + S(1)
            y += S(8)

        section("Special Abilities", ability_lines(detail_item))
        tiers = getattr(detail_item, 'tier_bonuses', None)
        if tiers:
            achieved = int(getattr(detail_item, 'achieved_tier', 0) or 0)
            section("Chain Unlocks", [
                f"Tier {t}{' (active)' if t <= achieved else ''}: "
                f"{'; '.join(tier_lines(detail_item, t, 3)) or '?'}" for t in range(1, 6)])
        lore = getattr(detail_item, 'lore', '') if visible >= 4 else ''
        if lore and y + 3 * lh < body.bottom:
            # As many whole sentences as the card holds; X reads the rest.
            text("Lore", f16b, FP.GOLD_BRIGHT, body.x, y)
            y += lh + S(4)
            room = (body.bottom - y - lh - S(4)) // (lh + S(1))
            import re as _re
            sentences = _re.split(r'(?<=[.!?])\s+', display_text(str(lore)))
            shown = []
            for sent in sentences:
                n = len(self._wrap_text(' '.join(shown + [sent]), f16, body.w))
                if n > room:
                    break
                shown.append(sent)
            for seg in self._wrap_text(' '.join(shown), f16, body.w) if shown else []:
                text(seg, f16, FP.LORE_BLUE_BODY, body.x, y)
                y += lh + S(1)
            if len(shown) < len(sentences):
                text("X: read the full lore", f16, FP.HINT_TEXT, body.x, y + S(2))

    def _charsheet_plain_panels(self, p, panel, row_rect, chip, bar, text, wrapped,
                                item_color, display_item, preview_name, ability_lines,
                                tier_lines, leather, focus, detail_item, actions,
                                profile_rect, loadout_rect, pack_rect, detail_rect,
                                font_body, font_bold, font_small, font_tiny, kit):
        """The character sheet's four panels without the art kit (as drawn
        before the kit existed)."""
        from status_effects import EFFECT_INFO
        screen = self.screen
        # Character panel
        body = panel(profile_rect, "Character", FP.GOLD)
        y = body.y
        y = bar(body.x, y, body.w, "HP", p.hp, p.max_hp, FP.DANGER_TEXT)
        y = bar(body.x, y, body.w, "MP", p.mp, p.max_mp, FP.MP_BLUE)
        y = bar(body.x, y, body.w, "SP", p.sp, p.max_sp, FP.SP_GREEN)
        y += S(10)
        chip_w = (body.w - S(10)) // 2
        for idx, (name, value) in enumerate([
            ("STR", p.STR), ("CON", p.CON), ("DEX", p.DEX),
            ("INT", p.INT), ("WIS", p.WIS), ("PER", p.PER),
        ]):
            r = pygame.Rect(body.x + (idx % 2) * (chip_w + S(10)), y + (idx // 2) * S(29),
                            chip_w, S(24))
            row_rect(r)
            text(name, font_tiny, FP.FADED_TEXT, r.x + S(7), r.y + S(5))
            col = FP.GOLD_BRIGHT if value >= 13 else FP.DANGER_TEXT if value < 10 else FP.BODY_TEXT
            text(str(value), font_bold, col, r.right - S(36), r.y + S(3))
        y += S(94)
        metrics = [
            ("AC", str(p.get_ac()), FP.SUCCESS_TEXT if p.get_ac() <= 5 else FP.GOLD_BRIGHT),
            ("Sight", str(p.get_sight_radius()), FP.BODY_TEXT),
            ("Clock", f"{p.combat_clock()}s", FP.GOLD_BRIGHT),
            ("Spells", str(len(getattr(p, 'known_spells', {}))), FP.MP_BLUE_TEXT),
            # What Dexterity and Constitution are doing for you right now
            # (Dexterity gives no AC: the dodge, and the speed below).
            ("Dodge", f"{round(100 * p.dodge_chance())}%", FP.BODY_TEXT),
            ("Tough", f"{round(100 * p.toughness())}%", FP.BODY_TEXT),
        ]
        # Speed, on the monsters' scale (10 is ordinary), always: Dexterity
        # makes it more, armour too heavy for Strength and the load less
        # (the defence model, 2026-11-16). Gold over 10, red under it.
        _spd = p.get_speed()
        metrics.append(("Speed", f"{round(_spd, 1):g}", FP.GOLD_BRIGHT if _spd > 10
                        else FP.DANGER_TEXT_LIGHT if _spd < 10 else FP.BODY_TEXT))
        for idx, (label, value, col) in enumerate(metrics):
            r = pygame.Rect(body.x + (idx % 2) * (chip_w + S(10)), y + (idx // 2) * S(27),
                            chip_w, S(22))
            row_rect(r)
            text(label, font_tiny, FP.FADED_TEXT, r.x + S(7), r.y + S(4))
            # Right-aligned inside the cell: a value like "15.6" from x + 58
            # ran onto the cell's border at small windows (the contrast gate).
            vx = min(r.x + S(58), r.right - S(6) - font_bold.size(str(value))[0])
            text(value, font_bold, col, vx, r.y + S(3))
        y += ((len(metrics) + 1) // 2) * S(27) + S(14)
        text("Effects", font_bold, FP.GOLD_BRIGHT, body.x, y)
        y += S(22)
        chips = []
        _cwt, _clim, _cstate = carry_state(p)
        if _cstate:          # the load, first: it is why the steps are slow
            chips.append((_cstate, carry_color(_cstate)))
        import songs as _songs
        if _songs.effect_label(p):   # a dish's song, its time left (songs.py)
            chips.append((_songs.effect_label(p), FP.GOLD_BRIGHT))
        for eid, dur in getattr(p, 'status_effects', {}).items():
            if dur == 0:
                continue
            info = EFFECT_INFO.get(eid)
            name, col = (info[0], info[1]) if info else (eid.replace('_', ' ').title(), FP.BODY_TEXT)
            chips.append((f"{name} {dur}" if self._effect_count(eid, dur) else name, col))
        for idx, (label, col) in enumerate(chips[:4]):
            r = pygame.Rect(body.x + (idx % 2) * (chip_w + S(10)), y + (idx // 2) * S(27),
                            chip_w, S(22))
            row_rect(r)
            wrapped(label, font_small, col,
                    pygame.Rect(r.x + S(7), r.y + S(5), r.w - 2 * S(7), r.h - S(7)),
                    line_h=12, max_lines=1)
        y += S(62)
        # Monster Lore (src/family_lore.py lore_rows), with "+N more".
        _res_n = min(5, max(1, len(getattr(p, 'resistances', {}) or {})))
        y = self._draw_monster_lore(text, body, y, font_small, font_bold, S(21),
                                    reserve=S(22) + _res_n * S(21))
        y += S(6)
        text("Resistances", font_bold, FP.GOLD_BRIGHT, body.x, y)
        y += S(22)
        for dtype, mult in list(getattr(p, 'resistances', {}).items())[:5]:
            if y + S(18) > body.bottom:
                break                 # a short window: never draw past the panel
            col = FP.SUCCESS_TEXT if mult < 1 else FP.DANGER_TEXT
            text(dtype.title(), font_body, FP.BODY_TEXT, body.x, y)
            text(f"x{mult:.2f}", font_bold, col, body.x + S(110), y)
            y += S(21)

        # Loadout panel
        body = panel(loadout_rect, "Loadout", FP.CYAN_ACCENT)
        loadout = self._charsheet_loadout_entries()
        summary_h = S(108)
        slot_row_count = max(1, (len(loadout) + 1) // 2)
        row_h = max(S(40), min(S(54), (body.h - summary_h - S(12)) // slot_row_count))
        col_w = (body.w - S(10)) // 2
        for idx, entry in enumerate(loadout):
            r = pygame.Rect(body.x + (idx % 2) * (col_w + S(10)),
                            body.y + (idx // 2) * row_h, col_w, row_h - S(5))
            selected = idx == getattr(self, '_charsheet_loadout_idx', 0)
            row_rect(r, selected=selected, focus=(focus == 'loadout'))
            text(entry['label'], font_tiny, FP.FADED_TEXT, r.x + S(7), r.y + S(5))
            item = entry.get('item')
            name = (self._loadout_entry_text(entry)
                    or preview_name(item, r.w - 2 * S(7), selected=selected))
            wrapped(name, font_small, item_color(item),
                    pygame.Rect(r.x + S(7), r.y + S(17), r.w - 2 * S(7), r.h - S(17)),
                    line_h=13, max_lines=2)

        summary = pygame.Rect(body.x, body.bottom - summary_h, body.w, summary_h)
        if not (kit and ui_theme.draw_piece(screen, 'card', summary, body_color=KT.RAISED)):
            pygame.draw.rect(screen, FP.MIDNIGHT, summary, border_radius=6)
            pygame.draw.rect(screen, FP.ARCANE_DIM, summary, 1, border_radius=6)
        text("Kit Summary", font_bold, FP.GOLD_BRIGHT, summary.x + S(10), summary.y + S(8))
        _load = carry_state(p)
        _n_pack = len(self._charsheet_pack_entries(filtered=False))   # every item; no 26 cap
        for i, (label, value, col) in enumerate([
            ("Armor", f"AC {p.get_ac()}", FP.SUCCESS_TEXT),
            ("Carrying", carry_numbers(p) + (f"  {_load[2]}" if _load[2] else ""),
             carry_color(_load[2])),
            ("Flat DR", " / ".join(f"{k[:3]} {v}" for k, v in getattr(p, 'damage_resistances', {}).items()) or "-",
             FP.MP_BLUE_TEXT),
            ("Pack", f"{_n_pack} item{'' if _n_pack == 1 else 's'}", FP.BODY_TEXT),
        ]):
            yy = summary.y + S(32) + i * S(19)
            text(label, font_small, FP.FADED_TEXT, summary.x + S(10), yy)
            text(value, font_bold, col, summary.x + S(92), yy)

        # Pack panel
        body = panel(pack_rect, "Pack", FP.GOLD)
        active_filter = self._charsheet_current_pack_filter()
        tab_labels = [
            ("1 All", "all", FP.GOLD),
            ("2 Gear", "gear", FP.CYAN_ACCENT),
            ("3 Food", "food", FP.SUCCESS_TEXT),
            ("4 Lore", "lore", FP.MP_BLUE_TEXT),
        ]
        tab_w = (body.w - S(18)) // 4
        y = body.y
        for idx, (label, key, col) in enumerate(tab_labels):
            r = pygame.Rect(body.x + idx * (tab_w + S(6)), y, tab_w, S(26))
            active = key == active_filter
            if kit:
                self._ui_chip(r, label, active=active, color=col)
                continue
            pygame.draw.rect(screen, FP.MIDNIGHT_MID if active else FP.MIDNIGHT,
                             r, border_radius=5)
            pygame.draw.rect(screen, col if active else FP.ARCANE_DIM, r, 1, border_radius=5)
            s = font_small.render(label, True, FP.BODY_TEXT)
            screen.blit(s, (r.centerx - s.get_width() // 2, r.centery - s.get_height() // 2))
        y += S(36)
        pack = self._charsheet_pack_entries()
        pack_total = len(self._charsheet_pack_entries(filtered=False))
        filter_label = active_filter.title()
        count_y = y
        text(self._charsheet_count_label(active_filter, len(pack), pack_total), font_bold, FP.SUCCESS_TEXT, body.x, count_y)
        y += S(26)
        pack_row_h = S(57)
        visible_rows = max(1, (body.bottom - y) // pack_row_h)
        pack_idx = getattr(self, '_charsheet_pack_idx', 0)
        scroll = getattr(self, '_charsheet_pack_scroll', 0)
        if pack_idx < scroll:
            scroll = pack_idx
        if pack_idx >= scroll + visible_rows:
            scroll = pack_idx - visible_rows + 1
        scroll = max(0, min(scroll, max(0, len(pack) - visible_rows)))
        self._charsheet_pack_scroll = scroll
        if len(pack) > visible_rows:
            range_label = f"{scroll + 1}-{min(scroll + visible_rows, len(pack))} of {len(pack)}"
            range_s = font_small.render(range_label, True, FP.HINT_TEXT)
            screen.blit(range_s, (body.right - range_s.get_width(), count_y + S(2)))
        if not pack:
            empty = "No items in this filter."
            wrapped(empty, font_body, FP.FADED_TEXT,
                    pygame.Rect(body.x, y + S(8), body.w, S(50)), line_h=17)
        icon_x = S(40)
        text_x = icon_x + self.MENU_ICON_SIZE - S(4)      # 68 at UI scale 1
        for idx, entry in enumerate(pack[scroll:scroll + visible_rows], start=scroll):
            r = pygame.Rect(body.x, y, body.w, pack_row_h - S(6))
            selected = idx == pack_idx
            row_rect(r, selected=selected, focus=(focus == 'pack'))
            chip(pygame.Rect(r.x + S(7), r.y + S(8), S(25), S(23)), entry['letter'], leather)
            item = entry['item']
            self._draw_menu_icon(item, r.x + icon_x, r.y + S(8))
            name = display_item(item)
            wrapped(name, font_bold, item_color(item),
                    pygame.Rect(r.x + text_x, r.y + S(5), r.w - text_x - S(9), S(31)),
                    line_h=15, max_lines=2)
            try:
                idl = self._kit_visible_level(item)
                id_text = _identify_status_label(idl)
            except Exception:
                id_text = "Unknown"
            _kind = str(getattr(item, 'slot', None) or getattr(item, 'item_class', 'item'))
            _mark = ('Readied' if self._readied_mark(item)
                     else self._known_by_hand_mark(item))
            meta = (f"{_kind.replace('_', ' ').title()}   " + (f"{_mark}   " if _mark else '')
                    + f"Wt {getattr(item, 'weight', 0):g}   {id_text}")
            text(meta, font_tiny, FP.FADED_TEXT, r.x + text_x, r.bottom - S(15))
            y += pack_row_h

        # Detail / actions panel
        body = panel(detail_rect, "Item Card", FP.GOLD)
        y = body.y
        if detail_item is None:
            wrapped("Select an equipped item or pack item to inspect it.",
                    font_body, FP.FADED_TEXT, pygame.Rect(body.x, y, body.w, S(80)), line_h=17)
        else:
            self._draw_menu_icon(detail_item, body.x, y + S(2))
            title_x = body.x + self.MENU_ICON_SIZE + S(20)
            title_font = get_font('heading', 20 if body.w >= S(330) else 17)
            title_lines = self._wrap_text(display_item(detail_item), title_font, body.right - title_x)
            for line in title_lines[:4]:
                text(line, title_font, FP.GOLD_BRIGHT, title_x, y)
                y += S(22)
            text(f"{getattr(detail_item, 'item_class', 'item')} / {getattr(detail_item, 'slot', getattr(detail_item, 'item_class', 'item'))}",
                 font_body, FP.FADED_TEXT, title_x, y + S(1))
            y = max(y + S(28), body.y + S(64))

            if actions:
                cols = 2
                btn_h = S(29)
                btn_w = (body.w - S(6)) // 2
                for idx, action in enumerate(actions):
                    r = pygame.Rect(body.x + (idx % cols) * (btn_w + S(6)),
                                    y + (idx // cols) * S(35), btn_w, btn_h)
                    selected = focus == 'actions' and idx == getattr(self, '_charsheet_action_idx', 0)
                    row_rect(r, selected=selected, focus=(focus == 'actions'))
                    enabled = action.get('enabled', True)
                    text(action['key'], font_bold, FP.GOLD_BRIGHT if enabled else FP.FADED_TEXT,
                         r.x + S(8), r.y + S(7))
                    text(action['label'], font_small, FP.BODY_TEXT if enabled else FP.FADED_TEXT,
                         r.x + S(30), r.y + S(7))
                y += ((len(actions) + 1) // 2) * S(35) + S(10)
                y = self._draw_item_action_reasons(body.x, y, body.w, actions, FP.MIDNIGHT)
            y = self._draw_item_feedback(body.x, y, body.w, body.bottom, FP.MIDNIGHT)

            try:
                visible = self._kit_visible_level(detail_item)
            except Exception:
                visible = int(getattr(detail_item, 'id_level', 5))
            meta_rows = [
                ("Weight", f"{getattr(detail_item, 'weight', 0):g}"),
                ("ID", _identify_status_label(visible) if hasattr(detail_item, 'id_level') else "-"),
            ]
            if hasattr(detail_item, 'buc'):
                meta_rows.append(("Blessing", _cap(getattr(detail_item, 'buc', 'uncursed')) if self._copy_buc_known(detail_item) else "Unknown"))
            if visible >= 3:
                meta_rows += self._kit_armour_rows(detail_item, short=True)
                if isinstance(detail_item, Weapon):
                    meta_rows.append(("Damage", self._kit_damage_str(detail_item)))
                if getattr(detail_item, 'equip_chain_mode', ''):
                    meta_rows.append(("Attune", _quiz_mode_phrase(getattr(detail_item, 'equip_chain_mode', '')).capitalize()))
            col_w = (body.w - S(10)) // 2

            def vx_off(label):
                # the value starts after its label (was a fixed 66 px, which
                # cut "Identified" short in a narrow card)
                return S(66) if not kit else max(S(40), font_tiny.size(label)[0] + S(16))
            for idx, (label, value) in enumerate(meta_rows[:6]):
                r = pygame.Rect(body.x + (idx % 2) * (col_w + S(10)),
                                y + (idx // 2) * S(28), col_w, S(24))
                if not (kit and ui_theme.draw_piece(screen, 'card', r, body_color=KT.RAISED)):
                    pygame.draw.rect(screen, FP.MIDNIGHT, r, border_radius=5)
                text(label, font_tiny, FP.FADED_TEXT, r.x + S(7), r.y + S(5))
                wrapped(str(value), font_small, FP.BODY_TEXT,
                        pygame.Rect(r.x + vx_off(label), r.y + S(5), r.w - vx_off(label) - S(6), r.h - S(6)),
                        line_h=12, max_lines=1)
            y += ((len(meta_rows[:6]) + 1) // 2) * S(28) + S(10)

            res = getattr(detail_item, 'damage_resistances', None) or {}
            # A common body armour's forms and elements, and any body
            # armour's weight class (gear.card_lines), in the same card.
            import gear as _ap_p
            _ap_lines = _ap_p.card_lines(detail_item)
            _res_text = "; ".join(
                ([", ".join(f"{k.title()} x{v}" for k, v in res.items())] if res else [])
                + _ap_lines)
            if visible >= 3 and _res_text:
                r = pygame.Rect(body.x, y, body.w, S(70) if _ap_lines else S(42))
                if not (kit and ui_theme.draw_piece(screen, 'card', r, body_color=KT.RAISED)):
                    pygame.draw.rect(screen, FP.MIDNIGHT, r, border_radius=5)
                text("Resist", font_tiny, FP.FADED_TEXT, r.x + S(7), r.y + S(6))
                wrapped(_res_text,
                        font_small, FP.BODY_TEXT,
                        pygame.Rect(r.x + S(78), r.y + S(6), r.w - S(86), r.h - S(8)),
                        line_h=14)
                y += r.h + S(8)

            text("Special Abilities", font_bold, FP.GOLD_BRIGHT, body.x, y)
            y += S(22)
            for line in ability_lines(detail_item)[:6]:
                for seg in self._wrap_text(line, font_small, body.w)[:2]:
                    if y + S(14) > body.bottom - S(88):
                        break
                    text(seg, font_small, FP.BODY_TEXT, body.x, y)
                    y += S(15)
                if y + S(14) > body.bottom - S(88):
                    break
            y += S(8)

            tiers = getattr(detail_item, 'tier_bonuses', None)
            if tiers and y + S(58) < body.bottom:
                text("Chain Unlocks", font_bold, FP.GOLD_BRIGHT, body.x, y)
                y += S(23)
                achieved = int(getattr(detail_item, 'achieved_tier', 0) or 0)
                if body.w < S(340):
                    chip_gap = S(6)
                    chip_w = (body.w - chip_gap * 4) // 5
                    for tier in range(1, 6):
                        active = tier <= achieved
                        r = pygame.Rect(body.x + (tier - 1) * (chip_w + chip_gap), y, chip_w, S(28))
                        pygame.draw.rect(screen, FP.MIDNIGHT_MID if active else FP.MIDNIGHT,
                                         r, border_radius=5)
                        pygame.draw.rect(screen, FP.SUCCESS_TEXT if tier == achieved else FP.GOLD_DARK if active else FP.ARCANE_DIM,
                                         r, 1, border_radius=5)
                        s = font_bold.render(f"T{tier}", True, FP.SUCCESS_TEXT if active else FP.FADED_TEXT)
                        screen.blit(s, (r.centerx - s.get_width() // 2, r.centery - s.get_height() // 2))
                    y += S(38)
                    active = "; ".join(tier_lines(detail_item, max(1, achieved), 3))
                    wrapped(f"T{achieved} active: {active}", font_small, FP.BODY_TEXT,
                            pygame.Rect(body.x, y, body.w, body.bottom - y), line_h=14, max_lines=3)
                else:
                    for tier in range(1, 6):
                        if y + S(34) > body.bottom:
                            break
                        active = tier <= achieved
                        detail = "; ".join(tier_lines(detail_item, tier, 2)) or "?"
                        lines = self._wrap_text(detail, font_small, body.w - S(58))
                        r = pygame.Rect(body.x, y, body.w, max(S(31), S(10) + len(lines[:2]) * S(14)))
                        pygame.draw.rect(screen, FP.MIDNIGHT_MID if active else FP.MIDNIGHT,
                                         r, border_radius=5)
                        pygame.draw.rect(screen, FP.SUCCESS_TEXT if tier == achieved else FP.GOLD_DARK if active else FP.ARCANE_DIM,
                                         r, 1, border_radius=5)
                        chip(pygame.Rect(r.x + S(7), r.y + S(6), S(34), S(20)), f"T{tier}",
                             FP.SUCCESS_TEXT if active else leather,
                             FP.MIDNIGHT if active else FP.BODY_TEXT)
                        wrapped(detail, font_small, FP.BODY_TEXT if active else FP.FADED_TEXT,
                                pygame.Rect(r.x + S(50), r.y + S(7), r.w - S(58), r.h - S(9)),
                                line_h=14, max_lines=2)
                        y += r.h + S(5)


    def _draw_character_sheet(self):
        self._draw_character_pack_sheet()

    def _draw_cow_encounter(self):
        """Draw the cow dialog overlay."""
        desc = (
            "A cow stands here, alone in the dungeon. It stares at you with "
            "large brown eyes, chewing slowly. This is deeply unusual. Moo."
        )
        if self._cow_dialog_phase == 'options':
            body = [desc]
            if self._cow_poke_count > 0:
                body.extend([
                    '',
                    (f"You have poked this cow {self._cow_poke_count} "
                     f"time{'s' if self._cow_poke_count != 1 else ''}.",
                     FP.FADED_TEXT),
                ])
            # One colour for the three choices: green / lavender / yellow
            # meant nothing (VISUAL_REVIEW, cow_encounter).
            options = [
                {'key': '1', 'label': 'Feed the cow (costs an ingredient)',
                 'color': FP.PARCHMENT_LIGHT},
                {'key': '2', 'label': 'Walk away. That was weird.',
                 'color': FP.PARCHMENT_LIGHT},
                {'key': '3', 'label': 'Poke the cow.',
                 'color': FP.PARCHMENT_LIGHT},
            ]
            footer = "1-3: choose   |   Esc: walk away"
        else:
            body = [desc]
            options = None
            footer = "Enter / Space / Esc: continue"

        self._ui_message_card(
            "A COW",
            body,
            options=options,
            footer=footer,
            border_color=FP.AMBER_ACCENT,
            title_color=FP.GOLD_BRIGHT,
            max_w=700,
            max_h=390,
        )

    def _draw_emberpup_encounter(self):
        """The abandoned Emberpup's screen (emberpup_encounter.py): its
        picture on the left, the phase's words or choices on the right.
        Sized to what the phase holds and centred, like the NPC encounter."""
        import emberpup_encounter as ep
        d = ep.data()
        pup = getattr(self, '_emberpup_npc', None)
        phase = getattr(self, '_emberpup_phase', 'options')
        border = FP.AMBER_ACCENT

        draw_overlay(self.screen, 190)
        kit = bool(panel_band('panel', pygame.Rect(0, 0, S(860), S(400))))
        bw = min(S(860), layout.WINDOW_W - S(48))
        b = S(16) if kit else 0
        inner_w = bw - 2 * (b + S(28)) if kit else bw - 2 * S(30)
        # His picture: in the rain, or under the leaf cloak once it is left.
        pic = lore_art.plate('monster', ep.sprite_of(pup), S(192))
        pic_w = (pic.get_width() + S(24)) if pic is not None else 0
        text_w = inner_w - pic_w
        font = get_font('body', 18)
        line_h = font.get_height() + S(4)
        row_h = S(50)
        irow_h = S(44)          # a 28 px key badge: a shorter one let a tall letter poke out over the row edge

        def text_h(paras):
            n = sum(len(self._wrap_text(display_text(p), font, text_w)) for p in paras)
            return n * line_h + max(0, len(paras) - 1) * S(10)

        if phase == 'story':
            paras = list(d['story'])
            content_h = text_h(paras)
        elif phase == 'options':
            # Where his trust stands, a step warmer each feed (plan 3.8b).
            paras = [ep.waiting_text(pup)]
            content_h = text_h(paras) + S(14) + 5 * (row_h + S(8))
        elif phase == 'select_food':
            paras = [d['pick_food']]
            content_h = text_h(paras) + S(12) + min(ep.FOOD_PAGE, len(self._emberpup_food)) * (irow_h + S(6))
        else:
            paras = [getattr(self, '_emberpup_text', '') or '']
            content_h = text_h(paras)
        content_h = max(content_h, pic.get_height() + S(8) if pic is not None else 0)
        head_h = S(48)
        foot_h = S(8) + key_hints_height() + S(32)
        bh = 2 * b + head_h + S(18) + content_h + S(10) + foot_h
        bh = max(S(240), min(bh, layout.WINDOW_H - S(48)))
        bx = _centre_x(bw)
        by = _centre_y(bh)
        panel = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border)
        if panel_band('panel', panel):
            b = panel_band('panel', panel)
            body_top = self._ui_header(panel, d['title'], border_color=border, h=48)
            _div, _keys, foot_bottom = self._ui_footer_metrics(panel)
            body_rect = pygame.Rect(bx + b + S(28), body_top + S(4),
                                    bw - 2 * (b + S(28)), foot_bottom - body_top - S(4))
        else:
            draw_header_bar(self.screen, (bx, by, bw, S(44)),
                            text=d['title'],
                            font=get_font('heading', 20),
                            text_color=FP.GOLD_BRIGHT,
                            accent=border,
                            frame=(panel, border))
            draw_divider(self.screen, bx + S(20), by + S(54), bw - 2 * S(20))
            body_rect = pygame.Rect(bx + S(30), by + S(72), bw - 2 * S(30), bh - S(124))

        if pic is not None:
            well = pygame.Rect(body_rect.x, body_rect.y, pic.get_width() + S(8),
                               pic.get_height() + S(8))
            pygame.draw.rect(self.screen, FP.MIDNIGHT, well)
            self.screen.blit(pic, (well.x + S(4), well.y + S(4)))
            pygame.draw.rect(self.screen, border, well, 1)
        tx = body_rect.x + pic_w
        col = pygame.Rect(tx, body_rect.y, body_rect.right - tx, body_rect.h)

        y = col.y
        more = ""
        if phase in ('story', 'outcome'):
            more = self._ui_set_piece_page(paras, col)
        else:
            for i, p in enumerate(paras):
                if i:
                    y += S(10)
                y = self._ui_wrap_text(display_text(p), font, FP.PARCHMENT_LIGHT,
                                       pygame.Rect(col.x, y, col.w, col.bottom - y), line_gap=4)

        if phase == 'story':
            self._ui_footer(panel, f"{more}Enter / Space: continue   |   Esc: walk away")
        elif phase == 'options':
            y += S(14)
            for key, which in (('1', 'feed'), ('2', 'ignore'), ('3', 'attack'), ('4', 'choose'),
                               ('5', 'shelter')):
                self._ui_action_row(pygame.Rect(col.x, y, col.w, row_h), key,
                                    display_text(d['options'][which]), color=FP.PARCHMENT_LIGHT)
                y += row_h + S(8)
            self._ui_footer(panel, "1-5: choose   |   Esc: leave it be")
        elif phase == 'select_food':
            y += S(12)
            food = self._emberpup_food
            top = self._emberpup_food_scroll
            list_rect = pygame.Rect(col.x, y, col.w - S(10), col.bottom - y)
            for i, item in enumerate(food[top:top + ep.FOOD_PAGE]):
                self._ui_action_row(pygame.Rect(list_rect.x, y, list_rect.w, irow_h),
                                    chr(97 + i), self._display_name(item),
                                    color=FP.PARCHMENT_LIGHT)
                y += irow_h + S(6)
            self._ui_scrollbar(list_rect, top, len(food), ep.FOOD_PAGE, color=border)
            self._ui_footer(panel, "a-i: give   |   Up/Down: scroll   |   Esc: back")
        else:
            self._ui_footer(panel, f"{more}Enter / Space / Esc: continue")

    def _draw_npc_encounter(self):
        """Draw the NPC moral encounter overlay — multi-phase.

        The panel is sized to what the phase holds and centred on the window
        (VISUAL_REVIEW minor 3: the text filled the top fifth of a tall,
        mostly empty panel). The title is gold on the plaque like every
        other title (it took the NPC's colour, dim lavender); the body is
        set at the reading size of the other modals (20 px)."""
        enc = self._npc_encounter_active
        if enc is None:
            return

        border = tuple(enc['color'])
        phase = self._npc_encounter_phase
        phase_label = self._NPC_PHASE_LABELS.get(phase, 'ENCOUNTER')

        draw_overlay(self.screen, 190)
        kit = bool(panel_band('panel', pygame.Rect(0, 0, S(860), S(400))))
        bw = min(S(860), layout.WINDOW_W - S(48))
        b = S(16) if kit else 0
        text_w = bw - 2 * (b + S(28)) if kit else bw - 2 * S(30)
        font = get_font('body', 20)
        line_h = font.get_height() + S(4)
        row_h = S(58)
        # The scene text after text_variants, and only the options the hero
        # can see (requires / hidden_group), up to four (encounter_schema).
        scene = getattr(self, '_npc_encounter_text', None) or enc['text']
        visible = self._npc_visible_options() if phase == 'options' else []
        # The figure's picture beside the words on the story pages (the scene
        # and the result): its map art, on the plate the lore pages and the
        # Emberpup's screen use. The choice pages keep the full width.
        pic = None
        if phase in ('text', 'outcome'):
            pic = lore_art.plate('monster', enc.get('sprite_id') or 'npc_traveler', S(144))
        pic_w = (pic.get_width() + S(24)) if pic is not None else 0
        text_w -= pic_w
        story = display_text(scene if phase == 'text' else (self._npc_outcome_text or ''))
        if phase == 'options':
            content_h = S(32) + len(visible) * (row_h + S(10))
        elif phase == 'select_item':
            content_h = S(54) + min(9, len(self._npc_item_list)) * (S(36) + S(6))
        else:
            content_h = len(self._ui_text_lines(story, font, text_w)) * line_h
        if pic is not None:
            content_h = max(content_h, pic.get_height() + S(8))
        head_h = S(48)
        foot_h = S(8) + key_hints_height() + S(32)
        bh = 2 * b + head_h + S(18) + content_h + S(10) + foot_h
        bh = max(S(240), min(bh, layout.WINDOW_H - S(48)))
        bx = _centre_x(bw)
        by = _centre_y(bh)
        panel = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border)
        b = panel_band('panel', panel)
        if b:
            # Plaque with the encounter's name; the phase chip at its right
            # end, clear of the title (right_reserve).
            hr = header_rect(panel, S(48))
            title = enc['name'].upper()
            chip_w = self._encounter_chip_w()
            side = max(S(160), S(40) + chip_w + S(10))      # the chip's end of the plaque
            title_font, left = self._encounter_title_fit(title, hr.w, side)
            body_top = self._ui_header(panel, title, border_color=border, font=title_font,
                                       h=48, right_reserve=side, left_reserve=left)
            self._ui_chip(pygame.Rect(hr.right - S(40) - chip_w,
                                      hr.y + (hr.h - S(4) - S(28)) // 2, chip_w, S(28)),
                          display_title(phase_label), active=True, color=border)
            _div, _keys, foot_bottom = self._ui_footer_metrics(panel)
            body_rect = pygame.Rect(bx + b + S(28), body_top + S(4),
                                    bw - 2 * (b + S(28)), foot_bottom - body_top - S(4))
        else:
            draw_header_bar(self.screen, (bx, by, bw, S(44)),
                            text=enc['name'].upper(),
                            font=get_font('heading', 20),
                            text_color=FP.GOLD_BRIGHT,
                            accent=border,
                            frame=(panel, border))
            self._ui_chip(pygame.Rect(bx + bw - S(136), by + S(10), S(110), S(28)),
                          phase_label, active=True, color=border)
            draw_divider(self.screen, bx + S(20), by + S(54), bw - 2 * S(20))

            body_rect = pygame.Rect(bx + S(30), by + S(72), bw - 2 * S(30), bh - S(124))

        # A hostile scene refuses Esc before a choice (JNL-06): no "walk away".
        _held = bool(enc.get('hostile')) and not self._npc_committed()
        if pic is not None:
            well = pygame.Rect(body_rect.x, body_rect.y, pic.get_width() + S(8),
                               pic.get_height() + S(8))
            pygame.draw.rect(self.screen, FP.MIDNIGHT, well)
            self.screen.blit(pic, (well.x + S(4), well.y + S(4)))
            pygame.draw.rect(self.screen, border, well, 1)
            body_rect = pygame.Rect(body_rect.x + pic_w, body_rect.y,
                                    body_rect.w - pic_w, body_rect.h)
        if phase in ('text', 'outcome'):
            keys = ("Enter / Space / Esc: continue" if phase == 'outcome'
                    else "Enter / Space: continue" if _held
                    else "Enter / Space: continue   |   Esc: walk away")
            if self._npc_draw_story(story, body_rect):
                keys = f"Up/Down: scroll   |   {keys}"
            self._ui_footer(panel, keys)
            return

        if phase == 'options':
            y = body_rect.y
            self._ui_blit_text("Choose what you do next.",
                               get_font('body', 18), FP.FADED_TEXT,
                               body_rect.x, y)
            y += S(32)
            for i, (_raw, opt) in enumerate(visible):
                row = pygame.Rect(body_rect.x, y, body_rect.w, row_h)
                from npc_encounters import gold_pct_label
                _lbl = opt['label'] + gold_pct_label(opt.get('cost'), self._purse_wealth(),
                                                     self.dungeon_level)
                self._ui_action_row(row, str(i + 1), display_text(_lbl),
                                    color=FP.PARCHMENT_LIGHT)
                y += row_h + S(10)
            # The keys go as far as the options shown (JNL-05: "1-3" over 4).
            _keys = f"1-{len(visible)}: choose" if len(visible) > 1 else "1: choose"
            self._ui_footer(panel, _keys if _held else f"{_keys}   |   Esc: walk away")
            return

        if phase == 'select_item':
            selected = getattr(self, '_npc_selected_option', None) or {}
            y = body_rect.y
            self._ui_wrap_text(display_text(selected.get('label', 'Choose an item to give:')),
                               get_font('body', 18), FP.PARCHMENT_LIGHT,
                               pygame.Rect(body_rect.x, y, body_rect.w, S(44)),
                               line_gap=2, max_lines=2)
            y += S(54)
            items = self._npc_item_list
            visible = items[self._npc_item_scroll:self._npc_item_scroll + 9]
            irow_h = S(36)
            list_rect = pygame.Rect(body_rect.x, y, body_rect.w - S(10),
                                    body_rect.bottom - y)
            for i, item in enumerate(visible):
                row = pygame.Rect(list_rect.x, y, list_rect.w, irow_h)
                self._ui_action_row(row, chr(97 + i), self._display_name(item),
                                    color=FP.PARCHMENT_LIGHT)
                y += irow_h + S(6)
            self._ui_scrollbar(list_rect, self._npc_item_scroll,
                               len(items), 9, color=border)
            self._ui_footer(panel, "a-i: select item   |   Up/Down: scroll   |   Esc: back")
            return

    _NPC_PHASE_LABELS = {
        'text': 'ENCOUNTER',
        'options': 'CHOICE',
        'select_item': 'OFFER',
        'outcome': 'RESULT',
    }
    # The sizes an encounter's title steps down through before it ellipsizes.
    _NPC_TITLE_SIZES = (32, 28, 26, 24, 22, 20, 18, 16)

    def _encounter_chip_w(self) -> int:
        """The phase chip's width: from the longest of its words, so that it
        holds each and stays put from page to page ("Encou..." at 960x540)."""
        f = get_font('body', 16, bold=True)
        kept = self.__dict__.get('_chip_w_kept')
        if kept is None or kept[0] != (f, S(16)):
            w = max(f.size(display_title(t))[0] for t in self._NPC_PHASE_LABELS.values())
            kept = self._chip_w_kept = ((f, S(16)), max(S(110), w + S(16)))
        return kept[1]

    def _encounter_title_fit(self, title, plaque_w, side):
        """(font, left reserve) of an encounter's title: centred clear of the
        chip and stepped down until it fits; at the smallest size it may
        take the chip's share of the left end too (bug bash 3.6.0 h3-16)."""
        shown = display_title(display_text(title))
        for size in self._NPC_TITLE_SIZES:
            font = get_font('heading', size)
            if len(self._ui_cached_lines(shown, font, plaque_w - 2 * side)) == 1:
                return font, side
        return font, 0

    # The sizes an encounter's story steps down through before it scrolls.
    _NPC_STORY_SIZES = (20, 18, 16)

    def _npc_draw_story(self, text, rect) -> bool:
        """An encounter's scene or result, whole (``_ui_draw_story``). True
        when it scrolls, so the footer can say how."""
        at = self._ui_draw_story(((text, FP.PARCHMENT_LIGHT),), rect, self._NPC_STORY_SIZES,
                                 getattr(self, '_npc_text_scroll', 0))
        self._npc_text_scroll = at or 0
        return at is not None

    def _draw_judgment(self):
        """Draw the Altar of the Last Judgment result overlay."""
        if self.karma > 0:
            border = FP.GOLD
            judgment = "Mercy remembered"
        elif self.karma < 0:
            border = FP.BLOOD
            judgment = "Debt remembered"
        else:
            border = FP.FADED_TEXT
            judgment = "Balance remembered"

        body = [
            (f"Karma: {self.karma} - {judgment}", border),
            '',
        ]
        body.extend((line, border if line.isupper() else FP.PARCHMENT_LIGHT)
                    for line in self._judgment_text.splitlines())
        self._ui_message_card(
            "THE ALTAR OF THE LAST JUDGMENT",
            body,
            footer="Enter / Space / Esc: continue",
            border_color=border,
            title_color=border,
            max_w=820,
            max_h=430,
        )

    def render(self):
        cam_x, cam_y = self._camera()
        self.screen.fill((0, 0, 0))

        # Set up renderer view mode each frame (the Underway Run's race keeps
        # the whole oval in view: game_race._race_full_view)
        _race_view = self._race_view() if hasattr(self, '_race_view') else None
        _zoom = 'race' if _race_view is not None else self.zoom_mode
        if _zoom == 'race':
            self.renderer.set_view_origin(layout.MAP_X, 0)
            self.renderer.set_close_up(
                _race_view[0], _race_view[1], self.dungeon.width, self.dungeon.height,
                layout.MAP_W, layout.GAME_H, tile_size=_race_view[2])
        elif _zoom == 'close':
            self.renderer.set_view_origin(layout.MAP_X, 0)
            self.renderer.set_close_up(
                self.player.x, self.player.y,
                self.dungeon.width, self.dungeon.height,
                layout.MAP_W, layout.GAME_H, tile_size=64)
        elif _zoom == 'medium':
            self.renderer.set_view_origin(layout.MAP_X, 0)
            self.renderer.set_close_up(
                self.player.x, self.player.y,
                self.dungeon.width, self.dungeon.height,
                layout.MAP_W, layout.GAME_H, tile_size=TILE_SIZE)
        else:
            self.renderer.set_view_origin(layout.MAP_X, 0)
            self.renderer.set_dungeon(
                self.dungeon.width, self.dungeon.height,
                layout.MAP_W, layout.GAME_H)

        game_clip = pygame.Rect(layout.MAP_X, 0, layout.MAP_W, layout.GAME_H)
        self.screen.set_clip(game_clip)
        self.renderer.draw_dungeon(self.dungeon, self.visible, cam_x, cam_y)
        for item in self.ground_items:
            self.renderer.draw_item(item, cam_x, cam_y, self.visible)
        _raving = quiz_sight.sight_for(self.player)['phantom']     # wrong faces on the map
        # Treasure the Fern-Flower showed (game_wards._treasure_sight): a dim
        # picture of it where it lies, out of sight, until it is taken.
        _ts = self.dungeon.__dict__.get('treasure_seen')
        if _ts:
            for item in self.ground_items:
                if (item.x, item.y) in _ts and (item.x, item.y) not in self.visible:
                    self.renderer.draw_item_remembered(item, cam_x, cam_y)
        for m in self.monsters:
            if m.alive:
                # What the hero cannot see is not drawn (src/unseen.py): an
                # ambusher waits unseen until aware, a mimic is drawn as the
                # chest or hoard it poses as, and an invisible creature shows
                # at most a faint shimmer where the hero has felt it.
                # (A family technique that senses the hidden shows it:
                # unseen.senses, given the hero.)
                if unseen.lurking(m, self.player):
                    _disg = unseen.disguise(m)
                    if _disg:
                        self.renderer.draw_disguise(m.x, m.y, _disg.get('item'), self.visible,
                                                    tile=_disg.get('tile'),
                                                    explored=self.dungeon.explored)
                    continue
                if unseen.unseen(m, self.player):
                    if getattr(m, '_felt_at', None) == (m.x, m.y):
                        self.renderer.draw_shimmer(m.x, m.y, unseen.FELT_SHIMMER,
                                                   self.turn_count, self.visible)
                    continue
                _face = quiz_sight.false_face(m, self.turn_count) if _raving else None
                self.renderer.draw_entity(
                    m.x, m.y, m.color, cam_x, cam_y, self.visible,
                    # a creature whose picture follows its state (the Black
                    # Knight's limb stages) names it in sprite_id
                    mid=_face[0] if _face else (getattr(m, 'sprite_id', None) or m.kind),
                    footprint=getattr(m, 'footprint', (1, 1)),
                    symbol=getattr(m, 'symbol', ''),
                    # seen through see invisible: its art, cold and see-through
                    tint=unseen.SEE_INVISIBLE_TINT if unseen.is_invisible(m, self.player) else None)
                # A sleeper shows its "z" (src/senses.py): sneak past, or
                # strike first.
                if m.has_effect('sleeping') and any_tile_in_set(m, self.visible):
                    self.renderer.draw_state_mark(m.x, m.y, 'z', cam_x, cam_y)
        # Pet companions: draw with species sprite or color fallback
        for pet in self.pets:
            if getattr(pet, 'ridden', False):
                continue          # under her rider: drawn with him (game_bococho_render._draw_rider)
            if pet.alive and (pet.x, pet.y) in self.visible:
                if getattr(pet, 'is_sketch', False):
                    # Sketched pets use the monster's sprite with a lavender tint
                    self.renderer.draw_entity(
                        pet.x, pet.y, pet.color, cam_x, cam_y, self.visible,
                        mid=pet.monster_kind, tint=(160, 140, 230, 160))
                else:
                    # Sprite lookup must use the species-stage name alone
                    # ("Seedling", "Voltpaw"), not pet.name (which prepends
                    # the nickname — "Fluffy the Seedling" → fails lookup
                    # and used to render as a green square). Fixed 2026-10-03.
                    # The cloaked Emberpup has his own pictures, every stage
                    # (Pet.sprite_id: "<stage>_cloaked").
                    stage_name = getattr(pet, 'species_name', None) or pet.name
                    mid = getattr(pet, 'sprite_id', None) or stage_name.lower().replace(' ', '_')
                    self.renderer.draw_entity(
                        pet.x, pet.y, pet.color, cam_x, cam_y, self.visible,
                        mid=mid, symbol=getattr(pet, 'symbol', ''))
        # Escorts (escort_system.py): the person's own NPC picture.
        for esc in self._escorts_here():
            if (esc.x, esc.y) in self.visible:
                self.renderer.draw_entity(
                    esc.x, esc.y, esc.color, cam_x, cam_y, self.visible,
                    mid=esc.sprite_id, symbol='@')
        # Telepathy: render unseen monsters as dim dots
        if self.player.has_effect('telepathy'):
            for m in self.monsters:
                if m.alive and not any_tile_in_set(m, self.visible):
                    self.renderer.draw_entity(
                        m.x, m.y, (70, 70, 120), cam_x, cam_y, None,
                        footprint=getattr(m, 'footprint', (1, 1)))
        # Abyssal Shimmer: pulsing violet glow (brighter when activated)
        for item in self.ground_items:
            if item.id == 'abyssal_shimmer' and (item.x, item.y) in self.visible:
                t = self.turn_count % 16
                pulse = abs(t - 8) / 8.0
                if getattr(item, 'activated', False):
                    r = int(160 + 95 * pulse)
                    g = int(20  + 20 * pulse)
                    b = 255
                else:
                    r = int(60 + 60 * pulse)
                    g = int(0  + 20 * pulse)
                    b = int(180 + 75 * pulse)
                self.renderer.draw_entity(item.x, item.y, (r, g, b), cam_x, cam_y, self.visible,
                                         mid='abyssal_shimmer', tint=(r, g, b, 200))

        # Death: always visible when in FOV; drawn with a pale spectral pulse
        if self.death_pursues and self.death_monster is not None:
            dm = self.death_monster
            if (dm.x, dm.y) in self.visible:
                pulse = abs((self.turn_count % 20) - 10) / 10.0
                r = int(200 + 55 * pulse)
                g = int(200 + 55 * pulse)
                b = 255
                self.renderer.draw_entity(dm.x, dm.y, (r, g, b), cam_x, cam_y, self.visible, mid='death')
        _pspr = (self.secret_build or {}).get('_sprite', 'player')
        if not (hasattr(self, '_draw_rider') and self._draw_rider(_pspr)):   # in her saddle, or on foot
            self.renderer.draw_player(self.player, cam_x, cam_y, sprite_name=_pspr)
        self._draw_black_knight_speech()
        self.screen.set_clip(None)

        # Death-chase atmosphere — soft red vignette + pulsing edge glow
        # whenever Death is on the player's tail (audit: beauty-death-chase-
        # invisible). Subtle by design — should feel like dread, not like
        # the screen is broken.
        if self.death_pursues and self.death_monster is not None:
            self._draw_death_chase_atmosphere()

        self.msg_log.draw(self.screen, layout.MAP_X, layout.GAME_H, layout.MAP_W, layout.MSG_H)
        # The In Sight panel lists only what the hero can see (src/unseen.py).
        hud_monsters = [m for m in self.monsters if not unseen.concealed(m, self.player)]
        if quiz_sight.sight_for(self.player)['phantom']:
            # Hallucinating: named as they seem (quiz_sight.py).
            _seem = []
            for m in hud_monsters:
                _face = quiz_sight.false_face(m, self.turn_count)
                _seem.append(quiz_sight.Seeming(m, *_face) if _face else m)
            hud_monsters = _seem
        self.sidebar.draw(
            self.player, self.dungeon_level, self.turn_count, self.player_gold,
            player_name=getattr(self, 'player_name', 'Adventurer'),
            visible_monsters=hud_monsters,
            visible_items=self.ground_items,
            visible_tiles=self.visible,
            secret_build=getattr(self, 'secret_build', None),
            heavenly_host_active=getattr(self, 'heavenly_host_active', False),
        )

        if self.state not in (STATE_PLAYER, STATE_TARGET) and kit_on():
            self._hush_hud()

        if self.state == STATE_TARGET:
            self._draw_targeting(cam_x, cam_y)
        elif self.state == STATE_QUIZ:
            self._draw_quiz()
        elif self.state == STATE_QUIZ_CONTEXT:
            # The context reads on its own over the dimmed play view: drawn
            # over the quiz, the quiz's frame peeked out around it (a double
            # border at 1280x720, VISUAL_REVIEW must-fix 7).
            self._draw_quiz_context_modal()
        elif self.state == STATE_EQUIP_MENU:
            self._draw_equip_menu()
        elif self.state == STATE_KIT:
            self._draw_kit_panel()
        elif self.state == STATE_DISCOVERIES:
            self._draw_discoveries_panel()
        elif self.state == STATE_WAND_MENU:
            self._draw_wand_menu()
        elif self.state == STATE_SCROLL_MENU:
            self._draw_scroll_menu()
        elif self.state == STATE_SPELL_MENU:
            self._draw_spell_menu()
        elif self.state == STATE_INTERCESSION_PROMPT:
            self._draw_intercession_prompt()
        elif self.state == STATE_ASK:
            self._draw_ask_prompt()
        elif self.state == STATE_LOADOUTS:
            self._draw_loadouts()
        elif self.state == STATE_BOON_MENU:
            self._draw_boon_menu()
        elif self.state == STATE_PRAYER_MENU:
            self._draw_prayer_menu()
        elif self.state == STATE_IDENTIFY_MENU:
            self._draw_identify_menu()
        elif self.state == STATE_PET_NAME_INPUT:
            self._draw_pet_name_popup()
        elif self.state == STATE_PET_MENU:
            self._draw_pet_menu()
        elif self.state == STATE_PET_FEED:
            # The care pickers stand alone (drawn over the companion menu,
            # their frame sliced its Detail text in half: VISUAL_REVIEW).
            self._draw_pet_feed_submenu()
        elif self.state == STATE_PET_HEAL:
            self._draw_pet_heal_submenu()
        elif self.state == STATE_PET_SPECIALS:
            self._draw_pet_specials_submenu()
        elif self.state == STATE_QA_WARP_INPUT:
            self._draw_qa_warp_popup()
        elif self.state == STATE_MESSAGE_LOG:
            self._draw_message_log()
        elif self.state == STATE_COOK_MENU:
            self._draw_cook_menu()
        elif self.state == STATE_EAT_MENU:
            self._draw_eat_menu()
        elif self.state == STATE_QUAFF_MENU:
            self._draw_quaff_menu()
        elif self.state == STATE_THROW_MENU:
            self._draw_throw_menu()
        elif self.state == STATE_POWER_MENU:
            self._draw_power_menu()
        elif self.state == STATE_MANIFEST_MENU:
            self._draw_manifest_menu()             # game_manifest.ManifestMixin
        elif self.state == STATE_CONFIRM_EXIT:
            self._draw_confirm_exit()
        elif self.state == STATE_EXIT_QUEST:
            self._draw_exit_quest()
        elif self.state == STATE_ABANDON_QUEST:
            self._draw_abandon_quest()
        elif self.state == STATE_CHICKEN:
            self._draw_chicken()
        elif self.state == STATE_VICTORY:
            self._draw_victory_screen()
        elif self.state == STATE_DEAD:
            self._draw_death_screen()
        elif self.state == STATE_REVIEW_MISSED:
            self._draw_review_missed()
        elif self.state == STATE_TOPIC_CARD:
            self._draw_topic_card_modal()
        elif self.state == STATE_STUDY:
            self._draw_study_journal()
        elif self.state == STATE_HELP:
            self._draw_help_screen()
        elif self.state == STATE_LORE:
            self._draw_lore_screen()
        elif self.state == STATE_HINT:
            self._draw_hint_screen()
        elif self.state == STATE_HACK_REALITY:
            self._draw_hack_reality_screen()
        elif self.state == STATE_XYZZY_INPUT:
            self._draw_xyzzy_input()
        elif self.state == STATE_XYZZY_CONFIRM:
            self._draw_xyzzy_confirm()
        elif self.state == STATE_QUIRKS:
            self._draw_quirks_screen()
        elif self.state == STATE_CHARACTER_SHEET:
            self._draw_character_sheet()
        elif self.state == STATE_EXAMINE:
            self._draw_examine_menu()
        elif self.state == STATE_ENCYCLOPEDIA:
            self._draw_encyclopedia()
        elif self.state == STATE_DROP_MENU:
            self._draw_drop_menu()
        elif self.state == STATE_DROP_GOLD_INPUT:
            self._draw_drop_gold_input()
        elif self.state == STATE_DROP_QTY_INPUT:
            self._draw_drop_qty_input()
        elif self.state == STATE_STORY_POPUP:
            self._draw_story_popup()
        elif self.state == STATE_MYSTERY_APPROACH:
            self._draw_mystery_approach()
        elif self.state == STATE_SHOP:
            self._draw_shop()
        elif self.state == STATE_NPC_ENCOUNTER:
            self._draw_npc_encounter()
        elif self.state == STATE_COW_ENCOUNTER:
            self._draw_cow_encounter()
        elif self.state == STATE_EMBERPUP:
            self._draw_emberpup_encounter()
        elif self.state == STATE_MOOBLE:
            self._draw_mooble_encounter()          # mooble_encounter.MoobleMixin
        elif self.state == STATE_MOOBLE_DANCE:
            self._draw_mooble_dance()              # game_mooble_dance.MoobleDanceMixin
        elif self.state == STATE_BOCOCHO:
            self._draw_bococho_screen()
        elif self.state == STATE_RACE:
            self._draw_race_screen()
        elif self.state == STATE_JUDGMENT:
            self._draw_judgment()

        if self._debug_overlay:
            self._draw_debug_overlay()

        # Effects top-overlay pass: full-screen takeovers (Divine
        # Intercession, Unicorn bond) paint OVER everything else so
        # they can keep running after the quiz state has already
        # transitioned back to STATE_PLAYER. Phase 1 of CHAIN_EFFECTS.
        rt = getattr(self, 'effects_runtime', None)
        if rt is not None:
            rt.draw_top_overlay(self.screen)

        pygame.display.flip()

    # How much of the rails and the log stays under a modal (a multiply,
    # on top of the modal's own dimming overlay).
    _HUSH = (60, 60, 64)

    def _hush_hud(self):
        """Under a modal, darken the side rails and the message log well past
        the modal's own wash: a modal wider than the play area lies over them,
        and its frame edge used to slice rail words in half in readable,
        dimmed text ("Phoenix Rising" at 1920x1080, VISUAL_REVIEW minor 1).
        Now what peeks out beside a frame is a quiet dark field (about 1.1:1),
        never half a word. A multiply on three rects: no allocation."""
        H = self.screen.get_height()
        for r in ((0, 0, layout.MAP_X, H),
                  (layout.MAP_X + layout.MAP_W, 0, self.screen.get_width() - layout.MAP_X - layout.MAP_W, H),
                  (layout.MAP_X, layout.GAME_H, layout.MAP_W, H - layout.GAME_H)):
            if r[2] > 0 and r[3] > 0:
                self.screen.fill(self._HUSH, r, special_flags=pygame.BLEND_RGB_MULT)

    def _camera(self) -> tuple[int, int]:
        return 0, 0

    def _draw_targeting(self, cam_x: int, cam_y: int):
        """Draw targeting overlay for ranged, melee, or throw targeting."""
        if self._melee_targeting:
            self._draw_melee_targeting(cam_x, cam_y)
        elif self._throw_targeting:
            self._draw_throw_targeting(cam_x, cam_y)
        else:
            self._draw_ranged_targeting(cam_x, cam_y)

    def _draw_melee_targeting(self, cam_x: int, cam_y: int):
        """Draw reach radius and cursor for melee targeting."""
        T   = self.renderer.map_tile_size
        w2s = self.renderer.world_to_screen
        px, py = self.player.x, self.player.y
        cx, cy = self.target_cursor_x, self.target_cursor_y
        reach = getattr(self, '_melee_reach', 1)

        # Highlight all tiles within reach
        reach_surf = pygame.Surface((T, T), pygame.SRCALPHA)
        reach_surf.fill((100, 180, 255, 35))
        for ry in range(py - reach, py + reach + 1):
            for rx in range(px - reach, px + reach + 1):
                if rx == px and ry == py:
                    continue
                if not self.dungeon.in_bounds(rx, ry):
                    continue
                scr_x, scr_y = w2s(rx, ry)
                if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                    self.screen.blit(reach_surf, (scr_x, scr_y))

        # Highlight monsters in range
        for m in self._target_candidates:
            scr_x, scr_y = w2s(m.x, m.y)
            if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                hl = pygame.Surface((T, T), pygame.SRCALPHA)
                hl.fill((255, 100, 60, 70))
                self.screen.blit(hl, (scr_x, scr_y))
                pygame.draw.rect(self.screen, (255, 100, 60), (scr_x, scr_y, T, T), 1)

        # Check if there's a valid target at cursor
        target_monster = self._seen_monster_at(cx, cy)     # never names the unseen
        has_target = target_monster is not None

        # Cursor highlight
        scr_cx, scr_cy = w2s(cx, cy)
        if layout.MAP_X <= scr_cx < layout.MAP_X + layout.MAP_W and 0 <= scr_cy < layout.GAME_H:
            cur_color = (80, 255, 80) if has_target else (255, 220, 60)
            pygame.draw.rect(self.screen, cur_color, (scr_cx, scr_cy, T, T), 2)
        if has_target:
            self._draw_target_prompt(f"Strike {proper_name(target_monster.name)}",
                                     [("Enter", "Strike"), ("Tab", "Next"), ("Esc", "Cancel")],
                                     KT.TEXT_HEAD)
        else:
            self._draw_target_prompt("Nothing to strike here",
                                     [("Arrows", "Aim"), ("Esc", "Cancel")], KT.TEXT_BODY)

    def _draw_throw_targeting(self, cam_x: int, cam_y: int):
        """Draw trajectory arc and cursor for throw targeting."""
        from combat import _line_of_sight
        T   = self.renderer.map_tile_size
        w2s = self.renderer.world_to_screen
        px, py = self.player.x, self.player.y
        cx, cy = self.target_cursor_x, self.target_cursor_y

        reach = self._throw_reach
        has_los = _line_of_sight(px, py, cx, cy, self.dungeon)
        in_range = max(abs(cx - px), abs(cy - py)) <= reach
        target_monster = self._seen_monster_at(cx, cy)     # never names the unseen
        # Check if a monster blocks the path before the cursor
        blocker = self._find_first_monster_in_path(px, py, cx, cy)
        will_hit_blocker = blocker is not None and (blocker.x != cx or blocker.y != cy)
        valid = has_los and in_range

        # Draw trajectory dots
        traj_surf = pygame.Surface((T, T), pygame.SRCALPHA)
        dot_color = (180, 80, 255, 180) if valid else (200, 80, 80, 160)
        pygame.draw.circle(traj_surf, dot_color, (T // 2, T // 2), max(2, T // 8))

        x0, y0, x1, y1 = px, py, cx, cy
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x1 > x0 else -1
        sy = 1 if y1 > y0 else -1
        err = dx - dy
        tx, ty = x0, y0
        while True:
            if (tx, ty) != (x0, y0) and (tx, ty) != (x1, y1):
                scr_x, scr_y = w2s(tx, ty)
                if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                    self.screen.blit(traj_surf, (scr_x, scr_y))
            if tx == x1 and ty == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                tx += sx
            if e2 < dx:
                err += dx
                ty += sy

        # Highlight candidates
        for m in self._target_candidates:
            scr_x, scr_y = w2s(m.x, m.y)
            if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                hl = pygame.Surface((T, T), pygame.SRCALPHA)
                hl.fill((180, 80, 255, 60))
                self.screen.blit(hl, (scr_x, scr_y))
                pygame.draw.rect(self.screen, (180, 80, 255), (scr_x, scr_y, T, T), 1)

        # Cursor
        scr_cx, scr_cy = w2s(cx, cy)
        if layout.MAP_X <= scr_cx < layout.MAP_X + layout.MAP_W and 0 <= scr_cy < layout.GAME_H:
            cur_color = (180, 80, 255) if valid and target_monster else (255, 80, 80)
            pygame.draw.rect(self.screen, cur_color, (scr_cx, scr_cy, T, T), 2)

        # HUD prompt (the kit's plaque, key badges)
        # As the hero knows it: an unknown potion is not named by its true name.
        item_name = self._bare_name(self._throw_potion) if self._throw_potion else "Item"
        tname = proper_name(target_monster.name) if target_monster else ''
        if will_hit_blocker:
            status = f"{proper_name(blocker.name)} blocks the path: the {item_name} will hit it"
            keys = [("Arrows", "Aim"), ("Esc", "Cancel")]
            color = FP.WARNING_TEXT
        elif valid and target_monster:
            status = f"Throw the {item_name} at {tname}"
            keys = [("Enter", "Throw"), ("Tab", "Next"), ("Esc", "Cancel")]
            color = KT.TEXT_HEAD
        elif valid and not target_monster:
            status = f"Throw the {item_name} at an empty tile"
            keys = [("Enter", "Throw"), ("Esc", "Cancel")]
            color = KT.TEXT_BODY
        elif not in_range:
            status = f"Out of throwing range ({reach} tiles)"
            keys = [("Arrows", "Aim"), ("Esc", "Cancel")]
            color = FP.WARNING_TEXT
        else:
            status = "No line of sight"
            keys = [("Arrows", "Aim"), ("Esc", "Cancel")]
            color = FP.DANGER_TEXT_LIGHT
        self._draw_target_prompt(status, keys, color)

    def _draw_ranged_targeting(self, cam_x: int, cam_y: int):
        """Draw trajectory line and cursor highlight for ranged targeting."""
        from combat import _line_of_sight
        T   = self.renderer.map_tile_size
        w2s = self.renderer.world_to_screen
        px, py = self.player.x, self.player.y
        cx, cy = self.target_cursor_x, self.target_cursor_y

        # Check LoS and whether there's a target at cursor
        has_los = _line_of_sight(px, py, cx, cy, self.dungeon)
        target_monster = self._seen_monster_at(cx, cy)     # never names the unseen
        _spell_aim = (getattr(self, '_power_targeting', False)
                      and str(getattr(self, '_pending_power', '') or '').startswith('spell_'))
        if _spell_aim:
            # A spell is judged by its own reach (a touch, a sign, or as far
            # as the hero sees), not by the bow on his back: the aim showed
            # red for every spell when no bow was carried.
            _aim_reach = getattr(self, '_aimed_spell_reach', lambda: None)()
            in_reach = (_aim_reach is None
                        or max(abs(cx - px), abs(cy - py)) <= _aim_reach)
        else:
            weapon = self.player.ranged_weapon
            in_reach = weapon and (max(abs(cx - px), abs(cy - py)) <= weapon.reach)
        valid_shot = has_los and in_reach and target_monster is not None
        if _spell_aim and (getattr(self, '_pending_spell', None) or {}).get('needs_tile'):
            # A spell aimed at a tile (Shrink the Earth): good where it may
            # land (in reach, in a clear line, over walkable ground).
            valid_shot = has_los and in_reach and not self._aimed_step_refused(cx, cy)

        # Draw trajectory dots from player to cursor (skip player tile)
        traj_surf = pygame.Surface((T, T), pygame.SRCALPHA)
        dot_color = (255, 220, 60, 180) if valid_shot else (200, 80, 80, 160)
        pygame.draw.circle(traj_surf, dot_color, (T // 2, T // 2), max(2, T // 8))

        # Bresenham walk to draw trajectory
        x0, y0, x1, y1 = px, py, cx, cy
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x1 > x0 else -1
        sy = 1 if y1 > y0 else -1
        err = dx - dy
        tx, ty = x0, y0
        while True:
            if (tx, ty) != (x0, y0) and (tx, ty) != (x1, y1):
                scr_x, scr_y = w2s(tx, ty)
                if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                    self.screen.blit(traj_surf, (scr_x, scr_y))
            if tx == x1 and ty == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                tx += sx
            if e2 < dx:
                err += dx
                ty += sy

        # Highlight all valid target monsters in range
        for m in self._target_candidates:
            scr_x, scr_y = w2s(m.x, m.y)
            if layout.MAP_X <= scr_x < layout.MAP_X + layout.MAP_W and 0 <= scr_y < layout.GAME_H:
                hl = pygame.Surface((T, T), pygame.SRCALPHA)
                hl.fill((255, 200, 0, 60))
                self.screen.blit(hl, (scr_x, scr_y))
                pygame.draw.rect(self.screen, (255, 200, 0), (scr_x, scr_y, T, T), 1)

        # Cursor highlight on target tile
        scr_cx, scr_cy = w2s(cx, cy)
        if layout.MAP_X <= scr_cx < layout.MAP_X + layout.MAP_W and 0 <= scr_cy < layout.GAME_H:
            cur_color = (80, 255, 80) if valid_shot else (255, 80, 80)
            pygame.draw.rect(self.screen, cur_color, (scr_cx, scr_cy, T, T), 2)

        # The prompt at the bottom of the map, in the kit's plaque with key
        # badges (VISUAL_REVIEW minor 8: raw orange text on the map, and
        # "Out of range" in Observe mode, where nothing is fired).
        tname = proper_name(target_monster.name) if target_monster else ''
        if getattr(self, '_observe_targeting', False):
            status = f"Observe: {tname}" if target_monster else "Observe: nothing here"
            keys = [("Arrows", "Look"), ("Tab", "Next"), ("Enter", "Examine"), ("Esc", "Cancel")]
            color = KT.TEXT_HEAD
        elif getattr(self, '_wand_targeting', False):
            status = f"Zap at {tname}" if target_monster else "Aim the wand"
            keys = [("Arrows", "Aim"), ("Tab", "Next"), ("Enter", "Zap"), ("Esc", "Cancel")]
            color = KT.TEXT_HEAD
        elif valid_shot:
            status = f"Fire at {tname}"
            keys = [("Enter", "Shoot"), ("Tab", "Next"), ("Esc", "Cancel")]
            color = FP.SUCCESS_TEXT
        elif target_monster and not has_los:
            status = f"No line of sight to {tname}"
            keys = [("Arrows", "Move"), ("Esc", "Cancel")]
            color = FP.DANGER_TEXT_LIGHT
        elif not in_reach:
            status = "Out of range"
            keys = [("Arrows", "Move"), ("Esc", "Cancel")]
            color = FP.WARNING_TEXT
        else:
            status = "No target"
            keys = [("Arrows", "Move"), ("Tab", "Next"), ("Esc", "Cancel")]
            color = KT.TEXT_BODY
        self._draw_target_prompt(status, keys, color)

    def _draw_target_prompt(self, status: str, keys, color):
        """A targeting prompt at the foot of the map: a flat plaque with a
        gold hairline, the status in words, the keys as badges."""
        f = get_font('body', 18, bold=True)
        kh = key_hints_height()
        pad = S(10)
        ss = f.render(status, True, readable(color, KT.PLAQUE))
        from fantasy_ui import key_hint_fonts, _hints_width
        kf, lf = key_hint_fonts(16)
        keys_w = _hints_width(keys, kf, lf, S(20), S(7), S(8))
        room = layout.MAP_W - 2 * S(8)
        if ss.get_width() + S(24) + keys_w + 2 * pad > room:
            # A narrow map (compact window, portrait monitor): the keys go on
            # a second line under the status instead of shrinking or being cut.
            w = min(room, max(ss.get_width(), keys_w) + 2 * pad)
            h = ss.get_height() + S(6) + kh + 2 * pad
            rect = pygame.Rect(layout.MAP_X + (layout.MAP_W - w) // 2,
                               layout.GAME_H - h - S(10), w, h)
            self.screen.fill(KT.PLAQUE, rect)
            pygame.draw.rect(self.screen, KT.GOLD_DARK, rect, 1)
            self.screen.blit(ss, (rect.centerx - ss.get_width() // 2, rect.y + pad))
            draw_key_hints(self.screen, pygame.Rect(rect.x + pad, rect.bottom - pad - kh,
                                                    rect.w - 2 * pad, kh), keys)
            return
        w = min(room, ss.get_width() + S(24) + keys_w + 2 * pad)
        h = max(ss.get_height(), kh) + 2 * pad
        rect = pygame.Rect(layout.MAP_X + (layout.MAP_W - w) // 2,
                           layout.GAME_H - h - S(10), w, h)
        self.screen.fill(KT.PLAQUE, rect)
        pygame.draw.rect(self.screen, KT.GOLD_DARK, rect, 1)
        self.screen.blit(ss, (rect.x + pad, rect.centery - ss.get_height() // 2))
        kx = rect.x + pad + ss.get_width() + S(24)
        draw_key_hints(self.screen, pygame.Rect(kx, rect.centery - kh // 2,
                                                rect.right - pad - kx, kh),
                       keys, align='left')

    # Subject palette is sourced from FP.SUBJECT so the welcome screen,
    # quiz panel border, and standalone study mode all show the same color
    # for a given subject. Don't redefine this dict — edit fantasy_ui.py.
    _SUBJECT_COLOR = FP.SUBJECT


    _wrap_text = staticmethod(_gh_wrap_text)

    # Chain combat v2: universal chain-milestone ranks. Kept next to the quiz
    # drawer so any other UI (log messages, sidebar) can share the mapping.
    _CHAIN_RANKS = (
        (20, 'Mythic',    (240, 200, 255)),   # rare/legendary; kept white-pink
        (15, 'Prodigy',   (255, 210,  60)),   # gold
        (10, 'Genius',    (240,  80,  60)),   # red
        ( 8, 'Brilliant', (255, 150,  40)),   # orange
        ( 5, 'Sharp',     (240, 220,  80)),   # yellow
        ( 3, 'Solid',     (110, 220, 110)),   # green
    )

    @classmethod
    def _chain_rank(cls, chain: int):
        """Return (rank_name, color) for a chain count. Below 3, returns
        ('', white). Higher milestones win when several apply."""
        for threshold, name, color in cls._CHAIN_RANKS:
            if chain >= threshold:
                return name, color
        return '', (230, 230, 230)

    # ------------------------------------------------------------------
    # Quiz modal layout (Phase 2 beautification, 2026-10-04)
    # ------------------------------------------------------------------

    def _quiz_layout(self, qe, viewport_w: int | None = None,
                     viewport_h: int | None = None) -> dict:
        """Pre-compute the quiz modal layout — shrink-then-scroll.

        Measures the full content block (header + timer + question + the
        choice cards, four or more + status + optional combat HUD) and picks the first
        strategy that fits:
          (1) **base fonts** (``self.font_md`` / ``self.font_sm``) if the
              content already fits inside the viewport,
          (2) **shrunk fonts** (one step down for question + choices)
              if slightly over-tall,
          (3) **smallest fonts + scrolling** if the content is still too
              tall. Only the question + choices block scrolls; header,
              counter, timer, status and combat HUD stay pinned.

        Returns a dict carrying the pre-measured rects, chosen fonts, wrapped
        text, and scroll flags. ``_draw_quiz`` is the sole caller; the shape
        of this dict is a private contract between the two.
        """
        is_combat = (self.combat_target is not None and qe.mode == QuizMode.CHAIN)
        # Width budget: the window (DESIGN_RULES 7: min(1060 s, W - 80)); the
        # panel is centred on it and the rails under it are hushed. Budgeted
        # on the play area left of the right rail, the quiz was 910 px wide at
        # 1280x720 and its answer cards wrapped early (VISUAL_REVIEW minor 11).
        vw = viewport_w if viewport_w is not None else layout.WINDOW_W - S(40)
        vh = viewport_h if viewport_h is not None else layout.WINDOW_H
        win_w = layout.WINDOW_W if viewport_w is None else vw

        # -- Horizontal geometry (font-independent) --------------------
        # Every length is at UI scale 1 and grows with the scale. With the
        # art kit, everything sits inside the painted frame band
        # (``band``; 0 without art, i.e. exactly the old geometry).
        from fantasy_ui import choice_text_insets
        kit = kit_on('quiz')
        band = ui_theme.band('quiz') if kit else 0
        bw = min(S(1060), vw - S(40))
        # Body padding inside the frame band: the ``lg`` step (16). It was
        # the ``xl`` 24, which left each answer card 8 px narrower than it
        # could be and wrapped "...forged into the steel / itself." with the
        # card's last stretch empty (VISUAL_REVIEW_2 minor 2).
        PAD = S(16)
        GAP = S(14)
        # Between the cards of a column: a tighter step, so four rows cost
        # little more height than the old two did.
        ROW_GAP = S(8)
        inset = band + PAD

        # Fixed chrome heights (header + timer + status + combat HUD are
        # measured off ``get_height`` of the fonts they actually use, so
        # font-size changes elsewhere don't push them out of their rows).
        header_h = max(S(42), self.font_md.get_height() + S(14))
        if qe.mode in (QuizMode.CHAIN, QuizMode.ESCALATOR_CHAIN):
            # The chain counter always renders in font_lg (fixed slot), so
            # the header must be tall enough for it at every chain length.
            header_h = max(header_h, self.font_lg.get_height() + S(6))
        timer_h  = max(S(28), self.font_sm.get_height() + S(8))
        status_h = max(S(36), self.font_sm.get_height() + S(14))
        if kit:
            # The plaque (its rim below the title), a roomier timer row,
            # and a footer of divider + key badges (key_hints_height).
            header_h = max(S(52), self.font_lg.get_height() + S(8))
            timer_h = max(S(32), self.font_sm.get_height() + S(12))
            status_h = S(32) + key_hints_height()
        combat_h = self._combat_hud_height() if is_combat else 0
        section_gap = S(10)
        # Pinned tail under the question/choices block: optional combat
        # strip, then the key-hint row, each preceded by one section gap.
        tail_h = ((section_gap + combat_h) if is_combat else 0) \
            + section_gap + status_h + (band + S(8) if kit else PAD)

        q_text = display_text(qe.current_question.get('question', ''))
        # ``choice_answers`` are the bank's own strings in the same display
        # order: the right / wrong marking compares THOSE with the answer.
        # Compared on the screen form, a "--" in an answer (an em dash on
        # screen) matched nothing and no card ever went green: 238 grammar
        # questions in 1,029 (bug bash 3.3.2). Study Mode always did this.
        raw_choices = [str(c) for c in qe.current_question.get('choices', [])]
        choices = [display_text(c) for c in raw_choices]
        if qe.confused_order and len(qe.confused_order) == len(choices):
            display_choices = [choices[i] for i in qe.confused_order]
            choice_answers = [raw_choices[i] for i in qe.confused_order]
        else:
            display_choices = choices
            choice_answers = raw_choices
        # A hallucinating hero's false answer keeps a slot of its own, faded
        # or not, so no real answer moves (quiz_sight.py).
        _ph = getattr(qe, 'phantom_slot', None)
        _ph = _ph() if callable(_ph) else None
        if _ph:
            display_choices = quiz_sight.with_phantom(display_choices, _ph, display_text(_ph['text']))
            choice_answers = quiz_sight.with_phantom(choice_answers, _ph, quiz_sight.NOT_AN_ANSWER)
        # The answers stand in ONE line, in the order of the number keys
        # (2026-11-27 play-test: the old 2 x 2 grid folded the key row 1-4
        # into a square and players lost the order). Maths stands in one
        # row, left to right like the keys themselves: its answers are a few
        # digits. Every other subject stands in one column, 1 to 4 from the
        # top, so each answer has the panel's whole width (about 75
        # characters a line, where a quarter card holds about 12). The rule
        # goes by subject, so a subject never changes layout mid-run; a maths
        # answer too wide for its quarter (none in the bank) falls back to the
        # column. A malformed question with more than four choices extends the
        # line (the shrink-then-scroll ladder copes with the extra height)
        # instead of raising (GROUNDWORK_REVIEW 6); the cards are always laid
        # out for at least four.
        n_cards = max(4, len(display_choices))
        full_w = bw - inset * 2
        text_inset = sum(choice_text_insets())
        row_cw = (full_w - GAP * (n_cards - 1)) // n_cards
        as_row = False
        if getattr(qe, 'subject', '') == 'math':
            _row_font = self.font_md if is_combat else self.font_sm
            as_row = all(_row_font.size(str(ch))[0] <= row_cw - text_inset
                         for ch in display_choices)
        if as_row:
            cw, n_rows, card_gap = row_cw, 1, GAP
        else:
            cw, n_rows, card_gap = full_w, n_cards, ROW_GAP
        c_text_w = cw - text_inset

        # -- Candidate font tiers (base, mid, small) -------------------
        # ``self.font_md`` is get_font('body', 26); ``self.font_sm`` is
        # get_font('body', 20). The shrink tiers step down by ~4 px each.
        from fantasy_ui import get_font as _gf
        base_q = self.font_md
        base_c = self.font_sm
        tiers = [
            (base_q,            base_c),
            (_gf('body', 22),   _gf('body', 17)),
            (_gf('body', 18),   _gf('body', 14)),
        ]
        if is_combat:
            # Math combat: the sum and its answers are a handful of
            # characters, so lead with a larger tier. The normal ladder
            # still follows if a long word problem needs it.
            # The sum uses the plain body face (same family as the answer
            # cards): its lining numerals read far faster than the Cinzel
            # heading face does for arithmetic.
            tiers.insert(0, (_gf('body', 34, bold=True), self.font_md))

        # -- Measure a candidate tier ----------------------------------
        def _measure(q_font, c_font):
            q_lines = self._wrap_text(q_text, q_font, bw - inset * 2)
            q_line_h = q_font.get_height() + S(4)
            q_height = len(q_lines) * q_line_h
            if is_combat:
                # Fixed-height question band so the answer cards sit at the
                # same y for one-line and two-line sums alike.
                q_height = max(q_height, 2 * q_line_h)
            c_line_h = c_font.get_height() + S(3)
            c_wrapped = [self._wrap_text(str(ch), c_font, c_text_w)
                         for ch in display_choices]
            max_c_lines = max((len(w) for w in c_wrapped), default=1)
            ch_height = max(S(52), max_c_lines * c_line_h + S(20))
            scrollable_h = (q_height + section_gap * 2
                            + ch_height * n_rows + card_gap * (n_rows - 1))
            total_h = band + header_h + timer_h + section_gap + scrollable_h + tail_h
            return {
                'q_lines': q_lines, 'q_line_h': q_line_h, 'q_height': q_height,
                'c_wrapped': c_wrapped, 'c_line_h': c_line_h,
                'ch_height': ch_height, 'scrollable_h': scrollable_h,
                'total_h': total_h,
                'q_font': q_font, 'c_font': c_font,
            }

        # Viewport cap. Panel is centered with a 20 px margin top/bottom.
        max_panel_h = vh - 2 * S(20)

        measurement = None
        used_tier = 0
        for i, (qf, cf) in enumerate(tiers):
            measurement = _measure(qf, cf)
            used_tier = i
            if measurement['total_h'] <= max_panel_h:
                break

        scrollable = measurement['total_h'] > max_panel_h
        # When scrolling, cap the scrollable_h so the panel exactly fills
        # the viewport minus margins; everything else is pinned.
        if scrollable:
            # Panel height becomes viewport cap; derive the visible slice
            # the scrollable region gets.
            bh = max_panel_h
            fixed_h = band + header_h + timer_h + section_gap + tail_h
            visible_scroll_h = max(S(60), bh - fixed_h)
        else:
            bh = measurement['total_h']
            visible_scroll_h = measurement['scrollable_h']

        bx = (win_w - bw) // 2
        by = max(S(20), (vh - bh) // 2)
        panel_rect = pygame.Rect(bx, by, bw, bh)

        header_rect = pygame.Rect(bx + band, by + band, bw - 2 * band, header_h)
        timer_rect  = pygame.Rect(bx + inset, header_rect.bottom + (S(9) if kit else S(6)),
                                  bw - inset * 2, S(14))

        q_y = header_rect.bottom + timer_h + section_gap
        question_rect = pygame.Rect(bx + inset, q_y, bw - inset * 2,
                                    measurement['q_height'])
        choices_top = q_y + measurement['q_height'] + section_gap * 2
        choice_rects = []
        for i in range(n_cards):
            if as_row:
                cx_ = bx + inset + i * (cw + card_gap)
                cy_ = choices_top
            else:
                cx_ = bx + inset
                cy_ = choices_top + i * (measurement['ch_height'] + card_gap)
            choice_rects.append(pygame.Rect(cx_, cy_, cw, measurement['ch_height']))

        # The scroll region bounds the question + the rows of choices.
        scroll_rect = pygame.Rect(bx + inset,
                                  header_rect.bottom + timer_h + section_gap,
                                  bw - inset * 2,
                                  visible_scroll_h)

        # Pinned tail, stacked under the scroll area: combat strip (combat
        # only), then the key-hint row at the very bottom of the panel.
        tail_y = scroll_rect.bottom + section_gap
        combat_rect = None
        if is_combat:
            # (the strip's cells sit PAD inside this rect: _combat_hud_slots)
            combat_rect = pygame.Rect(bx + band, tail_y, bw - 2 * band, combat_h)
            tail_y = combat_rect.bottom + section_gap
        status_rect = pygame.Rect(bx + inset, tail_y, bw - inset * 2, status_h)

        # Clamp scroll offset to what the content actually allows.
        content_h = measurement['scrollable_h']
        scroll_max = max(0, content_h - visible_scroll_h)
        scroll_offset = max(0, min(getattr(qe, '_quiz_scroll_offset', 0),
                                   scroll_max))
        qe._quiz_scroll_offset = scroll_offset

        return {
            'panel_rect': panel_rect,
            'header_rect': header_rect,
            'timer_rect': timer_rect,
            'question_rect': question_rect,
            'choice_rects': choice_rects,
            'status_rect': status_rect,
            'combat_rect': combat_rect,
            'scroll_rect': scroll_rect,
            'q_lines': measurement['q_lines'],
            'q_line_h': measurement['q_line_h'],
            'c_wrapped': measurement['c_wrapped'],
            'c_line_h': measurement['c_line_h'],
            'ch_height': measurement['ch_height'],
            'question_font': measurement['q_font'],
            'choice_font': measurement['c_font'],
            'scrollable': scrollable,
            'scroll_offset': scroll_offset,
            'scroll_max': scroll_max,
            'content_h': content_h,
            'visible_scroll_h': visible_scroll_h,
            'display_choices': display_choices,
            'choice_answers': choice_answers,
            'bw': bw, 'bx': bx, 'by': by, 'bh': bh,
            'cw': cw, 'PAD': PAD, 'GAP': card_gap, 'band': band, 'inset': inset,
            'as_row': as_row,
            'header_h': header_h, 'timer_h': timer_h,
            'status_h': status_h, 'combat_h': combat_h,
            'section_gap': section_gap,
            'is_combat': is_combat,
            'font_tier': used_tier,
        }

    def _end_treasure_text(self) -> str:
        """'12,400 gold (3 pieces)': the true worth of the treasure carried at
        the end, every kind revealed now the run is over. It is in the score."""
        import treasure
        pieces = sum(max(1, int(getattr(i, 'count', 1) or 1)) for i in treasure.carried(self.player))
        if not pieces:
            return "None"
        return (f"{treasure.carried_value(self.player):,} gold "
                f"({pieces} piece{'s' if pieces != 1 else ''})")

    @staticmethod
    def _end_accuracy_text(correct: int, wrong: int) -> str:
        """"4 of 9 (44%)": the end screen said "Correct / Wrong : 4 / 5
        (44%)", which read as four out of five."""
        total = correct + wrong
        pct = int(100 * correct / total) if total else 0
        return f"{correct:,} of {total:,}   ({pct}%)"

    @staticmethod
    def _quiz_footer_pairs(qe, is_combat: bool, has_blurb: bool, new_reader: bool = False) -> list:
        """The quiz footer's key hints: every key that does something, and
        only those. Combat at chain 0 has no Space hint (it would waste the
        swing exactly like Esc, so it is not a harmless "Cancel"). Other
        quizzes list Esc (gives up: the question counts wrong) and, in a
        chain quiz with a chain built, Space (ends the chain there)."""
        chain_mode = qe.mode in (QuizMode.CHAIN, QuizMode.ESCALATOR_CHAIN)
        chain = int(getattr(qe, 'chain', 0) or 0)
        _ph = getattr(qe, 'phantom_slot', None)
        answer = ("1-5" if callable(_ph) and _ph() else "1-4", "Answer")
        _dark = getattr(qe, 'dark_view', None)
        light = [("Arrows", "Move Your Light")] if callable(_dark) and _dark() is not None else []
        if is_combat:
            pairs = [answer] + light
            if chain >= 1:
                pairs.append(("Space", "Strike Now", FP.GOLD_PALE))
            if has_blurb:
                pairs.append(("C", "Read About This", FP.GOLD) if new_reader else ("C", "Context"))
            pairs.append(("Esc", "Abort"))
            return pairs
        pairs = []
        asking = qe.state == QuizState.ASKING
        if asking:
            pairs.append(answer)
            pairs.extend(light)
            if chain_mode and chain >= 1:
                pairs.append(("Space", "Stop Here"))
        if has_blurb:
            if qe.state == QuizState.RESULT and getattr(qe, '_result_hold', False):
                pairs.append(("C", "Read The Card", FP.GOLD))
            else:
                pairs.append(("C", "Read About This", FP.GOLD) if new_reader else ("C", "Context"))
        if qe.state == QuizState.RESULT and getattr(qe, '_result_hold', False):
            pairs.append(("Any Key", "Continue"))
        if asking:
            pairs.append(("Esc", "Give Up"))
        return pairs

    def _draw_quiz_lesson(self, qe, rect, is_combat: bool) -> None:
        """After a wrong answer, lay the lesson over the question: the one
        card sentence that teaches this fact (or the question's own context).
        Untimed quizzes hold here for a key; the combat flash shows the short
        maths tip. Teaching cards, 2026-10-18."""
        lesson = qe.lesson_for()
        if not lesson or rect is None or rect.w < 40 or rect.h < 30:
            return
        from fantasy_ui import display_text
        pad = S(10)
        box = pygame.Rect(rect.x, rect.y, rect.w, rect.h)
        # Opaque: the question underneath must not show through the lesson.
        pygame.draw.rect(self.screen, (18, 14, 10), box, border_radius=S(6))
        pygame.draw.rect(self.screen, FP.GOLD, box, max(1, S(2)), border_radius=S(6))
        title = self.font_sm.render("Remember", True, FP.GOLD_BRIGHT)
        self.screen.blit(title, (box.x + pad, box.y + pad // 2))
        body_top = box.y + pad // 2 + title.get_height() + S(4)
        avail = pygame.Rect(box.x + pad, body_top, box.w - 2 * pad, box.bottom - body_top - pad // 2)
        text = display_text(lesson)
        for size in (22, 20, 18, 16):     # never below the 16 px text floor
            fnt = get_font('body', size)
            lines = self._ui_text_lines(text, fnt, avail.w)
            if len(lines) * (fnt.get_linesize() + S(2)) <= avail.h:
                break
        y = avail.y
        for line in lines:
            if y + fnt.get_linesize() > avail.bottom:
                break
            surf = fnt.render(line, True, FP.PARCHMENT_LIGHT)
            self.screen.blit(surf, (avail.x, y))
            y += fnt.get_linesize() + S(2)

    def _draw_quiz(self):
        qe = self.quiz_engine
        if not qe.current_question:
            return

        # Legacy ``qe.celebrating`` short-circuit is retired (Phase 1,
        # CHAIN_EFFECTS_PLAN.md, 2026-10-03). The two celebration call
        # sites (Divine Intercession, Unicorn boon) are now driven by
        # ``effects_runtime.fire('..._takeover', {})`` from their
        # on_complete callbacks and painted via
        # ``effects_runtime.draw_top_overlay`` at the end of render().
        # ``_celebrate_on_max`` stays wired in QuizEngine as an escape
        # hatch; no current caller opts in.
        accent     = self._SUBJECT_COLOR.get(qe.subject, (160, 130, 255))
        accent_dim = tuple(max(0, v - 90) for v in accent)

        # -- Overlay ----------------------------------------------------
        draw_overlay(self.screen, 190)

        # -- Pre-computed layout (Phase 2 beautification, 2026-10-04) --
        # ``_quiz_layout`` measures the full content block and either keeps
        # the base font sizes, shrinks the question + choice fonts by one
        # step, or enables scrolling on the question/choices region as a
        # last resort. All rects + fonts come back pre-measured.
        L = self._quiz_layout(qe)
        is_combat   = L['is_combat']
        panel_rect  = L['panel_rect']
        bx, by, bw, bh = L['bx'], L['by'], L['bw'], L['bh']
        PAD = L['PAD']
        HEADER_H    = L['header_h']
        STATUS_H    = L['status_h']
        SECTION_GAP = L['section_gap']
        q_font      = L['question_font']
        c_font      = L['choice_font']
        q_lines     = L['q_lines']
        q_line_h    = L['q_line_h']
        q_height    = L['question_rect'].height
        c_wrapped   = L['c_wrapped']
        display_choices = L['display_choices']
        choice_answers  = L['choice_answers']
        # Confused: the words swim, then settle (quiz_engine.scramble_runs). Drawn
        # only: the layout was measured on the true text (a scrambled word
        # is the same letters moved about, so nothing jumps as it settles),
        # and every card still answers with the bank's own string.
        q_runs = c_runs = None
        _view = getattr(qe, 'scramble_view', None)
        _swim = _view() if callable(_view) else None
        if _swim is not None:
            from quiz_engine import scramble_runs
            _runs = scramble_runs([list(q_lines)] + [list(w) for w in c_wrapped],
                                                *_swim)
            q_runs, c_runs = _runs[0], _runs[1:]
            q_lines = [''.join(t for t, _s in r) for r in q_runs]
            c_wrapped = [[''.join(t for t, _s in r) for r in block] for block in c_runs]

        # Stunned, Blinded, Hallucinating (quiz_sight.py): drawn only. All
        # slide or fade on the question's own seconds; nothing flashes.
        ghost = lit = gone_slot = None
        _dv = getattr(qe, 'double_view', None)
        _share = _dv() if callable(_dv) else None
        if _share is not None:
            _gx, _gy = quiz_sight.double_offset(_share)
            ghost = (S(_gx), S(_gy))
        _kv = getattr(qe, 'dark_view', None)
        if callable(_kv):
            lit = _kv()
        _pv = getattr(qe, 'phantom_slot', None)
        _phantom = _pv() if callable(_pv) else None
        if _phantom is not None and not qe.phantom_shows():
            gone_slot = int(_phantom['slot'])

        # Effects background pass -- the chain aura paints a soft border
        # glow around the panel here. Runs BEFORE the opaque panel so
        # anything the handler paints inside the panel's footprint is
        # cleanly covered. See src/effects_runtime.py + src/effects/.
        rt = getattr(self, 'effects_runtime', None)
        if rt is not None:
            rt.draw_background(self.screen, panel_rect)

        # FANTASY: Arcane grimoire quiz panel
        draw_dark_panel(self.screen, (bx, by, bw, bh), border_color=accent,
                        kind='quiz')

        band = L['band']
        inset = L['inset']
        kit = band > 0
        header_rect = L['header_rect']

        # Mode / progress counter (top-right). Built BEFORE the header so the
        # title can reserve room for it and never overrun it (e.g. a long
        # lockpick/cook title sliding under "Chain xN").
        badge = None          # (rect, rank_name, color) for chain modes
        # Clear of the plaque's scroll-roll end (it nearly touched it at
        # 1280 and 1920: VISUAL_REVIEW minor 9).
        c_right = (header_rect.right - S(54)) if kit else (bx + bw - PAD)
        if qe.mode in (QuizMode.CHAIN, QuizMode.ESCALATOR_CHAIN):
            # Chain combat: "xN" counter in a fixed-width slot at the right
            # edge, rank badge in its own fixed slot just left of it. Both
            # slots are sized for their widest content, so the header never
            # reflows as the chain climbs -- only colour and digits change.
            rank_name, rank_color = self._chain_rank(qe.chain)
            c_color = rank_color if qe.chain >= 3 else FP.SUCCESS_TEXT
            c_surf = self.font_lg.render(f"x{qe.chain}", True, c_color)
            counter_w = self.font_lg.size("x999")[0]
            badge_w = max(self.font_sm.size(n)[0]
                          for _t, n, _c in self._CHAIN_RANKS) + S(20)
            badge_h = self.font_sm.get_height() + S(6)
            badge_rect = pygame.Rect(
                c_right - counter_w - S(10) - badge_w,
                header_rect.y + (header_rect.h - (S(4) if kit else 0) - badge_h) // 2,
                badge_w, badge_h)
            if rank_name:
                badge = (badge_rect, rank_name, rank_color)
            reserve_w = counter_w + S(10) + badge_w + S(54) + S(6)
        elif int(getattr(qe, 'required', 0) or 0) > 1:
            c_text  = f"{qe.correct_count} / {qe.required}"
            c_color = FP.CYAN_ACCENT
            c_surf = self.font_md.render(c_text, True, c_color)
            reserve_w = c_surf.get_width() + S(54) + S(6)
        else:
            # One-question quizzes (identify, harvest, cook, ...) need no
            # progress counter -- "0 / 1" tells the player nothing.
            c_surf = None
            reserve_w = 0

        if kit:
            self._draw_quiz_plaque(qe, panel_rect, header_rect, accent, reserve_w)
        else:
            draw_header_bar(self.screen, (bx, by, bw, HEADER_H),
                            text=self.quiz_title, font=self.font_md,
                            text_color=FP.GOLD_BRIGHT, accent=accent,
                            right_reserve=reserve_w,
                            frame=(panel_rect, accent, 'quiz'))
        if c_surf is not None:
            fh = header_rect.h - (S(4) if kit else 0)
            self.screen.blit(c_surf, (c_right - c_surf.get_width(),
                                       header_rect.y + (fh - c_surf.get_height()) // 2))
        if badge is not None:
            b_rect, b_name, b_color = badge
            if kit and ui_theme.draw_piece(self.screen, 'chip_active', b_rect):
                b_color = readable(b_color, KT.SELECTED)
            else:
                pygame.draw.rect(self.screen, FP.MIDNIGHT, b_rect, border_radius=5)
                pygame.draw.rect(self.screen, b_color, b_rect, 2, border_radius=5)
            b_surf = self.font_sm.render(b_name, True, b_color)
            self.screen.blit(b_surf, (b_rect.centerx - b_surf.get_width() // 2,
                                       b_rect.centery - b_surf.get_height() // 2))

        # -- Timer bar -------------------------------------------------
        ty        = L['timer_rect'].y
        bar_x     = bx + inset
        bar_w     = bw - inset * 2
        bar_h     = S(14)

        # Tier pip indicator -- 5 small circles (filled = earned, hollow = not yet)
        pip_r   = S(5) if not kit else S(6)
        pip_gap = S(13) if not kit else S(17)
        pip_cx0 = bar_x + pip_r
        pip_cy  = ty + bar_h // 2
        for i in range(5):
            px = pip_cx0 + i * pip_gap
            if i < qe.tier:
                pygame.draw.circle(self.screen, accent, (px, pip_cy), pip_r)
            elif kit:
                pygame.draw.circle(self.screen, accent, (px, pip_cy), pip_r, 2)
            else:
                pygame.draw.circle(self.screen, accent_dim, (px, pip_cy), pip_r, 1)
        tier_offset = 5 * pip_gap + (S(8) if not kit else S(16))
        bar_x += tier_offset
        bar_w -= tier_offset

        # Confused (a status that changes the quiz shows ON the quiz): a
        # chip after the tier pips, in the timer row, so nothing below moves;
        # a timed bar starts after it.
        chip_rect = None
        _states = self._quiz_states(qe)
        if _states:
            chip_rect = self._draw_quiz_confused_chip(
                bar_x, pip_cy, bar_w, timed=bool(getattr(qe, 'timed', True)), kit=kit,
                states=_states)
            used = chip_rect.w + S(12)
            bar_x += used
            bar_w -= used

        # Timer bar -- only rendered for timed quizzes (combat math attack).
        # Untimed quizzes (identify / lockpick / equip / prayer / cooking /
        # magic / etc.) drop the bar entirely so the kid feels invited to
        # read the substantive content the banks now carry. Tier pips above
        # still show progress in escalator-chain modes.
        secs_w = 0
        if getattr(qe, 'timed', True):
            # Seconds readout gets its own slot right of the bar (sized for
            # three digits) instead of being painted over the bar's fill.
            secs_w = self.font_sm.size("000s")[0] + S(8)
            bar_w -= secs_w
            ratio = max(0.0, qe.time_remaining / max(1, qe.timer_seconds))
            t_color = (
                FP.SUCCESS_TEXT if ratio > 0.55 else
                FP.WARNING_TEXT if ratio > 0.28 else
                FP.DANGER_TEXT
            )
            track = pygame.Rect(bar_x, ty, bar_w, bar_h)
            if kit and ui_theme.draw_piece(self.screen, 'bar_track', track):
                inner = track.inflate(-S(4), -S(4))
                if ratio > 0:
                    self.screen.fill(t_color, (inner.x, inner.y,
                                               max(S(2), int(inner.w * ratio)), inner.h))
                for tick in range(1, 5):
                    tx = inner.x + int(inner.w * tick / 5)
                    pygame.draw.line(self.screen, KT.VOID, (tx, inner.y),
                                     (tx, inner.bottom - 1), 1)
                ui_theme.draw_piece(self.screen, 'bar_frame', track, body=False)
                t_color = readable(t_color, KT.INTERIOR)
            else:
                pygame.draw.rect(self.screen, FP.BURGUNDY_DARK, (bar_x, ty, bar_w, bar_h), border_radius=4)
                if ratio > 0:
                    pygame.draw.rect(self.screen, t_color,
                                     (bar_x, ty, max(4, int(bar_w * ratio)), bar_h), border_radius=4)
                # Tick marks every 20%
                for tick in range(1, 5):
                    tx = bar_x + int(bar_w * tick / 5)
                    pygame.draw.line(self.screen, FP.SHADOW, (tx, ty), (tx, ty + bar_h), 1)

            # Timer seconds label -- right-aligned in its slot past the bar
            secs = int(qe.time_remaining)
            t_label = self.font_sm.render(f"{secs}s", True, t_color)
            lx = bar_x + bar_w + secs_w - t_label.get_width()
            ly = ty + (bar_h - t_label.get_height()) // 2
            self.screen.blit(t_label, (lx, ly))

        # -- Scrollable region (question + choices) --------------------
        # When ``L['scrollable']`` is True, the question/choices block has
        # been clipped to ``scroll_rect``; everything else (header, timer,
        # status, combat HUD) stays pinned. See ``_quiz_layout`` for the
        # shrink-then-scroll ladder.
        scroll_rect = L['scroll_rect']
        scroll_off  = L['scroll_offset']
        scrollable  = L['scrollable']

        old_clip = self.screen.get_clip()
        if scrollable:
            self.screen.set_clip(scroll_rect)

        # -- Question text (shifted up by scroll_off) ------------------
        q_top = scroll_rect.y - (scroll_off if scrollable else 0)
        # Combat reserves a fixed-height band and centres the sum in it;
        # every other quiz keeps left-aligned text flush to the top.
        qy = q_top + ((q_height - len(q_lines) * q_line_h) // 2 if is_combat else 0)
        q_color = KT.TEXT_QUIZ if kit else FP.VELLUM
        for li, line in enumerate(q_lines):
            # Skip lines entirely above the visible slice.
            if scrollable and qy + q_line_h < scroll_rect.y:
                qy += q_line_h
                continue
            if scrollable and qy > scroll_rect.bottom:
                break
            if ghost is not None:
                # Seen double: two whole lines, sliding together, inside the
                # question's own band (under no chip, over no card).
                line_w = q_font.size(line)[0]
                line_x = (bx + (bw - line_w) // 2) if is_combat else bx + inset
                _spare = (q_height - len(q_lines) * q_line_h) // 2 if is_combat else 0
                _l, _r, _up = bx + S(8), bx + bw - S(8), _spare + S(2)
                if scrollable:
                    # (A long question scrolls inside a clip, which cuts too.)
                    _l, _r = max(_l, scroll_rect.x), min(_r, scroll_rect.right)
                    _up = min(_up, max(0, q_top - scroll_rect.y))
                _room = (line_x - _l, _up, _r - (line_x + line_w), _spare + SECTION_GAP - S(2))
                for _dx, _dy in quiz_sight.ghost_places(ghost, _room):
                    _at = (line_x + _dx, qy + _dy)
                    if q_runs is not None:
                        from fantasy_ui import blit_runs, swim_color
                        blit_runs(self.screen, q_font, q_runs[li], _at, q_color,
                                  swim_color(q_color, KT.INTERIOR if kit else FP.MIDNIGHT))
                    else:
                        self.screen.blit(q_font.render(line, True, q_color), _at)
                qy += q_line_h
                continue
            if q_runs is not None:
                # Still swimming: the scrambled words a touch purple.
                line_w = q_font.size(line)[0]
                line_x = (bx + (bw - line_w) // 2) if is_combat else bx + inset
                from fantasy_ui import blit_runs, swim_color
                blit_runs(self.screen, q_font, q_runs[li], (line_x, qy), q_color,
                          swim_color(q_color, KT.INTERIOR if kit else FP.MIDNIGHT))
                qy += q_line_h
                continue
            surf = q_font.render(line, True, q_color)
            line_x = (bx + (bw - surf.get_width()) // 2) if is_combat else bx + inset
            self.screen.blit(surf, (line_x, qy))
            qy += q_line_h

        # The answer cards are drawn exactly where ``_quiz_layout`` put them
        # (``L['choice_rects']``, in unscrolled coordinates), shifted by the
        # scroll offset. The layout is the one source of truth: until
        # 2026-10-15 the cards were drawn one section gap (10 px) above the
        # layout's rects (FOUNDATION_REVIEW 2.1).
        dy = -(scroll_off if scrollable else 0)
        choice_rects = [r.move(0, dy) for r in L['choice_rects']]

        # Thin separator midway between the question and the cards.
        sep_y = q_top + q_height + SECTION_GAP
        pygame.draw.line(self.screen, KT.LINE if kit else accent_dim,
                         (bx + inset, sep_y), (bx + bw - inset, sep_y))

        # -- Choice cards (one row for maths, one column otherwise; see
        #    _quiz_layout) — grimoire chrome via draw_choice_button --
        from fantasy_ui import draw_choice_button
        # Case-EXACT comparison (bug bash 2026-06-01) — mirrors the engine
        # fix in quiz_engine.answer(). With .lower(), grammar capitalization
        # questions rendered ALL four choices green because the choices
        # collapsed to the same string after case-folding.
        correct_str = str(qe.current_question.get('answer', '')).strip()
        selected    = qe.last_answer.strip()
        in_result   = (qe.state == QuizState.RESULT)
        struck      = set(getattr(qe, 'struck_choices', None) or ())
        if struck and not in_result:
            _vt = self.font_sm.render("A voice stops you: not that one.", True, FP.GOLD_BRIGHT)
            self.screen.blit(_vt, (bx + bw - inset - _vt.get_width(), sep_y - _vt.get_height() - S(2)))

        for i, (raw_choice, wrapped_lines) in enumerate(zip(choice_answers, c_wrapped)):
            if i == gone_slot:
                continue               # the false answer has faded; its slot stays
            card = choice_rects[i]

            # Skip entirely-offscreen cards when scrolling (cheap cull).
            if scrollable and (card.bottom < scroll_rect.y
                               or card.y > scroll_rect.bottom):
                continue

            # The bank's string, not its screen form (see _quiz_layout).
            c_str       = str(raw_choice).strip()
            is_correct  = c_str == correct_str
            is_selected = bool(selected) and c_str == selected

            # In result phase: mark the right answer green, mark the player's
            # wrong pick red. Mid-question: highlight only if pressed (rare —
            # answers are usually atomic key-presses).
            mark_correct   = in_result and is_correct
            mark_incorrect = (in_result and is_selected and not is_correct) or \
                (c_str in struck and not in_result)       # the daimonion struck it out

            draw_choice_button(
                self.screen, tuple(card),
                key_label=str(i + 1),
                text=wrapped_lines,
                key_font=self.font_md,
                text_font=c_font,
                selected=(is_selected or (lit is not None and i == lit)) and not in_result,
                correct=mark_correct or None,
                incorrect=mark_incorrect or None,
                swim=c_runs[i] if c_runs is not None and i < len(c_runs) else None,
                ghost=ghost,
                dark=lit is not None and i != lit,
            )

        if scrollable:
            self.screen.set_clip(old_clip)
            # Scroll affordances: tiny arrow + "more" marker when there is
            # content hidden above or below the visible slice.
            scroll_max = L['scroll_max']
            arrow_font = self.font_sm
            if scroll_off > 0:
                a = arrow_font.render("▲ more above", True, FP.FADED_TEXT)
                self.screen.blit(
                    a,
                    (scroll_rect.right - a.get_width() - S(2), scroll_rect.y - S(2)),
                )
            if scroll_off < scroll_max:
                a = arrow_font.render("▼ more below", True, FP.FADED_TEXT)
                self.screen.blit(
                    a,
                    (scroll_rect.right - a.get_width() - S(2),
                     scroll_rect.bottom - a.get_height() + S(2)),
                )

        # -- Status / feedback bar -------------------------------------
        status_rect = L['status_rect']
        status_y = status_rect.y

        # No "CORRECT!" / "WRONG!" banner: the green / red choice cards
        # already carry the result (2026-10-04 playtest).
        has_blurb = bool(qe.current_context_blurb())
        # A new hero's first ten answers show the card key in gold, so the
        # open book gets found (teaching cards, 2026-10-18).
        new_reader = (int(getattr(self, 'correct_answers', 0) or 0)
                      + int(getattr(self, 'wrong_answers', 0) or 0)) < 10
        if in_result and not qe.last_correct:
            self._draw_quiz_lesson(qe, L['question_rect'], is_combat)
        if kit:
            # Divider + key badges (the kit's footer), the same keys as below.
            div_y = status_y + S(15)
            draw_divider(self.screen, bx + band + S(30), div_y, bw - 2 * (band + S(30)))
            pairs = self._quiz_footer_pairs(qe, is_combat, has_blurb, new_reader)
            keys = pygame.Rect(status_rect.x, status_rect.bottom - key_hints_height(),
                               status_rect.w, key_hints_height())
            draw_key_hints(self.screen, keys, pairs)
        elif is_combat:
            # Four fixed key-hint slots across the row, so the hints never
            # move and never run into each other.
            keys = [f"{k}  {'Light' if k == 'Arrows' else v}"
                    for k, v, *_ in self._quiz_footer_pairs(qe, True, False)
                    if k in ("1-4", "1-5", "Arrows")]
            hints = [
                *((k, FP.HINT_TEXT) for k in keys),
                # At chain 0 Space only throws the swing away, as Esc does:
                # it is not offered as a harmless "Cancel".
                ("SPACE  Strike Now" if qe.chain >= 1 else "", FP.GOLD_PALE),
                (("C  Read About This" if new_reader else "C  Context") if has_blurb else "",
                 FP.GOLD if new_reader else FP.FADED_TEXT),
                ("ESC  Abort", FP.FADED_TEXT),
            ]
            if len(keys) > 1:
                hints = [h for h in hints if h[0]]     # the light's key needs an empty slot's room
            slot_w = status_rect.w // len(hints)
            for i, (h_text, h_color) in enumerate(hints):
                if not h_text:
                    continue
                h_font, h_text = self._fit_line(h_text, slot_w - S(8), (20, 17, 14))
                h_surf = h_font.render(h_text, True, h_color)
                slot_x = status_rect.x + i * slot_w
                if i == 0:
                    hx = slot_x
                elif i == len(hints) - 1:
                    hx = status_rect.right - h_surf.get_width()
                else:
                    hx = slot_x + (slot_w - h_surf.get_width()) // 2
                self.screen.blit(
                    h_surf, (hx, status_y + (STATUS_H - h_surf.get_height()) // 2))
        else:
            if qe.state == QuizState.ASKING:
                _txt = "   ".join(f"{k}  {v}" for k, v, *_ in
                                  self._quiz_footer_pairs(qe, False, False))
                _right = bx + bw - PAD
                if has_blurb:
                    _right -= S(12) + self.font_sm.size(
                        "C  Read About This" if new_reader else "C  Context")[0]
                _left = bx + PAD
                hint_font = self.font_sm
                if hint_font.size(_txt)[0] > _right - _left:
                    hint_font, _txt = self._fit_line(_txt, _right - _left, (18, 16, 14, 12))
                hint = hint_font.render(_txt, True, FP.HINT_TEXT)
                hx = min(bx + (bw - hint.get_width()) // 2, _right - hint.get_width())
                self.screen.blit(hint, (max(_left, hx), status_y + S(10)))
            # Context-blurb discoverability hint: only shown when the current
            # (subject, topic) HAS a blurb — hidden otherwise so a bank
            # without authored blurbs doesn't tease the key for nothing.
            if has_blurb:
                c_hint = self.font_sm.render(
                    "C  Read About This" if new_reader else "C  Context", True,
                    FP.GOLD if new_reader else FP.FADED_TEXT)
                self.screen.blit(c_hint, (bx + bw - c_hint.get_width() - PAD,
                                           status_y + STATUS_H - c_hint.get_height() - S(2)))

        # -- Combat HUD ------------------------------------------------
        if is_combat:
            self._draw_combat_hud(L['combat_rect'], accent)

        # Effects foreground pass -- the chain aura paints particles /
        # the per-answer pulse ON TOP of the panel, but respects the
        # protected rects below so none of the substantive text or
        # cards is ever occluded. Last step in _draw_quiz by design.
        if rt is not None:
            timer_guard = (pygame.Rect(bar_x, ty, bar_w + secs_w, bar_h)
                           if getattr(qe, 'timed', True) else None)
            if chip_rect is not None:
                timer_guard = chip_rect if timer_guard is None else timer_guard.union(chip_rect)
            protected = self._quiz_protected_rects(
                qe=qe,
                panel_rect=panel_rect,
                header_h=HEADER_H,
                timer_rect=timer_guard,
                question_rect=L['question_rect'],
                choices_rect=choice_rects[0].unionall(choice_rects[1:]),
                status_rect=status_rect,
                pad=PAD,
            )
            rt.draw_foreground(self.screen, protected)

    def _quiz_states(self, qe) -> list:
        """The (status, whole line) pairs the quiz's chip names: each effect
        that changed how the question on screen is drawn."""
        out = []
        _cq = getattr(qe, 'confused_quiz', None)
        if callable(_cq) and _cq():
            from quiz_engine import confused_chip_text
            out.append(('confused', confused_chip_text()))
        sees = getattr(qe, 'sees', None)
        if callable(sees):
            chips = quiz_sight.rules()['chips']
            for key, eff in (('double', 'stunned'), ('dark', 'blinded'), ('phantom', 'hallucinating')):
                if sees(key):
                    out.append((eff, str(chips[key])))
        return out

    def _quiz_show_lit(self) -> None:
        """Scroll a long quiz so the card in a blinded hero's light shows."""
        qe = self.quiz_engine
        L = self._quiz_layout(qe)
        if not L['scrollable']:
            return
        r = L['choice_rects'][min(int(qe.dark_at), len(L['choice_rects']) - 1)]
        box = L['scroll_rect']
        off = int(L['scroll_offset'])
        if r.bottom - off > box.bottom:
            off = r.bottom - box.bottom
        if r.y - off < box.y:
            off = r.y - box.y
        qe._quiz_scroll_offset = max(0, min(off, int(L['scroll_max'])))

    def _quiz_confused_label(self, avail_w: int, timed: bool, states: list | None = None) -> tuple:
        """(font, label, chip width) for the quiz's status chip: one effect's
        whole line where it fits beside the clock, else only its first word
        ("Confused"); several at once by their first words ("Confused +
        Stunned"), as many as fit."""
        from quiz_engine import confused_chip_text
        f = get_font('body', 16, bold=True)
        lines = [t for _e, t in states] if states else [confused_chip_text()]
        names = [t.split(':')[0].strip() or t for t in lines]
        if len(lines) > 1:
            room_n = (avail_w // 2 if timed else avail_w) - S(20)
            shown = len(names)
            label = " + ".join(names)
            while shown > 1 and f.size(label)[0] > room_n:
                shown -= 1
                label = " + ".join(names[:shown]) + f" +{len(names) - shown}"
            return f, label, f.size(label)[0] + S(20)
        full = lines[0]
        short = names[0]
        pad = S(20)
        w_full = f.size(full)[0] + pad
        # A timed bar keeps at least half the row.
        room = avail_w // 2 if timed else avail_w
        if w_full <= room:
            return f, full, w_full
        return f, short, f.size(short)[0] + pad

    def _draw_quiz_confused_chip(self, x: int, cy: int, avail_w: int, *,
                                 timed: bool, kit: bool,
                                 states: list | None = None) -> 'pygame.Rect':
        """The status chip in the quiz's timer row (Confused, Stunned,
        Blinded, Hallucinating: ``states``), its left edge at ``x``, centred
        on ``cy``. Returns its rect."""
        f, label, w = self._quiz_confused_label(avail_w, timed, states)
        h = f.get_height() + S(4)
        rect = pygame.Rect(x, cy - h // 2, w, h)
        purple = confused_color()
        if states and states[0][0] != 'confused':
            from status_effects import EFFECT_INFO
            purple = tuple(EFFECT_INFO[states[0][0]][1])
        if kit and ui_theme.draw_piece(self.screen, 'chip', rect):
            col = readable(purple, KT.RAISED)
        else:
            pygame.draw.rect(self.screen, FP.MIDNIGHT, rect, border_radius=S(5))
            pygame.draw.rect(self.screen, purple, rect, max(1, S(2)), border_radius=S(5))
            col = readable(purple, FP.MIDNIGHT)
        ts = f.render(label, True, col)
        self.screen.blit(ts, (rect.centerx - ts.get_width() // 2,
                              rect.centery - ts.get_height() // 2))
        return rect

    def _draw_quiz_plaque(self, qe, panel_rect, header_rect, accent, reserve_w):
        """The quiz header in the kit: the plaque (subject accent rule),
        the subject's icon and name at the left, the action title centred,
        and room on the right for the counter / rank badge (drawn by the
        caller). The "  --  SUBJECT" tail of ``quiz_title`` becomes the
        icon + name, so it is not repeated in the title."""
        draw_header_bar(self.screen, header_rect, accent=accent,
                        frame=(panel_rect, accent, 'quiz'))
        hr = header_rect
        field_h = hr.h - S(4)
        cy = hr.y + field_h // 2
        x = hr.x + S(40)
        title = str(self.quiz_title or '')
        head, sep, tail = title.rpartition('  --  ')
        subj = str(getattr(qe, 'subject', '') or '')
        label = subj
        if sep and tail.strip().lower() == subj.lower():
            title = head.strip()          # "IDENTIFYING X  --  PHILOSOPHY"
        isz = S(28)
        if subj and ui_theme.draw_icon(self.screen, f"subject_{subj}",
                                       (x, cy - isz // 2, isz, isz)):
            x += isz + S(8)
        text = display_text(display_title(title.upper()) if title == title.upper() else title)
        hi = hr.right - max(S(52), reserve_w) - S(10)
        lf = get_font('heading', 17)
        label_s = lf.render(display_title(label.upper()), True, KT.TEXT_HEAD) if label else None
        # The title takes what it needs: 26 -> 24 -> 22 px; then the subject
        # word goes (its icon and the accent colour still say it); then the
        # title wraps onto two 22 px lines. It is never cut with an ellipsis.
        lo_with = x + (label_s.get_width() if label_s else 0) + S(20)
        lo_without = x + S(12)
        choice = None
        for lo, show_label in ((lo_with, True), (lo_without, False)):
            for size in (26, 24, 22):
                tf = get_font('heading', size, bold=True)
                if tf.size(text)[0] <= hi - lo:
                    choice = (tf, [text], lo, show_label)
                    break
            if choice:
                break
        if choice is None:
            tf = get_font('heading', 22, bold=True)
            lines = self._wrap_text(text, tf, hi - lo_without)[:2]
            choice = (tf, lines, lo_without, False)
        tf, lines, lo, show_label = choice
        if show_label and label_s is not None:
            self.screen.blit(label_s, (x, cy - label_s.get_height() // 2))
        lh = tf.get_height()
        y0 = cy - (lh * len(lines)) // 2
        for i, line in enumerate(lines):
            tw = tf.size(line)[0]
            tx = max(lo, min(hr.centerx - tw // 2, hi - tw))
            ts = tf.render(line, True, KT.TEXT_HEAD)
            self.screen.blit(ts, (tx, y0 + i * lh))

    def _quiz_protected_rects(self, qe, panel_rect, header_h: int,
                              timer_rect, question_rect, choices_rect,
                              status_rect, pad: int) -> list:
        """Build the list of rects the effects runtime must not paint
        into for an active quiz. Centralised so handlers (and tests)
        can get the same shape -- an effect spilling onto question
        text, choice cards, timer or counter would corrupt readability.
        """
        rects = []
        # Chain / threshold counter rect in the header's right stack.
        band = ui_theme.band('quiz', panel_rect) if kit_on('quiz') else 0
        counter_rect = pygame.Rect(
            panel_rect.x + panel_rect.w - band - pad - S(220), panel_rect.y + band,
            S(220), header_h,
        )
        rects.append(counter_rect)
        if question_rect is not None:
            rects.append(question_rect)
        if choices_rect is not None:
            rects.append(choices_rect)
        if status_rect is not None:
            rects.append(status_rect)
        if timer_rect is not None:
            rects.append(timer_rect)
        return rects

    def _quiz_context_clock_note(self):
        """The context card's one-line clock notice, or None for an
        untimed quiz. A timed clock stops on the first open of the card for
        each question; a second open leaves it running (call 1)."""
        qe = self.quiz_engine
        if not getattr(qe, 'timed', False):
            return None
        if getattr(qe, '_timer_paused', False):
            return ("The clock is stopped while you read. "
                    "You get one stop per question.")
        return ("The clock is running. You already stopped it once "
                "on this question.")

    def _draw_quiz_context_modal(self):
        """Opt-in orientation modal shown over the active quiz.

        Mirrors the chrome of the item/bestiary dossier (``_ui_modal_panel``
        + ``_ui_footer``) so the kid parses it as "another dossier screen",
        not a new widget. The underlying quiz panel is already drawn by the
        state dispatcher before this is called, so the modal reads as a true
        overlay.
        """
        qe = self.quiz_engine
        blurb = qe.current_context_blurb()
        if not blurb:
            # Defensive: should be unreachable because entry into
            # STATE_QUIZ_CONTEXT is gated on a blurb existing. Fall back to
            # a neutral message rather than drawing an empty panel.
            blurb = "No context available for this question."

        # Call 1 (bug bash 4): a timed clock stops once per question. Say
        # plainly on the card whether it is stopped or running.
        self._draw_card_reader("CONTEXT", "Orientation", blurb, getattr(qe, 'subject', None),
                               note=self._quiz_context_clock_note(),
                               scroll_attr='_quiz_context_scroll',
                               footer="Up/Down: scroll   PgUp/PgDn: jump   C / ESC: close")

    def _draw_card_reader(self, title: str, pane_label: str, blurb: str, subject,
                          *, note: str = '', scroll_attr: str, footer: str) -> None:
        """One topic card in a reading pane: the quiz's C card, and the same
        card opened with no quiz running (missed questions, Lore Codex)."""
        blurb = display_text(blurb, sources=True)
        body_font = get_font('body', 20)
        # Sized to the blurb (it left a large empty area under the text).
        max_w = 1000
        bw = min(S(max_w), _modal_budget_w() - S(48))
        probe = self._ui_modal_body(pygame.Rect(0, 0, bw, 1000), side=24, top=72, bottom=56)
        reader_w = probe.w - 2 * S(12)
        n = len(self._ui_text_lines(blurb, body_font, reader_w - S(12)))
        if note:
            n += len(self._ui_text_lines(note, body_font, reader_w - S(12))) + 1
        chrome = probe.y + (1000 - probe.bottom) + S(42) + S(12)
        fit_h = chrome + n * (body_font.get_height() + S(5)) + S(6)
        # The subject's colour on the accent layer (it was lore blue on
        # every subject), so the card reads as part of THIS subject.
        accent = (self._SUBJECT_COLOR.get(subject, FP.LORE_BLUE_BORDER)
                  if kit_on() else FP.LORE_BLUE_BORDER)
        panel = self._ui_modal_panel(
            title,
            border_color=accent,
            max_w=max_w,
            max_h=600,
            fit_h=fit_h,
        )
        body = self._ui_modal_body(panel, side=24, top=72, bottom=56)

        # Single-pane body — grimoire reading surface for the blurb.
        reader = self._ui_subpanel(body, pane_label, border_color=accent)

        lines = []
        if note:
            lines += [(line, FP.GOLD_PALE, body_font)
                      for line in self._ui_text_lines(note, body_font, reader.w - S(12))]
            lines.append(("", FP.LORE_BLUE_BODY, body_font))
        lines += [(line, FP.LORE_BLUE_BODY, body_font)
                  for line in self._ui_text_lines(blurb, body_font, reader.w - S(12))]
        scroll = self._ui_draw_scroll_lines(
            lines, body_font, FP.LORE_BLUE_BODY, reader,
            getattr(self, scroll_attr, 0), line_gap=5)
        setattr(self, scroll_attr, scroll)

        self._ui_footer(panel, footer)

    def _draw_topic_card_modal(self):
        """A topic's card with no quiz running (STATE_TOPIC_CARD)."""
        import topic_cards
        view = getattr(self, '_topic_card', None) or {}
        subject, topic = view.get('subject', ''), view.get('topic')
        blurb = topic_cards.card(subject, topic) or "No card for this topic."
        self._draw_card_reader(f"{topic_cards.subject_label(subject).upper()} CARD",
                               topic_cards.title(subject, topic), blurb, subject,
                               scroll_attr='_topic_card_scroll',
                               footer="Up/Down: scroll   PgUp/PgDn: jump   C / ESC: back")

    def _draw_death_chase_atmosphere(self):
        """Faint red vignette + edge glow when Death is in pursuit.

        Intensity scales with proximity: barely visible at 8+ tiles,
        unmistakable when Death is on top of you. Stays away from the
        message log and sidebar so combat readouts stay legible.
        """
        dm = self.death_monster
        if dm is None:
            return
        dist = abs(dm.x - self.player.x) + abs(dm.y - self.player.y)
        # Falloff: 1.0 at distance 0, ~0.1 at distance 10, ~0 beyond
        proximity = max(0.0, 1.0 - dist / 12.0)
        if proximity <= 0.05:
            return

        # Heartbeat pulse — a quarter beat per turn so it ticks visibly
        # without being epileptic
        pulse = 0.65 + 0.35 * math.sin(pygame.time.get_ticks() * 0.0045)
        alpha = int(80 * proximity * pulse)
        if alpha < 4:
            return

        # Vignette only over the game viewport (skip sidebar + msg log): a
        # smooth red edge glow, built once per viewport size (it used to be
        # 24 rectangle outlines with gaps between them, rebuilt every
        # frame), faded per frame with the surface alpha.
        gw, gh = layout.MAP_W, layout.GAME_H
        if gw <= 0 or gh <= 0:
            return
        cached = getattr(self, '_death_vig', None)
        if cached is None or cached[0] != (gw, gh):
            vig = pygame.Surface((gw, gh), pygame.SRCALPHA)
            vig.fill((*FP.BLOOD, 0))
            try:
                import numpy as np
                band = max(1.0, min(gw, gh) * 0.35)
                xs = np.minimum(np.arange(gw), np.arange(gw)[::-1])
                ys = np.minimum(np.arange(gh), np.arange(gh)[::-1])
                d = np.minimum(xs[:, None], ys[None, :]) / band
                a = (np.clip(1.0 - d, 0.0, 1.0) ** 1.6) * 255
                pa = pygame.surfarray.pixels_alpha(vig)
                pa[...] = a.astype(np.uint8)
                del pa
            except ImportError:                                  # pragma: no cover
                pass
            cached = self._death_vig = ((gw, gh), vig)
        vig = cached[1]
        vig.set_alpha(alpha)
        self.screen.blit(vig, (layout.MAP_X, 0))

    # NOTE: ``_draw_celebration`` was removed in Phase 1
    # (CHAIN_EFFECTS_PLAN.md, 2026-10-03). The full-screen takeover is
    # now owned by the FullscreenTakeover handler in
    # ``src/effects/fullscreen_takeover.py`` and painted via the
    # EffectsRuntime's ``draw_top_overlay`` phase.

    def _fit_line(self, text: str, max_w: int, sizes, family: str = 'body'):
        """Return ``(font, text)`` for a one-line slot ``max_w`` wide.

        Walks ``sizes`` largest-first and returns the first font the whole
        string fits in. Only when it overflows even at the smallest size is
        the text truncated with an ellipsis -- so long monster / weapon
        names shrink to fit their slot instead of running out of it.
        """
        from text_layout import truncate_label
        font = None
        # DESIGN_RULES 3: nothing a player reads is under 16 px at scale 1.
        sizes = [z for z in sizes if z >= 16] or [16]
        for size in sizes:
            font = get_font(family, size)
            if font.size(text)[0] <= max_w:
                return font, text
        return font, truncate_label(text, max_w, font)

    _COMBAT_HUD_CAP_SIZE = 16

    def _combat_hud_height(self) -> int:
        """Pixel height of the combat strip: caption row, one main row
        (sized for the big damage number) and three detail rows (the third
        is the player's own HP, under the target's)."""
        cap_h = get_font('body', self._COMBAT_HUD_CAP_SIZE).get_height()
        return (S(8) + cap_h + S(2) + self.font_lg.get_height() + S(4)
                + 3 * self.font_sm.get_height() + 2 * S(5) + S(8))

    def _combat_hud_slots(self, bx: int, strip_y: int, bw: int) -> dict:
        """Return the fixed text slots of the combat strip.

        Two cells side by side -- ``target`` and ``strike`` -- each
        with the same four stacked rows: ``cap`` (caption), ``main``,
        ``sub1``, ``sub2``. The target cell additionally splits ``sub1``
        into ``hp_bar`` + ``hp_text``, and the strike cell's caption row
        carries a right-hand ``weapon`` slot. Every string the HUD draws is fitted
        into exactly one of these rects, so nothing is positioned off the
        measured width of a neighbour (the old layout's failure mode).
        Extracted so tests can assert the slots never overlap.
        """
        PAD, CELL_PAD = S(16), S(14)     # PAD matches the quiz body's (_quiz_layout)
        cap_h  = get_font('body', self._COMBAT_HUD_CAP_SIZE).get_height()
        main_h = self.font_lg.get_height()
        sub_h  = self.font_sm.get_height()
        y_cap  = strip_y + S(8)
        y_main = y_cap + cap_h + S(2)
        y_sub1 = y_main + main_h + S(4)
        y_sub2 = y_sub1 + sub_h + S(5)
        y_sub3 = y_sub2 + sub_h + S(5)
        height = self._combat_hud_height()

        inner_w = bw - PAD * 2
        weights = (('target', 5), ('strike', 4))
        total = sum(w for _k, w in weights)
        slots = {}
        x = bx + PAD
        for key, weight in weights:
            w = inner_w * weight // total
            tx, tw = x + CELL_PAD, w - CELL_PAD * 2
            slots[key] = {
                'cell': pygame.Rect(x, strip_y, w, height),
                'cap':  pygame.Rect(tx, y_cap,  tw, cap_h),
                'main': pygame.Rect(tx, y_main, tw, main_h),
                'sub1': pygame.Rect(tx, y_sub1, tw, sub_h),
                'sub2': pygame.Rect(tx, y_sub2, tw, sub_h),
                'sub3': pygame.Rect(tx, y_sub3, tw, sub_h),
            }
            x += w

        # Target HP row: numbers get a slot wide enough for 4-digit HP,
        # the bar takes whatever is left.
        sub1 = slots['target']['sub1']
        hp_w = min(self.font_sm.size("9999/9999 HP")[0], sub1.w // 2)
        bar_h = S(14)
        slots['target']['hp_text'] = pygame.Rect(sub1.right - hp_w, sub1.y,
                                                 hp_w, sub1.h)
        slots['target']['hp_bar'] = pygame.Rect(
            sub1.x, sub1.y + (sub1.h - bar_h) // 2, sub1.w - hp_w - S(10), bar_h)
        # The player's own HP (VISUAL_REVIEW_2 4.5): the rails are covered by
        # the quiz, and a child deciding "Strike Now or keep the chain"
        # needs it. Same bar + numbers as the target's, under it, with a
        # "You" label in front, so the two bars compare at a glance.
        sub3 = slots['target']['sub3']
        you_w = self.font_sm.size("You")[0] + S(10)
        slots['target']['you_label'] = pygame.Rect(sub3.x, sub3.y, you_w, sub3.h)
        slots['target']['you_text'] = pygame.Rect(sub3.right - hp_w, sub3.y, hp_w, sub3.h)
        slots['target']['you_bar'] = pygame.Rect(
            sub3.x + you_w, sub3.y + (sub3.h - bar_h) // 2,
            sub3.w - hp_w - S(10) - you_w, bar_h)

        # Strike caption row: fixed-width caption on the left, the weapon
        # in use right-aligned in whatever remains.
        cap = slots['strike']['cap']
        cap_w = get_font('body', self._COMBAT_HUD_CAP_SIZE).size("STRIKE NOW")[0]
        slots['strike']['weapon'] = pygame.Rect(
            cap.x + cap_w + S(16), cap.y, max(0, cap.w - cap_w - S(16)), cap.h)
        return slots

    def _strike_preview_damage(self) -> int:
        """What pressing Strike Now would deal at the current chain.

        combat.strike_preview runs the same two functions the real blow
        does (combat.effective_chain + combat.strike_damage) without spending
        anything, so the number shown is the number dealt (call 13) for a
        kind the hero knows; for one he does not, it is the plain blow, with
        no weakness or resistance in it (winning-build plan 3.1). Dice
        (rare legacy weapons, a few named weapons' bonus dice) count as
        their average."""
        from combat import strike_preview
        monster = self.combat_target
        if monster is None:
            return 0
        ranged = bool(getattr(self, '_combat_is_ranged', False))
        ammo = getattr(self, '_combat_ammo', None) if ranged else None
        return max(0, int(strike_preview(self.player, monster,
                                         int(self.quiz_engine.chain or 0),
                                         ranged=ranged, ammo=ammo)))

    def _draw_combat_hud(self, rect: pygame.Rect, accent=(80, 80, 180)):
        """Draw the combat strip inside the quiz modal.

        Slot layout (2026-10-04 redesign, see ``_combat_hud_slots``):

          TARGET       monster name / HP bar + numbers / status effects
          STRIKE NOW   weapon / big live damage / chain multiplier /
                       weakness-type tag

        No mechanic change -- same numbers as before, each in its own
        reserved slot. Text shrinks to fit its slot before it truncates.
        """
        from combat import _damage_multiplier
        monster = self.combat_target
        # Use ranged weapon for damage preview if this is a ranged attack
        is_ranged_attack = bool(getattr(self, '_combat_is_ranged', False))
        weapon = self.player.ranged_weapon if is_ranged_attack else self.player.weapon

        slots = self._combat_hud_slots(rect.x, rect.y, rect.w)

        def _label(raw) -> str:
            """'fire_resist' -> 'Fire Resist' for status / damage-type tags."""
            return str(raw).replace('_', ' ').title()

        def put(text, slot, color, sizes=(20, 17, 16), family='body',
                align='left'):
            """Fit ``text`` into ``slot`` and blit it vertically centred."""
            if not text:
                return
            font, fitted = self._fit_line(text, slot.w, sizes, family)
            surf = font.render(fitted, True, color)
            x = slot.right - surf.get_width() if align == 'right' else slot.x
            self.screen.blit(surf, (x, slot.y + (slot.h - surf.get_height()) // 2))

        # -------- Damage maths ------------------------------------------
        # The weapon as the hero knows it (kit_sense): an unidentified one's
        # own metal is neither named nor counted in the tag below; how it
        # wounds and the smith's inlay are (bug bash WB-D02). Bare hands
        # crush. The tag's reckoning is the blow's own (form x substance,
        # combat.weapon_type_multiplier) on what he knows of the weapon.
        import affinity as _aff
        import kit_sense as _ks_strip
        dtypes  = _ks_strip.shown_blow_types(self.player, weapon)
        dm      = _ks_strip.known_mult(self.player, weapon, monster)

        # Current chain multiplier — polynomial for `chain_exponent`-set
        # weapons (and unarmed @ 1.15), otherwise the legacy array.
        cur_chain = self.quiz_engine.chain
        _chain_exp = getattr(weapon, 'chain_exponent', None) if weapon else 1.15
        if _chain_exp and _chain_exp > 0:
            def _mult(n: int) -> float:
                return (float(n) ** float(_chain_exp)) if n >= 1 else 0.0
        else:
            _mults_arr = weapon.chain_multipliers if weapon else [0.5, 1.0, 1.5, 2.0, 2.5]
            def _mult(n: int) -> float:
                if n < 1:
                    return 0.0
                return _mults_arr[min(n - 1, len(_mults_arr) - 1)]

        cur_mult = _mult(cur_chain)
        # The big number is the blow's own calculation (call 13), not a
        # sum of its own: Strength, blessing, ammo, shields, scales...
        cur_dmg  = self._strike_preview_damage()
        _rank_name, rank_color = self._chain_rank(cur_chain)
        live_col = rank_color if cur_chain >= 3 else FP.WHITE

        # -------- Frame: top rule, cell dividers, strike-cell box ------
        cx = slots['strike']['cell'].x
        box = pygame.Rect(slots['target']['cell'].x, rect.y,
                          slots['strike']['cell'].right - slots['target']['cell'].x, rect.h)
        if ui_theme.draw_piece(self.screen, 'subpanel', box, body_color=KT.RAISED):
            pygame.draw.line(self.screen, KT.LINE,
                             (cx, rect.y + S(10)), (cx, rect.bottom - S(10)))
        else:
            pygame.draw.line(self.screen, accent,
                             (rect.x + S(18), rect.y), (rect.right - S(18), rect.y))
            pygame.draw.line(self.screen, FP.SHADOW,
                             (cx, rect.y + S(8)), (cx, rect.bottom - S(8)))
        if cur_chain >= 3:
            # The live-damage cell takes on the rank colour as a box frame.
            pygame.draw.rect(self.screen, rank_color,
                             slots['strike']['cell'].inflate(-S(6), -S(8)), 2,
                             border_radius=6)

        # -------- TARGET ----------------------------------------------
        t = slots['target']
        put("TARGET", t['cap'], FP.FADED_TEXT, sizes=(self._COMBAT_HUD_CAP_SIZE,))
        m_name = proper_name(monster.name)
        name_sizes = (26, 22, 18, 15)
        _nf, _fitted = self._fit_line(m_name, t['main'].w, name_sizes)
        if _fitted == m_name:
            put(m_name, t['main'], FP.GOLD_PALE, sizes=name_sizes)
        else:
            # Too long for one line even at the smallest size: the main row
            # is tall enough for two small lines, so wrap instead of cutting
            # the name off.
            wrapped = self._wrap_text(m_name, _nf, t['main'].w)
            if len(wrapped) > 2:
                from text_layout import truncate_label
                wrapped = [wrapped[0],
                           truncate_label(" ".join(wrapped[1:]), t['main'].w, _nf)]
            line_h = _nf.get_height()
            ny = t['main'].y + max(0, (t['main'].h - line_h * len(wrapped)) // 2)
            for line in wrapped:
                self.screen.blit(_nf.render(line, True, FP.GOLD_PALE),
                                 (t['main'].x, ny))
                ny += line_h

        hp_ratio = max(0.0, monster.hp / max(1, monster.max_hp))
        hp_color = (
            FP.SUCCESS_TEXT if hp_ratio > 0.50 else
            FP.WARNING_TEXT if hp_ratio > 0.25 else
            FP.DANGER_TEXT
        )
        bar = t['hp_bar']
        if ui_theme.draw_piece(self.screen, 'bar_track', bar):
            inner = bar.inflate(-S(4), -S(4))
            if hp_ratio > 0:
                self.screen.fill(hp_color, (inner.x, inner.y,
                                            max(S(2), int(inner.w * hp_ratio)), inner.h))
            ui_theme.draw_piece(self.screen, 'bar_frame', bar, body=False)
        else:
            pygame.draw.rect(self.screen, FP.BURGUNDY_DARK, bar, border_radius=4)
            if hp_ratio > 0:
                pygame.draw.rect(self.screen, hp_color,
                                 (bar.x, bar.y, max(3, int(bar.w * hp_ratio)), bar.h),
                                 border_radius=4)
            pygame.draw.rect(self.screen, FP.BURGUNDY, bar, 1, border_radius=4)
        # Words in the danger colour take its light form: FP.DANGER_TEXT
        # (blood red) is 2.8:1 on the strip, too dark to read (bug bash 3.5.1
        # D: the UI gate on "Shrugs Off (Quarter): Pierce / Slash"). The bars
        # keep the deep red.
        def _words(col):
            return FP.DANGER_TEXT_LIGHT if col == FP.DANGER_TEXT else col
        put(f"{monster.hp}/{monster.max_hp} HP", t['hp_text'], _words(hp_color),
            align='right')

        def hp_bar(rect, ratio, color):
            if ui_theme.draw_piece(self.screen, 'bar_track', rect):
                inner = rect.inflate(-S(4), -S(4))
                if ratio > 0:
                    self.screen.fill(color, (inner.x, inner.y,
                                             max(S(2), int(inner.w * ratio)), inner.h))
                ui_theme.draw_piece(self.screen, 'bar_frame', rect, body=False)
            else:
                pygame.draw.rect(self.screen, FP.BURGUNDY_DARK, rect, border_radius=4)
                if ratio > 0:
                    pygame.draw.rect(self.screen, color,
                                     (rect.x, rect.y, max(3, int(rect.w * ratio)), rect.h),
                                     border_radius=4)
                pygame.draw.rect(self.screen, FP.BURGUNDY, rect, 1, border_radius=4)

        # -------- YOU: the player's own HP --------------------------------
        p_hp = getattr(self.player, 'hp', None)
        p_max = getattr(self.player, 'max_hp', None)
        if p_hp is not None and p_max:
            p_ratio = max(0.0, min(1.0, p_hp / max(1, p_max)))
            p_col = (FP.SUCCESS_TEXT if p_ratio > 0.50 else
                     FP.WARNING_TEXT if p_ratio > 0.25 else FP.DANGER_TEXT)
            put("You", t['you_label'], KT.TEXT_DIM, sizes=(20, 17, 16))
            hp_bar(t['you_bar'], p_ratio, p_col)
            import venom as _venom
            _due = _venom.to_come(self.player)
            if _due:
                from ui import draw_venom_due
                _vb = t['you_bar'].inflate(-S(4), -S(4))
                draw_venom_due(self.screen, _vb.x, _vb.y, _vb.w, _vb.h, p_ratio, _due / max(1, p_max))
            put(f"{p_hp}/{p_max} HP", t['you_text'], _words(p_col), align='right')

        # Status effects: all of them when they fit; otherwise as many as
        # fit plus a "+N" count, never a clipped half-word.
        effects = [e for e, v in monster.status_effects.items() if v > 0]
        if effects:
            # Measure at the size it will really be drawn at: _fit_line
            # never goes under 16 px, so a 14 px measure let a row through
            # that then rendered at 16 and was cut mid-word (C15).
            eff_sizes = (20, 17, 16)
            eff_text = "  ".join(f"[{_label(e)}]" for e in effects)
            smallest = get_font('body', eff_sizes[-1])
            if smallest.size(eff_text)[0] > t['sub2'].w:
                for shown in range(len(effects) - 1, 0, -1):
                    eff_text = ("  ".join(f"[{_label(e)}]" for e in effects[:shown])
                                + f"  +{len(effects) - shown}")
                    if smallest.size(eff_text)[0] <= t['sub2'].w:
                        break
            put(eff_text, t['sub2'], FP.WARNING_TEXT, sizes=eff_sizes)

        # -------- STRIKE NOW ------------------------------------------
        s = slots['strike']
        put("STRIKE NOW", s['cap'], FP.FADED_TEXT, sizes=(self._COMBAT_HUD_CAP_SIZE,))
        # As the player knows it: an unidentified blade is not named by
        # its true name on the combat panel.
        from hud_context import item_bare_name
        w_name = (item_bare_name(self.player, weapon) if weapon else "Bare Hands")
        put(w_name, s['weapon'], FP.FADED_TEXT, align='right',
            sizes=(self._COMBAT_HUD_CAP_SIZE,))
        if cur_chain >= 1 or cur_dmg > 0:
            put(f"{cur_dmg} Damage", s['main'], live_col,
                sizes=(32, 26, 22), family='heading')
            put(f"x{cur_mult:.1f} Multiplier", s['sub1'], FP.BODY_TEXT)
        else:
            put("0 Damage", s['main'], FP.FADED_TEXT, sizes=(32,), family='heading')
            put("Answer to start a chain", s['sub1'], FP.FADED_TEXT)

        # Damage-type / weakness tag keeps its signal colour. It says how the
        # blow meets the creature only when the hero knows the kind
        # (combat.affinity_known, winning-build plan 3.1); for one he does
        # not, the plain types, as the big number is the plain blow.
        type_str = " / ".join(_label(d) for d in dtypes)
        from combat import affinity_known as _aff_known
        if not _aff_known(self.player, monster):
            dm_text, dm_col = type_str, FP.FADED_TEXT
        # The word only (Brandon 2026-11-16: no "(Double)" clutter; the hints
        # say what the words mean): "Shrugs Off: Slash".
        elif dm > 1.0:
            dm_text, dm_col = f"Weakness: {type_str}", FP.SUCCESS_TEXT
        elif dm <= _aff.shrugs_step() + 1e-9:
            dm_text, dm_col = f"Shrugs Off: {type_str}", FP.DANGER_TEXT
        elif dm < 1.0:
            dm_text, dm_col = f"Resisted: {type_str}", FP.DANGER_TEXT
        else:
            dm_text, dm_col = type_str, FP.FADED_TEXT
        put(dm_text, s['sub2'], _words(dm_col))

    # ------------------------------------------------------------------
    # Action menu visual system
    # ------------------------------------------------------------------

    def _menu_letter(self, idx: int) -> str:
        letters = getattr(self, '_LETTERS', 'abcdefghijklmnopqrstuvwxyz')
        return letters[idx] if 0 <= idx < len(letters) else ''

    def _menu_clamp_selection(self, attr: str, total: int) -> int:
        sel = int(getattr(self, attr, 0) or 0)
        if total <= 0:
            sel = 0
        else:
            sel = max(0, min(sel, total - 1))
        setattr(self, attr, sel)
        return sel

    def _menu_draw_line(self, text: str, font, color, rect: pygame.Rect) -> int:
        """Draw one line inside rect without ellipsizing. Overlong single words
        are clipped to the rect; the detail pane carries the full text."""
        old_clip = self.screen.get_clip()
        self.screen.set_clip(rect)
        self.screen.blit(font.render(display_text(str(text)), True, color), (rect.x, rect.y))
        self.screen.set_clip(old_clip)
        return font.get_height() + S(2)

    def _menu_draw_wrapped(self, text: str, font, color, rect: pygame.Rect,
                           max_lines: int | None = None) -> int:
        y = rect.y
        drawn = 0
        chunks = display_text(str(text)).splitlines() or ['']
        for chunk in chunks:
            lines = self._wrap_text(chunk, font, rect.w) or ['']
            for line in lines:
                if max_lines is not None and drawn >= max_lines:
                    return y - rect.y
                if y + font.get_height() > rect.bottom:
                    return y - rect.y
                self._menu_draw_line(line, font, color,
                                     pygame.Rect(rect.x, y, rect.w, font.get_height() + S(2)))
                y += font.get_height() + S(3)
                drawn += 1
        return y - rect.y

    def _menu_draw_text_block(self, lines: list, rect: pygame.Rect,
                              default_color=None, default_font=None) -> int:
        """Draw a detail pane's lines. When they do not all fit, the last
        paragraph that would overflow ends on its last WHOLE sentence and a
        dim cue line says where the rest is (``self._menu_more_cue``, set by
        the caller for this frame) -- the shop's lore used to stop
        mid-sentence with no cue (VISUAL_REVIEW, shop)."""
        color = default_color or FP.BODY_TEXT
        font = default_font or self.font_sm
        cue = getattr(self, '_menu_more_cue', None)
        self._menu_more_cue = None
        lines = self._menu_fit_block(lines, rect, color, font, cue)
        y = rect.y
        for entry in lines:
            if entry is None or entry == '':
                y += S(8)
                continue
            if isinstance(entry, tuple) and entry and entry[0] == '__key__':
                y = self._menu_draw_key_line(entry[1], entry[2], rect, y, font)
                continue
            if isinstance(entry, tuple):
                text = entry[0]
                col = entry[1] if len(entry) > 1 and entry[1] is not None else color
                fnt = entry[2] if len(entry) > 2 and entry[2] is not None else font
            else:
                text, col, fnt = entry, color, font
            if y >= rect.bottom:
                break
            used = self._menu_draw_wrapped(
                str(text), fnt, col,
                pygame.Rect(rect.x, y, rect.w, rect.bottom - y))
            y += used + S(4)
        return y

    def _menu_draw_key_line(self, key, label, rect, y, font) -> int:
        """A detail-pane action line: a key badge, then its label (wrapped
        beside the badge). Returns the next y."""
        kf = get_font('body', 16, bold=True)
        kw = max(S(28), kf.size(key)[0] + S(14))
        lines = self._wrap_text(display_text(label), font, rect.w - kw - S(10)) or ['']
        lh = font.get_height() + S(3)
        if y + lh > rect.bottom:
            return y
        draw_key_badge(self.screen, (rect.x, y + (lh - S(26)) // 2, kw, S(26)), key, kf)
        for ln in lines:
            if y + lh > rect.bottom:
                break
            self.screen.blit(font.render(ln, True, readable(FP.BODY_TEXT, KT.RAISED)),
                             (rect.x + kw + S(10), y))
            y += lh
        return y + S(6)

    def _menu_block_height(self, lines, width, color, font) -> int:
        h = 0
        for entry in lines:
            if entry is None or entry == '':
                h += S(8)
                continue
            if isinstance(entry, tuple) and entry and entry[0] == '__key__':
                # As _menu_draw_key_line lays it out: the label wraps beside
                # its badge (one line was counted, so a pane of wrapped
                # actions ran past its bottom unseen).
                kf = get_font('body', 16, bold=True)
                kw = max(S(28), kf.size(entry[1])[0] + S(14))
                n = len(self._wrap_text(display_text(entry[2]), font, width - kw - S(10)) or [''])
                h += n * (font.get_height() + S(3)) + S(6)
                continue
            text, fnt = (entry[0], entry[2] if len(entry) > 2 and entry[2] is not None else font) \
                if isinstance(entry, tuple) else (entry, font)
            n = sum(len(self._wrap_text(c, fnt, width) or ['']) for c in
                    display_text(str(text)).splitlines() or [''])
            h += n * (fnt.get_height() + S(3)) + S(4)
        return h

    def _menu_fit_block(self, lines, rect, color, font, cue):
        """``lines`` as they fit in ``rect``: unchanged when they fit; else
        cut to whole sentences (and whole lines), plus a cue line."""
        import re
        if self._menu_block_height(lines, rect.w, color, font) <= rect.h:
            return lines
        cue_line = (cue or "More in the item's dossier.", FP.HINT_TEXT, get_font('body', 16))
        out = []
        for entry in lines:
            trial = out + [entry, cue_line]
            if self._menu_block_height(trial, rect.w, color, font) <= rect.h:
                out.append(entry)
                continue
            if (isinstance(entry, tuple) and entry and isinstance(entry[0], str)
                    and entry[0] != '__key__'):
                sentences = re.split(r'(?<=[.!?])\s+', display_text(entry[0]))
                kept = []
                for sent in sentences:
                    cand = tuple([' '.join(kept + [sent])] + list(entry[1:]))
                    if self._menu_block_height(out + [cand, cue_line], rect.w, color, font) > rect.h:
                        break
                    kept.append(sent)
                if kept:
                    out.append(tuple([' '.join(kept)] + list(entry[1:])))
            break
        return out + [cue_line]

    def _menu_tile_label(self) -> str:
        try:
            from dungeon import (ALTAR, FOUNTAIN, GRAVE, THRONE, WATER, LAVA,
                                 ICE, STAIRS_UP, STAIRS_DOWN)
            tile = self.dungeon.tiles[self.player.y][self.player.x]
            names = {
                ALTAR: 'Altar',
                FOUNTAIN: 'Fountain',
                GRAVE: 'Grave',
                THRONE: 'Throne',
                WATER: 'Water',
                LAVA: 'Lava',
                ICE: 'Ice',
                STAIRS_UP: 'Stairs up',
                STAIRS_DOWN: 'Stairs down',
            }
            return names.get(tile, 'Dungeon floor')
        except Exception:
            return 'Dungeon floor'

    def _menu_base_context(self, extra: list | None = None) -> list:
        p = self.player
        _cwt, _clim, _cstate = carry_state(p)
        weight = carry_numbers(p) + (f"  ({_cstate})" if _cstate else "")
        effects = getattr(p, 'status_effects', {}) or {}
        active = [k.replace('_', ' ').title() for k, v in effects.items() if v != 0]
        lines = [
            ("CURRENT RUN", FP.GOLD_BRIGHT, self.font_sm),
            (f"{floor_label(self.dungeon_level)}    Turn {self.turn_count}", FP.BODY_TEXT, self.font_sm),
            (f"Tile: {self._menu_tile_label()}", FP.FADED_TEXT, self.font_sm),
            (f"Carrying {weight}", FP.WARNING_TEXT if _cstate else FP.BODY_TEXT, self.font_sm),
            '',
            ("STATS", FP.GOLD_BRIGHT, self.font_sm),
            (f"STR {p.STR}  CON {p.CON}  DEX {p.DEX}", FP.BODY_TEXT, self.font_sm),
            (f"INT {p.INT}  WIS {p.WIS}  PER {p.PER}", FP.BODY_TEXT, self.font_sm),
        ]
        if active:
            lines += ['', ("ACTIVE EFFECTS", FP.GOLD_BRIGHT, self.font_sm)]
            lines.append((', '.join(active[:6]), FP.BODY_TEXT, self.font_sm))
            if len(active) > 6:
                lines.append((f"+{len(active) - 6} more", FP.FADED_TEXT, self.font_sm))
        if extra:
            lines += [''] + extra
        return lines

    def _menu_item_level(self, item) -> int:
        try:
            return self._kit_visible_level(item)
        except Exception:
            return int(getattr(item, 'id_level', 5) or 0)

    def _menu_item_is_equipped(self, item) -> bool:
        p = self.player
        return (
            item is getattr(p, 'weapon', None)
            or item is getattr(p, 'ranged_weapon', None)
            or item is getattr(p, 'shield', None)
            or item in (getattr(p, 'armor_slots', []) or [])
            or item in (getattr(p, 'accessory_slots', []) or [])
            or item is getattr(p, 'amulet_slot', None)
            or item is getattr(p, 'belt_slot', None)
        )

    def _menu_buc_label(self, item, id_level: int | None = None) -> str:
        """Blessed / Uncursed / Cursed once this copy's blessing is known,
        else "Unknown". Knowing the kind knows every copy's blessing too
        (one identification knows every copy: items.buc_known_to)."""
        if not hasattr(item, 'buc'):
            return '-'
        if self._copy_buc_known(item):
            return _cap(getattr(item, 'buc', 'uncursed'))
        return 'Unknown'

    def _copy_buc_known(self, item) -> bool:
        """True when this copy's blessing or curse is known to the player:
        flagged known (altar, identify), the copy identified (id_level 5),
        its kind known (items.buc_known_to), or worn (a curse shows itself
        on equip). A stored 1-4 is not enough: ``item.identified = True``
        writes 4 without identifying anything."""
        from items import buc_known_to
        return (buc_known_to(item, getattr(self, 'player', None))
                or self._menu_item_is_equipped(item))

    def _menu_bonus_label(self, key, value) -> str:
        # The plain words first (item_powers.chain_label), as the Kit and
        # the dossier say them; the key's own name only where none is written.
        import item_powers as _ip
        _said = _ip.chain_label(key, value)
        if _said:
            return _said
        if key == 'ac_bonus':
            return f"AC {int(value):+d}"
        if key == 'regen_bonus':
            return f"Regen {int(value):+d}"
        if key.startswith('resistance_'):
            try:
                value_text = f"{int(value):+d}"
            except (TypeError, ValueError):
                value_text = str(value)
            return f"{key[len('resistance_'):].replace('_', ' ').title()} resist {value_text}"
        if key.startswith('stat_bonus_'):
            return f"{key[len('stat_bonus_'):]} {int(value):+d}"
        if key.startswith('status_'):
            return f"{key[len('status_'):].replace('_', ' ').title()} status"
        if key.startswith('passive_'):
            return key[len('passive_'):].replace('_', ' ').title()
        return f"{str(key).replace('_', ' ').title()}: {value}"

    def _menu_item_summary(self, item) -> str:
        if isinstance(item, self._GoldDropEntry):
            return "Choose how much to drop"
        if getattr(item, 'item_class', '') == 'treasure':
            import treasure as _tr
            return f"{_tr.kind_label(item)} | {_tr.value_text(self.player, item)}"
        idl = self._menu_item_level(item)
        if hasattr(item, 'identified') and idl < 3:
            cls = getattr(item, 'item_class', 'item').replace('_', ' ').title()
            return f"{cls} | Unidentified"
        try:
            return self._get_item_stats_brief(item)
        except Exception:
            return getattr(item, 'item_class', 'item').replace('_', ' ').title()

    def _item_power_lines(self, item) -> list:
        """What an item does for the hero, in plain lines, powers first: the
        one list both the Kit card and the dossier's Mechanics pane show
        (Brandon 2026-11-16: "I want to see the powers it gives me before
        the lore"; 2026-11-22: "Ring of Wizardry gets identified, has
        nothing useful in mechanics, and no idea what it actually does;
        assume this problem persists across many items").

        A scroll, potion, wand or spellbook: its words (item_words.py). Food,
        ammunition, an ingredient, a lockpick, a chest, an artifact,
        treasure, a flask: theirs (item_powers.py). Gear: its AC, what it
        guards against, its enchantment or ring kind, its resistances, the
        stats and states it lends, a weapon's damage and its specials. Every
        kind's own lines (data/ui/item_powers.json) come last; their
        ``covers`` silence a generic line saying the same field. [] while it
        is not identified enough to say."""
        from items import Weapon, Armor, Shield, Accessory
        import gear as _g
        import guards as _gd
        import enchantments as _en
        import item_powers as _ip
        if item is None or self._kit_visible_level(item) < 3:
            return []
        import item_words as _iw
        hero = getattr(self, 'player', None)
        if _iw.covers(item):
            # A scroll, potion, wand or spellbook: what it does, its numbers
            # filled for this hero (src/item_words.py, data/ui/item_effects.json;
            # Brandon 2026-11-22: "for scrolls and spells, I can't tell what
            # they actually do"). It printed "Nothing beyond its stats."
            return _iw.what_it_does(item, hero, buc_known=self._copy_buc_known(item))
        if not isinstance(item, (Weapon, Armor, Shield, Accessory)):
            return [str(t) for t in _ip.lines(item, hero) if str(t).strip()]
        known = self._lore_enchant_text(item) != '?'
        quiet = _ip.covers(item)
        out = []

        def add(text, *fields):
            """A generic line, unless the kind's own lines say that field."""
            if text and not (quiet & set(fields)):
                out.append(str(text))

        if isinstance(item, Weapon):
            dts = [str(d).replace('_', ' ') for d in (getattr(item, 'damage_types', []) or ['physical'])]
            types = dts[0] if len(dts) == 1 else ', '.join(dts[:-1]) + ' or ' + dts[-1]
            hands = 'two-handed' if getattr(item, 'two_handed', False) else 'one-handed'
            out.append(f"Damage {self._kit_damage_str(item)}: {types}, {hands}.")
            # A melee weapon's reach past the next tile (game_combat's melee
            # targeting: a clear line to a foe in sight). Only the dossier said it.
            _reach = int(getattr(item, 'reach', 1) or 1)
            if _reach >= 2 and not getattr(item, 'requires_ammo', None)                     and str(getattr(item, 'weapon_class', '') or '') != 'ranged':
                add(f"It strikes foes up to {_reach} tiles away (A), along a clear line to one you can see.",
                    'reach')
            tier = int(getattr(item, 'quiz_tier', 0) or 0)
            if tier:
                hard = {1: 'the easiest', 2: 'easy', 3: 'middling', 4: 'hard',
                        5: 'the hardest'}.get(tier, '')
                out.append(f"Its sums are tier {tier}" + (f" ({hard})." if hard else "."))
            mech = getattr(item, 'class_mechanic', None)
            if mech:
                from combat import class_mechanic_info
                info = class_mechanic_info(mech)
                if info:
                    add(f"{info[0]}: {info[1]}" if len(info) > 1 and info[1] else str(info[0]),
                        'class_mechanic')
            if int(getattr(item, 'spell_tier_ease', 0) or 0) > 0:
                add("Spells you cast with it in hand ask an easier science question.",
                    'spell_tier_ease')
            if int(getattr(item, 'equipped_light_aura', 0) or 0) > 0:
                # A torch held as a weapon is one of the hero's lights (lights.py).
                add(f"In hand it gives light: sight +{int(item.equipped_light_aura)}. "
                    f"Only your brightest light counts.", 'equipped_light_aura')
            if self._kit_visible_level(item) >= 4:
                # ("to make it bleed its target" read as nonsense: each phrase
                # names the target itself.)
                for attr, words in (('stun_chance', 'stun its target'),
                                    ('bleed_chance', 'make its target bleed'),
                                    ('poison_chance', 'poison its target'),
                                    ('burn_chance', 'set its target alight'),
                                    ('confuse_chance', 'confuse its target')):
                    try:
                        v = float(getattr(item, attr, 0) or 0)
                    except (TypeError, ValueError):
                        v = 0.0
                    if v > 0:
                        pct = v * 100 if v <= 1 else v
                        # A stun is then shaken off by size (combat.py: the
                        # bigger the creature, the likelier), so the chance is
                        # less than it reads against a big foe.
                        tail = "; a big creature often shakes it off" if attr == 'stun_chance' else ''
                        add(f"Each hit has a {pct:.0f}% chance to {words}{tail}.", attr)
                # Its own on-hit state (`effects`: Boudicca's Spear frightens,
                # Wendigo's Fang slows), in the same words.
                _hit = self._weapon_hit_effect(item)
                if _hit:
                    add(f"Each hit has a {_hit[1]:.0f}% chance to {_hit[0]}.", 'effects')
                # Its power in the V menu, in a line (the Sceptre of Agamemnon).
                import wards as _wd
                _pn = _wd.item_def('weapon', getattr(item, 'id', '')).get('power_line')
                if _pn:
                    add(str(_pn), 'power_line')
                try:
                    ls = float(getattr(item, 'lifesteal_percent', 0) or 0)
                except (TypeError, ValueError):
                    ls = 0.0
                if ls > 0:
                    add(f"Heals you by {ls * 100 if ls <= 1 else ls:.0f}% of the damage it deals.",
                        'lifesteal_percent')
                ca = float(getattr(item, 'counter_attack_chance', 0) or 0) or float(_wd.item_def(
                    'weapon', getattr(item, 'id', '')).get('counter_attack_chance', 0) or 0)
                if ca > 0:
                    add(f"When a foe beside you lands a blow, it has a {ca * 100:.0f}% chance "
                        f"to strike back by itself.", 'counter_attack_chance')
        if isinstance(item, Shield) and _g.is_light(item):
            # A torch or a lantern: what it lights, its power, its burn, its
            # price (lights.card_lines), and no AC.
            import lights as _lights
            return [str(t) for t in _lights.card_lines(item) + ["No AC: it is a light, not a shield."]
                    + _ip.own_lines(item) if str(t).strip()]
        if isinstance(item, (Armor, Shield)):
            if _g.is_core(item):
                base = int(getattr(item, 'ac_bonus', 0) or 0)
                out.append(f"AC +{_g.ac_value(item)}" if known else f"AC +{base}, and a plus you have not learned")
            elif _g.is_standard(item):
                out.append("No AC: it is a standard, not a shield.")
            for _ohl, _ohf in zip(self._off_hand_power_lines(item),
                                  self._off_hand_power_fields(item)):
                add(_ohl, _ohf)
            gt = _gd.guard_text(item, known=known)
            if gt:
                out.append(gt)
            if getattr(item, 'ench_line', '') and known and not _en.is_slot_guard(item):
                add(_en.card_line(item, self._copy_buc_known(item)), 'ench_line')
            if getattr(item, 'damage_resistances', None):
                add(_ip.resist_line(_g.piece_profile(item)), 'damage_resistances')
            out += _g.card_lines(item)
        if isinstance(item, Accessory):
            import rings as _rg
            # (said as this copy works: a known curse or blessing moves a
            # kind ring's level, rings.card_text)
            sp = _rg.card_text(item, self._copy_buc_known(item)).strip()
            if sp and sp != '-':
                add(sp, 'special')
            fx = getattr(item, 'effects', {}) or {}
            bits = []
            import rings as _rg
            if 'stat' in fx and not (_rg.kind_of(item) and sp):
                bits.append(f"{fx['stat']} {int(fx.get('amount', 0)):+d}")
            if 'stat2' in fx:
                bits.append(f"{fx['stat2']} {int(fx.get('amount2', 0)):+d}")
            if bits:
                out.append(', '.join(bits))
            # A named counter carried or put in (the earplugs, cold iron, the
            # cockerel: counters.py): what it stops is what it does.
            import counters as _ct
            out += [str(t) for t in _ct.card_lines(item)]
        own = getattr(item, 'on_equip_status', '') or ''
        lent = [own] if own else (worn_statuses(getattr(item, 'effects', None))
                                  if isinstance(item, Accessory) else [])
        for status in lent:
            from status_effects import EFFECT_INFO as _EI
            info = _EI.get(status)
            name = info[0] if info else _cap(str(status).replace('_', ' '))
            what = f": {info[2]}" if info and len(info) > 2 and info[2] else ''
            # A weapon lends it in the hand (the Staff of Emrys' ward,
            # Stormbringer's rage), worn gear while it is worn.
            add(f"{'In hand' if isinstance(item, Weapon) else 'While worn'}: {name}{what}",
                'on_equip_status', 'status:' + str(status))
        out += _ip.own_lines(item)
        seen, uniq = set(), []
        for t in out:
            t = str(t)
            if t.strip() and t not in seen:
                seen.add(t)
                uniq.append(t)
        return uniq

    # A weapon's own on-hit state (`effects`), in the card's words.
    _HIT_EFFECT_WORDS = {'feared': ('frighten its target', 'Fear'),
                         'slowed': ('slow its target', 'Slow'),
                         'poisoned': ('poison its target', 'Poison'),
                         'burning': ('set its target alight', 'Burn'),
                         'bleeding': ('make its target bleed', 'Bleed'),
                         'confused': ('confuse its target', 'Confuse'),
                         'stunned': ('stun its target', 'Stun'),
                         'paralyzed': ('stun its target', 'Stun'),
                         'silenced': ('silence its target', 'Silence'),
                         'charmed': ('charm its target', 'Charm'),
                         'petrifying': ('turn its target to stone', 'Stone'),
                         'cursed': ('curse its target', 'Curse')}

    @staticmethod
    def _rider_label(atk) -> str:
        """An attack's effect by its status's own name ("Mind-Bitten");
        stone that kills says so."""
        from status_effects import EFFECT_INFO
        eff = str(atk.get('effect') or '')
        name = EFFECT_INFO[eff][0] if eff in EFFECT_INFO else eff.replace('_', ' ').title()
        if eff == 'poisoned' and atk.get('venom'):
            import venom as _venom
            return f"{name} ({_venom.attack_note(atk)})"     # "2 a turn for 6 turns"
        return f"{name} (Deadly)" if atk.get('lethal') else name

    @staticmethod
    def _effect_count(eid: str, dur: int) -> bool:
        """A status shows its turns unless it lasts until he acts."""
        from status_effects import UNTIL_ACTED
        return dur > 0 and eid not in UNTIL_ACTED

    @staticmethod
    def _weapon_hit_effect(item):
        """(words, percent, label) for a weapon's own on-hit state, its data's
        ``effects`` block (Boudicca's Spear: 25% to frighten its target), or
        None. Static: the Kit's Special column is read with no game too."""
        fx = getattr(item, 'effects', None) or {}
        st = fx.get('status') if isinstance(fx, dict) else None
        try:
            ch = float(fx.get('effect_chance', 0) or 0) if st else 0.0
        except (TypeError, ValueError):
            ch = 0.0
        if not st or ch <= 0:
            return None
        _nm = _cap(str(st).replace('_', ' '))
        words, label = RenderMixin._HIT_EFFECT_WORDS.get(str(st), (f"leave its target {_nm}", _nm))
        if fx.get('target_words'):
            # Only some take it (the Sceptre: a man or a goblin it strikes).
            words = words.replace('its target', str(fx['target_words']))
        return words, (ch * 100 if ch <= 1 else ch), label

    @staticmethod
    def _off_hand_power_fields(item) -> list:
        """The field each of ``_off_hand_power_lines`` says, in the same
        order, so a kind's own line on that field stands in for it."""
        out = []
        try:
            if float(getattr(item, 'rally_damage_mult', 0) or 0) > 1.0:
                out.append('rally_damage_mult')
        except (TypeError, ValueError):
            pass
        if int(getattr(item, 'fallen_cover_turns', 0) or 0) > 0:
            out.append('fallen_cover_turns')
        return out

    @staticmethod
    def _off_hand_power_lines(item) -> list:
        """What a shield-slot piece does beyond its AC, one plain line each:
        a standard's rally (Joan of Arc's) and the Shield of Ilion's cover."""
        out = []
        try:
            if float(getattr(item, 'rally_damage_mult', 0) or 0) > 1.0:
                out.append("Your pets and allies hit harder while they are in your sight.")
        except (TypeError, ValueError):
            pass
        if int(getattr(item, 'fallen_cover_turns', 0) or 0) > 0:
            out.append("Once a floor, when a blow leaves you at a quarter of your health, "
                       "it covers you: you are Shielded.")
        return out

    def _worn_rival(self, item):
        """The piece worn where ``item`` would go (the same slot), or None:
        the hand's weapon for a weapon, the slot's piece for armour, a
        shield, an amulet or a belt; for a ring, the worn rings when every
        finger is taken (a list), else None (it goes on a free finger)."""
        from items import Weapon, Accessory
        p = self.player
        if isinstance(item, Weapon):
            ranged = getattr(item, 'requires_ammo', None) is not None
            w = p.ranged_weapon if ranged else p.weapon
            return w if w is not item else None
        if isinstance(item, Accessory) and getattr(item, 'slot', '') == 'ring':
            worn = [r for r in p.accessory_slots if r is not None]
            if item in worn or len(worn) < len(p.accessory_slots):
                return None
            return worn
        _slot, occ = self._occupant_for(item) if hasattr(self, '_occupant_for') else ('', None)
        return occ if occ is not item else None

    def _menu_item_detail_lines(self, item, action: str = 'Select') -> list:
        # Phase 1 beautification (2026-10-03): the kit inspector was dropping
        # five cosmetic rows per item that duplicated the name / section
        # header / footer hint. We now trim to: name -> key stats / effects
        # -> one meaningful cue (equipped star, hidden-until-ID note, lore).
        # The Dossier Lore screen (``_lore_item_mechanic_lines`` and the
        # lore_item_card renderer) keeps its expanded view.
        if isinstance(item, self._GoldDropEntry):
            from treasure import weight_text
            _have = getattr(self, 'player_gold', 0)
            return [
                ("Gold", FP.GOLD_BRIGHT, self.font_md),
                (f"You have {_have:,} coins. They weigh {weight_text(_have)}.",
                 FP.BODY_TEXT, self.font_sm),
                ("Coins are heavy: 160 make a pound. Gems carry the same wealth for almost "
                 "no weight.", FP.FADED_TEXT, self.font_sm),
            ]

        idl = self._menu_item_level(item)
        display = self._display_name(item)
        lines = [(display, FP.GOLD_BRIGHT, self.font_md)]

        if getattr(item, 'item_class', '') == 'treasure':
            # Known by sight (no identify question); its worth is known
            # exactly once a trader has valued the kind (treasure.py).
            import treasure as _tr
            n = max(1, int(getattr(item, 'count', 1) or 1))
            lines += [
                (_tr.kind_label(item), FP.GOLD_BRIGHT, self.font_sm),
                (_tr.value_text(self.player, item), FP.GOLD_PALE, self.font_sm),
                (f"Weight: {getattr(item, 'weight', 0):g}" + (" each" if n > 1 else ""),
                 FP.FADED_TEXT, self.font_sm),
                ("Treasure you carry when the run ends counts toward your score. "
                 "Traders buy it and take it as payment.", FP.FADED_TEXT, self.font_sm),
            ]
            if getattr(item, 'lore', ''):
                lines += [("Lore", FP.GOLD_BRIGHT, self.font_sm), (item.lore, FP.BODY_TEXT, self.font_sm)]
            return lines

        # One-line equipped marker is useful at a glance (per Phase 1 brief).
        if self._menu_item_is_equipped(item):
            lines.append(("Equipped", FP.SUCCESS_TEXT, self.font_sm))
        # A smith's work (silvering, an inlay, a lining: smithing.py). The hero
        # paid for it and watched it done, so it shows identified or not.
        import smithing as _smithing
        for _work in _smithing.work_lines(item):
            lines.append((_work, FP.CYAN_ACCENT, self.font_sm))
        # A coating, a two-hander's parry, a named counter, what a flask does
        # (the arsenal's tools: all seen, so shown identified or not). Once
        # known, What It Does says the ones it holds; they are not said twice.
        _said_below = set(self._item_power_lines(item)) if idl >= 3 else set()
        for _al in self._arsenal_card_lines(item):
            if _al not in _said_below:
                lines.append((_al, FP.CYAN_ACCENT, self.font_sm))

        if hasattr(item, 'identified') and idl < 3:
            # ``_display_name`` already shows either the true name or the
            # pure appearance string, so a dedicated Appearance row is
            # redundant. Likewise ``Type: {cls}`` repeats the section header
            # icon, and ``Next action`` repeats the footer hint. We keep the
            # Weight line (real mechanical info) and ONE "hidden until ID"
            # cue so the player knows mechanics aren't missing — just gated.
            lines += [
                (f"Weight: {getattr(item, 'weight', 0):.1f}", FP.FADED_TEXT, self.font_sm),
                ("Stats, blessing or curse, and lore stay hidden until identified.",
                 FP.WARNING_TEXT, self.font_sm),
            ]
            return lines

        lines += [
            ("Known properties", FP.GOLD_BRIGHT, self.font_sm),
            (self._menu_item_summary(item), FP.BODY_TEXT, self.font_sm),
            # Label and value bound by no-break spaces, so a narrow pane wraps
            # between the two facts, never inside one ("Weight: / 0.4").
            (f"Blessing: {self._menu_buc_label(item, idl)}    "
             f"Weight: {getattr(item, 'weight', 0):.1f}",
             FP.FADED_TEXT, self.font_sm),
        ]

        # What it does, before anything else and before the lore (Brandon
        # 2026-11-16, the drop screen: "tells me the top level name like
        # 'Life-Grip' but not what that actually does... how do I know if
        # it's worth dropping? I want to see the powers it gives me before
        # the lore").
        powers = self._item_power_lines(item)
        if powers:
            lines.append(("What It Does", FP.GOLD_BRIGHT, self.font_sm))
            for t in powers:
                lines.append((t, FP.CYAN_ACCENT, self.font_sm))
        if isinstance(item, (Armor, Shield, Accessory)) and getattr(item, 'tier_bonuses', None):
            from chain_equip import get_chain_mode, get_chain_subject
            lines += [
                ("Attunement chain", FP.GOLD_BRIGHT, self.font_sm),
                (f"{get_chain_subject(item).title()} {_quiz_mode_phrase(get_chain_mode(item))}; "
                 "your best chain is kept, and you may attune again to climb",
                 FP.BODY_TEXT, self.font_sm),
            ]
            bonuses = getattr(item, 'tier_bonuses', {}) or {}
            for tier in range(1, 6):
                row = bonuses.get(str(tier), bonuses.get(tier, {})) or {}
                if not row:
                    continue
                labels = [self._menu_bonus_label(k, v) for k, v in row.items()]
                lines.append((f"T{tier}: " + "; ".join(labels), FP.SUCCESS_TEXT, self.font_sm))

        if isinstance(item, Accessory):
            # (Its effect, stats and the state it lends are in What It Does.)
            if getattr(item, 'use_charged', False):
                lines.append((f"Charges: {getattr(item, 'charges', 0)}/{getattr(item, 'max_charges', 0)}",
                              FP.CYAN_ACCENT, self.font_sm))

        lore = getattr(item, 'lore', '')
        if lore and idl >= 4:
            lines += [("Lore", FP.GOLD_BRIGHT, self.font_sm), (lore, FP.BODY_TEXT, self.font_sm)]
        elif lore:
            lines += [("Lore", FP.GOLD_BRIGHT, self.font_sm),
                      ("Identify this item to read its lore.", FP.FADED_TEXT, self.font_sm)]

        # ``Next action`` row removed — the panel footer hint ("Enter: Select"
        # etc.) covers controls, so a duplicate row inside the detail pane
        # was pure chrome.
        return lines

    def _ui_pip(self, rect, color):
        """A small round mark at a chip's top-right corner: the cook menu's
        tab it opened on (its reason line carries the same mark)."""
        r = max(3, S(4))
        centre = (rect.right - S(3), rect.y + S(3))
        pygame.draw.circle(self.screen, KT.VOID, centre, r + 1)
        pygame.draw.circle(self.screen, color, centre, r)

    def _draw_action_tabs(self, tabs, active_tab: int, counts, x: int, y: int, w: int,
                          marked=None) -> int:
        """Draw an action-menu tab strip. Phase 2 beautification (2026-10-04):
        when the full strip is wider than the container, scroll the visible
        window so the active tab is kept inside it. Arrow glyphs
        (``◀`` / ``▶``) at the edges flag hidden tabs. Keeps the tab-strip
        legible on narrow panels (cook / eat / equip menus) and in menus
        with many tabs. ``marked``: {tab index: colour} of tabs that carry a
        pip (``_ui_pip``). Leaves ``self._tab_strip_end_x``, the x where the
        drawn strip ends."""
        if not tabs:
            return y
        if kit_on('chip'):
            return self._draw_action_tabs_kit(tabs, active_tab, counts, x, y, w, marked)
        from text_layout import tab_strip_window
        tab_font = get_font('small', 14)
        gap = S(6)
        ARROW_W = S(18)
        TAB_H = S(25)

        # Pre-measure every tab's full width so the window helper can pick
        # a stable visible slice.
        widths = []
        labels = []
        for i, tab in enumerate(tabs):
            count = counts[i] if counts and i < len(counts) else None
            label = tab[0]
            text = f"{label} ({count})" if count is not None else label
            labels.append(text)
            widths.append(tab_font.size(text)[0] + S(22))

        win = tab_strip_window(widths, active_tab, w, gap=gap, arrow_w=ARROW_W)
        overflow = win['overflow']
        start = win['start']
        end = win['end']

        tx = x
        max_x = x + w
        if win['show_left_arrow']:
            arrow_rect = pygame.Rect(tx, y, ARROW_W, TAB_H)
            pygame.draw.rect(self.screen, FP.MIDNIGHT, arrow_rect, border_radius=4)
            pygame.draw.rect(self.screen, FP.GOLD_DARK, arrow_rect, 1, border_radius=4)
            a_surf = tab_font.render('◀', True, FP.GOLD_BRIGHT)
            self.screen.blit(a_surf, (arrow_rect.centerx - a_surf.get_width() // 2,
                                      arrow_rect.centery - a_surf.get_height() // 2))
            tx += ARROW_W + gap

        reserved_right = ARROW_W + gap if win['show_right_arrow'] else 0
        for i in range(start, end):
            tw = widths[i]
            if tx + tw > max_x - reserved_right:
                break
            rect = pygame.Rect(tx, y, tw, TAB_H)
            active = i == active_tab
            pygame.draw.rect(self.screen, FP.MIDNIGHT_MID if active else FP.MIDNIGHT,
                             rect, border_radius=4)
            pygame.draw.rect(self.screen, FP.GOLD if active else FP.GOLD_DARK,
                             rect, 1, border_radius=4)
            col = FP.GOLD_BRIGHT if active else FP.FADED_TEXT
            self._menu_draw_line(labels[i], tab_font, col,
                                 pygame.Rect(rect.x + S(8), rect.y + S(4), rect.w - 2 * S(8), rect.h))
            if marked and i in marked:
                self._ui_pip(rect, marked[i])
            tx += tw + gap
        self._tab_strip_end_x = max_x if win['show_right_arrow'] else tx - gap

        if win['show_right_arrow']:
            arrow_rect = pygame.Rect(max_x - ARROW_W, y, ARROW_W, TAB_H)
            pygame.draw.rect(self.screen, FP.MIDNIGHT, arrow_rect, border_radius=4)
            pygame.draw.rect(self.screen, FP.GOLD_DARK, arrow_rect, 1, border_radius=4)
            a_surf = tab_font.render('▶', True, FP.GOLD_BRIGHT)
            self.screen.blit(a_surf, (arrow_rect.centerx - a_surf.get_width() // 2,
                                      arrow_rect.centery - a_surf.get_height() // 2))

        _ = overflow  # unused but documented via win['overflow']
        return y + S(32)

    def _draw_action_tabs_kit(self, tabs, active_tab, counts, x, y, w, marked=None) -> int:
        """The tab strip in the kit: ``chip`` / ``chip_active`` pieces,
        scrolled so the active tab is always visible (``tab_strip_window``)."""
        from text_layout import tab_strip_window
        f_on = get_font('body', 16, bold=True)
        gap = S(8)
        ARROW_W = S(24)
        TAB_H = S(30)
        labels, widths = [], []
        for i, tab in enumerate(tabs):
            count = counts[i] if counts and i < len(counts) else None
            text = f"{tab[0]} ({count})" if count is not None else tab[0]
            labels.append(text)
            widths.append(f_on.size(text)[0] + S(26))
        win = tab_strip_window(widths, active_tab, w, gap=gap, arrow_w=ARROW_W)
        arrow_f = get_font('symbol', 14)

        def arrow(rect, glyph):
            ui_theme.draw_piece(self.screen, 'chip', rect)
            a = arrow_f.render(glyph, True, KT.TEXT_HEAD)
            self.screen.blit(a, (rect.centerx - a.get_width() // 2,
                                 rect.centery - a.get_height() // 2))

        tx, max_x = x, x + w
        if win['show_left_arrow']:
            arrow(pygame.Rect(tx, y, ARROW_W, TAB_H), '\u25c0')
            tx += ARROW_W + gap
        reserved_right = ARROW_W + gap if win['show_right_arrow'] else 0
        for i in range(win['start'], win['end']):
            tw = widths[i]
            if tx + tw > max_x - reserved_right:
                break
            self._ui_chip(pygame.Rect(tx, y, tw, TAB_H), labels[i],
                          active=(i == active_tab), color=FP.GOLD)
            if marked and i in marked:
                self._ui_pip(pygame.Rect(tx, y, tw, TAB_H), marked[i])
            tx += tw + gap
        self._tab_strip_end_x = max_x if win['show_right_arrow'] else tx - gap
        if win['show_right_arrow']:
            arrow(pygame.Rect(max_x - ARROW_W, y, ARROW_W, TAB_H), '\u25b6')
        return y + TAB_H + S(12)

    def _menu_name_sizes(self, entries, text_w):
        """(sizes, name_lines) for a list's rows: ONE name size for every row
        (the largest of 20 / 18 / 16 px at which every name fits), so rows
        never mix sizes; names that do not fit even at 16 px wrap onto a
        second line (name_lines 2) instead of being cut."""
        names = [display_text(str(e.get('name', ''))) for e in entries]
        for size in (20, 18, 16):
            f = get_font('body', size)
            if all(f.size(n)[0] <= text_w for n in names):
                return (size,), 1
        return (16,), 2

    def _menu_row_text_w(self, row_w, entries):
        """Width left for a row's name and detail (see ``_menu_row_kit``)."""
        if any(e.get('key') for e in entries):
            w = row_w - S(9) - S(30) - S(10)
        else:
            w = row_w - S(10)            # no key badges (the shop): no badge slot
        if any(e.get('icon') for e in entries):
            w -= self.MENU_ICON_SIZE + S(18)
        bf = get_font('body', 16, bold=True)
        badges = [bf.size(str(e.get('badge')))[0] + S(28) for e in entries if e.get('badge')]
        if badges:
            w -= max(badges) + S(10)
        return w - S(12)

    def _menu_row_own_w(self, row_w, entry):
        """The text width of this one row, as ``_menu_row_kit`` draws it."""
        w = row_w - (S(9) + S(30) + S(10) if entry.get('key') else S(10))
        if entry.get('icon'):
            w -= self.MENU_ICON_SIZE + S(8) + S(10)
        if entry.get('badge'):
            w -= get_font('body', 16, bold=True).size(str(entry['badge']))[0] + S(18) + S(10)
        return w - S(12)

    def _menu_row_kit(self, rect, entry, *, selected, name_font, detail_font,
                      key_font, two_line=True, detail_lines=1, name_sizes=(20, 18, 16),
                      name_lines=1):
        """One option row of a menu in the kit: row art, key badge, the
        item's art on a dark well, name + detail, and a tag chip. The
        detail wraps onto up to ``detail_lines`` lines (word by word, never
        cut mid-word); the caller sizes the row for them."""
        self._ui_row(rect, selected)
        bg = KT.SELECTED if selected else KT.RAISED
        key = entry.get('key', '')
        ks = S(30)
        key_rect = pygame.Rect(rect.x + S(9), rect.centery - ks // 2, ks, ks)
        if key:
            draw_key_badge(self.screen, key_rect, key, key_font,
                           color=entry.get('key_color'))
            tx = key_rect.right + S(10)
        else:
            tx = rect.x + S(10)          # no key (the shop): no empty badge slot
        icon = entry.get('icon')
        if icon:
            isz = self.MENU_ICON_SIZE
            well = pygame.Rect(tx, rect.centery - isz // 2 - S(4), isz + S(8), isz + S(8))
            self._ui_well(well)
            self._draw_menu_icon(icon, well.x + S(4), well.y + S(4))
            tx = well.right + S(10)
        badge = entry.get('badge', '')
        badge_w = 0
        if badge:
            bf = get_font('body', 16, bold=True)
            label = str(badge)
            badge_w = bf.size(label)[0] + S(18)
            brect = pygame.Rect(rect.right - badge_w - S(10), rect.centery - S(13),
                                badge_w, S(26))
            ui_theme.draw_piece(self.screen, 'chip', brect)
            col = readable(entry.get('badge_color', FP.FADED_TEXT), KT.RAISED)
            bs = bf.render(label, True, col)
            self.screen.blit(bs, (brect.centerx - bs.get_width() // 2,
                                  brect.centery - bs.get_height() // 2))
        text_w = self._menu_row_own_w(rect.w, entry)
        name_col = readable(entry.get('name_color', FP.BODY_TEXT), bg)
        # One name size for the whole list (the caller's ``name_sizes``); a
        # name that still does not fit wraps onto ``name_lines`` lines.
        name_text = display_text(str(entry.get('name', '')))
        name_font, _fitted = self._fit_line(name_text, text_w, name_sizes)
        nlines = [_fitted]
        if name_font.size(name_text)[0] > text_w and name_lines > 1:
            nlines = (self._wrap_text(name_text, name_font, text_w) or [''])[:name_lines]
        detail = display_text(str(entry.get('detail', '') or ''))
        if two_line and detail:
            dlines = self._wrap_text(detail, detail_font, text_w) or ['']
            if len(dlines) > detail_lines:
                dlines = dlines[:detail_lines]
                dlines[-1] = fit_text(dlines[-1] + ' \u2026', detail_font, text_w)
            nh, dh = name_font.get_height(), detail_font.get_height() + S(1)
            ty = rect.centery - (nh * len(nlines) + S(3) + dh * len(dlines)) // 2
            for nl in nlines:
                self._menu_draw_line(nl, name_font, name_col,
                                     pygame.Rect(tx, ty, text_w, nh + S(2)))
                ty += nh
            ty -= nh
            dcol = readable(entry.get('detail_color', FP.FADED_TEXT), bg)
            for i, dl in enumerate(dlines):
                self._menu_draw_line(dl, detail_font, dcol,
                                     pygame.Rect(tx, ty + nh + S(3) + i * dh, text_w, dh + S(1)))
        else:
            nh = name_font.get_height()
            ty = rect.centery - nh * len(nlines) // 2
            for nl in nlines:
                self._menu_draw_line(nl, name_font, name_col,
                                     pygame.Rect(tx, ty, text_w, nh + S(2)))
                ty += nh

    def _decision_split(self, content_w, gap, detail_share=None):
        """(list_w, detail_w) of a decision menu. ``detail_share``: the
        detail pane's share of the width, for a menu whose card is the
        point and whose list is short (the pet panel and its picture)."""
        if detail_share:
            detail_w = int(content_w * detail_share)
            return content_w - detail_w - gap, detail_w
        list_w = max(S(500), min(S(700), int(content_w * 0.58)))
        detail_w = content_w - list_w - gap
        if detail_w < S(390):
            detail_w = max(S(340), int(content_w * 0.44))
            list_w = content_w - detail_w - gap
        return list_w, detail_w

    def _menu_draw_portrait(self, entry, rect):
        """The head of a detail pane whose entry has a picture (the pet
        panel, round 3 Q16: "show the pet, just like bestiary and item
        lore"): ``entry['plate']``, a lore_art (kind, id), drawn as the lore
        pages draw theirs (lore_art.plate in its framed well, the largest
        whole enlargement that leaves the rest of the card room), with
        ``entry['plate_lines']`` beside it. Returns the rect left below for
        ``entry['details']``. A subject with no art has no picture (the
        Bestiary's rule: never a letter glyph); its lines then head the
        pane at full width."""
        head = entry.get('plate_lines') or []
        ref = entry.get('plate')
        if not head and not ref:
            return rect
        # The caller's "more" cue is for the card's own lines below: drawing
        # the head must not use it up (_menu_draw_text_block clears it).
        cue = getattr(self, '_menu_more_cue', None)
        try:
            return self._menu_portrait_head(entry, head, ref, rect)
        finally:
            self._menu_more_cue = cue

    def _menu_portrait_head(self, entry, head, ref, rect):
        font = self.font_sm
        pad = S(self._LORE_PLATE_PAD)
        gap = S(12)
        rest_h = self._menu_block_height(entry.get('details') or [], rect.w, FP.BODY_TEXT, font)
        surf, beside_w, head_h = None, rect.w, 0
        if ref:
            for want in (192, 128, 64):
                cand = lore_art.plate(ref[0], ref[1], min(S(want), rect.w // 2))
                if cand is None:
                    break
                bw = rect.w - cand.get_width() - 2 * pad - gap
                hh = self._menu_block_height(head, bw, FP.BODY_TEXT, font)
                surf, beside_w, head_h = cand, bw, hh
                if max(cand.get_height() + 2 * pad, hh) + gap + rest_h <= rect.h:
                    break
        if surf is None:
            used = self._menu_draw_text_block(head, pygame.Rect(rect.x, rect.y, rect.w, rect.h),
                                              default_font=font) - rect.y
            top = rect.y + used + S(4)
            return pygame.Rect(rect.x, top, rect.w, max(0, rect.bottom - top))
        well = pygame.Rect(rect.x, rect.y, surf.get_width() + 2 * pad, surf.get_height() + 2 * pad)
        self._draw_plate_well(surf, well)
        self._menu_draw_text_block(head, pygame.Rect(well.right + gap, rect.y, beside_w, rect.h),
                                   default_font=font)
        top = rect.y + max(well.h, head_h) + gap
        return pygame.Rect(rect.x, top, rect.w, max(0, rect.bottom - top))

    def _menu_list_footer_h(self, lines, width) -> int:
        """Height a list pane keeps under its rows for ``lines`` (0: none)."""
        if not lines:
            return 0
        return self._menu_block_height(lines, width, FP.BODY_TEXT, self.font_sm) + S(16)

    def _draw_decision_menu_kit(self, *, title, entries, selected, hint, border,
                                tabs, active_tab, tab_counts, scroll_attr,
                                detail_share=None, list_footer=None):
        """``_draw_decision_menu`` in the Midnight Codex kit."""
        draw_overlay(self.screen, 190)
        bw = min(S(1240), _modal_budget_w() - S(32))
        bh = min(S(720), layout.WINDOW_H - S(32))
        panel = pygame.Rect(_centre_x(bw), _centre_y(bh), bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border)
        body_top = self._ui_header(panel, title, border_color=border)
        b = panel_band('panel', panel)
        side = b + S(14)
        content_x = panel.x + side
        content_w = panel.w - 2 * side
        content_y = self._draw_action_tabs(tabs, active_tab, tab_counts,
                                           content_x, body_top, content_w)
        _div, _keys, body_bottom = self._ui_footer_metrics(panel)
        body_h = body_bottom - content_y

        gap = S(12)
        list_w, detail_w = self._decision_split(content_w, gap, detail_share)
        list_rect = pygame.Rect(content_x, content_y, list_w, body_h)
        detail_rect = pygame.Rect(list_rect.right + gap, content_y, detail_w, body_h)
        list_body = self._ui_subpanel(list_rect, "Choices", border_color=border)
        detail_body = self._ui_subpanel(detail_rect, "Detail", border_color=border)
        list_body = pygame.Rect(list_rect.x + S(8), list_body.y - S(4),
                                list_rect.w - 2 * S(8), list_rect.bottom - list_body.y - S(4))

        total = len(entries)
        selected = max(0, min(selected, max(0, total - 1)))
        if scroll_attr:
            setattr(self, scroll_attr, selected)
        foot_h = self._menu_list_footer_h(list_footer, list_body.w - S(8))
        rows_h = max(S(62), list_body.h - foot_h)

        def _measure(width):
            sizes, lines = self._menu_name_sizes(entries, self._menu_row_text_w(width, entries))
            rh = S(62) + (get_font('body', 16).get_height() if lines > 1 else 0)
            th = S(24) if total * rh > rows_h else 0
            return sizes, lines, rh, max(1, (rows_h - th) // rh)

        row_w = list_body.w
        name_sizes, name_lines, row_h, visible = _measure(row_w)
        if total > visible:
            # A long list gives up a strip at the right for a scroll bar, so
            # it shows there is more above or below (the feed list seemed to
            # stop at its eighth item, 2026-10-18); names are fitted to the
            # narrower rows.
            row_w = list_body.w - S(12)
            name_sizes, name_lines, row_h, visible = _measure(row_w)
        scroll = 0
        if total > visible:
            scroll = max(0, min(selected - visible + 1 if selected >= visible else 0,
                                max(0, total - visible)))
        name_font, detail_font = self.font_sm, get_font('body', 16)
        key_font = get_font('body', 18, bold=True)
        for row_i, entry in enumerate(entries[scroll:scroll + visible], start=scroll):
            ry = list_body.y + (row_i - scroll) * row_h
            self._menu_row_kit(pygame.Rect(list_body.x, ry, row_w, row_h - S(6)),
                               entry, selected=(row_i == selected),
                               name_font=name_font, detail_font=detail_font,
                               key_font=key_font, name_sizes=name_sizes,
                               name_lines=name_lines)
        if total > visible:
            tag = f"{scroll + 1}-{min(scroll + visible, total)} of {total}"
            ts = get_font('body', 16).render(tag, True, KT.TEXT_DIM)
            self.screen.blit(ts, (list_rect.right - ts.get_width() - S(12),
                                  list_rect.bottom - ts.get_height() - S(6)))
            bar = pygame.Rect(list_body.x + row_w, list_body.y,
                              S(12), visible * row_h - S(6))
            self._ui_scrollbar(bar, scroll, total, visible, color=border)
        if foot_h:
            # Under the rows: what the selected choice can do (the pet
            # panel's actions), clear of the "1-3 of 5" tag.
            fy = list_body.y + min(total, visible) * row_h + S(6)
            self._menu_draw_text_block(list_footer, pygame.Rect(
                list_body.x + S(4), fy, list_body.w - S(8), foot_h), default_font=self.font_sm)

        detail_body = pygame.Rect(detail_body.x + S(2), detail_body.y,
                                  detail_body.w - S(4), detail_body.h)
        if entries:
            detail_lines = entries[selected].get('details') or []
            detail_body = self._menu_draw_portrait(entries[selected], detail_body)
            self._menu_draw_text_block(detail_lines, detail_body, default_font=self.font_sm)
        else:
            self._menu_draw_text_block(
                [("Nothing available.", FP.FADED_TEXT, self.font_sm)],
                detail_body, default_font=self.font_sm)
        self._ui_footer(panel, hint)

    def _draw_decision_menu(self, *, title: str, entries: list,
                                      selected: int, context_lines: list,
                                      hint: str, border_color=None, tabs=None,
                                      active_tab: int = 0, tab_counts=None,
                                      scroll_attr: str | None = None,
                                      detail_share: float | None = None,
                                      list_footer: list | None = None):
        """Large decision menu (list on the left, detail pane on the right).

        Kept under the original helper name so existing menu call sites stay
        stable. The layout is now a wide choices list plus an inspector pane;
        standing run context stays in the HUD instead of consuming menu width.
        An entry with a ``plate`` heads its detail pane with that picture
        (``_menu_draw_portrait``); ``detail_share`` widens the pane for it.
        ``list_footer``: lines drawn in the list pane under its rows (the
        pet panel's actions for the companion chosen).
        """
        border = border_color or FP.GOLD
        if kit_on():
            return self._draw_decision_menu_kit(
                title=title, entries=entries, selected=selected, hint=hint,
                border=border, tabs=tabs, active_tab=active_tab,
                tab_counts=tab_counts, scroll_attr=scroll_attr,
                detail_share=detail_share, list_footer=list_footer)
        draw_overlay(self.screen, 190)
        # Caps grow with the UI scale; the width budget is the play area
        # left of the right rail; the panel centres on the window.
        bw = min(S(1240), _modal_budget_w() - S(32))
        bh = min(S(720), layout.WINDOW_H - S(32))
        bx = _centre_x(bw)
        by = _centre_y(bh)
        draw_dark_panel(self.screen, (bx, by, bw, bh), border_color=border)
        draw_header_bar(self.screen, (bx, by, bw, S(44)), text=title,
                        font=self.font_lg, text_color=FP.GOLD_BRIGHT,
                        frame=((bx, by, bw, bh), border))

        content_x = bx + S(16)
        content_y = by + S(56)
        content_w = bw - 2 * S(16)
        content_y = self._draw_action_tabs(tabs, active_tab, tab_counts,
                                           content_x, content_y, content_w)
        footer_h = S(32)
        body_h = by + bh - footer_h - content_y - S(10)

        gap = S(12)
        list_w, detail_w = self._decision_split(content_w, gap, detail_share)

        list_rect = pygame.Rect(content_x, content_y, list_w, body_h)
        detail_rect = pygame.Rect(list_rect.right + gap, content_y, detail_w, body_h)

        for rect, label in ((list_rect, "CHOICES"), (detail_rect, "DETAIL")):
            pygame.draw.rect(self.screen, FP.MIDNIGHT, rect, border_radius=6)
            pygame.draw.rect(self.screen, border, rect, 1, border_radius=6)
            pygame.draw.rect(self.screen, FP.MIDNIGHT_MID,
                             (rect.x + 1, rect.y + 1, rect.w - 2, S(30)),
                             border_radius=6)
            head = get_font('small', 14).render(label, True, FP.GOLD_BRIGHT)
            self.screen.blit(head, (rect.centerx - head.get_width() // 2, rect.y + S(8)))

        total = len(entries)
        selected = max(0, min(selected, max(0, total - 1)))
        if scroll_attr:
            setattr(self, scroll_attr, selected)
        row_h = S(64)
        list_body = pygame.Rect(list_rect.x + S(10), list_rect.y + S(42),
                                list_rect.w - 2 * S(10), list_rect.h - S(54))
        foot_h = self._menu_list_footer_h(list_footer, list_body.w - S(8))
        visible = max(1, (list_body.h - foot_h) // row_h)
        scroll = 0
        if total > visible:
            scroll = max(0, min(selected - visible + 1 if selected >= visible else 0,
                                max(0, total - visible)))
        # A long list gives up a strip at the right for a scroll bar.
        row_w = list_body.w - (S(12) if total > visible else 0)
        for row_i, entry in enumerate(entries[scroll:scroll + visible], start=scroll):
            ry = list_body.y + (row_i - scroll) * row_h
            row_rect = pygame.Rect(list_body.x, ry, row_w, row_h - S(6))
            is_sel = row_i == selected
            pygame.draw.rect(self.screen, (34, 43, 84) if is_sel else
                             (18, 22, 40) if row_i % 2 == 0 else (12, 15, 28),
                             row_rect, border_radius=6)
            pygame.draw.rect(self.screen, border if is_sel else FP.GOLD_DARK,
                             row_rect, 1, border_radius=6)
            key = entry.get('key', '')
            key_rect = pygame.Rect(row_rect.x + S(8), row_rect.y + S(9), S(32), S(32))
            pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, key_rect, border_radius=4)
            pygame.draw.rect(self.screen, FP.GOLD if key else FP.GOLD_DARK,
                             key_rect, 1, border_radius=4)
            if key:
                ks = self.font_sm.render(key, True, FP.GOLD_BRIGHT)
                self.screen.blit(ks, (key_rect.centerx - ks.get_width() // 2,
                                      key_rect.centery - ks.get_height() // 2))
            icon = entry.get('icon')
            tx = key_rect.right + S(8)
            if icon:
                self._draw_menu_icon(icon, tx, row_rect.y + S(9))
                tx += self.MENU_ICON_SIZE + S(8)
            badge = entry.get('badge', '')
            badge_w = 0
            if badge:
                bs = self.font_sm.render(str(badge), True, entry.get('badge_color', FP.FADED_TEXT))
                badge_w = bs.get_width() + S(18)
                brect = pygame.Rect(row_rect.right - badge_w - S(8), row_rect.y + S(14),
                                    badge_w, S(26))
                pygame.draw.rect(self.screen, FP.MIDNIGHT, brect, border_radius=4)
                pygame.draw.rect(self.screen, entry.get('badge_color', border),
                                 brect, 1, border_radius=4)
                self.screen.blit(bs, (brect.centerx - bs.get_width() // 2,
                                      brect.centery - bs.get_height() // 2))
            text_w = row_rect.right - tx - badge_w - S(16)
            self._menu_draw_line(entry.get('name', ''), self.font_sm,
                                 entry.get('name_color', FP.BODY_TEXT),
                                 pygame.Rect(tx, row_rect.y + S(8), text_w, S(22)))
            detail = entry.get('detail', '')
            if detail:
                self._menu_draw_line(detail, get_font('small', 14),
                                     entry.get('detail_color', FP.FADED_TEXT),
                                     pygame.Rect(tx, row_rect.y + S(34), text_w, S(20)))

        if total > visible:
            tag = f"{scroll + 1}-{min(scroll + visible, total)} of {total}"
            ts = get_font('small', 14).render(tag, True, FP.FADED_TEXT)
            self.screen.blit(ts, (list_rect.right - ts.get_width() - S(12),
                                  list_rect.bottom - S(22)))
            self._ui_scrollbar(pygame.Rect(list_body.x + row_w, list_body.y, S(12),
                                           visible * row_h - S(6)),
                               scroll, total, visible, color=border)
        if foot_h:
            fy = list_body.y + min(total, visible) * row_h + S(6)
            self._menu_draw_text_block(list_footer, pygame.Rect(
                list_body.x + S(4), fy, list_body.w - S(8), foot_h), default_font=self.font_sm)

        detail_body = pygame.Rect(detail_rect.x + S(14), detail_rect.y + S(42),
                                  detail_rect.w - 2 * S(14), detail_rect.h - S(58))
        if entries:
            detail_lines = entries[selected].get('details') or []
            detail_body = self._menu_draw_portrait(entries[selected], detail_body)
            self._menu_draw_text_block(detail_lines, detail_body, default_font=self.font_sm)
        else:
            self._menu_draw_text_block(
                [("Nothing available.", FP.FADED_TEXT, self.font_sm)],
                detail_body, default_font=self.font_sm)

        draw_divider(self.screen, bx + S(16), by + bh - footer_h - S(4), bw - 2 * S(16))
        hs = self.font_sm.render(hint, True, FP.HINT_TEXT)
        self.screen.blit(hs, (bx + (bw - hs.get_width()) // 2, by + bh - footer_h + S(4)))

    # The quick picker's row and pitch (UI-scale-1 px): one line per entry.
    _PICKER_ROW_H = 34
    _PICKER_PITCH = 37

    def _draw_fast_picker(self, *, title: str, entries: list,
                          selected: int, hint, border_color=None,
                          subtitle: str = '', tabs=None,
                          active_tab: int = 0, tab_counts=None):
        """The quick picker (Cast, Zap, Quaff, Eat, Throw, Coat, Active Powers,
        the pet specials): ONE line per entry on the left, the highlighted
        entry's detail in a pane on the right (2026-11-27 play-test: the old
        two-column cards held eight entries a page, each three lines tall, so
        a spellbook of thirty was four pages to leaf through).

        A row is the kit's row art with the entry's key badge, its art (item
        art is the item), its name, any short ``cols`` (the spell menu's
        reach and tier) and its tag chip; nothing wraps. The pane says the
        rest: the entry's ``details`` lines if it has them, else its
        ``full_detail`` / ``detail`` cut at each " | " (picker_rows). An entry
        with a ``group`` gets a header row where its group begins (the spell
        menu's Attack, Hinder...); headers are drawn, never chosen.

        The panel is centred on the window over the full dim, with the same
        plaque, divider and key-hint footer as every kit menu. Its height is
        laid out top-down from the numbers the draw uses, and it stays put as
        the selection moves: the pane is sized for the longest detail in the
        list. The list scrolls a row at a time ("9-24 of 30" in the footer,
        a scroll bar beside the rows). Without the art kit the same layout is
        drawn with the procedural pieces."""
        import picker_rows as _pr
        border = border_color or FP.ARCANE_BRIGHT
        kit = kit_on()
        draw_overlay(self.screen, 190)
        bw = min(S(1100), layout.WINDOW_W - S(48))
        selected = max(0, min(selected, max(0, len(entries) - 1)))
        b = panel_band('panel', pygame.Rect(0, 0, bw, S(400)))
        side = b + S(14)
        gap = S(14)
        inner_w = bw - 2 * side
        list_w = max(S(340), int(inner_w * 0.56))
        detail_w = inner_w - list_w - gap
        pitch, row_h = S(self._PICKER_PITCH), S(self._PICKER_ROW_H)
        rows = _pr.display_rows(entries)

        # -- Header: the plaque, the subtitle beside it or on its own line.
        head_h = S(44)
        hf = get_font('heading', 24, bold=True)
        title_w = hf.size(display_title(title))[0]
        sub_s = None
        sub_beside = False
        if subtitle:
            sub_s = get_font('body', 16).render(
                subtitle, True, KT.TEXT_DIM if kit else FP.FADED_TEXT)
            sub_beside = (bw - 2 * b) // 2 - title_w // 2 > sub_s.get_width() + S(58)
        tabs_h = S(42) if tabs else 0       # what ``_draw_action_tabs_kit`` advances
        if kit and ui_theme.has('header'):
            top_to_body = b + head_h + S(12) - S(2)
        else:
            top_to_body = head_h + S(22) - S(2)
        if sub_s is not None and not sub_beside:
            top_to_body += sub_s.get_height()
        top_to_body += tabs_h
        if kit:
            below = S(12) + divider_reach() + S(16) + key_hints_height() + S(8) + b
        else:
            below = S(60)

        # -- The pane: sized for the longest detail, so it never jumps.
        pane_text_w = detail_w - 2 * S(12) - S(4)
        detail_font = get_font('body', 18)
        pane_need = S(42) + S(12) + max(
            [self._picker_detail_height(e, pane_text_w, detail_font) for e in entries] or [0])

        max_body = layout.WINDOW_H - S(40) - top_to_body - below
        want = max(len(rows) * pitch, pane_need, 4 * pitch)
        body_h = max(pitch, min(want, max_body))
        visible = max(1, body_h // pitch)
        body_h = max(body_h, visible * pitch)
        bh = top_to_body + body_h + below

        tops = self.__dict__.setdefault('_picker_tops', {})
        top = _pr.window(rows, selected, visible, tops.get(title, 0))
        tops[title] = top

        bx = _centre_x(bw)
        by = _centre_y(bh)
        panel = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border)
        y = self._ui_header(panel, title, border_color=border, h=44, font=hf,
                            right_reserve=0)
        hr = header_rect(panel, head_h)
        if sub_s is not None:
            if sub_beside:
                # At the plaque's right end, clear of its scroll-roll.
                self.screen.blit(sub_s, (hr.right - S(48) - sub_s.get_width(),
                                         hr.y + (hr.h - S(4) - sub_s.get_height()) // 2))
            else:
                self.screen.blit(sub_s, (panel.centerx - sub_s.get_width() // 2, y - S(4)))
                y += sub_s.get_height()
        y -= S(2)
        if tabs:
            y = self._draw_action_tabs(tabs, active_tab, tab_counts, bx + side, y,
                                       bw - 2 * side)
        body_top = y

        # -- The list.
        scroll_bar = len(rows) > visible
        list_rect = pygame.Rect(bx + side, body_top, list_w, visible * pitch)
        row_w = list_w - (S(14) if scroll_bar else 0)
        shown = rows[top:top + visible]
        key_font = get_font('body', 16, bold=True)
        name_font = get_font('body', 18)
        col_font = get_font('body', 16)
        widths = self._picker_col_widths(entries, col_font)
        badge_font = get_font('body', 16, bold=True)
        badge_w = max([badge_font.size(str(e.get('badge')))[0] + S(18)
                       for e in entries if e.get('badge')] or [0])
        for k, (kind, val) in enumerate(shown):
            rect = pygame.Rect(list_rect.x, list_rect.y + k * pitch, row_w, row_h)
            if kind == 'group':
                self._picker_group_row(rect, str(val))
                continue
            self._picker_row(rect, entries[val], selected=(val == selected),
                             key_font=key_font, name_font=name_font, col_font=col_font,
                             col_widths=widths, badge_font=badge_font, badge_w=badge_w)
        if scroll_bar:
            self._ui_scrollbar(pygame.Rect(list_rect.x + row_w, list_rect.y, S(14),
                                           visible * pitch - (pitch - row_h)),
                               top, len(rows), visible, color=border)

        # -- The pane.
        detail_rect = pygame.Rect(list_rect.right + gap, body_top, detail_w, body_h)
        pane = self._ui_subpanel(detail_rect, "Detail", border_color=border)
        if entries:
            self._picker_pane(pane, entries[selected], detail_font)

        # -- The footer: divider, "9-24 of 30", the key hints.
        div_y, keys, _bottom = self._ui_footer_metrics(panel)
        tag_w = 0
        shown_entries = [v for kind, v in shown if kind == 'entry']
        tag = ''
        if len(rows) > visible and shown_entries:
            tag = f"{shown_entries[0] + 1}-{shown_entries[-1] + 1} of {len(entries)}"
        if kit:
            draw_divider(self.screen, bx + b + S(28), div_y, bw - 2 * (b + S(28)))
            if tag:
                ts = get_font('body', 16).render(tag, True, KT.TEXT_DIM)
                self.screen.blit(ts, (keys.x, keys.centery - ts.get_height() // 2))
                tag_w = ts.get_width() + S(16)
            draw_key_hints(self.screen, keys.inflate(-2 * tag_w, 0), hint)
        else:
            self._ui_footer(panel, hint)
            if tag:
                ts = get_font('small', 14).render(tag, True, FP.FADED_TEXT)
                self.screen.blit(ts, (bx + S(20), keys.y))

    @staticmethod
    def _picker_cell(cell, default_color):
        """(text, colour) of a short column's cell: a string, or a
        (text, colour) pair for a cell with a colour of its own."""
        if isinstance(cell, tuple):
            return str(cell[0] or ''), (cell[1] if len(cell) > 1 and cell[1] else default_color)
        return str(cell or ''), default_color

    def _picker_col_widths(self, entries, font) -> list:
        """Each short column's width: its widest cell in the list."""
        widths: list = []
        for e in entries:
            for i, cell in enumerate(e.get('cols') or ()):
                c, _col = self._picker_cell(cell, None)
                w = font.size(c)[0] if c else 0
                if i >= len(widths):
                    widths.append(w)
                else:
                    widths[i] = max(widths[i], w)
        return widths

    def _picker_group_row(self, rect, label) -> None:
        """A group's header row: its name in the heading face, a rule after."""
        f = get_font('heading', 17, bold=True)
        col = KT.TEXT_HEAD if kit_on() else FP.GOLD_BRIGHT
        ts = f.render(display_title(label), True, col)
        ty = rect.centery - ts.get_height() // 2 + S(2)
        self.screen.blit(ts, (rect.x + S(6), ty))
        lx = rect.x + S(6) + ts.get_width() + S(12)
        if lx < rect.right - S(6):
            pygame.draw.line(self.screen, KT.LINE if kit_on() else FP.GOLD_DARK,
                             (lx, rect.centery + S(2)), (rect.right - S(6), rect.centery + S(2)))

    def _picker_row(self, rect, entry, *, selected, key_font, name_font, col_font,
                    col_widths, badge_font, badge_w) -> None:
        """One entry's line: row art, key badge, art, name, short columns, tag."""
        self._ui_row(rect, selected, fill=(40, 44, 82) if selected else FP.MIDNIGHT,
                     border=FP.GOLD if selected else FP.GOLD_DARK)
        bg = KT.SELECTED if selected else KT.RAISED
        x = rect.x + S(6)
        key = entry.get('key', '')
        if key:
            ks = S(26)
            draw_key_badge(self.screen, (x, rect.centery - ks // 2, ks, ks), key, key_font,
                           color=entry.get('key_color'))
            x += ks + S(8)
        icon = entry.get('icon')
        if icon is not None:
            isz = self.MENU_ICON_SIZE
            self._draw_menu_icon(icon, x, rect.centery - isz // 2)
            x += isz + S(8)
        right = rect.right - S(8)
        badge = entry.get('badge', '')
        if badge_w:
            if badge:
                label = str(badge)
                w = badge_font.size(label)[0] + S(18)
                brect = pygame.Rect(right - w, rect.centery - S(12), w, S(24))
                if not ui_theme.draw_piece(self.screen, 'chip', brect):
                    pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, brect, border_radius=4)
                    pygame.draw.rect(self.screen, entry.get('badge_color', FP.GOLD_DARK),
                                     brect, 1, border_radius=4)
                c = self._ui_row_text(entry.get('badge_color', FP.FADED_TEXT), selected)
                bs = badge_font.render(label, True, c)
                self.screen.blit(bs, (brect.centerx - bs.get_width() // 2,
                                      brect.centery - bs.get_height() // 2))
            right -= badge_w + S(10)
        cols = list(entry.get('cols') or ())
        for i in range(len(col_widths) - 1, -1, -1):
            w = col_widths[i]
            if not w:
                continue
            c, ccol = self._picker_cell(cols[i] if i < len(cols) else '',
                                        entry.get('detail_color', FP.FADED_TEXT))
            if c:
                cs = col_font.render(c, True, self._ui_row_text(ccol, selected))
                self.screen.blit(cs, (right - cs.get_width(),
                                      rect.centery - cs.get_height() // 2))
            right -= w + S(14)
        name = display_text(str(entry.get('name', '')))
        ncol = self._ui_row_text(entry.get('name_color', FP.BODY_TEXT), selected)
        if kit_on('row'):
            ncol = readable(entry.get('name_color', FP.BODY_TEXT), bg)
        avail = max(S(40), right - x)
        nf, fitted = self._fit_line(name, avail, (18, 16, 14))
        ns = nf.render(fitted, True, ncol)
        self.screen.blit(ns, (x, rect.centery - ns.get_height() // 2))

    def _picker_detail_block(self, entry, font) -> list:
        """The pane's lines under the entry's name: its own ``details`` if it
        has them, else its detail cut at each " | " (the last piece, what it
        does, in the body colour; the short facts before it dimmer)."""
        own = entry.get('details')
        if own:
            return list(own)
        import picker_rows as _pr
        pieces = _pr.detail_lines(entry)
        if not pieces:
            return []
        dim = get_font('body', 16)
        out = [(p, FP.FADED_TEXT, dim) for p in pieces[:-1]]
        if out:
            out.append('')
        out.append((pieces[-1], entry.get('detail_color', FP.BODY_TEXT)
                    if len(pieces) == 1 else FP.BODY_TEXT, font))
        return out

    def _picker_detail_height(self, entry, width, font) -> int:
        """Height the pane needs for ``entry`` (name line, art, its lines)."""
        cache = self.__dict__.setdefault('_picker_dh_cache', {})
        lines = self._picker_detail_block(entry, font)
        key = (str(entry.get('name')), repr(lines), width, bool(entry.get('icon')))
        h = cache.get(key)
        if h is None:
            if len(cache) > 2048:
                cache.clear()
            head = max(S(40) if entry.get('icon') is not None else 0,
                       get_font('body', 20, bold=True).get_height() + S(4))
            h = cache[key] = head + S(10) + self._menu_block_height(
                lines, width, FP.BODY_TEXT, font)
        return h

    def _picker_pane(self, pane, entry, font) -> None:
        """The highlighted entry in the pane: its art and name, its tag, then
        what it does."""
        x, y = pane.x + S(2), pane.y
        icon = entry.get('icon')
        if icon is not None:
            isz = self.MENU_ICON_SIZE
            well = pygame.Rect(x, y, isz + S(8), isz + S(8))
            self._ui_well(well)
            self._draw_menu_icon(icon, well.x + S(4), well.y + S(4))
            x = well.right + S(10)
        nf = get_font('body', 20, bold=True)
        name = display_text(str(entry.get('name', '')))
        badge = str(entry.get('badge', '') or '')
        bf = get_font('body', 16, bold=True)
        bwid = bf.size(badge)[0] + S(18) if badge else 0
        avail = pane.right - x - (bwid + S(10) if badge else 0)
        nfit, fitted = self._fit_line(name, avail, (20, 18, 16))
        ncol = readable(entry.get('name_color', FP.BODY_TEXT), KT.RAISED) if kit_on() \
            else entry.get('name_color', FP.BODY_TEXT)
        head_h = max(S(40) if icon is not None else 0, nf.get_height() + S(4))
        ns = nfit.render(fitted, True, ncol)
        self.screen.blit(ns, (x, y + (head_h - ns.get_height()) // 2))
        if badge:
            brect = pygame.Rect(pane.right - bwid, y + (head_h - S(24)) // 2, bwid, S(24))
            if not ui_theme.draw_piece(self.screen, 'chip', brect):
                pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, brect, border_radius=4)
                pygame.draw.rect(self.screen, FP.GOLD_DARK, brect, 1, border_radius=4)
            c = readable(entry.get('badge_color', FP.FADED_TEXT), KT.RAISED) if kit_on() \
                else entry.get('badge_color', FP.FADED_TEXT)
            bs = bf.render(badge, True, c)
            self.screen.blit(bs, (brect.centerx - bs.get_width() // 2,
                                  brect.centery - bs.get_height() // 2))
        top = y + head_h + S(10)
        lines = self._picker_detail_block(entry, font)
        if kit_on():
            lines = [(t[0], readable(t[1], KT.RAISED), *t[2:]) if isinstance(t, tuple)
                     and len(t) > 1 and t[1] is not None and t[0] != '__key__' else t
                     for t in lines]
        self._menu_draw_text_block(lines, pygame.Rect(pane.x + S(2), top, pane.w - S(4),
                                                      max(0, pane.bottom - top)),
                                   default_font=font)

    def _draw_equip_menu(self):
        tab_items = self._get_equip_tab_items()
        is_unequip = tab_items is None
        display_items = self.equip_menu_equipped if is_unequip else tab_items

        entries = []
        if is_unequip:
            for i, (slot_name, item) in enumerate(display_items):
                # A curse is marked only once known (the name says so too).
                cursed = (getattr(item, 'cursed', False)
                          and self._copy_buc_known(item))
                slot_label = slot_name.replace('_', ' ').title()
                if slot_name == 'shield':
                    slot_label = gear.off_hand_word(item)      # a torch is a Light
                detail = f"[{slot_label}]"
                if cursed:
                    detail += "  CURSED"
                entries.append({
                    'name': self._display_name(item),
                    'detail': detail,
                    'key': self._menu_letter(i),
                    'icon': item,
                    # DANGER_TEXT_LIGHT for in-menu text (DANGER_TEXT is too
                    # dark on MIDNIGHT_MID and SELECTED row backgrounds).
                    'name_color': FP.DANGER_TEXT_LIGHT if cursed else FP.GOLD_PALE,
                    'detail_color': FP.DANGER_TEXT_LIGHT if cursed else FP.FADED_TEXT,
                    'key_color': FP.WARNING_TEXT,
                    'badge': 'BOUND' if cursed else 'WORN',
                    'badge_color': FP.DANGER_TEXT_LIGHT if cursed else FP.SUCCESS_TEXT,
                    'details': self._menu_item_detail_lines(
                        item,
                        "Unequip this slot. Cursed items refuse removal until cleansed."
                        if cursed else "Unequip this slot and return the item to your pack."),
                })
        else:
            import lights as _lights
            for i, item in enumerate(display_items):
                # Stats and material only once known (the same rule as the
                # Kit): they showed an unidentified blade's true damage.
                _known = self._kit_visible_level(item) >= 3
                if isinstance(item, Weapon):
                    detail = (f"{_cap(getattr(item, 'weapon_class', 'weapon'))}  {item.base_damage} Damage"
                              if _known else "Weapon  Unidentified")
                elif isinstance(item, Shield) and _lights.is_light(item):
                    # A light: what it lights (seen by anyone), and its burn.
                    detail = f"Light  Sight +{_lights.sight_of(item)}"
                    if not _lights.everlasting(item):
                        detail += f"  {_lights.fuel_left(item)} turns"
                elif isinstance(item, Shield):
                    import gear as _gear
                    if _known and _gear.is_standard(item):
                        detail = f"Standard  {_cap(item.material)}"     # no AC
                    else:
                        detail = (f"+{_gear.ac_value(item)} AC  {_cap(item.material)}"
                                  if _known else "Shield  Unidentified")
                elif isinstance(item, Armor):
                    import gear as _gear
                    _slot = _cap(str(getattr(item, 'slot', 'armor')).replace('_', ' '))
                    if _known and _gear.is_core(item):
                        detail = f"{_slot}  +{_gear.ac_value(item)} AC  {_cap(item.material)}"
                    elif _known:
                        # A minor piece gives no AC: its enchantment, if any.
                        import enchantments as _ench
                        detail = f"{_slot}  {_ench.label(item) or 'Plain'}  {_cap(item.material)}"
                    else:
                        detail = f"{_slot}  Unidentified"
                elif isinstance(item, Accessory):
                    if self._item_is_known(item):
                        fx = item.effects
                        if worn_statuses(fx):
                            detail = f"Grants {' and '.join(_cap(s) for s in worn_statuses(fx))}"
                        elif 'stat' in fx:
                            detail = f"{fx['stat']} +{fx.get('amount', 0)}"
                        elif getattr(item, 'slot', '') == 'none':
                            detail = "Passive (carry-only)"
                        else:
                            detail = "Accessory"
                    else:
                        detail = "Unidentified"
                else:
                    detail = _cap(str(item.item_class).replace('_', ' '))
                delta = self._equip_delta_str(item)
                if delta:
                    detail = f"{detail}   {delta}"
                # Known by Hand (known_by_hand.py): no quiz for a kind worn
                # before; the weapon At Your Back is marked too.
                _kbh_mark = self._known_by_hand_mark(item)
                if _kbh_mark:
                    badge, badge_col = 'BY HAND', FP.SUCCESS_TEXT
                elif item is self.player.readied_weapon:
                    badge, badge_col = 'AT BACK', FP.GOLD_PALE
                elif self._readied_mark(item):
                    badge, badge_col = 'SHIFT+L', FP.GOLD_PALE
                elif getattr(item, 'equip_chain_mode', ''):
                    badge, badge_col = 'CHAIN', FP.ARCANE_BRIGHT
                else:
                    badge, badge_col = '', FP.ARCANE_BRIGHT
                if _kbh_mark:
                    cue = f"{_kbh_mark}: it goes on with no quiz."
                elif isinstance(item, Weapon):
                    cue = "Equip this weapon. Weapons need no quiz."
                else:
                    cue = ("Equip this item. The first piece of each kind asks its quiz; "
                           "after that the kind is known by hand.")
                _don = self._dress_time_text(item)
                if _don:
                    cue = f"{cue} {_don}"
                entries.append({
                    'name': self._display_name(item),
                    'detail': detail,
                    'key': self._menu_letter(i),
                    'icon': item,
                    'badge': badge,
                    'badge_color': badge_col,
                    'details': self._menu_item_detail_lines(item, cue),
                })

        _equip_counts = []
        for _, filt in self._EQUIP_TABS:
            if filt is None:
                _equip_counts.append(len(self.equip_menu_equipped))
            else:
                _equip_counts.append(sum(1 for it in self.equip_menu_items if filt(it)))

        selected = self._menu_clamp_selection('_equip_sel', len(display_items))
        slot_note = "Unequip selected worn item." if is_unequip else "Equip selected item."
        context = self._menu_base_context([
            ("LOADOUT", FP.GOLD_BRIGHT, self.font_sm),
            (f"AC {self.player.get_ac()}    {slot_note}", FP.BODY_TEXT, self.font_sm),
            ("Weapons, armor, shields, accessories, and unequip each keep their own tabs.",
             FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="EQUIP / UNEQUIP",
            entries=entries,
            selected=selected,
            context_lines=context,
            tabs=self._EQUIP_TABS,
            active_tab=self._menu_tab,
            tab_counts=_equip_counts,
            hint="Left/Right: tab   Up/Down: move   Enter or a-z: select   ESC: cancel",
            border_color=FP.GOLD,
            scroll_attr='_equip_scroll',
        )

    # ------------------------------------------------------------------
    # Kit comparison panel  (K key)
    # ------------------------------------------------------------------

    _KIT_SRC_COLOR = {
        'equip': (220, 200, 120),  # gold-ish: currently worn
        'back':  (200, 190, 150),  # the weapon At Your Back
        'pack':  (200, 200, 200),  # normal
        'floor': (140, 140, 140),  # dim: on the ground here
        'away':  (150, 140, 120),  # dim: At Your Back, but not with him
    }
    _KIT_SRC_TAG = {'equip': 'eq', 'back': 'bk', 'pack': 'pk', 'floor': 'fl', 'away': 'aw'}

    def _kit_rows_for_slug(self, slug: str):
        all_rows = self._kit_collect_items()
        tab_slugs = [t[1] for t in self._KIT_TABS]
        rows = self._kit_filter_for_tab(all_rows, tab_slugs.index(slug))
        order = {'floor': 0, 'equip': 1, 'back': 2, 'pack': 3, 'away': 4}
        if slug == 'weapons':
            rows.sort(key=lambda r: (order.get(r[0], 9),
                                     -float(self._kit_avg_damage(r[1]) or 0)))
        elif slug in ('armor', 'shields'):
            import gear as _gear
            rows.sort(key=lambda r: (order.get(r[0], 9), -_gear.ac_value(r[1]),
                                     -int(getattr(r[1], 'sight', 0) or 0),
                                     -int(getattr(r[1], 'ench_level', 0) or 0)))
        elif slug == 'valuables':
            # Dearest first, by what the hero can count on (a valued kind's
            # worth, else the low end of its band: nothing finer leaks).
            from treasure import known_unit_value
            rows.sort(key=lambda r: (order.get(r[0], 9),
                                     -known_unit_value(self.player, r[1]),
                                     self._display_name(r[1]).lower()))
        else:
            rows.sort(key=lambda r: (order.get(r[0], 9),
                                     self._display_name(r[1]).lower()))
        return rows

    # Long stat names for the kit table's labelled rows ('' = the value
    # speaks for itself: "Iron", "Uncursed", "Body").
    _KIT_STAT_NAMES = {'Dmg': 'Damage', 'Avg': 'Average', 'Wt': 'Weight',
                       'AC': 'AC', 'Material': '', 'BUC': '', 'Slot': '', 'Type': '',
                       'Kind': '', 'Count': 'Carried'}
    _KIT_BUC_WORDS = {'bless.': 'Blessed', 'unc.': 'Uncursed', 'CURSED': 'Cursed'}

    def _kit_row_labelled(self, slug: str, src: str, item):
        """(stats, (label, text)) for one kit-table row: every stat with its
        name, and the special / resists / effect column as a labelled line."""
        cols = self._kit_column_defs(slug)
        cells = self._kit_cells_for_item(slug, src, item)
        labels = [c.label for c in cols]
        idl = self._kit_visible_level(item)
        stats = []
        for label, value in zip(labels[2:-1], cells[2:-1]):
            value = str(value)
            if value in ('', 'None'):
                continue
            if label == 'BUC':
                if value in ('?', '-'):
                    continue
                value = self._KIT_BUC_WORDS.get(value, value.title())
            elif label == 'Material':
                if value == '?':
                    continue
                value = _cap(value)
            elif value == '?':
                continue
            name = self._KIT_STAT_NAMES.get(label, label)
            stats.append(f"{name} {value}" if name else value)
        if idl < 3:
            stats.insert(0, "Not identified: stats hidden")
        # Known by Hand (known_by_hand.py): this kind goes on with no quiz.
        _kbh_mark = self._known_by_hand_mark(item) if src != 'equip' else ''
        if _kbh_mark:
            stats.insert(0, _kbh_mark)
        extra_label = labels[-1] if labels else ''
        extra = str(cells[-1]) if cells else ''
        if extra in ('?', '-', ''):
            extra = ''
        return stats, (extra_label, extra)

    def _kit_source_label(self, src: str, item=None) -> str:
        if src == 'pack' and item is not None and self._readied_mark(item):
            return 'Readied'            # a light of the kind Shift+L draws
        return {'equip': 'Equipped', 'back': 'Readied', 'pack': 'In Pack',
                'floor': 'On the Floor', 'away': 'Readied'}.get(src, src)

    def _kit_row_name(self, src: str, item) -> str:
        """A Kit row's name: the weapon At Your Back that is away is
        "Silver Mace (not carried)" (loadouts.py)."""
        name = self._display_name(item)
        if src == 'away':
            import loadouts as _sets
            name = _sets.not_carried(name)
        return name

    def _loadout_entry_text(self, entry) -> str:
        """The @ sheet's Back row while its weapon is away: "Silver Mace
        (not carried)"; '' for every other row."""
        gone = (entry or {}).get('away')
        if gone is None or (entry or {}).get('item') is not None:
            return ''
        import loadouts as _sets
        return _sets.not_carried(self._bare_name(gone))

    def _kit_detail_lines_for_treasure(self, src: str, item):
        """A piece of treasure in the Kit's Valuables tab: what the shop says
        of it (kind, worth, weight), the whole stack, and all the treasure
        carried. Worth honours appraisal: exact once a trader has valued the
        kind, else only its order of magnitude (treasure.py)."""
        import treasure as _tr
        n = max(1, int(getattr(item, 'count', 1) or 1))
        wt = float(getattr(item, 'weight', 0) or 0)
        lines = [
            (self._display_name(item), FP.GOLD_PALE, get_font('heading', 22)),
            (f"Source: {self._kit_source_label(src)}", FP.FADED_TEXT, self.font_sm),
            (_tr.kind_label(item), FP.GOLD_BRIGHT, self.font_sm),
            (_tr.value_text(self.player, item), FP.GOLD_PALE, self.font_sm),
            (f"Weight: {wt:g}" + (f" each, {wt * n:g} for all {n}" if n > 1 else ""),
             FP.BODY_TEXT, self.font_sm),
        ]
        if n > 1 and _tr.is_valued(self.player, item):
            lines.append((f"All {n} together: {_tr.total_value(item):,} gold",
                          FP.GOLD_PALE, self.font_sm))
        carried = _tr.carried(self.player)
        total = sum(_tr.total_value(i) for i in carried if _tr.is_valued(self.player, i))
        unvalued = sum(max(1, int(getattr(i, 'count', 1) or 1))
                       for i in carried if not _tr.is_valued(self.player, i))
        if carried:
            tail = ""
            if unvalued:
                tail = f", and {unvalued} piece{'s' if unvalued != 1 else ''} not yet valued"
            lines += [("All your treasure", FP.GOLD_BRIGHT, self.font_sm),
                      (f"Valued pieces: {total:,} gold{tail}.", FP.BODY_TEXT, self.font_sm),
                      ("A trader values every piece you carry when his shop opens. "
                       "Treasure you carry out counts toward your score.",
                       FP.FADED_TEXT, self.font_sm)]
        lore = getattr(item, 'lore', '')
        if lore:
            lines += [("Lore", FP.GOLD_BRIGHT, self.font_sm),
                      (lore, FP.LORE_BLUE_BODY, self.font_sm)]
        return lines

    def _kit_status_line(self, src: str, item) -> tuple:
        """Where the piece is, in plain words (Brandon 2026-11-16: "why have
        'Source: On Your Back' when you could have 'Readied', or 'Equipped'
        or 'In Pack'?"), and what that means for it: (text, colour)."""
        two = bool(getattr(item, 'two_handed', False))
        if src == 'pack' and item is not None and self._readied_mark(item):
            return ("Readied: press Shift+L to take it up (one turn).", FP.CYAN_ACCENT)
        return {
            'equip': ("Equipped", FP.SUCCESS_TEXT),
            'back': ("Readied: press S to swap it into your hand (one turn)"
                     + ("; your shield goes to your pack." if two else "."), FP.CYAN_ACCENT),
            'pack': ("In Your Pack", FP.BODY_TEXT),
            'floor': ("On the Floor Here", FP.BODY_TEXT),
            'away': ("Readied, but not with you: dropped, thrown or stolen. Pick it up "
                     "again and S draws it.", FP.WARNING_TEXT),
        }.get(src, (self._kit_source_label(src), FP.BODY_TEXT))

    def _compare_words(self, item, worn) -> tuple:
        """One plain line of how ``item`` measures against the piece equipped
        in its place, where there is a number to weigh: (text, colour), or
        ('', None), e.g. "1.5 more damage a hit than your Iron Shortsword"."""
        from items import Weapon
        import gear as _g
        name = self._bare_name(worn)
        if isinstance(item, Weapon) and isinstance(worn, Weapon):
            a, b = self._kit_avg_damage(item), self._kit_avg_damage(worn)
            if a is None or b is None:
                return '', None
            d = float(a) - float(b)
            if abs(d) < 0.05:
                text, col = f"The same damage a hit as your {name}.", FP.BODY_TEXT
            else:
                text = f"{abs(d):.1f} {'more' if d > 0 else 'less'} damage a hit than your {name}."
                col = FP.SUCCESS_TEXT if d > 0 else FP.WARNING_TEXT
            ta = int(getattr(item, 'quiz_tier', 0) or 0)
            tb = int(getattr(worn, 'quiz_tier', 0) or 0)
            if ta and tb and ta != tb:
                text += f" Its sums are tier {ta}; yours are tier {tb}."
            return text, col
        if (_g.is_core(item) and _g.is_core(worn) and self._lore_enchant_text(item) != '?'
                and self._lore_enchant_text(worn) != '?'):
            d = int(_g.ac_value(item)) - int(_g.ac_value(worn))
            if d == 0:
                return f"The same AC as your {name}.", FP.BODY_TEXT
            return (f"{abs(d)} {'more' if d > 0 else 'less'} AC than your {name}.",
                    FP.SUCCESS_TEXT if d > 0 else FP.WARNING_TEXT)
        return '', None

    def _kit_detail_lines_for_item(self, slug: str, src: str, item):
        """The Kit's Selected Comparison card, in the order a player asks
        (Brandon 2026-11-16: "your kit comparison window is still BAD at
        communicating"): where it is; what it does; how it measures against
        what is equipped in its place; what putting it on takes; the plain
        details; its chain abilities; the lore last."""
        if slug == 'valuables':
            return self._kit_detail_lines_for_treasure(src, item)
        idl = self._kit_visible_level(item)
        lines = [(self._kit_row_name(src, item), FP.GOLD_PALE, get_font('heading', 22))]
        status, col = self._kit_status_line(src, item)
        lines.append((status, col, self.font_sm))
        powers = self._item_power_lines(item)
        if idl < 3:
            lines.append(("Not identified yet: identify it (I) to learn what it does.",
                          FP.WARNING_TEXT, self.font_sm))
        else:
            lines.append(("What It Does", FP.GOLD_BRIGHT, self.font_sm))
            for t in powers or ["Nothing beyond its stats."]:
                lines.append((t, FP.CYAN_ACCENT, self.font_sm))
        # What is equipped in its place, and how the two measure up (you
        # "wear" armour but not a sword: Equipped Now).
        if src != 'equip':
            rival = self._worn_rival(item)
            for worn in (rival if isinstance(rival, list) else [rival] if rival is not None else []):
                lines.append((f"Equipped Now: {self._display_name(worn)}", FP.GOLD_BRIGHT, self.font_sm))
                if idl >= 3:
                    cmp_text, cmp_col = self._compare_words(item, worn)
                    if cmp_text:
                        lines.append((cmp_text, cmp_col, self.font_sm))
                for t in self._item_power_lines(worn) or ["Nothing beyond its stats."]:
                    lines.append((t, FP.BODY_TEXT, self.font_sm))
        # What putting it on takes (game_dressing.py), and what has been done
        # to it (a smith's work, a coating: seen, so shown either way).
        if src != 'equip':
            _kbh_mark = self._known_by_hand_mark(item)
            if _kbh_mark:
                lines.append((f"{_kbh_mark}: it goes on with no quiz.", FP.SUCCESS_TEXT, self.font_sm))
            _don = self._dress_time_text(item)
            if _don:
                lines.append((_don, FP.BODY_TEXT, self.font_sm))
        import smithing as _smithing
        for _work in _smithing.work_lines(item):
            lines.append((_work, FP.CYAN_ACCENT, self.font_sm))
        for _al in self._arsenal_card_lines(item):
            if _al not in powers:
                lines.append((_al, FP.CYAN_ACCENT, self.font_sm))
        # The plain details on one line: material, blessing, weight.
        bits = []
        mat = getattr(item, 'material', '') if idl >= 3 else ''
        if mat:
            bits.append(_cap(str(mat).replace('_', ' ')))
        if self._copy_buc_known(item):
            buc = getattr(item, 'buc', None) or ('cursed' if getattr(item, 'cursed', False) else 'uncursed')
            bits.append({'blessed': 'Blessed', 'cursed': 'Cursed', 'uncursed': 'Uncursed'}.get(buc, _cap(buc)))
        else:
            bits.append('Blessing unknown')
        bits.append(f"Weight {float(getattr(item, 'weight', 0) or 0):.1f}")
        lines.append(("Details", FP.GOLD_BRIGHT, self.font_sm))
        lines.append(("   ".join(bits), FP.BODY_TEXT, self.font_sm))

        tiers = getattr(item, 'tier_bonuses', None) or {}
        if tiers and idl >= 3:
            achieved = int(getattr(item, 'achieved_tier', 0) or 0)
            lines.append(("Chain abilities", FP.GOLD_BRIGHT, self.font_sm))
            for tier in range(1, 6):
                row = tiers.get(str(tier), tiers.get(tier, {})) or {}
                labels = [self._lore_bonus_label(k, v) for k, v in row.items()]
                color = FP.SUCCESS_TEXT if achieved >= tier else FP.FADED_TEXT
                lines.append((f"T{tier}: " + ('; '.join(labels) if labels else '?'),
                              color, self.font_sm))

        lore = getattr(item, 'lore', '') if idl >= 4 else ''
        if lore:
            lines += [
                ("Lore", FP.GOLD_BRIGHT, self.font_sm),
                (lore, FP.LORE_BLUE_BODY, self.font_sm),     # one size in the pane
            ]
        return lines

    def _kit_detail_lines_for_spell(self, spell):
        return [
            (spell.get('name', spell.get('spell_id', '?')),
             FP.GOLD_PALE, get_font('heading', 22)),
            (f"Tier: {spell.get('quiz_tier', '?')}   MP: {spell.get('mp_cost', '?')}",
             FP.CYAN_ACCENT, self.font_sm),
            ("Description", FP.GOLD_BRIGHT, self.font_sm),
            (spell.get('desc', ''), FP.BODY_TEXT, self.font_sm),
        ]

    def _draw_kit_detail_lines(self, rect, lines):
        render_lines = []
        for i, (text, color, fnt) in enumerate(lines):
            if i and color == FP.GOLD_BRIGHT:
                render_lines.append(("", color, fnt))      # a gap BEFORE a section
            for line in self._ui_text_lines(text, fnt, rect.w - S(14)):
                render_lines.append((line, color, fnt))
            if i == 0:
                render_lines.append(("", color, fnt))
        # Scrolled by Shift+Up / Shift+Down and the mouse wheel (game_menus
        # _kit_input, game_input); the drawn offset is kept, clamped. When the
        # card runs past the panel, its last line says how to scroll (here,
        # not in the footer: the footer is full and would shrink below 16 px).
        if self._ui_scroll_end(render_lines, self.font_sm, rect.h, S(5)):
            hf = get_font('body', 16)
            # All of the hint's lines, at the width they are wrapped to: the
            # first alone lost the word "scroll" (bug bash 3.6.0 h3-10).
            hint = self._ui_cached_lines("Shift+Up/Down or the mouse wheel: scroll", hf,
                                         self._ui_scroll_text_w(rect.w))
            hint_h = len(hint) * hf.get_height() + S(4)
            rect = pygame.Rect(rect.x, rect.y, rect.w, max(0, rect.h - hint_h))
            for i, line in enumerate(hint):
                self._ui_blit_text(line, hf, FP.FADED_TEXT, rect.x,
                                   rect.bottom + S(2) + i * hf.get_height())
        # A press or a notch moves three lines, or as many as the pane holds
        # when that is fewer: three stepped over lines in a pane of one.
        line_h = self.font_sm.get_height() + S(5)
        tallest = max((f.get_height() for _t, _c, f in render_lines), default=0) + S(5)
        self._kit_detail_step = max(1, min(3, rect.h // line_h, (rect.h + S(5)) // max(1, tallest)))
        self._kit_detail_scroll = self._ui_draw_scroll_lines(
            render_lines, self.font_sm, FP.BODY_TEXT, rect,
            int(getattr(self, '_kit_detail_scroll', 0) or 0), line_gap=5)

    # -- Item actions (shared by the Kit and the character sheet) ----------

    def _item_action_hints(self, actions):
        """Footer key hints for the ENABLED item actions: [(key, label)]."""
        return [(a['key'], a['label']) for a in actions if a.get('enabled', True)]

    def _draw_item_action_strip(self, x, y, w, actions, bg):
        """The selected item's actions as key badges ("[E] Equip   [D] Drop"),
        wrapped to ``w``; a blocked action is greyed with its reason on a
        line below. Returns the y under what was drawn."""
        if not actions:
            return y
        kf = get_font('body', 16, bold=True)
        lf = get_font('body', 16)
        key_h = max(kf.get_height() + S(8), S(26))
        pad, inner, gap = S(7), S(8), S(18)
        on_col = readable(KT.TEXT_BODY if kit_on() else FP.BODY_TEXT, bg)
        off_col = readable(FP.FADED_TEXT, bg)
        cx = x
        for a in actions:
            kw = kf.size(a['key'])[0] + 2 * pad
            unit = kw + inner + lf.size(a['label'])[0]
            if cx > x and cx + unit > x + w:
                cx = x
                y += key_h + S(6)
            enabled = a.get('enabled', True)
            draw_key_badge(self.screen, (cx, y, kw, key_h), a['key'], kf,
                           color=None if enabled else off_col)
            ls = lf.render(a['label'], True, on_col if enabled else off_col)
            self.screen.blit(ls, (cx + kw + inner, y + (key_h - ls.get_height()) // 2))
            cx += unit + gap
        y += key_h + S(6)
        return self._draw_item_action_reasons(x, y, w, actions, bg)

    def _draw_item_action_reasons(self, x, y, w, actions, bg):
        """One faded line per blocked action: "Unequip: Cursed, it will not
        come off". Returns the y under them."""
        lf = get_font('body', 16)
        off_col = readable(FP.FADED_TEXT, bg)
        # One line per reason ("Unequip, Drop: Cursed, it will not come off").
        reasons: dict = {}
        for a in actions:
            if not a.get('enabled', True) and a.get('why'):
                reasons.setdefault(a['why'], []).append(a['label'])
        for why, labels in reasons.items():
            for ln in self._wrap_text(f"{', '.join(labels)}: {why}", lf, w):
                self.screen.blit(lf.render(ln, True, off_col), (x, y))
                y += lf.get_height() + S(2)
        return y + S(4)

    def _draw_item_feedback(self, x, y, w, bottom, bg):
        """What the last Kit / sheet action said (the quiz result included),
        under a "Result" label. Returns the y under it."""
        lines = self._item_feedback_lines() if hasattr(self, '_item_feedback_lines') else []
        if not lines:
            return y
        hf = get_font('body', 16, bold=True)
        lf = get_font('body', 16)
        lh = lf.get_height() + S(2)
        if y + hf.get_height() + lh > bottom:
            return y
        self.screen.blit(hf.render("Result", True, readable(FP.GOLD_BRIGHT, bg)), (x, y))
        y += hf.get_height() + S(4)
        wrapped = []
        for text, kind in lines:
            col = readable(KT.LOG.get(kind, KT.LOG['info']), bg)
            for ln in self._wrap_text(display_text(str(text)), lf, w):
                wrapped.append((ln, col))
        room = max(1, (bottom - y) // lh)
        for ln, col in wrapped[-room:]:
            self.screen.blit(lf.render(ln, True, col), (x, y))
            y += lh
        return y + S(6)

    def _draw_kit_browser(self):
        active = getattr(self, '_kit_tab', 0)
        slug = self._KIT_TABS[active][1]
        panel = self._ui_modal_panel("KIT COMPARISON",
                                     border_color=FP.GOLD,
                                     max_w=1444,
                                     max_h=766)
        body = self._ui_modal_body(panel)
        tab_y = body.y
        x = body.x
        # Each tab is as wide as its label needs (bold, as when active), at
        # least the old 128 / 154 px while the row has room: a fixed width
        # cut "Accessories" to "Accesso..." in a compact window.
        tab_f = get_font('body', 16, bold=True)
        needs = [tab_f.size(lab)[0] + S(16) for lab, _s in self._KIT_TABS]
        wants = [max(n, S(154) if lab == 'Consumables' else S(128))
                 for n, (lab, _s) in zip(needs, self._KIT_TABS)]
        room = body.w - S(8) * (len(wants) - 1)
        widths = wants if sum(wants) <= room else needs
        for idx, (label, _slug) in enumerate(self._KIT_TABS):
            width = widths[idx]
            rect = pygame.Rect(x, tab_y, width, S(28))
            self._ui_chip(rect, label, active=(idx == active), color=FP.GOLD)
            x += width + S(8)

        content_y = tab_y + S(42)
        content_h = body.bottom - content_y
        gutter = S(14)
        detail_w = min(S(450), max(S(360), int(body.w * 0.34)))
        table_rect = pygame.Rect(body.x, content_y,
                                 body.w - detail_w - gutter, content_h)
        detail_rect = pygame.Rect(table_rect.right + gutter, content_y,
                                  detail_w, content_h)
        table_body = self._ui_subpanel(table_rect, f"Compare {self._KIT_TABS[active][0]}")
        detail_body = self._ui_subpanel(detail_rect, "Selected Comparison")

        if slug == 'spells':
            rows = self._kit_collect_spells()
            total = len(rows)
        else:
            rows = self._kit_rows_for_slug(slug)
            total = len(rows)

        if not rows:
            empty = "(you have learned no spells yet)" if slug == 'spells' else (
                "(nothing of this kind in your pack, equipment, or current tile)"
            )
            self._ui_wrap_text(empty, self.font_sm, FP.FADED_TEXT, table_body)
            self._draw_item_feedback(detail_body.x, detail_body.y, detail_body.w,
                                     detail_body.bottom, KT.RAISED if kit_on() else FP.MIDNIGHT)
            self._ui_footer(panel, "Left/Right: tab   ESC: close")
            return

        sel = max(0, min(getattr(self, '_kit_sel', 0), total - 1))
        self._kit_sel = sel
        # Each row is a small labelled card (VISUAL_REVIEW must-fix 9: the
        # stats were an unlabelled "3 / 3.0 / iron / unc." in 13 px text):
        #   line 1  the name, and where it is (Equipped / Pack / Floor);
        #   line 2  the stats, each with its name ("Damage 3   Average 3.0");
        #   line 3+ the special / resists / effect, labelled, wrapped.
        # The cards read at the detail pane's size (they were 18 / 16 px
        # beside its 20 px at 3440), with leading between the lines (three
        # lines were packed at a 17 px pitch at 1280; VISUAL_REVIEW_2).
        name_f = get_font('body', 20, bold=True)
        stat_f = get_font('body', 18)
        tag_f = get_font('body', 18, bold=True)
        lead = S(4)
        inner_w = table_body.w - S(12) - 2 * S(12)
        cards = []
        for row in rows:
            if slug == 'spells':
                name = row.get('name', '?')
                tag = f"{row.get('mp_cost', '?')} MP"
                stats = [f"Tier {row.get('quiz_tier', '-')}"]
                extra = ('', row.get('desc', ''))
                tag_col = FP.CYAN_ACCENT
                name_col = FP.BODY_TEXT
            else:
                src, item = row
                name = self._kit_row_name(src, item)
                tag = self._kit_source_label(src, item)
                stats, extra = self._kit_row_labelled(slug, src, item)
                tag_col = self._KIT_SRC_COLOR.get(src, FP.BODY_TEXT)
                name_col = tag_col
            tag_w = tag_f.size(tag)[0] + S(16)
            name_lines = self._wrap_text(name, name_f, inner_w - tag_w - S(10)) or ['']
            stat_lines = self._wrap_text("   ".join(stats), stat_f, inner_w) if stats else []
            label, text = extra
            extra_lines = []
            if text:
                extra_lines = self._wrap_text(f"{label}: {text}" if label else text,
                                              stat_f, inner_w)[:3]
            h = (S(10) + len(name_lines) * (name_f.get_height() + lead)
                 + (len(stat_lines) + len(extra_lines)) * (stat_f.get_height() + lead)
                 - lead + S(10))
            cards.append((name_lines, name_col, tag, tag_col, stat_lines, extra_lines, h))

        scroll = getattr(self, '_kit_scroll', 0)
        scroll = max(0, min(scroll, sel))
        avail = table_body.h

        def fits(first, last):
            return sum(cards[i][6] + S(6) for i in range(first, last + 1)) <= avail

        while not fits(scroll, sel) and scroll < sel:
            scroll += 1
        self._kit_scroll = scroll
        y = table_body.y
        visible = 0
        for idx in range(scroll, total):
            name_lines, name_col, tag, tag_col, stat_lines, extra_lines, h = cards[idx]
            if y + h > table_body.bottom and visible:
                break
            visible += 1
            selected = idx == sel
            rect = pygame.Rect(table_body.x, y, table_body.w - S(12), h)
            self._ui_row(rect, selected,
                         fill=(35, 43, 82) if selected else FP.MIDNIGHT,
                         border=FP.GOLD if selected else FP.ARCANE_DIM, radius=6)
            bg = KT.SELECTED if selected else KT.RAISED
            tx, ty = rect.x + S(12), rect.y + S(10)
            ts = tag_f.render(tag, True, readable(tag_col, bg))
            self.screen.blit(ts, (rect.right - S(12) - ts.get_width(), ty + S(1)))
            for ln in name_lines:
                self.screen.blit(name_f.render(ln, True, readable(
                    FP.GOLD_BRIGHT if selected else name_col, bg)), (tx, ty))
                ty += name_f.get_height() + lead
            for ln in stat_lines:
                self.screen.blit(stat_f.render(ln, True, readable(FP.BODY_TEXT, bg)), (tx, ty))
                ty += stat_f.get_height() + lead
            for ln in extra_lines:
                self.screen.blit(stat_f.render(ln, True, readable(FP.FADED_TEXT, bg)), (tx, ty))
                ty += stat_f.get_height() + lead
            y += h + S(6)

        if total > visible:
            self._ui_scrollbar(table_body, scroll, total, max(1, visible))

        hints = [("Left/Right", "Tab"), ("Up/Down", "Select")]
        if slug == 'spells':
            detail_lines = self._kit_detail_lines_for_spell(rows[sel])
        else:
            src, item = rows[sel]
            detail_lines = self._kit_detail_lines_for_item(slug, src, item)
            # The selected item's actions on top of the card (the keys shared
            # with the character sheet), then what the last action said.
            bg = KT.RAISED if kit_on() else FP.MIDNIGHT
            actions = self._item_actions(item, src)
            y = self._draw_item_action_strip(detail_body.x, detail_body.y,
                                             detail_body.w, actions, bg)
            y = self._draw_item_feedback(detail_body.x, y, detail_body.w,
                                         detail_body.bottom, bg)
            if y > detail_body.y:
                # The divider's centre ornament rises ~12 px above its line.
                draw_divider(self.screen, detail_body.x, y + S(14), detail_body.w)
                y += S(30)
                detail_body = pygame.Rect(detail_body.x, y, detail_body.w,
                                          max(0, detail_body.bottom - y))
            hints += self._item_action_hints(actions)
        self._draw_kit_detail_lines(detail_body, detail_lines)
        self._ui_footer(panel, "   ".join(f"{k}: {lab}" for k, lab in hints + [("ESC", "Close")]))

    def _draw_kit_panel(self):
        self._draw_kit_browser()

    # --------------------------------------------------------------
    # Shared content-measured table helper
    # --------------------------------------------------------------
    # Every column-table render in this file goes through here. The
    # contract: fixed columns (flex=0) get sized to their actual content
    # (max of header width + widest cell width + gutter); flex columns
    # absorb leftover space by weight. Truncation is a backstop only.
    # See proposals/v2_audit/IDENTIFY_SYSTEM.md §11 + the kit-menu fix
    # commit 2026-05-28.

    def _kit_column_defs(self, slug: str):
        """Per-tab column definitions (label, fallback min_w, flex, align).

        Returns raw Column list — the caller in `_kit_draw_items` does the
        content-measure pass + fit. The fallback `min_w` values here matter
        ONLY for flex columns (Name / Special / Resists / Effect); fixed
        columns get their width measured from actual content at render time.
        """
        from text_layout import Column
        if slug == 'weapons':
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('Dmg',        0, flex=0, align='right'),
                Column('Avg',        0, flex=0, align='right'),
                Column('Material',   0, flex=0, align='left'),
                Column('BUC',        0, flex=0, align='left'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Special',  140, flex=3, align='left'),
            ]
        if slug == 'armor':
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('Slot',       0, flex=0, align='left'),
                Column('AC',         0, flex=0, align='right'),
                Column('Material',   0, flex=0, align='left'),
                Column('BUC',        0, flex=0, align='left'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Powers',   120, flex=3, align='left'),
            ]
        if slug == 'shields':
            # The off hand: a shield, a standard, or a light (lights.py),
            # whose sight and burn are its powers.
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('AC',         0, flex=0, align='right'),
                Column('Material',   0, flex=0, align='left'),
                Column('BUC',        0, flex=0, align='left'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Powers',   140, flex=3, align='left'),
            ]
        if slug == 'accessories':
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('Slot',       0, flex=0, align='left'),
                Column('BUC',        0, flex=0, align='left'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Effect',   200, flex=3, align='left'),
            ]
        if slug == 'consumables':
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('Type',       0, flex=0, align='left'),
                Column('BUC',        0, flex=0, align='left'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Effect',   200, flex=3, align='left'),
            ]
        if slug == 'valuables':
            return [
                Column('Name',     180, flex=2, align='left'),
                Column('Src',        0, flex=0, align='left'),
                Column('Kind',       0, flex=0, align='left'),
                Column('Count',      0, flex=0, align='right'),
                Column('Wt',         0, flex=0, align='right'),
                Column('Worth',    160, flex=3, align='left'),
            ]
        return []

    def _kit_cells_for_item(self, slug: str, src: str, item) -> list[str]:
        """Return list of cell strings matching _kit_columns(slug)."""
        idl = self._kit_visible_level(item)
        name = self._display_name(item)
        src_tag = self._KIT_SRC_TAG.get(src, '?')
        # One decimal, like the sheet (food read "Weight 0" truncated).
        wt = f"{float(getattr(item, 'weight', 0) or 0):.1f}"
        # The material is part of what identifying tells you: an unknown
        # "plain longsword" showed "Iron" in this column.
        mat = (getattr(item, 'material', '') or '') if idl >= 3 else '?'

        # Blessing visibility: this copy identified, or its kind known.
        if self._copy_buc_known(item):
            buc_raw = getattr(item, 'buc', None) or ('cursed' if getattr(item, 'cursed', False) else 'uncursed')
            buc = {'blessed': 'bless.', 'uncursed': 'unc.', 'cursed': 'CURSED'}.get(buc_raw, buc_raw)
        else:
            buc = '?'

        if slug == 'weapons':
            if idl >= 3:
                dmg = self._kit_damage_str(item)
                avg = self._kit_avg_damage(item)
                avg_s = f"{avg:.1f}" if avg is not None else '?'
                # Class mechanic shows once the weapon class is known (idl>=3) --
                # it's a property of the weapon type; magical extras stay gated
                # inside the helper at idl>=4.
                special = self._kit_weapon_special(item, idl)
            else:
                dmg, avg_s, special = '?', '?', '?'
            return [name, src_tag, dmg, avg_s, mat, buc, wt, special]

        if slug == 'armor':
            slot_lbl = (getattr(item, 'slot', '') or '').replace('_', ' ').title()
            if idl >= 3:
                import gear as _gear
                import enchantments as _ench
                # Body armour its AC; a minor piece none, and its enchantment
                # beside its resistances (bug bash 3.3.2).
                ac = f"+{_gear.ac_value(item)}" if _gear.is_core(item) else '-'
                resists = self._kit_resist_str(item)
                # What its enchantment does, not only its name (Brandon
                # 2026-11-16: "tells me the top level name like 'Life-Grip'
                # but not what that actually does").
                lab = _ench.card_line(item) if _ench.label(item) else ''
                if lab:
                    resists = lab if resists in ('', '-', None) else f"{lab}; {resists}"
            else:
                ac, resists = '?', '?'
            return [name, src_tag, slot_lbl, ac, mat, buc, wt, resists]

        if slug == 'shields':
            import gear as _gear
            if _gear.is_light(item):
                # No AC; its kind (torch, lantern, lamp) where a material
                # goes; what it lights and how long it has left (its sight
                # shows identified or not; a named light's power waits for
                # the identify).
                return [name, src_tag, '-', str(getattr(item, 'noun', '') or 'light').title(), buc, wt,
                        self._kit_light_cell(item, idl)]
            if idl >= 3:
                ac = '-' if _gear.is_standard(item) else f"+{_gear.ac_value(item)}"
                resists = self._kit_resist_str(item)
            else:
                ac, resists = '?', '?'
            return [name, src_tag, ac, mat, buc, wt, resists]

        if slug == 'accessories':
            slot_lbl = (getattr(item, 'slot', '') or '').replace('_', ' ').title()
            if idl >= 3:
                effect = self._kit_accessory_effect(item)
            else:
                effect = '?'
            return [name, src_tag, slot_lbl, buc, wt, effect]

        if slug == 'consumables':
            kind = type(item).__name__
            if idl >= 3:
                effect = self._kit_consumable_effect(item)
            else:
                effect = '?'
            # Most consumables don't carry BUC; show '-' when not applicable
            buc_show = buc if hasattr(item, 'buc') or hasattr(item, 'cursed') else '-'
            return [name, src_tag, kind, buc_show, wt, effect]

        if slug == 'valuables':
            import treasure as _tr
            n = max(1, int(getattr(item, 'count', 1) or 1))
            # Weight as the shop gives it (a gem weighs 0.01: "0.0" said nothing).
            return [name, src_tag, _tr.kind_label(item), str(n) if n > 1 else '',
                    f"{float(getattr(item, 'weight', 0) or 0):g}",
                    _tr.worth_short(self.player, item)]

        return [name, src_tag] + ['' for _ in range(6)]

    # --- small helpers for cell formatting ---

    def _kit_damage_str(self, w) -> str:
        d = getattr(w, 'damage', None)
        if d:
            return str(d)
        base = getattr(w, 'base_damage', None)
        if base is not None:
            return f"{base}"
        return '?'

    def _kit_avg_damage(self, w) -> float | None:
        # Dice notation "XdY+Z"
        d = getattr(w, 'damage', None)
        if d and 'd' in str(d):
            try:
                left, rest = str(d).split('d', 1)
                bonus = 0
                if '+' in rest:
                    sides, bonus_s = rest.split('+', 1)
                    bonus = int(bonus_s)
                elif '-' in rest:
                    sides, bonus_s = rest.split('-', 1)
                    bonus = -int(bonus_s)
                else:
                    sides = rest
                n = int(left); s = int(sides)
                return n * (s + 1) / 2 + bonus
            except (ValueError, IndexError):
                return None
        base = getattr(w, 'base_damage', None)
        if base is not None:
            try:
                return float(base)
            except (TypeError, ValueError):
                return None
        return None

    def _kit_weapon_special(self, w, idl: int = 5) -> str:
        bits = []
        # Which sums it asks: the one fact that decides whether a stronger
        # weapon is actually better in this player's hands.
        _tier = int(getattr(w, 'quiz_tier', 0) or 0)
        if _tier:
            bits.append(f"Tier {_tier} Sums")
        # Class mechanic FIRST -- the weapon's signature ability (Backstab,
        # Reach 2, Master Strike...). Shown once the weapon class is known.
        mech = getattr(w, 'class_mechanic', None)
        if mech:
            from combat import class_mechanic_info
            info = class_mechanic_info(mech)
            if info:
                bits.append(info[0])
        # Magical / unique extras need fuller identification (idl>=4).
        if idl >= 4:
            dt = getattr(w, 'damage_types', None) or []
            if dt and dt != ['slash'] and dt != ['pierce'] and dt != ['crush']:
                bits.append(' / '.join(_cap(d) for d in dt))     # "Pierce / Slash"
            if getattr(w, 'two_handed', False):
                bits.append('Two-Handed')
            # The weapon's own on-hit effects (it read ``unique_effect``,
            # a field no weapon has, so this never showed anything).
            for attr, label in (('stun_chance', 'Stun'), ('bleed_chance', 'Bleed'),
                                ('poison_chance', 'Poison'), ('burn_chance', 'Burn'),
                                ('confuse_chance', 'Confuse'),
                                ('counter_attack_chance', 'Strikes Back'),
                                ('lifesteal_percent', 'Lifesteal')):
                try:
                    v = float(getattr(w, attr, 0) or 0)
                except (TypeError, ValueError):
                    v = 0.0
                if v > 0:
                    pct = v * 100 if v <= 1 else v
                    bits.append(f"{label} {pct:.0f}%")
            _hit = RenderMixin._weapon_hit_effect(w)   # its own `effects` (Fear 25%)
            if _hit:
                bits.append(f"{_hit[2]} {_hit[1]:.0f}%")
        return ', '.join(bits) if bits else '-'

    @staticmethod
    def _kit_light_cell(item, idl: int) -> str:
        """The Kit's Powers cell for a light: 'Sight +3; 640 turns; lit'.
        A named light's own power shows once it is identified."""
        import lights as _lights
        bits = [f"Sight +{_lights.sight_of(item)}"]
        if idl >= 3 and _lights.power_of(item):
            bits.append(str((_lights.rules().get('powers_short') or {}).get(_lights.power_of(item), '')))
        if _lights.everlasting(item):
            bits.append("never burns out")
        elif not _lights.has_fuel(item):
            bits.append("dry" if _lights.fuel_kind(item) == 'oil' else "spent")
        else:
            bits.append(f"{_lights.fuel_left(item)} turns")
        if getattr(item, 'lit', False) and _lights.has_fuel(item):
            bits.append("lit")
        return '; '.join(b for b in bits if b)

    def _kit_resist_str(self, a) -> str:
        # A named piece's own resistances; a common body armour's (or tower
        # shield's) template forms and material elements (gear.piece_profile),
        # so the Kit's column compares them at a glance.
        # Damage taken, less or more ("slash -20%"): it printed the
        # multiplier ("slash 80%"), read as 80% resisted (item_powers.py).
        import item_powers as _ip
        return _ip.resist_cell(gear.piece_profile(a) or {})

    def _kit_accessory_effect(self, a) -> str:
        # A ring or amulet kind (rings.py): its kind and tier say it all.
        import rings as _rings
        _k = _rings.kind_of(a)
        if _k:
            from enchantments import ROMAN
            t = max(1, min(5, int(getattr(a, 'quiz_tier', 1) or 1)))
            return f"{_k['name']} {ROMAN[t - 1]}"
        fx = getattr(a, 'effects', None) or {}
        if not fx:
            return '-'
        parts = []
        if 'stat' in fx:
            parts.append(f"{fx['stat']} +{fx.get('amount', 0)}")
        if 'stat2' in fx:
            parts.append(f"{fx['stat2']} +{fx.get('amount2', 0)}")
        if worn_statuses(fx):
            parts.append(f"Grants {' and '.join(_cap(s) for s in worn_statuses(fx))}")
        return ', '.join(parts) if parts else '-'

    def _kit_armour_rows(self, item, short: bool = False) -> list:
        """The card's armour rows (bug bash 3.3.2): body armour and shields
        their AC (base plus plus); a minor piece what it guards and its
        enchantment; a ring or amulet kind its tier. Nothing for the rest."""
        import gear as _gear
        rows = []
        if _gear.is_core(item):
            rows.append(("AC", f"+{_gear.ac_value(item)}"))
            # How much magic its material holds (gear.enchant_cap_for), once
            # the material is known: the number would name it otherwise.
            _mid = getattr(item, 'material', None)
            if (_mid and not getattr(item, 'is_unique', False)
                    and _mid in getattr(self.player, 'known_materials', ())):
                rows.append(("Holds", f"Up to +{_gear.enchant_cap_for(item)}"))
        elif isinstance(item, Armor):
            import guards as _guards
            import enchantments as _ench
            g = _guards.guard_text(item, short=True)
            if g:
                rows.append(("Guards", g))
            lab = _ench.label(item)
            if lab:
                rows.append(("Enchant", lab))
        elif isinstance(item, Accessory) and getattr(item, 'kind', ''):
            from enchantments import ROMAN
            rows.append(("Tier", ROMAN[max(1, min(5, int(getattr(item, 'quiz_tier', 1)))) - 1]))
        return rows

    def _equip_delta_str(self, candidate) -> str:
        """Return a short "Δ +X dmg / -Y wt" string vs the currently equipped
        item in this candidate's slot, or '' if no comparable item exists.

        Reveals deltas only for fields the player has earned the right to see
        (re-uses _kit_visible_level). Pure side-effect-free string builder.
        """
        if isinstance(candidate, Weapon):
            # Against the weapon of its own kind: a bow against the ranged
            # weapon carried, a blade against the one in hand (Player.equip
            # decides by requires_ammo). It weighed every bow against the sword.
            if getattr(candidate, 'requires_ammo', None) is not None:
                equipped = getattr(self.player, 'ranged_weapon', None)
            else:
                equipped = self.player.weapon
            if equipped is candidate or equipped is None:
                return ''
            if self._kit_visible_level(candidate) < 3 or self._kit_visible_level(equipped) < 3:
                return ''
            c_avg = self._kit_avg_damage(candidate)
            e_avg = self._kit_avg_damage(equipped)
            if c_avg is None or e_avg is None:
                return ''
            d = c_avg - e_avg
            return self._fmt_delta(d, 'dmg', decimals=1)

        if isinstance(candidate, Shield):
            equipped = self.player.shield
            if equipped is candidate or equipped is None:
                return ''
            import gear as _gear_l
            if _gear_l.is_light(candidate) or _gear_l.is_light(equipped):
                # A light against what is in the off hand: its sight (a
                # shield lends none) against the AC given up.
                import lights as _lights
                d = _lights.sight_of(candidate) - (_lights.sight_of(equipped)
                                                   if _gear_l.is_light(equipped) else 0)
                return self._fmt_delta(d, 'sight') if d else ''
            if self._kit_visible_level(candidate) < 3 or self._kit_visible_level(equipped) < 3:
                return ''
            import gear as _gear
            d = _gear.ac_value(candidate) - _gear.ac_value(equipped)
            return self._fmt_delta(d, 'AC')

        if isinstance(candidate, Armor):
            from items import ARMOR_SLOTS
            slot = getattr(candidate, 'slot', '')
            if slot not in ARMOR_SLOTS:
                return ''
            idx = ARMOR_SLOTS.index(slot)
            equipped = self.player.armor_slots[idx]
            if equipped is candidate or equipped is None:
                return ''
            if self._kit_visible_level(candidate) < 3 or self._kit_visible_level(equipped) < 3:
                return ''
            import gear as _gear
            if _gear.is_core(candidate):
                d = _gear.ac_value(candidate) - _gear.ac_value(equipped)
                return self._fmt_delta(d, 'AC')
            # A minor piece gives no AC: weigh its enchantment against the worn
            # one's (levels, when it is the same enchantment).
            import enchantments as _ench
            same = (getattr(candidate, 'ench_id', '')
                    and getattr(candidate, 'ench_id', '') == getattr(equipped, 'ench_id', ''))
            if same:
                d = int(getattr(candidate, 'ench_level', 0)) - int(getattr(equipped, 'ench_level', 0))
                return self._fmt_delta(d, 'lvl')
            # Different enchantments: What It Does and Worn Now say each in
            # full (the bare name here said nothing).
            return ''

        if isinstance(candidate, Accessory):
            # Only useful when comparing same-stat accessories; otherwise
            # there's no shared dimension to compute a delta on.
            if self._kit_visible_level(candidate) < 3:
                return ''
            fx_c = getattr(candidate, 'effects', None) or {}
            stat_c = fx_c.get('stat')
            amt_c  = fx_c.get('amount', 0)
            if not stat_c:
                return ''
            # Find an equipped accessory affecting the same stat
            for slot_item in self.player.equipped_accessories:
                if slot_item is candidate:
                    continue
                if self._kit_visible_level(slot_item) < 3:
                    continue
                fx_e = getattr(slot_item, 'effects', None) or {}
                if fx_e.get('stat') == stat_c:
                    if stat_c in getattr(self.player, 'WORN_STATS', ()):
                        # Only the strongest of a stat counts
                        # (Player.sync_worn_stats): what wearing it adds.
                        d = self.player.worn_stat_gain(candidate, stat_c, worn=False)
                    else:
                        d = int(amt_c) - int(fx_e.get('amount', 0))
                    return self._fmt_delta(d, stat_c)
            return ''

        return ''

    def _fmt_delta(self, d, label: str, decimals: int = 0) -> str:
        if decimals:
            if abs(d) < 10 ** (-decimals):
                return f"Δ  {label}  (no change)"
            sign = '+' if d > 0 else '−'
            return f"Δ {sign}{abs(d):.{decimals}f} {label}"
        if d == 0:
            return f"Δ  {label}  (no change)"
        sign = '+' if d > 0 else '−'
        return f"Δ {sign}{abs(d)} {label}"

    def _kit_consumable_effect(self, c) -> str:
        # A coating or a thrown flask (coatings.py): what it does, short.
        import coatings as _coat_k
        _cs, _ts = _coat_k.coat_spec(c), _coat_k.throw_spec(c)
        if _cs or _ts:
            bits = []
            if _cs:
                _blows = _coat_k.coat_blows(getattr(self, 'player', None), _cs)   # Medea's
                bits.append(f"coat: {_coat_k.word(str(_cs['substance']))} x{_blows}")
            if _ts:
                bits.append(f"throw: {_ts.get('damage', 0)} {_ts.get('damage_type', '')}")
            return ', '.join(bits)
        # A scroll, potion, wand or spellbook: what it does, short (it showed
        # the code name and its dice, "heal (2d4)"; item_words.py).
        import item_words as _iw_k
        if _iw_k.covers(c):
            return _iw_k.short_line(c, getattr(self, 'player', None),
                                    buc_known=self._copy_buc_known(c)) or '-'
        # An ingredient: what it is rich in, so which cook-menu tab its
        # dishes sit in, and how many dishes call for it.
        if getattr(c, 'item_class', '') == 'ingredient':
            import kitchen
            return kitchen.nature_line(getattr(c, 'id', ''))
        # Food
        if hasattr(c, 'sp_restore'):
            bits = [f"+{self._food_sp(c)} SP"]
            if getattr(c, 'hp_restore', 0):
                bits.append(f"+{c.hp_restore} HP")
            # Its own gift in words ("Wisdom +1"): it printed the code
            # name ("random_stat"; item_powers.py).
            import item_powers as _ip_c
            _gift = _ip_c.food_bonus_cell(c)
            if _gift:
                bits.append(_gift)
            import kitchen
            _uses = len(kitchen.dishes_with(getattr(c, 'id', '')))
            if _uses:
                bits.append(f"in {_uses} dishes")
            return ', '.join(bits)
        return '-'

    # ------------------------------------------------------------------
    # Discoveries panel  (J key)
    # ------------------------------------------------------------------

    def _draw_discoveries_panel(self):
        """Player-growth record. Pure tally of what's been done. No spoilers.

        Rows are tables, not space-padded strings: a row is a ``label\tvalue``
        string (cells split on tabs) drawn as aligned columns, a
        ``('head', ...)`` tuple is a table header, '' a gap. The section rail
        shows each section's first figure in full, wrapping when it is long
        (it used to be clipped: "Total answered: 9 (4")."""
        panel = self._ui_modal_panel("DISCOVERIES - YOUR RECORD",
                                     border_color=FP.GOLD,
                                     max_w=1320,
                                     max_h=720)
        body = self._ui_modal_body(panel)
        sections = self._discoveries_sections()
        if not sections:
            self._ui_wrap_text("No discoveries recorded yet.", self.font_md,
                               FP.FADED_TEXT, body)
            self._ui_footer(panel, "ESC: close")
            return

        gutter = S(14)
        rail_w = min(S(300), max(S(245), int(body.w * 0.26)))
        rail_rect = pygame.Rect(body.x, body.y, rail_w, body.h)
        detail_rect = pygame.Rect(rail_rect.right + gutter, body.y,
                                  body.w - rail_w - gutter, body.h)
        rail_body = self._ui_subpanel(rail_rect, "Record Sections")
        detail_body = self._ui_subpanel(detail_rect, "Run Record")

        sel = max(0, min(getattr(self, '_disc_sel', 0), len(sections) - 1))
        self._disc_sel = sel
        head_f = get_font('body', 17, bold=True)
        sub_f = get_font('body', 16)
        row_w = rail_body.w - S(10)
        summaries = []
        for _header, rows in sections:
            first = next((r for r in rows if isinstance(r, str) and r.strip()), "")
            cells = [c.strip() for c in first.split('\t') if c.strip()]
            if len(cells) > 1:
                cells[1] = cells[1].split(' (')[0]      # the figure, not its breakdown
            summaries.append(' '.join(cells[:2]))
        sub_lines = [self._wrap_text(t, sub_f, row_w - S(20)) or [''] for t in summaries]
        n_sub = max(1, min(2, max(len(x) for x in sub_lines)))
        row_h = S(14) + head_f.get_height() + n_sub * (sub_f.get_height() + S(1)) + S(10)
        visible = max(1, rail_body.h // row_h)
        scroll = max(0, min(sel, max(0, len(sections) - visible)))
        if sel >= scroll + visible:
            scroll = sel - visible + 1

        y = rail_body.y
        for idx, (header, rows) in enumerate(sections[scroll:scroll + visible],
                                             start=scroll):
            rect = pygame.Rect(rail_body.x, y, row_w, row_h - S(7))
            selected = idx == sel
            self._ui_row(rect, selected,
                         fill=(35, 43, 82) if selected else FP.MIDNIGHT,
                         border=FP.GOLD if selected else FP.GOLD_DARK, radius=6)
            bg = KT.SELECTED if selected else KT.RAISED
            self._ui_blit_text(header.title(), head_f,
                               readable(FP.GOLD_BRIGHT if selected else FP.BODY_TEXT, bg),
                               rect.x + S(10), rect.y + S(6), max_width=rect.w - S(20))
            ly = rect.y + S(8) + head_f.get_height()
            for line in sub_lines[idx][:n_sub]:
                self._ui_blit_text(line, sub_f, readable(FP.FADED_TEXT, bg),
                                   rect.x + S(10), ly)
                ly += sub_f.get_height() + S(1)
            y += row_h

        header, rows = sections[sel]
        flat = self._disc_table_lines(header, rows, detail_body.w - S(14))
        self._disc_scroll = self._ui_draw_scroll_lines(
            flat, self.font_sm, FP.BODY_TEXT, detail_body,
            getattr(self, '_disc_scroll', 0), line_gap=5)
        self._ui_footer(panel, "Up/Down: section   PgUp/PgDn: scroll record   ESC: close")

    def _disc_table_lines(self, header, rows, width):
        """The detail pane's lines for one Discoveries section: tab-separated
        rows set as aligned table columns (each run of table rows shares its
        column widths); the last column wraps if the row is too wide."""
        f = self.font_sm
        hf = get_font('body', 18, bold=True)
        out = [(header.title(), FP.GOLD_PALE, get_font('heading', 24)),
               ("", FP.BODY_TEXT, f)]
        groups, cur = [], []
        for r in rows:
            is_head = isinstance(r, tuple)
            text = r[1] if is_head else str(r)
            if '\t' in text:
                cur.append((is_head, [c.strip() for c in text.split('\t')]))
                continue
            if cur:
                groups.append(('table', cur))
                cur = []
            groups.append(('text', text.strip()))
        if cur:
            groups.append(('table', cur))
        gap = S(18)
        for kind, g in groups:
            if kind == 'text':
                if not g:
                    out.append(("", FP.BODY_TEXT, f))
                else:
                    for line in self._ui_text_lines(g, f, width):
                        out.append((line, FP.BODY_TEXT, f))
                continue
            n = max(len(c) for _h, c in g)
            widths = [0] * n
            for is_head, cells in g:
                fnt = hf if is_head else f
                for k, c in enumerate(cells[:-1] if len(cells) == n else cells):
                    widths[k] = max(widths[k], fnt.size(c)[0])
            for is_head, cells in g:
                fnt = hf if is_head else f
                col = FP.GOLD_BRIGHT if is_head else FP.BODY_TEXT
                out.append(('__cells__', cells, widths, gap, fnt, col, width))
        return out

    def _discoveries_sections(self):
        """Return list of (section_title, [row_string, ...]) tuples.

        Reads only data the game is actually tracking; pulls from the player
        for per-run sets (known_*, masteries, quirks) and from Game-level
        counters (correct_answers, missed_questions) for journey state. Karma
        is deliberately not shown.
        """
        p = self.player
        sections = []

        # --- Quiz performance: totals + per-subject breakdown ---
        right_total = int(getattr(self, 'correct_answers', 0) or 0)
        wrong_total = int(getattr(self, 'wrong_answers', 0) or 0)
        total = right_total + wrong_total
        acc = (right_total / total * 100) if total else 0.0
        quiz_rows = [
            f"Total answered:\t{total} ({right_total} right, {wrong_total} wrong, {acc:.0f}%)",
        ]
        # Per-subject + per-tier breakdown if tracking is active
        qstats = getattr(self, 'quiz_stats', {}) or {}
        # Per-run tier-clear: a cleared (subject, tier) auto-succeeds, so mark
        # it CLEARED here instead of a hit ratio -- the badge the player
        # earns for clearing a whole tier.
        quiz_engine = getattr(self, 'quiz_engine', None)
        mastered = quiz_engine.mastered_tiers() if quiz_engine else set()
        if qstats:
            quiz_rows.append("")
            quiz_rows.append(('head', "Subject\tRight\tWrong\tScore\tBy tier"))
            for subj in sorted(qstats.keys()):
                d = qstats[subj] or {}
                r = int(d.get('correct', 0))
                w = int(d.get('wrong', 0))
                t = r + w
                a = (r / t * 100) if t else 0.0
                tier_bits = []
                for ti in range(1, 6):
                    if (subj, ti) in mastered:
                        tier_bits.append(f"Tier {ti} cleared")
                        continue
                    tr = int(d.get(f't{ti}c', 0))
                    tw = int(d.get(f't{ti}w', 0))
                    if tr + tw > 0:
                        tier_bits.append(f"Tier {ti}: {tr}/{tr+tw}")
                name = 'AI' if subj == 'ai' else proper_name(str(subj).replace('_', ' '))
                quiz_rows.append(f"{name}\t{r}\t{w}\t{a:.0f}%\t{', '.join(tier_bits) or '-'}")
        sections.append(("QUIZ PERFORMANCE", quiz_rows))

        # --- Identification ---
        known_ids = getattr(p, 'known_item_ids', set()) or set()
        total_ids = int(getattr(p, 'total_identifies', 0) or 0)
        mantle = bool(getattr(p, 'philosophers_mantle', False))
        id_rows = [
            f"Identified:\t{total_ids}",
            f"Item types learned:\t{len(known_ids)}",
        ]
        if mantle:
            id_rows.append("Mantle of the Philosopher:\tgranted")
        sections.append(("IDENTIFICATION", id_rows))

        # --- Bestiary ---
        seen = getattr(p, 'known_monster_ids', set()) or set()
        studied = getattr(p, 'studied_monster_ids', set()) or set()
        import family_lore
        fam = family_lore.summary(p)
        best_rows = [
            f"Monsters seen:\t{len(seen)}",
            f"Monsters studied:\t{len(studied)}",
            f"Families known:\t{fam['known']}",
            f"Families mastered:\t{fam['mastered']}",
        ]
        if fam['circles']:
            best_rows.append(f"Circles complete:\t{len(fam['circles'])}")
        if fam['loremaster']:
            best_rows.append("Loremaster:\tYes")
        sections.append(("BESTIARY", best_rows))

        # --- Faith --- (no karma number: how the soul stands is a discovery,
        # hinted at in Recall Lore; only the Judgment card shows it. Brandon,
        # DEEDS_KARMA_DESIGN decision 1.)
        boons = int(getattr(p, 'prayer_boon_count', 0) or 0)
        sections.append(("FAITH", [
            f"Prayer boons:\t{boons}",
        ]))

        # --- Spells & magic ---
        spells = getattr(p, 'known_spells', {}) or {}
        hack_count = int(getattr(p, 'hack_reality_count', 0) or 0)
        magic_rows = [
            f"Spells learned:\t{len(spells)}",
        ]
        if hack_count > 0:
            magic_rows.append(f"Reality hacks claimed:\t{hack_count}")
        sections.append(("MAGIC", magic_rows))

        # --- Journey ---
        from boss_levels import is_side_floor
        deepest = int(getattr(p, 'deepest_floor_reached',
                              getattr(self, 'dungeon_level', 1)) or 1)
        current = int(getattr(self, 'dungeon_level', 1) or 1)
        sections.append(("JOURNEY", [
            # On a side floor the place, not "999" (JNL-07).
            f"Current floor:\t{floor_label(current) if is_side_floor(current) else current}",
            f"Deepest floor:\t{deepest}",
        ]))

        # --- Quirks (counts only — names of unlocked quirks could spoil) ---
        unlocked = getattr(p, 'unlocked_quirks', set()) or set()
        sections.append(("QUIRKS", [
            f"Quirks unlocked:\t{len(unlocked)}",
        ]))

        return sections

    def _draw_wand_menu(self):
        entries = []
        for i, item in enumerate(self.wand_menu_items):
            charge_color = (
                FP.SUCCESS_TEXT if item.charges > item.max_charges // 2
                else FP.WARNING_TEXT if item.charges > 0
                else FP.DANGER_TEXT_LIGHT
            )
            charge_text = f"Charges: {item.charges}/{item.max_charges}"
            if self._item_is_known(item):
                # What it does, in a phrase (item_words.py): it was the code
                # name ("Effect: Fire Bolt").
                import item_words as _iw_w
                charge_text += " | " + _iw_w.short_line(item, self.player,
                                                         buc_known=self._copy_buc_known(item))
            entries.append({
                'name': self._display_name(item),
                'detail': charge_text,
                'key': self._menu_letter(i),
                'icon': item,
                'detail_color': charge_color,
                'badge': 'SCIENCE',
                'badge_color': FP.CYAN_ACCENT,
            })
        selected = self._menu_clamp_selection('_wand_sel', len(entries))
        self._draw_fast_picker(
            title="ZAP WAND",
            entries=entries,
            selected=selected,
            subtitle="Nearest visible monster: auto-targeted",
            hint="Up/Down: move   Enter or a-z: zap   ESC: cancel",
            border_color=FP.ARCANE_BRIGHT,
        )

    def _draw_spell_menu(self):
        """M: the known spells in groups by what they do, one line each (its
        letter for the run, its book, name, reach, tier and cost), the
        highlighted one in full in the pane (spell_groups.py, picker_rows.py)."""
        import spell_groups
        entries = []
        letters = spell_groups.sync_letters(self.player)
        # What the body armour does to a spell's cost (gear.casting_mult): said
        # in the pane, so the number that is charged is the one shown.
        import gear as _ap_sp
        _tax = _ap_sp.casting_mult(self.player)
        _tax_note = f" (x{_tax:g} in metal armour)" if _tax > 1.0 else ""
        dim = get_font('body', 16)
        for i, spell_id in enumerate(self.spell_menu_items):
            spell = LEARNABLE_SPELLS.get(spell_id, {})
            mp_cost = spell.get('mp_cost', '?')
            try:
                mp_cost = self.player.spell_mp_cost(int(mp_cost))
            except (TypeError, ValueError):
                pass
            try:
                can_cast = self.player.mp >= int(mp_cost)
            except (TypeError, ValueError):
                can_cast = True
            tier = int(spell.get('quiz_tier', 1) or 1)
            tier_color = [
                (180, 180, 180), (100, 200, 255), (255, 180, 80),
                (200, 80, 255), (255, 100, 100),
            ][min(max(tier - 1, 0), 4)]

            class _SpellIcon:
                def __init__(self2, sid, tc):
                    self2.id = sid
                    self2.color = list(tc)
                    self2.symbol = '*'

            spellbook_id = f"spellbook_{spell_id.replace('_spell', '')}"
            # An aimed spell says how far it goes (spells.SPELL_REACH).
            from spells import reach_words, spell_reach
            reach_w = reach_words(spell_reach(spell)) if spell.get('needs_target') else ''
            reach = f" | Reach: {reach_w}" if reach_w else ""
            details = [(f"Cost: {mp_cost} MP{_tax_note}", FP.BODY_TEXT if can_cast
                        else FP.DANGER_TEXT_LIGHT, dim)]
            if reach_w:
                details.append((f"Reach: {reach_w}", FP.FADED_TEXT, dim))
            details += [(f"Science question: tier {tier}", tier_color, dim), '',
                        (spell.get('desc', ''), FP.BODY_TEXT, None), '',
                        # Intelligence lengthens effects (and widens Light); it
                        # never lengthened how far an aimed spell goes.
                        ("Effects last longer with Intelligence.", FP.FADED_TEXT, dim)]
            entries.append({
                'name': spell.get('name', '?'),
                'detail': f"Tier {tier} | {mp_cost} MP{_tax_note}{reach} | {spell.get('desc', '')}",
                'details': details,
                'group': spell_groups.group_of(spell_id, spell),
                'cols': [(reach_w, FP.FADED_TEXT), (f"T{tier}", tier_color)],
                'key': letters.get(spell_id, ''),
                'icon': _SpellIcon(spellbook_id, tier_color),
                'name_color': FP.BODY_TEXT if can_cast else FP.DANGER_TEXT_LIGHT,
                'detail_color': tier_color,
                'badge': f"{mp_cost} MP",
                'badge_color': FP.BODY_TEXT if can_cast else FP.DANGER_TEXT_LIGHT,
            })
        selected = self._menu_clamp_selection('_spell_sel', len(entries))
        self._draw_fast_picker(
            title="CAST SPELL",
            entries=entries,
            selected=selected,
            subtitle=f"MP: {self.player.mp}/{self.player.max_mp}",
            hint=("Up/Down: move   Tab: next group   Enter or letter: cast   ESC: cancel"
                  if len(entries) > 1 else "Enter or letter: cast   ESC: cancel"),
            border_color=FP.ARCANE_BRIGHT,
        )

    def _draw_boon_menu(self):
        """A gate boss's three gifts: name, what it gives, one line each."""
        import boons
        from fantasy_ui import get_font
        kind = getattr(self, '_boon_kind', None)
        offer = boons.offer_for(kind) if kind else None
        if not offer:
            return
        draw_overlay(self.screen, 210)

        font_title = get_font('heading', 24)
        font_name  = get_font('body', 20, bold=True)
        font_body  = get_font('body', 15)
        font_hint  = get_font('body', 16)
        gifts = offer.get('gifts') or []
        quest_line = offer.get('quest_line') if boons.solved_quest(self.player, kind) else ''
        if kit_on():
            _kit_option_card(
                self.screen, str(offer.get('title', 'Three Gifts')),
                [{'key': str(i + 1),
                  'name': f"{g['name']}   ({boons.describe(self.player, kind, g)})",
                  'text': g.get('text', '')} for i, g in enumerate(gifts)],
                "1-3: take one gift   //   The other two are lost for good",
                border=FP.GOLD, overlay=0, min_w=780, note=quest_line or '',
                note_color=FP.GOLD)
            return

        # Wide enough for its widest line (see _draw_prayer_menu).
        need = max([font_name.size(f"{i + 1}.  {g['name']}   "
                                   f"({boons.describe(self.player, kind, g)})")[0] + S(40)
                    for i, g in enumerate(gifts)]
                   + [font_body.size(g.get('text', ''))[0] + S(72) for g in gifts]
                   + [font_body.size(quest_line)[0] + S(72) if quest_line else 0])
        bw = min(max(S(780), need + S(36)), layout.WINDOW_W - S(48))
        row_h = font_name.get_height() + font_body.get_height() + S(18)
        bh = S(96) + row_h * len(gifts) + (font_body.get_height() + S(14) if quest_line else 0) + S(44)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2
        pygame.draw.rect(self.screen, (16, 12, 6), (bx, by, bw, bh), border_radius=8)
        pygame.draw.rect(self.screen, FP.GOLD, (bx, by, bw, bh), 3, border_radius=8)
        pygame.draw.rect(self.screen, (110, 82, 20),
                         (bx + 4, by + 4, bw - 8, bh - 8), 1, border_radius=6)

        title = font_title.render(str(offer.get('title', 'Three Gifts')).upper(),
                                  True, FP.GOLD_BRIGHT)
        self.screen.blit(title, (bx + (bw - title.get_width()) // 2, by + S(22)))
        pygame.draw.line(self.screen, FP.GOLD,
                         (bx + S(32), by + S(60)), (bx + bw - S(32), by + S(60)), 1)

        y = by + S(78)
        for i, gift in enumerate(gifts):
            head = f"{i + 1}.  {gift['name']}   ({boons.describe(self.player, kind, gift)})"
            self.screen.blit(font_name.render(head, True, FP.GOLD_BRIGHT), (bx + S(40), y))
            y += font_name.get_height() + S(2)
            self.screen.blit(font_body.render(gift.get('text', ''), True, FP.BODY_TEXT),
                             (bx + S(72), y))
            y += font_body.get_height() + S(16)
        if quest_line:
            line = font_body.render(quest_line, True, FP.GOLD)
            self.screen.blit(line, (bx + (bw - line.get_width()) // 2, y))

        hint = font_hint.render(
            "Press 1, 2 or 3 to take one  //  the other two are lost for good",
            True, FP.HINT_TEXT)
        self.screen.blit(hint, (bx + (bw - hint.get_width()) // 2, by + bh - S(28)))

    def _draw_prayer_menu(self):
        """Which prayer? One numbered line each, with what it asks for."""
        from fantasy_ui import get_font
        draw_overlay(self.screen, 200)

        choices = self._prayer_choices()
        _title_of = getattr(self, '_prayer_menu_title', None)
        title = _title_of() if callable(_title_of) else "You Kneel. What Do You Ask?"
        # A row the hero cannot take now (the offering out of reach, or God
        # refusing it) is drawn dim; its line says why.
        def _row_color(pr):
            return FP.GOLD_BRIGHT if pr.get('enabled', True) else FP.HINT_TEXT
        if kit_on():
            rows = []
            for i, pr in enumerate(choices):
                row = {'key': str(i + 1), 'name': pr['name'], 'text': pr['asks']}
                if not pr.get('enabled', True):
                    row['name_color'] = FP.HINT_TEXT
                rows.append(row)
            _kit_option_card(
                self.screen, title, rows,
                f"1-{max(1, len(choices))}: pray   //   Esc: rise without praying",
                border=FP.GOLD, overlay=0, min_w=700)
            return
        font_title = get_font('heading', 24)
        font_name  = get_font('body', 20, bold=True)
        font_body  = get_font('body', 15)
        font_hint  = get_font('body', 16)

        # Wide enough for its widest line: font widths do not grow exactly
        # with the UI scale (Consolas 23 px is a touch wider than 1.5 x 15 px).
        need = max([font_name.size(f"{i + 1}.  {pr['name']}")[0] + S(40)
                    for i, pr in enumerate(choices)]
                   + [font_body.size(pr['asks'])[0] + S(72) for pr in choices] + [0])
        bw = min(max(S(700), need + S(36)), layout.WINDOW_W - S(48))
        row_h = font_name.get_height() + font_body.get_height() + S(18)
        bh = S(96) + row_h * len(choices) + S(44)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2
        pygame.draw.rect(self.screen, (16, 12, 6), (bx, by, bw, bh), border_radius=8)
        pygame.draw.rect(self.screen, FP.GOLD, (bx, by, bw, bh), 3, border_radius=8)
        pygame.draw.rect(self.screen, (110, 82, 20),
                         (bx + 4, by + 4, bw - 8, bh - 8), 1, border_radius=6)

        title = font_title.render(title.upper(), True, FP.GOLD_BRIGHT)
        self.screen.blit(title, (bx + (bw - title.get_width()) // 2, by + S(22)))
        pygame.draw.line(self.screen, FP.GOLD,
                         (bx + S(32), by + S(60)), (bx + bw - S(32), by + S(60)), 1)

        y = by + S(78)
        for i, prayer in enumerate(choices):
            name = font_name.render(f"{i + 1}.  {prayer['name']}", True, _row_color(prayer))
            self.screen.blit(name, (bx + S(40), y))
            y += font_name.get_height() + S(2)
            asks = font_body.render(prayer['asks'], True, FP.BODY_TEXT)
            self.screen.blit(asks, (bx + S(72), y))
            y += font_body.get_height() + S(16)

        hint = font_hint.render(
            "Press the number to pray  //  Esc: rise without praying",
            True, FP.HINT_TEXT)
        self.screen.blit(hint, (bx + (bw - hint.get_width()) // 2, by + bh - S(28)))

    def _draw_ask_prompt(self):
        """The small yes / no prompt (game_dressing._ask): Keep dressing?,
        attune again?, put a kit on. Drawn lightly over the map, so what
        stopped the dressing can still be seen."""
        data = getattr(self, '_ask_data', None) or {}
        opts = [{'key': k, 'name': n, 'text': t}
                for k, n, t, _cb in (data.get('options') or ())]
        keys = ' / '.join(o['key'] for o in opts) or 'Y / N'
        _kit_option_card(self.screen, data.get('title', ''), opts,
                         f"{keys}: choose   Enter: {opts[0]['name'] if opts else 'yes'}   "
                         f"Esc: {data.get('esc') or 'close'}",
                         lines=list(data.get('lines') or ()), border=FP.GOLD,
                         overlay=150, min_w=640)

    def _draw_loadouts(self):
        """Shift+E: the three saved kits (game_dressing.py, loadouts.py). The
        kits on the left with the turns each takes to put on; the chosen
        kit's pieces on the right, and what would be skipped."""
        from loadouts import KIT_COUNT
        kits = self._kits()
        sel = max(0, min(getattr(self, '_loadout_sel', 0), KIT_COUNT - 1))
        naming = getattr(self, '_loadout_naming', None)
        panel = self._ui_modal_panel("LOADOUTS", border_color=FP.GOLD,
                                     max_w=1180, max_h=700)
        body = self._ui_modal_body(panel)
        gutter = S(14)
        left_w = max(S(300), min(S(420), int(body.w * 0.38)))
        left = pygame.Rect(body.x, body.y, left_w, body.h)
        right = pygame.Rect(left.right + gutter, body.y, body.w - left_w - gutter, body.h)
        lbody = self._ui_subpanel(left, "Saved Kits")
        rbody = self._ui_subpanel(right, "Pieces")
        name_f = get_font('body', 20, bold=True)
        line_f = get_font('body', 17)
        lead = S(4)
        row_h = S(12) + name_f.get_height() + lead + line_f.get_height() + S(12)
        y = lbody.y
        for i, kit in enumerate(kits):
            plan = self._kit_plan(i)
            selected = i == sel
            rect = pygame.Rect(lbody.x, y, lbody.w - S(4), row_h)
            self._ui_row(rect, selected,
                         fill=(35, 43, 82) if selected else FP.MIDNIGHT,
                         border=FP.GOLD if selected else FP.ARCANE_DIM, radius=6)
            bg = KT.SELECTED if selected else KT.RAISED
            title = f"{i + 1}  {kit['name']}"
            if selected and naming is not None:
                title = f"{i + 1}  {naming}_"
            tw = rect.w - S(24)
            nf, ntext = self._fit_line(title, tw, (20, 18, 16))
            self.screen.blit(nf.render(ntext, True, readable(
                FP.GOLD_BRIGHT if selected else FP.GOLD_PALE, bg)), (rect.x + S(12), rect.y + S(12)))
            n = len(kit.get('pieces') or {})
            off = len(plan['missing']) + len(plan['refused'])
            if not n:
                sub = "Empty: dress, then S saves it"
            elif plan['already']:
                sub = f"{n} piece{'s' if n != 1 else ''}: what you wear now"
            elif not plan['steps']:
                sub = f"{n} piece{'s' if n != 1 else ''}: {off} cannot go on now"
            else:
                t = plan['turns']
                sub = (f"{n} piece{'s' if n != 1 else ''}: "
                       f"{t} turn{'s' if t != 1 else ''} to change")
                if off:
                    sub += f", {off} stay{'s' if off == 1 else ''} off"
            sf, stext = self._fit_line(sub, tw, (17, 16, 15))
            self.screen.blit(sf.render(stext, True, readable(FP.BODY_TEXT, bg)),
                             (rect.x + S(12), rect.y + S(12) + name_f.get_height() + lead))
            y += row_h + S(8)
        note = ("A kit holds the very pieces you saved. Changing into it takes the "
                "turns of each piece that changes (taking off what is in its way "
                "counted in); a piece must be in your pack, and known by hand.")
        self._ui_wrap_text(note, line_f, readable(FP.FADED_TEXT, KT.RAISED),
                           pygame.Rect(lbody.x + S(4), y + S(6), lbody.w - S(8),
                                       max(0, lbody.bottom - y - S(6))))
        # The chosen kit's pieces, two columns when they need it; beside
        # each, what changing into the kit does to it ("3 turns", "On now").
        plan = self._kit_plan(sel)
        rows = self._kit_rows(sel, plan)
        y = rbody.y
        if not rows:
            self._ui_wrap_text("Nothing saved here yet. Put on what you want, open this "
                               "screen and press S.", line_f,
                               readable(FP.FADED_TEXT, KT.RAISED), rbody)
        else:
            lab_w = max(line_f.size(lab)[0] for lab, _n, _c in rows) + S(14)
            cost_w = max(line_f.size(c)[0] for _l, _n, c in rows) + S(12)
            cols = 2 if len(rows) * (line_f.get_height() + S(6)) > rbody.h - S(110) else 1
            col_w = (rbody.w - S(12) * (cols - 1)) // cols
            per = (len(rows) + cols - 1) // cols
            for idx, (lab, nm, cst) in enumerate(rows):
                c, r = divmod(idx, per)
                x = rbody.x + c * (col_w + S(12))
                yy = y + r * (line_f.get_height() + S(6))
                self.screen.blit(line_f.render(lab, True, readable(FP.FADED_TEXT, KT.RAISED)),
                                 (x, yy))
                nf, ntext = self._fit_line(nm, max(S(40), col_w - lab_w - cost_w), (17, 16, 15))
                self.screen.blit(nf.render(ntext, True, readable(FP.BODY_TEXT, KT.RAISED)),
                                 (x + lab_w, yy))
                col = (FP.WARNING_TEXT if cst in ('Not carried', 'Stays off')
                       else FP.FADED_TEXT if cst in ('On now', 'At your back', 'No time')
                       else FP.GOLD_PALE)
                cs = line_f.render(cst, True, readable(col, KT.RAISED))
                self.screen.blit(cs, (x + col_w - cs.get_width() - S(4), yy))
            y += per * (line_f.get_height() + S(6)) + S(10)
            total = self._kit_change_text(plan)
            if total and y < rbody.bottom:
                y = self._ui_wrap_text(total, line_f, readable(FP.GOLD_PALE, KT.RAISED),
                                       pygame.Rect(rbody.x, y, rbody.w, rbody.bottom - y)) + S(4)
            notes = []
            if plan['missing']:
                notes.append(("Not with you, so skipped: " + ', '.join(
                    self._bare_name(it) for it in plan['missing']) + '.', FP.WARNING_TEXT))
            for it, why in plan['refused']:
                notes.append((f"Stays off: {self._bare_name(it)} ({why}).", FP.WARNING_TEXT))
            for text, col in notes:
                if y >= rbody.bottom:
                    break
                y = self._ui_wrap_text(text, line_f, readable(col, KT.RAISED),
                                       pygame.Rect(rbody.x, y, rbody.w, rbody.bottom - y)) + S(4)
        if naming is not None:
            hint = "Type a name   Enter: keep   Esc: cancel"
        else:
            hint = ("1-3: choose   Enter: put on   S: save what you wear   N: rename   "
                    "Esc: close")
        self._ui_footer(panel, hint)

    def _draw_intercession_prompt(self):
        """v2.13.0: Y/N confirm popup for Divine Intercession. Terse,
        heavy-lidded warning styling — this is the one big ask per run."""
        from fantasy_ui import get_font
        draw_overlay(self.screen, 200)
        if kit_on():
            _kit_option_card(
                self.screen, "Divine Intercession",
                [{'key': 'Y', 'name': 'Seek intercession from God',
                  'text': 'One attempt per run. Success asks much. Failure smites all.'},
                 {'key': 'N', 'name': 'Step back', 'text': 'Rise and keep your one chance.',
                  'name_color': FP.HINT_TEXT}],
                "Y / N: choose   Esc: step back",
                lines=["Do you seek intercession from God?"],
                border=FP.GOLD, overlay=0, min_w=620)
            return

        bw, bh = S(620), S(260)
        bx = (layout.WINDOW_W - bw) // 2
        by = (layout.WINDOW_H - bh) // 2

        # Dark parchment with gold trim — divine, weighty.
        pygame.draw.rect(self.screen, (16, 12, 6), (bx, by, bw, bh), border_radius=8)
        pygame.draw.rect(self.screen, FP.GOLD, (bx, by, bw, bh), 3, border_radius=8)
        pygame.draw.rect(self.screen, (110, 82, 20),
                         (bx + 4, by + 4, bw - 8, bh - 8), 1, border_radius=6)

        font_title = get_font('heading', 24)
        font_body  = get_font('body', 18)
        font_hint  = get_font('body', 16)

        title_surf = font_title.render("DIVINE INTERCESSION", True, FP.GOLD_BRIGHT)
        self.screen.blit(title_surf,
                         (bx + (bw - title_surf.get_width()) // 2, by + S(24)))

        pygame.draw.line(self.screen, FP.GOLD,
                         (bx + S(32), by + S(62)), (bx + bw - S(32), by + S(62)), 1)

        lines = [
            "Do you seek intercession from God? (y/n)",
            "",
            "One attempt per run.",
            "Success asks much. Failure smites all.",
        ]
        y = by + S(84)
        for line in lines:
            surf = font_body.render(line, True, FP.BODY_TEXT)
            self.screen.blit(surf, (bx + (bw - surf.get_width()) // 2, y))
            y += font_body.get_height() + S(6)

        hint = font_hint.render(
            "Y: seek intercession  //  N or Esc: step back",
            True, FP.HINT_TEXT)
        self.screen.blit(hint, (bx + (bw - hint.get_width()) // 2,
                                by + bh - S(28)))

    def _draw_scroll_menu(self):
        tab_items = self._get_scroll_tab_items()
        entries = []
        for i, item in enumerate(tab_items):
            is_book = isinstance(item, Spellbook)
            # What it does, in a phrase (item_words.py): it was the code name
            # ("Effect: Heal"), or "teaches: Fire Spark  3 MP".
            import item_words as _iw_r
            if is_book:
                known = item.spell_id in self.player.known_spells
                if known:
                    detail_text = f"[KNOWN] {item.spell_name}"
                elif self._item_is_known(item):
                    detail_text = _iw_r.short_line(item, self.player)
                else:
                    detail_text = "spellbook"
            else:
                if self._item_is_known(item):
                    detail_text = _iw_r.short_line(item, self.player,
                                                   buc_known=self._copy_buc_known(item))
                else:
                    detail_text = "unknown effect"
            entries.append({
                'name': self._display_name(item),
                'detail': detail_text,
                'key': self._menu_letter(i),
                'icon': item,
                'badge': 'KNOWN' if is_book and item.spell_id in self.player.known_spells else '',
                'badge_color': FP.SUCCESS_TEXT,
                'details': self._menu_item_detail_lines(
                    item,
                    "Read this spellbook or scroll. A grammar quiz may be required."),
            })

        _scroll_counts = [sum(1 for it in self.scroll_menu_items if filt(it))
                          for _, filt in self._SCROLL_TABS]
        selected = self._menu_clamp_selection('_scroll_sel', len(tab_items))
        context = self._menu_base_context([
            ("READING", FP.GOLD_BRIGHT, self.font_sm),
            ("Scrolls and spellbooks use grammar questions.", FP.BODY_TEXT, self.font_sm),
            ("Unknown writings show their unidentified appearance until studied.",
             FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="READ",
            entries=entries,
            selected=selected,
            context_lines=context,
            tabs=self._SCROLL_TABS,
            active_tab=self._scroll_tab,
            tab_counts=_scroll_counts,
            hint="Left/Right: tab   Up/Down: move   Enter or a-z: read   ESC: cancel",
            border_color=FP.GOLD,
            scroll_attr='_scroll_scroll',
        )

    def _draw_identify_menu(self):
        entries = []
        from items import item_id_tier
        for i, (item, is_g, is_c) in enumerate(self.identify_menu_items):
            tier = item_id_tier(item)
            if isinstance(item, Corpse):
                detail_text = f"Corpse lore | ID tier {tier}"
            else:
                type_label = item.item_class.replace('_', ' ').title()
                detail_text = f"{type_label} | ID tier {tier}"
            # Only an item NOT in the pack is tagged (a "PACK" tag on every
            # row was noise: VISUAL_REVIEW, menu_identify).
            source = "On Ground" if is_g else ""
            if is_c:
                source = "Corpse"
            entries.append({
                'name': self._display_name(item),
                'detail': detail_text,
                'key': self._menu_letter(i),
                'icon': item,
                'name_color': FP.GOLD_PALE if is_g else FP.BODY_TEXT,
                'badge': source,
                'badge_color': FP.WARNING_TEXT if is_g else FP.GOLD_BRIGHT,
                'details': self._menu_item_detail_lines(
                    item,
                    ("Reveal this item, and every unknown thing of its sort you carry."
                     if getattr(self, '_scroll_identify_reach', '') == 'sort'
                     else "Reveal this item, and every other of its kind.")
                    if getattr(self, '_scroll_identify_pending', False)
                    else "Answer ONE philosophy question at the item's tier. "
                         "Every other of its kind is known with it."),
            })

        selected = self._menu_clamp_selection('_identify_sel', len(entries))
        has_shard = any(getattr(i, 'id', '') == 'philosophers_shard'
                        for i in self.player.inventory)
        # Plato's Form-of-Ideas passive bypasses the shard requirement; a
        # blessed Scroll of Identify overrides the whole quiz.
        has_plato = 'plato_no_shard' in getattr(self.player, 'hero_passives', set())
        if has_shard:
            shard_line = "Shard: carried"
        elif has_plato:
            shard_line = "Shard: not needed (Plato's Form of Ideas active)"
        else:
            shard_line = "Shard: needed (or use a Scroll of Identify to bypass)"
        context = self._menu_base_context([
            ("IDENTIFICATION", FP.GOLD_BRIGHT, self.font_sm),
            (shard_line, FP.BODY_TEXT, self.font_sm),
            (f"Targets: {len(entries)}", FP.BODY_TEXT, self.font_sm),
            ("One question. Right: it and every other of its kind fully identified. "
             "Wrong: the Shard stuns you.",
             FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="IDENTIFY ITEM",
            entries=entries,
            selected=selected,
            context_lines=context,
            hint="Up/Down: move   Enter or a-z: select   ESC: cancel",
            border_color=FP.ARCANE_BRIGHT,
            scroll_attr='_identify_scroll',
        )

    # ------------------------------------------------------------------
    # Cook menu (C): a tab for each main benefit, three sections, and the
    # chosen dish's picture large (the kitchen rebuild, K2; the rows are
    # kitchen.menu_rows, the words cook_menu.py)
    # ------------------------------------------------------------------

    # Each tab's colour: a ready dish's chip in that tab.
    _COOK_TAB_COLORS = {'hp': (255, 146, 130), 'sp': (140, 216, 124),
                        'mp': (130, 175, 255), 'stat': (234, 196, 100),
                        'special': (200, 170, 255)}
    # The footer: cook_menu.footer_hint (Enter: Cook for a ready dish, H: Hunt
    # or H: Stop Hunting for one still missing parts).

    def _cook_ink(self, color):
        """A text colour readable on the cook menu's panes (KT.RAISED)."""
        return readable(color, KT.RAISED) if kit_on() else color

    def _cook_dish_icon(self, recipe, dim=False):
        """A dish's small picture for its row: its own art (recipes.json
        ``art``), else its first ingredient's that has art; None when none
        does (never a letter glyph). ``dim``: faded, for a dish not ready."""
        import kitchen
        key = ('cook_dish', recipe.get('id'), int(self.MENU_ICON_SIZE), bool(dim))
        cache = self._menu_sprite_cache
        if key in cache:
            return cache[key]
        spr = None
        for sid in [recipe.get('art')] + kitchen.parts(recipe):
            if sid:
                spr = self._get_menu_sprite(sid)
                if spr is not None:
                    break
        if spr is not None and dim:
            spr = spr.copy()
            spr.set_alpha(120)
        cache[key] = spr
        return spr

    def _draw_cook_menu(self):
        """The cook menu: HP / SP / MP / Stat / Special tabs, the tab it
        opened on marked and why beside it; in each tab, Ready to Cook,
        Building Toward and Legendary Feasts; the chosen dish's picture,
        what it does for this hero now, what it needs, its flavour and its
        cooking question's tier."""
        import kitchen
        import cook_menu as cm
        tabs = kitchen.MENU_TABS
        tab = self._cook_tab_slug()
        rows = self._cook_tab_rows(tab)
        every = getattr(self, '_cook_rows', None) or {}
        ready_n = {t: sum(1 for r in every.get(t, []) if r['ready']) for t in tabs}
        rows_n = {t: len(every.get(t, [])) for t in tabs}
        open_tab, why = getattr(self, '_cook_open', None) or (tab, 'most_ready')
        border = FP.SUCCESS_TEXT

        draw_overlay(self.screen, 190)
        bw = min(S(1240), _modal_budget_w() - S(32))
        bh = min(S(720), layout.WINDOW_H - S(32))
        panel = pygame.Rect(_centre_x(bw), _centre_y(bh), bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border)
        body_top = self._ui_header(panel, "Cook", border_color=border)
        side = panel_band('panel', panel) + S(14)
        cx, cw = panel.x + side, panel.w - 2 * side

        # The tabs, each with its dishes ready; the one the menu opened on
        # carries a pip, and the line beside the strip (or under it) says why.
        mark = FP.WARNING_TEXT if cm.urgent(why) else KT.GOLD_HI
        y = self._draw_action_tabs([(kitchen.TAB_NAMES[t], t) for t in tabs], tabs.index(tab),
                                   [ready_n[t] or None for t in tabs], cx, body_top, cw,
                                   marked={tabs.index(open_tab): mark})
        chip_h = S(30) if kit_on('chip') else S(25)
        rf = get_font('body', 16)
        reason = cm.reason_line(open_tab, why, self.player)
        pip_w = S(16)
        strip_end = getattr(self, '_tab_strip_end_x', cx)
        rcol = self._cook_ink(mark)
        if cx + cw - strip_end - S(20) >= pip_w + rf.size(reason)[0]:
            rx = cx + cw - pip_w - rf.size(reason)[0]
            ry = body_top + (chip_h - rf.get_height()) // 2
            lines = [reason]
        else:
            rx, ry = cx, y - S(6)
            lines = self._wrap_text(display_text(reason), rf, cw - pip_w) or ['']
            y += len(lines) * (rf.get_height() + S(2)) + S(4)
        pc = (rx + S(6), ry + rf.get_height() // 2)
        pygame.draw.circle(self.screen, KT.VOID, pc, max(3, S(4)) + 1)
        pygame.draw.circle(self.screen, mark, pc, max(3, S(4)))
        for i, ln in enumerate(lines):
            self.screen.blit(rf.render(ln, True, rcol),
                             (rx + pip_w, ry + i * (rf.get_height() + S(2))))

        _div, _keys, body_bottom = self._ui_footer_metrics(panel)
        gap = S(12)
        list_w, detail_w = self._decision_split(cw, gap, 0.48)
        list_rect = pygame.Rect(cx, y, list_w, body_bottom - y)
        detail_rect = pygame.Rect(list_rect.right + gap, y, detail_w, body_bottom - y)
        lb = self._ui_subpanel(list_rect, f"{kitchen.TAB_NAMES[tab]} Dishes", border_color=border)
        db = self._ui_subpanel(detail_rect, "Detail", border_color=border)
        list_body = pygame.Rect(list_rect.x + S(8), lb.y - S(4), list_rect.w - 2 * S(8),
                                list_rect.bottom - lb.y - S(4))
        detail_body = pygame.Rect(db.x + S(2), db.y, db.w - S(4), db.h)

        chosen = None
        if rows:
            sel = self._menu_clamp_selection('_cook_sel', len(rows))
            chosen = rows[sel]
            note = cm.nothing_ready_note(tab, ready_n)
            self._cook_draw_list(list_body, rows, sel, tab, note, border)
            self._cook_draw_detail(detail_body, rows[sel])
        else:
            self._menu_draw_text_block(
                [(cm.empty_line(tab, ready_n, rows_n), FP.HINT_TEXT, get_font('body', 18))],
                pygame.Rect(list_body.x + S(4), list_body.y + S(4), list_body.w - S(8),
                            list_body.h - S(8)))
            self._menu_draw_text_block([
                (f"{kitchen.TAB_NAMES[tab]} Dishes", FP.GOLD_PALE, get_font('heading', 22)),
                (cm.TAB_BLURBS.get(tab, ''), FP.BODY_TEXT, get_font('body', 18)),
                '',
                ("The Kit (K) says what each ingredient you carry is good for.",
                 FP.FADED_TEXT, get_font('body', 18)),
            ], detail_body)
        self._ui_footer(panel, cm.footer_hint(chosen))

    def _cook_list_layout(self, rows, tab, note, width, height):
        """How the list is drawn in ``width`` x ``height``: the names'
        size (20, 18, then 16 px, the largest at which every row fits),
        each item's height, the words of each row, whether it scrolls. Cached
        until the menu is opened again: nothing in it changes while open."""
        import cook_menu as cm
        key = (tab, int(width), int(height), note)
        cache = getattr(self, '_cook_layout_cache', None)
        if cache is None:
            cache = self._cook_layout_cache = {}
        if key in cache:
            return cache[key]
        counts = getattr(self, '_cook_counts', None) or {}
        items = cm.list_items(rows, note)
        detail_f = get_font('body', 16)
        head_f = get_font('heading', 17, bold=True)
        chip_f = get_font('body', 16, bold=True)
        well = int(self.MENU_ICON_SIZE) + S(8)
        text_x = S(8) + well + S(10)

        def measure(row_w, size):
            name_f = get_font('body', size)
            hs, words = [], []
            for it in items:
                if it['kind'] == 'note':
                    lines = self._wrap_text(display_text(it['text']), detail_f, row_w - S(8))[:2]
                    hs.append(len(lines) * (detail_f.get_height() + S(2)) + S(10))
                    words.append(lines)
                    continue
                if it['kind'] == 'head':
                    hs.append(head_f.get_height() + S(12))
                    words.append(cm.section_title(it['group'], it['count']))
                    continue
                row = rows[it['index']]
                chip = cm.chip_text(row)
                chip_w = chip_f.size(chip)[0] + S(18)
                name_w = row_w - text_x - chip_w - S(20)
                names = self._wrap_text(display_text(row['name']), name_f, name_w) or ['']
                det_w = row_w - text_x - S(12)

                def fits(text, _w=det_w):
                    return len(self._wrap_text(display_text(text), detail_f, _w)) <= 2
                det = self._wrap_text(display_text(cm.row_line(row, counts, fits)),
                                      detail_f, det_w)[:2]
                # The second line starts under the chip (it spans the row).
                body = (max(len(names) * name_f.get_height() + S(4), S(28))
                        + len(det) * (detail_f.get_height() + S(1)))
                hs.append(max(body + S(16), well + S(14)) + S(6))
                words.append((chip, chip_w, names, det, name_f))
            return hs, words

        scroll = False
        for size in (20, 18, 16):
            hs, words = measure(width, size)
            if sum(hs) <= height:
                break
        else:
            # Shrunk as far as it goes: the list scrolls, a strip at the
            # right for the bar and a line at the foot for "4-9 of 20".
            scroll = True
            hs, words = measure(width - S(14), 16)
        out = {'items': items, 'heights': hs, 'words': words, 'scroll': scroll,
               'row_w': width - (S(14) if scroll else 0),
               'avail': height - (S(28) if scroll else 0)}
        cache[key] = out
        return out

    def _cook_draw_list(self, body, rows, sel, tab, note, border):
        import cook_menu as cm
        lay = self._cook_list_layout(rows, tab, note, body.w, body.h)
        items, hs, words = lay['items'], lay['heights'], lay['words']
        focus = next((i for i, it in enumerate(items)
                      if it['kind'] == 'row' and it['index'] == sel), 0)
        heads = {i for i, it in enumerate(items) if it['kind'] == 'head'}
        start, end = cm.window(hs, focus, lay['avail'], heads)
        y = body.y
        for i in range(start, end):
            if y + hs[i] > body.y + lay['avail'] and i != focus:
                break
            it = items[i]
            rect = pygame.Rect(body.x, y, lay['row_w'], hs[i])
            if it['kind'] == 'note':
                f = get_font('body', 16)
                for k, ln in enumerate(words[i]):
                    self.screen.blit(f.render(ln, True, self._cook_ink(FP.HINT_TEXT)),
                                     (rect.x + S(4), rect.y + S(4) + k * (f.get_height() + S(2))))
            elif it['kind'] == 'head':
                self._cook_draw_head(rect, it['group'], words[i])
            else:
                row = rows[it['index']]
                self._cook_draw_row(pygame.Rect(rect.x, rect.y, rect.w, rect.h - S(6)), row,
                                    words[i], it['index'] == sel, tab)
            y += hs[i]
        if lay['scroll']:
            shown = [items[i]['index'] for i in range(start, end) if items[i]['kind'] == 'row']
            if shown:
                tag = f"{min(shown) + 1}-{max(shown) + 1} of {len(rows)}"
                tf = get_font('body', 16)
                ts = tf.render(tag, True, self._cook_ink(KT.TEXT_DIM))
                self.screen.blit(ts, (body.right - ts.get_width() - S(4),
                                      body.bottom - ts.get_height() - S(4)))
            self._ui_scrollbar(pygame.Rect(body.x + lay['row_w'], body.y, S(12),
                                           lay['avail'] - S(6)),
                               start, len(items), max(1, end - start), color=border)

    def _cook_draw_head(self, rect, group, title):
        """A section's header: its title and count, a rule to the right;
        gold for the legendary feasts."""
        f = get_font('heading', 17, bold=True)
        legendary = group == 'legendary'
        col = KT.GOLD_HI if legendary else KT.TEXT_HEAD
        s = f.render(display_text(title), True, self._cook_ink(col))
        ty = rect.y + (rect.h - s.get_height()) // 2
        self.screen.blit(s, (rect.x + S(4), ty))
        lx = rect.x + S(4) + s.get_width() + S(10)
        if lx < rect.right - S(6):
            pygame.draw.line(self.screen, KT.GOLD if legendary else KT.GOLD_DARK,
                             (lx, rect.centery), (rect.right - S(6), rect.centery), 1)

    def _cook_draw_row(self, rect, row, words, selected, tab):
        """One dish: its picture, its name, a chip (what a ready dish does,
        or "2 of 4"), and what it uses or still needs. A dish not ready is
        greyed (its picture faded); a legendary feast has a gold frame."""
        chip, chip_w, names, det, name_f = words
        legendary = row['group'] == 'legendary'
        ready = row['ready']
        self._ui_row(rect, selected, fill=(34, 43, 84) if selected else (18, 22, 40),
                     border=FP.GOLD if selected else FP.GOLD_DARK)
        if legendary:
            pygame.draw.rect(self.screen, KT.GOLD_HI if selected else KT.GOLD, rect, 2,
                             border_radius=6)
        isz = int(self.MENU_ICON_SIZE)
        well = pygame.Rect(rect.x + S(8), rect.y + (rect.h - isz - S(8)) // 2,
                           isz + S(8), isz + S(8))
        self._ui_well(well)
        icon = self._cook_dish_icon(row['recipe'], dim=not ready)
        if icon is not None:
            self.screen.blit(icon, (well.x + S(4), well.y + S(4)))
        # The chip.
        cr = pygame.Rect(rect.right - chip_w - S(10), rect.y + S(8), chip_w, S(26))
        if not ui_theme.draw_piece(self.screen, 'chip', cr):
            pygame.draw.rect(self.screen, FP.MIDNIGHT, cr, border_radius=4)
            pygame.draw.rect(self.screen, FP.GOLD_DARK, cr, 1, border_radius=4)
        if ready:
            ccol = self._COOK_TAB_COLORS.get(tab, FP.BODY_TEXT)
        else:
            ccol = KT.GOLD_HI if legendary else FP.FADED_TEXT
        cf = get_font('body', 16, bold=True)
        cs = cf.render(chip, True, readable(ccol, KT.RAISED))
        self.screen.blit(cs, (cr.centerx - cs.get_width() // 2, cr.centery - cs.get_height() // 2))
        # The name, then what it uses (ready) or still needs.
        tx = well.right + S(10)
        if legendary:
            ncol = FP.GOLD_BRIGHT
        else:
            ncol = FP.GOLD_PALE if ready else FP.FADED_TEXT
        ncol = self._ui_row_text(ncol, selected)
        # A dish being hunted (H): its "Hunting:" line in gold.
        hunting = row.get('hunted') and not ready
        dcol = self._ui_row_text(KT.TEXT_DIM if ready else
                                 (FP.GOLD_BRIGHT if hunting else FP.AMBER_ACCENT), selected)
        df = get_font('body', 16)
        ty = rect.y + S(8)
        for ln in names:
            self.screen.blit(name_f.render(ln, True, ncol), (tx, ty))
            ty += name_f.get_height()
        ty = max(ty + S(4), cr.bottom + S(2))
        for ln in det:
            self.screen.blit(df.render(ln, True, dcol), (tx, ty))
            ty += df.get_height() + S(1)

    def _cook_part_icon(self, pid, size):
        """An ingredient's own picture at ``size`` px (the map's resolver);
        None when it has none (never a letter glyph)."""
        key = ('cook_part', pid, int(size))
        cache = self._menu_sprite_cache
        if key not in cache:
            from renderer import _resolve_item_sprite_path, fit_sprite
            path = _resolve_item_sprite_path(pid)
            cache[key] = (fit_sprite(pygame.image.load(path).convert_alpha(), size, size)
                          if path else None)
        return cache[key]

    def _cook_parts_layout(self, row, width, font):
        """The ingredient rows of the detail pane: each part in the dish's
        order, its picture, its words (cook_menu.part_words: "Goblin
        Gristle" / "Have 2", "Hunt Wyvern Tail" / "0 of 1") and height."""
        import kitchen
        import cook_menu as cm
        counts = getattr(self, '_cook_counts', None) or {}
        by_id = {p['id']: p for p in row['have'] + row['missing']}
        words = []
        for pid in kitchen.parts(row['recipe']):
            p = by_id.get(pid)
            if p is not None:
                held = int(counts.get(pid, 0) or 0)
                left, right = cm.part_words(p, held)
                words.append((pid, left, right, held >= p['need']))
        isz = S(24)
        right_w = max([font.size(r)[0] for _p, _l, r, _o in words] or [0])
        text_w = width - isz - S(8) - right_w - S(12)
        lh = font.get_height() + S(2)
        out = []
        for pid, left, right, ok in words:
            lines = self._wrap_text(display_text(left), font, text_w) or ['']
            out.append((pid, lines, right, ok, max(isz, len(lines) * lh) + S(3)))
        return out

    def _cook_draw_parts(self, parts, x, y, width, font, bottom, hunting=False) -> int:
        """Each ingredient with its own picture, what to do about it, and
        how many the pack holds (green) or still lacks (amber; gold while
        the dish is hunted, as under In Sight)."""
        isz = S(24)
        lh = font.get_height() + S(2)
        lack = FP.GOLD_BRIGHT if hunting else FP.WARNING_TEXT
        for pid, lines, right, ok, h in parts:
            if y + h - S(3) > bottom:
                break
            spr = self._cook_part_icon(pid, isz)
            if spr is not None:
                self.screen.blit(spr, (x, y + (h - S(3) - isz) // 2))
            col = self._cook_ink(FP.BODY_TEXT if ok else lack)
            ty = y + (h - S(3) - len(lines) * lh) // 2
            for k, ln in enumerate(lines):
                self.screen.blit(font.render(ln, True, col), (x + isz + S(8), ty + k * lh))
            rs = font.render(right, True, self._cook_ink(FP.SUCCESS_TEXT if ok else lack))
            self.screen.blit(rs, (x + width - rs.get_width(), ty))
            y += h
        return y

    _COOK_DETAIL_LADDER = ((192, 18, True), (192, 16, True), (192, 16, False),
                           (128, 18, True), (128, 16, True), (128, 16, False),
                           (64, 16, False))

    def _cook_detail_plan(self, rect, row):
        """How the chosen dish's pane is laid out in ``rect``: the largest
        picture and type that let everything fit, the flavour line dropped
        only after both have shrunk (the ladder above); the For Good lines
        and the flavour beside the picture when they fit there. Cached until
        the menu opens again."""
        import kitchen
        import cook_menu as cm
        notice = getattr(self, '_cook_notice', None) == row['id']
        key = ('detail', row['id'], rect.w, rect.h, notice, bool(row.get('hunted')))
        cache = getattr(self, '_cook_layout_cache', None)
        if cache is None:
            cache = self._cook_layout_cache = {}
        if key in cache:
            return cache[key]
        rec = row['recipe']
        legendary = row['group'] == 'legendary'
        ready = row['ready']
        art = rec.get('art') or ''
        lasting = kitchen.dish_lasting(self.player, rec)
        now = [e for e in row['effects'] if e not in lasting]
        flavour = rec.get('flavor') or ''
        if legendary:
            status_col = KT.GOLD_HI
        else:
            status_col = FP.SUCCESS_TEXT if ready else FP.WARNING_TEXT
        pad, gap = S(self._LORE_PLATE_PAD), S(10)
        plan = None
        for want, size, with_flav in self._COOK_DETAIL_LADDER:
            f = get_font('body', size)
            fb = get_font('body', size, bold=True)

            def bh(lines, w, _f=f):
                return self._menu_block_height(lines, w, FP.BODY_TEXT, _f) if lines else 0
            head = ([(cm.not_ready_line(row), self._cook_ink(FP.WARNING_TEXT), f)] if notice else [])
            head.append((row['name'], self._cook_ink(FP.GOLD_BRIGHT if legendary else FP.GOLD_PALE),
                         get_font('heading', 22)))
            keep = cm.keep_together
            # A big dish says why it is a tier richer (Brandon, 2026-11-16).
            big = cm.big_dish_line(row)
            core = ([(keep(cm.status_line(row)), self._cook_ink(status_col), fb),
                     (cm.tier_line(row), self._cook_ink(FP.FADED_TEXT), f)]
                    + ([(big, self._cook_ink(FP.FADED_TEXT), f)] if big else [])
                    + [("What It Does Now", self._cook_ink(FP.GOLD_BRIGHT), fb)]
                    + [(keep(e), self._cook_ink(FP.SUCCESS_TEXT if ready else FP.BODY_TEXT), f)
                       for e in now]
                    # (a meal that would spend the floor's stat lesson says so)
                    + ([(keep(row['lesson']), self._cook_ink(FP.WARNING_TEXT), f)]
                       if row.get('lesson') else []))
            good = ([("For Good", self._cook_ink(KT.GOLD_HI), fb)]
                    + [(keep(e), self._cook_ink(FP.GOLD_PALE), f) for e in lasting]) if lasting else []
            flav = [(flavour, self._cook_ink(FP.LORE_BLUE_BODY), f)] if flavour and with_flav else []
            plate = lore_art.plate('item', art, min(S(want), int(rect.w * 0.52))) if art else None
            ph = plate.get_height() + 2 * pad if plate is not None else 0
            bw = rect.w - (plate.get_width() + 2 * pad + gap if plate is not None else 0)
            beside, good_below, flav_below = list(core), [], []
            if good:
                if plate is not None and bh(beside + good, bw) <= ph:
                    beside += good
                else:
                    good_below = good
            if flav:
                if plate is not None and bh(beside + flav, bw) <= ph:
                    beside += flav
                else:
                    flav_below = flav
            parts = self._cook_parts_layout(row, rect.w, f)
            parts_head = [("Ingredients", self._cook_ink(FP.GOLD_BRIGHT), fb)]
            action = ([('__key__', 'Enter', "Cook it: one cooking question. Get it wrong "
                                            "and the ingredients are lost.")] if ready
                      else [('__key__', 'H', cm.hunt_action(row))])
            top_h = max(ph, bh(beside, bw))
            total = (bh(head, rect.w) + top_h + gap + bh(good_below, rect.w)
                     + bh(parts_head, rect.w) + sum(p[4] for p in parts)
                     + bh(action, rect.w) + bh(flav_below, rect.w))
            plan = {'font': f, 'head': head, 'plate': plate, 'bw': bw, 'beside': beside,
                    'top_h': top_h, 'good_below': good_below, 'parts_head': parts_head,
                    'parts': parts, 'action': action, 'flav_below': flav_below,
                    'frame': KT.GOLD_HI if legendary else None,
                    'hunting': bool(row.get('hunted')) and not ready}
            if total <= rect.h or (plate is None and size == 16 and not with_flav):
                break
        cache[key] = plan
        return plan

    def _cook_draw_detail(self, rect, row):
        """The chosen dish: its name; its picture large in a framed well (gold
        for a legendary feast; no art, no picture, as the Bestiary); beside
        it how ready it is, its cooking question's tier and what it does
        for this hero now (then what lasts for good, and the flavour, when
        they fit there); each ingredient with its own picture, how many the
        pack holds or still lacks, and where a missing one comes from;
        Enter's action; the flavour line."""
        plan = self._cook_detail_plan(rect, row)
        f = plan['font']
        gap = S(10)
        pad = S(self._LORE_PLATE_PAD)

        def block(lines, y):
            if not lines or y >= rect.bottom:
                return y
            self._menu_more_cue = ' '
            return self._menu_draw_text_block(lines, pygame.Rect(rect.x, y, rect.w, rect.bottom - y),
                                              default_font=f)
        y = block(plan['head'], rect.y)
        sx = rect.x
        plate = plan['plate']
        if plate is not None:
            well = pygame.Rect(rect.x, y, plate.get_width() + 2 * pad, plate.get_height() + 2 * pad)
            self._draw_plate_well(plate, well, frame=plan['frame'])
            sx = well.right + gap
        self._menu_more_cue = ' '
        self._menu_draw_text_block(plan['beside'], pygame.Rect(sx, y, plan['bw'],
                                                               max(0, rect.bottom - y)),
                                   default_font=f)
        y += plan['top_h'] + gap
        y = block(plan['good_below'], y)
        y = block(plan['parts_head'], y)
        y = self._cook_draw_parts(plan['parts'], rect.x, y, rect.w, f, rect.bottom,
                                  hunting=plan.get('hunting', False))
        y = block(plan['action'], y)
        block(plan['flav_below'], y)
        self._menu_more_cue = None

    def _draw_drop_menu(self):
        tab_items = self._get_drop_tab_items()
        entries = []
        for i, item in enumerate(tab_items):
            if isinstance(item, self._GoldDropEntry):
                from treasure import weight_text
                _have = getattr(self, 'player_gold', 0)
                dname = f"Drop Gold ({_have:,} coins)"
                name_col = FP.GOLD_BRIGHT
                detail = f"Weighs {weight_text(_have)}"
                details = self._menu_item_detail_lines(item, "Type how much gold to drop.")
            else:
                dname = self._display_name(item)
                name_col = FP.PARCHMENT_LIGHT
                count = getattr(item, 'count', 1)
                detail = self._menu_item_summary(item)
                if count > 1:
                    detail = f"x{count} | {detail}"
                details = self._menu_item_detail_lines(
                    item,
                    "Drop this item on the current tile. Stacks open a quantity prompt.")
            entries.append({
                'name': dname,
                'detail': detail,
                'key': self._menu_letter(i),
                'icon': None if isinstance(item, self._GoldDropEntry) else item,
                'name_color': name_col,
                'badge': 'GOLD' if isinstance(item, self._GoldDropEntry) else '',
                'badge_color': FP.GOLD_BRIGHT,
                'details': details,
            })

        _drop_counts = [len(self.drop_menu_items) if filt is None
                        else sum(1 for it in self.drop_menu_items if filt(it))
                        for _, filt in self._DROP_TABS]
        selected = self._menu_clamp_selection('_drop_sel', len(entries))
        context = self._menu_base_context([
            ("DROP CONTEXT", FP.GOLD_BRIGHT, self.font_sm),
            (f"Current tile: {self._menu_tile_label()}", FP.BODY_TEXT, self.font_sm),
            ("Altars, fountains, forges, and quest tiles may react to what you drop.",
             FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="DROP ITEM",
            entries=entries,
            selected=selected,
            context_lines=context,
            tabs=self._DROP_TABS,
            active_tab=self._menu_tab,
            tab_counts=_drop_counts,
            hint="Left/Right: tab   Up/Down: move   Enter or a-z: drop   ESC: cancel",
            border_color=FP.GOLD,
            scroll_attr='_drop_scroll',
        )

    def _draw_eat_menu(self):
        tab_items = self._get_eat_tab_items()
        entries = []
        for i, item in enumerate(tab_items):
            if isinstance(item, Food):
                parts = [f"+{self._food_sp(item)} SP"]
                if item.hp_restore:
                    parts.append(f"+{item.hp_restore} HP")
                # A ration a dish calls for is worth saving: say so.
                import kitchen
                _uses = len(kitchen.dishes_with(item.id))
                if _uses:
                    parts.append(f"In {_uses} dishes")
                detail_text = " | ".join(parts)
                badge = 'FOOD'
                badge_color = FP.SUCCESS_TEXT
            else:
                # What the part is rich in, and so which cook-menu tab its
                # dishes sit in (kitchen.nature_line: "Arcane: MP dishes").
                import kitchen
                detail_text = f"Raw: better cooked (C). {kitchen.nature_line(item.id)}"
                badge = 'RAW'
                badge_color = FP.WARNING_TEXT
            entries.append({
                'name': self._display_name(item),
                'detail': detail_text,
                'key': self._menu_letter(i),
                'icon': item,
                'badge': badge,
                'badge_color': badge_color,
            })

        sp = self.player.sp
        sp_color = FP.SUCCESS_TEXT if sp > 30 else FP.WARNING_TEXT if sp > 10 else FP.DANGER_TEXT
        _eat_counts = [sum(1 for it in self.eat_menu_items if filt(it))
                       for _, filt in self._EAT_TABS]
        selected = self._menu_clamp_selection('_eat_sel', len(entries))
        self._draw_fast_picker(
            title="EAT",
            entries=entries,
            selected=selected,
            subtitle=f"SP: {sp}/{self.player.max_sp}",
            hint="Up/Down: move   Enter or a-z: eat   ESC: cancel",
            border_color=sp_color,
            tabs=self._EAT_TABS,
            active_tab=self._eat_tab,
            tab_counts=_eat_counts,
        )

    def _draw_coat_menu(self):
        """Shift+C: the coatings in the pack (the quaff picker's coat mode,
        game_arsenal._open_coat_menu)."""
        import coatings as _coatings
        entries = []
        for i, item in enumerate(self.quaff_menu_items):
            spec = _coatings.coat_spec(item) or {}
            why = _coatings.refusal(self.player, item)
            rider = spec.get('rider') if isinstance(spec.get('rider'), dict) else None
            short = (f"{_coatings.word(str(spec.get('substance', ''))).capitalize()} for "
                     f"{spec.get('blows', 12)} blows that land"
                     + (f"; leaves it {_coatings._effect_words(str(rider.get('effect', '')))}"
                        if rider else ''))
            entries.append({
                'name': self._display_name(item),
                'detail': why or short,
                'key': self._menu_letter(i),
                'icon': item,
                'detail_color': FP.FADED_TEXT if why else FP.SUCCESS_TEXT,
                'badge': _coatings.word(str(spec.get('substance', ''))).upper(),
                'badge_color': FP.FADED_TEXT if why else FP.CYAN_ACCENT,
            })
        selected = self._menu_clamp_selection('_quaff_sel', len(entries))
        w = self.player.weapon
        self._draw_fast_picker(
            title="COAT YOUR WEAPON",
            entries=entries,
            selected=selected,
            subtitle=(f"Onto your {self._bare_name(w)}: one turn, no question" if w is not None
                      else "You have no weapon in your hand"),
            hint="Up/Down: move   Enter or a-z: coat   ESC: cancel",
            border_color=FP.CYAN_ACCENT,
        )

    def _draw_quaff_menu(self):
        if getattr(self, '_quaff_mode', 'quaff') == 'coat':
            return self._draw_coat_menu()
        items = self.quaff_menu_items
        entries = []
        for i, item in enumerate(items):
            known = self._item_is_known(item)
            if known:
                # What it does, in a phrase with its turns (item_words.py; it
                # showed the code name, "Heal", "Drain Con").
                import item_words as _iw_q
                is_good = item.effect in self._BENEFICIAL_EFFECTS
                detail_text = _iw_q.short_line(item, self.player,
                                               buc_known=self._copy_buc_known(item))
                detail_col = FP.SUCCESS_TEXT if is_good else FP.DANGER_TEXT_LIGHT
                badge = 'BOON' if is_good else 'RISK'
                badge_col = FP.SUCCESS_TEXT if is_good else FP.DANGER_TEXT_LIGHT
            else:
                detail_text = "Unidentified - effect hidden"
                detail_col = FP.FADED_TEXT
                badge = 'UNKNOWN'
                badge_col = FP.WARNING_TEXT
            entries.append({
                'name': self._display_name(item),
                'detail': detail_text,
                'key': self._menu_letter(i),
                'icon': item,
                'detail_color': detail_col,
                'badge': badge,
                'badge_color': badge_col,
            })
        selected = self._menu_clamp_selection('_quaff_sel', len(entries))
        self._draw_fast_picker(
            title="QUAFF POTION",
            entries=entries,
            selected=selected,
            subtitle="Unknown potions keep their effect hidden until identified",
            hint="Up/Down: move   Enter or a-z: quaff   ESC: cancel",
            border_color=FP.ARCANE_BRIGHT,
        )

    def _draw_throw_menu(self):
        import coatings as _coat_t
        tab_items = self._get_throw_tab_items()
        entries = []
        for i, item in enumerate(tab_items):
            if isinstance(item, Weapon):
                dmg = self._get_weapon_throw_damage(item)
                brk = int(self._get_weapon_break_chance(item) * 100)
                detail_text = f"{dmg} dmg | {brk}% break"
                badge = 'WEAPON'
                badge_color = FP.WARNING_TEXT
            elif isinstance(item, Potion):
                known = self._item_is_known(item)
                if known:
                    # What it does to the foe it splashes (CombatMixin's own
                    # maps; item_words.thrown_line). It showed the drinker's
                    # code name, "Heal", which is not what a throw does.
                    import item_words as _iw_t
                    detail_text = _iw_t.thrown_line(
                        item, getattr(self, '_THROW_DEBUFF_MAP', {}),
                        getattr(self, '_THROW_BUFF_MAP', {}),
                        getattr(self, '_THROW_BUFFS_MONSTERS_USE', ()))
                else:
                    detail_text = "Effect hidden until identified"
                badge = 'POTION'
                badge_color = FP.ARCANE_BRIGHT
            elif _coat_t.throw_spec(item) is not None:
                # A flask thrown for its damage (coatings.py).
                _ts = _coat_t.throw_spec(item)
                detail_text = (f"{_ts.get('damage', 0)} {_ts.get('damage_type', '')} damage"
                               + (" to the unholy only" if _ts.get('only_weak') else ''))
                if isinstance(_ts.get('status'), dict):
                    detail_text += f"; leaves it {_coat_t._effect_words(str(_ts['status'].get('effect', '')))}"
                badge = 'FLASK'
                badge_color = FP.DANGER_TEXT_LIGHT
            else:
                detail_text = self._menu_item_summary(item)
                badge = 'ITEM'
                badge_color = FP.FADED_TEXT
            entries.append({
                'name': self._display_name(item),
                'detail': detail_text,
                'key': self._menu_letter(i),
                'icon': item,
                'badge': badge,
                'badge_color': badge_color,
            })

        _throw_counts = [sum(1 for it in self.throw_menu_items if filt(it))
                         for _, filt in self._THROW_TABS]
        selected = self._menu_clamp_selection('_throw_sel', len(entries))
        self._draw_fast_picker(
            title="THROW",
            entries=entries,
            selected=selected,
            subtitle="Choose item, then aim on the map",
            hint="Left/Right: tab   Up/Down: move   Enter or a-z: throw   ESC: cancel",
            border_color=FP.WARNING_TEXT,
            tabs=self._THROW_TABS,
            active_tab=self._throw_tab,
            tab_counts=_throw_counts,
        )

    def _draw_power_menu(self):
        powers = getattr(self, '_power_menu_list', [])
        entries = []
        for i, (pid, pdef, uses_rem, cooldown) in enumerate(powers):
            ready = (cooldown == 0) and (pdef.get('uses', 0) == 0 or uses_rem > 0)
            if pdef.get('uses', 0) > 0:
                badge_txt = f"x{uses_rem}" if uses_rem > 0 else "USED"
                badge_col = FP.SUCCESS_TEXT if uses_rem > 0 else FP.DANGER_TEXT_LIGHT
            else:
                badge_txt = "READY" if cooldown == 0 else f"CD {cooldown}"
                badge_col = FP.SUCCESS_TEXT if cooldown == 0 else FP.AMBER_ACCENT
            entries.append({
                'name': pdef.get('label', pid),
                'detail': pdef.get('desc', ''),
                'key': self._menu_letter(i),
                'name_color': FP.BODY_TEXT if ready else FP.FADED_TEXT,
                'key_color': FP.GOLD_BRIGHT if ready else FP.FADED_TEXT,
                'detail_color': FP.BODY_TEXT if ready else FP.FADED_TEXT,
                'badge': badge_txt,
                'badge_color': badge_col,
            })
        selected = self._menu_clamp_selection('_power_sel', len(entries))
        self._draw_fast_picker(
            title="ACTIVE POWERS",
            entries=entries,
            selected=selected,
            subtitle="Only acquired powers are shown",
            hint="Up/Down: move   Enter or a-z: use power   ESC: close",
            border_color=FP.ARCANE_BRIGHT,
        )

    def _draw_qa_warp_popup(self):
        """Titivillus QA warp prompt: type a floor number."""
        buf = getattr(self, '_qa_warp_input', '')
        self._ui_input_card(
            "[QA] WARP TO FLOOR",
            "Enter a floor number (1-100). This debug warp preserves saved "
            "level state and companion following.",
            buf,
            "Enter: warp   |   Backspace: edit   |   Esc: cancel",
            border_color=FP.CYAN_ACCENT,
            title_color=FP.CYAN_ACCENT,
            max_w=640,
        )

    def _draw_pet_menu(self):
        """Pet roster + per-pet action rows. Shift+P opens this menu."""
        items = getattr(self, 'pet_menu_items', [])
        entries = []
        from items import Food, Ingredient, Potion
        for idx, pet in enumerate(items):
            cmd = str(getattr(pet, 'command', 'return')).title()
            xp_to = pet._xp_to_next() if hasattr(pet, '_xp_to_next') else 0
            specials_avail = pet.available_specials() if hasattr(pet, 'available_specials') else []
            ready = sum(1 for s in specials_avail if pet.special_cooldown(s['id']) == 0)
            food_count = sum(
                1 for i in self.player.inventory if isinstance(i, (Food, Ingredient)))
            potion_count = sum(
                1 for i in self.player.inventory
                if isinstance(i, Potion)
                and getattr(i, 'effect', '') in ('heal', 'extra_heal', 'full_heal')
                and self._item_is_known(i))
            from pet_system import hatch_source
            _from = hatch_source(pet)
            # Its picture heads the card, as on the Bestiary and item lore
            # pages: the sprite it wears on the map now (lore_art.pet_ref:
            # the stage it has grown to, the cloaked Emberpup's own), with
            # who it is beside it (_menu_draw_portrait).
            head = [
                (pet.name, FP.GOLD_BRIGHT, self.font_md),
                (f"Level {pet.level}", FP.BODY_TEXT, self.font_sm),
                (f"HP {pet.hp}/{pet.max_hp}", FP.BODY_TEXT, self.font_sm),
                (f"XP {pet.xp}/{xp_to}", FP.BODY_TEXT, self.font_sm),
                *([(f"Hatched From: {_from}", FP.BODY_TEXT, self.font_sm)] if _from else []),
                (f"Command: {cmd}", FP.CYAN_ACCENT, self.font_sm),
            ]
            details = [
                *self._pet_nature_lines(pet),
                *self._pet_cloak_lines(pet),
                *self._pet_rescue_lines(pet),
                *self._pet_gift_lines(pet),        # the Mooble's (mooble_encounter)
                *(self._pet_bococho_lines(pet) if hasattr(self, '_pet_bococho_lines') else ()),
            ]
            # What can be done with it, under the companions list (the card
            # beside it is its picture and who it is: Shep's whole card did
            # not fit in one pane at 1280x720).
            actions = [
                ("Available actions", FP.GOLD_BRIGHT, self.font_sm),
                # Key badges like every other kit screen (they were "F - Feed").
                ('__key__', 'F', f"Feed ({food_count} food items in pack)"),
                ('__key__', 'P', "Pet (+5 XP, once per floor)"),
                ('__key__', 'H', f"Heal with a potion ({potion_count} identified healing potions)"),
                ('__key__', 'R', "Recall to the Soul Sphere (when adjacent)"),
                ('__key__', 'C', "Cycle command: return, stay, wander"),
                ('__key__', 'S', f"Specials ({ready} ready of {len(specials_avail)} unlocked)"),
            ]
            if getattr(pet, 'species_key', '') == 'bococho':
                actions.append(('__key__', 'M', "Climb down from her saddle"
                                if getattr(pet, 'ridden', False) else "Mount: ride her (Shift+R)"))
            entries.append({
                'name': pet.name,
                # (Its command is on the card, beside its picture: the row
                # is narrower for the picture's pane and cut it short.)
                'detail': f"HP {pet.hp}/{pet.max_hp} | Level {pet.level}",
                'key': self._menu_letter(idx),
                'badge': f"{ready}/{len(specials_avail)}",
                'badge_color': FP.SUCCESS_TEXT if ready else FP.FADED_TEXT,
                'plate': lore_art.pet_ref(pet),
                'plate_lines': head,
                'details': details,
                'actions': actions,
            })

        selected = self._menu_clamp_selection('_pet_menu_selected', len(entries))
        context = self._menu_base_context([
            ("COMPANIONS", FP.GOLD_BRIGHT, self.font_sm),
            (f"Active companions: {len(entries)}", FP.BODY_TEXT, self.font_sm),
            ("One companion walks with you at a time; the rest sleep in their spheres.",
             FP.FADED_TEXT, self.font_sm),
            ("Choose a companion with arrows or letters, then use the action keys.",
             FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="COMPANIONS",
            entries=entries,
            selected=selected,
            context_lines=context,
            hint="Up/Down: choose pet   a-z: select pet   F/P/H/R/C/S: action   ESC: close",
            border_color=FP.GOLD_BRIGHT,
            scroll_attr='_pet_menu_scroll',
            detail_share=0.56,
            list_footer=entries[selected].get('actions') if entries else None,
        )

    def _pet_nature_lines(self, pet) -> list:
        """How it fights beside you, its nature's line (data/pet_tactics.json):
        "Fierce: fights on until badly hurt, then falls back to you."."""
        import pet_tactics
        card = pet_tactics.nature(pet).get('card', '')
        return [(card, FP.BODY_TEXT, self.font_sm)] if card else []

    def _pet_cloak_lines(self, pet) -> list:
        """The Emberpup who wears the Bloomleaf Cloak says so on his card."""
        if not getattr(pet, 'bloomleaf', False):
            return []
        import emberpup_encounter as ep
        return [(ep.data().get('pet_wears_cloak', ''), FP.SUCCESS_TEXT, self.font_sm)]

    def _pet_rescue_lines(self, pet) -> list:
        """Shep's rescue on his card: ready, or spent until a new floor."""
        species = getattr(pet, 'species', None) or {}
        rescue = species.get('rescue') if hasattr(pet, 'rescue_ready') else None
        if not rescue:
            return []
        deepest = int(getattr(self.player, 'deepest_floor_reached', 1) or 1)
        if pet.rescue_ready(deepest):
            state, colour = "Ready", FP.SUCCESS_TEXT
        else:
            state, colour = "Spent Until A New Floor", FP.FADED_TEXT
        share = int(round(float(rescue.get('hp_share', 0.25)) * 100))
        lines = [(f"{rescue['name']}: {state}", colour, self.font_sm),
                 (f"Once a floor he runs to you when you fall to {share}% health "
                  f"with a foe beside you.", FP.FADED_TEXT, self.font_sm)]
        growl = species.get('growl')
        if growl:
            radii = growl.get('radius', (5,))
            radius = int(radii[min(getattr(pet, 'stage', 0), len(radii) - 1)])
            lines += [(f"{growl['name']}", FP.SUCCESS_TEXT, self.font_sm),
                      (f"He growls when something you cannot see comes within "
                       f"{radius} tiles of you.", FP.FADED_TEXT, self.font_sm)]
        return lines

    def _draw_pet_feed_submenu(self):
        items = getattr(self, 'pet_feed_items', [])
        pet = getattr(self, '_pet_feed_target', None)
        self._draw_pet_sub_picker("FEED A FOOD ITEM", items, pet, attr='sp_restore')

    def _draw_pet_heal_submenu(self):
        items = getattr(self, 'pet_heal_items', [])
        pet = getattr(self, '_pet_heal_target', None)
        self._draw_pet_sub_picker("USE A HEALING POTION", items, pet, attr='effect')

    def _draw_pet_specials_submenu(self):
        items = getattr(self, 'pet_specials_items', [])
        pet = getattr(self, '_pet_specials_target', None)
        entries = []
        for idx, sp in enumerate(items):
            cd = pet.special_cooldown(sp['id']) if pet else 0
            status = "READY" if cd == 0 else f"CD {cd}"
            entries.append({
                'name': sp.get('name', sp.get('id', 'special')),
                'detail': sp.get('desc', ''),
                'key': self._menu_letter(idx),
                'name_color': FP.GOLD_BRIGHT if cd == 0 else FP.FADED_TEXT,
                'detail_color': FP.BODY_TEXT if cd == 0 else FP.FADED_TEXT,
                'badge': status,
                'badge_color': FP.SUCCESS_TEXT if cd == 0 else FP.AMBER_ACCENT,
            })
        selected = self._menu_clamp_selection('_pet_specials_sel', len(entries))
        title = "SPECIAL ATTACKS"
        if pet is not None:
            title = f"{pet.name.upper()} - SPECIAL ATTACKS"
        self._draw_fast_picker(
            title=title,
            entries=entries,
            selected=selected,
            subtitle="Choose a special, then target on the map",
            hint="Up/Down: move   Enter or a-z: special   ESC: back",
            border_color=FP.GOLD_BRIGHT,
        )

    def _draw_pet_sub_picker(self, title: str, items: list, pet, attr: str):
        """The feed / heal item pickers: a scrolling list beside a detail
        pane, the Kit and shop's decision menu. It used the quick two-column
        picker, which showed eight at a time and, scrolling, shuffled the
        rows between its columns: with a pack full of food only the first
        eight seemed reachable (Brandon, 2026-10-18). Up/Down, PgUp/PgDn,
        Home/End and a-z reach every item; "9-16 of 20" says where you are."""
        entries = []
        heal_share = 25           # _apply_pet_feed: a quarter of its health
        who = pet.name if pet is not None else "your companion"
        for idx, it in enumerate(items):
            iname = self._display_name(it) if hasattr(self, '_display_name') else it.name
            details = [(iname, FP.GOLD_BRIGHT, self.font_md)]
            n = int(getattr(it, 'count', 1) or 1)
            if attr == 'sp_restore':
                sp = int(getattr(it, 'sp_restore', 0) or 0)
                # The same tags as the Eat menu: a meal is FOOD, an uncooked
                # ingredient is RAW (it said FOOD here and RAW there).
                if isinstance(it, Food) or sp:
                    detail = f"+{sp} SP"
                    badge = 'FOOD'
                    badge_color = FP.SUCCESS_TEXT
                else:
                    detail = "Raw ingredient"
                    badge = 'RAW'
                    badge_color = FP.WARNING_TEXT
                xp = max(20, min(80, int(getattr(it, 'sp_restore', 20) or 20) // 2))
                details += [
                    (f"Heals {who} by a quarter of its health ({heal_share}%) "
                     f"and gives {xp} XP.", FP.BODY_TEXT, self.font_sm),
                    (f"You carry {n}. Feeding uses one.", FP.FADED_TEXT, self.font_sm),
                ]
            elif attr == 'effect':
                detail = getattr(it, 'effect', '').replace('_', ' ').title()
                badge = 'HEAL'
                badge_color = FP.SUCCESS_TEXT
                # What _apply_pet_heal does with it.
                eff = getattr(it, 'effect', 'heal')
                if eff == 'full_heal':
                    does = f"Poured over {who}, it restores all of its health."
                else:
                    dice = getattr(it, 'power', '') or ('4d8+10' if eff == 'extra_heal' else '2d8+4')
                    does = f"Poured over {who}, it heals {dice} health."
                details += [
                    (does, FP.BODY_TEXT, self.font_sm),
                    (f"You carry {n}. This uses one.", FP.FADED_TEXT, self.font_sm),
                ]
            else:
                detail = ''
                badge = ''
                badge_color = FP.FADED_TEXT
            entries.append({
                'name': iname,
                'detail': detail,
                'key': self._menu_letter(idx),
                'icon': it,
                'badge': badge,
                'badge_color': badge_color,
                'details': details,
            })
        selected_attr = '_pet_feed_sel' if attr == 'sp_restore' else '_pet_heal_sel'
        selected = self._menu_clamp_selection(selected_attr, len(entries))
        full_title = title
        if pet is not None:
            full_title = f"{title} - {pet.name.upper()}"
        self._draw_decision_menu(
            title=full_title,
            entries=entries,
            selected=selected,
            context_lines=[],
            hint="Up/Down: move   PgUp/PgDn: page   Enter or a-z: select   ESC: back",
            border_color=FP.GOLD_BRIGHT,
        )

    def _draw_pet_name_popup(self):
        """Overlay shown when a new pet joins (a Soul Sphere hatches, or the
        abandoned Emberpup comes along). Lets the player type a nickname."""
        pet = getattr(self, '_naming_pet', None)
        buf = getattr(self, '_pet_name_input_buffer', '')
        if pet is None:
            return
        story = getattr(self, '_naming_story', None) or {}
        # a creature kind takes "A"; a companion with its own name does not
        from pet_system import has_own_name
        article = '' if has_own_name(pet.species) else 'A '
        self._ui_input_card(
            story.get('title') or f"{article}{pet.species_name.upper()} APPEARS!",
            story.get('prompt') or "Will you give this companion a name?",
            buf,
            "Type: edit   |   Enter: confirm   |   Esc: skip naming",
            border_color=FP.GOLD,
            title_color=FP.GOLD_BRIGHT,
            placeholder="(unnamed)",
            max_w=660,
        )

    def _draw_confirm_exit(self):
        self._ui_message_card(
            "SAVE YOUR PROGRESS?",
            ["Save & Exit keeps this run so you can resume it later.",
             "Abandon ends this run for good: its save is deleted."],
            options=[
                {'key': 'Y', 'label': 'Save & Exit', 'color': FP.GOLD_BRIGHT},
                {'key': 'N', 'label': 'Abandon This Run (Deletes The Save)',
                 'color': FP.DANGER_TEXT_LIGHT, 'danger': True},
                {'key': 'C / Esc', 'label': 'Keep playing', 'color': FP.HINT_TEXT},
            ],
            footer="Enter: save & exit",
            border_color=FP.GOLD,
            max_w=660,
            max_h=360,
        )

    def _draw_exit_quest(self):
        self._ui_message_card(
            "COMPLETE YOUR QUEST?",
            ["You carry the Philosopher's Stone. Leave the dungeon?"],
            options=[
                {'key': 'Y', 'label': 'Complete quest', 'color': FP.GOLD_BRIGHT},
                {'key': 'N / Esc', 'label': 'Keep playing', 'color': FP.HINT_TEXT},
            ],
            footer="Y / N: choose",
            border_color=FP.GOLD,
            max_w=660,
            max_h=330,
        )

    def _draw_abandon_quest(self):
        self._ui_message_card(
            "ABANDON YOUR QUEST?",
            ["You have not found the Philosopher's Stone."],
            options=[
                {'key': 'Y', 'label': 'Abandon quest', 'color': FP.DANGER_TEXT_LIGHT,
                 'danger': True},
                {'key': 'N / Esc', 'label': 'Keep playing', 'color': FP.HINT_TEXT},
            ],
            footer="Y / N: choose",
            border_color=FP.WARNING_TEXT,
            max_w=660,
            max_h=330,
        )

    def _draw_chicken(self):
        self._ui_message_card(
            "What's Wrong, McFly? Chicken?",
            ["Leaving without the Stone ends the quest."],
            options=[
                {'key': '1', 'label': 'Yes, I am a coward.', 'color': FP.DANGER_TEXT_LIGHT,
                 'danger': True},
                {'key': '2', 'label': 'Nobody calls me chicken!', 'color': FP.GOLD_BRIGHT},
            ],
            footer="1 / 2: choose",
            border_color=FP.AMBER_ACCENT,
            max_w=700,
            max_h=360,
        )

    def _draw_story_popup(self):
        """Render the current narrative popup over the game world."""
        if not self.popup_data:
            return
        d = self.popup_data
        draw_overlay(self.screen, 190, (8, 6, 2))

        accent = d['accent']
        raw_lines = d['lines']
        code = d.get('code')
        bw = min(S(920), layout.WINDOW_W - S(96))
        bx = (layout.WINDOW_W - bw) // 2

        # (text, colour) paragraphs, '' a half line between two.
        paras = []
        buf = ''

        def add(text):
            paras.append((text, (200, 195, 160) if text.startswith('"') else FP.PARCHMENT_LIGHT))
        for line in raw_lines:
            if line == '':
                if buf:
                    add(buf)
                    buf = ''
                add('')
            else:
                buf = (buf + ' ' + display_text(line)).strip() if buf else display_text(line)
        if buf:
            add(buf)

        kit = kit_on()
        code_h = S(46) if code else 0
        max_h = layout.WINDOW_H - S(48)
        if kit:
            # Exactly what the panel holds: band, plaque, text, reward code,
            # divider + key footer (a fixed allowance left a third empty).
            chrome = (2 * S(16) + S(self._HEADER_H) + S(12) + S(4)
                      + S(8) + key_hints_height() + S(32) + S(14))
        else:
            chrome = S(122)
        max_txt = bw - 2 * S(36) - (2 * S(16) if kit else 0)

        def measure(size):
            f = get_font('body', size)
            r = f.get_height() + S(4)
            h = sum(len(self._ui_cached_lines(text, f, max_txt)) * r if text else r // 2
                    for text, _col in paras)
            return chrome + h + code_h

        # An unlock (game_seeker._show_achievement_popup): up to three
        # achievements, each its badge in a rarity frame, name, text and
        # Reward Code (seeker_screen.draw_block), above the popup's lines.
        # The badges shrink from 128 px until the popup fits the window.
        achs = list(d.get('achievements') or [])[:3]
        ach_bp = ach_h = 0
        ach_gap = S(14)

        def ach_height(bp):
            import seeker_screen
            return (sum(seeker_screen.block_height(e, max_txt, bp) for e in achs)
                    + ach_gap * (len(achs) - 1) + S(12))

        sizes, needed_h = (19, 16), measure(19)
        if achs:
            for size in (128, 112, 96, 80, 64):
                ach_bp = S(size)
                ach_h = ach_height(ach_bp)
                if needed_h + ach_h <= max_h:
                    break
        if needed_h + ach_h > max_h:
            sizes, needed_h = (16,), measure(16)
        needed_h += ach_h

        bh = min(max_h, max(S(250), needed_h))
        by = (layout.WINDOW_H - bh) // 2
        panel = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, panel, border_color=accent)
        body_top = self._ui_header(panel, d['title'], border_color=accent,
                                   title_color=accent)
        b = panel_band('panel', panel)
        if b:
            _div, keys, foot_bottom = self._ui_footer_metrics(panel)
            y = body_top + S(4)
            body_bottom = foot_bottom - code_h
            tx = bx + b + S(32)
        else:
            y = by + S(74)
            body_bottom = by + bh - S(48) - code_h
            tx = bx + S(36)
        page = None
        words_shown = True
        if achs:
            import seeker_screen
            heights = [seeker_screen.block_height(e, max_txt, ach_bp) for e in achs]
            room, words_h = body_bottom - y, measure(16) - chrome - code_h - S(4)
            last = 0
            while (last < len(achs)
                   and sum(h + ach_gap for h in heights[last:]) - ach_gap + S(12) + words_h > room):
                last += 1
            top = 0
            if last:
                # Too many for the window at their smallest: Up / Down step
                # through them, and the words under them close the last page.
                ident = ('achievements', tuple(str(e.get('name', '')) for e in achs))
                held = self.__dict__.get('_story_page') or {}
                top = min(last, held['at']) if held.get('page') == ident else 0
                page = {'page': ident, 'at': top}
                words_shown = top == last
            drawn = 0
            for e, h in zip(achs[top:], heights[top:]):
                if drawn and y + h > body_bottom:
                    break
                y += seeker_screen.draw_block(self.screen, tx, y, max_txt, e, ach_bp,
                                              bg=KT.INTERIOR if b else FP.MIDNIGHT) + ach_gap
                drawn += 1
            if drawn:
                y += S(12) - ach_gap
        # All of it: shrink, then Up / Down scroll (bug bash 3.6.0 h3-11: the
        # intro stopped at "Should you discover any, carry" at 960x540).
        # With achievements, "Show this code to Dad." sits centred under the
        # codes (centred text is drawn about the rect's x).
        scrolls = False
        if words_shown:
            story = pygame.Rect(bx + bw // 2 if achs else tx, y, max_txt, max(0, body_bottom - y))
            scrolls = self._ui_story_page(paras, story, sizes,
                                          align='center' if achs else 'left')
        if page is not None:
            self._story_page, scrolls = page, True

        if code:
            code_y = (body_bottom + S(4)) if b else by + bh - S(84)
            code_rect = pygame.Rect(bx + S(34) + b, code_y, bw - 2 * (S(34) + b), S(40))
            if not (b and ui_theme.draw_piece(self.screen, 'card', code_rect,
                                              body_color=KT.RAISED)):
                pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, code_rect,
                                 border_radius=6)
                pygame.draw.rect(self.screen, accent, code_rect, 1,
                                 border_radius=6)
            label = "Reward Code: "
            font_label = get_font('small', 16, bold=True)
            font_code = get_font('heading', 22)
            total_w = font_label.size(label)[0] + font_code.size(code)[0]
            lx = code_rect.centerx - total_w // 2
            self._ui_blit_text(label, font_label, FP.PARCHMENT_LIGHT,
                               lx, code_rect.y + S(10))
            self._ui_blit_text(code, font_code, FP.GOLD_BRIGHT,
                               lx + font_label.size(label)[0],
                               code_rect.y + S(6))

        if b:
            draw_divider(self.screen, bx + b + S(28), _div, bw - 2 * (b + S(28)))
            draw_key_hints(self.screen, keys,
                           "Up/Down: scroll   |   Any other key: continue" if scrolls
                           else "Any key: continue")
        else:
            self._ui_blit_text("Up/Down: scroll   |   Any other key: continue" if scrolls
                               else "Press any key to continue", get_font('small', 16),
                               FP.HINT_TEXT, bx + bw // 2, by + bh - S(30),
                               align='center')

    def _fit_ui_font(self, role: str, start_size: int, text: str, max_w: int,
                     bold: bool = False, min_size: int = 18):
        """Return the largest theme font size that fits a single-line label."""
        size = start_size
        font = get_font(role, size, bold=bold)
        while size > min_size and font.size(text)[0] > max_w:
            size -= 2
            font = get_font(role, size, bold=bold)
        return font

    def _draw_end_title_block(self, cx: int, cy: int, title_text: str,
                              sub_text: str, title_col: tuple, sub_col: tuple,
                              fil_strong: tuple, fil_subtle: tuple,
                              sub_glow: tuple | None = None,
                              title_glow: tuple | None = None) -> int:
        """Lay out the ending's title and subtitle and return the next y.

        With the art kit the title is the HEADER of the ending's one framed
        panel: this only measures it and hands the spec to
        ``_draw_end_summary``, which draws the frame from the title's top
        and paints the kit's header plaque (scroll-roll ends, gold rim)
        inset in the frame band with the title on it (VISUAL_REVIEW_2 minor
        1: a plain rectangle bolted on top of the frame). Without art the
        title sits on its own flat plaque, as before.

        DESIGN_RULES 1.1 (text sits on flat colour): the rune circles and
        candle glow are drawn BEFORE this, so the plaque covers them and no
        ray or arc crosses a letter (VISUAL_REVIEW must-fix 2). The filigree
        rule sits in the gap between the lines, never through them."""
        plaque_w = min(S(780), layout.WINDOW_W - S(120))
        kit = kit_on('header') and panel_band('panel', pygame.Rect(0, 0, plaque_w, S(400)))
        b = panel_band('panel', pygame.Rect(0, 0, plaque_w, S(400))) if kit else 0
        # Between the plaque's scroll-roll ends (kit) or its hairlines.
        inner_w = plaque_w - (2 * b + 2 * S(40) if kit else S(48))
        title_font = self._fit_ui_font('title', 42, title_text, inner_w,
                                       bold=True, min_size=28)
        sub_font = self._fit_ui_font('heading', 26, sub_text, inner_w,
                                     min_size=20)

        title_w, title_h = title_font.size(title_text)
        sub_w, sub_h = sub_font.size(sub_text)
        pad = S(12)
        top = max(S(16), cy - S(295))
        if kit:
            # The panel's top edge is ``top``; the plaque sits inside the band.
            # Its painted rim is the bottom 12 px (scale 1): the text keeps
            # clear of it.
            title_y = top + b + S(10)
        else:
            title_y = top + pad
        mid_bar_y = title_y + title_h + S(6)
        sub_y = mid_bar_y + S(8)
        if kit:
            plaque_h = sub_y + sub_h + S(10) + S(12) - (top + b)
            self._end_title_spec = dict(
                top=top, plaque_h=plaque_h, title=(title_text, title_font, title_col,
                                                   title_glow, title_y),
                sub=(sub_text, sub_font, sub_col, sub_glow, sub_y),
                bar=(mid_bar_y, fil_strong, max(title_w, sub_w)), cx=cx)
            return top + b + plaque_h + S(12)
        self._end_title_spec = None
        plaque_bottom = sub_y + sub_h + pad
        plaque = pygame.Rect(cx - plaque_w // 2, top, plaque_w, plaque_bottom - top)
        # A flat field with a gold hairline frame: drawn as an outlined box
        # so the layout gates see the text as sitting in a panel.
        self.screen.fill(KT.PLAQUE, plaque)
        pygame.draw.rect(self.screen, KT.GOLD_DARK, plaque, 1)
        pygame.draw.rect(self.screen, fil_strong, plaque.inflate(-S(6), -S(6)), 1)
        self._draw_end_title_text(cx, plaque_w, (title_text, title_font, title_col,
                                                 title_glow, title_y),
                                  (sub_text, sub_font, sub_col, sub_glow, sub_y),
                                  (mid_bar_y, fil_strong, max(title_w, sub_w)))
        return plaque.bottom + S(4)

    def _draw_end_title_text(self, cx, plaque_w, title, sub, bar):
        title_text, title_font, title_col, title_glow, title_y = title
        sub_text, sub_font, sub_col, sub_glow, sub_y = sub
        mid_bar_y, fil_strong, text_w = bar
        title_w = title_font.size(title_text)[0]
        sub_w = sub_font.size(sub_text)[0]
        title_pos = (cx - title_w // 2, title_y)
        if title_glow:
            draw_glow_text(self.screen, title_font, title_text, title_col,
                           title_pos, glow_color=title_glow)
        else:
            draw_shadow_text(self.screen, title_font, title_text, title_col,
                             title_pos)
        bar_w = min(plaque_w - S(80), text_w + S(40))
        draw_filigree_bar(self.screen, cx - bar_w // 2, mid_bar_y + S(1), bar_w, fil_strong)
        if sub_glow:
            draw_glow_text(self.screen, sub_font, sub_text, sub_col,
                           (cx - sub_w // 2, sub_y), glow_color=sub_glow,
                           glow_r=2)
        else:
            draw_shadow_text(self.screen, sub_font, sub_text, sub_col,
                             (cx - sub_w // 2, sub_y), offset=2)

    def _draw_end_summary(self, cx: int, start_y: int, grade: str,
                          grade_col: tuple, score: int, stats: list,
                          score_col: tuple, accent: tuple,
                          breakdown: str | None = None,
                          high_score_col: tuple | None = None,
                          review_text: str | None = None) -> None:
        """Draw measured score table, optional breakdown, high scores, prompt."""
        from highscore_system import get_top

        content_w = min(S(680), layout.WINDOW_W - S(120))
        small_layout = layout.WINDOW_H < S(800)
        grade_font = self.font_xl if not small_layout else get_font('title', 34, bold=True)
        score_font = self.font_lg if not small_layout else get_font('heading', 28)
        row_font = self.font_md if not small_layout else get_font('body', 23)
        small_font = self.font_sm if not small_layout else get_font('body', 18)

        y = start_y
        panel_w = min(S(780), layout.WINDOW_W - S(120))
        panel_y = max(S(70), start_y - (S(4) if kit_on() else S(14)))
        target_panel_h = S(560) if not small_layout else S(470)
        panel_h = max(S(360), min(target_panel_h, layout.WINDOW_H - panel_y - S(30)))
        spec = getattr(self, '_end_title_spec', None)
        if spec:
            # One frame from the title's top: the title is this panel's header.
            bottom = panel_y + panel_h
            panel_y = spec['top']
            panel_h = bottom - panel_y
        panel = pygame.Rect(cx - panel_w // 2, panel_y, panel_w, panel_h)
        draw_dark_panel(self.screen, panel, border_color=accent)
        # With the kit, everything sits inside the frame band and the keys
        # are badges in a footer (Esc / R), like every other modal.
        b = panel_band('panel', panel)
        keys = None
        if spec and b:
            plaque = pygame.Rect(panel.x + b, panel.y + b, panel.w - 2 * b, spec['plaque_h'])
            if not ui_theme.draw_piece(self.screen, 'header', plaque, accent=accent):
                self.screen.fill(KT.PLAQUE, plaque)
            self._draw_end_title_text(spec['cx'], panel_w, spec['title'], spec['sub'],
                                      spec['bar'])
            start_y = plaque.bottom + S(12)
        if b:
            y = (start_y if spec else panel.y + b + S(12))
            content_w = min(content_w, panel_w - 2 * (b + S(28)))
            _div, keys, foot_bottom = self._ui_footer_metrics(panel)
            draw_divider(self.screen, panel.x + b + S(28), _div, panel_w - 2 * (b + S(28)))
            pairs = [("S", "Your Story")]
            if review_text:
                pairs.append(("R", "Review the missed questions"))
            # Esc goes back to the title screen (it said "Close"; "Back to
            # the Title" no longer fit the footer at 16 px in a small window).
            pairs.append(("Esc", "Title"))
            draw_key_hints(self.screen, keys, pairs)

        grade_s = grade_font.render(grade, True, grade_col)
        score_text = f"Final Score:  {score:,}"
        score_w, score_h = score_font.size(score_text)
        head_gap = S(36)
        head_w = grade_s.get_width() + head_gap + score_w
        hx = cx - head_w // 2
        self.screen.blit(grade_s, (hx, y))
        draw_shadow_text(self.screen, score_font, score_text, score_col,
                         (hx + grade_s.get_width() + head_gap, y + S(2)))
        y += max(grade_s.get_height(), score_h) + S(8)

        label_w = max(row_font.size(label + " :")[0] for label, _, _ in stats)
        value_w = max(row_font.size(value)[0] for _, value, _ in stats)
        gap = S(22)
        table_w = min(content_w, label_w + gap + value_w)
        lx = cx - table_w // 2
        vx = lx + label_w + gap
        row_gap = row_font.get_height() + S(2)
        for label, value, col in stats:
            lbl_s = row_font.render(label + " :", True, FP.FADED_TEXT)
            val_s = row_font.render(value, True, col)
            self.screen.blit(lbl_s, (lx, y))
            self.screen.blit(val_s, (vx, y))
            y += row_gap

        y += S(4)
        if b:
            # Clear of the ornament's full reach on both sides.
            y += divider_reach()
            draw_divider(self.screen, cx - content_w // 2, y, content_w)
            y += divider_reach() + S(4)
        else:
            draw_filigree_bar(self.screen, cx - content_w // 2, y, content_w, accent)
            y += S(12)

        if breakdown:
            for line in self._wrap_text(breakdown, small_font, content_w):
                b_surf = small_font.render(line, True, FP.FADED_TEXT)
                self.screen.blit(b_surf, (cx - b_surf.get_width() // 2, y))
                y += small_font.get_height() + S(1)
            y += S(9)

        top = get_top(5)
        prompt_s = row_font.render("S: Your Story   ESC: close", True, FP.HINT_TEXT)
        bottom_limit = panel_y + panel_h - S(20)
        if keys is not None:
            prompt_s = pygame.Surface((0, 0))
            bottom_limit = foot_bottom
            review_text = None
        hs_title_h = small_font.get_height() + S(2)
        hs_row_h = small_font.get_height() + S(1)
        available = bottom_limit - y - prompt_s.get_height() - S(10)
        rows_fit = max(0, (available - hs_title_h) // hs_row_h)
        show_n = min(len(top), 5, rows_fit)

        if show_n > 0:
            hs_title = small_font.render("High Scores", True,
                                         readable(high_score_col or accent, KT.INTERIOR))
            self.screen.blit(hs_title, (cx - hs_title.get_width() // 2, y))
            y += hs_title_h
            # A real table: rank, name, score, grade and level each in its
            # own column, so the rows line up (they were centred one by one).
            rows = [(f"{i + 1}.", str(e.get('name', '?'))
                     + (f", {e['title']}" if e.get('title') else ''), f"{e['score']:,}",
                     str(e.get('grade', '?')), f"Floor {e.get('level', 0)}",
                     e['score'] == score) for i, e in enumerate(top[:show_n])]
            cols = [max(small_font.size(r[k])[0] for r in rows) for k in range(5)]
            cgap = S(18)
            tw = sum(cols) + cgap * 4
            x0 = cx - tw // 2
            for r in rows:
                col = (high_score_col or FP.GOLD_BRIGHT) if r[5] else FP.FADED_TEXT
                x = x0
                for k in range(5):
                    cs = small_font.render(r[k], True, col)
                    # numbers right-aligned, words left-aligned
                    dx = cols[k] - cs.get_width() if k in (0, 2) else 0
                    self.screen.blit(cs, (x + dx, y))
                    x += cols[k] + cgap
                y += hs_row_h
            y += S(4)

        if review_text and y + row_font.get_height() < bottom_limit - prompt_s.get_height() - S(6):
            review_s = row_font.render(review_text, True, FP.GOLD_BRIGHT)
            self.screen.blit(review_s, (cx - review_s.get_width() // 2, y))
            y += row_font.get_height() + S(4)

        if keys is None:
            prompt_y = min(y + S(2), bottom_limit - prompt_s.get_height())
            self.screen.blit(prompt_s, (cx - prompt_s.get_width() // 2, prompt_y))

    def _draw_victory_screen(self):
        """Victory screen — branches on `_secret_victory` to render the
        distinct Abyss-victory variant (arcane purple, "DEATH IS DEAD"
        headline) when the player triggered the secret ending.
        """
        is_secret = bool(getattr(self, '_secret_victory', False))

        if is_secret:
            # Arcane-purple Abyss palette — distinct from the gold Stone-exit
            # victory, but stays within Christian-Crusader framing (Michael's
            # judgment of Death, per Revelation).
            overlay_col = (16, 6, 24)
            ring_outer  = (*FP.ARCANE_DIM, 150)
            ring_inner  = (*FP.ARCANE_BRIGHT, 110)
            candle_int  = 0.6
            fil_strong  = FP.ARCANE_BRIGHT
            fil_subtle  = FP.ARCANE
            title_text  = "DEATH IS DEAD"
            sub_text    = "The Abyss has closed over Death for ever."
            title_col   = FP.ARCANE_BRIGHT
            sub_col     = FP.ARCANE_ACCENT
            glow_col    = None
        else:
            overlay_col = (12, 10, 0)
            ring_outer  = (*FP.GOLD_DARK, 120)
            ring_inner  = (*FP.GOLD, 90)
            candle_int  = 0.9
            fil_strong  = FP.GOLD
            fil_subtle  = FP.GOLD_DARK
            title_text  = "VICTORY!"
            sub_text    = "You have borne the Philosopher's Stone home to Amber."
            title_col   = FP.GOLD_BRIGHT
            sub_col     = FP.PARCHMENT_LIGHT
            glow_col    = None

        draw_overlay(self.screen, 190, overlay_col)
        score = self._calc_score()
        grade, grade_col = self._get_grade(score)
        cx    = layout.WINDOW_W // 2
        cy    = layout.WINDOW_H // 2

        # Animated rune circles (counter-rotating)
        t = pygame.time.get_ticks() / 1000.0
        draw_rune_circle(self.screen, cx, cy, S(280), ring_outer, t, 16)
        draw_rune_circle(self.screen, cx, cy, S(190), ring_inner, -t * 1.3, 10)
        draw_candle_glow(self.screen, cx, cy, candle_int)
        if getattr(self, '_end_story_open', False):
            self._draw_your_story(fil_strong)
            return

        start_y = self._draw_end_title_block(
            cx, cy, title_text, sub_text, title_col, sub_col,
            fil_strong, fil_subtle, sub_glow=glow_col)

        total_q = self.correct_answers + self.wrong_answers
        acc_pct  = int(100 * self.correct_answers / total_q) if total_q else 0
        stats = [
            ("Turns Survived",        f"{self.turn_count:,}",                FP.BODY_TEXT),
            ("Deepest Level",         f"{self.level_mgr.max_level_reached}",  FP.BODY_TEXT),
            ("Monsters Slain",        f"{self.level_mgr.monsters_killed:,}",  FP.BODY_TEXT),
            ("Gold Earned",           f"{getattr(self, 'gold_earned', 0):,}", FP.GOLD_PALE),
            ("Gold Carried",          f"{self.player_gold:,}",               FP.GOLD_PALE),
            ("Treasure",              self._end_treasure_text(),            FP.GOLD_BRIGHT),
            ("Questions Answered",    f"{total_q:,}",                         FP.BODY_TEXT),
            ("Correct Answers",    self._end_accuracy_text(self.correct_answers, self.wrong_answers),
             (120, 210, 120) if acc_pct >= 70 else FP.WARNING_TEXT),
        ]
        breakdown = (f"({self.turn_count}x10)  +  ({self.level_mgr.max_level_reached}x1000)  +"
                     f"  ({self.level_mgr.monsters_killed}x100)  +  50,000 stone bonus")
        if self._treasure_score():
            breakdown += f"  +  {self._treasure_score():,} treasure"
        if getattr(self, '_secret_victory', False):
            # (the score has it: the breakdown was 50,000 short)
            breakdown += "  +  50,000 Death is dead"

        # (The high score was written when the run ended, in _on_game_over:
        # drawing code records nothing.)
        if not getattr(self, '_victory_fanfare_played', False):
            self._victory_fanfare_played = True
            try:
                import sound_system as _vs
                _vs.play('victory')
            except Exception:
                pass

        self._draw_end_summary(
            cx, start_y, grade, grade_col, score, stats,
            FP.GOLD_BRIGHT, fil_subtle, breakdown=breakdown,
            high_score_col=FP.GOLD_BRIGHT)

    def _draw_death_screen(self):
        # FANTASY: Dark blood-red death screen with animated runes
        draw_overlay(self.screen, 180, (50, 0, 0))
        score = self._calc_score()
        cx    = layout.WINDOW_W // 2
        cy    = layout.WINDOW_H // 2

        t = pygame.time.get_ticks() / 1000.0
        draw_rune_circle(self.screen, cx, cy, S(260), (*FP.BURGUNDY, 110), t * 0.4, 14)
        draw_rune_circle(self.screen, cx, cy, S(170), (*FP.BLOOD, 70),     -t * 0.6, 8)
        if getattr(self, '_end_story_open', False):
            self._draw_your_story(FP.BURGUNDY_MID)
            return

        from boss_levels import is_side_floor as _side
        _on_side = _side(self.dungeon_level)      # (numbered 999 or 997: not a level to name)
        if self.defeat_reason == 'fled':
            title_text = "YOU FLED THE DUNGEON"
            sub_text   = "You turned back, and left Amber to its doom."
            tc = FP.WARNING_TEXT
        elif self.defeat_reason == 'starved':
            title_text = "YOU HAVE STARVED"
            sub_text   = (f"Hunger claimed you on the {floor_label(self.dungeon_level)}." if _on_side
                          else f"Hunger claimed you on level {self.dungeon_level}.")
            tc = FP.WARNING_TEXT
        else:
            title_text = "YOU HAVE DIED"
            sub_text   = (f"Slain on the {floor_label(self.dungeon_level)}." if _on_side
                          else f"Slain on dungeon level {self.dungeon_level}.")
            tc = FP.DEATH_SUB

        grade, grade_col = self._get_grade(score)

        start_y = self._draw_end_title_block(
            cx, cy, title_text, sub_text, FP.DEATH_TITLE, tc,
            FP.BURGUNDY_MID, FP.BURGUNDY_MID,
            title_glow=FP.DEATH_GLOW)

        total_q  = self.correct_answers + self.wrong_answers
        acc_pct  = int(100 * self.correct_answers / total_q) if total_q else 0
        stats = [
            ("Turns Survived",     f"{self.turn_count:,}",                   FP.BODY_TEXT),
            ("Deepest Level",      f"{self.level_mgr.max_level_reached}",     FP.BODY_TEXT),
            ("Monsters Slain",     f"{self.level_mgr.monsters_killed:,}",     FP.BODY_TEXT),
            ("Gold Earned",        f"{getattr(self, 'gold_earned', 0):,}",    FP.GOLD_PALE),
            ("Gold Carried",       f"{self.player_gold:,}",                   FP.GOLD_PALE),
            ("Treasure",           self._end_treasure_text(),                FP.GOLD_BRIGHT),
            ("Questions Answered", f"{total_q:,}",                            FP.BODY_TEXT),
            ("Correct Answers",    self._end_accuracy_text(self.correct_answers, self.wrong_answers),
             (120, 210, 120) if acc_pct >= 70 else FP.WARNING_TEXT),
        ]

        # (The high score was written when the run ended, in _on_game_over.)

        review_text = None
        if self.missed_questions:
            review_text = f"Press R to review {len(self.missed_questions)} missed questions"

        self._draw_end_summary(
            cx, start_y, grade, grade_col, score, stats,
            FP.GOLD_PALE, FP.BURGUNDY_DARK,
            high_score_col=FP.GOLD_PALE,
            review_text=review_text)

    # ------------------------------------------------------------------
    # Post-death missed question review

    # ------------------------------------------------------------------
    # Knowledge / records screen helpers

    def _ui_blit_text(self, text, font, color, x, y, *, align='left',
                      max_width=None):
        text = str(text)
        if max_width is not None and font.size(text)[0] > max_width:
            lines = self._wrap_text(text, font, max_width)
            text = lines[0] if lines else ''
        surf = font.render(text, True, color)
        if align == 'center':
            x -= surf.get_width() // 2
        elif align == 'right':
            x -= surf.get_width()
        self.screen.blit(surf, (x, y))
        return surf.get_rect(topleft=(x, y))

    def _ui_wrap_text(self, text, font, color, rect, *, line_gap=3,
                      max_lines=None):
        y = rect.y
        drawn = 0
        chunks = str(text).splitlines() or ['']
        for chunk in chunks:
            for line in self._wrap_text(chunk, font, rect.w) or ['']:
                if max_lines is not None and drawn >= max_lines:
                    return y
                if y + font.get_height() > rect.bottom:
                    return y
                self._ui_blit_text(line, font, color, rect.x, y)
                y += font.get_height() + S(line_gap)
                drawn += 1
        return y

    # -- Panel chrome shared by every modal (Midnight Codex kit) -----------
    # With the art kit loaded a panel has a painted frame BAND (16 px at UI
    # scale 1, ``ui_theme.band``): the header plaque is inset inside it and
    # every piece of content stays inside it. Without art the band is 0 and
    # every helper below lays out exactly as it did before the kit.

    _HEADER_H = 48          # modal header height, UI px

    def _ui_header(self, panel, title, *, border_color=FP.GOLD, title_color=None,
                   h=None, font=None, kind='panel', right_reserve=0,
                   left_reserve=0):
        """Header of ``panel`` and, without art, the divider under it.
        Returns the y where the panel's body may start."""
        panel = pygame.Rect(panel)
        h = S(self._HEADER_H if h is None else h)
        if kit_on('header'):
            title_color = None          # the kit's titles are all gold
        hr = draw_header_bar(self.screen, (panel.x, panel.y, panel.w, h), text=display_text(title),
                             font=font or self.font_lg,
                             text_color=title_color or FP.GOLD_BRIGHT,
                             accent=border_color, right_reserve=right_reserve,
                             left_reserve=left_reserve,
                             frame=(panel, border_color, kind))
        if panel_band(kind, panel) and ui_theme.has('header'):
            return hr.bottom + S(12)
        draw_divider(self.screen, panel.x + S(18), panel.y + h + S(10),
                     panel.w - 2 * S(18))
        return panel.y + h + S(22)

    def _ui_footer_metrics(self, panel, kind='panel'):
        """(divider_y, key_row_rect, body_bottom) of a panel's footer."""
        panel = pygame.Rect(panel)
        b = panel_band(kind, panel)
        if b:
            kh = key_hints_height()
            keys = pygame.Rect(panel.x + b + S(20), panel.bottom - b - S(8) - kh,
                               panel.w - 2 * (b + S(20)), kh)
            div_y = keys.y - S(16)
            return div_y, keys, div_y - S(16)
        y = panel.bottom - S(36)
        return y - S(5), pygame.Rect(panel.x + S(22), y + S(4), panel.w - S(44),
                                     get_font('small', 14).get_height()), panel.bottom - S(52)

    def _ui_modal_panel(self, title, *, border_color=FP.GOLD, max_w=1440,
                        max_h=760, center_window=False, fit_h=None):
        """Overlay + framed panel + header (+ divider); returns the panel rect.

        ``max_w`` / ``max_h`` are caps at UI scale 1 (they grow with it).
        The panel is centred on the WINDOW (SCALE_PLAN.md 3). Its width
        budget is the play area left of the right rail (``GAME_W``), as it
        always was, or the whole window with ``center_window``."""
        draw_overlay(self.screen, 190)
        budget_w = layout.WINDOW_W if center_window else _modal_budget_w()
        bw = min(S(max_w), budget_w - S(48))
        bh = min(S(max_h), layout.WINDOW_H - S(48))
        if fit_h is not None:
            # As tall as the content needs (``fit_h`` screen px), within the cap.
            bh = min(bh, max(S(240), int(fit_h)))
        bx = _centre_x(bw)
        by = _centre_y(bh)
        rect = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, rect, border_color=border_color)
        self._ui_header(rect, title, border_color=border_color)
        return rect

    @staticmethod
    def _ui_modal_body(panel, side=18, top=70, bottom=52):
        """The body area of a ``_ui_modal_panel``: inset ``side`` each side,
        ``top`` below the panel's top edge (under the header and divider),
        ``bottom`` above its bottom edge (over the footer). UI-scale-1 px.
        With the art kit the body also clears the frame band, the inset
        plaque and the key-hint footer."""
        panel = pygame.Rect(panel)
        if panel_band('panel', panel):
            side, top, bottom = side + 12, top + 6, bottom + 28
        return pygame.Rect(panel.x + S(side), panel.y + S(top),
                           panel.w - 2 * S(side), panel.h - S(top) - S(bottom))

    def _ui_subpanel(self, rect, label, *, border_color=FP.GOLD_DARK):
        # Art kit first (ui_theme pieces 'subpanel' + 'subpanel_header');
        # procedural rounded box + label strip otherwise.
        head = pygame.Rect(rect.x + 1, rect.y + 1, rect.w - 2, S(29))
        if ui_theme.draw_piece(self.screen, 'subpanel', rect,
                               accent=border_color, body_color=KT.RAISED):
            ui_theme.draw_piece(self.screen, 'subpanel_header', head,
                                accent=border_color)
            f = get_font('heading', 17, bold=True)
            from fantasy_ui import fit_text
            text = fit_text(display_title(label.upper()), f, head.w - S(40))
            ts = f.render(text, True, KT.TEXT_HEAD)
            self.screen.blit(ts, (head.centerx - ts.get_width() // 2,
                                  head.y + (head.h - S(2) - ts.get_height()) // 2))
        else:
            pygame.draw.rect(self.screen, FP.MIDNIGHT, rect, border_radius=6)
            pygame.draw.rect(self.screen, border_color, rect, 1, border_radius=6)
            pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, head, border_radius=6)
            f = get_font('small', 14, bold=True)
            self._ui_blit_text(label.upper(), f, FP.GOLD_BRIGHT,
                               rect.centerx, rect.y + S(7), align='center')
        return pygame.Rect(rect.x + S(12), rect.y + S(42), rect.w - 2 * S(12),
                           rect.h - S(54))

    def _ui_footer(self, panel_rect, hint):
        panel_rect = pygame.Rect(panel_rect)
        if panel_band('panel', panel_rect):
            div_y, keys, _bottom = self._ui_footer_metrics(panel_rect)
            b = panel_band('panel', panel_rect)
            draw_divider(self.screen, panel_rect.x + b + S(28), div_y,
                         panel_rect.w - 2 * (b + S(28)))
            draw_key_hints(self.screen, keys, hint)
            return
        y = panel_rect.bottom - S(36)
        draw_divider(self.screen, panel_rect.x + S(18), y - S(5),
                     panel_rect.w - 2 * S(18))
        f = get_font('small', 14)
        self._ui_blit_text(hint, f, FP.HINT_TEXT, panel_rect.centerx,
                           y + S(4), align='center',
                           max_width=panel_rect.w - S(44))

    def _ui_chip(self, rect, label, *, active=False, color=FP.GOLD):
        if ui_theme.draw_piece(self.screen, 'chip_active' if active else 'chip',
                               rect, accent=color if active else None):
            f = get_font('body', 16, bold=active)
            col = KT.TEXT_BODY if active else KT.TEXT_DIM
            from fantasy_ui import fit_text
            ts = f.render(fit_text(str(label), f, rect.w - S(10)), True, col)
            self.screen.blit(ts, (rect.centerx - ts.get_width() // 2,
                                  rect.centery - ts.get_height() // 2))
            return
        pygame.draw.rect(self.screen, FP.MIDNIGHT_MID if active else FP.MIDNIGHT,
                         rect, border_radius=5)
        pygame.draw.rect(self.screen, color if active else FP.GOLD_DARK,
                         rect, 1, border_radius=5)
        f = get_font('small', 14, bold=True)     # the no-art look, unchanged
        self._ui_blit_text(label, f, FP.GOLD_BRIGHT if active else FP.FADED_TEXT,
                           rect.centerx, rect.y + S(6), align='center',
                           max_width=rect.w - S(10))

    def _ui_row(self, rect, selected=False, *, fill=None, border=None,
                radius=6) -> bool:
        """A list row: the kit's ``row`` / ``row_selected`` art, or the
        caller's procedural fill + 1 px border. True when art was drawn."""
        if ui_theme.draw_piece(self.screen, 'row_selected' if selected else 'row',
                               rect, body_color=KT.RAISED):
            return True
        if fill is not None:
            pygame.draw.rect(self.screen, fill, rect, border_radius=radius)
        if border is not None:
            pygame.draw.rect(self.screen, border, rect, 1, border_radius=radius)
        return False

    def _ui_row_text(self, color, selected=False):
        """A text colour readable on a (selected) row of the kit."""
        if not kit_on('row'):
            return color
        return readable(color, KT.SELECTED if selected else KT.RAISED)

    def _ui_well(self, rect):
        """The dark well item and creature art sits on (DESIGN_RULES 5.1)."""
        if kit_on():
            rect = pygame.Rect(rect)
            pygame.draw.rect(self.screen, KT.WELL, rect)
            pygame.draw.rect(self.screen, KT.GOLD_DARK, rect, 1)

    def _ui_progress_bar(self, rect, pct, *, color=FP.ARCANE_BRIGHT,
                         label=''):
        if not ui_theme.draw_piece(self.screen, 'bar_track', rect,
                                   body_color=FP.MIDNIGHT):
            pygame.draw.rect(self.screen, FP.MIDNIGHT, rect, border_radius=4)
        art = ui_theme.has('bar_track') and ui_theme.fits('bar_track', rect.w, rect.h)
        inner = rect.inflate(-S(4), -S(4)) if art else rect
        fill_w = int(inner.w * max(0.0, min(1.0, float(pct))))
        if fill_w:
            pygame.draw.rect(self.screen, color,
                             (inner.x, inner.y, fill_w, inner.h),
                             border_radius=0 if art else 4)
        if not ui_theme.draw_piece(self.screen, 'bar_frame', rect, body=False):
            pygame.draw.rect(self.screen, FP.ARCANE_DIM, rect, 1, border_radius=4)
        if label:
            self._ui_blit_text(label, get_font('small', 12), FP.BODY_TEXT,
                               rect.centerx, rect.y - S(2), align='center')

    def _ui_scrollbar(self, rect, scroll, total_lines, visible_lines,
                      *, color=FP.GOLD_DARK):
        if total_lines <= visible_lines:
            return
        track = pygame.Rect(rect.right - S(8), rect.y, S(5), rect.h)
        if not ui_theme.draw_piece(self.screen, 'scroll_track', track,
                                   body_color=FP.MIDNIGHT):
            pygame.draw.rect(self.screen, FP.MIDNIGHT, track, border_radius=3)
        ratio = visible_lines / max(1, total_lines)
        thumb_h = max(S(20), int(track.h * ratio))
        max_scroll = max(1, total_lines - visible_lines)
        thumb_y = track.y + int((track.h - thumb_h) *
                                (max(0, scroll) / max_scroll))
        thumb = pygame.Rect(track.x, thumb_y, track.w, thumb_h)
        if not ui_theme.draw_piece(self.screen, 'scroll_thumb', thumb,
                                   accent=color):
            pygame.draw.rect(self.screen, color, thumb, border_radius=3)

    def _ui_text_lines(self, text, font, width):
        lines = []
        for chunk in str(text).splitlines() or ['']:
            lines.extend(self._wrap_text(chunk, font, width) or [''])
        return lines

    _UI_LINES_KEPT = 4096       # wrapped texts kept between frames

    def _ui_cached_lines(self, text, font, width) -> tuple:
        """``_ui_text_lines``, kept by text, width and font: for what a
        screen has to measure before it can lay itself out, on every frame."""
        kept = self.__dict__.setdefault('_ui_lines_cache', {})
        key = (str(text), font, width)
        lines = kept.get(key)
        if lines is None:
            if len(kept) >= self._UI_LINES_KEPT:
                kept.clear()
            lines = kept[key] = tuple(self._ui_text_lines(text, font, width))
        return lines

    @staticmethod
    def _ui_scroll_text_w(w) -> int:
        """The width ``_ui_draw_scroll_lines`` draws in, of a pane ``w`` wide
        (the bar's lane left free): wrap to this, or a line's last word is
        lost ("Ring of / II", bug bash 3.6.0 h3-12)."""
        return w - S(12)

    @staticmethod
    def _ui_scroll_end(lines, font, room, gap) -> int:
        """How far a pane ``room`` px tall scrolls over ``lines`` (0: all of
        them show). A line taller than the pane's own (a heading) takes more
        than a line's room: the last line must still be reached."""
        visible = max(1, room // (font.get_height() + gap))
        end = max(0, len(lines) - visible)
        used = -gap
        for i in range(len(lines) - 1, end - 1, -1):
            entry = lines[i]
            own = None
            if isinstance(entry, tuple):
                own = entry[4] if entry[0] == '__cells__' else entry[2]
            used += (own or font).get_height() + gap
            if used > room:
                return min(i + 1, len(lines) - 1)
        return end

    def _ui_draw_story(self, paras, rect, sizes, scroll=0, *, blank=None,
                       align='left'):
        """A story, whole: shrink through ``sizes``, then scroll (as the quiz
        does). ``paras`` are (text, colour); an empty text is a gap of
        ``blank`` px (half a line). Returns where it is scrolled to, or None
        when all of it fits.

        _ui_wrap_text stops at the foot of its rect and says nothing: the
        Gate's six fates lost the closing line at 960x540, and the intro and
        the set pieces lost their endings (bug bash 3.6.0)."""
        for size in sizes:
            font = get_font('body', size)
            step = font.get_height() + S(4)
            gap = step // 2 if blank is None else blank
            rows, y, end = [], 0, 0
            for text, col in paras:
                if not text:
                    y += gap
                    continue
                for line in self._ui_cached_lines(text, font, rect.w):
                    rows.append((y, line, col))
                    end = y + font.get_height()
                    y += step
            if end <= rect.h:
                for top, line, col in rows:
                    self._ui_blit_text(line, font, col, rect.x, rect.y + top, align=align)
                return None
        w = rect.w - S(14)                                          # room for the bar
        lines = [(line, col, font) for text, col in paras
                 for line in (self._ui_cached_lines(text, font, w) if text else ('',))]
        return self._ui_draw_scroll_lines(lines, font, FP.PARCHMENT_LIGHT, rect, scroll,
                                          line_gap=4)

    def _ui_story_page(self, paras, rect, sizes, *, blank=None, align='left') -> bool:
        """The story popup's or a set piece's page, whole. True when it
        scrolls: ``_story_page`` then holds where to, for Up / Down
        (game_input._story_scroll_key), and the footer says how."""
        page = tuple(paras)
        held = self.__dict__.get('_story_page') or {}
        at = held['at'] if held.get('page') == page else 0
        at = self._ui_draw_story(page, rect, sizes, at, blank=blank, align=align)
        self._story_page = None if at is None else {'page': page, 'at': at}
        return at is not None

    # The sizes a set piece's story steps down through before it scrolls.
    _SET_PIECE_SIZES = (18, 16)

    def _ui_set_piece_page(self, paras, rect) -> str:
        """A set piece's story or result beside its picture (the Emberpup,
        the Mooble, the Bococho). Returns what the footer must add."""
        rows = []
        for i, p in enumerate(paras):
            if i:
                rows.append(('', FP.PARCHMENT_LIGHT))
            rows.append((display_text(p), FP.PARCHMENT_LIGHT))
        scrolls = self._ui_story_page(rows, rect, self._SET_PIECE_SIZES, blank=S(10))
        return "Up/Down: scroll   |   " if scrolls else ""

    def _ui_action_row(self, rect, key, label, *, color=FP.BODY_TEXT,
                       selected=False, danger=False):
        key = str(key)
        if ui_theme.draw_piece(self.screen, 'row_selected' if selected else 'row',
                               rect, body_color=KT.RAISED):
            if danger:
                # A destructive choice (it deletes something) is told apart
                # by its edge, not only by colour: a 2 px red frame.
                pygame.draw.rect(self.screen, (226, 92, 84), rect, 2)
            key_font = get_font('body', 16, bold=True)
            label_font = get_font('body', 16, bold=True)
            key_w = max(S(40), min(rect.w // 3, key_font.size(key)[0] + S(18)))
            kh = min(rect.h - 2 * S(8), S(32))
            key_rect = pygame.Rect(rect.x + S(9), rect.centery - kh // 2, key_w, kh)
            draw_key_badge(self.screen, key_rect, key, key_font)
            text_rect = pygame.Rect(key_rect.right + S(12), rect.y + S(6),
                                    rect.right - key_rect.right - S(22),
                                    rect.h - 2 * S(6))
            lines = self._wrap_text(label, label_font, text_rect.w)[:2] or ['']
            lh = label_font.get_height() + S(2)
            ty = text_rect.y + max(0, (text_rect.h - lh * len(lines)) // 2)
            col = readable(color, KT.SELECTED if selected else KT.RAISED)
            for line in lines:
                self._ui_blit_text(line, label_font, col, text_rect.x, ty)
                ty += lh
            return
        fill = FP.MIDNIGHT_MID if selected else FP.MIDNIGHT
        pygame.draw.rect(self.screen, fill, rect, border_radius=6)
        pygame.draw.rect(self.screen, FP.GOLD if selected else FP.ARCANE_DIM,
                         rect, 1, border_radius=6)

        key_font = get_font('small', 14, bold=True)
        label_font = get_font('small', 15, bold=True)
        key_w = max(S(42), min(rect.w // 3, key_font.size(key)[0] + S(20)))
        key_rect = pygame.Rect(rect.x + S(8), rect.y + S(8), key_w, rect.h - 2 * S(8))
        if not ui_theme.draw_piece(self.screen, 'key', key_rect, accent=color):
            pygame.draw.rect(self.screen, (96, 34, 28), key_rect, border_radius=5)
            pygame.draw.rect(self.screen, color, key_rect, 1, border_radius=5)
        self._ui_blit_text(key, key_font, color, key_rect.centerx,
                           key_rect.y + max(S(4), (key_rect.h - key_font.get_height()) // 2),
                           align='center')

        text_rect = pygame.Rect(key_rect.right + S(12), rect.y + S(8),
                                rect.right - key_rect.right - S(22),
                                rect.h - 2 * S(8))
        self._ui_wrap_text(label, label_font, color, text_rect,
                           line_gap=0, max_lines=2)

    def _ui_action_row_need(self, w: int, key, label: str, base_h: int) -> int:
        """How tall an ``_ui_action_row`` of width ``w`` must be to hold its
        label (two lines at most), and never less than ``base_h``. In the
        compact layout (a window under 1280x720) the row shrinks with the UI
        scale but its words cannot go under 16 px, so a label that wraps to a
        second line ran out through the row's bottom edge (the race panel's
        "Sprint: half again as far, then a winded leg" at 1024x600; bug bash
        3.5.1 D). The same reckoning as the drawing."""
        key = str(key)
        if kit_on():
            key_font = get_font('body', 16, bold=True)
            label_font = get_font('body', 16, bold=True)
            key_w = max(S(40), min(w // 3, key_font.size(key)[0] + S(18)))
            text_w = w - S(9) - key_w - S(22)
            n = len(self._wrap_text(label, label_font, text_w)[:2] or [''])
            return max(base_h, n * (label_font.get_height() + S(2)) + 2 * S(6))
        key_font = get_font('small', 14, bold=True)
        label_font = get_font('small', 15, bold=True)
        key_w = max(S(42), min(w // 3, key_font.size(key)[0] + S(20)))
        text_w = w - S(8) - key_w - S(22)
        n = len(self._wrap_text(label, label_font, text_w)[:2] or [''])
        return max(base_h, n * label_font.get_height() + 2 * S(8))

    def _ui_message_card(self, title, body_lines, *, options=None,
                         footer='', border_color=FP.GOLD,
                         title_color=None, body_color=FP.BODY_TEXT,
                         max_w=720, max_h=520):
        """Shared wrapped modal for confirmations and small result cards.

        Self-measuring: the panel is as tall as its body + option rows +
        footer (with the kit, plus the frame band and the inset plaque)."""
        draw_overlay(self.screen, 190)
        bw = min(S(max_w), layout.WINDOW_W - S(48))
        body_font = get_font('body', 18)
        small_font = get_font('small', 16)
        kit = kit_on()
        band = S(16) if kit else 0          # measured below once the rect exists
        text_w = bw - 2 * S(36) - 2 * band

        wrapped = []
        for entry in body_lines:
            if entry == '':
                wrapped.append(('', None))
                continue
            if isinstance(entry, tuple):
                text, col = entry[0], entry[1]
            else:
                text, col = entry, body_color
            for line in self._wrap_text(display_text(str(text)), body_font, text_w) or ['']:
                wrapped.append((line, col))

        opts = options or []
        option_h = S(48)
        text_h = sum(S(10) if line == '' else body_font.get_height() + S(4)
                     for line, _ in wrapped)
        if kit:
            foot_h = key_hints_height() + S(40) if footer else S(18)
            bh = (2 * band + S(48) + S(16) + text_h + len(opts) * (option_h + S(8))
                  + (S(10) if opts else 0) + foot_h)
        else:
            bh = S(94) + text_h + (len(opts) * (option_h + S(8))) + S(44)
        bh = min(S(max_h) + 2 * band, layout.WINDOW_H - S(48), max(S(220), bh))
        bx = _centre_x(bw)
        by = _centre_y(bh)
        panel = pygame.Rect(bx, by, bw, bh)

        draw_dark_panel(self.screen, panel, border_color=border_color)
        body_top = self._ui_header(panel, title, border_color=border_color,
                                   title_color=title_color)
        b = panel_band('panel', panel)

        y = body_top + (S(4) if b else S(2))
        options_h = len(opts) * (option_h + S(8))
        if b:
            footer_h = (key_hints_height() + S(40)) if footer else S(18)
            body_bottom = by + bh - b - options_h - footer_h
        else:
            footer_h = S(42) if footer else S(22)
            body_bottom = by + bh - options_h - footer_h - S(8)
        tx = bx + b + S(36) if b else bx + S(36)
        for line, col in wrapped:
            if line == '':
                y += S(10)
                continue
            if y + body_font.get_height() > body_bottom:
                break
            col = col or body_color
            if b:
                col = readable(col, KT.INTERIOR)
            self._ui_blit_text(line, body_font, col, tx, y)
            y += body_font.get_height() + S(4)

        if opts:
            y = max(y + (S(18) if b else S(8)), by + bh - b - options_h - footer_h)
            for opt in opts:
                row = pygame.Rect(bx + b + S(34) if b else bx + S(34), y,
                                  bw - 2 * (b + S(34)) if b else bw - 2 * S(34), option_h)
                self._ui_action_row(row, opt.get('key', ''),
                                    opt.get('label', ''),
                                    color=opt.get('color', FP.BODY_TEXT),
                                    selected=opt.get('selected', False),
                                    danger=opt.get('danger', False))
                y += option_h + S(8)

        if footer:
            if b:
                div_y, keys, _bb = self._ui_footer_metrics(panel)
                draw_divider(self.screen, bx + b + S(28), div_y, bw - 2 * (b + S(28)))
                draw_key_hints(self.screen, keys, footer)
            else:
                self._ui_blit_text(footer, small_font, FP.HINT_TEXT,
                                   bx + bw // 2, by + bh - S(30),
                                   align='center', max_width=bw - S(44))

    def _ui_input_card(self, title, prompt, value, hint, *,
                       border_color=FP.GOLD, title_color=None,
                       placeholder='', max_w=620):
        from fantasy_ui import draw_input_box

        draw_overlay(self.screen, 190)
        kit = kit_on()
        band = S(16) if kit else 0
        bw = min(S(max_w), _modal_budget_w() - S(48))
        # The card is as tall as its prompt wraps to: two fixed lines lost
        # Drop Gold's last in a small window (bug bash 3.6.0 h3-15).
        pf = get_font('body', 18)
        pb = panel_band('panel', pygame.Rect(0, 0, bw, S(238)))
        prompt_w = bw - 2 * (pb + S(32)) if pb else bw - 2 * S(36)
        step = pf.get_height() + S(2)
        prompt_h = max(S(46), len(self._ui_cached_lines(prompt, pf, prompt_w)) * step - S(2))
        bh = S(238) + (2 * band + S(30) if kit else 0) + prompt_h - S(46)
        bx = _centre_x(bw)
        by = _centre_y(bh)
        panel = pygame.Rect(bx, by, bw, bh)
        draw_dark_panel(self.screen, panel, border_color=border_color)
        body_top = self._ui_header(panel, title, border_color=border_color,
                                   title_color=title_color)
        b = panel_band('panel', panel)
        if b:
            prompt_rect = pygame.Rect(bx + b + S(32), body_top + S(2),
                                      bw - 2 * (b + S(32)), prompt_h)
            box = (bx + b + S(56), prompt_rect.bottom + S(10),
                   bw - 2 * (b + S(56)), S(40))
        else:
            prompt_rect = pygame.Rect(bx + S(36), by + S(76), bw - 2 * S(36), prompt_h)
            box = (bx + S(70), by + S(132) + prompt_h - S(46), bw - 2 * S(70), S(38))
        self._ui_wrap_text(prompt, pf,
                           KT.TEXT_BODY if b else FP.BODY_TEXT,
                           prompt_rect, line_gap=2)
        draw_input_box(self.screen, box, value, self.font_md,
                       border_color=border_color, placeholder=placeholder)
        if b:
            div_y, keys, _bb = self._ui_footer_metrics(panel)
            draw_divider(self.screen, bx + b + S(28), div_y, bw - 2 * (b + S(28)))
            draw_key_hints(self.screen, keys, hint)
        else:
            self._ui_blit_text(hint, get_font('small', 16), FP.HINT_TEXT,
                               bx + bw // 2, by + bh - S(32), align='center',
                               max_width=bw - S(44))

    def _ui_draw_scroll_lines(self, lines, font, color, rect, scroll=0,
                              *, line_gap=3):
        line_gap = S(line_gap)
        line_h = font.get_height() + line_gap
        visible = max(1, rect.h // line_h)
        max_scroll = self._ui_scroll_end(lines, font, rect.h, line_gap)
        scroll = max(0, min(int(scroll), max_scroll))
        y = rect.y
        for i, entry in enumerate(lines[scroll:scroll + visible],
                                  start=scroll):
            if isinstance(entry, tuple) and entry and entry[0] == '__cells__':
                y = self._ui_draw_cells(entry, rect, y, line_gap)
                if y is None:
                    break
                continue
            indent = 0
            if isinstance(entry, tuple):
                # (text, colour, font), or with a 4th item: the line's indent
                # in px (a wrapped row's hanging lines on a help page).
                text, col, fnt = entry[:3]
                indent = int(entry[3]) if len(entry) > 3 else 0
                fnt = fnt or font
                col = col or color
            else:
                text, col, fnt = entry, color, font
            if y + fnt.get_height() > rect.bottom:
                break
            self._ui_blit_text(text, fnt, col, rect.x + indent, y,
                               max_width=self._ui_scroll_text_w(rect.w) - indent)
            y += fnt.get_height() + line_gap
        self._ui_scrollbar(rect, scroll, len(lines), len(lines) - max_scroll)
        return scroll

    def _ui_draw_cells(self, entry, rect, y, line_gap):
        """One table row from ``_disc_table_lines``: cells in their columns
        (numbers right-aligned), the last cell wrapped into what is left.
        Returns the next y, or None when the row does not fit."""
        _tag, cells, widths, gap, fnt, col, _w = entry
        if y + fnt.get_height() > rect.bottom:
            return None
        x = rect.x
        lines_used = 1
        for k, cell in enumerate(cells):
            last = k == len(cells) - 1
            if last:
                room = rect.right - S(12) - x
                lines = self._wrap_text(cell, fnt, room) or ['']
                for i, ln in enumerate(lines):
                    if y + i * (fnt.get_height() + line_gap) + fnt.get_height() > rect.bottom:
                        break
                    self.screen.blit(fnt.render(ln, True, col),
                                     (x, y + i * (fnt.get_height() + line_gap)))
                lines_used = len(lines)
            else:
                cs = fnt.render(cell, True, col)
                numeric = cell[:1].isdigit() or cell[:1] in '+-'
                dx = widths[k] - cs.get_width() if numeric and k > 0 else 0
                self.screen.blit(cs, (x + dx, y))
                x += widths[k] + gap
        return y + lines_used * (fnt.get_height() + line_gap)

    def _lore_equip_line(self, item) -> str:
        """The equip line of an armour, shield or ring lore card: the
        quiz's threshold, or Known by Hand once the kind has been worn, and
        the turns a slow piece takes to put on."""
        mark = self._known_by_hand_mark(item)
        from quirk_system import new_kind_threshold
        line = (f"Equip: {mark}, no quiz" if mark
                else _threshold_line("Equip", new_kind_threshold(
                    self.player, getattr(item, 'equip_threshold', '?'))))
        n = self._don_turns(item) if hasattr(self, '_don_turns') else 1
        if n > 1:
            line += f"   Takes {n} turns to put on"
        return line

    def _lore_equipped_slot(self, item):
        """Return the equipped slot name for item, or None when it is not worn."""
        try:
            from items import ARMOR_SLOTS
        except Exception:
            ARMOR_SLOTS = []
        p = self.player
        if getattr(p, 'weapon', None) is item:
            return 'weapon'
        if getattr(p, 'ranged_weapon', None) is item:
            return 'ranged_weapon'
        if getattr(p, 'shield', None) is item:
            return 'shield'
        for idx, equipped in enumerate(getattr(p, 'armor_slots', []) or []):
            if equipped is item and idx < len(ARMOR_SLOTS):
                return ARMOR_SLOTS[idx]
        for idx, equipped in enumerate(getattr(p, 'accessory_slots', []) or []):
            if equipped is item:
                return f'accessory_{idx}'
        if getattr(p, 'amulet_slot', None) is item:
            return 'amulet'
        if getattr(p, 'belt_slot', None) is item:
            return 'belt'
        return None

    def _lore_direct_id_level(self, item):
        if isinstance(item, Corpse):
            # One study knows every corpse of the kind (items.corpse_is_known).
            from items import corpse_is_known
            if corpse_is_known(self.player, item):
                return 5
            return int(getattr(item, 'id_level', 0) or 0)
        if not hasattr(item, 'id_level'):
            return 5
        # One identification knows every copy (items.is_fully_known).
        from items import is_fully_known
        if is_fully_known(item, self.player):
            return 5
        return int(getattr(item, 'id_level', 0) or 0)

    def _lore_bonus_label(self, key, value):
        """A chain-equip tier's bonus in plain words: written ones from the
        data (item_powers.chain_label, data/ui/item_powers.json), the rest
        from the key (Brandon 2026-11-22: the cards said "Stealth In Dark",
        "Mp Bonus")."""
        import item_powers as _ip
        _said = _ip.chain_label(key, value)
        if _said:
            return _said
        if key == 'ac_bonus':
            return f"AC +{value}"
        if key.startswith('resistance_'):
            label = key[len('resistance_'):].replace('_', ' ').title()
            return f"{label} resistance +{value}"
        if key.startswith('stat_bonus_'):
            label = key[len('stat_bonus_'):].upper()
            try:
                return f"{label} {int(value):+d}"
            except (TypeError, ValueError):
                return f"{label} +{value}"
        if key == 'regen_bonus':
            return f"Regeneration +{value}"
        if key.startswith('status_'):
            return f"{key[len('status_'):].replace('_', ' ').title()} status"
        if key.startswith('passive_'):
            return key[len('passive_'):].replace('_', ' ').title()
        return f"{key.replace('_', ' ').title()}: {value}"

    def _lore_item_identity_lines(self, item, id_level):
        shown_name = self._display_name(item)
        lines = [(shown_name, FP.GOLD_BRIGHT, get_font('heading', 20))]
        if hasattr(item, 'id_level'):
            status = "Identified" if id_level >= 5 else "Unidentified"
            lines.append((status, FP.CYAN_ACCENT, self.font_sm))
        # The heading already carries the true name once it is known, so the
        # field below shows what the item LOOKS like unidentified -- that is
        # what the player needs to recognise it on a later run. Skipped when
        # the heading is itself the appearance (kind still unknown).
        unidentified = getattr(item, 'unidentified_name', '')
        if unidentified:
            appearance = self._fix_name_case(unidentified)
            if appearance.lower() not in shown_name.lower():
                lines.append(("Appearance", FP.GOLD_BRIGHT, self.font_sm))
                lines.append((appearance, FP.BODY_TEXT, self.font_sm))

        item_class = getattr(item, 'item_class', type(item).__name__)
        lines.append((f"Class: {item_class.replace('_', ' ').title()}",
                      FP.BODY_TEXT, self.font_sm))
        slot = getattr(item, 'slot', '')
        if slot:
            lines.append((f"Slot: {str(slot).replace('_', ' ').title()}",
                          FP.BODY_TEXT, self.font_sm))
        weight = getattr(item, 'weight', None)
        if weight is not None:
            lines.append((f"Weight: {weight:g}", FP.BODY_TEXT, self.font_sm))

        if hasattr(item, 'buc'):
            # This copy identified or its kind known (the same rule as the Kit and menus).
            if self._copy_buc_known(item):
                aura = getattr(item, 'buc', 'uncursed')
            else:
                aura = "unknown"
            lines.append((f"Aura: {_cap(aura)}", FP.GOLD_PALE, self.font_sm))

        source = "Equipped" if self._lore_equipped_slot(item) else (
            "Pack" if item in getattr(self.player, 'inventory', []) else "Record")
        lines.append((f"Source: {source}", FP.FADED_TEXT, self.font_sm))
        return lines

    def _food_sp(self, item) -> int:
        """The SP a food gives this hero eaten as it is (food_system.food_sp:
        the Widow's Jar's half again). Anything else: its own number."""
        if isinstance(item, Food):
            from food_system import food_sp
            return food_sp(getattr(self, 'player', None), item)
        return int(getattr(item, 'sp_restore', 0) or 0)

    def _food_restores_text(self, item) -> str:
        """ "Restores 45 SP" / "Restores 45 SP and 3 HP": only what it does
        restore, each number bound to its unit by a no-break space so a wrap
        never strands "HP" on a line of its own (it read "45 SP, 0 / HP")."""
        parts = [f"{int(v)} {unit}" for v, unit in
                 ((self._food_sp(item), 'SP'),
                  (getattr(item, 'hp_restore', 0) or 0, 'HP')) if v]
        text = "Restores " + " and ".join(parts) if parts else "Restores nothing"
        from food_system import food_stops
        ills = [str(e).replace('_', ' ') for e in food_stops(item)]
        return f"{text}; stops {' and '.join(ills)}" if ills else text

    def _lore_enchant_text(self, item) -> str:
        """The enchantment, once this copy is identified or its kind known
        (one identification knows every copy: items.is_fully_known)."""
        from items import is_fully_known
        if hasattr(item, 'id_level') and not is_fully_known(item, self.player):
            return '?'
        return f"+{getattr(item, 'enchant_bonus', 0)}"

    def _lore_armour_line(self, item) -> str:
        """The lore screen's armour line: body armour and shields their AC
        (the template's base and the plus, which shows once the copy is
        known); a minor piece its enchantment (bug bash 3.3.2)."""
        import gear as _gear
        if _gear.is_light(item):
            return "No AC: a light, not a shield"
        if _gear.is_standard(item):
            return "No AC: a standard, not a shield"
        known = self._lore_enchant_text(item) != '?'
        if _gear.is_core(item):
            base = int(getattr(item, 'ac_bonus', 0) or 0)
            if not known:
                return f"AC: +{base} and an unknown plus"
            return f"AC: +{_gear.ac_value(item)} (+{base} base, {self._lore_enchant_text(item)} plus)"
        import enchantments as _ench
        if not known:
            return "No AC; its enchantment is unknown"
        return f"No AC; enchantment: {_ench.label(item) or 'none'}"

    def _arsenal_card_lines(self, item) -> list:
        """The arsenal's card lines for ``item`` (slice 5): the coating on a
        weapon and its blows left, a two-hander's parry, what a named
        counter blocks, and what a coating or a thrown flask does. All are
        seen, not identified, so they show either way."""
        import coatings as _coatings
        import counters as _counters
        import stance as _stance
        out = []
        hero = getattr(self, 'player', None)
        if isinstance(item, Weapon):
            out += _coatings.weapon_card_lines(item)
            out += _stance.card_lines(item, hero)        # the Wallace Sword's parry
        out += _counters.card_lines(item)
        out += _coatings.card_lines(item, hero)          # Medea's, Callinicus' numbers
        return out

    def _lore_item_mechanic_lines(self, item, id_level):
        """The dossier's Mechanics pane: What It Does first, the very list
        the Kit card shows (``_item_power_lines``), then the details only
        the dossier gives (material, tier, reach, what equipping asks), a
        chain-equip piece's tiers, a horn's state. Brandon 2026-11-22: "Ring
        of Wizardry gets identified, has nothing useful in mechanics": the
        pane built its own shorter list, and a ring's power, an artifact's
        use and a named piece's own power were on neither."""
        lines = []
        if id_level < 3 and hasattr(item, 'id_level'):
            lines.append(("Mechanics unrevealed", FP.GOLD_BRIGHT, self.font_sm))
            lines.append(("Identify this item to reveal its stats, effects and chain abilities.",
                          FP.FADED_TEXT, self.font_sm))
            return lines

        powers = self._item_power_lines(item)
        if powers:
            lines.append(("What It Does", FP.GOLD_BRIGHT, self.font_sm))
            for _t in powers:
                lines.append((_t, FP.CYAN_ACCENT, self.font_sm))
        said = set(powers)

        if isinstance(item, Weapon):
            dmg_types = ', '.join(_cap(d) for d in (getattr(item, 'damage_types', []) or ['physical']))
            lines += [
                ("Weapon", FP.GOLD_BRIGHT, self.font_sm),
                (f"Type: {_cap(item.weapon_class)}   Material: {_cap(item.material)}   Tier: {item.tier}",
                 FP.BODY_TEXT, self.font_sm),
                (f"Damage: {self._kit_damage_str(item)}   Average: {self._kit_avg_damage(item) or '?'}   Types: {dmg_types}",
                 FP.BODY_TEXT, self.font_sm),
                (f"Reach: {getattr(item, 'reach', 1)}   {'Two-handed' if getattr(item, 'two_handed', False) else 'One-handed'}",
                 FP.BODY_TEXT, self.font_sm),
            ]
            if getattr(item, 'requires_ammo', '') and not getattr(item, 'infinite_ammo', False):
                lines.append((f"Requires ammo: {_cap(item.requires_ammo)}", FP.WARNING_TEXT, self.font_sm))

        elif isinstance(item, Armor):
            lines += [
                ("Armor", FP.GOLD_BRIGHT, self.font_sm),
                (f"Slot: {_cap(item.slot)}   Material: {('Unique' if getattr(item, 'is_unique', False) and str(item.material).lower() in ('legendary', 'adamantine') else _cap(item.material))}   Tier: {item.tier}",
                 FP.BODY_TEXT, self.font_sm),
                (self._lore_armour_line(item), FP.BODY_TEXT, self.font_sm),
                (self._lore_equip_line(item), FP.BODY_TEXT, self.font_sm),
            ]

        elif isinstance(item, Shield) and gear.is_light(item):
            # A torch, a lantern, a lamp (lights.py): held with no question,
            # no AC; what it lights and how long it burns is in What It Does.
            import lights as _lt
            lines += [
                ("Light", FP.GOLD_BRIGHT, self.font_sm),
                (f"Tier: {item.tier}   Equip: in the off hand, no quiz", FP.BODY_TEXT, self.font_sm),
            ]
            for _ll in _lt.card_lines(item) + ["Lights do not add up: only your brightest light counts."]:
                if _ll not in said:
                    lines.append((_ll, FP.CYAN_ACCENT, self.font_sm))

        elif isinstance(item, Shield):
            import gear as _ap_std
            lines += [
                (_ap_std.off_hand_word(item), FP.GOLD_BRIGHT, self.font_sm),
                (f"Material: {('Unique' if getattr(item, 'is_unique', False) and str(item.material).lower() in ('legendary', 'adamantine') else _cap(item.material))}   Tier: {item.tier}",
                 FP.BODY_TEXT, self.font_sm),
                (self._lore_armour_line(item), FP.BODY_TEXT, self.font_sm),
                (self._lore_equip_line(item), FP.BODY_TEXT, self.font_sm),
            ]
            _sl = _ap_std.protection_line(item)
            if _sl and _sl not in said:
                lines.append((_sl, FP.CYAN_ACCENT, self.font_sm))

        elif isinstance(item, Accessory):
            slot = str(getattr(item, 'slot', '') or '')
            lines.append(("Accessory", FP.GOLD_BRIGHT, self.font_sm))
            if slot and slot.lower() != 'none':
                # (the earplugs have no slot: they go in with Apply)
                lines.append((f"Slot: {_cap(slot)}", FP.BODY_TEXT, self.font_sm))
            if slot and slot.lower() != 'none':
                lines.append((self._lore_equip_line(item), FP.BODY_TEXT, self.font_sm))

        elif isinstance(item, (Wand, Scroll, Spellbook, Potion)):
            # What it does is above (item_words.py); here the quiz it asks.
            head = next(w for c, w in ((Wand, "Wand"), (Scroll, "Scroll"),
                                        (Spellbook, "Spellbook"), (Potion, "Potion"))
                        if isinstance(item, c))
            if not isinstance(item, Potion):
                lines.append((head, FP.GOLD_BRIGHT, self.font_sm))
                lines.append((_threshold_line("Science" if isinstance(item, Wand) else "Grammar",
                                              getattr(item, 'quiz_threshold', '?')),
                              FP.BODY_TEXT, self.font_sm))

        elif getattr(item, 'item_class', '') == 'treasure':
            import treasure as _tr
            lines += [
                (_tr.kind_label(item), FP.GOLD_BRIGHT, self.font_sm),
                (f"Weight: {getattr(item, 'weight', 0):g}   (A gold piece weighs 0.1 oz: "
                 f"160 to the pound.)", FP.BODY_TEXT, self.font_sm),
            ]

        elif isinstance(item, Ammo):
            lines += [
                ("Ammunition", FP.GOLD_BRIGHT, self.font_sm),
                (f"Type: {_cap(getattr(item, 'ammo_type', '?'))}   Tier: {getattr(item, 'tier', '?')}",
                 FP.BODY_TEXT, self.font_sm),
            ]

        _arsenal = [t for t in self._arsenal_card_lines(item) if t not in said]
        if _arsenal:
            import coatings as _coat_l
            if _coat_l.is_tool(item):
                lines.append(("Coating and Flask", FP.GOLD_BRIGHT, self.font_sm))
            for _al in _arsenal:
                lines.append((_al, FP.CYAN_ACCENT, self.font_sm))

        if getattr(item, 'set_id', ''):
            lines.append((f"Set: {getattr(item, 'set_name', getattr(item, 'set_id', ''))}",
                          FP.GOLD_PALE, self.font_sm))

        tiers = getattr(item, 'tier_bonuses', None) or {}
        if tiers:
            try:
                from chain_equip import get_chain_subject, get_chain_mode
                subject = get_chain_subject(item)
                mode = get_chain_mode(item)
            except Exception:
                subject = getattr(item, 'equip_chain_subject', '') or 'geography'
                mode = getattr(item, 'equip_chain_mode', '') or 'chain'
            achieved = int(getattr(item, 'achieved_tier', 0) or 0)
            lines += [
                ("Chain abilities", FP.GOLD_BRIGHT, self.font_sm),
                (f"Quiz: {str(subject).title()} {_quiz_mode_phrase(mode)}   Active tier: {achieved}",
                 FP.CYAN_ACCENT, self.font_sm),
            ]
            for tier in range(1, 6):
                bonuses = tiers.get(str(tier), tiers.get(tier, {})) or {}
                labels = [self._lore_bonus_label(k, v) for k, v in bonuses.items()]
                status = "active" if achieved >= tier else "locked"
                color = FP.SUCCESS_TEXT if achieved >= tier else FP.FADED_TEXT
                lines.append((f"T{tier} ({status}): " + ('; '.join(labels) if labels else '?'),
                              color, self.font_sm))

        cb = getattr(item, 'carry_bonus', None) or {}
        import item_powers as _ip_k
        if cb.get('stat') and cb.get('amount') and 'carry_bonus' not in _ip_k.covers(item):
            lines += [
                ("Keepsake", FP.GOLD_BRIGHT, self.font_sm),
                (f"{cb['stat']} +{cb['amount']} while carried", FP.CYAN_ACCENT, self.font_sm),
            ]

        # A horn of legend (horns.py): its power in V, once a run.
        import horns as _horns
        _h = _horns.horn(getattr(item, 'id', ''))
        if _h:
            _pl = getattr(self, 'player', None)
            _hid = item.id
            if _hid in _horns.due(_pl):
                _state = "On the road to you"
            elif _horns.ready(_pl, _hid):
                _state = "Ready, once a run"
            else:
                _state = "Blown: it will not sound again"
            lines += [
                ("Horn of legend", FP.GOLD_BRIGHT, self.font_sm),
                (f"Power (V): {_h.get('label', '')}", FP.CYAN_ACCENT, self.font_sm),
                ("Quiz: History chain: the longer it is, the more answer", FP.BODY_TEXT, self.font_sm),
                ("They never strike a gate's guardian", FP.BODY_TEXT, self.font_sm),
                (_state, FP.SUCCESS_TEXT if _state.startswith('Ready') else FP.FADED_TEXT,
                 self.font_sm),
            ]
            # The Olifant's lesson is Roland's, told by its lore (Brandon,
            # 2026-11-16: the kid must see he blows it early and falls
            # back), not a count of turns; the HUD counts down after the call.
            if _horns.delay(_hid):
                lines.append(("They come late, from far off: blow it before the fight",
                              FP.BODY_TEXT, self.font_sm))

        return lines or [("No revealed mechanics recorded.", FP.FADED_TEXT, self.font_sm)]

    def _lore_corpse_lines(self, corpse, id_level):
        # The body carries only a few of its kind's numbers (Game._make_corpse:
        # health, THAC0, blows, weaknesses and resistances; a graveyard's
        # laid-out skeleton, food_system.make_corpse, hardly any; an old save's
        # body what was copied then). Its kind's own definition fills the rest,
        # and is what the page says it is made of: the Bestiary page's own
        # reading (bug bash 3.5.1 D: a studied stirge swarm's body never said it
        # shrugs off a sword, the very thing the page was rebuilt to tell; a
        # graveyard skeleton's said "HP: ?" and nothing of its weaknesses).
        import affinity as _aff_kind
        body = dict(getattr(corpse, 'monster_def', None) or {})
        kind_def = _aff_kind._monster_defs().get(str(getattr(corpse, 'monster_id', '') or '')) or {}
        mdef = {**kind_def, **body}
        made_of = {**body, **kind_def} if kind_def else body
        identity = [
            (getattr(corpse, 'monster_name', 'Unknown creature'), FP.GOLD_BRIGHT, get_font('heading', 20)),
        ]
        # Its monster family, and where the hero stands with it
        # (src/family_lore.py): studied, or how far a study would take him.
        import family_lore
        _fid = family_lore.family_of(corpse)
        if _fid:
            _studied = getattr(corpse, 'monster_id', '') in (
                getattr(self.player, 'studied_monster_ids', None) or ())
            _prog = family_lore.progress(self.player, _fid)
            if _studied:
                identity.append((f"Family: {family_lore.family_name(_fid)} (studied)",
                                 FP.CYAN_ACCENT, self.font_sm))
                identity.append((f"{family_lore.short_name(_fid)}: {_prog['line']}",
                                 FP.GOLD_PALE, self.font_sm))
            elif _prog['next']:
                identity.append((f"Not yet studied: {family_lore.short_name(_fid)} {_prog['line']}",
                                 FP.CYAN_ACCENT, self.font_sm))
            else:
                # Its family is already known to the top ("Not yet studied:
                # Restless Dead Every tier learned" read as one garbled line).
                identity.append((f"Not yet studied. {family_lore.short_name(_fid)}: every tier learned",
                                 FP.CYAN_ACCENT, self.font_sm))
        else:
            identity.append(("Identified" if id_level >= 5 else "Unstudied",
                             FP.CYAN_ACCENT, self.font_sm))

        mechanics = []
        if id_level >= 2:
            mechanics.append(("Creature stats", FP.GOLD_BRIGHT, self.font_sm))
            mechanics.append((f"HP: {mdef.get('hp', '?')}   THAC0: {mdef.get('thac0', '?')}   Speed: {mdef.get('speed', 1)}",
                              FP.BODY_TEXT, self.font_sm))
            for atk in mdef.get('attacks', []) or []:
                line = f"{atk.get('name', '?').replace('_', ' ').title()}: {atk.get('damage', '?')} ({_cap(atk.get('type', 'physical'))})"
                effect = atk.get('effect')
                if effect:
                    line += f" -> {self._rider_label(atk)} {int(atk.get('effect_chance', 0) * 100)}%"
                if atk.get('steal'):
                    line += " -> Steals"
                mechanics.append((line, FP.BODY_TEXT, self.font_sm))
            for trait in monster_trait_lines(mdef):
                mechanics.append((trait, FP.GOLD_PALE, self.font_sm))
        else:
            mechanics.append(("Unstudied. Study this corpse (I) to reveal its stats, weaknesses and history.",
                              FP.FADED_TEXT, self.font_sm))
            # A kind known by its family, harvested right before: H still
            # asks no question (butchered.py), though the body is unstudied.
            import butchered as _butchered
            _free = _butchered.card_line(self.player, corpse)
            if _free:
                mechanics.append((_free, FP.SUCCESS_TEXT, self.font_sm))

        if id_level >= 3:
            # What it is made of, with how much each changes a blow: the ONE
            # reading the blow itself follows (affinity.bestiary_rows).
            import affinity as _aff_pl
            for _k, _t in _aff_pl.bestiary_rows(made_of):
                mechanics.append((_t, FP.WARNING_TEXT if _k in _BESTIARY_WARM else FP.CYAN_ACCENT,
                                  self.font_sm))

        if id_level >= 2:
            # Harvest yields exactly ONE ingredient per corpse: its kin's
            # (data/items/harvest_map.json; a boss with a trophy gives the
            # trophy). Corpses carry `monster_id`, Monsters `kind`: try both.
            monster_id = (getattr(corpse, 'monster_id', '')
                          or getattr(corpse, 'kind', '')
                          or '')
            legacy_id = getattr(corpse, 'ingredient_id', '')
            try:
                import kitchen
                from food_system import load_ingredient_for, get_recipes_for_ingredient
                person = kitchen.is_person(monster_id, getattr(corpse, 'family', None))
                ingredient_id = (kitchen.ingredient_for_monster(monster_id)
                                 if monster_id and not person else None)
                ing = load_ingredient_for(ingredient_id) if ingredient_id else None
                # Legacy fallback for pre-v2.6.5 corpses in old saves.
                if not ing and legacy_id and not person:
                    ing = load_ingredient_for(legacy_id)
                    ingredient_id = legacy_id
                if person:
                    # A person is searched, never harvested (Brandon,
                    # 2026-11-16): H takes the food from the pack.
                    mechanics.append(("A person: H searches the body for food",
                                      FP.GOLD_PALE, self.font_sm))
                elif ing:
                    label = "Trophy" if getattr(ing, 'tier_role', '') == 'trophy' else "Harvest"
                    mechanics.append((f"{label}: {ing.name}", FP.GOLD_PALE, self.font_sm))
                    # Butchered Before (butchered.py): H asks no question.
                    import butchered as _butchered
                    _free = _butchered.card_line(self.player, corpse)
                    if _free:
                        mechanics.append((_free, FP.SUCCESS_TEXT, self.font_sm))
                    recipes = get_recipes_for_ingredient(ingredient_id)
                    if recipes:
                        mechanics.append(("Known recipe uses", FP.GOLD_BRIGHT, self.font_sm))
                        for recipe in recipes[:5]:
                            mechanics.append((recipe.get('name', '?'), FP.BODY_TEXT, self.font_sm))
                else:
                    mechanics.append(("Ingredient: none (not harvestable)",
                                      FP.FADED_TEXT, self.font_sm))
            except Exception:
                pass

        lore = (getattr(corpse, 'lore', '') or kind_def.get('lore', '')) if id_level >= 4 else (
            "Its history is hidden until you identify the corpse."
        )
        return identity, mechanics, lore or "No lore recorded."

    _LORE_PLATE_PAD = 5          # dark well round a lore picture, UI px

    def _lore_plate_lines(self, ref, body_w, font, line_gap):
        """The picture for a lore pane and the blank lines that make room for
        it at the top of the pane's scrolled text: ``(plate, spacers)``, or
        ``(None, [])`` when the subject has no art (the pane then has no
        picture well at all). The plate leaves the scrollbar lane free."""
        if ref is None:
            return None, []
        pad = S(self._LORE_PLATE_PAD)
        surf = lore_art.plate(ref[0], ref[1], body_w - S(12) - 2 * pad)
        if surf is None:
            return None, []
        line_h = font.get_height() + S(line_gap)
        n = -(-(surf.get_height() + 2 * pad + S(12)) // line_h)
        return surf, [('', None, font)] * n

    def _draw_lore_plate(self, surf, body, scroll, n_spacers, line_h):
        """Draw a lore picture in its framed well at the top of ``body``,
        moved up with the pane's scroll (and clipped to the pane)."""
        if surf is None or scroll >= n_spacers:
            return
        pad = S(self._LORE_PLATE_PAD)
        off = scroll * line_h
        well = pygame.Rect(0, 0, surf.get_width() + 2 * pad, surf.get_height() + 2 * pad)
        well.midtop = (body.x + (body.w - S(12)) // 2, body.y - off)
        old_clip = self.screen.get_clip()
        self.screen.set_clip(body.clip(old_clip))
        self._draw_plate_well(surf, well, top_rule=(off == 0))
        self.screen.set_clip(old_clip)

    def _draw_plate_well(self, surf, well, top_rule=True, frame=None):
        """A lore picture in its framed well (the dossier, the Bestiary, the
        pet panel, the cook menu's dish): the dark well, the plate, a gold
        rule round the well and a dark one round the picture. ``top_rule``
        False: sliding under a pane's top edge as it scrolls, the well has no
        top rule. ``frame``: a bright 2 px frame in that colour instead of
        the dark gold rule (a legendary feast's gold frame)."""
        pad = S(self._LORE_PLATE_PAD)
        pygame.draw.rect(self.screen, KT.WELL, well)
        self.screen.blit(surf, (well.x + pad, well.y + pad))
        inner = pygame.Rect(well.x + pad - 1, well.y + pad - 1,
                            surf.get_width() + 2, surf.get_height() + 2)
        if top_rule:
            if frame is not None:
                pygame.draw.rect(self.screen, frame, well, 2)
            else:
                pygame.draw.rect(self.screen, KT.GOLD_DARK, well, 1)
            pygame.draw.rect(self.screen, KT.VOID, inner, 1)
        else:
            x0, x1, y0, y1 = well.left, well.right - 1, well.top, well.bottom - 1
            pygame.draw.lines(self.screen, KT.GOLD_DARK, False,
                              [(x0, y0), (x0, y1), (x1, y1), (x1, y0)])

    def _draw_lore_dossier_screen(self):
        """The item / bestiary dossier: Identity, Mechanics and Lore panes.

        VISUAL_REVIEW (2026-10-16): the focused pane (Tab) is plain to see --
        a 2 px bright-gold frame and a lit plaque, the others dimmed (only a
        1 px rule changed shade before); the dossier is sized to its content
        and at most px(1240) wide, so at 3440x1440 it is no longer three
        nearly empty panes across the window."""
        subject = getattr(self, '_lore_subject', None)
        if not subject:
            return

        is_corpse = isinstance(subject, Corpse)
        id_level = self._lore_direct_id_level(subject)
        border = FP.LORE_GOLD_BORDER if is_corpse else FP.LORE_BLUE_BORDER
        if is_corpse:
            identity_lines, mech_lines, lore_text = self._lore_corpse_lines(subject, id_level)
            lore_color = FP.LORE_GOLD_BODY
        else:
            # Knowing the KIND reveals everything on every copy (one
            # identification knows every copy). What the name shows is what
            # the player knows: a stored 1-4 (``identified = True`` from a
            # scripted grant) is not enough.
            visible = id_level
            if hasattr(subject, 'id_level'):
                visible = self._kit_visible_level(subject)
            identity_lines = self._lore_item_identity_lines(subject, id_level)
            mech_lines = self._lore_item_mechanic_lines(subject, visible)
            lore_text = (getattr(subject, 'lore', '') if visible >= 4 else
                         "The history of this item remains hidden. Identify it to read the full record.")
            lore_color = FP.LORE_BLUE_BODY
        lore_text = display_text(lore_text)

        max_w = 1240
        bw = min(S(max_w), _modal_budget_w() - S(48))
        probe = self._ui_modal_body(pygame.Rect(0, 0, bw, 1000))
        gutter = S(14)
        # The lore is the longest text: it gets the widest pane.
        left_w = max(S(240), min(S(320), int(probe.w * 0.27)))
        mid_w = max(S(250), min(S(360), int(probe.w * 0.29)))
        right_w = probe.w - left_w - mid_w - gutter * 2
        lore_font = get_font('body', 18)

        def wrap(lines, w):
            out = []
            for text, color, fnt in lines:
                for wrapped in self._ui_text_lines(text, fnt, w):
                    out.append((wrapped, color, fnt))
            return out

        # pane bodies are their rect minus the subpanel chrome (12 px each
        # side, 42 above, 12 below)
        id_render_lines = wrap(identity_lines, self._ui_scroll_text_w(left_w - 2 * S(12)))
        # The subject's picture heads the Identity pane: the item itself, or
        # the living creature a corpse was. It scrolls with the pane's text.
        plate, spacers = self._lore_plate_lines(
            lore_art.subject_ref(subject), left_w - 2 * S(12), self.font_sm, 4)
        id_render_lines = spacers + id_render_lines
        mech_render_lines = wrap(mech_lines, self._ui_scroll_text_w(mid_w - 2 * S(12)))
        lore_lines = [(line, lore_color, lore_font)
                      for line in self._ui_text_lines(lore_text, lore_font,
                                                      self._ui_scroll_text_w(right_w - 2 * S(12)))]

        def height(lines, gap):
            return sum(f.get_height() + S(gap) for _t, _c, f in lines)
        need = max(height(id_render_lines, 4), height(mech_render_lines, 4),
                   height(lore_lines, 5))
        fit_h = probe.y + (1000 - probe.bottom) + S(54) + need + S(10)
        panel = self._ui_modal_panel(
            "BESTIARY DOSSIER" if is_corpse else "ITEM DOSSIER",
            border_color=border,
            max_w=max_w,
            max_h=760,
            fit_h=max(fit_h, S(330)),
        )
        body = self._ui_modal_body(panel)
        identity_rect = pygame.Rect(body.x, body.y, left_w, body.h)
        mechanics_rect = pygame.Rect(identity_rect.right + gutter, body.y,
                                     mid_w, body.h)
        lore_rect = pygame.Rect(mechanics_rect.right + gutter, body.y,
                                right_w, body.h)

        focus = getattr(self, '_lore_focus', 'mechanics')
        panes = (('identity', identity_rect, "Identity"),
                 ('mechanics', mechanics_rect, "Mechanics"),
                 ('lore', lore_rect, "Lore Reader"))
        bodies = {}
        for key, rect, label in panes:
            on = focus == key
            bodies[key] = self._ui_subpanel(
                rect, label, border_color=FP.GOLD_BRIGHT if on else FP.GOLD_DARK)
            if on:
                # The pane Tab has moved to: a bright 2 px frame round it.
                pygame.draw.rect(self.screen, KT.GOLD_HI, rect.inflate(S(4), S(4)), 2)
        id_body, mech_body, lore_body = bodies['identity'], bodies['mechanics'], bodies['lore']

        self._lore_identity_scroll = self._ui_draw_scroll_lines(
            id_render_lines, self.font_sm, FP.BODY_TEXT, id_body,
            getattr(self, '_lore_identity_scroll', 0), line_gap=4)
        self._draw_lore_plate(plate, id_body, self._lore_identity_scroll,
                              len(spacers), self.font_sm.get_height() + S(4))
        self._lore_mech_scroll = self._ui_draw_scroll_lines(
            mech_render_lines, self.font_sm, FP.BODY_TEXT, mech_body,
            getattr(self, '_lore_mech_scroll', 0), line_gap=4)
        self._lore_text_scroll = self._ui_draw_scroll_lines(
            lore_lines, lore_font, lore_color, lore_body,
            getattr(self, '_lore_text_scroll', 0), line_gap=5)

        action_bits = ["Tab: pane", "Up/Down: scroll"]
        if not is_corpse:
            if isinstance(subject, (Weapon, Armor, Shield, Accessory)):
                action_bits.append("E: equip/unequip")
            if hasattr(subject, 'id_level') and id_level < 5:
                action_bits.append("I: identify")
        action_bits.append("ESC: close")
        self._ui_footer(panel, "   ".join(action_bits))

    def _draw_question_review_browser(self, *, death: bool):
        missed = self.missed_questions if death else getattr(self, '_study_filtered', [])
        if death and not missed:
            self.state = STATE_DEAD
            return

        if death:
            idx = max(0, min(getattr(self, '_review_idx', 0), len(missed) - 1))
            self._review_idx = idx
            title = f"MISSED-QUESTION REVIEW - {idx + 1}/{len(missed)}"
            scroll_attr = '_review_scroll'
        else:
            subj = self._STUDY_SUBJECTS[self._study_subject_idx]
            title = f"MISSED QUESTIONS - {subj.upper()} ({len(missed)}/{len(self.missed_questions)})"
            scroll_attr = '_study_scroll'
            if missed:
                idx = max(0, min(getattr(self, '_study_question_idx', 0), len(missed) - 1))
                self._study_question_idx = idx
            else:
                idx = 0

        panel = self._ui_modal_panel(title, border_color=FP.GOLD,
                                     max_w=1360, max_h=728,
                                     center_window=death)
        body = self._ui_modal_body(panel)
        gutter = S(14)

        rail_body = None
        if not death and body.w >= S(1000):
            rail_w = S(320)
            rail = pygame.Rect(body.x, body.y, rail_w, body.h)
            main = pygame.Rect(rail.right + gutter, body.y,
                               body.w - rail_w - gutter, body.h)
            rail_body = self._ui_subpanel(rail, "Missed Subjects")
        else:
            main = body
        main_body = self._ui_subpanel(main, "Review Card")

        if rail_body is not None:
            counts = []
            for subject in self._STUDY_SUBJECTS:
                if subject == 'all':
                    count = len(self.missed_questions)
                else:
                    count = sum(1 for q in self.missed_questions
                                if q.get('subject') == subject)
                if count or subject == 'all':
                    counts.append((subject, count))
            row_h = S(40)
            y = rail_body.y
            for subject, count in counts:
                if y + row_h > rail_body.bottom:
                    break
                active = subject == self._STUDY_SUBJECTS[self._study_subject_idx]
                rect = pygame.Rect(rail_body.x, y, rail_body.w - S(8), row_h - S(6))
                self._ui_row(rect, active,
                            fill=(35, 43, 82) if active else FP.MIDNIGHT,
                            border=FP.GOLD if active else FP.GOLD_DARK, radius=5)
                self._ui_blit_text('AI' if subject == 'ai' else subject.title(),
                                   get_font('body', 17, bold=True),
                                   FP.GOLD_BRIGHT if active else FP.BODY_TEXT,
                                   rect.x + S(10), rect.y + S(8),
                                   max_width=rect.w - S(60))
                self._ui_blit_text(str(count), self.font_sm, FP.FADED_TEXT,
                                   rect.right - S(10), rect.y + S(8), align='right')
                y += row_h

        if not missed:
            self._ui_blit_text("No missed questions in this subject.",
                               get_font('body', 20), FP.FADED_TEXT,
                               main_body.x, main_body.y + S(4),
                               max_width=main_body.w - S(12))
            self._ui_footer(panel, "Left/Right: subject   ESC: close")
            return

        q = missed[idx]
        raw_subject = str(q.get('subject', '?'))
        subject = 'AI' if raw_subject == 'ai' else proper_name(raw_subject.replace('_', ' '))
        counter = f"{idx + 1} of {len(missed)}"
        # One reading size for the question and its context (the context
        # was a size smaller; the subject tag was 12 px cyan capitals).
        read_f = get_font('body', 20)
        lines = [
            (f"{subject}  \u2022  {counter}", KT.TEXT_SUB, get_font('body', 18, bold=True)),
            ("Question", FP.GOLD_BRIGHT, self.font_sm),
            (display_text(q.get('question', '')), FP.PARCHMENT_LIGHT, read_f),
            ("Your answer", FP.DANGER_TEXT_LIGHT, self.font_sm),
            (q.get('chosen', ''), FP.BODY_TEXT, self.font_sm),
            ("Correct answer", FP.SUCCESS_TEXT, self.font_sm),
            (q.get('correct', ''), FP.BODY_TEXT, self.font_sm),
        ]
        # The teaching card's sentence for this fact (2026-10-18), when the
        # entry was recorded after teaching cards shipped and differs from
        # the context below.
        lesson = str(q.get('lesson', '') or '').strip()
        if not lesson:
            # Missed before the cards shipped: look the sentence up now.
            import topic_cards
            _subj, _topic = topic_cards.missed_topic(q)
            lesson = topic_cards.lesson(_subj, {'question': q.get('question', ''),
                                                'topic': _topic}) or ''
        context = q.get('context', '')
        if lesson and lesson not in context:
            lines += [
                ("Remember", FP.GOLD_BRIGHT, self.font_sm),
                (display_text(lesson), FP.PARCHMENT_LIGHT, read_f),
            ]
        if context:
            lines += [
                ("Context", FP.GOLD_BRIGHT, self.font_sm),
                (display_text(context, sources=True), FP.BODY_TEXT, read_f),
            ]

        render_lines = []
        for text, color, fnt in lines:
            if text == "":
                render_lines.append(("", color, fnt))
                continue
            # a section label ("Question", "Your answer"...) opens its block:
            # the gap goes ABOVE it, so the label sits on its own text
            if color in (FP.GOLD_BRIGHT, FP.DANGER_TEXT_LIGHT, FP.SUCCESS_TEXT) and render_lines:
                render_lines.append(("", color, fnt))
            for line in self._ui_text_lines(text, fnt, main_body.w - S(14)):
                render_lines.append((line, color, fnt))

        scroll = self._ui_draw_scroll_lines(
            render_lines, self.font_sm, FP.BODY_TEXT, main_body,
            getattr(self, scroll_attr, 0), line_gap=5)
        setattr(self, scroll_attr, scroll)

        import topic_cards
        subj, topic = topic_cards.missed_topic(q)
        card_key = "C: read the card   " if topic_cards.card(subj, topic) else ""
        if death:
            footer = f"Left/Right: previous/next   {card_key}PgUp/PgDn: scroll   ESC: back to score"
        else:
            footer = f"Left/Right: subject   Up/Down: question   {card_key}PgUp/PgDn: scroll   ESC: close"
        self._ui_footer(panel, footer)

    def _draw_study_journal(self):
        self._draw_question_review_browser(death=False)

    def _draw_review_missed(self):
        self._draw_question_review_browser(death=True)

    def _draw_lore_screen(self):
        self._draw_lore_dossier_screen()

    # ------------------------------------------------------------------
    # Examine menu  (x key)
    # ------------------------------------------------------------------
    # Drop-item menu  (D key)
    # ------------------------------------------------------------------

    def _draw_drop_gold_input(self):
        """Draw a numeric entry overlay to choose how much gold to drop."""
        have = getattr(self, 'player_gold', 0)
        from treasure import weight_text
        self._ui_input_card(
            "DROP GOLD",
            f"You have {have:,} gold, weighing {weight_text(have)}. "
            f"Enter the amount to drop on your current tile.",
            self.drop_gold_input or "0",
            "Digits: amount   |   Enter: confirm   |   Esc: cancel",
            border_color=FP.GOLD,
            max_w=600,
        )

    def _draw_drop_qty_input(self):
        """Numeric entry overlay: how many of a stacked item to drop."""
        item = getattr(self, '_drop_qty_item', None)
        have = getattr(item, 'count', 1) if item else 0
        import re as _re
        # The name without its " x3" (the prompt said "3 Bread Ration x3").
        name = _re.sub(r' x\d+$', '', self._display_name(item)) if item else 'items'
        self._ui_input_card(
            "DROP HOW MANY?",
            f"You carry {have} of {name}. A blank entry drops the whole stack.",
            self.drop_qty_input or str(have),
            "Digits: quantity   |   Enter: confirm   |   Esc: cancel",
            border_color=FP.GOLD,
            max_w=680,
        )

    def _weapon_mechanic_detail_lines(self, item) -> list:
        """Display lines describing a weapon's class-mechanic: a NAME line plus
        wrapped DESCRIPTION lines (e.g. 'Master Strike' + what it does).

        Returns an empty list for non-weapons, weapons with no mechanic, or a
        weapon whose class isn't known yet (idl < 3). Used by the Examine menu
        so players can read what their weapon does, not just its name.
        """
        from items import Weapon
        if not isinstance(item, Weapon):
            return []
        mech = getattr(item, 'class_mechanic', None)
        if not mech:
            return []
        if self._kit_visible_level(item) < 3:
            return []
        from combat import class_mechanic_info
        info = class_mechanic_info(mech)
        if not info:
            return []
        name, desc = info
        lines = [f"• {name}"]
        if desc:
            lines += (self._wrap_text(desc, self.font_sm, 660) or [desc])
        return lines

    def _draw_examine_menu(self):
        tab_items = self._get_examine_tab_items()
        entries = []
        for i, item in enumerate(tab_items):
            details = self._menu_item_detail_lines(
                item,
                "Open the lore/detail page for this item.")
            _mech_lines = self._weapon_mechanic_detail_lines(item)
            if _mech_lines:
                details += [("Weapon class mechanic", FP.GOLD_BRIGHT, self.font_sm)]
                details += [(line, FP.BODY_TEXT, self.font_sm) for line in _mech_lines]
            entries.append({
                'name': self._display_name(item),
                'detail': self._get_item_stats_brief(item),
                'key': self._menu_letter(i),
                'icon': item,
                'details': details,
            })

        _exam_counts = [sum(1 for it in self.examine_menu_items if filt(it))
                        for _, filt in self._EXAMINE_TABS]
        selected = self._menu_clamp_selection('_examine_sel', len(entries))
        context = self._menu_base_context([
            ("EXAMINE", FP.GOLD_BRIGHT, self.font_sm),
            ("This is the safe place to read item mechanics before using them in combat.",
             FP.BODY_TEXT, self.font_sm),
            (f"Known items in tab: {len(entries)}", FP.FADED_TEXT, self.font_sm),
        ])
        self._draw_decision_menu(
            title="EXAMINE ITEM",
            entries=entries,
            selected=selected,
            context_lines=context,
            tabs=self._EXAMINE_TABS,
            active_tab=self._examine_tab,
            tab_counts=_exam_counts,
            hint="Left/Right: tab   Up/Down: move   Enter or a-z: open lore   ESC: close",
            border_color=FP.ARCANE_BRIGHT,
            scroll_attr='_examine_scroll',
        )

    def _draw_shop(self):
        """Draw a trader's shop through the shared decision menu
        (_draw_decision_menu): the Buy / Sell / Services tab strip
        (tab_strip_window keeps the active tab in view), the wares, pack or
        services on the left, the detail pane on the right, the kit's key-hint
        footer. The model (rows, prices, offers) is game_traders._trader_menu.
        """
        if getattr(self, '_shop_merchant', None) is None:
            return
        self._draw_decision_menu(**self._trader_menu())

    def _charsheet_count_label(self, active_filter: str, shown: int, total: int) -> str:
        """The pack count line: how many things you carry, not a limit.

        It read "All: 26/26 shown", which looked like a 26-item cap; the only
        carry limit is weight ("Carrying 43 / 100", top right). "26 items in pack" with every
        filter, "Gear: 8 of 26 items" when a filter hides some."""
        noun = "item" if total == 1 else "items"
        if active_filter == 'all' or shown == total:
            return f"{total} {noun} in pack"
        return f"{active_filter.title()}: {shown} of {total} {noun}"

    @staticmethod
    def _encyclopedia_weapon_type(entry) -> str:
        """A weapon's kind for the encyclopedia ('Sword'); the data calls it
        'class' (it read 'weapon_class', which no weapon has: every entry said '?')."""
        kind = entry.get('weapon_class') or entry.get('class') or ''
        return proper_name(str(kind).replace('_', ' ')) if kind else 'Weapon'

    def _encyclopedia_entry_brief(self, category, entry):
        if not entry:
            return ''
        if category == 'bestiary':
            import family_lore
            if entry.get('_family'):
                fid = entry['_family']
                t = family_lore.tier(self.player, fid)
                return (f"Tier {t}: {family_lore.tier_name(fid, t)}" if t
                        else f"Not yet known ({family_lore.progress(self.player, fid)['line']})")
            if not entry.get('_known', True):
                fid = family_lore.family_of(entry)
                return (f"Unstudied: {family_lore.short_name(fid)}" if fid
                        else "Unstudied")
            hp = entry.get('hp', entry.get('max_hp', '?'))
            min_lvl = entry.get('min_level', '?')
            return f"HP {hp} / min level {min_lvl}"
        if category == 'weapon':
            return f"{self._encyclopedia_weapon_type(entry)} / {entry.get('base_damage', '?')} damage"
        if category == 'armor':
            if entry.get('ench_id'):
                import enchantments as _ench
                _e = _ench.get(entry['ench_id']) or {}
                return f"{entry.get('slot', 'armor')} / {_e.get('name', entry['ench_id'])}"
            return (f"{entry.get('slot', 'armor')} / AC "
                    f"{int(entry.get('ac_bonus', 0) or 0) + int(entry.get('enchant_bonus', 0) or 0)}")
        if category == 'accessory':
            effects = entry.get('effects', {}) or {}
            if 'stat' in effects:
                return f"{effects.get('stat')} {int(effects.get('amount', 0)):+d}"
            if worn_statuses(effects):
                return f"Grants {' and '.join(_cap(s) for s in worn_statuses(effects))}"
            return 'accessory'
        if category in ('wand', 'scroll', 'spellbook'):
            # What it does, in a phrase (item_words.py): it showed the code
            # name ("Effect: heal").
            import item_words
            return item_words.short_line(entry, self.player, buc_known=False,
                                         item_class=category)
        if category == 'recipes':
            return entry.get('lore', '')
        if category == 'treasure':
            return self._encyclopedia_treasure_value(entry)
        if category == 'lore_codex':
            import topic_cards
            return (f"{topic_cards.subject_label(entry.get('_subject', ''))}  •  "
                    + ("Read" if entry.get('_read') else "Not read yet"))
        if category == 'achievements':
            return "Won" if entry.get('_won') else "Locked"
        if category == 'wonders':
            if entry.get('_kind') == 'sphere':
                lvl = int((entry.get('sphere') or {}).get('hatch_level', 1) or 1)
                return f"Wakes at level {lvl}"
            q = entry.get('quiz') or {}
            return f"+{int(q.get('amount', 1) or 1)} {q.get('stat', 'WIS')} for good"
        return ''

    def _encyclopedia_treasure_value(self, entry) -> str:
        """'Valued at 2,500 gold' once a trader has valued the kind, else its
        order of magnitude (treasure.py: nothing finer leaks)."""
        import treasure
        v = int(entry.get('value', 0) or 0)
        if entry.get('_id') in treasure.appraised(self.player):
            return f"Valued at {v:,} gold"
        return f"Worth {treasure.band(v)[1]}"

    def _encyclopedia_wonder_lines(self, entry) -> list:
        """A Wonders page: what a Soul Sphere wakes, or what the Draught of
        Mimir's Well asks and gives. No secret of who hatches is told."""
        if entry.get('_kind') == 'sphere':
            sp = entry.get('sphere') or {}
            lvl = int(sp.get('hatch_level', 1) or 1)
            tier = {1: 'a young companion', 2: 'a grown companion',
                    3: 'a companion at the height of its strength'}.get(int(sp.get('tier', 1) or 1),
                                                                       'a companion')
            return [
                ("Kind: Soul Sphere", FP.BODY_TEXT, self.font_sm),
                (f"Throw it to wake {tier}. It wakes at level {lvl}.",
                 FP.BODY_TEXT, self.font_sm),
                (f"Weight: {float(entry.get('weight', 0) or 0):g}", FP.BODY_TEXT, self.font_sm),
            ]
        q = entry.get('quiz') or {}
        subjects = ' or '.join(str(s).title() for s in (q.get('subjects') or ['philosophy']))
        amount = int(q.get('amount', 1) or 1)
        stat = str(q.get('stat', 'WIS'))
        lines = [
            ("Kind: Draught", FP.BODY_TEXT, self.font_sm),
            (f"Drink it and answer one {subjects} question (tier {int(q.get('tier', 4) or 4)}). "
             f"Right: +{amount} {stat} for good. Wrong: it runs straight through you, wasted.",
             FP.BODY_TEXT, self.font_sm),
            (f"Weight: {float(entry.get('weight', 0) or 0):g}", FP.BODY_TEXT, self.font_sm),
        ]
        if entry.get('throwable') is False:
            lines.append(("It is not for throwing.", FP.FADED_TEXT, self.font_sm))
        return lines

    def _encyclopedia_article_lines(self, category, entry):
        if category == 'achievements':
            return self._achievement_article_lines(entry)
        if not entry:
            return [("No entry selected.", FP.FADED_TEXT, self.font_sm)]
        name = entry.get('name', entry.get('_id', entry.get('id', '?')))
        if category == 'lore_hints':
            # A hint is a sentence, not a name: it was title-cased into the
            # heading ("Wisdom Is Time. Every Point of It Is..."). The page
            # heads it plainly and gives the hint whole, as the Recall Lore
            # card does (the article scrolls, so nothing is cut).
            return [("Lore Hint", FP.GOLD_PALE, get_font('heading', 24)),
                    ("", FP.BODY_TEXT, self.font_sm),
                    (display_text(str(name)), FP.BODY_TEXT, self.font_sm)]
        lines = [(self._fix_name_case(name), FP.GOLD_PALE, get_font('heading', 24))]
        if category == 'lore_codex':
            import topic_cards
            subject = entry.get('_subject', '')
            lines.append((topic_cards.subject_label(subject), FP.FADED_TEXT, self.font_sm))
            for para in (topic_cards.card(subject, entry.get('_topic')) or '').split(chr(10) * 2):
                if para.strip():
                    lines += [("", FP.BODY_TEXT, self.font_sm),
                              (display_text(para.strip()), FP.BODY_TEXT, self.font_sm)]
            return lines
        if category == 'bestiary' and entry.get('_family'):
            return lines + self._family_page_lines(entry['_family'])
        if category == 'bestiary' and not entry.get('_known', True):
            # A kind only seen (ruling 1): name, picture, family, and how far
            # the hero is from knowing it. No stats, attacks or lore.
            return lines + self._bestiary_short_lines(entry)
        if category == 'bestiary':
            lines += self._bestiary_family_line(entry)
            # Butchered Before (butchered.py): its corpses ask no question.
            import butchered as _butchered
            _free = _butchered.card_line(self.player, entry.get('_id', ''))
            if _free:
                lines.append((_free, FP.SUCCESS_TEXT, self.font_sm))
            lines += [
                (f"HP: {entry.get('hp', entry.get('max_hp', '?'))}   THAC0: {entry.get('thac0', '?')}   Speed: {entry.get('speed', 1)}",
                 FP.BODY_TEXT, self.font_sm),
            ]
            # Its family tells him what it can do; what it is made of (what
            # it is weak to, resists and shrugs off, by how much; the metals
            # it cannot bear; its scales, ward or healing; its nature) waits
            # for its own study, or the family's Lore (family_lore.knowledge).
            # The rows are the ONE reading the blow follows
            # (affinity.bestiary_rows).
            import family_lore as _fl
            import affinity as _aff_pl
            rows = _aff_pl.bestiary_rows(entry)
            _kind_known = _fl.knowledge(self.player, entry.get('_id', '')) >= _fl.KNOWN
            if not _kind_known:
                if rows:
                    lines.append(("Weaknesses: not yet studied. Study its corpse to learn what it fears.",
                                  FP.FADED_TEXT, self.font_sm))
                rows = []
            for _k, _t in rows:
                lines.append((_t, FP.WARNING_TEXT if _k in _BESTIARY_WARM else FP.CYAN_ACCENT,
                              self.font_sm))
            for atk in entry.get('attacks', []) or []:
                line = f"{atk.get('name', '?').replace('_', ' ').title()}: {atk.get('damage', '?')} ({_cap(atk.get('type', 'physical'))})"
                if atk.get('effect'):
                    line += f" -> {self._rider_label(atk)} {int(atk.get('effect_chance', 0) * 100)}%"
                if atk.get('steal'):
                    line += " -> Steals"
                lines.append((line, FP.BODY_TEXT, self.font_sm))
            for trait in monster_trait_lines(entry, known=_kind_known):
                lines.append((trait, FP.GOLD_PALE, self.font_sm))
        elif category == 'weapon':
            damage_types = ', '.join(_cap(t) for t in entry.get('damage_types', ['physical']))
            lines += [
                # one fact a line: the article pane is narrow at 1280x720 and a
                # pair per line wrapped mid-pair ("Tier:" / "5")
                (f"Type: {self._encyclopedia_weapon_type(entry)}", FP.BODY_TEXT, self.font_sm),
                (f"Tier: {entry.get('tier', '?')}", FP.BODY_TEXT, self.font_sm),
                (f"Damage: {entry.get('base_damage', '?')}", FP.BODY_TEXT, self.font_sm),
                (f"Damage types: {damage_types}", FP.BODY_TEXT, self.font_sm),
            ]
            if entry.get('two_handed') or entry.get('twoHanded'):
                lines.append(("Two-handed", FP.BODY_TEXT, self.font_sm))
        elif category == 'armor':
            if entry.get('ench_id'):
                import enchantments as _ench
                _e = _ench.get(entry['ench_id']) or {}
                _lv = int(entry.get('ench_level', 0) or 0)
                lines.append((f"No AC   Enchantment: {_ench.display_name(_e, _lv)[3:] if _e and _lv else '?'}"
                              f"   Tier: {entry.get('tier', '?')}", FP.BODY_TEXT, self.font_sm))
            else:
                _ac = int(entry.get('ac_bonus', 0) or 0) + int(entry.get('enchant_bonus', 0) or 0)
                lines.append((f"AC: +{_ac}   Tier: {entry.get('tier', '?')}",
                              FP.BODY_TEXT, self.font_sm))
            if entry.get('slot'):
                lines.append((f"Slot: {entry.get('slot')}", FP.BODY_TEXT, self.font_sm))
        elif category == 'accessory':
            effects = entry.get('effects', {}) or {}
            if effects:
                bits = []
                if 'stat' in effects:
                    bits.append(f"{effects.get('stat')} {int(effects.get('amount', 0)):+d}")
                if 'stat2' in effects:
                    bits.append(f"{effects.get('stat2')} {int(effects.get('amount2', 0)):+d}")
                if worn_statuses(effects):
                    bits.append(f"Grants {' and '.join(_cap(s) for s in worn_statuses(effects))}")
                lines.append(("Effect: " + ', '.join(bits), FP.BODY_TEXT, self.font_sm))
        elif category in ('wand', 'scroll', 'spellbook'):
            # What the kind does, in plain words: a wand's charges as it is
            # found, a book's spell, cost and reach (item_words.py). The page
            # showed the code name ("Effect: heal") and "Charges: ?/6".
            import item_words
            lines.append(("What It Does", FP.GOLD_BRIGHT, self.font_sm))
            for _t in item_words.what_it_does(entry, self.player, buc_known=False,
                                              item_class=category):
                lines.append((_t, FP.BODY_TEXT, self.font_sm))
        elif category == 'wonders':
            lines += self._encyclopedia_wonder_lines(entry)
        elif category == 'treasure':
            kind = {'gem': 'Gem', 'jewellery': 'Jewellery', 'coins': 'Old Coins',
                    'art': 'Art Object'}.get(entry.get('kind', ''), 'Treasure')
            lines += [
                (f"Kind: {kind}", FP.BODY_TEXT, self.font_sm),
                (f"Weight: {float(entry.get('weight', 0) or 0):g}", FP.BODY_TEXT, self.font_sm),
                (self._encyclopedia_treasure_value(entry), FP.GOLD_PALE, self.font_sm),
            ]

        lore = entry.get('lore', '')
        if lore:
            lines += [
                ("", FP.BODY_TEXT, get_font('body', 10)),   # space above the heading, not only below
                ("Lore", FP.GOLD_BRIGHT, self.font_sm),
                (lore, FP.LORE_BLUE_BODY, get_font('body', 17)),
            ]
        return lines

    # -- Monster family knowledge on the Bestiary pages (src/family_lore.py) --

    def _bestiary_family_line(self, entry) -> list:
        """The line under a full Bestiary page's title: its family, and
        whether the hero studied it himself or knows it by its family."""
        import family_lore
        kind = entry.get('_id', '')
        fid = family_lore.family_of(entry)
        if not fid:
            return []
        if kind in (getattr(self.player, 'studied_monster_ids', None) or ()):
            how = 'studied'
        elif kind in (getattr(self.player, 'lore_known_monster_ids', None) or ()):
            how = 'its page opened, not yet studied'
        else:
            how = 'known by its family, not yet studied'
        return [(f"Family: {family_lore.family_name(fid)} ({how})", FP.CYAN_ACCENT, self.font_sm)]

    def _bestiary_short_lines(self, entry) -> list:
        """The short page of a kind only seen: its family, "Not yet
        studied", and the family's progress line."""
        import family_lore
        fid = family_lore.family_of(entry)
        out = []
        if fid:
            out.append((f"Family: {family_lore.family_name(fid)}", FP.CYAN_ACCENT, self.font_sm))
        out.append(("Not yet studied. Study its corpse to learn its strengths, its "
                    "weaknesses and its story.", FP.FADED_TEXT, self.font_sm))
        if fid:
            prog = family_lore.progress(self.player, fid)
            out.append((f"{family_lore.short_name(fid)}: {prog['line']}", FP.GOLD_PALE, self.font_sm))
        return out

    def _family_page_lines(self, fid) -> list:
        """A family's page (B, Tab to Families): its tier, its blurb, kinds
        studied and seen, the progress line, every tier (learned or still to
        learn, as a goal), the field notes of the tiers learned, and the
        members the hero has seen. Never an unseen member or the family's
        size."""
        import family_lore
        p = self.player
        t = family_lore.tier(p, fid)
        sm = self.font_sm
        lines = [(f"Tier {t}: {family_lore.tier_name(fid, t)}" if t else "Not yet known",
                  FP.CYAN_ACCENT, sm),
                 (family_lore.family(fid).get('blurb', ''), FP.BODY_TEXT, sm)]
        seen = family_lore.members_seen(p, fid)
        studied = family_lore.studied_count(p, fid)
        lines.append((f"Kinds studied: {studied}   Kinds seen: {len(seen)}", FP.BODY_TEXT, sm))
        prog = family_lore.progress(p, fid)
        lines.append((f"Progress: {prog['line']}" + (" (a legend counts as two kinds)"
                                                     if prog['next'] else ''),
                      FP.GOLD_PALE, sm))
        lines.append(("", FP.BODY_TEXT, get_font('body', 10)))
        lines.append(("What You Learn", FP.GOLD_BRIGHT, sm))
        th = family_lore.thresholds(fid)
        for i, entry in enumerate(family_lore.family(fid).get('tiers', ()), start=1):
            done = i <= t
            need = th[i - 1] if i - 1 < len(th) else '?'
            head = f"Tier {i}, {entry.get('name', '')}: " + ("learned" if done else f"{need} kinds")
            lines.append((head, KT.OK_TEXT if done else FP.FADED_TEXT, sm))
            for a in entry.get('abilities', ()) or ():
                lines.append((f"{a.get('name', '')}: {a.get('text', '')}",
                              FP.BODY_TEXT if done else FP.FADED_TEXT, sm))
        notes = family_lore.field_notes(fid, t)
        if notes:
            lines.append(("", FP.BODY_TEXT, get_font('body', 10)))
            lines.append(("Field Notes", FP.GOLD_BRIGHT, sm))
            for _i, note in notes:
                lines.append((note, FP.LORE_BLUE_BODY, get_font('body', 17)))
        if seen:
            lines.append(("", FP.BODY_TEXT, get_font('body', 10)))
            lines.append(("Seen", FP.GOLD_BRIGHT, sm))
            studied_set = family_lore.studied(p)
            names = []
            for k in seen:
                nm = self._fix_name_case(self._monster_display_name(k))
                names.append(nm + (" (studied)" if k in studied_set else ''))
            lines.append((', '.join(names), FP.BODY_TEXT, sm))
        return lines

    def _monster_display_name(self, kind) -> str:
        cache = self.__dict__.get('_monster_name_cache')
        if cache is None:
            import json
            from paths import data_path
            try:
                with open(data_path('data', 'monsters.json'), encoding='utf-8') as f:
                    cache = {k: v.get('name', k) for k, v in json.load(f).items()}
            except (OSError, ValueError):
                cache = {}
            self.__dict__['_monster_name_cache'] = cache
        if kind not in cache and kind == 'player_ghost':
            # The Bones ghost is a Ghost (family_lore.SPECIAL_KINDS) but is not
            # in monsters.json: the Families page listed it as "Player Ghost".
            return "Ghost of a Fallen Hero"
        return cache.get(kind, str(kind).replace('_', ' '))

    def _draw_encyclopedia_browser(self):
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
        ])
        category = getattr(self, 'encyclopedia_category', '')
        active_idx = getattr(self, '_encyclopedia_cat_idx', 0)
        for idx, (_key, slug, _label) in enumerate(cats):
            if slug == category:
                active_idx = idx
                self._encyclopedia_cat_idx = idx
                break

        title = "ENCYCLOPEDIA"
        _families_view = (category == 'bestiary'
                          and getattr(self, '_bestiary_view', 'kinds') == 'families')
        # Tab n: the Seeker's achievements (seeker_screen.py), one category
        # of them at a time (Tab cycles them, as the Bestiary's Tab does).
        _ach_cats, _ach_cat = self._achievement_categories() if category == 'achievements' else ([], None)
        if category:
            label = next((label for _k, slug, label in cats if slug == category),
                         category.title())
            title = f"ENCYCLOPEDIA - {label.upper()}"
            if category == 'bestiary':
                title += " - FAMILIES" if _families_view else " - KINDS"
            if _ach_cat:
                title += f" - {_ach_cat['name'].upper()}"
        panel = self._ui_modal_panel(title, border_color=FP.GOLD,
                                     max_w=1428, max_h=766)
        body = self._ui_modal_body(panel)
        gutter = S(14)
        cat_w = min(S(260), max(S(220), int(body.w * 0.20)))
        list_w = min(S(420), max(S(330), int(body.w * 0.32)))
        cat_rect = pygame.Rect(body.x, body.y, cat_w, body.h)
        list_rect = pygame.Rect(cat_rect.right + gutter, body.y,
                                list_w, body.h)
        article_rect = pygame.Rect(list_rect.right + gutter, body.y,
                                   body.right - (list_rect.right + gutter),
                                   body.h)
        cat_body = self._ui_subpanel(cat_rect, "Categories")
        journal = category == 'journal'
        if not journal:
            list_label = "Families" if _families_view else "Known Entries"
            if _ach_cat:
                import seeker_screen
                _w, _t = seeker_screen.won_count(self._seeker, _ach_cat['id'])
                list_label = f"{_ach_cat['name']} {_w}/{_t}"
            list_body = self._ui_subpanel(list_rect, list_label)
            article_body = self._ui_subpanel(article_rect, "Article")

        # Every category in view (twelve since the Wonders pages): the rows
        # close up a little rather than drop the last one off the panel.
        row_h = min(S(45), max(S(32), cat_body.h // max(1, len(cats))))
        y = cat_body.y
        for idx, (key_label, slug, label) in enumerate(cats):
            if y + row_h > cat_body.bottom:
                break
            active = (category and slug == category) or (not category and idx == active_idx)
            rect = pygame.Rect(cat_body.x, y, cat_body.w - S(8), row_h - S(6))
            if self._ui_row(rect, active,
                            fill=(35, 43, 82) if active else FP.MIDNIGHT,
                            border=FP.GOLD if active else FP.GOLD_DARK, radius=5):
                kr = pygame.Rect(rect.x + S(7), rect.centery - S(12), S(24), S(24))
                draw_key_badge(self.screen, kr, key_label, get_font('body', 16, bold=True))
                lf = get_font('body', 17, bold=True)
                self._ui_blit_text(label, lf, FP.GOLD_BRIGHT if active else FP.BODY_TEXT,
                                   kr.right + S(10), rect.centery - lf.get_height() // 2,
                                   max_width=rect.right - kr.right - S(16))
            else:
                self._ui_blit_text(key_label, get_font('small', 13, bold=True),
                                   FP.GOLD_BRIGHT, rect.x + S(10), rect.y + S(10))
                self._ui_blit_text(label, get_font('small', 14, bold=True),
                                   FP.GOLD_BRIGHT if active else FP.BODY_TEXT,
                                   rect.x + S(36), rect.y + S(8),
                                   max_width=rect.w - S(44))
            y += row_h

        if journal:
            # The Journal is one wide page with its own tabs, not a list
            # and an article.
            self._draw_journal(pygame.Rect(list_rect.x, body.y,
                                           body.right - list_rect.x, body.h))
            self._ui_footer(panel, "Tab or 1-4: page   Up/Down/PgUp/PgDn: scroll   "
                                   "Left/Right or a-n: category   ESC: categories")
            return

        entries = getattr(self, 'encyclopedia_entries', []) or []
        if not category:
            # The same size and tone as every other empty-pane note; it
            # said "No category selected." in 24 px while a category was
            # visibly highlighted.
            self._ui_wrap_text("Press Enter to open the highlighted category.",
                               self.font_sm, FP.FADED_TEXT, article_body)
            self._ui_footer(panel, "Up/Down: category   Enter or a-n: open   "
                                   "Tab: families   ESC: close")
            return

        sel = max(0, min(getattr(self, 'encyclopedia_selection', 0),
                         max(0, len(entries) - 1)))
        self.encyclopedia_selection = sel
        _ach = category == 'achievements'
        # An achievement row holds its badge and, for a long name, two lines.
        entry_row_h = S(68) if _ach else S(60)
        kit = kit_on()
        nf = get_font('body', 18, bold=True) if kit else get_font('small', 15, bold=True)
        bf = get_font('body', 16) if kit else get_font('small', 12)
        row_w = list_body.w - S(10)
        rows = {}

        def entry_row(i):
            """(name, its lines, brief lines, height) of row ``i``: a name or
            a brief that wraps makes its row taller (bug bash 3.6.0 h3-17:
            "min level" lost its number)."""
            if i not in rows:
                name, names, briefs = '', (), ()
                h = entry_row_h
                if not _ach:
                    e = entries[i]
                    name = e.get('name', e.get('_id', '?'))
                    # A recalled hint is a sentence: it keeps its own case
                    # (its first line here, the whole of it in the article).
                    if category != 'lore_hints':
                        name = self._fix_name_case(name)
                    names = self._ui_cached_lines(name, nf, row_w - S(20))
                    if category == 'lore_hints':
                        names = names[:1]
                    brief = self._encyclopedia_entry_brief(category, e)
                    if brief:
                        briefs = self._ui_cached_lines(brief, bf, row_w - S(20))
                        if len(briefs) > 2:     # a recipe's sentence: the article has it all
                            briefs = (briefs[0],
                                      fit_text(briefs[1] + ' …', bf, row_w - S(20)))
                    h += (max(0, len(names) - 1) * nf.get_height()
                          + max(0, len(briefs) - 1) * bf.get_height())
                rows[i] = (name, names, briefs, h)
            return rows[i]

        def first_shown(last):
            """The highest row that still leaves ``last`` in view."""
            first, used = last, entry_row(last)[-1]
            while first > 0 and used + entry_row(first - 1)[-1] <= list_body.h:
                first -= 1
                used += entry_row(first)[-1]
            return first

        scroll = max(0, int(getattr(self, '_encyclopedia_scroll', 0) or 0))
        if entries:
            scroll = max(first_shown(sel),
                         min(scroll, sel, first_shown(len(entries) - 1)))
        else:
            scroll = 0
        self._encyclopedia_scroll = scroll

        if not entries:
            self._ui_wrap_text("No monster family met yet. Every creature you see joins one."
                               if _families_view else
                               "Every quiz you meet adds its topic's card here."
                               if category == 'lore_codex' else
                               self._achievement_none_line() if _ach else
                               "No entries discovered in this category yet.",
                               self.font_sm, FP.FADED_TEXT, list_body)
        else:
            y = list_body.y
            shown = 0
            for idx in range(scroll, len(entries)):
                entry = entries[idx]
                name, names, briefs, h = entry_row(idx)
                if shown and y + h > list_body.bottom:
                    break
                shown += 1
                rect = pygame.Rect(list_body.x, y, row_w, h - S(7))
                selected = idx == sel
                self._ui_row(rect, selected,
                            fill=(35, 43, 82) if selected else FP.MIDNIGHT,
                            border=FP.GOLD if selected else FP.ARCANE_DIM, radius=6)
                if _ach:
                    self._draw_achievement_row(rect, entry, selected)
                    y += h
                    continue
                self._ui_wrap_text(name, nf,
                                   FP.GOLD_BRIGHT if selected else FP.BODY_TEXT,
                                   pygame.Rect(rect.x + S(10), rect.y + S(5), rect.w - S(20),
                                               len(names) * nf.get_height() + S(2)),
                                   line_gap=0, max_lines=len(names))
                top = rect.bottom - S(4) - len(briefs) * bf.get_height()
                for i, line in enumerate(briefs):
                    self._ui_blit_text(line, bf, FP.FADED_TEXT, rect.x + S(10),
                                       top + i * bf.get_height())
                y += h
            if len(entries) > shown:
                self._ui_scrollbar(list_body, scroll, len(entries), shown)

        entry = getattr(self, '_encyclopedia_entry', None)
        if entry is None and entries:
            entry = entries[sel]
        self._encyclopedia_article_w = article_body.w - S(14)
        lines = self._encyclopedia_article_lines(category, entry)
        render_lines = []
        for text, color, fnt in lines:
            if text == "":
                render_lines.append(("", color, fnt))
                continue
            for line in self._ui_text_lines(text, fnt, article_body.w - S(14)):
                render_lines.append((line, color, fnt))
            if color in (FP.GOLD_PALE, FP.GOLD_BRIGHT):
                # a small spacer under a heading (it was a blank line in the
                # heading's own 24 px font: a two-line gap under the title)
                render_lines.append(("", color, get_font('body', 10)))
        # The creature's or item's picture heads the article; the text flows
        # below it and the picture scrolls away with it. An achievement's
        # badge heads its page the same way.
        if _ach:
            plate, spacers = self._achievement_plate_lines(entry, article_body.w, self.font_sm, 5)
        else:
            plate, spacers = self._lore_plate_lines(
                lore_art.encyclopedia_ref(category, entry), article_body.w, self.font_sm, 5)
        render_lines = spacers + render_lines
        self._encyclopedia_article_scroll = self._ui_draw_scroll_lines(
            render_lines, self.font_sm, FP.BODY_TEXT, article_body,
            getattr(self, '_encyclopedia_article_scroll', 0),
            line_gap=5)
        self._draw_lore_plate(plate, article_body, self._encyclopedia_article_scroll,
                              len(spacers), self.font_sm.get_height() + S(5))

        if getattr(self, '_encyclopedia_entry', None) is not None:
            back = ("back to play" if getattr(self, '_encyclopedia_from_observe', False)
                    else "list")
            footer = f"Up/Down/PgUp/PgDn: scroll article   ESC: {back}"
        else:
            footer = "Left/Right or a-n: category   Up/Down: entry   Enter: detail   PgUp/PgDn: article   ESC: categories"
            if category == 'bestiary':
                footer = ("Tab: " + ("kinds" if _families_view else "families") + "   Up/Down: entry   "
                          "Enter: detail   PgUp/PgDn: article   Left/Right: category   ESC: categories")
            elif _ach_cat:
                nxt = _ach_cats[(_ach_cats.index(_ach_cat) + 1) % len(_ach_cats)]['name']
                footer = (f"Tab: {nxt}   Up/Down: entry   Enter: detail   PgUp/PgDn: article   "
                          "Left/Right: category   ESC: categories")
        self._ui_footer(panel, footer)

    # -- Achievements (Encyclopedia tab n; seeker_screen.py) ----------------

    def _achievement_categories(self):
        """(every achievement category, the one shown) for tab n, or
        ([], None) without a Seeker."""
        s = getattr(self, '_seeker', None)
        if s is None:
            return [], None
        import seeker_screen
        cats = seeker_screen.categories(s.book)
        if not cats:
            return [], None
        return cats, cats[int(getattr(self, '_achievement_cat', 0) or 0) % len(cats)]

    def _achievement_none_line(self) -> str:
        """Tab n with nobody recording: say why, in one line."""
        if getattr(self, '_seeker_off', False):
            return "Achievements are not recorded on this journey."
        return "Choose a Seeker on the title screen (F4) and your achievements are kept here."

    def _draw_achievement_row(self, rect, entry, selected):
        """One achievement in the list: its badge (grey and padlocked until
        won), its name, and Won or Locked (with how far along a ladder is)."""
        import seeker_screen
        kit = kit_on()
        bp = min(S(48), rect.h - S(8))
        img = seeker_screen.badge_surface(entry['_art'], bp, entry['_won'],
                                          rarity=entry.get('_rarity'), category=entry.get('_category'))
        self.screen.blit(img, (rect.x + S(8), rect.centery - bp // 2))
        tx = rect.x + S(8) + bp + S(12)
        tw = rect.right - tx - S(10)
        bf = get_font('body', 16) if kit else get_font('small', 12)
        # What each row says is worked out once per list (and window size),
        # not on every frame.
        import ui_scale
        entries = getattr(self, 'encyclopedia_entries', None) or []
        key = (id(entries), len(entries), tw, kit, ui_scale.get())
        got = getattr(self, '_achievement_rows', None)
        if got is None or got[0] != key:
            got = self._achievement_rows = (key, self._achievement_row_texts(entries, tw, kit, bf))
        nf, texts = got[1]
        lines, brief, won = texts.get(entry['_id'], ([entry.get('name', '')], '', False))
        bg = KT.SELECTED if selected else KT.RAISED
        col = self._ui_row_text(FP.GOLD_BRIGHT if selected else FP.BODY_TEXT, selected)
        block = len(lines) * nf.get_height() + S(3) + bf.get_height()
        ty = rect.y + max(S(4), (rect.h - block) // 2)
        for line in lines:
            self._ui_blit_text(line, nf, col, tx, ty)
            ty += nf.get_height()
        ty += S(3)
        bcol = FP.SUCCESS_TEXT if won else FP.FADED_TEXT
        self._ui_blit_text(brief, bf, readable(bcol, bg) if kit else bcol, tx, ty, max_width=tw)

    def _achievement_row_texts(self, entries, tw, kit, bf):
        """(name font, {id: (name lines, brief, won)}) for the list. ONE name
        size for every row (the largest at which every name fits on a line);
        a name that fits no size wraps to two lines."""
        names = [self._fix_name_case(e.get('name', '')) for e in entries]
        sizes = (18, 17, 16) if kit else (15, 14, 13)
        role = 'body' if kit else 'small'
        size = next((z for z in sizes
                     if all(get_font(role, z, bold=True).size(n)[0] <= tw for n in names)),
                    sizes[-1])
        nf = get_font(role, size, bold=True)
        s = getattr(self, '_seeker', None)
        out = {}
        for e, name in zip(entries, names):
            brief = "Won" if e['_won'] else "Locked"
            if not e['_won'] and s is not None:
                prog = s.book.progress(e['_id'], s.profile, s.run)
                more = f"  •  {prog[0]:,} of {prog[1]:,}" if prog else ''
                if more and bf.size(brief + more)[0] <= tw:
                    brief += more
            out[e['_id']] = (self._wrap_text(name, nf, tw)[:2] or [''], brief, e['_won'])
        return nf, out

    def _achievement_plate_lines(self, entry, body_w, font, line_gap):
        """The badge at the top of an achievement's article and the blank
        lines that make room for it (as ``_lore_plate_lines``)."""
        if not entry:
            return None, []
        import seeker_screen
        pad = S(self._LORE_PLATE_PAD)
        bp = min(S(seeker_screen.DETAIL_BADGE), body_w - S(12) - 2 * pad)
        if bp < S(32):
            return None, []
        surf = seeker_screen.badge_surface(entry['_art'], bp, entry['_won'],
                                           rarity=entry.get('_rarity'), category=entry.get('_category'))
        line_h = font.get_height() + S(line_gap)
        n = -(-(surf.get_height() + 2 * pad + S(12)) // line_h)
        return surf, [('', None, font)] * n

    def _achievement_article_lines(self, entry) -> list:
        """An achievement's page: name, rarity and category, when and by
        which hero it was won, the hint (until won) or what it says once
        won, a ladder's progress, and the Reward Code for Dad."""
        import seeker_screen
        s = getattr(self, '_seeker', None)
        a = s.entry(entry['_id']) if (s is not None and entry) else None
        if a is None:
            if s is None and not getattr(self, '_seeker_off', False):
                return [("A Seeker is you, the one playing. Every hero you play adds to the "
                         "same achievements, and each one won has a Reward Code to show Dad.",
                         FP.FADED_TEXT, self.font_sm)]
            return [(self._achievement_none_line(), FP.FADED_TEXT, self.font_sm)]
        won = s.profile.is_unlocked(a['id'])
        bg = KT.RAISED if kit_on() else FP.MIDNIGHT
        cat = next((c['name'] for c in seeker_screen.categories(s.book) if c['id'] == a['category']), '')
        lines = [(a['name'], FP.GOLD_PALE, get_font('heading', 24)),
                 (f"{seeker_screen.RARITY_NAMES.get(a['rarity'], '')}  •  {cat}",
                  readable(seeker_screen.rarity_color(a['rarity']), bg), self.font_sm),
                 (seeker_screen.status_line(s, a['id']),
                  FP.SUCCESS_TEXT if won else FP.FADED_TEXT, self.font_sm)]
        lad = seeker_screen.ladder_info(s.book, a)
        if lad:
            lines.append((f"Tier {lad[0]} of {lad[1]}", FP.FADED_TEXT, self.font_sm))
        lines.append(("", FP.BODY_TEXT, get_font('body', 10)))
        if won:
            code = s.code(a['id'])
            lines += [(a['unlocked_text'], FP.BODY_TEXT, self.font_sm),
                      ("", FP.BODY_TEXT, get_font('body', 10)),
                      ("Reward Code", FP.GOLD_BRIGHT, self.font_sm),
                      (code, FP.GOLD_BRIGHT,
                       seeker_screen.code_font(code, getattr(self, '_encyclopedia_article_w', S(300)))),
                      ("Show this code to Dad.", FP.PARCHMENT_LIGHT, self.font_sm)]
        else:
            lines += [("Hint", FP.GOLD_BRIGHT, self.font_sm),
                      (a['hint'], FP.PARCHMENT_LIGHT, self.font_sm)]
            prog = s.book.progress(a['id'], s.profile, s.run)
            if prog:
                lines.append((f"Progress: {prog[0]:,} of {prog[1]:,}", FP.CYAN_ACCENT, self.font_sm))
        return lines

    # -- The Journal (Encyclopedia tab h; DEEDS_KARMA_DESIGN 7.5) ----------

    JOURNAL_TABS = (('Oaths', 'oaths'), ('Deeds', 'deeds'), ('People', 'people'),
                    ('Timeline', 'timeline'))

    def _journal_fonts(self):
        return {'body': get_font('body', 17), 'head': get_font('heading', 18, bold=True),
                'hint': get_font('italic', 18), 'side': get_font('body', 16),
                'name': get_font('body', 17, bold=True)}

    def _journal_col(self, color):
        """A Journal text colour, readable on the subpanel it sits on."""
        return readable(color, KT.RAISED) if kit_on() else color

    def _journal_rows(self, tab: str) -> list:
        """The rows of one Journal page: dicts of ``text``, ``font``,
        ``color``, ``indent`` (UI px), ``side`` / ``side_color`` (a short
        label at the right: the floor, a verdict, a status) and ``gap``
        (space above). Built from the pure views in chronicle.py."""
        import chronicle
        import deeds
        f = self._journal_fonts()
        reg = deeds.ensure_register(self)
        entries = chronicle.entries_of(self)
        rows = []

        def head(text):
            rows.append({'text': text, 'font': f['head'], 'color': FP.GOLD_BRIGHT,
                         'gap': S(10) if rows else 0})

        def line(text, *, font=None, color=FP.BODY_TEXT, indent=0, side='',
                 side_color=FP.FADED_TEXT, gap=S(4)):
            rows.append({'text': text, 'font': font or f['body'], 'color': color,
                         'indent': indent, 'side': side, 'side_color': side_color,
                         'gap': gap})

        def where(floor):
            return floor_label(floor) if floor is not None else ''

        if tab == 'oaths':
            sec = chronicle.oath_sections(reg)
            if sec['open']:
                head("Open")
                for o in sec['open']:
                    line(chronicle.oath_text(o), side=where(o.get('made_floor')))
            if sec['resolved']:
                head("Kept, Broken and Let Go")
                verdict_col = {'Kept': KT.OK_TEXT, 'Broken': FP.WARNING_TEXT}
                for word, o in sec['resolved']:
                    line(chronicle.oath_text(o), side=word,
                         side_color=verdict_col.get(word, FP.FADED_TEXT))
            if sec['unfinished']:
                head("Unfinished")
                for hint in sec['unfinished']:
                    line(hint, font=f['hint'], color=FP.FADED_TEXT)
            if not rows:
                line("No promises sworn yet.", color=FP.FADED_TEXT)
        elif tab == 'deeds':
            threads = reg.get('threads', {})
            for e, depth in chronicle.deed_rows(entries):
                line(e.get('text', ''), indent=S(30) * depth, side=where(e.get('floor')),
                     color=FP.BODY_TEXT if depth == 0 else FP.PARCHMENT_LIGHT,
                     gap=S(8) if depth == 0 else S(3))
                t = threads.get(e.get('thread')) if e.get('thread') else None
                if t and t.get('status') == 'open' and t.get('hint'):
                    line(t['hint'], font=f['hint'], color=FP.FADED_TEXT,
                         indent=S(30) * (depth + 1), gap=S(2))
            if not rows:
                line("No deeds to record yet.",
                     color=FP.FADED_TEXT)
        elif tab == 'people':
            for p in chronicle.people_rows(reg, floor_label):
                line(p['name'], font=f['name'], color=FP.GOLD_PALE, side=p['status'],
                     side_color=FP.BODY_TEXT, gap=S(10) if rows else 0)
                if p['where']:
                    line(f"First met: {p['where']}", font=f['side'], color=FP.FADED_TEXT,
                         indent=S(16), gap=S(2))
                if p['last']:
                    line(p['last'], font=f['hint'], color=FP.BODY_TEXT, indent=S(16), gap=S(2))
            if not rows:
                line("No one met yet.",
                     color=FP.FADED_TEXT)
        else:
            for label, group in chronicle.timeline_groups(entries, floor_label):
                head(label)
                for e in group:
                    line(e.get('text', ''))
            if not rows:
                line("The first page is still blank.", color=FP.FADED_TEXT)
        return rows

    def _journal_lines(self, rows, width):
        """Rows wrapped to ``width``: ``(text, font, color, x, side,
        side_color, gap)`` per line; the side label sits on a row's first
        line and the text wraps clear of it."""
        out = []
        side_f = get_font('body', 16)
        for r in rows:
            indent = int(r.get('indent', 0) or 0)
            side = r.get('side') or ''
            side_w = side_f.size(side)[0] + S(16) if side else 0
            room = max(S(80), width - indent - side_w)
            wrapped = self._wrap_text(str(r['text']), r['font'], room) or ['']
            for i, txt in enumerate(wrapped):
                out.append((txt, r['font'], self._journal_col(r['color']), indent,
                            side if i == 0 else '',
                            self._journal_col(r.get('side_color', FP.FADED_TEXT)),
                            r.get('gap', 0) if i == 0 else S(1)))
        return out

    def _draw_journal(self, rect):
        """The Journal: a tab strip (Oaths, Deeds, People, Timeline) over one
        scrolling page. Nothing on it shows the soul's weighing as a number."""
        tabs = self.JOURNAL_TABS
        active = max(0, min(int(getattr(self, '_journal_tab', 0) or 0), len(tabs) - 1))
        self._journal_tab = active
        body = self._ui_subpanel(rect, "Journal")
        y = self._draw_action_tabs([(label,) for label, _slug in tabs], active, None,
                                   body.x, body.y, body.w - S(4))
        page = pygame.Rect(body.x, y, body.w, body.bottom - y)
        # Wrapping a long run's journal every frame is wasted work: the lines
        # are kept until something is written, a person or thread changes,
        # or the page is resized.
        import deeds as _deeds
        reg = _deeds.ensure_register(self)
        key = (active, page.w, S(100), len(getattr(self, '_chronicle', None) or ()),
               reg.get('seq'),
               tuple((p.get('status'), p.get('owes'), p.get('owed'), p.get('last_line'))
                     for p in reg.get('people', {}).values()),
               tuple(t.get('status') for t in reg.get('threads', {}).values()),
               tuple(o.get('status') for o in reg.get('oaths', {}).values()))
        cached = getattr(self, '_journal_cache', None)
        if cached and cached[0] == key:
            lines = cached[1]
        else:
            lines = self._journal_lines(self._journal_rows(tabs[active][1]), page.w - S(14))
            self._journal_cache = (key, lines)
        heights = [ln[1].get_height() + ln[6] for ln in lines]
        # The largest scroll that still fills the page from the bottom.
        max_scroll, acc = len(lines), 0
        for i in range(len(lines) - 1, -1, -1):
            acc += heights[i]
            if acc > page.h:
                max_scroll = i + 1
                break
        else:
            max_scroll = 0
        scroll = max(0, min(int(getattr(self, '_journal_scroll', 0) or 0), max_scroll))
        self._journal_scroll = scroll
        self._journal_max_scroll = max_scroll
        side_f = get_font('body', 16)
        cy = page.y
        shown = 0
        for i in range(scroll, len(lines)):
            text, fnt, col, indent, side, side_col, gap = lines[i]
            top = cy + (gap if i > scroll else 0)
            if top + fnt.get_height() > page.bottom:
                break
            if indent:
                pygame.draw.line(self.screen, FP.GOLD_DARK,
                                 (page.x + indent - S(14), top + S(2)),
                                 (page.x + indent - S(14), top + fnt.get_height() - S(2)), 1)
            self.screen.blit(fnt.render(text, True, col), (page.x + indent, top))
            if side:
                ss = side_f.render(side, True, side_col)
                self.screen.blit(ss, (page.right - S(14) - ss.get_width(),
                                      top + (fnt.get_height() - ss.get_height()) // 2))
            cy = top + fnt.get_height()
            shown += 1
        if len(lines) > shown:
            self._ui_scrollbar(page, scroll, len(lines), max(1, shown))

    # -- Your Story (the end-of-run page; DEEDS_KARMA_DESIGN 7.5) ----------

    def _your_story_rows(self) -> list:
        import chronicle
        import deeds
        f = self._journal_fonts()
        story = chronicle.your_story(deeds.ensure_register(self), chronicle.entries_of(self))
        rows = []

        def head(text):
            rows.append({'text': text, 'font': f['head'], 'color': FP.GOLD_BRIGHT,
                         'gap': S(14) if rows else 0})

        head("My Promises")
        rows.append({'text': story['oaths'], 'font': f['body'], 'color': FP.BODY_TEXT,
                     'gap': S(4)})
        head("What I Remember")
        if story['highlights']:
            for e in story['highlights']:
                rows.append({'text': e.get('text', ''), 'font': f['body'],
                             'color': FP.BODY_TEXT, 'gap': S(6),
                             'side': floor_label(e['floor']) if e.get('floor') is not None else '',
                             'side_color': FP.FADED_TEXT})
        else:
            rows.append({'text': "Little to write down.",
                         'font': f['body'], 'color': FP.FADED_TEXT, 'gap': S(4)})
        # What the hero learned of the monsters (src/family_lore.py), in his
        # own words and without numbers.
        lore_line = self._your_story_lore_line()
        if lore_line:
            head("What I Learned")
            rows.append({'text': lore_line, 'font': f['body'], 'color': FP.BODY_TEXT, 'gap': S(4)})
        head("Roads Not Taken")
        roads = story['roads']
        if roads:
            for hint in roads:
                rows.append({'text': hint, 'font': f['hint'], 'color': FP.PARCHMENT_LIGHT,
                             'gap': S(6)})
        else:
            rows.append({'text': "Met no one whose road I could have taken.",
                         'font': f['hint'], 'color': FP.FADED_TEXT, 'gap': S(4)})
        return rows

    def _your_story_lore_line(self) -> str:
        """Your Story's line about monster families: how many the hero came
        to know and master, and the Loremaster title. '' if none."""
        import family_lore
        from chronicle import number_word
        fam = family_lore.summary(self.player)
        if not fam['known']:
            return ''
        k = fam['known']
        line = f"I came to know {number_word(k)} {'family' if k == 1 else 'families'} of monster"
        if fam['mastered']:
            line += f", and mastered {number_word(fam['mastered'])}"
        line += '.'
        if fam['loremaster']:
            line += " By the end I had earned the name Loremaster."
        return line

    def _draw_your_story(self, accent=FP.GOLD):
        """The "Your Story" page of the death and victory screens (S)."""
        panel = self._ui_modal_panel("Your Story", border_color=accent, max_w=900,
                                     max_h=640, center_window=True)
        body = self._ui_modal_body(panel, side=30)
        lines = self._journal_lines(self._your_story_rows(), body.w - S(14))
        side_f = get_font('body', 16)
        # The Journal's rule (JNL-09): the largest scroll that still fills
        # the page from the bottom, 0 when it already fits. It used to go to
        # the last line, scrolling everything off into an empty panel.
        max_scroll, acc = 0, 0
        for i in range(len(lines) - 1, -1, -1):
            acc += lines[i][1].get_height() + lines[i][6]
            if acc > body.h:
                max_scroll = i + 1
                break
        scroll = max(0, min(int(getattr(self, '_end_story_scroll', 0) or 0), max_scroll))
        self._end_story_scroll = scroll
        cy = body.y
        shown = 0
        for i in range(scroll, len(lines)):
            text, fnt, col, indent, side, side_col, gap = lines[i]
            top = cy + (gap if i > scroll else 0)
            if top + fnt.get_height() > body.bottom:
                break
            self.screen.blit(fnt.render(text, True, col), (body.x + indent, top))
            if side:
                ss = side_f.render(side, True, side_col)
                self.screen.blit(ss, (body.right - S(14) - ss.get_width(),
                                      top + (fnt.get_height() - ss.get_height()) // 2))
            cy = top + fnt.get_height()
            shown += 1
        if len(lines) > shown:
            self._ui_scrollbar(body, scroll, len(lines), max(1, shown))
        self._ui_footer(panel, "Up/Down: scroll   S: score   ESC: back")

    def _draw_encyclopedia(self):
        self._draw_encyclopedia_browser()

    def _draw_recall_lore_card(self):
        hint_text = getattr(self, '_lore_hint_text', None)
        chain = getattr(self, '_lore_hint_chain', 0)
        if hint_text is None:
            self.state = STATE_PLAYER
            return
        quality_labels = {
            1: "Vague Recollection",
            2: "Useful Memory",
            3: "Clear Knowledge",
            4: "Deep Lore",
            5: "Ancient Wisdom",
        }
        label = quality_labels.get(chain, "Lore")
        panel = self._ui_modal_panel(f"Recall Lore - {label}",
                                     border_color=FP.LORE_GOLD_BORDER,
                                     max_w=860,
                                     max_h=340)
        body = self._ui_modal_body(panel, side=28, top=78, bottom=54)
        cq_font = get_font('small', 16, bold=True)
        self._ui_blit_text("Chain quality", cq_font, FP.GOLD_BRIGHT, body.x, body.y)
        # The chips start after the label as drawn: below 1280x720 the text
        # keeps its 16 px floor while S() shrinks, and the first chip covered
        # "quality".
        star_x = body.x + max(S(130), cq_font.size("Chain quality")[0] + S(12))
        for idx in range(5):
            rect = pygame.Rect(star_x + idx * S(34), body.y - S(2), S(23), S(23))
            active = idx < chain
            if not ui_theme.draw_piece(self.screen, 'chip_active' if active else 'chip', rect):
                pygame.draw.rect(self.screen,
                                 FP.GOLD_DARK if active else FP.MIDNIGHT,
                                 rect, border_radius=4)
                pygame.draw.rect(self.screen, FP.LORE_GOLD_BORDER,
                                 rect, 1, border_radius=4)
            if active:
                # A drawn gold diamond (a literal "*" read as a placeholder).
                cx, cy, d = rect.centerx, rect.centery, S(7)
                pts = [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)]
                pygame.draw.polygon(self.screen, KT.GOLD_HI, pts)
                pygame.draw.polygon(self.screen, KT.GOLD_DARK, pts, 1)

        text_rect = pygame.Rect(body.x, body.y + S(44), body.w, body.h - S(58))
        self._ui_wrap_text(hint_text, get_font('body', 18),
                           FP.LORE_GOLD_BODY, text_rect, line_gap=5)
        self._ui_blit_text("Saved to Encyclopedia / Lore Hints",
                           get_font('small', 16), FP.CYAN_ACCENT,
                           body.x, body.bottom - S(16),
                           max_width=body.w)
        cd = getattr(self.player, 'recall_lore_cooldown', 0)
        self._ui_footer(panel, f"Next recall in {cd} turns   Any key: close")

    def _draw_hint_screen(self):
        self._draw_recall_lore_card()

    def _draw_debug_overlay(self):
        """Transparent debug HUD showing spawn/balance data for playtesting."""

        font = self.font_sm
        lh = S(18)  # line height
        pad = S(8)
        x0 = S(6)
        y0 = S(6)

        lines = []
        lines.append(f"=== DEBUG (F2) === v{layout.VERSION}  L{self.dungeon_level}  T{self.turn_count}")

        # -- Player combat stats --
        p = self.player
        ac = p.get_ac() if hasattr(p, 'get_ac') else '?'
        wpn = p.weapon
        wpn_name = wpn.name if wpn else 'unarmed'
        wpn_dmg = getattr(wpn, 'base_damage', 0) if wpn else 0
        lines.append(f"AC:{ac}  Wpn:{wpn_name} ({wpn_dmg}d)  HP:{p.hp}/{p.max_hp}  SP:{p.sp}/{p.max_sp}  MP:{p.mp}/{p.max_mp}")

        # -- Monster pool on this level --
        alive = [m for m in self.monsters if m.alive and not getattr(m, 'is_allied', False)]
        lines.append(f"Monsters alive: {len(alive)}")
        if alive:
            # Count by kind
            from collections import Counter
            kinds = Counter(m.kind for m in alive)
            top3 = kinds.most_common(3)
            top_str = ", ".join(f"{name}x{cnt}" for name, cnt in top3)
            lines.append(f"  Top: {top_str}")
            # Avg HP of alive monsters
            avg_hp = sum(m.hp for m in alive) // len(alive)
            max_hp = max(m.hp for m in alive)
            lines.append(f"  Avg HP:{avg_hp}  Max HP:{max_hp}")

        # -- Items on this floor --
        from collections import Counter as _IC
        item_types = _IC(type(i).__name__ for i in self.ground_items
                        if not getattr(i, 'is_allied', False))
        item_str = ", ".join(f"{t}:{c}" for t, c in item_types.most_common(6))
        lines.append(f"Floor items: {len(self.ground_items)} ({item_str})")

        # -- Inventory summary --
        inv_types = _IC(type(i).__name__ for i in self.player.inventory)
        inv_str = ", ".join(f"{t}:{c}" for t, c in inv_types.most_common(5))
        lines.append(f"Inventory: {len(self.player.inventory)} ({inv_str})")

        # -- Pets --
        live_pets = [pet for pet in self.pets if pet.alive]
        if live_pets:
            pet_str = ", ".join(f"{pet.name} HP:{pet.hp}/{pet.max_hp}" for pet in live_pets)
            lines.append(f"Pets: {pet_str}")

        # -- Quiz stats --
        total_q = self.correct_answers + self.wrong_answers
        acc = f"{self.correct_answers * 100 // max(1, total_q)}%" if total_q else "n/a"
        lines.append(f"Quiz: {self.correct_answers}/{total_q} ({acc})  Missed: {len(self.missed_questions)}")

        # -- Last 5 missed subjects --
        if self.missed_questions:
            recent = self.missed_questions[-5:]
            subjs = [q['subject'][:4] for q in recent]
            lines.append(f"  Recent misses: {' '.join(subjs)}")

        # -- Karma & status --
        karma = getattr(self, 'karma', 0)
        fx = list(p.status_effects.keys())[:6]
        fx_str = ", ".join(fx) if fx else "none"
        lines.append(f"Karma:{karma:+d}  Effects: {fx_str}")

        # -- Kill count --
        kills = getattr(self.level_mgr, 'monsters_killed', 0) if hasattr(self, 'level_mgr') else 0
        lines.append(f"Kills this run: {kills}  Gold: {getattr(self, 'player_gold', 0):,}")

        # -- Zoom mode --
        lines.append(f"Zoom: {self.zoom_mode}  State: {self.state}")

        # Draw background panel
        panel_w = S(460)
        panel_h = pad * 2 + len(lines) * lh
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 180))
        self.screen.blit(panel, (x0, y0))

        # Draw text
        for i, line in enumerate(lines):
            color = (0, 255, 100) if i == 0 else (200, 220, 200)
            surf = font.render(line, True, color)
            self.screen.blit(surf, (x0 + pad, y0 + pad + i * lh))

    def _draw_message_log(self):
        """L: the message history (bug bash 4, call 16). Every line the log
        still holds (``MessageLog.MAX``), oldest at the top, in the log's
        own colours, opened at the newest line and scrolled with the keys."""
        from ui import log_line_color
        panel = self._ui_modal_panel("MESSAGE HISTORY", border_color=FP.GOLD,
                                     max_w=1100, max_h=760)
        body = self._ui_modal_body(panel, side=24, top=72, bottom=56)
        entries = list(self.msg_log.entries)
        reader = self._ui_subpanel(body, f"{len(entries)} Messages, Newest Last")
        font = get_font('body', 18)
        # Wrapped once per (log contents, font, width): up to 500 entries
        # must not be re-wrapped every frame.
        key = (len(entries), entries[-1] if entries else None, entries[0] if entries else None,
               font, reader.w)
        cached = getattr(self, '_message_log_cache', None)
        if cached is not None and cached[0] == key:
            lines = cached[1]
        else:
            lines = []
            for text, kind in entries:
                col = log_line_color(kind, 0)
                for i, ln in enumerate(self._ui_text_lines(display_text(text), font,
                                                           reader.w - S(24))):
                    lines.append((ln if i == 0 else "  " + ln, col, font))
            self._message_log_cache = (key, lines)
        if not lines:
            lines = [("Nothing has happened yet.", FP.FADED_TEXT, font)]
        line_h = font.get_height() + S(4)
        self._message_log_page = max(1, reader.h // line_h)
        self._message_log_scroll = self._ui_draw_scroll_lines(
            lines, font, FP.BODY_TEXT, reader,
            getattr(self, '_message_log_scroll', 10 ** 6), line_gap=4)
        self._ui_footer(panel, "Up/Down: scroll   PgUp/PgDn: page   "
                               "Home/End: oldest/newest   L / ESC: close")

    def _draw_help_screen(self):
        # Page 1 (this one) is a pure keybind reference: every listing maps
        # to a real action in game_input.py, so no prose here. The prose
        # lives on the pages after it (Tab): How Quizzes Work, then Gear and
        # Load (HELP_PAGES, their words in data/ui/).
        if getattr(self, '_help_page', 0):
            return self._draw_help_text_page(self._help_page)
        groups = [
            ("Movement", [
                ("Arrows", "Move / attack", FP.BODY_TEXT),
                ("< >", "Go up / down stairs", FP.BODY_TEXT),
                ("Tab", "Cycle zoom", FP.BODY_TEXT),
                ("Shift+R", "Ride your Bococho", FP.BODY_TEXT),
                # Here, where the column's keys are already wide: in Items
                # the badge cut "Drop, gold / use tile" at 1280x720.
                ("Shift+E", "Loadouts", FP.BODY_TEXT),
                # (The arsenal's keys, here for the same reason: slice 5.)
                ("Shift+S", "Press / Guard", FP.BODY_TEXT),
                ("Shift+C", "Coat weapon", FP.BODY_TEXT),
                ("Shift+L", "Light in / out", FP.BODY_TEXT),
                ("Shift+O", "Light / douse", FP.BODY_TEXT),
            ]),
            ("Combat", [
                ("A", "Melee attack", FP.BODY_TEXT),
                ("F", "Fire ranged weapon", FP.BODY_TEXT),
                ("T", "Throw item or flask", FP.BODY_TEXT),
                ("M / Z", "Cast spell / zap wand", FP.BODY_TEXT),
                ("V", "Powers menu", FP.BODY_TEXT),
                ("S", "Swap readied weapon", FP.BODY_TEXT),
                # (Here: Movement is full, and a short key keeps Combat's
                # badges narrow, so "Cast spell / zap wand" is not cut.)
                (".", "Wait / meditate", FP.BODY_TEXT),
            ]),
            ("Items", [
                ("E", "Equip menu", FP.BODY_TEXT),
                ("X", "Examine item", FP.BODY_TEXT),
                ("I", "Identify or study", FP.BODY_TEXT),
                ("H", "Harvest or search", FP.BODY_TEXT),
                ("C", "Cook menu", FP.BODY_TEXT),
                ("D", "Drop, gold / use tile", FP.BODY_TEXT),
                ("U / Q", "Eat / drink a potion", FP.BODY_TEXT),
                ("R", "Read scroll or book", FP.BODY_TEXT),
            ]),
            ("Knowledge", [
                ("@", "Character sheet", FP.BODY_TEXT),
                ("B", "Encyclopedia, Journal (h)", FP.BODY_TEXT),
                ("J", "Discoveries", FP.BODY_TEXT),
                ("K", "Kit: equip, ready, apply", FP.BODY_TEXT),
                ("W", "Quirks progress", FP.BODY_TEXT),
                (";", "Missed Questions", FP.BODY_TEXT),
                ("S", "Your Story (end of run)", FP.BODY_TEXT),
                ("N", "Recall Lore for a hint", FP.BODY_TEXT),
                ("L", "Message history", FP.BODY_TEXT),
            ]),
            ("World", [
                ("G / ,", "Pick up item", FP.BODY_TEXT),
                ("P", "Unlock / disarm", FP.BODY_TEXT),
                ("Y", "Trade", FP.BODY_TEXT),
                ("\\", "Pray or offer", FP.BODY_TEXT),
                ("Shift+\\", "Divine Intercession", FP.BODY_TEXT),
                ("O", "Look / Bestiary", FP.BODY_TEXT),
                ("B, Tab", "Monster families", FP.BODY_TEXT),
                ("B, N", "Achievements", FP.BODY_TEXT),
                ("Shift+P", "Pet menu", FP.BODY_TEXT),
            ]),
            ("System", [
                ("1-4", "Answer quiz", FP.BODY_TEXT),
                ("SPACE", "Strike now", FP.BODY_TEXT),
                ("C", "Read the card", FP.BODY_TEXT),
                ("PgUp/PgDn", "Scroll long quiz", FP.BODY_TEXT),
                ("?", "Command help", FP.BODY_TEXT),
                ("F5", "Music on / off", FP.BODY_TEXT),
                ("F10", "Sound on / off", FP.BODY_TEXT),
                ("F11", "Full screen", FP.BODY_TEXT),
                ("ESC", "Cancel / close", FP.BODY_TEXT),
            ]),
        ]

        panel = self._ui_modal_panel("COMMAND REFERENCE",
                                     border_color=FP.GOLD,
                                     max_w=1380,
                                     max_h=760)
        body = self._ui_modal_body(panel, side=24, top=72, bottom=52)

        cols = 3 if body.w >= S(780) else 2
        gutter = S(18)
        col_w = (body.w - gutter * (cols - 1)) // cols
        row_gap = S(18)
        rows = (len(groups) + cols - 1) // cols
        group_h = (body.h - row_gap * (rows - 1)) // rows
        font_key = get_font('small', 14, bold=True)
        font_cmd = get_font('small', 15)
        # ONE row pitch for every group, set by the longest list, so the
        # columns line up (Items, the longest, was ~26 px against ~30).
        longest = max(len(c) for _t, c in groups)
        kit_row_h = min(S(34), max(S(24), (group_h - S(34)) // max(1, longest)))
        room = group_h - S(34) + S(2)
        if kit_row_h * longest > room:
            # A small window closes the rows up: at 24 the ninth of a list
            # was dropped without a word (bug bash 3.6.0 h3-09).
            kit_row_h = room // longest
        self._help_list = kit_on() and not self._help_map_fits(groups, col_w, kit_row_h)
        if self._help_list:
            return self._draw_help_command_list(groups, panel, body)

        for idx, (title, commands) in enumerate(groups):
            col = idx % cols
            row = idx // cols
            rect = pygame.Rect(body.x + col * (col_w + gutter),
                               body.y + row * (group_h + row_gap),
                               col_w, group_h)
            if kit_on():
                self._ui_blit_text(title, get_font('heading', 18, bold=True),
                                   KT.TEXT_HEAD, rect.x, rect.y - S(1))
                pygame.draw.line(self.screen, KT.GOLD_DARK,
                                 (rect.x, rect.y + S(26)), (rect.right, rect.y + S(26)), 1)
            else:
                self._ui_blit_text(title.upper(), get_font('small', 15, bold=True),
                                   FP.GOLD_PALE, rect.x, rect.y)
                pygame.draw.line(self.screen, FP.GOLD_DARK,
                                 (rect.x, rect.y + S(24)), (rect.right, rect.y + S(24)), 1)
            y = rect.y + S(34)
            if kit_on():
                # Every row is shown, each key badge as wide as the widest
                # key and centred with its line; a long line shrinks, then
                # ellipsizes (it used to be cut to its first wrapped line:
                # "Read scroll or").
                from fantasy_ui import key_label as _kl
                # Each column's badges are as wide as ITS widest key (one
                # global width left "Ascend / descend st..." no room at
                # 1280x720), and every line is short enough to show whole.
                kf = get_font('body', 16, bold=True)
                key_w = max(kf.size(_kl(k))[0] for k, _d, _c in commands) + S(18)
                row_h = kit_row_h
                # (closed-up rows shorten their badges: none covers the next)
                key_h = S(26) if row_h >= S(24) else row_h
                for key_label, desc, color in commands:
                    kr = pygame.Rect(rect.x, y + (row_h - key_h) // 2, key_w, key_h)
                    draw_key_badge(self.screen, kr, _kl(key_label), kf)
                    tw = rect.right - kr.right - S(12)
                    df, text = self._fit_line(desc, tw, (16,))
                    ds = df.render(text, True, readable(color, KT.INTERIOR))
                    self.screen.blit(ds, (kr.right + S(12), y + (row_h - ds.get_height()) // 2))
                    y += row_h
                continue
            # every row is shown: a small window makes the rows shorter
            # (they used to stop at 28px and drop whatever did not fit, so
            # "R: Read" was never listed)
            row_h = max(S(18), (rect.bottom - y) // max(1, len(commands)))
            key_w = S(74) if col_w < S(360) else S(88)
            for key_label, desc, color in commands:
                if y + row_h > rect.bottom + S(2):
                    break
                key_rect = pygame.Rect(rect.x, y + S(2), key_w, S(24))
                if kit_on():
                    from fantasy_ui import key_label as _kl
                    draw_key_badge(self.screen, key_rect, _kl(key_label),
                                   get_font('body', 15, bold=True))
                else:
                    pygame.draw.rect(self.screen, FP.MIDNIGHT_MID, key_rect,
                                     border_radius=5)
                    pygame.draw.rect(self.screen, FP.GOLD_DARK, key_rect, 1,
                                     border_radius=5)
                    self._ui_blit_text(key_label, font_key, FP.GOLD_BRIGHT,
                                       key_rect.centerx, key_rect.y + S(5),
                                       align='center', max_width=key_rect.w - S(8))
                desc_rect = pygame.Rect(key_rect.right + S(10), y,
                                        rect.right - key_rect.right - S(10),
                                        row_h)
                self._ui_wrap_text(desc, font_cmd, color, desc_rect,
                                   line_gap=0, max_lines=1)
                y += row_h

        self._ui_footer(panel, "Tab: How Quizzes Work   ? / ESC: close")

    # The help screen's prose pages, in Tab order after the command map
    # (page 0): (the file in data/ui/, the title when the file says none).
    # How Quizzes Work (NEXT_STEPS_REVIEW item 6) prints the quiz rules; Gear
    # and Load (round 3, Q15) the Kit and @ keys, dressing, the weapon At Your
    # Back, the Loadouts, the arsenal and the three load tiers.
    # Monsters and Their Ways (AI-1, 2026-11-19): how creatures break, breathe,
    # drain, rot, hate the light, hide, shout, burst and shove.
    HELP_PAGES = (('how_quizzes_work', 'How Quizzes Work'),
                  ('gear_and_load', 'Gear and Load'),
                  ('monster_ways', 'Monsters and Their Ways'))
    _help_pages_cache: dict = {}

    def _how_quizzes_page(self) -> dict:
        """data/ui/how_quizzes_work.json, read once."""
        return self._help_page_data('how_quizzes_work')

    def _help_page_data(self, name: str) -> dict:
        """data/ui/<name>.json, read once ({} when it cannot be read)."""
        cache = RenderMixin._help_pages_cache
        if name not in cache:
            import json
            from paths import data_path
            try:
                with open(data_path('data', 'ui', f'{name}.json'), encoding='utf-8') as f:
                    cache[name] = json.load(f)
            except (OSError, ValueError):
                cache[name] = {}
        return cache[name]

    def help_page_count(self) -> int:
        """The help screen's pages: the command map and the prose pages."""
        return 1 + len(self.HELP_PAGES)

    def _help_page_title(self, page: int) -> str:
        if page <= 0 or page > len(self.HELP_PAGES):
            return 'Commands'
        name, fallback = self.HELP_PAGES[page - 1]
        return str(self._help_page_data(name).get('title') or fallback)

    def _draw_help_text_page(self, page: int):
        """A prose page of the help screen (1: How Quizzes Work, 2: Gear and
        Load): each section a heading, its paragraphs and its "key: what it
        does" rows, scrolled with Up / Down. Tab turns to the next page."""
        page = max(1, min(int(page), len(self.HELP_PAGES)))
        data = self._help_page_data(self.HELP_PAGES[page - 1][0])
        panel = self._ui_modal_panel(self._help_page_title(page).upper(),
                                     border_color=FP.GOLD, max_w=1100, max_h=760)
        body = self._ui_modal_body(panel, side=24, top=72, bottom=52)
        text_f = get_font('body', 18)
        head_f = get_font('body', 18, bold=True)
        w = body.w - S(14)
        # The wrapped lines are kept between frames: wrapping every paragraph
        # word by word on each frame put the quiz page over the UI gate's
        # frame budget at 2560x1440 once it grew (16 ms of 15, 2026-11-16).
        # The text is read once, so only the page, the width or the fonts
        # (a new UI scale) make it wrap again.
        key = (page, id(data), w, text_f.get_height(), head_f.get_height(),
               text_f.size('Wm, ')[0], head_f.size('Wm, ')[0])
        cached = getattr(self, '_help_lines_cache', None)
        if cached is not None and cached[0] == key:
            lines = cached[1]
        else:
            lines = self._help_text_lines(data, text_f, head_f, w)
            self._help_lines_cache = (key, lines)
        self._help_scroll = self._ui_draw_scroll_lines(
            lines, text_f, FP.BODY_TEXT, body, getattr(self, '_help_scroll', 0), line_gap=5)
        nxt = self._help_page_title((page + 1) % self.help_page_count())
        self._ui_footer(panel, f"Tab: {nxt}   Up/Down/PgUp/PgDn: scroll   ? / ESC: close")

    def _help_text_lines(self, data, text_f, head_f, w) -> list:
        """A help page's sections as wrapped (text, colour, font[, indent])
        lines for _ui_draw_scroll_lines."""
        lines = []
        for sec in data.get('sections', []) or []:
            if lines:
                lines.append(("", FP.BODY_TEXT, text_f))
            for line in self._ui_text_lines(str(sec.get('heading', '')), head_f, w):
                lines.append((line, FP.GOLD_PALE, head_f))
            for n, para in enumerate(sec.get('paragraphs', []) or []):
                if n:
                    lines.append(("", FP.BODY_TEXT, text_f))
                for line in self._ui_text_lines(str(para), text_f, w):
                    lines.append((line, FP.BODY_TEXT, text_f))
            for row in sec.get('rows', []) or []:
                # "key: what it does", its wrapped lines hung under the
                # words, clear of the key.
                lead = f"{row[0]}: "
                ind = text_f.size(lead)[0]
                for n, line in enumerate(self._ui_text_lines(str(row[1]), text_f, w - ind)):
                    lines.append((lead + line, FP.BODY_TEXT, text_f) if n == 0
                                 else (line, FP.BODY_TEXT, text_f, ind))
        return lines

    def _help_map_fits(self, groups, col_w, row_h) -> bool:
        """Whether the kit's command map holds every row whole: its pitch no
        less than the font's height, every line in its column."""
        kf = get_font('body', 16, bold=True)
        df = get_font('body', 16)
        key = (col_w, row_h, kf, df)
        kept = self.__dict__.get('_help_map_kept')
        if kept is not None and kept[0] == key:
            return kept[1]
        from fantasy_ui import key_label as _kl
        ok = row_h >= max(kf.get_height(), df.get_height())
        for _title, commands in groups:
            key_w = max(kf.size(_kl(k))[0] for k, _d, _c in commands) + S(18)
            ok = ok and all(df.size(d)[0] <= col_w - key_w - S(12) for _k, d, _c in commands)
        self._help_map_kept = (key, ok)
        return ok

    def _draw_help_command_list(self, groups, panel, body):
        """The command map in a window too small for it: every row, as a
        list that scrolls like the prose pages."""
        text_f = get_font('body', 16)
        head_f = get_font('body', 16, bold=True)
        w = body.w - S(14)
        key = (0, w, text_f, head_f)
        cached = getattr(self, '_help_lines_cache', None)
        if cached is not None and cached[0] == key:
            lines = cached[1]
        else:
            from fantasy_ui import key_label as _kl
            data = {'sections': [{'heading': title, 'rows': [(_kl(k), d) for k, d, _c in rows]}
                                 for title, rows in groups]}
            lines = self._help_text_lines(data, text_f, head_f, w)
            self._help_lines_cache = (key, lines)
        self._help_scroll = self._ui_draw_scroll_lines(
            lines, text_f, FP.BODY_TEXT, body, getattr(self, '_help_scroll', 0), line_gap=5)
        self._ui_footer(panel, "Tab: How Quizzes Work   Up/Down: scroll   ? / ESC: close")


# ------------------------------------------------------------------
# Entry point
# ------------------------------------------------------------------


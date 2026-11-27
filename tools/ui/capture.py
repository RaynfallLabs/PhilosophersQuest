"""Headless screen capture for Philosopher's Quest.

The measuring stick for the UI art pass: every menu and UI screen is drawn by
the game's OWN draw code (``Game.render()``, ``WelcomeScreen._draw`` via its
real ``run`` loop, ``StudyMode`` via its real ``run`` loop) under
``SDL_VIDEODRIVER=dummy`` and saved as a PNG, one per screen per window size.

    python tools/ui/capture.py                     # every screen, 4 sizes
    python tools/ui/capture.py --sizes 1600x900    # one size
    python tools/ui/capture.py --only quiz_ equip  # screens whose name contains these
    python tools/ui/capture.py --list              # print the screen list

Output:
    _genart/ui/capture/<W>x<H>/<screen>.png
    _genart/ui/capture/SHEET_<W>x<H>.png          contact sheet, labelled
    _genart/ui/capture/SCREENS.md                 every screen: how reached, captured?

FAITHFUL: screens are reached the way a player reaches them wherever that is
possible -- real key events into ``Game.handle_event`` / the welcome and
study-mode loops, real ``_open_*`` / ``_start_*`` setters otherwise, real
quizzes answered through the real input path. Nothing is drawn by the harness
except the contact sheet.

REPEATABLE: every screen is drawn from a FRESH game built from the same seed.
The harness pins every source of variation it can see, without touching game
code:
  * ``random`` module seed, and every ``random.Random()`` the game creates
    without a seed (effects, lines) and every floor builder's
    ``random_streams.own_stream()`` (dungeon, boss rooms, dressing) gets a
    seed from a fixed sequence of the harness's own, apart from the shared
    stream, so what a scene does before its floor is built never moves it;
  * ``pygame.time.get_ticks`` is frozen (the death/victory rune circles and
    the death-chase pulse read it);
  * the welcome / study loops get a fake clock with a fixed frame time;
  * save dir, quiz history, bones, high scores, logs all point at a throwaway
    sandbox, with a fixed high-score fixture, so the user's own files are
    never read or written;
  * string hashing: run as a script, the tool re-executes itself with
    ``PYTHONHASHSEED=0`` so set iteration order is the same every run.

TEXT CHECK: fonts are swapped for a ``pygame.font.Font`` subclass that only
remembers which surfaces are text, and the screen is a ``pygame.Surface``
subclass that records where text surfaces are blitted. Pixel output is
identical; the record lets the test assert no text lands outside the window.
(Text composed onto an intermediate surface first is not seen by the check.)
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

import argparse          # noqa: E402
import contextlib        # noqa: E402
import copy              # noqa: E402
import json              # noqa: E402
import random            # noqa: E402
import shutil            # noqa: E402
import subprocess        # noqa: E402
import tempfile          # noqa: E402
import time              # noqa: E402
import traceback         # noqa: E402
import weakref           # noqa: E402
from dataclasses import dataclass, field  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'src'
OUT_DIR = ROOT / '_genart' / 'ui' / 'capture'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pygame  # noqa: E402

SEED = 20261015
FROZEN_TICKS_MS = 4_200          # what pygame.time.get_ticks() returns
FAKE_FRAME_MS = 1_700            # one welcome / study frame (sets the anim phase)
PLAYER_NAME = 'Aldric'

SMALL_SIZE = (1280, 720)         # main() holds the window at this minimum
LARGE_SIZE = (1920, 1080)
WIDE_SIZE = (3440, 1440)         # Brandon's monitor (UI scale 1.5)


def default_size() -> tuple[int, int]:
    """The window size main() opens at (layout.py's WINDOW_W x WINDOW_H).

    layout.WINDOW_W/H are mutated by layout.update() at runtime, so the
    module defaults are read from the source once."""
    global _DEFAULT
    if _DEFAULT is None:
        import re
        txt = (SRC / 'layout.py').read_text(encoding='utf-8')
        w = int(re.search(r'^WINDOW_W\s*=\s*(\d+)', txt, re.M).group(1))
        h = int(re.search(r'^WINDOW_H\s*=\s*(\d+)', txt, re.M).group(1))
        _DEFAULT = (w, h)
    return _DEFAULT


_DEFAULT = None


def all_sizes() -> list[tuple[int, int]]:
    return [default_size(), SMALL_SIZE, LARGE_SIZE, WIDE_SIZE]


def size_tag(size) -> str:
    return f"{size[0]}x{size[1]}"


# ---------------------------------------------------------------------------
# Text tracing (pixel-identical subclasses)
# ---------------------------------------------------------------------------

_TEXT = weakref.WeakKeyDictionary()     # text surface -> the string drawn
_TEXT_COLOR = weakref.WeakKeyDictionary()   # text surface -> (rgb, has_bg)
_TEXT_PT = weakref.WeakKeyDictionary()      # text surface -> the font's pixel size


class TracingFont(pygame.font.Font):
    """pygame Font that remembers which surfaces it rendered, and in which
    colour."""

    def render(self, text, *args, **kwargs):
        surf = super().render(text, *args, **kwargs)
        try:
            _TEXT[surf] = str(text)
            try:
                _TEXT_PT[surf] = int(self.point_size)
            except (AttributeError, pygame.error):
                pass
            color = args[1] if len(args) > 1 else kwargs.get('color')
            bg = args[2] if len(args) > 2 else kwargs.get('bgcolor')
            if color is not None:
                _TEXT_COLOR[surf] = (tuple(pygame.Color(color))[:3], bg is not None)
        except (TypeError, ValueError):
            pass
        return surf


def luminance(rgb) -> float:
    """WCAG relative luminance of an sRGB colour (0-255 channels)."""
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(a, b) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _lum_array(rgb):
    import numpy as np
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


class TracingSurface(pygame.Surface):
    """The game screen. Records every text blit's intended rectangle.

    Also records, per text blit (``text_info``, index-aligned with
    ``text_blits``): its colour, the clip in force, and -- when
    ``measure_contrast`` is on -- the contrast ratio between that colour and
    the pixels actually under its glyphs at the moment it was drawn (5th
    percentile over the glyph pixels). ``last_overlay`` is the index of the
    first text blit after the most recent full-window blit (an overlay):
    text before it lies under a dimming wash. ``panels`` lists the panels
    drawn, as (rect, index of the next text blit)."""

    measure_contrast = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.text_blits: list[tuple[pygame.Rect, str]] = []
        self.text_info: list[dict] = []
        self.panels: list[tuple[pygame.Rect, int]] = []
        self.last_overlay = 0
        self.last_overlay_panel = 0
        self.overlays = 0

    def reset_trace(self):
        self.text_blits.clear()
        self.text_info.clear()
        self.panels.clear()
        self.last_overlay = 0
        self.last_overlay_panel = 0
        self.overlays = 0

    def _contrast_under(self, source, x, y, area, color):
        import numpy as np
        sx0, sy0 = 0, 0
        if area is not None:
            sx0, sy0, w, h = pygame.Rect(area)
        else:
            w, h = source.get_size()
        drawn = pygame.Rect(x, y, w, h).clip(self.get_clip()).clip(self.get_rect())
        if drawn.w <= 0 or drawn.h <= 0:
            return None
        try:
            alpha = pygame.surfarray.array_alpha(source)
        except (ValueError, pygame.error):
            return None
        ox, oy = sx0 + drawn.x - x, sy0 + drawn.y - y
        mask = alpha[ox:ox + drawn.w, oy:oy + drawn.h] >= 160
        if not mask.any():
            return None
        bg = pygame.surfarray.array3d(self.subsurface(drawn))[mask]
        lt = luminance(color)
        lb = _lum_array(bg)
        ratio = (np.maximum(lt, lb) + 0.05) / (np.minimum(lt, lb) + 0.05)
        return float(np.percentile(ratio, 5))

    def _note(self, source, dest, area=None):
        if area is None and source.get_size() == self.get_size():
            self.last_overlay = len(self.text_blits)
            self.last_overlay_panel = len(self.panels)
            self.overlays += 1
            return
        text = _TEXT.get(source)
        if text is None or not text.strip():
            return
        if isinstance(dest, pygame.Rect):
            x, y = dest.x, dest.y
        else:
            x, y = dest[0], dest[1]
        if area is not None:
            a = pygame.Rect(area)
            w, h = a.w, a.h
        else:
            w, h = source.get_size()
        x, y = int(x), int(y)
        color, has_bg = _TEXT_COLOR.get(source, (None, False))
        ink = source.get_bounding_rect()
        if area is not None:
            ink = ink.clip(pygame.Rect(area)).move(-pygame.Rect(area).x, -pygame.Rect(area).y)
        info = {'color': color, 'has_bg': has_bg, 'contrast': None,
                'pt': _TEXT_PT.get(source),
                'clip': pygame.Rect(self.get_clip()),
                # The glyphs' own pixels (no line-box padding), on screen.
                'ink': ink.move(x, y)}
        if self.measure_contrast and color is not None and not has_bg:
            info['contrast'] = self._contrast_under(source, x, y, area, color)
        self.text_blits.append((pygame.Rect(x, y, w, h), text))
        self.text_info.append(info)

    def top_layer(self):
        """(text blits, infos, panels) drawn after the last full-window
        overlay: what the player actually reads on a modal screen."""
        i, j = self.last_overlay, self.last_overlay_panel
        return self.text_blits[i:], self.text_info[i:], self.panels[j:]

    def text_outside_panels(self) -> list[tuple[pygame.Rect, str, pygame.Rect]]:
        """Top-layer text whose ink overlaps a top-layer panel without lying
        inside it (text running over a panel's edge). Clipped text is judged
        by what its clip lets through."""
        blits, infos, panels = self.top_layer()
        out = []
        for (r, t), info in zip(blits, infos):
            vis = info['ink'].clip(info['clip'])
            if vis.w <= 0 or vis.h <= 0:
                continue
            hit = [p for p, _ in panels if p.colliderect(vis)]
            if hit and not any(p.contains(vis) for p in hit):
                out.append((vis, t, hit[-1]))
        return out

    def text_in_no_panel(self) -> list[tuple[pygame.Rect, str]]:
        """On a MODAL screen (a full-window overlay was drawn and at least
        one panel sits on top of it): top-layer text whose ink touches no
        top-layer panel at all -- text pushed wholly below or beside the
        panel it belongs to (the usual failure of a footer hint at the
        minimum window). ``text_outside_panels`` only sees text that
        overlaps a panel edge."""
        if not self.overlays:
            return []
        blits, infos, panels = self.top_layer()
        if not panels:
            return []
        out = []
        for (r, t), info in zip(blits, infos):
            vis = info['ink'].clip(info['clip'])
            if vis.w <= 0 or vis.h <= 0:
                continue
            if not any(p.colliderect(vis) for p, _ in panels):
                out.append((vis, t))
        return out

    def blit(self, source, dest, area=None, special_flags=0):
        self._note(source, dest, area)
        return super().blit(source, dest, area, special_flags)

    def blits(self, blit_sequence, doreturn=True):
        out = []
        for item in blit_sequence:
            out.append(self.blit(*item))
        return out if doreturn else None

    def text_outside(self) -> list[tuple[pygame.Rect, str]]:
        win = self.get_rect()
        return [(r, t) for r, t in self.text_blits
                if r.w > 0 and r.h > 0 and not win.contains(r)]


def _panel_spy(real):
    """Wrap a panel-drawing helper so a TracingSurface records the panel."""
    def spy(surf, rect, *a, **k):
        if isinstance(surf, TracingSurface):
            surf.panels.append((pygame.Rect(rect), len(surf.text_blits)))
        return real(surf, rect, *a, **k)
    spy.__wrapped__ = real
    return spy


# A box drawn as an OUTLINED ``pygame.draw.rect`` at least this big counts as
# a panel for the layout check: the hand-drawn prayer / boon / intercession
# boxes, ``_ui_subpanel``, the decision menu's CHOICES / DETAIL panes and
# rows, answer cards. Smaller outlines (key badges, chips, bar frames) and
# filled rects (backgrounds, bars, highlights) are not panels.
BOX_MIN_W, BOX_MIN_H = 120, 40


def _rect_spy(real):
    """Wrap pygame.draw.rect so an outlined box drawn on a TracingSurface
    is recorded as a panel (``TracingSurface.boxes`` too, for reports)."""
    def spy(surface, color, rect, width=0, *a, **k):
        if isinstance(surface, TracingSurface) and width > 0:
            try:
                r = pygame.Rect(rect)
            except (TypeError, ValueError):
                r = None
            if r is not None and r.w >= BOX_MIN_W and r.h >= BOX_MIN_H:
                surface.panels.append((r, len(surface.text_blits)))
        return real(surface, color, rect, width, *a, **k)
    spy.__wrapped__ = real
    return spy


# Menu icons drawn as a letter glyph (no sprite resolved) since the last
# reset: render_scene clears it per screen.
GLYPH_ICONS: list = []


# ---------------------------------------------------------------------------
# Determinism + sandbox
# ---------------------------------------------------------------------------

class _SeedSource:
    master = random.Random(SEED)


_RealRandom = random.Random


class DetRandom(_RealRandom):
    """random.Random whose no-argument construction is seeded from a fixed
    sequence instead of os.urandom."""

    def __init__(self, x=None):
        if x is None:
            x = _SeedSource.master.getrandbits(64)
        super().__init__(x)


def reseed(seed: int = SEED) -> None:
    random.seed(seed)
    _SeedSource.master = _RealRandom(seed ^ 0x5EED)


class FakeClock:
    """Stands in for pygame.time.Clock in the welcome / study loops."""

    def __init__(self, ms: int = FAKE_FRAME_MS):
        self.ms = ms

    def tick(self, *_a, **_k):
        return self.ms

    def get_fps(self):
        return 60.0


class _FrameDone(Exception):
    """Raised from the patched display.flip to stop a run() loop after one frame."""


_HIGHSCORE_FIXTURE = [
    # A run's honour (the Loremaster title, monster families) beside the
    # name, so the score tables are measured with it.
    {'name': 'Hypatia', 'score': 184_220, 'grade': 'A', 'level': 100, 'victory': True,
     'date': '2026-09-30', 'title': 'Loremaster'},
    {'name': 'Boethius', 'score': 92_400, 'grade': 'B', 'level': 61, 'victory': False,
     'date': '2026-09-21'},
    {'name': 'Anselm', 'score': 51_015, 'grade': 'B', 'level': 44, 'victory': False,
     'date': '2026-09-12'},
    {'name': 'Heloise', 'score': 23_870, 'grade': 'C', 'level': 27, 'victory': False,
     'date': '2026-08-30'},
    {'name': 'Alcuin', 'score': 8_410, 'grade': 'D', 'level': 12, 'victory': False,
     'date': '2026-08-14'},
    {'name': 'Bede', 'score': 1_960, 'grade': 'F', 'level': 4, 'victory': False,
     'date': '2026-08-02'},
]


_SANDBOX: Path | None = None


def reset_sandbox() -> None:
    """Put the sandbox back to its fixed starting contents. Called before
    every screen: an ending writes a high score, a quiz writes the
    cross-game question history, and neither may leak into the next shot."""
    tmp = _SANDBOX
    for sub in ('saves', 'quiz_history', 'bones', 'logs'):
        d = tmp / sub
        d.mkdir(exist_ok=True)
        for f in d.rglob('*'):
            if f.is_file():
                try:
                    f.unlink()
                except OSError:
                    # The game log and main.py's faulthandler.log stay open.
                    if f.suffix != '.log':
                        raise
    (tmp / 'highscores.json').write_text(json.dumps(_HIGHSCORE_FIXTURE), encoding='utf-8')
    for f in ('settings.json',):
        try:
            (tmp / f).unlink()
        except FileNotFoundError:
            pass


@contextlib.contextmanager
def harness(trace: bool = True):
    """Patch module globals for a deterministic, sandboxed capture; restore
    everything on exit. Game code is not modified.

    ``trace=False`` leaves pygame's Font class alone (no text tracing), which
    is what the frame-time measurement wants: the game's real fonts drawing
    onto the real display surface."""
    pygame.init()
    tmp = Path(tempfile.mkdtemp(prefix='pq_capture_'))
    saves = tmp / 'saves'
    score_file = tmp / 'highscores.json'
    global _SANDBOX
    _SANDBOX = tmp
    reset_sandbox()

    import paths
    import fantasy_ui
    import quiz_engine
    import highscore_system
    import save_system
    import bones
    import game_log
    import sound_system

    restore: list[tuple[object, str, object]] = []

    def patch(obj, attr, value):
        restore.append((obj, attr, getattr(obj, attr)))
        setattr(obj, attr, value)

    import ui_theme
    import layout
    saved_kit = ui_theme.save_state()
    saved_layout = layout.snapshot()      # window size + UI scale
    _disp = pygame.display.get_surface() if pygame.display.get_init() else None
    saved_display = _disp.get_size() if _disp is not None else None
    saved_env = {k: os.environ.get(k) for k in ('PQ_NO_BONES',)}
    os.environ['PQ_NO_BONES'] = '1'
    # Every font cache fantasy_ui keeps: the logical one, the fixed-pixel one,
    # and the by-pixel one a UI-scale change refills the logical one from.
    # All three are emptied for the capture and put back after: a font made
    # earlier in the process (a test that resized the window) is a plain
    # Font, not a TracingFont, so at that scale every text blit went
    # unrecorded (CI's single-process run, 3.5.0: the Journal at 1093x614
    # recorded no text at all).
    _FONT_CACHES = ('_font_cache', '_font_px', '_fonts_by_px')
    saved_font_caches = {n: dict(getattr(fantasy_ui, n)) for n in _FONT_CACHES
                         if hasattr(fantasy_ui, n)}
    try:
        patch(paths, 'save_dir', lambda: str(saves))
        patch(save_system, 'save_dir', lambda: str(saves))
        patch(bones, '_bones_dir', lambda: str(tmp / 'bones'))
        patch(quiz_engine, '_HISTORY_DIR_OVERRIDE', str(tmp / 'quiz_history'))
        patch(highscore_system, '_SCORE_FILE', str(score_file))
        patch(game_log, '_LOG_DIR', str(tmp / 'logs'))
        if hasattr(sound_system, '_settings_path'):
            patch(sound_system, '_settings_path', lambda: str(tmp / 'settings.json'))
        patch(random, 'Random', DetRandom)
        # The floor builders take their stream from own_stream (seeded from
        # the shared stream in the game): here it comes from the harness's
        # sequence, as a bare random.Random() does, so every capture keeps
        # the floor it was drawn on.
        import random_streams
        patch(random_streams, 'own_stream', DetRandom)
        patch(pygame.time, 'get_ticks', lambda: FROZEN_TICKS_MS)
        # The Seeker scenes set a fixed code key (stable Reward Codes); it is
        # put back on exit like everything else here.
        import seeker_codes
        patch(seeker_codes, '_KEYS_OVERRIDE', seeker_codes._KEYS_OVERRIDE)
        if trace:
            patch(pygame.font, 'Font', TracingFont)
            patch(pygame.sysfont, 'Font', TracingFont)
            import game_render
            import welcome_screen
            for mod in (fantasy_ui, game_render, welcome_screen):
                for fn in ('draw_dark_panel', 'draw_panel'):
                    if hasattr(mod, fn):
                        patch(mod, fn, _panel_spy(getattr(mod, fn)))
            patch(pygame.draw, 'rect', _rect_spy(pygame.draw.rect))
            # Item art is the item: count every menu icon drawn as a letter
            # glyph because no sprite resolved (tests/test_ui_gates.py).
            real_icon = game_render.RenderMixin._draw_menu_icon

            def icon_spy(self_, item, x, y, _real=real_icon):
                if self_._get_menu_sprite(getattr(item, 'id', '')) is None:
                    GLYPH_ICONS.append(getattr(item, 'id', '?'))
                return _real(self_, item, x, y)
            patch(game_render.RenderMixin, '_draw_menu_icon', icon_spy)
        for n in saved_font_caches:
            getattr(fantasy_ui, n).clear()
        # As main() does right after creating the window: load the UI art
        # kit (assets/ui/) once, up front. The caller's kit and window size
        # are put back on exit, so a test that runs after the harness draws
        # with whatever kit it had before (GROUNDWORK_REVIEW 9).
        pygame.display.set_mode(default_size())
        ui_theme.load()
        yield tmp
    finally:
        layout.restore(saved_layout)
        ui_theme.restore_state(saved_kit)
        if saved_display is not None:
            try:
                pygame.display.set_mode(saved_display)
            except pygame.error:
                pass
        for obj, attr, old in reversed(restore):
            setattr(obj, attr, old)
        for n, saved in saved_font_caches.items():
            getattr(fantasy_ui, n).clear()
            getattr(fantasy_ui, n).update(saved)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def make_screen(size, trace: bool = True):
    """The surface the game draws on. Traced: a TracingSurface (records text
    blits). Untraced: the real display surface, as in play."""
    display = pygame.display.set_mode(size)
    import layout
    layout.update(*size)
    if not trace:
        display.fill((0, 0, 0))
        return display
    surf = TracingSurface(size)
    surf.fill((0, 0, 0))
    return surf


# ---------------------------------------------------------------------------
# Input helpers (the game's real input path)
# ---------------------------------------------------------------------------

def key_event(key, unicode='', mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=key, unicode=unicode, mod=mod,
                              scancode=0)


def press(g, key, unicode=''):
    """One key press through Game.handle_event."""
    g.handle_event(key_event(key, unicode))


def type_text(g, text):
    for ch in text:
        press(g, pygame.key.key_code(ch) if ch.isalnum() else 0, ch)


def _correct_slot(qe) -> int | None:
    """Displayed position (0-3) of the right answer to the current question."""
    q = qe.current_question
    if not q:
        return None
    choices = q.get('choices', [])
    want = str(q.get('answer', '')).strip()
    order = qe.confused_order if (qe.confused_order and
                                  len(qe.confused_order) == len(choices)) else range(len(choices))
    for pos, actual in enumerate(order):
        if str(choices[actual]).strip() == want:
            return pos
    return None


_NUM_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)


def answer(g, correct: bool):
    """Answer the quiz question on screen with a real number-key press."""
    from quiz_engine import QuizState
    qe = g.quiz_engine
    assert qe.state == QuizState.ASKING, f"quiz not asking (state={qe.state})"
    slot = _correct_slot(qe)
    if not correct:
        n = len(qe.current_question.get('choices', []))
        slot = next(i for i in range(n) if i != slot)
    press(g, _NUM_KEYS[slot])


def settle_quiz(g, max_steps=40):
    """Let a quiz's result flash run out (Game.update with a fixed dt) until
    it is asking again or has finished."""
    from quiz_engine import QuizState
    for _ in range(max_steps):
        if g.quiz_engine.state != QuizState.RESULT:
            return
        if getattr(g.quiz_engine, '_result_hold', False):
            # An untimed wrong answer waits on its lesson line for a key.
            g.quiz_engine._result_hold_until = 0.0
            g.quiz_engine.release_result_hold()
        g.update(0.25)


def play_quiz(g, pattern: str):
    """Answer a sequence: 'c' = correct, 'w' = wrong, settling between."""
    from quiz_engine import QuizState
    for ch in pattern:
        if g.quiz_engine.state != QuizState.ASKING:
            break
        answer(g, ch == 'c')
        settle_quiz(g)


# ---------------------------------------------------------------------------
# The representative game
# ---------------------------------------------------------------------------

def _monster_defs() -> dict:
    from paths import data_path
    with open(data_path('data', 'monsters.json'), encoding='utf-8') as f:
        return json.load(f)


def _free_tiles_near(g, radius_min=1, radius_max=3):
    from geom import all_occupied_tiles
    occ = all_occupied_tiles(g.monsters)
    occ.add((g.player.x, g.player.y))
    occ |= {(p.x, p.y) for p in g.pets}
    occ |= {(i.x, i.y) for i in g.ground_items if hasattr(i, 'x')}
    px, py = g.player.x, g.player.y
    out = []
    for r in range(radius_min, radius_max + 1):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if max(abs(dx), abs(dy)) != r:
                    continue
                x, y = px + dx, py + dy
                if (x, y) not in occ and g.dungeon.is_walkable(x, y):
                    out.append((x, y))
    return out


def _stock_inventory(g):
    from items import (load_items, Corpse, pick_random_weapon_for_floor,
                       pick_random_armor_for_floor, pick_random_shield_for_floor)
    p = g.player
    rng = random.Random(SEED)
    stock = []
    for cls, n in (('potion', 3), ('scroll', 3), ('wand', 2), ('spellbook', 2),
                   ('food', 3), ('accessory', 3), ('ammo', 1), ('ingredient', 3)):
        try:
            stock += load_items(cls)[:n]
        except Exception:
            pass
    for maker in (pick_random_weapon_for_floor, pick_random_shield_for_floor):
        item = maker(5, rng)
        if item is not None:
            stock.append(item)
    for floor, slot in ((5, 'body'), (5, 'head'), (30, 'body')):
        try:
            armor = pick_random_armor_for_floor(floor, rng, slot=slot)
        except Exception:
            armor = None
        if armor is not None:
            stock.append(armor)
    for it in stock:
        inst = copy.copy(it)
        if hasattr(g, 'apply_appearance'):
            try:
                g.apply_appearance(inst)
            except Exception:
                pass
        p.inventory.append(inst)
    # A stack, so "drop how many?" has something to ask about.
    for it in p.inventory:
        if getattr(it, 'item_class', '') in ('potion', 'food', 'ammo'):
            it.count = max(getattr(it, 'count', 1), 3)
            break
    # Wear the kit: the same two calls an equip quiz's success makes.
    from items import Weapon, Armor, Shield, Accessory
    worn = []
    for kind in (Weapon, Shield, Accessory):
        it = next((i for i in p.inventory if isinstance(i, kind)), None)
        if it is not None:
            worn.append(it)
    armors = [i for i in p.inventory if isinstance(i, Armor)]
    worn += armors[:-1]          # keep the last (heaviest, floor-30) in the pack
    for it in worn:
        try:
            p._apply_equip(it)
            p.remove_from_inventory(it)
        except Exception:
            pass
    corpse = Corpse('giant rat', 'giant_rat', p.x, p.y)
    p.inventory.append(corpse)
    g._capture_corpse = corpse


def _add_pet(g):
    from pet_system import Pet
    spots = _free_tiles_near(g, 1, 2)
    if not spots:
        return None
    x, y = spots[-1]
    pet = Pet('electric', x, y)
    pet.nickname = 'Sparky'
    # A companion that has evolved once (Voltpaw), so it has a special.
    for _ in range(2000):
        if pet.stage >= 1:
            break
        pet.gain_xp(25)
    g.pets.append(pet)
    return pet


def _add_monster(g, kind_pref=('goblin', 'kobold', 'giant_rat', 'jackal')):
    from monster import Monster
    defs = _monster_defs()
    kind = next((k for k in kind_pref if k in defs), next(iter(defs)))
    spots = _free_tiles_near(g, 2, 3)
    if not spots:
        return None
    x, y = spots[0]
    m = Monster({**defs[kind], 'id': kind}, x, y)
    g.monsters.append(m)
    return m


def _quiz_history(g):
    """Give the run a real answer history: questions drawn and answered by the
    real QuizEngine, recorded by the game's own on_answer hook (missed-question
    list, per-subject stats for Discoveries / study journal)."""
    qe = g.quiz_engine
    for subject, pattern in (('history', 'cw'), ('geography', 'wc'),
                             ('science', 'cwc'), ('philosophy', 'w'),
                             ('math', 'ccw')):
        qe.start_quiz(mode='threshold', subject=subject, tier=2,
                      callback=lambda _r: None, threshold=len(pattern),
                      total_qs=len(pattern), timed=False)
        for ch in pattern:
            from quiz_engine import QuizState
            if qe.state != QuizState.ASKING:
                break
            q = qe.current_question
            right = str(q.get('answer', ''))
            wrong = next(c for c in q.get('choices', []) if str(c).strip() != right.strip())
            qe.answer(right if ch == 'c' else wrong)
            qe.update(10.0)
        if qe.state != QuizState.COMPLETE:
            qe._end(success=False)


def _explore_around(g, steps=45):
    """Mid-floor, not first-step: mark as explored every walkable tile within
    `steps` moves of the hero, plus the walls touching them -- the set that
    walking those corridors would have added to dungeon.explored."""
    from collections import deque
    d = g.dungeon
    start = (g.player.x, g.player.y)
    seen = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if seen[(x, y)] >= steps:
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and 0 <= n[0] < d.width and 0 <= n[1] < d.height \
                    and d.is_walkable(*n):
                seen[n] = seen[(x, y)] + 1
                q.append(n)
    for (x, y) in seen:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if 0 <= nx < d.width and 0 <= ny < d.height:
                    d.explored.add((nx, ny))


_LOG_LINES = [
    ("You descend into the Labyrinth of Echoes.", 'info'),
    ("You hear the clatter of claws on stone.", 'warning'),
    ("You strike the goblin! (x3 chain) It staggers.", 'success'),
    ("The goblin hits you for 4 damage.", 'danger'),
    ("You find 37 gold pieces.", 'loot'),
    ("Sparky crackles and bites the goblin.", 'info'),
    ("You feel quick on your feet.", 'success'),
    ("You feel sick. The wound burns with poison.", 'danger'),
    ("You read the scroll. The words rearrange themselves.", 'info'),
    ("A cold draught blows from the stairs below.", 'warning'),
]


def build_game(screen, size):
    """A fresh, fully deterministic mid-game Game on `screen`."""
    import items
    import layout
    from main import Game
    import game_states as S
    reseed()
    layout.update(*size)
    items.bind_unique_registry(set())
    g = Game(screen, player_name=PLAYER_NAME)
    g.on_resize(*size)
    # on_resize arms a short quiz-clock grace (a player's resize must not
    # cost quiz seconds). This resize is setup, not play: scenes that advance
    # the clock with g.update() must see real time.
    g._resize_grace = 0
    p = g.player
    _stock_inventory(g)
    try:
        from spells import LEARNABLE_SPELLS
        for sid in list(LEARNABLE_SPELLS)[:3]:
            p.known_spells[sid] = LEARNABLE_SPELLS[sid]['mp_cost']
    except Exception:
        pass
    g.player_gold = 1_234
    # Earned traits: one passive and three active powers, initialised the
    # way QuirkSystem._award_power initialises them (minus the popup).
    from quirk_system import _ACTIVE_POWER_DEFS
    p.unlocked_quirks = set(getattr(p, 'unlocked_quirks', set()) or set())
    p.power_uses = dict(getattr(p, 'power_uses', {}) or {})
    p.power_cooldowns = dict(getattr(p, 'power_cooldowns', {}) or {})
    for qid in ('odin', 'metabolic', 'zeus_bolt', 'phoenix_rising'):
        p.unlocked_quirks.add(qid)
        pdef = _ACTIVE_POWER_DEFS.get(qid, {})
        if pdef.get('uses', 0) > 0:
            p.power_uses[qid] = pdef['uses']
        if pdef.get('cooldown', 0) > 0:
            p.power_cooldowns[qid] = 0
    g.turn_count = 412
    for name, dur in (('hasted', 40), ('poisoned', 12), ('see_invisible', 200),
                      ('empowered', 5)):
        p.add_effect(name, dur)
    _add_pet(g)
    g._capture_monster = _add_monster(g)
    _quiz_history(g)
    for text, kind in _LOG_LINES:
        g.add_message(text, kind)
    _explore_around(g, steps=45)
    g._refresh_fov()
    # The game opens on the dungeon-entrance story popup; dismiss it the way
    # the player does (Escape returns to popup_next_state).
    if g.state == S.STATE_STORY_POPUP:
        press(g, pygame.K_ESCAPE)
    return g


# ---------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------

@dataclass
class Scene:
    name: str
    group: str
    reach: str
    setup: object                  # callable
    kind: str = 'game'             # 'game' | 'welcome' | 'study'
    expect_state: str | None = None
    notes: str = ''
    key: bool = False              # part of the fast key-screen test


SCENES: list[Scene] = []


def scene(name, group, reach, *, kind='game', expect=None, notes='', key=False):
    def deco(fn):
        SCENES.append(Scene(name, group, reach, _then_popups(fn), kind, expect, notes, key))
        return fn
    return deco


def _then_popups(fn):
    """A scene's setup, then any popup it raised from play opened, as the game
    opens it once play is calm (game_popups.PopupMixin queues the popups from
    play: a boss's story popup, a family tier, a trait, an achievement). The
    capture shows the screen the player sees, not the calm-play wait."""
    import functools

    @functools.wraps(fn)
    def setup(g, *a, **k):
        out = fn(g, *a, **k)
        waiting = getattr(g, '_popups_waiting', None)
        if callable(waiting) and waiting():
            import game_states as S
            # (After a study the game shows the lore page first and opens the
            # family popup once it is closed; the capture shows the popup.)
            if g.state in (S.STATE_PLAYER, S.STATE_LORE):
                g._open_next_popup(g.state)
        return out
    return setup


def _S():
    import game_states as S
    return S


# -- Welcome / title ---------------------------------------------------------

def run_welcome_frame(screen, keys=(), notice=None, save_for=None):
    """Drive the REAL WelcomeScreen.run loop for one frame: post key events,
    let it handle them, and stop at its first display.flip()."""
    import layout
    from welcome_screen import WelcomeScreen
    if save_for:
        from save_system import _save_path
        Path(_save_path(save_for)).write_bytes(b'capture-fixture')
    w = WelcomeScreen(screen, layout.VERSION, notice=notice)
    _post_keys(keys)
    _run_one_frame(lambda: w.run(FakeClock()))
    return w


def _post_keys(keys):
    pygame.event.clear()
    for k in keys:
        if isinstance(k, str):
            code = pygame.key.key_code(k) if len(k) == 1 and k.isalnum() else 0
            pygame.event.post(key_event(code, k))
        else:
            pygame.event.post(key_event(k))


def _run_one_frame(fn):
    real_flip = pygame.display.flip

    def flip(*_a, **_k):
        raise _FrameDone

    pygame.display.flip = flip
    try:
        fn()
    except _FrameDone:
        pass
    else:
        raise RuntimeError("loop returned before drawing a frame")
    finally:
        pygame.display.flip = real_flip


@scene('title_welcome', 'Title', 'Launch the game: the welcome screen (high-score fixture loaded).',
       kind='welcome', key=True)
def _(screen):
    return run_welcome_frame(screen)


@scene('title_name_typed', 'Title', 'Welcome screen, type a name.', kind='welcome')
def _(screen):
    return run_welcome_frame(screen, keys=list(PLAYER_NAME))


@scene('title_secret_build', 'Title', 'Welcome screen, type a secret-build name (Corwin) -- badge appears.',
       kind='welcome')
def _(screen):
    return run_welcome_frame(screen, keys=list('Corwin'))


@scene('title_save_found', 'Title', 'Welcome screen, type the name of a hero with a saved journey.',
       kind='welcome')
def _(screen):
    return run_welcome_frame(screen, keys=list(PLAYER_NAME), save_for=PLAYER_NAME)


@scene('title_load_notice', 'Title', 'Welcome screen after a save failed to load (one-shot notice).',
       kind='welcome')
def _(screen):
    return run_welcome_frame(screen, notice=("That saved journey could not be restored. It has "
                                      "been kept as save_hero.pkl.unreadable-20261016-120000 "
                                      "and was not overwritten."))


@scene('title_alltime_scores', 'Title', 'Welcome screen, F2: all-time top 100.', kind='welcome')
def _(screen):
    return run_welcome_frame(screen, keys=[pygame.K_F2])


@scene('title_god_prompt', 'Title', "Welcome screen, type 'god' + Enter: \"Did you mean, 'Dad'?\"",
       kind='welcome')
def _(screen):
    return run_welcome_frame(screen, keys=list('god') + [pygame.K_RETURN])


# -- Study mode (from the title, F3) -----------------------------------------

def run_study_frame(screen, keys):
    from study_mode import StudyMode
    s = StudyMode(screen)
    _post_keys(keys)
    _run_one_frame(lambda: s.run(FakeClock()))
    return s


@scene('study_subjects', 'Study mode', 'Title, F3: study mode subject picker.', kind='study')
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN])


@scene('study_how', 'Study mode', 'Study mode: pick History -> By Difficulty or By Topic.', kind='study')
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_DOWN])


@scene('study_tiers', 'Study mode', 'Study mode: History, By Difficulty -> tier picker.', kind='study')
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN,
                                    pygame.K_DOWN])


@scene('study_question', 'Study mode', 'Study mode: History, Tier 2, Enter -> a question.',
       kind='study', key=True)
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN,
                                    pygame.K_DOWN, pygame.K_RETURN])


@scene('study_topics', 'Study mode', 'Study mode: History, By Topic -> the topic list.', kind='study')
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_DOWN,
                                    pygame.K_RETURN, pygame.K_PAGEDOWN])


@scene('study_card', 'Study mode', 'Study mode: By Topic, Enter -> the topic card.', kind='study')
def _(screen):
    return run_study_frame(screen, [pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_DOWN,
                                    pygame.K_RETURN, pygame.K_PAGEDOWN, pygame.K_RETURN])


def _study_answer_frame(screen, correct):
    from study_mode import StudyMode
    s = StudyMode(screen)
    _post_keys([pygame.K_DOWN, pygame.K_DOWN, pygame.K_RETURN, pygame.K_RETURN,
                pygame.K_DOWN, pygame.K_RETURN])
    _run_one_frame(lambda: s.run(FakeClock()))
    q = s._questions[s._idx]
    choices = q.get('choices', [])
    want = str(q.get('answer', '')).strip()
    right = next(i for i, c in enumerate(choices) if str(c).strip() == want)
    pick = right if correct else (right + 1) % len(choices)
    _post_keys([(pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)[pick]])
    _run_one_frame(lambda: s.run(FakeClock()))
    return s


@scene('study_result_correct', 'Study mode', 'Study mode: answer a question correctly.', kind='study')
def _(screen):
    return _study_answer_frame(screen, True)


@scene('study_result_wrong', 'Study mode', 'Study mode: answer a question wrongly (shows the answer + context).',
       kind='study')
def _(screen):
    return _study_answer_frame(screen, False)


# -- The Seeker profile and its achievements (src/seeker_screen.py) ------------
# Each scene writes its own profile through seeker_profile's API (the sandbox
# is wiped before every scene), sealed with a fixed test key so the Reward
# Codes on screen are the same every run.

SEEKER_NAME = 'Robyn'
_SEEKER_KEYS = {'label': 'pq1', 'keys': {'pq1': bytes(range(101, 133))}}


def _seeker_fixture(name=SEEKER_NAME, *, others=(), events=('duck_worn', 'tier_cleared', 'aim_high'),
                    unseen=('questions_100', 'duck_worn'), skip=()):
    """A Seeker part way into the game: lifetime counters, everything those
    counters earn, a few events won, two unlocks not yet seen ("New"). Made
    the active Seeker; ``others`` are more Seekers on this computer."""
    import achievements
    import seeker_codes
    import seeker_profile
    seeker_codes._KEYS_OVERRIDE = _SEEKER_KEYS
    for other in others:
        seeker_profile.set_active(other)
    doc = seeker_profile.new_doc(name)
    doc['created'] = '2026-10-01'
    doc['stats'].update({'questions_answered': 370, 'cards_opened': 112, 'kills': 412,
                         'damage_dealt': 18_450, 'floors_explored': 9, 'traps': 6, 'falls': 3,
                         'journeys': 7, 'right_math': 140, 'right_geography': 120,
                         'right_history': 101, 'right_animal': 88, 'study_answers': 40})
    doc['best'].update({'right_streak': 31, 'biggest_blow': 312, 'deepest_floor': 17})
    doc['sets']['secret_builds'] = ['corwin', 'fianna']
    book = achievements.load()
    owed = book.settled(seeker_profile.Profile(name, doc))
    heroes = ('Fianna', 'Corwin')
    won = [a for a in list(events) + owed if a not in skip]
    for i, aid in enumerate(won):
        doc['unlocked'][aid] = {'at': f'2026-10-{10 + i % 15:02d}T19:{10 + i:02d}',
                                'version': '3.3.0',
                                'hero': '' if aid == 'aim_high' else heroes[i % 2]}
    doc['seen'] = sorted(a for a in won if a not in unseen)
    seeker_profile.write(seeker_profile.profile_path(name), doc)
    seeker_profile.set_active(name)


def run_seeker_frame(screen, keys=()):
    """Drive the REAL SeekerScreen.run loop for one frame."""
    from seeker_screen import SeekerScreen
    s = SeekerScreen(screen)
    _post_keys(keys)
    _run_one_frame(lambda: s.run(FakeClock()))
    return s


def _seeker_in_game(g):
    """The run's Seeker, as game_seeker._seeker_init opens it (without the
    run_start event, which would count a journey)."""
    import achievements
    import seeker_profile
    import seeker_session
    _seeker_fixture()
    g._seeker = seeker_session.Session(seeker_profile.load(SEEKER_NAME),
                                       run=achievements.RunTally(getattr(g, '_seeker_run', None)),
                                       hero=g.player_name)
    return g._seeker


@scene('seeker_gallery', 'Seeker', 'Title, F4: the Seeker Profile, Scholar badges; a won badge '
       'chosen (date, hero, Reward Code, "New").', kind='seeker', key=True)
def _(screen):
    _seeker_fixture()
    return run_seeker_frame(screen)


@scene('seeker_detail', 'Seeker', 'Seeker Profile, Tab twice to Depths, Right: a locked ladder '
       'tier (hint, tier pips, progress bar).', kind='seeker')
def _(screen):
    _seeker_fixture()
    return run_seeker_frame(screen, [pygame.K_TAB, pygame.K_TAB, pygame.K_RIGHT])


@scene('seeker_name_entry', 'Seeker', 'Seeker Profile, F4: "Who Is Playing?", a name being typed, '
       'three Seekers listed.', kind='seeker')
def _(screen):
    _seeker_fixture(others=('Fianna', 'Corwin'))
    return run_seeker_frame(screen, [pygame.K_F4, 'F', 'i'])


@scene('seeker_name_first', 'Seeker', 'Title, F4 with no Seeker chosen yet: "Who Is Playing?" '
       'straight away.', kind='seeker')
def _(screen):
    import seeker_codes
    seeker_codes._KEYS_OVERRIDE = _SEEKER_KEYS
    return run_seeker_frame(screen)


@scene('title_seeker_active', 'Title', 'Welcome screen with a Seeker chosen: the Seeker card '
       '(name, achievements won).', kind='welcome')
def _(screen):
    _seeker_fixture()
    return run_welcome_frame(screen)


@scene('title_seeker_none', 'Title', 'Welcome screen with no Seeker chosen: "No Seeker chosen", '
       'F4 to choose.', kind='welcome')
def _(screen):
    return run_welcome_frame(screen)


@scene('title_achievement_card', 'Title', 'Welcome screen, the Konami code: the Achievement '
       'Unlocked card over the title.', kind='welcome')
def _(screen):
    _seeker_fixture()
    return run_welcome_frame(screen, keys=[pygame.K_UP, pygame.K_UP, pygame.K_DOWN, pygame.K_DOWN,
                                           pygame.K_LEFT, pygame.K_RIGHT, pygame.K_LEFT,
                                           pygame.K_RIGHT, 'b', 'a'])


@scene('menu_encyclopedia_achievements', 'Menus',
       'B, n: the Achievements tab (Scholar), a won entry: badge, date and hero, Reward Code.',
       expect='encyclopedia')
def _(g):
    _seeker_in_game(g)
    press(g, pygame.K_b)
    press(g, pygame.K_n, 'n')


@scene('menu_encyclopedia_achievements_none', 'Menus',
       'B, n with no Seeker chosen: one line on choosing one on the title (F4).',
       expect='encyclopedia')
def _(g):
    g._seeker = None
    press(g, pygame.K_b)
    press(g, pygame.K_n, 'n')


@scene('popup_achievement_unlocked', 'Popups', 'Win an achievement (the Konami code is one): '
       'ACHIEVEMENT UNLOCKED with its badge and Reward Code.', expect='story_popup')
def _(g):
    _seeker_in_game(g)
    g._show_achievement_popup(['thirty_lives'])


@scene('popup_achievement_several', 'Popups', 'Three achievements won at once: one popup, three '
       'badges and codes (the longest name and text among them).', expect='story_popup')
def _(g):
    _seeker_in_game(g)
    g._show_achievement_popup(['questions_100', 'gleipnir', 'questions_100000'])


# -- Main play view ------------------------------------------------------------

@scene('play_main', 'Play', 'In a game: the map, left sidebar, right rail and message log.',
       expect='player', key=True)
def _(g):
    pass


@scene('play_hunting_in_sight', 'Play', 'A dish hunted from the cook menu (H) that needs '
       "goblin gristle, a goblin in view: the goblin's row under In Sight is gold.",
       expect='player')
def _(g):
    import kitchen
    from monster import Monster
    old = g._capture_monster
    m = Monster({**_monster_defs()['goblin'], 'id': 'goblin'}, old.x, old.y)
    m._aware = True
    g.monsters = [x for x in g.monsters if x is not old] + [m]
    g._capture_monster = m
    kitchen.hunted(g.player).add('dish_221')    # needs goblin gristle, and more
    g.visible.add((m.x, m.y))


@scene('play_zoom_medium', 'Play', 'In a game, Tab once: medium zoom.', expect='player')
def _(g):
    press(g, pygame.K_TAB)


@scene('play_zoom_close', 'Play', 'In a game, Tab twice: close-up zoom.', expect='player')
def _(g):
    press(g, pygame.K_TAB)
    press(g, pygame.K_TAB)


@scene('play_target_melee', 'Play', 'A: melee targeting cursor on the nearby monster.',
       expect='target')
def _(g):
    m = g._capture_monster
    # Melee targeting wants an adjacent foe: let it close in to the player.
    if m is not None:
        spots = [(x, y) for (x, y) in _free_tiles_near(g, 1, 1)]
        if spots:
            m.x, m.y = spots[0]
            g._refresh_fov()
    press(g, pygame.K_a)


@scene('play_target_observe', 'Play', 'O: observe cursor (look at a monster).', expect='target')
def _(g):
    press(g, pygame.K_o)


@scene('menu_bestiary_from_observe', 'Menus',
       'O, Enter on a creature the hero has studied: its Bestiary page opens in the Encyclopedia.',
       expect='encyclopedia')
def _(g):
    m = g._capture_monster
    g.player.known_monster_ids.add(m.kind)
    g.player.studied_monster_ids.add(m.kind)      # identified (MONSTER_FAMILIES ruling 1)
    g.visible.add((m.x, m.y))
    press(g, pygame.K_o)
    g.target_cursor_x, g.target_cursor_y = m.x, m.y
    press(g, pygame.K_RETURN)


# -- Monster family knowledge (src/family_lore.py) ---------------------------------

def _family_lore(g, fid='restless_dead', tier=3):
    """Study enough ordinary kinds of a family to stand at `tier` (and have
    seen a few more of its members), through the game's own sets."""
    import family_lore
    plain = [k for k in family_lore.members(fid)
             if k in _monster_defs() and not family_lore.is_keystone(k)]
    need = family_lore.thresholds(fid)[tier - 1]
    g.player.studied_monster_ids.update(plain[:need])
    g.player.known_monster_ids.update(plain[:need + 3])
    family_lore.mark_all_told(g.player)
    return plain


@scene('menu_bestiary_family_page', 'Menus',
       'B, Bestiary, Tab to Families, Enter on a family the hero knows to Lore: its page '
       '(tier, blurb, studied and seen, progress, the five tiers, members seen).',
       expect='encyclopedia')
def _(g):
    _family_lore(g, 'restless_dead', 3)
    _family_lore(g, 'vermin', 1)
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_TAB)
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e.get('_family') == 'restless_dead')
    press(g, pygame.K_RETURN)


@scene('menu_bestiary_short_page', 'Menus',
       'B, Bestiary, Enter on a kind only seen: the short page (art, family, not yet '
       'studied, progress).', expect='encyclopedia')
def _(g):
    g.player.known_monster_ids.add('giant_rat')
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e.get('_id') == 'giant_rat')
    press(g, pygame.K_RETURN)


@scene('menu_bestiary_known_rows', 'Menus',
       'B, Bestiary, Enter on a kind known by its page (a probe, a quest, the Book of '
       'Thoth): Weak to, Resists, Shrugs Off, Immune To (winning-build plan 3.1).',
       expect='encyclopedia')
def _(g):
    g.player.known_monster_ids.add('scarab_swarm')
    g.player.lore_known_monster_ids.add('scarab_swarm')
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e.get('_id') == 'scarab_swarm')
    press(g, pygame.K_RETURN)
    press(g, pygame.K_PAGEDOWN)          # the rows under the picture


@scene('menu_bestiary_known_status_rows', 'Menus',
       'B, Bestiary, Enter on a studied troll: the Weak to row (fire, acid) and the '
       'Falls Easily To row (confusion, fear of fire).',
       expect='encyclopedia')
def _(g):
    g.player.known_monster_ids.add('troll')
    g.player.studied_monster_ids.add('troll')
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e.get('_id') == 'troll')
    press(g, pygame.K_RETURN)
    press(g, pygame.K_PAGEDOWN)


@scene('menu_bestiary_family_line', 'Menus',
       'O, Enter on a creature never studied whose family is at tier 1: its full page, '
       'with "Family: ... (known by its family, not yet studied)".', expect='encyclopedia')
def _(g):
    plain = _family_lore(g, 'restless_dead', 1)
    m = g._capture_monster
    kind = next(k for k in plain if k not in g.player.studied_monster_ids)
    from monster import Monster
    nm = Monster({**_monster_defs()[kind], 'id': kind}, m.x, m.y)
    nm._aware = True
    g.monsters = [x for x in g.monsters if x is not m] + [nm]
    g._capture_monster = nm
    g.player.known_monster_ids.add(kind)
    g.visible.add((nm.x, nm.y))
    press(g, pygame.K_o)
    g.target_cursor_x, g.target_cursor_y = nm.x, nm.y
    press(g, pygame.K_RETURN)


def _bestiary_page(g, kind, pgdn=1):
    """B, Bestiary, Enter on a studied ``kind``, PgDn ``pgdn`` times."""
    g.player.known_monster_ids.add(kind)
    g.player.studied_monster_ids.add(kind)
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e.get('_id') == kind)
    press(g, pygame.K_RETURN)
    for _ in range(pgdn):
        press(g, pygame.K_PAGEDOWN)


@scene('menu_bestiary_banes', 'Menus',
       'B, Bestiary, Enter on a studied skeleton, PgDn: Weak To (Double Damage), the Bane '
       'Materials (eight metals), Resists (Half Damage), Both At Once (the 3.5.1 audit).',
       expect='encyclopedia')
def _(g):
    _bestiary_page(g, 'skeleton')


@scene('menu_bestiary_ward', 'Menus',
       'B, Bestiary, Enter on Abaddon studied, PgDn twice: the Ward and Regenerates rows.',
       expect='encyclopedia')
def _(g):
    _bestiary_page(g, 'abaddon_destroyer', 2)


@scene('lore_corpse_studied', 'Lore',
       'The body of a stirge swarm the hero killed, studied: Shrugs Off (Quarter Damage): '
       'Slash, Pierce among its rows (read from its kind: the body carries only a few).',
       expect='lore')
def _(g):
    from monster import Monster
    m = Monster({**_monster_defs()['stirge_swarm'], 'id': 'stirge_swarm'},
                g.player.x, g.player.y)
    corpse = g._make_corpse(m)
    g.player.studied_monster_ids.add('stirge_swarm')
    g.player.known_monster_ids.add('stirge_swarm')
    corpse.id_level = 5
    g.player.inventory.append(corpse)
    g._lore_subject = corpse
    g.state = _S().STATE_LORE


@scene('quiz_chain_strip_shrugs', 'Quiz',
       'Attack a studied stirge swarm with a sword, one right answer: the fight strip says '
       '"Shrugs Off (Quarter): Pierce / Slash".', expect='quiz')
def _(g):
    from monster import Monster
    old = g._capture_monster
    m = Monster({**_monster_defs()['stirge_swarm'], 'id': 'stirge_swarm'}, old.x, old.y)
    g.monsters = [x for x in g.monsters if x is not old] + [m]
    g._capture_monster = m
    g.player.studied_monster_ids.add('stirge_swarm')
    g.player.known_monster_ids.add('stirge_swarm')
    g._start_combat(m)
    play_quiz(g, 'c')


@scene('popup_family_tier', 'Popups',
       'A corpse study that reaches tier 3 of a family: the LORE OF ... popup over the lore page.',
       expect='story_popup')
def _(g):
    import family_lore
    plain = _family_lore(g, 'vermin', 2)
    g.state = _S().STATE_LORE
    g._lore_subject = g._capture_corpse
    need = family_lore.thresholds('vermin')[2]
    for k in plain:
        if family_lore.score(g.player, 'vermin') >= need:
            break
        g._family_study(k)


@scene('popup_family_several', 'Popups',
       'One study of a legend (Medusa counts two kinds) crosses two tiers of the gorgons and '
       'completes the Hero\'s Road: three pieces of news in one popup over the lore page.',
       expect='story_popup')
def _(g):
    import family_lore
    _family_lore(g, 'legend', 3)
    _family_lore(g, 'giants', 3)
    _family_lore(g, 'gorgons', 2)
    g.state = _S().STATE_LORE
    g._lore_subject = g._capture_corpse
    g._family_study('medusa_gorgon')
    assert family_lore.tier(g.player, 'gorgons') == 4
    assert family_lore.circle_complete(g.player, 'heroes_road')


@scene('menu_charsheet_monster_lore', 'Menus',
       '@ with several families learned: the Monster Lore block, "+N more".',
       expect='character_sheet')
def _(g):
    _family_lore(g, 'restless_dead', 3)
    _family_lore(g, 'vermin', 4)
    _family_lore(g, 'goblinkin', 2)
    _family_lore(g, 'serpents', 1)
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))


@scene('play_death_chase', 'Play', 'Ascending with the Stone, Death pursues: red vignette on the map.',
       expect='player', notes='The real _trigger_death_pursuit(), then Death placed two tiles away '
                              '(the L100 Stone climb is not reachable from floor 1).')
def _(g):
    # The game's own trigger (it used to set only ``death_pursues``: with no
    # DeathMonster the vignette never drew and the shot equalled play_main).
    g._trigger_death_pursuit()
    dm = g.death_monster
    x, y = _free_tiles_near(g, 2, 2)[0]
    dm.x, dm.y = x, y
    dm.alive = True
    dm._arrive_in = 0
    g._refresh_fov()


@scene('play_debug_overlay', 'Play', 'F2 with PQ_QA_MODE set: developer debug overlay.',
       expect='player', notes='Developer-only.')
def _(g):
    os.environ['PQ_QA_MODE'] = '1'
    try:
        press(g, pygame.K_F2)
    finally:
        os.environ.pop('PQ_QA_MODE', None)


# -- Popups ---------------------------------------------------------------------

@scene('popup_story_entrance', 'Popups', 'New game: the dungeon-entrance story popup.',
       expect='story_popup', key=True)
def _(g):
    g._show_story_popup('dungeon_entrance')


@scene('popup_story_boss', 'Popups', 'Kill a gate boss (Fafnir): boss story popup.', expect='story_popup')
def _(g):
    g._show_story_popup('boss_fafnir')


@scene('popup_story_exit_stone', 'Popups', 'Leave the dungeon with the Stone: ending story popup.',
       expect='story_popup')
def _(g):
    g._show_story_popup('exit_with_stone', _S().STATE_VICTORY)


@scene('popup_trait_unlocked', 'Popups', "Earn a quirk (Odin's Vigil): TRAIT UNLOCKED popup.",
       expect='story_popup')
def _(g):
    import quirk_system as Q
    from quirk_text import quirk_description
    qid = 'odin'
    g._show_quirk_unlock_popup(Q._QUIRK_NAMES[qid],
                               quirk_description(qid) or Q._QUIRK_EFFECTS.get(qid, ''),
                               Q._QUIRK_TRIGGER.get(qid, ''), Q._QUIRK_FLAVOR.get(qid, ''))


@scene('popup_load_summary', 'Popups', 'Load a saved game: the welcome-back summary popup.',
       expect='story_popup')
def _(g):
    g._show_load_summary_popup()


@scene('popup_confirm_exit', 'Popups', 'Esc in play (or the window X): save & quit dialog.',
       expect='confirm_exit', key=True)
def _(g):
    press(g, pygame.K_ESCAPE)


@scene('popup_exit_quest', 'Popups', 'Climb the L1 up-stairs carrying the Stone: complete your quest?',
       expect='exit_quest')
def _(g):
    g.state = _S().STATE_EXIT_QUEST


@scene('popup_abandon_quest', 'Popups', 'Climb the L1 up-stairs without the Stone: abandon your quest?',
       expect='abandon_quest')
def _(g):
    g.state = _S().STATE_ABANDON_QUEST


@scene('popup_chicken', 'Popups', 'Confirm abandoning: the McFly "chicken" popup.', expect='chicken')
def _(g):
    g.state = _S().STATE_CHICKEN


@scene('popup_xyzzy_input', 'Popups', 'Backquote: the hidden green terminal, word typed.',
       expect='xyzzy_input')
def _(g):
    press(g, pygame.K_BACKQUOTE)
    type_text(g, 'xyz')


@scene('popup_xyzzy_confirm', 'Popups', 'Backquote, type xyzzy, Enter: "Hack reality?" warning.',
       expect='xyzzy_confirm')
def _(g):
    press(g, pygame.K_BACKQUOTE)
    type_text(g, 'xyzzy')
    press(g, pygame.K_RETURN)


@scene('popup_drop_gold', 'Popups', 'D, pick "Drop Gold": how much gold?', expect='drop_gold_input')
def _(g):
    g._open_drop_menu()
    press(g, pygame.K_RETURN)        # first row is the gold entry
    type_text(g, '250')


@scene('popup_drop_qty', 'Popups', 'D, pick a stacked item: how many?', expect='drop_qty_input')
def _(g):
    stack = next(i for i in g.player.inventory if getattr(i, 'count', 1) > 1)
    g._do_drop_item(stack)
    type_text(g, '2')


@scene('popup_pet_name', 'Popups', 'A Soul Sphere hatches: name your companion.',
       expect='pet_name_input', notes='Hatch state set the way _throw_soul_sphere sets it.')
def _(g):
    pet = g.pets[0]
    g._naming_pet = pet
    g._pet_name_input_buffer = pet.species_name
    g.state = _S().STATE_PET_NAME_INPUT


@scene('popup_intercession', 'Popups', 'Shift+\\: Divine Intercession Y/N prompt.',
       expect='intercession_prompt')
def _(g):
    g._start_divine_intercession()


# -- Inventory / equip / use menus ----------------------------------------------

for _name, _key, _uni, _state, _desc, _iskey in (
    ('menu_equip', pygame.K_e, 'e', 'equip_menu', 'E: equip / unequip.', True),
    ('menu_kit', pygame.K_k, 'k', 'kit', 'K: kit panel (everything carried, by kind).', False),
    ('menu_discoveries', pygame.K_j, 'j', 'discoveries', 'J: discoveries / quiz stats.', False),
    ('menu_wand', pygame.K_z, 'z', 'wand_menu', 'Z: zap a wand.', False),
    ('menu_spell', pygame.K_m, 'm', 'spell_menu', 'M: cast a spell.', False),
    ('menu_scroll', pygame.K_r, 'r', 'scroll_menu', 'R: read a scroll / spellbook.', False),
    ('menu_identify', pygame.K_i, 'i', 'identify_menu', 'I: identify an item.', True),
    ('menu_cook', pygame.K_c, 'c', 'cook_menu', 'C: cook.', False),
    ('menu_eat', pygame.K_u, 'u', 'eat_menu', 'U: eat.', False),
    ('menu_quaff', pygame.K_q, 'q', 'quaff_menu', 'Q: quaff a potion.', False),
    ('menu_throw', pygame.K_t, 't', 'throw_menu', 'T: throw.', False),
    ('menu_examine', pygame.K_x, 'x', 'examine', 'X: examine an identified item.', False),
    ('menu_powers', pygame.K_v, 'v', 'power_menu', 'V: active powers.', False),
    ('menu_quirks', pygame.K_w, 'w', 'quirks', 'W: quirks / traits browser.', False),
    ('menu_encyclopedia', pygame.K_b, 'b', 'encyclopedia', 'B: encyclopedia.', False),
    ('menu_study_journal', pygame.K_SEMICOLON, ';', 'study', '; : study journal of missed questions.', False),
    ('menu_help', pygame.K_SLASH, '?', 'help', '? : help.', True),
    ('menu_message_log', pygame.K_l, 'l', 'message_log', 'L: message history (scroll-back log).', True),
):
    def _mk(key=_key, uni=_uni):
        def _setup(g):
            press(g, key, uni)
        return _setup
    SCENES.append(Scene(_name, 'Menus', _desc, _mk(), 'game', _state, '', _iskey))


@scene('menu_spell_long', 'Menus',
       'M with thirty spells known, Down x9: one line each in its group (Attack, Hinder...), '
       'the scroll bar and "1-15 of 30", the tenth spell in the Detail pane.',
       expect='spell_menu')
def _(g):
    from spells import LEARNABLE_SPELLS
    p = g.player
    p.known_spells.clear()
    sids = [s for s, d in LEARNABLE_SPELLS.items() if int(d.get('quiz_tier', 1) or 1) <= 3]
    for sid in sids[:30]:
        p.known_spells[sid] = LEARNABLE_SPELLS[sid]['mp_cost']
    p.max_mp, p.mp = max(p.max_mp, 60), 14
    press(g, pygame.K_m, 'm')
    for _ in range(9):
        press(g, pygame.K_DOWN)


# -- The cook menu (the kitchen rebuild, K2) -------------------------------------

# One part of each nature and a ration or two: every tab has dishes ready and
# dishes to build toward (Stat opens: the floor's lesson is open).
COOK_EVERY_TAB = [('death_dog_prime', 1), ('giant_lizard_prime', 1), ('cave_bear_prime', 1),
                  ('giant_beetle_prime', 1), ('green_slime_prime', 1), ('imp_prime', 1),
                  ('crystal_ooze_prime', 1), ('homunculus_prime', 1), ('bone_witch_prime', 1),
                  ('goblin_prime', 2), ('cobra_prime', 1), ('fire_beetle_prime', 1),
                  ('bread_ration', 2)]
# Asterion's trophy and three of the four other parts of the Bull-King's
# Wrath Feast: the trophy's own dish is ready, the feast is 4 of 5.
COOK_LEGENDARY = [('asterion_minotaur_trophy', 1), ('seal_demon_wrath_prime', 1),
                  ('death_knight_prime', 1), ('wild_mushroom', 1), ('cobra_prime', 1),
                  ('giant_mantis_prime', 1), ('bread_ration', 1)]


def _cook_pack(g, spec):
    """The pack's food and ingredients replaced by ``spec`` ([(id, count)]):
    an ingredient by id (food_system.load_ingredient_for), else a food."""
    from items import Food, Ingredient, load_items
    from food_system import load_ingredient_for
    p = g.player
    p.inventory = [i for i in p.inventory if not isinstance(i, (Food, Ingredient))]
    foods = {f.id: f for f in load_items('food')}
    for iid, n in spec:
        it = load_ingredient_for(iid) or copy.copy(foods[iid])
        it.count = n
        p.inventory.append(it)


def _cook_open(g, spec, tab=None, select=None):
    """C with ``spec`` in the pack; then Right until ``tab`` shows, and Down
    until the row whose id is ``select`` is chosen (real keys)."""
    _cook_pack(g, spec)
    press(g, pygame.K_c, 'c')
    if tab is not None:
        for _ in range(5):
            if g._cook_tab_slug() == tab:
                break
            press(g, pygame.K_RIGHT)
    if select is not None:
        ids = [r['id'] for r in g._cook_tab_rows()]
        for _ in range(ids.index(select)):
            press(g, pygame.K_DOWN)


for _tab in ('hp', 'sp', 'mp', 'stat', 'special'):
    def _mk_cook(tab=_tab):
        def _setup(g):
            _cook_open(g, COOK_EVERY_TAB, tab)
        return _setup
    SCENES.append(Scene(f'menu_cook_tab_{_tab}', 'Menus',
                        f'C with a part of every kind, Left/Right to the {_tab.upper()} tab: '
                        'dishes ready and dishes being built toward.',
                        _then_popups(_mk_cook()), 'game', 'cook_menu'))


@scene('menu_cook_building', 'Menus', 'C, the SP tab, Down to a dish being built toward: '
       'greyed, "2 of 4", what is missing named.', expect='cook_menu')
def _(g):
    _cook_open(g, COOK_EVERY_TAB, 'sp', 'dish_221')


@scene('menu_cook_not_ready', 'Menus', 'C, a dish being built toward, Enter: it says what '
       'is still needed and cooks nothing.', expect='cook_menu')
def _(g):
    _cook_open(g, COOK_EVERY_TAB, 'hp', 'dish_060')
    press(g, pygame.K_RETURN)


@scene('menu_cook_legendary', 'Menus', "C holding Asterion's trophy and three parts of a feast: "
       'the Legendary Feasts section, a feast 4 of 5 chosen (gold frame).', expect='cook_menu')
def _(g):
    _cook_open(g, COOK_LEGENDARY, 'stat', 'feast_01')


@scene('menu_cook_legendary_ready', 'Menus', "C holding Asterion's trophy: its dish, ready, "
       'chosen in Legendary Feasts.', expect='cook_menu')
def _(g):
    _cook_open(g, COOK_LEGENDARY, 'stat', 'trophy_asterion_minotaur_recipe')


@scene('menu_cook_hunting', 'Menus', 'C, the SP tab, Down to a dish being built toward, H: '
       'it is hunted ("Hunting:" in gold, its missing parts gold, "H: Stop Hunting").',
       expect='cook_menu')
def _(g):
    _cook_open(g, COOK_EVERY_TAB, 'sp', 'dish_221')
    press(g, pygame.K_h, 'h')


@scene('menu_cook_hurt', 'Menus', 'C while hurt (a quarter of max HP): it opens on HP and '
       'says why.', expect='cook_menu')
def _(g):
    g.player.hp = max(1, g.player.max_hp // 4)
    _cook_open(g, COOK_EVERY_TAB)


@scene('menu_cook_no_mana', 'Menus', 'C with spells known and no MP: it opens on MP and '
       'says why.', expect='cook_menu')
def _(g):
    g.player.mp = 0
    _cook_open(g, COOK_EVERY_TAB)


@scene('menu_cook_empty_tab', 'Menus', 'C holding only goblin gristle, Right to MP: an empty '
       'tab says so and names the tab that has something.', expect='cook_menu')
def _(g):
    _cook_open(g, [('goblin_prime', 1)], 'mp')


@scene('menu_cook_long', 'Menus', 'C with a pack full of parts, End: a long list, scrolled '
       'to its last dish.', expect='cook_menu')
def _(g):
    many = COOK_EVERY_TAB + [(i, 1) for i in (
        'giant_rat_prime', 'harpy_prime', 'bullywug_prime', 'dretch_prime', 'giant_frog_prime',
        'hollow_one_prime', 'gelatinous_cube_prime', 'boggart_prime', 'bugbear_prime',
        'carrion_crawler_prime', 'darkmantle_prime', 'gas_spore_prime', 'giant_centipede_prime',
        'gibbering_mouther_prime', 'hecate_hound_prime', 'hobgoblin_prime', 'orc_warrior_prime',
        'hard_cheese', 'wild_mushroom', 'dried_meat')]
    _cook_open(g, many, 'sp')
    press(g, pygame.K_END)


# -- Manifest (the Dreamspun Sketchbook's menu: game_manifest.py) ---------------

# Kinds of every bite type, levels 1 to 28.
MANIFEST_STUDIED = ('goblin', 'giant_rat', 'skeleton', 'cave_toad', 'zombie', 'fire_beetle',
                    'wraith', 'acid_blob', 'harpy', 'gelatinous_cube', 'cerberus', 'minotaur')


def _manifest_open(g, studied=MANIFEST_STUDIED, foe=None):
    """The Dreamspun Sketchbook in the pack, ``studied`` studied, ``foe``
    set down in view; then V, Manifest, Enter (real keys)."""
    from items import make_item_by_id
    book = make_item_by_id('accessory', 'dreamspun_sketchbook')
    book.id_level = 5
    g.player.inventory.append(book)
    g.player.refresh_carry_bonuses()
    g.player.studied_monster_ids = set(g.player.studied_monster_ids or ()) | set(studied)
    if foe:
        _add_monster(g, (foe,))
        g._refresh_fov()
    press(g, pygame.K_v, 'v')
    idx = next(i for i, p in enumerate(g._power_menu_list) if p[0] == 'sketch_manifest')
    for _ in range(idx):
        press(g, pygame.K_DOWN)
    press(g, pygame.K_RETURN)


@scene('menu_manifest', 'Menus', 'V, Manifest: every kind studied, by level, the All tab.',
       expect='manifest_menu')
def _(g):
    _manifest_open(g)


@scene('menu_manifest_weak', 'Menus', 'V, Manifest with a studied Skeleton in view: it opens '
       'on Blunt, says why, and marks the kinds it is weak to.', expect='manifest_menu')
def _(g):
    _manifest_open(g, foe='skeleton')


@scene('menu_manifest_long', 'Menus', 'V, Manifest after the QA key (every kind to level 10), '
       'End: a long list, scrolled to its last kind.', expect='manifest_menu')
def _(g):
    import sketch_manifest
    _manifest_open(g, studied=sketch_manifest.qa_kinds(1))
    press(g, pygame.K_END)


# -- The horns of legend (horns.py, game_horns.py) -------------------------------

def _horns_in_pack(g, hids=('robin_hoods_horn', 'arthurs_bugle', 'gjallarhorn', 'olifant')):
    from items import make_item_by_id
    for hid in hids:
        it = make_item_by_id('artifact', hid)
        g.player.inventory.append(it)


@scene('menu_powers_horns', 'Menus', 'V with all four horns of legend carried, none blown: '
       'one row each, the first one\'s words.', expect='power_menu')
def _(g):
    _horns_in_pack(g)
    press(g, pygame.K_v, 'v')


@scene('horns_called_on_map', 'Menus', "Robin Hood's horn blown with a five-chain: his Merry Men "
       'round the hero on the map (close zoom), the powers panel showing the horn spent.',
       expect='player')
def _(g):
    from quiz_engine import QuizResult
    _horns_in_pack(g, ('robin_hoods_horn',))
    g._activate_horn('horn_robin_hood')
    g.quiz_engine.callback(QuizResult(success=True, score=5, correct=5, asked=5))
    g.zoom_mode = 'close'
    g._refresh_fov()


def _horn_path(g, tag):
    import economy
    import flavor_encounters
    enc = economy.price_encounter(copy.deepcopy(next(
        e for e in flavor_encounters.FLAVOR_ENCOUNTERS if e['tag'] == tag)))
    g._flavor_encounter_levels[g.dungeon_level] = enc
    m = _npc_monster(g, {'tag': enc['tag'], 'monster_id': enc['sprite_id']})
    m._npc_encounter_tag = None
    m._flavor_encounter_tag = enc['tag']
    g._start_flavor_encounter(m)


@scene('lore_horn', 'Lore', 'X / lore on Gjallarhorn (from Heimdall at his watch).', expect='lore')
def _(g):
    from items import make_item_by_id, grant_identified
    h = make_item_by_id('artifact', 'gjallarhorn')
    grant_identified(g, h)
    g.player.inventory.append(h)
    g._lore_subject = h
    g.state = _S().STATE_LORE


@scene('horn_path_bridge', 'Encounters', "Robin Hood's bridge (floors 12-18): the meeting.",
       expect='npc_encounter')
def _(g):
    _horn_path(g, 'flv_robin_hood_bridge')


@scene('horn_path_sleepers', 'Encounters', 'The sleepers under the hill (45-55), the sword '
       'drawn: cut the garter, or put it back.', expect='npc_encounter')
def _(g):
    _horn_path(g, 'flv_sleepers_under_the_hill')
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)
    press(g, pygame.K_RETURN)


@scene('horn_path_heimdall', 'Encounters', "Heimdall's watch (70-78): the choices.",
       expect='npc_encounter')
def _(g):
    _horn_path(g, 'flv_heimdalls_watch')
    press(g, pygame.K_RETURN)


@scene('menu_drop', 'Menus', 'D (off an altar/fountain): drop.', expect='drop_menu')
def _(g):
    g._open_drop_menu()


@scene('menu_charsheet', 'Menus', '@ : character sheet.', expect='character_sheet', key=True)
def _(g):
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))


def _make_loaded(g, burdened=False):
    """Spare mail shirts in the pack until past 70% of the limit (a Heavy
    load, the first that slows), or past 90% (``burdened``: Burdened; the
    four load tiers of 2026-11-16; worn gear counts, 2026-10-16). The game's
    own per-turn check says so in the log."""
    from items import instantiate_armor
    p = g.player
    while not (p.is_burdened() if burdened else p.is_heavy()):
        suit = instantiate_armor('chain_shirt', 'chain_steel')
        suit.buc_known, suit.id_level = True, 5
        if not p.can_carry(suit.weight):
            p.inventory.append(instantiate_armor('padded_shirt', 'linen'))
            continue
        p.add_to_inventory(suit)
    g._note_burden()


@scene('play_heavy', 'Play', 'In a game, carrying past 70% of the limit: a Heavy load '
       '(amber Carrying line, EFFECTS chip, log message).', expect='player')
def _(g):
    _make_loaded(g)


@scene('play_burdened', 'Play', 'In a game, carrying past 90% of the limit: '
       'Burdened (red Carrying line, EFFECTS chip, log message).', expect='player')
def _(g):
    _make_loaded(g, burdened=True)


@scene('menu_charsheet_burdened', 'Menus', '@ while Burdened: header, Kit Summary and '
       'effect chip show it.', expect='character_sheet')
def _(g):
    _make_loaded(g, burdened=True)
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))


@scene('menu_kit_result', 'Menus',
       'K, Armor, E on the pack armor, pass the geography quiz: back on the Kit '
       'with the item worn and the result shown.', expect='kit')
def _(g):
    from items import Armor
    # Nothing in reach to strike him while he dresses (a seeded floor once put
    # a slinger in range, and "Keep dressing?" took the screen).
    g.monsters = []
    press(g, pygame.K_k)
    g._kit_tab = [t[1] for t in g._KIT_TABS].index('armor')
    rows = g._kit_rows_for_slug('armor')
    g._kit_sel = next(i for i, (src, it) in enumerate(rows)
                      if src == 'pack' and isinstance(it, Armor))
    press(g, pygame.K_e)
    play_quiz(g, 'cccccccc')


def _kit_known_by_hand(g):
    """A second copy of the worn body armour in the pack: its kind is Known
    by Hand (known_by_hand.py), and a shortsword is readied At Your Back."""
    import copy as _copy
    from items import ARMOR_SLOTS, instantiate_weapon
    import known_by_hand as kbh
    p = g.player
    body = p.armor_slots[ARMOR_SLOTS.index('body')]
    kbh.seed_from_worn(p)
    spare = _copy.copy(body)
    spare.buc, spare.buc_known = 'blessed', True
    p.inventory.append(spare)
    back = instantiate_weapon('shortsword', 'iron')
    back.id_level, back.buc_known = 5, True
    p.inventory.append(back)
    g._ready_weapon(back)
    return spare, back


@scene('menu_kit_known_by_hand', 'Menus',
       'K, Armor: a spare of the worn kind in the pack, marked Known by Hand '
       '(no quiz to put it on), with its donning time.', expect='kit')
def _(g):
    spare, _back = _kit_known_by_hand(g)
    press(g, pygame.K_k)
    g._kit_tab = [t[1] for t in g._KIT_TABS].index('armor')
    rows = g._kit_rows_for_slug('armor')
    g._kit_sel = next(i for i, (_s, it) in enumerate(rows) if it is spare)


def _kit_two_gloves(g):
    """Leather gloves of Life-Grip worn, and a pair of iron gauntlets of
    another enchantment in the pack, both known: what each does, side by
    side (Brandon 2026-11-16: "what are the actual benefits of the gloves I
    have on vs what I'm selecting?")."""
    from items import ARMOR_SLOTS, instantiate_armor
    import enchantments as ench
    p = g.player
    worn = instantiate_armor('leather_gloves', 'leather')
    worn.ench_level = 3
    ench.apply_to(worn, 'life_grip')
    other_id = next((k for k, v in ench.data()['enchantments'].items()
                     if v.get('slot') == 'hands' and k != 'life_grip'), None) \
        if 'enchantments' in ench.data() else None
    spare = instantiate_armor('gauntlets', 'chain_steel')
    spare.ench_level = 4
    if other_id:
        ench.apply_to(spare, other_id)
    for it in (worn, spare):
        it.id_level, it.buc_known, it.identified = 5, True, True
    p.armor_slots[ARMOR_SLOTS.index('hands')] = worn
    p.inventory.append(spare)
    return worn, spare


@scene('menu_kit_gloves', 'Menus',
       'K, Armor: a pair of gloves in the pack against the pair worn: What It Does, '
       'and Worn Now, before the lore.', expect='kit')
def _(g):
    _worn, spare = _kit_two_gloves(g)
    press(g, pygame.K_k)
    g._kit_tab = [t[1] for t in g._KIT_TABS].index('armor')
    rows = g._kit_rows_for_slug('armor')
    g._kit_sel = next(i for i, (_s, it) in enumerate(rows) if it is spare)


@scene('menu_kit_at_your_back', 'Menus',
       'K, Weapons: a shortsword readied At Your Back (R readies, S swaps).', expect='kit')
def _(g):
    _spare, back = _kit_known_by_hand(g)
    press(g, pygame.K_k)
    rows = g._kit_rows_for_slug('weapons')
    g._kit_sel = next(i for i, (_s, it) in enumerate(rows) if it is back)


@scene('menu_charsheet_at_your_back', 'Menus',
       '@: the Loadout list has a Back row (the weapon At Your Back); the pack '
       'marks it, and the spare armour Known by Hand.', expect='character_sheet')
def _(g):
    _spare, back = _kit_known_by_hand(g)
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))
    g._charsheet_loadout_idx = next(i for i, e in enumerate(g._charsheet_loadout_entries())
                                    if e['item'] is back)


@scene('menu_equip_known_by_hand', 'Menus',
       'E, Armor: the spare of the worn kind shows BY HAND.', expect='equip_menu')
def _(g):
    _kit_known_by_hand(g)
    press(g, pygame.K_e)
    g._menu_tab = [t[0] for t in g._EQUIP_TABS].index('Armor')
    g._equip_sel = 0


def _saved_kits(g):
    """Kit One is what the hero wears now; Kit Two is a Quiet kit of the
    floor-30 armour in the pack, which is not known by hand yet."""
    from items import Armor
    g._kit_save(0)
    kits = g._kits()
    heavy = max((i for i in g.player.inventory if isinstance(i, Armor)),
                key=lambda i: getattr(i, 'equip_threshold', 1))
    kits[1]['name'] = 'Quiet'
    kits[1]['pieces'] = dict(kits[0]['pieces'], **{getattr(heavy, 'slot', 'body'): heavy})


@scene('menu_loadouts', 'Menus',
       'Shift+E: the Loadouts, three saved kits, the second with a piece not '
       'known by hand.', expect='loadouts', key=True)
def _(g):
    _saved_kits(g)
    g.handle_event(key_event(pygame.K_e, 'E', pygame.KMOD_SHIFT))
    press(g, pygame.K_2, '2')


@scene('menu_loadouts_change', 'Menus',
       'Shift+E, 2: a kit of plate, a mace and a kite shield over what is worn now: '
       'each piece that changes shows its turns, and the total under them.',
       expect='loadouts')
def _(g):
    from items import instantiate_armor, instantiate_weapon, instantiate_shield
    import known_by_hand as kbh
    p = g.player
    g._kit_save(0)
    plate = instantiate_armor('plate', 'chain_steel')
    mace = instantiate_weapon('mace', 'steel')
    kite = instantiate_shield('kite_shield', 'steel')
    for it in (plate, mace, kite):
        if it is not None:
            kbh.learn(p, it)
            p.inventory.append(it)
    kits = g._kits()
    kits[1]['name'] = 'Iron for Bones'
    kits[1]['pieces'] = dict(kits[0]['pieces'], **{
        k: v for k, v in (('body', plate), ('weapon', mace), ('shield', kite)) if v is not None})
    g.handle_event(key_event(pygame.K_e, 'E', pygame.KMOD_SHIFT))
    press(g, pygame.K_2, '2')


@scene('menu_loadouts_missing', 'Menus',
       'Shift+E, 2: a kit whose body armour was sold since it was saved (not in the pack).',
       expect='loadouts')
def _(g):
    _saved_kits(g)
    kits = g._kits()
    body = kits[1]['pieces'].get('body')
    if body is not None and body in g.player.inventory:
        g.player.remove_from_inventory(body)        # sold, stolen or left behind
    g.handle_event(key_event(pygame.K_e, 'E', pygame.KMOD_SHIFT))
    press(g, pygame.K_2, '2')


def _arsenal_pack(g):
    """Every coating and flask in the pack, two of each, and a steel mace in
    the hand (slice 5, coatings.py)."""
    from items import instantiate_weapon, make_item_by_id
    import coatings
    for fid in coatings.flask_defs():
        it = make_item_by_id('flask', fid)
        if it is not None:
            it.count = 2
            g.player.inventory.append(it)
    if g.player.weapon is None:
        g.player.weapon = instantiate_weapon('mace', 'steel')


@scene('menu_coat', 'Menus', 'Shift+C: coat the weapon in your hand, every coating in the pack.',
       expect='quaff_menu', key=True)
def _(g):
    _arsenal_pack(g)
    g.handle_event(key_event(pygame.K_c, 'C', pygame.KMOD_SHIFT))


@scene('menu_throw_flasks', 'Menus', 'T with the flasks in the pack: the Flasks tab.',
       expect='throw_menu')
def _(g):
    _arsenal_pack(g)
    press(g, pygame.K_t, 't')
    for _ in range(len(g._THROW_TABS)):
        if g._THROW_TABS[g._throw_tab][0] == 'Flasks':
            break
        press(g, pygame.K_RIGHT)


@scene('play_arsenal_chips', 'Play', 'Guard held, silver dust on the mace, wax in the ears: '
       'the EFFECTS chips.', expect='player')
def _(g):
    from items import make_item_by_id
    import coatings
    _arsenal_pack(g)
    g.player.stance = 'guard'
    dust = next(i for i in g.player.inventory if getattr(i, 'id', '') == 'silver_dust')
    coatings.apply(g.player, dust)
    g.player.inventory.append(make_item_by_id('accessory', 'beeswax_earplugs'))
    g.player.ears_stopped = True


@scene('menu_loadouts_rename', 'Menus', 'Shift+E, 3, N: naming the third kit.',
       expect='loadouts')
def _(g):
    _saved_kits(g)
    g.handle_event(key_event(pygame.K_e, 'E', pygame.KMOD_SHIFT))
    press(g, pygame.K_3, '3')
    press(g, pygame.K_n, 'n')
    type_text(g, 'Iron for Bones')


@scene('prompt_kit_confirm', 'Menus',
       'Shift+E, 2, Enter: put the Quiet kit on? (its turns, what stays off).',
       expect='ask')
def _(g):
    _saved_kits(g)
    import known_by_hand as kbh
    for it in g._kits()[1]['pieces'].values():
        kbh.learn(g.player, it)
    g.handle_event(key_event(pygame.K_e, 'E', pygame.KMOD_SHIFT))
    press(g, pygame.K_2, '2')
    press(g, pygame.K_RETURN)


@scene('prompt_keep_dressing', 'Menus',
       'Buckling on plate, a goblin comes into view: You stop, half into the '
       'plate. Keep dressing? (Y/N)', expect='ask')
def _(g):
    from items import instantiate_armor, ARMOR_SLOTS
    import known_by_hand as kbh
    p = g.player
    plate = instantiate_armor('plate', 'chain_steel')
    plate.id_level, plate.buc_known = 5, True
    kbh.learn(p, plate)
    p.inventory.append(plate)
    old = p.armor_slots[ARMOR_SLOTS.index('body')]
    if old is not None:
        p.armor_slots[ARMOR_SLOTS.index('body')] = None
        p.shed_worn_grants(old)
        p.inventory.append(old)
    # The goblin is out of sight when the dressing starts, in sight a turn in.
    m = getattr(g, '_capture_monster', None)
    real = g._sees_monster
    start = g.turn_count
    g._sees_monster = lambda mon: (g.turn_count > start) if mon is m else real(mon)
    g._equip_item(plate)


@scene('prompt_attune_again', 'Menus',
       'A chain-equip legend worn before at tier 3: wear it at tier 3, or '
       'attune again to climb.', expect='ask')
def _(g):
    import items
    import known_by_hand as kbh
    aegis = items.make_item_by_id('shield', 'aegis_of_athena')
    aegis.id_level, aegis.buc_known = 5, True
    g.player.inventory.append(aegis)
    kbh.learn(g.player, aegis, 3)
    if g.player.shield is not None:
        g._take_off_now('shield', g.player.shield)
    g._equip_item(aegis)


@scene('menu_charsheet_cursed', 'Menus',
       '@, Body: a worn armor known to be cursed (Unequip and Drop greyed, '
       'with the reason).', expect='character_sheet')
def _(g):
    from items import ARMOR_SLOTS
    body = g.player.armor_slots[ARMOR_SLOTS.index('body')]
    body.cursed, body.buc, body.buc_known = True, 'cursed', True
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))
    g._charsheet_loadout_idx = next(i for i, e in enumerate(g._charsheet_loadout_entries())
                                    if e['item'] is body)


@scene('menu_equip_tab2', 'Menus', 'E, Right: second equip tab.', expect='equip_menu')
def _(g):
    press(g, pygame.K_e)
    press(g, pygame.K_RIGHT)


@scene('menu_encyclopedia_entry', 'Menus',
       'B, Enter into the Bestiary, Enter on an entry (creatures met on the way down).',
       expect='encyclopedia')
def _(g):
    # The creatures a player has met by turn 412 (combat adds each kind it
    # sees to known_monster_ids); without them the Bestiary is empty.
    g.player.known_monster_ids.update(('giant_rat', 'goblin', 'jackal', 'kobold'))
    # The first listed has been studied, so its full page opens (a kind
    # only seen has the short page: menu_bestiary_short_page).
    g.player.studied_monster_ids.add('giant_rat')
    press(g, pygame.K_b)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_RETURN)


@scene('menu_encyclopedia_weapon', 'Menus',
       'B, b: the Armory, Enter on an entry (weapons the player has learned).',
       expect='encyclopedia')
def _(g):
    g.player.known_item_ids.update(('excalibur', 'venomfang'))
    press(g, pygame.K_b)
    press(g, pygame.K_b, 'b')
    press(g, pygame.K_RETURN)


def _story_run(g):
    """A run with a story to tell, written through the game's own APIs: three
    promises (one open, one kept, one let go), people in every state, a deed
    with its consequence filed under it, a trip to the Moo Moo Farm, and two
    encounters met with roads left untaken. Deterministic: fixed floors and
    turns, no random draws."""
    import chronicle
    import deeds
    reg = deeds.ensure_register(g)
    home = (g.dungeon_level, g.turn_count)

    def at(floor, turn):
        g.dungeon_level = floor
        g.turn_count = turn
        return dict(floor=floor, block=deeds.karma_block(min(floor, 100)), turn=turn)

    w = at(3, 120)
    deeds.set_person(reg, 'marta', name='Marta', floor=3)
    g._chron('deed', "Stopped a rat-catcher named Marta bleeding out. She asked my name "
                     "twice, to be sure of it.", person='marta', source='rat_catcher')
    deeds.set_person(reg, 'marta', status='saved', owes=True,
                     last_line="She asked my name twice, to be sure of it.")
    chronicle.record_choice(reg, {'tag': 'rat_catcher', 'options': [
        {'label': 'Bind her leg', 'road': {'id': 'marta.bind',
                                           'hint': 'A tourniquet is a promise made with rope.'}},
        {'label': 'Take her purse', 'road': {'id': 'marta.purse',
                                             'hint': 'A bleeding woman will pay anything. Some pay later.'}},
        {'label': 'Walk on', 'road': {'id': 'marta.walk',
                                      'hint': 'Not every cry in the dark is yours to answer.'}},
    ]}, 0)
    w = at(7, 610)
    deeds.swear(reg, 'aldric_lodestone', to='Sir Aldric',
                what='Carry his lodestone to an altar, where it can break.', **w)
    deeds.open_thread(reg, 'aldric_candle', floor=7,
                      hint='Somewhere above, a woman is lighting a candle for a knight.')
    deeds.set_person(reg, 'aldric', name='Sir Aldric', floor=7, status='aided', owed=True,
                     last_line="It weighs more than a stone should.")
    g._chron('deed', "Took Sir Aldric's lodestone so he could climb home to his wife. It "
                     "weighs more than a stone should.", person='aldric', source='burdened_knight',
             thread='aldric_candle')
    w = at(9, 880)
    deeds.swear(reg, 'courier_dispatch', to='a dying courier',
                what='Deliver his dispatch to the Watch post.', **w)
    g._chron('oath', "Promised a dying courier I would carry his dispatch to the Watch.")
    w = at(12, 1340)
    deeds.swear(reg, 'cuthbert_gospel', to='Brother Sacristan',
                what="Carry Saint Cuthbert's Gospel down to the chapel desk.", **w)
    g._chron('oath', "A monk of Lindisfarne trusted me with Saint Cuthbert's Gospel. I gave my word.")
    w = at(14, 1620)
    deeds.set_person(reg, 'lena', name='Lena', floor=14, status='lost',
                     last_line="I keep thinking about her mother's squint.")
    g._chron('loss', "I lost Lena on the stairs. I keep thinking about her mother's squint.",
             person='lena')
    g._chron('consequence', "Marta's brother left bread on a ledge for me, with a rat "
                            "drawn in the flour. Marta must have pulled through.",
             source='rat_catcher')
    w = at(999, 1702)
    g._chron('milestone', "I poked a cow one time too many and the floor opened. Now I am "
                          "in some kind of cow dimension.")
    w = at(14, 1830)
    deeds.set_person(reg, 'old_wanderer', name='The Old Wanderer', floor=14, status='unmasked',
                     last_line="He had one eye, and both of them saw straight through me.")
    g._chron('notice', "The old wanderer had one eye and two ravens he pretended not to "
                       "own. I knew who he was before he left.", person='old_wanderer')
    chronicle.record_choice(reg, {'tag': 'tam_and_hanne', 'options': [
        {'label': 'Make Tam give the coins back',
         'road': {'id': 'tam.return', 'hint': 'Stolen is stolen, but a hungry boy can work.'}},
        {'label': 'Let Tam keep them',
         'road': {'id': 'tam.keep', 'hint': "A widow's oven feeds three alleys."}},
        {'label': 'Set Tam to work it off',
         'road': {'id': 'tam.work', 'hint': 'Some debts are better worked off than paid.'}},
    ]}, 0)
    w = at(18, 2410)
    deeds.keep_oath(reg, 'cuthbert_gospel', **w)
    g._chron('oath', "Laid Saint Cuthbert's Gospel on the desk it was meant for. The promise is kept.")
    w = at(21, 2990)
    deeds.lapse_oath(reg, 'courier_dispatch', **w)
    g._chron('oath', "I let my promise to the courier run out. Nobody came to collect it.")
    g._chron('soul', "Three times now I could have taken the easy thing. I am getting used "
                     "to not taking it.")
    g.dungeon_level, g.turn_count = home     # the map is still the scene's own


def _open_journal(g, page):
    _story_run(g)
    press(g, pygame.K_b)
    press(g, pygame.K_h, 'h')
    press(g, (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)[page])


for _page, _slug in enumerate(('oaths', 'deeds', 'people', 'timeline')):
    def _mk_journal(page=_page):
        def _setup(g):
            _open_journal(g, page)
        return _setup
    SCENES.append(Scene(f'menu_journal_{_slug}', 'Menus',
                        f'B, h: the Journal, page {_page + 1} ({_slug.title()}), on a run with '
                        'promises, people, a consequence and a Moo Moo Farm trip.',
                        _mk_journal(), 'game', 'encyclopedia', '', _page == 0))


@scene('menu_journal_timeline_end', 'Menus', 'B, h, 4, PgDn x3: the Timeline scrolled to '
       'its end (the Moo Moo Farm header, never "Floor 999").', expect='encyclopedia')
def _(g):
    _open_journal(g, 3)
    g.render()                      # the page measures how far it can scroll
    for _ in range(3):
        press(g, pygame.K_PAGEDOWN)


@scene('menu_journal_empty', 'Menus', 'B, h: the Journal on a run with nothing in it yet.',
       expect='encyclopedia')
def _(g):
    g._chronicle = []
    press(g, pygame.K_b)
    press(g, pygame.K_h, 'h')


@scene('menu_pet', 'Pets', 'Shift+P: pet roster and actions.', expect='pet_menu')
def _(g):
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


@scene('menu_pet_feed', 'Pets', 'Shift+P, feed: pick a food.', expect='pet_feed')
def _(g):
    g._open_pet_menu()
    g._pet_open_feed(g._pet_menu_selected_pet())


@scene('menu_pet_feed_long', 'Pets', 'Shift+P, feed, with twenty foods in the pack, '
       'Down x15: the list scrolls (scroll bar, "x-y of 20") and every food is reachable.',
       expect='pet_feed')
def _(g):
    import copy
    from items import Food, Ingredient, load_items
    foods = []
    for d in list(load_items('food')) + list(load_items('ingredient')):
        if len(foods) == 20:
            break
        f = copy.copy(d)
        f.count = 1
        foods.append(f)
    g.player.inventory = [i for i in g.player.inventory
                          if not isinstance(i, (Food, Ingredient))] + foods
    g._open_pet_menu()
    g._pet_open_feed(g._pet_menu_selected_pet())
    for _ in range(15):
        press(g, pygame.K_DOWN)


@scene('menu_pet_heal', 'Pets', 'Shift+P, heal: pick a potion.', expect='pet_heal')
def _(g):
    g._open_pet_menu()
    g._pet_open_heal(g._pet_menu_selected_pet())


@scene('menu_pet_specials', 'Pets', 'Shift+P, specials: pick an unlocked special.', expect='pet_specials')
def _(g):
    g._open_pet_menu()
    g._pet_open_specials(g._pet_menu_selected_pet())


@scene('menu_pet_hatched', 'Pets', 'Shift+P after a Greater Soul Sphere hatched: the card says where it came from.',
       expect='pet_menu')
def _(g):
    g.pets[0].hatch_sphere = 'greater_soul_sphere'
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


def _all_spheres(g):
    from items import make_item_by_id
    from pet_system import spheres
    for sid in spheres():
        s = make_item_by_id('artifact', sid)
        if s is not None:
            g.player.inventory.append(s)
            g.player.known_item_ids.add(sid)


@scene('menu_throw_spheres', 'Pets', 'T with the six Soul Spheres in the pack: the Other tab.',
       expect='throw_menu')
def _(g):
    _all_spheres(g)
    press(g, pygame.K_t, 't')
    for _ in range(3):
        if g._THROW_TABS[g._throw_tab][0] == 'Other':
            break
        press(g, pygame.K_RIGHT)


@scene('menu_kit_spheres', 'Pets', 'K, Consumables tab, with the six Soul Spheres in the pack.',
       expect='kit')
def _(g):
    _all_spheres(g)
    press(g, pygame.K_k, 'k')
    for _ in range(len(g._KIT_TABS)):
        if g._KIT_TABS[g._kit_tab][1] == 'consumables':
            break
        press(g, pygame.K_RIGHT)
    rows = g._kit_rows_for_slug('consumables')
    from pet_system import is_soul_sphere
    g._kit_sel = next((i for i, (_s, it) in enumerate(rows) if is_soul_sphere(it)), 0)


@scene('popup_pet_name_legend', 'Pets', 'A Master Hearth Sphere hatches Shep the Legend: name him.',
       expect='pet_name_input', notes='Through the real hatch, _hatch_sphere_pet, at level 55.')
def _(g):
    from pet_system import hatch_level
    x, y = _free_tiles_near(g, 1, 3)[-1]
    g._hatch_sphere_pet('shep', x, y, level=hatch_level('master_hearth_sphere'),
                        sphere_id='master_hearth_sphere')


@scene('menu_prayer', 'Prayer', '\\ : choose a prayer.', expect='prayer_menu', key=True)
def _(g):
    g._start_pray()


@scene('menu_altar', 'Prayer',
       "\\ on floor 1's altar, prayer on cooldown: the offering (rite, two paid prayers).",
       expect='prayer_menu')
def _(g):
    from dungeon import ALTAR
    d = g.dungeon
    g.player.x, g.player.y = next((x, y) for y in range(d.height)
                                  for x in range(d.width) if d.tiles[y][x] == ALTAR)
    g.player.prayer_cooldown = 40
    g._start_pray()


def _altar_with_gifts(g):
    """On floor 1's altar with a little Strength cooked up, gold for the
    offering, and the prayer waiting (the altar opens all the same)."""
    from dungeon import ALTAR
    d = g.dungeon
    g.player.x, g.player.y = next((x, y) for y in range(d.height)
                                  for x in range(d.width) if d.tiles[y][x] == ALTAR)
    g.player.prayer_cooldown = 40
    g.player.apply_stat_bonus('STR', 2)
    g.player.cooking_stat_gained['STR'] = 2
    g.player_gold = max(getattr(g, 'player_gold', 0), 2000)


@scene('menu_altar_rededicate', 'Prayer',
       "\\ on an altar, 2: Rededicate a Gift, choosing the gift to give back.",
       expect='ask', key=True)
def _(g):
    _altar_with_gifts(g)
    g._start_pray()
    press(g, pygame.K_2)


@scene('menu_altar_rededicate_take', 'Prayer',
       "Rededicate, S: Strength given back, choosing the gift to take in its place.",
       expect='ask')
def _(g):
    _altar_with_gifts(g)
    g._start_pray()
    press(g, pygame.K_2)
    press(g, pygame.K_s, 's')


@scene('menu_boon', 'Prayer', 'Kill a gate boss (Asterion): take one of three gifts.', expect='boon_menu')
def _(g):
    g.player.pending_boon = 'asterion_minotaur'
    g.update(0.0)             # Game.update opens the boon menu itself


@scene('lore_item', 'Lore', 'X, pick an item: item lore dossier.', expect='lore')
def _(g):
    g._lore_subject = next(i for i in g.player.inventory if hasattr(i, 'id_level'))
    g.state = _S().STATE_LORE


@scene('lore_item_tab2', 'Lore', 'Item dossier, Tab: second page.', expect='lore')
def _(g):
    g._lore_subject = next(i for i in g.player.inventory if hasattr(i, 'id_level'))
    g.state = _S().STATE_LORE
    press(g, pygame.K_TAB)


@scene('lore_item_unidentified', 'Lore',
       'X / lore on an item not yet identified: its dossier (the art is the item).',
       expect='lore')
def _(g):
    g._lore_subject = next(i for i in g.player.inventory
                           if hasattr(i, 'id_level') and not getattr(i, 'identified', True)
                           and getattr(i, 'id_level', 0) == 0)
    g.state = _S().STATE_LORE


@scene('lore_corpse', 'Lore', 'Identify a corpse: bestiary dossier.', expect='lore', key=True)
def _(g):
    g._lore_subject = g._capture_corpse
    g.state = _S().STATE_LORE


# -- Encounters ------------------------------------------------------------------

def _merchant(g, kind='generalist'):
    """A named trader (data/traders.json) beside the hero with a fixed stock,
    and a pack with something to sell (an unknown potion among it)."""
    from mystery_system import MerchantNPC
    import traders
    from items import load_items, pick_random_weapon_for_floor
    from economy import merchant_price
    rng = random.Random(SEED + 1)
    stock = [copy.copy(load_items('potion')[0]), copy.copy(load_items('scroll')[1]),
             copy.copy(load_items('accessory')[0]), pick_random_weapon_for_floor(5, rng),
             copy.copy(load_items('food')[0])]
    stock = [s for s in stock if s is not None]
    x, y = _free_tiles_near(g, 1, 1)[0]
    defn = traders.kind_def(kind)
    m = MerchantNPC(x, y, stock, [merchant_price(it, 5, defn.get('markup', 1.0)) for it in stock],
                    kind=kind, level=5, defn=defn)
    g.ground_items.append(m)
    spare = pick_random_weapon_for_floor(5, random.Random(SEED + 2))
    if spare is not None:
        g.player.inventory.append(spare)
    unknown = copy.copy(next(p for p in load_items('potion') if p.id == 'potion_of_extra_healing'))
    unknown.id_level = 0
    g.player.known_item_ids.discard(unknown.id)
    g.player.inventory.append(unknown)
    w = getattr(g.player, 'weapon', None)
    if w is not None:
        w.wear_loss = 1          # something for the smith to mend
    g.player_gold = max(getattr(g, 'player_gold', 0), 900)
    return m


@scene('shop', 'Encounters', 'Y beside a trader: the shop, Buy tab.', expect='shop', key=True)
def _(g):
    _merchant(g)
    press(g, pygame.K_y)


@scene('shop_sell', 'Encounters', 'Y beside a trader, Right: the Sell tab (offers, refusals).',
       expect='shop', key=True)
def _(g):
    _merchant(g)
    press(g, pygame.K_y)
    press(g, pygame.K_RIGHT)


@scene('shop_spheres', 'Encounters', 'Y beside Vesper on floor 70 with Soul Spheres on the shelf.',
       expect='shop')
def _(g):
    from mystery_system import MerchantNPC
    import traders
    from items import make_item_by_id
    from economy import merchant_price
    defn = traders.kind_def('abyssal')
    stock = [make_item_by_id('artifact', sid) for sid in
             ('master_sphere', 'greater_hearth_sphere', 'master_hearth_sphere', 'greater_soul_sphere')]
    x, y = _free_tiles_near(g, 1, 1)[0]
    m = MerchantNPC(x, y, stock, [merchant_price(it, 70, defn.get('markup', 1.0)) for it in stock],
                    kind='abyssal', level=70, defn=defn)
    g.ground_items.append(m)
    g.player_gold = max(getattr(g, 'player_gold', 0), 900)
    press(g, pygame.K_y)


@scene('shop_services', 'Encounters', "Y beside the armourer, Right twice: his Services tab.",
       expect='shop', key=True)
def _(g):
    _merchant(g, 'armourer')
    press(g, pygame.K_y)
    press(g, pygame.K_RIGHT)
    press(g, pygame.K_RIGHT)


def _smith(g, kind='armourer', level=None):
    """The armourer beside the hero, who holds an iron longsword and wears a
    cloak: something for every one of the smith's new services (reforge,
    silvering, cold iron, lining, special order, trade-in)."""
    from items import instantiate_armor, instantiate_weapon, ARMOR_SLOTS
    m = _merchant(g, kind)
    g.player.weapon = instantiate_weapon('longsword', 'iron')
    g.player.armor_slots[ARMOR_SLOTS.index('cloak')] = instantiate_armor('cloak', 'linen')
    plan = g._trader_plan()
    lvl = int(level or g.dungeon_level)
    plan['floors'][lvl] = kind
    plan['floors'][lvl + 12] = kind                    # his next stall: where an order waits
    g.player_gold = max(getattr(g, 'player_gold', 0), 20000)
    return m


@scene('shop_services_smith', 'Encounters',
       "Y beside the armourer, Right twice, Down four: Reforge Your Weapon (the new smith's work).",
       expect='shop', key=True)
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    press(g, pygame.K_RIGHT)
    press(g, pygame.K_RIGHT)
    g._shop_selection = list(m.services).index('reforge')


@scene('shop_services_order', 'Encounters',
       "The armourer's Services tab on Special Order: where and when to collect it.",
       expect='shop')
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    press(g, pygame.K_RIGHT)
    press(g, pygame.K_RIGHT)
    g._shop_selection = list(m.services).index('special_order')


@scene('shop_reforge_pick', 'Encounters',
       "Reforge Your Weapon, Enter: the shapes the iron longsword can take.",
       expect='shop')
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    g._shop_tab = 2
    g._shop_selection = list(m.services).index('reforge')
    press(g, pygame.K_RETURN)
    g._shop_selection = 3


@scene('shop_lining_pick', 'Encounters',
       "Line a Cloak or Shirt, Enter: the worn cloak against each element.",
       expect='shop')
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    g._shop_tab = 2
    g._shop_selection = list(m.services).index('lining')
    press(g, pygame.K_RETURN)


@scene('shop_order_pick', 'Encounters',
       "Special Order, Enter, Enter: the shapes of the first metal, each priced, ready deeper down.",
       expect='shop')
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    g._shop_tab = 2
    g._shop_selection = list(m.services).index('special_order')
    press(g, pygame.K_RETURN)
    press(g, pygame.K_RETURN)


@scene('shop_sell_trade_in', 'Encounters',
       "Buy a ware, then the Sell tab: what you sell him now fetches half his price (trade-in).",
       expect='shop', key=True)
def _(g):
    m = _smith(g)
    press(g, pygame.K_y)
    g._shop_selection = 0
    press(g, pygame.K_RETURN)                         # buy: the visit's trade-in opens
    g._shop_tab = 1
    g._shop_selection = next(i for i, it in enumerate(g._trader_rows())
                             if getattr(it, 'item_class', '') in ('weapon', 'armor', 'shield'))


def _treasure_pack(g, ids=('treasure_burmese_ruby', 'treasure_saxon_brooch', 'treasure_gold_idol')):
    """Treasure in the hero's pack (treasure.py): a gem, a brooch, an idol."""
    import treasure
    for tid in ids:
        it = treasure.make(tid)
        if it is not None:
            g.player.inventory.append(it)
    return g


@scene('shop_gems', 'Encounters',
       'Y beside Grindle deep down, the cursor on a ware dearer than your coin: the '
       'gems for sale and "Pays with ... gold back" (coin, then treasure).',
       expect='shop', key=True)
def _(g):
    import treasure
    from economy import merchant_price
    m = _merchant(g)
    for gid in ('treasure_kashmir_sapphire', 'treasure_badakhshan_lapis'):
        gem = treasure.make(gid)
        m.stock.append(gem)
        m.prices.append(merchant_price(gem, 5, 1.0))
    m.purse = 6000
    _treasure_pack(g)
    g.player_gold = 400
    press(g, pygame.K_y)
    g._shop_selection = len(m.stock) - 2          # the sapphire: coin short, treasure covers it


@scene('shop_sell_treasure', 'Encounters',
       'Y, Right: the Sell tab on a piece of treasure (valued now: near its worth).',
       expect='shop', key=True)
def _(g):
    _merchant(g)
    _treasure_pack(g)
    press(g, pygame.K_y)
    press(g, pygame.K_RIGHT)
    g._shop_selection = next(i for i, it in enumerate(g.player.inventory)
                             if getattr(it, 'item_class', '') == 'treasure')


@scene('pickup_gold_partial', 'Popups',
       'G on a pile bigger than you can carry: "You can only carry N of the M gold."',
       key=True)
def _(g):
    from items import add_gold_to_tile
    g.player_gold = 0
    room = g.player.coin_room()
    add_gold_to_tile(g.ground_items, room + 9000, g.player.x, g.player.y)
    press(g, pygame.K_g, 'g')


@scene('menu_kit_valuables', 'Menus',
       'K, the Valuables tab: treasure with weight and worth (one kind valued by a '
       'trader, the others only by order of magnitude).', expect='kit')
def _(g):
    _treasure_pack(g)
    ruby = next(i for i in g.player.inventory if getattr(i, 'id', '') == 'treasure_burmese_ruby')
    ruby.count = 3
    g.player.appraised_treasure.add('treasure_saxon_brooch')
    press(g, pygame.K_k, 'k')
    g._kit_tab = [t[1] for t in g._KIT_TABS].index('valuables')
    g._kit_sel = 0


@scene('lore_treasure', 'Lore', 'X / lore on a piece of treasure: its dossier and worth.',
       expect='lore', key=True)
def _(g):
    _treasure_pack(g)
    g._lore_subject = next(i for i in g.player.inventory if getattr(i, 'item_class', '') == 'treasure')
    g.state = _S().STATE_LORE


@scene('menu_encyclopedia_treasure', 'Menus',
       'B, k: the Treasure pages, Enter on one (kinds the hero has held; worth once valued).',
       expect='encyclopedia', key=True)
def _(g):
    g.player.seen_item_ids.update(('treasure_burmese_ruby', 'treasure_arras_tapestry',
                                   'treasure_viking_arm_ring'))
    g.player.appraised_treasure.add('treasure_arras_tapestry')
    press(g, pygame.K_b)
    press(g, pygame.K_k, 'k')
    press(g, pygame.K_RETURN)


@scene('menu_encyclopedia_wonders', 'Menus',
       "B, l: the Wonders pages (the Soul Spheres the hero knows and the Draught of "
       "Mimir's Well), Enter on the Draught.", expect='encyclopedia')
def _(g):
    from pet_system import spheres
    g.player.known_item_ids.update(list(spheres())[:3])
    g.player.seen_item_ids.add('draught_of_mimir')
    press(g, pygame.K_b)
    press(g, pygame.K_l, 'l')
    g.encyclopedia_selection = next(i for i, e in enumerate(g.encyclopedia_entries)
                                    if e['_id'] == 'draught_of_mimir')
    press(g, pygame.K_RETURN)


@scene('menu_encyclopedia_wonders_sphere', 'Menus',
       "B, l, Enter on a Soul Sphere the hero has thrown: its page, art and lore.",
       expect='encyclopedia')
def _(g):
    from pet_system import spheres
    g.player.known_item_ids.update(spheres())
    press(g, pygame.K_b)
    press(g, pygame.K_l, 'l')
    press(g, pygame.K_RETURN)


@scene('lore_draught', 'Lore', "X / lore on the Draught of Mimir's Well (bought from a deep trader).",
       expect='lore')
def _(g):
    from items import make_item_by_id
    d = make_item_by_id('potion', 'draught_of_mimir')
    g.player.inventory.append(d)
    g._lore_subject = d
    g.state = _S().STATE_LORE


def _npc_monster(g, enc):
    from monster import Monster
    defs = _monster_defs()
    kind = enc.get('monster_id') or enc.get('sprite') or 'giant_rat'
    d = defs.get(kind) or next(iter(defs.values()))
    x, y = _free_tiles_near(g, 1, 1)[0]
    m = Monster({**d, 'id': kind}, x, y)
    m._npc_encounter_tag = enc['tag']
    g.monsters.append(m)
    return m


@scene('npc_encounter', 'Encounters', 'Bump a moral-choice NPC: their story.', expect='npc_encounter')
def _(g):
    enc = next(iter(sorted(g._npc_encounter_levels.items())))[1]
    g._start_npc_encounter(_npc_monster(g, enc))


@scene('npc_encounter_options', 'Encounters', 'NPC encounter, Enter: the choices.', expect='npc_encounter')
def _(g):
    enc = next(iter(sorted(g._npc_encounter_levels.items())))[1]
    g._start_npc_encounter(_npc_monster(g, enc))
    press(g, pygame.K_RETURN)


@scene('npc_flavor', 'Encounters', 'Bump a flavour (non-karmic) NPC.', expect='npc_encounter')
def _(g):
    if g._flavor_encounter_levels:
        enc = next(iter(sorted(g._flavor_encounter_levels.items())))[1]
    else:
        # With the Road on, story slots bind on arrival: nothing is planned
        # at run start, so show the first story the Road could place.
        import flavor_encounters
        enc = next(e for e in flavor_encounters.FLAVOR_ENCOUNTERS
                   if not e.get('callback_only') and not e.get('requires'))
    m = _npc_monster(g, enc)
    m._flavor_encounter_tag = enc['tag']
    g._start_flavor_encounter(m)


def _green_chapel(g):
    """The Green Chapel (C24): a hero who kept Lady Bertilak's girdle secret,
    wearing it, meets the Green Knight at his chapel (its own art)."""
    import deeds
    import economy
    import flavor_encounters
    from items import make_item_by_id
    deeds.record(deeds.ensure_register(g), 'wrong.kept_girdle', floor=66, block=7,
                 source='flv_green_girdle')
    g.player.armor_slots[4] = make_item_by_id('armor', 'green_girdle')
    enc = economy.price_encounter(copy.deepcopy(next(
        e for e in flavor_encounters.FLAVOR_ENCOUNTERS if e['tag'] == 'flv_green_chapel')))
    g._flavor_encounter_levels[g.dungeon_level] = enc
    m = _npc_monster(g, {'tag': enc['tag'], 'monster_id': enc['sprite_id']})
    m._npc_encounter_tag = None
    m._flavor_encounter_tag = enc['tag']
    g._start_flavor_encounter(m)


@scene('green_chapel_on_map', 'Encounters',
       'The Green Knight at his chapel on floor 70, on the map (close zoom).', expect='player')
def _(g):
    import deeds
    import economy
    import flavor_encounters
    from items import make_item_by_id
    deeds.record(deeds.ensure_register(g), 'wrong.kept_girdle', floor=66, block=7,
                 source='flv_green_girdle')
    g.player.armor_slots[4] = make_item_by_id('armor', 'green_girdle')
    enc = economy.price_encounter(copy.deepcopy(next(
        e for e in flavor_encounters.FLAVOR_ENCOUNTERS if e['tag'] == 'flv_green_chapel')))
    g._flavor_encounter_levels[70] = enc
    # The chapel's floor holds no other scene: a run-start scene the Road
    # aimed at floor 70 (Heimdall's watch, 70-78) would take the floor first.
    reg = deeds.ensure_register(g)
    reg['pending'] = [p for p in reg.get('pending', ()) if p.get('target') != 70]
    g._change_level(70, enter_from_top=True)
    k = next(m for m in g.monsters if getattr(m, '_flavor_encounter_tag', None) == enc['tag'])
    near = [(k.x + dx, k.y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    near = [t for t in near if g.dungeon.is_walkable(*t)]
    g.monsters[:] = [m for m in g.monsters if m is k or max(abs(m.x - k.x), abs(m.y - k.y)) > 8]
    # The chapel's hollow, not the floor's loot: the In Sight list stays on him.
    g.ground_items[:] = [i for i in g.ground_items
                         if max(abs(i.x - k.x), abs(i.y - k.y)) > 8]
    g.player.x, g.player.y = near[0]
    g.zoom_mode = 'close'
    g._refresh_fov()


@scene('green_chapel', 'Encounters', 'The Green Chapel (C24): the Green Knight waits.',
       expect='npc_encounter')
def _(g):
    _green_chapel(g)


@scene('green_chapel_nick', 'Encounters', 'Green Chapel: kneel, the three swings and the nick.',
       expect='npc_encounter')
def _(g):
    _green_chapel(g)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)


@scene('green_chapel_choice', 'Encounters', 'Green Chapel: after the nick, confess or bluster.',
       expect='npc_encounter')
def _(g):
    _green_chapel(g)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)
    press(g, pygame.K_RETURN)


@scene('green_chapel_forgiven', 'Encounters', 'Green Chapel: the truth told, the Knight laughs.',
       expect='npc_encounter')
def _(g):
    _green_chapel(g)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)


@scene('cow_encounter', 'Encounters', 'Bump the secret cow.', expect='cow_encounter')
def _(g):
    from monster import Monster
    defs = _monster_defs()
    d = defs.get('cow') or next(iter(defs.values()))
    x, y = _free_tiles_near(g, 1, 1)[0]
    cow = Monster({**d, 'id': 'cow'}, x, y)
    cow._npc_encounter_tag = '_cow_dialog'
    g.monsters.append(cow)
    g._start_cow_encounter(cow)


def _emberpup(g, fed=False, food=2):
    """The abandoned Emberpup, placed by the game's own spawner beside the
    hero, with some food in the pack."""
    import emberpup_encounter as ep
    from items import load_items, Food
    g._emberpup = {'floor': g.dungeon_level, 'spawned': False, 'outcome': None}
    g._maybe_spawn_emberpup(g.dungeon_level)
    pup = next(m for m in g.monsters if ep.is_emberpup(m))
    pup.x, pup.y = _free_tiles_near(g, 1, 1)[0]
    pup._emberpup_fed = fed
    if fed:
        # Earned (winning-build plan 3.8): fed three times, and the Bloomleaf
        # Cloak left over his rock.
        pup._emberpup_feeds = 3
        pup._emberpup_sheltered = True
        pup._emberpup_cloak = ep.make_cloak()
        pup.sprite_id = ep.sprite_of(pup)
    foods = [f for f in load_items('food') if isinstance(f, Food)]
    for f in foods[:food]:
        g.player.inventory.append(copy.copy(f))
    return pup


@scene('emberpup_story', 'Encounters', 'Bump the abandoned Emberpup (rare event, floors 3-8): its story.',
       expect='emberpup')
def _(g):
    g._start_emberpup_encounter(_emberpup(g))


@scene('emberpup_too_soon', 'Encounters', 'Emberpup fed a moment ago, bumped again: still eating.',
       expect='emberpup')
def _(g):
    pup = _emberpup(g)
    pup._emberpup_met = True
    pup._emberpup_feeds = 1
    g._emberpup.update({'fed_once': True, 'fed_turn': g.turn_count})
    g._start_emberpup_encounter(pup)


@scene('emberpup_options', 'Encounters', 'Emberpup, Enter: the five choices.', expect='emberpup')
def _(g):
    g._start_emberpup_encounter(_emberpup(g))
    press(g, pygame.K_RETURN)


@scene('emberpup_food', 'Encounters', 'Emberpup choices, 1: pick a food to give it.', expect='emberpup')
def _(g):
    g._start_emberpup_encounter(_emberpup(g))
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)


@scene('emberpup_fed', 'Encounters', 'Emberpup food list, a: it eats and warms up.', expect='emberpup')
def _(g):
    g._start_emberpup_encounter(_emberpup(g))
    press(g, pygame.K_RETURN)
    press(g, pygame.K_1)
    press(g, pygame.K_a)


@scene('emberpup_quiz', 'Encounters', 'Fed Emberpup, 4 ("I choose you!"): the animal quiz.',
       expect='quiz')
def _(g):
    g._start_emberpup_encounter(_emberpup(g, fed=True))
    press(g, pygame.K_RETURN)
    press(g, pygame.K_4)


@scene('emberpup_joins', 'Encounters', 'Emberpup quiz passed: it comes down off its rock.',
       expect='emberpup', notes='The quiz is ended as passed through QuizEngine._end.')
def _(g):
    g._start_emberpup_encounter(_emberpup(g, fed=True))
    press(g, pygame.K_RETURN)
    press(g, pygame.K_4)
    g.quiz_engine._end(success=True)


@scene('emberpup_name', 'Popups', 'Emberpup joined, Enter: name your Emberpup.',
       expect='pet_name_input', notes='The quiz is ended as passed through QuizEngine._end.')
def _(g):
    g._start_emberpup_encounter(_emberpup(g, fed=True))
    press(g, pygame.K_RETURN)
    press(g, pygame.K_4)
    g.quiz_engine._end(success=True)
    press(g, pygame.K_RETURN)


@scene('emberpup_on_map', 'Encounters', 'The abandoned Emberpup on its rock, on the map.',
       expect='player')
def _(g):
    _emberpup(g)


def _bococho_camp(g):
    """Gilt Varro's racing camp, set up by the game's own spawner on this
    floor, the hero beside the young Bococho (bococho_encounter.py)."""
    import bococho_encounter as bc
    g._bococho = dict(bc.old_save_state(), floor=g.dungeon_level, seed=7)
    g._maybe_spawn_bococho(g.dungeon_level)
    young = next(m for m in g.monsters if bc.is_young(m))
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        t = (young.x + dx, young.y + dy)
        if (g.dungeon.is_walkable(*t) and not any((m.x, m.y) == t for m in g.monsters)
                and t not in g.dungeon.__dict__.get('fixture_blocks', ())):
            g.player.x, g.player.y = t
            break
    for p in g.pets:
        p.x, p.y = g.player.x, g.player.y
        g._riding_place_beside(p)
    g._refresh_fov()
    return young


@scene('bococho_camp_on_map', 'Encounters',
       'The racing camp (one floor of 51-65): tether posts, the betting board, Varro, his '
       'birds and the young Bococho, on the map.', expect='player')
def _(g):
    _bococho_camp(g)
    g.zoom_mode = 'close'


@scene('bococho_story', 'Encounters', 'Bump the young Bococho at the racing camp: her story.',
       expect='bococho')
def _(g):
    g._bococho_open('young', _bococho_camp(g))


@scene('bococho_varro', 'Encounters',
       'The young Bococho trusts the hero; bump Gilt Varro, Enter: the challenge and its fee.',
       expect='bococho')
def _(g):
    import bococho_encounter as bc
    _bococho_camp(g)
    g._bococho['feeds'] = 2
    varro = next(m for m in g.monsters if bc.is_varro(m))
    g._bococho_open('varro', varro)
    press(g, pygame.K_RETURN)


def _bococho_race(g, legs=0):
    """The camp, her trust, the fee paid: the Underway Run, with ``legs``
    legs run (paced, a chain of 5 each; the outside lane on the cheat leg)."""
    import race as R
    _bococho_camp(g)
    g._bococho['feeds'] = 2
    g._enter_underway_run()
    press(g, pygame.K_RETURN)
    for _ in range(legs):
        lane = 'outside' if R.is_cheat_leg(g._race()) else 'inside'
        mode = 'sprint' if R.is_final_leg(g._race()) else 'pace'
        g._race_leg_done(5, mode, lane)
        press(g, pygame.K_RETURN)
    g.render()                  # (the panel's height frames the oval on the next frame)
    return g._race()


@scene('race_cheat_leg', 'Encounters',
       'The Underway Run, two legs run: the birds on the oval; leg 3, Varro\'s taunt (the tell), '
       'Sprint, Pace and the lane.', expect='race')
def _(g):
    _bococho_race(g, legs=2)


@scene('race_leg_result', 'Encounters', 'The Underway Run: a leg run, the commentary and where '
       'the birds stand.', expect='race')
def _(g):
    _bococho_race(g, legs=1)
    g._race_leg_done(6, 'pace', 'inside')
    g.render()


@scene('race_finish', 'Encounters', 'The Underway Run, the home straight run: the finish and '
       'the result.', expect='race')
def _(g):
    _bococho_race(g, legs=4)
    g._race_leg_done(6, 'sprint', 'inside')
    g.render()


def _bococho_pet(g, level=25):
    from pet_system import Pet
    x, y = _free_tiles_near(g, 1, 1)[0]
    pet = Pet('bococho', x, y, level=level)
    pet.nickname = 'Goldie'
    g.pets[:] = [pet]
    g._sync_saddlebags()
    return pet


@scene('riding_on_map', 'Play', 'Shift+R beside a grown Bococho: the hero in her saddle on the '
       'map, Riding on the Effects list.', expect='player')
def _(g):
    _bococho_pet(g)
    g.monsters = [m for m in g.monsters if not g._sees_monster(m)]
    g.handle_event(key_event(pygame.K_r, 'R', pygame.KMOD_SHIFT))
    g.zoom_mode = 'close'


@scene('menu_pet_bococho', 'Pets', 'Shift+P with the Bococho: her saddlebags, riding and the '
       'Mount key on her card.', expect='pet_menu')
def _(g):
    _bococho_pet(g)
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


def _black_knight(g, hits=0):
    """Down to floor 17 with the Black Knight on it (the game's own spawner
    builds his bridge), the hero beside him, close zoom, `hits` blows struck
    (one an action)."""
    import black_knight as bk
    g._black_knight = {'floor': 17, 'spawned': False, 'outcome': None, 'sword_dropped': False}
    g._change_level(17, enter_from_top=True)
    k = next(m for m in g.monsters if bk.is_black_knight(m))
    bt = getattr(g.dungeon, 'bridge_tiles', {}) or {}
    near = [(k.x + dx, k.y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    near = [t for t in near if g.dungeon.is_walkable(*t)]
    near.sort(key=lambda t: t not in bt)
    g.monsters[:] = [m for m in g.monsters if m is k or max(abs(m.x - k.x), abs(m.y - k.y)) > 8]
    g.player.x, g.player.y = near[0]
    g.zoom_mode = 'close'
    g._refresh_fov()
    g._advance_turn()                      # he sees you: "None shall pass."
    for _ in range(hits):
        k.take_damage(10 ** 6)
        g._advance_turn()
    return k


@scene('black_knight_bridge', 'Encounters',
       'The Black Knight on his bridge (rare event, floors 15-19): "None shall pass."', expect='player')
def _(g):
    _black_knight(g)


@scene('black_knight_one_arm', 'Encounters', 'Black Knight, one big hit: the left arm and shield are gone.',
       expect='player')
def _(g):
    _black_knight(g, 1)


@scene('black_knight_no_arms', 'Encounters', 'Black Knight, two hits: no arms, his sword on the bridge.',
       expect='player')
def _(g):
    _black_knight(g, 2)


@scene('black_knight_one_leg', 'Encounters', 'Black Knight, three hits: one leg, hopping.', expect='player')
def _(g):
    _black_knight(g, 3)


@scene('black_knight_torso', 'Encounters', 'Black Knight, five hits: a torso calling it a draw.',
       expect='player')
def _(g):
    _black_knight(g, 5)


def _clan_floor(g, fam, level, observe=True):
    """A floor held by one clan (Clan Marks), built by the game's own path for
    the QA key Shift+X (game_clan_marks._qa_clan_marks: the family forced as
    the floor's clan), the hero in the clan's seat as its Hunter (tier 4), so
    its traps in sight are found, and Observe read on one of its signs (the
    family named, its traps told)."""
    import clan_marks
    lm = g.level_mgr
    lm._qa_force_clan = fam
    lm._qa_rebuild = level
    g._change_level(level, enter_from_top=True, via='warp')
    d = g.dungeon
    seat = clan_marks.sign_rooms(d)[0]
    cx, cy = seat.center
    occ = {(m.x, m.y) for m in g.monsters if m.alive}
    spots = sorted(((x, y) for x in range(seat.x + 1, seat.x + seat.width - 1)
                    for y in range(seat.y + 1, seat.y + seat.height - 1)
                    if d.is_walkable(x, y) and (x, y) not in occ and (x, y) not in d.traps),
                   key=lambda t: (max(abs(t[0] - cx), abs(t[1] - cy)), t))
    g.player.x, g.player.y = spots[min(2, len(spots) - 1)]
    for p in g.pets:
        p.x, p.y = g.player.x, g.player.y
        g._riding_place_beside(p)
    g.player.family_lore_grants = dict(getattr(g.player, 'family_lore_grants', {}) or {}, **{fam: 4})
    # The seat and the ways round it remembered (as if walked), so the
    # whole camp shows, dimmed where the hero's sight does not reach.
    for x in range(seat.x - 4, seat.x + seat.width + 4):
        for y in range(seat.y - 4, seat.y + seat.height + 4):
            if d.in_bounds(x, y):
                d.explored.add((x, y))
    g.zoom_mode = 'medium'
    g._refresh_fov()
    # The log shows the clan's own lines: its clue, the Hunter's find, and
    # Observe on a sign (not the floor's other arrival lines).
    g.msg_log.clear()
    if d.clan_sign:
        g.add_message(d.clan_sign, 'info')
    g._clan_marks_turn()
    if observe:
        sign = sorted(p for p in clan_marks.marks_of(d) if p in g.visible
                      and clan_marks.mark_at(d, *p))
        if sign:
            import decor
            g.add_message(decor.look_line(d, *sign[0]), 'info')
            for line in g._clan_observe_lines(*sign[0]):
                g.add_message(line, 'info')


@scene('clan_goblin_camp', 'Encounters',
       'Clan Marks: a floor goblins hold, their war camp (fire, bedrolls, banner, gong), the hero '
       'their Hunter (Trap-Wise shows their snares).', expect='player')
def _(g):
    _clan_floor(g, 'goblinkin', 7)


@scene('clan_spider_nest', 'Encounters',
       'Clan Marks: a floor vermin hold, webs across the doorways of their nest.', expect='player')
def _(g):
    _clan_floor(g, 'vermin', 13)


@scene('clan_dragon_hoard', 'Encounters',
       "Clan Marks: a floor a dragon holds, its hoard, burned bones and scorch marks.", expect='player')
def _(g):
    _clan_floor(g, 'dragons', 45)


@scene('clan_risen_dead', 'Encounters',
       'Clan Marks: a floor the restless dead hold, their open graves and bones.', expect='player')
def _(g):
    _clan_floor(g, 'restless_dead', 25)


@scene('clan_fairy_court', 'Encounters',
       'Clan Marks: a floor the Fair Folk hold, their court and its little lights.', expect='player')
def _(g):
    _clan_floor(g, 'fair_folk', 33)


@scene('clan_ooze_sump', 'Encounters',
       'Clan Marks: a floor oozes hold, slime trails and picked bones.', expect='player')
def _(g):
    _clan_floor(g, 'oozes', 5)


@scene('mystery_approach', 'Encounters', 'Step onto a mystery altar (the Sphinx).', expect='mystery_approach')
def _(g):
    from mystery_system import MysteryAltar
    x, y = _free_tiles_near(g, 1, 1)[0]
    altar = MysteryAltar('sphinx', x, y)
    g.ground_items.append(altar)
    g._start_mystery(altar)


@scene('mystery_approach_tribute', 'Encounters',
       "Step onto the Oracle's Rift with too little coin and a gem: the card says what treasure "
       "the tribute would take (an altar gives no change).", expect='mystery_approach')
def _(g):
    import treasure
    from mystery_system import MysteryAltar
    x, y = _free_tiles_near(g, 1, 1)[0]
    altar = MysteryAltar('oracle', x, y)
    g.ground_items.append(altar)
    g.player_gold = 20
    g.player.inventory.append(treasure.make('treasure_burmese_ruby'))
    g._start_mystery(altar)


@scene('judgment', 'Encounters', 'L99: pray on the Altar of the Last Judgment.', expect='judgment')
def _(g):
    g.karma = 6
    g._resolve_judgment()


# -- Quizzes ----------------------------------------------------------------------

def _armor(g, heavy=False):
    """An armour from the pack: the first, or (heavy) the one needing the
    most right answers to put on."""
    from items import Armor
    pool = [i for i in g.player.inventory if isinstance(i, Armor)]
    if heavy:
        return max(pool, key=lambda i: getattr(i, 'equip_threshold', 1))
    return pool[0]


@scene('quiz_threshold_equip', 'Quiz', 'E, pick armour: geography THRESHOLD quiz (untimed).',
       expect='quiz', key=True)
def _(g):
    g._start_armor_quiz(_armor(g))


@scene('quiz_threshold_progress', 'Quiz', 'Heavy armour (threshold 2+) after one right answer: progress shown.',
       expect='quiz')
def _(g):
    g._start_armor_quiz(_armor(g, heavy=True))
    play_quiz(g, 'c')


@scene('quiz_result_wrong', 'Quiz', 'Armour quiz: the wrong-answer flash.', expect='quiz')
def _(g):
    g._start_armor_quiz(_armor(g))
    answer(g, False)


@scene('quiz_chain_combat', 'Quiz', 'Attack a monster: maths CHAIN quiz with the timer running.',
       expect='quiz', key=True)
def _(g):
    g._start_combat(g._capture_monster)
    g.update(g.quiz_engine.timer_seconds * 0.35)


@scene('quiz_confused_equip', 'Quiz',
       'Confused, E, pick armour: the geography quiz with its words still swimming (40% '
       'settled, quiz_engine.scramble_runs) and the Confused chip in the timer row.',
       expect='quiz', key=True)
def _(g):
    g.player.status_effects['confused'] = 5
    g._start_armor_quiz(_armor(g))
    g.update(g.quiz_engine.scramble_settle * 0.4)


@scene('quiz_confused_combat', 'Quiz',
       'Confused, attack a monster: the maths chain with its numbers swimming and the '
       'Confused chip before the clock.', expect='quiz')
def _(g):
    g.player.status_effects['confused'] = 5
    g._start_combat(g._capture_monster)
    g.update(0.3)


@scene('quiz_chain_x3', 'Quiz', 'Combat chain after three right answers (chain x3, rank badge).',
       expect='quiz')
def _(g):
    g._start_combat(g._capture_monster)
    play_quiz(g, 'ccc')


@scene('quiz_chain_correct_flash', 'Quiz', 'Combat chain: the right-answer flash.', expect='quiz')
def _(g):
    g._start_combat(g._capture_monster)
    answer(g, True)


@scene('quiz_escalator_prayer', 'Quiz', '\\, pick a prayer: theology ESCALATOR-CHAIN quiz.',
       expect='quiz', key=True)
def _(g):
    g._start_pray()
    press(g, pygame.K_1)


@scene('quiz_escalator_climbed', 'Quiz', 'Prayer quiz after two right answers (tier has escalated).',
       expect='quiz')
def _(g):
    g._start_pray()
    press(g, pygame.K_1)
    play_quiz(g, 'cc')


@scene('quiz_recall_lore', 'Quiz', 'N: Recall Lore, trivia escalator chain.', expect='quiz')
def _(g):
    press(g, pygame.K_n)


@scene('quiz_mimir_draught', 'Quiz',
       "Q, drink the Draught of Mimir's Well: one philosophy or theology question at tier 4 "
       "(right, +1 WIS for good; wrong, the draught is wasted).", expect='quiz')
def _(g):
    from items import make_item_by_id
    d = make_item_by_id('potion', 'draught_of_mimir')
    g.player.inventory.append(d)
    g._open_quaff_menu()
    g._quaff_sel = g.quaff_menu_items.index(d)
    press(g, pygame.K_RETURN)


@scene('quiz_identify', 'Quiz', 'I, pick an item: philosophy identify question.', expect='quiz')
def _(g):
    press(g, pygame.K_i)
    press(g, pygame.K_RETURN)


@scene('quiz_cook', 'Quiz', 'C, pick an ingredient: cooking question.', expect='quiz')
def _(g):
    press(g, pygame.K_c)
    press(g, pygame.K_RETURN)


@scene('quiz_harvest', 'Quiz', 'H on a corpse: animal harvest question.', expect='quiz')
def _(g):
    from items import Corpse
    c = Corpse('giant rat', 'giant_rat', g.player.x, g.player.y)
    g.ground_items.append(c)
    press(g, pygame.K_h)


def _quiz_with_blurb(g):
    """Start the armour quiz; if the drawn question has no context blurb,
    answer it and look at the next (the real flow), until one does."""
    from quiz_engine import QuizState
    for subject_try in range(8):
        g._start_armor_quiz(_armor(g)) if subject_try == 0 else None
        qe = g.quiz_engine
        if qe.state == QuizState.ASKING and qe.current_context_blurb():
            return True
        if qe.state == QuizState.ASKING:
            answer(g, True)
            settle_quiz(g)
        else:
            return False
    return False


@scene('quiz_context_modal', 'Quiz', 'In a quiz, C: the topic context blurb (orientation).',
       expect='quiz_context', key=True)
def _(g):
    if not _quiz_with_blurb(g):
        # Recall Lore (trivia) and prayer (theology) are the other ladders.
        g.state = _S().STATE_PLAYER
        g._start_pray()
        press(g, pygame.K_1)
    press(g, pygame.K_c)


# -- Results after a quiz -------------------------------------------------------

@scene('result_recall_lore', 'Lore', 'N, answer the trivia chain: the Recall Lore card.', expect='hint')
def _(g):
    press(g, pygame.K_n)
    play_quiz(g, 'ccw')


@scene('result_hack_reality', 'Popups', 'xyzzy, Y, answer the AI chain: Hack Reality result.',
       expect='hack_reality')
def _(g):
    press(g, pygame.K_BACKQUOTE)
    type_text(g, 'xyzzy')
    press(g, pygame.K_RETURN)
    press(g, pygame.K_y, 'y')
    play_quiz(g, 'ccw')


# -- The winning build's screens (bug bash round 2, 2026-11-13) ---------------------

@scene('shop_counter_mark', 'Encounters',
       "Y beside the armourer, Down to the mace he set out for what walks below: the Buy "
       "tab's counter mark (domain_counters.py).", expect='shop')
def _(g):
    import domain_counters
    import traders
    from economy import merchant_price
    m = _merchant(g, 'armourer')
    defn = traders.kind_def('armourer')
    marked = [w for w, info in domain_counters.stall_counters(defn, 5, random.Random(SEED))
              if info.get('marked')]
    for w in marked:
        m.stock.insert(0, w)
        m.prices.insert(0, merchant_price(w, 5, defn.get('markup', 1.0)))
    press(g, pygame.K_y)


@scene('menu_pet_cloaked', 'Pets',
       "Shift+P with the Emberpup who was given the Bloomleaf Cloak: his card says he wears it, "
       "and his picture is the cloaked one.", expect='pet_menu')
def _(g):
    from pet_system import Pet
    pup = Pet('fire', g.pets[0].x, g.pets[0].y)
    pup.nickname = 'Ember'
    pup.bloomleaf = True
    g.pets[:] = [pup]
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


def _pet_scene(g, species, level, *, nickname='', bloomleaf=False):
    """The pet panel (Shift+P) on one companion of ``species`` at ``level``
    (its stage follows the level: pet_system._EVOLVE_1 / _EVOLVE_2)."""
    from pet_system import Pet
    pet = Pet(species, g.pets[0].x, g.pets[0].y, level=level)
    pet.nickname = nickname
    pet.bloomleaf = bloomleaf
    g.pets[:] = [pet]
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


@scene('menu_pet_plain', 'Pets',
       'Shift+P with a Seedling just hatched (no evolution yet): its picture heads the card.',
       expect='pet_menu')
def _(g):
    _pet_scene(g, 'plant', 1)


@scene('menu_pet_final_stage', 'Pets',
       'Shift+P with a Torrentoise (the water line\'s last stage): the picture is the stage it '
       'has grown to.', expect='pet_menu')
def _(g):
    _pet_scene(g, 'water', 60, nickname='Bubbles')


@scene('menu_pet_cloaked_evolved', 'Pets',
       'Shift+P with the cloaked Emberpup grown into a Flamescale: still in the Bloomleaf Cloak.',
       expect='pet_menu')
def _(g):
    _pet_scene(g, 'fire', 25, nickname='Ember', bloomleaf=True)


@scene('menu_pet_cloaked_final', 'Pets',
       'Shift+P with the cloaked Emberpup grown into an Infernodrake: the cloak grew with him.',
       expect='pet_menu')
def _(g):
    _pet_scene(g, 'fire', 60, nickname='Ember', bloomleaf=True)


@scene('menu_pet_mooble', 'Pets',
       'Shift+P with Pip the Mooble Troupe-Leader (RARE_PETS_PLAN section 2): his picture, '
       'his mana gift, the Dance of the Dark and the lifted hindrance on his card.',
       expect='pet_menu')
def _(g):
    _pet_scene(g, 'mooble', 60, nickname='Pip')


def _mooble(g, fed=False):
    """The Mooble in his side cave on this floor, set down by the game's own
    spawner, the hero in the cave beside him; met, and given his tart when
    ``fed``."""
    import mooble_encounter as mo
    g._mooble = {'floor': g.dungeon_level, 'spawned': False, 'outcome': None, 'seed': 7}
    g._maybe_spawn_mooble(g.dungeon_level)
    m = g._mooble_here()
    cave = getattr(m, '_mooble_cave', None)
    if cave:
        g.player.x, g.player.y = cave['centre']
    else:
        m.x, m.y = _free_tiles_near(g, 1, 1)[0]
    if fed:
        m._mooble_met = True
        m._mooble_tart = True
        m.sprite_id = mo.sprite_of(m)
    return m


def _mooble_dance(g, mode, at_step, hits):
    """His dance screen at the frozen clock, ``at_step`` steps into the
    response (or into his call, with a negative number), the first ``hits``
    response steps pressed on time."""
    import rhythm
    m = _mooble(g, fed=True)
    m._mooble_dances = 1                       # the second visit: six steps at 95
    g._start_mooble_encounter(m)
    press(g, pygame.K_1 if mode == 'practice' else pygame.K_2)
    press(g, pygame.K_SPACE)
    md = g._mdance
    tl = md['tl']
    if at_step >= 0:
        when = tl['response'][at_step][0] + 20
    else:
        when = tl['call'][-at_step - 1][0] + 20
    md['t0'] = FROZEN_TICKS_MS - int(when)
    md['presses'] = rhythm.on_time(tl['response'][:hits])
    md['beat_played'] = int(when // tl['beat_ms'])
    md['step_played'] = len(tl['call']) - 1


@scene('mooble_story', 'Encounters',
       'Bump the Mooble in his side cave (every run, floors 31-45): his story, and the tart he misses.',
       expect='mooble')
def _(g):
    g._start_mooble_encounter(_mooble(g))


@scene('mooble_options', 'Encounters',
       'The Mooble off his ledge after his Starnut Tart: practise, dance-off, the tart, "I choose you".',
       expect='mooble')
def _(g):
    g._start_mooble_encounter(_mooble(g, fed=True))


@scene('mooble_practice', 'Encounters',
       'His dance, Practise: the hero echoing his phrase, two steps judged, the third lighting up.',
       expect='mooble_dance')
def _(g):
    _mooble_dance(g, 'practice', at_step=2, hits=2)


@scene('mooble_dance_off', 'Encounters',
       'His dance, the Dance-off: he dances his phrase (his call), the arrows lighting as they come.',
       expect='mooble_dance')
def _(g):
    _mooble_dance(g, 'dance', at_step=-3, hits=0)


@scene('mooble_too_soon', 'Encounters',
       'The Mooble bumped soon after a dance-off: his line says the dance-off waits; practice is still on offer.',
       expect='mooble')
def _(g):
    m = _mooble(g, fed=True)
    m._mooble_dances = 1
    g._mooble['last_turn'] = g.turn_count
    g._start_mooble_encounter(m)


def _mooble_special(g, at_step, hits):
    """Pip the Mooble Dancer's Dance of the Dark from the pet menu (Shift+P,
    S, Enter) at the frozen clock, ``at_step`` steps in, the first ``hits``
    pressed on time (the scene's own monsters are the ones he holds)."""
    import rhythm
    from pet_system import Pet
    pet = Pet('mooble', g.pets[0].x, g.pets[0].y, level=30)
    pet.nickname = 'Pip'
    g.pets[:] = [pet]
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))
    press(g, pygame.K_s, 's')
    press(g, pygame.K_RETURN)
    md = g._mdance
    tl = md['tl']
    when = tl['response'][at_step][0] + 20
    md['t0'] = FROZEN_TICKS_MS - int(when)
    md['presses'] = rhythm.on_time(tl['response'][:hits])
    md['beat_played'] = int(when // tl['beat_ms'])
    return md


@scene('mooble_special', 'Pets',
       "Shift+P, S, Enter with the Mooble: the Dance of the Dark is danced, a count-in then his "
       "phrase lit as it comes (no practice).", expect='mooble_dance')
def _(g):
    _mooble_special(g, at_step=3, hits=3)


@scene('mooble_special_result', 'Pets',
       'The Dance of the Dark danced: how well it went, and how far, how long and how many it held.',
       expect='mooble_dance')
def _(g):
    md = _mooble_special(g, at_step=0, hits=0)
    import rhythm
    md['presses'] = rhythm.on_time(md['tl']['response'][:4])
    g._mooble_dance_finish()


@scene('mooble_dance_result', 'Encounters',
       'A dance-off danced through: the result and the pass mark.',
       expect='mooble_dance')
def _(g):
    _mooble_dance(g, 'dance', at_step=-1, hits=0)
    md = g._mdance
    import rhythm
    md['presses'] = rhythm.on_time(md['tl']['response'][:5])
    g._mooble_dance_finish()


def _sk_dance(g, fallen=0, mode='dance'):
    """The Stray Kids' dance-off on the Zombie Stage: the hero at the edge of
    the stage, the announcement made, the first ``fallen`` of the band
    already danced down, and the dance screen open on the round now
    (``mode`` 'practice': the dance-off's card; 'dance': the round's card)."""
    import stray_kids
    g._enter_stray_kids_stage()
    g.pets[:] = []
    g.player.x, g.player.y = stray_kids.stage_edge(g.dungeon)
    g._refresh_fov()
    for m in stray_kids.the_band(g.monsters)[:fallen]:
        g._sk_fall(m)
    g._stray_kids_state()['challenge'] = 'made'
    g._sk_open_dance(mode)
    return g._mdance


def _sk_round_at(g, md, at_step, hits):
    """Space on the round's card, then the frozen clock ``at_step`` steps
    into the hero's turn (or into the leader's call, with a negative
    number), the first ``hits`` of his steps pressed on time."""
    import rhythm
    press(g, pygame.K_SPACE)
    tl = md['tl']
    when = (tl['response'][at_step][0] if at_step >= 0 else tl['call'][-at_step - 1][0]) + 20
    md['t0'] = FROZEN_TICKS_MS - int(when)
    md['presses'] = rhythm.on_time(tl['response'][:hits])
    md['beat_played'] = int(when // tl['beat_ms'])
    md['step_played'] = len(tl['call']) - 1


@scene('sk_dance_announce', 'Play',
       'The hero sets foot on the Zombie Stage: the band strikes a pose and the kill banner\'s look '
       'fills the map: "B-B-B-BOSS BATTLE! DANCE OFF!".', expect='player')
def _(g):
    import stray_kids
    g._enter_stray_kids_stage()
    g.pets[:] = []
    g.player.x, g.player.y = stray_kids.stage_edge(g.dungeon)
    g._refresh_fov()
    g._advance_turn()
    banner = g.effects_runtime.handlers['dance_off_banner']
    banner._elapsed_ms = banner._total_ms * 0.4        # (held: the banner at its full)


@scene('sk_dance_card', 'Encounters',
       "The Stray Kids' dance-off card, once the banner is over: Simon Says, practise as often "
       'as you like, or the dance-off.', expect='mooble_dance')
def _(g):
    _sk_dance(g, mode='practice')


@scene('sk_dance_round', 'Encounters',
       'A dance-off round in progress: Changbin leads round 3 (two of the band danced down), the '
       "hero's turn from memory, two steps judged.", expect='mooble_dance')
def _(g):
    md = _sk_dance(g, fallen=2)
    _sk_round_at(g, md, at_step=2, hits=2)


@scene('sk_dance_roast', 'Encounters',
       'A dance-off round lost: the leader\'s roast, his song stuck in the hero\'s head, a strike gone.',
       expect='mooble_dance')
def _(g):
    md = _sk_dance(g, fallen=1)
    _sk_round_at(g, md, at_step=0, hits=1)
    g._mooble_dance_finish()


@scene('sk_dance_won', 'Encounters',
       'The last round won: I.N crumbles into glitter, the last of the band.',
       expect='mooble_dance')
def _(g):
    import rhythm
    md = _sk_dance(g, fallen=7)
    _sk_round_at(g, md, at_step=0, hits=0)
    md['presses'] = rhythm.on_time(md['tl']['response'])
    g._mooble_dance_finish()


@scene('menu_pet_shep', 'Pets',
       'Shift+P with Shep the Legend (the longest card: his rescue and his growl), hatched '
       'from a Master Hearth Sphere.', expect='pet_menu')
def _(g):
    from pet_system import Pet
    shep = Pet('shep', g.pets[0].x, g.pets[0].y, level=60)
    shep.hatch_sphere = 'master_hearth_sphere'
    g.pets[:] = [shep]
    g.handle_event(key_event(pygame.K_p, 'P', pygame.KMOD_SHIFT))


def _longest_hint():
    import json
    from paths import data_path
    with open(data_path('data', 'hints.json'), encoding='utf-8') as f:
        pool = json.load(f)
    return max(((int(t), h) for t, lst in pool.items() for h in lst), key=lambda x: len(x[1]))


@scene('result_recall_lore_longest', 'Lore',
       'The Recall Lore card holding the longest hint in data/hints.json (the hint '
       'list redone 2026-11-14: Recall Lore is a random hint, never about a creature).',
       expect='hint')
def _(g):
    tier, hint = _longest_hint()
    g._lore_hint_text = hint
    g._lore_hint_chain = tier
    g.player.recall_lore_cooldown = 50 + 15 * tier
    g.state = _S().STATE_HINT


@scene('menu_lore_hints', 'Menus',
       'B, Lore Hints with three hints recalled, the longest selected: the list rows in '
       'the hints\' own case and the whole hint on the page.', expect='encyclopedia')
def _(g):
    import json
    from paths import data_path
    with open(data_path('data', 'hints.json'), encoding='utf-8') as f:
        pool = json.load(f)
    g._recalled_hints = [pool['1'][0], _longest_hint()[1], pool['3'][0]]
    press(g, pygame.K_b)
    press(g, pygame.K_i)
    g.encyclopedia_selection = 1


@scene('play_probing_lines', 'Play',
       'Z, the Wand of Probing on the troll in view: its health and what it is made of, '
       'then "You learn the ways of the Troll." (a probe teaches the kind, 2026-11-14), '
       'in the message log.', expect='player')
def _(g):
    from items import load_items
    g.monsters[:] = []
    troll = _add_monster(g, ('troll',))
    g._refresh_fov()
    wand = copy.copy(next(w for w in load_items('wand') if getattr(w, 'effect', '') == 'probing'))
    g._wand_override_target = troll
    g._apply_wand_effect(wand)
    g._wand_override_target = None


@scene('play_probing_skeleton', 'Play',
       'Z, the Wand of Probing on a skeleton: its rows one a line in the message log (Weak To, '
       'the eight Bane Materials, Resists, Both At Once, Immune To).', expect='player')
def _(g):
    from items import load_items
    g.monsters[:] = []
    skel = _add_monster(g, ('skeleton',))
    g._refresh_fov()
    wand = copy.copy(next(w for w in load_items('wand') if getattr(w, 'effect', '') == 'probing'))
    g._wand_override_target = skel
    g._apply_wand_effect(wand)
    g._wand_override_target = None


@scene('play_old_nickel', 'Play',
       'Old Nickel, the kobold in the Bloomleaf Cloak, a few steps off in the same room: '
       "his first-sight sign and the false friend's first offer, floating over him (close zoom).", expect='player')
def _(g):
    import emberpup_encounter as ep
    import old_nickel
    from monster import Monster
    g.monsters[:] = []
    spot = (_free_tiles_near(g, 3, 4) or _free_tiles_near(g, 2, 2))[0]
    m = Monster(ep.wearer_defn(), *spot)
    room = ep._room_of(g.dungeon.rooms, *spot)
    m._wary_home = ep.home_of(room) if room is not None else None
    m._hoard = spot
    g.monsters.append(m)
    g.zoom_mode = 'close'
    g._refresh_fov()
    for _ in range(3):                      # (a hasted hero's turn is half a round)
        if old_nickel.voice(m).get('sight'):
            break
        g._advance_turn()


@scene('play_stray_kids_stage', 'Play',
       'Touch the Stray Kids idol twice: the Zombie Stage, the band on it (close zoom).',
       expect='player')
def _(g):
    g._enter_stray_kids_stage()
    g.zoom_mode = 'close'
    g._refresh_fov()
    g._advance_turn()


@scene('menu_charsheet_body_profile', 'Menus',
       '@ on the Body row in a known iron breastplate: the armour profile on the item card '
       '(what its build and metal do to a blow).', expect='character_sheet')
def _(g):
    from items import instantiate_armor, ARMOR_SLOTS
    import known_by_hand as kbh
    p = g.player
    plate = instantiate_armor('breastplate', 'ring_iron')
    plate.id_level = 5
    plate.buc_known = True
    kbh.learn(p, plate)
    p.armor_slots[ARMOR_SLOTS.index('body')] = plate
    g.handle_event(key_event(pygame.K_2, '@', pygame.KMOD_SHIFT))
    g._charsheet_loadout_idx = next(i for i, e in enumerate(g._charsheet_loadout_entries())
                                    if e['item'] is plate)


@scene('menu_help_quizzes', 'Menus', '?, Tab: the help screen, How Quizzes Work.', expect='help')
def _(g):
    press(g, pygame.K_SLASH, '?')
    press(g, pygame.K_TAB)


@scene('menu_help_quizzes_lore', 'Menus', '?, Tab, PgDn x3: How Quizzes Work at Recall Lore '
       '(a random hint, never about a creature; studying and the Wand of Probing teach a kind).',
       expect='help')
def _(g):
    press(g, pygame.K_SLASH, '?')
    press(g, pygame.K_TAB)
    for _ in range(3):
        press(g, pygame.K_PAGEDOWN)


@scene('menu_help_gear', 'Menus', '?, Tab, Tab: the help screen, Gear and Load (the Kit and '
       '@ keys, dressing, the weapon At Your Back, the Loadouts, the arsenal, the load tiers).',
       expect='help')
def _(g):
    press(g, pygame.K_SLASH, '?')
    press(g, pygame.K_TAB)
    press(g, pygame.K_TAB)


@scene('menu_help_gear_end', 'Menus', '?, Tab, Tab, End: Gear and Load scrolled to its end '
       '(the coatings, flasks and stance, and the four load tiers).', expect='help')
def _(g):
    press(g, pygame.K_SLASH, '?')
    press(g, pygame.K_TAB)
    press(g, pygame.K_TAB)
    press(g, pygame.K_END)


# -- Endings ------------------------------------------------------------------------

def _die(g, reason):
    g.defeat_reason = reason
    g.player.hp = 0
    g._on_game_over()
    g.state = _S().STATE_DEAD


@scene('end_death', 'Endings', 'Die in combat: death screen.', expect='dead', key=True)
def _(g):
    _die(g, 'died')


@scene('end_starved', 'Endings', 'Starve: death screen (starved).', expect='dead')
def _(g):
    _die(g, 'starved')


@scene('end_fled', 'Endings', 'Abandon the quest: death screen (fled).', expect='dead')
def _(g):
    _die(g, 'fled')


@scene('end_review_missed', 'Endings', 'Death screen, R: review the questions you missed.',
       expect='review_missed')
def _(g):
    _die(g, 'died')
    press(g, pygame.K_r)


@scene('end_your_story', 'Endings', 'Death screen, S: Your Story (promises, highlights, '
       'Roads Not Taken from this run).', expect='dead', key=True)
def _(g):
    _story_run(g)
    _die(g, 'died')
    press(g, pygame.K_s, 's')


@scene('end_your_story_empty', 'Endings', 'Death screen, S: Your Story of a run with no '
       'promises and nobody met.', expect='dead')
def _(g):
    _die(g, 'died')
    press(g, pygame.K_s, 's')


@scene('end_victory', 'Endings', 'Leave with the Philosopher\'s Stone: victory screen.', expect='victory')
def _(g):
    g._on_game_over(leave_bones=False)
    g.state = _S().STATE_VICTORY


@scene('end_victory_abyss', 'Endings', 'The secret Abyss ending: victory screen variant.', expect='victory')
def _(g):
    g._secret_victory = True
    g._on_game_over(leave_bones=False)
    g.state = _S().STATE_VICTORY


@scene('end_your_story_victory', 'Endings', 'Victory screen, S: Your Story.', expect='victory')
def _(g):
    _story_run(g)
    g._on_game_over(leave_bones=False)
    g.state = _S().STATE_VICTORY
    press(g, pygame.K_s, 's')


# ---------------------------------------------------------------------------
# Frame time (the performance gate)
# ---------------------------------------------------------------------------

# A long, two-line-at-1080p log message: the worst case for the message log,
# which used to re-wrap every entry every frame (FOUNDATION_REVIEW.md 2.2).
FULL_LOG_TEXT = ("You strike the cave troll with the Sword of Saint Michael for 23 damage; "
                 "it reels back, howling, and the torchlight shudders across the wet stone "
                 "of the Labyrinth of Echoes as its blood hisses on the floor.")


def fill_log(g, n: int = 60) -> None:
    """Fill the message log to its cap with long messages."""
    kinds = ('info', 'success', 'warning', 'danger', 'loot')
    for i in range(n):
        g.add_message(f"{FULL_LOG_TEXT} ({i})", kinds[i % len(kinds)])


def time_scene(sc: Scene, size, frames: int = 7, full_log: bool = True) -> dict:
    """Build the scene untraced on the real display surface, draw one warm-up
    frame, then time ``frames`` more, each INCLUDING ``pygame.display.flip()``
    (what the game loop does after drawing). Returns, in ms:

    * ``median`` / ``max``: steady-state frames (render + flip). The first
      (warm-up) frame is excluded: it pays one-off costs (font glyphs, the
      overlay surface, the log wrap). The rule that nothing is LOADED on a
      draw is guarded separately (test_ui_theme
      ``test_key_screens_draw_with_a_full_kit_and_the_quiz_never_loads_art``).
    * ``warm``: that first frame.
    * ``flip``: median of the flip alone. Under the SDL dummy driver this is
      the cost of SDL's software present path only (near zero); a real
      GPU / compositor present is not measurable headless.

    Must run inside ``harness(trace=False)``."""
    screen = make_screen(size, trace=False)
    reset_sandbox()
    reseed()
    times, flips = [], []
    if sc.kind == 'game':
        g = build_game(screen, size)
        sc.setup(g)
        if sc.expect_state and g.state != sc.expect_state:
            raise RuntimeError(f"setup reached state {g.state!r}, expected {sc.expect_state!r}")
        if full_log:
            fill_log(g)

        def frame():
            g.render()
    else:
        obj = sc.setup(screen)

        def frame():
            pygame.event.clear()
            _run_one_frame(lambda: obj.run(FakeClock()))
    flip = pygame.display.flip
    # The garbage collector is paused while frames are timed (and run once
    # before): a GC pass triggered by whatever the test process allocated
    # earlier is noise, not the screen's draw cost.
    import gc
    gc.collect()
    gc_was_on = gc.isenabled()
    gc.disable()
    try:
        for _ in range(frames + 1):
            t0 = time.perf_counter()
            frame()
            t1 = time.perf_counter()
            flip()
            t2 = time.perf_counter()
            times.append((t2 - t0) * 1000.0)
            flips.append((t2 - t1) * 1000.0)
    finally:
        if gc_was_on:
            gc.enable()
    warm, rest = times[0], sorted(times[1:])
    fl = sorted(flips[1:])
    return {'warm': warm, 'median': rest[len(rest) // 2], 'max': rest[-1],
            'flip': fl[len(fl) // 2]}


def calibration_ms(reps: int = 15) -> float:
    """Median ms of a fixed, frame-like pygame workload (fills, a
    full-surface alpha blit, rects, 40 lines of text) at 2560x1440. It slows
    down with the machine (another process hogging the CPU or memory bus,
    battery saver) the same way a screen does, so the frame-time gate
    scales its budgets by ``calibration_ms() / reference`` and a busy
    machine cannot fail it; a screen that got slower relative to this
    workload still does."""
    import fantasy_ui
    W, H = 2560, 1440
    dst = pygame.Surface((W, H))
    wash = pygame.Surface((W, H), pygame.SRCALPHA)
    wash.fill((0, 0, 0, 190))
    font = fantasy_ui.get_font('body', 20, unscaled=True)   # fixed work at any UI scale
    line = "You strike the cave troll with the Sword of Saint Michael for 23 damage."
    times = []
    for i in range(reps + 1):
        t0 = time.perf_counter()
        dst.fill((12, 14, 30))
        dst.blit(wash, (0, 0))
        for k in range(20):
            pygame.draw.rect(dst, (200, 160, 40), (40 + k * 60, 100, 300, 200), 2,
                             border_radius=4)
            dst.fill((20, 24, 50), (60 + k * 60, 120, 260, 160))
        for k in range(40):
            dst.blit(font.render(f"{line} {k}", True, (230, 220, 190)), (60, 300 + k * 26))
        times.append((time.perf_counter() - t0) * 1000.0)
    rest = sorted(times[1:])
    return rest[len(rest) // 2]


def time_scenes(scenes, sizes, frames: int = 7, verbose: bool = True) -> dict:
    """{(scene name, size): timing dict} for every scene at every size."""
    out = {}
    with harness(trace=False):
        for size in sizes:
            for sc in scenes:
                r = time_scene(sc, size, frames)
                out[(sc.name, size)] = r
                if verbose:
                    print(f"  {size_tag(size):>9}  {sc.name:<28} median {r['median']:6.2f} ms"
                          f"   max {r['max']:6.2f}   first {r['warm']:6.2f}"
                          f"   flip {r['flip']:5.2f}")
    return out


# ---------------------------------------------------------------------------
# Capture
# ---------------------------------------------------------------------------

@dataclass
class Shot:
    scene: Scene
    size: tuple
    ok: bool
    path: Path | None = None
    error: str = ''
    state: str = ''
    outside: list = field(default_factory=list)
    surface: object = None


def render_scene(sc: Scene, size, measure_contrast: bool = False) -> tuple[TracingSurface, str]:
    """Build the scene at `size` and draw one frame; returns (screen, state).
    ``measure_contrast``: record the contrast under every text blit (slower).
    Must run inside harness()."""
    screen = make_screen(size)
    screen.measure_contrast = measure_contrast
    reset_sandbox()
    reseed()
    GLYPH_ICONS.clear()
    state = ''
    if sc.kind == 'game':
        g = build_game(screen, size)
        sc.setup(g)
        state = g.state
        if sc.expect_state and g.state != sc.expect_state:
            raise RuntimeError(f"setup reached state {g.state!r}, expected {sc.expect_state!r}")
        screen.reset_trace()
        g.render()
    else:
        sc.setup(screen)
        state = sc.kind
    return screen, state


def is_blank(surf) -> bool:
    """True if the frame is (nearly) a single flat colour."""
    small = pygame.transform.scale(surf, (64, 36))
    cols = {small.get_at((x, y))[:3] for x in range(64) for y in range(36)}
    return len(cols) < 4


def capture(scenes, sizes, out_dir: Path = OUT_DIR, save=True, verbose=True) -> list[Shot]:
    shots: list[Shot] = []
    with harness():
        for size in sizes:
            d = out_dir / size_tag(size)
            if save:
                d.mkdir(parents=True, exist_ok=True)
            for sc in scenes:
                t0 = time.time()
                try:
                    surf, state = render_scene(sc, size)
                    shot = Shot(sc, size, True, state=state,
                                outside=surf.text_outside())
                    if save:
                        shot.path = d / f"{sc.name}.png"
                        pygame.image.save(surf, str(shot.path))
                    else:
                        shot.surface = surf.copy()
                except Exception as e:
                    shot = Shot(sc, size, False,
                                error=f"{type(e).__name__}: {e}")
                    if verbose:
                        traceback.print_exc()
                shots.append(shot)
                if verbose:
                    flag = 'ok ' if shot.ok else 'ERR'
                    extra = f"  ({len(shot.outside)} text outside)" if shot.outside else ''
                    print(f"  [{flag}] {size_tag(size):>9}  {sc.name:<28} "
                          f"{time.time() - t0:5.2f}s{extra}{'  ' + shot.error if not shot.ok else ''}")
    return shots


def contact_sheet(shots: list[Shot], size, path: Path, cols=5, thumb_w=380):
    pygame.font.init()
    tw = thumb_w
    th = int(tw * size[1] / size[0])
    label_h = 24
    pad = 10
    shots = [s for s in shots if s.size == size]
    rows = (len(shots) + cols - 1) // cols
    head = 40
    W = pad + cols * (tw + pad)
    H = head + pad + rows * (th + label_h + pad)
    sheet = pygame.Surface((W, H))
    sheet.fill((24, 22, 30))
    font = pygame.font.SysFont('consolas', 16)
    big = pygame.font.SysFont('consolas', 22, bold=True)
    sheet.blit(big.render(f"Philosopher's Quest UI capture  {size_tag(size)}  "
                          f"({sum(s.ok for s in shots)}/{len(shots)} screens)",
                          True, (235, 220, 170)), (pad, 10))
    for i, s in enumerate(shots):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = head + pad + r * (th + label_h + pad)
        lab = s.scene.name + ('' if s.ok else '  [FAILED]')
        col = (220, 220, 220) if s.ok else (255, 110, 110)
        sheet.blit(font.render(lab, True, col), (x, y + 3))
        rect = pygame.Rect(x, y + label_h, tw, th)
        if s.ok and s.path and s.path.exists():
            img = pygame.image.load(str(s.path))
            sheet.blit(pygame.transform.smoothscale(img, (tw, th)), rect)
        else:
            pygame.draw.rect(sheet, (60, 20, 20), rect)
        pygame.draw.rect(sheet, (90, 85, 110), rect, 1)
    pygame.image.save(sheet, str(path))


NOT_CAPTURED = [
    ('Character creation', 'There is no separate character-creation screen: a hero is a typed name '
     '(plus secret-build names). Covered by title_name_typed / title_secret_build.'),
    ('Escalator-THRESHOLD quiz', 'The engine supports it but no game action starts one '
     '(every escalator caller uses escalator_chain). Not reachable in play.'),
    ('Level-up screen', 'The game has no level-up screen; stat gains arrive as log messages. '
     'Gate-boss boons (menu_boon) are the closest thing.'),
    ('Save / load dialogs', 'Saving is automatic; loading is "type your name" on the title '
     '(title_save_found) followed by popup_load_summary. Quit = popup_confirm_exit.'),
    ('Fullscreen effects takeovers', 'Divine Intercession / Unicorn takeovers are animations '
     'driven by effects_runtime timers mid-transition; a still of one frame is not a UI screen.'),
    ('QA floor-warp prompt', 'Only exists for the Titivillus QA build with PQ_QA_MODE=1.'),
]


def write_screens_md(shots: list[Shot], sizes, path: Path):
    by_scene: dict[str, dict] = {}
    order = []
    for s in shots:
        if s.scene.name not in by_scene:
            by_scene[s.scene.name] = {}
            order.append(s.scene)
        by_scene[s.scene.name][size_tag(s.size)] = s
    lines = ["# Philosopher's Quest UI screens", "",
             "Generated by `tools/ui/capture.py`. Every screen is drawn by the game's own "
             "render code from a fresh, seeded game. Re-run the tool to refresh.", "",
             f"Sizes: {', '.join(size_tag(z) for z in sizes)} "
             f"(default, the minimum the game allows, large, Brandon's 3440x1440).", "",
             "| Screen | Group | How it is reached | " +
             " | ".join(size_tag(z) for z in sizes) + " |",
             "|---|---|---|" + "---|" * len(sizes)]
    for sc in order:
        cells = []
        for z in sizes:
            s = by_scene[sc.name].get(size_tag(z))
            if s is None:
                cells.append('-')
            elif not s.ok:
                cells.append(f"FAILED: {s.error.replace('|', '/')}")
            elif s.outside:
                cells.append(f"yes ({len(s.outside)} text outside window)")
            else:
                cells.append('yes')
        reach = sc.reach + (f" *({sc.notes})*" if sc.notes else '')
        lines.append(f"| `{sc.name}` | {sc.group} | {reach.replace('|', '/')} | "
                     + " | ".join(cells) + " |")
    lines += ["", "## Not captured", ""]
    for name, why in NOT_CAPTURED:
        lines.append(f"- **{name}**: {why}")
    outs = [s for s in shots if s.ok and s.outside]
    if outs:
        lines += ["", "## Text drawn outside the window", ""]
        for s in outs:
            for r, t in s.outside[:6]:
                lines.append(f"- `{s.scene.name}` @ {size_tag(s.size)}: "
                             f"\"{t[:60]}\" at {tuple(r)}")
    path.write_text("\n".join(lines) + "\n", encoding='utf-8')


def _parse_size(text):
    w, h = text.lower().split('x')
    return int(w), int(h)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--sizes', nargs='*', help='e.g. 1600x900 1280x720, or 1280x720,1920x1080')
    ap.add_argument('--only', nargs='*', help='substrings of screen names')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--out', default=str(OUT_DIR))
    ap.add_argument('--time', action='store_true',
                    help='measure frame times (full message log) instead of capturing')
    args = ap.parse_args(argv)

    if os.environ.get('PYTHONHASHSEED') != '0':
        env = dict(os.environ, PYTHONHASHSEED='0')
        return subprocess.call([sys.executable, str(Path(__file__).resolve())]
                               + (argv if argv is not None else sys.argv[1:]), env=env)

    scenes = SCENES
    if args.only:
        scenes = [s for s in SCENES if any(o in s.name for o in args.only)]
    if args.list:
        for s in scenes:
            print(f"{s.name:<28} {s.group:<12} {s.reach}")
        return 0
    sizes = ([_parse_size(z) for s in args.sizes for z in s.split(',') if z.strip()]
             if args.sizes else all_sizes())
    if args.time:
        res = time_scenes(scenes, sizes)
        for z in sizes:
            vals = sorted(((r['median'], n) for (n, zz), r in res.items() if zz == z),
                          reverse=True)
            print(f"\n{size_tag(z)}: slowest {vals[0][1]} {vals[0][0]:.2f} ms; "
                  f"mean {sum(v for v, _ in vals) / len(vals):.2f} ms over {len(vals)} screens")
        return 0
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    shots = capture(scenes, sizes, out)
    for z in sizes:
        contact_sheet(shots, z, out / f"SHEET_{size_tag(z)}.png")
    if not args.only:
        write_screens_md(shots, sizes, out / 'SCREENS.md')
    bad = [s for s in shots if not s.ok]
    print(f"\n{len(shots) - len(bad)}/{len(shots)} captured in {time.time() - t0:.1f}s -> {out}")
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())

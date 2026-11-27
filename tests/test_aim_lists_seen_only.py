"""Aim lists offer only creatures the hero can see (Brandon, 2026-11-27).

Play-testing 3.7.0: "I am blinded, but I can still fire my arrow at the
target. And, I can still target creatures I can't see, through walls, though
the path turns red."

The F list was built from every creature in the bow's reach (a shot needs no
line of sight, 2026-05-30), and the one filter every aim list passes through
(Game._target_candidates) dropped only CONCEALED creatures (invisible, a
lurker, a disguise), never ones out of sight. So Tab cycled to creatures
behind walls, and a blinded hero's cursor jumped to them. Now the filter also
needs the creature in sight. The cursor may still go to any tile in reach and
loose an arrow into the dark (the May ruling stands): only the list changed.
"""
import os
import random
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

import pygame  # noqa: E402

pygame.init()
_SCREEN = None


def _screen():
    global _SCREEN
    if _SCREEN is None:
        _SCREEN = pygame.display.set_mode((1, 1))
    return _SCREEN


def _game():
    from main import Game
    from game_states import STATE_PLAYER
    random.seed(7)
    g = Game(_screen(), player_name='__test_aim_seen__')
    g.monsters = []
    g.pets = []
    g.dungeon.traps = {}
    g.state = STATE_PLAYER
    return g


def _open_room(g, half=5):
    """Clear a square of floor round a spot and put the hero in its middle."""
    from dungeon import FLOOR
    x = min(max(g.player.x, half + 2), g.dungeon.width - half - 3)
    y = min(max(g.player.y, half + 2), g.dungeon.height - half - 3)
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            g.dungeon.tiles[y + j][x + i] = FLOOR
    g.player.x, g.player.y = x, y
    return x, y


def _rat(g, x, y):
    import json
    from monster import Monster
    with open(os.path.join(ROOT, 'data', 'monsters.json'), encoding='utf-8') as f:
        defn = json.load(f)['giant_rat']
    m = Monster({**defn, 'id': 'giant_rat'}, x, y)
    g.monsters.append(m)
    return m


def _arm_bow(g):
    from items import load_items
    p = g.player
    p.ranged_weapon = next(w for w in load_items('weapon')
                           if getattr(w, 'requires_ammo', None) == 'arrow')
    arrows = next(a for a in load_items('ammo') if getattr(a, 'ammo_type', None) == 'arrow')
    arrows.count = 20
    p.inventory.append(arrows)
    p.PER = max(p.PER, 10)


def test_f_list_leaves_out_a_creature_behind_a_wall():
    from dungeon import WALL
    g = _game()
    x, y = _open_room(g)
    _arm_bow(g)
    seen = _rat(g, x - 2, y)
    hidden = _rat(g, x + 3, y)
    for dy in (-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5):     # a wall across the room
        g.dungeon.tiles[y + dy][x + 2] = WALL
    g._refresh_fov()
    assert (seen.x, seen.y) in g.visible and (hidden.x, hidden.y) not in g.visible
    g._open_targeting()
    assert seen in g._target_candidates
    assert hidden not in g._target_candidates
    # The cursor opens on the creature in sight, never the one behind the wall.
    assert (g.target_cursor_x, g.target_cursor_y) == (seen.x, seen.y)


def test_a_blinded_hero_is_offered_no_target():
    """Blinded, his sight is his own tile: F offers nothing, near or far, and
    the cursor waits on him. He can still move it to a tile by hand and loose
    blind (the May ruling), and walking into a foe still strikes it."""
    g = _game()
    x, y = _open_room(g)
    _arm_bow(g)
    near = _rat(g, x + 1, y)
    far = _rat(g, x + 4, y)
    g._refresh_fov()
    g._open_targeting()
    assert near in g._target_candidates and far in g._target_candidates
    g.player.add_effect('blinded', 6)
    g._refresh_fov()
    g._open_targeting()
    assert g._target_candidates == []
    assert (g.target_cursor_x, g.target_cursor_y) == (x, y)
    # The melee list (A) follows the same rule.
    g._open_melee_targeting()
    assert g._target_candidates == []


def test_every_aim_list_shares_the_rule():
    """The filter is the setter itself: any list set there loses an unseen
    creature, whatever built it."""
    g = _game()
    x, y = _open_room(g)
    a = _rat(g, x + 1, y)
    b = _rat(g, x + 3, y + 3)
    g._refresh_fov()
    g.visible = {(x, y), (a.x, a.y)}
    g._target_candidates = [a, b]
    assert g._target_candidates == [a]


# ---------------------------------------------------------------------------
# Every ranged effect, not only F (Brandon: "make sure you check the filter for
# ALL ranged effects, like magic and powers"). Senses (the Crown of Brahma,
# tremor sense, the Erlking Mantle, Huginn and Muninn, Detect Monsters) add a
# creature's tile to `visible` through stone: known, never a target.
# ---------------------------------------------------------------------------

def _walled_scene():
    """A hero, a rat in view, a rat behind a wall whose tile a sense shows."""
    from dungeon import WALL
    g = _game()
    x, y = _open_room(g)
    _arm_bow(g)
    seen = _rat(g, x - 2, y)
    sensed = _rat(g, x + 3, y)
    for dy in range(-5, 6):
        g.dungeon.tiles[y + dy][x + 2] = WALL
    g._refresh_fov()
    g.visible.add((sensed.x, sensed.y))      # what a sense adds after the eyes
    assert (sensed.x, sensed.y) in g.visible
    return g, seen, sensed


def test_a_creature_only_sensed_through_a_wall_is_not_aimable():
    g, seen, sensed = _walled_scene()
    assert g._can_aim_at(seen)
    assert not g._can_aim_at(sensed)
    g._open_targeting()                               # F
    assert sensed not in g._target_candidates and seen in g._target_candidates


def test_wands_scrolls_and_waves_do_not_reach_through_a_wall():
    g, seen, sensed = _walled_scene()
    # The "every creature in sight" waves of wands, scrolls and powers.
    assert g._in_hero_reach(seen)
    assert not g._in_hero_reach(sensed)
    # Area spells.
    assert g._in_spell_sight(seen) and not g._in_spell_sight(sensed)
    # The wands that fly at the nearest foe.
    seen.alive = False
    assert g._nearest_visible_monster() is None


def test_hero_specials_aim_only_at_what_the_hero_sees():
    import hero_specials as hs
    g, seen, sensed = _walled_scene()
    assert hs._aims(g, seen)
    assert not hs._aims(g, sensed)
    # The fire burst round the hero spreads only along a clear line.
    assert hs._clear_line(g, seen)
    assert not hs._clear_line(g, sensed)


def test_a_blinded_hero_reaches_nothing_with_a_wave():
    g = _game()
    x, y = _open_room(g)
    far = _rat(g, x + 3, y)
    g.player.add_effect('blinded', 6)
    g._refresh_fov()
    assert not g._in_hero_reach(far)
    assert not g._in_spell_sight(far)
    assert g._nearest_visible_monster() is None

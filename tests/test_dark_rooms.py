"""Dark rooms hide their floor from every side, and lights and dark vision
work in them (Brandon, 2026-11-27).

Play-testing 3.7.0: "some rooms seem to be 'dark', but I can see into them
from the corridor... only after I move in does it reduce sight" and "darkvision
and light sources dont remove it either". The dark clipped the view only while
the hero stood inside, and only See Invisible lifted it. Now (darkness.py) a
dark room's floor is seen only within the hero's reach in the dark (1, a step
per 5 PER over 10, his brightest light), from inside or out; dark vision or
true sight is not stopped by it.
"""
import os
import random
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
os.environ.setdefault('PQ_NO_BONES', '1')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

import pygame  # noqa: E402

pygame.init()
_SCREEN = None

import darkness  # noqa: E402


def _screen():
    global _SCREEN
    if _SCREEN is None:
        _SCREEN = pygame.display.set_mode((1, 1))
    return _SCREEN


def _game():
    from main import Game
    from game_states import STATE_PLAYER
    random.seed(7)
    g = Game(_screen(), player_name='__test_dark_rooms__')
    g.monsters = []
    g.pets = []
    g.dungeon.traps = {}
    g.state = STATE_PLAYER
    p = g.player
    p.PER = 10
    for eff in ('dark_vision', 'truesight', 'see_invisible', 'light', 'blinded'):
        p.status_effects.pop(eff, None)
    p.shield = None                       # no lantern in the off hand
    return g


def _scene(g):
    """An open floor 23 wide and 11 high; its right half (x0+2 .. x0+10) is
    a dark room's floor (the room's outline one tile round it). The hero
    stands at x0 - 2, in the lit part, in line with the room's middle: his
    sight (5 at PER 10) reaches three tiles into the room."""
    from dungeon import FLOOR, Room
    cx = min(max(g.player.x, 14), g.dungeon.width - 15)
    cy = min(max(g.player.y, 8), g.dungeon.height - 9)
    for i in range(-11, 12):
        for j in range(-5, 6):
            g.dungeon.tiles[cy + j][cx + i] = FLOOR
    room = Room(cx + 1, cy - 5, 11, 11)          # inner tiles: cx+2..cx+10, cy-4..cy+4
    g.dungeon.rooms = list(g.dungeon.rooms) + [room]
    g.dungeon.dark_rooms = {room.center}
    g.player.x, g.player.y = cx - 2, cy
    return cx, cy, room


def test_a_dark_room_is_dark_from_its_corridor():
    g = _game()
    cx, cy, room = _scene(g)
    g._refresh_fov()
    inner = set(room.inner_tiles())
    seen_inside = inner & g.visible
    assert not seen_inside, f"saw into the dark from outside: {sorted(seen_inside)[:5]}"
    # The lit floor before it is seen, and so is the room's open edge.
    assert (cx, cy) in g.visible and (cx + 1, cy) in g.visible
    # Without the dark the same tiles were in sight (the old bug).
    g.dungeon.dark_rooms = set()
    g._refresh_fov()
    assert (cx + 2, cy) in g.visible
    assert g.player._in_dark_room is False


def test_stepping_to_its_edge_shows_only_the_tiles_beside_him():
    g = _game()
    cx, cy, room = _scene(g)
    g.player.x, g.player.y = cx + 1, cy           # the room's edge (its wall ring)
    g._refresh_fov()
    inner = set(room.inner_tiles())
    assert (cx + 2, cy) in g.visible               # one step in: within reach 1
    assert (cx + 3, cy) not in g.visible           # two steps in: dark
    assert not g.player._in_dark_room


def test_inside_he_sees_out_but_not_across_the_room():
    g = _game()
    cx, cy, room = _scene(g)
    g.player.x, g.player.y = cx + 4, cy
    g._refresh_fov()
    assert g.player._in_dark_room is True
    assert (cx + 5, cy) in g.visible               # beside him
    assert (cx + 8, cy) not in g.visible           # across the dark room
    assert (cx, cy) in g.visible                   # the lit floor beyond, through the open side


def test_a_light_makes_a_pool_of_light_and_perception_widens_it():
    g = _game()
    cx, cy, room = _scene(g)
    g.player.x, g.player.y = cx + 1, cy
    g.player.add_effect('light', 100)              # the Light spell: status_sight
    import lights
    want = 1 + lights.status_sight()
    assert darkness.reach(g.player, g.player.light_sight()) == want
    g._refresh_fov()
    assert (cx + 1 + want, cy) in g.visible
    assert (cx + 2 + want, cy) not in g.visible
    g.player.PER = 15                              # a step more for five PER over 10
    assert darkness.reach(g.player, g.player.light_sight()) == want + 1


def test_dark_vision_and_true_sight_see_through_the_dark_and_see_invisible_does_not():
    for sense, through in (('dark_vision', True), ('truesight', True), ('see_invisible', False)):
        g = _game()
        cx, cy, room = _scene(g)
        g.player.add_effect(sense, 100)
        g._refresh_fov()
        inner = set(room.inner_tiles())
        assert bool(inner & g.visible) is through, sense


def test_the_pure_rule():
    dark = frozenset({(5, 0), (6, 0), (7, 0)})
    vis = {(4, 0), (5, 0), (6, 0), (7, 0)}
    assert darkness.hide(vis, dark, 4, 0, 1) == {(4, 0), (5, 0)}
    assert darkness.hide(vis, dark, 4, 0, 3) == vis
    assert darkness.hide(vis, frozenset(), 4, 0, 0) == vis
    r = darkness.rules()
    assert r['reach'] == 1 and r['per_step'] == 5
    assert set(r['senses']) == {'dark_vision', 'truesight'}

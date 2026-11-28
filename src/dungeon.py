"""
Dungeon generation using Binary Space Partitioning (BSP).

BSP guarantees:
  - No overlapping rooms
  - Every room is reachable (corridors connect every sibling pair)
  - Natural, evenly-distributed room placement

After BSP placement the generator runs post-processing passes for:
  - Doors      at corridor/room junctions (70% chance)
  - Secret doors in shortcut wall gaps between parallel corridors
  - Stairs up (first room) and stairs down (last room)
"""

import copy
import json
import math
import random
from dataclasses import dataclass
from typing import List, Optional, Set, Tuple
import random_streams

# ---------------------------------------------------------------------------
# Tile constants
# ---------------------------------------------------------------------------

WALL        = 0   # impassable, opaque
FLOOR       = 1   # passable, transparent
STAIRS_UP   = 2   # exit to previous level
STAIRS_DOWN = 3   # exit to next level
DOOR        = 4   # opaque until opened (bump to open)
SECRET_DOOR = 5   # looks like WALL; discovered by searching or bumping
ALTAR       = 6   # sacred altar; walkable, amplifies prayers, takes offerings (altar.py)
WATER       = 7   # blocks movement unless water_walking; transparent
LAVA        = 8   # instant damage without fire_resist; transparent; glows
FOUNTAIN    = 9   # walkable, interactive (quaff for quiz-gated effects)
GRAVE       = 10  # walkable, interactive (dig for items, may spawn undead)
THRONE      = 11  # walkable, interactive (sit for quiz-gated effects)
ICE         = 12  # walkable but slippery (random slide); transparent

# ---------------------------------------------------------------------------
# Trap definitions
# ---------------------------------------------------------------------------

TRAP_TYPES = [
    {'type': 'pit',          'damage': '2d6',   'damage_type': 'physical', 'message': 'You fall into a pit!',                         'symbol': '^', 'color': (150, 75, 0)},
    {'type': 'arrow',        'damage': '1d6+2', 'damage_type': 'pierce',   'message': 'An arrow fires from the wall!',                 'symbol': '^', 'color': (180, 140, 80)},
    {'type': 'alarm',        'damage': '0',     'damage_type': 'none',     'message': 'A pressure plate triggers an alarm!',           'symbol': '^', 'color': (200, 50, 50)},
    {'type': 'acid',         'damage': '2d4',   'damage_type': 'acid',     'message': 'Acid sprays from a nozzle!',                    'symbol': '^', 'color': (100, 200, 50)},
    {'type': 'teleport',     'damage': '0',     'damage_type': 'none',     'message': 'The floor vanishes -- you teleport!',           'symbol': '^', 'color': (100, 100, 220)},
    {'type': 'fire',         'damage': '2d4+2', 'damage_type': 'fire',     'message': 'A column of flame erupts beneath you!',         'symbol': '^', 'color': (255, 100, 30)},
    {'type': 'sleep_gas',    'damage': '0',     'damage_type': 'none',     'message': 'A cloud of sleeping gas envelops you!',         'symbol': '^', 'color': (150, 200, 150)},
    {'type': 'bear_trap',    'damage': '1d4',   'damage_type': 'physical', 'message': 'A bear trap snaps shut on your leg!',           'symbol': '^', 'color': (160, 160, 160)},
    {'type': 'squeaky_board','damage': '0',     'damage_type': 'none',     'message': 'SQUEEEAK! Everything nearby heard that!',   'symbol': '^', 'color': (180, 140, 60)},
    {'type': 'rust',         'damage': '0',     'damage_type': 'none',     'message': 'Water sprays from the ceiling!',                'symbol': '^', 'color': (80, 130, 200)},
    {'type': 'polymorph',    'damage': '0',     'damage_type': 'none',     'message': 'Strange energies wash over you!',               'symbol': '^', 'color': (200, 50, 200)},
]

# ---------------------------------------------------------------------------
# BSP tuning
# ---------------------------------------------------------------------------

_BSP_MIN_LEAF   = 8    # minimum region dimension before splitting stops
_ROOM_PAD       = 0    # rooms fill their leaf to the wall (denser packing)
_ROOM_MIN_INNER = 3    # minimum interior (floor) tiles per axis
_ROOM_MAX_INNER = 18   # maximum interior tiles per axis (lets 'great hall' rooms appear)

# Boss levels — skip maze generation and special terrain on these
_BOSS_LEVELS = {20, 40, 60, 80, 100}


# ---------------------------------------------------------------------------
# Room
# ---------------------------------------------------------------------------

@dataclass
class Room:
    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> Tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def inner_tiles(self):
        """Yields every floor tile inside this room (excluding the outer wall ring)."""
        for ry in range(self.y + 1, self.y + self.height - 1):
            for rx in range(self.x + 1, self.x + self.width - 1):
                yield rx, ry

    def wall_tiles(self):
        """Yields every tile on the outer border of this room."""
        for x in range(self.x, self.x + self.width):
            yield x, self.y
            yield x, self.y + self.height - 1
        for y in range(self.y + 1, self.y + self.height - 1):
            yield self.x, y
            yield self.x + self.width - 1, y

    def intersects(self, other: 'Room', pad: int = 1) -> bool:
        return (
            self.x - pad < other.x + other.width  and
            self.x + self.width  + pad > other.x  and
            self.y - pad < other.y + other.height and
            self.y + self.height + pad > other.y
        )


# ---------------------------------------------------------------------------
# Dungeon
# ---------------------------------------------------------------------------

class Dungeon:
    # Fixtures and themes (src/decor.py). Class-level defaults so a floor
    # pickled before they existed loads with none; decor.place gives a floor
    # its own sets the first time it furnishes one.
    fixture_blocks = frozenset()
    fixture_opaque = frozenset()
    theme = None
    domain = None
    clan = None                     # the family that holds the floor (hazards.py)
    clan_sign = ''                  # its clue, said on arrival (FamilyMixin._family_arrival)
    # Clan Marks (src/clan_marks.py): the clan's seat rooms, whether it really
    # holds the floor once peopled, where its signs and stash were laid.
    clan_holds = False
    clan_seats = ()
    clan_sign_rooms = ()
    clan_stash = None

    def __init__(self, tiles: List[List[int]], rooms: List[Room],
                 width: int, height: int, level: int):
        self.tiles  = tiles
        self.rooms  = rooms
        self.width  = width
        self.height = height
        self.level  = level
        # Explored tiles stored as a set of (x, y) tuples for easy membership checks
        self.explored: Set[Tuple[int, int]] = set()
        # Hidden chambers carved adjacent to existing corridors/rooms
        self.hidden_chambers: list = []  # list of {'room': Room, 'type': str, 'theme': str}
        # Floor traps: (x, y) -> trap definition dict
        self.traps: dict = {}
        # Special rooms: (cx, cy) -> type string ('treasury', 'library', 'shrine', 'monster_den', ...)
        self.special_rooms: dict = {}
        # Vault: {'room': Room, 'door': (x, y)} or None
        self.vault = None
        # Dark rooms: set of (room_center_x, room_center_y) tuples
        self.dark_rooms: Set[Tuple[int, int]] = set()
        # Atmospheric messages from special features on this level
        self.atmosphere_messages: List[str] = []
        # True if this level is a maze instead of BSP rooms
        self.is_maze: bool = False
        # Phasing walls: wall tiles certain monsters (Asterion) can walk through
        self.phasing_walls: Set[Tuple[int, int]] = set()
        # Ariadne quest: shrine room door position (None until quest activated)
        self.ariadne_shrine_door: tuple = None
        self.ariadne_shrine_thread_pos: tuple = None
        # Athena quest: shrine room for Aegis (Medusa quest)
        self.athena_shrine_door: tuple = None
        self.athena_shrine_aegis_pos: tuple = None
        # Odin quest: altar position and shrine for Shovel (Fafnir quest)
        self.odin_altar_pos: tuple = None
        self.odin_shrine_door: tuple = None
        # Pit traps dug by the player (set of (x,y))
        self.pits: Set[Tuple[int, int]] = set()
        # Fenrir quest: Dwarven Forge and Vidar's Altar positions
        self.dwarven_forge_pos: tuple = None
        self.vidar_altar_pos: tuple = None

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def is_walkable(self, x: int, y: int) -> bool:
        """True if the player / monster can freely move onto this tile.
        Doors and secret doors block movement until explicitly opened.
        WATER and LAVA are hazard tiles that block normal movement. A
        blocking fixture (a statue, a bunk: src/decor.py) stands in the way
        too, though the tile under it stays what it was."""
        return (self.in_bounds(x, y) and
                self.tiles[y][x] not in (WALL, DOOR, SECRET_DOOR, WATER, LAVA)
                and (x, y) not in self.fixture_blocks)

    def is_altar(self, x: int, y: int) -> bool:
        """True if this tile is a sacred altar."""
        return self.in_bounds(x, y) and self.tiles[y][x] == ALTAR

    def is_opaque(self, x: int, y: int) -> bool:
        """True if the tile blocks line-of-sight (for FOV).
        New terrain tiles (WATER, LAVA, FOUNTAIN, GRAVE, THRONE, ICE) are all transparent.
        A tall fixture (a statue, a stalagmite) blocks sight like a pillar."""
        return (not self.in_bounds(x, y)
                or self.tiles[y][x] in (WALL, DOOR, SECRET_DOOR)
                or (x, y) in self.fixture_opaque)

    def open_door(self, x: int, y: int) -> bool:
        """Open a closed door or reveal a secret door.  Returns True on success."""
        if self.in_bounds(x, y) and self.tiles[y][x] in (DOOR, SECRET_DOOR):
            self.tiles[y][x] = FLOOR
            return True
        return False

    def is_water(self, x: int, y: int) -> bool:
        """True if this tile is a water tile."""
        return self.in_bounds(x, y) and self.tiles[y][x] == WATER

    def is_lava(self, x: int, y: int) -> bool:
        """True if this tile is a lava tile."""
        return self.in_bounds(x, y) and self.tiles[y][x] == LAVA

    def is_fountain(self, x: int, y: int) -> bool:
        """True if this tile is a fountain."""
        return self.in_bounds(x, y) and self.tiles[y][x] == FOUNTAIN

    def is_grave(self, x: int, y: int) -> bool:
        """True if this tile is a grave."""
        return self.in_bounds(x, y) and self.tiles[y][x] == GRAVE

    def is_throne(self, x: int, y: int) -> bool:
        """True if this tile is a throne."""
        return self.in_bounds(x, y) and self.tiles[y][x] == THRONE


# ---------------------------------------------------------------------------
# BSP node
# ---------------------------------------------------------------------------

class _BSPNode:
    def __init__(self, x: int, y: int, w: int, h: int):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.left:  Optional['_BSPNode'] = None
        self.right: Optional['_BSPNode'] = None
        self.room:  Optional[Room]       = None

    @property
    def is_leaf(self) -> bool:
        return self.left is None

    def split(self, rng: random.Random) -> bool:
        if not self.is_leaf:
            return False

        # Prefer splitting the longer axis; fall back to random
        if   self.w > self.h * 1.25:
            horiz = False
        elif self.h > self.w * 1.25:
            horiz = True
        else:
            horiz = rng.random() < 0.5

        dim = self.h if horiz else self.w
        if dim < _BSP_MIN_LEAF * 2:
            return False

        split = rng.randint(_BSP_MIN_LEAF, dim - _BSP_MIN_LEAF)
        if horiz:
            self.left  = _BSPNode(self.x, self.y,         self.w, split)
            self.right = _BSPNode(self.x, self.y + split, self.w, self.h - split)
        else:
            self.left  = _BSPNode(self.x,         self.y, split,          self.h)
            self.right = _BSPNode(self.x + split,  self.y, self.w - split, self.h)
        return True

    def get_room(self) -> Optional[Room]:
        """Return any room in this subtree (depth-first, left-preferred)."""
        if self.room:
            return self.room
        lr = self.left.get_room()  if self.left  else None
        rr = self.right.get_room() if self.right else None
        return lr or rr

    def leaves(self):
        if self.is_leaf:
            yield self
        else:
            yield from self.left.leaves()
            yield from self.right.leaves()


# ---------------------------------------------------------------------------
# Public generator
# ---------------------------------------------------------------------------

def generate_dungeon(width: int = 80, height: int = 50, level: int = 1,
                     rng: random.Random | None = None) -> Dungeon:
    """
    Generate a complete dungeon level using BSP + post-processing passes.
    Every room is guaranteed to be connected.  Room count scales with depth.
    On every 10th non-boss level (10, 30, 50, 70, 90), a maze is generated instead.
    ``rng`` is the floor's own random stream. When not given it is drawn
    from the shared stream (random_streams.own_stream), so after
    ``random.seed(s)`` the same floor comes out in every process.
    """
    rng   = rng or random_streams.own_stream()
    is_boss = level in _BOSS_LEVELS

    # -- Maze levels (every 10th level that is not a boss level) --------------
    if level % 10 == 0 and not is_boss:
        return _generate_maze_dungeon(width, height, level, rng)

    tiles = [[WALL] * width for _ in range(height)]

    # -- 1. BSP partitioning --------------------------------------------------
    root   = _BSPNode(1, 1, width - 2, height - 2)
    queue  = [root]
    # Room count cap raised 16 -> 20 (2026-05-19) as part of room-density bump.
    target = min(7 + level, 20)

    for _ in range(target * 6):
        leaves = [n for n in queue if n.is_leaf and max(n.w, n.h) >= _BSP_MIN_LEAF * 2]
        if not leaves or sum(1 for n in queue if n.is_leaf) >= target:
            break
        node = rng.choice(leaves)
        if node.split(rng):
            queue.append(node.left)
            queue.append(node.right)

    # -- 2. Place one room in each BSP leaf -----------------------------------
    rooms: List[Room] = []
    for leaf in root.leaves():
        room = _room_in_leaf(leaf, rng)
        if room:
            leaf.room = room
            rooms.append(room)
            for rx, ry in room.inner_tiles():
                tiles[ry][rx] = FLOOR

    # -- 3. Connect sibling pairs up the BSP tree -----------------------------
    # Deep dungeons (f76+) get 2-wide corridors so the 2x2 cosmic-scale
    # bosses (Tiamat / Surtur / Ymir's Last Spawn / Hrungnir's Ghost) can
    # path between rooms instead of being trapped at their spawn anchor.
    corridor_w = _corridor_width_for_level(level)
    _connect_bsp(root, tiles, rng, corridor_width=corridor_w)

    # -- 3b. Add extra connections between nearby rooms for loops -------------
    _add_extra_connections(tiles, rooms, rng, count=min(len(rooms) // 3, 3),
                           corridor_width=corridor_w)

    # -- 4. Place doors at room-wall openings ---------------------------------
    _place_doors(tiles, rooms, rng, chance=0.70)

    # -- 5. Place secret doors (shortcuts) ------------------------------------
    _place_secret_doors(tiles, width, height, rooms, rng, level)

    # -- 5b. Carve hidden chambers off existing corridors/rooms ---------------
    hidden_chambers = _place_hidden_chambers(tiles, rooms, width, height, rng, level)

    # -- 6. Place stairs ------------------------------------------------------
    if len(rooms) >= 2:
        sx, sy = rooms[0].center
        tiles[sy][sx] = STAIRS_UP
        ex, ey = rooms[-1].center
        tiles[ey][ex] = STAIRS_DOWN
    elif rooms:
        cx, cy = rooms[0].center
        tiles[cy][cx] = STAIRS_UP

    # -- 7. Place altar (one per 15 levels: level 1, 16, 31, 46, ...) ---------
    if level % 15 == 1 and len(rooms) >= 2:
        # Place altar in a random room (not the first room where player starts)
        altar_room = rng.choice(rooms[1:])
        inner = [
            (tx, ty) for tx, ty in altar_room.inner_tiles()
            if tiles[ty][tx] == FLOOR
        ]
        if inner:
            ax, ay = rng.choice(inner)
            tiles[ay][ax] = ALTAR

    dungeon = Dungeon(tiles, rooms, width, height, level)
    dungeon.hidden_chambers = hidden_chambers

    # -- 8. Terrain passes (non-boss levels only) -----------------------------
    if not is_boss:
        _apply_terrain(dungeon, level, rng)

    # -- 9. Vault generation --------------------------------------------------
    if not is_boss:
        _try_place_vault(dungeon, level, rng)

    # -- 10. Dark rooms -------------------------------------------------------
    if not is_boss and level >= 5:
        _assign_dark_rooms(dungeon, level, rng)

    # -- 11. Atmosphere messages ----------------------------------------------
    _build_atmosphere(dungeon)

    _open_the_way_down(dungeon)
    return dungeon


# ---------------------------------------------------------------------------
# Maze level generation
# ---------------------------------------------------------------------------

def _generate_maze_dungeon(width: int, height: int, level: int,
                           rng: random.Random) -> 'Dungeon':
    """Generate a maze level using recursive backtracking, with a few room clearings."""
    tiles = [[WALL] * width for _ in range(height)]
    _generate_maze(tiles, width, height, level, rng)

    # Collect all floor tiles to identify rooms/open areas
    floor_tiles = [(x, y)
                   for y in range(1, height - 1)
                   for x in range(1, width - 1)
                   if tiles[y][x] == FLOOR]

    # Build synthetic Room objects from the carved clearings we remember
    # (populated inside _generate_maze as a side-channel via returned list)
    rooms = _find_maze_rooms(tiles, width, height)

    # Ensure stairs exist
    if len(rooms) >= 2:
        sx, sy = rooms[0].center
        tiles[sy][sx] = STAIRS_UP
        ex, ey = rooms[-1].center
        tiles[ey][ex] = STAIRS_DOWN
    elif floor_tiles:
        fx, fy = floor_tiles[0]
        tiles[fy][fx] = STAIRS_UP
        if len(floor_tiles) > 1:
            ex, ey = floor_tiles[-1]
            tiles[ey][ex] = STAIRS_DOWN

    # Place doors at dead-end corridors (simulates NetHack maze doors)
    _place_maze_doors(tiles, width, height, rng, chance=0.25)

    dungeon = Dungeon(tiles, rooms, width, height, level)
    dungeon.is_maze = True

    # Apply terrain and dark rooms to mazes too
    _apply_terrain(dungeon, level, rng)
    _try_place_vault(dungeon, level, rng)
    _assign_dark_rooms(dungeon, level, rng)
    _build_atmosphere(dungeon)

    _open_the_way_down(dungeon)
    return dungeon


def _generate_maze(tiles: List[List[int]], width: int, height: int,
                   level: int, rng: random.Random):
    """
    Recursive backtracking maze carved on an odd-coordinate grid.
    Works on tiles in-place.  Also carves 3-5 random room clearings.
    """
    # Work on odd coordinates so every cell is separated by a wall cell
    # Grid cells are at (1, 1), (1, 3), (3, 1), ... up to the odd boundary
    mw = (width  - 1) // 2
    mh = (height - 1) // 2

    visited = [[False] * mw for _ in range(mh)]

    def cell_to_tile(cx, cy):
        return cx * 2 + 1, cy * 2 + 1

    def carve(cx, cy):
        visited[cy][cx] = True
        tx, ty = cell_to_tile(cx, cy)
        tiles[ty][tx] = FLOOR
        dirs = [(0, -1), (0, 1), (-1, 0), (1, 0)]
        rng.shuffle(dirs)
        for dx, dy in dirs:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < mw and 0 <= ny < mh and not visited[ny][nx]:
                # Carve wall between current and neighbour
                wx, wy = tx + dx, ty + dy
                tiles[wy][wx] = FLOOR
                carve(nx, ny)

    # Start from a random cell
    start_cx = rng.randint(0, mw - 1)
    start_cy = rng.randint(0, mh - 1)

    import sys
    # NOTE: `sys.setrecursionlimit` is a PROCESS-GLOBAL setting. Bumping it
    # here is safe because dungeon generation runs single-threaded on the
    # game's main thread (no worker threads mutate the interpreter limit
    # concurrently) and the try/finally restores it before returning. Do not
    # move dungeon generation off the main thread without adding a lock.
    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, mw * mh * 2 + 500))
    try:
        carve(start_cx, start_cy)
    finally:
        sys.setrecursionlimit(old_limit)

    # Carve 3-5 room clearings scattered through the maze
    num_clearings = rng.randint(3, 5)
    for _ in range(num_clearings):
        cw = rng.randint(3, 5)
        ch = rng.randint(3, 5)
        cx = rng.randint(2, width  - cw - 2)
        cy = rng.randint(2, height - ch - 2)
        for ry in range(cy, cy + ch):
            for rx in range(cx, cx + cw):
                tiles[ry][rx] = FLOOR


def _find_maze_rooms(tiles: List[List[int]], width: int, height: int) -> List[Room]:
    """
    Find rectangular open areas in a maze to use as Room objects for
    item/monster placement.  Returns a small list of non-overlapping pseudo-Rooms.
    """
    rooms = []
    claimed: Set[Tuple[int, int]] = set()

    for y in range(1, height - 3):
        for x in range(1, width - 3):
            if (x, y) in claimed:
                continue
            if tiles[y][x] != FLOOR:
                continue
            # Expand right as far as FLOOR goes (up to 5 wide)
            w = 1
            while w < 5 and x + w < width - 1 and tiles[y][x + w] == FLOOR:
                w += 1
            # Expand down as far as all columns are FLOOR (up to 5 tall)
            h = 1
            while h < 5 and y + h < height - 1:
                if all(tiles[y + h][x + dx] == FLOOR for dx in range(w)):
                    h += 1
                else:
                    break
            if w < 3 or h < 3:
                continue
            # Check none of these tiles are already claimed
            area = [(x + dx, y + dy) for dy in range(h) for dx in range(w)]
            if any(t in claimed for t in area):
                continue
            # Accept this room
            room = Room(x - 1, y - 1, w + 2, h + 2)
            rooms.append(room)
            claimed.update(area)

    # Fallback: create a small pseudo-room around any unclaimed floor tile
    if not rooms:
        floor_tiles = [(fx, fy)
                       for fy in range(1, height - 1)
                       for fx in range(1, width - 1)
                       if tiles[fy][fx] == FLOOR]
        if floor_tiles:
            mid = len(floor_tiles) // 2
            for fx, fy in [floor_tiles[0], floor_tiles[mid], floor_tiles[-1]]:
                rooms.append(Room(max(0, fx - 1), max(0, fy - 1), 3, 3))
    return rooms


def _place_maze_doors(tiles: List[List[int]], width: int, height: int,
                      rng: random.Random, chance: float = 0.25):
    """Place doors at dead-end passages in the maze."""
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            if tiles[y][x] != FLOOR:
                continue
            # Count floor neighbours
            nbrs = sum(
                1 for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]
                if tiles[y + dy][x + dx] == FLOOR
            )
            # Dead end: exactly 1 floor neighbour
            if nbrs == 1 and rng.random() < chance:
                tiles[y][x] = DOOR


# ---------------------------------------------------------------------------
# Terrain passes
# ---------------------------------------------------------------------------

def _find_stair_tiles(tiles, width, height):
    """Locate the STAIRS_UP and STAIRS_DOWN positions on the map, or (None, None)
    if a level has fewer than two stair tiles (rare fallback maps)."""
    up = down = None
    for y in range(height):
        row = tiles[y]
        for x in range(width):
            t = row[x]
            if t == STAIRS_UP:
                up = (x, y)
            elif t == STAIRS_DOWN:
                down = (x, y)
    return up, down


def _open_the_way_down(dungeon) -> int:
    """The way from the up stair to the down stair never hangs on a secret
    door: where it does, the secret doors on the way become plain doors.
    Returns how many were opened.

    The stair checks (_bfs_reaches) count a secret door as passable, since
    bumping one opens it. So a water pool or a lava river that cut the plain
    route was kept whenever a shortcut's secret door still joined the halves,
    and about one floor in 12,000 (floors 15-19, measured 3.5.1) left the
    hero no way down but to search the walls (found by the Black Knight's
    test, which asks that the down stair be reached on foot). A secret door
    is for a shortcut or a hidden chamber, never the only way on."""
    return _open_the_way(dungeon)


def _open_the_way(dungeon, goal=None) -> int:
    """The way from the up stair to `goal` (the down stair when not given)
    never hangs on a secret door: where it does, the secret doors on the
    shortest way there become plain doors. Returns how many were opened.

    _open_the_way_down is this for the stair. A quest piece the run needs
    is held to it too: the Root of a Mountain's lava ring kept its one
    stepping stone on a side that led through a door into a passage joined
    to the floor only by a shortcut's secret door, and the ring's checks
    (_reach_from_stairs) count a secret door as passable, so about one floor
    68 in 2,900 (measured 3.5.2) left the Root, and Gleipnir, to whoever
    searched the right wall."""
    from collections import deque
    w, h = dungeon.width, dungeon.height
    up, down = _find_stair_tiles(dungeon.tiles, w, h)
    goal = down if goal is None else tuple(goal)
    if up is None or goal is None:
        return 0
    plain = (FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, ALTAR, FOUNTAIN, GRAVE, THRONE, ICE)
    blocks = getattr(dungeon, 'fixture_blocks', None) or ()

    def walk(ok):
        prev = {up: None}
        q = deque([up])
        while q:
            x, y = q.popleft()
            if (x, y) == goal:
                return prev
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if (n in prev or not (0 <= n[0] < w and 0 <= n[1] < h)
                        or dungeon.tiles[n[1]][n[0]] not in ok or n in blocks):
                    continue
                prev[n] = (x, y)
                q.append(n)
        return None

    if walk(plain) is not None:
        return 0
    prev = walk(plain + (SECRET_DOOR,))
    if prev is None:
        return 0                          # cut off outright: the terrain passes see to that
    opened = 0
    t = goal
    while t is not None:
        if dungeon.tiles[t[1]][t[0]] == SECRET_DOOR:
            dungeon.tiles[t[1]][t[0]] = DOOR
            opened += 1
        t = prev[t]
    return opened


def _bfs_reaches(tiles, width, height, start, goal) -> bool:
    """4-neighbour BFS. Passes through any tile the player can traverse — floor,
    open stairs, and doors (DOOR/SECRET_DOOR are technically opened by bumping,
    so they count as reachable). WATER/LAVA/WALL block."""
    if start is None or goal is None or start == goal:
        return start is not None and goal is not None
    from collections import deque
    passable = (FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR,
                ALTAR, FOUNTAIN, GRAVE, THRONE, ICE)
    seen = {start}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if (nx, ny) in seen:
                continue
            if tiles[ny][nx] not in passable:
                continue
            seen.add((nx, ny))
            q.append((nx, ny))
    return False


def _reach_from_stairs(dungeon) -> set:
    """Every tile the hero can walk to (four ways, through doors) from the
    up stair, or from the down stair if there is no up stair. Empty when
    the floor has no stair at all (nothing to measure from).

    Quest structures are built on tiles from this set: a pool or a lava
    river laid down earlier could leave a room's middle an island, and an
    altar or a forge built there could never be reached."""
    tiles = dungeon.tiles
    width, height = dungeon.width, dungeon.height
    up, down = _find_stair_tiles(tiles, width, height)
    start = up or down
    if start is None:
        return set()
    from collections import deque
    passable = (FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR,
                ALTAR, FOUNTAIN, GRAVE, THRONE, ICE)
    seen = {start}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if (0 <= nx < width and 0 <= ny < height and (nx, ny) not in seen
                    and tiles[ny][nx] in passable):
                seen.add((nx, ny))
                q.append((nx, ny))
    return seen


def _snapshot_tiles(tiles):
    return [row[:] for row in tiles]


def _restore_tiles(tiles, snapshot):
    """Restore `tiles` in-place from a snapshot taken by `_snapshot_tiles`."""
    for y in range(len(tiles)):
        tiles[y][:] = snapshot[y]


def _flood_swamp(dungeon: 'Dungeon', room: 'Room', ground_items: list, rng) -> None:
    """A swamp room: about 40% of its plain floor turns to WATER. Water
    blocks movement, so the flood is undone if it severs the route from the
    up stairs to the down stairs.

    A tile something already lies on stays dry: flooding it left the loot
    (a Soul Sphere, a chest) out of reach in the water, about one floor in
    fifty (wiring audit 2026-10-18). The roll is drawn for every floor tile
    either way, so the floor's random stream does not move."""
    snapshot = _snapshot_tiles(dungeon.tiles)
    lying = {(getattr(i, 'x', None), getattr(i, 'y', None)) for i in ground_items}
    for tx, ty in room.inner_tiles():
        if (dungeon.tiles[ty][tx] == FLOOR and rng.random() < 0.40
                and (tx, ty) not in lying):
            dungeon.tiles[ty][tx] = WATER
    h, w = len(dungeon.tiles), len(dungeon.tiles[0])
    up, down = _find_stair_tiles(dungeon.tiles, w, h)
    if up and down and not _bfs_reaches(dungeon.tiles, w, h, up, down):
        _restore_tiles(dungeon.tiles, snapshot)


def _apply_terrain(dungeon: 'Dungeon', level: int, rng: random.Random):
    """Apply terrain features: fountains, water pools, lava rivers, ice rooms.

    After each connectivity-risky pass (water pools, lava rivers, ice rooms),
    verify a walkable path still exists from STAIRS_UP to STAIRS_DOWN. If a
    pass severed the map, roll back that pass in-place so the floor stays
    completable.
    """
    tiles = dungeon.tiles
    rooms = dungeon.rooms
    width = dungeon.width
    height = dungeon.height
    has_water = False
    has_lava  = False

    stair_up, stair_down = _find_stair_tiles(tiles, width, height)

    def _reverts_kill_reachability() -> bool:
        """True if the current tile grid no longer connects STAIRS_UP → STAIRS_DOWN.
        Returns False when we can't find both stairs — nothing to protect."""
        if stair_up is None or stair_down is None:
            return False
        return not _bfs_reaches(tiles, width, height, stair_up, stair_down)

    # -- Fountains: 1 per ~5 levels (20% chance per level) --------------------
    # Fountains are walkable → cannot sever reachability.
    if rng.random() < 0.20 and len(rooms) >= 2:
        # Pick a random non-start room
        fountain_room = rng.choice(rooms[1:])
        candidates = [(fx, fy) for fx, fy in fountain_room.inner_tiles()
                      if tiles[fy][fx] == FLOOR]
        if candidates:
            fx, fy = rng.choice(candidates)
            tiles[fy][fx] = FOUNTAIN

    # -- Water pools: L10+, 15% chance ----------------------------------------
    # Water is a movement blocker without water-walking; treat as connectivity-
    # risky, and gate on `not is_maze` to match the lava rule below — mazes are
    # too fragile to flood.
    if level >= 10 and not dungeon.is_maze and rng.random() < 0.15 and len(rooms) >= 2:
        snapshot = _snapshot_tiles(tiles)
        water_room = rng.choice(rooms[1:])
        inner = list(water_room.inner_tiles())
        # Flood edges first, then ~30% of remaining tiles
        edge_tiles = [(x, y) for x, y in inner
                      if (x == water_room.x + 1 or x == water_room.x + water_room.width - 2
                          or y == water_room.y + 1 or y == water_room.y + water_room.height - 2)]
        center_tiles = [t for t in inner if t not in edge_tiles]
        pass_placed_water = False
        for x, y in edge_tiles:
            if tiles[y][x] == FLOOR:
                tiles[y][x] = WATER
                pass_placed_water = True
        for x, y in center_tiles:
            if tiles[y][x] == FLOOR and rng.random() < 0.30:
                tiles[y][x] = WATER
                pass_placed_water = True
        if pass_placed_water and _reverts_kill_reachability():
            _restore_tiles(tiles, snapshot)
        elif pass_placed_water:
            has_water = True

    # -- Lava rivers: L30+, 20% chance ----------------------------------------
    if level >= 30 and not dungeon.is_maze and rng.random() < 0.20:
        snapshot = _snapshot_tiles(tiles)
        # Find a corridor-ish region by picking a floor tile not in any room
        room_tiles: Set[Tuple[int, int]] = set()
        for room in rooms:
            for t in room.inner_tiles():
                room_tiles.add(t)
        corridor_floor = [(x, y)
                          for y in range(1, height - 1)
                          for x in range(1, width - 1)
                          if tiles[y][x] == FLOOR and (x, y) not in room_tiles]
        if corridor_floor:
            anchor = rng.choice(corridor_floor)
            ax, ay = anchor
            river_w = rng.randint(1, 2)
            horiz   = rng.random() < 0.5
            placed_lava = False
            if horiz:
                for x in range(max(1, ax - 8), min(width - 1, ax + 9)):
                    for dy in range(river_w):
                        ry = ay + dy
                        if 0 < ry < height - 1 and tiles[ry][x] == FLOOR:
                            tiles[ry][x] = LAVA
                            placed_lava = True
            else:
                for y in range(max(1, ay - 8), min(height - 1, ay + 9)):
                    for dx in range(river_w):
                        rx = ax + dx
                        if 0 < rx < width - 1 and tiles[y][rx] == FLOOR:
                            tiles[y][rx] = LAVA
                            placed_lava = True
            if placed_lava and _reverts_kill_reachability():
                _restore_tiles(tiles, snapshot)
            elif placed_lava:
                has_lava = True

    # -- Ice rooms: L40+, 10% chance ------------------------------------------
    # Ice is walkable (transparent) but random slides can knock the player onto
    # traps or off stairs. Exclude the stairs-down room so the exit doesn't
    # slide out from under the player, and BFS-verify after in case a slide
    # somehow interacts with a future check (defence in depth — pure ICE
    # currently stays reachable via `passable` above).
    if level >= 40 and rng.random() < 0.10 and len(rooms) >= 2:
        # Identify the room containing STAIRS_DOWN so the ice can't cover the
        # exit tile and force a slippery landing on the stairs.
        stairs_down_room = None
        if stair_down is not None:
            sdx, sdy = stair_down
            for r in rooms:
                if r.x <= sdx < r.x + r.width and r.y <= sdy < r.y + r.height:
                    stairs_down_room = r
                    break
        ice_candidates = [r for r in rooms[1:] if r is not stairs_down_room]
        if ice_candidates:
            snapshot = _snapshot_tiles(tiles)
            ice_room = rng.choice(ice_candidates)
            placed_ice = False
            for ix, iy in ice_room.inner_tiles():
                if tiles[iy][ix] == FLOOR:
                    tiles[iy][ix] = ICE
                    placed_ice = True
            if placed_ice and _reverts_kill_reachability():
                _restore_tiles(tiles, snapshot)

    # Store flags for atmosphere building
    dungeon._has_water = has_water
    dungeon._has_lava  = has_lava


# ---------------------------------------------------------------------------
# Vault placement
# ---------------------------------------------------------------------------

def _try_place_vault(dungeon: 'Dungeon', level: int, rng: random.Random):
    """
    20% chance per level (if 6+ rooms) to carve an isolated vault.
    Vault: 4x4 room (2x2 interior) surrounded by walls, connected via one DOOR.
    Stores info in dungeon.vault = {'room': Room, 'door': (x, y)}.
    """
    if len(dungeon.rooms) < 6 or rng.random() >= 0.20:
        return

    tiles  = dungeon.tiles
    width  = dungeon.width
    height = dungeon.height

    # Try to find a wall-only 4x4 region adjacent to an existing floor tile
    # The vault room is 4 wide x 4 tall (2x2 interior + 1-tile walls on all sides)
    VAULT_W = 4
    VAULT_H = 4

    attempts = 0
    while attempts < 300:
        attempts += 1
        vx = rng.randint(2, width  - VAULT_W - 2)
        vy = rng.randint(2, height - VAULT_H - 2)

        # All tiles in vault bounding box must be WALL
        if not all(tiles[ry][rx] == WALL
                   for ry in range(vy, vy + VAULT_H)
                   for rx in range(vx, vx + VAULT_W)):
            continue

        # Find a FLOOR neighbor just outside one of the 4 faces.
        # Only check the INNER portion of each face (skip corners) so the
        # door is orthogonally adjacent to an interior floor tile.
        door_candidates = []
        # Top face: row vy, inner columns only -> neighbour row vy-1
        for dx in range(1, VAULT_W - 1):
            nx, ny = vx + dx, vy - 1
            if 0 < nx < width - 1 and 0 < ny < height - 1 and tiles[ny][nx] == FLOOR:
                door_candidates.append(('top', vx + dx, vy, nx, ny))
        # Bottom face
        for dx in range(1, VAULT_W - 1):
            nx, ny = vx + dx, vy + VAULT_H
            if 0 < nx < width - 1 and 0 < ny < height - 1 and tiles[ny][nx] == FLOOR:
                door_candidates.append(('bottom', vx + dx, vy + VAULT_H - 1, nx, ny))
        # Left face
        for dy in range(1, VAULT_H - 1):
            nx, ny = vx - 1, vy + dy
            if 0 < nx < width - 1 and 0 < ny < height - 1 and tiles[ny][nx] == FLOOR:
                door_candidates.append(('left', vx, vy + dy, nx, ny))
        # Right face
        for dy in range(1, VAULT_H - 1):
            nx, ny = vx + VAULT_W, vy + dy
            if 0 < nx < width - 1 and 0 < ny < height - 1 and tiles[ny][nx] == FLOOR:
                door_candidates.append(('right', vx + VAULT_W - 1, vy + dy, nx, ny))

        if not door_candidates:
            continue

        _, door_x, door_y, _, _ = rng.choice(door_candidates)

        # Carve vault interior (2x2 floor inside the 4x4 box)
        for ry in range(vy + 1, vy + VAULT_H - 1):
            for rx in range(vx + 1, vx + VAULT_W - 1):
                tiles[ry][rx] = FLOOR

        # Place the single door
        tiles[door_y][door_x] = DOOR

        vault_room = Room(vx, vy, VAULT_W, VAULT_H)
        dungeon.vault = {'room': vault_room, 'door': (door_x, door_y)}
        return


# ---------------------------------------------------------------------------
# Dark rooms
# ---------------------------------------------------------------------------

def _assign_dark_rooms(dungeon: 'Dungeon', level: int, rng: random.Random):
    """Mark some rooms as dark: their floor is seen only near the hero
    (darkness.py: his reach in the dark, from inside or out)."""
    if level < 5:
        return
    chance = min(0.6, 0.1 + level * 0.005)
    for room in dungeon.rooms[1:]:  # never darken the start room
        if rng.random() < chance:
            dungeon.dark_rooms.add(room.center)


# ---------------------------------------------------------------------------
# Atmosphere messages
# ---------------------------------------------------------------------------

def _build_atmosphere(dungeon: 'Dungeon'):
    """Populate dungeon.atmosphere_messages based on features present."""
    msgs = dungeon.atmosphere_messages

    # (The special rooms' lines are said by decor.arrival_lines, which runs
    # once the rooms exist: this ran before them, so they never fired, G1.)

    if dungeon.vault is not None:
        msgs.append("You hear someone counting coins behind a wall...")

    if getattr(dungeon, '_has_lava', False):
        msgs.append("The air shimmers with intense heat...")

    if getattr(dungeon, '_has_water', False):
        msgs.append("You hear the drip of water echoing...")


# ---------------------------------------------------------------------------
# BSP helpers
# ---------------------------------------------------------------------------

def _room_in_leaf(leaf: _BSPNode, rng: random.Random) -> Optional[Room]:
    """Fit a randomly-sized room inside the BSP leaf with padding."""
    max_w = min(leaf.w - _ROOM_PAD * 2, _ROOM_MAX_INNER + 2)
    max_h = min(leaf.h - _ROOM_PAD * 2, _ROOM_MAX_INNER + 2)
    min_w = _ROOM_MIN_INNER + 2  # +2 for the surrounding wall ring
    min_h = _ROOM_MIN_INNER + 2

    if max_w < min_w or max_h < min_h:
        return None

    rw = rng.randint(min_w, max_w)
    rh = rng.randint(min_h, max_h)
    rx = leaf.x + rng.randint(_ROOM_PAD, max(leaf.w - rw - _ROOM_PAD, _ROOM_PAD))
    ry = leaf.y + rng.randint(_ROOM_PAD, max(leaf.h - rh - _ROOM_PAD, _ROOM_PAD))
    return Room(rx, ry, rw, rh)


def _connect_bsp(node: _BSPNode, tiles: List[List[int]], rng: random.Random,
                 corridor_width: int = 1):
    """Recursively connect every pair of BSP siblings with a corridor."""
    if node.is_leaf:
        return
    _connect_bsp(node.left,  tiles, rng, corridor_width=corridor_width)
    _connect_bsp(node.right, tiles, rng, corridor_width=corridor_width)

    left_room  = node.left.get_room()
    right_room = node.right.get_room()
    if left_room and right_room:
        # Connect nearest edges rather than centers for shorter corridors
        x1, y1 = _nearest_edge_point(left_room, right_room, rng)
        x2, y2 = _nearest_edge_point(right_room, left_room, rng)
        _carve_corridor(tiles, x1, y1, x2, y2, rng, width=corridor_width)


def _nearest_edge_point(room: Room, target: Room, rng: random.Random) -> Tuple[int, int]:
    """Pick a point on room's interior edge closest to target's center."""
    tcx, tcy = target.center
    # Inner bounds of the room (floor area)
    x1 = room.x + 1
    y1 = room.y + 1
    x2 = room.x + room.width - 2
    y2 = room.y + room.height - 2
    # Clamp target center to room interior
    cx = max(x1, min(x2, tcx))
    cy = max(y1, min(y2, tcy))
    # Determine which edge to use based on target direction
    dx = tcx - (room.x + room.width // 2)
    dy = tcy - (room.y + room.height // 2)
    if abs(dx) >= abs(dy):
        # Connect horizontally: pick left or right wall
        ex = x2 if dx >= 0 else x1
        return (ex, cy)
    else:
        # Connect vertically: pick top or bottom wall
        ey = y2 if dy >= 0 else y1
        return (cx, ey)


def _carve_corridor(tiles, x1: int, y1: int, x2: int, y2: int,
                    rng: random.Random, width: int = 1):
    """Carve an L-shaped (or straight) corridor between two points.
    Long corridors get a small 3x3 alcove at the bend to break monotony.

    ``width`` controls the corridor thickness. Width 1 is the historical
    default; deep dungeons (f76+) use width 2 so the 2x2 cosmic-scale
    bosses (Tiamat, Surtur, Ymir's Last Spawn, Hrungnir's Ghost) can
    actually path between rooms.
    """
    manhattan = abs(x2 - x1) + abs(y2 - y1)
    if rng.random() < 0.5:
        mx, my = x2, y1
        _carve_h(tiles, x1, x2, y1, width=width)
        _carve_v(tiles, y1, y2, x2, width=width)
    else:
        mx, my = x1, y2
        _carve_v(tiles, y1, y2, x1, width=width)
        _carve_h(tiles, x1, x2, y2, width=width)
    # Widen the bend into a small alcove if corridor is long
    if manhattan > 20:
        h = len(tiles)
        w = len(tiles[0])
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                nx, ny = mx + dx, my + dy
                if 1 <= nx < w - 1 and 1 <= ny < h - 1:
                    if tiles[ny][nx] == WALL:
                        tiles[ny][nx] = FLOOR


def _carve_h(tiles, x1: int, x2: int, y: int, width: int = 1):
    """Carve a horizontal corridor. ``width`` is the y-axis thickness.

    Width 2 adds the row at y+1 too (or y-1 if y+1 would go OOB).
    """
    h = len(tiles)
    w = len(tiles[0])
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for dy in range(width):
            ny = y + dy
            if ny >= h - 1:
                # Bumped against bottom wall — back off to (y - 1) instead.
                ny = y - dy
            if 0 < ny < h - 1 and 0 < x < w - 1 and tiles[ny][x] == WALL:
                tiles[ny][x] = FLOOR


def _carve_v(tiles, y1: int, y2: int, x: int, width: int = 1):
    """Carve a vertical corridor. ``width`` is the x-axis thickness."""
    h = len(tiles)
    w = len(tiles[0])
    for y in range(min(y1, y2), max(y1, y2) + 1):
        for dx in range(width):
            nx = x + dx
            if nx >= w - 1:
                nx = x - dx
            if 0 < nx < w - 1 and 0 < y < h - 1 and tiles[y][nx] == WALL:
                tiles[y][nx] = FLOOR


def _corridor_width_for_level(level: int) -> int:
    """Corridor thickness as a function of depth.

    f1-75: 1-tile (the historical default — feels tight, classic roguelike).
    f76+: 2-tile (lets 2x2 cosmic-scale bosses like Tiamat, Surtur, Ymir's
    Last Spawn, and Hrungnir's Ghost actually pathfind between rooms).
    """
    return 2 if level >= 76 else 1


def _add_extra_connections(tiles, rooms: List[Room], rng: random.Random,
                           count: int, corridor_width: int = 1):
    """Add extra corridors between nearby non-sibling rooms to create loops."""
    if len(rooms) < 4:
        return
    pairs = []
    for i in range(len(rooms)):
        cx1, cy1 = rooms[i].center
        for j in range(i + 1, len(rooms)):
            cx2, cy2 = rooms[j].center
            dist = abs(cx1 - cx2) + abs(cy1 - cy2)
            pairs.append((dist, i, j))
    pairs.sort()
    added = 0
    for dist, i, j in pairs:
        if added >= count:
            break
        if dist < 5:
            continue
        # Upper bound bumped 30 → 50 so long-diagonal room pairs on larger
        # maps still get a loop-back corridor instead of being unreachable
        # via the tree alone.
        if dist > 50:
            break
        x1, y1 = _nearest_edge_point(rooms[i], rooms[j], rng)
        x2, y2 = _nearest_edge_point(rooms[j], rooms[i], rng)
        _carve_corridor(tiles, x1, y1, x2, y2, rng, width=corridor_width)
        added += 1


# ---------------------------------------------------------------------------
# Door placement
# ---------------------------------------------------------------------------

def _place_doors(tiles, rooms: List[Room], rng: random.Random, chance: float = 0.70):
    """
    A corridor enters a room by carving through the room's outer wall.
    Any room-wall tile that is FLOOR was carved by a corridor -- make it a DOOR,
    but only if it forms a valid 1-tile-wide passage (walls on two opposite sides,
    floor on the other two opposite sides).
    """
    _WALKABLE = (FLOOR, STAIRS_UP, STAIRS_DOWN)
    placed: Set[Tuple[int, int]] = set()

    for room in rooms:
        for wx, wy in room.wall_tiles():
            if tiles[wy][wx] != FLOOR:
                continue

            w = len(tiles[0])
            h = len(tiles)

            # Check orthogonal neighbors
            n = tiles[wy-1][wx] if wy > 0     else WALL
            s = tiles[wy+1][wx] if wy < h - 1 else WALL
            e = tiles[wy][wx+1] if wx < w - 1 else WALL
            ww = tiles[wy][wx-1] if wx > 0     else WALL

            # Valid doorway: floor on two OPPOSITE sides, wall on the other two.
            # This ensures a 1-tile-wide passage with a proper wall frame.
            ns_passage = (n in _WALKABLE and s in _WALKABLE
                          and ww == WALL and e == WALL)
            ew_passage = (e in _WALKABLE and ww in _WALKABLE
                          and n == WALL and s == WALL)

            if not (ns_passage or ew_passage):
                continue

            # Prevent adjacent doors (no stacking)
            if any((wx+dx, wy+dy) in placed
                   for dx, dy in [(0,-1),(0,1),(-1,0),(1,0)]):
                continue

            if rng.random() < chance:
                tiles[wy][wx] = DOOR
                placed.add((wx, wy))


# ---------------------------------------------------------------------------
# Secret door placement
# ---------------------------------------------------------------------------

def _place_secret_doors(tiles, width: int, height: int,
                        rooms: List[Room], rng: random.Random, level: int):
    """
    Place a handful of secret doors in WALL tiles that sit between two separate
    FLOOR regions (providing a hidden shortcut).  They look identical to WALL
    until the player discovers them by bumping or searching.
    """
    # Build a quick set of room-wall positions so we don't overlap with regular doors
    room_walls: Set[Tuple[int, int]] = set()
    for room in rooms:
        room_walls.update(room.wall_tiles())

    target   = max(2, 2 + level // 4)   # 2+ per level (was max(1, 1 + level // 3))
    placed   = 0
    attempts = 0

    while placed < target and attempts < 400:
        attempts += 1
        x = rng.randint(2, width  - 3)
        y = rng.randint(2, height - 3)

        if tiles[y][x] != WALL or (x, y) in room_walls:
            continue

        # Check for exactly-opposite floor neighbours (N/S or E/W) = shortcut gap
        ns = (tiles[y-1][x] == FLOOR and tiles[y+1][x] == FLOOR)
        ew = (tiles[y][x-1] == FLOOR and tiles[y][x+1] == FLOOR)

        if ns or ew:
            tiles[y][x] = SECRET_DOOR
            placed += 1


# ---------------------------------------------------------------------------
# Hidden chamber placement
# ---------------------------------------------------------------------------

def _place_hidden_chambers(tiles, rooms: List[Room], width: int, height: int,
                            rng: random.Random, level: int) -> list:
    """
    Try to carve 0-2 small hidden rooms adjacent to existing floor/corridor tiles.
    Each chamber is connected to the main dungeon via a SECRET_DOOR in the shared wall.
    Returns a list of chamber dicts: {'room': Room, 'type': str, 'theme': str}
    """
    # Lair themes by level range
    def _lair_theme(lvl: int) -> str:
        if lvl <= 8:
            return rng.choice(['rat_nest', 'spider_den', 'bat_cave'])
        elif lvl <= 18:
            return rng.choice(['goblin_camp', 'kobold_den', 'orc_hideout'])
        elif lvl <= 35:
            return rng.choice(['troll_cave', 'bandit_hideout', 'undead_crypt'])
        elif lvl <= 60:
            return rng.choice(['demon_shrine', 'yuan_ti_lair', 'vampire_crypt'])
        else:
            return rng.choice(['dragon_hoard', 'lich_sanctum', 'chaos_shrine'])

    # Candidate chamber sizes: (interior_w, interior_h)
    SIZES = [(5, 7), (7, 5), (6, 6)]

    chambers = []
    # Collect all floor tile positions to pick anchor points from
    floor_tiles = [
        (x, y)
        for y in range(1, height - 1)
        for x in range(1, width - 1)
        if tiles[y][x] == FLOOR
    ]
    if not floor_tiles:
        return chambers

    rng.shuffle(floor_tiles)
    attempts = 0
    max_attempts = min(200, len(floor_tiles))
    target_count = rng.randint(0, 2)

    for ax, ay in floor_tiles:
        if len(chambers) >= target_count:
            break
        if attempts >= max_attempts:
            break
        attempts += 1

        # Try each direction the chamber could be placed (N/S/E/W of the anchor)
        directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]
        rng.shuffle(directions)

        for ddx, ddy in directions:
            # Layout: anchor(FLOOR) -> door_tile(must be WALL -> SECRET_DOOR) -> chamber
            door_x = ax + ddx
            door_y = ay + ddy

            # The door tile must currently be WALL
            if not (0 < door_x < width - 1 and 0 < door_y < height - 1):
                continue
            if tiles[door_y][door_x] != WALL:
                continue

            # Pick a chamber size
            iw, ih = rng.choice(SIZES)
            # Full room including 1-tile wall border
            rw = iw + 2
            rh = ih + 2

            # The chamber bounding box starts one step past the door in the same direction.
            # The door_tile sits in the shared wall between anchor and chamber.
            # We position the chamber so the door is on its near face wall.
            if ddx == 0:
                # Moving vertically: door is on top wall (ddy=+1) or bottom wall (ddy=-1)
                cx = door_x - rw // 2
                if ddy == 1:
                    cy = door_y          # door is the top wall row of the chamber
                else:
                    cy = door_y - rh + 1  # door is the bottom wall row of the chamber
            else:
                # Moving horizontally: door on left wall (ddx=+1) or right wall (ddx=-1)
                cy = door_y - rh // 2
                if ddx == 1:
                    cx = door_x          # door is the left wall col of the chamber
                else:
                    cx = door_x - rw + 1  # door is the right wall col of the chamber

            # Bounds check
            if cx < 1 or cy < 1 or cx + rw >= width or cy + rh >= height:
                continue

            # All tiles in bounding box must currently be WALL
            # (the door tile is inside the box and is already confirmed WALL above)
            all_wall = True
            for ty2 in range(cy, cy + rh):
                for tx2 in range(cx, cx + rw):
                    if tiles[ty2][tx2] != WALL:
                        all_wall = False
                        break
                if not all_wall:
                    break
            if not all_wall:
                continue

            # Carve it: interior becomes FLOOR, border stays WALL (already WALL),
            # and we set the connecting wall tile to SECRET_DOOR.
            room = Room(cx, cy, rw, rh)
            for rx2, ry2 in room.inner_tiles():   # inner_tiles yields (x, y)
                tiles[ry2][rx2] = FLOOR
            tiles[door_y][door_x] = SECRET_DOOR

            # Classify: 60% treasure, 40% lair
            if rng.random() < 0.60:
                ctype = 'treasure'
                theme = 'cache'
            else:
                ctype = 'lair'
                theme = _lair_theme(level)

            chambers.append({'room': room, 'type': ctype, 'theme': theme})
            break  # placed one; move to next anchor

    return chambers


# ---------------------------------------------------------------------------
# Spawn helpers  (unchanged signatures -- called by level_manager)
# ---------------------------------------------------------------------------

def _build_spawn_pool(level: int) -> dict:
    """Bell-curve-weighted pool of monster defs eligible at `level`.

    Each monster has peak_floor/spread/peak_weight from the unified curve
    (tools/balance/curve.py): common at its peak, rare at the edges, phasing out
    entirely past it (no hard min/max gates that would create jarring tier
    transitions). The lore floor (`min_level`) is still a hard physical-
    plausibility gate (e.g., seal demons can't appear at L1). Bosses, seal
    demons, and other story-locked entries carry peak_weight = 0 and are placed
    by level_manager / boss_levels, NOT from this pool.
    """
    from paths import data_path
    monsters_path = data_path('data', 'monsters.json')
    with open(monsters_path, encoding='utf-8') as f:
        all_defs = json.load(f)

    eligible = {}
    for k, v in all_defs.items():
        peak_weight = v.get('peak_weight', 0)
        if peak_weight <= 0:
            continue
        if v.get('min_level', 1) > level:
            continue
        peak_floor = v.get('peak_floor', v.get('min_level', 1))
        spread = max(1, v.get('spread', 10))
        distance = level - peak_floor
        bell = math.exp(-(distance ** 2) / (2 * spread ** 2))
        if bell < 0.005:
            continue  # vanishingly rare — drop entirely rather than rounding to floor
        weight = max(0.02, peak_weight * bell)
        eligible[k] = {**v, '_spawn_freq': weight}
    # The domain's kin weigh more (src/hazards.py): lore weights only, every
    # kind still eligible only from its own depth. (The floor's clan is laid
    # on top by _floor_pool.)
    import hazards
    for k, v in eligible.items():
        v['_spawn_freq'] *= hazards.kin_weight(level, v.get('family', ''))
    return eligible


def _floor_pool(level: int, dungeon=None) -> dict:
    """The spawn pool for one floor: _build_spawn_pool with the floor's
    resident clan weighing more (src/hazards.py)."""
    eligible = _build_spawn_pool(level)
    clan = getattr(dungeon, 'clan', None) if dungeon is not None else None
    if clan:
        import decor
        mult = float(decor.config().get('clans', {}).get('mult', 3.0))
        for v in eligible.values():
            if v.get('family') == clan:
                v['_spawn_freq'] *= mult
    return eligible


def _footprint_fits(defn, tx, ty, dungeon, monsters) -> bool:
    """Validate the FULL monster footprint at (tx, ty), not just the anchor.

    Multi-tile monsters (Fafnir 2x2 in his hand-crafted lair, Tiamat / Surtur /
    Ymir / Hrungnir 2x2 in deep-floor procedural rooms) need every tile of their
    NW-anchored footprint to be walkable AND unoccupied, so a Tiamat can't land
    straddling a wall.
    """
    fp = defn.get('footprint', [1, 1])
    fw, fh = int(fp[0]), int(fp[1])
    if fw == 1 and fh == 1:
        return True
    for ddy in range(fh):
        for ddx in range(fw):
            ftx, fty = tx + ddx, ty + ddy
            if not dungeon.is_walkable(ftx, fty):
                return False
            if any(m.x == ftx and m.y == fty for m in monsters):
                return False
    return True


def _spawn_one_in_room(room, eligible, dungeon, monsters, rng) -> bool:
    """Place one bell-curve-weighted monster on a free tile inside `room`.

    If it's a pack monster, its extras spawn in the SAME room (the intentional
    cluster). Appends to `monsters`; returns True if at least the leader landed.
    """
    from monster import Monster
    tiles = list(room.inner_tiles())
    rng.shuffle(tiles)
    for tx, ty in tiles:
        if not dungeon.is_walkable(tx, ty):
            continue
        if any(m.x == tx and m.y == ty for m in monsters):
            continue
        kind = _weighted_choice(eligible, rng)
        defn = {**eligible[kind], 'id': kind}
        # Multi-tile monsters must fit their whole footprint here; otherwise
        # fall through to the next tile rather than placing half-in-the-wall.
        if not _footprint_fits(defn, tx, ty, dungeon, monsters):
            continue
        _first = len(monsters)
        monsters.append(Monster(defn, tx, ty))

        # --- Pack spawning: variable extras based on level and frequency ---
        if defn.get('pack', False):
            # Low levels: 1-2 extras. Mid: 2-3. Deep: 2-4. High freq = bigger.
            freq = defn.get('frequency', 3)
            ml = defn.get('min_level', 1)
            if ml >= 60:
                base_min, base_max = 2, 4
            elif ml >= 30:
                base_min, base_max = 2, 3
            else:
                base_min, base_max = 1, 2
            if freq >= 5:                 # high-frequency monsters get +1 max
                base_max += 1
            if rng.random() < 0.30:       # 30% chance of a smaller pack (variety)
                base_max = base_min
            pack_extra = rng.randint(base_min, base_max)
            # A pack whose lore fixes its number (the three Furies, the
            # scorpion-man and his wife, Keres three to five) says so:
            # pack_size [min, max] counts the whole pack, leader included.
            _ps = defn.get('pack_size')
            if _ps:
                pack_extra = rng.randint(int(_ps[0]), int(_ps[-1])) - 1
            # Set down beside the first, nearest tiles first (the shuffle
            # breaks ties): any free tile of the room scattered a pack of
            # rats across it (Brandon's play-test, 2026-11-22).
            near = sorted(tiles, key=lambda t: max(abs(t[0] - tx), abs(t[1] - ty)))
            for ptx, pty in near:
                if pack_extra <= 0:
                    break
                if not dungeon.is_walkable(ptx, pty):
                    continue
                if any(m.x == ptx and m.y == pty for m in monsters):
                    continue
                monsters.append(Monster({**defn}, ptx, pty))
                pack_extra -= 1
            # One pack (src/packs.py): a wolf pack may be led by its parent,
            # a kobold den has its snares and caltrops laid round it.
            import packs
            if packs.pack_of(kind) is not None:
                packs.on_spawned(monsters[_first:], dungeon, rng, pool=eligible, monsters=monsters)
        return True
    return False


def spawn_monsters(rooms: List[Room], level: int, dungeon: Dungeon,
                   min_count: int = None, max_count: int = None,
                   existing: list = None) -> list:
    """Place a fixed COUNT of monsters, each in a randomly-chosen room.

    This intentionally LUMPS — it is the right tool for targeted clusters
    (zoo / graveyard / barracks / den / lair extras) and one-off wandering
    spawns. For whole-floor population use populate_floor() instead, which
    spreads a baseline across every room. Skips the first room.

    `existing`: monsters already on the floor, whose tiles are taken (the
    extras of a den or a zoo were set down blind and could stand on them).
    Only the new monsters are returned.
    """
    eligible = _floor_pool(level, dungeon)
    if not eligible:
        return []
    rng = random_streams.own_stream()
    if min_count is None:
        min_count = min(4 + level // 10, 8)
    if max_count is None:
        max_count = min(6 + level // 5, 14)
    count = rng.randint(min_count, max_count)
    # Placeholders for every tile already taken, so the new ones avoid them.
    from types import SimpleNamespace as _Taken
    _held = []
    for _m in (existing or ()):
        if getattr(_m, 'alive', True):
            _fw, _fh = getattr(_m, 'footprint', (1, 1))
            _held += [_Taken(x=_m.x + _dx, y=_m.y + _dy)
                      for _dx in range(_fw) for _dy in range(_fh)]
    monsters = list(_held)
    spawn_rooms = rooms[1:]
    for _ in range(count):
        if not spawn_rooms:
            break
        _spawn_one_in_room(rng.choice(spawn_rooms), eligible, dungeon, monsters, rng)
    return monsters[len(_held):]


def spawn_themed(room: Room, level: int, dungeon: Dungeon, words=(), families=(),
                 count: tuple = (3, 5), existing: list = None, rng=None) -> list:
    """Creatures of one theme set down in one room: kinds of the floor's own
    pool whose id or name holds one of ``words``; failing those, kinds of
    ``families``; failing those, the plain pool. (A lair drew from the
    general pool and then hoped: a yuan-ti lair held a serpent 0% of the
    time, G2.) Only the new monsters are returned."""
    rng = rng or random_streams.own_stream()
    eligible = _floor_pool(level, dungeon)
    words = [w.lower() for w in words or ()]
    themed = {k: v for k, v in eligible.items()
              if words and any(w in k or w in str(v.get('name', '')).lower() for w in words)}
    if not themed and families:
        themed = {k: v for k, v in eligible.items() if v.get('family') in families}
    pool = themed or eligible
    if not pool:
        return []
    from types import SimpleNamespace as _Taken
    held = []
    for _m in (existing or ()):
        if getattr(_m, 'alive', True):
            _fw, _fh = getattr(_m, 'footprint', (1, 1))
            held += [_Taken(x=_m.x + _dx, y=_m.y + _dy) for _dx in range(_fw) for _dy in range(_fh)]
    monsters = list(held)
    want = rng.randint(int(count[0]), int(count[-1]))
    tries = 0
    while len(monsters) - len(held) < want and tries < want * 4:
        tries += 1
        if not _spawn_one_in_room(room, pool, dungeon, monsters, rng):
            break
    return monsters[len(held):][:max(want, 1) + 3]


# Fewest monsters a generated floor starts with (plus one per eight floors).
# 3.5.1: 8 (was 6), with the per-room roll's base at 0.62 (was 0.50;
# level_manager): a floor is peopled when it is made, and newcomers come
# only to a hero who lingers (src/wanderers.py).
MIN_FLOOR_MONSTERS = 8
FLOOR_DENSITY_BASE = 0.62


MIMIC_FIRST_FLOOR = 8
MIN_LOOT_ROOMS = 10
EARLY_POTION_FLOORS = 20
# A loot room's chance of a coating or a flask (winning-build plan 3.5,
# slice 5): about one a floor of ten rooms.
FLASK_ROOM_CHANCE = 0.10
# Loot volume (BALANCE_REVIEW_LOOT_AND_FOOD_2026_10_26, L5). A loot room held
# a piece of gear a third of the time and rings and amulets were a quarter of
# its magic finds: by floor 5 a hero had picked up thirty pieces of gear and
# seven rings, nine armor slots were full and monsters hit only their minimum.
ROOM_GEAR_CHANCE = 0.25
# Weighted slots each item class gets in a floor's magic pool
# (_item_eligible_weighted); a class not named here gets SLOTS_PER_TYPE (20).
CLASS_POOL_SLOTS = {'Accessory': 13}
# A hidden treasure chamber is a cache, not an armory (L4): coin, treasure,
# potions and scrolls. Its own pass skips the MIN_LOOT_ROOMS repeat.
CHAMBER_CACHE_ITEMS = (3, 5)
# Gold in special rooms, as a share of the floor's income (economy.py).
ZOO_GOLD_SHARE = 0.5
VAULT_GOLD_SHARE = 0.5
TREASURY_GOLD_SHARE = (0.15, 0.35)


def populate_floor(rooms: List[Room], level: int, dungeon: Dungeon,
                   occupancy: float = None) -> list:
    """Populate a whole floor by rolling EVERY room for occupancy.

    The old approach rolled a small global count and let each monster pick a
    room at random — with far more rooms than monsters, most rooms came up empty
    and the rest got lumped (the "all the monsters are in one corner" bug).
    NetHack instead rolls each room independently, so a baseline spreads across
    the level; packs / dens / zoos then cluster intentionally on top.

    `occupancy` is the per-room probability of a baseline monster (the caller's
    depth `density`, ~0.50 shallow → 0.95 deep). It is clamped so shallow floors
    never feel barren and deep floors still leave a few empty rooms for breathing
    space. Skips the first room.
    """
    # The floor's clan: most floors are held by one family (src/hazards.py),
    # chosen once, before anything is set down.
    import hazards
    if getattr(dungeon, 'clan', None) is None and not getattr(dungeon, '_clan_rolled', False):
        dungeon._clan_rolled = True
        dungeon.clan = hazards.pick_clan(level, _build_spawn_pool(level))
        # (Its arrival line is said once the floor is peopled, and only if
        # the family really does hold it: LevelManager.generate.)
    eligible = _floor_pool(level, dungeon)
    if not eligible:
        return []
    rng = random_streams.own_stream()
    monsters = []
    spawn_rooms = rooms[1:]
    if not spawn_rooms:
        # A maze floor can come out as one big region, which is also the
        # arrival "room". Skipping it left about 1 maze floor in 100 with no
        # monsters at all; fill the region itself instead.
        spawn_rooms = list(rooms)
    if not spawn_rooms:
        return monsters
    if occupancy is None:
        occupancy = min(FLOOR_DENSITY_BASE + level / 130, 0.95)
    per_room_p = max(0.45, min(0.92, occupancy))
    # The clan's seat (src/clan_marks.py): one or two big rooms where its own
    # kinds live, the first never empty. Who is there, not how many: a seat
    # rolls its room like any other, from the clan's kinds only.
    import clan_marks
    seats = clan_marks.pick_seats(dungeon, spawn_rooms, rng) if getattr(dungeon, 'clan', None) else []
    seat_pool = clan_marks.seat_pool(eligible, dungeon.clan) if seats else {}
    _always = bool(clan_marks.rules().get('seat_always_peopled', True))
    for room in spawn_rooms:
        if seat_pool and room in seats:
            if (_always and room is seats[0]) or rng.random() < per_room_p:
                _spawn_one_in_room(room, seat_pool, dungeon, monsters, rng)
            continue
        if rng.random() < per_room_p:
            _spawn_one_in_room(room, eligible, dungeon, monsters, rng)
    # A floor with only a handful of rooms (the maze floors 10, 30, 50, 70
    # and 90 find three or four) rolled only that many times and started
    # with one to six monsters: a free floor every ten. Fill those up to a
    # count that follows depth.
    floor_min = min(MIN_FLOOR_MONSTERS + level // 8, 20)
    tries = 0
    while len(monsters) < floor_min and tries < floor_min * 6:
        tries += 1
        _spawn_one_in_room(rng.choice(spawn_rooms), eligible, dungeon, monsters, rng)
    return monsters


# ---------------------------------------------------------------------------
# Chest-template helpers (2026-05-19 rebuild)
# ---------------------------------------------------------------------------

def _floor_band(level: int) -> str:
    """Map a floor number to the band key used in chest_templates.json.
    Bands match the proposal's spawn-weight buckets exactly."""
    if level <= 15:
        return 'L1_15'
    if level <= 30:
        return 'L16_30'
    if level <= 50:
        return 'L31_50'
    if level <= 70:
        return 'L51_70'
    if level <= 90:
        return 'L71_90'
    return 'L91_100'


# v2.6.6: chest traps live in data/chest_traps.json, keyed by CHEST tier (not
# floor tier). Selection happens at FAILURE time via container_system.pick_trap_for_chest.
# The inline _CHEST_TRAPS_BY_TIER dict and _roll_trap_for_level function were
# retired (they scaled trap severity by floor, which meant a T1 wooden chest at
# floor 50 fired a T3 shock trap -- wrong).


def spawn_items(rooms: List[Room], level: int, dungeon: Dungeon,
                structures: bool = True) -> list:
    """Spawn items, containers, and lockpicks in dungeon rooms.

    ``structures=False`` spawns loot only and skips every floor-level
    structure (mystery altars, special rooms, traps, quest
    shrines / altars). A second pass must never build them twice. (A
    hidden treasure chamber has its own cache, spawn_chamber_cache.)
    """
    from items import (load_items, Container, pick_random_weapon_for_floor, pick_random_armor_for_floor,
                       pick_random_shield_for_floor)

    rng          = random_streams.own_stream()
    ground_items = []

    # A floor with only a handful of rooms (the maze floors 10, 30, 50, 70
    # and 90 find three or four) rolled its loot only that many times and
    # held about a third of what its neighbours do. Such a floor rolls each
    # room more than once, up to MIN_LOOT_ROOMS rolls in all.
    loot_rooms = list(rooms[1:])
    if 0 < len(loot_rooms) < MIN_LOOT_ROOMS:
        loot_rooms = (loot_rooms * (MIN_LOOT_ROOMS // len(loot_rooms) + 1))[:MIN_LOOT_ROOMS]

    # -- Common gear (weapons / armor / shields) come from template+material
    # composition. Picks one per room (ROOM_GEAR_CHANCE) using bell-curve
    # material spawn weighted by depth. The legacy weapon.json / armor.json /
    # shield.json entries still load for UNIQUE/NAMED items, which spawn via
    # the secondary pool below — never duplicated against the procedurally-
    # generated set.
    from items import pick_random_gear_for_floor
    for room in loot_rooms:
        if rng.random() > ROOM_GEAR_CHANCE:
            continue
        # 5% of rolls find nothing special; the rest is weapon / armour piece
        # (any of the eight slots, the shirt included) / shield by the loot
        # split, 45 / 45 / 10 (data/gear_rules.json; it was 60 / 20 / 15).
        if rng.random() >= 0.95:
            continue
        gear = pick_random_gear_for_floor(level, rng)
        if gear is not None:
            _place_one([gear], room, dungeon, ground_items, rng)

    # -- Magic items: scrolls / wands / spellbooks / accessories --
    # 25% per room from this pool. Named uniques are explicitly EXCLUDED here
    # and roll separately below at a much rarer rate.
    # NOTE: ammo was split out of this pool 2026-05-20 — when it lived here,
    # the 14 ammo items competed against 419 magic items at <1% per room,
    # making ranged builds unviable. Ammo now rolls independently below.
    magic_pool: list = []
    for cls_name in ('accessory', 'wand', 'scroll', 'spellbook'):
        try:
            magic_pool += load_items(cls_name)
        except FileNotFoundError:
            pass

    magic_eligible = _item_eligible_weighted(magic_pool, level, rng)
    for room in loot_rooms:
        if rng.random() > 0.25:
            continue
        _place_one(magic_eligible, room, dungeon, ground_items, rng)

    # -- Ammo: independent 8% per-room roll so ranged builds can sustain.
    # Named ammo uniques (Arrows of Eros/Artemis, Bolts of Zeus) are
    # excluded from this pool — they spawn via chests or rare floor finds.
    try:
        ammo_pool = [it for it in load_items('ammo')
                     if it.id not in {'arrows_of_eros', 'arrows_of_artemis',
                                      'bolts_of_zeus', 'shotgun_shell'}]
    except FileNotFoundError:
        ammo_pool = []
    ammo_eligible = _item_eligible_weighted(ammo_pool, level, rng)
    for room in loot_rooms:
        if rng.random() > 0.08:
            continue
        _place_one(ammo_eligible, room, dungeon, ground_items, rng)

    # -- Named uniques (Hrunting, Excalibur, etc.) — VERY RARE floor drop --
    # 0.15% per room → roughly 1-in-80 floors yields a floor unique. Uniques
    # primarily spawn from chests now (template rare% scales their odds).
    # Floor finds are the lucky exception, not the rule.
    # Trimmed 2026-05-19 from 0.005 to 0.0015 alongside the chest template
    # rebuild — chest uniques now carry the bulk of per-run unique drops.
    UNIQUE_DROP_CHANCE_PER_ROOM = 0.0015
    unique_pool: list = []
    # (The named lights of legend, light.json, roll with the gear.)
    for cls_name in ('weapon', 'armor', 'shield', 'light'):
        try:
            items_in_class = load_items(cls_name)
            unique_pool += [it for it in items_in_class
                            if getattr(it, 'is_unique', False)]
        except FileNotFoundError:
            pass
    unique_eligible = _item_eligible_weighted(unique_pool, level, rng)
    for room in loot_rooms:
        if rng.random() > UNIQUE_DROP_CHANCE_PER_ROOM:
            continue
        _place_one(unique_eligible, room, dungeon, ground_items, rng)

    # -- Containers -- guaranteed minimum 1; diminishing extras ----------------
    # 2026-05-19 rebuild: chests are now picked from data/chest_templates.json
    # using floor-band spawn weights. The Container instance carries a
    # template_id which container_system reads to drive escalator-chain loot.
    from items import load_chest_templates
    chest_templates = load_chest_templates()
    band = _floor_band(level)

    # Mimic chance scales with depth — keeps mimics a real threat through
    # endgame, when players have more HP and might otherwise treat chests as
    # free loot. Brandon, 2026-11-16: "i havent seen a mimic in a loooong
    # while... they should be way more common." With about 3.4 chests a
    # floor that was one mimic every five floors; now F8-20 = 18% (about one
    # every other floor), F21-50 = 22%, F51-80 = 26%, F81+ = 30% (about one a
    # floor). Was 6 / 9 / 12 / 15%. Mimic-Sense (aberrations) and a careful
    # look are the answer to them.
    if level < MIMIC_FIRST_FLOOR:
        # The mimic is a floor-8 monster. On floor 1 it had three times the
        # hit points of anything else there and bit for a fifth of a new
        # character's health before the fight began.
        _MIMIC_CHANCE = 0.0
    elif level <= 20:
        _MIMIC_CHANCE = 0.18
    elif level <= 50:
        _MIMIC_CHANCE = 0.22
    elif level <= 80:
        _MIMIC_CHANCE = 0.26
    else:
        _MIMIC_CHANCE = 0.30

    # Pre-filter templates to those that spawn in this floor band
    _band_pool: list[tuple[str, dict, int]] = []
    for tid, tdef in chest_templates.items():
        w = int(tdef.get('spawn_weight_by_band', {}).get(band, 0))
        if w > 0:
            _band_pool.append((tid, tdef, w))

    def pick_container() -> Optional[Container]:
        if not _band_pool:
            return None
        weights = [w for _, _, w in _band_pool]
        tid, tdef, _ = rng.choices(_band_pool, weights=weights, k=1)[0]
        # v2.6.6: trapped/trap_chance retired. Every failed pick fires a trap
        # keyed to CHEST tier via container_system.pick_trap_for_chest, so the
        # per-chest trap-roll at spawn is no longer needed.
        # Templated chests carry gold_share (container_system.chest_gold);
        # gold_range is kept only for a template that still writes one.
        gold_range = tdef.get('gold_range', [0, 0])
        defn = {
            'id':           tid,
            'name':         tdef.get('name', tid),
            'symbol':       tdef.get('symbol', '&'),
            'color':        tdef.get('color', [180, 140, 60]),
            'weight':       30.0,
            'min_level':    1,
            'item_class':   'container',
            'tier':         int(tdef.get('tier', 1)),
            'quiz_tier':    int(tdef.get('quiz_tier', tdef.get('tier', 1))),
            'quiz_threshold': 1,   # v2.6.6: 1-Q threshold, tier drives difficulty
            'gold':         gold_range,
            'extra_item_chance': 0.40,
            'template_id':  tid,
            'lore':         tdef.get('lore', ''),
        }
        inst = Container(defn)
        inst.is_mimic = rng.random() < _MIMIC_CHANCE
        return inst

    # Guaranteed first container
    for room in rng.sample(loot_rooms, len(loot_rooms)):
        c = pick_container()
        if c and _place_one([c], room, dungeon, ground_items, rng):
            break

    # Additional containers: every loot room rolls, at 55% until one lands,
    # then 25% a room until the next, then 11%... so a floor of ten rooms
    # holds about 3.4 ordinary chests (2.8 on six rooms, 4 on eighteen).
    # That count is kept on purpose (BALANCE_REVIEW_LOOT_AND_FOOD_2026_10_26
    # L1): halving it cost casual players at Asterion even with the potions,
    # gold and uniques put back elsewhere. What a chest holds was cut instead
    # (container_system.MAX_GEAR_PLAIN_CHEST, the jewelry box's table).
    extra_chance = 0.55
    for room in rng.sample(loot_rooms, len(loot_rooms)):
        if rng.random() > extra_chance:
            continue
        c = pick_container()
        if c:
            _place_one([c], room, dungeon, ground_items, rng)
        extra_chance *= 0.45   # 0.55 -> 0.25 -> 0.11 -> ... per chest placed

    # Lockpicks no longer spawn — the Master Lockpick is a permanent inventory
    # item granted at char-creation. Eco quiz is the gating mechanic.

    # -- Food -- 2-4 items scattered across rooms ------------------------------
    try:
        all_food = load_items('food')
    except FileNotFoundError:
        all_food = []

    eligible_food = _food_eligible(all_food, level)
    food_count = rng.randint(2, 4)
    food_rooms = rng.sample(rooms[1:], min(food_count, len(rooms) - 1))
    for room in food_rooms:
        _place_one(eligible_food, room, dungeon, ground_items, rng)

    # -- Foraged ingredients -- 1-3 per floor (terrain-grown: mushrooms,
    # river salt, swamp moss, crystal shards, etc.).
    #
    # ONLY `tier_role == 'dungeon'` ingredients may spawn as floor loot. Every
    # other ingredient (the monster parts, `prime`, and the boss trophies) is
    # MONSTER-DERIVED and obtainable ONLY by harvesting a corpse via the animal
    # quiz — never as ground loot or a death-drop.
    #
    # This used to filter by plant-name keywords ('spore', 'vine', 'mold', ...),
    # which leaked monster primes whose names happen to contain those substrings
    # onto the floor (e.g. "gas spore" matched 'spore', "Hell Bovine" matched
    # 'vine'). The keyword path is gone; foraged terrain ingredients are tagged
    # tier_role 'dungeon' in ingredient.json, so an explicit tier check is both
    # correct and leak-proof.
    try:
        all_ingredients = load_items('ingredient')
    except FileNotFoundError:
        all_ingredients = []
    plant_ingredients = [
        ing for ing in all_ingredients
        if getattr(ing, 'tier_role', '') == 'dungeon'
        and ing.min_level <= level
    ]
    if plant_ingredients:
        ing_count = rng.randint(1, 3)
        ing_rooms = rng.sample(rooms[1:], min(ing_count, len(rooms) - 1))
        for room in ing_rooms:
            _place_one(plant_ingredients, room, dungeon, ground_items, rng)

    # -- Potions -- 1-2 per level, weighted by floorSpawnWeight ----------------
    try:
        all_potions = load_items('potion')
    except FileNotFoundError:
        all_potions = []

    eligible_potions = _item_eligible_weighted(all_potions, level, rng)
    # One more on the early floors: plain chests now hold two or three
    # things, not five, and most of a new character's healing came from them.
    potion_count = rng.randint(1, 2) + (1 if level <= EARLY_POTION_FLOORS else 0)
    potion_rooms = rng.sample(rooms[1:], min(potion_count, len(rooms) - 1))
    for room in potion_rooms:
        _place_one(eligible_potions, room, dungeon, ground_items, rng)

    # -- Coatings and flasks (coatings.py, data/items/flask.json) ------------
    # Silver dust, holy water, fire oil and the rest, each kind by its own
    # floor band: FLASK_ROOM_CHANCE a loot room, about one a floor.
    try:
        all_flasks = load_items('flask')
    except FileNotFoundError:
        all_flasks = []
    eligible_flasks = _item_eligible_weighted(all_flasks, level, rng)
    for room in loot_rooms:
        if rng.random() > FLASK_ROOM_CHANCE:
            continue
        _place_one(eligible_flasks, room, dungeon, ground_items, rng)

    # -- Lights: torches, lanterns, lamps (lights.py, data/items/light.json) --
    # The commons, each kind by its own floor band: lights.room_chance() a
    # loot room, about one a floor. A torch comes in a bundle (dress_spawn
    # rolls its count). The named lights roll with the other uniques above.
    try:
        import lights as _lights
        all_lights = [it for it in load_items('light') if not getattr(it, 'is_unique', False)]
        _light_chance = _lights.room_chance()
    except FileNotFoundError:
        all_lights, _light_chance = [], 0.0
    eligible_lights = _item_eligible_weighted(all_lights, level, rng)
    for room in loot_rooms:
        if rng.random() > _light_chance:
            continue
        _place_one(eligible_lights, room, dungeon, ground_items, rng)

    # -- Soul Spheres -- by floor band, from artifact.json ---------------------
    # Each of the six has its own chance per floor in its band
    # ('floor_spawn_chance': a Soul Sphere about 8% on floors 1-33, a Master
    # Sphere none before 67; each Hearth Sphere a tenth of its tier). ONE draw
    # picks at most one. Which sphere turns up depends on the band, like any
    # loot; what hatches from it never does (pet_system.hatch_level).
    from pet_system import sphere_for_floor
    sphere_id = sphere_for_floor(level, rng)
    if sphere_id:
        from items import make_item_by_id
        sphere = make_item_by_id('artifact', sphere_id)
        if sphere is not None:
            # (A one-room maze floor has no rooms[1:]: this raised IndexError
            # and took the whole floor's generation with it.)
            sphere_room = rng.choice(rooms[1:] or rooms)
            if not _place_one([sphere], sphere_room, dungeon, ground_items, rng):
                # The room it rolled is already full (a small maze room
                # after the loot pass): the sphere goes to the next room
                # with a free floor tile, never silently lost (wiring
                # audit 2026-10-18: about one rolled sphere in forty on a
                # maze floor vanished).
                for other in rooms[1:] + rooms[:1]:
                    if other is not sphere_room and _place_one(
                            [sphere], other, dungeon, ground_items, rng):
                        break

    # Everything below builds floor-level STRUCTURES (mystery altars,
    # special rooms, coin and lairs, vault gold, traps, quest shrines and altars).
    # They must be built exactly once per floor: a loot-only pass passes
    # structures=False to stop here.
    if not structures:
        return ground_items

    # -- Mystery altars --------------------------------------------------------
    try:
        from mystery_system import spawn_mystery_for_level
        mystery_result = spawn_mystery_for_level(level, rooms, dungeon, ground_items, rng)
        if mystery_result:
            altar, key = mystery_result
            ground_items.append(altar)
            if key:
                ground_items.append(key)
    except Exception:
        pass  # mystery system is optional; don't crash dungeon gen on error

    # -- Traders ----------------------------------------------------------------
    # Not placed here any more: the run plans its traders once (traders.py,
    # from the Road's seed) and game_traders.py places one on first arrival,
    # so a trader draws nothing from this floor's random stream.

    # -- Special rooms (up to 2 per floor) -------------------------------------
    # First-roll: 40% chance. Second-roll: 25% chance (after first succeeded).
    # Second special room picks a DIFFERENT room and a DIFFERENT type for variety.
    _used_special_rooms: set = set()
    _used_special_types: set = set()
    _SPECIAL_ROOM_CHANCES = (0.40, 0.25)
    # A clan's seat is kept for the clan (src/clan_marks.py): no other special
    # room takes it, and the clan's own room leans to it (below).
    import clan_marks
    _seat_xy = {(r.x, r.y) for r in clan_marks.seat_rooms(dungeon)}
    for _attempt_idx, _attempt_chance in enumerate(_SPECIAL_ROOM_CHANCES):
        if rng.random() >= _attempt_chance or len(rooms) <= 3:
            continue
        _available_rooms = [r for r in rooms[2:]
                            if (r.x, r.y) not in _used_special_rooms
                            and (r.x, r.y) not in _seat_xy]
        if not _available_rooms:
            continue
        special_room = rng.choice(_available_rooms)
        _used_special_rooms.add((special_room.x, special_room.y))
        cx, cy = special_room.center

        # Build level-gated candidate list, excluding already-used types
        candidates = ['treasury', 'library', 'shrine', 'monster_den']
        if level >= 5:
            candidates.append('zoo')
        if level >= 8:
            candidates.append('beehive')
        if level >= 10:
            candidates.append('graveyard')
        if level >= 12:
            candidates.append('barracks')
        if level >= 15:
            candidates.append('swamp')
        if level >= 18:
            candidates.append('throne_room')
        candidates = [c for c in candidates if c not in _used_special_types]
        if not candidates:
            continue

        room_type = rng.choice(candidates)
        # The clan's own room (orcs a barracks, the dead a graveyard), set in
        # its seat when one is free (src/clan_marks.py).
        _lean = clan_marks.lean_room(dungeon, candidates, rng) if getattr(
            dungeon, 'clan', None) else None
        if _lean:
            room_type = _lean
            _seat = clan_marks.free_seat(dungeon, _used_special_rooms)
            if _seat is not None:
                _used_special_rooms.discard((special_room.x, special_room.y))
                special_room = _seat
                _used_special_rooms.add((_seat.x, _seat.y))
                cx, cy = special_room.center
        _used_special_types.add(room_type)
        dungeon.special_rooms[(cx, cy)] = room_type

        if room_type == 'treasury':
            for _ in range(2):
                c = pick_container()
                if c:
                    _place_one([c], special_room, dungeon, ground_items, rng)
            import economy
            gold_amount = economy.roll_share(rng, level, TREASURY_GOLD_SHARE)
            tiles_in_room = [(tx, ty) for tx, ty in special_room.inner_tiles()
                             if dungeon.tiles[ty][tx] == FLOOR and
                             not any(i.x == tx and i.y == ty for i in ground_items)]
            if tiles_in_room:
                from items import add_gold_to_tile
                gx, gy = rng.choice(tiles_in_room)
                # A treasury's plate and gems (treasure.py), from a generator
                # of its own so no later roll moves; the coin beside them is
                # the rest of the hoard's worth.
                import treasure as _tr
                _trng = _tr.private_rng(rng, level, 0x7EA5)
                _tval = _tr.place(ground_items, [t for t in tiles_in_room if t != (gx, gy)], level,
                                  _trng, _trng.randint(*_tr.TREASURY_PIECES))
                add_gold_to_tile(ground_items, _tr.coin_after_treasure(gold_amount, _tval), gx, gy)

        elif room_type == 'library':
            try:
                # Weighted like the rest of the floor (it was a flat pick of
                # everything with min_level <= floor: half the scroll kinds
                # on floor 20 were tier 3).
                from items import is_random_loot
                scrolls = _item_eligible_weighted(
                    [i for i in load_items('scroll') if is_random_loot(i)], level, rng)
                books = _item_eligible_weighted(
                    [i for i in load_items('spellbook') if is_random_loot(i)], level, rng)
                for _ in range(3):
                    if scrolls:
                        _place_one([copy.copy(rng.choice(scrolls))], special_room, dungeon, ground_items, rng)
                if books and rng.random() < 0.5:
                    _place_one([copy.copy(rng.choice(books))], special_room, dungeon, ground_items, rng)
            except Exception:
                pass

        elif room_type == 'shrine':
            tiles_in_room = [(tx, ty) for tx, ty in special_room.inner_tiles()
                             if dungeon.tiles[ty][tx] == FLOOR]
            if tiles_in_room:
                ax, ay = rng.choice(tiles_in_room)
                dungeon.tiles[ay][ax] = ALTAR

        elif room_type == 'monster_den':
            # Extra monsters spawned by level_manager after spawn_items()
            pass

        elif room_type == 'zoo':
            # Gold piles on most inner tiles; message handled in main.py via special_rooms
            from items import add_gold_to_tile
            import economy
            # The whole hoard is about half a floor's income, spread over the
            # tiles. (It was level*2..5 a tile with no ceiling: up to 30,000
            # gold on floor 81, four floors' worth.)
            _tiles = [(tx, ty) for tx, ty in special_room.inner_tiles()
                      if dungeon.tiles[ty][tx] == FLOOR and rng.random() < 0.70
                      and not any(i.x == tx and i.y == ty for i in ground_items)]
            _raw = [rng.randint(2, 5) for _ in _tiles]
            _scale = economy.floor_income(level) * ZOO_GOLD_SHARE / max(1, sum(_raw))
            for (tx, ty), r in zip(_tiles, _raw):
                add_gold_to_tile(ground_items, max(1, int(r * _scale)), tx, ty)

        elif room_type == 'graveyard':
            # Place GRAVE tiles on ~20% of inner floor tiles; also drop 1-2 corpses
            grave_count = 0
            for tx, ty in special_room.inner_tiles():
                if dungeon.tiles[ty][tx] == FLOOR and rng.random() < 0.20:
                    dungeon.tiles[ty][tx] = GRAVE
                    grave_count += 1
            # Place 1-2 corpse items on remaining floor tiles
            try:
                from food_system import make_corpse
                corpse_tiles = [(tx, ty) for tx, ty in special_room.inner_tiles()
                                if dungeon.tiles[ty][tx] == FLOOR
                                and not any(i.x == tx and i.y == ty for i in ground_items)]
                corpse_count = rng.randint(1, 2)
                for _ in range(min(corpse_count, len(corpse_tiles))):
                    if not corpse_tiles:
                        break
                    tx, ty = corpse_tiles.pop(rng.randint(0, len(corpse_tiles) - 1))
                    corpse = make_corpse('skeleton', tx, ty)
                    ground_items.append(corpse)
            except Exception:
                pass

        elif room_type == 'beehive':
            # Food items on ~30% of tiles
            if eligible_food:
                for tx, ty in special_room.inner_tiles():
                    if dungeon.tiles[ty][tx] == FLOOR and rng.random() < 0.30:
                        if not any(i.x == tx and i.y == ty for i in ground_items):
                            inst = copy.copy(rng.choice(eligible_food))
                            inst.x = tx
                            inst.y = ty
                            ground_items.append(inst)

        elif room_type == 'barracks':
            # 2-3 ordinary weapon/armor pieces, composed for this floor.
            # (weapon.json / armor.json now hold only named uniques, so
            # drawing from them here handed out Excalibur-class items and
            # quest rewards at many times the intended unique drop rate.)
            for _ in range(rng.randint(2, 3)):
                if rng.random() < 0.5:
                    gear = pick_random_weapon_for_floor(level, rng)
                else:
                    gear = pick_random_armor_for_floor(level, rng)   # any slot
                if gear is not None:
                    _place_one([gear], special_room, dungeon, ground_items, rng)

        elif room_type == 'swamp':
            # Replace ~40% of inner tiles with WATER; spawn food on remaining
            # floor (_flood_swamp).
            _flood_swamp(dungeon, special_room, ground_items, rng)
            # Food on remaining floor tiles
            if eligible_food:
                for tx, ty in special_room.inner_tiles():
                    if dungeon.tiles[ty][tx] == FLOOR and rng.random() < 0.25:
                        if not any(i.x == tx and i.y == ty for i in ground_items):
                            inst = copy.copy(rng.choice(eligible_food))
                            inst.x = tx
                            inst.y = ty
                            ground_items.append(inst)

        elif room_type == 'throne_room':
            # Place a THRONE tile at room center; place 1 container
            tcx, tcy = special_room.center
            if dungeon.tiles[tcy][tcx] == FLOOR:
                dungeon.tiles[tcy][tcx] = THRONE
            c = pick_container()
            if c:
                _place_one([c], special_room, dungeon, ground_items, rng)

    # -- Coins on the floor, and lairs ------------------------------------------
    # Gold by lore (ECONOMY_REFACTOR_PROPOSAL D1): beasts carry no coin, so
    # the coin lies where people lost it. A few rooms hold a small pile
    # (a dropped purse, a dead man's pay), and a monster den or a barracks
    # holds a lair's heap. Drawn from a private generator keyed on the
    # floor generator's state, so the shared stream and every layout and
    # item roll after this are exactly as before.
    import economy
    from items import add_gold_to_tile
    _coin_rng = random.Random(hash((tuple(rng.getstate()[1][:8]), level, 0xC015)))
    _special_centres = set(dungeon.special_rooms)
    for _room in rooms[1:]:
        if _room.center in _special_centres or _coin_rng.random() >= economy.COIN_PILE_CHANCE:
            continue
        _free = [(tx, ty) for tx, ty in _room.inner_tiles()
                 if dungeon.tiles[ty][tx] == FLOOR
                 and not any(i.x == tx and i.y == ty for i in ground_items)]
        if _free:
            gx, gy = _coin_rng.choice(_free)
            add_gold_to_tile(ground_items, economy.roll_share(_coin_rng, level,
                                                              economy.COIN_PILE_SHARE), gx, gy)
    for (cx, cy), _kind in list(dungeon.special_rooms.items()):
        if _kind not in ('monster_den', 'barracks'):
            continue
        _room = next((r for r in rooms if r.center == (cx, cy)), None)
        if _room is None:
            continue
        _free = [(tx, ty) for tx, ty in _room.inner_tiles()
                 if dungeon.tiles[ty][tx] == FLOOR
                 and not any(i.x == tx and i.y == ty for i in ground_items)]
        if _free:
            gx, gy = _coin_rng.choice(_free)
            _lair_coin = economy.roll_share(_coin_rng, level, economy.LAIR_GOLD_SHARE)
            # What the den's dead victims carried: sometimes a piece of
            # treasure among the coin (treasure.py LAIR_CHANCE).
            import treasure as _tr
            _tval = 0
            if _coin_rng.random() < _tr.LAIR_CHANCE:
                _tval = _tr.place(ground_items, [t for t in _free if t != (gx, gy)], level, _coin_rng, 1)
            add_gold_to_tile(ground_items, _tr.coin_after_treasure(_lair_coin, _tval), gx, gy)

    # -- Vault items (gold piles) -----------------------------------------------
    # Total vault gold is capped at 2000 — the raw rng.randint(level*5, level*15)
    # per inner tile could hit ~6000 at F100 across a 2x2 interior, which turns
    # the vault from "nice find" into "run-defining windfall". If the roll
    # would overshoot the cap, distribute proportionally across the tiles.
    if dungeon.vault is not None:
        from items import add_gold_to_tile
        import economy
        # (A flat 2,000: most of a floor's income at floor 20 and a fifth
        # of one at floor 99.)
        _VAULT_GOLD_CAP = economy.share(level, VAULT_GOLD_SHARE)
        vault_room = dungeon.vault['room']
        candidate_tiles = [(tx, ty) for tx, ty in vault_room.inner_tiles()
                           if dungeon.tiles[ty][tx] == FLOOR]
        raw_amounts = [rng.randint(level * 5, level * 15)
                       for _ in candidate_tiles]
        total = sum(raw_amounts)
        if total > _VAULT_GOLD_CAP and total > 0:
            scale = _VAULT_GOLD_CAP / total
            raw_amounts = [max(1, int(a * scale)) for a in raw_amounts]
        # A closed vault keeps gems and plate too (treasure.py VAULT_PIECES,
        # its own generator); the coin shrinks by what they are worth.
        import treasure as _tr
        _vrng = _tr.private_rng(rng, level, 0x7A17)
        _vtiles = list(candidate_tiles)
        _vval = 0
        for _ in range(_vrng.randint(*_tr.VAULT_PIECES)):
            if not _vtiles:
                break
            _t = _vtiles[_vrng.randrange(len(_vtiles))]
            _piece = _tr.roll(level, _vrng, None, *_t)
            if _piece is not None:
                ground_items.append(_piece)
                _vval += _tr.total_value(_piece)
        _total = sum(raw_amounts)
        if _total > 0 and _vval:
            _keep = _tr.coin_after_treasure(_total, _vval) / _total
            raw_amounts = [max(1, int(a * _keep)) for a in raw_amounts]
        for (tx, ty), amount in zip(candidate_tiles, raw_amounts):
            add_gold_to_tile(ground_items, amount, tx, ty)

    # -- Floor traps -----------------------------------------------------------
    start_center = rooms[0].center if rooms else (0, 0)
    n_traps = rng.randint(1, min(3, 1 + level // 20))
    trap_candidates = []
    for ry in range(dungeon.height):
        for rx in range(dungeon.width):
            if (dungeon.tiles[ry][rx] == FLOOR
                    and (rx, ry) != start_center
                    and not any(i.x == rx and i.y == ry for i in ground_items)):
                trap_candidates.append((rx, ry))
    rng.shuffle(trap_candidates)
    # Never on the hero's first step: not the start tile, the up stair or
    # any tile beside them (about one floor in 300 put a trap next to the up
    # stair, floor 1 included: ROUND3 Q2). Filtered after the shuffle, so
    # the floor's dice are thrown exactly as before.
    _up, _down = _find_stair_tiles(dungeon.tiles, dungeon.width, dungeon.height)
    _no_trap = set()
    for _sx, _sy in [p for p in (start_center, _up) if p is not None]:
        _no_trap.update((_sx + dx, _sy + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    trap_candidates = [t for t in trap_candidates if t not in _no_trap]
    for tx, ty in trap_candidates[:n_traps]:
        import hazards
        trap = dict(hazards.pick_trap(level, TRAP_TYPES, rng))
        trap['revealed'] = False
        dungeon.traps[(tx, ty)] = trap

    # -- Ariadne quest items ---------------------------------------------------
    # Bronze Bull: guaranteed single spawn on one level in L10-15
    if level == 12:
        bull = _quest_artifact('bronze_bull')
        bull_room = rng.choice(rooms[1:]) if len(rooms) > 1 else rooms[0]
        if not _place_one([bull], bull_room, dungeon, ground_items, rng):
            _force_place_quest_item(bull, dungeon, ground_items)

    # Ariadne shrine: guaranteed single creation on L17
    if level == 17:
        _create_ariadne_shrine(dungeon, rooms, ground_items, rng)

    # -- Athena quest items (Medusa) -------------------------------------------
    # Eye of the Graeae: guaranteed single spawn on L29
    if level == 29:
        eye = _quest_artifact('eye_of_graeae')
        eye_room = rng.choice(rooms[1:]) if len(rooms) > 1 else rooms[0]
        if not _place_one([eye], eye_room, dungeon, ground_items, rng):
            _force_place_quest_item(eye, dungeon, ground_items)

    # Athena shrine: guaranteed single creation on L37
    if level == 37:
        _create_athena_shrine(dungeon, rooms, ground_items, rng)

    # -- Odin quest items (Fafnir) ---------------------------------------------
    # Broken Blade of Gram: guaranteed single spawn on L48
    if level == 48:
        from items import load_items, copy_at
        weapons = load_items('weapon')
        broken = next((w for w in weapons if w.id == 'broken_gram'), None)
        if broken:
            bg = copy_at(broken, 0, 0)
            bg_room = rng.choice(rooms[1:]) if len(rooms) > 1 else rooms[0]
            if not _place_one([bg], bg_room, dungeon, ground_items, rng):
                _force_place_quest_item(bg, dungeon, ground_items)
            # Never cursed (set on the PLACED copy; _place_one rolls BUC): a
            # pious player tests finds on altars, and an altar consumes a
            # cursed item, which would eat the quest.
            for _it in ground_items:
                if getattr(_it, 'id', '') == 'broken_gram':
                    _it.buc = 'uncursed'

    # Odin's Altar + shrine: guaranteed on L53
    if level == 53:
        _create_odin_shrine(dungeon, rooms, ground_items, rng)

    # -- Leather scraps (Vidar secret) -----------------------------------------
    # 10 scraps distributed across the dungeon, guaranteed spawn
    _LEATHER_SCRAP_LEVELS = [5, 13, 21, 28, 35, 42, 50, 58, 66, 73]
    if level in _LEATHER_SCRAP_LEVELS:
        scrap = _quest_artifact('leather_scrap')
        scrap_room = rng.choice(rooms[1:]) if len(rooms) > 1 else rooms[0]
        if not _place_one([scrap], scrap_room, dungeon, ground_items, rng):
            _force_place_quest_item(scrap, dungeon, ground_items)

    # -- Gleipnir component rooms (Fenrir quest) --------------------------------
    _GLEIPNIR_COMPONENTS = {
        62: ('cats_footstep', "Sound of a Cat's Footstep", [180, 160, 200]),
        65: ('womans_beard', "Beard of a Woman", [200, 170, 140]),
        68: ('mountain_root', "Root of a Mountain", [140, 130, 120]),
        71: ('fish_breath', "Breath of a Fish", [140, 200, 220]),
        74: ('bird_spittle', "Spittle of a Bird", [220, 220, 180]),
        77: ('bear_sinew', "Sinews of a Bear", [180, 140, 100]),
    }
    if level in _GLEIPNIR_COMPONENTS:
        comp_id, comp_name, comp_color = _GLEIPNIR_COMPONENTS[level]
        _create_gleipnir_room(dungeon, rooms, ground_items, rng, level,
                              comp_id, comp_name, comp_color)

    # -- Dwarven Forge: guaranteed on L78 ----------------------------------------
    # Below the last ingredient (77) and above Vidar's altar (79), so the
    # chain runs downhill: it stood on 76 and sent the player back up a floor.
    if level == 78:
        _create_dwarven_forge(dungeon, rooms, ground_items, rng)

    # -- Vidar's Altar: guaranteed on L79 ----------------------------------------
    if level == 79:
        _create_vidar_altar(dungeon, rooms, rng)

    # -- Altar of the Last Judgment: guaranteed on L99 ---------------------------
    if level == 99:
        _create_judgment_altar(dungeon, rooms, rng)

    return ground_items


# What a hidden treasure chamber's cache is made of, by weight.
CHAMBER_CACHE_KINDS = (('coin', 3), ('treasure', 2), ('potion', 3), ('scroll', 2))


def spawn_chamber_cache(room: Room, level: int, dungeon: Dungeon, rng) -> list:
    """A hidden treasure chamber's cache: CHAMBER_CACHE_ITEMS things that
    somebody walled up to keep, coin, treasure, potions and scrolls.

    The chamber used to re-run spawn_items on its one room. Once small
    floors rolled each room MIN_LOOT_ROOMS times, that pass made ten rooms'
    worth of loot, gear and magic first, and kept the first three to five:
    an armory behind every secret door (12% of all gear a run found)."""
    import economy
    import treasure as _tr
    from items import add_gold_to_tile, is_random_loot, load_items
    got: list = []
    potions = _item_eligible_weighted(load_items('potion'), level, rng)
    scrolls = _item_eligible_weighted(
        [s for s in load_items('scroll') if is_random_loot(s)], level, rng)
    names = [k for k, _ in CHAMBER_CACHE_KINDS]
    weights = [w for _, w in CHAMBER_CACHE_KINDS]
    for _ in range(rng.randint(*CHAMBER_CACHE_ITEMS)):
        kind = rng.choices(names, weights=weights, k=1)[0]
        if kind == 'potion' and potions:
            _place_one(potions, room, dungeon, got, rng)
            continue
        if kind == 'scroll' and scrolls:
            _place_one(scrolls, room, dungeon, got, rng)
            continue
        free = [(x, y) for x, y in room.inner_tiles()
                if dungeon.tiles[y][x] in (FLOOR, ICE)
                and not any(i.x == x and i.y == y for i in got)]
        if not free:
            continue
        x, y = rng.choice(free)
        if kind == 'treasure':
            piece = _tr.roll(level, rng, None, x, y)
            if piece is not None:
                got.append(piece)
                continue
        add_gold_to_tile(got, economy.roll_share(rng, level, economy.CACHE_COIN_SHARE), x, y)
    return got


def _force_place_quest_item(item, dungeon: Dungeon, ground_items: list):
    """Guaranteed placement: put item on any walkable tile (fallback for quest items)."""
    for y in range(dungeon.height):
        for x in range(dungeon.width):
            if dungeon.is_walkable(x, y):
                item.x, item.y = x, y
                ground_items.append(item)
                return
    # Absolute last resort: place at (1,1) regardless
    item.x, item.y = 1, 1
    ground_items.append(item)


def _quest_artifact(item_id: str, **overrides):
    """A fresh copy of a quest artifact from data/items/artifact.json.

    The quest items used to be built from inline dicts, so the lore written
    for them in the data file (the best breadcrumbs in the game) was never
    shown. Quest artifacts arrive identified: their name is the clue.
    """
    import copy as _copy
    from items import load_items
    template = next((a for a in load_items('artifact') if a.id == item_id), None)
    if template is None:
        return None
    item = _copy.copy(template)
    from items import make_fully_known
    make_fully_known(item)
    item.x = item.y = 0
    for k, v in overrides.items():
        setattr(item, k, v)
    return item


def _carve_sealed_shrine(dungeon: Dungeon, near: tuple, max_radius: int = 12,
                         avoid=None):
    """Carve a 3x3 chamber behind a wall near `near`, sealed on every side.

    Returns (door_xy, centre_xy) or None. The door tile stays WALL until the
    quest opens it and is the chamber's only link to the level.

    Geometry: the door `w` is a wall tile with floor on its near side
    (w - d). The chamber is the 3x3 centred TWO tiles beyond the door
    (w + 2d), so its near edge touches the door and nothing else. The whole
    5x5 around the centre must be solid wall first, which guarantees a wall
    ring around the carved 3x3.

    The previous version centred the 3x3 ONE tile beyond the door. That 3x3
    contained the door tile and its two neighbours on the room's own wall
    line; only the door was re-walled, so the "sealed" shrine stood open on
    about 98% of floors and the key item was never needed.

    ``avoid``: tiles the door may not open onto (the Mooble's cave never
    opens into a war-band's camp: war_bands.camp_tiles).
    """
    nx0, ny0 = near
    avoid = avoid or ()
    # The door must open onto floor the hero can walk to (a pool or a lava
    # river laid down earlier could cut the door's side of the wall off).
    reach = _reach_from_stairs(dungeon)
    for radius in range(1, max_radius + 1):
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if max(abs(dx), abs(dy)) != radius:
                    continue  # ring only: nearest candidates first
                wx, wy = nx0 + dx, ny0 + dy
                if not dungeon.in_bounds(wx, wy) or dungeon.tiles[wy][wx] != WALL:
                    continue
                for ddx, ddy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                    fx, fy = wx - ddx, wy - ddy            # room side of the door
                    if not dungeon.in_bounds(fx, fy) or dungeon.tiles[fy][fx] != FLOOR:
                        continue
                    # Nothing may stand on the doorstep (a stalagmite, a
                    # statue: src/decor.py), or the door cannot be reached.
                    if not dungeon.is_walkable(fx, fy):
                        continue
                    if reach and (fx, fy) not in reach:
                        continue
                    if (fx, fy) in avoid:
                        continue
                    sx, sy = wx + 2 * ddx, wy + 2 * ddy    # chamber centre
                    solid = True
                    for cx in range(sx - 2, sx + 3):
                        for cy in range(sy - 2, sy + 3):
                            # Keep one tile of map border intact as well.
                            if not (1 <= cx < dungeon.width - 1
                                    and 1 <= cy < dungeon.height - 1) \
                                    or dungeon.tiles[cy][cx] != WALL:
                                solid = False
                                break
                        if not solid:
                            break
                    if not solid:
                        continue
                    for cx in range(sx - 1, sx + 2):
                        for cy in range(sy - 1, sy + 2):
                            dungeon.tiles[cy][cx] = FLOOR
                    return (wx, wy), (sx, sy)
    return None


def _open_tile_beside(dungeon: Dungeon, pos: tuple):
    """A plain floor tile next to `pos` (fallback reward spot)."""
    px, py = pos
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        x, y = px + dx, py + dy
        if dungeon.in_bounds(x, y) and dungeon.tiles[y][x] == FLOOR:
            return x, y
    return None


def _find_or_place_feature(dungeon: Dungeon, rooms, rng, tile):
    """Position of an existing `tile` (FOUNTAIN / ALTAR), placing one if the
    floor has none. Returns None only if no room has a free centre.

    Only where the hero can walk from the stairs, when the floor allows it:
    a fountain or an altar on a pool's island was a quest step lost."""
    reach = _reach_from_stairs(dungeon)
    _ok = (lambda x, y: (x, y) in reach) if reach else (lambda x, y: True)
    for y in range(dungeon.height):
        for x in range(dungeon.width):
            if dungeon.tiles[y][x] == tile and _ok(x, y):
                return (x, y)
    candidates = list(rooms[1:]) if len(rooms) > 1 else list(rooms)
    rng.shuffle(candidates)
    for strict in (True, False):
        for room in candidates:
            cx, cy = room.center
            spots = [(cx + dx, cy + dy) for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
            if strict:
                spots += list(room.inner_tiles())
            for x, y in spots:
                if (dungeon.in_bounds(x, y) and dungeon.tiles[y][x] == FLOOR
                        and (not strict or _ok(x, y))):
                    dungeon.tiles[y][x] = tile
                    return (x, y)
    return None


def _make_ariadnes_thread():
    from items import Artifact
    thread = Artifact({
        'id': 'ariadnes_thread',
        'name': "Ariadne's Thread",
        'symbol': '&',
        'color': [255, 215, 100],
        'item_class': 'artifact',
        'weight': 0.1,
        'min_level': 15,
        'lore': ("A princess of Crete wound this ball of plain linen thread for a stranger whom she meant to save. Theseus tied one end to the door of the Labyrinth and paid it out behind him, and whatever walks those passages has never been able to step across it, or to hide from whoever holds the other end."),
    })
    from items import make_fully_known
    make_fully_known(thread)
    return thread


def _create_ariadne_shrine(dungeon: Dungeon, rooms, ground_items, rng):
    """Seal Ariadne's Thread in a chamber near a fountain (floor 17).

    Dropping the Bronze Bull at the fountain turns the chamber's wall into a
    door (game_divine). If no sealed spot can be carved the Thread is left
    beside the fountain rather than lost for the run.
    """
    fountain_pos = _find_or_place_feature(dungeon, rooms, rng, FOUNTAIN)
    if not fountain_pos:
        return
    dungeon.ariadne_fountain_pos = fountain_pos
    dungeon.atmosphere_messages.append(
        "Water runs somewhere on this floor. Now and then it sounds like a girl humming.")
    thread = _make_ariadnes_thread()
    carved = _carve_sealed_shrine(dungeon, fountain_pos)
    if carved:
        door, centre = carved
        dungeon.ariadne_shrine_door = door
        dungeon.ariadne_shrine_thread_pos = centre
        thread.x, thread.y = centre
    else:
        spot = _open_tile_beside(dungeon, fountain_pos) or fountain_pos
        thread.x, thread.y = spot
    ground_items.append(thread)


def _create_athena_shrine(dungeon: Dungeon, rooms, ground_items, rng):
    """Seal the Aegis of Athena in a chamber near an altar (floor 37).

    Dropping the Eye of the Graeae on an altar opens it (game_divine).
    """
    altar_pos = _find_or_place_feature(dungeon, rooms, rng, ALTAR)
    if not altar_pos:
        return
    dungeon.athena_altar_pos = altar_pos
    dungeon.atmosphere_messages.append(
        "An owl calls once from deeper in. There should be no owls down here.")
    from items import load_items, copy_at
    template = next((sh for sh in load_items('shield') if sh.id == 'aegis_of_athena'), None)
    if template is None:
        return
    carved = _carve_sealed_shrine(dungeon, altar_pos)
    if carved:
        door, centre = carved
        dungeon.athena_shrine_door = door
        dungeon.athena_shrine_aegis_pos = centre
        spot = centre
    else:
        spot = _open_tile_beside(dungeon, altar_pos) or altar_pos
    ground_items.append(copy_at(template, spot[0], spot[1]))


def _create_odin_shrine(dungeon: Dungeon, rooms, ground_items, rng):
    """Create Odin's Altar and a sealed chamber holding Sigurd's Shovel.

    The player drops the Broken Blade of Gram on the altar to open the shrine.
    Secret: throwing the blade over the altar reforges it.
    """
    # Try every candidate room: the altar is the quest, so never give up
    # because one room's centre is water, a fountain or stairs.
    candidates = list(_structure_rooms(rooms, dungeon))
    rng.shuffle(candidates)
    placed = False
    for altar_room in candidates:
        ax, ay = _structure_anchor(dungeon, altar_room)
        if dungeon.in_bounds(ax, ay) and dungeon.tiles[ay][ax] == FLOOR:
            dungeon.tiles[ay][ax] = ALTAR
            dungeon.odin_altar_pos = (ax, ay)
            placed = True
            break
    if not placed:
        return
    dungeon.atmosphere_messages.append(
        "Two ravens watch from a ledge, and are gone before they can be counted twice.")

    from items import load_items, copy_at
    shovel_t = next((w for w in load_items('weapon') if w.id == 'sigurds_shovel'), None)
    if shovel_t is None:
        return
    carved = _carve_sealed_shrine(dungeon, dungeon.odin_altar_pos)
    if carved:
        door, centre = carved
        dungeon.odin_shrine_door = door
        spot = centre
    else:
        spot = _open_tile_beside(dungeon, dungeon.odin_altar_pos) or dungeon.odin_altar_pos
    ground_items.append(copy_at(shovel_t, spot[0], spot[1]))


def _bell_weight(item, level: int) -> float:
    """Gaussian weight from peak_floor/spread/peak_weight. 0 if not set or
    outside ~2.5 standard deviations (so e.g. an F55 weapon doesn't show
    up at F90)."""
    import math
    pf = getattr(item, 'peak_floor', 0) or 0
    pw = getattr(item, 'peak_weight', 0.0) or 0.0
    if pf <= 0 or pw <= 0:
        return 0.0
    sp = max(1, getattr(item, 'spread', 10))
    dist = level - pf
    bell = math.exp(-(dist * dist) / (2 * sp * sp))
    if bell < 0.05:   # ~2.5 SDs out → not floor-appropriate
        return 0.0
    return pw * bell


def floor_spawn_weight(item, level: int) -> int:
    """An item's weight in a floor's random pool on `level` (0: not at home
    there): its peak_floor bell when it has one, else its floor_spawn_weight
    band, else 1; never below its min_level. One rule for the floor's pools
    and for the tier census (tools/balance/tier_census.py reads where a thing
    is found from this, so the census and the game cannot disagree)."""
    if (getattr(item, 'min_level', 1) or 0) > level:
        return 0
    # Modern uniques use peak_floor — bell weighting is authoritative for them.
    # If they're out of bell range at this floor, DROP (don't fall back to w=1).
    if (getattr(item, 'peak_floor', 0) or 0) > 0 and (getattr(item, 'peak_weight', 0.0) or 0.0) > 0:
        bw = _bell_weight(item, level)
        # Rounded to zero: dropped instead of floored at 1.
        return max(0, int(round(bw * 20))) if bw > 0 else 0
    fw = getattr(item, 'floor_spawn_weight', {})
    if fw:
        return max(0, _food_weight(fw, level))   # 0: aged out of this level range
    return 1


def _item_eligible_weighted(templates: list, level: int,
                            rng: random.Random | None = None) -> list:
    """Build a category-balanced weighted pool for non-food items.

    Items are first grouped by class (Weapon, Armor, Scroll, ...) so each
    category contributes equally regardless of raw spawn weights. Within a
    category, weights are normalised to SLOTS_PER_TYPE total slots.

    Weight resolution order:
      1) peak_floor/spread/peak_weight on the item → Gaussian bell at `level`
         (the modern unique-tier system).
      2) legacy floor_spawn_weight dict → range-keyed lookup at `level`.
      3) fallback weight=1.
    """
    from collections import defaultdict

    SLOTS_PER_TYPE = 20   # each item class gets this many weighted slots in the pool
    if rng is None:
        rng = random_streams.own_stream()

    from items import is_random_loot
    templates = [t for t in templates if is_random_loot(t)]

    by_type: dict[str, list] = defaultdict(list)
    for item in templates:
        w = floor_spawn_weight(item, level)
        if w <= 0:
            continue
        by_type[type(item).__name__].append((item, w))

    if not by_type:
        # Nothing at home on this floor. Never fall back past min_level (the
        # item's own lore floor): "or every template" handed the floor-unique
        # roll on floors 1 and 2, where no unique is yet old enough, all 179
        # of them, Stormbringer (min_level 88) included.
        return [t for t in templates if t.min_level <= level]

    eligible = []
    for cls_name, items_weights in by_type.items():
        # Rings and amulets take a smaller share than the other classes
        # (CLASS_POOL_SLOTS): they had a quarter of every floor's magic finds.
        # Only where classes compete: a one-class pool (a trader's ring
        # shelf) keeps its full spread of kinds.
        n_slots = (CLASS_POOL_SLOTS.get(cls_name, SLOTS_PER_TYPE) if len(by_type) > 1
                   else SLOTS_PER_TYPE)
        total_w = sum(w for _, w in items_weights) or 1
        n = len(items_weights)
        if n <= n_slots:
            # Few candidates -- give each at least 1 slot, proportional distribution
            for item, w in items_weights:
                slots = max(1, round(w / total_w * n_slots))
                eligible.extend([item] * slots)
        else:
            # Many candidates -- weighted sample to ensure variety across levels
            weights = [w for _, w in items_weights]
            selected = rng.choices(items_weights, weights=weights, k=n_slots)
            for item, _ in selected:
                eligible.append(item)
    return eligible


def _food_eligible(templates: list, level: int) -> list:
    """Return food items eligible for this level, weighted by floor_spawn_weight."""
    eligible = []
    for item in templates:
        if int(getattr(item, 'min_level', 1) or 1) > level:
            continue                       # (min_level was ignored for food)
        w = _food_weight(item.floor_spawn_weight, level)
        if w > 0:
            eligible.extend([item] * w)
    return eligible or [t for t in templates
                        if int(getattr(t, 'min_level', 1) or 1) <= level] or templates[:]


def _food_weight(spawn_weights: dict, level: int) -> int:
    """Look up the spawn weight for a given level from a range-keyed dict."""
    for key, weight in spawn_weights.items():
        parts = str(key).split('-')
        lo = int(parts[0])
        hi = int(parts[1]) if len(parts) > 1 else lo
        if lo <= level <= hi:
            return int(weight)
    return 0


# --- BUC and enchantment helpers ---
# Base rates per item_class: (blessed%, uncursed%, cursed%)
_BUC_RATES = {
    'weapon':    (0.08, 0.82, 0.10),
    'armor':     (0.08, 0.82, 0.10),
    'shield':    (0.08, 0.82, 0.10),
    'accessory': (0.05, 0.85, 0.10),
    'potion':    (0.12, 0.75, 0.13),
    'scroll':    (0.10, 0.80, 0.10),
    'wand':      (0.05, 0.90, 0.05),
}


def dress_spawn(inst, level: int, rng, buc: bool = True) -> None:
    """Finish an item that has just been created as loot: wand charges and
    ammo count rolled in their ranges, and (with `buc`) a curse or blessing
    and an enchantment for the floor.

    Chests and monster drops call this with buc=False: their wands came with
    the minimum charges and their arrows in the smallest bundle, which this
    fixes, but their loot stays uncursed and unenchanted as it always was.
    Quest and scripted items are left exactly as written.
    """
    from items import is_random_loot
    if getattr(inst, 'kind', '') and is_random_loot(inst):
        # A common ring or amulet: its level by the armour bells (rings.py).
        import rings
        rings.dress(inst, level, rng)
    if hasattr(inst, 'charges_min'):
        inst.charges = rng.randint(inst.charges_min, inst.charges_max)
    if hasattr(inst, 'count_min'):
        inst.count = rng.randint(inst.count_min, inst.count_max)
    if buc and is_random_loot(inst):
        _assign_buc(inst, level, rng)
        _assign_enchant(inst, level, rng)


def _assign_buc(inst, level: int, rng: random.Random):
    """Roll BUC status for an item based on its class and dungeon depth."""
    rates = _BUC_RATES.get(getattr(inst, 'item_class', ''), None)
    if rates is None:
        return  # non-BUC item types (food, corpse, ammo, etc.)
    blessed_base, _, cursed_base = rates
    # Depth scaling: cursed +0.1%/level, blessed +0.05%/level
    cursed_pct  = min(0.50, cursed_base + level * 0.001)
    blessed_pct = min(0.30, blessed_base + level * 0.0005)
    # `can_be_cursed: false` on an item (108 of them: holy relics, quest
    # gear, gifts) was written and never read. Such an item is never found
    # cursed; the chance goes to plain.
    if not getattr(inst, 'can_be_cursed', True):
        cursed_pct = 0.0
    roll = rng.random()
    if roll < cursed_pct:
        inst.buc = 'cursed'
    elif roll < cursed_pct + blessed_pct:
        inst.buc = 'blessed'
    else:
        inst.buc = 'uncursed'


def _assign_enchant(inst, level: int, rng: random.Random):
    """Roll random enchantment for weapon/armor/shield based on depth.
    Armor/shield spawn enchant is capped at +1; weapons use full depth range."""
    if not hasattr(inst, 'enchant_bonus'):
        return
    if inst.item_class not in ('weapon', 'armor', 'shield'):
        return
    if inst.item_class in ('armor', 'shield'):
        # Armour and shields take their plus from the enchantment level
        # rolled when they were made (gear.py, bug bash 3.3.2). A cursed
        # body armour or shield wears its plus as a minus (AD&D's cursed
        # -1 to -5 armour).
        if getattr(inst, 'buc', 'uncursed') == 'cursed':
            inst.enchant_bonus = -abs(int(getattr(inst, 'enchant_bonus', 0) or 0))
        return
    from items import SPAWN_ENCHANT_CAP_ARMOR, ENCHANT_CAP
    # Determine chance and range by depth
    if level <= 15:
        chance, lo, hi = 0.10, 1, 1
    elif level <= 35:
        chance, lo, hi = 0.15, 1, 2
    elif level <= 60:
        chance, lo, hi = 0.20, 1, 3
    else:
        chance, lo, hi = 0.25, 1, 4
    if rng.random() >= chance:
        return
    bonus = rng.randint(lo, hi)
    # Armor/shield: cap spawn enchant at +1 (scrolls push higher)
    if inst.item_class in ('armor', 'shield'):
        bonus = min(bonus, SPAWN_ENCHANT_CAP_ARMOR)
    else:
        # Weapons: respect per-slot cap
        bonus = min(bonus, ENCHANT_CAP.get('weapon', 5))
    # Cursed items get negative enchantment
    if getattr(inst, 'buc', 'uncursed') == 'cursed':
        bonus = -bonus
    inst.enchant_bonus = bonus


def _place_one(templates: list, room: 'Room', dungeon: 'Dungeon',
               ground_items: list, rng: random.Random) -> bool:
    """Try to place one randomly-chosen template item in room. Returns True on success."""
    if not templates:
        return False
    tiles = list(room.inner_tiles())
    rng.shuffle(tiles)
    for tx, ty in tiles:
        # Plain floor only: loot on the down stair, an altar, a grave, a
        # fountain or a throne was drawn over the tile and hid it.
        if dungeon.tiles[ty][tx] not in (FLOOR, ICE):
            continue
        if any(i.x == tx and i.y == ty for i in ground_items):
            continue
        inst = copy.copy(rng.choice(templates))
        dress_spawn(inst, dungeon.level, rng, buc=False)
        # --- BUC assignment (depth-scaled) ---
        _assign_buc(inst, dungeon.level, rng)
        # --- Random enchantment for weapon/armor/shield ---
        _assign_enchant(inst, dungeon.level, rng)
        inst.x = tx
        inst.y = ty
        ground_items.append(inst)
        return True
    return False


def _weighted_choice(pool: dict, rng: random.Random) -> str:
    total = sum(v.get('_spawn_freq', v.get('frequency', 1)) for v in pool.values())
    r = rng.random() * total
    for key, val in pool.items():
        r -= val.get('_spawn_freq', val.get('frequency', 1))
        if r <= 0:
            return key
    return next(iter(pool))


# ---------------------------------------------------------------------------
# Fenrir quest room generators
# ---------------------------------------------------------------------------

def _structure_rooms(rooms, dungeon=None):
    """Rooms a quest structure may go in: not the start room and not the
    stairs-down room (rooms[-1]), falling back gracefully on tiny maps.

    With `dungeon`, only rooms with a floor tile the hero can walk to from
    the stairs (a pool can flood a room's ring and leave its middle an
    island), unless no room has one."""
    pool = [r for r in rooms[1:] if r is not rooms[-1]]
    pool = pool or rooms[1:] or list(rooms)
    if dungeon is not None:
        reach = _reach_from_stairs(dungeon)
        if reach:
            ok = [r for r in pool
                  if any(t in reach and dungeon.tiles[t[1]][t[0]] == FLOOR
                         for t in r.inner_tiles())]
            pool = ok or pool
    return pool


def _structure_anchor(dungeon, room):
    """The tile a quest structure is built on: the room centre if it is
    plain FLOOR, else the nearest FLOOR tile inside the room. Structures
    used to stamp the centre blindly and could overwrite the down stairs.

    Only a tile the hero can walk to from the stairs, when the room has one:
    an altar or a forge on a pool's island could never be used."""
    reach = _reach_from_stairs(dungeon)
    cx, cy = room.center
    if (dungeon.in_bounds(cx, cy) and dungeon.tiles[cy][cx] == FLOOR
            and (not reach or (cx, cy) in reach)):
        return cx, cy
    for need_reach in ((True, False) if reach else (False,)):
        best = None
        for x, y in room.inner_tiles():
            if (dungeon.in_bounds(x, y) and dungeon.tiles[y][x] == FLOOR
                    and (not need_reach or (x, y) in reach)):
                d = abs(x - cx) + abs(y - cy)
                if best is None or d < best[0]:
                    best = (d, x, y)
        if best:
            return best[1], best[2]
    return (cx, cy)


# What the player notices on arriving at each Gleipnir ingredient's floor.
_GLEIPNIR_FLOOR_LINES = {
    'cats_footstep': "Something small goes across the passage before you on four feet, and makes no sound at all.",
    'womans_beard':  "Somewhere behind these walls a woman laughs low, as though at some jest known to her alone.",
    'mountain_root': "The floor hums, very low, as if something enormous were "
                     "growing underneath it.",
    'fish_breath':   "The air is damp here and smells faintly of a tide.",
    'bird_spittle':  "A single feather turns in the air above the stair and "
                     "does not come down.",
    'bear_sinew':    "Something has been dragged through here, and the marks are a bear's and far too deep.",
}


def _create_gleipnir_room(dungeon, rooms, ground_items, rng, level,
                          comp_id, comp_name, comp_color):
    """Create a themed room containing one Gleipnir component with a light challenge."""
    from items import Artifact

    # One line of atmosphere per ingredient floor: something is here.
    _hint = _GLEIPNIR_FLOOR_LINES.get(comp_id)
    if _hint:
        dungeon.atmosphere_messages.append(_hint)

    component = _quest_artifact(comp_id)
    if component is None:   # data entry missing: fall back to a bare item
        component = Artifact({
            'id': comp_id, 'name': comp_name,
            'symbol': '~', 'color': comp_color,
            'item_class': 'artifact', 'weight': 0.2, 'min_level': 60,
        })
        from items import make_fully_known
        make_fully_known(component)

    # Pick a non-start, non-stairs room and anchor on a plain FLOOR tile.
    room = rng.choice(_structure_rooms(rooms, dungeon))
    cx, cy = _structure_anchor(dungeon, room)
    # Lava / water rings can wall off the stairs; snapshot so a ring that
    # breaks the route down can be undone (the component still spawns).
    _ring_snapshot = _snapshot_tiles(dungeon.tiles)

    # Each component has a themed challenge
    if comp_id == 'cats_footstep':
        # Silent room: item guarded by placing traps around it
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                tx, ty = cx + dx, cy + dy
                if dungeon.in_bounds(tx, ty) and dungeon.tiles[ty][tx] == FLOOR:
                    dungeon.traps[(tx, ty)] = {
                        'type': 'alarm', 'damage': '0', 'damage_type': 'none',
                        'message': 'A silent alarm triggers!', 'symbol': '^',
                        'color': (150, 150, 180), 'revealed': False
                    }
    elif comp_id == 'womans_beard':
        # Hidden behind a secret door in the room wall. The door must face a
        # floor tile of the room straight on (never a corner: a corner meets
        # the room only diagonally, and the hero walks four ways, so the
        # beard was out of reach on foot in four runs in five), and the
        # alcove lies straight beyond it.
        _reach = _reach_from_stairs(dungeon)
        for wx, wy in room.wall_tiles():
            if not (dungeon.in_bounds(wx, wy) and dungeon.tiles[wy][wx] == WALL):
                continue
            _done = False
            for ddx, ddy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                fx, fy = wx - ddx, wy - ddy                # room side of the door
                ax, ay = wx + ddx, wy + ddy                # the alcove
                if not (dungeon.in_bounds(fx, fy) and dungeon.tiles[fy][fx] == FLOOR
                        and (not _reach or (fx, fy) in _reach)):
                    continue
                if (dungeon.in_bounds(ax, ay) and dungeon.tiles[ay][ax] == WALL
                        and 0 < ax < dungeon.width - 1 and 0 < ay < dungeon.height - 1
                        and not any(dungeon.tiles[ay + d][ax + e] == FLOOR
                                    for d in [-1, 0, 1] for e in [-1, 0, 1]
                                    if dungeon.in_bounds(ax + e, ay + d)
                                    and (d, e) != (0, 0)
                                    and (ax + e, ay + d) != (wx, wy))):
                    dungeon.tiles[wy][wx] = SECRET_DOOR
                    dungeon.tiles[ay][ax] = FLOOR
                    component.x, component.y = ax, ay
                    ground_items.append(component)
                    _done = True
                    break
            if _done:
                return
    elif comp_id in ('mountain_root', 'fish_breath'):
        # Ringed by lava (the root) or water (the breath), with ONE stepping
        # stone left in the ring. The player can never enter lava or water on
        # foot, so the full ring made these two ingredients unobtainable and
        # Gleipnir impossible in nearly every run. Levitation also crosses.
        _hazard = LAVA if comp_id == 'mountain_root' else WATER
        _gap = None
        # The stepping stone must lead out: a gap whose far side was wall
        # left the ingredient sealed in about one run in twenty-five.
        _dirs = rng.sample([(0, -1), (0, 1), (-1, 0), (1, 0)], 4)
        for _need_out in (True, False):
            for ox, oy in _dirs:
                gx, gy = cx + ox, cy + oy
                if not (dungeon.in_bounds(gx, gy) and dungeon.tiles[gy][gx] == FLOOR):
                    continue
                ox2, oy2 = cx + 2 * ox, cy + 2 * oy
                if _need_out and not (dungeon.in_bounds(ox2, oy2)
                                      and dungeon.tiles[oy2][ox2] in (FLOOR, DOOR, SECRET_DOOR,
                                                                      STAIRS_UP, STAIRS_DOWN)):
                    continue
                _gap = (gx, gy)
                break
            if _gap is not None:
                break
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                if dx == 0 and dy == 0:
                    continue
                lx, ly = cx + dx, cy + dy
                if (lx, ly) == _gap:
                    continue
                if dungeon.in_bounds(lx, ly) and dungeon.tiles[ly][lx] == FLOOR:
                    dungeon.tiles[ly][lx] = _hazard
    elif comp_id == 'bird_spittle':
        # Placed on an altar (requires prayer-style interaction to pick up)
        dungeon.tiles[cy][cx] = ALTAR
    elif comp_id == 'bear_sinew':
        # Bear trap protecting the item
        for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            tx, ty = cx + dx, cy + dy
            if dungeon.in_bounds(tx, ty) and dungeon.tiles[ty][tx] == FLOOR:
                dungeon.traps[(tx, ty)] = {
                    'type': 'bear_trap', 'damage': '1d4', 'damage_type': 'physical',
                    'message': 'A bear trap snaps shut!', 'symbol': '^',
                    'color': (160, 160, 160), 'revealed': False
                }

    if comp_id in ('mountain_root', 'fish_breath'):
        _h, _w = len(dungeon.tiles), len(dungeon.tiles[0])
        _up, _down = _find_stair_tiles(dungeon.tiles, _w, _h)
        if _up and _down and not _bfs_reaches(dungeon.tiles, _w, _h, _up, _down):
            _restore_tiles(dungeon.tiles, _ring_snapshot)
        elif (_up or _down) and (cx, cy) not in _reach_from_stairs(dungeon):
            # The ring cut the ingredient itself off: no ring, still there.
            _restore_tiles(dungeon.tiles, _ring_snapshot)

    # Default placement at room center (used for all except womans_beard secret door)
    if comp_id != 'womans_beard':
        # Never behind a secret door: the reach checks above let one join
        # the ingredient to the stair (a ring's stepping stone that led onto
        # a passage only a shortcut reached), and it hid the Root on one
        # floor 68 in 2,900.
        _open_the_way(dungeon, (cx, cy))
        component.x, component.y = cx, cy
        ground_items.append(component)
        return

    # Fallback for womans_beard if secret door creation failed
    if not _place_one([component], room, dungeon, ground_items, rng):
        _force_place_quest_item(component, dungeon, ground_items)


def _create_dwarven_forge(dungeon, rooms, ground_items, rng):
    """Create a Dwarven Forge room on L78 where Gleipnir can be assembled."""
    # Pick a room away from start (and never the stairs-down room)
    candidates = _structure_rooms(rooms[1:] if len(rooms) > 2 else rooms, dungeon)
    room = rng.choice(candidates)
    cx, cy = _structure_anchor(dungeon, room)

    # Place the forge tile (reuse ALTAR visually, store position for detection)
    dungeon.tiles[cy][cx] = ALTAR
    dungeon.dwarven_forge_pos = (cx, cy)


def _create_vidar_altar(dungeon, rooms, rng):
    """Create Vidar's Altar on L79 where leather scraps can be assembled."""
    room = rng.choice(_structure_rooms(rooms, dungeon))
    cx, cy = _structure_anchor(dungeon, room)

    # Place altar tile and store position
    dungeon.tiles[cy][cx] = ALTAR
    dungeon.vidar_altar_pos = (cx, cy)
    dungeon.atmosphere_messages.append(
        "It is very quiet on this floor. Even your own footsteps seem to be holding back.")


def _create_judgment_altar(dungeon, rooms, rng):
    """Create the Altar of the Last Judgment on L99 — a massive set of scales.
    Mechanic implementation comes later; for now, just place the tile and store metadata."""
    # Pick a large room (prefer largest non-start room)
    candidates = sorted(_structure_rooms(rooms, dungeon),
                        key=lambda r: r.width * r.height, reverse=True)
    room = candidates[0] if candidates else rooms[0]
    cx, cy = _structure_anchor(dungeon, room)

    # Place altar tile and store position
    dungeon.tiles[cy][cx] = ALTAR
    dungeon.judgment_altar_pos = (cx, cy)

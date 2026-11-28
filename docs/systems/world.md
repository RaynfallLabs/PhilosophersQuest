# World: dungeon, levels, terrain, bones

**Scope.** How a floor comes into existence. Procedural BSP room-and-corridor generation (`src/dungeon.py`), the hand-crafted boss floors (`src/boss_levels.py`), floor-to-floor state (`src/level_manager.py`), terrain features (water, lava, ice, altars, graves, thrones, fountains), the field-of-view pass (`src/fov.py`), traps and player-dug pits, and the bones file persistence that re-animates dead player ghosts across runs (`src/bones.py`). What `world.md` does **not** cover: monster behavior and spawn pools (see [monsters](monsters.md)), scripted mystery altars and seal-demon quest wiring beyond the raw spawn (see [quests_mysteries](quests_mysteries.md)), and the karma penalty tied to bones (see [karma_prayer](karma_prayer.md)).

**File map.**

```
src/dungeon.py            # BSP generation, mazes, terrain, items, special rooms, traps
src/boss_levels.py        # Hand-crafted maps for L20/40/60/80/100, L999 Cow Level; side floors
src/stray_kids.py         # L997 the Zombie Stage (the Stray Kids easter egg)
src/underway_run.py       # L996 the Underway Run (the Bococho's race track)
src/level_manager.py      # Floor save/load, mini-boss planning, seal-demon forcing, bones hookup
src/bones.py              # Persistent death artifacts across runs
src/fov.py                # Recursive shadowcasting FOV (octant-based)
```

---

## 1. Floor taxonomy

The world is 100 descending floors plus three side floors (L999, the Cow Level; L997, the Zombie Stage; L996, the Underway Run). Floors fall into three kinds, each with different generators:

| Kind       | Floors                              | Generator                              |
|------------|-------------------------------------|----------------------------------------|
| Boss       | 20, 40, 60, 80, 100                 | `boss_levels.generate_boss_level`       |
| Maze       | 10, 30, 50, 70, 90                  | `dungeon._generate_maze_dungeon`        |
| Open (BSP) | all others                          | `dungeon.generate_dungeon`              |
| Secret     | 999 (Cow Level)                     | `boss_levels._level_999_moo_moo_farm`   |
| Secret     | 997 (Zombie Stage)                  | `stray_kids.build_stage`                |
| Side       | 996 (the Underway Run)              | `underway_run.build`                    |

The boss set lives in **a single source of truth**: `src/dungeon.py` exports `_BOSS_LEVELS = {20, 40, 60, 80, 100}`, and `src/level_manager.py` imports it (`from dungeon import _BOSS_LEVELS`) so the mini-boss roller and the boss-floor dispatcher never disagree about which floors reject random spawn (v2.18 consolidation — before the import, each file carried its own copy and a mini-boss plan could silently target a boss floor and vanish).

`generate_dungeon()` branches on the floor number:

```python
is_boss = level in _BOSS_LEVELS
if level % 10 == 0 and not is_boss:
    return _generate_maze_dungeon(...)
# otherwise BSP open floor
```

Note the `and not is_boss` guard: without it, the four boss floors from `{20, 40, 60, 80}` would be caught by `level % 10 == 0` and get maze-generated. The boss-level dispatcher in `level_manager.generate()` runs *before* `generate_dungeon`, so in practice the guard is defence in depth — but the two-check pattern (`BOSS_LEVELS` short-circuits in `level_manager`, `_BOSS_LEVELS` guards inside `generate_dungeon`) is load-bearing: never remove either half.

Boss floors use `BOSS_LEVELS` (uppercase, exported from `boss_levels.py`) at the dispatcher layer and `_BOSS_LEVELS` (underscore, exported from `dungeon.py`) inside the generation + mini-boss code. Both sets are the same `{20, 40, 60, 80, 100}`. The uppercase/underscore split marks "public API constant" vs "internal gate for same-file logic".

---

## 2. Floor generation pipeline (BSP open floors)

`generate_dungeon(width=80, height=50, level)` runs these numbered passes in order. The numbering in code comments is **the contract** — every pass can assume everything before it has run.

**Seeded floors (2026-11-18).** Every floor builder rolls on a generator of its own (`generate_dungeon`, `populate_floor`, `spawn_monsters`, `spawn_themed`, `spawn_items`, the hidden chambers, `war_bands.place_band`, `hazards.pick_clan`, `senses.assign_jobs`, the `decor` dressers and `place_event_stand`, the floor-20 labyrinth). Each one is made by `random_streams.own_stream()`, which takes its seed from one draw on the shared stream. They used to be a bare `random.Random()`, seeded by the operating system, so `random.seed(s)` never reached a layout: every process walked a new floor, a reported floor could not be replayed, and layout-dependent tests flaked (the 3.5.4 release run). Now the same seed gives the same floor in every process and under every `PYTHONHASHSEED`. `tests/test_seeded_floor_is_stable.py` guards it. A stream that only picks lines (the Black Knight's, Old Nickel's, the Stray Kids' shouts) stays OS-seeded, so lines never shift the game's dice. Nothing it decides may place anything on the floor: the idol was set down with the shouts' stream and is not any more.

### 2.1 BSP partition
A binary-space-partition tree splits the 80×50 interior into leaves. Tuning:

```python
_BSP_MIN_LEAF   = 8       # stop splitting when a region shrinks below this
_ROOM_PAD       = 0       # rooms fill their leaf (dense packing)
_ROOM_MIN_INNER = 3       # minimum interior tile dim
_ROOM_MAX_INNER = 18      # 'great hall' upper bound
```

The split direction prefers the longer axis (hard rule above 1.25× aspect; coin flip inside that band). `target = min(7 + level, 20)` leaves are requested; the pass loops up to `target * 6` times doing random splits. Room count was raised 16 → 20 on 2026-05-19 as part of the density bump.

### 2.2 Room placement
Every leaf gets a `Room(x, y, w, h)`. Interior tiles become `FLOOR`; the outer 1-tile ring stays `WALL`. Rooms carry `inner_tiles()` and `wall_tiles()` generators.

### 2.3 Corridor carving — tree edges

`_connect_bsp(root, tiles, rng, corridor_width)` recursively connects every pair of BSP siblings. Each pair picks the nearest edge point on each room (not the center — short corridors feel better than always-cross-the-room ones), then carves an L-corridor with a 50/50 flip of which axis to run first. Long corridors (`manhattan > 20`) get a small 3×3 alcove at the bend.

Corridor width is a **function of depth**:

```python
def _corridor_width_for_level(level: int) -> int:
    return 2 if level >= 76 else 1
```

The 2-tile corridor exists so 2×2 cosmic-scale bosses — Tiamat, Surtur, Ymir's Last Spawn, Hrungnir's Ghost — can pathfind between rooms instead of getting stuck at their spawn anchor. Monster footprint validation (`_footprint_fits`) refuses to anchor a multi-tile monster where any of its tiles would land on wall.

### 2.4 Extra connections (loops)

`_add_extra_connections` sorts every non-adjacent room pair by Manhattan distance and adds up to `min(len(rooms) // 3, 3)` extra corridors between pairs with `5 <= dist <= 50`. The upper bound was raised 30 → 50 (noted in a code comment) so that long-diagonal room pairs on larger maps actually get a loop-back corridor instead of being topologically isolated from everything but the single BSP tree edge.

### 2.5 Doors — regular

`_place_doors` scans every room-wall tile. If a wall tile is `FLOOR` (meaning a corridor carved through), **and** the orthogonal neighbors form a valid 1-tile-wide passage (floor on two opposite sides, wall on the other two), the tile has a 70% chance to become `DOOR`. Adjacent doors are refused so you never get stacked doors.

### 2.6 Doors — secret

`_place_secret_doors` places `max(2, 2 + level // 4)` `SECRET_DOOR` tiles in walls that sit between two opposing `FLOOR` tiles — a shortcut gap through what would otherwise be a wall. Secret doors render as walls until the player bumps them or searches successfully.

### 2.7 Hidden chambers

`_place_hidden_chambers` tries to carve 0-2 small rooms off existing corridors/rooms via a `SECRET_DOOR`. Candidate sizes are 5×7, 7×5, 6×6 (interior); a floor-adjacent wall tile becomes the secret door and the chamber bounding box is checked to be entirely `WALL` before carving. Each chamber is classified 60% `treasure` (cache) / 40% `lair` (themed monster den). Lair themes scale with depth:

| Floor band | Themes                                              |
|------------|-----------------------------------------------------|
| 1-8        | rat_nest, spider_den, bat_cave                      |
| 9-18       | goblin_camp, kobold_den, orc_hideout                |
| 19-35      | troll_cave, bandit_hideout, undead_crypt            |
| 36-60      | demon_shrine, yuan_ti_lair, vampire_crypt           |
| 61+        | dragon_hoard, lich_sanctum, chaos_shrine            |

Chambers are returned as `{'room': Room, 'type': str, 'theme': str}` dicts and populated separately by `level_manager._populate_hidden_chambers` (see §4.5).

### 2.8 Stairs
`rooms[0].center` becomes `STAIRS_UP`; `rooms[-1].center` becomes `STAIRS_DOWN`. L100 has no `STAIRS_DOWN` (Philosopher's Stone goal, see §3.5).

### 2.9 Altars (one per 15 levels)
On `level % 15 == 1` (i.e. L1, L16, L31, L46, L61, L76, L91) one random inner tile in a non-start room becomes `ALTAR`.

### 2.10 Terrain pass — see §3.
### 2.11 Vault placement — see §3.4.
### 2.12 Dark rooms — see §5.2.
### 2.13 Atmosphere messages — flavor lines seeded by what's on the floor.

---

## 3. Terrain

Terrain tiles live inside the `_apply_terrain` pass. Each risky pass **snapshots** the tile grid, applies, then runs a BFS reachability check between `STAIRS_UP` and `STAIRS_DOWN`. If the pass severs the map, the snapshot is restored. This is a v2.18 hardening — pre-fix, water/lava could cut the exit off entirely.

### 3.1 Fountains (walkable)
20% chance per floor; one random inner tile in a non-start room becomes `FOUNTAIN`. Fountains are walkable, so they can't sever reachability (no snapshot).

### 3.2 Water pools — L10+ and NOT a maze
15% chance per non-maze floor at L10+. A random non-start room floods: all edge tiles plus ~30% of center tiles become `WATER`. Water blocks movement unless the player has `water_walking`; it's transparent to FOV. The `not dungeon.is_maze` gate is v2.18 — before the fix, mazes could flood and sever themselves (same reason the lava rule carries the maze guard; v2.18 unified the behavior).

### 3.3 Lava rivers — L30+ and NOT a maze
20% chance per non-maze floor at L30+. An anchor is picked from corridor tiles (floors not inside any room), then a river 1-2 wide, up to 16 tiles long, in a random axis, is painted as `LAVA`. Lava is transparent, impassable without `fire_resist`, and glows. Snapshot + reachability check applies — if the river seals the stairs-down, roll back.

### 3.4 Ice rooms — L40+ (any floor), excludes stairs-down room
10% chance at L40+. Picks a non-start room, **excluding the room that contains `STAIRS_DOWN`** (v2.18 fix — before this guard, ice could cover the exit and force a slippery landing on the stairs). Every floor tile in the chosen room becomes `ICE`. Ice is walkable but every step has a chance to slide the player one tile in a random direction. BFS verify runs even though pure `ICE` currently stays reachable (defence in depth for future interactions).

### 3.5 Vaults
20% chance per floor if `len(rooms) >= 6`. A 4×4 wall-only region (2×2 interior) is picked such that at least one face has a `FLOOR` neighbor; one such tile becomes `DOOR` and the interior gets carved out. The vault is stored on `dungeon.vault = {'room': Room, 'door': (x, y)}`.

Vault gold is **capped at 2000 total** (v2.18). The spawn pass rolls `rng.randint(level*5, level*15)` per inner tile — at F100 across the 2×2 interior that's up to ~6000 raw. If the raw total overshoots the cap, amounts are scaled down proportionally so individual tiles still get something, and the cap sits where "nice find" ends and "run-defining windfall" begins.

### 3.6 Stone statues
There is no dedicated statue pass — "stone statues" in the audit refers to the WALL pillars added inside hand-crafted boss rooms (`_level_40_temple`, `_level_60_lair`, `_level_80_hall`, `_level_100_abyss`) as line-of-sight blockers against Medusa's gaze and tactical cover against swarm bosses. See §6.

### 3.7 Reachability check (v2.18)
`_bfs_reaches(tiles, w, h, start, goal)` runs 4-neighbor BFS where the passable set is `(FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR, ALTAR, FOUNTAIN, GRAVE, THRONE, ICE)`. Doors and secret doors count as reachable because the player bumps through them. `WATER` and `LAVA` are the two tile types that block without an item (water-walking / fire-resist). The post-terrain check guarantees the floor stays completable.

A secret door is for a shortcut or a hidden chamber, never the only way on. `_open_the_way(dungeon, goal)` turns the secret doors on the shortest way from the up stair to `goal` into plain doors when nothing plainer reaches it: `generate_dungeon` calls it for the down stair (`_open_the_way_down`, 3.5.1), and `_create_gleipnir_room` for every ingredient but the Woman's Beard, whose own secret door is the challenge (3.5.2: a lava ring's stepping stone led through a door into a passage only a shortcut joined to the floor, and hid the Root of a Mountain on about one floor 68 in 2,900).

### 3.9 Domains and fixtures (Dungeon Alive, 2026-11-12)
Brandon cut the dungeon into **five domains**, one per gate boss (`data/domains.json`, `src/decor.py`):

| Floors | Domain | Theme folder |
|---|---|---|
| 1-20 | the Labyrinth | none: today's tiles |
| 21-40 | the Forgotten Temple | `temple` |
| 41-60 | the Scorched Deep | `deep` |
| 61-80 | the Rime Halls | `rime` |
| 81-100 | the Abyss | `abyss` |

**Themes.**
- `decor.apply_theme` sets `dungeon.domain` and `dungeon.theme`.
- The renderer's `_tile_sprite_name` wraps the base picture name in `_themed()`, which looks for `assets/tiles/env/themes/<theme>/<name>.png` and falls back to the base picture. A missing themed floor variant falls back to the theme's plain `floor`.
- `dungeon.tile_art` maps a position to a picture name and overrides the tile for that position, for example a dragon's hoard bed.

**Arrival.** The first time in a run the hero enters a domain, `EncountersMixin._announce_domain` says its `arrival` line and writes a Journal line. The run state is `game._dungeon_alive['domains_seen']`, which is saved.

**Fixtures** (`data/fixtures.json`).
- A fixture stands in or on a tile without changing the tile. State lives on the Dungeon:
  - `fixtures`: `{pos: id}`;
  - `fixture_state`: `{pos: 'spent'}`;
  - `fixture_blocks` and `fixture_opaque`: sets.
- `Dungeon.is_walkable` refuses a blocking fixture and `is_opaque` refuses an opaque one, while the tile stays `FLOOR`. Class-level empty defaults keep floors pickled before fixtures working.
- Layers:
  - `floor`: a walkable decal;
  - `stand`: an object, usually blocking;
  - `wall`: drawn over a `WALL` tile.
- Drawing: `renderer._draw_fixtures` draws after the bridges and before the traps, floor layer first. Remembered fixtures are dimmed. A blocking fixture with no picture is drawn as a plain block in its `color`.
- Observe (`;`) says a fixture's `look` line. Bumping a blocking fixture costs no turn and says "X stands in your way." Ice sliding stops at one.

**Dressing.** `decor.dress_floor` runs in `LevelManager.generate` after every monster and item is placed and before `senses.assign_jobs`. It skips special rooms, the vault and hidden chambers. Each domain's `decor` sets, per layer, the share of rooms that get any (`room_chance`) and how many each one gets (`per_room`):
- wall pieces go on ring walls that face the room's floor;
- the floor layer gives a dressed room ONE thing: either flat marks out in the room (`per_room` of them: a scorch, a crack, ash, snow, leaves; `flat` in `data/fixtures.json`), or one small group of objects against a wall (`cluster` [min, max], a corner first, mostly one thing: rubble where a corner came down, bones in a nook; `decor._place_cluster`). Objects are never dotted about the open floor, and corridors (`corridor_chance`) get flat marks only. Special rooms' and war-band camps' loose pieces follow the same rule (`_place_floor_layer`; bedrolls lie round the camp fire). Brandon's play-test, 2026-11-12: "big empty rooms with random stuff on the floor";
- standing pieces go on inner tiles against the wall, never beside an opening or a door, and never next to each other.

A reachability walk from the up stair runs before and after; blockers are undone, newest first, until nothing extra is cut off. Gate floors get only the theme here, and their builders set their own fixtures (slice 6).

Tests: `tests/test_decor.py`.

### 3.10 Domain hazards, trap lean, kin and clans (Dungeon Alive slice 3)
Each domain is dangerous in its own way (`data/hazards.json`, `src/hazards.py`, `src/game_hazards.py`).

**Hazards** are fixtures that do something:
- They are seen before they bite. Their Observe line says what they do.
- `decor.dress_floor` calls `hazards.place_hazards`, never in the arrival room and never on or beside a stair.

| Domain | Hazards |
|---|---|
| Temple | `crumbling_floor` (50%, 90% with a heavy pack, i.e. a Heavy load or worse, over 70% of the limit since the four tiers of 2026-11-16; Burdened at three quarters before: a pit, then rubble); `strangler_vine` (held 2-4 turns, with a save) |
| Deep | `fire_vent` (fires every 6 turns and glows the turn before; a room's patch breathes together) |
| Rime | `thin_ice` (30%, 75% with a heavy pack: cold damage and slowed, then gone); `icicle_shadow` (30%, falls on the levitating too) |
| Abyss | `brimstone` (burning); `soul_sigil` (drains 2d6 MP) |

How they fire:
- **Step hazards:** `_hazard_step_hero` runs at the top of `_check_floor_trap`, every step. `_hazard_step_monster` runs after a monster moves, so monsters walk into them too, and a reader can lead a hunter across the ice.
- **Cycle hazards:** `_hazards_tick` runs after `_senses_begin_turn`. A vent's state is `glow` or `fire`; the renderer draws `<id>_active` while one fires and a white glow on the warning turn.
- **Damage:** the dice are a share of the victim's own health (`floor_curve.hazard` and `wound`), and fire resistance halves fire.

**Trap lean.**
- `hazards.pick_trap` weights the hidden trap kinds by the domain's `traps`: the temple's pits, the deep's fire.
- The Labyrinth keeps today's even draw.

**Kin.**
- `_build_spawn_pool(level)` multiplies each kind's weight by `hazards.kin_weight` (the domain's `kin`; mirrored in `tools/balance/respawn_by_hp.pool_at`), and `_floor_pool(level, dungeon)` lays the floor's clan on top.
- Weights only: no kind becomes eligible that was not, and the floor number is never a factor (LORE, NOT FLOOR).

**Clans.**
- `populate_floor` rolls the floor's resident family once (`dungeon.clan`). The `clans` settings: 60% of floors get one, chosen among families with at least 4 eligible kinds, with the domain's kin first. The clan weighs 3 times more.
- Its `clan_lines` entry is a clue, never the family's name ("Shed skins in every corner."). `LevelManager.generate` keeps it as `dungeon.clan_sign` once the floor is peopled and the clan holds at least a quarter of it (`clan_marks.judge_hold`, which also sets `dungeon.clan_holds`). `FamilyMixin._family_arrival` says it on the first visit, unless the hero is Forewarned (tier 2) of that family, whose own line names it (2026-11-12).
- A clan that holds its floor leaves its marks on it: §3.13.
- Arrival lines are said on the first visit only (G4): `dungeon._atmosphere_said`.

Tests: `tests/test_hazards.py`.

### 3.11 Furnished rooms, lore fixtures and honest arrivals (Dungeon Alive slice 4)
**Special rooms are furnished (A1)** the way their entry lines say (`data/room_dressing.json`, `decor.furnish_special_rooms`, the first step of `dress_floor`):
- the barracks gets bunks, weapon racks and a cook-pot;
- the library gets shelves and a lectern;
- the throne room gets a carpet runner to the throne, banners and braziers;
- the swamp gets lily pads on its water;
- and so on for the rest.

Standing pieces go against the walls, away from the ways in. The reachability walk covers them. A special room its layers left bare (a small room whose every wall tile stands beside a way in, about one graveyard in eight), or whose only pieces were blockers the reachability walk lifted, still shows one of its loose floor pieces on its own floor, in a nook when it has one (`decor._furnish_bare_room`; they block nothing). A room with no open floor (a pool over it, or every tile under a sleeper or loot) is left as it is: furniture never goes under a creature or an item (round 3, 2026-11-14).

**Loot is laid on plain floor.** The floor's own loot goes on plain floor (or ice), one thing to a tile, never on a stair, an altar, a fountain, a grave or a throne that hides it (`dungeon._place_one`). Everything that moves loot later keeps the same rule (`game_helpers.lays_loot`): an item lifted out of a pool or lava (`Game._settle_monsters`), loot and quest pieces brought within reach of the hero (`Game._bring_within_reach`), and the deep-lore pieces (`Game._maybe_place_lore_items`). Nothing is moved onto a trader's blanket or a shrine, and the run's trader chooses his spot after all of them ([economy](economy.md)). Any free tile in reach is used only when no plain one is left (round 3, 2026-11-14: loot had been laid on stairs, altars and Old Mags' stall).

**Lore fixtures, "Worth a Closer Look" (B1).** Configured in `data/lore_fixtures.json` and placed by `decor.place_lore_fixtures`: one to three per floor from floor 2, never more than three.
- **Subjects:** one fixture for every subject except maths.
- **Placement:**
  - a fixture goes in its special room first: the copyist's desk in the library, the ledger in the treasury, the icon in the shrine, the trophy board in the zoo, the memorial stone in the graveyard, the cooking fire in the barracks, the brazen head in the throne room;
  - otherwise it goes in an ordinary room that isn't the arrival room;
  - the riddle lintel sits only on a hidden chamber's secret door.
- **State:** `dungeon.lore_fixtures` holds `{pos: {'tier'}}`, with the tier set by the domain (Labyrinth 1 to Abyss 5).
- **Use** (`LoreFixturesMixin`):
  - Stand on or beside one and press **D**: `game_input` calls `_lore_fixture_offer` before the drop menu.
  - It asks ONE threshold question (`threshold=1, total_qs=1`).
  - Right or wrong, the fixture becomes `spent`, which dims it.
- **Rewards** (`_lore_reward_<kind>`): scroll, potion, map (the floor explored), reveal_store (a hidden treasure chamber's door, otherwise the vault, otherwise coin), blessing (cures one ailment, otherwise heals a quarter of HP), coin (THRONE_SHARE), study (one unstudied kind on the floor, the clan first), meal (half of max SP), truth (the named foe, or the vault, or the whole map), pot (a coin share won, or a stake lost), open_door.
- **Never** gear, and never karma. A wrong answer at the brazen head makes an `alarm` noise.
- **Telling the player:** walking beside one for the first time says its line plus "(D: verb.)", and so does bumping it.

**Honest arrivals (D1, G1).**
- `decor.arrival_lines` runs at the end of `dress_floor`, once the special rooms exist. `_build_atmosphere` ran before them, so the six lines for the zoo, graveyard, beehive, barracks, swamp and throne room never fired. They now do, plus a new one for the monster den (at most two room lines per floor).
- Each domain hazard on the floor adds its `arrival` line from `hazards.json`.
- Treasure is learned by exploring: a floor with a vault, a treasury or a hidden cache keeps an `explore_line`. Main says it once, when half the floor's tiles have been seen.

**True lairs (G2).** `_populate_hidden_chambers` calls `dungeon.spawn_themed`. It looks for kinds in the floor's pool that match the theme's words first, then kinds of the theme's families (`THEME_FAMILIES`), then the plain pool. Lairs used to match their theme 21% of the time; now nearly all do, except where no kind of the theme can live that deep.

**The beehive's keepers (G3).** On the first visit, 2-4 hive insects from the floor's pool (`beehive_keepers` words, or any vermin) nest there, deep asleep like a zoo's.

Tests: `tests/test_rooms_and_lore.py`.

### 3.12 The five finales (Dungeon Alive slice 6)
`LevelManager.generate` calls `decor.dress_boss_floor` on every gate floor (`data/boss_floors.json`). Each finale wears its domain's theme and is dressed from what is really on its map. Nothing changes a fight's mechanics:
- **Pillars:** every free-standing wall column becomes the floor's prop, drawn on the theme's floor through `tile_art`. On floor 40 these are Medusa's 16 pillars, now people turned to stone; on floor 60 Fafnir's stalagmites; on floor 80 Fenrir's frozen warriors. The tile stays `WALL`, so it is still the cover from her gaze, the cover from his breath, and Asterion's phasing walls.
- **Stair barriers (E0):** `decor.place_barrier` draws the bar across the down stair while the keeper lives. It is the grate for Asterion, the crowd of statues for Medusa, the curtain of fire for Fafnir, the snow for Fenrir, and the wax seal on each seal demon's floor, which `dress_floor` also calls. The bar itself is still `main._descend_stairs`'s job. When the keeper dies, `open_barrier` swaps in the broken picture: the raised grate, rubble, embers, slush, or a seal in pieces.

| Floor | What the dressing adds |
|---|---|
| 20 | labrys marks at junctions, bull frescoes and torches round the hall, tribute bones under what earlier visitors left, horns of consecration at the hall's two ways in (redrawn in code 2026-11-12, `tools/content/genart/horns.py`: the painted one read as a cow's skull) |
| 40 | ivy, olive leaves, shed skins, broken statues |
| 60 | the hoard bed round Fafnir (`tile_art` `hoard`), dragon-slayers' bones, scorch marks |
| 80 | shields, icicles, two broken fetters, and 3-4 cold braziers |
| 100 | chains, seven seal stones round the arena (one for each seal broken), the ruined throne, the fallen star at the entry, 4-6 smoke vents (one the prayer shut is drawn stopped, with no smoke: `smoke_vent_sealed.png`, `tools/content/genart/sealed_vent.py`), and an arrival line (it had none) |

**Fixtures that matter in the fight:**
- **Asterion:** a phasing wall he walks through stays cracked and dusty for 6 turns (`dungeon.wall_cracks`, drawn by `renderer._draw_marks`), so where he went can be read.
- **Ariadne's Thread:** it is drawn red along `labyrinth_thread_route` (`dungeon.thread_route`).
- **Fafnir:** his breath leaves scorch marks along its line (`_scorch_line`).
- **Fenrir:** the braziers answer to **D** (science, `light_brazier`). A lit one melts the ice within 2 tiles. Fenrir slips on ice and so does the hero, so the hero melts the patches he needs and leaves the ones that trip the wolf.
- **Abaddon:** the vents answer to **D** (theology, `seal_vent`). Locusts climb out of the open vents (`_spawn_abaddon_locusts`). With every vent sealed, only half a swarm comes, from round Abaddon.

**Phases (E7).** `decor.boss_phase` runs when a keeper enrages:
- Asterion: plaster rubble falls round him.
- Abaddon: fissures open in the floor.
- Fenrir, at three rage stacks: a lit brazier gutters out and has to be lit again.

Tests: `tests/test_boss_floors.py`.

### 3.13 Clan Marks (2026-11-27)
Brandon, play-testing 3.7.0: "does a level with them on it at generation actually add more traps? opportunity to make the dungeon feel more alive." Before this a clan only weighed the spawn pool and named itself on arrival. Now the family that holds a floor leaves marks on it that the hero can see, read and learn. Data: `data/clan_marks.json`; the pure side `src/clan_marks.py`; the Game's side `src/game_clan_marks.py` (`ClanMarksMixin`). Every number is lore, never the floor number.

**The seat.**
- `populate_floor` picks one or two of the bigger rooms as the clan's seat (`clan_marks.pick_seats`, `rules.seats`, at least `seat_min_inner` free tiles, never the arrival room or a stair's room), kept as `dungeon.clan_seats`.
- A seat rolls its room like any other room, but from the clan's own kinds (`seat_pool`), and the first seat is never empty (`seat_always_peopled`). Who is there changes, not how many.
- No other special room, and no war-band, takes a seat (`spawn_items`, `war_bands._band_room`).
- When the floor makes a special room, it is the clan's own (`room`: goblins and bandits a barracks, the dead and ghosts a graveyard, a dragon or a maker's constructs a treasury, beasts, giants, birds and shapeshifters a den, the Fair Folk and demons a throne room, serpents and plants a swamp, vermin a beehive, gorgons a shrine, vampires and aberrations a library; elementals and oozes none) with chance `room_lean` (0.6), if the floor's depth allows that room, and it is set in a seat (`lean_room`, `free_seat`). A clan's den draws its extras from the clan (`_spawn_monster_den_extras`).

**Holding the floor.**
- Once the floor is peopled, `clan_marks.judge_hold` sets `dungeon.clan_holds` when the clan is at least `hold_share` (a quarter) of the creatures, the arrival line's own rule (audit G6). Only then are the marks laid. With the seats, about half the floors that roll a clan are held (about three in ten of all ordinary floors); before the seats it was about a third.

**The marks** (`clan_marks.lay`, called by `decor.dress_floor` after the special rooms and the band's camp and before the lore fixtures and the domain's dressing; the seat is then left to the clan, as a camp is, through `decor._skip_rooms`):
- **Signs in the seat** (`seat`: `at` centre, ring, cluster, wall, stand, open, patch or doorway) and **about the floor** (`about`: doorways, corridor runs, scattered marks, other rooms), on the fixture and hazard layers. Every sign is recorded in `dungeon.clan_marks` ({pos: family}). Three are new hazards (`data/hazards.json`): `web_strand` (held a turn, with a save), `slime_trail` (slowed 2-3), `puffball` (blinded 2-3). A hazard's `spares` lists the families it never catches: a spider walks its own web, an ooze its slime, a plant its vines, a demon its brimstone.
- **Traps of their own make** (`traps`, weights on `trap_kinds`): `rules.traps` (1-2) hidden traps on top of the floor's own roll, the `approach` share of them within `approach_radius` of a way into a seat, the rest anywhere (never in the arrival room or beside a stair). Each carries `made_by` (its family), `clan_trap` (its kind), its own `name` and `look`, and the picture it reuses (`art`, `tint`).
- **The stash** (`stash`) in the first seat: coin as a share of the floor's income (`economy.roll_share`, as a lair's), treasure of the family's kinds, ordinary gear, food or writings; a dragon's coin lies on its `bed` (the hoard).
- **The war camp's gong** (`rules.gong`): a goblin within `reach` of a gong still hanging that first sees the hero (`senses.notice`, after `alarm.shout`) beats it, and every goblin and orc the boom reaches (`senses.sound_map`, `radius` 24) is roused to him. Once. Walking into the gong lifts it down first (`_clan_mark_bump`, one turn).
- Pictures: every mark reuses art the game already has. A fixture or a trap names it (`art`, a path under `assets/tiles/env`) and may lay a colour over it (`tint`, drawn by `Renderer._get_env_sprite`).

**What study pays.**
- **Recognise** (tier 1): Observe (O) on a mark names the family (`named`); on a found trap, who set it.
- **Forewarned** (tier 2): Observe on a mark says what traps the family sets and where (`warn`).
- **Hunter** (tier 4): each family's Hunter ability has a `clan_traps` part (`family_edges.PRIMITIVES`), so its traps show as they come into sight (`clan_marks.reveal_in_sight`, each turn after `_family_turn`), with the family's `hunter_line` the first time on a floor. Goblinkin's Trap-Wise keeps its save bonus and its "no ambush" part and now shows their snares, tripwires and arrow traps, a kobold pack's snares and caltrops included (`packs.lay_trap` keeps the layer's family).
- A clan's trap or sign meets the hero's ward against its family as a blow of theirs would (`clan_marks.maker`, `source=` in `_check_floor_trap` and `_hazard_hit_hero`): Grave-Salt against a grasping hand, Antivenom against an adder's nest, Coat Turned Inside Out against a fairy ring.
- The Bestiary's family page says what the family leaves on a floor ("On Their Floors", `bestiary`) from Recognise on. The first time the hero reads a family's mark, the Journal keeps its `journal` note.

**Elsewhere.** The help screen's Monsters and Their Ways page has a section, "The floor's clan". The census (`tools/balance/tier_census.py`) counts the families that can hold a floor in each tier ("Clan marks (families holding floors)"). The simulator does not model floor traps or hazards, so it is unchanged. QA: Shift+X (`_qa_clan_marks`) builds the floor again held by the next family with marks (those that can hold a floor this deep first) and shows the map; Shift+F raises the hero's tier in a family. Capture scenes: `clan_*` in `tools/ui/capture.py`.

Tests: `tests/test_clan_marks.py`.

### 3.8 Fountains, graves, thrones (interactive tiles)
`FOUNTAIN`, `GRAVE`, `THRONE`, `ALTAR` are all walkable and transparent. They're placed either by the generic altar/fountain passes above, or by special-room spawns (§4.4 — `graveyard` paints `GRAVE` tiles, `throne_room` paints a single `THRONE`), or by scripted quest hooks (see §7 and [quests_mysteries](quests_mysteries.md)).

---

## 4. Monster + item spawn (level_manager wiring)

After `generate_dungeon` returns a `Dungeon`, `LevelManager.generate(level_num)` runs the post-generation population passes.

### 4.1 Baseline monsters
```python
density = min(FLOOR_DENSITY_BASE + level_num / 130, 0.95)   # dungeon.FLOOR_DENSITY_BASE = 0.62
monsters = populate_floor(dungeon.rooms, level_num, dungeon, occupancy=density)
```
`populate_floor` rolls EVERY non-start room independently for a baseline monster. Density scales 0.62 at L1 → 0.95 at L43+ (0.50 at L1 before 3.5.1, when newcomers still came in a constant stream; now a floor's own monsters carry the fight and newcomers come only to a hero who lingers: `src/wanderers.py`, docs/systems/monsters.md "Wanderers"). The per-room-roll pattern (vs. a global N-count scatter) is deliberate — it fixes the "all monsters in one corner" lumping bug by spreading the baseline across the floor, and packs / dens / zoos then cluster intentionally on top.

### 4.2 Items
`spawn_items(dungeon.rooms, level_num, dungeon)` places gear, magic items, ammo, food, potions, Soul Spheres, mystery altars, merchants, and special-room contents. Each loot room rolls a piece of gear at `ROOM_GEAR_CHANCE` (25%; it was 33%) and a magic item at 25%, where rings and amulets take 13 of the 20 pool slots the other classes get (`CLASS_POOL_SLOTS`; only in a mixed pool, so a trader's ring shelf keeps its spread). See BALANCE_REVIEW_LOOT_AND_FOOD_2026_10_26 for the measurement. The Soul Sphere spawn is ONE roll a floor across the six spheres, each at its own chance for the floor band (`floor_spawn_chance` in `data/items/artifact.json`; a Soul Sphere about 8% on floors 1-33, Greater Soul Spheres from 34, Master Spheres from 67, each Hearth Sphere a tenth of its tier; `pet_system.sphere_for_floor`). The band decides which sphere turns up; what hatches from it never depends on the floor (see [pets.md](pets.md) §4, §12).

### 4.3 Monster-den extras
Monster-den special rooms (`special_rooms[(cx, cy)] == 'monster_den'`) get 3-5 extra monsters via `spawn_monsters([den_room, den_room], ...)`. The `spawn_monsters` helper **skips its first room** (the start-room convention). Passing the same room twice is the idiom that gets around that — the target room is the "second" one and gets populated. Same convention is used by `_populate_hidden_chambers` (§4.5). If `spawn_monsters` ever loses the skip-first convention, BOTH call sites break — this invariant is called out in a comment in `level_manager._spawn_monster_den_extras`.

### 4.4 Special rooms
`spawn_items` picks up to 2 special rooms (first roll 40%, second roll 25%) and tags them in `dungeon.special_rooms[(cx, cy)] = type`. Types are level-gated:

| Type         | Min floor | Contents                                                 |
|--------------|-----------|----------------------------------------------------------|
| treasury     | 1         | 2 chests + gold pile (`level*3 .. level*8`)              |
| library      | 1         | 3 scrolls + 50% spellbook                                |
| shrine       | 1         | 1 `ALTAR` tile                                           |
| monster_den  | 1         | +3-5 extras (via level_manager)                          |
| zoo          | 5         | Gold piles on ~70% of inner tiles                        |
| beehive      | 8         | Food on ~30% of tiles                                    |
| graveyard    | 10        | `GRAVE` on ~20% of tiles + 1-2 skeleton corpses          |
| barracks     | 12        | 2-3 weapon/armor items                                   |
| swamp        | 15        | `WATER` on ~40% of inner tiles (never one loot lies on: `_flood_swamp`) + scattered food |
| throne_room  | 18        | 1 `THRONE` tile + 1 chest                                |

**Deep sleepers stir (2026-10-26, `src/sleepers.py`).** On the first visit, a zoo gets 4-8 extra monsters, a graveyard 2-4 and a barracks 3-5, all laid down in a deep sleep (`DEEP_SLEEP`). They used to sleep until struck, which made a zoo free gold. Now each one can stir by chance:

| Event | Chance it wakes | Which sleepers roll |
|---|---|---|
| A step inside the room | 2% each (barracks 3%) | those within 2 tiles |
| A gold pile taken inside the room | 6% each | those within 3 tiles |

In *Beowulf*, the dragon wakes when a thief takes one cup from its hoard.

What changes the odds:
- **DEX:** each point over 10 lowers the chance 3%, down to half at most.
- **A Cat's Footfall** (Fenrir's boon) and any ring with `passive_silent_walk`: footsteps never wake anyone; taking gold still can.
- **The Hand of Glory:** nothing wakes anyone.
- **A Heavy load** (over 70% of the limit since 2026-11-16, half before; `Player.is_heavy`): the chance doubles.
- **Heavy or metal body armour:** a quarter more for every tile its clank
  adds to the footsteps (`gear.sleeper_factor`: plate x1.75).
- **Aggravated:** the whole room wakes.

Finding the room warns that its creatures are asleep and what wakes them (`_SPECIAL_ROOM_MSGS`). The first time sleepers stir in a run, the Journal gets a line. A zoo's keepers carry `_keeper_of`. Emptying a zoo of its gold while every keeper still sleeps earns the Seeker's *Burglar* achievement (`EncountersMixin._burglar_check`).

### 4.5 Hidden chambers (populate)
`_populate_hidden_chambers` reads `dungeon.hidden_chambers` (built in §2.7). A treasure chamber gets a cache from `dungeon.spawn_chamber_cache`: 3-5 things somebody walled up to keep, drawn from coin (`economy.CACHE_COIN_SHARE`), treasure, potions and scrolls, never gear, rings or chests. (It used to re-run `spawn_items` on its one room; once small floors rolled each room `MIN_LOOT_ROOMS` times, that pass made ten rooms' worth of gear and magic and kept the first 3-5: an armory behind every secret door, 12% of a run's gear.) Lair chambers get 3-6 themed monsters where theme is matched by keyword against monster names (`rat_nest` → `rat`/`rodent`, `undead_crypt` → `skeleton`/`zombie`/`ghoul`/`ghost`/`wraith`/`vampire`/`lich`/…). If no themed monster is level-appropriate, level-appropriate fallback monsters spawn — chambers never come up empty.

### 4.6 Mini-boss planning
`LevelManager._roll_planned_mini_bosses()` runs **once at run start** and pre-rolls which mini-bosses appear and on which floors (the pure `level_manager.plan_mini_bosses`). The bands are one per gate boss's domain:

```python
_MINI_BOSS_BANDS = [(1, 20), (21, 40), (41, 60), (61, 80), (81, 100)]
_MINI_BOSS_FIRST_CHANCE  = 1.0
_MINI_BOSS_SECOND_CHANCE = 0.30
```

Each band gets a FIRST slot, always filled, and a SECOND (30%): a run meets **one or two named foes in every band**, 6.5 a run besides the seven seals (Brandon's ruling 13, 2026-11-16: "maybe one or two every 20 floors"). Candidates inside a band (`band_candidates`) are every monster with `is_mini_boss=true`, `peak_floor` inside the band, `spawn_chance > 0`, and `id` NOT starting with `seal_demon` (seal demons use the forced path, §4.7); the legendary ones are candidates of their band like the rest. Each slot picks a candidate weighted by `spawn_chance`. Placement is the chosen mini-boss's `peak_floor`, or the free floor of its band nearest it (`_free_floor`: never a gate floor, a seal floor or another planned floor; a gate floor is its band's last, so a foe seated on one is met the floor before). Where each mini-boss sits is decided by its legend (`tools/balance/mini_boss_seats.py`; [monsters.md](monsters.md) "Mini-bosses by lore"). A run saved under the old plan (90% and 30% slots, the legendary ones on their own 50% rolls) is planned again on load for the floors still ahead (`_replan_ahead`).

### 4.7 Seal demons (forced spawn)
```python
_SEAL_DEMON_LEVELS = {
    83: 'seal_demon_wrath',
    85: 'seal_demon_pestilence',
    87: 'seal_demon_famine',
    89: 'seal_demon_war',
    91: 'seal_demon_death',
    93: 'seal_demon_earthquake',
    97: 'seal_demon_silence',
}
```

Each of the seven seal demons is force-spawned on its designated floor. The Abaddon quest gates descent past L99 on all seven being slain. Seal demons compete with nothing from the random mini-boss pool (the pool explicitly excludes any id starting with `seal_demon`), so the forced spawn is always honored and the player's mini-boss luck doesn't eat the quest.

### 4.8 Bones ghost
Last, `load_bones(level_num)` checks for a bones file (50% gate — but checks file existence FIRST so unoccupied floors don't burn the roll). If a bones file is found and the roll passes, `spawn_ghost(bones, dungeon, monsters, items)` is called. The ghost placement **checks monster occupancy** (v2.18 — pre-fix it could co-locate with a mini-boss or seal demon placed earlier the same turn). Cursed gear is distributed around the ghost. See §8.

---

## 5. Field of view + dark rooms

### 5.1 FOV (`src/fov.py`)
Recursive shadowcasting over the eight octants. `calculate_fov(dungeon, px, py, radius)` returns the set of visible `(x, y)` tiles. The algorithm trusts `dungeon.is_opaque(x, y)` for blocker queries, which treats `WALL`, `DOOR`, and `SECRET_DOOR` as opaque. All other tiles (including `WATER`, `LAVA`, `FOUNTAIN`, `GRAVE`, `THRONE`, `ICE`) are transparent — you can see across lava and water, you just can't walk through them.

Sight radius: `Player.get_sight_radius()` returns `max(3, PER // 2)` baseline, with `+4` for `dark_vision` status or `passive_dark_vision` accessory (Hand of Glory), `+2` for `truesight`, and additive `equipped_light_aura` from wielded weapons (Prometheus Torch). Blindfold head slot forces radius 0; `blinded` status forces radius 1.

### 5.2 Dark rooms
Any non-start, non-boss BSP room at L5+ can be marked dark. Chance scales with depth: `min(0.6, 0.1 + level * 0.005)`. Dark rooms are stored as a set of **room center tuples** on `dungeon.dark_rooms`. The start room is never darkened; `_assign_dark_rooms` is skipped on boss levels and on L<5.

What the dark hides (`src/darkness.py`, numbers in `data/lights.json` 'dark'; `Game._apply_darkness`, called in `_refresh_fov` on the eyes' view before the other senses add tiles). 2026-11-27 play-test: it clipped the view only while the hero stood inside, so a dark room was seen whole from its corridor, and only `see_invisible` lifted it; dark vision and lights did nothing. Now:

- A dark room's **floor** (`Room.inner_tiles`; the wall ring and its doors are not dark) is seen only within the hero's **reach in the dark**, from any side: in the room, at its door or down the corridor. Standing in a dark room he sees out of it as ever.
- Reach = 1 + one step per 5 PER over 10 + his brightest light's sight (`Player.light_sight`: a torch 2, a lantern 3 or 4, the Light spell 3, an escort's lamp). PER 10 in the dark → 1; with a torch → 3. A light is a pool about him, not a lit room.
- Dark vision, true sight (the statuses in the data's `senses`) or a worn Hand of Glory (`passive_dark_vision`) is not stopped by the dark. `see_invisible` no longer lifts it.
- `player._in_dark_room`: he stands on a dark floor tile (the `stealth_in_dark` passive reads it).

### 5.3 Extra FOV layers
Beyond the base shadowcast, `_refresh_fov` folds in several accessory/passive expansions:
- `four_faces_360_fov` (Crown of Brahma T4): add every tile within `PER * 1.5`, ignoring wall occlusion.
- `forest_hearing` (Erlking Mantle) / `tremor_sense` (Blindfold): reveal monster tiles within radius through walls.
- `palladium`: all stair tiles become permanently `explored`.

---

## 6. Boss floors (hand-crafted)

Each boss floor is a static map authored in `src/boss_levels.py`. The common contract:
- `rooms[0]` holds `STAIRS_UP` (entry).
- `rooms[-1]` holds `STAIRS_DOWN` (exit), except L100 which has no exit.
- The boss spawns in a dedicated boss chamber (typically second-to-last room).
- No procedural terrain pass runs on boss floors (`_apply_terrain` gated by `if not is_boss`).
- No dark-room pass runs (`_assign_dark_rooms` gated the same way).
- No baseline monster population — boss levels return `(dungeon, boss_monster_list, [])`.

### 6.1 L20 — Labyrinth of Asterion (Minotaur)
Three parallel east-west corridors with vertical connectors, blocked connectors forming dead ends, a central boss chamber, treasure alcoves to each side. **Phasing walls**: a set of `WALL` tiles stored on `dungeon.phasing_walls` that Asterion (and only Asterion) can walk through, baked in across the three corridors and the shortcut from corridor 3 to the boss room. The hit-and-run AI uses this to ambush from any direction.

### 6.2 L40 — Temple of Medusa
Columned nave with 4 ALTARS and 2×2 pillars for LoS cover, four side chapels (two tiers), inner sanctum with 4 pillars sited to block Medusa's line of sight. Exit tunnel to the east.

### 6.3 L60 — Fafnir's Hoard
Twisting cave passages leading to a wide hoard chamber (14×9), 4 treasure alcoves cross-connected, and the dragon's lair as a deep chamber below. Stalagmites inside the hoard and rock formations in the boss room give the player cover to dig pits behind (shovel builds vs. Fafnir).

### 6.4 L80 — Fenrir's Frozen Hall
Grand hall with an Altar of Odin, four 5×3 side chambers (barracks/storerooms), secondary hall with two more sides, throne room with ice patches as slippery combat terrain (3 patches: left/center/right), 4 frozen pillars for tactical cover.

### 6.5 L100 — Abaddon's Abyss
Six outer-ring chambers (NW/NE/W/E/SW/SE) around a central boss arena, each cross-connected and spoked to the center. Six altars ringing the boss chamber (for holy-fire prayers vs. Abaddon). Boss arena has crumbled WALL remnants as minimal cover against locust swarms. **No STAIRS_DOWN** — the Philosopher's Stone is spawned here by `LevelManager._place_stone(dungeon, items)` (which prefers the deepest room). The player must slay Abaddon, grab the Stone, and ascend.

### 6.6 L999 — Moo Moo Farm (Cow Level)
Dispatched by `generate_boss_level(COW_LEVEL)` where `COW_LEVEL = 999`. A large open pasture (35×20) with fence-post wall pillars scattered as cover, a 6×4 pen in the top-right walled off by a `DOOR`. 40-50 Hell Bovines are placed in the pasture; the Cow King sits in his pen. The entrance is a reversed stair — `STAIRS_DOWN` leads *back home* (there's no deeper level than 100 in the main tower, so the cow floor's exit is the portal out). Atmosphere lines "The air smells of hay and brimstone." / "Welcome to the Moo Moo Farm."

### 6.6a Side floors, and L997 the Zombie Stage (2026-11-13)
A **side floor** is reached by an easter egg (or a scene) and left by its own portal: `boss_levels.SIDE_FLOORS` = {`COW_LEVEL` 999, `STRAY_KIDS_STAGE` 997, `UNDERWAY_RUN` 996}, asked through `is_side_floor(level)`, named on screen by `SIDE_FLOOR_NAMES` (`ui.floor_label`: "Moo Moo Farm", "Zombie Stage", "The Underway Run"). Every "side trip, not depth" rule reads it: no new depth (score, `deepest_floor_reached`, once-a-floor charges, the dungeon's wisdom), no Road arrival, escorts suspended, no bones, no wanderers (`_maybe_wander_spawn` returns at once: the floor's number drew from the floor-100 pool, and only the farm's herd above the alive cap kept them off it), no decor dressing pass. A potion of gain level, Hermes' psychopomp step and the portal all leave through `EncountersMixin._leave_side_floor`; loot dropped there is as deep as the floor its way in stood on (`_side_floor_return_level`).

**The Zombie Stage** (`stray_kids.build_stage`; the easter egg is described in [monsters](monsters.md#special-monster-modules-2026-10)). The hero arrives in the wings (a 9×7 room, `rooms[0]`) beside the stage door, a `STAIRS_DOWN` that is the way out at any time; a short passage leads to the stage hall (35×19), dressed with `sk_speaker` stacks in its corners, `brazier_lit` pyro along the long walls and a `carpet` runway, where the eight zombie members stand posed in a V at the far end (`stage.formation`). The hall is lit: from anywhere on the stage the hero sees every hall tile in his line of sight, however far, so the whole band can be watched (`StrayKidsMixin._stray_kids_light_the_stage`, from `_refresh_fov`; never while blind). The first step onto the stage (the hall) brings the band's announcement and the dance-off ([monsters](monsters.md)); a lost dance-off sets the hero down at the edge of the stage, the hall's first tile where the passage comes in (`stray_kids.stage_edge`). The band pickles with the floor (an old save's `dungeon.sk_dance`, the formation dance, is dropped on load). One trip a run: leaving spends the idol.

**The Underway Run** (L996, `underway_run.build`, 2026-11-14; the Bococho's race, [pets](pets.md) "The Bococho"). A great oval scraped in a cavern floor: sand between two ellipses (the outer rail 30 by 13 tiles from the centre, the infield 23 by 7, at the top of the map so the race panel below leaves the whole oval in view), a paddock below the near straight where the hero arrives (`rooms[0]`), with the betting board (`race_betting_board`) and the gate back to the camp (a `STAIRS_DOWN`, `dungeon.race_exit`), and a one-tile gate from the paddock onto the track. The finish banner (`race_finish_banner`, a stand that does not block) marks the line at the middle of the near straight. `dungeon.race_loops` holds two rings of track tiles, ordered from the finish line round (`underway_run.loop`: lane 0 the inside, where the young Bococho runs; lane 1 the outside, Brassbeak's); `game_race._race_move_runners` sets the two birds there after each leg from `race.positions`. The cavern is lit by its lanterns: from anywhere on the floor the hero sees the whole track (`RaceMixin._underway_light`, from `_refresh_fov`; never while blind), and while the race is on the map frames the whole oval above the race panel (`RaceMixin._race_view`: a tile size and centre from the panel's height, read by game_render.render), with a ring and a name tag over each bird. The track's own pictures (`race_track_floor`, `race_track_rail`) are laid as `tile_art` where they are installed; a floor built before them uses the plain tiles. The floor is built fresh for each race (a race run before is struck from `level_mgr._saved`). Leaving before the finish (the gate, a potion of gain level, Hermes' step: `_leave_side_floor` calls `_exit_underway_run`) gives Varro the race. Tests: `tests/test_bococho.py` (the oval's rings, the paddock reaching the track), `tests/test_bococho_journey.py`.

### 6.7 Multi-tile boss anchor correction
`_spawn_boss` places the boss at `boss_room.center`. For a multi-tile footprint (Fafnir 2×2, procedural 2×2 cosmic bosses — Tiamat / Surtur / Ymir / Hrungnir), the anchor is shifted up to 3 tiles NW until every footprint tile is walkable and in-bounds. For 1×1 bosses this loop is a no-op.

---

## 7. Pits and traps

### 7.1 Floor traps (procedural)
`spawn_items` ends by placing `rng.randint(1, min(3, 1 + level // 20))` floor traps on random `FLOOR` tiles that aren't the start-room center and don't already carry a ground item. Trap types (uniform random choice):

| Type           | Damage     | Side effect                                     |
|----------------|------------|-------------------------------------------------|
| pit            | 2d6 phys   | Creates a permanent `pits[(x,y)]` entry         |
| arrow          | 1d6+2 pierce | —                                             |
| alarm          | 0          | Wakes/aggros nearby monsters in 10-tile radius   |
| acid           | 2d4 acid   | Applies `corroding` 5t                          |
| teleport       | 0          | Random teleport                                  |
| fire           | 2d4+2 fire | Applies `burning` 3t (unless `fire_resist`, or body armour that will not catch). Rewired onto a monster it hits as fire and sets alight only what fire can burn |
| sleep_gas      | 0          | `sleeping` 3-8t (save vs CON DC `12 + level//7`) |
| bear_trap      | 1d4 phys   | `immobilized` 2-4t (save vs CON)                |
| squeaky_board  | 0          | Rouses every monster within 20 tiles of open ground; they come to look |
| rust           | 0          | Rusts equipped rustables                        |
| polymorph      | 0          | Polymorphs the player                           |

Kobolds lay two more kinds of their own (`data/packs.json` `traps.kinds`; [monsters](monsters.md) "Packs"): round a kobold den as the floor is peopled, and as a kobold backs away from the hero. They are never among the floor's random traps. A clan that holds a floor lays one or two traps of its own make on top (§3.13: snares, fairy rings, fire sigils, webs...), each with its own name and look.

| Type     | Damage     | Side effect                                         |
|----------|------------|-----------------------------------------------------|
| snare    | 0          | `immobilized` 1-2t (save vs DEX negates)            |
| caltrop  | 1d4 pierce | `slowed` 3-4t (save vs DEX halves)                  |

A trap with an `effect` (these two) applies it through the saving throw (`_check_floor_trap`), a rewired one on the monster that steps on it (`_fire_trap_on_monster`); both disarm at AI tier 1. One laid where the hero can see it is shown at once.

Each trap carries `{'revealed': False, ...}`. The main-loop `_check_floor_trap` runs when the player steps onto a trap tile: if the trap is `safe_for_player` (rewired via disarm-chain ≥ 3) the player passes through, otherwise a PER-based sidestep check runs (`0.05 + PER * 0.02`, so PER 10 ≈ 25% dodge), and on failure the trap fires and is removed from the dict.

### 7.2 Pit traps (special)
When a pit trap fires it also writes `dungeon.pits.add((x, y))` so the hole persists after the trigger. Player steps on a pit → `in_pit` effect, 1d4 damage, must spend one move "climbing out."

### 7.3 Player-dug pits
With a shovel-class weapon the player can dig a pit at an adjacent tile: 30 SP cost, 3-turn commitment, writes `(x, y)` into `dungeon.pits`. Monsters that path over the pit fall in; the player will also fall in if they walk onto their own pit without `levitating`.

### 7.4 Trap reveal
Traps start hidden. They are revealed by:
- The PER-based sidestep roll on the main-loop trigger path (above).
- The `Search` action, which `_search_adjacent_traps` scans and flips `revealed=True`.
- `_try_disarm_trap` (AI escalator-chain quiz) — chain ≥ 3 rewires the trap to be safe for the player (`safe_for_player=True`); chain < 3 fires it.
- The Ethereal Unicorn pet's passive `trap`-detect scan — see [pets.md](pets.md) §3.4.
- The Hunter tier of the family that made it (`made_by`): it shows as soon as it comes into sight (§3.13).

Observe (O) on a found trap says what it is and does (a clan's trap its own `look`, a plain one `base_trap_looks` in `data/clan_marks.json`) and, at Recognise of its maker's family, who set it.

---

## 8. Bones — persistent death across runs

Bones files encode "a player died HERE, with THIS gear, in THIS way." Future runs can summon that player's ghost on the same floor, haunting with cursed loot.

### 8.1 On death — `save_bones(player_name, dungeon_level, defeat_reason, player, player_gold)`
Called from `_on_game_over` after death or victory. Writes `bones_L<N>.json` into `save_dir()/bones/`. Fields:

```json
{
  "player_name": "...",
  "dungeon_level": N,
  "defeat_reason": "...",
  "player_level": ...,
  "max_hp": ...,
  "gear": [...up to 5 equipped items...],
  "gold": min(player_gold, 500)
}
```

Gold is capped at 500 so a late-run death doesn't fund the next run's early floor from a bones windfall. Only 3 bones files are kept — the oldest is evicted when a 4th is saved (`_MAX_BONES = 3`, `_evict_oldest(bd)` by mtime).

### 8.2 Kilt of the Pharaoh — royal_burial
If any equipped item carries `royal_burial=True`, the first **non-kilt** equipped item in gear is tagged `'preserved': True`. On respawn, that preserved item stays uncursed with `buc_known=True` (the inscription reads "preserved by the Pharaoh").

### 8.3 On level entry — `load_bones(dungeon_level)`
File-existence check runs FIRST (no point burning the 50% roll on a floor with no bones). If a file exists, roll a 50% gate. On pass, the bones dict is returned AND the file is deleted (so this ghost only haunts once). Corrupt bones files are removed to prevent them occupying a slot forever.

### 8.4 `spawn_ghost(bones, dungeon, monsters, items)`
Builds a `Monster` defn:
- `id='player_ghost'`, `name='Ghost of <player_name>'`, symbol `'G'`, color `[180, 180, 255]`.
- HP: `max(20, min(max_hp // 2, 300))`.
- Attacks: `spectral touch` scaling with saved `player_level` (`'1d4+1'` to `'20d4+10'` — but see audit note: `player_level` isn't persisted on `Player`, so it reads 1 in practice).
- Resistances: physical, cold, poison. Weaknesses: holy, fire. Tags: `['undead']`.
- Treasure dict is a dead field — ground gear is placed separately below.

**Occupancy check (v2.18).** Ghost placement scans monsters already on the floor and refuses to overwrite them:

```python
occupied = {(m.x, m.y) for m in monsters if m.alive}
```

Up to 5 random non-start rooms are tried for a free `is_walkable` tile not in `occupied`. If every candidate is taken, the ghost is silently skipped rather than clobbering a mini-boss or seal demon placed earlier the same turn. The chosen room becomes the gear-drop room.

### 8.5 Cursed gear placement — `_place_cursed_gear`
For each gear entry: the item id is looked up in the appropriate class pool (weapon/armor/shield/accessory/wand/scroll/potion), `copy.copy`'d, and placed on a free tile inside the ghost's room. All entries are marked `buc='cursed'` with `buc_known=False`, **except** preserved items (Kilt of the Pharaoh), which stay uncursed. A used-tiles set tracks ground_items overlap so a bones drop doesn't stack on a pre-placed floor item. If the bones carried gold, a `GoldPile` lands on the next free tile.

### 8.6 Karma hook
See [karma_prayer §9](karma_prayer.md) — bones carry no karma: slaying a bones ghost or entering a bones floor applies no karma change (every karma change goes through `karma.adjust`, and bones has no call). The design treats the ghost as "already dead", not as a hostile stranger. Whether victory should skip bones at all is an open follow-up from the audit.

---

## 9. Cross-reference

- **Monsters.** Spawn pools, bell-curve weighting (`peak_floor`/`spread`/`peak_weight`), pack mechanics, boss definitions → [monsters](monsters.md).
- **Quests & mysteries.** Mystery altars (via `mystery_system.spawn_mystery_for_level`), Ariadne / Athena / Odin / Fenrir shrine wiring, the seven seals Abaddon gate, the Dwarven Forge, Vidar's Altar, the Altar of the Last Judgment → [quests_mysteries](quests_mysteries.md).
- **Karma + prayer.** How altars interact with prayer, bones and karma (none), prayer cooldown → [karma_prayer](karma_prayer.md).
- **Pets.** Soul Sphere throw/hatch, bones-ghost does not affect pets, Ethereal Unicorn trap-detect → [pets](pets.md).

---

## 10. Depth-indexed events reference

A quick lookup of every floor whose number triggers a scripted spawn. These are *in addition* to the procedural passes above, and they run from `spawn_items` at the end of floor generation.

| Floor | Event                                                                                       |
|-------|---------------------------------------------------------------------------------------------|
| 1     | Altar pass (level % 15 == 1)                                                                |
| 5     | First leather scrap drop (Vidar secret). Dark rooms become possible.                        |
| 10    | Maze floor. Water terrain unlocked. Graveyard special room unlocked.                        |
| 12    | Bronze Bull Idol (Ariadne quest trigger).                                                   |
| 13    | Leather scrap drop.                                                                         |
| 15    | Swamp special room unlocked.                                                                |
| 16    | Altar pass.                                                                                 |
| 17    | Ariadne shrine carved.                                                                       |
| 18    | Throne room special room unlocked.                                                           |
| 20    | **Boss: Asterion the Minotaur**. Labyrinth with phasing walls.                              |
| 21    | Leather scrap drop.                                                                         |
| 28    | Leather scrap drop.                                                                         |
| 29    | Eye of the Graeae (Athena quest trigger).                                                   |
| 30    | Maze floor. Lava rivers unlocked.                                                           |
| 31    | Altar pass.                                                                                 |
| 35    | Leather scrap drop.                                                                         |
| 37    | Athena shrine carved (Aegis of Athena interior).                                            |
| 40    | **Boss: Medusa**. Temple with LoS-blocking pillars. Ice rooms unlocked.                     |
| 42    | Leather scrap drop.                                                                         |
| 46    | Altar pass.                                                                                 |
| 48    | Broken Blade of Gram (Fafnir quest trigger).                                                |
| 50    | Maze floor. Leather scrap drop.                                                             |
| 53    | Odin's Altar + sealed shrine (Sigurd's Shovel).                                             |
| 58    | Leather scrap drop.                                                                         |
| 60    | **Boss: Fafnir the Dragon**. Hoard with stalagmite cover.                                   |
| 61    | Altar pass.                                                                                 |
| 62    | Cat's Footstep (Gleipnir component — silent-alarm trap ring).                               |
| 65    | Woman's Beard (Gleipnir — hidden behind a secret door).                                     |
| 66    | Leather scrap drop.                                                                         |
| 68    | Mountain Root (Gleipnir — surrounded by lava).                                              |
| 70    | Maze floor.                                                                                 |
| 71    | Fish Breath (Gleipnir — surrounded by water).                                               |
| 73    | Leather scrap drop.                                                                         |
| 74    | Bird Spittle (Gleipnir — placed on an altar).                                               |
| 76    | Dwarven Forge (L76+ uses 2-tile corridors). Altar pass.                                     |
| 77    | Bear Sinew (Gleipnir — 4 bear traps around the component).                                   |
| 79    | Vidar's Altar.                                                                              |
| 80    | **Boss: Fenrir the Wolf**. Frozen hall with ice patches.                                    |
| 83    | Forced spawn: seal_demon_wrath.                                                             |
| 85    | Forced spawn: seal_demon_pestilence.                                                        |
| 87    | Forced spawn: seal_demon_famine.                                                            |
| 89    | Forced spawn: seal_demon_war.                                                               |
| 90    | Maze floor.                                                                                 |
| 91    | Forced spawn: seal_demon_death. Altar pass.                                                 |
| 93    | Forced spawn: seal_demon_earthquake.                                                        |
| 97    | Forced spawn: seal_demon_silence.                                                           |
| 99    | Altar of the Last Judgment. Descent gated on all 7 seals.                                   |
| 100   | **Boss: Abaddon the Destroyer**. Philosopher's Stone placed here (no STAIRS_DOWN).          |
| 999   | **Secret: Moo Moo Farm**. Cow King + 40-50 Hell Bovines. Access path via Wrinkled Cow Rune. |
| 997   | **Secret: the Zombie Stage**. The eight zombie Stray Kids. Access: touch the Stray Kids idol (one floor of 8-12, every run). |
| 996   | **Side: the Underway Run**. The Bococho's race against Gilt Varro's Brassbeak. Access: challenge Varro at the racing camp (one floor of 51-65 but never Fafnir's 60, every run) once the young Bococho trusts the hero. |

The `_LEATHER_SCRAP_LEVELS = [5, 13, 21, 28, 35, 42, 50, 58, 66, 73]` list is the complete scrap set — the Vidar secret requires all ten.

The six Gleipnir component rooms on L62/65/68/71/74/77 each wrap the component in a themed challenge keyed to the lore of the component (sound → silent alarm, mountain → lava, fish → water, bird → altar, bear → bear traps). `_create_gleipnir_room` reads from `_GLEIPNIR_COMPONENTS` and dispatches per-component.

---

## 11. Tile constants

Full list of tile integers (`dungeon.py` top of file):

| Const       | Value | Blocks move | Blocks sight | Notes                                                     |
|-------------|-------|-------------|--------------|-----------------------------------------------------------|
| WALL        | 0     | Yes         | Yes          | Default. Impassable + opaque.                              |
| FLOOR       | 1     | No          | No           | Default walkable floor.                                   |
| STAIRS_UP   | 2     | No          | No           | Ascend action.                                            |
| STAIRS_DOWN | 3     | No          | No           | Descend action (gated on seals at F99).                   |
| DOOR        | 4     | Opens on bump | Yes        | Opens into FLOOR; blocks LoS until opened.                 |
| SECRET_DOOR | 5     | Opens on bump/search | Yes | Looks like WALL until revealed.                            |
| ALTAR       | 6     | No          | No           | Prayer target. Amplifies prayers; takes offerings (altar.py). |
| WATER       | 7     | Yes w/o water_walking | No | Transparent; walking requires `water_walking`.             |
| LAVA        | 8     | Yes w/o fire_resist  | No | Transparent; walking causes damage w/o `fire_resist`.      |
| FOUNTAIN    | 9     | No          | No           | Quaff action (quiz-gated effects).                         |
| GRAVE       | 10    | No          | No           | Dig action (quiz-gated: items may surface, undead may rise). |
| THRONE      | 11    | No          | No           | Sit action (quiz-gated effects).                           |
| ICE         | 12    | No (slides) | No           | Walkable but slippery. Random slide on step.               |

`is_opaque(x, y)` returns True for `WALL`, `DOOR`, `SECRET_DOOR` — nothing else blocks LoS. `is_walkable(x, y)` returns False for `WALL`, `DOOR`, `SECRET_DOOR`, `WATER`, `LAVA`.

---

## 12. BFS reachability detail

```python
passable = (FLOOR, STAIRS_UP, STAIRS_DOWN, DOOR, SECRET_DOOR,
            ALTAR, FOUNTAIN, GRAVE, THRONE, ICE)
```

`_bfs_reaches` walks 4-neighbors (not 8-neighbors) because the game's movement model is 4-neighbor for walls — diagonal squeezes through single-tile gaps are blocked in the actual player movement path. Treating `DOOR` and `SECRET_DOOR` as passable is intentional: both open on bump, so a corridor "sealed" by a secret door is still reachable to any player who walks into it.

`_snapshot_tiles(tiles)` and `_restore_tiles(tiles, snapshot)` are the pair used by each terrain pass. Snapshot is a list-of-lists shallow copy of each row (`[row[:] for row in tiles]`); restore writes back in place with `tiles[y][:] = snapshot[y]` so the dungeon object's `tiles` reference stays valid across the roll-back.

---

## 13. Quest shrine helpers

`_create_ariadne_shrine`, `_create_athena_shrine`, `_create_odin_shrine`, `_create_gleipnir_room`, `_create_dwarven_forge`, `_create_vidar_altar`, `_create_judgment_altar` share a common pattern:

1. Locate an anchor tile (fountain / altar / room center).
2. Spiral outward through the WALL layer for an opportunity to carve a 3×3 room (all-WALL candidate region, with at least one `FLOOR` neighbor on the shared wall for the sealed door).
3. Carve the 3×3 interior as FLOOR. The shared wall tile stays WALL (as the "sealed door") and is tracked on the dungeon via a quest-specific attribute (`ariadne_shrine_door`, `athena_shrine_door`, `odin_shrine_door`).
4. Place the quest item on the interior center.

Quest items are typically `Artifact` instances made fully identified (`items.make_fully_known`: id level 5, blessing known) so they display their true name. The shared-wall sealed door becomes a real `DOOR` when the quest trigger fires (e.g., Bronze Bull dropped at the fountain for Ariadne, Eye of the Graeae at an altar for Athena, Broken Gram at Odin's Altar for Odin).

If the spiral can't find a candidate region within radius 7, the shrine silently fails and the quest item is force-placed on a walkable tile via `_force_place_quest_item`. Quest items guarantee placement — the fallback walks the whole dungeon left-to-right, top-to-bottom.

---

## 14. Dungeon object fields reference

Every attribute set by `generate_dungeon` or later passes. Mostly ignored by consumers that don't need the feature, but useful for understanding what the data model carries.

| Field                       | Type               | Set by                                             |
|-----------------------------|--------------------|----------------------------------------------------|
| `tiles`                     | list[list[int]]    | Generator (BSP / maze / boss)                       |
| `rooms`                     | list[Room]          | Generator                                          |
| `width`, `height`           | int, int            | Generator (80, 50 standard)                        |
| `level`                     | int                 | Generator                                          |
| `explored`                  | set[(x,y)]         | FOV refresh in main loop                            |
| `hidden_chambers`           | list[dict]         | `_place_hidden_chambers`                            |
| `traps`                     | dict[(x,y)] → trap | `spawn_items` (procedural); Gleipnir rooms (quest) |
| `special_rooms`             | dict[(cx,cy)] → str | `spawn_items` first/second roll                    |
| `vault`                     | dict or None       | `_try_place_vault`                                 |
| `dark_rooms`                | set[(cx,cy)]       | `_assign_dark_rooms`                               |
| `atmosphere_messages`       | list[str]          | `_build_atmosphere`                                 |
| `is_maze`                   | bool                | `_generate_maze_dungeon`                           |
| `phasing_walls`             | set[(x,y)]         | `_level_20_labyrinth`                               |
| `ariadne_shrine_door`       | (x,y) or None       | `_create_ariadne_shrine`                           |
| `ariadne_shrine_thread_pos` | (x,y) or None       | `_create_ariadne_shrine`                           |
| `athena_shrine_door`        | (x,y) or None       | `_create_athena_shrine`                            |
| `athena_shrine_aegis_pos`   | (x,y) or None       | `_create_athena_shrine`                            |
| `odin_altar_pos`            | (x,y) or None       | `_create_odin_shrine`                              |
| `odin_shrine_door`          | (x,y) or None       | `_create_odin_shrine`                              |
| `pits`                      | set[(x,y)]         | `_check_floor_trap` (pit trap), `_dig_pit` (shovel) |
| `dwarven_forge_pos`         | (x,y) or None       | `_create_dwarven_forge`                            |
| `vidar_altar_pos`           | (x,y) or None       | `_create_vidar_altar`                              |
| `_has_water`, `_has_lava`   | bool                | `_apply_terrain` → used by `_build_atmosphere`     |
| `bones_ghost_name`          | str                 | `spawn_ghost` (set during level entry)             |

---

## 15. Invariants (do not break)

1. **`_BOSS_LEVELS` is a single source.** `level_manager.py` imports it from `dungeon.py`. Never fork a copy.
2. **The "spawn_monsters skips the first room" idiom is load-bearing.** Both `_spawn_monster_den_extras` and `_populate_hidden_chambers` pass `[dummy, target_room]`. Updating one call site without the other breaks the invariant.
3. **Terrain passes must snapshot + BFS-verify.** Pre-v2.18, this didn't happen and runs could hang on an unreachable `STAIRS_DOWN`.
4. **Boss levels bypass terrain + dark-room passes.** The hand-crafted layouts are the gameplay; a procedural water pool across the Minotaur's labyrinth is a bug, not variety.
5. **`generate_dungeon`'s pass numbering is a contract.** Secret doors expect regular doors to already be placed (adjacency rules). Hidden chambers expect secret-door placement to already have run (no overlap with the random secret doors). Dark rooms expect `rooms[0]` to still be the start room.
6. **Bones consume on load.** Pre-v2.18 corrupt-file cleanup, a bad bones file could permanently occupy a `_MAX_BONES` slot. Current code catches `OSError`/`JSONDecodeError` and removes.
7. **Vault gold is capped at 2000.** The raw `rng.randint(level*5, level*15)` per tile is proportionally scaled down if the raw sum overshoots — never hand out a 6000-gold vault.

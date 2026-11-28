# UI — Rendering, Menus, HUD, Help, Welcome

**v2.23.0** (shipped 2026-10-04)

Covers everything the player sees after the dungeon tiles are blitted:
sidebar HUD, modal menus, quiz panel, combat HUD, help screen, kit /
discoveries / bestiary / lore dossier, cook / identify / drop menus,
and the welcome / name-entry flow.

**Sources:**
- `src/game_render.py` — `RenderMixin`, 6,890 LOC; every `_draw_*`
  method, the `_threshold_line` helper (short-form, parenthetical-free
  after v2.22.0), the `_cap` display helper, the
  `_identify_status_label` gates, the `_quiz_layout` /
  `_combat_hud_slots` / `_combat_hud_height` / `_fit_line` layout
  helpers, and the full help-screen System-Rules card
- `src/naming.py` — `proper_name` + `ProperNameAttr`; title-cases item
  and monster names at the source (v2.23.0, see §7.1)
- `src/ui.py` — `Sidebar`, `MessageLog`, left-rail / right-rail
  composition, effect chips, powers rows, in-sight rows
- `src/hud_context.py` — pure data helpers (`active_power_rows`,
  `visible_context_rows`, `hud_item_name`); the known-kind identify rule
- `src/game_menus.py` — `MenuMixin`, menu input handlers, `_open_cook_menu`,
  `_open_identify_menu`, `_open_power_menu`, `_activate_gold_offering`
- `src/cook_menu.py` — pure words and list window of the cook menu (§13)
- `src/game_input.py` — `InputMixin.handle_event` state dispatch and
  `_player_input` key routing
- `src/fantasy_ui.py` — `FP` palette, font loader, chrome primitives
  (`draw_panel`, `draw_header_bar`, `draw_choice_button`,
  `draw_filigree_bar`)
- `src/game_render.py` — `_ui_modal_panel` / `_ui_modal_body` / `_ui_header`,
  the modal frame (`src/panel.py` and `PanelBuilder` were removed 2026-10-04)
- `src/text_layout.py` — `wrap_lines`, `truncate_label`, `fit_columns`,
  plus `tab_strip_window` (Phase 2) for tab-strip overflow
- `src/welcome_screen.py` — title vortex, name entry, leaderboard,
  `SECRET_BUILDS` dict

---

## 1. Architecture at a glance

Three sublayers sit between the Game loop and pygame:

```
   handle_event (game_input)
          ↓
   state-dispatch (STATE_* string → *_input handler)
          ↓
   render() (main.Game) → RenderMixin._draw_<state>()
          ↓
   _ui_modal_panel / fantasy_ui chrome / text_layout helpers
          ↓
   pygame surface blits
```

Rendering is driven by `Game.render()` which inspects `Game.state` and
calls the matching `_draw_<state>` method on `RenderMixin`. Input
mirrors this: `game_input.handle_event` holds a long `elif` chain
keyed on the same `STATE_*` strings; each branch delegates to a
`_*_input` method. Menu-input handlers live on `MenuMixin`;
free-input, confirm dialogs, and non-menu overlays live on
`InputMixin`.

**One rule the mixin split enforces:** no `_draw_*` method on
`RenderMixin` reads or mutates game state beyond what MRO exposes.
Rendering is a projection of state; input and action are the setters.

---

## 2. Layout + viewport

`src/layout.py`:

- `WINDOW_W = 1600`, `WINDOW_H = 900` — default; resized via
  `WINDOWRESIZED`, piped through `Game.on_resize`.
- `SIDEBAR_W = 330` (right rail), `LEFT_SIDEBAR_W = 248` (left rail).
- `GAME_W = WINDOW_W - SIDEBAR_W` — the main play area width (left
  rail does NOT reduce `GAME_W`; it overlays the far-left slice).
- `VERSION = "2.22.0"` — read by welcome screen, debug overlay, and
  the save-meta files.

The composite screen has three regions:

1. **Left sidebar** (`ui.py::Sidebar._pane` with `edge="right"`) —
   character identity, vitals, attributes, derived, effects.
2. **Center play area + message log + quiz / menu overlays** —
   `GAME_W` wide. Message log pins to the bottom with
   `MessageLog.draw`.
3. **Right sidebar** (`Sidebar._pane` with `edge="left"`) — powers,
   in-sight (enemies + items on the current visible set).

Overlays (quiz, menus, help, lore) draw a 185-alpha black
`draw_overlay` first, then a midnight-blue gold-bordered panel via
`_ui_modal_panel` (which paints it with `draw_dark_panel`).

---

## 3. Theme — fantasy_ui.FP

Every color used in the renderer MUST come from `FP` (the "Fantasy
Palette"). Raw `(R,G,B)` literals outside `fantasy_ui.py` are an
audit finding — the catalog `tools/audit/deliverables/
beauty_screen_catalog.md` calls this "beauty-palette-bypass".

**Palette families:**

| Family | Members | Usage |
|---|---|---|
| Parchment | PARCHMENT, PARCHMENT_DARK, PARCHMENT_LIGHT, VELLUM | body backgrounds, warm text |
| Gold | GOLD, GOLD_BRIGHT, GOLD_DARK, GOLD_PALE | panel borders, headings, loot |
| Ink | INK, INK_FADED, INK_LIGHT | dark text when on parchment |
| Burgundy | BURGUNDY, BURGUNDY_MID, BURGUNDY_DARK, BLOOD | HP, danger, cursed-item accent |
| Midnight | MIDNIGHT, MIDNIGHT_MID, MIDNIGHT_LIGHT | panel background, modal fill |
| Arcane | ARCANE, ARCANE_BRIGHT, ARCANE_DIM, ARCANE_ACCENT | magic (wand, spell, scroll, identify) |
| Status | HP_RED, SP_GREEN/AMBER/RED, MP_BLUE, MP_BLUE_TEXT | resource bars + their text readouts |
| Passive | PASSIVE_FIRE, PASSIVE_MANIFEST, PASSIVE_WARD | sidebar effect chips for passives |
| Lore | LORE_GOLD_* (corpse), LORE_BLUE_* (item) | lore dossier screen palettes |

**Semantic aliases** (use these in draw code, not the raw values):

| Alias | Role |
|---|---|
| `PANEL_BG` | modal background |
| `PANEL_BORDER` | panel outer border |
| `HEADER_TEXT` | header bar text |
| `BODY_TEXT` | normal body text on midnight |
| `FADED_TEXT` | secondary / disabled |
| `ACCENT_TEXT` | accented label |
| `HINT_TEXT` / `HINT_TEXT_DIM` | footer hint |
| `DANGER_TEXT` / `DANGER_TEXT_LIGHT` | DANGER_TEXT_LIGHT is for dark bgs (menu rows, choice cards) |
| `SUCCESS_TEXT` | positive outcomes |
| `WARNING_TEXT` | warnings |
| `LOOT_TEXT` | gold / loot |
| `SLOT_EMPTY` | the "no item" filler (4.7:1 contrast on midnight) |

**Border conventions per modal:**

| Modal | Border |
|---|---|
| Generic | `FP.GOLD` |
| Wand / Spell / Scroll / Identify | `FP.ARCANE_BRIGHT` |
| Cook / Eat (success) | `FP.SUCCESS_TEXT` |
| Danger / Death | `FP.BLOOD` / `FP.BURGUNDY_MID` |
| Corpse lore | `FP.LORE_GOLD_BORDER` |
| Item lore | `FP.LORE_BLUE_BORDER` |

**Subject accent colors** — one source of truth, used by the quiz
panel border and the welcome screen domain ring:

```python
FP.SUBJECT = {
    'math':       ( 40, 210, 245),  'geography':  ( 40, 190,  75),
    'history':    (215, 170,   0),  'animal':     (210, 105,  20),
    'cooking':    (215,  35, 170),  'science':    ( 75,  90, 245),
    'philosophy': (195, 190, 215),  'grammar':    (210,  45,  45),
    'economics':  (150, 210,   0),  'theology':   (195, 162,  70),
    'trivia':     (255, 200, 100),  'ai':         (  0, 220, 120),
}
```

Adding a subject? Add it HERE and only here. The quiz-engine lookup
is `self._SUBJECT_COLOR.get(qe.subject, (160, 130, 255))` with a lavender fallback.

---

## 4. Fonts

`fantasy_ui.get_font(role, size, bold=False)`:

| Role | Font (TTF) | Use |
|---|---|---|
| `title` | Cinzel-Variable.ttf (bold) | welcome banner |
| `heading` | Cinzel-Variable.ttf | section headers |
| `body` | IMFellEnglish-Regular.ttf | normal body |
| `small` | IMFellEnglish-Regular.ttf (small) | hint, status, dense tables |
| `gothic` | UnifrakturMaguntia.ttf | reserved for ornate accents |
| `italic` | IMFellEnglish-Italic.ttf | mystic / lore flavor |

Falls back through a Windows-first serif chain (`garamond,palatino
linotype,palatino,georgia,...,serif,consolas`) when the bundled TTF
fails to load. Monospace fallback is Consolas-first.
`_font_cache` is a module-level dict keyed on `(role, size, bold)`.

**Rule:** instantiate fonts through `get_font`, never `pygame.font.Font`
directly, so the cache and fallback chain stay consistent.

---

## 5. Panel + text helpers

### 5.1 The modal frame: `_ui_modal_panel`

`src/panel.py` (`PanelBuilder`) was deleted on 2026-10-04 (commit
2314e250); live modals call `RenderMixin._ui_modal_panel(title, ...)`,
which draws the overlay, the panel (`draw_dark_panel`) and the header,
and returns the panel rect; `_ui_modal_body(panel)` gives the inner
draw area. The rest of this section is the historical PanelBuilder
contract, kept for the design record.

Every modal that follows the grimoire identity (header / tabs / body /
footer hint inside a midnight-blue gold-bordered panel) is built
through PanelBuilder. The audit at
`tools/audit/deliverables/beauty_screen_catalog.md` lists the ~10
screens that still hand-roll their chrome and silently drift.

**Size classes:** `SIZE_SM` 480px, `SIZE_MD` 760px, `SIZE_LG` 1000px,
`SIZE_XL` 1280px, `SIZE_FULL` viewport-minus-margin. Width is clamped
to the current viewport. Height is 75% of viewport by default, or an
explicit `max_height`.

**Order of operations:**

```python
p = PanelBuilder(screen, size=SIZE_LG, border_color=FP.GOLD)   # paints bg
p.set_title("YOUR PACK & WHAT LIES HERE")
p.set_tabs(["Weapons", "Armor", "Shields"], active=0)
p.set_footer_hint("Left/Right: tab   Up/Down: scroll   ESC: close")
rect = p.body_rect()                                            # inner draw area
# ... custom body draw inside `rect` ...
p.draw()                                                         # chrome on top
```

Background painting moved into `__init__` on 2026-05-18 to fix a bug
where calling `draw()` last would paint the 90%-opaque midnight panel
OVER the caller's body content ("DARK blue text in identify quiz /
Recall Lore" ghost text).

Chrome tokens: `PAD_TIGHT 4`, `PAD_NORMAL 8`, `PAD_LOOSE 16`,
`PAD_SECTION 24`. `HEADER_H 44`, `TAB_BAR_H 32`, `FOOTER_HINT_H 28`,
`SCROLLBAR_W 6`.

### 5.2 `text_layout` — three pure functions

| Function | Use for |
|---|---|
| `wrap_lines(text, max_width, font)` | CONTENT (prose, descriptions, hints). Never truncates. |
| `truncate_label(s, max_width, font, ellipsis='…')` | LABELS only (tab names, column headers, button text). |
| `fit_columns(columns, available_width)` | TABLES (kit panel, character sheet, equip menu). |

Rule: `wrap_lines` for content, `truncate_label` for chrome. Using
`truncate_label` on content loses information silently.

### 5.3 `fantasy_ui` chrome primitives

- `draw_panel` / `draw_dark_panel` — mid vs. midnight-blue panel fill,
  gold border, inner shadow.
- `draw_header_bar` — midnight strip + gold accent line + corner
  diamonds. The sidebar section headers reuse this helper (so the
  sidebar reads as a sibling of every modal).
- `draw_divider` — thin gold line.
- `draw_shadow_text`, `draw_glow_text` — the welcome banner uses
  these for the hum / vortex effect.
- `draw_choice_button` — the quiz choice card (any width: a quarter
  of the row for maths, the panel's width in a column) with the
  `[N] text` layout; `correct=True` turns green, `incorrect=True`
  turns red.
- `draw_filigree_bar`, `draw_rune_circle`, `draw_candle_glow` —
  welcome screen flourishes.
- (`draw_menu` and `draw_tab_bar` were removed 2026-10-04.) Menus go
  through `_draw_decision_menu` or `_draw_fast_picker` on `RenderMixin`,
  and tab strips through `_draw_action_tabs`.

---

## 6. Sidebar (`ui.py::Sidebar`)

The left rail renders five sections top-to-bottom. The right rail
renders two. All headers use `fantasy_ui.draw_header_bar` so the
sidebar matches modal typography.

### 6.1 Left rail — CHARACTER / VITALS / ATTRIBUTES / DERIVED / EFFECTS

**CHARACTER** (`_identity`): player name (gold pale, truncated to
width), then `Floor N   Turn N` in faded text.

**VITALS** (`_vitals`): HP / MP / SP bars via `_bar`. SP color
transitions `SP_GREEN > SP_AMBER > SP_RED` at 50% / 25% ratios.
Under the bars, the Meals line (`hud_context.cooking_hp_line`): this floor's
cooked max HP against `Player.PER_FLOOR_HP_CAP` ("Meals: +2/5 Max HP"), gold
while open, green when full. (The "go deeper for HP" state at a lifetime cap is gone: there is
no cap across floors since 2026-11-16.)
Max HP grows only by cooking, and nothing on screen said so (2026-10-23).

**ATTRIBUTES** (`_attributes`): STR / CON / DEX / INT / WIS / PER in a
2-column × 3-row grid (col 1 = STR / CON / DEX, col 2 = INT / WIS /
PER). Values are right-aligned inside each cell so 3-digit stats stay
on their own side of the midpoint. Value color: `GOLD_BRIGHT` > 12,
`BODY_TEXT` 10-12, `DANGER_TEXT` below 10.

**DERIVED** (`_derived`): 2-column grid of 4 metrics —
`AC`, `Sight`, `Clock`, `Spells` — then one full-width line
`Dodge 12%   Speed 11.2` (`_nimble`: `Player.dodge_chance` and
`Player.get_speed`, gold over 10 and red under it; the defence model,
2026-11-16: a speed like 10.5 did not fit a half-width cell at 3440x1440),
then one full-width purse line
`1,234 gold, 7.7 lb` (`_purse`; coins weigh 160 to the pound, 2026-10-18,
[economy §11](economy.md)), then one full-width line
`Carrying 43 / 100` (`_carrying`; worn gear + pack + purse, `ui.carry_state`):
green, `WARNING_TEXT` with "Light" beside it above half the limit and
"Heavy" above 70%, `DANGER_TEXT` with "Burdened" above 90% and
"Overloaded" past it (`ui.carry_state`, `ui.carry_color`; the four tiers of
2026-11-16). Light / Heavy / Burdened / Overloaded is also
the first chip under EFFECTS (2026-10-16 carry rebalance,
`_genart/ui/WEIGHT_PLAN.md`). The old `Depth` row
was removed in v2.22.0 — the CHARACTER identity section's `Floor N`
is the sole dungeon-level readout.

> **Audit finding (SYSTEMS_AUDIT §8 P1):** the Timer line reads
> `player.get_quiz_timer('math')`, which is correct. But the earlier
> `Picks N` row (removed in this version) and the Character Sheet's
> `economics timer` line (fixed in this version) used to lie. If you
> add a new metric here, verify its data source is live — the sidebar
> renders every frame.

**EFFECTS** (`_effects`): 2-column grid of 8 chip cells (max). Each
chip is a thin color stripe + bold label. Chip label format:
`"<name> <duration>"` or compact initial 5 letters when the full form
doesn't fit (`Poisoned → Pois`, `Paralyzed → Para`, etc.). Overflow
shows **`+N more`** at the bottom (mirroring the POWERS overflow
hint).

Passive effects added as chips before status effects: Fire Protect
(`charmander_stuffie`), Manifest (`dreamspun_sketchbook`), Death Ward
(`rands_heart` amulet). Palette: `FP.PASSIVE_FIRE`,
`FP.PASSIVE_MANIFEST`, `FP.PASSIVE_WARD`.

### 6.2 Right rail — POWERS / IN SIGHT

**POWERS** (`_powers`): rows built by `hud_context.active_power_rows`
(see §7). Each row shows a label + status badge (`ready`, `Nt`
cooldown, `N uses`). Max 8 rows + `+N more` overflow.

**IN SIGHT** (`_in_sight`): two subsections, `Enemies` and `Items`.
Rows built by `hud_context.visible_context_rows`. Each row shows a
name + distance (`"here"` or `"Nt"`) with color graded by
`spawn_fit_color(dungeon_level, peak_floor, spread, kind=...)` — red
means out-of-depth-dangerous (monster) or stale (item), green means
good fit. Max 6 enemies, 6 items. A creature whose harvest gives a part
a hunted dish still needs, and such a part lying in view, are gold
instead (`hud_context.HUNT`, the cook menu's H: docs/systems/food_system.md §7).

Clipping guard: `if ay + 21 > bottom: break` — rows after the panel
bottom are dropped silently. (Audit note SYSTEMS_AUDIT §8 P5 flagged
this previously for EFFECTS without the overflow hint; now EFFECTS
has `+N more`, but IN SIGHT still clips silently. Add a hint if
monster count on a floor becomes routinely high.)

---

## 7. HUD data helpers (`hud_context.py`)

Pure functions, no pygame. Drawing stays boring; filtering stays
testable.

### 7.1 `hud_item_name(player, item, include_count=False)` — one identification knows every copy

The HUD + sidebar + menu rows all go through this helper. Since
2026-10-18 knowing an item's KIND fully identifies every copy, blessing
and enchantment included (`hud_context.copy_fully_known` →
`items.is_fully_known`):

```
copy identified OR kind known → true name, "Blessed"/"Cursed" prefix
neither                       → item.unidentified_name (appearance),
                                "Cursed" only once an altar or a worn
                                curse has shown it
```

Names are always title case (v2.23.0): `item.name` and
`item.unidentified_name` are `naming.ProperNameAttr` descriptors, so
`"ring of magic resist"` reads back as `"Ring of Magic Resist"` on
every screen and log line, including items loaded from older saves.
The old `TYPE known + BUC unknown` branch ("Potion of Healing (Curse
Unknown)") was removed on 2026-10-18: Brandon found identifying every
copy of a kind he already knew too annoying in play.

BUC prefix is a capitalised word (`Blessed` / `Cursed`; braces until
2026-10-16); only rendered when the blessing is known. Count suffix
(`x3`) added if `include_count` and count > 1.

### 7.2 `active_power_rows(player, secret_build, heavenly_host_active)`

Builds the POWERS list in a fixed order:

1. Prayer (always), with `prayer_cooldown`
2. Recall Lore (always), with `recall_lore_cooldown`
3. Hack Reality (conditional on unlocked)
4. Every unlocked quirk-power in `_ACTIVE_POWER_DEFS`
5. Charmander Fire Breath, Dreamspun Manifest, Gleipnir Bind
   Odinkiller, Michael Heavenly Host (inventory-conditional)
6. Elder Blood: Blink / Charge / Scream (secret-build conditional)
7. Every entry in `player.hero_specials` with its cooldown
8. Seven-League Step + Gilgamesh's Bribe (armor-slot conditional,
   once per floor)
9. Charged accessories (Lyre of Orpheus, Hand of Glory, etc.)

Each row is a `PowerRow(label, status, state)` with `state ∈ {ready,
cooldown, uses}`. The sidebar renders color by state (`SUCCESS_TEXT`,
`WARNING_TEXT`, `MP_BLUE_TEXT` respectively).

> **Gleipnir Bind Odinkiller** currently has no cooldown — the row
> always reads "ready". TODO comment in-code says: if a cooldown is
> ever added, thread it through `cooldowns.get("bind_odinkiller", 0)`.

### 7.3 `visible_context_rows(player, monsters, items, visible, dl)`

Filters to things in the player's visible-tile set, sorts by Manhattan
distance, caps at `max_monsters` / `max_items`. Items use
`hud_item_name` so the appearance / known-kind rule applies.

### 7.4 `spawn_fit_score / spawn_fit_color`

Returns -1..1 using `(peak_floor - dungeon_level) / max(4, spread)`.
Items: positive is good (above-depth loot). Monsters: positive is
good (stale weak enemies). Negative mixes with `NEUTRAL → RED`;
positive mixes with `NEUTRAL → GREEN`. The gradient makes it visible
at a glance whether an enemy or an item is "out of your weight class
(red)" or "comfortable (green)".

---

## 8. Message log (`ui.py::MessageLog`)

- `MAX = 60` entries kept in memory.
- `add(text, msg_type='info')` where `msg_type ∈ {info, success,
  warning, danger, loot}` — maps to `_MSG_COLORS`.
- `draw(screen, x, y, w, h)` word-wraps every entry via `_wrap` to
  fit `text_w = w - 16`, then renders bottom-up. Older lines fade by
  `max(0.35, 1.0 - age * 0.09)`.
- No overflow indicator — history before the top of the pane is
  implicit scrollback. Full message review on death is a separate
  state (`STATE_REVIEW_MISSED`).

**Message style:** terse, present-tense, player-perspective. Avoid
system jargon ("mastery", "chain break", "quality N") — see the
system-change-sweep rule in [conventions.md](conventions.md).

---

## 9. State → draw method → input handler table

Full dispatch map. Column 3 is the file that owns input for that
state; column 4 is the `_draw_<state>` method.

| State | Trigger | Input handler | Draw method |
|---|---|---|---|
| `STATE_PLAYER` | default | `game_input._player_input` | main render |
| `STATE_QUIZ` | quiz starts | `_quiz_input` | `game_render._draw_quiz` |
| `STATE_QUIZ_CONTEXT` | `C` during a quiz whose question has a context card | `_quiz_context_input` | `_draw_quiz_context_modal` (both readers paint through `_draw_card_reader`) |
| `STATE_TOPIC_CARD` | `C` on a missed question (`STATE_STUDY`, `STATE_REVIEW_MISSED`); returns to the state that opened it | `_topic_card_input` | `_draw_topic_card_modal` (card text and title from `src/topic_cards.py`) |
| `STATE_EQUIP_MENU` | `E` | `_equip_menu_input` | `_draw_equip_menu` |
| `STATE_KIT` | `K` | `_kit_input` | `_draw_kit_panel` → `_draw_kit_browser`; tabs Weapons / Armor / Off Hand (shields, standards and lights: a light shows its sight and burn under Powers) / Accessories / Consumables / Valuables (treasure: kind, count, weight as the shop gives it, worth exact once a trader has valued the kind, else its order of magnitude; `treasure.worth_short`, `_kit_detail_lines_for_treasure`) / Spells |
| `STATE_DISCOVERIES` | `J` | `_discoveries_input` | `_draw_discoveries_panel` |
| `STATE_WAND_MENU` | `Z` | `_wand_menu_input` | `_draw_wand_menu` |
| `STATE_SCROLL_MENU` | `R` | `_scroll_menu_input` | `_draw_scroll_menu` |
| `STATE_IDENTIFY_MENU` | `I` | `_identify_menu_input` | `_draw_identify_menu` |
| `STATE_COOK_MENU` | `C` | `_cook_menu_input` | `_draw_cook_menu` |
| `STATE_EAT_MENU` | `U` | `_eat_menu_input` | `_draw_eat_menu` |
| `STATE_QUAFF_MENU` | `Q` | `_quaff_menu_input` | `_draw_quaff_menu` |
| `STATE_THROW_MENU` | `T` | `_throw_menu_input` | `_draw_throw_menu` |
| `STATE_SPELL_MENU` | `M` | `_spell_menu_input` | `_draw_spell_menu` (a detail its row cuts is said whole in the note above the rows when selected) |
| `STATE_POWER_MENU` | `V` | `_power_menu_input` | `_draw_power_menu` |
| `STATE_MANIFEST_MENU` | `V`, Manifest (the Dreamspun Sketchbook) | `_manifest_input` | `_draw_manifest_menu` (both on `ManifestMixin`, `src/game_manifest.py`; §13b) |
| `STATE_DROP_MENU` | `D` | `_drop_menu_input` | `_draw_drop_menu` |
| `STATE_DROP_GOLD_INPUT` | drop gold | `_drop_gold_input` | `_draw_drop_gold_input` |
| `STATE_DROP_QTY_INPUT` | drop stack | `_drop_qty_input` | `_draw_drop_qty_input` |
| `STATE_HELP` | `?` | `_help_input` (Tab / Right: next page, Left: back; Up / Down / PgUp / PgDn / Home / End scroll a prose page) | `_draw_help_screen`: page 1 the command reference; pages 2 and 3 the prose pages of `RenderMixin.HELP_PAGES` (`_draw_help_text_page`): How Quizzes Work (`data/ui/how_quizzes_work.json`) and Gear and Load (`data/ui/gear_and_load.json`) |
| `STATE_LORE` | lore trigger | `_lore_input` | `_draw_lore_dossier_screen` |
| `STATE_HINT` | Recall Lore | any-key dismiss | `_draw_hint_screen` |
| `STATE_EXAMINE` | `X` | `_examine_menu_input` | `_draw_examine_menu` |
| `STATE_ENCYCLOPEDIA` | `B` | `_encyclopedia_input` | `_draw_encyclopedia_browser`; in the Bestiary, Tab switches Kinds / Families (`Game._bestiary_view`; family pages from `_family_page_lines`, a kind not yet identified shows a short page: `_bestiary_short_lines`); categories a-m (Bestiary ... Treasure, **Wonders**: the six Soul Spheres once their kind is known and the Draught of Mimir's Well once held, with art and lore, `Game._wonder_entries` / `_encyclopedia_wonder_lines`; and the **Lore Codex** (m): every topic a quiz has asked from, its card as the article, read or not, from `Player.topics_met` / `topics_read` via `topic_cards.codex_entries`; Enter marks a card read). Esc steps back: article, list, categories, play (an O-opened Bestiary page goes straight back to play) |
| `STATE_HACK_REALITY` | hack unlock | any-key | `_draw_hack_reality_screen` |
| `STATE_XYZZY_INPUT` / `_CONFIRM` | backquote | `_xyzzy_input` / `_xyzzy_confirm_input` | `_draw_xyzzy_input` / `_draw_xyzzy_confirm` |
| `STATE_QUIRKS` | `W` | `_quirks_input` | `_draw_quirks_screen` |
| `STATE_CHARACTER_SHEET` | `@` | `_character_sheet_input` | `_draw_character_sheet` → `_draw_character_pack_sheet` |
| `STATE_NPC_ENCOUNTER` | NPC trigger | `_npc_encounter_input` | `_draw_npc_encounter` (the figure's map art beside the scene and result pages, `lore_art.plate`; choices keep the full width; the scene and result shrink, then scroll on Up/Down, `_npc_draw_story`) |
| `STATE_COW_ENCOUNTER` | cow spawn | `_cow_encounter_input` | `_draw_cow_encounter` |
| `STATE_MOOBLE` | bump the Mooble (`mooble_encounter.py`) | `_mooble_input` | `_draw_mooble_encounter` (on `MoobleMixin`; his story and results shrink, then scroll on Up/Down, `_ui_set_piece_page`, as the Emberpup's and the Bococho's do) |
| `STATE_MOOBLE_DANCE` | his Practise / Dance-off; his Dance of the Dark (Shift+P, S); the Stray Kids' dance-off (its card, practice, the eight rounds: owner `stray_kids`) | `_mooble_dance_key` (arrows, numpad; Space starts; Esc stops a practice only); the Stray Kids' keys `_sk_dance_key` (D: the dance-off; Esc: Not Yet) | `_draw_mooble_dance` (on `MoobleDanceMixin`; ticked each frame by `Game.update`) |
| `STATE_JUDGMENT` | L99 altar | `_judgment_input` | `_draw_judgment` |
| `STATE_STUDY` | `;` | `_study_input` | `_draw_study_journal` |
| `STATE_MYSTERY_APPROACH` | mystery altar | `_mystery_approach_input` | `_draw_mystery_approach` |
| `STATE_INTERCESSION_PROMPT` | `Shift+\` | `_intercession_prompt_input` | `_draw_intercession_prompt` |
| `STATE_ASK` | Keep dressing?, attune again?, put a kit on (`game_dressing._ask`) | `_ask_input` (the option keys, Enter = the first, Esc) | `_draw_ask_prompt` (`_kit_option_card`, light overlay) |
| `STATE_LOADOUTS` | `Shift+E` | `_loadouts_input` (1-3, Enter, S save, N rename) | `_draw_loadouts` |
| `STATE_SHOP` | `Y` | `_shop_input` -> `_trader_input` | `_draw_shop` (model: `_trader_menu`) |
| `STATE_PET_MENU` | `Shift+P` | `_pet_menu_input` | `_draw_pet_menu` |
| `STATE_PET_FEED` / `_HEAL` / `_SPECIALS` | pet sub-menu | `_pet_*_input` | `_draw_pet_feed_submenu` etc. |
| `STATE_PET_NAME_INPUT` | hatch | `_pet_name_input` | `_draw_pet_name_popup` |
| `STATE_TARGET` | `A`/`F`/`O`/throw/wand/spell | `_target_input` | `_draw_targeting` / `_melee_targeting` / `_throw_targeting` / `_ranged_targeting` |
| `STATE_QA_WARP_INPUT` | Titivillus `W` | `_qa_warp_input_handler` | `_draw_qa_warp_popup` |
| `STATE_STORY_POPUP` | narrative | any-key, but Up / Down scroll a page too long to fit (`_story_scroll_key`) | `_draw_story_popup` (shrink, then scroll: `_ui_story_page`) |
| `STATE_CONFIRM_EXIT` | ESC on player | `_confirm_exit_input` | `_draw_confirm_exit` |
| `STATE_EXIT_QUEST` | has Stone + stairs<1 | `_exit_quest_input` | `_draw_exit_quest` |
| `STATE_ABANDON_QUEST` | no Stone + stairs<1 | `_abandon_quest_input` | `_draw_abandon_quest` |
| `STATE_CHICKEN` | McFly | `_chicken_input` | `_draw_chicken` |
| `STATE_VICTORY` | has Stone + L0 | hard exit | `_draw_victory_screen` |
| `STATE_DEAD` | HP ≤ 0 | `R` → review | `_draw_death_screen` |
| `STATE_REVIEW_MISSED` | post-death `R` | arrow nav; `C` opens the question's whole card | `_draw_review_missed` |

**Global keys that override state dispatch:**

| Key | Effect | File |
|---|---|---|
| `F11` | toggle fullscreen | `handle_event` |
| `F2` | toggle debug overlay | `handle_event` |
| `ESC` | state-dependent dismiss (see table in `handle_event` L88-174) | `handle_event` |
| `Shift+I` | immortal toggle (QA only, `qa_tools` build) | `handle_event` |
| `Shift+W` | floor warp (QA only, `qa_tools` build) | `handle_event` |
| `Shift+M` | the lowest unmastered philosophy tier one question short (QA only) | `handle_event` |
| `Shift+U` | an Unusual Soul Sphere in the pack, to throw for Dad and his song (QA only; `game_songs._qa_unusual_sphere`) | `handle_event` |
| `Shift+N` | the math streak one right answer short of Math is Cool; once earned, its cooldown ready again (QA only; `game_songs._qa_math_is_cool`) | `handle_event` |
| `Shift+K` | the Stray Kids idol beside the hero; again: the photo in the pack; on the Zombie Stage with the band standing: the dance-off at once (QA only) | `handle_event` |
| `Shift+L` | A light into the off hand, or away and the shield back on, one turn (`game_lights._swap_light`) | `handle_event` |
| `Shift+Q` | Old Nickel (the Bloomleaf Cloak's wearer) set down near the hero; again, the cloak into the pack (QA only) | `handle_event` |
| `Shift+D` | the Mooble in a cave beside this room and the hero beside him, a Starnut and a Starnut Tart in the pack; again, another tart and no wait before the next dance (QA only; `mooble_encounter._qa_mooble`) | `handle_event` |
| `Shift+G` | Gilt Varro's racing camp set up in the hero's room (this floor becomes the camp's), with two Sunroots; again, her trust and two more Sunroots; once more, she joins at once, the race skipped, to try riding (QA only; `bococho_encounter._qa_bococho`) | `handle_event` |
| `Shift+R` | ride the Bococho, or climb down (`game_riding._toggle_ride`; on the help screen's key map) | `handle_event` |
| `Shift+V` | the Dreamspun Sketchbook into the pack, every kind it can draw up to `min_level` max(10, floor + 5) studied, Manifest ready (QA only; `game_manifest._qa_manifest`; lowercase `v` is the powers menu) | `handle_event` |
| `Shift+T` | every coating and flask, the earplugs, the cold-iron charm, a mirror shield and a greatsword into the pack (QA only; `game_arsenal._qa_arsenal_sampler`) | `handle_event` |
| `Shift+B` | every MONSTERS AND MAGIC spell learned, two of each new scroll, potion and oil, the two wands and the Sceptre of Agamemnon into the pack, MP full (QA only; `game_wards._qa_magic_sampler`) | `handle_event` |
| `Shift+S` | Press or Guard: the next stance, one turn (`game_arsenal._cycle_stance`) | `handle_event` |
| `Shift+C` | coat the weapon in your hand from the pack (`game_arsenal._open_coat_menu`) | `handle_event` |
| `TAB` | cycle zoom `full → medium → close → full` | `_player_input` |

Shifted letters on the map (`Shift+E`, `Shift+S`, `Shift+C`, `Shift+P` and
the QA keys) are read from `event.unicode` through
`game_input._command_char`: with Caps Lock on, Shift alone decides a
letter's case, so a plain `e` is still the equip menu and `s` still swaps
(bug bash 2026-11-13, WB-A01: Caps Lock had turned them into the Loadouts,
a stance, the coat picker and the pet menu).

ESC behavior is critical: it dismisses almost every modal cleanly,
with special handling for `STATE_QUIZ` (end as chain-0 failure),
`STATE_TARGET` (refund MP for pending spell), `STATE_NPC_ENCOUNTER`
(call `_close_npc_encounter(resolved=False)` so NPC stays reachable),
`STATE_PLAYER` (open confirm-exit), `STATE_REVIEW_MISSED` (back to
`STATE_DEAD`), `STATE_PET_FEED/HEAL/SPECIALS` (back to pet menu).

**Spurious QUIT guard:** `handle_event` for `pygame.QUIT` logs the
event, routes to `STATE_CONFIRM_EXIT` unless `_quit_confirmed` is
set — defends against OS sleep / RDP / focus-loss events closing the
run silently.

---

## 10. Key dispatch (`_player_input`)

The main input routing lives in `game_input.InputMixin._player_input`.
Returns early on `sleeping` / `paralyzed` (turn passes).

| Key | Action |
|---|---|
| `.` | wait / meditate (+1 MP every 8 waits with no monster beside you, up to the floor's quiet: half of max MP, more with Intelligence, `floor_curve.meditation_share`) |
| `g` / `,` | pickup |
| `e` | equip menu (`Shift+E`: the Loadouts, three saved kits) |
| `s` | swap the weapon in the hand with the one At Your Back, one turn (`game_dressing._swap_weapons`) |
| `r` | scroll menu |
| `z` | wand menu |
| `u` | eat menu |
| `q` | quaff menu |
| `m` | spell menu |
| `i` | identify menu |
| `h` | harvest |
| `c` | cook menu |
| `p` | disarm trap, then lockpick |
| `a` | melee targeting |
| `f` | fire ranged weapon |
| `t` | throw menu |
| `\` | pray (plain) / `Shift+\` divine intercession |
| `n` | recall lore |
| `?` / `/` | help |
| `x` | examine known items |
| `b` | encyclopedia (`h` there opens the Journal) |
| `d` | drop menu (altar / fountain / grave interact special-case) |
| `y` | trader's shop: Buy, Sell, Services (game_traders.py) |
| `v` | active powers menu |
| `` ` `` | xyzzy input |
| `w` | quirks progress |
| `o` | observe cursor; Enter on a creature the hero has IDENTIFIED (studied, opened by the Book of Thoth or Omnisight, or its monster family at tier 1 or more: `family_lore.has_page`) opens its Bestiary page (`Game._open_bestiary_page`) and the look line names its family; Esc returns to play. A kind only seen gets the plain look plus "You don't know this creature yet. Study its corpse."; an unseen invisible or disguised creature gets the plain look (unless the hero's own family technique senses it: `unseen.senses`) |
| `k` | kit: compare, then act on the selected item (E/R/A/D/I/X, see §22) |
| `j` | discoveries |
| `;` | Missed Questions (review this run's missed questions) |
| `TAB` | cycle zoom |
| Arrows | move / attack |

Arrows: `_MOVE_KEYS` maps `K_UP/DOWN/LEFT/RIGHT` to deltas; movement
routes through `_do_move`. (`A`/`F`/`T` open targeting cursors;
targeting arrows are a separate `_TARGET_MOVE_KEYS` constant on Game,
not here.)

---

## 11. Quiz panel (`_draw_quiz` L1937+)

**Modal geometry:** 1060px wide max, centered. Chrome: header
(42px; taller in chain modes so the `font_lg` counter always fits) →
tier pips + timer bar (28px) → question (variable) → 2×2 choice-card
grid → combat strip (chain-mode combat only; height from
`_combat_hud_height()`) → key-hint row (36px) at the very bottom.

**Layout driver (v2.22.0 Phase 2):** all geometry comes from
`_quiz_layout(qe, viewport_w, viewport_h)` — see §12b.1. It picks a
font tier (base 26/20 → shrunk 22/17 → smallest 18/14; combat leads
with an extra, larger tier), falls back to scrolling the question +
choices block when even the smallest tier still overflows the
viewport, and returns pre-sized rects so `_draw_quiz` is a straight
blit pass. PgUp/PgDn and `[`/`]` scroll the content via
`game_input._quiz_input` writing to `qe._quiz_scroll_offset`.

**Title.** Combat quizzes use the short fixed titles
`MELEE ATTACK  --  MATH` and `RANGED ATTACK  --  MATH` (v2.23.0); the
target and weapon are named in the combat strip, not the header.

**Header right-side:**
- CHAIN modes render the counter as `x{N}` in `font_lg`, in a
  fixed-width slot at the right edge (sized for `x999`). The rank name
  from `_chain_rank` (`Solid` … `Mythic`) is a bordered badge in its
  own fixed slot just left of the counter (sized for the widest rank
  name); below chain 3 there is no badge. Neither slot reflows as the
  chain climbs — only the digits and the colour change (success green
  below chain 3, rank colour from 3).
- THRESHOLD / ESCALATOR_THRESHOLD modes that need more than one
  correct answer render `{correct_count} / {required}` in `font_md`.
- One-question quizzes (identify, harvest, cook, lockpick, …) render
  **no counter** — "0 / 1" tells the player nothing.
- There is no `(any wrong = fail)` subtitle. v2.22.0 made the header
  the sole location of that warning; the 2026-10-04 playtest
  (v2.23.0) removed it there too. Zero-tolerance is unchanged.
- Header `right_reserve` is sized to whatever is drawn on the right
  (0 when nothing is) so the quiz title never overlaps.

**Tier pips:** 5 small circles left of the timer bar — filled at
`i < qe.tier`, hollow otherwise. Shows escalator-mode progression.

**Timer bar:** rendered only when `qe.timed = True`. Non-math quizzes
drop the bar entirely. Color gates: green > 55%, amber > 28%, red
below. Tick marks every 20%. The seconds label has its own slot to
the right of the bar (sized for `000s`) and takes the bar's colour; it
is no longer painted over the bar's fill.

**Question text:** left-aligned and flush to the top of its block,
except in combat, where the sum is centred in a fixed two-line band
and leads with `get_font('body', 34, bold=True)`.

**Choice cards:** ONE line in the order of the number keys, via
`draw_choice_button` (2026-11-27 play-test: the old 2×2 grid folded the
key row 1-4 into a square and players lost the order). Maths stands in
one row, left to right like the keys; every other subject in one
column, 1 to 4 from the top, so an answer has the panel's whole width
(about 75 characters a line; a quarter card holds about 12). The rule
goes by subject (`_quiz_layout`'s `as_row`); a maths answer too wide for
its quarter falls back to the column. A fifth (Hallucinating) card
extends the line; a Blinded hero's arrows step the light one card
(`quiz_sight.move_light`). Each card has a
`[N]` key badge and wrapped text. Case-EXACT comparison for correct
match (not `.lower()`) — pre-2026-06-01 the lowered comparison would
mark all four grammar-capitalization choices green. In the RESULT
phase: correct = green border, player's wrong pick = red border.
These cards are the only result feedback — the `CORRECT!` / `WRONG!`
banner that used to fill the status row was removed in v2.23.0.

**Key-hint row** (`status_rect`):
- Non-combat, ASKING phase: `Press  1  2  3  4  to answer` in
  HINT_TEXT, centred; `[C] context` bottom-right when the current
  question has a context card.
- Combat: four fixed slots across the row — `1-4  Answer`,
  `SPACE  Strike Now` (`SPACE  Cancel` at chain 0), `C  Context`
  (only when a card exists), `ESC  Abort`. Each hint is fitted to its
  slot with `_fit_line`, so the hints never move or collide.

**Combat strip** (`_draw_combat_hud(rect, accent)` L2451, when chain +
combat target): two fixed cells from `_combat_hud_slots` — see §12b.2
and [combat.md §UI — combat HUD](combat.md#ui--combat-hud-inside-the-quiz-modal).
- **Target:** `TARGET` caption, monster name (shrinks, then wraps to
  two lines), HP bar + `{hp}/{max} HP`, status-effect tags (shrink,
  then `+N`).
- **Strike Now:** `STRIKE NOW` caption with the weapon name
  right-aligned, the big live `{dmg} Damage` (from
  `combat.strike_preview`, the blow's own calculation, so it is what
  the blow deals), `x{mult} Multiplier`,
  and the damage-type tag, for a kind the hero knows only (`combat.affinity_known`; an unknown kind's
  number is the plain blow and its tag the plain types: winning-build plan 3.1) (`Weakness: <types>` dm ≥ 1.5,
  `Resisted: <types>` dm ≤ 0.5, else the type names). The ranged
  variant uses `player.ranged_weapon`, chosen by the
  `_combat_is_ranged` flag.

**Context modal** (`_draw_quiz_context_modal` L2286,
`STATE_QUIZ_CONTEXT`): opened with `C`; a timed (math) clock stops
while it is open, once per question. A second open on the same question
leaves the clock running, and the card says so in its first line
(`_quiz_context_clock_note`). Long cards scroll — Up/Down one step, PgUp/PgDn eight,
Home/End to either end — through `self._quiz_context_scroll`, which
resets to 0 on open and is clamped in the draw pass. Footer:
`Up/Down: scroll   PgUp/PgDn: jump   C / ESC: close`. Math has cards
as of v2.23.0 (one method card per skill class). Design:
[`docs/design/context_blurb_system.md`](../design/context_blurb_system.md).

After a combat quiz closes, the `strike_finisher` effect plays over
the map — see [combat.md §Strike finisher](combat.md#strike-finisher-v2230).

---

## 12. Threshold copy — the sites that use `_threshold_line`

`game_render._threshold_line(label, n)` at line 54 is the single
source of truth for threshold-line copy. Format (since v2.22.0):
`"{label}: {n} correct"`.

**Why just the short form?** v2.18 unified 12 hand-rolled threshold
strings behind this helper and added `(any wrong = fail)` to every
one. Phase 1 of v2.22.0 (2026-10-03) pulled the parenthetical back
out of the helper: it was duplicated across 12+ inspector / kit /
lore / dossier sites. For one version the quiz-modal header kept the
warning as a red subtitle under the counter; the 2026-10-04 playtest
(v2.23.0) removed that as well.

So the warning is now printed **nowhere**. The zero-tolerance rule is
unchanged (see [conventions §1](conventions.md)) — it is learned by
play rather than restated on every card and every quiz.

**Call sites (all short form):**

| Line | Context | Call |
|---|---|---|
| 5813 | `_lore_item_mechanic_lines` Armor | `_threshold_line("Equip", item.equip_threshold)` |
| 5827 | `_lore_item_mechanic_lines` Shield | `_threshold_line("Equip", item.equip_threshold)` |
| 5850 | `_lore_item_mechanic_lines` Accessory | `_threshold_line("Equip", item.equip_threshold)` |
| 5860 | `_lore_item_mechanic_lines` Wand | `_threshold_line("Science", item.quiz_threshold)` |
| 5869 | `_lore_item_mechanic_lines` Scroll | `_threshold_line("Grammar", item.quiz_threshold)` |
| 5879 | `_lore_item_mechanic_lines` Spellbook | `_threshold_line("Grammar", item.quiz_threshold)` |

The other six sites this table used to list sat in the legacy body of
`_draw_lore_dossier_screen`, below an early return. That dead code was
deleted after v2.23.0 (`43f9aee`), leaving these six live callers.

**Rules (post-v2.23.0):**

1. If you add a new threshold-displaying item class or a new item
   card, call `_threshold_line` — never `f"Equip: {n} correct"`
   hand-rolled.
2. Do **not** re-add `(any wrong = fail)` to the helper, to any
   caller, or to the quiz modal. It was removed from all three on
   purpose.
3. Subject labels: use the subject the quiz actually uses —
   `Science` for wands, `Grammar` for scrolls / spellbooks, `Equip`
   for armor / shield / accessory (which doesn't fire a
   subject-specific quiz).

---

## 12b. Phase 2 layout helpers (v2.22.0)

Four pure(-ish) helpers landed with Phase 2 to pre-compute geometry
so draw code stops hard-coding rects and tests can assert overlap /
truncation without rendering.

### 12b.1 `game_render._quiz_layout(qe, viewport_w, viewport_h)`

Pre-computes the quiz modal layout and returns a dict carrying every
rect / font / scroll flag `_draw_quiz` needs. The strategy is
**shrink-then-scroll**:

| Tier | Question font | Choice font | When used |
|---|---|---|---|
| 0 | `body` 26 (`font_md`) | `body` 20 (`font_sm`) | Content fits viewport at base size |
| 1 | `body` 22 | `body` 17 | Base overflows; one step down fits |
| 2 | `body` 18 | `body` 14 | Still over; smallest sizes + scrolling kicks in |

**Combat lead tier (v2.23.0).** When `is_combat`, one more tier is
inserted ahead of tier 0: `get_font('body', 34, bold=True)` for the
sum and `font_md` for the answers. A sum and its answers are a handful
of characters, so they get the big size; the normal ladder still
follows if a long word problem needs it. Combat also reserves a
fixed-height question band (two lines) so the answer cards sit at the
same y for one-line and two-line sums.

If tier 2 is still over-tall, the panel height is clamped to the
viewport (minus 20 px margins), the header / timer / combat strip /
key-hint row stay pinned, and ONLY the question + 2×2 choice-card
block scrolls. The pinned tail is stacked under the scroll area:
combat strip (combat only), then the key-hint row. The function stores `qe._quiz_scroll_offset` (clamped) on
the engine; input handlers mutate the same attribute.

**Return keys:** `panel_rect`, `header_rect`, `timer_rect`,
`question_rect`, `choice_rects` (list[Rect] of 4), `status_rect`,
`combat_rect` (`None` outside combat), `scroll_rect`, `q_lines`, `q_line_h`, `c_wrapped`, `c_line_h`,
`ch_height`, `question_font`, `choice_font`, `scrollable` (bool),
`scroll_offset`, `scroll_max`, `content_h`, `visible_scroll_h`,
`display_choices`, plus geometry fields `bw/bx/by/bh/cw/PAD/GAP`,
`header_h/timer_h/status_h/combat_h/section_gap`, `is_combat`,
`font_tier`.

**Confused (2026-11-19, the confusion section of `src/quiz_engine.py`).** The layout is always
measured on the TRUE text. While `qe.scramble_view()` gives a seed and
the share settled, `_draw_quiz` passes `q_lines` and each card's
`c_wrapped` lines through `quiz_engine.scramble_runs` and draws the
result: the same letters and digits moved about inside each word, so
the wrapped lines keep their words and nothing jumps as the words
settle. Words still swimming are tinted toward the confusion purple
(`fantasy_ui.swim_color`, kept readable; `blit_runs` draws the runs,
`draw_choice_button(swim=...)` on the cards). The cards still answer
with the bank's own strings (`choice_answers`), and the result state is
drawn true. While `qe.confused_quiz()`, a **Confused chip**
(`_draw_quiz_confused_chip`, the line from `data/confusion.json`
`quiz_chip`) sits in the timer row after the tier pips; a timed bar
starts after it, and where the whole line would leave the bar less than
half the row, the chip says only "Confused". It takes no row of its own,
so the shrink-then-scroll ladder is the same, confused or not. Study
Mode and the topic cards never scramble.

### 12b.2 Combat-strip helpers (v2.23.0)

These replace the v2.22.0 `_combat_hud_row_rects` helper, which
returned four full-width rows; the drawer then positioned each string
off the measured width of its neighbour, and long names ran into the
next column.

**`game_render._combat_hud_slots(bx, strip_y, bw)`** (L2394) returns
the fixed text slots of the strip as a dict of two cells, `target` and
`strike` (5 : 4 width split). Each cell carries `cell`, `cap`, `main`,
`sub1`, `sub2` rects. The target cell also splits `sub1` into `hp_bar`
+ `hp_text` (the numbers get a slot wide enough for 4-digit HP), and
the strike cell's caption row carries a right-hand `weapon` slot.
Every string the HUD draws is fitted into exactly one of these rects.
Extracted so tests can assert the slots never overlap.

**`game_render._combat_hud_height()`** (L2387) is the strip's pixel
height — caption row, one main row sized for the big damage number,
two detail rows. `_quiz_layout` reserves exactly this.

**`game_render._fit_line(text, max_w, sizes, family='body')`** (L2369)
returns `(font, text)` for a one-line slot: it walks `sizes`
largest-first and returns the first font the whole string fits in,
and truncates with an ellipsis only when the text overflows at the
smallest size. Used by every combat-strip string and by the combat
key-hint row.

Covered by `tests/test_ui_measured_rows.py`.

### 12b.3 `text_layout.tab_strip_window(widths, active, available_width, gap=6, arrow_w=18)`

Pure math — no pygame. Picks the scroll window for a tab strip whose
cumulative width overflows its container. Guarantees the active tab
is in the visible slice; prefers centring when both arrows will show.

Returns `{overflow, start, end, show_left_arrow, show_right_arrow}`.
When `overflow` is False, `start=0` / `end=len(widths)` and both
arrows are hidden. Used by `game_render._draw_action_tabs` (L3212)
and the two decision/picker menu variants.

### 12b.4 `PanelBuilder.footer_regions(right_status_w=0)` (removed with `src/panel.py`, 2026-10-04)

Splits the modal footer into **LEFT** (scroll indicator count, sized
to the current `_scroll_pos` label), **CENTER** (hint, truncated with
an ellipsis via `truncate_label` so it never collides with LEFT or
RIGHT), and **RIGHT** (reserved per the caller's requested width).
12 px gutter between regions. Returns `{left: Rect, center: Rect,
right: Rect}`.

Before this helper, hints centred across the full footer could
overlap the scroll count on narrow panels.

### 12b.5 `ui.MessageLog.line_height()` + zero-row guard

`MessageLog._font.get_height() + MessageLog.LEADING` (LEADING = 6
px). Public so tests can assert the stride responds to font changes.
The draw path now bails out BEFORE slicing `all_lines[-max_lines:]`
when `available_h < line_h` — previously a pane shorter than one
text line computed `max_lines = 0` and `all_lines[-0:]` silently
selected the entire log instead of nothing. Wrapping also delegates
to the shared `text_layout.wrap_lines`, so oversized tokens (long
magic-item names, URLs) break by character rather than overflowing
the right edge.

---

## 13. Cook menu (`_draw_cook_menu`; the kitchen rebuild, K2, 2026-11-14)

Brandon: "a clearly sorted menu that helps me determine what I want to
cook quickly, based on my current game status; see what dishes I am
building towards, but can't cook yet; see big payoff meals".

**Data:** `game_menus._open_cook_menu` reads `kitchen.menu_rows` once
per tab into `self._cook_rows` (nothing in the pack changes while the
menu is open), the pack's counts into `_cook_counts`, and the opening
tab and why into `_cook_open` (`kitchen.opening_choice`). With no rows
in any tab the menu stays shut ("You have nothing to cook yet...").

**Tabs:** HP / SP / MP / Stat / Special (`kitchen.MENU_TABS`), each
with its dishes READY in brackets. Left / Right (and Tab, Shift+Tab
back) move, wrapping round; every tab is reachable, an empty one
included. The tab it opened on carries a pip (`_draw_action_tabs(...,
marked=)`, `_ui_pip`), and the line beside the strip (or under it, when
there is no room) says why: "Opened on HP: you are hurt, 7 of 30 HP"
(`cook_menu.reason_line`; amber for hurt / hungry / low mana).

**List** (`_cook_draw_list`, laid out by `_cook_list_layout`, cached
until the menu opens again): an optional note ("Nothing ready in Special
yet. Try SP: 3 dishes ready."), then each section's header and its rows
(`cook_menu.list_items`): Ready to Cook, Building Toward, Legendary
Feasts (gold). A row is ONE line (2026-11-27 play-test: the list "gets
huge"; a row was a small picture and two lines, five to a page): the
dish's name and a chip (a ready dish's main effect in its tab's colour:
"+45 HP", "DEX +1", "Dark Vision"; else "2 of 4"; a dish hunted with H
"Hunting: 2 of 4" in gold). No picture on the row: the Detail pane has
the large one, and what a dish uses or still needs. A legendary row has a
2 px gold frame. Names at 20, 18, then 16 px, the largest at which every
name fits its line (one that fits none wraps, its row taller); too many
rows, the list scrolls (`cook_menu.window`: the focus in view, a
section's header with its first row), with a bar and "47-57 of 57".
About 13 rows show at 1600x900.

**Detail** (`_cook_draw_detail`, planned by `_cook_detail_plan`): the
name; the dish's picture LARGE (`lore_art.plate('item', recipe['art'])`,
the Bestiary's loader and framed well, `_draw_plate_well`; a gold
2 px frame for a legendary feast or trophy dish; no art, no picture);
beside it the status ("Ready to Cook", "Building Toward: 2 of 4",
"Legendary Feast: 4 of 5"), the cooking question's tier and What It
Does Now (`kitchen.dish_effects` less `kitchen.dish_lasting`); For Good
(the lasting lines; the ladder `_COOK_DETAIL_LADDER` shrinks the picture
and type until all fits, its last rung, no picture, only for a pane that
would otherwise cut an ingredient off at a small window); each ingredient
with its own 24 px picture, what to
do about a missing one ("Hunt Wyvern Tail", "Find or buy Hard Cheese",
"Boss trophy: ...") and "Have 2" / "0 of 1"; Enter's action; the
flavour line. Numbers keep their units on one line
(`cook_menu.keep_together`). The ladder `_COOK_DETAIL_LADDER` picks the
largest picture and type that let everything fit, and drops the flavour
only after both have shrunk; For Good and the flavour sit beside the
picture when they fit there.

**Input:** `_cook_menu_input`. Up / Down, PgUp / PgDn, Home / End move.
Enter on a ready dish (re-checked against the pack) cooks it through
`Game._cook_compound` (one cooking question; the ingredients are used up
either way). Enter on a dish not ready cooks nothing: it logs "X is not
ready: you still need A and B." and the detail pane shows the same line
until the selection moves.

**Empty tab:** one line in the list, naming the tab that has something
("No dish in the MP tab uses what you carry yet. Try SP: 3 dishes
ready."), and the tab's purpose in the detail pane (`cook_menu.TAB_BLURBS`).

**Captures:** `menu_cook`, `menu_cook_tab_{hp,sp,mp,stat,special}`,
`menu_cook_building`, `menu_cook_not_ready`, `menu_cook_legendary`,
`menu_cook_legendary_ready`, `menu_cook_hurt`, `menu_cook_no_mana`,
`menu_cook_empty_tab`, `menu_cook_long` (`tools/ui/capture.py`).
Tests: `tests/test_cook_menu.py`.

---

## 13b. Manifest menu (`_draw_manifest_menu`; 2026-11-15)

Brandon: "she should be able to Manifest ANY monster she has studied;
needs a new menu UI so it's easy to sort by what she'd want... probably
element/attack type? then in the menu sorted by level, descending." The
rules are `data/manifest.json` and the pure `src/sketch_manifest.py`; the Game
side (open, keys, quiz, spawn, QA key, drawing) is `ManifestMixin` in
`src/game_manifest.py`. What a sketch is: [pets](pets.md) §4.4.

**Data:** V, Manifest (`_activate_power('sketch_manifest')` →
`_open_manifest_menu`, no turn spent) reads `sketch_manifest.make_rows` once
into `self._mf_rows`: every kind studied (`family_lore.studied`) and
every creature in view (`_sees_monster`), never a boss or named foe
(`sketch_manifest.can_draw`); `_mf_tabs` (`sketch_manifest.tabs`), and the opening tab
and its reason in `_mf_open`. With no rows the menu stays shut: "You open
the sketchbook, but there is nothing to draw yet. Study a creature
first."

**Tabs:** All, then one per bite type she can draw, in
`affinity.HERO_TYPES` order, each with its count. Left / Right (Tab,
Shift+Tab back) move, wrapping round. A known foe in view (its kind
KNOWN: `family_lore.knowledge`) makes the menu open on the bite type it
is weak to with the most kinds (`sketch_manifest.opening_tab`), the tab marked
with a pip and the reason beside or under the strip ("Opened on Blunt:
Strong against Skeleton"); else on All.

**List** (`_manifest_draw_list`, laid out by `_manifest_list_layout`,
cached until the menu opens again): rows sorted by level, highest
first, then name. A row: the kind's own small picture (its map sprite,
`_manifest_icon`; never a glyph), its name, "Level 8, Pierce" (and "In
View" for a kind seen but never studied), and a **Weak!** chip when a
known foe in view is weak to its bite. Names at 20, 18, then 16 px;
still too many, the list scrolls (`cook_menu.window`), with a bar and
"6-9 of 272".

**Detail** (`_manifest_draw_detail`, planned by `_manifest_detail_plan`
down `_MANIFEST_DETAIL_LADDER`): the name; the picture LARGE
(`lore_art.plate('monster', kind)` in `_draw_plate_well`); beside it
Level, Attack (type and the attack's name), Health (40% of the kind's
mean HP), Bite and Drawn From (Memory or Sight); "Strong against <Name>"
(green) and "Resisted by <Name>" (amber) for the known foes in view; How
It Lasts ("Lasts INT (14) + 5 turns for each right answer: up to 39
turns."); the quiz line; Enter's action.

**Input:** `_manifest_input`. Up / Down, PgUp / PgDn, Home / End move;
Enter draws (the AI escalator chain, `_manifest_begin` →
`_manifest_complete`); Esc closes with no turn spent (the generic close
in `handle_event`).

**Captures:** `menu_manifest`, `menu_manifest_weak`, `menu_manifest_long`
(`tools/ui/capture.py`). Tests: `tests/test_manifest.py`.

---

## 14. Identify menu (`_draw_identify_menu` L4397-4452)

Post-identify-v3 (2026-08-06) model. One philosophy Q, no masteries.

**Entries:** every candidate item from `self.identify_menu_items`
(prepared by `_open_identify_menu`, see §15). Each entry carries:
- `name`: display name (via `_display_name`)
- `detail`: `"{Type label} | ID tier {tier}"` where `tier` is
  `items.item_id_tier(item)` — corpses get `"Corpse lore | ID tier
  {tier}"` instead
- `badge`: `GROUND` / `PACK` / `CORPSE`
- `details` lines: one-line prompt — `"Reveal this item directly."`
  if a Scroll of Identify is pending, else `"Answer ONE philosophy
  question at the item's tier."`

**Context lines:**
- `IDENTIFICATION`
- Shard row: `"Shard: carried"` if carrying Philosopher's Shard,
  `"Shard: not needed (Plato's Form of Ideas active)"` if
  `plato_no_shard` passive, else `"Shard: needed (or use a Scroll of
  Identify to bypass)"`
- `Targets: {N}`
- `"One question. Right: fully identified. Wrong: the Shard stuns
  you."`

Border: `FP.ARCANE_BRIGHT`.

**Open:** `game_menus._open_identify_menu` collects (a) ground items
on current tile, (b) unknown pack items (`id_level < 5`), (c)
corpses — ingredients are flattened into their corpse source. Guards
against calling the menu with zero candidates.

---

## 15. Bestiary (bestiary flows through `_draw_lore_dossier_screen` for corpse subjects)

The bestiary lives in two places: the Encyclopedia browser
(`STATE_ENCYCLOPEDIA` → `_draw_encyclopedia_browser` L7782) under the
`bestiary` category, AND the dossier `_draw_lore_dossier_screen` /
`_draw_lore_screen` for the per-corpse case.

**Corpse rendering** (`_draw_lore_screen` L7065-7395, corpse branch):

Per the identify-v3 model, a corpse is either unstudied (`id_level
< 5`, name + symbol only) or fully studied (`id_level >= 5`, stats +
resistances + family + lore all at once). The `>= 2 / >= 3 / >= 4`
intermediate gates below are preserved for old-save corpses stuck at
partial levels; new corpses only use 0 and 5.

**Ingredient reroute (v2.18 bestiary fix, SYSTEMS_AUDIT §10 P2):**

The old path was `load_ingredient_for(subject.ingredient_id)` where
`subject.ingredient_id` is a dead field written to 525/527 monsters
in the OLD scheme (`rat_meat`, `goblin_flesh`, …). Those ids don't
exist in `ingredient.json`, so the Bestiary "Ingredient:" / "Solo
cook:" / recipe hint lines never rendered.

The current path routes through `data/items/harvest_map.json` keyed
by the monster's `kind` (close kin share one ingredient):

```python
monster_id = getattr(subject, 'monster_id', '') or getattr(subject, 'kind', '')
ingredient_id = kitchen.ingredient_for_monster(monster_id)
```

This is the same rule `food_system._harvest_outcome_for_tier` uses,
so the bestiary preview ("Harvest: Goblin Gristle", or "Trophy: ...")
matches what harvest actually drops.

---

## 16. Lore dossier (`_draw_lore_dossier_screen` L6706)

The dossier is the "detail view" for a selected item or corpse. Owns
the paired "lore + mechanics" presentation.

**Identity lines** (`_lore_item_identity_lines`, L5741):
- Display name (GOLD_BRIGHT, heading) — the same string
  `_display_name` gives everywhere else.
- A plain `Identified` (`id_level >= 5`) or `Unidentified` line. The
  v2.22.0 `Identification: {_identify_status_label(id_level)}` line is
  gone from the dossier (v2.23.0); `_identify_status_label` is still
  used by the kit browser.
- `Appearance` + the item's `unidentified_name` — what the item looks
  like unidentified, so the player can recognise it on a later run.
  Skipped when the heading already is the appearance (type still
  unknown). This replaces the `True name` field, which only repeated
  the heading.
- `Class: {item_class}`, `Slot: {slot}`, `Weight: {w}`
- `Aura: {buc}` (when `id_level >= 2` or `buc_known` else "Unknown"),
  title-cased via `_cap`
- `Source: Equipped | Pack | Record`

Raw data values in the dossier and the encyclopedia — material, slot,
weapon class, damage types, effect names, attack names — are
title-cased through `_cap()` / `.title()` (v2.23.0).

**Corpse dossier:** the `Harvest with H -- right animal answer yields
the cut; wrong ruins the corpse.` instruction line under the
`Harvest` / `Trophy` row was dropped in v2.23.0. The ingredient and the
known recipe uses still render. A kind Butchered Before (`butchered.py`:
identified and harvested right once) adds "Butchered before: no question"
(green) under the Harvest row, or under the "Unstudied" line when the body
is unstudied but its kind is known by its family; the kind's Bestiary page
says it under its Family line.

**Mechanic lines** (`_lore_item_mechanic_lines`, L5781):
- Hidden entirely at `id_level < 3`: `"Mechanics unrevealed"`
- Weapon: type, material, tier, damage dice + average + types,
  reach, 1h/2h, special (stun / bleed / knockback / ignore_shield),
  ammo requirement
- Armor / Shield: AC, enchant, resistances, `_threshold_line("Equip",
  n)` — see §12
- Accessory: slot + effects + `_threshold_line("Equip", n)`
- Wand: effect, power, charges, `_threshold_line("Science", n)`
- Scroll: effect, power, `_threshold_line("Grammar", n)`
- Spellbook: teaches, mp_cost, `_threshold_line("Grammar", n)`

**v2.22.0 Phase 1 trim:** the inspector / lore mechanic blocks also
dropped five rows that duplicated info already visible elsewhere —
`Appearance`, `Status`, `Type`, `Hidden`, and `Next action` — plus
added a `* Equipped` indicator so the equipped-vs-pack distinction
pops without a secondary row. Threshold-line copy lost its
`(any wrong = fail)` tail at the same time. (The quiz modal subtitle
that carried the warning afterwards was itself removed in v2.23.0.)

**v2.15.0 UI-rot fix** (preserved here): the Weapon branch dropped
the stale "Perfect Chain Crit" label — crit was retired in v2.14.0
("chain IS the crit"), and `crit_multiplier` was stripped from all
99 uniques. The chain-identity display is now honest: polynomial
weapons show `Chain: n^{exp}` with example rungs; array weapons show
the chain-multiplier array.

Palettes: `LORE_BLUE_*` for items, `LORE_GOLD_*` for corpses — gives
item vs biology lore distinct visual families.

---

## 17. Help screen (`_draw_help_screen`)

Three pages, Tab (or Right) to the next, Left back:

1. **Commands** — panel `COMMAND REFERENCE`, max 1380×760, GOLD border.
   **Pure keybind reference**: every row is a key → action pair. Every
   listing must map to a real dispatch in `game_input.py`;
   `tests/test_help_screen_r3.py` derives the map's keys from
   `_player_input` and `handle_event` and fails when one is missing (the
   secret terminal on `` ` `` and the QA keys stay off it). No row is
   dropped: a small window closes the rows up, and one too small for the
   map lists them to scroll (`_draw_help_command_list`).
2. **How Quizzes Work** — `data/ui/how_quizzes_work.json`: every action's
   subject, the chain, the clock, the card, missed questions, Recall Lore
   (a random hint, never about a creature; studying a corpse or the Wand
   of Probing teaches a kind), cooking.
3. **Gear and Load** — `data/ui/gear_and_load.json`: the Kit and @ keys
   (E / R / A / D / I / X, `item_actions.ACTION_KEYS`; Apply is how the
   earplugs go in), the weapon At Your Back (S), the Loadouts (Shift+E),
   Known by Hand, donning turns and "Keep dressing?", coatings (Shift+C),
   flasks (T), Press and Guard (Shift+S), and the three load tiers. The
   test holds its numbers to `data/gear_rules.json` and `data/arsenal.json`.

Pages 2 and 3 are `RenderMixin.HELP_PAGES`, drawn by
`_draw_help_text_page`: each section a heading, paragraphs and
`rows` ("key: what it does", the wrapped lines hung under the words).
A new prose page is a JSON file in `data/ui/` and one entry there.

**Six key-group columns on page 1:**

1. **Movement** — Arrows, `.`, `< >`, `Tab`, `Shift+E` (Loadouts: its
   key badge is wide, and in Items it cut "Drop, gold / use tile"),
   `Shift+S`, `Shift+C`
2. **Combat** — `A`, `F`, `T` (throw an item or a flask), `M / Z`, `V`,
   `S` (swap in the readied weapon)
3. **Items** — `E`, `X`, `I`, `H`, `C`, `D`, `U / Q`, `R`
4. **Knowledge** — `@`, `B`, `J`, `K` (Kit: equip, ready, apply), `W`,
   `;`, `S` (Your Story, end of run), `N` (Recall Lore for a hint), `L`
5. **World** — `G / ,`, `P`, `Y`, `\`, `Shift+\`, `O`, `B, Tab`,
   `B, N`, `Shift+P`
6. **System** — `1-4`, `SPACE`, `C`, `PgUp/PgDn`, `?`, `F10`, `F11`, `ESC`

Rendered in a 3-column (if wide ≥ 780) or 2-column grid. Each key
tile is a midnight-mid pill with gold border; the description is a
single line, whole at 1280x720 (nine rows a group is the most that fits
there: a longer rule goes on a prose page).

**Footer hint:** `"Tab: How Quizzes Work   ? / ESC: close"`; the prose
pages name the page Tab turns to.

Earlier (v2.18) revisions carried a "System Rules" prose subpanel at
the bottom covering zero-tolerance / chain-v2 / math-only / subject-
action-map. That card was removed on 2026-10-03 — it was unrequested
clutter and the extra height squeezed the grid rows enough to
truncate the last entry of the Knowledge column (Recall Lore).
The zero-tolerance/chain-v2 rules live in the quiz modal subtitle
and in `conventions.md` instead.

If you add a new keybind, add it to the group that fits AND verify
the dispatch exists in `game_input.py`. Do **not** attach
parentheticals ("1 philosophy Q", "mid-chain", "theology chain",
"compound recipes" etc.) to page 1 — it is a key map, not a
tutorial; what a key's rule is goes on page 2 or 3.

---

## 18. Welcome screen (`src/welcome_screen.py`)

### 18.1 Flow

`WelcomeScreen(screen, version, notice=None).run(clock)` is the pre-
game loop. Returns `(name, build_dict | None)`. Rotates between the
primary panel (title vortex + name entry) and the leaderboard panel
on `F2`.

**Primary panel elements:**

- Title banner (Cinzel bold, drop-shadow)
- Vortex (`_draw_vortex`) — animated runes behind the entry panel
- Candle glow + domain ring (`_draw_domain_ring`) — the per-subject
  gradient circling the entry
- Name input box (`_draw_name_input`) — pygame key capture, Delete
  deletes the save, Enter submits
- Footer hints (F2 leaderboard, F11 fullscreen, Delete save)

**Leaderboard panel:**

- Top-N `highscore_system.get_top` list
- "All-Time Best" summary strip (`_draw_alltime`)

### 18.2 Secret builds

`SECRET_BUILDS: dict[str, dict]` maps lowercased names to override
dicts. 30+ entries: philosophers, warriors, mythic figures. The
build dict carries stat overrides (STR/CON/DEX/INT/WIS/PER) and
`_`-prefixed metadata:

| Key | Role |
|---|---|
| `_sprite` | env sprite replacing default player tile |
| `_start_weapon` | start weapon id (or `(class, material)` tuple) |
| `_start_wand` | start wand id |
| `_start_book` | start spellbook id |
| `_start_accessory` | start accessory id |
| `_start_shield` | start shield id |
| `_start_armor` | start armor id |
| `_start_soul_spheres` | number of plain Soul Spheres |
| `_start_spheres` | list of sphere ids (the QA hero: all six) |
| `_start_spells` | list of spell ids learned at start |
| `_no_dagger` | skip the default iron dagger |
| `_immortal` | player cannot die (dad build) |
| `_qa_tools` | enable Shift+I immortal, Shift+W warp (gated) |
| `_greeting` | custom welcome line |

**QA gate:** `_qa_tools: True` builds (titivillus) are only honored
when `PQ_QA_MODE=1` or `--qa` is on the CLI (L472-476). If neither
is set, the build is returned as None — the player gets a plain run
instead of dev cheats.

See [progression.md](progression.md) for the full secret-build
inventory and [conventions.md](conventions.md) §11 for the design
rule (secret builds are intentional surprises, don't demystify them).

---

### 18.3 The Seeker card, F4 and the Seeker Profile screen (2026-10-25)

The rules for the Seeker Profile, achievements and reward codes are in [seeker_profile.md](seeker_profile.md). The screens are in `src/seeker_screen.py`.

**On the title screen:**
- A card in the top-left corner shows `Seeker` and the active name, or "No Seeker chosen" with "F4 Choose".
- **F4** (not Alt+F4) returns `__SEEKER_PROFILE__`, and `main()` runs `SeekerScreen(screen).run(clock)`.
- The Konami code and typing "god" earn their achievements. Their unlock card is `seeker_screen.draw_unlock_card`, and any key dismisses it.

**The Seeker Profile screen:**
- A header plaque with the name and "N of 173 Won", then a line of lifetime stats.
- Category chips (Tab / Shift+Tab; ◀ ▶ when they overflow).
- A badge grid (arrows; Left/Right carry on into the next category at the ends; Home/End).
- A Selected Achievement pane: the 128 px badge, the hint until it is earned and the unlocked text after, ladder pips and progress, and the Reward Code box with "Show this code to Dad."
- "Who Is Playing?" (F4 again): type a name or pick one with Up/Down.

**Badges:** `badge_surface(art, px, earned)` caches up to 96 badges and 8 source images.
- A missing PNG becomes a code-drawn medallion in its rarity colour (`FP.RARITY_*`).
- "Not yet earned" is greyscale, darkened, with a padlock mark, so the state is never shown by colour alone.
- Badges are built when a tab opens, never during a frame.

**In game:**
- Encyclopedia tab **n**, Achievements: the stock three panes, with Tab cycling achievement categories.
- The unlock popup is `STATE_STORY_POPUP` with `popup_data['achievements']` (up to three per page), drawn by `_draw_story_popup`.
- `game_seeker._seeker_tick` queues the popup with the other popups from play (`game_seeker.PopupMixin`).

**Popups from play, one at a time (`game_seeker.PopupMixin`, 3.3.3):** family tier/circle/Loremaster popups, trait unlocks, Seeker achievements, a boss's story popup and an escort's outcome card wait in one queue (`Game._queue_popup`). The first opens only when play is calm (`Game._play_is_calm`: `STATE_PLAYER` for `POPUP_CALM_SECONDS` (0.75 s) since the last quiz, lore page or menu, and no strike finisher or full-screen takeover still on screen), so a quiz's result is always seen first. Each is its own popup (nothing is appended to another); closing one (`_close_story_popup`) opens the next at once; once none is left play returns where it was. An identical popup (same kind and content) already queued or showing is not queued again. The game's own popups (the opening, a save restored, the endings) still open at once. A gate boss's gifts wait until the queue is empty.

**Study Mode** shows the same unlock card on a result page.

## 19. Menu primitives on RenderMixin

Not every menu is a bespoke `_draw_<name>_menu`. Two generic
primitives handle most lists:

### 19.1 `_draw_decision_menu_variant_a(...)` L2883-3007

Used by: cook, identify, scroll, equip (new path), pet feed,
pet heal.

Takes `entries` (name, detail, key, icon, name_color, detail_color,
badge, badge_color, details), `selected` index, `context_lines`
(list of (text, color, font)), optional `tabs`, optional
`active_tab`, `tab_counts`, `hint`, `border_color`, `scroll_attr`.

Layout: tabs (if given) → entries list with sprite + 1-line detail
→ selected-entry "details" subpanel on the right (3-4 lines) →
footer hint. A list longer than the pane scrolls a row at a time with
the cursor; it shows "x-y of N" under the list and a scroll bar in a
strip beside the rows (2026-10-18). The pet feed and heal pickers use
this menu since 2026-10-18 (they were quick two-column pickers, where a
pack of more than eight foods seemed to stop at the eighth).

### 19.2 `_draw_fast_picker(...)`: the quick picker

Used by: Cast (M), Zap, Quaff, Eat, Throw, Coat, Active Powers (V), the
pet specials.

One line per entry on the left, the highlighted entry in a Detail pane
on the right (2026-11-27 play-test: it was two columns of three-line
cards, eight a page). A row is the kit's row art with the key badge, its
name, any short `cols` (cells are strings or (text, colour)) and its
`badge` chip; nothing wraps, and no picture: the entry's art is in the
pane (2026-11-27: "we don't need the icon on the left ... it still shows
on the right"), so a row is a text line's height. The pane shows the
entry's art, name and chip, then its `details` lines, or its
`full_detail` / `detail` cut at each " | " (`picker_rows.detail_lines`).
An entry's `group` draws a header row where the group begins
(`picker_rows.display_rows`); headers are never chosen. About 20 rows
show at 1600x900; the list scrolls a row at a time
(`picker_rows.window`), with "1-15 of 30" in the footer and a scroll bar.
The panel's height is laid out top-down from the numbers the draw uses
and holds still as the selection moves (the pane is sized for the
longest detail in the list).

### 19.3 Helpers

- `_menu_letter(i)` — maps index 0-25 to a-z key label (the spell
  menu instead keeps each spell's own letter: `spell_groups.py`)
- `_menu_clamp_selection('_name_sel', len(entries))` — persistent
  per-menu cursor
- `_menu_item_detail_lines(item, action)` — standard "action phrase +
  mechanic preview" subpanel content
- the cook menu draws its own list and detail pane (§13), not
  through these helpers
- `_menu_base_context([lines])` — builds the standard subtitle block
  used by the context panel

If you add a new modal list, use variant_a unless the content is a
pure selector; new menus going into variant_a inherit the chrome, the
scroll handling, and the detail subpanel for free.

---

## 20. `_activate_gold_offering` (format-bug fix, v2.18)

`game_menus._activate_gold_offering` (L1561-1605) powers the
Gilgamesh's Bribe passive on armor. It picks the closest visible,
non-boss, INT ≥ 5 monster, rolls `1d100` gold cost, and (if the
player can pay) paralyzes the target for 1 turn.

**v2.18 bug fix (SYSTEMS_AUDIT §7 P1):** the pre-fix message was
`.format(tname=target.name)` only — `{cost}` and `{target.name}`
reached the log unsubstituted. Current code uses an f-string:

```python
f"You toss {cost} gold at the {target.name}'s feet. "
f"The {target.name} bows and steps aside."
```

The symmetric "no bribeable mortals" message is now:
`"No bribeable mortals in sight — only dumb beasts or kings."`

If you add a similar hero-special with a per-target message, use an
f-string, not `.format` — the audit was explicit about this pattern.

---

## 21. Discoveries panel (`_draw_discoveries_panel` + `_discoveries_sections`)

`J` opens a six-section summary:

| Section | Rows |
|---|---|
| QUIZ PERFORMANCE | total answered, right/wrong, acc%; per-subject grid with per-tier `T{N} CLEARED` or `T{N} r/t` |
| IDENTIFICATION | total identifies performed, item types learned, Mantle of the Philosopher |
| BESTIARY | monsters encountered, monsters studied |
| FAITH | prayer boons. The karma number is deliberately NOT shown (Brandon, 2026-10-17; only the Judgment card and F2 show it; Recall Lore hints at how the soul is weighed) |
| MAGIC | spells learned, reality hacks claimed |
| JOURNEY | current floor, deepest floor reached |
| QUIRKS | unlocked count (NAMES hidden to avoid spoilers) |

**v2.18 vocabulary fix (SYSTEMS_AUDIT §8 P4):** the per-tier badge is
now `T{ti} CLEARED` — pre-fix it was `T{ti} MASTERED`, sharing
vocabulary with the removed class / family / identify masteries. Per-
run tier-clear (the badge the player earns for clearing an entire
tier) is retained as a mechanic; only the word changed.

The Quirks section intentionally shows only the count. Secret-build
rule: unlocked-quirk NAMES would spoil hidden mechanics; keep them
hidden until the player triggers them.

---

## 22. Character sheet (`_draw_character_pack_sheet`)

`@` opens the full character sheet. `_draw_character_sheet` is a thin
wrapper that forwards to `_draw_character_pack_sheet` (which lives
further up `game_render.py`). The code below `return` in
`_draw_character_sheet` (L978-1232) is the LEGACY sheet retained for
reference; the live sheet uses the pack layout.

**v2.18 timer-line fix** (even in the dead branch, L1045, so a grep
hit is still honest):

```python
f"Quiz timer: {math_t}s (math combat only). Other subjects untimed."
```

Pre-fix: `"Quiz timer: {math_t}s (combat) to {econ_t}s (text-heavy)
x{timer_mod}"` — asserted a text-heavy timer that doesn't exist. The
new line is honest about math-only timing. Also deleted: the
`"+{int_bonus}s on magic subjects (INT bonus)"` row.

**Rule:** sheet rows must be live-data-driven. If a feature is
retired, remove its row entirely, don't leave a `0` or `−`
placeholder — that reads as "worth earning" to a new player.

**Item actions (Kit and character sheet, 2026-10-16).** Both screens
act on the selected item with the same keys, routed by
`src/item_actions.py` (`ItemActionsMixin`) through the map commands'
own paths, so turn cost, quiz gating, curses, weight and messages are
unchanged:

| Key | Action |
|---|---|
| `E` | Equip a pack item (`_equip_item`; the quiz only for a kind not yet Known by Hand, then its donning turns); Unequip a worn one (`_unequip_slot`, half the donning turns). On the Kit a floor item is picked up (`_pickup(target=item)`) and then equipped. `U` on the sheet is the same toggle. |
| `R` | Ready a melee weapon from the pack At Your Back (S swaps it in), or Unready it (no turn). The Kit tags it "At Your Back"; the sheet's Loadout has a Back row. Dropped, thrown or stolen it stays remembered: the Kit lists it last as "Silver Mace (not carried)" (source `away`, Lore its only action) and the Back row says the same, until it is picked up again (armour.md, Remembered pieces). |
| `A` | Apply (`game_arsenal._apply_item`, one turn, no quiz): "Coat Weapon" works a coating into the weapon in the hand (as `Shift+C` does); "Put In" / "Take Out" the beeswax earplugs. Listed only for an item that can be applied; greyed with the reason when the coating would add nothing. |
| `D` | Drop (`_do_drop_item`, stacks ask how many). A worn item is unequipped first, then dropped. |
| `I` | Identify (`_identify_item`); needs the Philosopher's Shard, as the I menu does. |
| `X` | Lore page. |

`_item_actions(item, where)` lists only actions that apply; one that
applies but is blocked by something the player can already see (a
known curse, full ring slots, too heavy, no Shard) is greyed with its
reason. Both screens show the actions as key badges in the footer
(enabled only) and in the detail pane. After an action the player is
returned to the same screen, tab and item (`_item_screen_return`,
resumed by `_item_screen_resume`: chained onto the quiz callback, and
from the quantity prompt, the lore page and `update()`), and the
messages the action wrote (the quiz result too) are shown under
"Result" in the detail pane.

---

## 23. Rendering invariants (what to not break)

1. **Every modal paints bg BEFORE body.** `_ui_modal_panel` does
   this; hand-rolled modals that call `draw_dark_panel` at the
   end create the "ghost text" bug. Use `_ui_modal_panel` for new modals.
2. **Every `_draw_*` method handles the empty / zero case.** Example:
   `_draw_identify_menu` guards zero candidates upstream in
   `_open_identify_menu`; `_draw_cook_menu` says what an empty tab
   lacks and names the tab that has something.
3. **Every list has a scroll attr.** `scroll_attr='_name_scroll'` on
   `_draw_decision_menu_variant_a` keeps the scroll position across
   frames; losing it resets scroll on every redraw.
4. **ESC dismisses or confirms-exit — never silent.** See
   `handle_event` L88-174 for the full dismiss table.
5. **Color never means more than one thing.** HP red is burgundy;
   DANGER_TEXT is blood red; DANGER_TEXT_LIGHT is the salmon used on
   dark backgrounds. Pick the one that matches the background's
   contrast class.
6. **No raw RGB literals outside `fantasy_ui.py`.** Add a `FP`
   constant and reference it.
7. **No hand-rolled threshold copy.** Use `_threshold_line`.
8. **No "mastery" vocabulary.** The three stores were removed on
   2026-08-06; see [conventions.md](conventions.md) §6.
9. **No fictitious timers.** If a non-math subject gains "N seconds",
   that's dead copy — rewrite the reward.

---

## 24. Known UI-rot debt (SYSTEMS_AUDIT findings not yet fully resolved)

Documented for traceability. Fixes land in follow-up commits.

- **Sidebar `Picks 0` row** (`ui.py::_derived` pre-fix). Deleted in
  this version — `player.lockpick_charges` was always 0 and never
  incremented.
- **Character sheet timer line** — fixed in this version.
- **11 threshold-copy strings** — unified under `_threshold_line` in
  v2.18; the parenthetical `(any wrong = fail)` tail was pulled out
  of the helper in v2.22.0 Phase 1, and the quiz modal subtitle that
  still painted it was removed in v2.23.0.
- **Help screen System Rules card** — added in v2.18, removed 2026-10-03 (unrequested clutter, truncated Knowledge group).
- **Discoveries `MASTERED` → `CLEARED`** — renamed.
- **`MASTERY!` toast → `TIER N CLEARED`** — renamed.
- **Mimir's Well reward text** — still promises timers; replace with
  a stat-bump or save-bonus reward (open item).
- **`sage_counsel` and 16 timer-quirk parentheticals** — "if X ever
  becomes timed" tails still in copy; retargeted to stat bumps, but
  the parenthetical is noise now.
- **Effect chip overflow** — added `+N more` hint; IN SIGHT panel
  still clips silently.
- **Quiz "1 wrong = fail" cue** — added as subtitle in the header
  right slot for threshold modes; v2.22.0 Phase 1 made it the SOLE
  on-screen location of the warning; **removed in v2.23.0**
  (2026-10-04 playtest). The cue is no longer shown anywhere.
- **Quiz / combat playtest pass (v2.23.0)** — `CORRECT!` / `WRONG!`
  banner removed; `0 / 1` counter hidden on one-question quizzes;
  chain header `x{N}` + rank badge in fixed slots; timer seconds in
  their own slot; combat strip rebuilt as two fixed cells (§12b.2);
  context modal scrolls; names title-cased via `src/naming.py`; item
  dossier shows `Identified` / `Unidentified` + `Appearance`.
- **Sidebar layout (v2.22.0 Phase 3)** — `ATTRIBUTES` was reshaped
  from 3-col × 2-row into 2-col × 3-row with values right-aligned per
  cell and a 2 px safety gap, so 3-digit stats stop crashing into the
  column divider. `DERIVED` lost its duplicate `Depth` metric; the
  CHARACTER identity row's `Floor N` is the sole dungeon-level
  readout. `MessageLog` switched to font-metric-driven stride
  (`get_height() + LEADING`, LEADING = 6), gained a zero-row guard
  that prevents `all_lines[-0:]` from selecting the entire log on a
  one-pixel-tall pane, and routes wrapping through
  `text_layout.wrap_lines` so oversized tokens break by character.

---

## 24b. The arsenal's keys and chips (slice 5, 2026-11-13)

- **Shift+S**: Press or Guard (one turn; `game_arsenal._cycle_stance`).
- **Shift+C**: coat your weapon: the quaff picker in its coat mode
  (`_quaff_mode = 'coat'`, `RenderMixin._draw_coat_menu`).
- **Kit / @ sheet `A` Apply**: "Coat Weapon" on a coating, "Put In" / "Take
  Out" on the earplugs (`item_actions.ACTION_KEYS`).
- **T**: the throw menu has a **Flasks** tab (`Game._THROW_TABS`); look a tab
  up by its label, not its index.
- **Shift+T** (Titivillus QA only): every coating and flask, the earplugs, the
  cold-iron charm, a mirror shield and a greatsword (`_qa_arsenal_sampler`).
- The sidebar's EFFECTS list shows the stance held ("Press", "Guard"), the
  coating on the weapon in the hand with its blows left ("Silver Dust 9") and
  "Ears Stopped" (`ui.arsenal_rows`).
- Cards (Kit detail, inventory panel, lore page): `RenderMixin._arsenal_card_lines`
  (a coating and its blows, "Parry +2", what a counter blocks, what a coating
  or flask does). The help screen lists Shift+S and Shift+C in its Movement
  column, beside Shift+E (a wide key badge in Combat cut its labels short).

## 25. Adding a new menu / overlay — checklist

1. Add `STATE_<NAME>` to `src/game_states.py`.
2. Add the ESC branch to `game_input.handle_event` so ESC dismisses
   cleanly.
3. Add a dispatch arm in `handle_event` (`elif self.state ==
   STATE_<NAME>: self._<name>_input(key)`).
4. Add `_<name>_input` handler on `InputMixin` (free input) or
   `MenuMixin` (menu-style).
5. Add `_draw_<name>` method on `RenderMixin`. Use `_ui_modal_panel` or
   `_draw_decision_menu`.
6. Add an `_open_<name>` method on `MenuMixin` that sets state,
   builds the entry list, resets `_<name>_sel` / `_<name>_scroll`.
7. Wire the trigger key in `_player_input` (or in an existing menu's
   action handler if it chains from another menu).
8. If the menu renders a quiz threshold, use `_threshold_line`.
9. If the menu displays item names, use `hud_item_name` so the
   known-kind identify rule (one identification knows every copy) is
   honored.
10. Add context lines explaining the mechanic in one line (follow the
    cook / identify menu pattern: `COOKING / SP x/y / Recipes
    available / Cooking uses one cooking question...`).

**Do not:**
- Instantiate pygame.font.Font directly — use `get_font`.
- Use raw RGB literals — add to `FP` first.
- Hand-roll threshold copy.
- Say "mastery" anywhere.
- Promise timers on non-math subjects.

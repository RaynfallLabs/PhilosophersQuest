"""The quick picker's rows, pure (no pygame).

The quick picker (Cast, Zap, Quaff, Eat, Throw, Coat, Active Powers, the pet
specials) is one line per entry with the highlighted entry's detail in a pane
beside the list (2026-11-27 play-test: the old two-column cards showed eight
spells a page, and a long spellbook was four pages to leaf through).

An entry may carry a ``group`` (the spell menu's Attack, Hinder...): a header
row is drawn wherever the group changes. Header rows are drawn, never chosen;
the selection is always an entry index.
"""
from __future__ import annotations


def display_rows(entries: list) -> list[tuple[str, object]]:
    """The rows as drawn: ('group', label) before each new group, and
    ('entry', index) for every entry, in order."""
    rows: list[tuple[str, object]] = []
    last = None
    for i, e in enumerate(entries):
        group = (e or {}).get('group') if isinstance(e, dict) else None
        if group and group != last:
            rows.append(('group', str(group)))
        last = group
        rows.append(('entry', i))
    return rows


def row_of(rows: list, entry_index: int) -> int:
    """The display row of entry ``entry_index`` (0 if there is none)."""
    for r, (kind, val) in enumerate(rows):
        if kind == 'entry' and val == entry_index:
            return r
    return 0


def window(rows: list, selected: int, visible: int, top: int = 0) -> int:
    """The first display row shown, so the selected entry is in view.

    It scrolls a row at a time from ``top`` (the last frame's first row): no
    jump while the selection stays on screen. When the selection comes into
    view at the top, the group header just above it comes with it, so a
    group is never shown headless at the top of the list."""
    total = len(rows)
    if visible <= 0 or total <= visible:
        return 0
    top = max(0, min(int(top), total - visible))
    r = row_of(rows, selected)
    if r < top:
        top = r
        if top > 0 and rows[top - 1][0] == 'group':
            top -= 1
    elif r >= top + visible:
        top = r - visible + 1
    return max(0, min(top, total - visible))


def group_starts(entries: list) -> list[int]:
    """The entry index that opens each group, in order (Tab's stops)."""
    starts: list[int] = []
    last = object()
    for i, e in enumerate(entries):
        group = e.get('group') if isinstance(e, dict) else None
        if group != last:
            starts.append(i)
        last = group
    return starts


def next_group(entries: list, selected: int, step: int = 1) -> int:
    """The first entry of the next group (``step`` 1) or the previous one
    (-1), round the ends: what Tab and Shift+Tab move the cursor to."""
    starts = group_starts(entries)
    if not starts:
        return 0
    cur = 0
    for k, s in enumerate(starts):
        if s <= selected:
            cur = k
    return starts[(cur + step) % len(starts)]


def detail_lines(entry: dict) -> list[str]:
    """The detail pane's lines for an entry with no ``details`` of its own:
    its ``full_detail`` (or ``detail``) cut at each " | ", one piece a line."""
    text = str(entry.get('full_detail') or entry.get('detail') or '')
    return [p.strip() for p in text.split(' | ') if p.strip()]

"""One grade-aligned bank, as the mending tools see it (its `bankbuild/<subject>_refresh/` folder).

The tools began in the history refresh (2026-12-27) and were lifted here the same day, when Brandon
asked for "all the banks, all tiers". Each bank keeps its own units, gates and rulings.
"""
from __future__ import annotations

from importlib import import_module
from pathlib import Path

from bankbuild.history_refresh.common import read_json, write_json  # noqa: F401  (the tools import them from here)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


class Bank:
    def __init__(self, subject: str) -> None:
        self.subject = subject
        self.pkg = f'bankbuild.{subject}_refresh'
        common = import_module(f'{self.pkg}.common')
        self.here, self.units_dir = common.HERE, common.UNITS_DIR
        self.load_units, self.unit_by_id, self.unit_questions = common.load_units, common.unit_by_id, common.unit_questions
        self.scene, self.mend = self.here / '_briefs' / 'scene', self.here / '_briefs' / 'mend'
        self.rel = self.here.relative_to(ROOT).as_posix()

    def module(self, name: str):
        return import_module(f'{self.pkg}.{name}')

    def drops(self) -> dict[str, str]:
        return self.module('build_bank').drops()

    def of(self, uid: str, name: str, default=None):
        """One of a unit's files: `of('the-voyages', 'mended.json', {})`."""
        return read_json(self.units_dir / uid / name, default)

    def spec(self, name: str) -> str:
        """The bank's own copy of a spec, or the shared one."""
        own = self.here / 'specs' / name
        return (own if own.exists() else HERE / 'specs' / name).relative_to(ROOT).as_posix()

    def notes(self) -> str:
        """The bank's own page for menders and checkers, when it has one."""
        p = self.here / 'specs' / 'MENDING_NOTES.md'
        return f' Then read `{p.relative_to(ROOT).as_posix()}`, what is special to this bank.' if p.exists() else ''

    def reader_notes(self) -> str:
        """That page's part for the blind reader, given whole: the rest of the page names answers."""
        p = self.here / 'specs' / 'MENDING_NOTES.md'
        part = p.read_text(encoding='utf-8').split('## For the reader\n', 1)[1].split('\n## ', 1)[0] if p.exists() else ''
        return f'\nWhat is special to this bank ({self.subject}):\n\n{part.strip()}\n' if part else ''

"""The list of the mods that an item has."""

import re
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QWidget

from poetk import game_data, theme
from poetk_craft_assist.item_text import CopiedItem, CopiedMod
from poetk_craft_assist.results import format_chance

ICONS = Path(__file__).with_name("icons")
MARK_SIZE = 14
GROUP_SPACING = 8
"""Below each group of mods."""

LEVEL = "Level"
LOST = "Lost"
REMOVED = "removed"
SAFE = "\N{EN DASH}"
"""What a mod that can't get lost has in the column of the chances."""
FREE = "Free"

_COLORS = {"fractured": "#f0a060", "desecrated": "#9ccc7a", "crafted": "#8fc1ea"}
"""The text of special mods, in the color of their icons."""

_GOOD_TIER = 3
"""Worse tiers are dimmed."""

_HEADINGS: Mapping[game_data.AffixKind, str] = {
    "prefix": "Prefixes",
    "suffix": "Suffixes",
}
_ENCHANTMENTS = "Enchantments"

_RANGE = re.compile(r"\([\d.]+-[\d.]+\)")
"""What a mod can roll, behind the number that it has."""

_TOP = Qt.AlignmentFlag.AlignTop
_RIGHT = Qt.AlignmentFlag.AlignRight
_TIER_COLUMN, _TEXT_COLUMN, _MARK_COLUMN, _VALUE_COLUMN = range(4)


def kind_of(copied: CopiedMod) -> str:
    """What a mod is, like *Crafted suffix T3*."""
    words = [*_marks(copied.mod), copied.mod.mod.kind]
    name = " ".join(words).capitalize()
    return name if copied.tier is None else f"{name} T{copied.tier}"


def _marks(mod: game_data.ItemMod) -> Sequence[str]:
    """What is special about a mod."""
    marks = {
        "fractured": mod.fractured,
        "desecrated": mod.desecrated,
        "crafted": mod.crafted,
    }
    return [mark for mark, applies in marks.items() if applies]


class ModRow:
    """A mod in the list, with a label for each column."""

    def __init__(self, copied: CopiedMod) -> None:
        """Create the labels. `show` fills them."""
        self._copied = copied
        self._marks = _marks(copied.mod)
        self.tier = QLabel()
        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setWordWrap(True)
        self.mark = QLabel()
        """The icon of a special mod."""
        self.value = QLabel()
        """The modifier level, or how likely the mod gets lost."""
        if self._marks:
            icon = theme.icon(ICONS / f"{self._marks[0]}.svg")
            size, scale = QSize(MARK_SIZE, MARK_SIZE), self.mark.devicePixelRatioF()
            self.mark.setPixmap(icon.pixmap(size, scale))
        mod = copied.mod.mod
        about = [mod.name, kind_of(copied), f"Modifier level: {mod.level}"]
        for label in self.labels:
            label.setToolTip("\n".join(filter(None, about)))

    @property
    def labels(self) -> Sequence[QLabel]:
        """All of its labels, in the order of the columns."""
        return self.tier, self.text, self.mark, self.value

    def show(self, losses: Mapping[CopiedMod, float], colors: theme.Theme) -> None:
        """Show the mod, and what the ``losses`` of the item mean for it."""
        tier = self._copied.tier
        self.tier.setText("" if tier is None else f"T{tier}")
        self.tier.setStyleSheet(tier_style(tier, colors))
        loss = losses.get(self._copied)
        if loss == 1:
            html = mod_html(self._copied.text, colors, colors.error, struck=True)
        else:
            html = mod_html(self._copied.text, colors, special_color(self._copied))
        self.text.setText(html)
        self.value.setText(self._value(loss, losses))
        self.value.setStyleSheet(
            f"color: {colors.dim if loss is None else colors.error};"
        )

    def _value(self, loss: float | None, losses: Mapping[CopiedMod, float]) -> str:
        if loss == 1:
            return REMOVED
        if loss is not None:
            return format_chance(loss)
        return SAFE if _by_chance(losses) else str(self._copied.mod.mod.level)


def _by_chance(losses: Mapping[CopiedMod, float]) -> bool:
    """Whether it isn't certain which mods get lost."""
    return any(chance < 1 for chance in losses.values())


def special_color(copied: CopiedMod) -> str | None:
    """The color of a fractured, desecrated or crafted mod, `None` for others."""
    marks = _marks(copied.mod)
    return _COLORS[marks[0]] if marks else None


def mod_html(
    text: str, colors: theme.Theme, color: str | None = None, *, struck: bool = False
) -> str:
    """The ``text`` of a mod as rich text, in ``color``, with its ranges dimmed."""
    html = _RANGE.sub(
        lambda found: f'<span style="color: {colors.dim}">{found[0]}</span>',
        escape(text),
    ).replace("\n", "<br>")
    if struck:
        html = f"<s>{html}</s>"
    return f'<span style="color: {color or colors.text}">{html}</span>'


def tier_style(tier: int | None, colors: theme.Theme) -> str:
    """The style sheet of a tier's number: the best stands out, the worst are dim."""
    if tier == 1:
        return f"color: {colors.accent}; font-weight: bold;"
    good = tier is not None and tier <= _GOOD_TIER
    return f"color: {colors.text if good else colors.dim};"


class ModList(QWidget):
    """The mods of an item, with the prefixes and the suffixes below headings.

    It also has a row for each mod that the item still has room for, and shows which
    mods the picked currency removes.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.headings: list[QLabel] = []
        """What is above each group, like *Prefixes 2 of 3*."""
        self.rows: list[ModRow] = []
        self.free: list[QLabel] = []
        """Stand for the mods that the item has room for."""
        self._columns: list[QLabel] = []
        self._next_row = 0
        self._losses: Mapping[CopiedMod, float] = {}
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, GROUP_SPACING)
        self._grid.setHorizontalSpacing(8)
        self._grid.setVerticalSpacing(4)
        self._grid.setColumnStretch(_TEXT_COLUMN, 1)
        theme.follow(self, self._fill)

    @property
    def losses(self) -> Mapping[CopiedMod, float]:
        """The mods that the item can lose, with how likely each is."""
        return self._losses

    @losses.setter
    def losses(self, losses: Mapping[CopiedMod, float]) -> None:
        self._losses = losses
        self._fill(theme.current())

    @property
    def column(self) -> str:
        """What the last column shows."""
        return LOST if _by_chance(self._losses) else LEVEL

    def show_mods(self, copied: CopiedItem) -> None:
        """Show the mods of ``copied`` instead of those before."""
        self._clear()
        changes = _can_change(copied.item)
        for kind, title in _HEADINGS.items():
            mods = _of_kind(copied, kind)
            if changes:
                room = copied.item.room_for(kind)
                title = f"{title} {len(mods)} of {len(mods) + room}"
                self._add_group(title, mods, room)
            elif mods:
                self._add_group(title, mods)
        if enchantments := _of_kind(copied, "corrupted"):
            self._add_group(_ENCHANTMENTS, enchantments)
        self.losses = {}

    def _clear(self) -> None:
        self.headings.clear()
        self.rows.clear()
        self.free.clear()
        self._columns.clear()
        self._next_row = 0  # The grid never gets fewer rows by itself.
        while (item := self._grid.takeAt(0)) is not None:
            widget = item.widget()
            assert widget is not None  # There are no layouts and spacers in it.
            widget.hide()
            widget.deleteLater()

    def _add_group(self, title: str, mods: Sequence[CopiedMod], room: int = 0) -> None:
        heading, column = QLabel(title), QLabel()
        theme.style_heading(heading)
        theme.style_dim(column)
        if self.headings:
            heading.setContentsMargins(0, GROUP_SPACING, 0, 0)
            column.setContentsMargins(0, GROUP_SPACING, 0, 0)
        self._grid.addWidget(heading, self._next_row, _TIER_COLUMN, 1, 2)
        self._grid.addWidget(column, self._next_row, _MARK_COLUMN, 1, 2, _RIGHT)
        self._next_row += 1
        self.headings.append(heading)
        self._columns.append(column)
        for mod in mods:
            mod_row = ModRow(mod)
            self._add_row(mod_row.labels)
            self.rows.append(mod_row)
        for _ in range(room):
            free = QLabel(FREE)
            theme.style(
                free, lambda colors: f"color: {colors.dim}; font-style: italic;"
            )
            self._add_row([QLabel(), free])
            self.free.append(free)

    def _add_row(self, labels: Sequence[QLabel]) -> None:
        """Add a row with ``labels``, below a line."""
        line = QFrame()
        line.setFixedHeight(1)
        theme.style(
            line, lambda colors: f"background: {theme.translucent(colors.accent, 45)};"
        )
        self._grid.addWidget(line, self._next_row, 0, 1, _VALUE_COLUMN + 1)
        for column, label in enumerate(labels):
            side = _RIGHT if column == _VALUE_COLUMN else Qt.AlignmentFlag(0)
            self._grid.addWidget(label, self._next_row + 1, column, _TOP | side)
        self._next_row += 2

    def _fill(self, colors: theme.Theme) -> None:
        for column in self._columns:
            column.setText(self.column)
        for row in self.rows:
            row.show(self._losses, colors)


def _of_kind(copied: CopiedItem, kind: str) -> Sequence[CopiedMod]:
    return [mod for mod in copied.mods if mod.mod.mod.kind == kind]


def _can_change(item: game_data.Item) -> bool:
    """Whether the item can get and lose mods."""
    fixed = item.corrupted or item.sanctified or item.mirrored
    has_mods = item.rarity in (game_data.Rarity.MAGIC, game_data.Rarity.RARE)
    return has_mods and item.identified and not fixed

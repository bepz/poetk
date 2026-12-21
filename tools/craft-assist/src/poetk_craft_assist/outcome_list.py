"""The list of what can happen to an item, like the list of its mods."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import override

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QFontMetrics, QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import game_data, theme
from poetk_craft_assist.mod_list import (
    GROUP_SPACING,
    ICONS,
    mod_html,
    special_color,
    tier_style,
)
from poetk_craft_assist.results import (
    ABOUT_ESTIMATES,
    Family,
    Group,
    Outcomes,
    OwnMod,
    Tier,
    format_chance,
)

LIST_WIDTH = 380
"""How wide the list is, until the user resizes the panel."""

LIST_HEIGHT = 240
"""How tall the list gets before it scrolls, in a panel of its own size."""

CHANCE = "Chance"
UNKNOWN = "?"
"""In place of a chance that nobody knows, among those that are known."""

CHEVRON_SIZE = 10
_GAP = 8
"""Between the columns."""

KIND_HEADINGS = {
    "prefix": "Prefixes",
    "suffix": "Suffixes",
    "corrupted": "Enchantments",
}

TO = "\N{EN DASH}"
"""Between the best and the worst tier that a mod can get."""

_NUMBER = re.compile(r"\(([\d.]+)-([\d.]+)\)|(\d+(?:\.\d+)?)")
"""A number of a mod's line, or the range that it rolls in."""

_TOP = Qt.AlignmentFlag.AlignTop
_RIGHT = Qt.AlignmentFlag.AlignRight | _TOP


def shown_groups(outcomes: Outcomes) -> Sequence[Group]:
    """The groups of ``outcomes`` that `OutcomeList` shows.

    The mods that the item loses aren't among them, as the list of its own mods shows
    those.
    """
    return [group for group in outcomes.groups if not group.loses]


@dataclass(frozen=True)
class Section:
    """A group of outcomes of one kind, like the prefixes that a currency adds."""

    title: str
    """The group's, like *Adds one of*."""
    kind: str
    """Of its mods, like *prefix*."""
    rows: Sequence[OutcomeRow]


class OutcomeRow(QFrame):
    """A mod that the item can get, or one of its own that something happens to.

    A mod with several tiers lists them below it when the user clicks it.
    """

    def __init__(
        self,
        text: str,
        chance: str,
        *,
        tier: str = "",
        tier_number: int | None = None,
        level: str = "",
        about: str = "",
        color: str | None = None,
        tiers: Sequence[OutcomeRow] = (),
        compact: bool = False,
    ) -> None:
        """Create the row.

        Args:
            text: The mod's lines, with the ranges of its numbers.
            chance: How likely it is, as it shows.
            tier: Its tier, or the tiers it can get, like *T1-13*.
            tier_number: The tier that colors ``tier``, as in the list of the mods.
            level: Its modifier level, for a tier.
            about: The tooltip of the chance, about where it comes from.
            color: Of the text, for special mods.
            tiers: Rows for its tiers.
            compact: Whether it needs no room for the tiers that rows with
                several have, like the item's own mods.
        """
        super().__init__()
        self.text = text
        self._tier_number = tier_number
        self._color = color
        self.tier_rows = list(tiers)
        self.header = QFrame()
        """The row itself, without its tiers."""
        self.chevron = QLabel()
        self.tier = QLabel(tier)
        self.text_label = QLabel()
        self.text_label.setTextFormat(Qt.TextFormat.RichText)
        self.text_label.setWordWrap(True)
        self.level = QLabel(level)
        self.chance = QLabel(chance)
        self.chance.setToolTip(about)
        self._lay_out_header(level, compact)
        self._tiers = QWidget()
        self._tiers.setObjectName("tiers")
        self._tiers.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        tiers_layout = QVBoxLayout(self._tiers)
        tiers_layout.setContentsMargins(0, 0, 0, 2)
        tiers_layout.setSpacing(0)
        for row in self.tier_rows:
            tiers_layout.addWidget(row)
        self._tiers.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(self._tiers)
        if self.expandable:
            self.header.setObjectName("expandable")
            self.header.setAttribute(Qt.WidgetAttribute.WA_Hover)
            self.header.setCursor(Qt.CursorShape.PointingHandCursor)
            self.header.setToolTip("Click to show the tiers.")
        theme.follow(self, self._fill)

    def _lay_out_header(self, level: str, compact: bool) -> None:
        bold = self.tier.font()
        bold.setBold(True)
        widths = QFontMetrics(bold)
        self.chevron.setFixedWidth(CHEVRON_SIZE)
        tiers = "T88" if compact else f"T88{TO}88"
        self.tier.setFixedWidth(widths.horizontalAdvance(tiers))
        self.chance.setFixedWidth(widths.horizontalAdvance("100.0%"))
        self.chance.setAlignment(_RIGHT)
        layout = QHBoxLayout(self.header)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(_GAP)
        layout.addWidget(self.chevron, 0, Qt.AlignmentFlag.AlignVCenter)
        # Only now, in the row: a widget without a parent shows as a window.
        self.chevron.setVisible(not compact)
        layout.addWidget(self.tier, 0, _TOP)
        layout.addWidget(self.text_label, 1)
        if level:
            self.level.setFixedWidth(widths.horizontalAdvance("Level 88"))
            self.level.setAlignment(_RIGHT)
            self.level.setToolTip("Modifier level")
            layout.addWidget(self.level, 0, _TOP)
        layout.addWidget(self.chance, 0, _TOP)

    @property
    def expandable(self) -> bool:
        """Whether it has tiers to show."""
        return bool(self.tier_rows)

    @property
    def expanded(self) -> bool:
        """Whether its tiers show below it."""
        return not self._tiers.isHidden()

    @expanded.setter
    def expanded(self, expanded: bool) -> None:
        self._tiers.setVisible(expanded and self.expandable)
        self._fill(theme.current())

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        on_header = self.header.geometry().contains(event.position().toPoint())
        if event.button() is Qt.MouseButton.LeftButton and on_header:
            self.expanded = not self.expanded
        else:
            super().mouseReleaseEvent(event)

    def _fill(self, colors: theme.Theme) -> None:
        self.text_label.setText(mod_html(self.text, colors, self._color))
        if self.expandable:
            self.tier.setStyleSheet(f"color: {colors.dim};")
            chevron = "chevron-down.svg" if self.expanded else "chevron-right.svg"
            size = QSize(CHEVRON_SIZE, CHEVRON_SIZE)
            pixmap = theme.icon(ICONS / chevron).pixmap(size, self.devicePixelRatioF())
            self.chevron.setPixmap(pixmap)
        else:
            self.tier.setStyleSheet(tier_style(self._tier_number, colors))
        self.level.setStyleSheet(f"color: {colors.dim};")


class OutcomeList(QScrollArea):
    """What can happen to an item, with how likely each is, like its list of mods.

    Each group, like *Adds one of*, has a heading, with the mods of each kind below
    one of their own. A mod shows the ranges that all its tiers can roll, and lists
    the tiers when the user clicks it. The tooltip of a chance that is an estimate
    says where it comes from.
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.sections: list[Section] = []
        self.headings: list[QLabel] = []
        """Above each group, like *Adds one of*."""
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        theme.style(self, _list_style)
        self._new_content()
        # Keeps the chances off the scroll bar.
        self.verticalScrollBar().rangeChanged.connect(
            lambda _, highest: self._layout.setContentsMargins(
                0, 0, _GAP if highest else 0, 0
            )
        )

    def _new_content(self) -> None:
        content = QWidget()
        self._layout = QVBoxLayout(content)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(0)
        self._layout.addStretch()
        self.setWidget(content)  # Deletes the content before.

    def show_outcomes(self, outcomes: Outcomes) -> None:
        """Show ``outcomes`` instead of those before."""
        self.sections.clear()
        self.headings.clear()
        self._new_content()
        about = " ".join(note for note in outcomes.notes if note in ABOUT_ESTIMATES)
        for group in shown_groups(outcomes):
            self._add_group(group, about)
        self.verticalScrollBar().setValue(0)

    def _add_group(self, group: Group, about: str) -> None:
        self._add_heading(group.title, CHANCE if group.measured else "")
        kinds = _by_kind(group.results)
        total = sum(_chance(result) for result in group.results)
        for kind, results in kinds.items():
            if len(kinds) > 1:
                heading = KIND_HEADINGS.get(kind, kind)
                share = sum(_chance(result) for result in results)
                families = all(isinstance(result, Family) for result in results)
                show_share = families and group.measured and total > 0
                self._add_kind(
                    heading, format_chance(share / total) if show_share else ""
                )
            unknown = UNKNOWN if group.measured else ""
            rows = [_row(result, unknown, about) for result in results]
            for row in rows:
                self._add_line()
                self._insert(row)
            self.sections.append(Section(group.title, kind, rows))

    def _add_heading(self, title: str, column: str) -> None:
        heading, column_label = QLabel(title), QLabel(column)
        theme.style_heading(heading)
        theme.style_dim(column_label)
        top = GROUP_SPACING if self.headings else 0
        self._insert(_line_of(heading, column_label, top=top))
        self.headings.append(heading)

    def _add_kind(self, kind: str, share: str) -> None:
        title, share_label = QLabel(kind), QLabel(share)
        theme.style(title, lambda colors: f"color: {colors.text}; font-weight: bold;")
        theme.style_dim(share_label)
        self._insert(_line_of(title, share_label, top=GROUP_SPACING // 2))

    def _add_line(self) -> None:
        line = QFrame()
        line.setFixedHeight(1)
        theme.style(
            line, lambda colors: f"background: {theme.translucent(colors.accent, 45)};"
        )
        self._insert(line)

    def _insert(self, widget: QWidget) -> None:
        """Add ``widget`` below the others, above the stretch."""
        self._layout.insertWidget(self._layout.count() - 1, widget)

    @override
    def sizeHint(self) -> QSize:
        """As big as the list is, until the user resizes the panel."""
        return QSize(LIST_WIDTH, LIST_HEIGHT)

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, as the rest scrolls."""
        return QSize(theme.MIN_TEXT_WIDTH, theme.MIN_TEXT_HEIGHT)


def _line_of(left: QLabel, right: QLabel, *, top: int) -> QWidget:
    line = QWidget()
    layout = QHBoxLayout(line)
    layout.setContentsMargins(0, top, 0, 2)
    layout.addWidget(left)
    layout.addStretch()
    layout.addWidget(right)
    return line


def _list_style(colors: theme.Theme) -> str:
    return f"""
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QFrame#expandable:hover {{ background: {theme.translucent(colors.accent, 40)}; }}
QWidget#tiers {{ background: {theme.translucent(colors.accent, 14)}; }}
"""


def _by_kind(
    results: Sequence[OwnMod | Family],
) -> dict[str, list[OwnMod | Family]]:
    """``results`` by kind of mod, in the order of `KIND_HEADINGS`."""
    kinds: dict[str, list[OwnMod | Family]] = {kind: [] for kind in KIND_HEADINGS}
    for result in results:
        kinds.setdefault(_kind(result), []).append(result)
    return {kind: found for kind, found in kinds.items() if found}


def _kind(result: OwnMod | Family) -> str:
    return result.mod.mod.mod.kind if isinstance(result, OwnMod) else result.kind


def _chance(result: OwnMod | Family) -> float:
    return result.chance or 0.0


def _row(result: OwnMod | Family, unknown: str, about: str) -> OutcomeRow:
    """A row for ``result``, with ``unknown`` in place of chances nobody knows.

    The tooltip of chances that are estimates says something ``about`` them.
    """
    if isinstance(result, OwnMod):  # Its chance is exact.
        mod = result.mod
        return OutcomeRow(
            mod.text,
            format_chance(result.chance),
            tier="" if mod.tier is None else f"T{mod.tier}",
            tier_number=mod.tier,
            color=special_color(mod),
            compact=True,
        )
    if len(result.tiers) == 1:
        return _tier_row(result.tiers[0], unknown, about, level=False)
    first, last = result.tiers[0].number, result.tiers[-1].number
    return OutcomeRow(
        "\n".join(_ranges(result.tiers)),
        _shown_chance(result.chance, unknown),
        tier="" if first is None or last is None else f"T{first}{TO}{last}",
        about=about,
        tiers=[_tier_row(tier, unknown, about) for tier in result.tiers],
    )


def _tier_row(
    tier: Tier, unknown: str, about: str, *, level: bool = True
) -> OutcomeRow:
    return OutcomeRow(
        _text(tier.mod),
        _shown_chance(tier.chance, unknown),
        tier="" if tier.number is None else f"T{tier.number}",
        tier_number=tier.number,
        level=f"Level {tier.mod.level}" if level else "",
        about=about,
    )


def _shown_chance(chance: float | None, unknown: str) -> str:
    return unknown if chance is None else format_chance(chance)


def _text(mod: game_data.Mod) -> str:
    return "\n".join(line.text for line in mod.lines)


def _ranges(tiers: Sequence[Tier]) -> list[str]:
    """The lines of the best tier, with each number widened to what all can roll.

    Tiers whose lines don't match up keep those of the best.
    """
    best = [line.text for line in tiers[0].mod.lines]
    if any(len(tier.mod.lines) != len(best) for tier in tiers):
        return best
    widened = []
    for index, line in enumerate(best):
        numbers = [_numbers(tier.mod.lines[index].text) for tier in tiers]
        if any(len(found) != len(numbers[0]) for found in numbers):
            return best
        widened.append(_widen(line, numbers))
    return widened


def _widen(line: str, numbers: Sequence[Sequence[tuple[float, float]]]) -> str:
    """``line`` with each number replaced by its span among ``numbers``."""
    spans = iter(
        _span(min(low for low, _ in column), max(high for _, high in column))
        for column in zip(*numbers, strict=True)
    )
    return _NUMBER.sub(lambda _: next(spans), line)


def _numbers(line: str) -> list[tuple[float, float]]:
    """The lowest and highest roll of each number of ``line``."""
    found = []
    for match in _NUMBER.finditer(line):
        low, high, single = match.groups()
        if single is None:
            found.append((float(low), float(high)))
        else:
            found.append((float(single), float(single)))
    return found


def _span(low: float, high: float) -> str:
    return _number(low) if low == high else f"({_number(low)}-{_number(high)})"


def _number(number: float) -> str:
    return str(int(number)) if number.is_integer() else str(number)
